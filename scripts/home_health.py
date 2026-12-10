"""Price a CY 2025 home health period using its assigned HIPPS and end-of-period site FIPS."""
import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from payment_review import ROOT, civil_day, read_registry, review_claim_record, select
from home_health_factors import METHOD as VALUE, PDC, PSF, verified_rows

METHOD = "medicare-home-health-pdgm-2025"
OUTLIER = "medicare-home-health-outlier-2025"
WEIGHTS = "hh-pdgm-weights-2025"
WAGES = "hh-wage-2025"
GROUP_MEMBER = "508 VERSION CY 2025 FINAL CASE-MIX WEIGHTS AND LUPA THRESHOLDS.csv"
COUNTY_MEMBER = "508_version_Final_CY2025_HH_wageindex.csv"
CT_MEMBER = "508_version_CT_Counties.csv"


def records(archive, member):
    with archive.open(member) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            yield reader.line_num, {k: v.strip() for k, v in row.items()}


def four_places(value):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,4})?", value):
        return None
    integral, _, fraction = value.partition(".")
    scaled = int(integral) * 10000 + int(fraction.ljust(4, "0"))
    return scaled if scaled > 0 else None


def group(archive, hipps):
    rows = [(line, row) for line, row in records(archive, GROUP_MEMBER) if row["HIPPS"] == hipps]
    if len(rows) != 1:
        return {"status": "unresolved", "reason": "Expected one exact HIPPS match.", "hipps": hipps}
    line, row = rows[0]
    w = four_places(row["Recalibrated Weight for 2025"])
    threshold = row["LUPA Visit Threshold (LUPAs have fewer visits than the threshold)"]
    if w is None or threshold not in {"2", "3", "4", "5"}:
        return {"status": "unresolved", "reason": "Missing or invalid paired weight/threshold."}
    return {"status": "matched", "hipps": hipps, "member": GROUP_MEMBER, "record_end_line": line,
            "weight_10000": w, "lupa_threshold": int(threshold), "clinical_group": row["Clinical Group and Functional Level"],
            "admission_source_timing": row["Admission Source and Timing"]}


def county(archive, fips):
    if fips.startswith("09"):
        member, key, code_key = CT_MEMBER, "Final CY 2025 FIPS", "Final CY 2025 CBSA/ Transition Code"
    else:
        member, key, code_key = COUNTY_MEMBER, "FIPS Code", "Final CY 2025 CBSA / Transition Code"
    # Multiple crosswalk rows can name the same new CT planning region. The national file also
    # duplicates one LA row. Preserve citations to every match and require the final values to agree.
    matches = [(line, row[code_key], row["CY 2025 Wage Index with 5% Cap"])
               for line, row in records(archive, member) if row[key] == fips]
    values = {(code, wage) for _, code, wage in matches}
    if len(values) != 1:
        return {"status": "unresolved", "fips": fips, "reason": "Missing or ambiguous end-of-period county wage."}
    code, wage = values.pop()
    scaled = four_places(wage)
    if not re.fullmatch(r"[0-9]{5}", code) or scaled is None:
        return {"status": "unresolved", "fips": fips, "reason": "County lacks an established final rate or area code."}
    return {"status": "matched", "fips": fips, "member": member, "record_end_lines": [m[0] for m in matches],
            "area_or_transition_code": code, "final_capped_wage": wage, "wage_10000": scaled}


