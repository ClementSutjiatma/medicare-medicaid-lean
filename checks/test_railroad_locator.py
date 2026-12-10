"""Reproduce the historical Railroad Act page discrepancy in a Medicare editorial note."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from federal_corpus import available, tag, text_of
from statutory_history import verified_sections

CACHE_DIR = os.getenv("PAYMENT_EVIDENCE_DIR") or os.getenv("PAYMENT_EVIDENCE_CACHE")
RAIL_ACT = "/us/act/1935-08-29/ch812"
MODERN = ("olrc-usc42-119-118", "olrc-usc42-119-154")


class RailroadCitation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.collections = {s["id"]: s for s in json.loads((ROOT / "docs/source-collections.json").read_text())}
        cls.enactments = {r["reference"]: r for r in json.loads((ROOT / "docs/statutory-source-archive.json").read_text())["records"]}

    def verified(self, record):
        path = Path(CACHE_DIR) / record["sha256"]
        with path.open("rb") as f:
            self.assertEqual(hashlib.file_digest(f, "sha256").hexdigest(), record["sha256"])
        return path

    def pdf_page(self, asset, page):
        text = subprocess.check_output(["pdftotext", "-raw", "-f", str(page), "-l", str(page),
                                        str(self.verified(asset)), "-"], text=True)
        return " ".join(text.split())

    def test_edition_currency_and_reviewer_access_are_independent(self):
        a = self.collections["loc-usc1970-sup5-title42-ch7"]
        b = self.collections["loc-usc1976-title42-ch7"]
        self.assertEqual((a["edition_current_through"], b["edition_current_through"]), ("1976-01-18", "1977-01-03"))
        for audience in ("public", "reviewer"):
            self.assertFalse(available([a, b], "2026-12-08", audience))
            self.assertTrue(available([a, b], "2026-12-09", audience))
        self.assertEqual([self.collections[k]["current_through_date"] for k in MODERN], ["2026-09-30", "2026-12-02"])

    @unittest.skipUnless(CACHE_DIR, "requires pinned OLRC and enactment evidence")
    def test_both_olrc_editions_link_dated_chapter_but_wrong_page(self):
        for key in MODERN:
            with self.subTest(release=key):
                release = self.collections[key]
                for _, section in verified_sections(Path(CACHE_DIR), release):
                    if section.get("identifier", "").replace("–", "-") != "/us/usc/t42/s1395i-1":
                        continue
                    notes = [n for n in section.iter() if tag(n) == "note" and n.get("topic") == "referencesInText"]
                    self.assertEqual(len(notes), 1)
                    refs = [(n.get("href"), text_of(n)) for n in notes[0].iter() if tag(n) == "ref"]
                    index = refs.index((RAIL_ACT, "act Aug. 29, 1935, ch. 812"))
                    self.assertEqual(refs[index + 1], ("/us/stat/49/867", "49 Stat. 867"))
                    body = " ".join(text_of(n) for n in section if tag(n) not in ("notes", "sourceCredit"))
                    self.assertIn("Railroad Retirement Act of 1937", body)
                    self.assertNotIn("49 Stat. 867", body)
                    break
                else:
                    self.fail("Missing Medicare appropriations section")

    @unittest.skipUnless(CACHE_DIR and shutil.which("pdftotext"), "requires cached PDFs, MODS and Poppler")
    def test_statutes_at_large_original_page_and_enacted_funding_provision(self):
        original = self.enactments[RAIL_ACT]
        self.assertEqual(original["law_date_in_catalog"], "1935-08-29")
        mods = ET.parse(self.verified(original["metadata"])).getroot()
        self.assertEqual(mods.findtext("{*}identifier[@type='preferred citation']"), "49 Stat. 967")
        ext = next(e for e in mods.findall("{*}extension") if e.find("{*}chapter") is not None)
        self.assertEqual((ext.findtext("{*}chapter"), ext.findtext("{*}granuleDate")), ("812", "1935-08-29"))
        self.assertEqual(ext.find("{*}law").get("number"), "399")
        self.assertEqual(ext.find("{*}statuteAtLarge/{*}pages").get("pages"), "967-974")
        page = self.pdf_page(original["pdf"], 1)
        self.assertRegex(page, r"CHS\. 810-812\. AUGUST 29, 1935\. 967")
        self.assertRegex(page, r"\[CHAPTER 812\.?\]")
        self.assertIn("Railroad Retirement Act of 1935", page)
        other = self.pdf_page(self.collections["govinfo-stat49-p867-image"], 1)
        self.assertRegex(other, r"CHS\. 693-695\. AUGUST 26, 1935\. 867")
        self.assertNotIn("CHAPTER 812", other)
        enacted = self.pdf_page(self.enactments["/us/pl/89/97"]["pdf"], 58)
        self.assertIn("Railroad Retirement Act of 1937", enacted)
        self.assertNotIn("49 Stat. 867", enacted)

    @unittest.skipUnless(CACHE_DIR and shutil.which("pdftotext"), "requires historical Code scans and Poppler")
    def test_historical_printed_notes_and_title_pages(self):
        supplement = self.pdf_page(self.collections["loc-usc1970-sup5-title42-front"], 1)
        edition = self.pdf_page(self.collections["loc-usc1976-title-front"], 1)
        self.assertIn("JANUARY 21, 1971 TO JANUARY 18, 1976", supplement)
        self.assertIn("JANUARY 3, 1977", edition)
        for source, page, cites in [("loc-usc1970-sup5-title42-ch7", 134, "967"), ("loc-usc1976-title42-ch7", 363, "867"),
                                    ("govinfo-usc1998-1395i1", 2, "867"), ("govinfo-usc2000-1395i1", 2, "867")]:
            with self.subTest(source=source):
                text = self.pdf_page(self.collections[source], page)
                self.assertRegex(text, r"(?i)references in text\s+The Railroad Retirement Act of 1937, referred to in "
                                      r".{0,60}?is act Aug\. 29, 1935, ch\. 812, 49 Stat\. " + cites + r"\b")
