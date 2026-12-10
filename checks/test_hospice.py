"""FY 2025 hospice geography, access dates, single-day pricing and clinical boundaries."""
import io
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
from hospice_county import CONNECTICUT, METHOD, NATIONAL, WAGES, county_rate
from payment_review import corroboration, read_registry, select
from published_fee import verified_member


def invoke(cache, *args):
    default = ["--service", "2025-01-15", "--as-of", "2026-12-09", "--county", "01001",
               "--level", "routine", "--quality", "submitted", "--location", "residence",
               "--stay-day", "60", "--days-to-death", "6", "--rn-units", "12",
               "--social-worker-units", "8", "--facts-record", "2025-01-22/test", "--ordinary-facts", "yes"]
    return subprocess.run([sys.executable, str(ROOT / "scripts/hospice_county.py"),
                           "--cache", str(cache), *default, *args], cwd=ROOT, text=True, capture_output=True)


class HospiceSources(unittest.TestCase):
    def test_conflicting_wage_is_unresolved(self):
        head = b"FIPS County Code,county,state,old,old name,new,new name,Final 2025 Wage Index with 5% Cap\n"
        price = b"01001,SAMPLE,AL,10000,old,10101,new,0.9820\n"
        def check(rows):
            return county_rate(io.BytesIO(head + rows), "01001", NATIONAL)
        self.assertEqual(check(price + price)["wage_10000"], 9820)
        self.assertEqual(len(check(price + price)["rows"]), 2)
        self.assertEqual(check(price + price.replace(b"0.9820", b"0.9819"))["status"], "unresolved")
        self.assertEqual(check(price.replace(b"SAMPLE", b"STATEWIDE"))["status"], "unresolved")

    def test_event_and_knowledge_cutoffs(self):
        sources, methods = read_registry()
        for day, current in (("2025-05-21", "hospice-cp-4393-pricer"),
                             ("2025-05-22", "hospice-cp-13089-pricer")):
            result = select(methods[METHOD], sources, {"service": day}, "2026-12-09")
            self.assertEqual(result["status"], "sources_selected")
            self.assertIn(current, {s["id"] for s in result["basis"]})
        after = select(methods[METHOD], sources, {"service": "2025-10-01"}, "2026-12-09")
        self.assertEqual(after["status"], "unresolved")
        report = corroboration(methods[METHOD], sources, "2016-03-30", "public")
        self.assertEqual(report["available_validation_sources"][0]["id"], "hospice-oig-gip-2012")
        self.assertFalse(corroboration(methods[METHOD], sources, "2016-03-30", "reviewer")["available_validation_sources"])

    def test_location_and_temporal_failures_precede_cache_access(self):
        with tempfile.TemporaryDirectory() as cache:
            for opts in (("--location", "inpatient-facility"), ("--location", "multiple-or-unknown"),
                         ("--as-of", "2025-01-22")):
                with self.subTest(opts=opts):
                    run = invoke(cache, *opts)
                    self.assertEqual(run.returncode, 3, run.stderr)
                    self.assertNotIn("official_wage", json.loads(run.stdout))
                    self.assertNotIn("calculations", json.loads(run.stdout))


@unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Set PAYMENT_EVIDENCE_DIR to the verified CMS archive")
class HospiceOfficial(unittest.TestCase):
    def test_corrected_connecticut_and_georgia_and_duplicate_counties(self):
        sources, _ = read_registry()
        h = sources[WAGES]["sha256"]
        for fips, member, area, wage, lines in (
                ("09150", CONNECTICUT, "50030", 10197, 1),
                ("09110", CONNECTICUT, "25540", 10601, 2),
                ("13179", NATIONAL, "25980", 8886, 1),
                ("06037", NATIONAL, "31084", 12969, 2),
                ("01001", NATIONAL, "33860", 8475, 1)):
            with self.subTest(fips=fips), verified_member(Path(os.environ["PAYMENT_EVIDENCE_DIR"]) / h, h, member) as raw:
                result = county_rate(raw, fips, member)
                self.assertEqual((result["final_area_or_transition_code"], result["wage_10000"],
                                  len(result["rows"])), (area, wage, lines))

    @unittest.skipUnless(shutil.which("lake"), "Add the pinned Lake toolchain to PATH")
    def test_official_rate_and_clinical_evidence(self):
        cache = os.environ["PAYMENT_EVIDENCE_DIR"]
        for args, expected in (
            ((), "gross total cents 44085"),
            (("--days-to-death", "7"), "SIA cents 0, gross total cents 20201"),
            (("--facts-record", "2025-01-20/test"), "Unresolved hospice payment"),
            (("--ordinary-facts", "unknown"), "Unresolved hospice payment"),
            (("--level", "continuous", "--days-to-death", "unknown", "--rn-units", "0",
              "--social-worker-units", "0", "--quarter-units", "33", "--nursing-units", "20"),
             "gross total cents 49258"),
            (("--level", "respite", "--location", "inpatient-facility", "--respite-day", "6",
              "--days-to-death", "unknown", "--rn-units", "0", "--social-worker-units", "0"),
             "From respite day six"),
            (("--level", "respite", "--quality", "reduced", "--location", "inpatient-facility",
              "--respite-day", "5", "--days-to-death", "unknown", "--rn-units", "0",
              "--social-worker-units", "0"), "gross total cents 45223"),
            (("--level", "general-inpatient", "--location", "inpatient-facility", "--days-to-death", "unknown",
              "--rn-units", "0", "--social-worker-units", "0"), "gross total cents 105674")):
            with self.subTest(args=args):
                run = invoke(cache, *args)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn(expected, json.loads(run.stdout)["calculations"][0]["lean_output"])


if __name__ == "__main__":
    unittest.main()
