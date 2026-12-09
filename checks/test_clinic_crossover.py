"""Replay the sourced facility-class and adjudication-date differences."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import read_registry, select

BEFORE = "wy-fqhc-before-march-2020"
AFTER = "wy-fqhc-processing-march-2020"
HI = "hi-qmb-part-b-provider"
DCB = "dc-qmb-part-b-crossover"
DCA = "dc-qmb-part-a-coinsurance"
MO = "mo-qmb-outpatient-hospital"
LA = "la-qmb-pharmacy-may-2009"


class SourceDates(unittest.TestCase):
    def test_district_stamps_and_directive_date_difference(self):
        sources, _ = read_registry()
        plan = sources["dc-spa-95-04-crossover"]
        self.assertEqual((plan["effective_from"], plan["approved_on"]), ("1995-04-22", "1995-08-23"))
        record = sources["dc-dhcf-qmb-2015-policy"]["reported_history"]
        self.assertEqual((record["cover_effective"], record["body_footer_effective"]), ("2015-03-01", "2014-12-01"))

    def test_wyoming_approval_deployment_effect_and_review(self):
        sources, methods = read_registry()
        plan = sources["wy-spa-16-0013-crossovers"]
        notice = sources["wy-fqhc-march-2020-processing"]
        hist = sources["wy-fqhc-reported-interim-pricing"]
        self.assertEqual((plan["approved_on"], plan["effective_from"]), ("2016-12-02", "2017-01-01"))
        self.assertEqual(notice["effective_from"], "2020-03-01")
        self.assertEqual(hist["sha256"], notice["sha256"])
        self.assertIsNone(hist["reported_history"]["first_incorrect_processing"])
        self.assertEqual(hist["reported_history"]["bulletin_deployment"], "2020-01-30")
        self.assertEqual(hist["reviewer_by"]["date"], "2026-12-09")
        events = {"service": "2020-02-20", "processing": "2020-03-01"}
        for audience in ("reviewer", "public"):
            self.assertEqual(select(methods[AFTER], sources, events, "2026-12-08", audience)["status"], "unresolved")
            self.assertEqual(select(methods[AFTER], sources, events, "2026-12-09", audience)["status"], "sources_selected")
        self.assertEqual(select(methods[BEFORE], sources, events, "2026-12-09", "reviewer")["status"], "unresolved")


@unittest.skipUnless(shutil.which("lake"), "requires the pinned Lean toolchain")
class Calculations(unittest.TestCase):
    def calc(self, method, label, events=None, **changes):
        fixtures = json.loads((ROOT / "checks/payment-cases.json").read_text())
        spec = fixtures[method]
        args = [sys.executable, "scripts/payment_review.py", "calculate", method, "--as-of", "2026-12-09"]
        for k, v in (spec["events"] | (events or {})).items():
            args += ["--event", f"{k}={v}"]
        for k, v in (spec["examples"][label] | changes).items():
            args += ["--input", f"{k}={v}"]
        out = subprocess.run(args, cwd=ROOT, check=True, capture_output=True, text=True)
        return json.loads(json.loads(out.stdout)["calculations"][0]["lean_output"])

    def test_wyoming_repairs_at_processing_including_adjustments(self):
        prior = self.calc(BEFORE, "before repair")
        adjusted = self.calc(AFTER, "same service reprocessed")
        self.assertEqual((prior["medicaid_cents"], adjusted["medicaid_cents"]), (31000, 26555))
        self.assertEqual(prior["wyoming_plan_comparator_cents"], adjusted["wyoming_plan_comparator_cents"])
        self.assertEqual(adjusted["protected_unpaid_cost_sharing_cents"], 4445)
        self.assertEqual(self.calc(AFTER, "same service reprocessed", facts_record="2020-02-28/early")["status"], "unresolved")

    def test_wyoming_odd_cents_zero_drugs_and_published_nonreconciliation(self):
        self.assertEqual(self.calc(AFTER, "source inputs unreconciled")["status"], "unresolved")
        self.assertEqual(self.calc(AFTER, "Medicare-only synthetic reconciled line")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(AFTER, "Medicare-only synthetic reconciled line", medicare_allowed=10001, deductible=7001)["status"], "unresolved")
        for label in ("zero-price covered drug", "zero-price Medicare-only drug"):
            ledger = self.calc(AFTER, label)
            self.assertEqual((ledger["wyoming_plan_comparator_cents"], ledger["medicaid_cents"]), (0, 1))
            self.assertEqual(ledger["beneficiary_cents"], 0)

    def test_missouri_payment_floor_and_provider_exception(self):
        self.assertEqual(self.calc(MO, "ordinary hospital")["medicaid_cents"], 1500)
        self.assertEqual(self.calc(MO, "DMH public hospital")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(MO, "ordinary hospital", state_rate=9500)["medicaid_cents"], 1500)
        self.assertEqual(self.calc(MO, "ordinary hospital", state_rate=9501)["status"], "unresolved")
        self.assertEqual(self.calc(MO, "ordinary hospital", coinsurance=2001, medicare_allowed=10001)["status"], "unresolved")

    def test_district_facility_and_professional_rates(self):
        for label, expected in [("Medicare DRG binds",1200), ("non-APDRG one-day rate binds",800), ("coinsurance binds",2000)]:
            self.assertEqual(self.calc(DCA, label)["medicaid_cents"], expected)
        self.assertEqual(self.calc(DCA, "Medicare DRG binds", medicare_drg="unknown")["status"], "unresolved")
        self.assertEqual(self.calc(DCB, "ordinary fee gap")["medicaid_cents"], 1000)
        self.assertEqual(self.calc(DCB, "Medicare-only rate")["medicaid_cents"], 2000)

    def test_hawaii_and_historical_pharmacy_provider(self):
        self.assertEqual(self.calc(HI, "independent office")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(HI, "offsite eligible encounter")["medicaid_cents"], 100)
        self.assertEqual(self.calc(HI, "hospital outpatient", state_rate="unknown")["status"], "unresolved")
        self.assertEqual(self.calc(LA, "covered drug with nonbinding ceiling")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(LA, "LTC supplies already in facility per diem")["medicaid_cents"], 0)
        self.assertEqual(self.calc(LA, "covered drug with nonbinding ceiling", state_rate=9500)["status"], "unresolved")
