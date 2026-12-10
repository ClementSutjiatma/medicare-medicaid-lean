import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import read_registry, select

BEFORE = "medicare-irf-pai-before-repeal"
AFTER = "medicare-irf-pai-after-repeal"


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lake")
class AssessmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources, cls.methods = read_registry()
        cls.fixtures = json.loads((ROOT / "checks/payment-cases.json").read_text())

    def price(self, method, *, discharge=None, cutoff="2026-12-09", **changes):
        example = self.fixtures[method]
        facts = next(iter(example["examples"].values())) | changes
        day = discharge or example["events"]["discharge"]
        args = ["lake", "--quiet", "exe", "payments", method, *day.split("-"), cutoff]
        args += [str(facts[k]) for k in self.methods[method]["inputs"]]
        return json.loads(subprocess.run(args, cwd=ROOT, check=True, capture_output=True, text=True).stdout)

    def test_pricer_2017_and_component_rounding(self):
        result = self.price(BEFORE)
        self.assertEqual((result["late_reduction_cents"], result["pps_after_assessment_adjustment_cents"]), (488668, 1466004))
        self.assertEqual(self.price(BEFORE, transmission="2017-10-27")["late_reduction_cents"], 0)
        self.assertEqual(self.price(BEFORE, waiver="granted")["late_reduction_cents"], 0)
        self.assertEqual(self.price(BEFORE, waiver="unknown")["status"], "historic_waiver_unresolved")
        self.assertEqual(self.price(BEFORE, components_cents="2/2/2/2")["late_reduction_cents"], 4)

    def test_discharge_controls_repeal_not_transmission_or_implementation(self):
        result = self.price(AFTER, discharge="2017-10-01",processing="2017-10-29",
                            transmission="2017-10-29",facts_record="2017-10-29/example",
                            components_cents="883566/56902/0/974925",waiver="unknown")
        self.assertEqual((result["late_reduction_cents"],result["pps_after_assessment_adjustment_cents"]), (0,1915393))
        self.assertEqual(self.price(BEFORE, discharge="2017-10-01")["status"], "outside_reviewed_discharge_period")
        self.assertEqual(self.price(AFTER, discharge="2017-09-30")["status"], "outside_reviewed_discharge_period")
        self.assertEqual(self.price(AFTER)["pps_after_assessment_adjustment_cents"], 1747072)

    def test_missing_assessment_unknown_and_case_mix_change(self):
        for method in [BEFORE, AFTER]:
            with self.subTest(method=method):
                self.assertIsNone(self.price(method,response="missing",transmission="none",repository_hipps="none")["pps_after_assessment_adjustment_cents"])
                self.assertEqual(self.price(method,response="missing")["status"], "inconsistent_assessment_record")
                self.assertEqual(self.price(method,response="unknown")["status"], "assessment_record_unresolved")
                self.assertEqual(self.price(method,repository_hipps="B0101")["status"], "reprice_selected_hipps")
                self.assertEqual(self.price(method,repository_hipps="B0101",priced_hipps="B0101")["pricing_hipps"], "B0101")
                self.assertEqual(self.price(method,submitted_hipps="A5001",priced_hipps="A5001")["pricing_hipps"], "A5001")
                self.assertEqual(self.price(method,repository_hipps="ZZZZZ")["pricing_hipps"], "A0101")

    def test_separate_record_times_and_other_claim_scope(self):
        for changes, required in [
            ({"cutoff":"2025-02-11"}, "claim_record_unavailable"),
            ({"facts_record":"2025-02-11/x"}, "claim_record_unavailable"),
            ({"transmission":"2025-02-13"}, "inconsistent_assessment_record"),
            ({"processing":"2024-12-01"}, "claim_record_unavailable"),
            ({"scope":"medicare-advantage"}, "claim_scope_unresolved"),
            ({"components_cents":"100/unknown/0/0"}, "verified_components_required"),
        ]:
            with self.subTest(changes=changes):
                self.assertEqual(self.price(AFTER, **changes)["status"], required)

    def test_registered_access_and_repeal_dates(self):
        s = self.sources["irf-pai-fr2017"]
        self.assertEqual((s["public_by"]["date"],s["effective_from"],s["reviewer_by"]["date"]),
                         ("2017-08-03","2017-10-01","2026-12-09"))
        self.assertEqual(self.sources["irf-pai-cr10125"]["implementation_on"],"2017-10-02")
        for m, d, off in [(BEFORE,"2017-09-30","2017-10-01"),(AFTER,"2017-10-01","2017-09-30")]:
            self.assertEqual(select(self.methods[m], self.sources, {"discharge":d}, "2026-12-09")["status"], "sources_selected")
            self.assertEqual(select(self.methods[m], self.sources, {"discharge":off}, "2026-12-09")["status"], "unresolved")
            self.assertEqual(select(self.methods[m], self.sources, {"discharge":d}, "2019-01-01")["status"], "unresolved")


if __name__ == "__main__":
    unittest.main()
