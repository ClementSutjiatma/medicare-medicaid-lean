"""Price one independently covered clinical diagnostic laboratory test on its CMS quarterly release."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile
from payment_review import ROOT, civil_day, read_registry, select

METHOD = "medicare-national-clfs"

# CMS annual CLFS instructions CR 13467 and CR 13889 distinguish these
# services from the ordinary national diagnostic test calculation.
COLLECTION_CODES = {"36415", "G0471", "P9612", "P9615"}
TRAVEL_CODES = {"P9603", "P9604"}
PAP_MINIMUM_CODES = {
    "88142", "88143", "88147", "88148", "88150", "88152", "88153", "88164", "88165",
    "88166", "88167", "88174", "88175", "G0123", "G0143", "G0144", "G0145", "G0147",
    "G0148", "Q0111", "Q0115", "P3000",
}


def separate_method(code):
    if code in COLLECTION_CODES:
        return "medicare-clfs-specimen-collection", "Specimen collection requires encounter, setting and technician evidence."
    if code in TRAVEL_CODES:
        return "medicare-clfs-specimen-travel", "Specimen collection travel requires the paid collection, trip and beneficiary counts."
    if code in PAP_MINIMUM_CODES:
        return "medicare-clfs-pap-minimum", "Pap pricing requires the independently established local fee and national limitation."
    return None


def lookup(stream, code, modifier, service):
    reader = csv.reader(stream)
    for header in reader:
        if (header[:5] == ["YEAR", "HCPCS", "MOD", "EFF_DATE", "INDICATOR"]
                and header[5:6] in (["RATE"], ["RATE2024"])):
            break
    else:
        raise ValueError("The quarterly file has no recognized CLFS schema.")
    match = None
    for row in reader:
        if len(row) < 6 or row[1].strip() != code or row[2].strip() != modifier:
            continue
        if match is not None:
            return {"status":"unresolved","reason":"Duplicate code and modifier."}
        year, hcpcs, mod, effective, indicator, fee = [x.strip() for x in row[:6]]
        if not re.fullmatch(r"[0-9]{8}", effective):
            raise ValueError("Invalid CMS row effective date.")
        start = civil_day(f"{effective[:4]}-{effective[4:6]}-{effective[6:]}")
        match = dict(row=reader.line_num, code=hcpcs, modifier=mod, schedule_indicator=indicator,
                     effective=start.isoformat(), status="unresolved")
        if year != str(service.year) or start > service:
            match["reason"] = "Rate is outside the service year or not yet effective."
        elif indicator != "N":
            match["reason"] = "Local or unrecognized price indicator."
        elif not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", fee):
            match["reason"] = "A positive national price is required."
        else:
            dollars, _, fractional = fee.partition(".")
            cents = int(dollars) * 100 + int(fractional.ljust(2, "0"))
            if cents:
                match.update(status="matched", fee_cents=cents)
            else:
                match["reason"] = "A positive national price is required."
    special = separate_method(code)
    if match is None:
        match = {"status": "unresolved", "reason": "Code and modifier absent from the selected release."}
    if special:
        next_method, explanation = special
        match["separate_method"] = next_method
        if match["status"] == "matched":
            match["published_fee_cents"] = match.pop("fee_cents")
            match.update(status="unresolved", reason=explanation)
        elif "row" not in match:
            match["reason"] = explanation
    return match


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, required=True)
    for key in ("service", "as-of", "code"):
        cli.add_argument("--" + key, required=True)
    cli.add_argument("--modifier", choices=("none", "QW"), default="none")
    cli.add_argument("--charge-cents", type=int, required=True)
    cli.add_argument("--standard-line", choices=("yes", "other", "unknown"), required=True)
    cli.add_argument("--audience", choices=("reviewer", "public"), default="reviewer")
    args = cli.parse_args()
    if args.charge_cents < 0 or not re.fullmatch(r"[A-Z0-9]{5}", args.code):
        cli.error("Expected a five-character code and nonnegative charge.")
    sources, methods = read_registry()
    method = methods[METHOD]
    packet = select(method, sources, {"service": args.service}, args.as_of, args.audience)
    if packet["status"] != "sources_selected":
        print(json.dumps(packet, indent=2))
        return 3

    editions = next(s["editions"] for s in method["source_series"] if s["name"] == "fee_release")
    release, = (s for s in packet["basis"] if s["id"] in editions)
    digest = release["sha256"]
    with (args.cache / digest).open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != digest:
            raise ValueError("The cached CLFS release differs from its registered digest.")
        source.seek(0)
        with ZipFile(source) as archive:
            files = [n for n in archive.namelist() if n.lower().endswith(".csv") and not n.startswith("__MACOSX/")]
            if len(files) != 1:
                raise ValueError("Expected exactly one CMS rate CSV.")
            member = files[0]
            with archive.open(member) as binary, io.TextIOWrapper(binary, encoding="cp1252", newline="") as stream:
                modifier = "" if args.modifier == "none" else args.modifier
                row = lookup(stream, args.code, modifier, civil_day(args.service))
    row.update(member=member, archive_sha256=digest)
    if row["status"] != "matched":
        packet.update(calculation_status="unresolved", official_row=row)
        print(json.dumps(packet, indent=2))
        return 3

    command = [sys.executable, str(ROOT / "scripts/payment_review.py"), "calculate", METHOD,
               "--event", f"service={args.service}", "--as-of", args.as_of, "--audience", args.audience,
               "--input", f"fee_cents={row['fee_cents']}", "--input", f"charge_cents={args.charge_cents}",
               "--input", f"standard_line={args.standard_line}"]
    result = json.loads(subprocess.check_output(command, cwd=ROOT, text=True))
    result.update(official_row=row, lookup_script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(f"CLFS review failed: {error}")
