"""Exercise CMS edition selection, contractor identity and the limits of a document classification."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mcd_review as mcd


@contextlib.contextmanager
def archive_with(tables):
    buf = io.BytesIO()
    with ZipFile(buf, "w") as archive:
        for name, contents in tables.items():
            archive.writestr(name + ".csv", contents)
    with ZipFile(buf) as archive:
        yield archive


def payment(*fields):
    args = ["lake", "env", "lean", "--run", "PaymentMain.lean", *fields]
    return subprocess.run(args, cwd=ROOT, capture_output=True, check=True, text=True).stdout.strip()


class Release(unittest.TestCase):
    def test_reviewer_and_public_cutoff_before_read(self):
        with tempfile.TemporaryDirectory() as folder:
            for audience in ("reviewer", "public"):
                args = ["mcd_review.py", "article", "52430", "--cache", folder, "--audience", audience,
                        "--as-of", "2026-12-08", "--service", "2026-11-01"]
                with patch.object(sys, "argv", args), patch.object(mcd, "open_release") as archive:
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        self.assertEqual(mcd.main(), 3)
                    archive.assert_not_called()
                    self.assertNotIn("cms_record", json.loads(output.getvalue()))

    def test_composite_join_and_unknowns(self):
        record = dict(article_id="52430", article_version="12", article_type="1")
        refs = ("article_id,article_version,article_type,contractor_id,contractor_type_id,contractor_version\n"
                "52430,12,1,250,8,3\n52430,11,1,200,7,2\n")
        contractors = ("contractor_id,contractor_type_id,contractor_version,contractor_number\n"
                       "250,8,2,99999\n250,8,3,15101\n250,9,3,88888\n200,7,2,77777\n")

        def resolve(refs, contractors):
            with archive_with({"article_x_contractor": refs, "contractor": contractors}) as archive:
                return mcd.contractor_numbers(archive, "article", record)

        self.assertEqual(resolve(refs, contractors), ["15101"])
        self.assertIsNone(resolve(refs, contractors.replace("250,8,3,15101\n", "")))
        self.assertIsNone(resolve(refs, contractors + "250,8,3,15102\n"))
        self.assertIsNone(resolve(refs, contractors.replace("15101", "")))
        self.assertIsNone(resolve(refs.replace("12,1,", "12,6,"), contractors))

    def test_schema_errors_require_review(self):
        for malformed in ("id,id\n1,2\n", "id,version\n1\n", "id,version\n1,2,3\n"):
            with self.subTest(csv=malformed), archive_with({"article": malformed}) as archive:
                with self.assertRaises(ValueError):
                    list(mcd.rows(archive, "article"))


class OfficialSnapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = mcd.read_registry()[0]
        cls.cache = Path(os.environ.get("PAYMENT_EVIDENCE_CACHE", ROOT.parent / "payment-evidence"))

    @contextlib.contextmanager
    def release(self, kind):
        digest = self.sources["mcd-20261129-" + kind]["sha256"]
        path = self.cache / digest
        if not path.exists():
            self.skipTest("Set PAYMENT_EVIDENCE_CACHE to the verified CMS downloads")
        with mcd.open_release(path, digest, mcd.FORMATS[kind][0]) as archive:
            yield archive

    def test_article_subtypes_and_absent_effective_date(self):
        with self.release("article") as release:
            wanted = {"52430", "52369", "54137", "52527", "57143"}
            data = {r["article_id"]: r for r in mcd.rows(release, "article") if r["article_id"] in wanted}
            self.assertEqual(set(data), wanted)
            expected = {"52430": ("12", "Article"), "52369": ("17", "Billing and Coding"),
                        "54137": ("2", "Response to Comments"), "52527": ("95", "SAD Exclusion Article")}
            for number, (version, article_type) in expected.items():
                r = data[number]
                self.assertEqual(r["article_version"], version)
                self.assertEqual(mcd.article_type_label(release, r["article_type"]), article_type)
            r = data["52430"]
            contractors = mcd.contractor_numbers(release, "article", r)
            self.assertEqual(contractors, ["15101", "15102", "15201", "15202"])
            self.assertEqual(mcd.describe("article", r, contractors, "15101")[1]["jurisdiction"], "match")
            self.assertEqual(mcd.describe("article", r, contractors, "00000")[1]["jurisdiction"], "mismatch")
            self.assertEqual(mcd.describe("article", r, contractors, None)[1]["jurisdiction"], "unknown")
            self.assertEqual(mcd.describe("article", data["54137"], None, None)[1]["edition_start"], "unknown")
            self.assertEqual(mcd.describe("article", data["57143"], None, None)[1]["final_status"], "proposal")

    def test_lcd_revisions_retirement_and_proposal(self):
        with self.release("lcd") as release:
            wanted = {"33252", "33417", "39122"}
            data = {r["lcd_id"]: r for r in mcd.rows(release, "lcd") if r["lcd_id"] in wanted}
            self.assertEqual(set(data), wanted)
            active = data["33252"]
            self.assertEqual(active["lcd_version"], "29")
            edition, fields = mcd.describe("lcd", active, mcd.contractor_numbers(release, "lcd", active), "09101")
            self.assertEqual((fields["edition_start"], fields["jurisdiction"]), ("2020-07-01", "match"))
            self.assertIn("ver=29", edition["url"])
            retired, end = mcd.describe("lcd", data["33417"], None, None)
            self.assertEqual(end["boundary"], "2026-09-26")
            self.assertEqual(retired["end_fields"]["date_retired"], "2026-09-27")
            self.assertEqual(mcd.describe("lcd", data["39122"], None, None)[1]["final_status"], "proposal")

    def test_national_flags_are_not_patient_determinations(self):
        with self.release("ncd") as release:
            records = {r["NCD_id"]: r for r in mcd.rows(release, "ncd_trkg") if r["NCD_id"] in {"11", "373", "20"}}
            self.assertEqual(set(records), {"11", "373", "20"})
            general, level = mcd.describe("ncd", records["11"], None, None)
            exception, exlevel = mcd.describe("ncd", records["373"], None, None)
            self.assertEqual((general["manual_section"], level["coverage_level"]), ("30.3", "3"))
            self.assertEqual((exception["manual_section"], exlevel["coverage_level"]), ("30.3.3", "1"))
            self.assertEqual(exception["implementation"], "2020-06-24")
            self.assertEqual(exlevel["edition_start"], "2020-01-21")
            self.assertEqual(mcd.describe("ncd", records["20"], None, None)[0]["termination_first_inactive"],
                             "2021-01-01")

    def test_explicit_wrong_version_is_not_substituted(self):
        with self.release("ncd"):
            pass
        args = ["mcd_review.py", "ncd", "373", "--version", "99", "--cache", str(self.cache),
                "--as-of", "2026-12-09", "--service", "2026-11-01"]
        with patch.object(sys, "argv", args), patch.object(mcd.subprocess, "check_output") as calculate:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(mcd.main(), 3)
            calculate.assert_not_called()
            self.assertEqual(json.loads(output.getvalue())["edition_selection"], "missing_or_ambiguous_in_this_release")


@unittest.skipUnless(shutil.which("lake"), "Lean toolchain required")
class NationalTreatment(unittest.TestCase):
    def acupuncture(self, start, annual, initial, additional, course, response, service="2026-11-01"):
        return payment("medicare-acupuncture-national", *service.split("-"), start, "12", "no", "no", "no",
                       "physician", "yes", "unknown", "unknown", "unknown", str(annual), str(initial),
                       str(additional), course, response)

    def test_annual_and_initial_counts_and_future_dates(self):
        self.assertTrue(self.acupuncture("2026-11-02", 12, 12, 0, "additional", "improving").endswith(".review"))
        self.assertTrue(self.acupuncture("2026-10-01", 0, 12, 0, "additional", "improving").endswith(".review"))
        self.assertTrue(self.acupuncture("2026-10-31", 0, 0, 0, "initial", "first-assessment").endswith(".review"))
        self.assertTrue(self.acupuncture("2026-11-01", 0, 0, 0, "initial", "first-assessment")
                        .endswith(".coveredByNationalException"))
        self.assertTrue(self.acupuncture("2025-12-01", 0, 12, 0, "additional", "improving", "2026-01-15")
                        .endswith(".coveredByNationalException"))

    def test_article_classification_proposal_and_ncd_termination(self):
        self.assertTrue(payment("medicare-mcd-article-edition", "2026", "11", "01", "2025-12-04",
                                "open", "final", "match", "0").endswith(".localArticle"))
        self.assertTrue(payment("medicare-mcd-lcd-edition", "2026", "11", "01", "unknown",
                                "unknown", "proposal", "match", "0").endswith(".proposalOnly"))
        self.assertTrue(payment("medicare-mcd-ncd-edition", "2021", "01", "01", "2000-01-01",
                                "2021-01-01", "final", "national", "3").endswith(".outsideEdition"))


if __name__ == "__main__":
    unittest.main()
