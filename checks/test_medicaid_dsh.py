"""Federal DSH limit, annual selection, Texas audit evidence, and discovery clocks."""
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import read_registry, select

PRE = "medicaid-dsh-pre-caa-limit"
POST = "medicaid-dsh-post-caa-limit"
TX22 = "tx-medicaid-dsh-fy2022-limit"
TX23 = "tx-medicaid-dsh-fy2023-limit"
AUDIT = "tx-medicaid-dsh-fy2022-published-audit"
CLOCK = "medicaid-dsh-audit-clocks"
SERVICE = "medicaid-dsh-uninsured-hospital-service"
TABLE = ROOT / "docs/payment-models/medicaid-dsh-texas-tables.json"
REGISTRY = ROOT / "docs/payment-models/medicaid-dsh.json"


class Evidence(unittest.TestCase):
    def test_2026_amendment_ends_former_exception_at_rate_year_start(self):
        sources, methods = read_registry()
        for start, expected in (("2026-02-02","sources_selected"),("2026-02-03","unresolved")):
            status = select(methods[POST], sources, {"rate_year_start":start,"rate_year_end":"2026-09-30"}, "2026-12-09")
            self.assertEqual(status["status"],expected)

    def test_distinct_effective_publication_and_access_clocks(self):
        src, methods = read_registry()
        law, rule, spec = [src["medicaid-dsh-" + s] for s in ("pl116-260-203", "2024-final", "national-technical-spec")]
        self.assertEqual((law["enacted_on"], law["effective_from"]), ("2020-12-27", "2021-10-01"))
        self.assertEqual((rule["published_on"], rule["regulation_effective_on"],
                          rule["reported_history"]["specified_provisions_apply_from"]),
                         ("2024-02-23", "2024-04-23", "2021-10-01"))
        self.assertEqual(spec["reported_history"]["first_three_national_lists_published"], "2024-04-05")
        events = {"rate_year_start": "2021-10-01", "rate_year_end": "2022-09-30"}
        for audience in ("reviewer", "public"):
            self.assertEqual(select(methods[TX22], src, events, "2026-12-08", audience)["status"], "unresolved")
            self.assertEqual(select(methods[TX22], src, events, "2026-12-09", audience)["status"], "sources_selected")

    def test_entire_texas_audit_and_independent_published_measures(self):
        self.assertEqual(hashlib.sha256(TABLE.read_bytes()).hexdigest(), json.loads(REGISTRY.read_text())["derived_tables_sha256"])
        data = json.loads(TABLE.read_text())
        a, old, new = data["audit_2022"], data["exceptions_2022"], data["exceptions_2023"]
        self.assertEqual((len(old), len(new), len(a)), (587, 582, 162))
        self.assertEqual([sum(r["qualifies"] for r in tbl.values()) for tbl in (old, new)], [45, 35])
        self.assertEqual(sum(old[k]["qualifies"] != new[k]["qualifies"] for k in old.keys() & new.keys()), 14)
        self.assertEqual(len(a.keys() - old.keys()), 6)
        self.assertEqual(sum(not r["audit_complies"] for r in a.values()), 31)
        self.assertEqual(sum(max(0, -r["audit_remaining_or_excess_dollars"]) for r in a.values()), 98_800_424)
        whole_diffs, variance_diffs = [], []
        for row in a.values():
            raw, paid, variance = (row[k] for k in ("audit_uncompensated_cost_dollars", "audit_dsh_paid_dollars", "audit_remaining_or_excess_dollars"))
            self.assertEqual(row["audit_complies"], variance >= 0)
            workbook = (Decimal(row["workbook_total_uncompensated_cents"]) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            whole_diffs.append(abs(workbook - raw))
            variance_diffs.append(abs(max(0, raw) - paid - variance))
        self.assertEqual((sum(bool(d) for d in whole_diffs), max(whole_diffs)), (89, 4))
        self.assertEqual((sum(bool(d) for d in variance_diffs), max(variance_diffs)), (20, 1))
        self.assertEqual(sum(r["audit_uncompensated_cost_dollars"] < 0 for r in a.values()), 6)

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_CACHE") and shutil.which("pdftotext"), "requires offline source cache and Poppler")
    def test_rebuild_published_rows_from_original_documents(self):
        sources = {r["id"]: r for r in json.loads(REGISTRY.read_text())["sources"]}
        cache = Path(os.environ["PAYMENT_EVIDENCE_CACHE"])
        args = []
        for flag, key in [("fy22-list", "tx-exception-fy2022"), ("fy23-list", "tx-exception-fy2023"),
                          ("audit", "tx-2022-reissued-audit"), ("workbook", "tx-2022-provider-workbook")]:
            digest = sources["medicaid-dsh-" + key]["sha256"]
            path = cache / digest
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
            args += ["--" + flag, str(path)]
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "tables.json"
            subprocess.run([sys.executable, str(ROOT / "scripts/extract_texas_dsh.py"), *args, "--output", str(out)], check=True)
            self.assertEqual(out.read_bytes(), TABLE.read_bytes())


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean")
class Calculations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads((ROOT / "checks/payment-cases.json").read_text())

    def calc(self, method, label, events=None, **changes):
        spec = self.cases[method]
        args = [sys.executable, "scripts/payment_review.py", "calculate", method, "--as-of", "2026-12-09"]
        for k, v in (spec["events"] | (events or {})).items():
            args.extend(["--event", f"{k}={v}"])
        for k, v in (spec["examples"][label] | changes).items():
            args.extend(["--input", f"{k}={v}"])
        proc = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, check=True)
        return json.loads(json.loads(proc.stdout)["calculations"][0]["lean_output"])

    def test_transition_signed_netting_and_higher_of(self):
        old = self.calc(PRE, "July year includes secondary-payer costs across October")
        self.assertEqual((old["selected_raw_cents"], old["exception"]), (123500, None))
        high_old = self.calc(POST, "exception uses higher legacy amount")
        high_new = self.calc(POST, "exception uses higher primary amount")
        ordinary = self.calc(POST, "ordinary hospital")
        self.assertEqual((high_old["nonnegative_limit_cents"], high_new["nonnegative_limit_cents"], ordinary["nonnegative_limit_cents"]),
                         (123500, 103500, 103500))
        self.assertEqual(ordinary["excess_over_limit_cents"], 6500)
        zero = self.calc(POST, "ordinary hospital", primary_revenue_cents="900000")
        self.assertLess(zero["selected_raw_cents"], 0)
        self.assertEqual((zero["nonnegative_limit_cents"], zero["excess_over_limit_cents"]), (0, 110000))
        for inputs in ({"reconciled": "no"}, {"ledger_source": "2026-12-10/unavailable"},
                       {"exception_status": "unknown"}, {"exception_source": "2026-12-10/unavailable"}):
            self.assertEqual(self.calc(POST, "ordinary hospital", **inputs)["status"], "unresolved")

    def test_two_annual_lists_and_higher_limit_from_actual_texas_data(self):
        label = "same CCN in changing annual roster"
        self.assertTrue(self.calc(TX22, label)["exception"])
        self.assertFalse(self.calc(TX23, label)["exception"])
        self.assertEqual(self.calc(TX22, label, ccn="453323")["status"], "unresolved")
        baylor = self.calc(TX22, "Baylor published selected ledger")
        self.assertEqual((baylor["published_exception_row"]["ssi_days"], baylor["published_exception_row"]["ssi_percent_basis_points"]), (9825, 418))
        self.assertTrue(baylor["published_exception_row"]["qualifies_by_days"])
        self.assertFalse(baylor["published_exception_row"]["qualifies_by_percent"])
        self.assertEqual(baylor["selected_raw_cents"], 8178863015)
        self.assertGreater(baylor["legacy_raw_cents"], baylor["primary_payer_raw_cents"])
        united = self.calc(TX22, "United Regional published selected ledger")
        self.assertEqual((united["selected_raw_cents"], united["excess_over_limit_cents"]), (180602800, 230205307))
        self.assertIsNone(united["legacy_raw_cents"])
        self.assertEqual(self.calc(TX22, "Baylor published selected ledger", secondary_cost_cents="unreported",
                                   secondary_medicaid_revenue_cents="unreported", secondary_other_revenue_cents="unreported")["status"], "unresolved")

    def test_signed_audit_versus_companion_and_recovery_status(self):
        united = self.calc(AUDIT, "published excess and workbook gap")
        self.assertEqual((united["reported_excess_dollars"], united["workbook_less_audit_ucc_cents"]), (2302054, 100))
        self.assertIsNone(united["actual_discovery_date"])
        self.assertIsNone(united["actual_recovered_dollars"])
        carthage = self.calc(AUDIT, "negative raw UCC")
        self.assertEqual((carthage["source_values"]["audit_uncompensated_cost_dollars"],
                          carthage["excess_from_rounded_audit_fields_dollars"]), (-848489, 361453))
        self.assertIsNone(self.calc(AUDIT, "hospital absent from exception list")["published_exception_row"])
        self.assertEqual(self.calc(AUDIT, "published excess and workbook gap", ccn="999999")["status"], "unresolved")

    def test_audit_completion_submission_and_earlier_documented_discovery(self):
        label = "earlier written acknowledgment"
        clock = self.calc(CLOCK, label)
        self.assertEqual((clock["completion_due_yyyymmdd"], clock["cms_submission_due_yyyymmdd"]), (20250930, 20251229))
        self.assertEqual((clock["discovery_yyyymmdd"], clock["one_year_recovery_anniversary_yyyymmdd"],
                          clock["two_year_redistribution_reporting_anniversary_yyyymmdd"]), (20251120, 20261120, 20271120))
        self.assertEqual(self.calc(CLOCK, "CMS filing alone")["discovery_yyyymmdd"], 20251215)
        unknown = self.calc(CLOCK, "state issues report but no qualifying filing or notice verified")
        self.assertIsNone(unknown["discovery_yyyymmdd"])
        self.assertIsNone(unknown["cms_submission_due_yyyymmdd"])
        self.assertIsNone(self.calc(CLOCK, label, all_triggers_reviewed="no")["discovery_yyyymmdd"])
        self.assertIsNone(self.calc(CLOCK, label, approved_plan_redistribution="no")["two_year_redistribution_reporting_anniversary_yyyymmdd"])
        self.assertEqual(self.calc(CLOCK, label, audit_submitted_to_cms="2025-09-29")["status"], "unresolved")

    def test_service_specific_uninsurance_and_unverified_facts(self):
        for label, expected in (("benefit-limit-exhausted", True), ("administrative-denial", False), ("secure-custody", False),
                                ("ihs-neither-direct-nor-authorized", True), ("patient-cost-sharing", False)):
            self.assertEqual(self.calc(SERVICE, label)["uninsured_for_this_service"], expected)
        self.assertEqual(self.calc(SERVICE, "benefit-limit-exhausted", all_liability_and_service_verified="no")["status"], "unresolved")
