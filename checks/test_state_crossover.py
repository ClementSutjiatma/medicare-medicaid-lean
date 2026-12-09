"""New York plan versions, retrospective correction evidence and payer ledgers."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import corroboration, read_registry, select

GENERAL = "ny-qmb-part-b-coinsurance"
DRUG = "ny-qmb-physician-drug-correction"


class EvidenceTiming(unittest.TestCase):
    def test_service_date_selects_state_plan_while_access_uses_separate_clock(self):
        sources, methods = read_registry()
        for service, expected in (("2015-06-30", "ny-spa-11-32-coinsurance"),
                                  ("2015-07-01", "ny-spa-15-38-coinsurance")):
            review = select(methods[GENERAL], sources, {"service": service}, "2026-12-09", "reviewer")
            self.assertEqual(review["status"], "sources_selected")
            ids = {r["id"] for r in review["basis"]}
            self.assertIn(expected, ids)
            self.assertEqual(len(ids & {"ny-spa-11-32-coinsurance", "ny-spa-15-38-coinsurance"}), 1)
            self.assertNotIn("ny-apr16-crossover-correction", ids)
            early = select(methods[GENERAL], sources, {"service": service}, "2015-12-31", "reviewer")
            self.assertNotEqual(early["status"], "sources_selected")

    def test_drug_error_has_no_confirmed_completion_day(self):
        sources, methods = read_registry()
        before = corroboration(methods[GENERAL], sources, "2015-07-01", "public")
        self.assertEqual(before["available_validation_sources"], [])
        report = sources["ny-apr16-crossover-correction"]["reported_history"]
        self.assertEqual((report["first_affected_service"], report["reported_implementation_month"],
                          report["report_month"]), ("2015-07-01", "2016-01", "2016-04"))
        self.assertIsNone(report["verified_completion_date"])
        self.assertFalse(report["individual_claim_identified"])
        reviewed = select(methods[DRUG], sources, {"service": "2015-07-01"}, "2026-12-09", "reviewer")
        self.assertEqual(reviewed["status"], "sources_selected")
        self.assertIn("ny-apr16-crossover-correction", {r["id"] for r in reviewed["basis"]})


@unittest.skipUnless(shutil.which("lake"), "Lean 4.19 toolchain required")
class Payment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory()
        cls.entry = Path(cls.fixture.name) / "NewYorkTest.lean"
        cls.entry.write_text("import Rules.StateCrossoverCLI\ndef main (args : List String) : IO Unit := runStateCrossover args\n")

    @classmethod
    def tearDownClass(cls):
        cls.fixture.cleanup()

    def settle(self, method=GENERAL, day="2015-07-01", kind="physician", rate="7000", program="ny-qmb",
               facts="yes", coins="2000", credited="8000", cash="7840"):
        cmd = ["lake", "env", "lean", "--run", str(self.entry), method, *day.split("-"), "2015-01-01",
               "2016-12-31", program, kind, facts, "10000", coins, "0", credited, cash, rate]
        raw = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=True)
        return json.loads(raw.stdout)

    def test_date_class_and_ledger(self):
        self.assertEqual(self.settle(day="2015-06-30")["medicaid_cents"], 400)
        self.assertEqual(self.settle()["medicaid_cents"], 0)
        article = self.settle(kind="article28", rate="9000")
        self.assertEqual((article["gross_medicare_cents"], article["medicare_cash_cents"],
                          article["medicaid_cents"], article["provider_cash_cents"],
                          article["beneficiary_cents"], article["protected_unpaid_coinsurance_cents"]),
                         (8000, 7840, 1000, 8840, 0, 1000))
        self.assertEqual(self.settle(kind="ambulance", rate="unknown")["medicaid_cents"], 2000)

    def test_drug_correction_and_unestablished_facts(self):
        drug = self.settle(DRUG, kind="physician-drug", rate="unknown")
        self.assertEqual((drug["medicaid_cents"], drug["provider_cash_cents"], drug["beneficiary_cents"]),
                         (2000, 9840, 0))
        for kw in ({"kind": "physician-drug"}, {"facts": "unknown"}, {"program": "other"},
                   {"rate": "unknown"}, {"credited": "0", "cash": "0"},
                   {"day": "2015-06-30", "coins": "1999"}):
            self.assertEqual(self.settle(**kw)["status"], "unresolved", kw)


if __name__ == "__main__":
    unittest.main()
