import csv
import hashlib
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ApprovalDocumentLinks(unittest.TestCase):
    def test_checked_index_matches_captured_cms_targets(self):
        snapshot = json.loads((ROOT / "docs/cms-spa-dashboard-links.json").read_text())
        index = ROOT / "docs/amendments.csv"
        self.assertEqual(hashlib.sha256(index.read_bytes()).hexdigest(), snapshot["index_sha256"])
        with index.open() as stream:
            candidates = {r["node"]: r for r in csv.DictReader(stream)
                          if re.search(r"1915c\S*json", r["linked_documents"], re.I)}
        rows = snapshot["rows"]
        self.assertEqual({r["node"] for r in rows}, candidates.keys())
        for row in rows:
            with self.subTest(node=row["node"]):
                self.assertTrue(row["linked_under_approval_heading"])
                self.assertEqual(candidates[row["node"]]["linked_documents"], row["target_url"])
                raw = snapshot["original_payloads"][row["target_sha256"]].encode("utf-8")
                self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (row["target_bytes"], row["target_sha256"]))
                self.assertEqual(len(json.loads(raw)), row["row_count"])
        self.assertEqual((len(rows), len(set(r["jurisdiction"] for r in rows)), len(snapshot["original_payloads"])), (18, 10, 9))
