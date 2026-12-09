"""Regression tests across source selection, evidence-aware Lean execution and the inventory."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from policy_inventory import catalog, jurisdiction_summary
from payment_review import corroboration, read_registry


class Inventory(unittest.TestCase):
    def test_corroboration_uses_independent_access_time(self):
        sources, methods = read_registry()
        method = methods["ia-medicaid-qmb-99213"]
        early = corroboration(method, sources, "2025-01-15", "reviewer")
        self.assertEqual(early["available_validation_sources"], [])
        later = corroboration(method, sources, "2026-12-09", "reviewer")
        reports = [s["reported_history"] for s in later["available_validation_sources"] if "reported_history" in s]
        self.assertEqual(reports[0]["first_affected_service"], "2024-03-01")
        self.assertIsNone(reports[0]["configuration_change_date"])
        self.assertFalse(reports[0]["individual_claim_identified"])

    def test_state_directory_and_payment_model_coverage(self):
        places = jurisdiction_summary(catalog())
        self.assertEqual(len(places), 56)
        self.assertEqual(sum(r["amendment_listings"] for r in places), 16808)
        self.assertEqual(sum(r["waiver_listings"] for r in places), 711)
        by_state = {r["jurisdiction"]: r for r in places}
        self.assertIn("ia-md-schedule-qmb", by_state["Iowa"]["state_specific_methods"])
        self.assertGreater(by_state["U.S. Virgin Islands"]["amendment_listings"], 0)
        self.assertEqual(by_state["Guam"]["state_specific_methods"], [])

    def test_text_and_scoped_model_are_distinct(self):
        wanted = {"42 CFR 447.272", "SSA § 1860D-02", "42 CFR 400.200"}
        rows = {r["id"]: r for r in catalog() if r["kind"] == "indexed-section" and r["id"] in wanted}
        self.assertEqual(set(rows), wanted)
        self.assertEqual(rows["42 CFR 400.200"]["status"], "indexed-only")
        self.assertIn("medicaid-inpatient-hospital-upl", [x["method"] for x in rows["42 CFR 447.272"]["scoped_methods"]])
        self.assertEqual(rows["SSA § 1860D-02"]["status"], "partially-modeled")

    def test_operative_links_have_a_layer_and_registry_edition(self):
        missing = [r["id"] for r in catalog() if r["kind"] == "method-source-link"
                   and (r["layer"] == "unclassified" or not r["sha256"] or not r["scope"])]
        self.assertEqual(missing, [])


@unittest.skipUnless(shutil.which("lake"), "requires lake build")
class KernelExecution(unittest.TestCase):
    def direct(self, method, events, cutoff, inputs):
        payload = json.dumps(dict(as_of=cutoff, audience="reviewer", events=events))
        return subprocess.run(["lake", "env", "lean", "--run", "PaymentMain.lean", "review-context",
                               payload, method, *inputs], cwd=ROOT, text=True, capture_output=True)

    def test_lean_refuses_late_access_even_without_python(self):
        p = self.direct("qmb-crossover", {"service": "2017-07-01"}, "2017-10-13", ["12000","9600","2400","10500"])
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Unresolved source", p.stderr + p.stdout)
        self.assertNotIn("medicaidOwesProvider", p.stdout)

    def test_lean_requires_event_from_reviewed_window(self):
        p = self.direct("ia-medicaid-ffs-99213", {"service": "2024-01-15"}, "2026-12-09",
                        ["20240101","20240131","medicaid-only","17","11","yes","yes","yes","yes","10000"])
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Unresolved source", p.stderr + p.stdout)

    def test_covered_ffs_and_reconciled_payer_amounts(self):
        p = self.direct("ia-medicaid-qmb-99213", {"service":"2025-01-15"}, "2026-12-09",
                        ["20250101","20250131","full-qmb","17","11","yes","yes","yes","yes","5000","assigned-deductible-met"])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("grossMedicareCents := 4000", p.stdout)
        self.assertIn("medicaidCents := 323", p.stdout)
        self.assertIn("beneficiaryCents := 0", p.stdout)
