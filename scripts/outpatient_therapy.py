"""Review an assigned Part B outpatient therapy claim against 2025 rates and the patient's annual totals."""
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

METHOD = "medicare-outpatient-therapy-2025"
MPPR = "therapy-mppr-2025"
CODES = "therapy-always-2025"
PFS = ("mpfs-2025-jan-prices", "therapy-pfs-b-2025", "therapy-pfs-c-2025", "therapy-pfs-d-2025")


def cents(text):
    n = Decimal(text) * 100
    if n < 0 or n != n.to_integral_value():
        raise ValueError("Invalid cent or RVU precision")
    return int(n)


def cache_file(cache, source):
    path = cache / source["sha256"]
    verify(path, source["sha256"])
    return path


def archive_rows(path, member, encoding):
    with ZipFile(path) as archive, archive.open(member) as source, io.TextIOWrapper(
        source, encoding=encoding, newline=""
    ) as text:
        for n, row in enumerate(csv.reader(text), 1):
            if row:
                yield n, row


def pfs_rows(path, subset):
    with ZipFile(path) as archive:
        members = [n for n in archive.namelist() if n.lower().endswith(".txt")]
    if len(members) != 1:
        raise ValueError("Expected a single PFS payment data member")
    member = members[0]
    seen = set()
    for n, row in archive_rows(path, member, "ascii"):
        if len(row) < 13 or row[0] != "2025" or row[4].strip():
            continue
        key = (row[1], row[2], row[3].strip())
        if key in subset:
            if key in seen:
                raise ValueError("Duplicate PFS procedure and locality")
            seen.add(key)
            yield key, (n, member, row)


def rates(cache, sources, service, carrier=None, locality=None, wanted=None):
    """Independently reconcile locality MPPR full/reduced and quarter PFS amounts."""
    path = cache_file(cache, sources[CODES])
    listed = {}
    for n, r in archive_rows(path, "508 Version Therapy Update Code List.csv", "utf-8-sig"):
        if len(r) >= 9 and r[8] == "ü" and not r[2].strip():
            listed[r[0]] = n
    mp = cache_file(cache, sources[MPPR])
    rows = {}
    for n, r in archive_rows(mp, "508_Version_CY_2025.csv", "utf-8-sig"):
        if len(r) < 7 or not r[2].isdigit() or r[0] not in listed:
            continue
        key = (r[2].zfill(5), r[3].zfill(2), r[0])
        if carrier is not None and key[:2] != (carrier, locality):
            continue
        if wanted is not None and r[0] not in wanted:
            continue
        if key in rows:
            raise ValueError("Duplicate MPPR procedure and locality")
        rows[key] = dict(
            hcpcs=r[0],
            carrier=key[0],
            locality=key[1],
            full_cents=cents(r[4]),
            reduced_cents=cents(r[5]),
            pe_hundredths=cents(r[6]),
            mppr_row=n,
            therapy_code_row=listed[r[0]],
        )
    applied = {}
    quarter = (date.fromisoformat(service).month - 1) // 3 + 1
    for edition in PFS[:quarter]:
        path = cache_file(cache, sources[edition])
        for key, (n, member, r) in pfs_rows(path, rows):
            applied[key] = (edition, n, member, r)
    for key, rate in rows.items():
        pfs = applied.get(key)
        if pfs is None:
            rate["status"] = "missing_pfs"
            continue
        edition, n, member, r = pfs
        rate.update(pfs_source=edition, pfs_member=member, pfs_row=n)
        # PFS field 11 is the multiple-procedure indicator; 5 is therapeutic MPPR.
        rate["pfs_status"] = r[9]
        if r[10] != "5" or (cents(r[5]), cents(r[11])) != (rate["full_cents"], rate["reduced_cents"]):
            rate["status"] = "conflicting_published_prices"
        elif r[9] == "A":
            rate["status"] = "matched"
        elif r[9] == "R":
            rate["status"] = "restricted_coverage"
        else:
            rate["status"] = "payment_status_unresolved"
    return rows


def record(item):
    if not isinstance(item, dict) or not item.get("id") or "/" in item["id"] or item["id"] == "unknown":
        return "unknown"
    date.fromisoformat(item["known"])
    return item["known"] + "/" + item["id"]


def annual_balances(snapshot, claim, cutoff):
    """Reconciled CWF balances immediately before this claim's adjudication position."""
    if (
        not snapshot.get("complete")
        or snapshot.get("year") != int(claim["service"][:4])
        or snapshot.get("patient") != claim["patient"]
        or snapshot.get("before_claim") != claim["id"]
        or snapshot.get("processing") != claim["processing"]
        or not snapshot.get("known")
        or not claim["processing"] <= snapshot["known"] <= cutoff
    ):
        return None
    date.fromisoformat(snapshot["known"])
    date.fromisoformat(claim["processing"])
    balances = snapshot.get("reported_cents")
    if balances is not None:
        if set(balances) != {"PT_SLP", "OT"} or any(type(v) is not int or v < 0 for v in balances.values()):
            return None
    if "reconciled_lines" not in snapshot:
        return balances
    totals = {"PT_SLP": 0, "OT": 0}
    ids = set()
    for r in snapshot["reconciled_lines"]:
        date.fromisoformat(r["service"])
        date.fromisoformat(r["posted"])
        if (
            r.get("id") in ids
            or not r.get("id")
            or not (r["service"] <= r["posted"] <= claim["processing"])
            or r["service"][:4] != claim["service"][:4]
        ):
            return None
        ids.add(r["id"])
        if r["payer"] in {"MA", "Part-A", "denied", "voided"}:
            continue
        if r["payer"] == "FFS-primary":
            x = r.get("allowed_after_MPPR_cents")
        elif r["payer"] == "FFS-secondary":
            x = r.get("MSPPAY_applied_cents")
        else:
            return None
        if r["discipline"] not in {"GP", "GN", "GO"} or type(x) is not int or x < 0:
            return None
        totals["OT" if r["discipline"] == "GO" else "PT_SLP"] += x
    return totals if balances is None or balances == totals else None


