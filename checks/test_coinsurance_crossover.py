import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import corroboration, read_registry, select

NOTICE = "nv-hospital-crossover-reprocessing-2864"
ID = "id-qmb-december-2015"
SD = "sd-qmb-drg-reconciliation"
DE = "de-qmb-plan-crossover"


class Chronology(unittest.TestCase):
    def test_original_processing_and_notice_are_independent(self):
        sources, methods = read_registry()
        for day in ["2019-02-04", "2021-11-15"]:
            e = {"original_processing": day}
            self.assertEqual(select(methods[NOTICE], sources, e, "2022-08-08", "public")["status"], "unresolved")
            self.assertEqual(select(methods[NOTICE], sources, e, "2022-08-09", "public")["status"], "sources_selected")
            self.assertEqual(select(methods[NOTICE], sources, e, "2022-08-09", "reviewer")["status"], "unresolved")
        for day in ["2019-02-03", "2021-11-16"]:
            self.assertEqual(select(methods[NOTICE], sources, {"original_processing": day}, "2026-12-09")["status"], "unresolved")
        reports = corroboration(methods[NOTICE], sources, "2022-08-09", "public")["available_validation_sources"]
        self.assertEqual([r["id"] for r in reports], ["nv-notice-2864-reprocess"])
        self.assertIsNone(reports[0]["reported_history"]["individual_claim_outcome"])

    def test_idaho_submission_and_approval_dates(self):
        sources, methods = read_registry()
        source = sources["id-spa-15-0009-coordination"]
        self.assertEqual((source["effective_from"], source["received_on"], source["approved_on"], source["digital_signature_on"]),
                         ("2015-12-02", "2015-12-31", "2016-02-24", "2016-02-26"))
        e = {"service": "2015-12-02", "claim_submission": "2015-12-02"}
        self.assertEqual(select(methods[ID], sources, e, "2026-12-09")["status"], "sources_selected")
        self.assertEqual(select(methods[ID], sources, e | {"claim_submission":"2015-12-01"}, "2026-12-09")["status"], "unresolved")
        self.assertEqual(select(methods[ID], sources, e, "2016-02-24")["status"], "unresolved")


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean")
class Payments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((ROOT / "checks/payment-cases.json").read_text())

    def calc(self, method, name, *, as_of="2026-12-09", audience="reviewer", **changes):
        row = self.rows[method]
        args = [sys.executable, "scripts/payment_review.py", "calculate", method, "--audience", audience, "--as-of", as_of]
        for field, value in row["events"].items():
            args.extend(["--event", f"{field}={value}"])
        for field, value in (row["examples"][name] | changes).items():
            args.extend(["--input", f"{field}={value}"])
        run = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=True)
        return json.loads(json.loads(run.stdout)["calculations"][0]["lean_output"])

    def test_alaska_hospital_excludes_noncrossover_classes(self):
        key = "ak-qmb-hospital-exception"
        self.assertEqual(self.calc(key, "inpatient gap")["medicaid_cents"], 1000)
        self.assertEqual(self.calc(key, "outpatient Medicare equals state")["medicaid_cents"], 0)
        for change in [dict(service_class="office-B"), dict(same_unit_state_allowance="unknown"), dict(program="nv-qmb-only"),
                       dict(facts_verified="no"), dict(membership_record="2026-12-10/future"),
                       dict(remittance_record="2026-12-01/before-service"), dict(coverage_through="2026-12-02")]:
            self.assertEqual(self.calc(key, "inpatient gap", **change)["status"], "unresolved")

    def test_delaware_payment_and_reporting(self):
        self.assertEqual(self.calc(DE, "Medicare-only")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(DE, "zero inpatient")["medicaid_cents"], 0)
        self.assertIn("denies", self.calc(DE, "zero responsibility denied")["detail"])
        a = self.calc("de-qmb-outpatient-upl", "positive payment excluded from UPL", observed_medicaid=1500)
        self.assertEqual((a["medicaid_cents"], a["observed_excess_cents"], a["include_line_in_outpatient_upl"]), (1300, 200, False))
        self.assertIsNone(self.calc(DE, "covered professional")["include_line_in_outpatient_upl"])

    def test_idaho_starred_and_unstarred_table_cells(self):
        for name, due in [("QMB-plus SNF exceeds sharing", 3500), ("QMB-only SNF unstarred", 2000),
                          ("QMB-plus office", 500), ("QMB-only office", 2000), ("plus SNF Medicare exceeds rate", 0)]:
            row = self.calc(ID, name)
            self.assertEqual((row["medicaid_cents"],row["beneficiary_medicare_sharing_cents"]), (due,0))

    def test_nevada_ordinary_missing_rate_and_specific_psychiatric_unit(self):
        nv = "nv-qmb-fee-limits"
        self.assertEqual(self.calc(nv, "confirmed no state rate")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(nv, "ordinary office", same_unit_state_allowance="unknown")["status"], "unresolved")
        psy = "nv-qmb-inpatient-psychiatric"
        self.assertEqual(self.calc(psy, "deductible cap")["medicaid_cents"], 1000)
        self.assertEqual(self.calc(psy, "limited gap age 64")["medicaid_cents"], 400)
        for age in ["unknown", 20, 65]:
            self.assertEqual(self.calc(psy, "deductible cap", age=age)["status"], "unresolved")

    def test_south_dakota_claim_class_and_source_boundaries(self):
        row = self.calc(SD, "large DRG gap capped", observed_medicaid=173600)
        self.assertEqual((row["medicaid_cents"], row["approved_plan_medicare_sharing_cents"], row["observed_excess_cents"]),
                         (173600, 200000, 0))
        row = self.calc(SD, "instruction exceeds actual sharing")
        self.assertEqual((row["medicaid_cents"],row["drg_state_instruction_cents"],row["observed_excess_cents"]),(None,50000,None))
        self.assertIsNone(self.calc(SD, "equal amounts not specified")["drg_state_instruction_cents"])
        snf = "sd-qmb-snf-daily"
        self.assertEqual(self.calc(snf, "day 100")["medicaid_cents"], 21700)
        for day in [20, 101]:
            self.assertEqual(self.calc(snf, "day 21", benefit_day=day)["status"], "unresolved")
        self.assertEqual(self.calc("sd-qmb-office", "office shares paid in full")["medicaid_cents"], 2000)

    def test_nevada_original_remittance_is_not_a_later_payment(self):
        opts = dict(as_of="2022-08-09", audience="public")
        row = self.calc(NOTICE, "underpaid outpatient fits published criteria", **opts)
        self.assertTrue(row["matches_announced_reprocessing_criteria"])
        self.assertFalse(row["individual_adjustment_verified"])
        self.assertIsNone(row["additional_medicaid_payment_cents"])
        for name in ["inpatient paid at cap excluded", "equal state allowance excluded", "other claim type excluded"]:
            self.assertFalse(self.calc(NOTICE, name, **opts)["matches_announced_reprocessing_criteria"])
        self.assertEqual(self.calc(NOTICE, "underpaid outpatient fits published criteria", **opts,
                                   remittance_record="2022-08-10/later")["status"], "unresolved")
