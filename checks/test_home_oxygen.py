"""Home oxygen eligibility, component rental history, fee regions and policy revisions."""
from datetime import date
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
from home_oxygen import METHOD, GEOGRAPHY, component_history, fee_row
from payment_review import published_editions, read_registry, select

FIXTURE = json.loads((ROOT / "checks/payment-cases.json").read_text())[METHOD]
BASE = next(iter(FIXTURE["examples"].values()))


class Sources(unittest.TestCase):
    def test_same_2021_service_different_public_source_clocks(self):
        s, m = read_registry()
        method = m[METHOD]
        for cutoff, expected in [
            ("2021-09-26", None),
            ("2021-09-27", "120"),
            ("2022-07-07", "120"),
            ("2022-07-08", "90"),
        ]:
            report = published_editions(method, s, {"service": "2021-11-05"}, cutoff, "public")
            series = report["history"][0]
            matching = [r for r in series["editions"] if r["source"] == series["selected_source"]]
            self.assertEqual(matching[0]["value"] if matching else None, expected)
        correction = s["oxygen-cr12877"]
        self.assertEqual(
            (
                correction["effective_from"],
                correction["issued_on"],
                correction["implementation_date"],
                correction["reviewer_by"]["date"],
            ),
            ("2021-09-27", "2022-09-08", "2023-01-03", "2026-12-09"),
        )
        self.assertEqual(select(method, s, {"service": "2025-07-15"}, "2025-08-01")["status"], "unresolved")

    def test_paid_months_follow_component_across_supplier_codes(self):
        c = dict(case_id="x", cycle_start="2025-01-31", service="2025-04-30", hcpcs="E1390")
        ledger = dict(
            case_id="x",
            id="DME-history",
            known="2025-05-01",
            component="stationary",
            complete=True,
            months=[
                dict(month="2025-01", state="paid", hcpcs="E0439"),
                dict(month="2025-02", state="suspended", hcpcs="E1390"),
                dict(month="2025-03", state="paid", hcpcs="E1390"),
            ],
        )
        self.assertEqual(component_history(ledger, c, date(2025, 5, 2)), ("PSP", "2025-05-01/DME-history"))
        self.assertEqual(component_history(ledger, c, date(2025, 4, 30))[1], "unknown")
        self.assertEqual(
            component_history(ledger | dict(months=ledger["months"][:2]), c, date(2025, 5, 2)),
            ("unknown", "unknown"),
        )
        self.assertEqual(
            component_history(ledger, c | dict(hcpcs="E1392"), date(2025, 5, 2)), ("unknown", "unknown")
        )

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Requires the official DME files")
    def test_all_four_quarters_and_three_geographic_prices(self):
        s, _ = read_registry()
        cache = Path(os.environ["PAYMENT_EVIDENCE_DIR"])
        for q in range(1, 5):
            for z, region, price in [
                ("79830", "rural", 17332),
                ("79601", "non-rural", 9558),
                ("78701", "former-cba", 9118),
            ]:
                row = fee_row(cache, s[f"oxygen-fees-2025q{q}"], s[GEOGRAPHY], "TX", z, "E1390")
                self.assertEqual(
                    (row["status"], row["pricing_region"], row["fee_cents"]), ("matched", region, price)
                )
        self.assertEqual(
            fee_row(cache, s["oxygen-fees-2025q3"], s[GEOGRAPHY], "NY", "79830", "E1390")["status"],
            "zip_state_unresolved",
        )


