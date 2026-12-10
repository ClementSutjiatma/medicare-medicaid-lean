"""Reproduce the public-inspection IMD table and its Lean data from the archived PDF."""
import argparse
import csv
from decimal import Decimal
from fractions import Fraction
import hashlib
import io
from pathlib import Path
import re
import subprocess

from extract_dsh_fmr import JURIS

INSPECTION_HASH = "9eecaef0a12ae3dac2bc50e664b17473207c34e8984098bd7f66cceaa57c9a47"
FIELDS = ("federal_fy,state,inspection_page,fy1995_inpatient_dollars,fy1995_mental_dollars,"
          "fy1995_combined_dollars,applicable_share_printed_bp,arp_federal_allotment_dollars,"
          "enhanced_fmap_bp,total_allotment_dollars,percentage_times_allotment_dollars,"
          "imd_total_limit_dollars,imd_federal_limit_dollars").split(",")
NUMERIC = re.compile(r"\$?[\d,]+(?:\.\d+%)?")
NAMES = {k.upper(): v for k,v in JURIS.items()} | {"COLUMBIA":"DC"}

def extract(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != INSPECTION_HASH:
        raise ValueError("Expected the archived 48-page public inspection edition")
    pages = subprocess.check_output(["pdftotext","-layout",str(path),"-"]).decode().split("\f")
    rows = []
    for year in range(2020,2024):
        start = 34 + (year-2020)*4
        for page in range(start,start+3):
            lines = pages[page-1].splitlines()
            for i,line in enumerate(lines):
                name = re.match(r"^\s*([A-Z ]+[A-Z])\*?\s{2,}(?=\$|\d)",line)
                if not name or name[1].strip() not in NAMES:
                    continue
                cols = list(NUMERIC.finditer(line,name.end()))
                if len(cols) != 10:
                    raise ValueError((page,line,cols))
                values = []
                for token in cols:
                    raw = token[0]
                    if not raw.startswith("$") and not raw.endswith("%"):
                        # Line-wrapped dollar cells are right-aligned on successive lines.
                        prefixes = [t[0] for t in NUMERIC.finditer(lines[i-1]) if abs(t.end()-token.end()) <= 2]
                        if len(prefixes) != 1 or not prefixes[0].startswith("$"):
                            raise ValueError((page,line,raw,prefixes))
                        raw = prefixes[0]+raw
                    if raw.endswith("%"):
                        values.append(int(Decimal(raw[:-1])*100))
                    else:
                        if not re.fullmatch(r"\$\d{1,3}(,\d{3})*",raw):
                            raise ValueError((page,line,raw))
                        values.append(int(raw[1:].replace(",","")))
                rows.append([year,NAMES[name[1].strip()],page,*values])
    if len(rows)!=204 or len({(r[0],r[1]) for r in rows})!=204:
        raise ValueError("Expected 51 unique jurisdictions in each of four fiscal years")
    return sorted(rows)

def csv_text(rows):
    result=io.StringIO()
    out=csv.writer(result,lineterminator="\n")
    out.writerow(FIELDS)
    out.writerows(rows)
    return result.getvalue()

def lean_text(rows):
    out = ["-- Generated from the pinned April 2023 public inspection PDF by extract_dsh_imd.py.",
           "namespace Rules.DSHIMDData", "", "def rows : Nat → String"]
    for year in range(2020,2024):
        body="\n".join("|".join(map(str,r[1:])) for r in rows if r[0]==year)
        out.append(f'  | {year} => "{body}"')
    return "\n".join(out+['  | _ => ""',"","end Rules.DSHIMDData",""])

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf",type=Path)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--csv",action="store_true")
    group.add_argument("--lean",action="store_true")
    args=parser.parse_args()
    rows=extract(args.pdf)
    print(csv_text(rows) if args.csv else lean_text(rows),end="")
