"""Report the unit and scope of coverage alongside temporally gated claim evidence."""
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_gap_audit import source_coverage


class SourceCoverageAudit(unittest.TestCase):
    def test_distinguishes_section_links_directory_entries_and_operational_files(self):
        rows = [
            dict(kind="indexed-section", id="SSA § 1902", layer="statutes", status="partially-modeled", scoped_methods=["example"]),
            dict(kind="indexed-section", id="42 CFR 400.200", layer="federal-rules", status="indexed-only", scoped_methods=[]),
            dict(kind="directory-record", layer="state-materials", status="directory-only", collection="amendments", jurisdiction="Texas"),
            dict(kind="legacy-file", layer="operational", status="manifested-file", id="claims/chapter"),
        ]
        with patch("payment_gap_audit.catalog", return_value=rows):
            summary = source_coverage()
            details = source_coverage(details=True)
        self.assertFalse(summary["complete_coverage_established"])
        self.assertEqual(summary["basis"], "present_checkout")
        self.assertEqual(sum(r["records"] for r in summary["counts"]), 4)
        self.assertNotIn("federal_sections", summary)
        self.assertEqual(details["federal_sections"], rows[:2])
        self.assertEqual(details["jurisdictions"][0]["amendment_listings"], 1)
        self.assertEqual(details["jurisdictions"][0]["state_specific_methods"], [])
        self.assertEqual(details["operational_manifest"], [rows[-1]])
        digest = hashlib.sha256(b"".join(json.dumps(row, sort_keys=True, separators=(",", ":")).encode() + b"\n" for row in rows))
        self.assertEqual(summary["catalog_sha256"], digest.hexdigest())
        self.assertEqual(details["catalog_sha256"], summary["catalog_sha256"])
