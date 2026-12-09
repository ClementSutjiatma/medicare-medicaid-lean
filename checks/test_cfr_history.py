import io
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import cfr_history as cfr


class AnnualHistory(unittest.TestCase):
    def test_nested_parts_and_repeated_labels_keep_their_sources(self):
        data=b"<PART><SECTION><SECTNO>400.1</SECTNO><P>A</P></SECTION><PART><SECTION><SECTNO>400.1</SECTNO><P>Link to a later amendment</P></SECTION></PART><SECTION><SECTNO>500.5</SECTNO><P>Outside</P></SECTION></PART>"
        src={"kind":"annual_zip","id":"a","sha256":"a"*64,"url":"https://www.govinfo.gov/"}
        records=list(cfr.xml_sections(io.BytesIO(data),src,"volume.xml",set(),None))
        self.assertEqual([r["section"] for r in records],["400.1","400.1"])
        self.assertNotEqual(records[0]["text_sha256"],records[1]["text_sha256"])
        self.assertEqual(list(cfr.xml_sections(io.BytesIO(data),src,"volume.xml",{400},None)),[])

    def test_comparison_never_assigns_an_effective_date(self):
        a={"fingerprints":{"xml":["a"]}}
        b={"fingerprints":{"html":["b"]}}
        self.assertEqual(cfr.change(a,b),"different_source_representation")
        self.assertEqual(cfr.change(a,{"fingerprints":{}}),"missing_in_one_or_both_editions")
        self.assertEqual(cfr.change(a,a),"same_normalized_printed_text")
        self.assertEqual(cfr.change(a,{"fingerprints":{"xml":["b"]}}),"printed_text_changed")

    @unittest.skipUnless(os.environ.get("CFR_EVIDENCE_DIR"),"requires the archived annual CFR and supplements")
    def test_archived_granules_fill_volume_gaps(self):
        cache=Path(os.environ["CFR_EVIDENCE_DIR"])
        sources=json.loads(cfr.MANIFEST.read_text())
        for year,section,kind in [(1997,"447.15","part_xml"),(2007,"414.610","part_html"),(2009,"413.65","part_xml")]:
            selected=[s for s in sources if s["edition_year"]==year]
            rows=list(cfr.annual_records(cache,selected,section))
            self.assertTrue(rows,(year,section))
            expected=next(s for s in selected if s["kind"]==kind and s["part"]==int(section.split(".")[0]))
            self.assertTrue(all(r["source_sha256"]==expected["sha256"] for r in rows))
            self.assertFalse(cfr.available([expected],"2026-12-08","reviewer"))
