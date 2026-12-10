"""Federal fiscal-year rows, historical revisions and independent source-access clocks."""
from datetime import date, timedelta
import json
import os
import tempfile
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import published_editions, read_registry, select

ANNUAL = "medicaid-published-annual-fmap"
DISASTER = "medicaid-published-disaster-fmap"
REVISED = "medicaid-fmap-louisiana-fy2013-revision"
TERRITORY = "medicaid-fmap-territory-fy2012-comparison"


class AnnualFMAP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources, cls.methods = read_registry()

    def run_rate(self, method, day, state, cutoff="2026-12-09", audience="reviewer"):
        context = {"as_of":cutoff, "audience":audience, "events":{"expenditure_date":day}}
        command = ["lake","--quiet","exe","payments","review-context",json.dumps(context),method,state]
        return json.loads(subprocess.check_output(command, cwd=ROOT, text=True))

    @unittest.skipUnless(os.getenv("PAYMENT_EVIDENCE_CACHE"), "requires the hash-addressed publisher files")
    def test_rebuild_all_rates_and_footnotes(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "FMAPAnnualData.lean"
            subprocess.run([sys.executable, str(ROOT / "scripts/extract_annual_fmap.py"),
                            "--evidence-dir", os.environ["PAYMENT_EVIDENCE_CACHE"], "--output", str(output)],
                           cwd=ROOT, check=True)
            self.assertEqual(output.read_bytes(), (ROOT / "Rules/FMAPAnnualData.lean").read_bytes())

    def test_every_fiscal_year_and_publication_date(self):
        receipts = json.loads((ROOT/"data/fmap/annual-editions.json").read_text())
        self.assertEqual([d["year"] for d in receipts], list(range(2012,2029)))
        for row in receipts:
            year=row["year"]
            source=self.sources[f"fmap-annual-fy{year}"]
            day=date.fromisoformat(source["public_by"]["date"])
            for event in (f"{year-1}-10-01",f"{year}-09-30"):
                with self.subTest(year=year,event=event):
                    args=(self.methods[ANNUAL],self.sources,{"expenditure_date":event})
                    self.assertEqual(select(*args,day.isoformat(),"public")["status"],"sources_selected")
                    self.assertEqual(select(*args,(day-timedelta(days=1)).isoformat(),"public")["status"],"unresolved")
                    self.assertEqual(select(*args,"2026-12-08","reviewer")["status"],"unresolved")
            self.assertEqual(row["pdf_sha256"],source["sha256"])
        self.assertEqual(select(self.methods[ANNUAL],self.sources,{"expenditure_date":"2028-10-01"},"2026-12-09")["status"],"unresolved")

    def test_enhanced_and_jurisdiction_columns(self):
        al=self.run_rate(ANNUAL,"2015-10-01","AL")
        self.assertEqual((al["published_medicaid_bp"],al["published_enhanced_bp"],al["published_increased_chip_bp"]),(6987,7891,10000))
        self.assertTrue(any("illustrative" in n for n in al["table_footnotes"]))
        self.assertEqual(self.run_rate(ANNUAL,"2019-10-01","PR")["published_increased_chip_bp"],8000)
        self.assertIsNone(self.run_rate(ANNUAL,"2020-10-01","PR")["published_increased_chip_bp"])
        ne=self.run_rate(ANNUAL,"2025-10-01","NE")
        self.assertEqual((ne["published_medicaid_bp"],ne["row_footnote_marker"],ne["medicaid_column_basis"]),(5594,"***","disaster-adjusted-in-main-table"))
        self.assertEqual(self.run_rate(ANNUAL,"2025-10-01","UK"),{"status":"unassessed"})
        self.assertEqual(self.run_rate(ANNUAL,"2026-10-01","GU")["published_medicaid_bp"],8300)
        self.assertEqual(self.run_rate(ANNUAL,"2026-10-01","PR")["published_medicaid_bp"],7600)

    def test_fy2028_published_future_rates(self):
        old = self.run_rate(ANNUAL, "2027-09-30", "PR")
        self.assertEqual((old["published_medicaid_bp"], old["published_enhanced_bp"]), (7600, 8320))
        first = self.run_rate(ANNUAL, "2027-10-01", "PR", "2026-11-23", "public")
        self.assertEqual((first["federal_fiscal_year"], first["published_medicaid_bp"],
                          first["published_enhanced_bp"], first["row_footnote_marker"]),
                         (2028, 5500, 6850, "**"))
        self.assertTrue(any("Beginning October 1, 2027" in n for n in first["table_footnotes"]))
        self.assertEqual(self.run_rate(ANNUAL, "2028-09-30", "PR"), first)
        for state in ("AS", "GU", "MP", "VI"):
            result = self.run_rate(ANNUAL, "2028-02-29", state)
            self.assertEqual((result["published_medicaid_bp"], result["published_enhanced_bp"],
                              result["row_footnote_marker"]), (8300, 8500, "*"))
        texas = self.run_rate(ANNUAL, "2027-10-01", "TX")
        self.assertEqual((texas["published_medicaid_bp"], texas["published_enhanced_bp"]),
                         (5886, 7120))
        self.assertIsNone(texas["published_increased_chip_bp"])

    def test_territorial_and_disaster_comparisons(self):
        for state in ["AS","GU","MP","PR","VI"]:
            r=self.run_rate(TERRITORY,"2012-09-30",state)
            self.assertEqual((r["published_regular_bp"],r["statutory_regular_bp"]),(5000,5500))
        self.assertEqual(self.run_rate(TERRITORY,"2012-09-30","DC"),{"status":"unassessed"})
        for year,state,regular,adjusted in [(2012,"LA",6109,6978),(2013,"LA",6124,7192),(2014,"LA",6098,6211),
                                            (2024,"AZ",6629,6793),(2025,"AZ",6489,6565),(2026,"NE",5436,5594)]:
            with self.subTest(year=year,state=state):
                r=self.run_rate(DISASTER,f"{year-1}-10-01",state)
                self.assertEqual((r["ordinary_fmap_bp"],r["adjusted_fmap_bp"]),(regular,adjusted))
        self.assertEqual(self.run_rate(REVISED,"2012-10-01","LA")["adjusted_fmap_bp"],6551)

    def test_revised_2013_notice_and_intervening_law(self):
        event={"expenditure_date":"2012-10-01"}
        for cutoff,source in [("2011-11-29",None),("2011-11-30","fmap-annual-fy2013"),
                              ("2012-11-29","fmap-annual-fy2013"),("2012-11-30","fmap-la-revised-fy2013")]:
            h=published_editions(self.methods[REVISED],self.sources,event,cutoff,"public")["history"][0]
            self.assertEqual(h["selected_source"],source)
        self.assertEqual(published_editions(self.methods[REVISED],self.sources,event,"2012-12-01","reviewer")["status"],"unresolved")
        self.assertEqual(select(self.methods[REVISED],self.sources,event,"2012-11-29","public")["status"],"unresolved")
        self.assertEqual(select(self.methods[REVISED],self.sources,event,"2012-11-30","public")["status"],"sources_selected")


if __name__ == "__main__":
    unittest.main()
