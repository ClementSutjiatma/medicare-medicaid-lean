import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from payment_review import read_registry, select


class DrugDecision(unittest.TestCase):
    def test_publication_service_and_access(self):
        sources, methods = read_registry()
        m = methods["medicare-partd-expedited-determination-2026"]
        for request, cutoff, status in [("2026-07-05","2026-12-09","unresolved"),
                                        ("2026-07-06","2026-07-06","unresolved"),
                                        ("2026-07-06","2026-12-09","sources_selected")]:
            self.assertEqual(select(m,sources,{"request":request},cutoff)["status"],status)

    def run_case(self, year, **changes):
        method = f"medicare-partd-expedited-determination-{year}"
        case = json.loads((ROOT/"checks/payment-cases.json").read_text())[method]
        facts = case["examples"]["ordinary notice exactly at 24 elapsed hours"] | changes
        cmd = [sys.executable,"scripts/payment_review.py","calculate",method,"--as-of","2026-12-09",
               "--event","request="+case["events"]["request"]]
        for name,value in facts.items():
            cmd.extend(["--input",f"{name}={value}"])
        run = subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,check=True)
        return json.loads(json.loads(run.stdout)["calculations"][0]["lean_output"])

    @unittest.skipUnless(shutil.which("lake"),"requires Lean")
    def test_favorable_late_notice_and_referral_are_independent(self):
        self.assertEqual(self.run_case(2026)["all_recipient_notice"],"within-limit")
        late = dict(decision_minute=1450,notice_minute=1460)
        new = self.run_case(2026, **late)
        self.assertTrue(new["deemed_adverse_on_established_clock"])
        self.assertTrue(new["guidance_consider_favorable_effectuation"])
        self.assertEqual(new["ire_forwarding"],"missed")
        self.assertFalse(self.run_case(2009,**late)["guidance_consider_favorable_effectuation"])
        boundary = self.run_case(2026,decision_minute=2880,notice_minute=2880,ire_forwarded_minute=2880)
        self.assertFalse(boundary["guidance_consider_favorable_effectuation"])
        self.assertEqual(boundary["ire_forwarding"],"within-limit")

    @unittest.skipUnless(shutil.which("lake"),"requires Lean")
    def test_exceptions_and_medical_exigency(self):
        facts = dict(kind="exception",statement_minute="none-through-review",decision_minute="none-through-review",
                     notice_minute="none-through-review",outcome="no-decision",reviewed_through_minute=24500)
        self.assertEqual(self.run_case(2009,**facts)["status"],"statement-clock-unresolved-in-this-edition")
        self.assertEqual(self.run_case(2026,**facts)["outer_limit_minutes"],22440)
        self.assertEqual(self.run_case(2026,**(facts|{"statement_minute":22000}))["outer_limit_minutes"],22440)
        self.assertEqual(self.run_case(2026,**(facts|{"statement_minute":20}))["outer_limit_minutes"],1460)
        clinical = self.run_case(2026,medical_deadline_minute=1000)
        self.assertEqual(clinical["effective_deadline_minutes"],1000)
        self.assertTrue(clinical["deemed_adverse_on_established_clock"])

    @unittest.skipUnless(shutil.which("lake"),"requires Lean")
    def test_unseen_or_impossible_case_history(self):
        for update in ({"record":"2026-12-10/file"},{"decision_minute":1441},{"scope":"reimbursement"},
                       {"record":"2026-07-10/too-early"},{"clock":"offset-changed"},{"notice_minute":"unknown"}):
            self.assertEqual(self.run_case(2026,**update)["status"],"unresolved")
