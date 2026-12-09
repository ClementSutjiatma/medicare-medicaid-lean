"""Review one assigned CY2025 Original Medicare home oxygen equipment rental line."""
import argparse
import csv
from datetime import date
from decimal import Decimal
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

from payment_evidence import verify
from payment_review import ROOT, read_registry, select

METHOD = "medicare-home-oxygen-rental-2025"
GEOGRAPHY = "oxygen-zip-state-2025"
STATIONARY = {"E0424", "E0439", "E1390", "E1391"}
PORTABLE = {"E0431", "E0433", "E0434", "E1392", "K0738"}


def archive_member(archive, prefix):
    names = [n for n in archive.namelist() if n.startswith(prefix) and n.lower().endswith(".csv")]
    if len(names) != 1:
        raise ValueError("Expected one official CSV beginning with " + prefix)
    return names[0]


def records(archive, member, first_column):
    with archive.open(member) as source, io.TextIOWrapper(source, encoding="cp1252", newline="") as fh:
        reader = csv.reader(fh)
        for row in reader:
            if row and row[0].strip() == first_column:
                header = [field.strip() for field in row]
                break
        else:
            raise ValueError("Missing header in " + member)
        for row in reader:
            if row and row[0].strip():
                yield reader.line_num, dict(zip(header, [field.strip() for field in row]))


def fee_row(cache, quarter, geo, state, zipcode, code):
    if (
        not re.fullmatch(r"[A-Z]{2}", state)
        or not re.fullmatch(r"\d{5}", zipcode)
        or code not in STATIONARY | PORTABLE
    ):
        return {"status": "unsupported_code_or_address"}
    qpath, gpath = [cache / s["sha256"] for s in (quarter, geo)]
    verify(qpath, quarter["sha256"])
    verify(gpath, geo["sha256"])
    with ZipFile(gpath) as z:
        with z.open("ZIP5_DEC2025_FINAL.txt") as records5:
            states = {line[:2].decode() for line in records5 if line[2:7] == zipcode.encode()}
    if states != {state}:
        return {"status": "zip_state_unresolved"}
    with ZipFile(qpath) as z:
        cba_zip = archive_member(z, "Former CBA ZIP Code")
        rural_zip = archive_member(z, "DME Rural ZIP Code")
        areas = {
            r["CBA Name Short"]
            for _, r in records(z, cba_zip, "CBA State")
            if r["CBA ZIP Code"] == zipcode and r["CBA State"] == state
        }
        rural = [(n, r) for n, r in records(z, rural_zip, "STATE") if r["DMEPOS RURAL ZIP CODE"] == zipcode]
        if len(areas) > 1 or (rural and {r["STATE"] for _, r in rural} != {state}):
            return {"status": "postal_classification_unresolved"}
        if areas:
            member = archive_member(z, "Former CBA Fee Schedule")
            column = next(iter(areas))
            region = "former-cba"
        else:
            member = archive_member(z, "DMEPOS")
            column = state + (" (R)" if rural else " (NR)")
            region = "rural" if rural else "non-rural"
        rows = [
            (n, r)
            for n, r in records(z, member, "HCPCS")
            if r["HCPCS"] == code
            and r["Mod"] == "RR"
            and not r["Mod2"]
            and not r.get("Mod3")
            and r["CATG"] == "OX"
            and r.get("JURIS", "D") == "D"
        ]
        if len(rows) != 1 or not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", rows[0][1].get(column, "")):
            return {"status": "fee_unresolved", "member": member, "column": column}
        cents = int(Decimal(rows[0][1][column]) * 100)
        return {
            "status": "matched" if cents > 0 else "fee_unresolved",
            "hcpcs": code,
            "fee_cents": cents,
            "modifier": "RR",
            "fee_schedule_category": "OX",
            "quarter_source": quarter["id"],
            "quarter_sha256": quarter["sha256"],
            "member": member,
            "row": rows[0][0],
            "column": column,
            "pricing_region": region,
            "state": state,
            "zip": zipcode,
            "cba_zip_member": cba_zip,
            "rural_zip_member": rural_zip,
        }


def known_record(item, cutoff):
    if not isinstance(item, dict) or not item.get("id") or "/" in item["id"] or item["id"] == "unknown":
        return "unknown"
    day = date.fromisoformat(item["known"])
    return item["known"] + "/" + item["id"] if day <= cutoff else "unknown"


def month_key(start, offset):
    y, m = divmod(start.year * 12 + start.month - 1 + offset, 12)
    return f"{y:04}-{m+1:02}"


