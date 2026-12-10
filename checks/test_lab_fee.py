"""Check CLFS source timing, quarter selection, and exact CMS rate lookup."""
from collections import Counter
import csv
from datetime import date, timedelta
from decimal import Decimal
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from lab_fee import METHOD, lookup
from payment_review import read_registry, select

HEADER = "YEAR,HCPCS,MOD,EFF_DATE,INDICATOR,RATE\n"
CUTOFF = "2026-12-09"


def example(modifier="", fee="2.25", indicator="N", effective="20250101"):
    return f"2025,Z0001,{modifier},{effective},{indicator},{fee}\n"


def synthetic(rows, *, modifier="", day=date(2025, 1, 1), header=HEADER):
    return lookup(io.StringIO("Introductory source note\n" + header + rows), "Z0001", modifier, day)


def run_cli(cache, service, code, charge, standard="yes", modifier="none", cutoff=CUTOFF):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts/lab_fee.py"), "--cache", str(cache),
         "--service", service, "--as-of", cutoff, "--code", code, "--modifier", modifier,
         "--charge-cents", str(charge), "--standard-line", standard],
        cwd=ROOT, text=True, capture_output=True,
    )


class RateParsing(unittest.TestCase):
    def test_exact_decimals_and_historical_schema(self):
        for fee, expected in (("7", 700), ("007.2", 720), ("00007.20", 720), ("0.01", 1)):
            with self.subTest(fee=fee):
                self.assertEqual(synthetic(example(fee=fee))["fee_cents"], expected)
        row = "2024,Z0001,,20240101,N,7.2\n"
        self.assertEqual(synthetic(row, header=HEADER.replace("RATE", "RATE2024"),
                                   day=date(2024, 1, 1))["fee_cents"], 720)
        with self.assertRaises(ValueError):
            synthetic(row, header=HEADER.replace("RATE", "UNRECOGNIZED"))

    def test_exact_modifier_and_duplicate_keys(self):
        unmodified = example(fee="10.10")
        rows = unmodified + example("QW")
        self.assertEqual(synthetic(rows)["fee_cents"], 1010)
        self.assertEqual(synthetic(rows, modifier="QW")["fee_cents"], 225)
        self.assertEqual(synthetic(unmodified, modifier="QW")["status"], "unresolved")
        self.assertEqual(synthetic(example("QW"))["status"], "unresolved")
        for duplicate in (unmodified, example(fee="99.99")):
            result = synthetic(rows + duplicate)
            self.assertEqual(result["status"], "unresolved")
            self.assertNotIn("fee_cents", result)

    def test_positive_special_rows_retain_evidence_without_ordinary_allowance(self):
        _, methods = read_registry()
        routes = {"Specimen collection": "medicare-clfs-specimen-collection",
                  "travel": "medicare-clfs-specimen-travel", "Pap": "medicare-clfs-pap-minimum"}
        for code, route in [
            ("36415", "Specimen collection"), ("G0471", "Specimen collection"),
            ("P9612", "Specimen collection"), ("P9615", "Specimen collection"),
            ("P9603", "travel"), ("P9604", "travel"),
            ("G0123", "Pap"), ("88142", "Pap"), ("P3000", "Pap"), ("Q0111", "Pap"),
        ]:
            with self.subTest(code=code):
                data = HEADER + f"2025,{code},,20250101,N,11.09\n"
                row = lookup(io.StringIO(data), code, "", date(2025, 7, 1))
                self.assertEqual((row["status"], row["published_fee_cents"]), ("unresolved", 1109))
                self.assertIn(route, row["reason"])
                self.assertEqual(row["separate_method"], routes[route])
                self.assertIn(row["separate_method"], methods)
                self.assertNotIn("fee_cents", row)

    def test_withholds_local_unknown_zero_and_missing_values(self):
        for row in (example(indicator="L"), example(indicator="?"), example(fee=""),
                    example(fee="0.00"), example(fee="-1.00"), example(fee="1.005"),
                    example(fee="1e2"), example(effective="20250102")):
            with self.subTest(row=row):
                result = synthetic(row)
                self.assertEqual(result["status"], "unresolved")
                self.assertNotIn("fee_cents", result)
        self.assertEqual(synthetic(example(), day=date(2026, 1, 1))["status"], "unresolved")
        with self.assertRaises(ValueError):
            synthetic(example(effective="20250230"))


