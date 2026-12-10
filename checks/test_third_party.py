"""Check the claim record, temporal packet, and distinct state and patient amounts."""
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


class Registry(unittest.TestCase):
    def test_ms_patient_ceiling_binds_processing_and_secondary_authority(self):
        sources, methods = read_registry()
        m = methods["ms-medicaid-tpl-patient-limit"]
        self.assertEqual(m["lean_date_arguments"], ["processing"])
        eligible = select(m, sources, {"processing": "2021-02-01"}, "2026-12-09", "reviewer")
        self.assertEqual(eligible["status"], "sources_selected")
        self.assertEqual({s["id"] for s in eligible["basis"]}, {"tpl-ms20", "tpl-cfr20-secondary"})
        self.assertNotEqual(select(m, sources, {"processing": "2021-04-01"}, "2026-12-09", "reviewer")["status"],
                            "sources_selected")
        self.assertNotEqual(select(m, sources, {"processing": "2021-02-01"}, "2021-02-01", "reviewer")["status"],
                            "sources_selected")


@unittest.skipUnless(shutil.which("lake"), "Lean toolchain required")
class Claims(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory()
        cls.entry = Path(cls.fixture.name) / "ThirdPartyTest.lean"
        cls.entry.write_text("import Rules.ThirdPartyCLI\ndef main (args : List String) : IO Unit := runThirdParty args\n")

    @classmethod
    def tearDownClass(cls):
        cls.fixture.cleanup()

    def raw(self, method, day, *fields):
        cmd = ["lake", "env", "lean", "--run", str(self.entry), method, *day.split("-"), *fields]
        proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=True)
        return proc.stdout.strip()

    def test_agency_finding_and_pediatric_nonpayment_through_processing(self):
        def claim(kind, status, unpaid="unknown", day="2025-12-31", start="2025-10-01"):
            return self.raw("medicaid-ffs-third-party", day, kind, "10000", status,
                       "verified-90-day-election", start, unpaid, "yes")
        self.assertIn(".paySchedule 10000", claim("ordinary", "no-probable-liability"))
        self.assertIn(".reviewRecord", claim("ordinary", "unknown"))
        self.assertIn(".reviewRecord", claim("ordinary", "7000", unpaid="yes"))
        self.assertIn(".withinPrimaryWindow", claim("preventive-pediatric", "probable-unresolved", "yes", "2025-12-30"))
        self.assertIn(".payAndSeekRecovery 10000", claim("preventive-pediatric", "probable-unresolved", "yes"))
        for unpaid in ("no", "unknown"):
            self.assertIn(".reviewRecord", claim("preventive-pediatric", "probable-unresolved", unpaid))
        self.assertIn(".reviewRecord", claim("preventive-pediatric", "7000"))
        self.assertIn(".reviewRecord", claim("ordinary", "7000", day="2026-01-01"))
        self.assertIn(".reviewRecord", claim("ordinary", "7000", start="2026-01-02"))

    def test_unanswered_override_requires_form_filed_after_sixty_days(self):
        def test_form(when, inquiry="2021-01-04", day="2021-02-01"):
            return self.raw("ms-medicaid-tpl-override", day, "2020-12-01", inquiry, "10000", "yes", when, "yes")
        self.assertIn(".eligibleToFileOverride", test_form("no"))
        self.assertIn(".payUnderServicePolicyAndRefer 10000", test_form("2021-02-01"))
        for when in ("yes", "unknown", "2021-01-11", "2021-02-02"):
            self.assertIn(".reviewRecord", test_form(when))
        self.assertIn(".reviewRecord", test_form("2021-01-31", inquiry="2021-02-01"))
        self.assertIn(".reviewRecord", test_form("2021-02-01", day="2021-04-01"))

    def test_unpaid_primary_liability_protects_the_patient(self):
        def limit(cash, liability, share, day="2021-02-01"):
            return self.raw("ms-medicaid-tpl-patient-limit", day, "10000", cash, liability, share, "yes")
        self.assertIn("maximumCollectibleCents := 400", limit("9600", "9600", "500"))
        pending = limit("9600", "10000", "500")
        self.assertIn("maximumCollectibleCents := 0", pending)
        self.assertIn("medicaidIfZeroCostSharing := none", pending)
        settled = limit("9600", "9600", "0")
        self.assertIn("medicaidIfZeroCostSharing := some 400", settled)
        self.assertEqual(limit("9600", "9800", "500"), "none")
        self.assertEqual(limit("9600", "unknown", "500"), "none")
        self.assertEqual(limit("9600", "9600", "500", day="2021-04-01"), "none")

    def test_registry_entry_point_preserves_input_meaning(self):
        proc = subprocess.run([sys.executable, "scripts/payment_review.py", "replay", "ms-medicaid-tpl-patient-limit",
                               "--as-of", "2026-12-09"], cwd=ROOT, text=True, capture_output=True, check=True)
        packet = json.loads(proc.stdout)
        self.assertEqual(packet["status"], "sources_selected")
        outcomes = {case["case"]: case["lean_output"] for case in packet["calculations"]}
        self.assertIn("maximumCollectibleCents := 400", outcomes["remaining four dollars"])
        self.assertIn("medicaidIfZeroCostSharing := some 400", outcomes["zero approved sharing"])


if __name__ == "__main__":
    unittest.main()
