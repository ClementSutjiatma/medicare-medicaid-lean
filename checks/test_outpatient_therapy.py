"""Part B therapy prices, per-patient accumulation, and the 2018 correction."""
from copy import deepcopy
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
from outpatient_therapy import METHOD, annual_balances, rates
from payment_review import corroboration, published_editions, read_registry

RECOVERY = "medicare-therapy-reprocessing-2018"
CASES = json.loads((ROOT / "checks/payment-cases.json").read_text())
RECORD = json.loads((ROOT / "checks/outpatient-therapy-example.json").read_text())
CUTOFF = "2026-12-09"


class SourcesAndBalances(unittest.TestCase):
    def test_then_known_law_and_processing_correction(self):
        sources, methods = read_registry()
        m = methods[RECOVERY]
        for cutoff, expected in [("2018-02-08", "therapy-cr10341"), ("2018-02-09", "therapy-bba2018")]:
            edition = published_editions(m, sources, CASES[RECOVERY]["events"], cutoff, "public")
            self.assertEqual(edition["history"][0]["selected_source"], expected)
        s = sources["therapy-2025-cr13826"]
        self.assertEqual(
            (
                s["issued_on"],
                s["public_by"]["date"],
                s["effective_from"],
                s["implementation_date"],
                s["reviewer_by"]["date"],
            ),
            ("2024-10-16", "2024-11-12", "2025-01-01", "2025-01-06", CUTOFF),
        )
        for date, expected in [("2018-03-19", False), ("2018-03-20", True)]:
            visible = corroboration(methods[METHOD], sources, date, "public")
            self.assertEqual(
                any(r["id"] == "therapy-cr10531" for r in visible["available_validation_sources"]), expected
            )
        issue = sources["therapy-cr10531"]["reported_history"]
        self.assertEqual(issue["formation_date"], "2018-02-12")
        self.assertFalse(issue["individual_claim_identified"])

    def test_prior_ledger_includes_msp_and_separates_disciplines(self):
        claim = RECORD["claim"]
        ledger = RECORD["cwf"]
        self.assertEqual(annual_balances(ledger, claim, CUTOFF), {"PT_SLP": 239000, "OT": 299000})
        self.assertIsNone(annual_balances(ledger, claim, "2025-07-19"))
        for changed in [
            dict(complete=False),
            dict(before_claim="different"),
            dict(patient="different"),
            dict(reported_cents={"PT_SLP": 239001, "OT": 299000}),
            dict(reconciled_lines=ledger["reconciled_lines"] + [ledger["reconciled_lines"][0]]),
            dict(reconciled_lines=[ledger["reconciled_lines"][1] | dict(MSPPAY_applied_cents=None)]),
            dict(reconciled_lines=[ledger["reconciled_lines"][0] | dict(service="2024-12-31")]),
        ]:
            self.assertIsNone(annual_balances(ledger | changed, claim, CUTOFF))

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Requires the official CMS fee files")
    def test_all_national_prices_and_separate_coverage_status(self):
        sources, _ = read_registry()
        r = rates(Path(os.environ["PAYMENT_EVIDENCE_DIR"]), sources, "2025-12-31")
        self.assertEqual((len(r), len({k[:2] for k in r}), len({k[2] for k in r})), (5559, 109, 51))
        self.assertEqual(sum(v["status"] == "matched" for v in r.values()), 5450)
        self.assertEqual({k[2] for k, v in r.items() if v["status"] == "restricted_coverage"}, {"97026"})
        self.assertTrue(all(v["status"] in {"matched", "restricted_coverage"} for v in r.values()))
        first = r["05102", "00", "97110"]
        self.assertEqual(
            [first[k] for k in ["full_cents", "reduced_cents", "pe_hundredths"]], [2740, 2105, 43]
        )


