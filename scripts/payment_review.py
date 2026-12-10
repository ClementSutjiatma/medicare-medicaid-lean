"""Review scoped payment methods against event dates and a separate knowledge cutoff."""
import argparse
import hashlib
from datetime import date
import json
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "docs" / "payment-models"
FAMILIES = {"Medicare", "Medicaid", "CHIP", "BHP", "TRICARE", "VA", "IHS/Tribal", "Independent"}


def civil_day(value):
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError(f"Use YYYY-MM-DD for dates: {value}")
    return parsed


def validate_edition_history(method, sources):
    names = set()
    events = {link["event"] for link in [*method["requirements"], *method.get("source_series", [])]}
    for series in method.get("edition_history", []):
        name, entries = series["name"], series["entries"]
        if not name or name in names or series["event"] not in events or not entries:
            raise ValueError(f"{method['id']}: invalid historical series {name!r}")
        names.add(name)
        parents = {}
        for entry in entries:
            key = entry["source"]
            if key in parents or key not in sources:
                raise ValueError(f"{name}: duplicate or unknown edition {key}")
            if civil_day(entry["applicable_from"]) >= civil_day(entry["applicable_until"]):
                raise ValueError(f"{name}: invalid applicability interval")
            if any(not isinstance(entry[k], str) or not entry[k].strip()
                   for k in ("value", "unit", "publication_status")):
                raise ValueError(f"{name}: historical value, unit and publication status required")
            parents[key] = entry.get("supersedes")
        for key in parents:
            visited = set()
            while key is not None:
                if key in visited or key not in parents:
                    raise ValueError(f"{name}: invalid supersession chain at {key}")
                visited.add(key)
                key = parents[key]


def read_registry(directory=REGISTRY):
    sources, methods = {}, {}
    for path in sorted(directory.glob("*.json")):
        document = json.loads(path.read_text())
        for row in document["sources"]:
            key = row["id"]
            if key in sources:
                raise ValueError(f"Duplicate source edition {key}")
            for field in ("edition", "issuer", "role", "pinpoint", "url", "window_note"):
                if not row[field]:
                    raise ValueError(f"{key}: missing {field}")
            if not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]):
                raise ValueError(f"{key}: invalid source SHA-256")
            start, end = row["effective_from"], row["effective_until"]
            first, stop = row["reviewed_from"], row["reviewed_until"]
            for bound in (start, end, first, stop, row.get("approved_on")):
                if bound is not None:
                    civil_day(bound)
            if start and end and start >= end:
                raise ValueError(f"{key}: empty or reversed effective interval")
            if not first or not stop or first >= stop:
                raise ValueError(f"{key}: an evidenced review window must be finite and nonempty")
            if (start and first < start) or (end and stop > end):
                raise ValueError(f"{key}: review exceeds the legal interval")
            for field in ("reviewer_by", "public_by"):
                observation = row[field]
                if observation is not None:
                    civil_day(observation["date"])
                    if not observation["evidence"].strip():
                        raise ValueError(f"{key}: {field} requires dated evidence")
            sources[key] = row
        for method in document["methods"]:
            key = method["id"]
            if key in methods or not method["families"] or not set(method["families"]) <= FAMILIES:
                raise ValueError(f"{key}: duplicate method or invalid program family")
            if not (method["requirements"] or method.get("source_series")) or not method["scope"] or not method["lean"]:
                raise ValueError(f"{key}: missing method scope or dependencies")
            methods[key] = method
    for method in methods.values():
        if len(method["inputs"]) != len(set(method["inputs"])):
            raise ValueError(f"{method['id']}: duplicated payment input")
        if not set(method.get("input_defaults", {})) <= set(method["inputs"]):
            raise ValueError(f"{method['id']}: unknown input with a default")
        for key in method.get("validation_sources", []):
            if key not in sources:
                raise ValueError(f"{method['id']}: unknown validation source {key}")
        for dep in method["requirements"]:
            if dep["source"] not in sources or not dep["event"]:
                raise ValueError(f"{method['id']}: invalid source or event {dep}")
        for series in method.get("source_series", []):
            ids = series["editions"]
            if not series["event"] or not ids or len(set(ids)) != len(ids) or not set(ids) <= sources.keys():
                raise ValueError(f"{method['id']}: invalid edition series")
            periods = sorted((sources[k]["reviewed_from"], sources[k]["reviewed_until"]) for k in ids)
            if any(later[0] < earlier[1] for earlier, later in zip(periods, periods[1:])):
                raise ValueError(f"{method['id']}: ambiguous overlapping release intervals")
        validate_edition_history(method, sources)
    return sources, methods


