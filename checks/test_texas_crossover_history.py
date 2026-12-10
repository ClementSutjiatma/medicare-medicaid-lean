"""Replay the Texas plan transition, local transport schedule, document clocks and original records."""
from decimal import Decimal
from html import unescape
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from payment_review import read_registry, select

HIST="tx-historical-part-b-crossover"
XRAY="tx-portable-xray-crossover"
TRIP="medicare-portable-xray-transport-allocation"
FEE="medicare-jh-portable-xray-annual-rate"
AUDIT=ROOT/"docs/texas-crossover/tx-counselor-before-march-2024.json"

def case(method,day,label,**changed):
    data=json.loads((ROOT/"checks/payment-cases.json").read_text())[method]["examples"][label]
    args=[sys.executable,"scripts/payment_review.py","calculate",method,"--as-of","2026-12-09","--event","service_date="+day]
    for key,value in (data|changed).items():args+=["--input",key+"="+value]
    run=json.loads(subprocess.check_output(args,cwd=ROOT))
    return json.loads(run["calculations"][0]["lean_output"])

class History(unittest.TestCase):
    def test_effective_approval_and_audience(self):
        sources,methods=read_registry()
        for day,key,approved in [("2012-01-01","201201","2012-03-19"),("2012-05-01","201205","2012-08-20"),
                                ("2012-09-01","201209","2012-12-12"),("2013-01-01","201301","2013-06-12"),("2013-09-01","201309","2013-11-19")]:
            sid="tx-cross-plan-"+key
            self.assertEqual((sources[sid]["effective_from"],sources[sid]["approved_on"]),(day,approved))
            facts={"service_date":day}
            self.assertEqual(select(methods[HIST],sources,facts,"2026-12-09")["basis"][0]["id"],sid)
            self.assertEqual(select(methods[HIST],sources,facts,approved)["status"],"unresolved")
        self.assertEqual(select(methods[HIST],sources,{"service_date":"2014-01-01"},"2026-12-09")["status"],"unresolved")
        self.assertEqual(sources["medicare-xray-cp13-r13150"]["implementation_on"],"2025-05-12")

    def test_source_census_and_production_dates(self):
        docs=json.loads(AUDIT.read_text())
        self.assertEqual(len(docs["manuals"]),12)
        self.assertTrue(all(r["first"] and not r["explicit_counselors"] and r["physician_codes"] for r in docs["manuals"]))
        self.assertEqual(len(docs["register_issues"]),9)
        self.assertEqual(sum(i["pdf_pages"] for i in docs["register_issues"]),1366)
        self.assertIsNone(docs["first_service_date"])
        self.assertIsNone(docs["provider_specific_approval"])
        self.assertEqual(docs["xmp_modified_utc"]["tx-tmppm-202403-crossover"],"2024-02-26T10:23:30Z")
        self.assertEqual(docs["xmp_modified_utc"]["tx-bh-202403-crossover"],"2024-02-28T17:23:10Z")

    def test_archived_originals(self):
        path=os.getenv("PAYMENT_EVIDENCE_CACHE")
        if not path or not shutil.which("pdftotext"):self.skipTest("requires original archives and Poppler")
        data=json.loads(AUDIT.read_text())
        root=Path(path)
        if not all((root/r["sha256"]).is_file() for r in data["manuals"]+data["register_issues"]):
            self.skipTest("requires the complete 2023 manual and spring 2024 register archive")
        for r in data["manuals"]+data["register_issues"]:
            file=root/r["sha256"]
            self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(),r["sha256"])
            if "pdf_page" in r:
                n=str(r["pdf_page"]);text=" ".join(subprocess.check_output(["pdftotext","-f",n,"-l",n,"-layout",str(file),"-"],text=True).split())
                self.assertRegex(text,r"psychiatrists, psychologists, and licensed clinical social workers\s*•\s*Procedure codes R0070 and R0075 for services rendered by physicians")
            else:
                text=subprocess.check_output(["pdftotext","-layout",str(file),"-"],text=True)
                self.assertEqual(len(text.split("\f"))-1,r["pdf_pages"])
                self.assertEqual([i for i,pg in enumerate(text.split("\f"),1) if re.search(r"cross[\s-]*over",pg,re.I)],r["keyword_pages"].get("crossover",[]))
        src,_=read_registry()
        carrier_file=root/src["medicare-xray-novitas-jh-2024-27"]["sha256"]
        if carrier_file.is_file():
            text=" ".join(unescape(re.sub(r"<[^>]+>"," ",carrier_file.read_text())).split())
            lean=(ROOT/"Rules/TexasCrossoverHistory.lean").read_text()
            for year in range(2024,2028):
                match=re.search(rf"Effective January 1, {year},? through December 31, {year} State Amount (.+?)Texas \$[\d.]+",text)
                self.assertIsNotNone(match)
                amounts=[int(Decimal(v)*100) for v in re.findall(r"\$([\d.]+)",match[0])]
                self.assertEqual(len(amounts),7)
                self.assertIn(f"| {year} => ["+",".join(map(str,amounts))+"]",lean)
        for sid,attrs in data["xmp_original"].items():
            file=root/src[sid]["sha256"]
            if file.is_file():
                metadata=subprocess.check_output(["pdfinfo","-meta",str(file)],text=True)
                for key,value in attrs.items():self.assertIn(f"<xmp:{key}>{value}</xmp:{key}>",metadata)

