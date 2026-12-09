"""Price a scoped CY 2025 dialysis treatment using its hashed CMS facility wage row."""
import argparse
import csv
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, localcontext
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

from payment_review import ROOT, read_registry, select

METHOD = "medicare-esrd-pps-2025"
FACILITY_SOURCE = "dialysis-facility-addendum-b-2025"
MEMBER = "Addendum B - ESRD Impacts.txt"
WAGE = "Final 2025 Wage Index, Capped"


def body_size(height_cm, weight_kg):
    """Use the reported centimeters and kilograms, preserving CMS's BMI truncation."""
    for value in (height_cm, weight_kg):
        if not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,2})?", value):
            raise ValueError("Height and weight require a positive decimal, up to two places.")
    with localcontext() as ctx:
        ctx.prec = 50
        height, weight = Decimal(height_cm), Decimal(weight_kg)
        if not 0 < height <= 300 or not 0 < weight <= 500:
            raise ValueError("Height or weight outside the reviewed CMS Pricer range.")
        # Pricer divides by squared centimeters to five decimal places before
        # converting to conventional BMI. This produces exact tenths.
        bmi = (weight / height**2).quantize(Decimal("0.00001"), rounding=ROUND_DOWN) * 10000
        if not 0 < bmi <= Decimal("999.9999"):
            raise ValueError("BMI outside the reviewed CMS Pricer range.")
        bsa = (Decimal(".007184") * height ** Decimal(".725") * weight ** Decimal(".425")
               ).quantize(Decimal(".0001"), rounding=ROUND_HALF_UP)
        exponent = (bsa - Decimal("1.90")) / Decimal(".1")
        factor = (Decimal("1.032") ** exponent).quantize(Decimal(".0001"), rounding=ROUND_HALF_UP)
        return {"bsa_m2": str(bsa), "bsa_factor_10000": int(factor * 10000), "bmi_tenths": int(bmi * 10)}


def facility(stream, ccn):
    reader = csv.reader(stream, delimiter="\t")
    for header in reader:
        if "Provider ID" in header and WAGE in header and "State" in header:
            break
    else:
        raise ValueError("Missing CMS facility wage columns.")
    ci, wi, si = (header.index(x) for x in ("Provider ID", WAGE, "State"))
    record = None
    for row in reader:
        if len(row) <= max(ci, wi, si) or row[ci].strip() != ccn:
            continue
        if record:
            return {"status": "unresolved", "reason": "Duplicate facility ID in the source."}
        wage = row[wi].strip()
        record = {"ccn": ccn, "record_end_line": reader.line_num, "state": row[si].strip(),
                  "published_wage_index": wage}
        if not re.fullmatch(r"[0-9]+\.[0-9]{4}", wage) or Decimal(wage) < Decimal(".6000"):
            record.update(status="unresolved", reason="Missing or invalid final capped facility wage.")
        else:
            record.update(status="matched", wage_10000=int(Decimal(wage) * 10000))
    return record or {"status": "unresolved", "reason": "No facility in CMS's reviewed file."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    for k in ("service", "as-of", "ccn", "height-cm", "weight-kg", "age"):
        parser.add_argument("--" + k, required=True)
    parser.add_argument("--audience", choices=("public", "reviewer"), default="reviewer")
    parser.add_argument("--eligibility", choices=("standard", "exception", "unknown"), required=True)
    parser.add_argument("--onset", choices=("maintenance", "first120", "unknown"), required=True)
    parser.add_argument("--comorbidity", choices=("none", "gi-bleed", "pericarditis", "myelodysplasia",
                                                 "sickle-cell", "unknown"), required=True)
    parser.add_argument("--volume", choices=("ordinary", "under3000", "3000-3999", "unknown"), required=True)
    parser.add_argument("--area", choices=("urban", "rural", "rural-phaseout", "unknown"), required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]{6}", args.ccn):
        parser.error("Supply the six-character CMS facility number with leading zeros.")
    sources, methods = read_registry()
    packet = select(methods[METHOD], sources, {"service": args.service}, args.as_of, args.audience)
    if packet["status"] != "sources_selected":
        print(json.dumps(packet, indent=2))
        return 3
    src = next(s for s in packet["basis"] if s["id"] == FACILITY_SOURCE)
    with (args.cache / src["sha256"]).open("rb") as raw:
        if hashlib.file_digest(raw, "sha256").hexdigest() != src["sha256"]:
            raise ValueError("Cached facility file differs from the registered edition.")
        raw.seek(0)
        with ZipFile(raw) as archive, archive.open(MEMBER) as handle:
            with io.TextIOWrapper(handle, encoding="cp1252", newline="") as stream:
                row = facility(stream, args.ccn)
    row.update(member=MEMBER, sha256=src["sha256"])
    if row["status"] != "matched":
        packet.update(calculation_status="unresolved", official_facility_row=row)
        print(json.dumps(packet, indent=2))
        return 3
    if args.height_cm == "unknown" or args.weight_kg == "unknown":
        size = {"bsa_factor_10000": "unknown", "bmi_tenths": "unknown"}
    else:
        size = body_size(args.height_cm, args.weight_kg)
    facts = {"wage_10000": row["wage_10000"], "bsa_factor_10000": size["bsa_factor_10000"],
             "bmi_tenths": size["bmi_tenths"]}
    for name in ("eligibility", "age", "onset", "comorbidity", "volume", "area"):
        facts[name] = getattr(args, name)
    cmd = [sys.executable, str(ROOT / "scripts/payment_review.py"), "calculate", METHOD, "--event",
           f"service={args.service}", "--as-of", args.as_of, "--audience", args.audience]
    for name, value in facts.items():
        cmd.extend(["--input", f"{name}={value}"])
    result = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
    result.update(official_facility_row=row, body_size=size,
                  lookup_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Dialysis source review failed: {error}")