def select(method, sources, events, as_of, audience="reviewer"):
    cutoff = civil_day(as_of)
    if audience not in ("reviewer", "public"):
        raise ValueError("Choose the reviewer or public evidence record")
    triggers = {r["event"] for r in [*method["requirements"], *method.get("source_series", [])]}
    if set(events) != triggers:
        raise ValueError("Supply exactly these event dates: " + ", ".join(sorted(triggers)))
    event_days = {k: civil_day(v) for k, v in events.items()}
    basis = []
    missing = 0
    outside = []
    required = list(method["requirements"])
    unresolved_series = 0
    for series in method.get("source_series", []):
        event = series["event"]
        matches = [k for k in series["editions"]
                   if sources[k]["reviewed_from"] <= events[event] < sources[k]["reviewed_until"]]
        if len(matches) == 1:
            required.append({"event": event, "source": matches[0]})
        else:
            unresolved_series += 1
    for requirement in required:
        source = sources[requirement["source"]]
        observation = source[audience + "_by"]
        if observation is None or civil_day(observation["date"]) > cutoff:
            # Never return titles, bounds or text of withheld editions.
            missing += 1
            continue
        event = requirement["event"]
        start, end = source["reviewed_from"], source["reviewed_until"]
        if not start or not end or not civil_day(start) <= event_days[event] < civil_day(end):
            outside.append(source["id"])
            continue
        # Project only the selected audience's dated evidence. Acquisition or approval
        # may be known later than the evidence used in a historical reconstruction.
        basis.append({k: source[k] for k in ("id", "edition", "issuer", "role", "url", "pinpoint",
                                             "effective_from", "effective_until", "reviewed_from", "reviewed_until", "sha256")}
                     | {"event": event, "available_by": observation})
    ready = not missing and not outside and not unresolved_series
    return {"method": method["id"], "events": events, "knowledge_cutoff": as_of, "audience": audience,
            "status": "sources_selected" if ready else "unresolved",
            "required_sources_without_access_evidence_at_cutoff": missing,
            "sources_without_a_reviewed_interval_for_event": outside, "unresolved_release_series": unresolved_series, "basis": basis}


def published_editions(method, sources, events, as_of, audience):
    """Return accessible publications for this event, following documented replacements."""
    history = method.get("edition_history", [])
    if not history:
        raise ValueError(f"No publication history registered for {method['id']}")
    if audience not in ("public", "reviewer"):
        raise ValueError("Choose the reviewer or public evidence record")
    cutoff = civil_day(as_of)
    triggers = {series["event"] for series in history}
    if set(events) != triggers:
        raise ValueError("Supply exactly these event dates: " + ", ".join(sorted(triggers)))
    days = {k: civil_day(v) for k, v in events.items()}
    reports = []
    for series in history:
        visible = {}
        for entry in series["entries"]:
            key = entry["source"]
            source = sources[key]
            known = source[audience + "_by"]
            if known is None or civil_day(known["date"]) > cutoff:
                continue
            if not civil_day(entry["applicable_from"]) <= days[series["event"]] < civil_day(entry["applicable_until"]):
                continue
            visible[key] = {k: entry[k] for k in ("source", "applicable_from", "applicable_until",
                                                  "publication_status", "value", "unit")}
            visible[key].update(edition=source["edition"], url=source["url"], sha256=source["sha256"],
                                available_by=known["date"])
        superseded = set()
        for entry in series["entries"]:
            key, parent = entry["source"], entry.get("supersedes")
            if key in visible and parent in visible:
                visible[key]["supersedes"] = parent
                superseded.add(parent)
        candidates = visible.keys() - superseded
        selected = next(iter(candidates)) if len(candidates) == 1 else None
        reports.append(dict(series=series["name"], event=series["event"], editions=list(visible.values()),
                            selected_source=selected))
    return dict(method=method["id"], audience=audience, knowledge_cutoff=as_of, events=events,
                status="editions_selected" if all(r["selected_source"] for r in reports) else "unresolved",
                history=reports)


