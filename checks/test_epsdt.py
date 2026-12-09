"""Review EPSDT screening and follow-up with separate law and fact cutoffs."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import corroboration, read_registry, select

SCREEN = "ma-medicaid-epsdt-screen"
FOLLOW = "medicaid-epsdt-followup"
DAY = "2025-10-15"
ACCESS = "2026-12-09"


def evaluate(method, **overrides):
    facts = dict(birth_date="2015-10-15", enrollment="full", assistance="scheduling",
                 facts_record=DAY + "/test")
    if method == SCREEN:
        facts.update(request="requested", prior_screen="not-done", interperiodic_need="no")
    else:
        facts.update(purpose="treatment", identified_need="yes", federal_category="yes",
                     necessity="yes", state_plan_lists="no")
    facts.update(overrides)
    cmd = [sys.executable, str(ROOT / "scripts/payment_review.py"), "calculate", method,
           "--event", "service=" + DAY, "--as-of", ACCESS]
    for key, val in facts.items():
        cmd.extend(["--input", key + "=" + val])
    result = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
    return result["calculations"][0]["lean_output"]


class EvidenceTests(unittest.TestCase):
    def test_screen_schedule_and_historical_report_are_separate(self):
        sources, methods = read_registry()
        for method in (SCREEN, FOLLOW):
            result = select(methods[method], sources, {"service": DAY}, ACCESS)
            ids = {s["id"] for s in result["basis"]}
            self.assertEqual(result["status"], "sources_selected")
            self.assertEqual("epsdt-ma-all252" in ids, method == SCREEN)
            self.assertNotIn("epsdt-oig-2007-nine-states", ids)
            self.assertEqual(select(methods[method], sources, {"service": "2026-01-01"}, ACCESS)["status"], "unresolved")
            self.assertEqual(select(methods[method], sources, {"service": DAY}, DAY)["status"], "unresolved")
        def reports(day, audience):
            return corroboration(methods[SCREEN], sources, day, audience)["available_validation_sources"]
        self.assertFalse(reports("2010-05-19", "public"))
        self.assertEqual(reports("2010-05-20", "public")[0]["id"], "epsdt-oig-2007-nine-states")
        self.assertFalse(reports("2010-05-20", "reviewer"))


@unittest.skipUnless(shutil.which("lake"), "Add the pinned Lake toolchain to PATH")
class DecisionTests(unittest.TestCase):
    def test_screen_due_and_independent_clinical_need(self):
        for facts, result in (
            ({}, "annual visit at age 10"),
            ({"birth_date": "2023-04-15"}, "30-month visit"),
            ({"prior_screen": "written-current"}, "omitting the duplicate"),
            ({"prior_screen": "written-current", "interperiodic_need": "yes"}, "necessary interperiodic"),
            ({"prior_screen": "written-current", "interperiodic_need": "unknown"}, "Clinical review"),
            ({"request": "initial", "prior_screen": "unknown"}, "requested initial screening"),
            ({"birth_date": "2025-10-12"}, "newborn discharge history"),
        ):
            with self.subTest(facts=facts):
                self.assertIn(result, evaluate(SCREEN, **facts))

    def test_followup_duty_does_not_depend_on_general_plan_listing(self):
        for listed in ("no", "yes", "unknown"):
            with self.subTest(listed=listed):
                output = evaluate(FOLLOW, state_plan_lists=listed)
                self.assertIn("Cover and arrange medically necessary treatment", output)
                self.assertIn("requested necessary scheduling assistance", output)
        self.assertIn("promptly arrange the necessary diagnostic evaluation", evaluate(FOLLOW, purpose="diagnostic"))
        self.assertIn("Individualized clinical necessity", evaluate(FOLLOW, necessity="unknown"))
        self.assertIn("Establish a coverable section 1905(a)", evaluate(FOLLOW, federal_category="unknown"))
        self.assertIn("duty is unestablished", evaluate(FOLLOW, federal_category="no"))

    def test_birth_benefit_and_clinical_record_access(self):
        for facts, result in (
            ({"birth_date": "2004-10-15"}, "Outside this federal under-21"),
            ({"birth_date": "2004-10-16"}, "Cover and arrange"),
            ({"enrollment": "limited"}, "Limited benefit"),
            ({"facts_record": "2026-12-10/future"}, "Dated facts"),
            ({"facts_record": "unknown"}, "Dated facts"),
        ):
            with self.subTest(facts=facts):
                self.assertIn(result, evaluate(FOLLOW, **facts))


if __name__ == "__main__":
    unittest.main()
