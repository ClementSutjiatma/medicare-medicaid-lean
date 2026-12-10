"""CY2025 home health claim, admission and review-clock regression cases."""
from datetime import date
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from home_health_notice import METHOD, exception_evidence
from payment_review import corroboration, read_registry, select

FIXTURE = json.loads((ROOT / "checks/payment-cases.json").read_text())[METHOD]
CUTOFF = date(2026, 12, 9)
BASE = next(iter(FIXTURE["examples"].values()))


def call_python(script, args):
    run = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script), *args], cwd=ROOT, text=True, capture_output=True
    )
    if run.returncode not in {0, 3}:
        raise RuntimeError(run.stderr)
    return run.returncode, json.loads(run.stdout)


class Evidence(unittest.TestCase):
    def test_public_effective_received_implementation_and_seen_dates(self):
        sources, methods = read_registry()
        purge = sources["hh-noa-cr13684"]
        self.assertEqual(
            [purge[k] for k in ("issued_on", "effective_from", "implementation_date")],
            ["2024-07-18", "2025-01-01", "2025-01-06"],
        )
        self.assertEqual(purge["reviewer_by"]["date"], "2026-12-09")
        self.assertEqual(
            next(r["event"] for r in methods[METHOD]["requirements"] if r["source"] == purge["id"]),
            "claim_receipt",
        )
        for audience, date_str, visible in [
            ("reviewer", "2026-12-08", False),
            ("public", "2021-05-10", False),
            ("public", "2021-05-11", True),
        ]:
            baseline = corroboration(methods[METHOD], sources, date_str, audience)
            self.assertEqual(
                "hh-noa-cr12199" in {r["id"] for r in baseline["available_validation_sources"]}, visible
            )
        self.assertEqual(
            select(methods[METHOD], sources, FIXTURE["events"], "2025-06-01")["status"], "unresolved"
        )

    def test_exception_dossier_dates_bars_and_decision_independence(self):
        ep = dict(admission="2025-05-01", receipt="2025-05-13")
        calendar = dict(
            record_id="MAC-days",
            known="2025-05-13",
            days={"2025-05-10": False, "2025-05-11": False, "2025-05-12": True, "2025-05-13": True},
        )
        packet = dict(
            category="returned-for-correction",
            record_id="KX-remarks-and-FISS-images",
            known="2025-05-15",
            kx=True,
            remarks="Time-stamped receipt and returned correction",
            correctable_without_system_wait=False,
            partial_notice=False,
            wrong_location_identifier=False,
            basis_is_mbi_change=False,
            original_submitted="2025-05-03",
            available_for_correction="2025-05-09",
            resubmitted="2025-05-13",
            mac_calendar=calendar,
        )

        def check(status, **changes):
            r = exception_evidence(ep | dict(exception_evidence=packet | changes), CUTOFF)
            self.assertEqual(r["status"], status)

        ok = "documented_mandatory_exception_criteria"
        check(ok)
        check("business_calendar_unresolved", mac_calendar=calendar | dict(days={}))
        check(
            "criteria_unverified", mac_calendar=calendar | dict(days=calendar["days"] | {"2025-05-11": True})
        )
        check("exception_bar_documented", partial_notice=True)
        check("request_documentation_incomplete", kx=False)
        check("exception_exclusions_unverified", wrong_location_identifier=None)
        check(
            "mbi_change_available_more_than_two_weeks_before_admission",
            basis_is_mbi_change=True,
            mbi_change_available="2025-04-16",
        )
        check(ok, basis_is_mbi_change=True, mbi_change_available="2025-04-17")
        check(
            ok,
            category="accepted-then-cancelled",
            cancelled="2025-05-12",
            cancellation_finalized="2025-05-12",
        )
        check(
            "correction_chronology_unresolved",
            category="accepted-then-cancelled",
            cancelled="2025-05-13",
            cancellation_finalized="2025-05-12",
        )
        check(
            ok,
            category="documented-dark-days",
            unavailable_from="2025-05-04",
            unavailable_through="2025-05-12",
        )
        check(
            "criteria_unverified",
            category="documented-dark-days",
            unavailable_from="2025-05-04",
            unavailable_through="2025-05-11",
        )
        check("contractor_determination_required", category="cms-mac-system")
        check("no_accessible_file", known="2026-12-10")


