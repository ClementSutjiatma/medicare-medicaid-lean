"""Review a dated fixed-wing or rotary-wing Medicare flight and its actual loaded statute miles."""
import argparse
import csv
from datetime import date, datetime
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile
from ground_ambulance import FCSO, REGION, RateTable, amount, cached, eligible_record, zip_rows
from payment_review import ROOT, read_registry, select

METHOD = "medicare-air-ambulance-2025"
CODES = {"A0430": "A0435", "A0431": "A0436"}
ALL = set(CODES) | set(CODES.values())


def schedule(path):
    with ZipFile(path) as z:
        member = "AFS2025__PUF/508-compliant-version-AFS2025_PUF_ext.csv"
        with z.open(member) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as f:
            out = {}
            for n, r in enumerate(csv.reader(f), 1):
                if r and r[0] in ALL:
                    k = (r[1], r[2], r[0])
                    if k in out:
                        raise ValueError("Duplicate air fee")
                    out[k] = dict(urban=amount(r[6]), rural=amount(r[7]), row=n, member=member)
    if len(out) != 436:
        raise ValueError("Unexpected air fee file edition")
    return out


def contractor_table(path):
    t = RateTable()
    t.feed(path.read_text())
    if t.rows.count(["CODE", "FL LOC 99 (01/02)", "FL LOC 03", "FL LOC 04", "PR", "USVI"]) != 1:
        raise ValueError("First Coast locality columns changed")
    out = {}
    for row in t.rows:
        if not row or row[0].rstrip("*") not in ALL:
            continue
        for (c, l), v in zip(FCSO, row[1:], strict=True):
            key = (c, l, row[0].rstrip("*"), "rural" if row[0].endswith("*") else "urban")
            if key in out:
                raise ValueError("Duplicate First Coast air fee cell")
            out[key] = amount(v)
    if len(out) != 40:
        raise ValueError("Missing First Coast fee cells")
    return out


def differences(national, mac):
    return [
        dict(
            carrier=c,
            locality=l,
            code=hcpcs,
            region=g,
            national_cents=national[c, l, hcpcs][g],
            MAC_cents=fee,
            national_row=national[c, l, hcpcs]["row"],
        )
        for (c, l, hcpcs, g), fee in sorted(mac.items())
        if fee != national[c, l, hcpcs][g]
    ]


def timeline(t):
    times = {}
    for key in (
        "dispatch",
        "takeoff_to_pickup",
        "load",
        "loaded_departure",
        "arrival",
        "pronouncement",
        "abort",
    ):
        raw = t.get(key)
        if raw is not None:
            d = datetime.fromisoformat(raw)
            if d.utcoffset() is None:
                return None
            times[key] = d
    ident = ["dispatch", "takeoff_to_pickup", "load", "loaded_departure", "arrival"]
    if "dispatch" not in times:
        return None
    present = [times[k] for k in ident if k in times]
    if any(a > b for a, b in zip(present, present[1:])):
        return None
    take = times.get("takeoff_to_pickup")
    load = times.get("load")
    leave = times.get("loaded_departure")
    if bool(load) != bool(leave) or (load and not take):
        return None
    death = times.get("pronouncement")
    abort = times.get("abort")
    if death and abort:
        return None
    if t.get("chronology_complete") is not True:
        return None
    if death:
        if t.get("authorized_pronouncer") is not True or (take and death == take) or (load and death == load):
            return None
        if not take or death < take:
            if t.get("dispatcher_could_abort") is True and not load:
                return "preflight-death-with-notice", times["dispatch"]
            return None
        if not load:
            if t.get("dispatcher_could_abort") is False:
                return "posttakeoff-preload-death", take
            return None
        if death < load or (times.get("arrival") and death > times["arrival"]):
            return None
        return "postload-death", leave
    if abort:
        if t.get("beyond_pilot_control") is not True or abort < times["dispatch"] or (take and abort < take):
            return None
        if not load:
            return "preload-weather", times["dispatch"]
        if leave >= abort or (times.get("arrival") and abort > times["arrival"]):
            return None
        return "postload-weather", leave
    if not leave or not times.get("arrival"):
        return None
    return "loaded", leave