def verified_lookup(cache, source, lookup, key):
    digest = source["sha256"]
    with (cache / digest).open("rb") as raw:
        if hashlib.file_digest(raw, "sha256").hexdigest() != digest:
            raise ValueError("Cached rate file differs from the registered edition.")
        raw.seek(0)
        with ZipFile(raw) as archive:
            return lookup(archive, key) | {"source": source["id"], "sha256": digest}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--method", choices=[METHOD, OUTLIER, VALUE], default=METHOD)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--audience", choices=["reviewer", "public"], default="reviewer")
    for key in ("period-start", "period-end", "as-of", "hipps", "fips", "eligibility", "quality",
                "first-visit", "period-class", "span-days"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--initial-certification", type=Path, help="Dated face-to-face record for an initial period starting on the start-of-care date.")
    parser.add_argument("--ccn", help="Six-digit agency CCN, required for the HHVBP method.")
    for key in ("visits", "visit-lines", "claim-record", "agency-record", "prior-payments", "prior-outliers"):
        parser.add_argument("--" + key)
    args = parser.parse_args(argv)
    extras = ("visit_lines", "claim_record", "agency_record", "prior_payments", "prior_outliers")
    if args.method == VALUE:
        if not re.fullmatch(r"[0-9]{6}", args.ccn or ""):
            parser.error("For HHVBP supply the six-digit agency CCN.")
    elif args.ccn is not None:
        parser.error("--ccn applies to the HHVBP method.")
    if args.method in {OUTLIER, VALUE}:
        if args.visits is not None or any(getattr(args, k) is None for k in extras):
            parser.error("For outliers supply visit lines, claim and agency records and both prior totals. "
                         "Use unknown for missing evidence. Each line already represents one visit.")
    elif args.visits is None or any(getattr(args, k) is not None for k in extras
                                   if k != "claim_record" or args.initial_certification is None):
        parser.error("For base payments supply --visits. Use the outlier method for dated visit lines.")
    if not re.fullmatch(r"[0-9A-Z]{5}", args.hipps) or not re.fullmatch(r"[0-9]{5}", args.fips):
        parser.error("Supply the assigned five-character HIPPS and five-digit end-of-period service FIPS.")
    events = {"period_start": args.period_start, "period_end": args.period_end}
    sources, methods = read_registry()
    packet = select(methods[args.method], sources, events, args.as_of, args.audience)
    if packet["status"] != "sources_selected":
        print(json.dumps(packet, indent=2))
        return 3
    supporting = {}
    if args.initial_certification is not None:
        claim = (args.claim_record or "").split("/")
        if len(claim) != 2 or not claim[1].strip() or claim[1] == "unknown" or civil_day(claim[0]) > civil_day(args.as_of):
            print(json.dumps(packet | {"calculation_status": "claim_identity_unresolved"}, indent=2))
            return 3
        encounter = methods["medicare-home-health-initial-encounter-2025"]
        event = {"start_of_care": args.period_start}
        reviewed, decision = review_claim_record(encounter, sources, event, args.as_of, args.audience,
                                                 args.initial_certification, event | {"claim_id": claim[1]})
        supporting["initial_certification_review"] = reviewed
        if decision is None or decision.get("status") != "supported":
            print(json.dumps(packet | supporting | {"calculation_status":"initial_certification_unresolved"}, indent=2))
            return 3
    selected = {s["id"]: s for s in packet["basis"]}
    g = verified_lookup(args.cache, selected[WEIGHTS], group, args.hipps)
    w = verified_lookup(args.cache, selected[WAGES], county, args.fips)
    provenance = supporting | {"official_group_row": g, "official_site_wage_row": w,
                  "lookup_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    if g["status"] != "matched" or w["status"] != "matched":
        print(json.dumps(packet | provenance | {"calculation_status": "unresolved"}, indent=2))
        return 3
    if args.first_visit.startswith("initial-") and g["admission_source_timing"].startswith("Late"):
        print(json.dumps(packet | provenance | {"calculation_status": "unresolved",
                         "reason": "Late period classification conflicts with an initial/only period."}, indent=2))
        return 3
    field_names = ("eligibility", "quality", "first_visit", "period_class", "span_days")
    field_names += extras if args.method in {OUTLIER, VALUE} else ("visits",)
    facts = {k: getattr(args, k) for k in field_names}
    facts.update(weight_10000=g["weight_10000"], lupa_threshold=g["lupa_threshold"], wage_10000=w["wage_10000"])
    if args.method == VALUE:
        factor = verified_rows(args.cache, selected, args.period_end, args.ccn)[args.ccn]
        provenance["official_provider_factor"] = factor
        if factor["status"] != "matched":
            print(json.dumps(packet | provenance | {"calculation_status": "agency_factor_unresolved"}, indent=2))
            return 3
        public = factor["publication"]
        facts.update(claim_ccn=args.ccn, public_ccn=public["ccn"], psf_ccn=args.ccn, adjustment_status=public["status"],
                     public_factor_100000=public["factor_100000"], psf_factor_100000=factor["psf_factor_100000"],
                     performance_year=2023, payment_year=2025,
                     factor_known=max(selected[k]["available_by"]["date"] for k in [PDC, PSF, "hh-value-psf-field30"]))
    command = [sys.executable, str(ROOT / "scripts/payment_review.py"), "calculate", args.method,
               "--as-of", args.as_of, "--audience", args.audience]
    for key, value in events.items():
        command.extend(["--event", f"{key}={value}"])
    for key, value in facts.items():
        command.extend(["--input", f"{key}={value}"])
    result = json.loads(subprocess.check_output(command, cwd=ROOT, text=True))
    print(json.dumps(result | provenance, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, ValueError, OSError, BadZipFile, subprocess.CalledProcessError) as exc:
        sys.exit(f"Home health source review failed: {exc}")