@unittest.skipUnless(shutil.which("lake"), "Requires the pinned Lean toolchain")
class Claims(unittest.TestCase):
    def price(self, **changes):
        args = ["calculate", METHOD, "--as-of", "2026-12-09"]
        for k, v in FIXTURE["events"].items():
            args.extend(["--event", k + "=" + v])
        for k, v in (BASE | changes).items():
            args.extend(["--input", k + "=" + v])
        _, reviewed = call_python("payment_review.py", args)
        return json.loads(reviewed["calculations"][0]["lean_output"])

    def test_cms_pricer_admission_grace_period_waiver_and_entire_claim(self):
        cases = [
            ("2025-05-06", "denied", (250441, 0, -574)),
            ("2025-05-07", "denied", (200352, 50203, -460)),
            ("2025-05-07", "approved", (250441, 0, -574)),
            ("2025-05-31", "denied", (0, 251015, 0)),
        ]
        for received, decision, amounts in cases:
            with self.subTest(received=received, decision=decision):
                r = self.price(receipt=received, notice_record="2025-06-01/received", decision=decision)
                self.assertEqual(r["status"], "conditional_on_verified_claim")
                self.assertEqual(
                    tuple(r[k] for k in ["gross_cents", "qf_reduction_cents", "pricer_qv_cents"]), amounts
                )
                self.assertEqual(r["beneficiary_liability_for_late_filing_cents"], 0)

    def test_continuing_period_reproduces_or_withholds_site_specific_amount(self):
        late = dict(admission="2025-04-01", weight_10000="7431", lupa_threshold="2")
        r = self.price(**late, receipt="2025-05-03")
        self.assertEqual(r["status"], "admission_and_period_deadlines_disagree")
        self.assertEqual((r["nonpayable_days"], r["gross_cents"], r["qf_reduction_cents"]), (2, None, None))
        self.assertEqual(
            (r["admission_deadline_reading_cents"], r["standalone_pricer_reading_cents"]), (126102, 135109)
        )
        r = self.price(**late, receipt="2025-05-07")
        self.assertEqual(
            (r["gross_cents"], r["qf_reduction_cents"], r["pricer_qv_cents"]), (108087, 27084, -248)
        )
        r = self.price(**late, receipt="2025-04-15", decision="unknown", decision_record="unknown")
        self.assertEqual((r["gross_cents"], r["notice_status"]), (135109, "late_before_this_period"))

    def test_independent_notice_waiver_partial_purge_and_identity_gates(self):
        for changes in [
            dict(decision="pending"),
            dict(decision_record="2026-12-10/MAC"),
            dict(decision_record="2025-05-20/before-claim"),
            dict(notice_record="2025-05-01/before-acceptance"),
            dict(receipt="unknown"),
            dict(receipt="2025-06-02", notice_record="2025-06-03/receipt"),
            dict(notice_mode="verified-purged", receipt="unknown"),
            dict(bill_type="032A"),
        ]:
            self.assertEqual(self.price(**changes)["status"], "notice_or_exception_unresolved")
        r = self.price(receipt="2025-05-07", period_class="transfer", span_days="19")
        self.assertEqual(r["status"], "late_partial_period_unresolved")
        purge = dict(
            notice_mode="verified-purged", receipt="unknown", notice_record="2025-06-02/negative-FISS-match"
        )
        self.assertEqual(
            self.price(**purge, admission="2023-05-29")["notice_status"], "purged_file_substitution"
        )
        self.assertEqual(
            self.price(**purge, admission="2023-05-01")["notice_status"], "purged_file_substitution"
        )
        self.assertEqual(
            self.price(**purge, admission="2023-05-30")["status"], "notice_or_exception_unresolved"
        )
        self.assertEqual(
            self.price(**purge, admission="2023-05-01", bill_type="0327")["status"],
            "notice_or_exception_unresolved",
        )

    def test_lupa_pre_receipt_only_and_actual_fiss_allocations(self):
        lines = "2025-05-01/sn/32,2025-05-07/sn/32,2025-05-14/sn/32"
        r = self.price(visit_lines=lines)
        self.assertEqual((r["status"], r["gross_cents"]), ("lupa_line_allocation_unresolved", None))
        facts = dict(
            visit_lines=lines, line_allocations="15265,15265,15266", allocation_record="2025-06-01/FISS-lines"
        )
        r = self.price(**facts)
        self.assertEqual(
            (r["gross_cents"], r["qf_reduction_cents"], r["pricer_qv_cents"]), (30531, 15265, -105)
        )
        for updates in [
            dict(line_allocations="15265,15265,15264"),
            dict(allocation_record="2026-12-10/future"),
            dict(allocation_record="2025-05-20/before-filing"),
        ]:
            self.assertEqual(self.price(**(facts | updates))["status"], "lupa_line_allocation_unresolved")
        r = self.price(visit_lines=lines, receipt="2025-05-21", notice_record="2025-06-01/accepted")
        self.assertEqual((r["gross_cents"], r["qf_reduction_cents"]), (0, 45796))
        r = self.price(visit_lines="2025-05-07/sn/2,2025-05-08/sn/2,2025-05-09/sn/2")
        self.assertEqual((r["gross_cents"], r["qf_reduction_cents"]), (45796, 0))

    @unittest.skipUnless(
        os.environ.get("PAYMENT_EVIDENCE_DIR"), "Requires the verified CMS binaries and national source data"
    )
    def test_registry_archives_provider_identity_and_order_evidence(self):
        n = dict(
            ccn="017000",
            admission="2025-05-01",
            bill_type="0329",
            continuous_admission=True,
            initial_visit_completed=True,
            initial_visit_order_obtained=True,
            mode="accepted",
            receipt=BASE["receipt"],
            record=BASE["notice_record"],
            decision="denied",
            decision_record=BASE["decision_record"],
        )
        fields = [
            "eligibility",
            "quality",
            "visit_lines",
            "first_visit",
            "period_class",
            "span_days",
            "claim_record",
            "agency_record",
            "prior_payments",
            "prior_outliers",
        ]
        payment = {k: BASE[k] for k in fields} | dict(hipps="1FC11", fips="01001", ccn="017000")
        record = FIXTURE["events"] | dict(claim_admission=n["admission"], notice=n, payment=payment)
        with tempfile.TemporaryDirectory() as t:
            file = Path(t) / "case.json"
            args = [
                "--record",
                str(file),
                "--cache",
                os.environ["PAYMENT_EVIDENCE_DIR"],
                "--as-of",
                "2026-12-09",
            ]
            for updates, status in [
                ({}, "conditional_on_verified_claim"),
                ({"ccn": "017999"}, "notice_identity_unresolved"),
                ({"initial_visit_completed": False}, "admission_prerequisites_unresolved"),
            ]:
                file.write_text(json.dumps(record | dict(notice=n | updates)))
                code, r = call_python("home_health_notice.py", args)
                self.assertEqual(r.get("calculation_status") or r["calculation"]["status"], status)
                if code == 0:
                    self.assertEqual(r["calculation"]["gross_cents"], 200352)


