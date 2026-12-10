"""The Southern state routes must preserve QMB protection and distinct time gates."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import read_registry, select
from payment_gap_audit import audit


class SourceTiming(unittest.TestCase):
    def test_backdated_florida_approval_does_not_authorize_earlier_view(self):
        sources, methods = read_registry()
        key = "fl-qmb-part-b-crossover"
        facts = {"service": "2025-04-15"}
        letter = sources["fl-spa-10-015-approval"]
        self.assertEqual((letter["effective_from"], letter["approved_on"]), ("2010-10-01", "2011-03-17"))
        self.assertEqual(select(methods[key], sources, facts, "2025-04-15")["status"], "unresolved")
        self.assertEqual(select(methods[key], sources, facts, "2026-12-09")["status"], "sources_selected")
        for day in ("2025-03-31", "2025-05-01"):
            self.assertEqual(select(methods[key], sources, {"service": day}, "2026-12-09")["status"], "unresolved")

    def test_audit_keeps_original_event_and_counts_packets_once_per_method(self):
        sources, methods = read_registry()
        key = "fl-qmb-part-b-crossover"
        cases = json.loads((ROOT / "checks/payment-cases.json").read_text())
        result = audit(sources, {key: methods[key]}, cases, "2026-12-09")
        self.assertEqual(result["methods"], 1)
        self.assertEqual(result["examples"], len(cases[key]["examples"]))
        row = result["method_details"][0]
        self.assertEqual(row["events"], cases[key]["events"])
        self.assertEqual(row["views"]["reviewer_at_latest_event"]["status"], "unresolved")
        self.assertEqual(row["views"]["reviewer_at_cutoff"]["status"], "sources_selected")


@unittest.skipUnless(shutil.which("lake"), "requires the pinned Lean toolchain")
class StateAmounts(unittest.TestCase):
    def calculate(self, method, **overrides):
        case = json.loads((ROOT / "checks/payment-cases.json").read_text())[method]
        inputs = next(iter(case["examples"].values())) | overrides
        cmd = [sys.executable, "scripts/payment_review.py", "calculate", method,
               "--event", "service=2025-04-15", "--as-of", "2026-12-09"]
        for key, value in inputs.items():
            cmd.extend(["--input", f"{key}={value}"])
        run = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=True)
        return json.loads(json.loads(run.stdout)["calculations"][0]["lean_output"])

    def test_same_line_different_state_ceiling_and_separate_cash(self):
        for key, expected in (("tx-qmb-part-b-crossover",8000), ("fl-qmb-part-b-crossover",3400)):
            with self.subTest(key=key):
                ledger = self.calculate(key, medicare_cash=1568)
                self.assertEqual((ledger["medicaid_cents"],ledger["beneficiary_cents"]), (expected,0))
                self.assertEqual(ledger["provider_cash_cents"],1568 + expected)
                self.assertEqual(ledger["protected_unpaid_cost_sharing_cents"],8400 - expected)

    def test_texas_deductible_only_needs_no_fee(self):
        ledger = self.calculate("tx-qmb-part-b-crossover", medicare_allowed=8000, deductible=8000,
                                coinsurance=0, medicare_cash=0, medicare_for_state=0, medicaid_fee="unknown")
        self.assertEqual((ledger["medicaid_cents"], ledger["beneficiary_cents"]), (8000, 0))

    def test_counselor_authority_comparison(self):
        line = dict(deductible=0, coinsurance=2000, medicare_for_state=8000, medicare_cash=7840)
        for kind in ("licensed-professional-counselor", "licensed-marriage-family-therapist"):
            for fee, ordinary in ((8000, 0), (9999, 1999), (10000, 2000)):
                with self.subTest(kind=kind, fee=fee):
                    result = self.calculate("tx-qmb-part-b-crossover", service_class=kind, medicaid_fee=fee, **line)
                    self.assertEqual(result["status"], "authority_unresolved")
                    self.assertIsNone(result["exception_effective_from"])
                    self.assertNotIn("medicaid_cents", result)
                    for reading, state in (("ordinary_rule", ordinary), ("manual_full_sharing", 2000)):
                        ledger = result[reading]
                        self.assertEqual((ledger["medicaid_cents"], ledger["beneficiary_cents"]), (state, 0))
                        self.assertEqual(ledger["provider_cash_cents"], 7840 + state)
                        self.assertEqual(ledger["protected_unpaid_cost_sharing_cents"], 2000 - state)

    def test_counselor_missing_fee_and_common_claim_gates(self):
        tx = "tx-qmb-part-b-crossover"
        line = dict(service_class="licensed-professional-counselor", medicaid_fee="unknown")
        missing_fee = self.calculate(tx, **line)
        self.assertEqual(missing_fee["status"], "authority_unresolved")
        self.assertEqual(missing_fee["ordinary_rule"]["status"], "unresolved")
        self.assertEqual(missing_fee["manual_full_sharing"]["medicaid_cents"], 8400)
        self.assertEqual(missing_fee["beneficiary_cents"], 0)
        for method, change in ((tx, dict(facts_record="2026-12-10/later")), (tx, dict(ordinary_facts="no")),
                               ("tx-qmb-inpatient-crossover", {}), ("fl-qmb-part-b-crossover", {})):
            with self.subTest(method=method, change=change):
                result = self.calculate(method, **(line | change))
                self.assertEqual(result["status"], "unresolved")
                self.assertNotIn("manual_full_sharing", result)

    def test_partial_inpatient_and_zero_ceiling(self):
        for fee, amount in ((700000,67600),(632400,0),(800100,167600)):
            self.assertEqual(self.calculate("tx-qmb-inpatient-crossover",medicaid_fee=fee)["medicaid_cents"],amount)

    def test_unavailable_record_unverified_class_and_fractional_cents(self):
        tx = "tx-qmb-part-b-crossover"
        fl = "fl-qmb-part-b-crossover"
        for method, changes in ((tx,dict(facts_record="2026-12-10/later")), (tx,dict(coverage_through="2025-04-14")),
                (tx,dict(medicaid_fee="unknown")), (fl,dict(service_class="unknown")),
                (tx,dict(service_class="renal-facility",coinsurance=399)),
                (fl,dict(service_class="noncovered",medicaid_fee="unknown")),
                (fl,dict(service_class="noncovered",medicaid_fee=8000)),
                (fl,dict(service_class="noncovered",medicaid_fee="no-established-rate",medicare_allowed=10001))):
            with self.subTest(changes=changes):
                self.assertEqual(self.calculate(method,**changes)["status"],"unresolved")
