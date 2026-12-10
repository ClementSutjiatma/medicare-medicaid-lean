import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cfr_citations as cfr


class CitationParsing(unittest.TestCase):
    def test_each_printed_pair_keeps_its_own_date(self):
        node = ET.fromstring("<CITA>[49 FR 15,030, Mar. 18, 2014, as amended at 82 FR 1234]</CITA>")
        rows = list(cfr.occurrences(node, "412.101"))
        self.assertEqual([(x["volume"],x["page"],x["printed_date"]) for x in rows],
                         [(49,15030,"2014-03-18"), (82,1234,None)])

    def test_cutoff_precedes_cache_and_findings(self):
        with tempfile.TemporaryDirectory() as empty:
            for audience in ("reviewer", "public"):
                run = subprocess.run([sys.executable, str(ROOT/"scripts/cfr_citations.py"),
                    "--as-of","2026-12-08","--audience",audience,"--section","414.610",
                    "--edition-cache",empty,"--catalog-cache",empty,"--check-pages"],
                    capture_output=True, text=True)
                self.assertEqual(run.returncode, 3)
                self.assertEqual(set(json.loads(run.stdout)), {"status","as_of","audience"})


@unittest.skipUnless(os.environ.get("CFR_EVIDENCE_DIR") and os.environ.get("FR_CATALOG_CACHE"),
                     "Set CFR_EVIDENCE_DIR and FR_CATALOG_CACHE for original-source checks")
class FederalRegisterSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        m = json.loads(cfr.MANIFEST.read_text())
        e = next(s for s in json.loads(cfr.EDITIONS.read_text()) if s["id"] == m["edition_source_id"])
        cls.report = cfr.audit(e,m,Path(os.environ["CFR_EVIDENCE_DIR"]),Path(os.environ["FR_CATALOG_CACHE"]),check_pages=True)

    def test_complete_resolver_and_catalog_replay(self):
        r = self.report
        self.assertEqual((r["coordinates"],r["sections"],r["verified_catalog_records"]),(2442,2389,946))
        self.assertEqual(r["resolver_outcomes"],{"pdf_target":2433,"http_400":5,"no_content_target":4})
        self.assertEqual((r["dated_occurrences"],r["issue_date_difference_occurrences"],r["distinct_date_differences"]),
                         (7620,55,35))

    def test_valid_issue_routes_and_wrong_but_live_pdf(self):
        r = self.report
        recovered = {tuple(c["cited"]) for c in r["reviewed_cases"] if c["finding"] == "verified_issue_route"}
        unresolved = {tuple(x[k] for k in ("volume","page")) for x in r["without_direct_pdf"]}
        self.assertEqual(recovered,{(59,682),(59,1658),(59,1672),(59,1674)})
        self.assertTrue(recovered < unresolved)
        example = next(c for c in r["reviewed_cases"] if c["cited"] == [68,67693])
        self.assertEqual(example["sections"],["414.605","414.610"])
        self.assertEqual(example["printed_page"],67963)
        self.assertEqual(example["cited_document"]["original"],"ambulance-coordinate")
        self.assertTrue(r["original_pages_checked_this_run"])
