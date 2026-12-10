"""Evidence for the Texas counselor crossover exception and its independent time axes."""
import html
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_evidence import verify
from payment_review import corroboration, read_registry, select

CACHE = Path(os.environ.get("PAYMENT_EVIDENCE_CACHE", ROOT.parent / "payment-evidence"))
METHOD = "tx-qmb-part-b-crossover"
NOTES = "tx-tmppm-changelog-2024"
ADOPTION = "tx-tac-3541143-adoption"


class TexasCounselorAuthority(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources, methods = read_registry()
        cls.method = methods[METHOD]

    def available(self, cutoff, audience):
        packet = corroboration(self.method, self.sources, cutoff, audience)
        return {r["id"]: r for r in packet["available_validation_sources"]}

    def test_public_rule_publication_precedes_effect_and_reviewer_capture(self):
        self.assertNotIn(ADOPTION, self.available("2012-06-21", "public"))
        self.assertIn(ADOPTION, self.available("2012-06-22", "public"))
        self.assertEqual(self.sources[ADOPTION]["effective_from"], "2012-07-01")
        self.assertNotIn(ADOPTION, self.available("2012-07-01", "reviewer"))
        self.assertNotIn(NOTES, self.available("2026-12-08", "reviewer"))
        self.assertIn(NOTES, self.available("2026-12-09", "reviewer"))

    def test_manual_revision_and_enrollment_never_supply_exception_start(self):
        facts = self.available("2026-12-09", "reviewer")[NOTES]["reported_history"]
        self.assertEqual(facts["comparison_edition_without_change"], "2024-02")
        self.assertEqual(facts["first_examined_edition_with_change"], "2024-03")
        self.assertIsNone(facts["provider_specific_authorizing_instrument"])
        self.assertIsNone(facts["exception_service_effective_from"])
        self.assertIsNone(facts["first_production_claim_date"])
        for key in (NOTES, "tx-tmppm-202402-crossover", "tx-tmppm-202403-crossover",
                    "tx-bh-202402-crossover", "tx-bh-202403-crossover", "tx-tmhp-20240221-enrollment"):
            with self.subTest(source=key):
                self.assertIsNone(self.sources[key]["effective_from"])
        march = select(self.method, self.sources, {"service": "2024-03-01"}, "2026-12-09")
        self.assertEqual(march["status"], "unresolved")

    def checked_file(self, key):
        digest = self.sources[key]["sha256"]
        path = CACHE / digest
        if not path.is_file():
            self.skipTest(f"Requires the archived source {key}")
        verify(path, digest)
        return path

    def page(self, key, number, layout="-layout"):
        if not shutil.which("pdftotext"):
            self.skipTest("Requires Poppler for the signed and published page text")
        raw = subprocess.check_output(["pdftotext", layout, "-f", str(number), "-l", str(number),
                                       str(self.checked_file(key)), "-"], text=True)
        return " ".join(raw.casefold().split())

    def test_reimbursement_and_behavioral_handbooks_changed_in_march(self):
        for month, revised in (("202402", False), ("202403", True)):
            with self.subTest(edition=month):
                page = self.page(f"tx-tmppm-{month}-crossover", 12)
                clause = page.split("2.7.5.1 ", 1)[1].split("2.7.5.2 ", 1)[0]
                self.assertIn("full amount", clause)
                self.assertIn("licensed clinical social workers", clause)
                for label in ("licensed marriage and family therapists", "licensed professional counselors"):
                    self.assertEqual(label in clause, revised)
                for number in (42, 43):
                    page = self.page(f"tx-bh-{month}-crossover", number)
                    note = page.split("texas medicaid may reimburse the full amount", 1)[1].split("providers.", 1)[0]
                    self.assertIn("lcsw", note)
                    self.assertEqual("lmft" in note, revised)
                    self.assertEqual("lpc" in note, revised)

    def test_release_note_points_to_the_revised_reimbursement_chapter(self):
        text = self.checked_file(NOTES).read_text(encoding="utf-8")
        tables = [t for t in re.findall(r"<table\b.*?</table>", text, re.S)
                  if "March 2024 TMPPM Release Notes" in t]
        self.assertEqual(len(tables), 1)
        rows = [r for r in re.findall(r"<tr\b.*?</tr>", tables[0], re.S) if "Added LMFTs and LPCs" in r]
        self.assertEqual(len(rows), 1)
        row = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", rows[0])).split())
        self.assertIn("Added LMFTs and LPCs to section 2.7.5.1.", row)
        self.assertEqual(re.findall(r'href="([^"]+)"', rows[0]), [self.sources["tx-tmppm-202403-crossover"]["url"]])

    def test_adoption_names_the_approval_and_effective_date_conditions(self):
        explanation = self.page(ADOPTION, 102, "-raw")
        self.assertIn("request and receive approval", explanation)
        self.assertIn("coincide with the effective date of the state plan amendment", explanation)
        filing = self.page(ADOPTION, 103, "-raw").split("trd-201202863", 1)[1]
        self.assertIn("effective date: july 1, 2012", filing.split("proposal publication date", 1)[0])


if __name__ == "__main__":
    unittest.main()
