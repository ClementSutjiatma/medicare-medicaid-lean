"""Fiscal-year release series, temporary cap treatment and actual-expenditure boundaries."""
import json
from fractions import Fraction
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "scripts"))
from payment_review import read_registry, select

ALLOCATION = "territorial-eap-allocation-fy"
FFP = "territorial-eap-ffp-fy"

def dollars(packet):
    return Fraction(packet["numerator"], packet["denominator"] * 100)


class ReleaseSeries(unittest.TestCase):
    def test_rates_and_no_future_release_dependency(self):
        sources, methods = read_registry()
        self.assertEqual(sources["eap-part-d-api-2014"]["percentage_change_basis_points"], -403)
        self.assertEqual(sources["eap-part-d-api-2027"]["percentage_change_basis_points"], 1365)
        for year in range(2006, 2028):
            m = methods[ALLOCATION + str(year)]
            actual = [r["source"] for r in m["requirements"] if r["source"].startswith("eap-part-d-api-")]
            self.assertEqual(actual,[f"eap-part-d-api-{y}" for y in range(2008,year+1)])
        day = {"funding":"2021-12-03"}
        for audience in ["reviewer","public"]:
            self.assertEqual(select(methods[ALLOCATION+"2022"],sources,day,"2026-12-08",audience)["status"],"unresolved")
            self.assertEqual(select(methods[ALLOCATION+"2022"],sources,day,"2026-12-09",audience)["status"],"sources_selected")

    def test_actual_award_precision_and_expense_estimates_have_distinct_fields(self):
        s,_ = read_registry()
        official = s["eap-puerto-rico-fy2022-award-report"]["reported_history"]
        self.assertEqual((official["reported_national_dollars_millions"],official["reported_pr_award_dollars_millions"]),("69.3","65"))
        self.assertIsNone(official["exact_pr_award_cents"])
        projected = s["eap-puerto-rico-fy2024-expenditures-report"]["reported_history"]["projected_fy2024_expenditure_dollars"]
        recorded = s["eap-puerto-rico-fy2025-expenditures-report"]["reported_history"]["fy2024_expenditure_dollars"]
        self.assertEqual((projected,recorded),(323947523,96613069))
        self.assertFalse(s["eap-guam-federal-program-inventory-2027"]["reported_history"]["actual_fy2027_award_verified"])


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean")
class Allotments(unittest.TestCase):
    def calc(self,method,label,**fields):
        spec = json.loads((ROOT/"checks/payment-cases.json").read_text())[method]
        args = [sys.executable,"scripts/payment_review.py","calculate",method,"--as-of","2026-12-09"]
        for k,v in spec["events"].items():
            args.extend(["--event",f"{k}={v}"])
        for k,v in (spec["examples"][label]|fields).items():
            args.extend(["--input",f"{k}={v}"])
        out = subprocess.run(args,cwd=ROOT,check=True,capture_output=True,text=True)
        return json.loads(json.loads(out.stdout)["calculations"][0]["lean_output"])

    def test_statutory_bases_and_rounded_official_crosscheck(self):
        label="synthetic participating roster"
        for y,amt in [(2006,28125000),(2007,37500000),(2008,39240000)]:
            self.assertEqual(dollars(self.calc(ALLOCATION+str(y),label)["national_amount"]),amt)
        result = self.calc(ALLOCATION+"2022",label)
        self.assertEqual(round(dollars(result["national_amount"])/100000,0),693)
        self.assertEqual(result["total_basis"],"published_percentage_reference")
        self.assertEqual(dollars(result["territory_amount"])*1000,dollars(result["national_amount"])*60)

    def test_zero_missing_and_late_population_evidence(self):
        id=ALLOCATION+"2027";label="synthetic participating roster"
        self.assertEqual(dollars(self.calc(id,label,territory="MP")["territory_amount"]),0)
        for override in [{"northern_marianas":"unverified"},{"population_as_of":"2026-10-01"},
                         {"territory":"HI"},{"facts_record":"2026-12-10/late"}]:
            self.assertEqual(self.calc(id,label,**override)["status"],"unresolved")
        self.assertEqual(self.calc(id,label,guam="approved/30",puerto_rico="approved/15",virgin_islands="approved/0",american_samoa="no-qualifying-plan",aggregate_cents_or_reference="100")["territory_amount"],{"numerator":200,"denominator":3,"unit":"cents"})

    def test_special_fiscal_periods_and_resumption(self):
        for year in [2019,2020,2021,2022]:
            row=self.calc(ALLOCATION+str(year),"synthetic participating roster")
            self.assertEqual(row["fiscal_treatment"]=="inside_section_1108_limit",year in (2020,2021))
            self.assertEqual(row["separate_administrative_ceiling"] is None,year in (2020,2021))

    def test_spending_match_admin_ceiling_and_award_exhaustion(self):
        for year in [2026,2027]:
            id=FFP+str(year)
            self.assertEqual(self.calc(id,"regular medical match")["federal_claimable_cents"],4980)
            self.assertEqual(self.calc(id,"administration room binds")["federal_claimable_cents"],100)
            self.assertEqual(self.calc(id,"Puerto Rico near award exhaustion")["federal_claimable_cents"],200)
        id=FFP+"2027"
        self.assertEqual(self.calc(id,"regular medical match",territory="PR")["federal_claimable_cents"],4560)
        self.assertEqual(self.calc(id,"regular medical match",federal_used_cents="100000")["federal_claimable_cents"],0)
        for changes in [{"admin_federal_used_cents":"10001"},{"allowable_net_paid_cents":"1"},
                        {"facts_record":"2026-11-01/predates-payment"},{"award_plan_and_ledger_verified":"no"}]:
            self.assertEqual(self.calc(id,"regular medical match",**changes)["status"],"unresolved")
