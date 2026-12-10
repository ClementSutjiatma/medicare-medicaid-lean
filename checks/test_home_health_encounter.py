"""Initial home health certification, performer transition and source-access clocks."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import corroboration, read_registry, select

PREFIX = "medicare-home-health-initial-encounter-"
FIXTURES = json.loads((ROOT / "checks/payment-cases.json").read_text())


class HomeHealthEncounter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources, cls.methods = read_registry()

    def review(self, year=2025, day=None, cutoff="2026-12-09", audience="reviewer", **changed):
        method = PREFIX + str(year)
        fixture = FIXTURES[method]
        context = {"events": {"start_of_care": day or fixture["events"]["start_of_care"]},
                   "audience": audience, "as_of": cutoff}
        fields = fixture["examples"]["different outpatient physician"] | changed
        command = ["lake", "--quiet", "exe", "payments", "review-context", json.dumps(context), method]
        command.extend(fields[k] for k in self.methods[method]["inputs"])
        return json.loads(subprocess.check_output(command, cwd=ROOT, text=True))

    def test_physical_encounter_and_amendment(self):
        self.assertEqual(self.review()["performer"], "unmet")
        self.assertEqual(self.review(2026)["status"], "supported")
        self.assertEqual(self.review(relationship="privileged-direct")["status"], "supported")
        self.assertEqual(self.review(performer="np", relationship="certifier")["status"], "supported")
        self.assertEqual(self.review(performer="pa", practice_support="yes")["performer"], "unassessed")
        self.assertEqual(self.review(2026, performer="pa", practice_support="yes")["performer"], "supported")
        self.assertEqual(self.review(performer="cnm", state_authority="yes", practice_support="no")["performer"], "unmet")
        self.assertEqual(self.review(2026, performer="cnm", state_authority="yes", practice_support="no")["performer"], "supported")
        self.assertEqual(self.review(2026, performer="cnm", state_authority="unknown")["performer"], "unassessed")

    def test_inclusive_dates_and_recorded_date(self):
        for date,expected in [("2025-01-15","supported"), ("2025-01-14","unmet"),
                              ("2025-05-15","supported"), ("2025-05-16","unmet")]:
            with self.subTest(encounter=date):
                x = self.review(encounter=date, documented_encounter=date, certification_signed="2025-05-16",
                                record="2025-05-17/2025-05-17/certified", relationship="certifier")
                self.assertEqual(x["encounter_window"], expected)
        for doc,expected in [("missing-in-reviewed-packet","unmet"), ("unknown","unassessed"),
                             ("2025-04-16","unmet")]:
            self.assertEqual(self.review(documented_encounter=doc)["encounter_date_documentation"], expected)

    def test_transition_and_independent_clinical_evidence(self):
        x = self.review(2026, day="2026-01-02", encounter="2025-12-28", certification_signed="2026-01-03",
                        documented_encounter="2025-12-28")
        self.assertEqual((x["encounter_window"],x["performer"],x["status"]), ("supported","unassessed","unassessed"))
        x = self.review(2026, primary_reason="no", signed_by_plan_author="unknown")
        self.assertEqual((x["primary_reason"],x["plan_author_signature"],x["performer"],x["status"]),
                         ("unmet","unassessed","supported","unmet"))
        self.assertEqual(self.review(2026, certification_signed="unknown")["status"],"unassessed")
        self.assertEqual(self.review(2026, certification_signed="2026-04-14")["certification_timing"],"unassessed")
        self.assertEqual(self.review(2026, prompt_certification="unknown")["certification_timing"],"unassessed")
        for scope in ["recertification","death-before-encounter","telehealth"]:
            self.assertEqual(self.review(2026, scope=scope), {"status":"unassessed"})

    def test_rule_and_record_publication_boundaries(self):
        method = self.methods[PREFIX+"2026"]
        def status(day,cutoff,audience):
            return select(method, self.sources, {"start_of_care":day}, cutoff,audience)["status"]
        self.assertEqual(status("2026-01-01","2025-12-01","public"),"unresolved")
        self.assertEqual(status("2026-01-01","2025-12-02","public"),"sources_selected")
        self.assertEqual(status("2025-12-31","2026-12-09","reviewer"),"unresolved")
        self.assertEqual(status("2026-01-01","2026-12-08","reviewer"),"unresolved")
        self.assertEqual(status("2026-01-01","2026-12-09","reviewer"),"sources_selected")
        self.assertEqual(self.review(2026, cutoff="2026-05-02", audience="public"), {"status":"unassessed"})
        self.assertEqual(self.review(2026, cutoff="2026-05-03", audience="public")["status"], "supported")
        self.assertEqual(self.review(2026, encounter="2026-05-04"), {"status":"unassessed"})
        for cutoff,expected in [("2014-04-08",False),("2014-04-09",True)]:
            packet=corroboration(method,self.sources,cutoff,"public")
            self.assertEqual("hh-face-oig-2014" in {r["id"] for r in packet["available_validation_sources"]}, expected)


if __name__ == "__main__":
    unittest.main()
