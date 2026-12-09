"""Inventory five pinned federal XML editions. Access is separate from applicability."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ACTS = {"govinfo-ssa-18", "govinfo-ssa-19"}
VOLUMES = {f"govinfo-cfr42-2025-vol{i}" for i in (2, 3, 4)}
SUBS = {"subsection", "paragraph", "subparagraph", "clause", "subclause", "item", "subitem"}
CFR_PARAGRAPHS = {"P", "FP"}


def text_of(node):
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


def tag(node):
    return node.tag.rsplit("}", 1)[-1]


def child(node, name):
    return next((x for x in node if tag(x) == name), None)


def children_with_paths(node, path):
    counts = Counter()
    for e in node:
        name = tag(e)
        counts[name] += 1
        yield e, f"{path}/{name}[{counts[name]}]"


def citation_key(value):
    value = value.strip().replace("–", "-").replace("—", "-")
    if value.startswith("SSA"):
        value = re.sub(r"^SSA\s*§?\s*", "", value)
        return "SSA § " + re.sub(r"-0+(?=\d)", "-", value.upper())
    return " ".join(value.split())


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def date_value(raw):
    d = date.fromisoformat(raw)
    if d.isoformat() != raw:
        raise ValueError("Use a YYYY-MM-DD date.")
    return d


def available(sources, cutoff, audience):
    cutoff = date_value(cutoff)
    if audience not in ("reviewer", "public"):
        raise ValueError("Unknown source access audience")
    return all((record := s.get(audience + "_by")) and record.get("evidence", "").strip()
               and date_value(record["date"]) <= cutoff for s in sources)


def verified_xml(path, digest):
    with path.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != digest:
            raise ValueError(f"Source digest mismatch: {digest}")
        file.seek(0)
        try:
            return ET.parse(file).getroot()
        except ImportError as exc:
            raise ValueError("The Python XML parser is unavailable; use Python 3.11+ with a working Expat installation.") from exc


def walk_act(node, path, section=None, section_path="", labels=(), in_title=False):
    """Use the true nested USLM structure, retaining nodes even without number or ID."""
    name = tag(node)
    in_title = in_title or (name == "title" and node.get("identifier") is not None)
    if in_title and (name == "section" or name in SUBS or name == "p"):
        num = child(node, "num")
        number = (num.get("value") if num is not None else None) or None
        if name == "section":
            section = citation_key("SSA § " + number) if number else None
            section_path, labels = path, ()
        elif name in SUBS:
            labels += (number,)
        label = "".join(f"({v})" for v in labels) if labels and all(labels) and name != "p" else None
        yield node, dict(kind="section" if name == "section" else "subdivision" if name in SUBS else "paragraph-text",
                         section=section, path=path, section_path=section_path or None, xml_tag=name,
                         label=label, printed_number=number, identifier=node.get("identifier"),
                         heading=text_of(child(node, "heading")))
    for e, next_path in children_with_paths(node, path):
        yield from walk_act(e, next_path, section, section_path, labels, in_title)


def part_number(node):
    header = text_of(child(node, "HD")) or text_of(child(node, "RESERVED"))
    m = re.search(r"\bPART\s+(\d+)\b", header, re.I)
    if not m:
        raise ValueError(f"Unidentified CFR PART: {header!r}")
    return int(m[1])


def walk_cfr(node, path, part=None, section=None, section_path=""):
    name = tag(node)
    if name == "PART":
        part = part_number(node)
        if not 400 <= part <= 456:
            return
        yield node, dict(kind="part", part=part, section=None, path=path, section_path=None,
                         xml_tag="PART", label=str(part), printed_number=str(part), identifier=None,
                         heading=text_of(child(node, "HD")) or text_of(child(node, "RESERVED")))
    if part is not None and (name == "SECTION" or name in CFR_PARAGRAPHS):
        if name == "SECTION":
            number = re.sub(r"^§+\s*", "", text_of(child(node, "SECTNO"))) or None
            section = f"42 CFR {number}" if number else None
            section_path, label = path, None
        else:
            match = re.match(r"^(\([0-9a-zA-Z]+\)(?:\s*\([0-9a-zA-Z]+\))*)", text_of(node))
            label = re.sub(r"\s+", "", match[1]) if match else None
            number = label
        yield node, dict(kind="section" if name == "SECTION" else "paragraph-text", part=part,
                         section=section, path=path, section_path=section_path or None, xml_tag=name,
                         label=label, printed_number=number, identifier=None,
                         heading=text_of(child(node, "SUBJECT")) or text_of(child(node, "RESERVED")))
    for e, next_path in children_with_paths(node, path):
        yield from walk_cfr(e, next_path, part, section, section_path)


def scopes():
    legacy = json.loads((ROOT / "docs/coverage.json").read_text())
    methods = json.loads((ROOT / "docs/policy-links.json").read_text())["sections"]
    return ({citation_key(k): v for k, v in legacy.items()}, {citation_key(k): v for k, v in methods.items()})


def older_index():
    paths = json.loads((ROOT / "docs/sources.json").read_text())
    titles = defaultdict(set)
    for path in paths:
        m = re.fullmatch(r"ssa-(18|19)/([^/]+)\.htm", path)
        if m and re.match(r"\d", m[2]):
            titles["govinfo-ssa-" + m[1]].add(citation_key("SSA § " + m[2]))
    editions = defaultdict(set)
    for p in sorted((ROOT / "docs/federal-provisions").glob("part-*.jsonl")):
        with p.open() as file:
            for line in file:
                row = json.loads(line)
                m = re.match(r"^42 CFR (\d+)\.", row["citation"])
                if m and 400 <= int(m[1]) <= 456:
                    editions[row["source"]].add(citation_key(row["citation"]))
    return titles, editions


def matches(record, a):
    if a.source and record["source_id"] != a.source:
        return False
    if a.path and record["path"] != a.path:
        return False
    if a.identifier and record["identifier"] != a.identifier:
        return False
    if a.part is not None and record.get("part") != a.part:
        return False
    if a.section and record["section"] != citation_key(a.section):
        return False
    if a.subdivision:
        if a.subdivision not in (record["label"], record["relative_path"]):
            return False
    elif a.section and not (a.include_children or a.path or a.identifier) and record["kind"] != "section":
        return False
    return True


def node_links(sources, cutoff):
    """Return only dated project correspondences for the requested, verified editions."""
    from payment_review import read_registry
    _, methods = read_registry()
    cases = json.loads((ROOT / "checks/payment-cases.json").read_text())
    selected = {s["id"]: s for s in sources}
    by_source = defaultdict(dict)
    seen = set()
    for link in json.loads((ROOT / "docs/federal-node-links.json").read_text()):
        source = selected.get(link["source"])
        if source is None or date_value(link["reviewed_on"]) > date_value(cutoff):
            continue
        method = methods.get(link["method"])
        if (source["sha256"] != link["source_sha256"] or method is None
                or link["case"] not in cases[link["method"]]["examples"] or not link["scope"].strip()):
            raise ValueError(f"Stale federal node mapping for {link['source']} / {link['method']}")
        key = (link["source"], link["path"], link["method"], link["case"])
        if key in seen:
            raise ValueError(f"Duplicate federal node mapping: {key}")
        seen.add(key)
        by_source[link["source"]].setdefault(link["path"], []).append(link | {"lean": method["lean"]})
    return by_source


def checked_links(links, record, text):
    if any(link["text_sha256"] != sha(text) or link["section"] != record["section"] for link in links):
        raise ValueError(f"Federal node text or section changed at {record['path']}")
    return [{k: link[k] for k in ("method", "case", "lean", "reviewed_on", "scope")} for link in links]


def materialize(record, node, source, audience, base, refs, exact_links=()):
    text = text_of(node)
    key = record["section"]
    related = bool(key and (key in base or refs.get(key)))
    return record | {
        "url": source["url"], "source_sha256": source["sha256"], "edition": source["edition"],
        "available_by": source[audience + "_by"]["date"], "event_applicability": "unassessed",
        "path_sha256": sha(record["path"]), "text_sha256": sha(text), "text": text,
        "model_status": "related-section-has-scoped-model" if related else "no-section-model-link",
        "exact_node_model": "scoped-case-linked" if exact_links else "unassessed",
        "exact_node_links": list(exact_links), "related_baseline": base.get(key),
        "related_methods": refs.get(key, []),
    }


def inventory(a):
    manifest = json.loads((ROOT / "docs/source-collections.json").read_text())
    by_id = {s["id"]: s for s in manifest}
    if len(manifest) != len(by_id) or (ACTS | VOLUMES) - set(by_id):
        raise ValueError("Incomplete or duplicated federal source collection entries.")
    if a.source and a.source not in ACTS | VOLUMES:
        raise ValueError("Unknown federal collection ID.")
    sources = [by_id[k] for k in sorted({a.source} if a.source else ACTS | VOLUMES)]
    if not available(sources, a.as_of, a.audience):
        print(json.dumps(dict(status="unresolved", cutoff=a.as_of, audience=a.audience,
                              reason="Collection access is unestablished at cutoff.")))
        return 3
    correspondences = node_links(sources, a.as_of)
    base, refs = scopes()
    old_titles, old_editions = older_index()
    reports, result = {}, []
    parts, annual_sections = set(), set()
    count = 0
    for source in sources:
        sid = source["id"]
        root = verified_xml(a.cache / source["sha256"], source["sha256"])
        is_act = sid in ACTS
        stream = (walk_act if is_act else walk_cfr)(root, "/" + tag(root) + "[1]")
        kinds, missing_num, no_identifier, empty_text, no_section = (Counter() for _ in range(5))
        identifiers, sec_numbers = Counter(), set()
        linked, unlinked = 0, 0
        remaining_paths = dict(correspondences[sid])
        case_linked_kinds = Counter()
        for node, r in stream:
            r["source_id"] = sid
            r["relative_path"] = r["path"][len(r["section_path"])+1:] if r["section_path"] else None
            kind = r["kind"]
            kinds[kind] += 1
            if r["identifier"]:
                identifiers[r["identifier"]] += 1
            elif is_act:
                no_identifier[kind] += 1
            if r["printed_number"] is None:
                missing_num[kind] += 1
            if not text_of(node):
                empty_text[kind] += 1
            if not r["section"] and kind != "part":
                no_section[kind] += 1
            if kind == "part":
                parts.add(r["part"])
            if kind == "section":
                if r["section"]:
                    sec_numbers.add(r["section"])
                if r["section"] in base or refs.get(r["section"]):
                    linked += 1
                else:
                    unlinked += 1
            local = remaining_paths.pop(r["path"], [])
            exact_links = checked_links(local, r, text_of(node)) if local else []
            if exact_links:
                case_linked_kinds[kind] += 1
            node_status = "scoped-case-linked" if exact_links else "unassessed"
            if (a.query or a.jsonl) and (not a.node_status or node_status == a.node_status) and matches(r, a):
                row = materialize(r, node, source, a.audience, base, refs, exact_links)
                if a.jsonl:
                    print(json.dumps(row, ensure_ascii=False))
                else:
                    result.append(row)
                count += 1
        if remaining_paths:
            raise ValueError(f"Federal node mappings reference absent paths in {sid}: {sorted(remaining_paths)}")
        if not is_act:
            annual_sections.update(sec_numbers)
        duplicate = {k: v for k, v in identifiers.items() if v > 1}
        summary = dict(edition=source["edition"], url=source["url"], source_sha256=source["sha256"],
                       available_by=source[a.audience + "_by"]["date"], records=dict(kinds),
                       exact_nodes_with_scoped_case_by_kind=dict(case_linked_kinds),
                       section_labels=len(sec_numbers), without_printed_number=dict(missing_num),
                       empty_normalized_text=dict(empty_text), outside_identified_section=dict(no_section),
                       section_nodes_with_scoped_link=linked, section_nodes_without_scoped_link=unlinked)
        if is_act:
            summary.update(missing_uslm_identifier=dict(no_identifier), duplicate_identifiers=duplicate,
                           compilation_note=text_of(next((n for n in root.iter() if tag(n) == "editionNote"), None)),
                           compiled_sections_absent_from_legacy_paths=sorted(sec_numbers-old_titles[sid]),
                           legacy_paths_absent_from_compilation=sorted(old_titles[sid]-sec_numbers))
        reports[sid] = summary
    if a.jsonl:
        return 0 if count else 1
    if a.query:
        print(json.dumps(dict(status="matched" if result else "no_match", cutoff=a.as_of,
                              audience=a.audience, records=result), ensure_ascii=False, indent=2))
        return 0 if result else 1
    report = dict(status="inventory", cutoff=a.as_of, audience=a.audience, sources=reports)
    if not a.source or a.source in VOLUMES:
        report["published_part_nodes"] = sorted(parts)
        if not a.source:
            report["part_numbers_without_a_PART_node"] = sorted(set(range(400, 457))-parts)
            report["legacy_regulatory_editions"] = {k: dict(unique_section_labels=len(v),
                labels_only_in_legacy=len(v-annual_sections), labels_only_in_annual=len(annual_sections-v))
                for k,v in sorted(old_editions.items())}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--as-of", required=True)
    p.add_argument("--audience", choices=("public", "reviewer"), default="reviewer")
    p.add_argument("--source", help="Select one registered source collection")
    p.add_argument("--section", help="SSA § 1902 or 42 CFR 447.56; printed ranges are one record")
    p.add_argument("--subdivision", help="Printed label or exact section-relative XML path, e.g. P[3]")
    p.add_argument("--identifier", help="Exact source-reported USLM identifier; duplicates retained")
    p.add_argument("--path", help="Exact structural XML path; pair with --source")
    p.add_argument("--part", type=int, help="Filter this CFR part when exporting records")
    p.add_argument("--include-children", action="store_true", help="Return all records within matched section")
    p.add_argument("--jsonl", action="store_true", help="Stream matching records with text (all records if no filter)")
    p.add_argument("--node-status", choices=("scoped-case-linked", "unassessed"),
                   help="Stream exact-node case links or records without a reviewed node link.")
    a = p.parse_args()
    if a.node_status:
        a.include_children = True
        a.jsonl = True
    if a.subdivision and not a.section:
        p.error("Supply --section when selecting a subdivision.")
    if a.part is not None and not a.jsonl:
        p.error("Use --part with --jsonl to stream a complete part.")
    if a.part is not None and not 400 <= a.part <= 456:
        p.error("Covered scope is parts 400 through 456.")
    a.query = any((a.section, a.identifier, a.path))
    return inventory(a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, ET.ParseError) as e:
        sys.exit(f"Federal corpus inspection failed: {e}")
