"""Utah's original FY2018 table, two public inspection filings and published correction."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import published_editions, read_registry, select
from utah_fmap import METHOD, ROUTES


class UtahFMAPCorrection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources, cls.methods = read_registry()
        cls.event = {"expenditure_date":"2018-04-01"}

    def review(self, cutoff, audience="public", event="2018-04-01"):
        run = subprocess.run([sys.executable,str(ROOT/"scripts/utah_fmap.py"),"--expenditure-date",event,
                              "--as-of",cutoff,"--audience",audience],text=True,capture_output=True,cwd=ROOT)
        self.assertIn(run.returncode, (0,3), run.stderr)
        return run.returncode,json.loads(run.stdout)

    def test_source_changes_on_filing_and_issue_dates(self):
        for cutoff,source,enhanced in [
            ("2016-11-14","fmap-utah-fy2018-initial-inspection",7818),
            ("2016-11-15","fmap-annual-fy2018",7818),
            ("2016-11-30","fmap-annual-fy2018",7818),
            ("2016-12-04","fmap-annual-fy2018",7818),
            ("2016-12-05","fmap-utah-fy2018-correction-inspection",7918),
            ("2016-12-06","fmap-utah-fy2018-correction",7918)]:
            with self.subTest(cutoff=cutoff):
                code,p=self.review(cutoff)
                self.assertEqual((code,p["method"]),(0,ROUTES[source]))
                self.assertEqual(p["publication_history"]["history"][0]["selected_source"],source)
                self.assertIn(source,[r["id"] for r in p["basis"]])
                calc=json.loads(p["calculations"][0]["lean_output"])
                self.assertEqual((calc["published_medicaid_bp"],calc["published_enhanced_bp"],calc["published_increased_chip_bp"]),(7026,enhanced,10000))
        code,p = self.review("2016-11-13")
        self.assertEqual(code,3)
        self.assertNotIn("calculations",p)

    def test_reviewer_access_and_applicability_remain_separate(self):
        self.assertEqual(self.review("2026-12-08","reviewer")[0],3)
        code,p=self.review("2026-12-09","reviewer")
        self.assertEqual((code,p["method"]),(0,METHOD))
        for event in ["2017-09-30","2018-10-01"]:
            self.assertEqual(self.review("2026-12-09","reviewer",event)[0],3)
        for event in ["2017-10-01","2018-09-30"]:
            self.assertEqual(self.review("2026-12-09","reviewer",event)[0],0)

    def test_execution_requires_selected_sources(self):
        for route,date in [("medicaid-fmap-utah-fy2018-original-filing","2016-11-13"),
                           ("medicaid-fmap-utah-fy2018-correction-filing","2016-12-04"),
                           (METHOD,"2016-12-05")]:
            self.assertEqual(select(self.methods[route],self.sources,self.event,date,"public")["status"],"unresolved")
        missing=self.sources|{"fmap-annual-fy2018":self.sources["fmap-annual-fy2018"]|{"public_by":None}}
        self.assertIsNone(published_editions(self.methods[METHOD],missing,self.event,"2016-12-06","public")["history"][0]["selected_source"])
        self.assertEqual(select(self.methods[METHOD],missing,self.event,"2016-12-06","public")["status"],"unresolved")
        outside=self.sources|{"fmap-annual-fy2018":self.sources["fmap-annual-fy2018"]|{"reviewed_until":"2018-04-01"}}
        self.assertEqual(published_editions(self.methods[METHOD],outside,self.event,"2016-12-06","public")["history"][0]["selected_source"],"fmap-utah-fy2018-correction")
        self.assertEqual(select(self.methods[METHOD],outside,self.event,"2016-12-06","public")["status"],"unresolved")
        candidate = self.methods[METHOD]
        q=dict(events=self.event,as_of="2016-12-06",audience="public")
        run = subprocess.check_output(["lake","--quiet","exe","payments","review-context",json.dumps(q),candidate["id"],"CO"],cwd=ROOT,text=True)
        self.assertEqual(json.loads(run),{"status":"unassessed"})


if __name__ == "__main__":
    unittest.main()
