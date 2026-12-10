"""Structural records are traceable, edition-specific and withheld before access."""
from argparse import Namespace
from contextlib import redirect_stdout
from datetime import date
import hashlib
import io
import os
import subprocess
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import federal_corpus as fc


class Corpus(unittest.TestCase):
    def setUp(self):
        # The walk tests build trees directly, so they also run on hosts with broken Expat.
        self.child = lambda parent, tag, text: self.element(parent, tag, text)

    @staticmethod
    def element(parent, tag, text):
        e = ET.SubElement(parent, tag)
        e.text = text
        return e

    def test_duplicate_and_unlabeled_act_nodes(self):
        root = ET.Element("statuteCompilation")
        title = ET.SubElement(root, "title", identifier="title")
        sec = ET.SubElement(title, "section", identifier="s")
        ET.SubElement(sec, "num", value="1902")
        for value in ["one", "two"]:
            sub = ET.SubElement(sec, "subsection", identifier="repeat")
            ET.SubElement(sub, "num", value="a")
            self.child(sub, "content", value)
        ET.SubElement(sec, "paragraph")
        rows = list(fc.walk_act(root, "/statuteCompilation[1]"))
        duplicate = [(fc.text_of(node), row["path"]) for node, row in rows if row["identifier"] == "repeat"]
        self.assertEqual(len(duplicate), 2)
        self.assertNotEqual(duplicate[0], duplicate[1])
        self.assertEqual(rows[-1][1]["label"], None)
        self.assertEqual(fc.citation_key("SSA § 1860D–02"), "SSA § 1860D-2")

    def test_cfr_part_material_reserved_and_repeated_labels(self):
        root = ET.Element("CFRDOC")
        part = ET.SubElement(root, "PART")
        self.child(part, "HD", "PART 447—PAYMENTS")
        self.child(part, "P", "Outside the section.")
        sec = ET.SubElement(part, "SECTION")
        self.child(sec, "SECTNO", "§ 447.56")
        self.child(sec, "P", "(a) First")
        self.child(sec, "P", "(a) Second")
        self.child(sec, "FP", "")
        reserved = ET.SubElement(root, "PART")
        self.child(reserved, "RESERVED", "PART 429 [RESERVED]")
        later = ET.SubElement(root, "PART")
        self.child(later, "HD", "PART 457—OTHER")
        self.child(later, "P", "beyond scope")
        records = [r for _,r in fc.walk_cfr(root, "/CFRDOC[1]")]
        self.assertEqual([r["part"] for r in records if r["kind"] == "part"], [447,429])
        self.assertEqual(len({r["path"] for r in records if r["label"] == "(a)"}), 2)
        self.assertEqual(sum(r["section"] is None and r["kind"] == "paragraph-text" for r in records), 1)
        self.assertTrue(any(r["xml_tag"] == "FP" and r["label"] is None for r in records))

    def test_cutoff_before_cache_and_tampered_bytes(self):
        args = Namespace(source=None, as_of="1900-01-01", audience="reviewer", cache=Path("/no-cache"))
        with patch.object(fc, "verified_xml", side_effect=AssertionError("opened source")), redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(fc.inventory(args), 3)
            self.assertNotIn("sha256", buf.getvalue())
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"edition"
            f.write_bytes(b"<ed/>")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                fc.verified_xml(f, "0"*64)


class ExactCases(unittest.TestCase):
    def test_identity_includes_section_and_text(self):
        record={"section":"42 CFR 447.26","path":"/section/P[15]"}
        link={"section":"42 CFR 447.26","text_sha256":fc.sha("One clause"),"method":"example",
              "case":"one scenario","lean":"Rules.Example.example","scope":"One selected condition.",
              "reviewed_on":"2026-12-09"}
        self.assertEqual(fc.checked_links([link],record,"One clause")[0]["case"],"one scenario")
        for wrong in [link | {"text_sha256":fc.sha("Another clause")},link | {"section":"42 CFR 447.25"}]:
            with self.assertRaisesRegex(ValueError,"text or section"):
                fc.checked_links([wrong],record,"One clause")
        self.assertEqual(fc.checked_links([],record,"One clause"),[])

    def test_an_earlier_public_edition_does_not_backdate_the_projects_mapping(self):
        source=next(s for s in json.loads((fc.ROOT/"docs/source-collections.json").read_text())
                    if s["id"]=="govinfo-ssa-19")
        self.assertEqual(dict(fc.node_links([source],"2026-12-08")),{})
        visible=fc.node_links([source],"2026-12-09")[source["id"]]
        self.assertEqual(sum(any(r["method"]=="ia-medicaid-qmb-99213" for r in links)
                             for links in visible.values()),2)

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"),"Requires verified GovInfo XML")
    def test_sibling_and_ancestor_links_remain_independent(self):
        args=[sys.executable,str(fc.ROOT/"scripts/federal_corpus.py"),"--cache",os.environ["PAYMENT_EVIDENCE_DIR"],
              "--source","govinfo-ssa-19","--as-of","2026-12-09","--section","SSA § 1902","--node-status","scoped-case-linked"]
        result=[json.loads(line) for line in subprocess.check_output(args,text=True).splitlines()]
        result = [r for r in result if any(link["method"] == "ia-medicaid-qmb-99213" for link in r["exact_node_links"])]
        self.assertEqual({r["label"] for r in result},{"(n)(2)","(n)(3)(B)"})
        self.assertTrue(all(r["section"]=="SSA § 1902" and r["event_applicability"]=="unassessed" for r in result))
        for r in result:
            self.assertEqual(r["exact_node_links"][0]["method"],"ia-medicaid-qmb-99213")
