"""CAA 2026 hospital-specific limits, prior-year state options and recovery protection."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import read_registry, select

NEW = "medicaid-dsh-2026-modified-hospital-limit"
OLD = "medicaid-dsh-2026-prior-year-increase"
GUARD = "medicaid-dsh-2026-prior-state-recovery"


class Statute(unittest.TestCase):
    def test_effective_date_prior_year_window_and_source_access(self):
        src, methods = read_registry()
        law = src["medicaid-dsh-2026-pl11975-sec6106"]
        self.assertEqual(law["reported_history"]["prior_option_rate_year_start_from"], "2022-10-01")
        self.assertEqual(law["enacted_on"], "2026-02-03")
        self.assertEqual(law["reviewer_by"]["date"], "2026-12-09")
        for start, end, cutoff, status in [
            ("2026-02-02", "2027-02-01", "2026-12-09", "unresolved"),
            ("2026-02-03", "2027-02-02", "2026-12-08", "unresolved"),
            ("2026-02-03", "2027-02-02", "2026-12-09", "sources_selected")]:
            self.assertEqual(select(methods[NEW], src, {"rate_year_start": start, "rate_year_end": end}, cutoff)["status"], status)


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean")
class Finance(unittest.TestCase):
    def calc(self, method, label, events=None, **inputs):
        case = json.loads((ROOT / "checks/payment-cases.json").read_text())[method]
        args = [sys.executable, "scripts/payment_review.py", "calculate", method, "--as-of", "2026-12-09"]
        for k, v in (case["events"] | (events or {})).items():
            args += ["--event", f"{k}={v}"]
        for k, v in (case["examples"][label] | inputs).items():
            args += ["--input", f"{k}={v}"]
        run = subprocess.run(args, text=True, cwd=ROOT, check=True, capture_output=True)
        return json.loads(json.loads(run.stdout)["calculations"][0]["lean_output"])

    def test_aggregate_before_floor_no_percentile_or_group_health(self):
        label = "pooled secondary deficit, forecast"
        d = self.calc(NEW, label)
        self.assertEqual((d["base_signed_cents"], d["eligible_secondary_cost_cents"], d["eligible_secondary_payments_cents"]),
                         (75000, 175000, 145000))
        self.assertEqual((d["included_aggregate_secondary_shortfall_cents"], d["nonnegative_limit_cents"]), (30000, 105000))
        self.assertFalse(d["annual_percentile_test_required"])
        self.assertEqual(d["status"], "conditional_full_year_estimate")
        self.assertEqual(self.calc(NEW, label, ledger_basis="actual")["status"], "unresolved")
        self.assertEqual(self.calc(NEW, label, secondary_service_pools="a@group-health-only@60000@0@0,b@medicaid-not-payer@50000@0@0")["nonnegative_limit_cents"], 75000)
        self.assertEqual(self.calc(NEW, "net secondary surplus, forecast")["included_aggregate_secondary_shortfall_cents"], 0)
        self.assertEqual(self.calc(NEW, "liability including self-insured")["included_aggregate_secondary_shortfall_cents"], 14000)
        self.assertEqual(self.calc(NEW, label, secondary_service_pools="dup@medicare@100@0@0,dup@no-fault@100@0@0")["status"], "unresolved")

    def test_prior_option_funding_caps_approval_and_deadline(self):
        label = "requested increase fits both limits"
        d = self.calc(OLD, label)
        self.assertEqual((d["remaining_hospital_limit_cents"], d["unspent_federal_allotment_cents"],
                          d["permissible_requested_increase_cents"], d["corresponding_federal_charge_cents"]), (55000, 100000, 40000, 24000))
        self.assertTrue(d["annual_report_or_amendment_required_if_paid"])
        self.assertIsNone(d["actual_payment_cents"])
        small = self.calc(OLD, "federal headroom insufficient")
        self.assertFalse(small["fits_federal_allotment"])
        self.assertEqual(small["permissible_requested_increase_cents"], 0)
        self.assertFalse(self.calc(OLD, label, requested_total_payment_cents="60000")["fits_hospital_limit"])
        self.assertEqual(self.calc(OLD, label, state_elected="no")["status"], "unresolved")
        self.assertEqual(self.calc(OLD, label, already_charged_federal_cents="2000000")["status"], "unresolved")
        self.assertEqual(self.calc(OLD, "timely approved retroactive modification")["permissible_requested_increase_cents"], 40000)
        self.assertEqual(self.calc(OLD, "timely approved retroactive modification", approval_request_date="2026-12-01", cms_approval_date="2026-12-02")["status"], "unresolved")
        self.assertEqual(self.calc(OLD, "timely approved retroactive modification", cms_approval_date="unknown")["status"], "unresolved")

    def test_prior_payment_protection_has_a_specific_target(self):
        label = "provider already paid consistently with October 2021 law"
        row = self.calc(GUARD, label)
        self.assertFalse(row["state_recoupment_permitted_under_this_clause"])
        self.assertFalse(row["federal_disallowance_determined"])
        for field in ("already_paid", "qualifies_for_described_prior_year", "consistent_with_oct2021_limit"):
            self.assertEqual(self.calc(GUARD, label, **{field: "unknown"})["status"], "unresolved")
        self.assertEqual(self.calc(GUARD, label, {"rate_year_start": "2026-02-03"})["status"], "unresolved")