def corroboration(method, sources, as_of, audience):
    """Show separately linked retrospective material accessible to this audience."""
    cutoff = civil_day(as_of)
    if audience not in ("reviewer", "public"):
        raise ValueError("Choose the reviewer or public evidence record")
    records = []
    for key in method.get("validation_sources", []):
        source = sources[key]
        known = source[audience + "_by"]
        if known is None or civil_day(known["date"]) > cutoff:
            continue
        record = {k: source[k] for k in ("id", "edition", "issuer", "role", "url", "pinpoint", "sha256")}
        record["available_by"] = known
        if "reported_history" in source:
            record["reported_history"] = source["reported_history"]
        records.append(record)
    return {"method": method["id"], "audience": audience, "knowledge_cutoff": as_of,
            "available_validation_sources": records}


def review_claim_record(method, sources, events, cutoff, audience, path, identity, derived=None):
    """Run a supporting Lean decision on a record linked to the same payment case."""
    packet = select(method, sources, events, cutoff, audience)
    if packet["status"] != "sources_selected":
        return packet, None
    return evaluate_claim_record(method, events, cutoff, audience, json.loads(path.read_text()), identity, derived)


def evaluate_claim_record(method, events, cutoff, audience, record, identity, derived=None):
    """Evaluate a single in-memory snapshot; calculate enforces the source gate for every decision."""
    if not isinstance(record, dict) or record.keys() != set(identity) | {"inputs"}:
        raise ValueError("Claim record must contain its matching identifiers and inputs.")
    if any(record[key] != value for key, value in identity.items()):
        raise ValueError("Supporting record does not match the claim identifiers or dates.")
    derived = derived or {}
    inputs = record["inputs"]
    if not isinstance(inputs, dict) or set(inputs) != set(method["inputs"]) - derived.keys():
        raise ValueError("Supply precisely the supporting method's recorded inputs.")
    if any(not isinstance(value, str) for value in inputs.values()):
        raise ValueError("Use explicit text values for supporting claim facts.")
    command = [sys.executable, str(ROOT / "scripts/payment_review.py"), "calculate", method["id"],
               "--as-of", cutoff, "--audience", audience]
    for key, value in events.items():
        command.extend(["--event", f"{key}={value}"])
    for key, value in (inputs | derived).items():
        command.extend(["--input", f"{key}={value}"])
    packet = json.loads(subprocess.check_output(command, cwd=ROOT, text=True))
    packet["claim_identity"] = dict(identity)
    return packet, json.loads(packet["calculations"][0]["lean_output"])


def legacy_inventory():
    urls = json.loads((ROOT / "docs/sources.json").read_text())
    manifest = json.loads((ROOT / "docs/manifest.json").read_text())
    if urls.keys() != manifest.keys():
        raise ValueError("Legacy source catalogue and manifest have different paths")
    return [{"path": path, "url": urls[path], **manifest[path], "effective_from": None,
             "effective_until": None, "reviewer_by": None, "public_by": None}
            for path in sorted(manifest)]


def assignments(items):
    values = {}
    for item in items:
        name, equal, value = item.partition("=")
        if not equal or not name or not value or name in values:
            raise ValueError(f"Invalid or repeated argument: {item}")
        values[name] = value
    return values


