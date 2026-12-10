"""Regression checks for the dated CMS amendment directory versus the controlling letters."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import spa_date_audit as audit

EVIDENCE = json.loads((ROOT / "docs/spa-date-evidence.json").read_text())
CACHE = Path(os.environ.get("PAYMENT_EVIDENCE_CACHE", ROOT.parent / "payment-evidence"))


class Audit(unittest.TestCase):
    def test_inventory_preserves_labels_and_separates_missing(self):
        path = ROOT / EVIDENCE["snapshot"]["path"]
        raw = audit.checked(path, EVIDENCE["snapshot"]["sha256"])
        n, flagged, missing = audit.classify_rows(raw.decode())
        self.assertEqual(n, 16808)
        self.assertEqual({i: r["effective"] for i, r in flagged.items()},
                         {"110186": "January 1, 0021", "129061": "July 1, 0221",
                          "149196": "March 11, 0021", "171431": "October 20, 0024"})
        self.assertEqual(len(missing), 14)
        self.assertEqual({r["raw_effective"] for r in missing}, {"No Effective Date"})

    def test_cutoff_checks_before_dereferencing_csv_or_cache(self):
        for audience in ("public", "reviewer"):
            with patch.object(audit, "checked", side_effect=AssertionError("Read an unavailable edition")):
                self.assertEqual(audit.audit(Path("absent"), "2026-12-08", audience)["status"], "access_unestablished")

    def test_wrong_bytes_are_rejected(self):
        with tempfile.TemporaryDirectory() as target:
            path = Path(target) / "source.pdf"
            path.write_bytes(b"a different edition")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                audit.checked(path, hashlib.sha256(b"original edition").hexdigest())

    @unittest.skipUnless(shutil.which("pdftotext") and all((CACHE / r[key]["sha256"]).is_file()
                         for r in EVIDENCE["editions"] for key in ("approval", "listing")),
                         "The eight pinned validation objects and Poppler are required")
    def test_official_directory_and_signed_letter_are_independently_read(self):
        packet = audit.audit(CACHE, "2026-12-09", "reviewer")
        cases = {r["node"]: r for r in packet["confirmed_discrepancies"]}
        self.assertEqual({k: (r["cms_listing_effective"], r["approval_letter_effective"]) for k, r in cases.items()},
                         {"110186": ("0021-01-01", "2021-01-01"), "129061": ("0221-07-01", "2021-07-01"),
                          "149196": ("0021-03-11", "2021-03-11"), "171431": ("0024-10-20", "2024-10-20")})
        self.assertEqual(cases["110186"]["approved_transmittal"], "WV-21-0008-A")
        self.assertTrue(all(r["first_metadata_error_date"] is None and not r["individual_claim_identified"] for r in cases.values()))


if __name__ == "__main__":
    unittest.main()
