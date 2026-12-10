import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import read_registry, select

SC11 = "sc-qmb-august-2011-processing"
SC = "sc-qmb-comparison-base"
NH = "nh-qmb-form-and-facility"


class SourceDates(unittest.TestCase):
    def test_sc_transition_is_keyed_to_processing(self):
        sources, methods = read_registry()
        event = {"service": "2011-08-08", "processing":"2011-08-09"}
        self.assertEqual(select(methods[SC11], sources, event, "2026-12-09")["status"], "sources_selected")
        self.assertEqual(select(methods[SC11], sources, event | {"processing":"2011-08-08"}, "2026-12-09")["status"], "unresolved")
        self.assertEqual(select(methods[SC11], sources, event, "2011-10-17", "reviewer")["status"], "unresolved")
        self.assertEqual(sources["sc-spa-11-012-processing-2011"]["approved_on"], "2011-10-17")


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean")
class Pay(unittest.TestCase):
    def calc(self, method, example, **changes):
        cases = json.loads((ROOT / "checks/payment-cases.json").read_text())[method]
        args = [sys.executable, "scripts/payment_review.py", "calculate", method, "--as-of", "2026-12-09"]
        for k,v in cases["events"].items():
            args.extend(["--event", f"{k}={v}"])
        for k,v in (cases["examples"][example] | changes).items():
            args.extend(["--input", f"{k}={v}"])
        res = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=True)
        return json.loads(json.loads(res.stdout)["calculations"][0]["lean_output"])

    def test_kansas_class_and_evidence(self):
        ks = "ks-qmb-spa17-012"
        self.assertEqual(self.calc(ks, "comparable state rate")["medicaid_cents"],1000)
        self.assertEqual(self.calc(ks, "Medicare-only paid")["medicaid_cents"],2000)
        for changes in [dict(same_unit_state_amount="unknown"),dict(program="ks-slmb"),dict(facts_verified="no"),
                        dict(remittance_record="2026-12-10/later"),dict(coverage_through="2026-12-02")]:
            self.assertEqual(self.calc(ks,"comparable state rate",**changes)["status"],"unresolved")

    def test_mississippi_distinct_facilities_and_exhaustion(self):
        ms = "ms-qmb-part-a-b-sharing"
        for name,payment in [("inpatient hospital",2000),("SNF",1000),("hospice zero",0),("home health",1200),
                             ("verified exhausted state limit",0)]:
            self.assertEqual(self.calc(ms,name)["medicaid_cents"],payment)

    def test_new_hampshire_labeled_disagreement(self):
        for name,values in [("SNF divergent",(2000,3500,None)),("CMS-1500 lower state rate",(1000,2000,None)),
                            ("UB04 both full",(2000,2000,2000)),("CMS-1500 agrees at zero",(0,0,0))]:
            out=self.calc(NH,name)
            self.assertEqual((out["nh_form_notice_cents"],out["nh_general_manual_cents"],out["medicaid_cents"]),values)
            self.assertIsNone(out["observed_excess_cents"])

    def test_south_carolina_comparison_basis_and_processing(self):
        self.assertEqual(self.calc(SC,"Medicare-only partial")["medicaid_cents"],1500)
        self.assertEqual(self.calc(SC,"Medicare-only above benchmark")["medicaid_cents"],0)
        self.assertEqual(self.calc(SC11,"service before change processed on new rule")["medicaid_cents"],1500)
        self.assertEqual(self.calc(SC,"Medicare-only partial",medicare_approved=10001,coinsurance=1501)["status"],"unresolved")