@unittest.skipUnless(shutil.which("lake"), "Requires the pinned Lean toolchain")
class Claims(unittest.TestCase):
    def price(self, service="2025-07-15", **changes):
        cmd = [
            sys.executable,
            "scripts/payment_review.py",
            "calculate",
            METHOD,
            "--as-of",
            "2026-12-09",
            "--event",
            "service=" + service,
        ]
        for k, v in (BASE | changes).items():
            cmd.extend(["--input", f"{k}={v}"])
        data = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
        return json.loads(data["calculations"][0]["lean_output"])

    def test_initial_boundary_deductible_and_abg_priority(self):
        r = self.price()
        self.assertEqual(
            (
                r["group"],
                r["allowed_cents"],
                r["calculated_coinsurance_cents"],
                r["medicare_before_sequestration_cents"],
            ),
            ("I", 17332, 3466, 13866),
        )
        r = self.price(charge_cents="10000", remaining_deductible_cents="6000")
        self.assertEqual(
            (
                r["allowed_cents"],
                r["applied_deductible_cents"],
                r["calculated_coinsurance_cents"],
                r["medicare_before_sequestration_cents"],
            ),
            (10000, 6000, 800, 3200),
        )
        self.assertEqual(
            self.price(abg_tenths="610", saturation_tenths="880")["status"], "other_indication_review"
        )
        self.assertEqual(self.price(abg_tenths="absent", saturation_tenths="880")["group"], "I")
        self.assertEqual(self.price(abg_tenths="unknown")["status"], "unresolved")
        for changes in [
            dict(abg_tenths="560", association="edema-chf"),
            dict(abg_tenths="590", hematocrit_tenths="561"),
            dict(abg_tenths="absent", saturation_tenths="890", association="pulmonary-hypertension"),
        ]:
            self.assertEqual(self.price(**changes, modifiers="RR+N2")["group"], "II")
        self.assertEqual(
            self.price(abg_tenths="590", hematocrit_tenths="560")["status"], "other_indication_review"
        )
        self.assertIsNone(
            self.price(remaining_deductible_cents="unknown")["medicare_before_sequestration_cents"]
        )

    def test_service_date_and_evidence_inputs_withhold_independently(self):
        for changes, expected in [
            (dict(initial_evaluation="2025-07-16"), "qualifying_study_unresolved"),
            (dict(study_record="2026-12-10/future"), "qualifying_study_unresolved"),
            (
                dict(test_site="inpatient", test_date="2025-07-12", discharge="2025-07-15"),
                "discharge_timing_unresolved",
            ),
            (dict(hcpcs="E0431"), "portable_eligibility_unresolved"),
            (dict(modifiers="RR+KX"), "billing_modifiers_unresolved"),
            (dict(day_flow_tenths="50", night_flow_tenths="50"), "special_flow_review"),
            (dict(rate_known="2026-12-10"), "fee_unresolved"),
            (dict(prior_months="P"), "rental_history_unresolved"),
        ]:
            self.assertEqual(self.price(**changes)["status"], expected)
        self.assertEqual(
            self.price(test_site="inpatient", test_date="2025-07-13", discharge="2025-07-15")["group"], "I"
        )
        self.assertEqual(
            self.price(hcpcs="E0431", mobility="verified-home-benefit")["status"],
            "conditional_on_verified_coverage",
        )

    def test_month_36_is_payable_and_month_37_has_no_rental_or_coinsurance(self):
        prior = dict(
            cycle_start="2022-07-15",
            therapy_initiation="2022-07-15",
            billing_anchor="2022-07-15",
            initial_route="verified-prior-I",
            study_record="2022-07-15/original-paid-and-qualified",
            modifiers="RR+KX",
        )
        r = self.price(**prior, prior_months="P" * 36)
        self.assertEqual(
            (r["status"], r["allowed_cents"], r["calculated_coinsurance_cents"]), ("rental_cap_reached", 0, 0)
        )
        r = self.price(**prior, prior_months="P" * 18 + "S" + "P" * 17)
        self.assertEqual((r["prior_paid_months"], r["allowed_cents"]), (35, 17332))
        self.assertIsNone(self.price(**prior, prior_months="P" * 35)["allowed_cents"])

    def test_repeat_day61_to_day90_and_late_resumption(self):
        f = dict(
            cycle_start="2025-04-15",
            therapy_initiation="2025-04-15",
            billing_anchor="2025-04-15",
            prior_months="PPP",
            abg_tenths="560",
            association="edema-chf",
            modifiers="RR+N2",
            test_date="2025-04-15",
            initial_evaluation="2025-04-15",
            continued_route="repeat-II-and-new-order",
            continued_record="2025-07-20/documented-retest",
            new_order="2025-07-15",
        )
        for dt, expected in [
            ("2025-06-13", False),
            ("2025-06-14", True),
            ("2025-07-13", True),
            ("2025-07-14", False),
        ]:
            r = self.price(**f, repeat_test=dt, repeat_evaluation=dt)
            self.assertEqual(r["allowed_cents"] is not None, expected)
        r = self.price(
            **(
                f
                | dict(
                    prior_months="PPS",
                    continued_route="verified-late-resumption",
                    repeat_test="2025-07-14",
                    repeat_evaluation="2025-07-15",
                )
            )
        )
        self.assertEqual((r["prior_paid_months"], r["allowed_cents"]), (2, 17332))
        self.assertIsNone(
            self.price(
                **(
                    f
                    | dict(
                        repeat_test="2025-07-13",
                        repeat_evaluation="2025-07-13",
                        continued_record="2026-12-10/future",
                    )
                )
            )["allowed_cents"]
        )

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Requires official DME fees")
    def test_clinical_record_and_quarter_archive_to_lean(self):
        data = json.loads((ROOT / "checks/home-oxygen-example.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "example.json"
            cmd = [
                sys.executable,
                "scripts/home_oxygen.py",
                "--as-of",
                "2026-12-09",
                "--record",
                str(path),
                "--cache",
                os.environ["PAYMENT_EVIDENCE_DIR"],
            ]
            for state, expected in [("2025-07-15", 17332), ("2025-07-16", None)]:
                data["clinical"]["initial"]["oximetry_date"] = state
                path.write_text(json.dumps(data))
                run = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
                self.assertIn(run.returncode, [0, 3], run.stderr)
                r = json.loads(run.stdout)
                self.assertEqual((r["fee_row"]["column"], r["result"]["allowed_cents"]), ("TX (R)", expected))