def packet_line(line, rate):
    fields = [
        line["id"],
        line["hcpcs"],
        line["discipline"],
        line["units"],
        rate["full_cents"],
        rate["reduced_cents"],
        rate["pe_hundredths"],
        line["charge_cents"],
        line["kx"],
        line.get("assistant", "none"),
        line["necessity"],
        line["notice"],
    ]
    if any("/" in str(v) or "," in str(v) for v in fields):
        raise ValueError("Invalid line field")
    return "/".join(map(str, fields))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record", required=True, type=Path)
    p.add_argument("--cache", required=True, type=Path)
    p.add_argument("--as-of", required=True)
    p.add_argument("--audience", choices=["reviewer", "public"], default="reviewer")
    a = p.parse_args()
    data = json.loads(a.record.read_text())
    c = data["claim"]
    ledger = data["cwf"]
    lines = data["lines"]
    sources, methods = read_registry()
    service = c["service"]
    review = select(methods[METHOD], sources, {"service": service}, a.as_of, a.audience)
    if review["status"] != "sources_selected":
        print(json.dumps(review, indent=2))
        return 3

    def hold(reason):
        print(json.dumps(review | dict(status=reason), indent=2))
        return 3

    if not re.fullmatch(r"\d{5}", c["carrier"]) or not re.fullmatch(r"\d{2}", c["locality"]):
        return hold("PFS_locality_unverified")
    balances = annual_balances(ledger, c, a.as_of)
    if balances is None:
        return hold("annual_spending_history_unresolved")
    if not lines or any(not isinstance(l.get("id"), str) or not l["id"] for l in lines):
        return hold("claim_lines_unresolved")
    wanted = {l["hcpcs"] for l in lines}
    # The annual therapy file is required by the main method. The separate
    # PFS national baseline and intervening quarterly deltas must be visible too.
    quarterly = PFS[: (date.fromisoformat(service).month - 1) // 3 + 1]
    pfs_basis = []
    for key in quarterly:
        notice = sources[key][a.audience + "_by"]
        if not notice or notice["date"] > a.as_of:
            return hold("independent_PFS_source_unavailable")
        pfs_basis.append(dict(id=key, sha256=sources[key]["sha256"], available_by=notice))
    fee = rates(a.cache, sources, service, c["carrier"], c["locality"], wanted)
    matched = {r["hcpcs"]: r for r in fee.values()}
    if any(
        code not in matched or matched[code]["status"] not in {"matched", "restricted_coverage"}
        for code in wanted
    ):
        return hold("therapy_code_or_rate_unresolved")
    for line in lines:
        if matched[line["hcpcs"]]["status"] == "restricted_coverage":
            evidence = line.get("infrared_record")
            if (
                line["hcpcs"] != "97026"
                or line["necessity"] != "NCD270.6"
                or line.get("infrared_indication")
                not in {
                    "diabetic-peripheral-sensory-neuropathy",
                    "nondiabetic-peripheral-sensory-neuropathy",
                    "skin-or-subcutaneous-wound",
                    "skin-or-subcutaneous-ulcer",
                }
                or record(evidence) == "unknown"
                or not service <= evidence["known"] <= a.as_of
            ):
                return hold("restricted_indication_review")
    # Eligibility, timed units and other claim edits must be resolved from a dated claim packet.
    checks = (
        "same_beneficiary_provider_and_day",
        "complete_MPPR_day",
        "single_claim_processing_order",
        "eligible_plan_of_care",
        "nonfacility_PFS_basis_verified",
        "units_and_coding_verified",
        "assistant_roles_verified",
        "dated_ABN_elections_verified",
        "other_payment_adjustments_resolved",
    )
    okay = all(c.get(k) is True for k in checks)
    setting = c["setting"]
    if any(l.get("assistant", "none") != "none" for l in lines) and not c.get("assistant_payment_applies"):
        okay = False
    facts = dict(
        processing=c["processing"],
        setting=setting,
        payer=c["payer"],
        beneficiary=c.get("beneficiary", "unknown"),
        claim_record=record(c),
        history_record=record(ledger),
        evidence="verified-complete" if okay else "unknown",
        paid_PT_SLP_cents=balances["PT_SLP"],
        paid_OT_cents=balances["OT"],
        remaining_deductible_cents=c.get("remaining_deductible_cents", "unknown"),
        full_rate_line=c.get("documented_full_rate_line", "unknown"),
        lines=",".join(packet_line(l, matched[l["hcpcs"]]) for l in lines),
    )
    cmd = [
        sys.executable,
        str(ROOT / "scripts/payment_review.py"),
        "calculate",
        METHOD,
        "--as-of",
        a.as_of,
        "--audience",
        a.audience,
        "--event",
        "service=" + service,
    ]
    for k, v in facts.items():
        cmd.extend(["--input", f"{k}={v}"])
    result = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
    output = json.loads(result["calculations"][0]["lean_output"])
    print(
        json.dumps(
            review
            | dict(
                fee_rows=matched,
                independent_PFS_basis=pfs_basis,
                verified_opening_cents=balances,
                calculation=output,
                model_and_registry_sha256=result["model_and_registry_sha256"],
            ),
            indent=2,
        )
    )
    return 0 if output["status"] == "reviewed_claim" else 3


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Therapy review failed: {exc}")
