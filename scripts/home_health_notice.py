"""Review a 2025 original Medicare home health final claim with its matched admission notice."""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import re
import subprocess
import sys

from home_health import WEIGHTS, WAGES, county, group, verified_lookup
from home_health_factors import PDC, PSF, verified_rows
from payment_review import ROOT, read_registry, select

METHOD = "medicare-home-health-notice-2025"


def exception_evidence(episode, cutoff):
    """Separate a documented claim for an exception from the MAC's decision."""
    packet = episode.get("exception_evidence")
    if (
        not packet
        or not packet.get("record_id")
        or not packet.get("known")
        or date.fromisoformat(packet["known"]) > cutoff
    ):
        return {"status": "no_accessible_file"}
    admission = date.fromisoformat(episode["admission"])
    if episode.get("receipt", "unknown") == "unknown":
        return {"status": "accepted_receipt_unverified"}
    receipt = date.fromisoformat(episode["receipt"])
    if not admission <= receipt <= date.fromisoformat(packet["known"]) <= cutoff:
        return {"status": "exception_packet_chronology_unresolved"}
    category = packet["category"]
    if not packet.get("kx") or not packet.get("remarks"):
        return {"status": "request_documentation_incomplete"}
    standard = {"disaster", "cms-mac-system", "new-certification", "other-beyond-control"}
    exclusions = ("correctable_without_system_wait", "partial_notice", "wrong_location_identifier")
    if any(packet.get(k) is True for k in exclusions):
        return {"status": "exception_bar_documented"}
    if not all(packet.get(k) is False for k in exclusions):
        return {"status": "exception_exclusions_unverified"}
    if packet.get("basis_is_mbi_change") is True:
        if not packet.get("mbi_change_available"):
            return {"status": "mbi_change_availability_unverified"}
        if date.fromisoformat(packet["mbi_change_available"]) < admission - timedelta(days=14):
            return {"status": "mbi_change_available_more_than_two_weeks_before_admission"}
    elif packet.get("basis_is_mbi_change") is not False:
        return {"status": "mbi_change_basis_unverified"}
    if category in standard:
        return {"status": "contractor_determination_required", "category": category}
    original = date.fromisoformat(packet["original_submitted"])
    if not admission <= original <= admission + timedelta(days=5) or original > receipt or receipt > cutoff:
        return {"status": "timely_original_submission_unverified"}
    if category == "documented-dark-days":
        begin, end = map(date.fromisoformat, [packet["unavailable_from"], packet["unavailable_through"]])
        meets = original + timedelta(days=1) == begin <= end == receipt - timedelta(days=1)
    elif category in {"returned-for-correction", "accepted-then-cancelled"}:
        available = date.fromisoformat(packet["available_for_correction"])
        replacement = date.fromisoformat(packet["resubmitted"])
        if not original <= available <= replacement <= receipt:
            return {"status": "correction_chronology_unresolved"}
        pairs = [(available, replacement)]
        if category == "accepted-then-cancelled":
            cancelled, finalized = map(
                date.fromisoformat, [packet["cancelled"], packet["cancellation_finalized"]]
            )
            if not available <= cancelled <= finalized <= replacement:
                return {"status": "correction_chronology_unresolved"}
            pairs = [(available, cancelled), (finalized, replacement)]
        calendar = packet.get("mac_calendar", {})
        if (
            not calendar.get("record_id")
            or not calendar.get("known")
            or date.fromisoformat(calendar["known"]) > cutoff
        ):
            return {"status": "business_calendar_unresolved"}
        elapsed = []
        for start, end in pairs:
            states = calendar.get("days", {})
            days = [
                states.get((start + timedelta(days=i)).isoformat()) for i in range(1, (end - start).days + 1)
            ]
            if not all(type(x) is bool for x in days):
                return {"status": "business_calendar_unresolved"}
            elapsed.append(sum(days))
        meets = all(n <= 2 for n in elapsed)
    else:
        return {"status": "exception_category_unresolved"}
    return {
        "status": "documented_mandatory_exception_criteria" if meets else "criteria_unverified",
        "category": category,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", required=True, type=Path)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--audience", choices=["reviewer", "public"], default="reviewer")
    parser.add_argument(
        "--group-facts", type=Path, help="Optional original diagnosis/OASIS fields for this claim"
    )
    parser.add_argument("--history-record", type=Path, help="Optional dated FISS history for the same claim")
    args = parser.parse_args()
    data = json.loads(args.record.read_text())
    events = {k: data[k] for k in ("period_start", "period_end", "claim_receipt")}
    sources, methods = read_registry()
    packet = select(methods[METHOD], sources, events, args.as_of, args.audience)
    if packet["status"] != "sources_selected":
        print(json.dumps(packet, indent=2))
        return 3
    selected = {s["id"]: s for s in packet["basis"]}
    payment = data["payment"]
    hipps = payment.get("hipps")
    grouped = None
    if args.history_record and not args.group_facts:
        parser.error("--history-record requires --group-facts")
    if args.group_facts:
        g = json.loads(args.group_facts.read_text())
        if args.history_record:
            h = json.loads(args.history_record.read_text())
            if (
                h["period_start"],
                h["period_end"],
                h["admission"],
                h["claim"]["known"] + "/" + h["claim"]["id"],
            ) != (
                events["period_start"],
                events["period_end"],
                data["claim_admission"],
                payment["claim_record"],
            ):
                raise ValueError("Historical claim identity, admission and period must match.")
            cmd = [
                sys.executable,
                str(ROOT / "scripts/home_health_history.py"),
                "--record",
                str(args.history_record.resolve()),
                "--group-facts",
                str(args.group_facts.resolve()),
            ]
        else:
            cmd = [
                sys.executable,
                str(ROOT / "scripts/home_health_group.py"),
                "--period-start",
                events["period_start"],
                "--period-end",
                events["period_end"],
                "--claim-record",
                payment["claim_record"],
            ]
            for key in (
                "assessment_record",
                "bill_type",
                "principal",
                "risk",
                "adls",
                "timing",
                "referral",
                "timing_record",
            ):
                cmd.extend(["--" + key.replace("_", "-"), g[key]])
            for code in g["secondary"]:
                cmd.extend(["--secondary", code])
        if g["bill_type"] != data["notice"]["bill_type"]:
            raise ValueError("Grouper and notice must identify the same claim type")
        cmd.extend(["--cache", str(args.cache.resolve()), "--audience", args.audience, "--as-of", args.as_of])
        run = subprocess.run(cmd, cwd=ROOT, text=True, stdout=subprocess.PIPE)
        if run.returncode not in {0, 3}:
            raise ValueError("Could not classify the claim.")
        grouped = json.loads(run.stdout)
        if run.returncode:
            print(
                json.dumps(
                    packet | {"group_review": grouped, "calculation_status": "group_unresolved"}, indent=2
                )
            )
            return 3
        assigned = grouped.get("group_review", grouped)["classification"]["hipps"]
        if hipps and hipps != assigned:
            raise ValueError("Supplied HIPPS conflicts with the classified claim")
        hipps = assigned
    if (
        not re.fullmatch(r"[0-9A-Z]{5}", hipps or "")
        or not re.fullmatch(r"[0-9]{5}", payment["fips"])
        or not re.fullmatch(r"[0-9]{6}", payment["ccn"])
    ):
        raise ValueError(
            "An assigned five-character HIPPS, five-digit site FIPS and six-digit agency CCN are required."
        )
    g = verified_lookup(args.cache, selected[WEIGHTS], group, hipps)
    w = verified_lookup(args.cache, selected[WAGES], county, payment["fips"])
    ccn = payment["ccn"]
    factor = verified_rows(args.cache, selected, events["period_end"], ccn)[ccn]
    result = packet | dict(official_group_row=g, official_site_wage_row=w, official_provider_factor=factor)
    if grouped is not None:
        result["group_review"] = grouped
    if g["status"] != "matched" or w["status"] != "matched" or factor["status"] != "matched":
        print(json.dumps(result | {"calculation_status": "underlying_source_unresolved"}, indent=2))
        return 3
    if payment["first_visit"].startswith("initial-") and g["admission_source_timing"].startswith("Late"):
        print(
            json.dumps(
                result | {"calculation_status": "initial_visit_conflicts_with_late_classification"}, indent=2
            )
        )
        return 3
    n = data["notice"]
    if (
        n.get("continuous_admission") is not True
        or n["ccn"] != ccn
        or n["admission"] != data["claim_admission"]
    ):
        print(json.dumps(result | {"calculation_status": "notice_identity_unresolved"}, indent=2))
        return 3
    if n["mode"] == "accepted" and (
        n.get("initial_visit_completed") is not True or n.get("initial_visit_order_obtained") is not True
    ):
        print(json.dumps(result | {"calculation_status": "admission_prerequisites_unresolved"}, indent=2))
        return 3
    fields = (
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
    )
    facts = {k: payment[k] for k in fields}
    facts.update(
        weight_10000=g["weight_10000"],
        lupa_threshold=g["lupa_threshold"],
        wage_10000=w["wage_10000"],
        claim_ccn=ccn,
        public_ccn=ccn,
        psf_ccn=ccn,
        adjustment_status=factor["publication"]["status"],
        public_factor_100000=factor["publication"]["factor_100000"],
        psf_factor_100000=factor["psf_factor_100000"],
        performance_year=2023,
        payment_year=2025,
        factor_known=max(selected[k]["available_by"]["date"] for k in [PDC, PSF, "hh-value-psf-field30"]),
        admission=n["admission"],
        bill_type=n["bill_type"],
        notice_mode=n["mode"],
        receipt=n["receipt"],
        notice_record=n["record"],
        decision=n["decision"],
        decision_record=n["decision_record"],
        line_allocations=n.get("line_allocations", "unknown"),
        allocation_record=n.get("allocation_record", "unknown"),
    )
    result["exception_evidence"] = exception_evidence(n, date.fromisoformat(args.as_of))
    cmd = [
        sys.executable,
        str(ROOT / "scripts/payment_review.py"),
        "calculate",
        METHOD,
        "--as-of",
        args.as_of,
        "--audience",
        args.audience,
    ]
    for k, v in events.items():
        cmd.extend(["--event", k + "=" + v])
    for k, v in facts.items():
        cmd.extend(["--input", f"{k}={v}"])
    review = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
    result["model_and_registry_sha256"] = review["model_and_registry_sha256"]
    result["calculation"] = json.loads(review["calculations"][0]["lean_output"])
    print(json.dumps(result, indent=2))
    return 0 if result["calculation"]["status"] == "conditional_on_verified_claim" else 3


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Home health notice review failed: {exc}")
