"""Claim review after a provider-preventable condition."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import read_registry, select

MEDICARE = "medicare-surgical-error-lines"
MEDICAID = "medicaid-ppc-federal"
FLORIDA = "fl-medicaid-outpatient-ppc-201207"


class PriorKnowledge(unittest.TestCase):
    def test_florida_approval_and_event_dates(self):
        sources, methods = read_registry()
        fl = sources["fl-spa-12-017-ppc"]
        self.assertEqual((fl["effective_from"], fl["approved_on"], fl["reviewer_by"]["date"]),
                         ("2012-07-01", "2014-01-21", "2026-12-09"))
        for service, cutoff, result in (("2012-07-01", "2012-07-01", "unresolved"),
                                        ("2012-06-30", "2026-12-09", "unresolved"),
                                        ("2012-07-01", "2026-12-09", "sources_selected")):
            self.assertEqual(select(methods[FLORIDA],sources,{"service":service},cutoff)["status"], result)


@unittest.skipUnless(shutil.which("lake"), "requires Lean toolchain")
class ClaimDecisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.methods = read_registry()[1]
        cls.cases = json.loads((ROOT / "checks/payment-cases.json").read_text())
        subprocess.run(["lake", "--quiet", "build", "payments"], cwd=ROOT, check=True)

    def decide(self, method, events=None, **changes):
        case = self.cases[method]
        facts = next(iter(case["examples"].values())) | changes
        query = json.dumps({"events":case["events"]|(events or {}),"as_of":"2026-12-09","audience":"reviewer"})
        args = [str(facts[k]) for k in self.methods[method]["inputs"]]
        out = subprocess.check_output([ROOT/".lake/build/bin/payments","review-context",query,method,*args],cwd=ROOT,text=True)
        return json.loads(out)

    def test_separate_services_and_notices(self):
        r = self.decide(MEDICARE)
        self.assertEqual((r["medicare_cents"],r["patient_cents"]), (0,0))
        for relation in ("correct-procedure","unrelated","after-discharge"):
            r = self.decide(MEDICARE,line_relation=relation)
            self.assertTrue(r["status"].endswith("assessOrdinaryCoverage"))
            self.assertIsNone(r["medicare_cents"])
        self.assertIsNone(self.decide(MEDICARE,valid_liability_notice="unknown")["patient_cents"])
        for change in (dict(consent_mismatch="unknown"),dict(exception="qualifying-emergency"),
                       dict(event="wrong-patient",procedure_not_needed="unknown")):
            self.assertIsNone(self.decide(MEDICARE,**change)["medicare_cents"])
        self.assertEqual(self.decide(MEDICARE,line_relation="operating-room-at-error")["status"],"unresolved")
        self.assertEqual(self.decide(MEDICARE,events={"incident":"2025-10-11"},line_relation="operating-room-at-error")["medicare_cents"],0)
        self.assertEqual(self.decide(MEDICARE,facts_record="2026-12-10/unseen")["status"],"unresolved")

    def test_federal_minimum_and_exclusions(self):
        r = self.decide(MEDICAID,condition="wrong-patient",state_plan_match="no")
        self.assertTrue(r["status"].endswith("requiredClassAbsentFromPlan"))
        for change in (dict(inpatient="no"),dict(pediatric_or_obstetric_joint_replacement_dvt_pe="yes")):
            self.assertTrue(self.decide(MEDICAID,**change)["status"].endswith("outsideClass"))
        self.assertIsNone(self.decide(MEDICAID,preexisting_for_this_provider="unknown")["ffp_for_verified_expenditure_attributable_to_ppc"])
        self.assertEqual(self.decide(MEDICAID,preexisting_for_this_provider="yes")["reduction_at_this_provider_cents"],0)

    def test_indicator_and_adjustment(self):
        r = self.decide(FLORIDA,poa="N")
        self.assertEqual((r["appendix_a1_review_indicator"],r["after_ppc_adjustment_cents"],r["ppc_excluded_cents"]),(False,12000,3000))
        r = self.decide(FLORIDA,poa="Y",preexisting_for_this_provider="yes")
        self.assertEqual((r["appendix_a1_review_indicator"],r["ppc_excluded_cents"]),(True,0))
        for change in (dict(directly_attributable_cents=5001),dict(directly_attributable_cents="unknown"),
                       dict(preexisting_for_this_provider="unknown")):
            self.assertIsNone(self.decide(FLORIDA,**change)["after_ppc_adjustment_cents"])
        self.assertEqual(self.decide(FLORIDA,without_condition_cents=15000,directly_attributable_cents="unknown")["ppc_excluded_cents"],0)
