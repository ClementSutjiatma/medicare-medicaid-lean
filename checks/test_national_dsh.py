"""Annual nationwide Medicaid DSH selections and conditional payer decisions."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import read_registry, select
from extract_national_dsh import national_threshold, ratio_basis_points

LOOK = "medicaid-dsh-national-exception"
CAP = "medicaid-dsh-national-roster-limit"
DATA = ROOT / "Rules/NationalDSHData.lean"
CACHE = os.environ.get("PAYMENT_EVIDENCE_CACHE") or os.environ.get("PAYMENT_EVIDENCE_DIR")


class Releases(unittest.TestCase):
    def test_release_publication_and_project_access(self):
        src, methods = read_registry()
        starts = {"rate_year_start": "2022-07-01"}
        for cutoff, audience, status in (("2024-04-04", "public", "unresolved"), ("2024-04-05", "public", "sources_selected"),
                                        ("2024-04-05", "reviewer", "unresolved"), ("2026-12-09", "reviewer", "sources_selected")):
            self.assertEqual(select(methods[LOOK], src, starts, cutoff, audience)["status"], status)
        seen = select(methods[LOOK], src, {"rate_year_start": "2025-10-01"}, "2025-09-30", "public")
        self.assertEqual(seen["status"], "sources_selected")
        self.assertEqual(seen["basis"][0]["id"], "cms-national-dsh-exceptions-fy2026")
        self.assertEqual(select(methods[LOOK], src, {"rate_year_start": "2026-10-01"}, "2026-12-09")["status"], "unresolved")

    def test_national_totals_and_exact_texas_crosswalks(self):
        national = {}
        for year, block in re.findall(r'  \| (20\d+) => "([^"]+)"', DATA.read_text()):
            national[int(year)] = {line.split("|")[0]: line.split("|")[1:] for line in block.splitlines()}
        self.assertEqual([len(r) for r in national.values()], [6024, 6008, 6038, 6054, 6110])
        self.assertEqual(sum(map(len, national.values())), 30234)
        self.assertEqual([sum(v[-1] != "0" for v in r.values()) for r in national.values()], [333, 330, 329, 332, 339])
        texas = json.loads((ROOT / "docs/payment-models/medicaid-dsh-texas-tables.json").read_text())
        for year in (2022, 2023):
            state_rows = texas[f"exceptions_{year}"]
            federal_rows = {ccn: r for ccn, r in national[year].items() if r[0] == "TX"}
            self.assertEqual(federal_rows.keys(), state_rows.keys())
            for ccn, old in state_rows.items():
                row = federal_rows[ccn]
                bits = int(row[4])
                self.assertEqual((int(row[2]), int(row[3]), bool(bits & 1), bool(bits & 2), bool(bits)),
                                 (old["ssi_days"], old["ssi_percent_basis_points"], old["qualifies_by_days"],
                                  old["qualifies_by_percent"], old["qualifies"]))
        self.assertEqual(national[2023]["314005"], ["NJ", "1455", "2000", "10000", "2"])

    def test_percentage_rounding_and_interpolated_threshold(self):
        self.assertEqual(ratio_basis_points(0, 0), 0)
        self.assertEqual(ratio_basis_points(2000, 1455), 10000)
        self.assertEqual(ratio_basis_points(1, 32), 313)
        self.assertEqual(national_threshold([0, 50]), 49)
        self.assertEqual(national_threshold([0, 49]), 48)

    @unittest.skipUnless(CACHE, "requires archived original national workbooks")
    def test_rebuild_all_three_sheets_per_year(self):
        src, _ = read_registry()
        args = []
        for year in range(2022, 2027):
            s = src[f"cms-national-dsh-exceptions-fy{year}"]
            path = Path(CACHE) / s["sha256"]
            with path.open("rb") as f:
                self.assertEqual(hashlib.file_digest(f, "sha256").hexdigest(), s["sha256"])
            args += [f"--fy{year}", str(path)]
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "rows.lean"
            p = subprocess.run([sys.executable, str(ROOT / "scripts/extract_national_dsh.py"), *args, "--output", str(target)],
                               capture_output=True, text=True, check=True)
            self.assertEqual(target.read_bytes(), DATA.read_bytes())
            self.assertEqual([json.loads(line)["thresholds"] for line in p.stdout.splitlines()],
                             [[7041, 1185], [6806, 1089], [6972, 1001], [6959, 990], [6888, 956]])


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean")
class Payment(unittest.TestCase):
    def calc(self, method, label, events=None, cutoff="2026-12-09", audience="reviewer", **inputs):
        case = json.loads((ROOT / "checks/payment-cases.json").read_text())[method]
        args = [sys.executable, "scripts/payment_review.py", "calculate", method, "--as-of", cutoff, "--audience", audience]
        for k, v in (case["events"] | (events or {})).items():
            args += ["--event", f"{k}={v}"]
        for k, v in (case["examples"][label] | inputs).items():
            args += ["--input", f"{k}={v}"]
        out = subprocess.run(args, cwd=ROOT, check=True, text=True, capture_output=True)
        return json.loads(json.loads(out.stdout)["calculations"][0]["lean_output"])

    def test_real_rosters_dates_caps_and_boundary_ties(self):
        label = "leading-zero CCN"
        row = self.calc(LOOK, label, {"rate_year_start": "2022-07-01"}, cutoff="2024-04-05", audience="public")["published_exception_row"]
        self.assertEqual((row["ccn"], row["federal_roster_year"], row["published_yyyymmdd"]), ("010001", 2022, 20240405))
        tie = self.calc(LOOK, label, {"rate_year_start": "2024-10-01"}, ccn="232031", provider_jurisdiction="MI")["published_exception_row"]
        self.assertEqual((tie["ssi_percent_basis_points"], tie["national_percent_threshold_basis_points"], tie["qualifies_by_percent"]), (990, 990, True))
        cap = self.calc(LOOK, label, {"rate_year_start": "2022-10-01"}, ccn="314005", provider_jurisdiction="NJ")["published_exception_row"]
        self.assertEqual((cap["total_inpatient_days"], cap["medicare_part_a_ssi_days"], cap["ssi_percent_basis_points"], cap["qualifies"]), (1455, 2000, 10000, True))
        for values in ({"ccn": "10001"}, {"ccn": "999999"}, {"provider_jurisdiction": "AK"}):
            self.assertEqual(self.calc(LOOK, label, **values)["status"], "unresolved")

    def test_territories_location_and_annual_absence(self):
        label = "American Samoa published nonqualifier"
        row = self.calc(LOOK, label)["published_exception_row"]
        self.assertEqual((row["provider_jurisdiction"], row["qualifies"]), ("AS", False))
        self.assertEqual(self.calc(LOOK, label, {"rate_year_start": "2025-10-01"})["status"], "unresolved")
        for jurisdiction, ccn in (("PR", "400001"), ("AS", "640001")):
            d = self.calc(CAP, "NY higher legacy amount", ccn=ccn, provider_jurisdiction=jurisdiction,
                          payer_route_and_source=f"{jurisdiction}@ordinary-approved-dsh@2026-12-09/synthetic-territory-route")
            self.assertEqual(d["status"], "unresolved")

    def test_connected_limit_requires_separate_payer_authority(self):
        high = self.calc(CAP, "NY higher legacy amount")
        self.assertEqual((high["selected_raw_cents"], high["published_exception_row"]["federal_roster_year"]), (123500, 2025))
        self.assertEqual(self.calc(CAP, "qualifier selects higher primary amount")["selected_raw_cents"], 103500)
        ordinary = self.calc(CAP, "ordinary hospital without secondary counterfactual")
        self.assertEqual((ordinary["nonnegative_limit_cents"], ordinary["legacy_raw_cents"]), (103500, None))
        self.assertTrue(self.calc(CAP, "separately verified out-of-state provider")["exception"])
        for authority in ("NY@special-demonstration@2026-12-09/waiver", "NY@ordinary-approved-dsh@2026-12-10/later", "unknown"):
            self.assertEqual(self.calc(CAP, "NY higher legacy amount", payer_route_and_source=authority)["status"], "unresolved")
