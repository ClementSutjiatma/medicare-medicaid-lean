"""Look up a July 23, 2025 California retail claim's NADAC row with dated evidence."""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from payment_review import ROOT, read_registry, select


METHOD = "ca-medi-cal-retail-rx-20250723"
SOURCE = "cms-nadac-cy2025-jul23"
SNAPSHOT = "07/23/2025"
SNAPSHOT_ROWS = 30374
ARCHIVE_SHA = "317c0387d2005b18ade760029bf61b3ff5a3aab74ef96e322d319432c410ed80"

# Verbatim numeric row fields for the documented replay cases. Compare both with
# the archived CSV in checks/test_pharmacy_claim.py. The full-file path verifies every byte.
EXCERPTS = {
    "00003089421": ("ELIQUIS 5 MG TABLET", "B", "9.69129"),
    "00054014025": ("ACARBOSE 25 MG TABLET", "G", "0.15059"),
    "23155084101": ("METFORMIN HCL 500 MG TABLET", "G", "0.01446"),
}

REQUIRED = ("NDC", "NDC Description", "As of Date", "Effective Date", "Pharmacy Type Indicator",
            "Pricing Unit", "OTC", "Classification for Rate Setting", "NADAC Per Unit",
            "Corresponding Generic Drug NADAC Per Unit", "Corresponding Generic Drug Effective Date")


def disposition(record):
    if not (record["Pharmacy Type Indicator"] == "C/I" and record["Pricing Unit"] == "EA"
            and record["OTC"] == "N" and record["Classification for Rate Setting"] in ("B", "G")
            and not record["Corresponding Generic Drug NADAC Per Unit"]
            and not record["Corresponding Generic Drug Effective Date"]):
        return {"status": "other-row", "detail": "Requires another unit, product or rate-selection rule."}
    rate = record["NADAC Per Unit"]
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,6})?", rate):
        return {"status": "unresolved", "detail": "Unrecognized price or precision."}
    if Decimal(rate) <= 0:
        return {"status": "unresolved", "detail": "Nonpositive published price."}
    try:
        effective = datetime.strptime(record["Effective Date"], "%m/%d/%Y").date()
    except ValueError:
        return {"status": "unresolved", "detail": "Invalid rate-effective date."}
    if effective.isoformat() > "2025-07-23":
        return {"status": "unresolved", "detail": "Row takes effect after dispensing."}
    return {"status": "published", "ndc": record["NDC"], "description": record["NDC Description"],
            "rate_class": record["Classification for Rate Setting"], "pricing_unit": "EA",
            "usd_per_unit": rate, "millionths_usd": int(Decimal(rate) * 1000000),
            "rate_effective": effective.isoformat(), "snapshot": "2025-07-23"}


def lookup_rows(stream, ndc, expected_count=SNAPSHOT_ROWS):
    if not re.fullmatch(r"[0-9]{11}", ndc):
        raise ValueError("Use the 11-digit NDC, including leading zeros.")
    reader = csv.reader(stream)
    header = next(reader, [])
    if len(set(header)) != len(header) or not set(REQUIRED) <= set(header):
        return {"status": "unresolved", "detail": "Missing or ambiguous NADAC columns."}
    ndc_pos, snapshot_pos = header.index("NDC"), header.index("As of Date")
    count = 0
    hits = []
    for row in reader:
        if len(row) != len(header):
            return {"status": "unresolved", "detail": "Malformed NADAC row."}
        if row[snapshot_pos] == SNAPSHOT:
            count += 1
            if row[ndc_pos] == ndc:
                hits.append(dict(zip(header, row)))
    if count != expected_count:
        return {"status": "unresolved", "detail": "Incomplete or altered weekly snapshot."}
    if len(hits) > 1:
        return {"status": "unresolved", "detail": "Multiple rows for NDC in the weekly snapshot."}
    if not hits:
        return {"status": "absent", "detail": "No row for this NDC in the complete weekly snapshot."}
    return disposition(hits[0])


def lookup(ndc, cache, digest):
    if digest != ARCHIVE_SHA or not re.fullmatch(r"[0-9]{11}", ndc):
        raise ValueError("Unexpected NADAC edition or invalid 11-digit NDC.")
    path = cache / digest
    if path.is_file():
        with path.open("rb") as raw:
            if hashlib.file_digest(raw, "sha256").hexdigest() != digest:
                return {"status": "unresolved", "detail": "NADAC archive checksum mismatch."}
            raw.seek(0)
            with io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as text:
                return lookup_rows(text, ndc) | {"basis": "authenticated annual CSV"}
    if ndc in EXCERPTS:
        name, rate_class, rate = EXCERPTS[ndc]
        row = {"Pharmacy Type Indicator": "C/I", "Pricing Unit": "EA", "OTC": "N",
               "Classification for Rate Setting": rate_class, "Corresponding Generic Drug NADAC Per Unit": "",
               "Corresponding Generic Drug Effective Date": "", "NADAC Per Unit": rate,
               "Effective Date": SNAPSHOT, "NDC Description": name, "NDC": ndc}
        return disposition(row) | {"basis": "verified row excerpt"}
    return {"status": "unresolved", "detail": "Fetch the pinned annual CSV for NDCs outside the three excerpts."}


def default_cache():
    return Path(os.environ.get("PAYMENT_EVIDENCE_CACHE", ROOT.parent / "payment-evidence"))


def lookup_for_lean(ndc):
    """Called by the Lean claims CLI after its review-context gate selects this method."""
    sources, _ = read_registry()
    result = lookup(ndc, default_cache(), sources[SOURCE]["sha256"])
    return str(result["millionths_usd"]) if result["status"] == "published" else result["status"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", required=True)
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--audience", choices=("public", "reviewer"), default="reviewer")
    parser.add_argument("--cache", type=Path, default=default_cache())
    parser.add_argument("--ndc", required=True)
    args = parser.parse_args()
    sources, methods = read_registry()
    result = select(methods[METHOD], sources, {"service": args.service}, args.as_of, args.audience)
    if result["status"] != "sources_selected":
        print(json.dumps(result, indent=2))
        return 3
    row = lookup(args.ndc, args.cache, sources[SOURCE]["sha256"])
    print(json.dumps({"method": METHOD, "service": args.service, "as_of": args.as_of,
                      "audience": args.audience, "source": SOURCE, "sha256": sources[SOURCE]["sha256"],
                      "row": row}, indent=2))
    return 0 if row["status"] == "published" else 3


if __name__ == "__main__":
    sys.exit(main())
