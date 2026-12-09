import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from payment_review import read_registry, select

METHOD = "medicaid-interstate-provider-enrollment-2029"


class InterstateEnrollment(unittest.TestCase):
    def test_law_date_service_event_and_access(self):
        sources, methods = read_registry(ROOT/"docs/payment-models")
        for event, cutoff, outcome in [("2029-02-02","2026-12-09","unresolved"),
                                       ("2029-02-03","2026-12-09","sources_selected"),
                                       ("2029-02-03","2026-02-03","unresolved"),
                                       ("2035-02-03","2035-02-03","unresolved")]:
            self.assertEqual(select(methods[METHOD],sources,{"decision":event},cutoff)["status"],outcome)

    def review(self, decision="2029-02-03", **updates):
        fixture = json.loads((ROOT/"checks/payment-cases.json").read_text())[METHOD]
        facts = fixture["examples"]["Medicare-screened provider certifying eligibility"] | updates
        cmd = [sys.executable,"scripts/payment_review.py","calculate",METHOD,"--event","decision="+decision,
               "--as-of","2026-12-09"]
        for key,value in facts.items():
            cmd.extend(["--input",f"{key}={value}"])
        result = json.loads(subprocess.check_output(cmd,cwd=ROOT))
        return json.loads(result["calculations"][0]["lean_output"])

    @unittest.skipUnless(shutil.which("lake"),"Requires Lean")
    def test_provider_and_child_are_independent(self):
        self.assertEqual(self.review()["screening_requirement"],"exceeds-statutory-ceiling-review")
        alt = self.review(medicare_route="unknown/unknown/unknown",home_medicaid_route="yes/yes/yes",age="21")
        self.assertEqual((alt["provider_conditions"],alt["individual_conditions"]),("conditions-met","outside-this-provision"))
        self.assertEqual(alt["screening_requirement"],"unassessed-for-this-activity")
        self.assertEqual(self.review(medicare_route="yes/no/yes",home_medicaid_route="no/yes/yes")["provider_conditions"],
                         "outside-this-provision")
        self.assertEqual(self.review(federal_exclusions_clear="no",state_exclusions_clear="unknown")["provider_conditions"],
                         "outside-this-provision")
        self.assertEqual(self.review(provider_home="PR")["provider_conditions"],"outside-this-provision")
        self.assertEqual(self.review(provider_home="unknown")["provider_conditions"],"unresolved")
        self.assertIsNone(self.review()["claim_payment"])

    @unittest.skipUnless(shutil.which("lake"),"Requires Lean")
    def test_actual_enrollment_required_and_intervening_events(self):
        self.assertEqual(self.review()["documented_enrollment_term"],"five-year-term-not-triggered")
        facts = dict(actual_enrollment="2029-02-03",intervening_action="none-through-decision")
        self.assertEqual(self.review("2034-02-02",**facts)["documented_enrollment_term"],"within-five-year-term")
        self.assertEqual(self.review("2034-02-03",**facts)["documented_enrollment_term"],"five-year-term-elapsed")
        for action,expected in [("unknown","continuation-unresolved"), ("excluded@2030-08-11","ended-during-term-excluded")]:
            self.assertEqual(self.review("2031-02-03",**(facts|{"intervening_action":action}))["documented_enrollment_term"],expected)
        self.assertEqual(self.review(evidence_mode="verified-record")["status"],"unresolved")
        self.assertEqual(self.review(record="2026-12-10/late")["status"],"unresolved")


if __name__ == "__main__":
    unittest.main()