class ReleaseSelection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources, methods = read_registry()
        cls.method = methods[METHOD]
        cls.editions = json.loads((ROOT / "docs/clinical-lab-releases.json").read_text())

    def test_quarter_and_annual_regulation_boundaries(self):
        self.assertEqual(len(self.editions), 8)
        for edition in self.editions:
            start = date.fromisoformat(edition["from_day"])
            last = date.fromisoformat(edition["until_day"]) - timedelta(days=1)
            for day in (start, last):
                with self.subTest(day=day):
                    result = select(self.method, self.sources, {"service": day.isoformat()}, CUTOFF)
                    self.assertEqual(result["status"], "sources_selected")
                    self.assertEqual({s["id"] for s in result["basis"]},
                                     {edition["source"], "clfs-assigned-1395l-2024-25",
                                      "clfs-414507-2024" if day.year == 2024 else "clfs-414507"})
        for day in ("2023-12-31", "2026-01-01"):
            self.assertEqual(select(self.method, self.sources, {"service": day}, CUTOFF)["status"],
                             "unresolved")

    def test_reviewer_cannot_substitute_previous_or_public_edition(self):
        # Give the public earlier evidence for V2 and the reviewer later evidence.
        # Every other dependency, including Q2, is already accessible in the fixture.
        sources = {key: dict(value) for key, value in self.sources.items()}
        early = {"date": "2025-07-10", "evidence": "Synthetic earlier observation"}
        for source in sources.values():
            source.update(reviewer_by=early, public_by=early)
        key = "clfs-2025-q3-national"
        sources[key]["reviewer_by"] = {"date": "2025-08-01", "evidence": "Synthetic later acquisition"}
        event = {"service": "2025-07-01"}
        blocked = select(self.method, sources, event, "2025-07-31", "reviewer")
        self.assertEqual(blocked["status"], "unresolved")
        self.assertEqual(blocked["required_sources_without_access_evidence_at_cutoff"], 1)
        self.assertNotIn(key, json.dumps(blocked))
        self.assertNotIn("clfs-2025-q2-national", json.dumps(blocked))
        for audience, day in (("public", "2025-07-10"), ("reviewer", "2025-08-01")):
            result = select(self.method, sources, event, day, audience)
            self.assertEqual(result["status"], "sources_selected")
            self.assertIn(key, {s["id"] for s in result["basis"]})

    def test_withheld_release_does_not_open_cache_or_return_price(self):
        with tempfile.TemporaryDirectory() as cache:
            run = run_cli(cache, "2025-07-01", "81003", 200, modifier="QW", cutoff="2026-12-08")
        self.assertEqual(run.returncode, 3, run.stderr)
        output = json.loads(run.stdout)
        self.assertEqual(output["status"], "unresolved")
        self.assertNotIn("official_row", output)
        self.assertNotIn("calculations", output)
        self.assertNotIn("25CLABQ3V2", run.stdout)


@unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"),
                     "Set PAYMENT_EVIDENCE_DIR to the authorized CMS evidence cache")
class OfficialReleases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = Path(os.environ["PAYMENT_EVIDENCE_DIR"])
        cls.editions = json.loads((ROOT / "docs/clinical-lab-releases.json").read_text())

    def test_official_archives_and_numeric_inventory(self):
        # Independently parse amounts as decimals for a check on integer conversion.
        for edition in self.editions:
            with self.subTest(edition=edition["csv"]):
                data = (self.cache / edition["sha256"]).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), edition["sha256"])
                with ZipFile(io.BytesIO(data)) as archive:
                    with archive.open(edition["csv"]) as raw, io.TextIOWrapper(raw, encoding="cp1252", newline="") as file:
                        counts, keys = Counter(), set()
                        for row in csv.reader(file):
                            if len(row) < 6 or not row[0].strip().isdigit():
                                continue
                            key = row[1].strip(), row[2].strip()
                            self.assertNotIn(key, keys)
                            keys.add(key)
                            if row[4].strip() != "N":
                                counts["local_or_other"] += 1
                            else:
                                fee = Decimal(row[5].strip())
                                self.assertEqual(fee * 100, (fee * 100).to_integral_value())
                                counts["national_positive" if fee > 0 else "no_positive_rate"] += 1
                    self.assertEqual(len(keys), edition["publisher_rows"])
                    for field in ("national_positive", "local_or_other", "no_positive_rate"):
                        self.assertEqual(counts[field], edition[field])
                    with archive.open(edition["csv"]) as raw, io.TextIOWrapper(raw, encoding="cp1252", newline="") as file:
                        day = date.fromisoformat(edition["from_day"])
                        row = lookup(file, "81432", "", day)
                        self.assertEqual(row["fee_cents"], 67905 if day.year == 2024 else 130395)

    def test_real_collection_and_pap_rows_cannot_force_ordinary_payment(self):
        for code, fee in [("G0471", 1109), ("G0123", 2026)]:
            with self.subTest(code=code):
                run = run_cli(self.cache, "2025-07-01", code, 500, standard="yes")
                self.assertEqual(run.returncode, 3, run.stderr)
                result = json.loads(run.stdout)
                self.assertEqual(result["calculation_status"], "unresolved")
                self.assertNotIn("calculations", result)
                row = result["official_row"]
                self.assertEqual((row["code"], row["published_fee_cents"]), (code, fee))
                self.assertNotIn("fee_cents", row)

    @unittest.skipUnless(shutil.which("lake"), "Add the repository's pinned Lake toolchain to PATH")
    def test_version_two_qw_claim_through_lean(self):
        run = run_cli(self.cache, "2025-07-01", "81003", 200, modifier="QW")
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        row = result["official_row"]
        self.assertEqual((row["member"], row["row"], row["fee_cents"], row["effective"]),
                         ("CLFS 2025 Q3V2.csv", 639, 225, "2025-01-01"))
        calc = result["calculations"][0]["lean_output"]
        for expected in ("allowedCents := 200", "beneficiaryCents := 0", "grossMedicareCents := 200"):
            self.assertIn(expected, calc)
        run = run_cli(self.cache, "2025-07-01", "81003", 200, standard="unknown", modifier="QW")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("none", json.loads(run.stdout)["calculations"][0]["lean_output"])


if __name__ == "__main__":
    unittest.main()
