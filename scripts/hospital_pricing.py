"""Look up FY 2025 IPPS hospital and DRG factors and run the reviewed operating calculation."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import BadZipFile, ZipFile

from payment_review import ROOT, read_registry, select
from published_fee import verified_member

METHOD = "medicare-ipps-table-pricing-fy2025"
WEIGHTS = "cms-ipps-fy25-corrected-weights"
WAGES = "cms-ipps-fy25-ifc-wages"
WEIGHT_MEMBER = "FY2025 IPPS Correction Notice Table 5.txt"
INNER = "CMS-1808-IFC Tables 2, 3, 4A, 4B.zip"
WAGE_MEMBER = "CMS-1808-IFC Tables 2.txt"
# This branch uses the national Table 1A/B rate with no nonlabor COLA or state model.
EXCLUDED_FIPS = {"02", "15", "24", "72"}


def unresolved(reason):
    return {"status": "unresolved", "reason": reason}


def matching_row(lines, key):
    """Published data records occupy one physical line, including their leading zeroes."""
    prefix = key.encode("ascii") + b"\t"
    hit = None
    for number, raw in enumerate(lines, 1):
        if not raw.startswith(prefix):
            continue
        if hit is not None:
            return None, unresolved("Multiple source rows have this exact key.")
        values = next(csv.reader([raw.decode("cp1252")], delimiter="\t", strict=True))
        hit = (values, {"status": "matched", "key": key, "one_based_line": number,
                        "row_sha256_with_line_ending": hashlib.sha256(raw).hexdigest()})
    return hit if hit else (None, unresolved("This key is absent from the reviewed member."))


def fixed_amount(text, places):
    if not re.fullmatch(r"[0-9]+\.[0-9]{" + str(places) + "}", text):
        raise ValueError(f"Expected a CMS source number with {places} decimal places.")
    return int(text.replace(".", ""))


def weight_row(lines, drg):
    if not re.fullmatch(r"[0-9]{3}", drg):
        raise ValueError("Use the three-digit assigned MS-DRG including leading zeros.")
    fields, found = matching_row(lines, drg)
    if fields is None:
        return found
    if len(fields) != 10 or fields[1] not in ("Yes", "No") or fields[2] not in ("Yes", "No"):
        raise ValueError("Unexpected corrected Table 5 record.")
    if not fields[7] or not fields[8]:
        return found | unresolved("The corrected Table 5 row has no payable weight or geometric mean LOS.")
    return found | {"weight_10000": fixed_amount(fields[7], 4),
                    "geometric_los_10": fixed_amount(fields[8], 1),
                    "postacute_drg": fields[1].lower(), "special_pay_drg": fields[2].lower()}


def wage_row(lines, ccn):
    if not re.fullmatch(r"[A-Z0-9]{6}", ccn):
        raise ValueError("Use the exact six-character hospital or campus CCN including leading zeros.")
    fields, found = matching_row(lines, ccn)
    if fields is None:
        return found
    if len(fields) != 22 or not re.fullmatch(r"[0-9]{5}", fields[18]):
        raise ValueError("Unexpected IFC Table 2 record.")
    found.update(wage_10000=fixed_amount(fields[5], 4), fips_county=fields[18],
                 exception_wage_10000=fixed_amount(fields[6], 4) if fields[6] else 0)
    if fields[18][:2] in EXCLUDED_FIPS:
        found.update(unresolved("Hospital geography requires a different review (AK, HI, MD or PR)."))
    return found


def official_rows(cache, sources, drg, ccn):
    w = sources[WEIGHTS]["sha256"]
    with verified_member(cache / w, w, WEIGHT_MEMBER) as lines:
        weight = weight_row(lines, drg)
    weight.update(source=WEIGHTS, archive_sha256=w, member=WEIGHT_MEMBER)
    h = sources[WAGES]["sha256"]
    with verified_member(cache / h, h, INNER) as inner_file:
        inner = inner_file.read()
    with ZipFile(io.BytesIO(inner)) as z:
        if z.namelist().count(WAGE_MEMBER) != 1:
            raise ValueError("Expected one interim final Table 2 text member.")
        with z.open(WAGE_MEMBER) as lines:
            hospital = wage_row(lines, ccn)
    hospital.update(source=WAGES, archive_sha256=h, inner_member=INNER,
                    inner_sha256=hashlib.sha256(inner).hexdigest(), member=WAGE_MEMBER)
    return weight, hospital


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    for key in ("discharge", "as-of", "ccn", "drg"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--audience", choices=("public", "reviewer"), default="reviewer")
    parser.add_argument("--update", choices=("quality-ehr", "quality-only", "ehr-only", "neither", "unknown"),
                        required=True, help="Reviewed quality-data and meaningful-EHR designations")
    parser.add_argument("--disposition", choices=("ordinary", "acute", "postacute", "unknown"),
                        required=True, help="Documented §412.4 classification; postacute means a (c) destination")
    parser.add_argument("--stay-days", type=int, required=True, help="Documented count of payable stay days")
    parser.add_argument("--standard-case", choices=("yes", "no", "unknown"), required=True,
                        help="Documented covered standard national IPPS stay and ordinary unmodified DRG weight")
    args = parser.parse_args()
    if args.stay_days < 0:
        parser.error("Stay days must be nonnegative.")
    sources, methods = read_registry()
    review = select(methods[METHOD], sources, {"discharge": args.discharge}, args.as_of, args.audience)
    if review["status"] != "sources_selected":
        print(json.dumps(review, indent=2))
        return 3
    weight, hospital = official_rows(args.cache, sources, args.drg, args.ccn)
    provenance = {"official_drg_row": weight, "official_hospital_row": hospital,
                  "lookup_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    if weight["status"] != "matched" or hospital["status"] != "matched":
        print(json.dumps(review | provenance | {"calculation_status": "unresolved"}, indent=2))
        return 3

    facts = {"ms_drg": args.drg, **{k:weight[k] for k in ("weight_10000", "geometric_los_10",
                                                           "postacute_drg", "special_pay_drg")},
             "wage_10000": hospital["wage_10000"], "exception_wage_10000": hospital["exception_wage_10000"],
             "disposition": args.disposition, "update": args.update, "stay_days": args.stay_days,
             "standard_case": args.standard_case}
    cmd = [sys.executable, str(ROOT / "scripts/payment_review.py"), "calculate", METHOD, "--event",
           f"discharge={args.discharge}", "--as-of", args.as_of, "--audience", args.audience]
    for name, value in facts.items():
        cmd.extend(["--input", f"{name}={value}"])
    run = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, text=True, check=True)
    result = json.loads(run.stdout)
    components = json.loads(result["calculations"][0]["lean_output"])
    result.update(provenance, operating_components=components, calculation_status=components["status"])
    print(json.dumps(result, indent=2))
    return 0 if components["status"] == "calculated" else 3


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, BadZipFile, csv.Error, subprocess.CalledProcessError) as exc:
        sys.exit(f"Hospital operating review failed: {exc}")