def component_history(ledger, claim, cutoff):
    # Every prior rental month must appear, including months held or suspended.
    code = claim["hcpcs"]
    component = "stationary" if code in STATIONARY else "portable"
    if (
        ledger.get("case_id") != claim["case_id"]
        or ledger.get("component") != component
        or not ledger.get("complete")
    ):
        return "unknown", "unknown"
    start = date.fromisoformat(claim["cycle_start"])
    service = date.fromisoformat(claim["service"])
    elapsed = (service.year - start.year) * 12 + service.month - start.month
    entries = ledger.get("months", [])
    if elapsed < 0 or elapsed >= 60 or len(entries) != elapsed:
        return "unknown", "unknown"
    result = []
    for i, entry in enumerate(entries):
        if (
            entry.get("month") != month_key(start, i)
            or entry.get("state") not in ("paid", "suspended")
            or entry.get("hcpcs") not in (STATIONARY if component == "stationary" else PORTABLE)
        ):
            return "unknown", "unknown"
        result.append("P" if entry["state"] == "paid" else "S")
    return "".join(result) or "none", known_record(ledger, cutoff)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--audience", choices=["reviewer", "public"], default="reviewer")
    args = parser.parse_args()
    data = json.loads(args.record.read_text())
    cutoff = date.fromisoformat(args.as_of)
    claim = data["claim"]
    c = data["clinical"]
    ledger = data["history"]
    support = data["records"]
    ss, methods = read_registry()
    events = {"service": claim["service"]}
    packet = select(methods[METHOD], ss, events, args.as_of, args.audience)
    if packet["status"] != "sources_selected":
        print(json.dumps(packet, indent=2))
        return 3
    sources = {s["id"]: s for s in packet["basis"]}
    q = next(s for k, s in sources.items() if k.startswith("oxygen-fees-2025q"))
    fee = fee_row(args.cache, q, sources[GEOGRAPHY], claim["state"], claim["zip"], claim["hcpcs"])
    ledger_string, ledger_known = component_history(ledger, claim, cutoff)
    initial = c.get("initial", {})
    cont = c.get("continued", {})
    prerequisites = (
        "assigned_ffs_primary",
        "home_on_anniversary",
        "current_medical_need",
        "order_and_delivery_verified",
        "no_duplicate_component",
        "address_at_service_verified",
        "applicable_documentation_met",
    )
    clinical_prerequisites = (
        "ordered_and_evaluated",
        "qualified_lab_or_practitioner",
        "symptomatic_improves",
        "no_national_exclusion",
        "time_of_need_verified",
        "same_room_air_awake_conditions",
    )
    eligible = all(claim.get(k) is True for k in prerequisites) and c["case_id"] == claim["case_id"]
    kind = initial.get("route", "unknown")
    if kind == "qualifying-awake-rest":
        eligible &= all(initial.get(k) is True for k in clinical_prerequisites)
        if (
            str(initial.get("abg_tenths", "")).isdigit()
            and str(initial.get("saturation_tenths", "")).isdigit()
        ):
            eligible &= initial.get("oximetry_date") == initial.get("test_date")
    elif kind in {"verified-prior-I", "verified-prior-II"}:
        eligible &= initial.get("documented_original_medicare_coverage") is True
    # A retest is a separately dated actual study, practitioner review and new order.
    continued = cont.get("route", "unknown")
    if not (cont.get("repeat_group") == "II" and cont.get("practitioner_evaluated") is True):
        continued = "unknown"
    if continued == "verified-late-resumption" and cont.get("mac_resumption_verified") is not True:
        continued = "unknown"
    if not isinstance(claim.get("modifiers"), list) or len(set(claim["modifiers"])) != len(
        claim["modifiers"]
    ):
        modifiers = "invalid"
    else:
        mods = claim["modifiers"]
        modifiers = "+".join(["RR"] + sorted(x for x in mods if x != "RR")) if "RR" in mods else "invalid"
    facts = dict(
        cycle_start=claim["cycle_start"],
        therapy_initiation=claim["therapy_initiation"],
        billing_anchor=claim["billing_anchor"],
        claim_record=known_record(support, cutoff)
        if support.get("case_id") == claim["case_id"]
        else "unknown",
        history_record=ledger_known,
        prior_months=ledger_string,
        hcpcs=claim["hcpcs"],
        modifiers=modifiers,
        cycle_status="one-uninterrupted-component"
        if ledger.get("no_restart_or_anchor_change") is True
        else "unknown",
        prerequisites="verified" if eligible else "unknown",
        initial_route=kind,
        abg_tenths=initial.get("abg_tenths", "unknown"),
        saturation_tenths=initial.get("saturation_tenths", "unknown"),
        association=initial.get("association", "unknown"),
        hematocrit_tenths=initial.get("hematocrit_tenths", "unknown"),
        test_date=initial.get("test_date", "unknown"),
        initial_evaluation=initial.get("evaluated_on", "unknown"),
        study_record=known_record(initial, cutoff),
        test_site=initial.get("site", "unknown"),
        discharge=initial.get("discharge", "unknown"),
        continued_route=continued,
        repeat_test=cont.get("test_date", "unknown"),
        repeat_evaluation=cont.get("evaluated_on", "unknown"),
        new_order=cont.get("order_date", "unknown"),
        continued_record=known_record(cont, cutoff),
        mobility="verified-home-benefit" if claim.get("portable_home_benefit") is True else "unknown",
        day_flow_tenths=claim.get("day_flow_tenths", "unknown"),
        night_flow_tenths=claim.get("night_flow_tenths", "unknown"),
        fee_cents=fee["fee_cents"] if fee["status"] == "matched" else "unknown",
        rate_known=max(q["available_by"]["date"], sources[GEOGRAPHY]["available_by"]["date"]),
        charge_cents=claim.get("charge_cents", "unknown"),
        remaining_deductible_cents=claim.get("remaining_deductible_cents", "unknown"),
    )
    cmd = [
        sys.executable,
        str(ROOT / "scripts/payment_review.py"),
        "calculate",
        METHOD,
        "--as-of",
        args.as_of,
        "--audience",
        args.audience,
        "--event",
        "service=" + claim["service"],
    ]
    for k, v in facts.items():
        cmd.extend(["--input", f"{k}={v}"])
    reviewed = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
    result = json.loads(reviewed["calculations"][0]["lean_output"])
    print(
        json.dumps(
            packet
            | {
                "fee_row": fee,
                "result": result,
                "model_and_registry_sha256": reviewed["model_and_registry_sha256"],
            },
            indent=2,
        )
    )
    return 0 if result["status"] in {"conditional_on_verified_coverage", "rental_cap_reached"} else 3


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Home oxygen review failed: {exc}")
