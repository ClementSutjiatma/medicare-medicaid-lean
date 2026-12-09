"""Replay direct Federal Register citations printed in the 2025 annual CFR, parts 400–456."""
import argparse
import calendar
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from cfr_history import MANIFEST as EDITIONS, annual_records
from federal_corpus import ROOT, available, text_of
from payment_evidence import capture, verify

MANIFEST = ROOT / "docs/cfr-citation-sources.json"
CITATION = re.compile(r"\b(\d{1,3})\s+FR\s+(\d+(?:,\d{3})*)\b", re.I)
DATE_AFTER = re.compile(
    r"\s*,\s*(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+"
    r"(\d{1,2}),\s*(\d{4})\b", re.I)
MONTHS = {m[:3].lower(): i for i, m in enumerate(calendar.month_name) if m}


def occurrences(node, locator):
    text = text_of(node)
    for match in CITATION.finditer(text):
        date_match = DATE_AFTER.match(text, match.end())
        printed = None
        if date_match:
            month, day, year = date_match.groups()
            try:
                printed = date(int(year), MONTHS[month[:3].lower()], int(day)).isoformat()
            except ValueError:
                printed = date_match.group().lstrip(", ").strip()
        yield {"volume": int(match[1]), "page": int(match[2].replace(",", "")),
               "locator": locator, "element": node.tag, "printed_date": printed}


def citation_records(cache, edition):
    path = cache / edition["sha256"]
    verify(path, edition["sha256"])
    with ZipFile(path) as archive:
        for member in edition["members"]:
            root = ET.fromstring(archive.read(member))
            for part in root.iter("PART"):
                number = re.search(r"\bPART (\d+)\b", text_of(part.find("HD")))
                if not number or not 400 <= int(number[1]) <= 456:
                    continue
                for node in part:
                    if node.tag in {"SOURCE", "CITA", "AUTH"}:
                        yield from occurrences(node, "part " + number[1])
                for section in part.iter("SECTION"):
                    locator = text_of(section.find("SECTNO")).lstrip("§ ").strip()
                    for node in section:
                        if node.tag in {"CITA", "EFFDNOT", "EDNOTE"}:
                            yield from occurrences(node, locator)


def pdf_url(row):
    return f"https://www.govinfo.gov/content/pkg/{row['package']}/pdf/{row['pdf_id']}.pdf"


def catalog_record(cache, row):
    path = cache / row["sha256"]
    verify(path, row["sha256"])
    node = ET.parse(path).getroot()
    rendition = [e.text for e in node.findall("./{*}location/{*}url")
                 if e.get("displayLabel") == "PDF rendition"]
    issued = (node.findtext("./{*}originInfo/{*}dateIssued") or
              node.findtext('./{*}relatedItem[@type="host"]/{*}originInfo/{*}dateIssued'))
    pages = node.find('./{*}part/{*}extent[@unit="pages"]')
    expected = (row["issued"], row["title"], row["start_page"], row["end_page"])
    if pages is None or pdf_url(row) not in rendition or issued != row["package"][3:]:
        raise ValueError(f"Catalog identity or page span missing for {row['url']}")
    observed = (issued, node.findtext("./{*}titleInfo/{*}title"),
                pages.findtext("{*}start"), pages.findtext("{*}end"))
    if observed != expected:
        raise ValueError(f"Catalog fields differ for {row['url']}")
    return row


def verify_printed_page(cache, originals, finding):
    original = originals[finding["original"]]
    path = cache / original["sha256"]
    page = str(finding["pdf_page"])
    run = subprocess.run(["pdftotext", "-layout", "-f", page, "-l", page, str(path), "-"],
                         capture_output=True, check=True)
    text = run.stdout.decode("utf-8")
    if not re.search(r"\b" + str(finding["printed_page"]) + r"\b", text.splitlines()[0]):
        raise ValueError(f"Unexpected printed page in {original['url']} at PDF page {page}")
    if any(marker not in text for marker in finding["page_markers"]):
        raise ValueError(f"Text witness missing in {original['url']} at PDF page {page}")


def unique(rows, key):
    index = {key(r): r for r in rows}
    if len(rows) != len(index):
        raise ValueError("Duplicate manifest identity.")
    return index


