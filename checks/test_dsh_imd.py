"""Check the two public editions, exact limiting limbs and separately dated spending screens."""
import csv
from fractions import Fraction
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from extract_dsh_imd import INSPECTION_HASH, csv_text, extract, lean_text
from payment_review import read_registry, select
sys.path.insert(0,str(ROOT/"checks"))
from test_dsh_expenditure import packed_rows

LIMIT="medicaid-dsh-imd-published-limit"
SCREEN="medicaid-dsh-imd-reported-spending"
CSV=ROOT/"data/medicaid-dsh/imd-limits-2023-notice.csv"

def calc(method,event,day,state):
    args=[sys.executable,"scripts/payment_review.py","calculate",method,"--as-of","2026-12-09",
          "--event",event+"="+day,"--input","state="+state]
    x=json.loads(subprocess.check_output(args,cwd=ROOT))
    return json.loads(x["calculations"][0]["lean_output"])

class Tables(unittest.TestCase):
    def test_public_inspection_versus_publication_and_reviewer(self):
        sources,methods=read_registry()
        ev={"funding_date":"2020-06-30"}
        for date,audience,status in [("2023-04-13","public","unresolved"),("2023-04-14","public","sources_selected"),
                                     ("2026-12-08","reviewer","unresolved"),("2026-12-09","reviewer","sources_selected")]:
            self.assertEqual(select(methods[LIMIT],sources,ev,date,audience)["status"],status)
        self.assertEqual(sources["medicaid-dsh-imd-1997"]["effective_from"],"1997-10-01")
        self.assertEqual(select(methods[LIMIT],sources,{"funding_date":"2023-10-01"},"2026-12-09")["status"],"unresolved")

    def test_all_historical_ratios_limbs_and_printed_federal_shares(self):
        with CSV.open() as f:
            reader=csv.reader(f); next(reader); rows=[[int(y),s,*map(int,values)] for y,s,*values in reader]
        with (ROOT/"data/medicaid-dsh/federal-allotments-2023-notice.csv").open() as f:
            allot={(int(r["federal_fy"]),r["jurisdiction"]):r for r in csv.DictReader(f)}
        rates={(year,state):g for year,state,_,b,c,d,e,f,g,h,i,j,k in rows}
        zero=historical=annual=wrong_year=0
        self.assertEqual(len(rows),204)
        self.assertEqual(len(rates),204)
        self.assertEqual(set(rates),set(allot))
        for year,state,_,b,c,d,e,f,g,h,i,j,k in rows:
            previous=allot[year,state]
            self.assertEqual(b+c,d)
            share=min(Fraction(33,100),Fraction(c,d) if d else Fraction(0))
            self.assertLessEqual(abs(share*10000-e),Fraction(1,2))
            self.assertLess(abs(share*h-i),1)
            self.assertEqual(j,min(c,i))
            self.assertLess(abs(Fraction(j*g,10000)-k),1)
            self.assertEqual(f,int(previous["arp_adjusted_federal_dollars"]))
            self.assertLessEqual(abs(h-int(previous["total_computable_dollars"])),1)
            self.assertEqual(g,int(previous["regular_fmap_basis_points"])+620)
            zero+=j==0
            historical+=0<j==c
            annual+=j<c
            wrong_year+=year==2023 and abs(Fraction(j*rates[2021,state],10000)-k)>1
        self.assertEqual((zero,historical,annual,wrong_year),(36,127,41,31))
        self.assertEqual((ROOT/"Rules/DSHIMDData.lean").read_text(),lean_text(rows))

    def test_all_report_lines_against_the_two_displayed_ceilings(self):
        report=packed_rows()
        with CSV.open() as stream:
            limits=list(csv.DictReader(stream))
        federal_above=total_above=either=0
        for row in limits:
            paid=report[int(row["federal_fy"]),row["state"],"mental"]
            f=paid["federal"]>100*int(row["imd_federal_limit_dollars"])
            t=paid["total"]>100*int(row["imd_total_limit_dollars"])
            total_above+=t
            federal_above+=f
            either+=t or f
        self.assertEqual((len(limits),total_above,federal_above,either),(204,27,17,28))

    def test_pinned_pdf_reproduces_csv_and_lean(self):
        cache=os.getenv("PAYMENT_EVIDENCE_CACHE")
        if not cache or not (Path(cache)/INSPECTION_HASH).is_file() or not shutil.which("pdftotext"):
            self.skipTest("requires the archived public inspection original and Poppler")
        rows=extract(Path(cache)/INSPECTION_HASH)
        self.assertEqual(csv_text(rows),CSV.read_text())
        self.assertEqual(lean_text(rows),(ROOT/"Rules/DSHIMDData.lean").read_text())

    @unittest.skipUnless(shutil.which("lake"),"requires pinned Lean")
    def test_lean_published_and_unlisted_state_and_spending(self):
        a=calc(LIMIT,"funding_date","2019-10-01","AL")
        self.assertEqual((a["published_total_limit_dollars"],a["published_federal_limit_dollars"],a["edition_status"]),(4451770,3479949,"final"))
        self.assertEqual(calc(LIMIT,"funding_date","2023-09-30","PR")["status"],"unresolved")
        for st,dt,df in [("OH",0,48585000),("NC",17612595900,12306734800),("NJ",53219900,0)]:
            r=calc(SCREEN,"reporting_period","2023-09-30",st)
            self.assertEqual((r["total_difference_cents"],r["federal_difference_cents"],r["edition_status"]),(dt,df,"preliminary"))
            self.assertIsNone(r["verified_disallowance_cents"])

if __name__=="__main__":unittest.main()
