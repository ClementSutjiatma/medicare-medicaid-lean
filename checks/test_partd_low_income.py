import hashlib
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
from payment_gap_audit import audit
from payment_review import published_editions, read_registry, select

FINANCIAL = "medicare-partd-lis-financial-tests"
FILL = "medicare-partd-lis-copayment"
COMPARISON = "medicare-partd-lis-2027-table-comparison"
CASES = json.loads((ROOT / "checks/payment-cases.json").read_text())


def calculate(method, event, **facts):
    fixture = CASES[method]
    args = [sys.executable, "scripts/payment_review.py", "calculate", method, "--as-of", "2026-12-09",
            "--event", f"{next(iter(fixture['events']))}={event}"]
    for k,v in (next(iter(fixture["examples"].values())) | facts).items():
        args.extend(["--input", f"{k}={v}"])
    packet = json.loads(subprocess.check_output(args, cwd=ROOT, text=True))
    return json.loads(packet["calculations"][0]["lean_output"])


class Editions(unittest.TestCase):
    def test_weekly_knowledge_and_application_dates(self):
        sources, methods = read_registry()
        method = methods[FINANCIAL]
        when = CASES[FINANCIAL]["events"]
        for cutoff, last_value in [("2023-10-30", []), ("2023-10-31", ["15510"]),
                                   ("2023-11-17", ["15510","15510"]),
                                   ("2023-11-30", ["15510","15510","15720"])]:
            data = published_editions(method, sources, when, cutoff, "public")
            self.assertEqual([e["value"] for e in data["history"][0]["editions"]], last_value)
        self.assertEqual(select(method,sources,when,"2024-01-15")["status"], "unresolved")

    def test_future_event_is_reported_separately(self):
        sources, methods = read_registry()
        result = audit(sources, {COMPARISON:methods[COMPARISON]}, CASES, "2026-12-09")
        row = result["method_details"][0]
        self.assertEqual(row["views"]["reviewer_at_latest_event"],
                         {"cutoff":None, "status":"event_after_review_cutoff"})
        self.assertEqual(row["views"]["reviewer_at_cutoff"]["status"], "sources_selected")

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR") and shutil.which("pdftotext"), "Requires cached official editions and Poppler")
    def test_source_members_and_two_variants(self):
        sources, _ = read_registry()
        cache = Path(os.environ["PAYMENT_EVIDENCE_DIR"])
        archive = sources["lis-cy24-nov30"]
        with ZipFile(cache / archive["sha256"]) as z:
            self.assertEqual(hashlib.sha256(z.read(archive["weekly_archive_member"])).hexdigest(), archive["member_sha256"])
        for sid, line in [("lis-cy27-at-2026-url", b"150% FPL and resources"), ("lis-cy27-limits", b"150% FPL and resources")]:
            pdf_text = subprocess.check_output(["pdftotext","-layout",str(cache / sources[sid]["sha256"]),"-"])
            self.assertIn(b"November 5, 2026", pdf_text)
            table_row = next(x for x in pdf_text.splitlines() if line in x)
            self.assertIn(b"$18,710" if sid=="lis-cy27-at-2026-url" else b"$18,090", table_row)


@unittest.skipUnless(shutil.which("lake"), "Requires Lean")
class Decisions(unittest.TestCase):
    def test_income_and_asset_equality_in_three_years(self):
        for year, limit in [(2024,1572000),(2025,1610000),(2026,1659000)]:
            event = f"{year}-01-15"
            own = dict(countable_resources_cents=str(limit))
            self.assertTrue(calculate(FINANCIAL,event,**own)["both_financial_tests_met"])
            self.assertFalse(calculate(FINANCIAL,event,countable_resources_cents=str(limit+1))["resource_test_met"])
            self.assertFalse(calculate(FINANCIAL,event,countable_annual_income_cents="1500000")["income_test_met"])
        self.assertEqual(calculate(FINANCIAL,"2025-01-01",financial_record="2026-12-10/unseen")["status"],"unresolved")

    def test_copay_ceiling_and_dated_enrollment(self):
        for year, lower, other in [(2024,155,1120),(2025,160,1215),(2026,160,1265)]:
            when=f"{year}-10-18"
            facts=dict(claim_record=when+"/example",subsidy_month=f"{year}10",subsidy_record=when+"/award")
            self.assertEqual(calculate(FILL,when,**facts,drug_class="351k-biological")["beneficiary_cents"],lower)
            result=calculate(FILL,when,**facts,beneficiary_tier="qmb-only",drug_class="other")
            self.assertEqual((result["beneficiary_cents"],result["low_income_cost_sharing_subsidy_cents"]), (other,2000-other))
        self.assertEqual(calculate(FILL,"2025-10-18",beneficiary_tier="full-dual-qualifying-hcbs")["beneficiary_cents"],0)
        self.assertEqual(calculate(FILL,"2025-10-18",ordinary_plan_liability_cents="75")["beneficiary_cents"],75)
        for changes in [dict(phase="straddle"),dict(subsidy_month="202509"),dict(subsidy_record="unknown"),
                        dict(claim_record="2025-10-17/premature"),dict(phase="catastrophic")]:
            self.assertEqual(calculate(FILL,"2025-10-18",**changes)["status"],"unresolved")

    def test_table_rows_are_separate_from_any_award(self):
        result=calculate(COMPARISON,"2027-05-01")
        self.assertEqual(result,{"status":"textual_comparison", "cy2026_url_table2_within_limit":True,
                                 "cy2027_url_table2_within_limit":False})


if __name__=="__main__":
    unittest.main()
