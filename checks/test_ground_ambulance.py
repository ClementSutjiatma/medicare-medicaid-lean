"""Ground ambulance rate reconciliation, historical source visibility, and claim pricing."""
from fractions import Fraction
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
from ground_ambulance import METHOD, audit_publications, cached, national_fees, zip_rows
from payment_review import corroboration, published_editions, read_registry, select

CUTOFF = "2026-12-09"
CASE = json.loads((ROOT / "checks/payment-cases.json").read_text())[METHOD]
DEMO = json.loads((ROOT / "checks/ground-ambulance-example.json").read_text())


def fraction(r, key):
    f = r[key]
    return Fraction(f["numerator"], f["denominator"])


class History(unittest.TestCase):
    def test_legal_processing_and_reviewer_clocks(self):
        s, m = read_registry()
        event = {"service": "2025-10-10"}
        for cutoff, law, hold in [
            ("2025-10-14", "ambulance-pl119-4", None),
            ("2025-10-15", "ambulance-pl119-4", "ambulance-mln-oct15"),
            ("2025-10-21", "ambulance-pl119-4", "ambulance-mln-oct21"),
            ("2025-11-11", "ambulance-pl119-4", "ambulance-mln-oct21"),
            ("2025-11-12", "ambulance-pl119-37", "ambulance-mln-oct21"),
        ]:
            r = published_editions(m[METHOD], s, event, cutoff, "public")
            self.assertEqual([e["selected_source"] for e in r["history"]], [law, hold])
        self.assertEqual(
            published_editions(m[METHOD], s, event, "2025-11-12", "reviewer")["status"], "unresolved"
        )
        self.assertEqual(select(m[METHOD], s, event, "2025-11-12", "reviewer")["status"], "unresolved")
        r = s["ambulance-mln-aug7"]
        self.assertEqual(
            (r["issued_on"], r["reported_history"]["revision_date"], r["reviewer_by"]["date"]),
            ("2025-08-07", "2025-07-29", CUTOFF),
        )
        self.assertFalse(r["reported_history"]["individual_claim_identified"])

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Requires the archived CMS rates and ZIPs")
    def test_all_quarters_fee_rows_and_provenance(self):
        cache = Path(os.environ["PAYMENT_EVIDENCE_DIR"])
        s, _ = read_registry()
        fees = national_fees(cached(cache, s["ambulance-afs-2025"]))
        self.assertEqual(len(fees), 7 * 109)
        for q, count in [(1, 42951), (2, 42955), (4, 42956)]:
            f = cached(cache, s[f"ambulance-zip5-q{q}-2025"])
            rows = zip_rows(f, q)
            self.assertEqual(len(rows), count)
            self.assertEqual(rows["79830"]["routing"], ("TX", "04412", "99", "super-rural"))
            self.assertEqual(rows["77331"]["routing"], ("TX", "04412", "99", "rural"))
            with self.assertRaisesRegex(ValueError, "another quarter"):
                zip_rows(f, 3)
        other = zip_rows(cached(cache, s["ambulance-zip5-year-end"]), 4)
        self.assertEqual(
            {k: v["routing"] for k, v in rows.items()}, {k: v["routing"] for k, v in other.items()}
        )

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Requires preserved publisher files")
    def test_reproduce_all_three_mac_conflicts_and_july_changes(self):
        cache = Path(os.environ["PAYMENT_EVIDENCE_DIR"])
        s, _ = read_registry()
        r = audit_publications(cache, s, CUTOFF, "reviewer")
        self.assertEqual(r["published_fee_cells_compared"], 70)
        self.assertEqual(
            [(l["hcpcs"], l["locality"], l["national_cents"], l["MAC_cents"]) for l in r["fee_conflicts"]],
            [("A0429", "03", 45466, 35466), ("A0426", "20", 34651, 34641), ("A0434", "50", 93846, 94846)],
        )
        swings = r["July_designations_diverging_from_both_editions"]
        self.assertEqual(len(swings), 396)
        self.assertEqual(sum(x["June_Q3"] == "urban" for x in swings), 87)
        texas = [x for x in swings if x["zip5"] == "77331"][0]
        self.assertEqual(
            (texas["May_Q3"], texas["June_Q3"], texas["October_Q4"]), ("rural", "urban", "rural")
        )
        self.assertFalse(r["July29_corrected_table_in_comparison"])
        self.assertFalse(r["individual_claim_matched"])
        self.assertEqual(
            audit_publications(cache, s, "2025-10-15", "reviewer")["status"], "audit_sources_unavailable"
        )


