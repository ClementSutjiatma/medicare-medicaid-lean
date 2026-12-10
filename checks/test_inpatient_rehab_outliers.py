"""FY 2025 IRF case payments, cost report approval and independent evidence clocks."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from inpatient_rehab import OUTLIER_METHOD, RECONCILIATION_METHOD
from payment_review import read_registry, select


class SourceWindows(unittest.TestCase):
    def test_discharge_and_reconciliation_have_distinct_rules_and_access(self):
        sources, methods = read_registry()
        dates = {"discharge": "2025-01-15", "reconciliation": "2025-09-15"}
        review = methods[RECONCILIATION_METHOD]
        self.assertEqual(select(review, sources, dates, "2026-12-09")["status"], "sources_selected")
        for field, value in (("discharge", "2025-10-01"), ("reconciliation", "2025-06-30")):
            with self.subTest(field=field):
                self.assertEqual(select(review, sources, dates | {field:value}, "2026-12-09")["status"], "unresolved")
        self.assertEqual(select(review, sources, dates, "2025-09-15")["status"], "unresolved")
        source = sources["irf-recon-r13050"]
        self.assertEqual((source["issued_on"], source["effective_from"], source["implementation_on"],
                          source["reviewer_by"]["date"]), ("2025-01-16", "2025-07-01", "2025-07-07", "2026-12-09"))


@unittest.skipUnless(shutil.which("lake"), "requires the pinned Lake toolchain")
class OutlierPricing(unittest.TestCase):
    def calculate(self, method, **changes):
        packet = json.loads((ROOT/"checks/payment-cases.json").read_text())[method]
        args = [sys.executable, "scripts/payment_review.py", "calculate", method, "--as-of", "2026-12-09"]
        for k, v in packet["events"].items():
            args += ["--event", f"{k}={v}"]
        for k, v in (next(iter(packet["examples"].values())) | changes).items():
            args += ["--input", f"{k}={v}"]
        p = subprocess.run(args, cwd=ROOT, check=True, capture_output=True, text=True)
        val = json.loads(p.stdout)["calculations"][0]["lean_output"]
        return json.loads(val) if val.startswith("{") else val

    def test_legacy_flags_match_post_repeal_pricer_dollars(self):
        ordinary = self.calculate(OUTLIER_METHOD, outlier_indicator="2")
        suppressed = self.calculate(OUTLIER_METHOD, outlier_indicator="3")
        self.assertEqual((ordinary["outlier_cents"],ordinary["prospective_with_outlier_cents"]), (477708,1747072))
        self.assertEqual((suppressed["outlier_cents"],suppressed["prospective_with_outlier_cents"]), (0,1269364))

    def test_cms_2025_pricer_amounts(self):
        for cents, costs, extra in ((5000000,2960000,477708),(3991324,2362864,0),
                                   (3991325,2362864,0),(3991326,2362865,0),(3991327,2362866,1)):
            with self.subTest(cents=cents):
                v = self.calculate(OUTLIER_METHOD, covered_charges_cents=cents)
                self.assertEqual((v["cost_cents"], v["threshold_micros"], v["display_threshold_cents"],
                                  v["outlier_cents"], v["prospective_with_outlier_cents"]),
                                 (costs,23628648642,2362864,extra,1269364+extra))

    def test_pricer_indicator_ccr_default_and_unsupported_facts(self):
        self.assertEqual(self.calculate(OUTLIER_METHOD, outlier_indicator="1")["outlier_cents"], 0)
        v = self.calculate(OUTLIER_METHOD, ccr_basis="national-default", ccr_1000="unknown",
                           covered_charges_cents=10000000)
        self.assertEqual((v["outlier_cents"], v["ccr_1000"]), (1349708,405))
        for facts in ({"ccr_1000":1501},{"ccr_1000":"unknown"},{"outlier_indicator":"4"},
                      {"facts_record":"2026-12-10/late"},{"covered_charges_cents":1000000000}):
            with self.subTest(facts=facts):
                self.assertTrue(self.calculate(OUTLIER_METHOD, **facts).startswith("Unresolved"))

    def test_approved_signed_principal_and_cost_report_boundaries(self):
        for actual, extra, delta in ((692,877708,400000),(492,77708,-400000)):
            with self.subTest(actual=actual):
                v = self.calculate(RECONCILIATION_METHOD, settled_ccr_1000=actual)
                self.assertEqual((v["routine_criteria_met"],v["revised_outlier_cents"],v["principal_adjustment_cents"]),
                                 (True,extra,delta))
        for facts, expected in (({"approval":"pending"},True),({"period_outliers_cents":50000000},False),
                                ({"settled_ccr_1000":691},False)):
            v = self.calculate(RECONCILIATION_METHOD, **facts)
            self.assertEqual(v["routine_criteria_met"],expected)
            self.assertIsNone(v["principal_adjustment_cents"])
        discretionary = self.calculate(RECONCILIATION_METHOD, settled_ccr_1000=593, approval="discretion-approved")
        self.assertEqual((discretionary["routine_criteria_met"],discretionary["principal_adjustment_cents"]),
                         (False,4000))
        for facts in ({"period_through":"2025-01-14"},{"period_through":"2025-10-01"},{"paid_claim":"cancelled"},
                      {"paid_outlier_cents":477709},{"settlement_record":"2026-12-10/later"}):
            with self.subTest(facts=facts):
                self.assertTrue(self.calculate(RECONCILIATION_METHOD, **facts).startswith("Unresolved"))

    def test_published_provider_ratio_through_normal_entry_point(self):
        cache = Path(os.environ.get("PAYMENT_EVIDENCE_DIR", ROOT.parent / "payment-evidence"))
        sources, _ = read_registry()
        if not (cache / sources["irf-psf-oct2025"]["sha256"]).is_file():
            self.skipTest("requires the verified CMS IRF PSF")
        args = [sys.executable,"scripts/inpatient_rehab.py","--cache",str(cache),"--discharge","2025-01-15",
                "--as-of","2026-12-09","--admission","2025-01-05","--facts-record","2025-01-15/demo",
                "--ordinary-facts","yes","--ccn","013025","--cmg","0101","--tier","none","--disposition",
                "home","--interruption","none","--covered-charges-cents","5000000","--ccr-basis","provider",
                "--outlier-indicator","0"]
        p = subprocess.run(args, cwd=ROOT, check=True, capture_output=True, text=True)
        v = json.loads(p.stdout)
        self.assertEqual((v["source_rows"][1]["record"],v["irf_payment"]["ccr_1000"],
                          v["irf_payment"]["outlier_cents"]), (67,592,477708))


if __name__ == "__main__":
    unittest.main()