def main():
    p = argparse.ArgumentParser(description=__doc__)
    o = p.add_mutually_exclusive_group(required=True)
    o.add_argument("--record", type=Path)
    o.add_argument("--audit", action="store_true")
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--as-of", required=True)
    p.add_argument("--audience", choices=["reviewer", "public"], default="reviewer")
    a = p.parse_args()
    sources, methods = read_registry()

    def output(status, **facts):
        print(json.dumps(dict(status=status, **facts), indent=2))
        return 3

    ids = ["ambulance-afs-2025", "ambulance-fcso2025"]

    def seen(key):
        notice = sources[key][a.audience + "_by"]
        return notice and notice["date"] <= a.as_of

    if a.audit:
        if not all(map(seen, ids)):
            return output("audit_sources_unavailable")
        n, m = schedule(cached(a.cache, sources[ids[0]])), contractor_table(cached(a.cache, sources[ids[1]]))
        print(
            json.dumps(
                dict(
                    status="publication_comparison",
                    national_rows=len(n),
                    compared_MAC_cells=len(m),
                    conflicts=differences(n, m),
                    individual_claim_matched=False,
                    sources=[dict(id=k, url=sources[k]["url"], sha256=sources[k]["sha256"]) for k in ids],
                ),
                indent=2,
            )
        )
        return 0
    c = json.loads(a.record.read_text())
    service = c["service"]
    selection = select(methods[METHOD], sources, {"service": service}, a.as_of, a.audience)
    if selection["status"] != "sources_selected":
        print(json.dumps(selection, indent=2))
        return 3
    h = timeline(c["timeline"])
    if not h or h[1].date().isoformat() != service or not eligible_record(c, service, a.as_of):
        return output("flight_event_dates_unresolved")
    for k, d in c["timeline"].items():
        if (
            isinstance(d, str)
            and k
            in {
                "dispatch",
                "takeoff_to_pickup",
                "load",
                "loaded_departure",
                "arrival",
                "pronouncement",
                "abort",
            }
            and datetime.fromisoformat(d).date().isoformat() > c["known"]
        ):
            return output("flight_record_precedes_event")
    scenario = h[0]
    q = (date.fromisoformat(service).month - 1) // 3 + 1
    z = c["pickup_zip5"]
    if not re.fullmatch(r"\d{5}", z) or c["hcpcs"] not in CODES:
        return output("aircraft_or_pickup_unresolved")
    if q == 3:
        geo = c.get("corrected_MAC_pickup")
        if (
            not eligible_record(geo, "2025-07-29", a.as_of)
            or geo.get("quarter") != "20253"
            or geo.get("zip5") != z
            or geo.get("source_kind") != "MAC-corrected-ambulance-ZIP5"
            or geo.get("region") not in set(REGION.values())
        ):
            return output("July_corrected_pickup_record_required")
        carrier, locality, region = [geo[k] for k in ["carrier", "locality", "region"]]
        geo_record = geo["known"] + "/" + geo["id"]
        basis = "dated-corrected-MAC"
    else:
        key = f"ambulance-zip5-q{q}-2025"
        s = sources[key]
        r = zip_rows(cached(a.cache, s), q).get(z)
        if not r or not r["routing"]:
            return output("pickup_mapping_unresolved")
        _, carrier, locality, region = r["routing"]
        geo = r | dict(source=key, zip5=z, sha256=s["sha256"])
        geo_record = s[a.audience + "_by"]["date"] + "/" + key
        basis = "published-ZIP5"
    national = schedule(cached(a.cache, sources[ids[0]]))
    code = c["hcpcs"]
    base = national.get((carrier, locality, code))
    mile = national.get((carrier, locality, CODES[code]))
    if base is None or mile is None:
        return output("air_fee_row_unresolved")
    base_only = scenario == "posttakeoff-preload-death"
    no_service = scenario in {"preflight-death-with-notice", "preload-weather"}
    category = "urban" if region == "urban" or base_only else "rural"
    if (carrier, locality) in FCSO and not no_service:
        if not seen(ids[1]):
            return output("MAC_rate_unavailable")
        mac = contractor_table(cached(a.cache, sources[ids[1]]))
        needed = {code} if base_only else {code, CODES[code]}
        conflicts = [
            r
            for r in differences(national, mac)
            if (r["carrier"], r["locality"], r["region"]) == (carrier, locality, category)
            and r["code"] in needed
        ]
        if conflicts:
            return output("conflicting_CMS_and_MAC_fee", pickup=geo, conflicts=conflicts)
    necessary = c["medical_basis"]
    if (
        necessary in ("ground-inaccessible", "ground-delay-endangers-patient")
        and c.get("immediate_air_transport_required") is True
    ):
        necessity = "air-required"
    else:
        necessity = "ground-sufficient" if necessary == "ground-sufficient" else "unknown"
    if c.get("transfer_from_hospital") is True and c.get("sending_hospital_cannot_treat") is not True:
        necessity = "unknown"
    checks = [
        "assigned_FFS_primary",
        "separate_Part_B_payment",
        "local_event_dates_verified",
        "crew_and_aircraft_qualified",
        "service_and_passenger_count_verified",
        "other_payment_edits_resolved",
    ]
    if c["passengers"] > 1:
        checks.append("common_destination")
    if base_only:
        checks.append("MAC_no_load_locality_verified")
    if not base_only and not no_service:
        checks += ["actual_loaded_statute_miles_verified", "nearest_appropriate_limit_verified"]
    facts = dict(
        claim_record=c["known"] + "/" + c["id"],
        pickup_record=geo_record,
        geography=basis,
        quarter=q,
        hcpcs=code,
        mileage_code=c["mileage_code"],
        scenario=scenario,
        necessity=necessity,
        hospital=c["intended_destination"],
        QL=c["QL"],
        region=region,
        beneficiary=c["beneficiary"],
        evidence="verified-flight" if all(c.get(k) is True for k in checks) else "unknown",
        passengers=c["passengers"],
        loaded_thousandths=c["loaded_thousandths"],
        approved_thousandths=c["approved_thousandths"],
        urban_base_cents=base["urban"],
        rural_base_cents=base["rural"],
        urban_mile_cents=mile["urban"],
        rural_mile_cents=mile["rural"],
        base_charge_cents=c["base_charge_cents"],
        mileage_charge_cents=c["mileage_charge_cents"],
        remaining_deductible_cents=c["remaining_deductible_cents"],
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
    r = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
    l = json.loads(r["calculations"][0]["lean_output"])
    print(
        json.dumps(
            selection
            | dict(
                pickup=geo,
                base_row=base,
                mileage_row=mile,
                calculation=l,
                model_and_registry_sha256=r["model_and_registry_sha256"],
            ),
            indent=2,
        )
    )
    return 0 if l.get("allowed_cents") is not None else 3


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError, OSError, ValueError, TypeError, subprocess.CalledProcessError) as e:
        raise SystemExit(f"Air ambulance review failed: {e}")
