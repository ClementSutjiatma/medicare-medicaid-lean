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


TERRITORIES = {"American Samoa", "Guam", "Northern Mariana Islands", "Puerto Rico", "U.S. Virgin Islands"}
MSP_SOURCE = "territorial-dsnp-cy27-fr"


def crossover_reach(sources, methods, service, cutoff, processing=None, audience="reviewer"):
    civil_day(service)
    civil_day(cutoff)
    supplied = {"service": service}
    if processing is not None:
        if civil_day(processing) < civil_day(service):
            raise ValueError("Processing cannot precede service.")
        supplied["processing"] = processing
    links = json.loads(LINKS.read_text())
    keys = links["topics"]["qmb_crossover"]
    places = {links["jurisdictions"][key] for key in keys}
    jurisdictions = {r["jurisdiction"] for r in jurisdiction_summary(catalog())}
    ready, missing = [], {}
    for key in keys:
        method = methods[key]
        events = {r["event"] for r in [*method["requirements"], *method.get("source_series", [])]}
        if needed := events - supplied.keys():
            missing[key] = sorted(needed)
            continue
        if select(method, sources, {k: supplied[k] for k in events}, cutoff, audience)["status"] == "sources_selected":
            ready.append(key)
    # Preamble observations concern the date of the report. They cannot establish
    # what a territory had adopted on a different service or processing date.
    source = sources[MSP_SOURCE]
    access = source[audience + "_by"]
    scope = {"status": "unresolved_at_cutoff"}
    if access and access["date"] <= cutoff:
        mandatory = jurisdictions - TERRITORIES
        scope = {
            "status": "source_available", "source": MSP_SOURCE, "public_report_on": source["issued_on"],
            "audience_access_by": access["date"], "mandatory_state_or_dc_jurisdictions": len(mandatory),
            "mandatory_jurisdictions_without_a_registered_method": sorted(mandatory - places),
            "optional_territorial_jurisdictions": sorted(TERRITORIES),
            "msp_adoption_reported_on_publication_date": "none of the five territories",
        }
    return {"service": service, "processing": processing, "audience": audience, "cutoff": cutoff,
            **({"reviewer_cutoff": cutoff} if audience == "reviewer" else {}),
            "historical_methods": len(keys), "jurisdictions_with_historical_methods": sorted(places),
            "jurisdictions_without_a_registered_method": sorted(jurisdictions - places),
            "methods_selecting_sources_for_service": ready, "methods_requiring_additional_event_dates": missing,
            "msp_scope": scope}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="ISO civil date for the retrospective comparison")
    parser.add_argument("--details", action="store_true", help="Show event dates and withheld source counts by method")
    parser.add_argument("--crossover-service", help="Inspect the QMB registry for a specific ISO service date")
    parser.add_argument("--crossover-processing", help="Independent claim-processing date, when known")
    parser.add_argument("--crossover-audience", choices=("reviewer", "public"), default="reviewer")
    args = parser.parse_args()
    if args.crossover_processing and not args.crossover_service:
        parser.error("--crossover-processing requires --crossover-service")
    sources, methods = read_registry()
    cases = json.loads((ROOT / "checks/payment-cases.json").read_text())
    result = audit(sources, methods, cases, args.as_of)
    if args.crossover_service:
        result["qmb_crossover"] = crossover_reach(sources, methods, args.crossover_service, args.as_of,
                                                  args.crossover_processing, args.crossover_audience)
    if not args.details:
        del result["method_details"]
    print(json.dumps(result, indent=2))