@unittest.skipUnless(shutil.which("lake"), "Lean executable required")
class Claim(unittest.TestCase):
    def price(self, **facts):
        base = next(iter(CASE["examples"].values()))
        cmd = [
            sys.executable,
            str(ROOT / "scripts/payment_review.py"),
            "calculate",
            METHOD,
            "--as-of",
            CUTOFF,
            "--event",
            "service=2025-10-10",
        ]
        for k, v in (base | facts).items():
            cmd.extend(["--input", f"{k}={v}"])
        r = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
        return json.loads(r["calculations"][0]["lean_output"])

    def test_rural_break_and_transport_shares(self):
        r = self.price()
        self.assertEqual((r["reported_mileage_tenths"], r["first_rural_tenths"]), (171, 170))
        self.assertEqual(fraction(r, "base_allowed_cents"), 33873)
        self.assertEqual(fraction(r, "mileage_allowed_cents"), Fraction(236544, 10))
        self.assertEqual(fraction(r, "allowed_cents"), Fraction(575274, 10))
        self.assertEqual(r["covered_cost_sharing_billable_to_QMB_cents"], 0)
        self.assertEqual(
            fraction(r, "coinsurance_cents") * 4, fraction(r, "medicare_before_sequestration_cents")
        )
        r = self.price(base_charge_cents="1000", mileage_charge_cents="100", remaining_deductible_cents="100")
        self.assertEqual(
            [
                fraction(r, k)
                for k in [
                    "allowed_cents",
                    "deductible_cents",
                    "coinsurance_cents",
                    "medicare_before_sequestration_cents",
                ]
            ],
            [1100, 100, 200, 800],
        )
        self.assertEqual(self.price(loaded_thousandths="100001")["reported_mileage_tenths"], 1010)

    def test_multiple_patients_and_dialysis_reduction(self):
        r = self.price(passengers="2")
        self.assertEqual(fraction(r, "base_allowed_cents"), Fraction(33873 * 75, 100))
        self.assertEqual(fraction(r, "mileage_allowed_cents"), Fraction(236544, 20))
        r = self.price(passengers="3")
        self.assertEqual(fraction(r, "base_allowed_cents"), Fraction(33873 * 60, 100))
        self.assertEqual(fraction(r, "mileage_allowed_cents"), Fraction(236544, 30))
        r = self.price(origin_destination="RJ", ESRD="verified-treatment")
        self.assertEqual(fraction(r, "allowed_cents"), Fraction(575274 * 77, 1000))
        self.assertEqual(self.price(hcpcs="A0429", origin_destination="JH")["dialysis_percent_retained"], 100)
        for changes, expected in [
            (dict(passengers="2", common_destination="no"), "multiple_patient_route_unresolved"),
            (dict(origin_destination="RJ"), "dialysis_transport_facts_unresolved"),
            (dict(hcpcs="A0432"), "trip_or_fee_unresolved"),
            (dict(coverage="unknown"), "coverage_or_payment_route_unresolved"),
            (dict(claim_record="2026-12-10/future"), "service_claim_or_access_unresolved"),
            (dict(passengers="2", base_charge_cents="10"), "low_charge_special_adjustment_order_unresolved"),
        ]:
            self.assertEqual(self.price(**changes)["status"], expected)

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Requires the official source files")
    def test_raw_trip_july_and_conflicting_rates(self):
        def run(**changes):
            with tempfile.NamedTemporaryFile("w+", suffix=".json") as f:
                json.dump(DEMO | changes, f)
                f.flush()
                cmd = [
                    sys.executable,
                    str(ROOT / "scripts/ground_ambulance.py"),
                    "--as-of",
                    CUTOFF,
                    "--record",
                    f.name,
                    "--cache",
                    os.environ["PAYMENT_EVIDENCE_DIR"],
                ]
                r = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
                self.assertIn(r.returncode, [0, 3], r.stderr)
                return json.loads(r.stdout)

        self.assertEqual(fraction(run()["calculation"], "base_allowed_cents"), 33873)
        self.assertEqual(run(departure="2025-07-15")["status"], "July_corrected_pickup_record_required")
        g = dict(
            zip5="79830",
            state="TX",
            carrier="04412",
            locality="99",
            region="super-rural",
            quarter="20253",
            id="illustrative-mac-row",
            known="2025-08-12",
            source_kind="MAC-corrected-ambulance-ZIP5",
        )
        self.assertEqual(
            fraction(
                run(departure="2025-07-15", corrected_MAC_pickup=g)["calculation"], "base_allowed_cents"
            ),
            33873,
        )
        self.assertEqual(
            run(departure="2025-07-15", corrected_MAC_pickup=g | dict(known="2025-07-28"))["status"],
            "July_corrected_pickup_record_required",
        )
        self.assertEqual(run(departure="2025-01-15")["calculation"]["status"], "conditional_fee_schedule")
        self.assertEqual(
            run(assigned_FFS_primary=False)["calculation"]["status"], "coverage_or_payment_route_unresolved"
        )
        self.assertEqual(run(pickup_zip5="00000")["status"], "pickup_mapping_unresolved")
        s, _ = read_registry()
        r = zip_rows(cached(Path(os.environ["PAYMENT_EVIDENCE_DIR"]), s["ambulance-zip5-q4-2025"]), 4)
        z = next(k for k, v in r.items() if v["routing"] == ("FL", "09102", "03", "urban"))
        self.assertEqual(run(pickup_zip5=z, hcpcs="A0429")["status"], "conflicting_CMS_and_MAC_fee")
