"""Price a single FY 2025 hospice day using the wage index at the established claim location."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import BadZipFile

from payment_review import ROOT, read_registry, select
from published_fee import verified_member

METHOD = "medicare-hospice-day-fy2025"
WAGES = "hospice-fy25-county-wages"
NATIONAL = "508-Version-FY-2025-Hospice-Wage-Index.csv"
CONNECTICUT = "508-Version-CT-Counties.csv"


def county_rate(lines, fips, member):
    """Collect all publisher rows for the current county/planning region, preserving provenance."""
    ct = member == CONNECTICUT
    fips_col, area_col, rate_col = (4, 6, 8) if ct else (0, 5, 7)
    rows = []
    values = set()
    for number, raw in enumerate(lines, 1):
        fields = next(csv.reader([raw.decode("utf-8-sig")], strict=True))
        if number == 1:
            expected = "Final FY 2025 FIPS" if ct else "FIPS County Code"
            if fields[fips_col] != expected or "5% Cap" not in fields[rate_col]:
                raise ValueError("Unexpected FY 2025 CMS hospice wage columns.")
            continue
        if len(fields) <= rate_col or fields[fips_col] != fips:
            continue
        if fields[fips_col + 1].strip() == "STATEWIDE":
            continue
        area, wage = fields[area_col].strip(), fields[rate_col].strip()
        if not re.fullmatch(r"[0-9]{5}", area) or not re.fullmatch(r"[0-9]+\.[0-9]{4}", wage):
            raise ValueError("Unexpected final area code or wage index in the matching CMS row.")
        values.add((area, int(wage.replace(".", ""))))
        rows.append({"line": number, "sha256_with_line_ending": hashlib.sha256(raw).hexdigest()})
    if len(values) != 1:
        return {"status": "unresolved", "reason": "No unique final area and index for this FY 2025 county."}
    area, wage = values.pop()
    if not wage:
        return {"status": "unresolved", "reason": "CMS row lacks a positive final geographic index."}
    return {"status": "matched", "county_fips": fips, "final_area_or_transition_code": area,
            "wage_10000": wage, "member": member, "rows": rows}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, required=True)
    for name in ("service", "as-of", "county", "facts-record"):
        cli.add_argument("--" + name, required=True)
    cli.add_argument("--audience", choices=("reviewer", "public"), default="reviewer")
    cli.add_argument("--level", choices=("routine", "continuous", "respite", "general-inpatient"), required=True)
    cli.add_argument("--location", choices=("residence", "inpatient-facility", "multiple-or-unknown"), required=True)
    cli.add_argument("--quality", choices=("submitted", "reduced", "unknown"), required=True)
    for name in ("stay-day", "quarter-units", "nursing-units", "respite-day", "rn-units", "social-worker-units"):
        cli.add_argument("--" + name, help="Nonnegative integer or unknown.")
    cli.add_argument("--days-to-death", default="unknown")
    cli.add_argument("--ordinary-facts", choices=("yes", "other", "unknown"), required=True)
    a = cli.parse_args()
    if not re.fullmatch(r"[0-9]{5}", a.county):
        cli.error("--county requires a five-digit FY 2025 FIPS code.")
    sources, methods = read_registry()
    packet = select(methods[METHOD], sources, {"service": a.service}, a.as_of, a.audience)
    if packet["status"] != "sources_selected":
        print(json.dumps(packet, indent=2))
        return 3
    expected = "residence" if a.level in ("routine", "continuous") else "inpatient-facility"
    if a.location != expected:
        packet.update(calculation_status="unresolved", reason="A single confirmed claim location of type " + expected + " is required.")
        print(json.dumps(packet, indent=2))
        return 3
    digest = sources[WAGES]["sha256"]
    member = CONNECTICUT if a.county.startswith("09") else NATIONAL
    with verified_member(a.cache / digest, digest, member) as data:
        hit = county_rate(data, a.county, member)
    hit.update(archive_sha256=digest, location=a.location)
    if hit["status"] != "matched":
        packet.update(calculation_status="unresolved", official_wage=hit)
        print(json.dumps(packet, indent=2))
        return 3
    facts = vars(a) | {"wage_10000": hit["wage_10000"]}
    needed = {"routine": {"stay_day", "rn_units", "social_worker_units"},
              "continuous": {"quarter_units", "nursing_units"},
              "respite": {"respite_day"}, "general-inpatient": set()}[a.level]
    for key in ("stay_day", "quarter_units", "nursing_units", "respite_day", "rn_units", "social_worker_units"):
        if facts[key] is None:
            facts[key] = "unknown" if key in needed else "0"
    cmd = [sys.executable, str(ROOT / "scripts/payment_review.py"), "calculate", METHOD,
           "--event", "service=" + a.service, "--as-of", a.as_of, "--audience", a.audience]
    for key in methods[METHOD]["inputs"]:
        cmd.extend(["--input", f"{key}={facts[key]}"])
    result = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
    result["official_wage"] = hit
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, ValueError, BadZipFile, subprocess.CalledProcessError) as exc:
        sys.exit(f"Hospice pricing failed: {exc}")