def parse_events(items):
    events = assignments(items)
    for value in events.values():
        civil_day(value)
    return events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="List modeled methods, families and registered case dates")
    sub.add_parser("legacy", help="Export historical source inventory with unassessed dates")
    for command in ("review", "replay", "crossover", "calculate", "corroboration", "editions"):
        p = sub.add_parser(command)
        p.add_argument("--as-of", required=True, help="Latest evidenced source access allowed (YYYY-MM-DD)")
        p.add_argument("--audience", choices=("reviewer", "public"), default="reviewer")
        if command != "crossover":
            p.add_argument("method")
        if command == "calculate":
            p.add_argument("--input", action="append", default=[], help="NAME=VALUE for each input in the method (repeatable)")
        if command in ("review", "calculate", "editions"):
            p.add_argument("--event", action="append", required=True, help="EVENT=YYYY-MM-DD (repeatable)")
        if command == "crossover":
            p.add_argument("--service", required=True)
            p.add_argument("--medicaid-fee", type=int, help="State fee in cents. Omit for an unknown fee.")
            for option in ("approved", "medicare", "coinsurance"):
                p.add_argument("--" + option, type=int, required=True, help="Amount in whole US cents")
    args = parser.parse_args()
    if args.command == "legacy":
        print(json.dumps(legacy_inventory(), indent=2))
        return 0
    sources, methods = read_registry()
    cases = json.loads((ROOT / "checks/payment-cases.json").read_text())
    if methods.keys() != cases.keys():
        raise ValueError("Every registered method needs a replayable case")
    if args.command == "list":
        print(json.dumps([m | {"case": cases[m["id"]]} for m in methods.values()], indent=2))
        return 0
    name = "qmb-crossover" if args.command == "crossover" else args.method
    if name not in methods:
        raise ValueError(f"Unknown method {name}")
    if args.command == "editions":
        packet = published_editions(methods[name], sources, parse_events(args.event), args.as_of, args.audience)
        print(json.dumps(packet, indent=2))
        return 0 if packet["status"] == "editions_selected" else 3
    if args.command == "corroboration":
        print(json.dumps(corroboration(methods[name], sources, args.as_of, args.audience), indent=2))
        return 0
    if args.command in ("review", "calculate"):
        events = parse_events(args.event)
    elif args.command == "crossover":
        events = {"service": args.service}
    else:
        events = cases[name]["events"]
    result = select(methods[name], sources, events, args.as_of, args.audience)
    if result["status"] == "sources_selected":
        result["scope"] = methods[name]["scope"]
        result["lean_definition"] = methods[name]["lean"]
        result["toolchain"] = (ROOT / "lean-toolchain").read_text().strip()
        version = hashlib.sha256()
        files = [ROOT / "PaymentMain.lean", *sorted((ROOT / "scripts").glob("*.py")),
                 *sorted((ROOT / "Rules").glob("*.lean")),
                 *sorted(REGISTRY.glob("*.json")), ROOT / "checks/payment-cases.json", ROOT / "lean-toolchain"]
        for file in files:
            version.update(file.name.encode() + b"\0" + hashlib.sha256(file.read_bytes()).digest())
        result["model_and_registry_sha256"] = version.hexdigest()
    if result["status"] == "sources_selected" and args.command != "review":
        if args.command == "calculate":
            scenarios = {"supplied facts": assignments(args.input)}
        elif args.command == "crossover":
            scenarios = {"supplied facts": {"approved": args.approved, "medicare": args.medicare,
                         "coinsurance": args.coinsurance,
                         "medicaid_fee": "unknown" if args.medicaid_fee is None else args.medicaid_fee}}
        else:
            scenarios = cases[name]["examples"]
        result["calculations"] = []
        for label, facts in scenarios.items():
            fields = methods[name]["inputs"]
            facts = methods[name].get("input_defaults", {}) | facts
            if set(fields) != set(facts):
                raise ValueError("Supply exactly these inputs: " + ", ".join(fields))
            context = json.dumps({"as_of": args.as_of, "events": events, "audience": args.audience})
            cmd = ["lake", "--quiet", "exe", "payments", "review-context", context, name]
            cmd.extend(str(facts[field]) for field in fields)
            run = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, text=True, check=True)
            result["calculations"].append({"case": label, "inputs": facts, "lean_output": run.stdout.strip()})
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "sources_selected" else 3


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Payment review failed: {error}")
