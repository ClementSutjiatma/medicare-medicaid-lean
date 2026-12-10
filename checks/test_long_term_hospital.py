import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from long_term_hospital import factors,METHOD,IP,number,single,Unresolved
from payment_review import read_registry,select

OBS="2026-12-09"
DATA=json.loads((ROOT/"checks/ltch-pricer-fy2025.json").read_text())
CACHE=os.environ.get("PAYMENT_EVIDENCE_DIR")


class LongTermHospital(unittest.TestCase):
    def setUp(self):
        self.sources,methods=read_registry()
        self.method=methods[METHOD]

    def calculate(self,inputs,ds="2025-01-15",cutoff=OBS):
        binary=ROOT/".lake/build/bin/payments"
        if not binary.exists():self.skipTest("Build payments with the pinned Lake toolchain first.")
        return json.loads(subprocess.check_output([str(binary),METHOD,*ds.split("-"),cutoff,
            *(str(inputs[k]) for k in self.method["inputs"])],text=True))

    @unittest.skipUnless(CACHE,"Set PAYMENT_EVIDENCE_DIR to verify the CMS source rows.")
    def test_official_pricer(self):
        for w in DATA:
            with self.subTest(w["name"]):
                c=w["claim"];f,refs=factors(Path(CACHE),self.sources,w["ccn"],c["drg"],w["discharge"])
                if w["dpp_sensitivity"]:f["dpp"]="yes"
                l=self.calculate(c|f,w["discharge"])
                self.assertEqual(l["status"],"conditional_on_verified_final_claim")
                self.assertEqual(l["total_cents"],w["total_cents"])
                self.assertEqual(l["outlier_cents"],w["outlier_cents"])
                self.assertEqual(l["dpp_adjustment_cents"],w["dpp_adjustment_cents"])
                self.assertEqual(w["calculation_version"],"2025.1")
                self.assertEqual(len(refs),5)

    def test_date_and_fact_gates(self):
        c=json.loads((ROOT/"checks/payment-cases.json").read_text())[METHOD]["examples"]["icu-full"]
        for delta in (dict(direct="yes",prior_discharge="none"),dict(prior_discharge="2024-12-25"),
                      dict(facts_record="2026-12-10/future"),dict(facts_record="2025-01-14/pre-final"),
                      dict(ordinary_facts="unknown"),dict(dpp="unknown"),dict(drg="9999"),
                      dict(vent="unknown"),dict(days=0),dict(grouper="42.1"),dict(ccr_1000=1369)):
            with self.subTest(delta=delta):self.assertEqual(self.calculate(c|delta)["status"],"unresolved")
        c=c|dict(icu_days=2)
        self.assertTrue(self.calculate(c)["route"].startswith("site-neutral"))
        self.assertTrue(self.calculate(c|dict(icu_days=3))["route"].startswith("standard"))
        self.assertTrue(self.calculate(c|dict(prior_discharge="2024-12-27",icu_days=3))["route"].startswith("standard"))

    def test_visibility(self):
        source=self.sources["ltch-cn-fy25"];ins=self.sources["ltch-cn-inspection"]
        self.assertEqual((source["effective_from"],source["public_by"]["date"],source["reviewer_by"]["date"]),
                         ("2024-10-01","2024-10-02",OBS))
        self.assertEqual(ins["public_by"]["date"],"2024-09-27")
        self.assertNotEqual(select(self.method,self.sources,{"discharge":"2025-01-15"},"2025-01-15","reviewer")["status"],"sources_selected")
        self.assertEqual(select(self.method,self.sources,{"discharge":"2025-01-15"},OBS,"reviewer")["status"],"sources_selected")

    @unittest.skipUnless(CACHE,"Set PAYMENT_EVIDENCE_DIR to verify the CMS source rows.")
    def test_ccr_substitution_and_missing_wage_row(self):
        f,refs=factors(Path(CACHE),self.sources,"012006","189","2025-01-15","new-no-report")
        self.assertEqual((f["ccr_1000"],refs[-1]["basis"]),(235,"new-no-report"))
        with self.assertRaises(Unresolved):
            factors(Path(CACHE),self.sources,"122001","189","2025-01-15")
        with self.assertRaises(Unresolved):
            factors(Path(CACHE),self.sources,"012006","999","2025-01-15")

    @unittest.skipUnless(CACHE,"Set PAYMENT_EVIDENCE_DIR to verify the two Table 5 editions.")
    def test_published_weight_correction_sensitivity(self):
        c=json.loads((ROOT/"checks/payment-cases.json").read_text())[METHOD]["examples"]["neutral-ipps"]
        for member,expected_weight,expected_total in (
            ("FY2025 IPPS Final Rule Table 5.txt",12375,711797),
            ("FY2025 IPPS Correction Notice Table 5.txt",12374,711739)):
            row,ref=single(Path(CACHE),self.sources,IP,member,"MS-DRG","189")
            weight=number(row["Weights - 10% Cap Applied"],4)
            self.assertEqual((ref["record"],weight),(151,expected_weight))
            self.assertEqual(self.calculate(c|{"ip_weight_10000":weight})["total_cents"],expected_total)
