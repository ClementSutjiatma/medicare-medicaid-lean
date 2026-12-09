"""Check the original leaves behind dated Federal Register citation discrepancies."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

from cfr_citations import citation_records, occurrences
from cfr_history import MANIFEST as EDITIONS, annual_records
from federal_corpus import ROOT, available
from payment_evidence import capture, verify

MANIFEST = ROOT / "docs/cfr-date-witnesses.json"


def key(note):
    return note["volume"], note["page"], note["printed_date"]


def dated_tuples(text):
    node = ET.Element("text")
    node.text = text
    return {key(r) for r in occurrences(node, "") if r["printed_date"]}


def section_matches(row):
    # Some annual HTML files print trailing brackets without <CITA>. Timing
    # notes and older XML representations also vary. Preserve the strongest
    # matched basis and never require a tag in order to see a complete tuple.
    matches = dict.fromkeys(dated_tuples(row["text"]), "section_text_only")
    for bracket in re.findall(r"\[[^\[\]]*\]", row["text"]):
        matches.update(dict.fromkeys(dated_tuples(bracket), "bracketed_source_text"))
    for note in row["source_notes"]:
        matches.update(dict.fromkeys(dated_tuples(note), "parsed_source_note"))
    return matches


def historical_matches(cache, editions, records):
    by_section = defaultdict(set)
    for record in records:
        for section in record["cfr_note"]["sections"]:
            by_section[section].add(key(record["cfr_note"]))
    basis_order = ["section_text_only","bracketed_source_text","parsed_source_note"]
    observed = defaultdict(dict)
    for year in sorted({s["edition_year"] for s in editions}):
        sources = [s for s in editions if s["edition_year"] == year]
        for row in annual_records(cache, sources):
            section = row["section"]
            if section not in by_section:
                continue
            for coordinate, basis in section_matches(row).items():
                if coordinate in by_section[section]:
                    by_year = observed[section,coordinate]
                    if year not in by_year or basis_order.index(basis) > basis_order.index(by_year[year]):
                        by_year[year] = basis
    return observed


def verify_history(cache, editions, records):
    observed = historical_matches(cache, editions, records)
    for record in records:
        for section, expected in record["observed_annual_editions"].items():
            coordinate = key(record["cfr_note"])
            years = observed[section,coordinate]
            extra = {basis:sorted(y for y in years if years[y] == basis)
                     for basis in ("section_text_only","bracketed_source_text")}
            if sorted(years) != expected or extra != record["annual_matches_outside_parsed_notes"][section]:
                raise ValueError(f"Historical annual CFR appearances differ for {section} {coordinate}")
    for record in records:
        for witness in record.get("historical_context", []):
            sources = [s for s in editions if s["edition_year"] == witness["year"]]
            found = any(r["source_sha256"] == witness["source_sha256"] and r["locator"] == witness["locator"]
                        and r["member"] == witness["member"] and r["text_sha256"] == witness["text_sha256"]
                        and all(m in r["text"] for m in witness["markers"])
                        for r in annual_records(cache,sources,witness["section"]))
            if not found:
                raise ValueError("Historical context witness missing from " + str(witness["year"]))


def verify_leaf(cache, row, leaf):
    page = str(leaf["pdf_page"])
    run = subprocess.run(["pdftotext","-layout","-f",page,"-l",page,str(cache/row["sha256"]),"-"],
                         check=True,capture_output=True,text=True)
    lines = run.stdout.splitlines()
    printed = leaf["printed_page"]
    if printed is not None and not re.search(r"(?<!\d)" + str(printed) + r"(?!\d)", " ".join(lines[:3])):
        raise ValueError(f"Printed folio {printed} missing at {row['url']} PDF leaf {page}")
    for marker in leaf["markers"]:
        if marker not in run.stdout:
            raise ValueError(f"Missing page marker {marker!r} at {row['url']} PDF leaf {page}")


def audit(manifest, editions, cfr_cache, pdf_cache, cutoff, audience="reviewer", section=None,
          history=False, fetch=False):
    rows = [r for r in manifest["records"] if section is None or section in r["cfr_note"]["sections"]]
    if not rows:
        raise ValueError("No reviewed citation for that section.")
    current = next(s for s in editions if s["id"] == manifest["edition_source"])
    if current["sha256"] != manifest["edition_sha256"]:
        raise ValueError("Annual CFR edition digest differs from the ledger.")
    assets = {w["document"]:manifest["originals"][w["document"]] for r in rows for w in r["witnesses"]}
    selected = [s for s in editions if manifest["archive_years"][0] <= s["edition_year"] <= manifest["archive_years"][1]]
    # Dated historical appearance arrays are returned only when their corpus editions
    # satisfy the same audience cutoff, even when a byte-level replay is omitted.
    selection = {"as_of":cutoff,"audience":audience,"service_applicability":"unassessed"}
    if not available([current, *selected, *assets.values()],cutoff,audience):
        return dict(selection,status="unresolved_at_cutoff")
    notes = defaultdict(set)
    for record in citation_records(cfr_cache,current):
        notes[key(record)].add((record["locator"],record["element"]))
    if len(rows) != len({key(r["cfr_note"]) for r in rows}):
        raise ValueError("Duplicate ledger group.")
    checked = set()
    for record in rows:
        note = record["cfr_note"]
        if notes[key(note)] != {(s,note["element"]) for s in note["sections"]}:
            raise ValueError(f"Annual source-note occurrences differ for {key(note)}")
        for witness in record["witnesses"]:
            doc = witness["document"]
            asset = assets[doc]
            if doc not in checked:
                if fetch:
                    pdf_cache.mkdir(parents=True,exist_ok=True)
                    capture(dict(asset,id=doc),pdf_cache,False)
                else:
                    verify(pdf_cache/asset["sha256"],asset["sha256"])
                checked.add(doc)
            verify_leaf(pdf_cache,asset,witness)
    if history:
        verify_history(cfr_cache,selected,rows)
    return dict(selection,status="verified",original_pdfs=len(checked),leaf_checks=sum(len(r["witnesses"]) for r in rows),
        annual_cfr_source=manifest["edition_source"],annual_cfr_sha256=current["sha256"],
        citation_occurrences=sum(len(r["cfr_note"]["sections"]) for r in rows),
        assessments=dict(Counter(r["assessment"] for r in rows)),annual_history_replayed=history,
        records=rows,originals=assets)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cfr-cache",required=True,type=Path)
    parser.add_argument("--pdf-cache",required=True,type=Path)
    parser.add_argument("--as-of",required=True)
    parser.add_argument("--audience",choices=["reviewer","public"],default="reviewer")
    parser.add_argument("--section",help="Examples include 440.167 and 431.220")
    parser.add_argument("--verify-history",action="store_true",help="Replay 1996–2025 source-note observations")
    parser.add_argument("--fetch",action="store_true",help="Fetch any missing public original PDFs and verify digests")
    args=parser.parse_args()
    try:
        out=audit(json.loads(MANIFEST.read_text()),json.loads(EDITIONS.read_text()),
                  args.cfr_cache,args.pdf_cache,args.as_of,args.audience,args.section,args.verify_history,args.fetch)
    except (KeyError,ValueError,OSError,subprocess.SubprocessError) as e:
        parser.exit(2,f"{parser.prog}: {e}\n")
    print(json.dumps(out,ensure_ascii=False,indent=2))
    return 0 if out["status"]=="verified" else 3


if __name__=="__main__":
    sys.exit(main())
