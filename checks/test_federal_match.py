"""Verify all executable FY 2025 rate rows against the hash-pinned HHS table."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]


class PublishedFederalRates(unittest.TestCase):
    def test_all_56_jurisdictions_match_hhs_table_one(self):
        metadata = json.loads((ROOT / 'docs/payment-models/federal-match.json').read_text())
        annual = next(s for s in metadata['sources'] if s['id'] == 'hhs-fmap-table-fy2025')
        cache = Path(os.environ.get('PAYMENT_EVIDENCE_CACHE', ROOT.parent / 'payment-evidence'))
        file = cache / annual['sha256']
        if not file.is_file() or not shutil.which('pdftotext'):
            self.skipTest('Fetch the annual PDF with payment_evidence.py and install pdftotext')
        self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(), annual['sha256'])
        official = subprocess.check_output(['pdftotext', '-raw', str(file), '-'], text=True)
        rows = re.findall(r'^([A-Za-z][A-Za-z .\-]*?)(?:\s*\*+)?\s*\.{2,}\s+(\d+\.\d{2})\s+\d+\.\d{2}', official, re.M)
        authoritative = {name.strip(): int(rate.replace('.', '')) for name, rate in rows}
        lean = (ROOT / 'Rules/FederalMatch.lean').read_text()
        implementation = re.findall(r'\("([A-Z]{2})", "([^"]+)", (\d+)\)', lean)
        self.assertEqual(len(implementation), 56)
        self.assertEqual(len({code for code, _, _ in implementation}), 56)
        self.assertEqual(len(authoritative), 56)
        self.assertEqual({name: int(rate) for _, name, rate in implementation}, authoritative)


if __name__ == '__main__':
    unittest.main()
