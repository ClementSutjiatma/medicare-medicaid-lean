"""Verify the published state rows in both document renditions and regenerate Lean data."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree as ET

from extract_dsh_fmr import JURIS

ROOT = Path(__file__).resolve().parents[1]
NAMES = JURIS | {"American Samoa": "AS", "District of Columbia": "DC", "Northern Mariana Islands": "MP",
                 "U.S. Virgin Islands": "VI", "United States Virgin Islands": "VI"}
EXPECTED = set(JURIS.values()) - {"US", "MA-BLIND"}


def normalized(node):
    return " ".join("".join(node.itertext()).split())


def verified(directory, digest):
    path = directory / digest
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError(f"Different source bytes at {path}")
    return path


def bp(text):
    if not re.fullmatch(r"[0-9]{2,3}\.[0-9]{2}", text):
        raise ValueError(f"Expected a publisher percentage with two decimals: {text!r}")
    n = int(Decimal(text) * 100)
    if not 0 <= n <= 10000:
        raise ValueError(f"Invalid published percentage: {text!r}")
    return n


def matched_page(pages, name, values):
    candidates = []
    pattern = re.compile(r"^\s*" + re.escape(name) + r"(?=\s|\.|\*)")
    for physical, page in enumerate(pages, 1):
        for line in page.splitlines():
            if pattern.match(line) and ".." in line:
                amounts = re.findall(r"(?<![\d.])\d{1,3}\.\d{2}\b", line)
                if amounts == values:
                    candidates.append(physical)
    if len(candidates) != 1:
        raise ValueError(f"Expected exactly one matching PDF line: {name}, {values}, {candidates}")
    return candidates[0]


def extract(directory, spec):
    pdf = verified(directory, spec["pdf_sha256"])
    pages = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], stderr=subprocess.DEVNULL).decode().split("\f")
    tree = ET.parse(verified(directory, spec["xml_sha256"]))
    tables = [n for n in tree.iter("GPOTABLE") if len(n.findall(".//ROW")) == 56]
    if len(tables) != 1:
        raise ValueError(f"Missing or ambiguous state table: {spec['year']}")
    table = tables[0]
    columns = [normalized(h) for h in table.iter("CHED")]
    if not any("enhanced" in c.lower() for c in columns):
        raise ValueError("Unrecognized enhanced matching column")
    result = {}
    for row in table.iter("ROW"):
        label, *cells = [normalized(e) for e in row.findall("ENT")]
        m = re.fullmatch(r"(.*?)\s*(\**)", label)
        name, marker = m[1], m[2]
        state = NAMES[name]
        if state in result or len(cells) != (3 if 2016 <= spec["year"] <= 2020 else 2):
            raise ValueError(f"Unexpected or duplicated row: {label}")
        physical = matched_page(pages, name, cells)
        codes = list(map(bp, cells))
        increased = str(codes[2]) if len(codes) == 3 else "-"
        result[state] = f"{state}|{codes[0]}|{codes[1]}|{increased}|{marker or '-'}|{spec['first_page']+physical-1}|{physical}"
    if set(result) != EXPECTED or len(result) != 56:
        raise ValueError(f"Jurisdiction mismatch: {set(result) ^ EXPECTED}")
    notes = [normalized(n) for n in table.findall(".//TNOTE")]
    return [result[k] for k in sorted(result)], notes, columns


def disaster_code(directory, specs):
    lines = ["", "def disasterCells : Nat → String → Bool → Option (Nat × Nat × String)"]
    for spec in specs:
        tree = ET.parse(verified(directory, spec["xml_sha256"]))
        table = list(tree.iter("GPOTABLE"))[spec["table_index"]]
        records = [[normalized(c) for c in r.findall("ENT")] for r in table.iter("ROW")]
        rows = [r for r in records if r[0] == spec["state_name"]]
        if len(rows) != 1:
            raise ValueError(f"Unresolved disaster row for {spec}")
        cells = rows[0]
        pdf = verified(directory, spec["pdf_sha256"])
        pages = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], stderr=subprocess.DEVNULL).decode().split("\f")
        physical = matched_page(pages, cells[0], cells[1:])
        if physical != spec["pdf_page"]:
            raise ValueError(f"Disaster table page moved: {spec}")
        regular, adjusted = bp(cells[spec["regular_index"]]), bp(cells[-1])
        revised = "true" if spec["revised"] else "false"
        lines.append(f'  | {spec["year"]}, "{NAMES[cells[0]]}", {revised} => some ({regular},{adjusted},"{spec["source"]}")')
    return lines + ["  | _, _, _ => none"]


def render(directory, specs, disaster_specs):
    lines = ["-- Generated from hash-verified Federal Register XML and independently matched GovInfo PDF rows.",
             "namespace Rules.FMAPAnnualData", "", "def rows : Nat → String"]
    notes = ["", "def notes : Nat → List String"]
    for spec in specs:
        year = spec["year"]
        records, footnotes, headings = extract(directory, spec)
        lines.append(f'  | {year} => "' + "\n".join(records) + '"')
        notes.append(f"  | {year} => [" + ", ".join(json.dumps(n,ensure_ascii=False) for n in footnotes) + "]")
    return "\n".join(lines + ['  | _ => ""'] + notes + ["  | _ => []"] + disaster_code(directory, disaster_specs) + ["", "end Rules.FMAPAnnualData", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", required=True, type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    specs = json.loads((ROOT / "data/fmap/annual-editions.json").read_text())
    if [s["year"] for s in specs] != list(range(2012, 2029)):
        raise ValueError("Annual notice set must contain FY2012–2028 once each")
    args.output.write_text(render(args.evidence_dir, specs, json.loads((ROOT / "data/fmap/disaster-editions.json").read_text())))
