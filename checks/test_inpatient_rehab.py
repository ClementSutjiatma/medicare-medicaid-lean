"""Independent IRF oracle witnesses, correction replay and historical source boundaries."""
from decimal import Decimal
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from inpatient_rehab import (CMG, METHOD, Unresolved, WAGE_PREFIX, facility_factors,
                             find_wage, official_facts, records)
from payment_review import read_registry, select


class InpatientRehabReview(unittest.TestCase):
    def test_cutoffs_are_independent(self):
        s, m = read_registry()
        for discharge, cutoff, audience, status in (
            ("2024-09-30", "2026-12-09", "public", "unresolved"),
            ("2025-10-01", "2026-12-09", "reviewer", "unresolved"),
            ("2024-10-01", "2026-12-09", "reviewer", "sources_selected"),
            ("2025-09-30", "2026-12-09", "public", "sources_selected"),
            ("2025-01-15", "2025-01-15", "public", "unresolved"),
            ("2025-01-15", "2026-12-08", "reviewer", "unresolved")):
            with self.subTest(discharge=discharge, cutoff=cutoff, audience=audience):
                self.assertEqual(select(m[METHOD], s, {"discharge": discharge}, cutoff, audience)["status"], status)

    def test_prior_wage_and_transition(self):
        row = dict(supplementalWageIndexIndicator="3", supplementalWageIndex="1.0000",
                   cbsaActualGeographicLocation="12345", hospitalQualityIndicator="",
                   supplementalSecurityIncomeRatio="0", medicaidRatio="0", capitalIndirectMedicalEducationRatio="")
        hit = facility_factors(row, Decimal(".9000"))
        self.assertEqual((hit["wage_10000"], hit["rural_10000"], hit["quality"]), (9500,10993,"reduced"))
        row["supplementalWageIndex"] = ""
        with self.assertRaises(Unresolved):
            facility_factors(row, Decimal("0.9000"))

    def test_wage_placeholder_unresolved(self):
        with self.assertRaises(Unresolved):
            find_wage(iter([["State Code","Nonurban Area","Wage Index"], ["31","state","-----"]]), "31", True)


@unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Set PAYMENT_EVIDENCE_DIR for verified IRF archive tests")
class InpatientRehabArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = Path(os.environ["PAYMENT_EVIDENCE_DIR"])
        cls.sources, _ = read_registry()

    def test_original_versus_corrected_geography(self):
        old = (CMG[0], WAGE_PREFIX.replace("CN", "FR") + "B_508.csv")
        (row_before, before), _ = records(self.cache, self.sources, old, find_wage, "26", True)
        f, rows = official_facts(self.cache, self.sources, "2025-01-15", "26T025", "0101", "none")
        self.assertEqual((before, row_before, rows[2]["record"], f["wage_10000"], f["rural_10000"], f["lip_10000"]),
                         (Decimal(".7887"), 26, 26, 7941, 11490, 176))
        self.assertEqual(rows[1]["effective"], "20241001")

    def test_all_tiers_and_source_rows(self):
        for tier, weight, length in (("none",7394,8), ("1",9790,10), ("2",8491,10), ("3",7759,9)):
            with self.subTest(tier=tier):
                f, refs = official_facts(self.cache, self.sources, "2025-01-15", "013025", "0101", tier)
                self.assertEqual((f["weight_10000"], f["alos"], f["wage_10000"], f["lip_10000"]),
                                 (weight,length,8025,644))
                self.assertEqual([r["record"] for r in refs], [2,67,196])
        with self.assertRaises(Unresolved):
            official_facts(self.cache, self.sources, "2025-01-15", "013025", "5001", "none")

    @unittest.skipUnless(shutil.which("lake"), "Add the pinned Lake toolchain to PATH")
    def test_normal_route_against_cms_executable(self):
        defaults = ["--cache", str(self.cache), "--as-of", "2026-12-09", "--discharge", "2025-01-15",
                    "--admission", "2025-01-05", "--facts-record", "2025-01-15/test", "--ordinary-facts", "yes",
                    "--ccn", "013025", "--cmg", "0101", "--tier", "none", "--disposition", "home", "--interruption", "none"]
        cases = [
            ([], "1269364", 0),
            (["--admission","2025-01-12","--disposition","transfer"], "555346", 0),
            (["--admission","2025-01-12"], "293564", 0),
            (["--admission","2024-12-30","--disposition","expired"], "4091702", 0),
            (["--ccn","26T025"], "1384157", 0),
            (["--interruption","same/2025-01-06/2025-01-08"], "stay days 8", 0),
            (["--interruption","same/2025-01-06/2025-01-09"], "separate admissions", 3),
            (["--facts-record","2026-12-10/late"], "known by the cutoff", 3)]
        for args, expected, code in cases:
            with self.subTest(args=args):
                run = subprocess.run([sys.executable, str(ROOT / "scripts/inpatient_rehab.py"), *defaults, *args],
                                     cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(run.returncode, code, run.stderr)
                data = json.loads(run.stdout)
                self.assertIn(expected, data["calculations"][0]["lean_output"])
                self.assertEqual(len(data["source_rows"]), 3)


if __name__ == "__main__":
    unittest.main()
