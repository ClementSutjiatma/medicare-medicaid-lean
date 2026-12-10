"""Pacific QMB claim classification, remittance reconciliation and review time."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import read_registry, select

CA = "ca-qmb-part-b-crossover"
WA = "wa-qmb-part-b-crossover"


class SourceTiming(unittest.TestCase):
    def test_law_and_reviewer_access_remain_separate(self):
        sources, methods = read_registry()
        for method, day in [(CA, "2025-02-14"), (WA, "2026-11-16")]:
            with self.subTest(method=method):
                self.assertEqual(select(methods[method], sources, {"service": day}, "2026-12-09", "reviewer")["status"], "sources_selected")
                self.assertNotEqual(select(methods[method], sources, {"service": day}, day, "reviewer")["status"], "sources_selected")
        self.assertNotEqual(select(methods[CA], sources, {"service": "2025-03-01"}, "2026-12-09", "reviewer")["status"], "sources_selected")
        audit = sources["pacific-ca-audit-p566"]["reported_history"]
        self.assertFalse(audit["individual_claim_identified_in_project"])
        self.assertIsNone(audit["first_affected_service"])
        self.assertIn("disputed", audit["issue"])


@unittest.skipUnless(shutil.which("lake"), "Lean toolchain required")
class ClaimResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.entry = Path(cls.folder.name) / "PacificTest.lean"
        cls.entry.write_text("import Rules.PacificCrossoverCLI\ndef main (args : List String) : IO Unit := runPacificCrossover args\n")
        _, cls.methods = read_registry()

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def run_claim(self, method=CA, day=None, **changes):
        ca = method == CA
        inputs = dict(coverage_from="2025-01-01", coverage_through="2026-12-31", program="ca-qmb" if ca else "wa-qmb",
                      service_class="professional", ordinary_facts="yes", medicare_allowed="10000", deductible="0",
                      coinsurance="2000", medicare_for_state="8000", medicare_cash="7840", medicaid_allowed="9000")
        inputs.update(changes)
        if day is None:
            day = "2025-02-14" if ca else "2026-11-16"
        fields = self.methods[method]["inputs"]
        self.assertEqual(set(fields), set(inputs))
        cmd = ["lake", "env", "lean", "--run", str(self.entry), method, *day.split("-"), *(inputs[key] for key in fields)]
        return json.loads(subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=True).stdout)

    def test_published_ca_estimated_amount_and_primary_cash(self):
        ledger = self.run_claim(service_class="nursing-facility", medicare_allowed="293917", deductible="10000",
                                coinsurance="53422", medicare_for_state="230495", medicare_cash="222739", medicaid_allowed="unknown")
        self.assertEqual([ledger[k] for k in ("medicare_allowance_less_cost_sharing_cents", "state_comparison_cents",
                          "medicare_cash_cents", "medicaid_cents", "provider_cash_cents", "beneficiary_cents")],
                         [230495, 230495, 222739, 63422, 286161, 0])

    def test_ceiling_fqhc_and_state_class_exclusions(self):
        self.assertEqual(self.run_claim()["medicaid_cents"], 1000)
        self.assertEqual(self.run_claim(medicaid_allowed="12000")["medicaid_cents"], 2000)
        zero = self.run_claim(WA, medicaid_allowed="8000")
        self.assertEqual((zero["medicaid_cents"], zero["beneficiary_cents"], zero["protected_unpaid_cost_sharing_cents"]), (0, 0, 2000))
        self.assertEqual(self.run_claim(WA, service_class="fqhc", medicaid_allowed="unknown")["medicaid_cents"], 2000)
        self.assertEqual(self.run_claim(WA, service_class="fqhc", deductible="100", medicare_for_state="7900")["status"], "unresolved")
        for args in ({"medicaid_allowed": "unknown"}, {"ordinary_facts": "unknown"}, {"service_class": "fqhc"},
                     {"program": "wa-qmb"}, {"medicare_for_state": "unknown"}, {"medicare_cash": "9000"},
                     {"medicare_for_state": "9000"}, {"coverage_through": "2025-02-13"}, {"day": "2025-03-01"}):
            with self.subTest(args=args):
                self.assertEqual(self.run_claim(**args)["status"], "unresolved")


if __name__ == "__main__":
    unittest.main()
