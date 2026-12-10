"""Versioned LDCT criteria, fee cells and the contractor/provider instruction difference."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from ldct_fees import lean_source
from payment_review import read_registry, select

SCREEN = "medicare-ldct-screening"
PRICE = "medicare-ldct-global-price-2025-jan"
TRANSITION = "medicare-ldct-transition-review"


class ScreeningSources(unittest.TestCase):
    def test_effective_boundary_and_release_cutoffs(self):
        sources, methods = read_registry()
        for date, edition in (("2022-02-09", "ldct-cr9246-ncd"), ("2022-02-10", "ldct-cr12691-ncd")):
            packet = select(methods[SCREEN], sources, {"service": date}, "2026-12-09")
            self.assertIn(edition, [r["id"] for r in packet["basis"]])
        events = {"service": "2022-06-01"}
        self.assertEqual(select(methods[TRANSITION], sources, events, "2022-06-01", "reviewer")["status"], "unresolved")
        self.assertEqual(select(methods[TRANSITION], sources, events, "2022-06-01", "public")["status"], "sources_selected")
        self.assertIsNone(sources["ldct-mm12691"]["effective_from"])

    def test_regenerate_all_locality_rates(self):
        sources, _ = read_registry()
        cache = Path(os.environ.get("PAYMENT_EVIDENCE_CACHE", ROOT.parent / "payment-evidence"))
        if not all((cache / sources[k]["sha256"]).is_file() for k in ("mpfs-2025-jan-prices","mpfs-2025-jan-rvu")):
            self.skipTest("Requires the two verified CMS January 2025 fee releases")
        self.assertEqual((ROOT / "Rules/LungScreeningFees.lean").read_text(), lean_source(cache))


@unittest.skipUnless(shutil.which("lake"), "requires Lean toolchain")
class ScreeningDecisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.methods = read_registry()[1]
        cls.cases = json.loads((ROOT / "checks/payment-cases.json").read_text())
        subprocess.run(["lake","--quiet","build","payments"], cwd=ROOT, check=True)

    def run_line(self, name, date, cutoff="2026-12-09", **changes):
        line = next(iter(self.cases[name]["examples"].values())) | {"facts_record": date+"/verified-record"} | changes
        args = [str(line[k]) for k in self.methods[name]["inputs"]]
        query = json.dumps({"as_of": cutoff, "audience": "reviewer", "events": {"service": date}})
        run = subprocess.run([ROOT/".lake/build/bin/payments","review-context",query,name,*args], cwd=ROOT,
                             text=True, check=True, capture_output=True)
        return json.loads(run.stdout)

    def test_old_and_new_provider_requirements(self):
        old_facts = dict(age=55, whole_pack_years=30, original_written_order_elements="yes",
                         original_qualified_practitioner="yes", original_counseling_elements="yes",
                         radiology_and_safety_training="yes", chest_cts_in_three_years=300, current_cme="yes",
                         facility_dose_protocol="yes", cessation_available="yes", registry_submission="yes")
        self.assertEqual(self.run_line(SCREEN,"2022-02-09",**old_facts)["status"],"covered_screening_on_supplied_facts")
        for change in (dict(age=54), dict(whole_pack_years=29), dict(registry_submission="no"),
                       dict(chest_cts_in_three_years=299)):
            self.assertEqual(self.run_line(SCREEN,"2022-02-09",**(old_facts|change))["status"],"outside_ncd_screening_criteria")
        later = self.run_line(SCREEN,"2022-02-10",registry_submission="no",chest_cts_in_three_years=299)
        self.assertEqual((later["status"],later["ncd_version"],later["coinsurance_cents"]),
                         ("covered_screening_on_supplied_facts",2,0))
        below = self.run_line(SCREEN,"2022-02-10",age=49,whole_pack_years="unknown")
        self.assertTrue(below["failed_criteria"])
        self.assertTrue(below["missing_criteria"])

    def test_counseling_frequency_and_unseen_facts(self):
        self.assertEqual(self.run_line(SCREEN,"2025-03-01",decision_aid="no")["status"], "outside_ncd_screening_criteria")
        repeat = dict(screen="repeat",decision_aid="unknown")
        self.assertEqual(self.run_line(SCREEN,"2025-03-01",prior_paid_ldct="2024-03-31",**repeat)["status"],
                         "covered_screening_on_supplied_facts")
        early = self.run_line(SCREEN,"2025-02-28",prior_paid_ldct="2024-03-01",**repeat)
        self.assertEqual(early["status"],"frequency_edit_requires_mac_review")
        self.assertIsNone(early["part_b_deductible_cents"])
        for change in (dict(facts_record="2026-12-10/future"),dict(prior_paid_ldct="2025-02-15"),
                       dict(original_part_b="unknown"),dict(smoking="unknown")):
            self.assertEqual(self.run_line(SCREEN,"2025-03-01",**change)["status"],"unresolved")

    def test_gross_fee_and_transition_instructions(self):
        for charge, expected in ((15000,12575),(10000,10000)):
            r=self.run_line(PRICE,"2025-01-15",charge_cents=charge)
            self.assertEqual((r["payment"]["gross_medicare_cents"],r["payment"]["patient_cost_sharing_cents"]),(expected,0))
        for change in (dict(asymptomatic="no"),dict(assigned_global_office_line="unknown"),dict(locality="99")):
            self.assertIsNone(self.run_line(PRICE,"2025-01-15",**change)["payment"])
        r=self.run_line(TRANSITION,"2022-10-03",referral="2022-10-05",facts_record="2022-10-06/referral")
        self.assertEqual((r["contractor_action_if_referred"],r["provider_guidance_if_referred"]),("may adjust","will adjust"))
        self.assertIsNone(r["actual_adjustment"])
        self.assertEqual(self.run_line(TRANSITION,"2022-10-03",referral="2022-10-05")["status"],"unresolved")
