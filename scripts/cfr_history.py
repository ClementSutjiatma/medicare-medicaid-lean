"""Look up a section in historical annual editions of 42 CFR parts 400–456."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from federal_corpus import ROOT, available, date_value, text_of
from payment_evidence import capture, verify

MANIFEST = ROOT / "docs/annual-cfr-sources.json"
SECTION = re.compile(r"^(\d+)\.(\d+[A-Za-z0-9-]*)(?!\w)")
HTML_HEADER = re.compile(r"^Sec\.\s+(\d+\.\d+[A-Za-z0-9-]*)\s+([^\n]*)", re.M)


def section_record(number, subject, text, source, member, locator, notes):
    digest = hashlib.sha256(text.encode()).hexdigest()
    return {"section": number, "subject": subject, "text_sha256": digest, "text": text,
            "format": "html" if source["kind"] == "part_html" else "xml",
            "source_id": source["id"], "source_sha256": source["sha256"], "url": source["url"],
            "member": member, "locator": locator, "source_notes": notes}


def xml_sections(stream, source, member, replaced, section):
    """Use the section's own printed label. Old volume XML can nest PART elements
    inside other parts. Visiting each section once avoids multiplying the counts."""
    ordinal = 0
    for _, node in ET.iterparse(stream, events=("end",)):
        if node.tag != "SECTION":
            continue
        ordinal += 1
        number = text_of(node.find("SECTNO")).lstrip("§ ").strip()
        match = SECTION.match(number)
        if match and 400 <= int(match[1]) <= 456 and int(match[1]) not in replaced:
            if section is None or section == number:
                subject = text_of(node.find("SUBJECT")) or text_of(node.find("RESERVED"))
                notes = [text_of(n) for n in node if n.tag in {"CITA","EFFDNOT","EDNOTE"}]
                yield section_record(number, subject, text_of(node), source, member, f"SECTION[{ordinal}]", notes)
        node.clear()


def html_sections(path, source, section):
    # 2007 GovInfo HTML is a preformatted rendering with an embedded FDSYS header.
    from html import unescape
    raw = path.read_text(encoding="utf-8")
    if f'<DATE>{source["edition_year"]}-10-01</DATE>' not in raw[:2300] or f'<GRANULENUM>{source["part"]}</GRANULENUM>' not in raw[:2300]:
        raise ValueError("Unexpected GovInfo HTML part header.")
    headings = list(HTML_HEADER.finditer(raw))
    if not headings:
        raise ValueError("No printed section headings in the GovInfo HTML granule.")
    for i, heading in enumerate(headings):
        number = heading[1]
        if int(number.split(".")[0]) != source["part"] or section and section != number:
            continue
        stop = headings[i+1].start() if i+1 < len(headings) else len(raw)
        block = raw[heading.start():stop]
        notes = [" ".join(unescape(re.sub(r"<[^>]+>","",v)).split()) for v in re.findall(r"<CITA>(.*?)</CITA>",block,re.S)]
        text = " ".join(unescape(re.sub(r"<[^>]+>|\[\[Page \d+\]\]", " ", block)).split())
        yield section_record(number, heading[2].strip(), text, source, None, f"printed-section[{i+1}]", notes)


def annual_records(cache, sources, section=None):
    replaced = {s["part"] for s in sources if "part" in s}
    wanted_part = int(section.split(".")[0]) if section else None
    for source in sources:
        if "part" in source and wanted_part is not None and wanted_part != source["part"]:
            continue
        path = cache/source["sha256"]
        verify(path, source["sha256"])
        if source["kind"] == "part_html":
            yield from html_sections(path, source, section)
        elif source["kind"] == "part_xml":
            with path.open("rb") as stream:
                yield from xml_sections(stream, source, None, set(), section)
        else:
            if wanted_part in replaced:
                continue
            with ZipFile(path) as archive:
                for member in source["members"]:
                    with archive.open(member) as stream:
                        yield from xml_sections(stream, source, member, replaced, section)


def inspect_year(cache, sources, section=None, include_text=False):
    labels, parts, fingerprints = Counter(), Counter(), defaultdict(list)
    records = []
    for row in annual_records(cache, sources, section):
        labels[row["section"]] += 1
        parts[row["section"].split(".")[0]] += 1
        if section:
            fingerprints[row["format"]].append(row["text_sha256"])
            records.append(row if include_text else {k:v for k,v in row.items() if k != "text"})
    result = {"edition_year": sources[0]["edition_year"], "printed_section_records": sum(labels.values()),
              "distinct_printed_labels":len(labels), "records_by_part":dict(sorted(parts.items())),
              "labels_with_multiple_records":sum(n>1 for n in labels.values())}
    if section:
        result.update(section=section,records=records,fingerprints={k:sorted(v) for k,v in fingerprints.items()})
    return result


def change(before, after):
    a,b=before["fingerprints"],after["fingerprints"]
    if not a or not b:
        return "missing_in_one_or_both_editions"
    if set(a) != set(b):
        return "different_source_representation"
    return "printed_text_changed" if a != b else "same_normalized_printed_text"


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", required=True, type=Path)
    ap.add_argument("--as-of", required=True)
    ap.add_argument("--audience", choices=["reviewer","public"], default="reviewer")
    ap.add_argument("--year", type=int, help="First annual edition, inclusive (default 1996)")
    ap.add_argument("--through", type=int, help="Last annual edition, inclusive (defaults to first year or 2025)")
    ap.add_argument("--section", help="Exact printed label, such as 414.610")
    ap.add_argument("--text", action="store_true", help="Include the verified printed section in the result")
    ap.add_argument("--acquire", action="store_true", help="Fetch or verify this range of original GovInfo files")
    a=ap.parse_args()
    date_value(a.as_of)
    if a.text and not a.section: ap.error("--text requires --section")
    if a.section and (not SECTION.match(a.section) or not 400 <= int(a.section.split('.')[0]) <= 456):
        ap.error("Use a printed 42 CFR section in parts 400–456")
    first=a.year or 1996
    last=a.through or a.year or 2025
    if not 1996 <= first <= last <= 2025: ap.error("Select editions from 1996 through 2025")
    groups=defaultdict(list)
    for source in json.loads(MANIFEST.read_text()):
        if first <= source["edition_year"] <= last:
            groups[source["edition_year"]].append(source)
    if set(groups)!=set(range(first,last+1)): raise ValueError("Missing annual edition in manifest.")
    target = int(a.section.split(".")[0]) if a.section else None
    if target is not None:
        for year, group in groups.items():
            supplements = [src for src in group if src.get("part") == target]
            groups[year] = supplements or [src for src in group if src["kind"] == "annual_zip"]
    if not available([s for group in groups.values() for s in group], a.as_of, a.audience):
        print(json.dumps({"status":"unresolved_at_cutoff","as_of":a.as_of,"audience":a.audience}));return 3
    rows=[]
    if a.acquire:
        a.cache.mkdir(parents=True,exist_ok=True)
        with (a.cache/"cfr-acquisition-receipts.jsonl").open("a") as f:
            for sources in groups.values():
                for source in sources:
                    f.write(json.dumps(capture(source,a.cache,False))+"\n")
    for sources in groups.values():
        row = inspect_year(a.cache,sources,a.section,a.text)
        row["sources"] = [{"id":s["id"], "url":s["url"], "sha256":s["sha256"],
                           "audience_access_by":s[a.audience+"_by"]["date"]} for s in sources]
        rows.append(row)
    result={"status":"reviewed_annual_editions","as_of":a.as_of,"audience":a.audience,"years":rows,
            "individual_service_applicability":"unassessed"}
    if a.section:
        result["consecutive_edition_comparisons"]=[{"from":p["edition_year"],"to":n["edition_year"],"result":change(p,n)} for p,n in zip(rows,rows[1:])]
    print(json.dumps(result,indent=2,ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
