import csv
from decimal import Decimal
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from payment_review import read_registry, select

TABLE = "medicare-ab-historical-cost-parameters"
SNF = "medicare-snf-cost-sharing-1989"
IP = "medicare-acute-cost-sharing-1989"
JAN = "medicare-1990-opening-benefits"
CASES = json.loads((ROOT/"checks/payment-cases.json").read_text())


def compute(method, events=None, **changes):
    fixture = CASES[method]
    facts = next(iter(fixture["examples"].values())) | changes
    cmd = [sys.executable, "scripts/payment_review.py", "calculate", method, "--as-of", "2026-12-09"]
    for k,v in (events or fixture["events"]).items(): cmd.extend(["--event",f"{k}={v}"])
    for k,v in facts.items(): cmd.extend(["--input",f"{k}={v}"])
    result = json.loads(subprocess.check_output(cmd,cwd=ROOT,text=True))
    return json.loads(result["calculations"][0]["lean_output"])


class Dates(unittest.TestCase):
    def test_effective_knowledge_and_availability(self):
        sources,methods=read_registry()
        events=CASES[JAN]["events"]
        self.assertEqual(select(methods[JAN],sources,events,"1989-12-12","public")["status"],"unresolved")
        self.assertEqual(select(methods[JAN],sources,events,"1989-12-13","public")["status"],"sources_selected")
        self.assertEqual(select(methods[JAN],sources,events,"1990-03-02","reviewer")["status"],"unresolved")
        self.assertEqual(select(methods[TABLE],sources,{"service":"1966-06-30"},"2026-12-09")["status"],"unresolved")


@unittest.skipUnless(shutil.which("lake"),"Requires the built Lean toolchain")
class ParametersAndClaims(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Requires the published Trustees' archive")
    def test_all_historical_rows_against_the_two_official_tables(self):
        sources,_=read_registry()
        meta=sources["cost-oact2026-expanded"]
        raw=Path(os.environ["PAYMENT_EVIDENCE_DIR"])/meta["sha256"]
        with raw.open("rb") as f: self.assertEqual(hashlib.file_digest(f,"sha256").hexdigest(),meta["sha256"])
        with ZipFile(raw) as archive:
            def rows(name):
                with archive.open("CSV/"+name+" Cost-sharing and Premium Amounts.csv") as f:
                    return {int(r[0]):r for r in csv.reader(io.TextIOWrapper(f,encoding="utf-8-sig",newline=""))
                            if r and r[0].isdigit() and 1967 <= int(r[0]) <= 2026}
            hi,smi=rows("Hospital Insurance"),rows("SMI")
        self.assertEqual(set(hi),set(range(1967,2027)))
        self.assertEqual(set(hi),set(smi))
        def cents(value):
            v=value.strip().replace(",","").replace("$","")
            return None if v=="—" else int(Decimal(v)*100)
        for year in sorted(hi):
            with self.subTest(year=year):
                context=json.dumps({"as_of":"2026-12-09","audience":"reviewer","events":{"service":f"{year}-07-01"}})
                output=subprocess.check_output(["lake","--quiet","exe","payments","review-context",context,TABLE],cwd=ROOT,text=True)
                r=json.loads(output)
                actual=[r[k] for k in ["inpatient_deductible_cents","days_61_90_coinsurance_cents",
                                       "lifetime_reserve_coinsurance_cents","snf_daily_coinsurance_cents","part_b_annual_deductible_cents"]]
                self.assertEqual(actual,[cents(v) for v in hi[year][1:5]+[smi[year][2]]])

    def test_opening_program_and_exception_year(self):
        first=compute(TABLE)
        self.assertEqual((first["part_b_annual_deductible_cents"],first["snf_daily_coinsurance_cents"],first["lifetime_reserve_coinsurance_cents"]),(5000,None,None))
        r=compute(TABLE,{"service":"1989-05-05"})
        self.assertEqual((r["inpatient_deductible_cents"],r["snf_daily_coinsurance_cents"]),(56000,2550))

    def test_annual_snf_coverage_across_stays(self):
        for used,result in [(0,(2,5100,0)),(7,(2,2550,0)),(8,(2,0,0)),(149,(1,0,1)),(150,(0,0,2))]:
            r=compute(SNF,prior_covered_days_in_year=str(used))
            self.assertEqual((r["covered_days"],r["coinsurance_cents"],r["days_beyond_annual_limit"]),result)
        self.assertEqual(compute(SNF,{"first":"1989-01-03","last":"1989-01-05"},prior_covered_days_in_year="8")["status"],"unresolved")

    def test_deductible_waiver_uses_the_spell_date(self):
        method="medicare-1990-transition-deductible"
        self.assertEqual(compute(method)["deductible_cents"],0)
        self.assertIsNone(compute(method,established_spell_start="1990-02-01")["deductible_cents"])
        self.assertEqual(compute(method,established_spell_start="1990-01-01",
                                 continuous_hospitalization_over_new_year="unknown",
                                 prior_deductible_hospitalization="other-period-in-1989")["status"],"unresolved")
        self.assertEqual(compute(method,established_spell_start="1989-12-01",
                                 prior_deductible_hospitalization="unknown")["deductible_cents"],0)

    def test_first_hospital_and_1990_transition(self):
        self.assertEqual(compute(IP)["deductible_cents"],56000)
        self.assertEqual(compute(IP,charges_imposed_cents="18000",customary_charges_cents="20000")["deductible_cents"],20000)
        self.assertEqual(compute(IP,acute_scope="unknown")["status"],"unresolved")
        self.assertTrue(compute(JAN)["post_hospital_requirement_waived_by_transition"])
        self.assertFalse(compute(JAN,longest_break_without_hospital_or_snf_days="30")["post_hospital_requirement_waived_by_transition"])
        self.assertEqual(compute(JAN,pre1989_reserve_days_used="61")["status"],"unresolved")


if __name__=="__main__":unittest.main()
