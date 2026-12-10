import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from acute_inpatient import factors,METHOD,Unresolved
from payment_review import read_registry,select

OBS="2026-12-09"
DATA=json.loads((ROOT/"checks/acute-ipps-pricer-fy2025.json").read_text())
CACHE=os.environ.get("PAYMENT_EVIDENCE_DIR")


class AcuteInpatient(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources,methods=read_registry()
        cls.method=methods[METHOD]
        cls.examples=json.loads((ROOT/"checks/payment-cases.json").read_text())[METHOD]["examples"]

    def calculate(self,c,ds="2025-01-15"):
        binary=ROOT/".lake/build/bin/payments"
        if not binary.exists():self.skipTest("Build payments with the pinned toolchain first.")
        return json.loads(subprocess.check_output([str(binary),METHOD,*ds.split("-"),OBS,*[str(c[k]) for k in self.method["inputs"]]],text=True))

    @unittest.skipUnless(CACHE,"Set PAYMENT_EVIDENCE_DIR for the archived CMS files.")
    def test_cms_pricer_components_and_total(self):
        byprovider={}
        for case in DATA:
            with self.subTest(name=case["name"]):
                c=case["claim"];key=(case["ccn"],c["drg"],case["discharge"])
                if key not in byprovider:byprovider[key]=factors(Path(CACHE),self.sources,*key)
                f,refs=byprovider[key];self.assertEqual(len(refs),3)
                result=self.calculate(c|f,case["discharge"])
                self.assertEqual(result["status"],"conditional_on_verified_final_claim")
                ledger=result["cms_pricer_scenario"]
                for k,v in case.items():
                    if k.endswith("_cents"):self.assertEqual(ledger[k],v,k)
                self.assertEqual(case["version"],"2025.1")

    def test_transition_reverses_high_cost_difference(self):
        # Both scenarios independently run in the CMS executable with the identical claim.
        pairs=json.loads((ROOT/"checks/acute-ipps-transition-fy2025.json").read_text())
        for witness in pairs:
            from decimal import Decimal
            name=witness["name"]
            a=int(Decimal(str(witness["ordinary"]["total"]))*100)
            b=int(Decimal(str(witness["with_transition"]["total"]))*100)
            diff={"ordinary":1360,"outlier":-4888}[name]
            result=self.calculate(self.examples[name])
            self.assertEqual((result["ordinary_wage_scenario"]["total_cents"],result["cms_pricer_scenario"]["total_cents"],
                result["wage_scenario_difference_cents"]),(a,b,diff))

    def test_combined_gate(self):
        c=self.examples["outlier"]
        before=self.calculate(c|{"charges_cents":22502282})["cms_pricer_scenario"]
        after=self.calculate(c|{"charges_cents":22502283})["cms_pricer_scenario"]
        self.assertGreater(before["capital_cost_nanodollars"],before["capital_threshold_nanodollars"])
        self.assertEqual((before["capital_outlier_cents"],after["capital_outlier_cents"]),(0,26205))
        self.assertEqual((before["operating_outlier_cents"],after["operating_outlier_cents"]),(0,0))

    def test_claim_and_chronology_gates(self):
        c=self.examples["ordinary"]
        for patch in (dict(drg="789",disposition="acute"),dict(facts_record=OBS+"/unknown"),dict(facts_record="2027-01-01/future"),
                      dict(facts_record="2025-01-14/unfinished-bill"),dict(grouper="42.1"),dict(days=2),
                      dict(op_ccr_1000=1284),dict(cap_ccr_1000=133),dict(ordinary_facts="unknown"),dict(disposition="unknown")):
            with self.subTest(patch=patch):self.assertEqual(self.calculate(c|patch)["status"],"unresolved")
        method=self.method;src=self.sources
        self.assertEqual((src["acute-fy25-ifc"]["effective_from"],src["acute-fy25-ifc"]["public_by"]["date"],
                          src["acute-fy25-ifc"]["reviewer_by"]["date"]),("2024-09-30","2024-10-03",OBS))
        self.assertNotEqual(select(method,src,{"discharge":"2025-01-15"},"2025-01-15","reviewer")["status"],"sources_selected")
        self.assertEqual(select(method,src,{"discharge":"2025-01-15"},OBS,"reviewer")["status"],"sources_selected")

    def test_low_volume_law_follows_discharge(self):
        editions=self.method["source_series"][0]["editions"]
        for ds,expected in (("2024-12-31","acute-low-oct"),("2025-01-01","acute-low-jan"),
                            ("2025-03-31","acute-low-jan"),("2025-04-01","acute-low-apr")):
            packet=select(self.method,self.sources,{"discharge":ds},OBS,"reviewer")
            self.assertEqual(packet["status"],"sources_selected")
            hits={r["id"] for r in packet["basis"]} & set(editions)
            self.assertEqual(hits,{expected})