@unittest.skipUnless(shutil.which("lake"), "Lean executable required")
class Policy(unittest.TestCase):
    def run_case(self, method=METHOD, **change):
        case = CASES[method]
        base = next(iter(case["examples"].values()))
        cmd = [
            sys.executable,
            str(ROOT / "scripts/payment_review.py"),
            "calculate",
            method,
            "--as-of",
            CUTOFF,
            "--event",
            "service=" + case["events"]["service"],
        ]
        for k, v in (base | change).items():
            cmd.extend(["--input", f"{k}={v}"])
        rows = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
        return json.loads(rows["calculations"][0]["lean_output"])

    def test_cross_discipline_reduction_assistants_and_qmb(self):
        r = self.run_case()
        self.assertEqual(r["full_rate_line"], "two")
        self.assertEqual([l["MPPR_fee_cents"] for l in r["lines"]], [4210, 7173, 2354])
        self.assertEqual((r["ending_PT_SLP_cents"], r["ending_OT_cents"]), (250383, 301354))
        shares = [l["shares"] for l in r["lines"]]
        self.assertEqual(
            [x["medicare_pre_sequestration_500ths_of_cent"] for x in shares], [1431400, 2869200, 800360]
        )
        self.assertEqual([x["coinsurance_fifths_of_cent"] for x in shares], [4210, 7173, 2354])
        self.assertEqual([x["beneficiary_billable_cents"] for x in shares], [0, 0, 0])
        self.assertEqual([l["targeted_review_threshold_exceeded"] for l in r["lines"]], [False, False, True])

    def test_exact_thresholds_patient_charges_and_deductible(self):
        line = "a/97110/GP/1/2740/2105/43/{charge}/{kx}/none/covered/none"

        def run(prior, charge, kx):
            return self.run_case(
                lines=line.format(charge=charge, kx=kx),
                paid_PT_SLP_cents=str(prior),
                remaining_deductible_cents="400",
            )["lines"][0]

        same = run(240000, 1000, "no")
        self.assertFalse(same["required_KX"])
        self.assertEqual(same["shares"]["deductible_cents"], 400)
        self.assertEqual(same["shares"]["coinsurance_fifths_of_cent"], 600)
        self.assertEqual(run(240000, 1001, "no")["status"], "required_KX_missing")
        self.assertFalse(run(299000, 1000, "yes")["targeted_review_threshold_exceeded"])
        self.assertTrue(run(299000, 1001, "yes")["targeted_review_threshold_exceeded"])

    def test_institutional_claim_wide_kx_and_unconfirmed_inputs(self):
        lines = "a/97110/GP/1/2740/2105/43/1000/no/none/covered/none,b/92507/GN/1/7173/5711/99/2000/yes/none/covered/none"
        professional = self.run_case(lines=lines, paid_PT_SLP_cents="239000")
        self.assertEqual([l["required_KX"] for l in professional["lines"]], [False, True])
        institutional = self.run_case(
            lines=lines, paid_PT_SLP_cents="239000", setting="institutional-mpfs-837i"
        )
        self.assertEqual(institutional["status"], "missing_KX_adjudication_required")
        self.assertIsNone(institutional["ending_PT_SLP_cents"])
        for facts, status in [
            (dict(history_record="2026-12-10/future"), "opening_balance_claim_date_or_payer_unresolved"),
            (dict(payer="secondary"), "opening_balance_claim_date_or_payer_unresolved"),
            (dict(setting="cost-based-CAH"), "setting_or_payer_route_unresolved"),
            (dict(lines=lines.replace("GP/1/", "GP/2/")), "multiunit_low_charge_allocation_unresolved"),
            (dict(lines=lines.replace("1000/no/none", "1000/no/CO")), "claim_or_modifier_unresolved"),
        ]:
            self.assertEqual(self.run_case(**facts)["status"], status)

    def test_necessity_notice_and_mppr_ties(self):
        line = "a/97110/GP/1/2740/2105/43/10000/no/none/"
        for facts, status in [
            ("unnecessary/GZ", "medical_necessity_denial_provider_liability"),
            ("unnecessary/valid-GA-option1", "valid_ABN_option1_claim_denial_review"),
            ("never-covered/none", "statutory_exclusion_patient_liability_review"),
        ]:
            r = self.run_case(lines=line + facts)
            self.assertEqual(r["lines"][0]["status"], status)
            self.assertEqual(r["ending_PT_SLP_cents"], 239000)
        self.assertEqual(
            self.run_case(lines=line + "covered/valid-GA-option1")["status"],
            "necessity_attestation_or_ABN_conflict",
        )
        pair = (line + "covered/none").replace("10000/no", "10000/yes")
        lines = pair + "," + pair.replace("a/", "b/")
        self.assertEqual(self.run_case(lines=lines)["status"], "MPPR_tie_allocation_unresolved")
        self.assertEqual(self.run_case(lines=lines, full_rate_line="b")["full_rate_line"], "b")

    def test_2018_reprocessing_grounds_and_amount_gate(self):
        for changes, expected in [
            ({}, "automatic_reprocessing_directed"),
            (dict(automation="cannot-auto", referral="yes"), "reprocess_when_brought_to_attention"),
            (dict(automation="cannot-auto", referral="no"), "requires_referral_to_MAC"),
            (dict(claim_type="institutional-042x"), "part_B_MAC_instruction_or_denial_date_unverified"),
            (
                dict(claim_type="institutional-042x", reason="before_legislative_indicators"),
                "automatic_reprocessing_directed",
            ),
            (dict(denial_date="2018-02-11"), "part_B_MAC_instruction_or_denial_date_unverified"),
            (dict(processing="2018-04-01"), "record_or_processing_date_unresolved"),
            (dict(modifier="none"), "covered_denial_not_established"),
        ]:
            r = self.run_case(RECOVERY, **changes)
            self.assertEqual(r["status"], expected)
            self.assertIsNone(r["revised_payment_cents"])

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Requires the official CMS fee files")
    def test_raw_record_and_ncd_restriction(self):
        cache = os.environ["PAYMENT_EVIDENCE_DIR"]

        def run_record(data):
            with tempfile.NamedTemporaryFile("w+", suffix=".json") as f:
                json.dump(data, f)
                f.flush()
                process = subprocess.run(
                    [
                        sys.executable,
                        str(ROOT / "scripts/outpatient_therapy.py"),
                        "--record",
                        f.name,
                        "--as-of",
                        CUTOFF,
                        "--cache",
                        cache,
                    ],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                )
                return json.loads(process.stdout)

        r = run_record(RECORD)
        self.assertEqual(r["calculation"]["ending_OT_cents"], 301354)
        self.assertEqual(len(r["independent_PFS_basis"]), 3)
        x = deepcopy(RECORD)
        x["lines"] = [
            dict(
                id="ir",
                hcpcs="97026",
                discipline="GP",
                units=1,
                charge_cents=999,
                kx="no",
                necessity="NCD270.6",
                notice="GZ",
                infrared_indication="skin-or-subcutaneous-ulcer",
                infrared_record={"known": "2025-07-20", "id": "dated-assessment"},
            )
        ]
        r = run_record(x)
        self.assertEqual(r["calculation"]["lines"][0]["coverage_basis"], "NCD_270.6")
        self.assertEqual(r["calculation"]["lines"][0]["covered_allowed_cents"], 0)
        x["lines"][0]["infrared_record"]["known"] = "2027-01-01"
        self.assertEqual(run_record(x)["status"], "restricted_indication_review")
        x["cwf"]["complete"] = False
        self.assertEqual(run_record(x)["status"], "annual_spending_history_unresolved")
