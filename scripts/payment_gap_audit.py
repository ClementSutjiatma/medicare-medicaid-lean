"""Check source coverage of the Medicare and Medicaid example events in the current registry."""
import argparse
from collections import Counter
import json

from payment_review import ROOT, civil_day, read_registry, select
from policy_inventory import LINKS, catalog, jurisdiction_summary


def audit(sources, methods, cases, cutoff):
    civil_day(cutoff)
    rows = []
    for key, method in sorted(methods.items()):
        if not {"Medicare", "Medicaid"}.intersection(method["families"]):
            continue
        events = cases[key]["events"]
        last_event = max(events.values())
        timing = "prospective" if last_event > cutoff else "on_or_before_cutoff"
        row = {"method": key, "events": events, "latest_event": last_event, "event_timing": timing,
               "examples": len(cases[key]["examples"]), "views": {}}
        for audience in ("reviewer", "public"):
            for label, day in (("at_latest_event", last_event), ("at_cutoff", cutoff)):
                if label == "at_latest_event" and timing == "prospective":
                    row["views"][f"{audience}_{label}"] = {"cutoff": None, "status": "event_after_review_cutoff"}
                    continue
                packet = select(method, sources, events, day, audience)
                row["views"][f"{audience}_{label}"] = {
                    "cutoff": day, "status": packet["status"],
                    "requirements_without_access_evidence": packet["required_sources_without_access_evidence_at_cutoff"],
                    "outside_reviewed_interval": len(packet["sources_without_a_reviewed_interval_for_event"]),
                    "unresolved_release_series": packet["unresolved_release_series"],
                }
        rows.append(row)
    statuses = {}
    for row in rows:
        for view, result in row["views"].items():
            statuses.setdefault(view, Counter())[result["status"]] += 1
    return {"review_cutoff": cutoff, "methods": len(rows), "examples": sum(r["examples"] for r in rows),
            "methods_by_event_timing": Counter(r["event_timing"] for r in rows),
            "source_packet_counts": statuses, "method_details": rows}


def crossover_reach(sources, methods, service, cutoff):
    civil_day(service)
    links = json.loads(LINKS.read_text())
    keys = links["topics"]["qmb_crossover"]
    places = {links["jurisdictions"][key] for key in keys}
    jurisdictions = {r["jurisdiction"] for r in jurisdiction_summary(catalog())}
    ready = [key for key in keys if
             select(methods[key], sources, {"service": service}, cutoff)["status"] == "sources_selected"]
    return {"service": service, "reviewer_cutoff": cutoff, "historical_methods": len(keys),
            "jurisdictions_with_historical_methods": sorted(places),
            "jurisdictions_without_a_registered_method": sorted(jurisdictions - places),
            "methods_selecting_sources_for_service": ready}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="ISO civil date for the retrospective comparison")
    parser.add_argument("--details", action="store_true", help="Show event dates and withheld source counts by method")
    parser.add_argument("--crossover-service", help="Inspect the QMB registry for a specific ISO service date")
    args = parser.parse_args()
    sources, methods = read_registry()
    cases = json.loads((ROOT / "checks/payment-cases.json").read_text())
    result = audit(sources, methods, cases, args.as_of)
    if args.crossover_service:
        result["qmb_crossover"] = crossover_reach(sources, methods, args.crossover_service, args.as_of)
    if not args.details:
        del result["method_details"]
    print(json.dumps(result, indent=2))
