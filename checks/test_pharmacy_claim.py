"""Check NDC snapshot selection, evidence cutoffs and archived replay excerpts."""
import csv
import io
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import pharmacy_claim as rx
from payment_review import read_registry, select


def stream(*items):
    s = io.StringIO()
    out = csv.DictWriter(s, fieldnames=rx.REQUIRED)
    out.writeheader()
    for item in items:
        row = dict(zip(rx.REQUIRED, ["00003089421", "TEST", "07/23/2025", "07/23/2025", "C/I",
                                     "EA", "N", "B", "9.69129", "", ""]))
        out.writerow(row | item)
    s.seek(0)
    return s


class PharmacyClaimTests(unittest.TestCase):
    def test_selected_ndc_rate_and_effective_date(self):
        result = rx.lookup_rows(stream({}, {"As of Date": "07/30/2025", "NADAC Per Unit": "0.1"}),
                                "00003089421", expected_count=1)
        self.assertEqual((result["status"], result["millionths_usd"]), ("published", 9691290))
        self.assertEqual(rx.lookup_rows(stream({"Effective Date": "07/24/2025"}), "00003089421",
                                       expected_count=1)["status"], "unresolved")

    def test_duplicate_or_incomplete_edition_never_proves_absence(self):
        self.assertEqual(rx.lookup_rows(stream({}, {"NADAC Per Unit": "0.90"}), "00003089421", 2)["status"],
                         "unresolved")
        self.assertEqual(rx.lookup_rows(stream({}), "00000000001", 2)["status"], "unresolved")
        self.assertEqual(rx.lookup_rows(stream({}), "00000000001", 1)["status"], "absent")
        with self.assertRaises(ValueError):
            rx.lookup_rows(stream({}), "3089421", 1)

    def test_other_path_and_precision(self):
        for override in ({"OTC": "Y"}, {"Pricing Unit": "ML"}, {"Pharmacy Type Indicator": "S"},
                         {"Corresponding Generic Drug NADAC Per Unit": "0.45"}):
            self.assertEqual(rx.lookup_rows(stream(override), "00003089421", 1)["status"], "other-row")
        for value in ("0", "NaN", "0.1234567"):
            self.assertEqual(rx.lookup_rows(stream({"NADAC Per Unit": value}), "00003089421", 1)["status"],
                             "unresolved")

    def test_date_and_knowledge_gates(self):
        sources, methods = read_registry()
        expected = [("2025-07-23", "2025-07-23", "unresolved"),
                    ("2025-07-24", "2026-12-09", "unresolved"),
                    ("2025-07-23", "2026-12-09", "sources_selected")]
        for service, cutoff, status in expected:
            self.assertEqual(select(methods[rx.METHOD], sources, {"service": service}, cutoff)["status"], status)

    def test_actual_excerpts_match_independent_annual_csv(self):
        cache = rx.default_cache()
        if not (cache / rx.ARCHIVE_SHA).is_file():
            self.skipTest("Fetch the annual CMS NADAC file with payment_evidence.py")
        for ndc, (name, classification, rate) in rx.EXCERPTS.items():
            full = rx.lookup(ndc, cache, rx.ARCHIVE_SHA)
            self.assertEqual((full["description"], full["rate_class"], full["usd_per_unit"]),
                             (name, classification, rate))
            self.assertEqual((full["rate_effective"], full["snapshot"]), ("2025-07-23", "2025-07-23"))
        third_ndc = rx.lookup("00054014025", cache, rx.ARCHIVE_SHA)
        self.assertEqual((third_ndc["description"], third_ndc["usd_per_unit"]),
                         ("ACARBOSE 25 MG TABLET", "0.15059"))


if __name__ == "__main__":
    unittest.main()
