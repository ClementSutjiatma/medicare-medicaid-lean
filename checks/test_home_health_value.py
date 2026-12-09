"""CY 2025 agency reconciliation and CMS HHA Pricer calculation version 2025.1 comparisons."""
from collections import Counter
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from home_health_factors import METHOD, OCTOBER_PSF, PDC, PSF, compare_october, psf_rows, reconcile, verified_rows
from payment_review import read_registry, select

FIXTURE = json.loads((ROOT / "checks/payment-cases.json").read_text())[METHOD]


class AgencyRecords(unittest.TestCase):
    def test_mac_termination_is_inclusive_and_older_row_cannot_revive(self):
        rows = io.StringIO("oscarNumber,intermediaryNumber,providerType,effectiveDate,terminationDate,specialProviderUpdateFactor,lastUpdated\n"
                           "017000,11001,36,20250101,,0.99771,20250101\n"
                           "017000,11001,36,20250301,20250530,1.00000,20250301\n"
                           "017000,11001,36,20250801,,0.99771,20250801\n")
        selected = psf_rows(rows, "20250531")["017000"]
        published = {"status": "ineligible", "factor_100000": 100000}
        self.assertEqual(reconcile(published, selected, "20250530")["status"], "matched")
        self.assertEqual(reconcile(published, selected, "20250531")["status"], "no_active_psf")

    def test_review_cannot_use_future_editions(self):
        sources, methods = read_registry()
        self.assertEqual(sources[PDC]["public_by"]["date"], "2025-04-23")
        events = FIXTURE["events"]
        for audience in ["reviewer", "public"]:
            self.assertEqual(select(methods[METHOD], sources, events, "2025-05-31", audience)["status"], "unresolved")
        self.assertEqual(select(methods[METHOD], sources, events, "2026-12-09")["status"], "sources_selected")

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Requires verified CMS source files")
    def test_complete_archives_and_pinned_disagreements(self):
        sources, _ = read_registry()
        rows = verified_rows(Path(os.environ["PAYMENT_EVIDENCE_DIR"]), sources, "2025-05-30")
        self.assertEqual(sum(r["publication"] is not None for r in rows.values()), 11969)
        self.assertEqual(sum(r["status"] == "matched" for r in rows.values()), 9666)
        self.assertEqual(sum(r["status"] == "sources_disagree" for r in rows.values()), 1284)
        comparison = compare_october(Path(os.environ["PAYMENT_EVIDENCE_DIR"]), sources[OCTOBER_PSF], "2025-05-30", rows)
        counts = Counter(case["october_comparison"] for case in comparison)
        self.assertEqual(counts, {"same_discrepancy": 1271, "matched": 2,
                                  "no_current_payment_year_factor": 7, "termination_unresolved": 4})
        dates = {case["ccn"]: case["historical_provider_records"][0]["last_updated"]
                 for case in comparison if case["october_comparison"] == "matched"}
        self.assertEqual(dates, {"107345": "20260428", "147852": "20260512"})
        self.assertEqual((rows["017063"]["publication"]["status"], rows["017063"]["psf_factor_100000"]), ("ineligible",100000))
        for ccn, expected in [("017000",(99771,99771)), ("027006",(101655,101654)), ("148350",(95282,100000))]:
            self.assertEqual((rows[ccn]["publication"]["factor_100000"],rows[ccn]["psf_factor_100000"]), expected)


@unittest.skipUnless(shutil.which("lake"), "Requires the pinned Lean toolchain")
class ClaimCases(unittest.TestCase):
    def price(self, **changes):
        facts = FIXTURE["examples"]["published agency reduction"] | changes
        cmd = [sys.executable, "scripts/payment_review.py", "calculate", METHOD, "--as-of", "2026-12-09"]
        for key, value in FIXTURE["events"].items():
            cmd += ["--event", f"{key}={value}"]
        for key, value in facts.items():
            cmd += ["--input", f"{key}={value}"]
        result = json.loads(subprocess.check_output(cmd, text=True, cwd=ROOT))
        return json.loads(result["calculations"][0]["lean_output"])

    def test_original_pricer_payments_and_signed_qv(self):
        high = dict(claim_ccn="017009", public_ccn="017009", psf_ccn="017009", public_factor_100000="102337", psf_factor_100000="102337")
        partial = dict(claim_ccn="017013", public_ccn="017013", psf_ccn="017013", public_factor_100000="104743", psf_factor_100000="104743",
                       period_class="transfer", span_days="19", prior_payments="5000000", prior_outliers="5000")
        lupa = dict(visit_lines="2025-05-01/sn/2,2025-05-03/sn/2,2025-05-04/pt/2", first_visit="initial-sn")
        for facts, expected in [({}, (198400,52041,250441,-574)), (high,(203502,53379,256881,5866)),
                                ({"prior_outliers":"47841"},(198400,0,198400,-455)), (partial,(131221,116287,247508,11208)),
                                (high | lupa,(59703,0,59703,1363)), (lupa,(58207,0,58207,-133))]:
            with self.subTest(facts=facts):
                r = self.price(**facts)
                self.assertEqual(tuple(r[k] for k in ["adjusted_base_cents","adjusted_outlier_cents","gross_cents","value_code_qv_cents"]), expected)

    def test_unresolved_inputs_are_independent(self):
        for changes in [{"psf_factor_100000":"100000"}, {"payment_year":"2026"}, {"factor_known":"2026-12-10"},
                        {"public_ccn":"017009"}, {"adjustment_status":"ineligible"}, {"performance_year":"2024"},
                        {"public_factor_100000":"105001","psf_factor_100000":"105001"}]:
            self.assertEqual(self.price(**changes), {"status":"agency_factor_unresolved"})
        self.assertEqual(self.price(agency_record="unknown"), {"status":"agency_cap_unresolved"})
        self.assertEqual(self.price(eligibility="unknown"), {"status":"claim_unresolved"})


if __name__ == "__main__":
    unittest.main()
