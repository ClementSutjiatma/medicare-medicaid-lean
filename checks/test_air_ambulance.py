"""Wing code, dated flight timeline, restricted mileage, and air/MAC audit regression."""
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
from air_ambulance import METHOD, CODES, schedule, contractor_table, differences, timeline
from ground_ambulance import cached, zip_rows
from payment_review import corroboration, read_registry

CUTOFF = "2026-12-09"
EX = json.loads((ROOT / "checks/air-ambulance-example.json").read_text())
CASE = json.loads((ROOT / "checks/payment-cases.json").read_text())[METHOD]


def dollars(result, key):
    f = result[key]
    return Fraction(f["numerator"], f["denominator"] * 100)


class Evidence(unittest.TestCase):
    def test_case_report_cutoffs(self):
        s, m = read_registry()

        def seen(day):
            return {
                r["id"] for r in corroboration(m[METHOD], s, day, "public")["available_validation_sources"]
            }

        self.assertNotIn("air-oig-native", seen("2005-07-05"))
        self.assertIn("air-oig-native", seen("2005-07-06"))
        self.assertIn("air-oig-covenant", seen("2007-02-15"))
        self.assertFalse(s["air-oig-native"]["reported_history"]["linked_2025_claim"])
        self.assertEqual(s["air-oig-native"]["reported_history"]["erroneous_air_mileage"], 128)
        self.assertIn("ambulance-archive-aug7", seen("2025-08-07"))

    def test_dates_do_not_conflate_dispatch_loading_and_takeoff(self):
        d = EX["timeline"]
        ground = {k: d[k] for k in ["chronology_complete", "dispatch", "takeoff_to_pickup"]}
        self.assertEqual(timeline(d)[0], "loaded")
        self.assertEqual(
            timeline(ground | dict(abort="2025-10-10T10:10:00-05:00", beyond_pilot_control=True))[0],
            "preload-weather",
        )
        self.assertEqual(
            timeline(
                ground
                | dict(
                    pronouncement="2025-10-10T10:15:00-05:00",
                    authorized_pronouncer=True,
                    dispatcher_could_abort=False,
                )
            )[0],
            "posttakeoff-preload-death",
        )
        self.assertIsNone(
            timeline(ground | dict(pronouncement=d["takeoff_to_pickup"], authorized_pronouncer=True))
        )
        self.assertIsNone(timeline(d | dict(chronology_complete=False)))
        self.assertEqual(
            timeline(d | dict(pronouncement="2025-10-10T11:11:00-05:00", authorized_pronouncer=True))[0],
            "postload-death",
        )
        self.assertIsNone(timeline(d | dict(arrival=d["dispatch"])))

    @unittest.skipUnless(
        os.environ.get("PAYMENT_EVIDENCE_DIR"), "Official national and MAC publications required"
    )
    def test_all_air_rows_and_independent_mac_publication(self):
        cache = Path(os.environ["PAYMENT_EVIDENCE_DIR"])
        s, _ = read_registry()
        n = schedule(cached(cache, s["ambulance-afs-2025"]))
        m = contractor_table(cached(cache, s["ambulance-fcso2025"]))
        self.assertEqual((len(n), len(m)), (436, 40))
        self.assertEqual(
            [(r["code"], r["locality"], r["national_cents"], r["MAC_cents"]) for r in differences(n, m)],
            [("A0430", "20", 379915, 379914), ("A0431", "50", 441709, 447709)],
        )


@unittest.skipUnless(shutil.which("lake"), "Lean executable required")
class Claims(unittest.TestCase):
    def price(self, **changes):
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
        for k, v in (base | changes).items():
            cmd.extend(["--input", f"{k}={v}"])
        result = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
        return json.loads(result["calculations"][0]["lean_output"])

    def test_limit_and_all_rural_miles(self):
        r = self.price()
        self.assertTrue(r["rural_adjustment_applied"])
        self.assertEqual(r["eligible_mileage_tenths"], 901)
        self.assertEqual(dollars(r, "base_allowed_cents"), Fraction(552268, 100))
        self.assertEqual(dollars(r, "mileage_allowed_cents"), Fraction(901 * 1613, 1000))
        self.assertEqual(r["QMB_covered_cost_sharing_billable_cents"], 0)
        self.assertEqual(
            dollars(r, "medicare_before_sequestration_cents"), 4 * dollars(r, "coinsurance_cents")
        )
        self.assertEqual(self.price(mileage_code="A0436")["status"], "loaded_flight_or_code_pair_unresolved")
        self.assertEqual(
            self.price(necessity="ground-sufficient")["status"], "ground_equivalent_base_and_mileage_required"
        )
        self.assertIsNone(self.price(necessity="ground-sufficient")["allowed_cents"])
        self.assertEqual(dollars(self.price(hospital="ineligible"), "allowed_cents"), 0)
        self.assertEqual(
            dollars(self.price(passengers="2"), "base_allowed_cents"), Fraction(552268 * 75, 10000)
        )

    def test_death_and_weather(self):
        facts = dict(
            scenario="posttakeoff-preload-death",
            QL="QL",
            loaded_thousandths="0",
            approved_thousandths="0",
            mileage_code="none",
            mileage_charge_cents="0",
        )
        r = self.price(**facts)
        self.assertEqual(dollars(r, "allowed_cents"), Fraction(368179, 100))
        self.assertFalse(r["rural_adjustment_applied"])
        self.assertEqual(dollars(r, "mileage_allowed_cents"), 0)
        self.assertEqual(self.price(**(facts | dict(QL="none")))["status"], "QL_or_preload_facts_unresolved")
        for status in ["preload-weather", "preflight-death-with-notice"]:
            self.assertEqual(dollars(self.price(scenario=status), "allowed_cents"), 0)
        r = self.price(scenario="postload-weather")
        self.assertTrue(r["rural_adjustment_applied"])
        self.assertEqual(
            self.price(claim_record="2026-12-10/log")["status"], "service_or_evidence_date_unresolved"
        )

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Official fee file required")
    def test_raw_claim_coverage_controls_and_conflicts(self):
        cache = Path(os.environ["PAYMENT_EVIDENCE_DIR"])

        def run(**changes):
            with tempfile.NamedTemporaryFile("w+", suffix=".json") as f:
                json.dump(EX | changes, f)
                f.flush()
                r = subprocess.run(
                    [
                        sys.executable,
                        str(ROOT / "scripts/air_ambulance.py"),
                        "--record",
                        f.name,
                        "--as-of",
                        CUTOFF,
                        "--cache",
                        str(cache),
                    ],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                )
                self.assertIn(r.returncode, [0, 3], r.stderr)
                return json.loads(r.stdout)

        self.assertEqual(run()["calculation"]["eligible_mileage_tenths"], 901)
        self.assertEqual(
            run(medical_basis="ground-sufficient")["calculation"]["status"],
            "ground_equivalent_base_and_mileage_required",
        )
        self.assertEqual(run(service="2025-10-11")["status"], "flight_event_dates_unresolved")
        self.assertEqual(
            run(actual_loaded_statute_miles_verified=False)["calculation"]["status"],
            "dated_flight_facts_unresolved",
        )
        s, _ = read_registry()
        zs = zip_rows(cached(cache, s["ambulance-zip5-q4-2025"]), 4)
        z = next(k for k, v in zs.items() if v["routing"] == ("PR", "09202", "20", "urban"))
        self.assertEqual(
            run(pickup_zip5=z, hcpcs="A0430", mileage_code="A0435")["status"], "conflicting_CMS_and_MAC_fee"
        )