@unittest.skipUnless(shutil.which("lake"),"requires pinned Lean")
class Payment(unittest.TestCase):
    def test_ambulance_and_dialysis_transitions(self):
        for date,kind,amt in [("2012-04-30","physician-R0070",3400),("2012-05-01","physician-R0070",8400),
                              ("2012-08-31","hospital-transfer",3400),("2012-09-01","hospital-transfer",8400),
                              ("2012-12-31","renal-facility",7980),("2013-01-01","renal-facility",8380),
                              ("2013-08-31","other-qualified-ambulance",8000),("2013-09-01","other-qualified-ambulance",8400)]:
            r=case(HIST,date,"renal combined reduction",service_class=kind)
            self.assertEqual((r["state_cents"],r["beneficiary_cents"]),(amt,0))
        self.assertEqual(case(HIST,"2012-12-31","renal combined reduction",coinsurance_cents="401")["status"],"unresolved")
        self.assertEqual(case(HIST,"2012-12-31","renal combined reduction",evidence_record="2026-12-10/later")["status"],"unresolved")

    def test_actual_provider_scope_and_unknown_ordinary_branch(self):
        r=case(XRAY,"2025-06-15","supplier unresolved")
        self.assertEqual((r["plan_code_reading_state_cents"],r["manual_if_ordinary_state_cents"],r["state_cents"],r["beneficiary_cents"]),(2000,0,None,0))
        self.assertIsNone(case(XRAY,"2025-06-15","supplier unresolved",state_fee_cents="unknown")["manual_if_ordinary_state_cents"])
        self.assertEqual(case(XRAY,"2025-06-15","physician full",state_fee_cents="unknown")["state_cents"],2000)

    def test_published_rate_and_fixed_sixth(self):
        for date,rate in [("2024-12-31",32779),("2025-01-01",33566),("2026-01-01",34237),("2027-12-31",35093)]:
            self.assertEqual(case(FEE,date,"Texas published future rate")["published_trip_fee_cents"],rate)
        single=case(TRIP,"2025-06-15","two patients mixed payers",all_patients_on_trip="1",separately_billable_part_b_patients="1",hcpcs="R0070",modifier="none")
        self.assertEqual(single["denominator"],1)
        for patients,part_b,mod,div in [(2,1,"UN",2),(3,3,"UP",3),(4,2,"UQ",4),(5,3,"UR",5),(8,8,"US",6)]:
            r=case(TRIP,"2025-06-15","two patients mixed payers",all_patients_on_trip=str(patients),separately_billable_part_b_patients=str(part_b),modifier=mod)
            self.assertEqual((r["per_patient_cent_numerator"],r["denominator"],r["part_b_line_sum_exceeds_one_trip_fee"],r["verified_overpayment_cents"]),(33566,div,part_b>div,None))
        self.assertEqual(case(TRIP,"2025-06-15","eight patients all Part B",modifier="UP")["status"],"unresolved")
        self.assertEqual(case(TRIP,"2025-06-15","eight patients all Part B",actual_trip_and_radiology="equipment-stored")["status"],"unresolved")

if __name__=="__main__":unittest.main()
