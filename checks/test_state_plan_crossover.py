"""Replay state-source examples, threshold crossings, and the reported Indiana edit."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import corroboration, read_registry, select

CT = "ct-qmb-physician-crossover"
PRE = "in-qmb-icn-before-july-2024"
POST = "in-qmb-icn-from-july-2024"
EDIT = "in-qmb-only-4095-correction"
MI = "mi-qmb-professional-crossover"
WIB = "wi-qmb-part-b-crossover"
WIA = "wi-qmb-part-a-crossover"


class DatedEvidence(unittest.TestCase):
    def test_indiana_approval_policy_and_access_dates(self):
        sources, methods = read_registry()
        plan = sources["in-spa-04-008-icn"]
        self.assertEqual((plan["effective_from"], plan["approved_on"], plan["reviewer_by"]["date"]),
                         ("2002-07-01", "2005-01-11", "2026-12-09"))
        def packet(method, date, cutoff):
            return select(methods[method], sources, {"service": date}, cutoff)
        self.assertEqual(packet(PRE, "2024-06-30", "2026-12-09")["status"], "sources_selected")
        self.assertEqual(packet(PRE, "2024-07-01", "2026-12-09")["status"], "unresolved")
        self.assertEqual(packet(POST, "2024-07-01", "2026-12-08")["status"], "unresolved")

    def test_wisconsin_general_plan_and_hospital_statute(self):
        sources, methods = read_registry()
        required = {r["source"] for r in methods[WIA]["requirements"]}
        self.assertTrue({"wi-spa-93-039-crossover", "wi-statutes-ch49-qmb-ceilings",
                         "wi-2011-act32-part-a-hospital"} <= required)
        self.assertEqual(sources["wi-spa-93-039-crossover"]["effective_from"], "1993-10-16")
        self.assertEqual(sources["wi-2011-act32-part-a-hospital"]["reported_history"]["enacted_on"], "2011-06-26")
        self.assertEqual(sources["wi-statutes-ch49-qmb-ceilings"]["certified_on"], "2026-12-04")

    def test_error_report_dates_are_independent_of_corrected_payment(self):
        sources, methods = read_registry()
        for method in [CT, WIB, EDIT]:
            self.assertFalse(corroboration(methods[method], sources, "2026-12-08", "reviewer")
                             ["available_validation_sources"])
        history = corroboration(methods[EDIT], sources, "2026-12-09", "reviewer")["available_validation_sources"][0]
        self.assertEqual(history["reported_history"]["affected_service_from"], "2024-01-09")
        self.assertIsNone(history["reported_history"]["first_incorrect_processing"])
        self.assertEqual(history["reported_history"]["corrected_by"], "2026-11-03")
        wi = corroboration(methods[WIB], sources, "2026-12-09", "reviewer")["available_validation_sources"][0]
        self.assertEqual(wi["reported_history"]["processed_through"], "2009-04-29")
        self.assertIsNone(wi["reported_history"]["affected_service_from"])


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean")
class StatePayments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixtures = json.loads((ROOT / "checks/payment-cases.json").read_text())

    def calc(self, method, case, **changes):
        fixture = self.fixtures[method]
        cmd = [sys.executable, "scripts/payment_review.py", "calculate", method, "--as-of", "2026-12-09",
               "--event", "service=" + fixture["events"]["service"]]
        for name, value in (fixture["examples"][case] | changes).items():
            cmd.extend(["--input", f"{name}={value}"])
        output = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True)
        return json.loads(json.loads(output.stdout)["calculations"][0]["lean_output"])

    def test_wisconsin_published_examples_and_provider_exceptions(self):
        for method, family, values in [(WIB, "professional", [1000, 2000, 0]), (WIA, "inpatient", [0, 0, 25000])]:
            for index, expected in enumerate(values, 1):
                ledger = self.calc(method, f"handbook {family} example {index}")
                self.assertEqual(ledger["medicaid_cents"], expected)
                self.assertEqual(ledger["beneficiary_medicare_cost_sharing_cents"], 0)
        self.assertEqual(self.calc(WIB, "Medicare-only medical service")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(WIB, "hospital deductible")["medicaid_cents"], 10000)
        self.assertEqual(self.calc(WIA, "nursing home full sharing")["medicaid_cents"], 50000)
        self.assertEqual(self.calc(WIB, "hospital deductible", service_class="physician-office")["status"], "unresolved")

    def test_indiana_icn_and_separate_waiver_obligation(self):
        self.assertEqual(self.calc(PRE, "two-detail single ICN")["medicaid_cents"], 1000)
        row = self.fixtures[PRE]["examples"]["two-detail single ICN"]["units"]
        self.assertEqual(self.calc(PRE, "two-detail single ICN", units=row.replace("sample/2", "sample/1"))["status"], "unresolved")
        self.assertEqual(self.calc(PRE, "two-detail single ICN", units=row.replace("sample/2", "other/2"))["status"], "unresolved")
        before = self.calc(PRE, "same remaining monthly waiver")
        after = self.calc(POST, "same remaining monthly waiver")
        self.assertEqual((before["medicaid_cents"], before["waiver_applied_to_medicaid_payment_cents"]), (1500, 500))
        self.assertEqual((after["medicaid_cents"], after["waiver_applied_to_medicaid_payment_cents"]), (2000, 0))
        self.assertEqual(self.calc(PRE, "same remaining monthly waiver", program="in-qmb-only")["status"], "unresolved")
        self.assertEqual(self.calc(PRE, "same remaining monthly waiver", units=row)["status"], "unresolved")

    def test_indiana_reported_4095_and_observed_amounts(self):
        over = self.calc(EDIT, "nonclinic previously paid scenario")
        under = self.calc(EDIT, "FQHC previously denied scenario")
        fixed = self.calc(EDIT, "RHC corrected payment")
        self.assertEqual((over["medicaid_cents"], over["reported_excess_cents"]), (0, 2000))
        self.assertEqual((under["medicaid_cents"], under["reported_shortfall_cents"]), (2000, 2000))
        self.assertEqual((fixed["reported_excess_cents"], fixed["reported_shortfall_cents"]), (0, 0))
        self.assertEqual(under["ordinary_icn_comparator_cents"], 500)
        self.assertEqual(self.calc(EDIT, "FQHC previously denied scenario", program="in-qmb-plus")["status"], "unresolved")

    def test_michigan_all_three_limits_and_remaining_sharing(self):
        self.assertEqual(self.calc(MI, "documented charge ceiling")["medicaid_cents"], 1200)
        self.assertEqual(self.calc(MI, "fee screen binds")["medicaid_cents"], 800)
        packet = self.calc(MI, "post-insurer sharing")
        self.assertEqual((packet["medicaid_cents"], packet["other_insurance_cents"]), (1300, 700))
        self.assertEqual(packet["protected_residual_cents"], 0)
        self.assertIsNone(packet["reported_shortfall_cents"])

    def test_connecticut_legislative_example_and_price_verification(self):
        ledger = self.calc(CT, "1999 legislative example at current ceiling")
        self.assertEqual((ledger["medicaid_cents"], ledger["protected_residual_cents"]), (0, 2000))
        self.assertEqual(self.calc(CT, "verified higher physician fee")["medicaid_cents"], 1500)
        self.assertEqual(self.calc(CT, "verified higher physician fee", ct_physician_fee_verified="no")["status"], "unresolved")

    def test_membership_and_record_cutoffs(self):
        case = "verified higher physician fee"
        for changes in [dict(eligibility_record="2026-12-10/future"), dict(adjudication_record="2026-12-02/early"),
                        dict(adjudication_record="2026-12-10/future"), dict(coverage_through="2026-12-02"),
                        dict(coverage_from="2026-12-04"), dict(program="wi-qmb-plus"), dict(ordinary_facts="no")]:
            self.assertEqual(self.calc(CT, case, **changes)["status"], "unresolved")


if __name__ == "__main__":
    unittest.main()
