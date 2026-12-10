"""The initial encounter and the priced home health period share a start of care."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
METHOD = "medicare-home-health-initial-encounter-2025"
EXAMPLES = json.loads((ROOT / "checks/payment-cases.json").read_text())[METHOD]["examples"]
START = "2025-04-15"


@unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Supply the verified CMS rate files")
class InitialPeriodPayment(unittest.TestCase):
    def price(self, example, start=START, cutoff="2026-12-09", claim_id="case-15", claim="2025-05-15/case-15", **changes):
        with tempfile.TemporaryDirectory() as temp:
            record = Path(temp) / "encounter.json"
            fields = EXAMPLES[example] | changes
            record.write_text(json.dumps({"start_of_care": start, "claim_id": claim_id, "inputs": fields}))
            return subprocess.run(
                [sys.executable, "scripts/home_health.py", "--initial-certification", str(record),
                 "--cache", os.environ["PAYMENT_EVIDENCE_DIR"], "--as-of", cutoff,
                 "--claim-record", claim, "--period-start", START, "--period-end", "2025-05-14", "--hipps", "1FC11",
                 "--fips", "01001", "--eligibility", "standard", "--quality", "met", "--visits",
                 "0/0/0/0/4/0", "--first-visit", "initial-sn", "--period-class", "standard", "--span-days", "30"],
                cwd=ROOT, capture_output=True, text=True)

    def test_certification_unlocks_period_payment(self):
        run = self.price("certifying NP with documented encounter")
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        self.assertIn("198855 cents", result["calculations"][0]["lean_output"])
        encounter = json.loads(result["initial_certification_review"]["calculations"][0]["lean_output"])
        self.assertEqual(encounter["status"], "supported")

    def test_missing_and_unmet_encounters_withhold_pricing(self):
        for example, changes in [("different outpatient physician", {}),
                                 ("certifying NP with documented encounter", {"record": "unknown"})]:
            with self.subTest(example=example):
                run = self.price(example, **changes)
                self.assertEqual(run.returncode, 3, run.stderr)
                result = json.loads(run.stdout)
                self.assertEqual(result["calculation_status"], "initial_certification_unresolved")
                self.assertNotIn("calculations", result)
                self.assertNotIn("official_site_wage_row", result)

    def test_other_period_and_unavailable_sources_do_not_price(self):
        mismatch = self.price("certifying NP with documented encounter", start="2025-04-16")
        self.assertNotEqual(mismatch.returncode, 0)
        self.assertIn("does not match", mismatch.stderr)
        other = self.price("certifying NP with documented encounter", claim_id="case-16")
        self.assertNotEqual(other.returncode, 0)
        self.assertIn("does not match", other.stderr)
        late = self.price("certifying NP with documented encounter", claim="2026-12-10/case-15")
        self.assertEqual(json.loads(late.stdout)["calculation_status"], "claim_identity_unresolved")
        early = self.price("certifying NP with documented encounter", cutoff="2026-12-08")
        self.assertEqual(early.returncode, 3)
        self.assertNotIn("calculations", json.loads(early.stdout))


if __name__ == "__main__":
    unittest.main()
