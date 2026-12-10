from datetime import datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dsh_hospital_index as dsh


def zipped(members):
    out = io.BytesIO()
    with ZipFile(out, "w") as book:
        for name, raw in members.items():
            book.writestr(name, raw)
    return out.getvalue()


class HospitalIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(dsh.CENSUS.read_text())
        cls.years = {r["state_plan_rate_year"]: r for r in cls.data["annual"]}
        cls.sources = json.loads(dsh.SOURCES.read_text())

    def test_link_labels_and_dates_remain_independent(self):
        self.assertEqual(len(self.sources["sources"]), 18)
        for source in self.sources["sources"]:
            acquired = datetime.fromisoformat(source["reviewer_acquired_at_utc"])
            observed = acquired.astimezone(ZoneInfo(self.sources["capture_timezone"])).date().isoformat()
            self.assertEqual(observed, source["reviewer_local_date"])
            self.assertEqual(source["exact_edition_public_by"], observed)
            self.assertEqual(source["file"].split(".")[0], source["sha256"])
            self.assertIsNone(source["rule_effective_from"])
            self.assertIsNone(source["rule_effective_until"])
        self.assertEqual(self.sources["catalog_dataset"]["modified"][:10], "2019-01-24")

    def test_cutoffs_fail_closed_independently_before_reading_sources(self):
        observed = dsh.cutoff_date("2026-12-09")
        earlier = dsh.cutoff_date("2026-12-08")
        sources = self.sources["sources"]
        dsh.require_access(sources, observed, observed)
        for public, reviewer, blocked in [(earlier, observed, "exact_edition_public_by"),
                                          (observed, earlier, "reviewer_local_date")]:
            with self.assertRaisesRegex(ValueError, blocked):
                dsh.build(self.sources, Path("/no-source-reads-at-this-cutoff"), public, reviewer)
        synthetic = [{"id": "x", "exact_edition_public_by": "2020-01-01", "reviewer_local_date": "2026-12-09"}]
        dsh.require_access(synthetic, earlier, observed)
        with self.assertRaisesRegex(ValueError, "reviewer_local_date"):
            dsh.require_access(synthetic, observed, earlier)
        synthetic[0]["exact_edition_public_by"] = None
        with self.assertRaisesRegex(ValueError, "exact_edition_public_by"):
            dsh.require_access(synthetic, observed, observed)
        with self.assertRaises(ValueError):
            dsh.cutoff_date("20261209")

    def test_all_annual_sources_and_jurisdictions(self):
        self.assertEqual(set(self.years), set(range(2005, 2020)))
        absent_extra = {2005: {"HI", "TN"}, 2006: {"HI", "TN"}, 2011: {"MN"}, 2014: {"HI"}, 2019: {"MT"}}
        for year, r in self.years.items():
            absent = {"MA"} | absent_extra.get(year, set())
            self.assertEqual(set(r["absent"]), absent)
            self.assertEqual(set(r["present"]), dsh.STATES - absent)
            self.assertEqual(set(r["present"]), {m["state"] for m in r["members"] if m["role"] == "posted_workbook"})
        self.assertEqual(sum(r["posted_workbooks"] for r in self.years.values()), 923)

    def test_nested_duplicates_and_unusual_entries(self):
        r = self.years[2018]
        self.assertEqual((r["posted_workbooks"], r["nested_workbooks"], r["nested_byte_identical_to_posted"]), (61, 61, 59))
        nested = [m for m in r["members"] if m["role"] == "nested_workbook"]
        posted = {m["sha256"] for m in r["members"] if m["role"] == "posted_workbook"}
        self.assertEqual({m["name"] for m in nested if m["sha256"] not in posted},
                         {"MO HOSPITAL PROV # CROSSWALK 2018.xlsx", "IN-2018-DSH Audit Report.xlsx"})
        self.assertNotIn("DE", {m["state"] for m in nested})
        self.assertIn("DE", r["present"])
        backups = [m["name"] for m in self.years[2011]["members"] if m["role"] == "workbook_backup"]
        self.assertEqual(backups, ["SPRY11/AL-11-Annual DSH Report, Orginal Version.xlk"])
        self.assertEqual(sum(m["role"] == "office_lock" for m in self.years[2015]["members"]), 4)

    def test_series_catalog_and_same_hospital_comparison(self):
        c = self.data["catalog_comparison"]
        self.assertEqual(c["rows_by_year_and_state"], [{"year": "2013", "state": "California", "rows": 49}])
        self.assertEqual(c["matched_california_2013_hospital_names"], 49)
        self.assertEqual(c["field_counts"]["Total Eligible Uncompensated Care Costs"], {"same": 26, "different": 23})
        self.assertEqual(c["field_counts"]["Total In-State DSH Payments Received"], {"same": 49})
        self.assertEqual(c["example"]["fields"]["Total Eligible Uncompensated Care Costs"],
                         {"cell": "S11", "workbook_value": "5138144", "csv_value": "-1348809", "comparison": "different"})

    def test_parser_hash_and_year_guards(self):
        page = dsh.AnnualLinks("https://www.medicaid.gov/test/")
        page.feed('<a href="/archive.zip">SPRY <span>2012</span> DSH Reports&nbsp;</a>')
        self.assertEqual(page.links, {2012: ("SPRY 2012 DSH Reports", "https://www.medicaid.gov/archive.zip")})
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            page.feed('<a href="/other.zip">SPRY 2012 DSH Reports</a>')
        book = zipped({"hello": b"test"})
        raw = zipped({"MN-2013-report.xlsx": book, "~$HI-2013.xlsx": b"lock", "archive.zip": zipped({"AL-2013-data.xlsx": book})})
        source = {"id": "t", "state_plan_rate_year": 2013, "sha256": sha256(raw).hexdigest(), "bytes": len(raw), "file": "t.zip"}
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / source["file"]).write_bytes(raw)
            actual = dsh.annual_report(source, dsh.read_source(Path(td), source))
            self.assertEqual(actual["present"], ["MN"])
            self.assertEqual(actual["nested_byte_identical_to_posted"], 1)
            with self.assertRaisesRegex(ValueError, "Source bytes"):
                dsh.read_source(Path(td), {**source, "bytes": 0})
        with self.assertRaisesRegex(ValueError, "index year"):
            dsh.annual_report({**source, "state_plan_rate_year": 2014}, raw)
        with self.assertRaisesRegex(ValueError, "jurisdiction"):
            dsh.member_role("XX-2013-report.xlsx", book, False)


if __name__ == "__main__":
    unittest.main()
