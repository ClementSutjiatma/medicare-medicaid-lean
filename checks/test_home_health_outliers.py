"""Home health outlier controls and synthetic results checked against CMS HHA Pricer 2.6.0."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from home_health import OUTLIER
from payment_review import corroboration, read_registry, select

FIXTURE = json.loads((ROOT / "checks/payment-cases.json").read_text())[OUTLIER]


class SourceEditions(unittest.TestCase):
    def test_legal_dates_and_review_cutoff(self):
        sources, methods = read_registry()
        method = methods[OUTLIER]
        for edition in ("hh-r298hha-outlier-history", "hh-r265bp-outlier-history"):
            source = sources[edition]
            self.assertLess(source["issued_on"], source["reviewer_by"]["date"])
            self.assertLess(source["effective_from"], source["reviewer_by"]["date"])
        events = FIXTURE["events"]
        self.assertEqual(select(method, sources, events, "2025-05-30")["status"], "unresolved")
        self.assertFalse(corroboration(method, sources, "2026-12-08", "reviewer")["available_validation_sources"])
        self.assertEqual(len(corroboration(method, sources, "2026-12-09", "reviewer")
                             ["available_validation_sources"]), 5)
        self.assertEqual(select(method, sources, events, "2026-12-09")["status"], "sources_selected")

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Supply the verified evidence cache")
    def test_official_2025_six_discipline_rates_and_priority(self):
        sources, _ = read_registry()
        digest = sources["hh-pricer-260-2025"]["sha256"]
        data = (Path(os.environ["PAYMENT_EVIDENCE_DIR"]) / digest).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
        with ZipFile(io.BytesIO(data)) as z:
            app = z.read("hha-pricer-application-2.6.0-sources.zip")
        with ZipFile(io.BytesIO(app)) as z:
            rows = list(csv.DictReader(io.StringIO(z.read("rev-2025.csv").decode("utf-8-sig"))))
        by_code = {r["code"]: (r["nonruralUnitDollarRate"], r["nonruralUnsubmittedUnitDollarRate"])
                   for r in rows}
        self.assertEqual(by_code, {"0560": ("73.50","72.07"), "0440": ("64.00","62.75"),
                                   "0420": ("60.77","59.58"), "0430": ("60.54","59.36"),
                                   "0550": ("57.83","56.71"), "0570": ("18.62","18.26")})
        for row in rows:
            self.assertEqual(row["ruralUnitDollarRate"], row["nonruralUnitDollarRate"])
            self.assertEqual(row["ruralUnsubmittedUnitDollarRate"], row["nonruralUnsubmittedUnitDollarRate"])


@unittest.skipUnless(shutil.which("lake"), "Requires the pinned Lean toolchain")
class OutlierClaims(unittest.TestCase):
    def price(self, **changes):
        facts = FIXTURE["examples"]["exact remaining agency cap"] | changes
        command = [sys.executable, "scripts/payment_review.py", "calculate", OUTLIER,
                   "--as-of", "2026-12-09"]
        for key, day in FIXTURE["events"].items():
            command += ["--event", f"{key}={day}"]
        for key, value in facts.items():
            command += ["--input", f"{key}={value}"]
        result = subprocess.check_output(command, text=True, cwd=ROOT)
        return json.loads(json.loads(result)["calculations"][0]["lean_output"])

    def test_cms_reference_for_cap_quality_and_partial_period(self):
        # The Java output for these requests uses calculation version 2025.1.
        cases = [({}, (198855,52160,251015)),
                 ({"prior_outliers": "47841"}, (198855,0,198855)),
                 ({"quality": "missed", "prior_outliers": "10000"}, (194983,51172,246155)),
                 ({"period_class": "transfer", "span_days": "19", "prior_payments": "5000000",
                   "prior_outliers": "5000"}, (125279,111021,236300))]
        for changes, expected in cases:
            with self.subTest(changes=changes):
                r = self.price(**changes)
                self.assertEqual((r["base_cents"], r["payable_outlier_cents"], r["gross_cents"]), expected)
        self.assertEqual(self.price(period_class="transfer", span_days="18")["status"], "unresolved")

    def test_same_day_cap_selects_highest_units_before_geography(self):
        # Two days each have 16 MSS plus 32 SN units across three distinct covered visits.
        lines = [f"2025-05-{day}/{kind}/16" for day in ("01", "07")
                 for kind in ("sn", "mss", "sn")]
        for visits in (lines, lines[::-1]):
            r = self.price(visit_lines=",".join(visits), prior_outliers="10000")
            self.assertEqual((r["submitted_units"], r["included_units"]), (96, 64))
            self.assertEqual((r["imputed_cost_cents"], r["threshold_cents"]), (372253,262637))
            self.assertEqual((r["calculated_outlier_cents"], r["gross_cents"]), (87693,286548))

    def test_record_knowledge_and_unresolved_cap(self):
        for changes in ({"agency_record":"unknown"}, {"agency_record":"2026-12-10/future"},
                        {"prior_outliers":"0","prior_payments":"100"}, {"prior_outliers":"unknown"}):
            r = self.price(**changes)
            self.assertEqual(r["status"], "agency_cap_unresolved")
            self.assertEqual((r["fixed_loss_cents"],r["imputed_cost_cents"],r["calculated_outlier_cents"]),
                             (63782,327837,52160))
            self.assertIsNone(r["payable_outlier_cents"])
            self.assertIsNone(r["gross_cents"])
        for changes in ({"claim_record":"2026-12-10/future"}, {"claim_record":"2025-05-29/incomplete"},
                        {"visit_lines":"2025-05-31/sn/16"}, {"eligibility":"unknown"}):
            with self.subTest(changes=changes):
                self.assertEqual(self.price(**changes)["status"], "unresolved")

    def test_lupa_uses_visits_even_when_imputed_cost_is_high(self):
        visits = ",".join(f"2025-05-{d}/sn/32" for d in ("01","07","14"))
        r = self.price(visit_lines=visits, agency_record="unknown")
        self.assertEqual((r["branch"],r["eligible_period_for_outlier"]), ("lupa",False))
        self.assertGreater(r["imputed_cost_cents"],r["threshold_cents"])
        self.assertEqual((r["payable_outlier_cents"],r["gross_cents"]), (0,45901))
