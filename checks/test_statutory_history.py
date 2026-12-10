"""Code sections and editorial amendment notes use distinct time and source fields."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import statutory_history as history


class History(unittest.TestCase):
    def test_quoted_section_does_not_replace_outer_text(self):
        xml = b"""<uscDoc><subchapter identifier="/us/usc/t42/ch7/schXIX">
        <section identifier="/us/usc/t42/s1396a"><num value="1396a"/><notes>
        <note topic="amendments"><p>2022&#8212;Subsec. (a).
        <ref href="/us/pl/117/169/s11404/1">Pub. L. 117-169</ref></p>
        <p>Subsec. (b). An inherited year but no explicit citation.</p></note>
        <note topic="effectiveDateOfAmendment"><p><quotedContent><section>Special
        dates apply to the grant.</section></quotedContent></p></note></notes></section>
        </subchapter><subchapter identifier="/us/usc/t42/ch7/schXX"><section/></subchapter></uscDoc>"""
        rows=[]
        for family, section in history.sections(io.BytesIO(xml)):
            self.assertEqual((family,section.get("identifier")),("Medicaid","/us/usc/t42/s1396a"))
            rows.extend(history.history(section))
        self.assertEqual([x["editorial_year"] for x in rows], [2022,2022,None])
        self.assertEqual(rows[0]["public_laws_referenced"],["117-169"])
        self.assertEqual(rows[1]["public_laws_referenced"],[])
        self.assertIn("dates apply to the grant",rows[2]["text"])

    def test_access_checked_before_any_file_read(self):
        output=io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(history.inventory(Path("/no-files"),"2026-12-08","reviewer"),3)
        self.assertEqual(json.loads(output.getvalue())["status"],"unresolved_at_cutoff")

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"),"Requires the pinned OLRC release")
    def test_exact_public_law_and_paragraphs_in_original_code(self):
        cache=Path(os.environ["PAYMENT_EVIDENCE_DIR"])
        out=io.StringIO()
        with redirect_stdout(out):
            history.inventory(cache,"2026-12-09","reviewer",section="1395w-114",law="119-75",year=2026,kind="amendment",details=True)
        rows=[json.loads(l) for l in out.getvalue().splitlines()]
        self.assertEqual(len(rows),2)
        self.assertEqual({r["references"][0]["target"] for r in rows},{"/us/pl/119/75/s6219/1","/us/pl/119/75/s6219/2"})
        self.assertTrue(all(r["service_applicability"]=="unassessed" for r in rows))

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"),"Requires both pinned OLRC releases")
    def test_cross_release_amendment_and_enactment(self):
        cache=Path(os.environ["PAYMENT_EVIDENCE_DIR"])
        self.assertEqual(history.compare(Path("/no-files"),"2026-12-08","reviewer",None,None)["status"],"unresolved_at_cutoff")
        data=history.compare(cache,"2026-12-09","reviewer",None,None)
        self.assertEqual((data["earlier_sections"],data["later_sections"]), (200,200))
        self.assertEqual([r["section_id"] for r in data["changes"]],["/us/usc/t42/s1395m"])
        self.assertEqual(data["changes"][0]["explicit_law_references_added"],["119-140"])

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"),"Requires the pinned OLRC release")
    def test_all_enactment_references_including_notes_and_quoted_content(self):
        data=history.law_coverage(Path(os.environ["PAYMENT_EVIDENCE_DIR"]),"2026-12-09","reviewer","119-154",None,False)
        self.assertEqual((data["numbered_public_law_references"],data["dated_act_and_chapter_references"]),(308,9))
        self.assertEqual(data["references_with_verified_govinfo_enactment"],317)
        self.assertEqual(data["references_without_archived_enactment"],[])