@unittest.skipUnless(
    os.environ.get("HHA_PRICER_PORT"), "Requires the standard CMS HHA 2.6.0 Java service on localhost"
)
class OfficialPricer(unittest.TestCase):
    def test_replay_cms_2025_1_submission_penalties(self):
        port = int(os.environ["HHA_PRICER_PORT"])
        provider = dict(
            providerCcn="017000",
            effectiveDate="2025-01-01",
            countyCode="01001",
            cbsaActualGeographicLocation="33860",
            vbpAdjustment=0.99771,
        )
        lines = [
            dict(revenueCode=code, quantityOfCoveredVisits=0, quantityOfOutlierUnits=0)
            for code in ("0420", "0430", "0440", "0550", "0560", "0570")
        ]
        lines[3].update(
            quantityOfCoveredVisits=4, quantityOfOutlierUnits=64, earliestLineItemDate="2025-05-01"
        )
        claim = dict(
            providerCcn="017000",
            hhrgNumberOfDays=30,
            initialPaymentQualityReportingProgramIndicator="0",
            priorOutlierTotal=478.4,
            priorPaymentTotal=10000,
            serviceFromDate="2025-05-01",
            serviceThroughDate="2025-05-30",
            typeOfBill="329",
            partialEpisodePaymentIndicator="N",
            revenueLines=lines,
        )
        for group, admission, receipt, waiver, expected in [
            ("1FC11", "2025-05-01", "2025-05-06", "N", (2504.41, 0, -5.74)),
            ("1FC11", "2025-05-01", "2025-05-07", "N", (2003.52, 502.03, -4.60)),
            ("1FC11", "2025-05-01", "2025-05-07", "Y", (2504.41, 0, -5.74)),
            ("1FC11", "2025-05-01", "2025-05-31", "N", (0, 2510.15, 0)),
            ("3FC11", "2025-04-01", "2025-05-03", "N", (1351.09, 0, -3.10)),
            ("3FC11", "2025-04-01", "2025-05-07", "N", (1080.87, 270.84, -2.48)),
        ]:
            with self.subTest(group=group, receipt=receipt, waiver=waiver):
                payload = dict(
                    providerData=provider,
                    claimData=claim
                    | dict(
                        admissionDate=admission,
                        hhrgInputCode=group,
                        noticeReceiptDate=receipt,
                        lateFilingPenaltyWaiverIndicator=waiver,
                    ),
                )
                request = urllib.request.Request(
                    f"http://127.0.0.1:{port}/v2/price-claim",
                    data=json.dumps(payload).encode(),
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(request, timeout=10) as response:
                    result = json.load(response)
                self.assertEqual(result["calculationVersion"], "2025.1")
                self.assertEqual(
                    tuple(
                        result["paymentData"][k]
                        for k in [
                            "totalPayment",
                            "lateSubmissionPenaltyAmount",
                            "valueBasedPurchasingAdjustmentAmount",
                        ]
                    ),
                    expected,
                )
