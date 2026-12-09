"""State PPS, managed-care exclusions, overpayment recovery, and statutory dates."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from payment_review import read_registry,select

RATE="hi-health-center-qi2603-medical"
Q="hi-health-center-quarterly-wrap"
A="hi-health-center-annual-wrap"

class Authority(unittest.TestCase):
    def test_law_approval_service_memo_and_access_dates_are_independent(self):
        src, methods=read_registry()
        act=src["hi-special-session-act8-wrap"]
        plan=src["hi-spa-08-007-health-center-wrap"]
        rate=src["hi-memo-qi2603-nanaikapono-medical"]
        self.assertEqual(act["reported_history"]["section_2_trigger"],"CMS approval of the Hawaii Medicaid state plan")
        self.assertEqual((plan["effective_from"],plan["approved_on"]),("2008-05-14","2010-06-25"))
        self.assertEqual((rate["effective_from"],rate["issued_on"],rate["reviewer_by"]["date"]),("2024-12-17","2026-01-15","2026-12-09"))
        for audience in ("reviewer","public"):
            self.assertEqual(select(methods[RATE],src,{"service":"2024-12-17"},"2026-12-08",audience)["status"],"unresolved")
            self.assertEqual(select(methods[RATE],src,{"service":"2024-12-17"},"2026-12-09",audience)["status"],"sources_selected")

    def test_qi2609_observation_includes_separate_provider_start_dates(self):
        report=json.loads((ROOT/"docs/payment-models/hawaii-health-centers.json").read_text())["observations"][0]
        self.assertLess(report["directory_label_end"],report["directory_label_start"])
        self.assertEqual([r["start"] for r in report["memo_table_rows"]],["2026-01-15","2026-01-16"])
        self.assertTrue(all(r["through"]=="2026-12-31" for r in report["memo_table_rows"]))
        self.assertIsNone(report["official_pdf_sha256"])


@unittest.skipUnless(shutil.which("lake"),"requires pinned Lean")
class Payment(unittest.TestCase):
    def calc(self,method,label,events=None,**inputs):
        spec=json.loads((ROOT/"checks/payment-cases.json").read_text())[method]
        args=[sys.executable,"scripts/payment_review.py","calculate",method,"--as-of","2026-12-09"]
        for k,v in (spec["events"]|(events or {})).items():args+=["--event",f"{k}={v}"]
        for k,v in (spec["examples"][label]|inputs).items():args+=["--input",f"{k}={v}"]
        out=subprocess.run(args,cwd=ROOT,text=True,check=True,capture_output=True)
        return json.loads(json.loads(out.stdout)["calculations"][0]["lean_output"])

    def test_published_rates_and_excluded_visit_classes(self):
        for event,rate in [("2024-12-17",38729),("2025-01-01",40085),("2026-01-01",41167)]:
            quote=self.calc(RATE,"three eligible visits",{"service":event})
            self.assertEqual((quote["pps_cents_per_visit"],quote["pps_benchmark_cents"]),(rate,3*rate))
        self.assertEqual(self.calc(RATE,"three eligible visits",visit="dental")["status"],"unresolved")
        self.assertEqual(self.calc(RATE,"three eligible visits",encounter_record="2026-12-10/late")["status"],"unresolved")

    def test_quarterly_negative_risk_and_prior_recoupment(self):
        label="payment to facility after exclusions"
        row=self.calc(Q,label)
        self.assertEqual((row["eligible_mco_cents"],row["due_to_center_cents"],row["quarter_reconciliation_month_yyyymm"]),(260000,100850,202504))
        self.assertTrue(row["action_in_first_following_calendar_month"])
        rec=self.calc(Q,"recovery exceeds next estimate")
        self.assertEqual((rec["due_from_center_cents"],rec["offset_from_next_estimate_cents"],rec["uncollected_after_next_estimate_cents"]),(4150,2000,2150))
        self.assertEqual(self.calc(Q,"negative risk-pool ledger")["eligible_mco_cents"],54000)
        over=self.calc(Q,label,total_net_mco_ledger_cents="600000")
        self.assertEqual(over["due_from_center_cents"],over["state_paid_net_cents"])
        self.assertGreater(over["mco_above_pps_cents"],0)

    def test_annual_final_ledger_and_filing_clock(self):
        row=self.calc(A,"annual recoverable after earlier state return")
        self.assertEqual((row["state_paid_net_cents"],row["due_from_center_cents"]),(147000,6150))
        self.assertIsNone(row["offset_from_next_estimate_cents"])
        self.assertEqual(self.calc(A,"final payment due to facility")["nominal_150th_day_yyyymmdd"],20260530)
        self.assertEqual(self.calc(A,"form-and-instructions clock")["nominal_150th_day_yyyymmdd"],20260710)
        self.assertIsNone(self.calc(A,"unknown timing basis with resolved amount")["nominal_150th_day_yyyymmdd"])

    def test_eligibility_contract_dated_sources_and_disputed_accounts(self):
        label="payment to facility after exclusions"
        bad=[{"agreement":"written-alternative"},{"provider_and_mco_reconciled":"no"},
             {"encounter_batches":"x@2025-04-01@014411@medical@1@QI-2603"},
             {"encounter_batches":"x@2025-03-30@014411@medical@2@QI-2603,x@2025-03-30@014411@medical@2@QI-2603"},
             {"encounter_batches":"x@2025-03-30@014411@medical@1@100/2026-12-09/conflicting"},
             {"provider_record":"2026-12-10/late"},{"state_already_returned_for_period":"40001"}]
        for fields in bad:self.assertEqual(self.calc(Q,label,**fields)["status"],"unresolved")
        self.assertEqual(self.calc(A,"final payment due to facility",annual_report_filed="2026-07-11")["status"],"unresolved")
        self.assertEqual(self.calc(Q,"conditional other provider rate")["pps_benchmark_cents"],320000)
