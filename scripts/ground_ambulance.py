"""Review a loaded 2025 Original Medicare ground ambulance trip using dated fee and pickup records."""
import argparse
import csv
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

from payment_evidence import verify
from payment_review import ROOT, read_registry, select

METHOD = "medicare-ground-ambulance-2025"
CODES = {"A0426", "A0427", "A0428", "A0429", "A0433", "A0434"}
FCSO = [("09102", "99"), ("09102", "03"), ("09102", "04"), ("09202", "20"), ("09202", "50")]
REGION = {" ": "urban", "R": "rural", "B": "super-rural"}


def cached(cache, source):
    p = cache / source["sha256"]
    verify(p, source["sha256"])
    return p


def amount(text):
    n = Decimal(text.strip().replace("$", "").replace(",", "")) * 100
    if n < 0 or n != n.to_integral_value():
        raise ValueError("Expected a nonnegative cent amount")
    return int(n)


def national_fees(path):
    result = {}
    with ZipFile(path) as z:
        member = "AFS2025__PUF/508-compliant-version-AFS2025_PUF_ext.csv"
        with z.open(member) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as f:
            for n, r in enumerate(csv.reader(f), 1):
                if not r or r[0] not in CODES | {"A0425"}:
                    continue
                key = (r[1], r[2], r[0])
                if key in result:
                    raise ValueError("Duplicate AFS locality and HCPCS")
                result[key] = dict(
                    row=n,
                    member=member,
                    urban=amount(r[6]),
                    rural=amount(r[7]),
                    super_rural=amount(r[8]) if r[0] != "A0425" else None,
                    first17=amount(r[9]) if r[0] == "A0425" else None,
                )
    return result


def zip_rows(path, quarter):
    with ZipFile(path) as z:
        members = [m for m in z.namelist() if m.upper().startswith("ZIP5_") and m.lower().endswith(".txt")]
        if len(members) != 1:
            raise ValueError("Expected one CMS ZIP5 text file")
        member = members[0]
        result = {}
        with z.open(member) as f:
            for n, raw in enumerate(f, 1):
                row = raw.rstrip(b"\n\r")
                if not row.strip() or row == b"\x1a":
                    continue
                if len(row) != 80 or row[75:80].decode() != f"2025{quarter}":
                    raise ValueError("The pickup source belongs to another quarter or year")
                r = row.decode("ascii")
                zip5 = r[2:7]
                key = (r[:2], r[7:12], r[12:14], REGION[r[14]])
                if zip5 in result and result[zip5]["routing"] != key:
                    result[zip5] = {"routing": None, "row": None, "member": member}
                elif zip5 not in result:
                    result[zip5] = {"routing": key, "row": n, "member": member}
        return result


class RateTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        if tag in ("td", "th"):
            self.cell = ""

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append(self.cell.strip())
            self.cell = None
        if tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None

    def handle_data(self, value):
        if self.cell is not None:
            self.cell += value


def mac_fees(path):
    table = RateTable()
    table.feed(path.read_text())
    header = ["CODE", "FL LOC 99 (01/02)", "FL LOC 03", "FL LOC 04", "PR", "USVI"]
    if table.rows.count(header) != 1:
        raise ValueError("Unknown First Coast fee columns")
    result = {}
    for row in table.rows:
        if len(row) != 6:
            continue
        code = row[0].rstrip("*")
        if code not in CODES | {"A0425"}:
            continue
        region = "rural" if row[0].endswith("*") else "urban"
        for location, value in zip(FCSO, row[1:]):
            key = (*location, code, region)
            if key in result:
                raise ValueError("Duplicate MAC fee")
            result[key] = amount(value)
    if len(result) != 70:
        raise ValueError("Missing MAC fee cell")
    return result


def eligible_record(r, start, cutoff):
    return (
        isinstance(r, dict)
        and isinstance(r.get("id"), str)
        and r["id"] not in {"", "unknown"}
        and "/" not in r["id"]
        and (date.fromisoformat(start) <= date.fromisoformat(r["known"]) <= date.fromisoformat(cutoff))
    )


