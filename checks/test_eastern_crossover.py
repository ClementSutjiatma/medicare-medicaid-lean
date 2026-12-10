"""Exercise state-specific Part B crossover rules through the public review entry point."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import corroboration, read_registry, select

IL = "il-qmb-part-b-crossover"
MA = "ma-qmb-part-b-crossover"
MA_2024 = "ma-qmb-ground-ambulance-2024"
NJ = "nj-qmb-part-b-crossover"
PA = "pa-qmb-part-b-crossover"


class SourceHistory(unittest.TestCase):
    def test_massachusetts_approval_and_access_after_effective_date(self):
        sources, methods = read_registry()
        page = sources["ma-spa-24-0010-ground"]
        self.assertEqual((page["effective_from"], page["submitted_on"], page["approved_on"], page["reviewer_by"]["date"]),
                         ("2024-01-01", "2024-03-29", "2024-05-31", "2026-12-09"))
        cases = (("2023-12-31", "2026-12-09", "unresolved"),
                 ("2024-01-12", "2024-05-31", "unresolved"),
                 ("2024-01-12", "2026-12-08", "unresolved"),
                 ("2024-01-31", "2026-12-09", "sources_selected"),
                 ("2024-02-01", "2026-12-09", "unresolved"))
        for service, cutoff, status in cases:
            with self.subTest(service=service, cutoff=cutoff):
                self.assertEqual(select(methods[MA_2024], sources, {"service": service}, cutoff)["status"], status)

    def test_illinois_report_availability_and_scope(self):
        sources, methods = read_registry()
        early = corroboration(methods[IL], sources, "2026-12-08", "reviewer")
        self.assertEqual(early["available_validation_sources"], [])
        checked = corroboration(methods[IL], sources, "2026-12-09", "reviewer")
        history = checked["available_validation_sources"][0]["reported_history"]
        self.assertEqual((history["issue_began"], history["fix_day"], history["fix_time_as_published"]),
                         ("2014-06-03", "2014-06-26", "4:07 PM"))
        self.assertIsNone(history["first_affected_service"])
        self.assertFalse(history["individual_claim_identified"])

    def test_new_jersey_stamped_identifiers_are_preserved(self):
        sources, _ = read_registry()
        page = sources["nj-supp1-419b-crossover"]
        self.assertEqual((page["effective_from"], page["approved_on"]), ("2005-01-01", "2005-06-15"))
        ids = page["reported_history"]
        self.assertEqual((ids["printed_identifier"], ids["printed_predecessor"], ids["handwritten_tn_appears"]),
                         ("05-02-MA (NJ)", "03-06-MA (NJ)", "03-06.MA"))


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean toolchain and lake build")
class Claims(unittest.TestCase):
    def calc(self, method, example, **changes):
        cases = json.loads((ROOT / "checks/payment-cases.json").read_text())[method]
        args = [sys.executable, "scripts/payment_review.py", "calculate", method,
                "--event", "service=" + cases["events"]["service"], "--as-of", "2026-12-09"]
        for field, value in (cases["examples"][example] | changes).items():
            args.extend(["--input", f"{field}={value}"])
        result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, check=True)
        return json.loads(json.loads(result.stdout)["calculations"][0]["lean_output"])

    def test_ordinary_ceiling_medicare_only_and_verified_pharmacy(self):
        for method in (IL, PA):
            with self.subTest(method=method):
                self.assertEqual(self.calc(method, "covered professional")["medicaid_cents"], 1500)
                paid = self.calc(method, "Medicare-only ceiling")
                self.assertEqual((paid["medicaid_cents"], paid["beneficiary_cents"],
                                  paid["protected_unpaid_cost_sharing_cents"]), (1600, 0, 2000))
                self.assertEqual(self.calc(method, "Medicare-only ceiling", medicaid_fee=9500)["status"], "unresolved")
        self.assertEqual(self.calc(IL, "verified listed pharmacy product")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(PA, "covered professional", service_class="verified-listed-pharmacy-or-dme")["status"], "unresolved")

    def test_medicare_only_fractional_ceiling(self):
        def price(**changes):
            return self.calc(PA, "Medicare-only ceiling", medicare_allowed=10001, **changes)
        self.assertEqual(price(deductible=2001)["status"], "unresolved")
        self.assertEqual(price(deductible=0, coinsurance=2000, medicare_for_state=8001,
                               medicare_cash=8001)["medicaid_cents"], 0)

    def test_new_jersey_third_party_and_actual_cash(self):
        result = self.calc(NJ, "physician after other insurer", medicare_cash=7840)
        self.assertEqual((result["medicaid_cents"], result["provider_cash_cents"],
                          result["protected_unpaid_cost_sharing_cents"], result["beneficiary_cents"]),
                         (900, 9340, 500, 0))
        all_paid = self.calc(NJ, "physician after other insurer", other_insurer_cash=2000, medicaid_fee=15000)
        self.assertEqual((all_paid["medicaid_cents"], all_paid["protected_unpaid_cost_sharing_cents"]), (0, 0))
        self.assertEqual(self.calc(NJ, "ground ambulance")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(NJ, "ground ambulance", other_insurer_cash=1)["status"], "unresolved")

    def test_massachusetts_ground_exceptions_and_claim_record(self):
        self.assertEqual(self.calc(MA, "covered professional")["medicaid_cents"], 1500)
        for method, example in ((MA, "ground ambulance"), (MA_2024, "ground ambulance after effective date")):
            with self.subTest(method=method):
                self.assertEqual(self.calc(method, example)["medicaid_cents"], 2000)
                self.assertEqual(self.calc(method, example, other_insurer_cash=1)["status"], "unresolved")
                self.assertEqual(self.calc(method, example, facts_record="2026-12-10/future")["status"], "unresolved")
        self.assertEqual(self.calc(MA_2024, "ground ambulance after effective date",
                                   service_class="ordinary-professional", medicaid_fee=9500)["status"], "unresolved")
