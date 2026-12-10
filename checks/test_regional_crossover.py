"""The historical state change, underlying source discrepancies and positive/negative claim gates."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import corroboration, read_registry, select

AR13 = "ar-qmb-hospital-outpatient-2013"
AR14 = "ar-qmb-hospital-outpatient-2014"
MD = "md-qmb-part-b-crossover"
MT = "mt-qmb-part-b-crossover"
UT = "ut-qmb-part-b-crossover"
UNITS = "ut-qmb-anesthesia-units"
VA = "va-qmb-part-b-crossover"


class Archives(unittest.TestCase):
    def test_arkansas_backdated_approval_uses_independent_successor(self):
        sources, methods = read_registry()
        plan = sources["ar-spa-14-017-hospital"]
        self.assertEqual((plan["effective_from"], plan["submitted_on"], plan["approved_on"]),
                         ("2014-10-01", "2014-12-18", "2015-01-23"))
        scopes = {"service": "2014-10-15"}
        for cutoff, status in (("2015-01-23", "unresolved"), ("2026-12-09", "sources_selected")):
            self.assertEqual(select(methods[AR14], sources, scopes, cutoff)["status"], status)
        report = corroboration(methods[AR14], sources, "2026-12-09", "reviewer")
        rows = {r["id"]: r["reported_history"] for r in report["available_validation_sources"] if "reported_history" in r}
        primary = rows["ar-spa-14-017-directory"]
        self.assertEqual(primary["approval_letter_heading"], primary["directory_reports"])
        self.assertIsNone(primary["form_box_18_approval"])
        self.assertEqual(rows[primary["successor_source"]]["prior_approval"], plan["approved_on"])
        self.assertGreater(plan["submitted_on"], primary["approval_letter_heading"])

    def test_maryland_effective_and_service_triggers(self):
        sources, methods = read_registry()
        rows = corroboration(methods[MD], sources, "2026-12-09", "reviewer")["available_validation_sources"]
        by_id = {r["id"]: r["reported_history"] for r in rows}
        self.assertEqual(sources["md-spa-10-11-crossover"]["effective_from"], "2010-07-01")
        self.assertEqual(by_id["md-comar-10-09-02-07"]["service_from"], "2010-08-01")


@unittest.skipUnless(shutil.which("lake"), "requires the pinned Lean toolchain")
class Payments(unittest.TestCase):
    def calc(self, method, label, **overrides):
        examples = json.loads((ROOT / "checks/payment-cases.json").read_text())[method]
        args = [sys.executable, "scripts/payment_review.py", "calculate", method,
                "--event", "service=" + examples["events"]["service"], "--as-of", "2026-12-09"]
        for k,v in (examples["examples"][label] | overrides).items():
            args.extend(["--input", f"{k}={v}"])
        p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=True)
        return json.loads(json.loads(p.stdout)["calculations"][0]["lean_output"])

    def test_original_arkansas_and_2014_reversion(self):
        self.assertEqual(self.calc(AR13, "ordinary outpatient claim")["medicaid_cents"], 1000)
        self.assertEqual(self.calc(AR13, "ordinary outpatient claim", medicaid_fee=7000)["medicaid_cents"], 0)
        self.assertEqual(self.calc(AR14, "same service after plan change", medicaid_fee=7000)["medicaid_cents"], 2000)
        self.assertEqual(self.calc(AR14, "same service after plan change", service_class="ordinary-professional")["status"], "unresolved")

    def test_maryland_exception_and_full_deductible(self):
        for name,value in (("published state-plan example", 1000), ("deductible exceeds state room", 2000),
                           ("verified anesthesia exception", 2000)):
            with self.subTest(name=name):
                self.assertEqual(self.calc(MD, name)["medicaid_cents"], value)
        mixed = self.calc(MD, "published state-plan example", deductible=1000, coinsurance=1000)
        self.assertEqual(mixed["status"], "unresolved")

    def test_montana_dialysis_other_insurer_and_outpatient(self):
        claim = "published dialysis amounts with other insurer"
        self.assertEqual(self.calc(MT, claim, other_insurer_cash=0)["medicaid_cents"], 25000)
        self.assertEqual(self.calc(MT, claim)["medicaid_cents"], 2500)
        self.assertEqual(self.calc(MT, claim, other_insurer_cash=25000)["medicaid_cents"], 0)
        self.assertEqual(self.calc(MT, "ordinary physician", other_insurer_cash=1)["status"], "unresolved")
        self.assertEqual(self.calc(MT, "outpatient facility")["medicaid_cents"], 2000)

    def test_virginia_and_utah_fallbacks(self):
        self.assertEqual(self.calc(VA, "Medicare-only service")["medicaid_cents"], 3600)
        self.assertEqual(self.calc(VA, "Medicare-only service", medicaid_fee=8000)["status"], "unresolved")
        self.assertEqual(self.calc(UT, "verified code without price")["medicaid_cents"], 1600)
        self.assertEqual(self.calc(UT, "whole nursing facility claim fallback", other_insurer_cash=600)["medicaid_cents"], 1000)
        self.assertEqual(self.calc(UT, "verified code without price", deductible=2001, medicare_allowed=10001)["status"], "unresolved")

    def test_fractional_units_round_up_and_require_a_dated_record(self):
        name = "one and a half units"
        self.assertEqual(self.calc(UNITS, name)["medicaid_units"], 2)
        self.assertEqual(self.calc(UNITS, name, medicare_units_denominator=0)["status"], "unresolved")
        self.assertEqual(self.calc(UNITS, name, facts_record="2026-12-10/future")["status"], "unresolved")
