"""Historical Minnesota DSH priorities, special weights, ratio caps and signed settlements."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from payment_review import read_registry, select

CARE = "mn-dsh-minnesotacare-priority"
GAMC = "mn-dsh-coordinated-care-pool"
TEMP = "mn-dsh-temporary-uncompensated-settlement"


class History(unittest.TestCase):
    def test_edition_dates_retroactive_approval_and_timezone(self):
        sources, methods = read_registry()
        for src, effective, approval in [
            ("mn-dsh-1011-form","2010-04-01","2010-12-17"),
            ("mn-dsh-1023-plan","2010-07-01","2011-05-04"),
            ("mn-dsh-1122-care-plan","2011-09-01","2012-05-25"),
            ("mn-dsh-1318-care-plan","2013-07-01","2014-09-16")]:
            self.assertEqual((sources[src]["effective_from"],sources[src]["approved_on"]), (effective,approval))
            self.assertIn("America/New_York",sources[src]["reviewer_by"]["evidence"])
        for day, suffix in [("2010-06-30","1011-plan"),("2010-07-01","1023-plan")]:
            p=select(methods[GAMC],sources,{"service_or_admission":day},"2026-12-09")
            self.assertIn("mn-dsh-"+suffix,[r["id"] for r in p["basis"]])
        for name,day,cutoff in [(TEMP,"2011-03-01","2026-12-09"),(CARE,"2011-08-31","2026-12-09"),
                                 (CARE,"2011-10-01","2026-12-09"),(CARE,"2013-07-01","2026-12-08")]:
            self.assertEqual(select(methods[name],sources,{"service_or_admission":day},cutoff)["status"],"unresolved")


@unittest.skipUnless(shutil.which("lake"),"requires pinned Lean")
class Finance(unittest.TestCase):
    def calc(self,method,label,when=None,**overrides):
        case = json.loads((ROOT/"checks/payment-cases.json").read_text())[method]
        date=when or case["events"]["service_or_admission"]
        args=[sys.executable,"scripts/payment_review.py","calculate",method,"--as-of","2026-12-09","--event",f"service_or_admission={date}"]
        for k,v in (case["examples"][label]|overrides).items():args.extend(["--input",k+"="+v])
        return json.loads(json.loads(subprocess.check_output(args,cwd=ROOT))["calculations"][0]["lean_output"])

    def test_session_law_extension_carries_original_funding_wording(self):
        for snap,months,amount,eligible in [("2010-05-20",6,20000000,False),("2010-05-21",9,30000000,True)]:
            args=[sys.executable,"scripts/payment_review.py","calculate","mn-dsh-temporary-enacted-calendar","--as-of","2026-12-09",
                  "--event","statutory_snapshot="+snap,"--input","target_service_date=2011-01-15"]
            r=json.loads(json.loads(subprocess.check_output(args,cwd=ROOT))["calculations"][0]["lean_output"])
            self.assertEqual((r["service_months"],r["printed_funding_reference_months"],r["total_state_appropriation_dollars"]),
                             (months,6,amount))
            self.assertEqual(r["target_service_in_window"],eligible)
            self.assertEqual(r["service_and_funding_wording_differ"],months!=6)
            self.assertIsNone(r["observed_expenditures_cents"])

    def test_prioritize_inpatient_after_state_and_hospital_reservations(self):
        label="both tiers with federal headroom constraint"
        r=self.calc(CARE,label)
        self.assertEqual((r["recognized_inpatient_cents"],r["recognized_outpatient_cents"]),(90000,30000))
        self.assertEqual(r["corresponding_federal_charge_cent_numerator"],600000000)
        self.assertEqual(self.calc(CARE,label,"2013-07-12",residual_hospital_limit_total_cents="10")["recognized_inpatient_cents"],10)
        self.assertEqual(self.calc(CARE,"eligible annual opt-out")["recognized_inpatient_cents"],0)
        self.assertEqual(self.calc(CARE,label,annual_opt_out="yes")["status"],"unresolved")
        self.assertEqual(self.calc(CARE,label,qualifies_for_ordinary_dpa="no",medicaid_inpatient_days="1")["recognized_inpatient_cents"],0)
        self.assertEqual(self.calc(CARE,label,qualifying_obstetricians="0",december_1987_exception="yes")["recognized_inpatient_cents"],90000)
        self.assertEqual(self.calc(CARE,label,other_statewide_obligations="unknown")["status"],"unresolved")

    def test_weight_before_normalization_and_reject_ambiguous_roster(self):
        label="one of four named hospitals weighted 110 percent"
        r=self.calc(GAMC,label)
        self.assertEqual(r["pool_share_cent_numerator"],110000*r["denominator"])
        c=self.calc(GAMC,"target hospital cap limits allocation")
        self.assertEqual(c["status"],"unresolved_cap_allocation")
        self.assertFalse(c["fits_hospital_total_limit"])
        for overrides in [dict(complete_qualifying_roster="no"),dict(statewide_hospital_bases="regions-hospital@2,regions-hospital@1"),
                          dict(target_hospital="missing"),dict(satisfies_additional_ordinary_utilization="no")]:
            self.assertEqual(self.calc(GAMC,label,**overrides)["status"],"unresolved")

    def test_final_signed_settlement_and_entire_pool_ceiling(self):
        r=self.calc(TEMP,"negative final settlement")
        self.assertEqual(r["pool_share_cent_numerator"],60000*r["denominator"])
        self.assertEqual(r["settlement_cent_numerator"],-10000*r["denominator"])
        self.assertFalse(r["final_after_june_30_deadline"])
        self.assertTrue(self.calc(TEMP,"positive additional amount",assessment_date="2011-07-01")["final_after_june_30_deadline"])
        self.assertIsNone(self.calc(TEMP,"quarterly interim")["settlement_cent_numerator"])
        self.assertEqual(self.calc(TEMP,"negative final settlement",available_pool_cents="3000000001")["status"],"unresolved")
        self.assertEqual(self.calc(TEMP,"negative final settlement",total_room_supported_by_original_federal_allotments_cents="5")["status"],
                         "unresolved_cap_allocation")
        self.assertEqual(self.calc(TEMP,"negative final settlement",evidence_record="2011-04-01/too-early")["status"],"unresolved")
