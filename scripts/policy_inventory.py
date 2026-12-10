"""Query the checked-in Medicare/Medicaid source inventory and scoped Lean mappings.

Counts are per record kind. Section links describe specific provisions/editions.
An indexed section, amendment listing or source hash does not prove a payment rule.
"""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
from payment_review import ROOT, read_registry

LINKS = ROOT / "docs/policy-links.json"


def jurisdiction_name(label):
    return "U.S. Virgin Islands" if label.casefold() in {"us virgin islands", "u.s. virgin islands"} else label


def jurisdiction_summary(rows):
    """Count directory records and distinct jurisdiction-specific registry methods."""
    places = {}
    for row in rows:
        if row["kind"] not in {"directory-record", "method-source-link"} or row["jurisdiction"] == "federal":
            continue
        place = jurisdiction_name(row["jurisdiction"])
        result = places.setdefault(place, dict(amendments=0, waivers=0, methods=set()))
        if row["kind"] == "method-source-link":
            result["methods"].add(row["collection"])
        else:
            result[row["collection"]] += 1
    return [dict(jurisdiction=name, amendment_listings=r["amendments"], waiver_listings=r["waivers"],
                 state_specific_methods=sorted(r["methods"])) for name, r in sorted(places.items())]


def catalog():
    legacy = json.loads((ROOT / "docs/coverage.json").read_text())
    links = json.loads(LINKS.read_text())
    sources, methods = read_registry()
    urls = json.loads((ROOT / "docs/sources.json").read_text())
    manifest = json.loads((ROOT / "docs/manifest.json").read_text())
    for citation, entries in links["sections"].items():
        for ref in entries:
            if ref["method"] not in methods:
                raise ValueError(f"Unknown method for {citation}: {ref['method']}")
    for file in sorted((ROOT / "docs/federal-provisions").glob("part-*.jsonl")):
        with file.open() as stream:
            for line in stream:
                entry = json.loads(line)
                key, path = entry["citation"], entry["source"]
                if path.startswith(("ssa-18/", "ssa-19/")):
                    program = "Medicare" if path.startswith("ssa-18/") else "Medicaid"
                    layer, group = "statutes", "SSA XVIII" if program == "Medicare" else "SSA XIX"
                else:
                    match = re.match(r"^42 CFR (\d+)\.", key)
                    if not match:
                        continue
                    part = int(match[1])
                    if not 400 <= part <= 456:
                        continue
                    program = "Medicare" if part < 430 else "Medicaid"
                    layer, group = "federal-rules", f"42 CFR part {part}"
                scopes = links["sections"].get(key, [])
                yield dict(kind="indexed-section", id=key, heading=entry["heading"], programs=[program],
                           layer=layer, collection=group, jurisdiction="federal", source=urls.get(path),
                           source_sha256=manifest.get(path, {}).get("sha256"),
                           text_file=str(file.relative_to(ROOT)), text_blocks=len(entry["paragraphs"]),
                           status="partially-modeled" if key in legacy or scopes else "indexed-only",
                           baseline_scope=legacy.get(key), scoped_methods=scopes)
    for collection in ("amendments", "waivers"):
        with (ROOT / f"docs/{collection}.csv").open() as stream:
            for row in csv.DictReader(stream):
                yield dict(kind="directory-record", id=f"{collection}/{row['node']}", heading=row["title"],
                           programs=["Medicaid"], layer="state-materials", jurisdiction=row["jurisdiction"],
                           collection=collection, status="directory-only", source=row["index_page"],
                           document_links=row["linked_documents"].split(" | ") if row["linked_documents"] else [],
                           directory_effective_label=row["effective"], directory_approval_label=row["approved"])
    for path, url in urls.items():
        collection, _, filename = path.partition("/")
        if collection in ("benefits", "claims", "stateManual") or path == "context/MCD-downloads.html":
            program = "Medicaid" if collection == "stateManual" else "Medicare"
            layer, jurisdiction = "operational", "federal"
        elif collection == "states":
            program, layer, jurisdiction = "Medicaid", "state-materials", filename.split("/")[0].replace("-", " ")
        else:
            continue
        yield dict(kind="legacy-file", id=path, programs=[program], layer=layer, collection=collection,
                   jurisdiction=jurisdiction, status="manifested-file", source=url, **manifest[path])
    for key, method in methods.items():
        if not set(method["families"]) & {"Medicare", "Medicaid"}:
            continue
        dependencies = list(method["requirements"])
        for series in method.get("source_series", []):
            dependencies.extend({"source": k, "event": series["event"]} for k in series["editions"])
        for src in dependencies:
            s = sources[src["source"]]
            yield dict(kind="method-source-link", id=f"{key}/{s['id']}", programs=method["families"],
                       layer=links["source_layers"].get(s["id"], "unclassified"), collection=method["id"],
                       jurisdiction=links["jurisdictions"].get(key, "federal"),
                       status="scoped-executable", source=s["url"], edition=s["edition"],
                       sha256=s["sha256"], lean=method["lean"], event=src["event"], scope=method["scope"],
                       reviewed_from=s["reviewed_from"], reviewed_until=s["reviewed_until"],
                       reviewer_by=s["reviewer_by"], public_by=s["public_by"], approved_on=s.get("approved_on"),
                       effective_from=s["effective_from"], effective_until=s["effective_until"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("summary", "list", "jurisdictions"))
    parser.add_argument("--program", choices=("Medicare", "Medicaid"))
    parser.add_argument("--layer", choices=("statutes", "federal-rules", "state-materials", "operational", "unclassified"))
    parser.add_argument("--jurisdiction", help="Exact label, e.g. Iowa or federal")
    parser.add_argument("--status", help="e.g. indexed-only or partially-modeled")
    parser.add_argument("--match", help="Substring of ID, heading, or collection")
    parser.add_argument("--limit", type=int, help="Maximum list rows (default all)")
    args = parser.parse_args()
    if args.limit is not None and (args.limit < 0 or args.action != "list"):
        parser.error("--limit requires list and a nonnegative integer")
    if args.action == "jurisdictions":
        if args.layer or args.status or args.match:
            parser.error("Use list or summary to filter by layer, status or text.")
        rows = (row for row in catalog() if not args.program or args.program in row["programs"])
        places = jurisdiction_summary(rows)
        if args.jurisdiction:
            name = jurisdiction_name(args.jurisdiction).casefold()
            places = [r for r in places if r["jurisdiction"].casefold() == name]
        print(json.dumps(places, ensure_ascii=False, indent=2))
        return
    counts = Counter()
    for row in catalog():
        if args.program and args.program not in row["programs"]:
            continue
        if any(value and row[k].casefold() != value.casefold() for k, value in
               (("jurisdiction", args.jurisdiction), ("layer", args.layer), ("status", args.status))):
            continue
        if args.match and args.match.casefold() not in " ".join(str(row.get(k,"")) for k in ("id","heading","collection")).casefold():
            continue
        if args.action == "list":
            if args.limit is not None and counts["rows"] >= args.limit:
                break
            print(json.dumps(row, ensure_ascii=False))
            counts["rows"] += 1
        else:
            counts[(row["kind"], row["layer"], row["status"])] += 1
    if args.action == "summary":
        print(json.dumps([dict(kind=k, layer=l, status=s, count=n)
                          for (k,l,s),n in sorted(counts.items())], indent=2))


if __name__ == "__main__":
    main()
