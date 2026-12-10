"""Review one Q1 2025 on-campus hospital outpatient APC at CMS's confirmed hospital wage index."""
import argparse
from decimal import Decimal
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile, BadZipFile

from hospital_pricing import EXCLUDED_FIPS, matching_row, fixed_amount, unresolved
from payment_review import ROOT, read_registry, select
from published_fee import verified_member

METHOD = "medicare-opps-apc-q1-2025"
A, B = "opps-25q1-add-a", "opps-25q1-add-b"
W = "cms-ipps-fy25-ifc-wages"
AM = "Section 508 version of January 2025 Web Addendum A.12.31.24.csv"
BM = "508 Version of January 2025 Web Addendum B.12.31.24.csv"
INNER = "CMS-1808-Final Rule and CN Tables 2, 3, 4A, 4B.zip"
WM = "CMS-1808-CN Tables 2.txt"


def addendum_row(raw, key):
    """Use the exact row key without exposing descriptions. CSV fields may span physical lines."""
    lines = raw.splitlines(keepends=True)
    reader = csv.reader((line.decode("cp1252") for line in lines), strict=True)
    start, hit = 0, None
    for values in reader:
        end = reader.line_num
        if values and values[0] == key:
            if hit is not None:
                return None, unresolved("Duplicate key in the published addendum.")
            hit = (values, {"status": "matched", "key": key, "first_text_line": start + 1,
                            "last_text_line": end, "raw_row_sha256": hashlib.sha256(b"".join(lines[start:end])).hexdigest()})
        start = end
    return hit if hit is not None else (None, unresolved("Key absent from the published addendum."))


def money(s):
    n = s.strip()
    return Decimal(n.replace("$", "").replace(",", "")) if re.fullmatch(r"\$[0-9,]+\.[0-9]+", n) else None


def supported_row(code, apc):
    """Require the standard separately paid line, positive clinical weight, and minimum copay."""
    si = code[2]
    if si not in ("S", "T", "V"):
        reason = {"N":"packaged", "J1":"comprehensive APC", "J2":"comprehensive APC context",
                  "Q1":"conditional packaging", "Q2":"conditional packaging",
                  "Q3":"composite APC context", "Q4":"conditional laboratory packaging"}
        return unresolved(reason.get(si, "unsupported status or another payment system") + "; review the claim.")
    if apc is None:
        return unresolved("APC is absent from Addendum A.")
    pa, pb = money(apc[4]), money(code[5])
    if not pa or pb != pa or pb * 100 != (pb * 100).to_integral_value():
        return unresolved("Addendum A and B lack a matching positive cent-denominated rate.")
    if not re.fullmatch(r"[0-9]+\.[0-9]+", apc[3]) or Decimal(apc[3]) <= 0:
        return unresolved("Payment is outside the positive-weight clinical APC formula.")
    if code[6].strip() != "." or not money(code[7]) or any(v.strip() for v in code[8:12]):
        return unresolved("Code-specific copayment or special payment provisions require review.")
    # Addendum B is HCPCS-specific. A supplies the APC rate, and B supplies the
    # status of this code (some procedures in the same APC have different S/T flags).
    return {"status": "matched", "national_cents": int(pb * 100), "copay_basis": "minimum"}


def opps_wage(lines, ccn):
    fields, row = matching_row(lines, ccn)
    if fields is None:
        return row
    if len(fields) != 22 or not re.fullmatch(r"[0-9]{5}", fields[18]):
        raise ValueError("Invalid correction notice hospital record.")
    row.update(wage_10000=fixed_amount(fields[6], 4), fips_county=fields[18])
    if fields[18][:2] in EXCLUDED_FIPS:
        row.update(unresolved("This facility is outside the reviewed geographic branch."))
    return row


def lookup(cache, sources, hcpcs, ccn):
    if not re.fullmatch(r"[A-Z0-9]{5}", hcpcs) or not re.fullmatch(r"[A-Z0-9]{6}", ccn):
        raise ValueError("Provide the uppercase five-character service code and exact six-character CCN.")
    def sheet(source, member, key):
        h = sources[source]["sha256"]
        with verified_member(cache / h, h, member) as raw:
            vals, citation = addendum_row(raw.read(), key)
        return vals, citation | {"source":source, "archive_sha256":h, "member":member}
    code, code_ref = sheet(B, BM, hcpcs)
    proof = {"addendum_b":code_ref}
    if code is None:
        return code_ref, proof
    code_ref.update(status_indicator=code[2], apc=code[3])
    if code[2] not in ("S","T","V"):
        return supported_row(code, None), proof
    apc, apc_ref = sheet(A, AM, code[3])
    proof["addendum_a"] = apc_ref
    rule = supported_row(code, apc)
    if rule["status"] != "matched":
        return rule, proof
    h = sources[W]["sha256"]
    with verified_member(cache / h, h, INNER) as member:
        buf = member.read()
    with ZipFile(io.BytesIO(buf)) as z:
        if z.namelist().count(WM) != 1:
            raise ValueError("Expected exactly one correction notice Table 2.")
        with z.open(WM) as lines:
            wage = opps_wage(lines, ccn)
    proof["hospital_wage"] = wage | {"source":W,"archive_sha256":h,"inner_member":INNER,
                                     "inner_sha256":hashlib.sha256(buf).hexdigest(),"member":WM}
    if wage["status"] != "matched":
        return wage, proof
    return rule | {"wage_10000":wage["wage_10000"], "status_indicator":code[2]}, proof


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    for key in ("service","as-of","hcpcs","ccn"):
        p.add_argument("--"+key, required=True)
    p.add_argument("--audience", choices=("reviewer","public"), default="reviewer")
    p.add_argument("--standard-line", choices=("yes","no","unknown"), required=True,
                   help="Documented covered, separately payable one-unit primary line and ordinary on-campus hospital, full update, standard minimum cost sharing and no further facility/wage adjustments.")
    args = p.parse_args()
    sources, methods = read_registry()
    review = select(methods[METHOD], sources, {"service":args.service}, args.as_of, args.audience)
    if review["status"] != "sources_selected":
        print(json.dumps(review, indent=2))
        return 3
    rule, proof = lookup(args.cache, sources, args.hcpcs, args.ccn)
    if rule["status"] != "matched":
        print(json.dumps(review | {"source_rows":proof, "line_review":rule, "calculation_status":"unresolved"}, indent=2))
        return 3
    cmd = [sys.executable, str(ROOT/"scripts/payment_review.py"), "calculate", METHOD, "--event",
           f"service={args.service}", "--as-of", args.as_of, "--audience", args.audience]
    facts = {"status":rule["status_indicator"],"national_cents":rule["national_cents"],"wage_10000":rule["wage_10000"],
             "copay_basis":rule["copay_basis"],"standard_line":args.standard_line}
    for key, value in facts.items():
        cmd.extend(["--input", f"{key}={value}"])
    run = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, text=True, check=True)
    result = json.loads(run.stdout)
    amounts = json.loads(result["calculations"][0]["lean_output"])
    result.update(source_rows=proof, components=amounts, calculation_status=amounts["status"],
                  lookup_script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    print(json.dumps(result, indent=2))
    return 0 if amounts["status"] == "calculated" else 3


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, ValueError, csv.Error, BadZipFile, subprocess.CalledProcessError) as e:
        sys.exit(f"OPPS review failed: {e}")
