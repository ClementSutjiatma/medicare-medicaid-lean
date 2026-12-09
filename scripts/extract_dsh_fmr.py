"""Extract exact regular Title XIX DSH lines from archived CMS Financial Management Reports."""
import argparse
from decimal import Decimal
from io import BytesIO
import json
from pathlib import Path
import posixpath
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
ROOT = Path(__file__).resolve().parents[1]
NAMES = """Alabama|AL
Alaska|AK
Amer. Samoa|AS
Arizona|AZ
Arkansas|AR
California|CA
Colorado|CO
Connecticut|CT
Delaware|DE
Dist. Of Col.|DC
Florida|FL
Georgia|GA
Guam|GU
Hawaii|HI
Idaho|ID
Illinois|IL
Indiana|IN
Iowa|IA
Kansas|KS
Kentucky|KY
Louisiana|LA
Maine|ME
Maryland|MD
Massachusetts|MA
Michigan|MI
Minnesota|MN
Mississippi|MS
Missouri|MO
Montana|MT
N. Mariana Islands|MP
Nebraska|NE
Nevada|NV
New Hampshire|NH
New Jersey|NJ
New Mexico|NM
New York|NY
North Carolina|NC
North Dakota|ND
Ohio|OH
Oklahoma|OK
Oregon|OR
Pennsylvania|PA
Puerto Rico|PR
Rhode Island|RI
South Carolina|SC
South Dakota|SD
Tennessee|TN
Texas|TX
Utah|UT
Vermont|VT
Virgin Islands|VI
Virginia|VA
Washington|WA
West Virginia|WV
Wisconsin|WI
Wyoming|WY
National Totals|US
Mass. Blind|MA-BLIND"""
JURIS = dict(line.split("|") for line in NAMES.splitlines())
CATEGORIES = {"inpatient hospital - dsh": "inpatient", "mental health facility - dsh": "mental"}
HEADERS = {"total computable": "total", "federal share": "federal", "state share": "state",
           "federal share medicaid": "medicaid", "federal share arra": "arra", "federal share bipp": "bipp",
           "federal share covid": "covid"}
def clean(value):
    return " ".join(value.strip().lower().split())

def rows(book, path, strings):
    with book.open(path) as sheet:
        for _, row in ET.iterparse(sheet, events=("end",)):
            if row.tag != NS + "row":
                continue
            record = {}
            for cell in row.findall(NS + "c"):
                ref = re.sub(r"\d+$", "", cell.attrib["r"])
                value = cell.findtext(NS + "v")
                if cell.get("t") == "s" and value is not None:
                    value = strings[int(value)]
                elif cell.get("t") == "inlineStr":
                    value = "".join(e.text or "" for e in cell.iter(NS + "t"))
                if value is not None:
                    record[ref] = value
            yield int(row.attrib["r"]), record
            row.clear()

def workbook(body):
    with ZipFile(BytesIO(body)) as book:
        ss = "xl/sharedStrings.xml"
        strings = ["".join(t.text or "" for t in si.iter(NS + "t")) for si in ET.fromstring(book.read(ss))] if ss in book.namelist() else []
        rels = {r.attrib["Id"]: r.attrib["Target"] for r in ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))}
        for sheet in ET.fromstring(book.read("xl/workbook.xml")).iter(NS + "sheet"):
            name = sheet.attrib["name"]
            if name.startswith("ADM"):
                continue
            ref = rels[sheet.attrib[REL + "id"]]
            path = ref.lstrip("/") if ref.startswith("/") else posixpath.normpath("xl/" + ref)
            yield name, rows(book, path, strings)

def amount(value):
    if value is None or not value.strip():
        return None
    v = Decimal(value)
    cents = v * 100
    nearest = cents.to_integral_value()
    if abs(cents - nearest) > Decimal("0.001"):
        raise ValueError(f"Reported precision exceeds cents: {value!r}")
    return int(nearest)

