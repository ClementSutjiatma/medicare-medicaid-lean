import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import corroboration, read_registry, select
CASE = "me-crossover-failed-remittances-2001-2003"


class History(unittest.TestCase):
    def test_failure_dates_and_public_court_availability(self):
        sources,methods = read_registry()
        events = {"failure_start":"2001-11-15","failure_end":"2003-08-21"}
        for day,audience,expected in [("2015-01-04","public","unresolved"),("2015-01-05","public","sources_selected"),
                                      ("2015-01-05","reviewer","unresolved"),("2026-12-09","reviewer","sources_selected")]:
            self.assertEqual(select(methods[CASE],sources,events,day,audience)["status"],expected)
        self.assertEqual(select(methods[CASE],sources,events|{"failure_end":"2003-08-22"},"2026-12-09")["status"],"unresolved")
        rows=corroboration(methods[CASE],sources,"2015-01-05","public")["available_validation_sources"]
        self.assertEqual(rows[0]["reported_history"]["medicare_bad_debt_disallowance_dollars"],2859083)
        self.assertIsNone(rows[0]["reported_history"]["owed_medicaid_dollars"])


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean")
class Pricing(unittest.TestCase):
    def calc(self, key, label, *, events=None, as_of="2026-12-09", audience="reviewer", **changes):
        data=json.loads((ROOT/"checks/payment-cases.json").read_text())[key]
        cmd=[sys.executable,"scripts/payment_review.py","calculate",key,"--as-of",as_of,"--audience",audience]
        for k,v in (data["events"]|(events or {})).items():
            cmd.extend(["--event",f"{k}={v}"])
        for k,v in (data["examples"][label]|changes).items():
            cmd.extend(["--input",f"{k}={v}"])
        res=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,check=True)
        return json.loads(json.loads(res.stdout)["calculations"][0]["lean_output"])

    def test_georgia_rates_on_distinct_dates(self):
        ga="ga-qmb-facility-ledger"
        self.assertEqual(self.calc(ga,"DRG 85.6 percent")["medicaid_cents"],560)
        self.assertEqual(self.calc(ga,"outpatient rate limited")["medicaid_cents"],850)
        self.assertIsNone(self.calc(ga,"two hospital caps disagree")["medicaid_cents"])
        for rate in [20000,12500]:
            row=self.calc(ga,"SNF later rate",subsequent_state_amount=rate)
            self.assertIsNone(row["medicaid_cents"])
            self.assertEqual(row["source_benchmark_cents"],18500)
        self.assertEqual(self.calc(ga,"DRG 85.6 percent",state_amount=10001)["status"],"unresolved")

    def test_maine_approval_and_known_failure(self):
        me="me-qmb-listed-providers"
        self.assertEqual(self.calc(me,"listed physician")["medicaid_cents"],2000)
        self.assertEqual(self.calc(me,"verified other provider")["medicaid_cents"],1000)
        res=self.calc(me,"QMB-only hospital divergent",observed_medicaid=1500)
        self.assertEqual((res["source_benchmark_cents"],res["alternate_cents"],res["observed_excess_cents"]),(2000,500,None))
        self.assertEqual(self.calc(me,"QMB-only hospital divergent",program="me-qmb-plus")["status"],"unresolved")
        court=self.calc(CASE,"published First Circuit finding",as_of="2015-01-05",audience="public")
        self.assertEqual(court["reported_medicare_bad_debt_disallowance_cents"],285908300)
        self.assertIsNone(court["medicaid_crossover_amount_owed"])

    def test_new_mexico_assignment_and_drg_billed_charge(self):
        nm="nm-qmb-office-hospital"
        self.assertEqual(self.calc(nm,"ordinary assigned")["medicaid_cents"],700)
        self.assertEqual(self.calc(nm,"DRG limited by bill")["medicaid_cents"],500)
        self.assertIsNone(self.calc(nm,"DRG exceeds actual sharing")["medicaid_cents"])
        for update in [dict(facts_verified="no"),dict(membership_record="2026-12-10/late"),
                       dict(medicare_approved=10001),dict(program="nm-slmb"),dict(service_class="psych-reduction")]:
            self.assertEqual(self.calc(nm,"ordinary assigned",**update)["status"],"unresolved")

    def test_north_dakota_wait_and_receipt(self):
        nd="nd-qmb-professional-filing"
        name="180th day full"
        row=self.calc(nd,name)
        self.assertEqual((row["eomb_to_submission_days"],row["eomb_to_receipt_days"],row["medicaid_cents"]),(60,180,2000))
        self.assertEqual(self.calc(nd,name,provider_submission="2026-08-03")["status"],"unresolved")
        self.assertEqual(self.calc(nd,name,events={"state_receipt":"2026-12-03"})["status"],"unresolved")
        self.assertEqual(self.calc(nd,name,filing_status="pended-on-RA")["status"],"unresolved")
        self.assertEqual(self.calc(nd,"primary exceeds state rate")["medicaid_cents"],0)
        self.assertIsNone(self.calc(nd,"partial gap requires clarification")["medicaid_cents"])

    def test_west_virginia_published_comparisons(self):
        wv="wv-qmb-third-party-payment"
        for ex,amount in [("published $30 illustration with QMB assumptions",3000),
                          ("published zero illustration with QMB assumptions",0),("state gap caps hospital",800)]:
            self.assertEqual(self.calc(wv,ex)["medicaid_cents"],amount)
