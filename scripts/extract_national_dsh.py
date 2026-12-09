"""Rebuild the five national Medicaid DSH exception lists from their official CMS workbooks."""
import argparse
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
NAT = re.compile(r"\d+")
CCN = re.compile(r"[0-9]{6}")


def sheet_rows(book, number, strings):
    with book.open(f"xl/worksheets/sheet{number}.xml") as stream:
        for _, element in ET.iterparse(stream, events=("end",)):
            if element.tag != NS + "row":
                continue
            record = {}
            for cell in element.findall(NS + "c"):
                val = cell.findtext(NS + "v")
                if val is not None:
                    record[re.sub(r"\d+$", "", cell.attrib["r"])] = strings[int(val)] if cell.get("t") == "s" else val
            if int(element.attrib["r"]) >= 3 and record.get("A", "").strip():
                if not CCN.fullmatch(record["A"]):
                    raise ValueError(f"Invalid six-digit CCN in sheet {number}: {record['A']}")
                yield record
            element.clear()


def flag(value):
    if value not in ("Yes", "No"):
        raise ValueError(f"Unrecognized CMS selection {value!r}")
    return value == "Yes"


def whole(value):
    if not NAT.fullmatch(value):
        raise ValueError(f"Invalid count {value}")
    return int(value)


def basis_points(value):
    return int((Decimal(value) * 10000).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def ratio_basis_points(days, inpatient):
    if inpatient == 0:
        return 0
    return min(10000, (20000 * days + inpatient) // (2 * inpatient))


def national_threshold(values):
    ordered = sorted(values)
    index, remainder = divmod(97 * (len(ordered) - 1), 100)
    a, b = ordered[index], ordered[min(index + 1, len(ordered) - 1)]
    return (a * (100 - remainder) + b * remainder + 50) // 100


def extract(path):
    rows = {}
    thresholds = set()
    with ZipFile(path) as book:
        strings = ["".join(x.itertext()) for x in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        for r in sheet_rows(book, 1, strings):
            ccn, state = r["A"], r["D"]
            if ccn in rows or not re.fullmatch("[A-Z]{2}", state):
                raise ValueError(f"Duplicate CCN or invalid jurisdiction {ccn} {state}")
            inpatient, days, bp = whole(r["P"]), whole(r["T"]), basis_points(r["U"])
            dcut, pcut = whole(r["V"]), basis_points(r["X"])
            by_days, by_percent = flag(r["W"]), flag(r["Y"])
            if (by_days, by_percent, flag(r["C"])) != (days >= dcut, bp >= pcut, by_days or by_percent):
                raise ValueError(f"Published rule and classification disagree for {ccn}")
            if ratio_basis_points(days, inpatient) != bp:
                raise ValueError(f"Published ratio differs from rounded inpatient ratio for {ccn}")
            thresholds.add((dcut, pcut))
            rows[ccn] = (state, inpatient, days, bp, int(by_days) + 2 * int(by_percent))
        if len(thresholds) != 1:
            raise ValueError("Multiple national threshold pairs")
        cuts = thresholds.pop()
        recomputed = (national_threshold(r[2] for r in rows.values()), national_threshold(r[3] for r in rows.values()))
        if cuts != recomputed:
            raise ValueError(f"Published national thresholds {cuts} differ from full-universe interpolation {recomputed}")
        for sheet in (2, 3):
            seen = set()
            for r in sheet_rows(book, sheet, strings):
                ccn = r["A"]
                if ccn in seen or ccn not in rows:
                    raise ValueError(f"Duplicate or unmatched ranked CCN {ccn}")
                seen.add(ccn)
                state, _, days, bp, flags = rows[ccn]
                transform = whole if sheet == 2 else basis_points
                measure, threshold = (days, cuts[0]) if sheet == 2 else (bp, cuts[1])
                if (r["C"], transform(r["D"]), transform(r["E"]), flag(r["F"])) != (state, measure, threshold, bool(flags & (sheet-1))):
                    raise ValueError(f"Ranked sheet {sheet} disagrees for {ccn}")
            if seen != rows.keys():
                raise ValueError(f"Incomplete ranked sheet {sheet}")
    return cuts, rows


def generate(entries, target):
    # Literal rows bind the data into the kernel-checked module and existing model hash.
    lines = ['/-! Generated from the five pinned CMS national exception workbooks by',
             'scripts/extract_national_dsh.py. Rows contain CCN, state, inpatient days,',
             'Medicare SSI days, percent in basis points and published qualification bits. -/',
             'namespace Rules.NationalDSHData', '']
    lines.append('def thresholds : Nat → Option (Nat × Nat)')
    for year, (cuts, _) in sorted(entries.items()):
        lines.append(f'  | {year} => some ({cuts[0]}, {cuts[1]})')
    lines.extend(['  | _ => none', '', 'def rows : Nat → String'])
    for year, (_, rows) in sorted(entries.items()):
        text = '\n'.join('|'.join(map(str, (ccn,) + row)) for ccn, row in sorted(rows.items()))
        lines.append(f'  | {year} => "{text}"')
    lines.extend(['  | _ => ""', '', 'end Rules.NationalDSHData', ''])
    target.write_text('\n'.join(lines))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for year in range(2022, 2027):
        p.add_argument(f"--fy{year}", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    entries = {y: extract(getattr(args, f"fy{y}")) for y in range(2022, 2027)}
    generate(entries, args.output)
    for year, (cuts, rows) in entries.items():
        states = Counter(row[0] for row in rows.values())
        print(json.dumps(dict(year=year, total=len(rows), qualifying=sum(bool(r[4]) for r in rows.values()),
                              thresholds=cuts, jurisdictions=dict(sorted(states.items())))))


if __name__ == "__main__":
    main()