def extract(archive):
    result = {}
    with ZipFile(archive) as files:
        names = [n for n in files.namelist() if n.lower().endswith(".xlsx") and "chip" not in n.lower() and not n.startswith("__MACOSX/")]
        if not names:
            raise ValueError("Missing Title XIX workbook")
        for name in names:
            for sheet, data in workbook(files.read(name)):
                state, year, cols = None, None, None
                if sheet.removeprefix("MAP - ") in JURIS:
                    state = JURIS[sheet.removeprefix("MAP - ")]
                for line, row in data:
                    a = row.get("A", "").strip()
                    if m := re.fullmatch(r"FY\s*(19\d\d|20\d\d)", a, re.I):
                        year = int(m[1])
                    if a in JURIS:
                        state = JURIS[a]
                    if year == 2010 and not a and row.get("G", "").startswith("GUAM    Guam's FY2010 data is subject to change"):
                        state = "GU"
                    if clean(a) == "service category":
                        cols = {}
                        for col, text in sorted(row.items()):
                            if col != "A" and clean(text) == "service category":
                                break
                            if clean(text) in HEADERS:
                                cols[HEADERS[clean(text)]] = col
                        if not {"total", "federal", "state"}.issubset(cols):
                            raise ValueError(f"Unexpected Title XIX header in {name}, {sheet} line {line}: {row}")
                    if clean(a) not in CATEGORIES:
                        continue
                    if not (state and year and cols):
                        raise ValueError(f"Missing jurisdiction, year or column headers: {name} {sheet} {line}")
                    key = (year, state, CATEGORIES[clean(a)])
                    if key in result:
                        raise ValueError(f"Duplicate {key} at {name}, {sheet} line {line}")
                    values = {field: amount(row.get(col)) for field,col in cols.items()}
                    result[key] = dict(sheet=sheet,row=line,**values)
    return result

def validate(data):
    by_year = sorted({y for y, _, _ in data})
    for year in by_year:
        units = {j for y, j, _ in data if y == year}
        expected = set(JURIS.values()) - {"MA-BLIND"}
        if year in {1997, 1998, 1999, 2000, 2009}:
            expected.add("MA-BLIND")
        if units != expected:
            raise ValueError(f"Unrecognized report population for {year}: {units ^ expected}")
        for category in CATEGORIES.values():
            national = data[year, "US", category]
            for unit in units:
                row = data[year, unit, category]
                if row["total"] != row["state"] + row["federal"]:
                    raise ValueError(f"Reported total components disagree for {year}, {unit}, {category}")
            for col in set(national) - {"sheet", "row"}:
                if national[col] != sum(data[year, unit, category][col] for unit in units - {"US"}):
                    raise ValueError(f"National {year}, {category}, {col} differs from constituent reports")

def render(data):
    validate(data)
    text = ["/-! Generated by scripts/extract_dsh_fmr.py from the pinned CMS Financial Management Reports.",
            "Signed cents, with absent federal components left empty. -/", "namespace Rules.DSHExpenditureData",
            "", "def rows : Nat → String"]
    for year in sorted({k[0] for k in data}):
        lines = []
        for (y, unit, cat), row in sorted(data.items()):
            if y != year:
                continue
            fields = [unit, cat, row["sheet"], str(row["row"])]
            for field in ["total","federal","state","medicaid","arra","bipp","covid"]:
                value = row.get(field)
                fields.append("" if value is None else str(value))
            if any('"' in s or "|" in s or "\n" in s for s in fields):
                raise ValueError("Unsafe output field")
            lines.append("|".join(fields))
        text.append(f'  | {year} => "' + "\n".join(lines) + '"')
    return "\n".join(text + ['  | _ => ""', "", "end Rules.DSHExpenditureData", ""])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Evidence cache populated by payment_evidence.py")
    parser.add_argument("--output", type=Path, default=ROOT/"Rules/DSHExpenditureData.lean")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    from payment_evidence import verify
    spec = json.loads((ROOT/"docs/payment-models/medicaid-dsh-fmr.json").read_text())
    data = {}
    for source in spec["sources"]:
        if not source.get("fmr_archive"):
            continue
        digest = source["sha256"]
        path = args.cache/digest
        verify(path, digest)
        found = extract(path)
        if data.keys() & found.keys():
            raise ValueError("Overlapping source rows")
        data.update(found)
    if len(data) != 3316:
        raise ValueError("Incomplete FY1997–2025 source population")
    output = render(data)
    if args.check:
        if output != args.output.read_text():
            raise ValueError("Lean directory differs from original CMS archives")
    else:
        args.output.write_text(output)
    print(f"Verified {len(data):,} published lines, FY1997 through FY2025.")

if __name__ == "__main__":
    main()