def check_locality(national, mac, carrier, locality, code, region):
    base = national.get((carrier, locality, code))
    mile = national.get((carrier, locality, "A0425"))
    if not base or not mile:
        return None
    comparison = []
    category = "urban" if region == "urban" else "rural"
    if (carrier, locality) in FCSO:
        for hcpcs, r in [(code, base), ("A0425", mile)]:
            companion = mac[carrier, locality, hcpcs, category]
            comparison.append(
                dict(hcpcs=hcpcs, region=category, CMS_PUF_cents=r[category], MAC_cents=companion)
            )
    return dict(
        base_row=base["row"],
        mileage_row=mile["row"],
        member=base["member"],
        MAC_comparisons=comparison,
        conflicts=any(r["CMS_PUF_cents"] != r["MAC_cents"] for r in comparison),
        base_cents=base[region.replace("-", "_")],
        first17_cents=mile["urban"] if region == "urban" else mile["first17"],
        other_mile_cents=mile[category],
    )


def audit_publications(cache, sources, cutoff, audience):
    ids = [
        "ambulance-afs-2025",
        "ambulance-fcso2025",
        "ambulance-zip5-q3-may",
        "ambulance-zip5-q3-june",
        "ambulance-zip5-q4-2025",
        "ambulance-mln-aug7",
    ]
    unavailable = [
        k for k in ids if not sources[k][audience + "_by"] or sources[k][audience + "_by"]["date"] > cutoff
    ]
    if unavailable:
        return {"status": "audit_sources_unavailable", "sources": unavailable}
    files = [cached(cache, sources[k]) for k in ids]
    national = national_fees(files[0])
    mac = mac_fees(files[1])
    differences = []
    for (carrier, loc, code, region), fee in sorted(mac.items()):
        row = national[carrier, loc, code]
        if row[region] != fee:
            differences.append(
                dict(
                    carrier=carrier,
                    locality=loc,
                    hcpcs=code,
                    region=region,
                    national_cents=row[region],
                    MAC_cents=fee,
                    national_row=row["row"],
                )
            )
    may, june, october = [zip_rows(path, q) for path, q in zip(files[2:5], [3, 3, 4])]
    deviations = []
    for zip5 in sorted(may.keys() & june.keys() & october.keys()):
        a, b, c = (r[zip5]["routing"] for r in (may, june, october))
        if a and b and c and a[:3] == b[:3] == c[:3] and a[3] == c[3] and a[3] != b[3]:
            deviations.append(
                dict(
                    zip5=zip5,
                    state=a[0],
                    carrier=a[1],
                    locality=a[2],
                    May_Q3=a[3],
                    June_Q3=b[3],
                    October_Q4=c[3],
                )
            )
    return dict(
        status="publication_comparison",
        published_fee_cells_compared=len(mac),
        fee_conflicts=differences,
        July_designations_diverging_from_both_editions=deviations,
        July29_corrected_table_in_comparison=False,
        individual_claim_matched=False,
        sources=[
            {
                "id": k,
                "url": sources[k]["url"],
                "sha256": sources[k]["sha256"],
                "available_by": sources[k][audience + "_by"],
            }
            for k in ids
        ],
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    choice = p.add_mutually_exclusive_group(required=True)
    choice.add_argument("--record", type=Path)
    choice.add_argument("--audit", action="store_true")
    p.add_argument("--cache", required=True, type=Path)
    p.add_argument("--as-of", required=True)
    p.add_argument("--audience", choices=["reviewer", "public"], default="reviewer")
    a = p.parse_args()
    if a.audit:
        sources, _ = read_registry()
        report = audit_publications(a.cache, sources, a.as_of, a.audience)
        print(json.dumps(report, indent=2))
        return 0 if report["status"] == "publication_comparison" else 3
    trip = json.loads(a.record.read_text())
    service = trip["departure"]
    sources, methods = read_registry()
    report = select(methods[METHOD], sources, {"service": service}, a.as_of, a.audience)

    def stop(s, **extra):
        print(json.dumps(report | dict(status=s, **extra), indent=2))
        return 3

    if report["status"] != "sources_selected":
        return stop(report["status"])
    if not eligible_record(trip, service, a.as_of):
        return stop("trip_record_unavailable")
    q = (date.fromisoformat(service).month - 1) // 3 + 1
    zip5 = trip.get("pickup_zip5", "")
    code = trip["hcpcs"]
    if not re.fullmatch(r"\d{5}", zip5) or code not in CODES:
        return stop("pickup_or_transport_code_unresolved")
    if q == 3:
        geo = trip.get("corrected_MAC_pickup")
        if (
            not eligible_record(geo, "2025-07-29", a.as_of)
            or geo.get("quarter") != "20253"
            or geo.get("zip5") != zip5
            or geo.get("region") not in set(REGION.values())
            or geo.get("source_kind") != "MAC-corrected-ambulance-ZIP5"
            or not re.fullmatch(r"\d{5}", geo.get("carrier", ""))
            or not re.fullmatch(r"\d{2}", geo.get("locality", ""))
        ):
            return stop("July_corrected_pickup_record_required")
        basis = "dated-corrected-MAC"
        geo_record = geo["known"] + "/" + geo["id"]
        state, carrier, locality, region = [geo[k] for k in ["state", "carrier", "locality", "region"]]
        location = dict(zip5=zip5, routing=[state, carrier, locality, region], MAC_record=geo)
    else:
        sid = f"ambulance-zip5-q{q}-2025"
        geo = sources[sid]
        basis = "published-ZIP5"
        geo_record = geo[a.audience + "_by"]["date"] + "/" + sid
        location = zip_rows(cached(a.cache, geo), q).get(zip5)
        if not location or location["routing"] is None:
            return stop("pickup_mapping_unresolved")
        state, carrier, locality, region = location["routing"]
        location = location | dict(zip5=zip5, source=sid, sha256=geo["sha256"])
    national = national_fees(cached(a.cache, sources["ambulance-afs-2025"]))
    mac = {}
    if (carrier, locality) in FCSO:
        source = sources["ambulance-fcso2025"]
        known = source[a.audience + "_by"]
        if not known or known["date"] > a.as_of:
            return stop("MAC_crosscheck_unavailable")
        mac = mac_fees(cached(a.cache, source))
    fee = check_locality(national, mac, carrier, locality, code, region)
    if not fee:
        return stop("fee_row_unresolved", pickup=location)
    if fee["conflicts"]:
        return stop("conflicting_CMS_and_MAC_fee", pickup=location, fee=fee)
    checks = (
        "assigned_FFS_primary",
        "covered_transport_and_level",
        "loaded_statute_miles_documented",
        "necessary_nearest_or_approved_destination",
        "separate_Part_B_payment",
        "other_adjustments_resolved",
        "standard_electronic_claim",
        "GADCS_penalty_inapplicable",
        "passenger_count_verified",
    )
    facts = dict(
        claim_record=trip["known"] + "/" + trip["id"],
        pickup_record=geo_record,
        quarter=q,
        geography=basis,
        hcpcs=code,
        origin_destination=trip["origin_destination"],
        region=region,
        coverage="verified-covered-assigned-FFS" if all(trip.get(k) is True for k in checks) else "unknown",
        common_destination="yes" if trip.get("common_destination") is True else "no",
        passengers=trip["passengers"],
        ESRD=trip["ESRD"],
        beneficiary=trip["beneficiary"],
        loaded_thousandths=trip["loaded_thousandths"],
        base_fee_cents=fee["base_cents"],
        first_mile_cents=fee["first17_cents"],
        other_mile_cents=fee["other_mile_cents"],
        base_charge_cents=trip["base_charge_cents"],
        mileage_charge_cents=trip["mileage_charge_cents"],
        remaining_deductible_cents=trip["remaining_deductible_cents"],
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
    calculation = json.loads(result["calculations"][0]["lean_output"])
    print(
        json.dumps(
            report
            | dict(
                pickup=location,
                fee=fee,
                calculation=calculation,
                model_and_registry_sha256=result["model_and_registry_sha256"],
            ),
            indent=2,
        )
    )
    return 0 if calculation["status"] == "conditional_fee_schedule" else 3


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError) as e:
        raise SystemExit(f"Ambulance review failed: {e}")
