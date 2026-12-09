"""Released payment classes, independent event clocks and published audit amounts."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import corroboration, read_registry, select

AZF = "az-qmb-state-ffs"
AZC = "az-qmb-contractor"
NE = "ne-qmb-july-2017"
CO = "co-qmb-crossover-exceptions"
COR = "co-nf-february-2000-adjustment"
AUDIT = "co-oig-part-b-2011-2012"
RI = "ri-qmb-inpatient-cost-ratio"
VT = "vt-qmb-inpatient-crossover"


class SourceDates(unittest.TestCase):
    def test_approval_after_applicability_and_processing(self):
        sources, methods = read_registry()
        ne = sources["ne-spa-17-0007-qmb"]
        self.assertEqual((ne["effective_from"], ne["submitted_on"], ne["approved_on"]),
                         ("2017-07-01", "2017-07-27", "2017-09-15"))
        data = {"service": "2017-07-01", "processing": "2017-07-10"}
        self.assertEqual(select(methods[NE], sources, data, "2026-12-08")["status"], "unresolved")
        self.assertEqual(select(methods[NE], sources, data, "2026-12-09")["status"], "sources_selected")
        data = {"service": "1999-12-15", "processing": "2000-02-15"}
        self.assertEqual(select(methods[COR], sources, data, "2026-12-09")["status"], "unresolved")

    def test_audit_boundaries_are_not_invented_service_dates(self):
        sources, methods = read_registry()
        e = {"audit_period_start": "2010-10-01", "audit_period_end": "2012-09-30"}
        for change in [{"audit_period_start": "2010-10-02"}, {"audit_period_end": "2012-09-29"}]:
            self.assertEqual(select(methods[AUDIT], sources, e | change, "2026-12-09")["status"], "unresolved")
        history = corroboration(methods[AUDIT], sources, "2026-12-09", "reviewer")["available_validation_sources"][0]
        self.assertTrue(history["reported_history"]["state_disputed"])
        self.assertIsNone(history["reported_history"]["exact_sample_service_days"])


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean")
class Payments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((ROOT / "checks/payment-cases.json").read_text())
    def calc(self, method, name, **overrides):
        spec = self.rows[method]
        cmd = [sys.executable, "scripts/payment_review.py", "calculate", method, "--as-of", "2026-12-09"]
        for k, v in spec["events"].items():
            cmd.extend(["--event", f"{k}={v}"])
        for k, v in (spec["examples"][name] | overrides).items():
            cmd.extend(["--input", f"{k}={v}"])
        res = subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True, text=True)
        return json.loads(json.loads(res.stdout)["calculations"][0]["lean_output"])

    def test_arizona_benefit_category_and_contractor_exception(self):
        self.assertEqual(self.calc(AZF, "state FFS comparable service")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(AZC, "contracted office")["medicaid_cents"], 500)
        self.assertEqual(self.calc(AZC, "contract includes sharing")["medicaid_cents"], 0)
        self.assertEqual(self.calc(AZC, "Medicare-only")["medicaid_cents"], 2000)
        for day in [21, 100]:
            self.assertEqual(self.calc(AZC, "covered SNF day 21", snf_benefit_day=day)["medicaid_cents"], 21700)
        for day in [20, 101]:
            self.assertEqual(self.calc(AZC, "covered SNF day 21", snf_benefit_day=day)["status"], "unresolved")
        self.assertEqual(self.calc(AZC, "contracted office", program="az-qmb-only")["status"], "unresolved")

    def test_nebraska_simultaneous_credits_and_confirmed_medicare_only(self):
        self.assertEqual(self.calc("ne-qmb-june-2017", "same claim before July")["medicaid_cents"], 2000)
        for key, cents in [("fee below Medicare", 0), ("both primary payers credited", 900), ("Medicare-only", 2000)]:
            self.assertEqual(self.calc(NE, key)["medicaid_cents"], cents)
        self.assertEqual(self.calc(NE, "Medicare-only", additional_insurance=400)["medicaid_cents"], 1600)
        self.assertEqual(self.calc(NE, "Medicare-only", state_or_contract_amount=9000)["status"], "unresolved")

    def test_colorado_claim_coding_and_repair(self):
        self.assertEqual(self.calc(CO, "comparable")["medicaid_cents"], 500)
        for kind in ["ub04-nursing-facility-part-b", "ub04-dialysis-part-b", "ub04-independent-rehab-part-b",
                     "ub04-freestanding-rhc-part-b", "ub04-freestanding-fqhc-part-b"]:
            self.assertEqual(self.calc(CO, "comparable", **{"class": kind})["medicaid_cents"], 2000)
        self.assertEqual(self.calc(CO, "original claim lacks HCPCS detail")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(CO, "comparable", state_or_contract_amount="unknown")["status"], "unresolved")
        ledger = self.calc(COR, "illustrative overpayment")
        self.assertEqual((ledger["medicaid_cents"], ledger["observed_excess_cents"]), (500, 1500))

    def test_actual_oig_claims(self):
        for row, observed, due, excess in [("A", 5100, 0, 5100), ("B", 12000, 5200, 6800), ("C", 1300, 1300, 0)]:
            result = self.calc(AUDIT, "published claim " + row)
            self.assertEqual((result["reported_medicaid_paid_cents"], result["oig_allowable_cents"],
                              result["oig_unallowable_cents"]), (observed, due, excess))
            self.assertIsNone(result["sample_service_date"])
            self.assertIsNone(result["sample_qmb_status"])

    def test_rhode_island_unknown_ratio_precision_and_other_insurer(self):
        name = "illustrative 37 percent ratio"
        self.assertEqual(self.calc(RI, name)["medicaid_cents"], 740)
        self.assertEqual(self.calc(RI, "illustrative 62 percent ratio")["medicaid_cents"], 1240)
        for changes in [dict(hospital_ratio="unknown"), dict(hospital_ratio="1/0"),
                        dict(coinsurance=2001, medicare_allowed=10001), dict(additional_insurance=1)]:
            self.assertEqual(self.calc(RI, name, **changes)["status"], "unresolved")

    def test_vermont_review_record_and_protected_prior_payment(self):
        self.assertEqual(self.calc(VT, "exact threshold")["medicaid_cents"], 1000000)
        self.assertEqual(self.calc(VT, "above threshold approved")["medicaid_cents"], 1000001)
        self.assertEqual(self.calc(VT, "above threshold approved", dvha_review="pending")["status"], "unresolved")
        packet = self.calc(VT, "ancillary after exhaustion")
        self.assertEqual((packet["medicaid_cents"], packet["ub04_field_54a_part_b_credit_cents"]), (2000, 13000))
        self.assertEqual(self.calc(VT, "ancillary after exhaustion", program="vt-qmb-only")["status"], "unresolved")

    def test_unknown_or_future_records_are_withheld(self):
        for changes in [dict(classification_record="2026-12-10/future"), dict(classification_record="2026-12-03/"),
                        dict(membership_record="2026-12-10/future"), dict(remittance_record="2026-12-02/before"),
                        dict(coverage_through="2026-12-02"), dict(medicare_paid=8001), dict(facts_verified="no")]:
            self.assertEqual(self.calc(AZC, "contracted office", **changes)["status"], "unresolved")


if __name__ == "__main__":
    unittest.main()
