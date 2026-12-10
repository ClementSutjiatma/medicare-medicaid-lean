"""Check the state-specific claim results and their independent evidence dates."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import corroboration, read_registry, select
from payment_evidence import verify

AL = "al-qmb-part-b-crossover"
MN = "mn-qmb-part-b-crossover"
OH = "oh-qmb-part-b-hospital-crossover"


class SourceRecord(unittest.TestCase):
    def test_alabama_approval_discrepancy_does_not_move_effective_or_reviewer_date(self):
        sources, methods = read_registry()
        page = sources["al-spa-10-002-crossover"]
        self.assertEqual((page["approved_on"], page["effective_from"]), ("2010-04-22", "2010-05-14"))
        early = corroboration(methods[AL], sources, "2026-12-08", "reviewer")
        self.assertEqual(early["available_validation_sources"], [])
        checked = corroboration(methods[AL], sources, "2026-12-09", "reviewer")
        row = next(r for r in checked["available_validation_sources"] if r["id"] == "al-spa-10-002-directory")
        self.assertEqual(row["reported_history"]["directory_approval"], "2010-04-23")
        self.assertEqual(row["reported_history"]["signed_approval"], page["approved_on"])
        self.assertEqual(row["reported_history"]["service_effective"], page["effective_from"])

    def test_minnesota_cms_link_and_official_payload(self):
        sources, methods = read_registry()
        result = corroboration(methods[MN], sources, "2026-12-09", "reviewer")
        tables = {r["id"]: r for r in result["available_validation_sources"]}
        index = tables["mn-spa-20-0016-cms-directory"]
        payload = tables[index["reported_history"]["linked_source"]]
        cache = Path(os.environ.get("PAYMENT_EVIDENCE_CACHE", ROOT.parent / "payment-evidence"))
        for row in (index, payload):
            if not (cache / row["sha256"]).is_file():
                self.skipTest("requires hash-verified Minnesota source cache")
            verify(cache / row["sha256"], row["sha256"])
        html = (cache / index["sha256"]).read_text()
        label = html.index("File 1 - Approval Document Media")
        self.assertIn('href="/media/file/1915camendpercapprove2021-07-02.json-2"', html[label:label+1600])
        raw = (cache / payload["sha256"]).read_bytes()
        rows = json.loads(raw)
        self.assertEqual(len(raw), 187)
        self.assertEqual([r["year"] for r in rows], ["2016", "2017", "2018", "2019", "2020*"])
        self.assertTrue(all(set(r) == {"year", "Perc", "Appr"} for r in rows))
        plan = sources[index["reported_history"]["verified_page_source"]]
        self.assertEqual((plan["effective_from"], plan["approved_on"]), ("2020-10-01", "2021-06-24"))

    def test_scoped_days_and_evidence_cutoff(self):
        sources, methods = read_registry()
        for key in (AL, MN, OH):
            for service, cutoff, expected in (
                ("2026-11-30", "2026-12-09", "unresolved"),
                ("2026-12-01", "2026-12-08", "unresolved"),
                ("2026-12-09", "2026-12-09", "sources_selected"),
                ("2026-12-10", "2026-12-10", "unresolved"),
            ):
                with self.subTest(method=key, service=service, cutoff=cutoff):
                    self.assertEqual(select(methods[key], sources, {"service": service}, cutoff)["status"], expected)


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean toolchain and lake build")
class ClaimResults(unittest.TestCase):
    def calculate(self, method, example, **changes):
        cases = json.loads((ROOT / "checks/payment-cases.json").read_text())
        given = cases[method]["examples"][example] | changes
        command = [sys.executable, "scripts/payment_review.py", "calculate", method,
                   "--event", "service=2026-12-04", "--as-of", "2026-12-09"]
        for key, value in given.items():
            command.extend(["--input", f"{key}={value}"])
        p = subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)
        return json.loads(json.loads(p.stdout)["calculations"][0]["lean_output"])

    def test_alabama_outpatient_binding_ceiling_requires_rounding_evidence(self):
        example = "outpatient percentage"
        base = self.calculate(AL, example)
        self.assertEqual((base["medicaid_cents"], base["beneficiary_cents"]), (1000, 0))
        facts = dict(medicare_allowed=10001, coinsurance=2001)
        self.assertEqual(self.calculate(AL, example, **facts)["status"], "unresolved")
        below = self.calculate(AL, example, outpatient_percentage_bps=7000, **facts)
        self.assertEqual(below["medicaid_cents"], 0)
        self.assertEqual(self.calculate(AL, example, outpatient_percentage_bps="unknown")["status"], "unresolved")

    def test_minnesota_published_line_and_specific_mental_health_exclusion(self):
        published = self.calculate(MN, "published professional amounts")
        self.assertEqual((published["medicaid_cents"], published["provider_cash_cents"]), (647, 2177))
        self.assertEqual(self.calculate(MN, "psychologist mental health")["medicaid_cents"], 2000)
        for kind in ("psychiatrist", "mental-health-aprn"):
            self.assertEqual(self.calculate(MN, "psychiatrist physician service", service_class=kind)["medicaid_cents"], 0)

    def test_ohio_discretion_is_distinct_from_missing_data(self):
        example = "documented agency inability to set a maximum"
        agency = self.calculate(OH, example)
        self.assertEqual(agency["status"], "state_discretion_unresolved")
        self.assertIsNone(agency["medicaid_cents"])
        self.assertEqual((agency["permitted_full_sharing_cents"], agency["beneficiary_cents"]), (2000, 0))
        self.assertNotIn("permitted_full_sharing_cents", self.calculate(OH, example, medicaid_fee="unknown"))
        actual = self.calculate(OH, "whole hospital claim after other insurer", medicare_cash=7840)
        self.assertEqual((actual["medicaid_cents"], actual["provider_cash_cents"], actual["protected_unpaid_cost_sharing_cents"]),
                         (800, 9140, 700))

    def test_future_record_bad_class_and_other_payer_gate(self):
        for method, example, changes in (
            (AL, "ambulance with partial state room", dict(facts_record="2026-12-10/test")),
            (MN, "ESRD dialysis", dict(service_class="hospital-outpatient")),
            (MN, "ESRD dialysis", dict(program="oh-qmb-plus")),
            (AL, "ordinary physician at the state ceiling", dict(other_insurer_cash=100)),
            (OH, "whole hospital claim after other insurer", dict(medicaid_fee=15000)),
        ):
            with self.subTest(method=method, changes=changes):
                self.assertEqual(self.calculate(method, example, **changes)["status"], "unresolved")
