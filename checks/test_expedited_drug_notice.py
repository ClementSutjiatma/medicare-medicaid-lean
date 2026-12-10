import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from payment_review import read_registry, select

PREFIX="medicare-partd-expedited-notice-"
FRIDAYS={2009:"2009-10-02",2026:"2026-07-10"}
BASE="third-calendar-day written confirmation after Friday oral denial"


class ExpeditedDrugNotice(unittest.TestCase):
    def review(self, year=2026, day=None, case=BASE, **updates):
        method=PREFIX+str(year)
        fixtures=json.loads((ROOT/"checks/payment-cases.json").read_text())
        facts=fixtures[method]["examples"][case] | updates
        cmd=[sys.executable,"scripts/payment_review.py","calculate",method,"--as-of","2026-12-09",
             "--event","request="+(day or FRIDAYS[year])]
        for field,value in facts.items():
            cmd.extend(["--input",f"{field}={value}"])
        return json.loads(json.loads(subprocess.check_output(cmd,cwd=ROOT))["calculations"][0]["lean_output"])

    def test_edition_and_evidence_windows(self):
        sources,methods=read_registry()
        for year,first,last in [(2009,"2009-10-01","2010-01-01"),(2026,"2026-07-06","2026-12-10")]:
            method=methods[PREFIX+str(year)]
            for audience in ("reviewer","public"):
                def run(event,cutoff):
                    return select(method,sources,{"request":event},cutoff,audience)["status"]
                self.assertEqual(run(first,"2026-12-09"),"sources_selected")
                self.assertEqual(run(first,"2026-12-08"),"unresolved")
                self.assertEqual(run(last,"2026-12-09"),"unresolved")

    @unittest.skipUnless(shutil.which("lake"),"Requires Lean")
    def test_edition_change_and_content(self):
        case="fully favorable oral notice without a documented mailing"
        old=self.review(2009,case=case)
        modern=self.review(2026,case=case)
        self.assertEqual(old["mailing"],"no-paragraph-b-confirmation-for-this-outcome")
        self.assertEqual(modern["mailing"],"missing-after-third-calendar-day")
        self.assertEqual(old["initial_notice_content"]["present"],["specific-reasons","understandable"])
        self.assertEqual(modern["initial_notice_content"]["present"],["approval-conditions","readable","understandable"])
        for y in (2009,2026):
            adverse=self.review(y,case="missing rights and unreadable record")
            first=adverse["initial_notice_content"]
            self.assertIn("redetermination-right",first["missing"])
            self.assertIn("understandable",first["unverified"])
            self.assertIn("expedited-request-right",first["unverified"])
            self.assertEqual(adverse["written_confirmation_content"]["status"],"listed-elements-met")
            self.assertIn("other-cms-requirements" if y==2009 else "approved-language",first["unverified"])

    @unittest.skipUnless(shutil.which("lake"),"Requires Lean")
    def test_initial_decision_and_mailing_can_disagree(self):
        for y in (2009,2026):
            ontime=self.review(y)
            self.assertEqual(ontime["initial_decision"],"within-established-limit")
            self.assertEqual(ontime["mailing"],"mailed-within-three-calendar-days")
            late=self.review(y,enrollee_confirmation_mailed_minute="5760")
            self.assertEqual(late["mailing"],"mailed-late")
            self.assertEqual(late["initial_notice_all_required"],"within-established-limit")
            delayed=self.review(y,all_recipient_notice_minute="1500")
            self.assertEqual(delayed["initial_notice_all_required"],"late")
            self.assertEqual(delayed["mailing"],"mailed-within-three-calendar-days")
            self.assertEqual(self.review(y,case="first notice in writing")["mailing"],"first-notice-written")

    @unittest.skipUnless(shutil.which("lake"),"Requires Lean")
    def test_calendar_clock_change_and_incomplete_evidence(self):
        calendar={"basis":"documented-local-dates","through":"2026-11-03","first":"2026-10-30","mailed":"2026-11-02"}
        result=self.review(day="2026-10-30",clock=json.dumps(calendar),enrollee_confirmation_mailed_minute="5810")
        self.assertEqual(result["mail_due_local_date"],"2026-11-02")
        self.assertEqual(result["mailing"],"mailed-within-three-calendar-days")
        del calendar["mailed"]
        self.assertEqual(self.review(day="2026-10-30",clock=json.dumps(calendar))["mailing"],"mail-local-date-unresolved")
        missing=self.review(outcome="unknown",initial_content="unknown",enrollee_confirmation_mailed_minute="unknown",confirmation_content="unknown")
        self.assertEqual(missing["initial_notice_content"]["status"],"criteria-unresolved")
        self.assertEqual(missing["mailing"],"mailing-event-unresolved")
        self.assertEqual(self.review(2009,outcome="unknown")["mailing"],"trigger-unresolved")
        self.assertEqual(self.review(2009,kind="exception",statement_minute="none-through-review")["initial_decision"],"deadline-unresolved")
        self.assertEqual(self.review(2009,kind="exception",statement_minute="none-through-review")["mailing"],"mailed-within-three-calendar-days")

    @unittest.skipUnless(shutil.which("lake"),"Requires Lean")
    def test_unavailable_record_and_missing_events(self):
        self.assertEqual(self.review(record="2026-12-10/late")["status"],"unresolved")
        self.assertEqual(self.review(evidence_mode="verified-record",record="2026-07-10/early")["status"],"unresolved")
        self.assertEqual(self.review(enrollee_confirmation_mailed_minute="1")["status"],"unresolved")
        missing=self.review(reviewed_through_minute="5759",enrollee_confirmation_mailed_minute="none-through-review",
                            confirmation_content="unknown")
        self.assertEqual(missing["mailing"],"open-at-review")
