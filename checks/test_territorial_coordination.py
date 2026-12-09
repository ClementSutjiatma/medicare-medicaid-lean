"""Territorial residence, MSP evidence and independent claim-processing dates."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_gap_audit import crossover_reach
from payment_review import read_registry, select

METHOD = "medicare-dsnp-territory-one-plan-2027"
FILL = "medicare-partd-lis-copayment"
FINANCIAL = "medicare-partd-lis-financial-tests"
CASES = json.loads((ROOT / "checks/payment-cases.json").read_text())


class Scope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources, cls.methods = read_registry()

    def test_crossover_processing_is_independent(self):
        early = "wy-fqhc-before-march-2020"
        late = "wy-fqhc-processing-march-2020"
        def reach(day):
            return crossover_reach(self.sources, self.methods, "2020-02-20", "2026-12-09", day)
        for key in [early, late]:
            self.assertEqual(reach(None)["methods_requiring_additional_event_dates"][key], ["processing"])
        self.assertIn(early, reach("2020-02-28")["methods_selecting_sources_for_service"])
        self.assertNotIn(late, reach("2020-02-28")["methods_selecting_sources_for_service"])
        self.assertIn(late, reach("2020-03-01")["methods_selecting_sources_for_service"])
        with self.assertRaises(ValueError):
            reach("2020-02-19")

    def test_msp_report_does_not_establish_later_adoption(self):
        for audience, cutoff, expected in [
            ("public", "2026-04-05", False), ("public", "2026-04-06", True),
            ("reviewer", "2026-12-08", False), ("reviewer", "2026-12-09", True)]:
            out = crossover_reach(self.sources, self.methods, "2026-12-09", cutoff, audience=audience)["msp_scope"]
            self.assertEqual(out["status"] == "source_available", expected)
            if expected:
                self.assertEqual((out["mandatory_state_or_dc_jurisdictions"], len(out["optional_territorial_jurisdictions"])), (51, 5))
                self.assertEqual(out["public_report_on"], "2026-04-06")

    def test_contract_year_and_access(self):
        def status(day, cutoff, audience):
            return select(self.methods[METHOD], self.sources, {"contract": day}, cutoff, audience)["status"]
        self.assertEqual(status("2026-12-31","2026-12-09","reviewer"), "unresolved")
        self.assertEqual(status("2027-01-01","2026-12-08","reviewer"), "unresolved")
        self.assertEqual(status("2027-01-01","2026-04-06","public"), "sources_selected")


@unittest.skipUnless(shutil.which("lake"), "Requires Lean")
class Decisions(unittest.TestCase):
    def price(self, key, drop_residence=False, **kwargs):
        fixture=CASES[key]
        facts=next(iter(fixture["examples"].values())) | kwargs
        if drop_residence:
            del facts["residence"]
        args=[sys.executable,"scripts/payment_review.py","calculate",key,"--as-of","2026-12-09"]
        for k,v in fixture["events"].items():
            args.extend(["--event", f"{k}={v}"])
        for k,v in facts.items():
            args.extend(["--input", f"{k}={v}"])
        case=json.loads(subprocess.check_output(args,cwd=ROOT))["calculations"][0]
        return json.loads(case["lean_output"])

    def test_territory_lis_routes_have_no_beneficiary_amount(self):
        for key in [FILL, FINANCIAL]:
            for code in ["AS","GU","MP","PR","VI"]:
                row=self.price(key,residence=code)
                self.assertEqual(row["status"],"territorial_plan_review")
                self.assertNotIn("beneficiary_cents",row)
            self.assertEqual(self.price(key,drop_residence=True)["status"], "unresolved")
            self.assertEqual(self.price(key,residence="XX")["status"], "unresolved")
        self.assertEqual(self.price(FILL,residence="PR",claim_record="2026-12-10/late")["status"], "unresolved")
        self.assertEqual(self.price(FILL,residence="DC")["status"], "priced")
        self.assertEqual(self.price(FINANCIAL,residence="AK")["status"], "financial_tests_evaluated")

    def test_plan_exception_requires_event_specific_evidence(self):
        for code,adopted,applies in [("PR","no",True),("GU","yes",False),("FL","unknown",False)]:
            row=self.price(METHOD,operating_jurisdiction=code,territory_adopted_msp=adopted)
            self.assertEqual(row["exempt_from_h1i_under_h3iv"],applies)
        for overrides in [dict(record_effective_through="2026-12-09"),dict(territory_adopted_msp="unknown"),
                          dict(record_available="2026-12-10/late"),dict(organization_subject_to_h1="unknown")]:
            self.assertEqual(self.price(METHOD,**overrides)["status"],"unresolved")
