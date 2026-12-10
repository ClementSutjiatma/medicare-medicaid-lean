"""Query the Office of the Law Revision Counsel's amendment and effective-date notes."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from federal_corpus import ROOT, available, tag, text_of

DEFAULT_RELEASE = "119-154"
RELEASES = ("119-118", DEFAULT_RELEASE)
CHAPTERS = {"/us/usc/t42/ch7/schXVIII": "Medicare", "/us/usc/t42/ch7/schXIX": "Medicaid"}
LAW = re.compile(r"/us/pl/(\d+)/(\d+)(?:/|$)")
YEAR = re.compile(r"^(\d{4})\s*[—–-]")
TIME_TOPICS = {"effectiveDate", "effectiveDateOfAmendment", "prospectiveAmendment"}


def sections(stream):
    """Only code sections in the two subchapters, including repealed sections.
    Sections quoted inside notes belong to their enclosing note."""
    chapter = None
    current = None
    for event, element in ET.iterparse(stream, events=("start", "end")):
        if event == "start":
            if tag(element) == "subchapter" and element.get("identifier") in CHAPTERS:
                chapter = element
            if tag(element) == "section" and current is None and element.get("identifier"):
                current = element
        else:
            if element is current:
                if chapter is not None:
                    yield CHAPTERS[chapter.get("identifier")], element
                element.clear()
                current = None
            if element is chapter:
                element.clear()
                chapter = None


def entry(kind, node, locator, year=None):
    text = text_of(node)
    refs = [{"text": text_of(ref), "target": ref.get("href")} for ref in node.findall(".//{*}ref")]
    laws = set()
    for ref in refs:
        if m := LAW.match(ref["target"] or ""):
            laws.add(f"{m[1]}-{m[2]}")
    return {"kind": kind, "locator": locator, "text": text, "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "editorial_year": year, "public_laws_referenced": sorted(laws), "references": refs,
            "dates_mentioned": [x.get("date") for x in node.findall(".//{*}date") if x.get("date")]}


def history(section):
    for i, credit in enumerate(section.findall("./{*}sourceCredit"), 1):
        yield entry("source_credit", credit, f"sourceCredit[{i}]")
    for i, note in enumerate(section.findall("./{*}notes/{*}note"), 1):
        topic = note.get("topic")
        path = f"notes/note[{i}]"
        if topic == "amendments":
            year = None
            for j, p in enumerate(note.findall("./{*}p"), 1):
                if match := YEAR.match(text_of(p)):
                    year = int(match[1])
                yield entry("amendment", p, f"{path}/p[{j}]", year)
        elif topic in TIME_TOPICS:
            yield entry(topic, note, path)


def release_source(release):
    return next(s for s in json.loads((ROOT/"docs/source-collections.json").read_text())
                if s["id"] == "olrc-usc42-" + release)


def verified_sections(cache, source):
    with (cache/source["sha256"]).open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != source["sha256"]:
            raise ValueError("Source archive digest mismatch.")
        stream.seek(0)
        with ZipFile(stream) as archive, archive.open(source["archive_member"]) as xml:
            yield from sections(xml)


def inventory(cache, cutoff, audience, program=None, section=None, law=None, year=None, kind=None, details=False, release=DEFAULT_RELEASE):
    source = release_source(release)
    if not available([source], cutoff, audience):
        print(json.dumps({"status":"unresolved_at_cutoff","audience":audience,"as_of":cutoff}))
        return 3
    counts, places = Counter(), Counter()
    for family, node in verified_sections(cache, source):
        number = node.find("./{*}num")
        printed = number.get("value", "") if number is not None else ""
        if program and program != family or section and canonical(printed) != canonical(section):
            continue
        places[family] += 1
        for r in history(node):
            if law and law not in r["public_laws_referenced"] or year and r["editorial_year"] != year or kind and kind != r["kind"]:
                continue
            counts[(family,r["kind"])] += 1
            if details:
                print(json.dumps({"program":family, "section":printed, "section_id":node.get("identifier"),
                                  "edition_sha256":source["sha256"], "source_url":source["url"],
                                  "audience":audience,"accessible_by":source[audience+"_by"]["date"],
                                  "service_applicability":"unassessed", **r}, ensure_ascii=False))
    if not details:
        print(json.dumps({"status":"available","edition":source["edition"], "url":source["url"],
                          "sha256":source["sha256"],"as_of":cutoff,"audience":audience,
                          "accessible_by":source[audience+"_by"]["date"],"sections_scanned":dict(places),
                          "matching_records":[{"program":f,"kind":k,"count":n} for (f,k),n in sorted(counts.items())]},indent=2))
    return 0


def section_digests(cache, source, program, number):
    results = {}
    for family, section in verified_sections(cache, source):
        ident = section.get("identifier")
        if program and family != program or number and canonical(ident.rsplit("/",1)[-1][1:]) != canonical(number):
            continue
        printed = " ".join(text_of(child) for child in section if tag(child) not in {"notes","sourceCredit"})
        history_hash = hashlib.sha256()
        laws = set()
        for record in history(section):
            # XML-generated IDs change between releases. Preserve the note kind,
            # explicit reference targets, labels and printed content instead.
            laws.update(record["public_laws_referenced"])
            history_hash.update(json.dumps(record, ensure_ascii=False, sort_keys=True).encode() + b"\n")
        if ident in results:
            raise ValueError("Duplicate U.S. Code section identifier: " + ident)
        results[ident] = {"program":family, "body_sha256":hashlib.sha256(printed.encode()).hexdigest(),
                          "history_sha256":history_hash.hexdigest(), "laws":laws}
    return results


def compare(cache, cutoff, audience, program, number):
    sources = [release_source(release) for release in RELEASES]
    if not available(sources, cutoff, audience):
        return {"status":"unresolved_at_cutoff","audience":audience,"as_of":cutoff}
    old, new = (section_digests(cache, source, program, number) for source in sources)
    changes = []
    for key in sorted(old.keys() | new.keys()):
        before, after = old.get(key), new.get(key)
        if before != after:
            dates = [None if version is None else {k:v for k,v in version.items() if k != "laws"}
                     for version in (before,after)]
            old_laws = before["laws"] if before else set()
            new_laws = after["laws"] if after else set()
            changes.append({"section_id":key,"earlier":dates[0],"later":dates[1],
                            "explicit_law_references_added":sorted(new_laws-old_laws),
                            "explicit_law_references_removed":sorted(old_laws-new_laws)})
    return {"status":"compared", "as_of":cutoff, "audience":audience,
            "releases":[{"id":r["id"],"sha256":r["sha256"],"currency":r["current_through_date"],
                         "audience_access_by":r[audience+"_by"]["date"],"url":r["url"]} for r in sources],
            "earlier_sections":len(old),"later_sections":len(new),"changes":changes,
            "service_applicability":"unassessed"}


DATED_ACT = re.compile(r"(/us/act/\d{4}-\d{2}-\d{2}/ch\d+)(?:/|$)")


def law_references(section):
    """Retain references in the printed law, editorial notes and quoted material.
    A pointer may cite a law that provides context or defines a term."""
    for child in section:
        element_kind = tag(child)
        for element in child.iter():
            for attribute in ("href","origin"):
                uri = element.get(attribute,"")
                if match := LAW.match(uri):
                    yield f"/us/pl/{match[1]}/{match[2]}",element_kind,attribute
                elif match := DATED_ACT.match(uri):
                    yield match[1],element_kind,attribute


def law_coverage(cache, cutoff, audience, release, program, include_rows):
    from public_law_evidence import catalog
    source = release_source(release)
    if not available([source], cutoff, audience):
        return {"status":"unresolved_at_cutoff", "audience":audience, "as_of":cutoff}
    refs = defaultdict(lambda: {"sections":set(),"kinds":Counter()})
    for family, section in verified_sections(cache, source):
        if program and family != program:
            continue
        for ref, element_kind, attribute in law_references(section):
            refs[ref]["sections"].add(section.get("identifier"))
            refs[ref]["kinds"][element_kind+"/"+attribute] += 1
    registered = {r["reference"]:r for r in catalog() if r[audience + "_by"] <= cutoff}
    result = {"status":"available","as_of":cutoff,"audience":audience,"source":source["url"],
              "edition_sha256":source["sha256"],
              "numbered_public_law_references":sum(r.startswith("/us/pl/") for r in refs),
              "dated_act_and_chapter_references":sum(r.startswith("/us/act/") for r in refs),
              "references_with_verified_govinfo_enactment":len(refs.keys() & registered.keys()),
              "references_without_archived_enactment":sorted(refs.keys() - registered.keys()),
              "individual_rule_applicability":"unassessed"}
    if include_rows:
        result["references"] = [
            {"reference":ref,"code_sections":sorted(refs[ref]["sections"]),"mention_counts":refs[ref]["kinds"],
             "archived_enactment":registered.get(ref)} for ref in sorted(refs)]
    return result


def canonical(number):
    return number.replace("–","-").replace("—","-").strip()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", required=True, type=Path)
    ap.add_argument("--as-of",required=True)
    ap.add_argument("--audience",choices=["reviewer","public"],default="reviewer")
    ap.add_argument("--program",choices=["Medicare","Medicaid"])
    ap.add_argument("--section",help="42 USC section number, such as 1395w-114")
    ap.add_argument("--law",help="Explicit Public Law reference, such as 119-75")
    ap.add_argument("--year",type=int,help="Year heading in the editorial amendments note")
    ap.add_argument("--kind",choices=["amendment","source_credit",*sorted(TIME_TOPICS)])
    ap.add_argument("--jsonl",action="store_true",help="Return matching records and their literal referenced targets")
    ap.add_argument("--release",choices=RELEASES,help="Edition to inspect, default 119-154")
    ap.add_argument("--compare",action="store_true",help="Compare normalized section text and selected historical notes in both editions")
    ap.add_argument("--law-coverage",action="store_true",help="Match all explicit public-law and dated-Act references to verified GovInfo enactments")
    ap.add_argument("--law-rows",action="store_true",help="Include each public law, its sections and matched source IDs")
    a=ap.parse_args()
    if a.law_rows and not a.law_coverage:
        ap.error("--law-rows requires --law-coverage")
    if a.law_coverage:
        if a.compare or a.section or a.kind or a.law or a.year or a.jsonl:
            ap.error("--law-coverage can be filtered by program and release")
        result=law_coverage(a.cache,a.as_of,a.audience,a.release or DEFAULT_RELEASE,a.program,a.law_rows)
        print(json.dumps(result,indent=2))
        sys.exit(0 if result["status"] == "available" else 3)
    if a.compare:
        if a.law or a.year or a.kind or a.jsonl or a.release:
            ap.error("--compare can be filtered by program or section")
        result=compare(a.cache,a.as_of,a.audience,a.program,a.section)
        print(json.dumps(result,indent=2,ensure_ascii=False))
        sys.exit(0 if result["status"] == "compared" else 3)
    if a.law and not re.fullmatch(r"\d+-\d+",a.law):
        ap.error("Use Congress and public law number, such as 119-75.")
    sys.exit(inventory(a.cache,a.as_of,a.audience,a.program,a.section,a.law,a.year,a.kind,a.jsonl,a.release or DEFAULT_RELEASE))
