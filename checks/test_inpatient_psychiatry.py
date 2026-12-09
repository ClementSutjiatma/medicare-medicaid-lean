"""FY 2025 psychiatric hospital/department PPS, CMS Pricer and published code-table checks."""
import csv
from decimal import Decimal
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from inpatient_psychiatry import CODES, DIAG, ECT, FIRST, METHOD, PROC, Unresolved, clinical, outlier_ccr, records
from payment_review import read_registry, select
from published_fee import verified_member


class PsychiatricReview(unittest.TestCase):
    def test_applicability_and_source_access(self):
        sources,methods=read_registry()
        for discharge,cutoff,audience,expected in (
            ("2024-09-30","2026-12-09","reviewer","unresolved"),
            ("2024-10-01","2026-12-09","reviewer","sources_selected"),
            ("2025-09-30","2026-12-09","reviewer","sources_selected"),
            ("2025-10-01","2026-12-09","public","unresolved"),
            ("2025-01-15","2025-01-15","public","unresolved"),
            ("2025-01-15","2026-12-08","reviewer","unresolved")):
            self.assertEqual(select(methods[METHOD],sources,{"discharge":discharge},cutoff,audience)["status"],expected)
        self.assertEqual(sources["ipf-cn-inspection"]["public_by"]["date"],"2024-09-27")
        self.assertEqual(sources["ipf-fy25-cn"]["effective_from"],"2024-10-01")
        self.assertEqual(sources["ipf-fy25-cn"]["public_by"]["date"],"2024-10-02")

    def test_national_ccr_bases_and_cutoffs(self):
        self.assertEqual(outlier_ccr("1.828",False,"provider"),(1828,"provider"))
        self.assertEqual(outlier_ccr("1.829",False,"provider"),(420,"above-ceiling"))
        self.assertEqual(outlier_ccr("2.318",True,"provider"),(2318,"provider"))
        self.assertEqual(outlier_ccr("2.319",True,"provider"),(572,"above-ceiling"))
        self.assertEqual(outlier_ccr("",True,"new-no-first-report"),(572,"new-no-first-report"))
        with self.assertRaises(Unresolved):
            outlier_ccr("",False,"provider")

    @unittest.skipUnless(shutil.which("lake"),"Add the pinned Lake toolchain to PATH")
    def test_unresolved_claim_gates(self):
        case=json.loads((ROOT/"checks/payment-cases.json").read_text())[METHOD]["examples"]["base"]
        for extra in ({"facts_record":"2026-12-10/future"},{"facts_record":"2025-01-14/incomplete"},
                      {"ordinary_facts":"unknown"},{"days":200},{"age":0},{"wage_10000":0},
                      {"source":"unknown"},{"groups":"999"},{"ccr_1000":"unknown"},{"ccr_basis":"mac-incomplete"}):
            with self.subTest(extra=extra):
                cmd=[sys.executable,str(ROOT/"scripts/payment_review.py"),"calculate",METHOD,
                     "--event","discharge=2025-01-15","--as-of","2026-12-09"]
                for k,v in (case|extra).items():cmd.extend(("--input",f"{k}={v}"))
                result=json.loads(subprocess.check_output(cmd,cwd=ROOT,text=True))
                self.assertEqual(json.loads(result["calculations"][0]["lean_output"])["status"],"unresolved")


@unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"),"Set PAYMENT_EVIDENCE_DIR for official source checks")
class PsychiatricArchives(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache=Path(os.environ["PAYMENT_EVIDENCE_DIR"]);cls.sources,_=read_registry()

    def test_all_published_comorbidity_code_rows_against_pricer_tables(self):
        digest=self.sources["ipf-pricer-source-fy25"]["sha256"]
        with verified_member(self.cache/digest,digest,"ipf-pricer-application-2.9.0-sources.zip") as f:
            with ZipFile(io.BytesIO(f.read())) as nested:
                def issuer_table(name):
                    with nested.open(name+"-2025.csv") as stream:
                        return list(csv.DictReader(io.TextIOWrapper(stream,encoding="latin-1",newline="")))
                for mapping,file in ((DIAG,"comorbidities"),(PROC,"procedures")):
                    pricer={r["code"]:r for r in issuer_table(file)}
                    for label,group in mapping.items():
                        with self.subTest(category=label):
                            n=0
                            for _,r in records(self.cache,self.sources,CODES,label+".csv"):
                                code=next(iter(r.values()))
                                self.assertEqual(pricer[code]["category"],str(group))
                                if file=="procedures":
                                    # The executable may initialize an already-active code on the FY boundary.
                                    self.assertEqual(max(r["START_DATE"],"20241001"),max(pricer[code]["effectiveDate"],"20241001"))
                                n+=1
                            self.assertGreater(n,0)
                manifestation={r["code"]:Decimal(r["factor"]) for r in issuer_table("codeFirst")}
                for _,r in records(self.cache,self.sources,FIRST,"FY2025 Code First Code.csv"):
                    self.assertEqual(Decimal(r["ADJUSTMENT_FACTOR"]),manifestation[r["CODE"]])

    def test_code_first_pair_ect_and_oncology(self):
        with self.assertRaises(Unresolved):
            clinical(self.cache,self.sources,"2025-01-15","470","F209,F0280","none","0")
        for pcs,ect in (("GZB0ZZZ","0"),("none","2")):
            with self.assertRaises(Unresolved):
                clinical(self.cache,self.sources,"2025-01-15","885","F209",pcs,ect)
        for date,expected in (("2025-03-31","none"),("2025-04-01","6")):
            facts,refs=clinical(self.cache,self.sources,date,"885","F209,C000","XW033NA","0")
            self.assertEqual(facts["groups"],expected)
            if expected=="6":
                self.assertEqual(next(r["start"] for r in refs if r["code"]=="XW033NA"),"20250401")

    @unittest.skipUnless(shutil.which("lake"),"Add the pinned Lake toolchain to PATH")
    def test_published_file_route_against_java_pricer(self):
        witnesses=json.loads((ROOT/"checks/ipf-pricer-fy2025.json").read_text())
        self.assertEqual(len(witnesses),17)
        for row in witnesses:
            with self.subTest(name=row["name"]):
                cmd=[sys.executable,str(ROOT/"scripts/inpatient_psychiatry.py"),"--as-of","2026-12-09",
                     "--cache",str(self.cache)]
                for k,v in row["params"].items():cmd.extend(("--"+k,str(v)))
                result=json.loads(subprocess.check_output(cmd,cwd=ROOT,text=True))
                self.assertEqual(result["ipf_payment"]["status"],"conditional_on_verified_final_claim")
                self.assertEqual({k:result["ipf_payment"][k] for k in row["expected"]},row["expected"])
                self.assertEqual(result["source_rows"][0]["provider"],row["params"]["ccn"])


if __name__=="__main__":
    unittest.main()
