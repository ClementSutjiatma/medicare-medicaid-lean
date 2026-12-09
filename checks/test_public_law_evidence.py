import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from public_law_evidence import catalog, verify_identity


class PublicLawEvidence(unittest.TestCase):
    def test_act_date_is_distinct_from_source_observation(self):
        sources={r["reference"]:r for r in catalog()}
        founding=sources["/us/pl/89/97"]
        self.assertEqual(founding["law_date_in_catalog"],"1965-07-30")
        self.assertEqual(founding["reviewer_by"],"2026-12-09")
        self.assertNotIn("effective_from",founding)
        self.assertEqual(sources["/us/act/1935-08-14/ch531"]["catalog_date_field"],"granuleDate")

    def test_rejects_a_different_act_on_same_day(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);(base/"pdf").write_bytes(b"%PDF-mock");(base/"mods").write_text("<mods><granuleDate>1938-06-25</granuleDate><chapter>675</chapter></mods>")
            row={"pdf":{"sha256":"pdf"},"metadata":{"sha256":"mods"},"reference":"/us/act/1938-06-25/ch676",
                 "law_date_in_catalog":"1938-06-25","catalog_date_field":"granuleDate"}
            with self.assertRaisesRegex(ValueError,"chapter"):
                verify_identity(row,base)

    def test_parent_volume_cannot_replace_an_individual_law(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "pdf").write_bytes(b"%PDF-test")
            (base / "mods").write_text('<mods><identifier>Public Law 89-97</identifier>'
                '<relatedItem><location><url displayLabel="PDF rendition" access="raw object">volume.pdf</url>'
                '</location></relatedItem></mods>')
            row = {"reference":"/us/pl/89/97","pdf":{"sha256":"pdf","url":"volume.pdf"},
                   "metadata":{"sha256":"mods"}}
            with self.assertRaisesRegex(ValueError, "rendition"):
                verify_identity(row, base)

    @unittest.skipUnless(os.environ.get("STATUTORY_EVIDENCE_DIR"),"Requires original GovInfo PDFs and MODS")
    def test_all_pdf_and_metadata_identities(self):
        for row in catalog():
            verify_identity(row,Path(os.environ["STATUTORY_EVIDENCE_DIR"]))