def audit(edition, manifest, edition_cache, catalog_cache, section=None, check_pages=False, details=False):
    by_coordinate = unique(manifest["resolutions"], lambda r: (r["volume"], r["page"]))
    targets = unique(manifest["catalog"], lambda r: (r["package"], r["pdf_id"]))
    notes = defaultdict(list)
    all_coordinates = set()
    for record in citation_records(edition_cache, edition):
        key = record["volume"], record["page"]
        all_coordinates.add(key)
        if section is None or record["locator"] == section:
            notes[key].append(record)
    if all_coordinates != by_coordinate.keys():
        raise ValueError("Resolver receipts do not match the source edition.")
    received = {(r["package"], r["pdf_id"]) for r in by_coordinate.values() if r["status"] == "pdf_target"}
    if received != targets.keys():
        raise ValueError("Incomplete catalog or orphaned catalog entry.")

    checked = set()
    conflicts, unresolved, rows = [], [], []
    statuses = Counter()
    dated = 0
    for key, records in sorted(notes.items()):
        resolution = by_coordinate[key]
        statuses[resolution["status"]] += 1
        dated += sum(r["printed_date"] is not None for r in records)
        result = dict(volume=key[0], page=key[1], resolution=resolution, occurrences=records)
        if resolution["status"] == "pdf_target":
            identity = resolution["package"], resolution["pdf_id"]
            target = targets[identity]
            if identity not in checked:
                catalog_record(catalog_cache, target)
                checked.add(identity)
            if (resolution["target"].split("#")[0] != pdf_url(target) or
                not int(target["start_page"]) <= key[1] <= int(target["end_page"])):
                raise ValueError(f"Resolved document identity or page range differs at {key}")
            result["catalog"] = target
            for record in records:
                if record["printed_date"] and record["printed_date"] != target["issued"]:
                    conflicts.append(record | {"resolved_issue": target["issued"], "target": resolution["target"]})
        else:
            unresolved.append(result)
        if details:
            rows.append(result)

    cases = [c for c in manifest["cases"] if tuple(c["cited"]) in notes
             and (section is None or section in c["sections"])]
    originals = {r["id"]: r for r in manifest["case_originals"]}
    for case in cases:
        if not set(case["sections"]).issubset({r["locator"] for r in notes[tuple(case["cited"])]}) and not section:
            raise ValueError("Case locations do not match the edition.")
    used = {c["original"] for c in cases}
    used.update(c["cited_document"]["original"] for c in cases if "cited_document" in c)
    if check_pages:
        for name in used:
            verify(catalog_cache / originals[name]["sha256"], originals[name]["sha256"])
        for case in cases:
            verify_printed_page(catalog_cache, originals, case)
            if "cited_document" in case:
                verify_printed_page(catalog_cache, originals, case["cited_document"])
    output = {"edition": edition["id"], "edition_sha256": edition["sha256"], "locator": section,
              "coordinates": len(notes), "sections": len({r["locator"] for group in notes.values()
              for r in group if not r["locator"].startswith("part ")}), "resolver_outcomes": dict(statuses),
              "verified_catalog_records": len(checked), "dated_occurrences": dated,
              "issue_date_difference_occurrences": len(conflicts),
              "distinct_date_differences": len({(r["volume"],r["page"],r["printed_date"]) for r in conflicts}),
              "differences": conflicts, "without_direct_pdf": unresolved, "reviewed_cases": cases,
              "originals": {k: originals[k] for k in sorted(used)}, "original_pages_checked_this_run": check_pages}
    if details:
        output["citations"] = rows
    return output


def historical_cases(cache, editions, cases):
    """Search each original section block, including untagged notes in earlier renditions."""
    expected = defaultdict(list)
    for case in cases:
        if case["finding"] == "verified_source_note_difference":
            for section in case["sections"]:
                expected[section].append(case)
    years = defaultdict(list)
    for edition in editions:
        years[edition["edition_year"]].append(edition)
    result = {}
    for year, sources in sorted(years.items()):
        rows = {name: [] for name in expected}
        for record in annual_records(cache, sources):
            label = record["section"]
            if label not in expected:
                continue
            found = {(int(m[1]), int(m[2].replace(",", ""))) for m in CITATION.finditer(record["text"])}
            for case in expected[label]:
                rows[label].append({
                    "source": record["source_id"], "locator": record["locator"],
                    "section_sha256": record["text_sha256"],
                    "cited_pair_present": tuple(case["cited"]) in found,
                    "amending_pair_present": (case["printed_volume"], case["printed_page"]) in found,
                })
        result[year] = rows
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition-cache", type=Path, required=True)
    parser.add_argument("--catalog-cache", type=Path, required=True)
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--audience", choices=("reviewer","public"), default="reviewer")
    parser.add_argument("--section", help="Printed section label, or e.g. 'part 414'")
    parser.add_argument("--acquire", action="store_true")
    parser.add_argument("--check-pages", action="store_true", help="Verify original PDF digests and page witnesses with pdftotext")
    parser.add_argument("--history", action="store_true", help="Trace verified differences in the available annual section texts")
    parser.add_argument("--details", action="store_true", help="Include every matched citation and its catalog record")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text())
    editions = json.loads(EDITIONS.read_text())
    edition = next(r for r in editions if r["id"] == manifest["edition_source_id"])
    sources = editions if args.history else [edition]
    if not available([*sources, manifest], args.as_of, args.audience):
        print(json.dumps({"status":"access_unestablished","audience":args.audience,"as_of":args.as_of}))
        return 3
    if args.acquire:
        args.edition_cache.mkdir(parents=True, exist_ok=True)
        args.catalog_cache.mkdir(parents=True, exist_ok=True)
        for source in sources:
            capture(source, args.edition_cache, False)
        for row in manifest["catalog"]:
            capture(row | {"id": row["pdf_id"]}, args.catalog_cache, False)
        if args.check_pages:
            for row in manifest["case_originals"]:
                capture(row, args.catalog_cache, False)
    result = audit(edition, manifest, args.edition_cache, args.catalog_cache, args.section, args.check_pages, args.details)
    if args.history:
        result["historical_section_text"] = historical_cases(args.edition_cache, editions, result["reviewed_cases"])
    print(json.dumps(result | {"audience":args.audience, "as_of":args.as_of}, indent=2, ensure_ascii=False))
    return 0 if result["coordinates"] else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError, ET.ParseError) as error:
        sys.exit(str(error))
