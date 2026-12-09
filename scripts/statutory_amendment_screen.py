"""Screen dated statutory citations in Titles XVIII and XIX for scoped review."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

from federal_corpus import (ACTS, ROOT, SUBS, available, checked_links, child, citation_key,
                           date_value, node_links, sha, tag, text_of, verified_xml, walk_act)
from payment_review import REGISTRY, read_registry
from public_law_evidence import catalog, verify_identity
from statutory_history import (DATED_ACT, DEFAULT_RELEASE, LAW, RELEASES, TIME_TOPICS, YEAR,
                               canonical, history, release_source, verified_sections)

PROGRAMS = {"govinfo-ssa-18": "Medicare", "govinfo-ssa-19": "Medicaid"}
TARGET = re.compile(r"\[\s*42\s+U\.S\.C\.?\s*([\da-zA-Z–— -]+?)\s*\]")
CHAIN = r"(?:\([a-zA-Z0-9]+\))+"
SINGLE_SELECTOR = re.compile(r"(Subsec\.)\s*(" + CHAIN + r")\.")
SCOPE_REF = re.compile(r"§\s*(\d+[a-zA-Z0-9]*(?:[-–—]\d+[a-zA-Z]*)?)\s*(" + CHAIN + r")")
SCOPE_SUBSECTION = re.compile(r"^Subsections?\s+(" + CHAIN + r"(?:\s+and\s+" + CHAIN + r")*)(?=[\s,.]|$)", re.I)
EDITION_FILES = ("docs/policy-links.json", "docs/federal-node-links.json")


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def law_id(target):
    if match := LAW.match(target or ""):
        return f"/us/pl/{match[1]}/{match[2]}"
    if match := DATED_ACT.match(target or ""):
        return match[1]
    return None


def direct_mapping(node):
    """Require one unambiguous directly printed citation; retain publisher conflicts."""
    notes = node.findall("./{*}editorialNote[@role='uscRef']")
    exact = [{"printed": text_of(note),
              "hrefs": [r.get("href") for r in note.findall(".//{*}ref")]} for note in notes]
    if len(exact) != 1 or not (m := TARGET.fullmatch(exact[0]["printed"])):
        return None, exact, "missing_or_unparsed_direct_uscRef"
    printed = "/us/usc/t42/s" + canonical(m[1]).replace(" ", "")
    if exact[0]["hrefs"] and {canonical(h or "") for h in exact[0]["hrefs"]} != {printed}:
        return None, exact, "printed_citation_and_href_disagree"
    return printed, exact, "direct_print_and_href" if exact[0]["hrefs"] else "direct_print_only"


def crosswalk(cache, sources, cutoff, include_node_links):
    rows, pins = [], defaultdict(list)
    links = node_links(sources, cutoff) if include_node_links else {}
    for source in sources:
        root = verified_xml(cache / source["sha256"], source["sha256"])
        expected_paths = set(links.get(source["id"], {}))
        for node, rec in walk_act(root, "/" + tag(root) + "[1]"):
            if rec["kind"] == "section":
                target, note, status = direct_mapping(node)
                rows.append({"program": PROGRAMS[source["id"]], "ssa_section": rec["section"],
                             "source_id": source["id"], "path": rec["path"],
                             "section_identifier": rec["identifier"], "usc_ref_notes": note,
                             "mapping_status": status, "uscode_key": target})
            if rec["path"] in expected_paths:
                matches = checked_links(links[source["id"]][rec["path"]], rec, text_of(node))
                for link in matches:
                    if rec["label"]:
                        pins[(rec["section"], link["method"])].append(
                            {"subdivision": rec["label"], "path": rec["path"],
                             "reviewed_on": link["reviewed_on"], "case": link["case"],
                             "text_sha256": sha(text_of(node)), "basis": "verified_project_node_link"})
                expected_paths.remove(rec["path"])
        if expected_paths:
            raise ValueError("Referenced SSA XML paths not found: " + ", ".join(sorted(expected_paths)))
    return rows, pins


def scope_targets(section, scope):
    numbers = {m[2] for m in SCOPE_REF.finditer(scope) if citation_key("SSA " + m[1]) == section}
    if m := SCOPE_SUBSECTION.match(scope):
        numbers.update(re.findall(CHAIN, m[1]))
    return sorted(numbers)


def selector(text):
    text = YEAR.sub("", text).strip()
    m = SINGLE_SELECTOR.match(text)
    if m:
        return m[2], m[0]
    # In compound labels the last selector can be shorthand, an interval or a
    # redesigned provision. Leave its full printed prefix for individual review.
    heading = re.match(r"(?:Subsecs?\.|Pars?\.|Cl\.|Subpars?\.)\s+[^.]{1,190}\.", text)
    return None, heading[0] if heading else None


def compare_subdivisions(target, links):
    groups = defaultdict(list)
    for link in links:
        pins = {p["subdivision"] for p in link["node_pins"]} | set(link["literal_scope_targets"])
        if not target:
            status = "amendment_subdivision_unresolved"
        elif target in pins:
            status = "same_subdivision"
        elif any(target.startswith(p) or p.startswith(target) for p in pins):
            status = "ancestor_or_descendant"
        elif pins:
            status = "different_from_literal_targets"
        else:
            status = "section_only"
        groups[status].append(link["method"])
    return {k: sorted(set(v)) for k, v in sorted(groups.items())}


def body_at(node, subdivision):
    if not subdivision:
        return None
    current = node
    for part in re.findall(r"\((\w+)\)", subdivision):
        choices = [e for e in current if tag(e) in SUBS and text_of(child(e, "num")) == f"({part})"]
        if len(choices) != 1:
            return None
        current = choices[0]
    text = text_of(current)
    return {"identifier": current.get("identifier"), "normalized_text_sha256": sha(text),
            "snippet": text[:650], "snippet_truncated": len(text) > 650}


def checked_law(row, cache, cutoff, audience):
    # Verify both original assets before admitting its cataloged enactment date.
    if row[audience + "_by"] > cutoff:
        return "original_unavailable_at_cutoff"
    try:
        for key in ("pdf", "metadata"):
            if file_hash(cache / row[key]["sha256"]) != row[key]["sha256"]:
                raise ValueError("GovInfo " + key + " digest mismatch for " + row["reference"])
        verify_identity(row, cache)
    except FileNotFoundError:
        return "original_missing_from_cache"
    return "verified_original"


def policy_index(pins):
    _, methods = read_registry()
    eligible = {k: m for k, m in methods.items() if {"Medicare", "Medicaid"} & set(m["families"])}
    sections = defaultdict(list)
    for key, links in json.loads((ROOT / EDITION_FILES[0]).read_text())["sections"].items():
        if not key.startswith("SSA "):
            continue
        section = citation_key(key)
        for link in links:
            if link["method"] not in methods:
                raise ValueError("Unknown linked method " + link["method"])
            if link["method"] in eligible:
                sections[section].append(dict(link, declared_section_key=key,
                    literal_scope_targets=scope_targets(section, link["scope"]),
                    node_pins=pins.get((section, link["method"]), [])))
    return eligible, sections


def project_digests():
    return {str(p.relative_to(ROOT)):file_hash(p) for p in
            [*(ROOT/f for f in EDITION_FILES), ROOT/"checks/payment-cases.json", *sorted(REGISTRY.glob("*.json"))]}


def review_receipt():
    return {"files_sha256":project_digests(),
            "reviewer_by":{"date":date.today().isoformat(),
                           "evidence":"Reviewer hashed the indicated project worktree files on this day."},
            "public_by":None}


def method_access(receipt, cutoff, audience):
    if not available([receipt], cutoff, audience):
        return "project_snapshot_unavailable_at_cutoff"
    if receipt["files_sha256"] != project_digests():
        return "project_snapshot_differs_from_worktree"
    return "matched_dated_project_snapshot"


def record_key(row):
    return {k: row[k] for k in ("kind", "locator", "text_sha256", "editorial_year")}


def run(cache, law_cache, start, end, cutoff, audience="reviewer", release=DEFAULT_RELEASE, method_receipt=None):
    if date_value(start) > date_value(end):
        raise ValueError("The enactment window must be ordered.")
    date_value(cutoff)
    collection = json.loads((ROOT / "docs/source-collections.json").read_text())
    sources = [s for s in collection if s["id"] in ACTS]
    if {s["id"] for s in sources} != ACTS or len(sources) != len(ACTS):
        raise ValueError("Missing or duplicate SSA editions.")
    code = release_source(release)
    result = {"enactment_from": start, "enactment_through": end, "audience": audience,
              "as_of": cutoff, "service_applicability": "unassessed",
              "code_current_through": code["current_through_date"], "code_archive_member":code["archive_member"],
              "sources": [{k:s[k] for k in ("id", "edition", "url", "sha256", "public_by", "reviewer_by")}
                          for s in [*sources, code]]}
    if not available([*sources, code], cutoff, audience):
        return dict(result, status="unresolved_at_cutoff")
    receipt = method_receipt if method_receipt is not None else review_receipt()
    access = method_access(receipt, cutoff, audience)
    compare_methods = access == "matched_dated_project_snapshot"
    result["project_method_snapshot"] = {"status":access, "reviewer_by":receipt.get("reviewer_by"),
        "public_by":receipt.get("public_by"), "matched_files_sha256":receipt["files_sha256"] if compare_methods else None}
    cross, pins = crosswalk(cache, sources, cutoff, compare_methods)
    methods, links = policy_index(pins) if compare_methods else ({}, {})
    by_usc = defaultdict(list)
    for row in cross:
        if row["uscode_key"]:
            by_usc[(row["program"],row["uscode_key"])].append(row)
    originals = {r["reference"]:r for r in catalog()}
    law_status = {}
    selected_laws = {}
    records, sections, unresolved = [], [], []
    unmatched_topics = Counter()
    seen = set()
    for program, node in verified_sections(cache, code):
        number = node.get("identifier")
        key = (program, canonical(number))
        if key in seen:
            raise ValueError("Duplicate canonical U.S. Code key: " + str(key))
        seen.add(key)
        mappings = by_usc.get(key, [])
        matched = mappings[0]["ssa_section"] if len(mappings) == 1 else None
        section_links = links.get(matched, [])
        omissions = []
        notes = node.findall("./{*}notes/{*}note")
        for i, note in enumerate(notes, 1):
            topic = note.get("topic")
            if topic not in TIME_TOPICS | {"amendments"}:
                unmatched_topics[topic or "(unspecified)"] += 1
                omissions.append({"locator": f"notes/note[{i}]", "topic":topic})
        counts = Counter()
        for rec in history(node):
            counts[rec["kind"]] += 1
            refs = {law_id(r["target"]) for r in rec["references"]} - {None}
            if not refs:
                unresolved.append({"section_id":number, **record_key(rec), "reason":"no_linked_law_in_record",
                                   "snippet":rec["text"][:140]})
                continue
            matched_laws = []
            for ref in sorted(refs):
                law = originals.get(ref)
                if law is None or law[audience + "_by"] > cutoff:
                    unresolved.append({"section_id":number, **record_key(rec), "reference":ref,
                        "reason":"unregistered_original" if law is None else "original_unavailable_at_cutoff"})
                    continue
                if not start <= law["law_date_in_catalog"] <= min(end, cutoff):
                    continue
                if ref not in law_status:
                    law_status[ref] = checked_law(law, law_cache, cutoff, audience)
                if law_status[ref] != "verified_original":
                    unresolved.append({"section_id":number, **record_key(rec), "reference":ref,
                                       "reason":law_status[ref]})
                    continue
                selected_laws[ref] = law
                matched_laws.append(ref)
            if not matched_laws:
                continue
            base = {"program":program, "section_id":number, "ssa_section":matched,
                    "matching_laws":matched_laws, **record_key(rec)}
            if rec["kind"] == "amendment":
                target, printed = selector(rec["text"])
                base.update(printed_selector=printed, parsed_subdivision=target,
                    subdivision_comparisons=compare_subdivisions(target, section_links) if compare_methods else None,
                    current_edition_body=body_at(node, target))
            # Keep the entire normalized editorial record, including context references.
            # These are citations within that paragraph; their operative role requires reading.
            records.append(dict(base, text=rec["text"], references=rec["references"],
                                dates_mentioned=rec["dates_mentioned"]))
        sections.append({"program":program, "section_id":number,
                         "ssa_mapping_candidates":[r["ssa_section"] for r in mappings],
                         "ssa_section":matched, "history_record_counts":dict(counts),
                         "other_note_topics":omissions})
    indexed = defaultdict(set)
    for s, rows in links.items():
        for row in rows:
            indexed[row["method"]].add(s)
    mapped_keys = {r["ssa_section"] for r in sections if r["ssa_section"]}
    for row in cross:
        row["joined_to_unique_code_section"] = row["ssa_section"] in mapped_keys
    if compare_methods and project_digests() != receipt["files_sha256"]:
        raise ValueError("Project inputs changed during the screen. Re-run against a stable checkout.")
    return dict(result, status="screened",
        counts={"act_sections":len(cross), "code_sections":len(sections),
                "uniquely_joined_act_sections":sum(r["joined_to_unique_code_section"] for r in cross),
                "registered_methods":len(methods) if compare_methods else None, "methods_with_joined_act_section":sum(
                    bool(indexed[k] & mapped_keys) for k in methods) if compare_methods else None,
                "matching_records_by_kind":dict(Counter(r["kind"] for r in records)),
                "undated_or_unavailable_records_by_reason":dict(Counter(r["reason"] for r in unresolved))},
        enactment_window_extends_beyond_code_release=end > code["current_through_date"],
        law_catalog_sha256=file_hash(ROOT/"docs/statutory-source-archive.json"),
        law_originals=selected_laws, ssa_crosswalk=cross, code_sections=sections,
        section_method_links=dict(links) if compare_methods else None,
        methods={k:{"families":m["families"], "lean":m["lean"], "scope":m["scope"],
                    "explicit_ssa_sections":sorted(indexed[k]),
                    "joined_ssa_sections":sorted(indexed[k] & mapped_keys)} for k,m in sorted(methods.items())} if compare_methods else None,
        records=records, unresolved_records=unresolved, omitted_note_topics=dict(unmatched_topics),
        limits=["OLRC amendment paragraphs and selected timing notes are separate from source-credit context.",
                "A cited law and a section-method link establish a review candidate only. A law can be mentioned for context.",
                "Current-edition body snippets can incorporate later amendments and do not establish historical effectiveness.",
                "Unparsed subdivision lists, unavailable originals, unlinked sections and nonselected notes require review.",
                "Uncodified enactments, amendments absent from the edition, pending bills, regulations, state policies and reported errors are outside this screen."])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path, help="Verified federal XML cache")
    parser.add_argument("--law-cache", type=Path, help="GovInfo law PDF and MODS cache, defaults to --cache")
    parser.add_argument("--enacted-from", required=True)
    parser.add_argument("--enacted-through", required=True)
    parser.add_argument("--as-of", required=True, help="Evidence cutoff for the selected audience")
    parser.add_argument("--audience", choices=("reviewer","public"), default="reviewer")
    parser.add_argument("--release", choices=RELEASES, default=DEFAULT_RELEASE)
    parser.add_argument("--method-receipt", type=Path, help="Dated project manifest to verify against this checkout")
    parser.add_argument("--save-reviewer-receipt", type=Path, help="Save a digest receipt for the currently observed worktree")
    args = parser.parse_args()
    try:
        receipt = json.loads(args.method_receipt.read_text()) if args.method_receipt else None
        if args.save_reviewer_receipt:
            snapshot = review_receipt()
            with args.save_reviewer_receipt.open("x") as stream:
                json.dump(snapshot,stream,indent=2)
                stream.write("\n")
            if receipt is None:
                receipt = snapshot
        report = run(args.cache, args.law_cache or args.cache, args.enacted_from, args.enacted_through,
                     args.as_of, args.audience, args.release, receipt)
    except (ValueError, OSError, ET.ParseError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")
    json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0 if report["status"] == "screened" else 3


if __name__ == "__main__":
    sys.exit(main())
