import csv
from decimal import Decimal
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from extract_part_b_premiums import extract, plain, render, source_documents
from payment_review import read_registry, select

STANDARD = "medicare-part-b-standard-monthly-premium"
SURCHARGE = "medicare-part-b-published-surcharge"
LETTER = "medicare-part-b-premium-letter-comparison"
DRUG = "medicare-part-b-immunosuppressive-only-base"
COST = "medicare-ab-historical-cost-parameters"
REGISTRY = ROOT/"docs/payment-models/part-b-premiums.json"


def compute(name, date, **facts):
    event = "service" if name == COST else "coverage_date"
    cmd = [sys.executable, "scripts/payment_review.py", "calculate", name, "--as-of", "2026-12-09",
           "--event", event+"="+date]
    for key, value in facts.items():
        cmd += ["--input",key+"="+value]
    response = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
    return json.loads(response["calculations"][0]["lean_output"])


class Sources(unittest.TestCase):
    def test_separate_public_reviewer_and_coverage_dates(self):
        sources, methods = read_registry()
        for name,event in [(COST,"service"),(DRUG,"coverage_date"),(STANDARD,"coverage_date")]:
            def status(cutoff, audience, month="2027-08-12"):
                return select(methods[name],sources,{event:month},cutoff,audience)["status"]
            self.assertEqual(status("2026-11-16","public"),"unresolved")
            self.assertEqual(status("2026-11-17","public"),"sources_selected")
            self.assertEqual(status("2026-12-08","reviewer"),"unresolved")
            self.assertEqual(status("2026-12-09","reviewer"),"sources_selected")
            self.assertEqual(status("2026-12-09","reviewer","2028-01-01"),"unresolved")

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "requires archived agency sources")
    def test_exact_extraction_and_historical_editions(self):
        cache = Path(os.environ["PAYMENT_EVIDENCE_DIR"])
        docs = source_documents(cache, REGISTRY)
        sources, _ = read_registry()
        def file(key):
            return cache/sources[key]["sha256"]
        self.assertEqual(render(docs), (ROOT/"Rules/PartBPremiumData.lean").read_text())
        rates, limited, count, differences = extract(docs)
        self.assertEqual((count,len(differences)),(1756,21))
        self.assertIn(("1994",280,51490,15620), differences)
        self.assertIn(("2010",310,35310,45310), differences)
        self.assertEqual(limited, [(2023,9710),(2024,10300),(2025,11040),(2026,12160),(2027,12570)])
        starts = sorted((m,v[0]) for (m,scope),v in rates.items() if scope == "standard")
        def price(month):
            return max((k,v) for k,v in starts if k <= month)[1]
        months = [y*100+m for y in range(1966,2028) for m in range(1,13) if y*100+m>=196607]
        self.assertEqual(len(months),738)
        with ZipFile(file("premium-oact-2001-2022")) as archive:
            def rows(name):
                with archive.open("CSV/"+name+" Cost-sharing and Premium Amounts.csv") as raw:
                    return {int(r[0]):r for r in csv.reader(io.TextIOWrapper(raw,encoding="utf-8-sig"))
                            if r and r[0].isdigit()}
            smi, hi = rows("SMI"),rows("Hospital Insurance")
        # The early annual rows use the fiscal year ending June 30. The 1968
        # change broke a fiscal year; the 1968 row records the rate at June 30.
        for year in range(1967,2027):
            covered = year*100+(6 if year<=1983 else 12)
            self.assertEqual(price(covered), int(100*Decimal(smi[year][1].strip("$ "))), year)
        self.assertEqual((smi[2027][1].strip(),hi[2027][1].strip()),("209.50","1,788"))
        self.assertEqual(price(202712),20940)
        letter = plain(file("premium-ssa-letter").read_text()).split("10138 PREMIUM RATES FOR MEDICAL INSURANCE")[1].split("(A)")[0]
        import datetime
        intervals = re.findall(r"\$([\d.]+)(?: a month)? (?:for the period |from )([A-Za-z]+ \d+, \d{4}), through ([A-Za-z]+ \d+, \d{4})",letter)
        self.assertEqual(len(intervals),7)
        conflicts={}
        for rate, start, end in intervals:
            bounds = [int(datetime.datetime.strptime(s,"%B %d, %Y").strftime("%Y%m")) for s in [start,end]]
            for month in months:
                if bounds[0]<=month<=bounds[1]:
                    delta=int(Decimal(rate)*100)-price(month)
                    if delta: conflicts[month]=delta
        self.assertEqual(conflicts,dict.fromkeys(range(197107,197113),-30) |
                         dict.fromkeys(range(197201,197207),-30) | {197307:50,197308:20})
        if shutil.which("pdftotext"):
            def text(key):
                return subprocess.check_output(["pdftotext","-layout",str(file(key)),"-"],text=True)
            report = text("premium-trustees-2000")
            exhibit = report.split("12-month period ending June 30 of")[1].split("under the Medicare Catastrophic Coverage Act")[0]
            years = {int(y):int(Decimal(v)*100) for y,v in re.findall(r"(?m)^\s+(19\d\d|2000)1?\s+([\d]+\.\d\d)\d?\s+",exhibit)}
            self.assertEqual(set(years),set(range(1971,2001)))
            self.assertIn("rate increased to $6.30",exhibit)
            for m in months:
                if m<196804: expected=300
                elif m<197007: expected=400
                elif m==197307: expected=580
                elif m==197308: expected=610
                elif m<198307: expected=years[m//100 + (m%100>6)]
                elif m<198401: expected=1220
                elif m<200101: expected=years[m//100]
                elif m<202701: expected=int(100*Decimal(smi[m//100][1].strip("$ ")))
                else: expected=20940
                self.assertEqual(price(m),expected,m)
            self.assertRegex(" ".join(text("premium-trustees-1989").split()),r"July and August 1973 was set at \$5.80 and \$6.10")
            for key,fields in [("premium-fr-2027-a",["$1,776","$444","$888","$222"]),
                               ("premium-fr-2027-b",["$209.40","$292","$125.70"])]:
                pdf=text(key)
                for value in fields:self.assertIn(value,pdf)


@unittest.skipUnless(shutil.which("lake"), "requires the pinned Lean executable")
class Premiums(unittest.TestCase):
    def test_regular_boundaries_and_1989(self):
        for day,amount in [("1966-07-01",300),("1968-04-01",400),("1973-07-31",580),
                           ("1973-08-01",610),("1973-09-01",630),("1983-12-31",1220),
                           ("1984-01-01",1460),("1989-01-01",3190),("1990-01-01",2860),("2027-12-31",20940)]:
            result=compute(STANDARD,day)
            self.assertEqual(result["standard_monthly_cents"],amount)
            self.assertIsNone(result["actual_withheld_cents"])

    def test_surcharge_footnotes_classes_and_blanks(self):
        def cell(date,pct,group="standard"):
            return compute(SURCHARGE,date,category=group,surcharge_percent=str(pct))
        for before,after,pct,price in [("1983-06-30","1983-07-01",160,3170),
                                        ("1988-06-30","1988-07-01",210,7690),
                                        ("1997-12-31","1998-01-01",310,17960),
                                        ("1999-12-31","2000-01-01",330,19570)]:
            self.assertEqual(cell(before,pct)["status"],"unresolved")
            self.assertEqual(cell(after,pct)["published_total_cents"],price)
        for group,price in [("standard",3190),("puerto-rico",2920),("other-territory",3000),("part-b-only",2790)]:
            self.assertEqual(cell("1989-09-01",0,group)["published_total_cents"],price)
        self.assertEqual(cell("1971-01-01",60)["status"],"unresolved")
        r=cell("1994-06-15",280)
        self.assertEqual((r["published_total_cents"],r["benchmark_cents"],r["individual_liability_cents"]),(51490,15620,None))

    def test_final_costs_and_synthetic_source_comparison(self):
        r=compute(COST,"2027-01-01")
        self.assertEqual([r[k] for k in ("inpatient_deductible_cents","days_61_90_coinsurance_cents",
                                        "lifetime_reserve_coinsurance_cents","snf_daily_coinsurance_cents",
                                        "part_b_annual_deductible_cents")],[177600,44400,88800,22200,29200])
        self.assertEqual(compute(DRUG,"2027-03-31")["standard_drug_only_monthly_cents"],12570)
        self.assertEqual(compute(LETTER,"1971-07-01")["template_minus_standard_cents"],-30)
        self.assertIsNone(compute(LETTER,"1973-08-01")["notice_sent"])
