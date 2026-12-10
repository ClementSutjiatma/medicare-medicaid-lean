"""Check source coverage of the Medicare and Medicaid example events in the current registry."""
import argparse
from collections import Counter
import hashlib
import json

from payment_review import ROOT, civil_day, parse_events, read_registry, select
from policy_inventory import LINKS, catalog, jurisdiction_summary


def checkout_provenance():
    """Fingerprint today's method definitions and case dates even for an earlier source cutoff."""
    from statutory_amendment_screen import project_digests
    files = project_digests()
    encoded = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    return {"basis": "present_checkout", "sha256": hashlib.sha256(encoded).hexdigest(),
            "file_count": len(files), "files_sha256": files}


def source_coverage(details=False):
    """Describe the checked-out source inventory independently of the case knowledge cutoff."""
    rows = list(catalog())
    counts = Counter((r["layer"], r["kind"], r["status"]) for r in rows)
    fingerprint = hashlib.sha256()
    for row in rows:
        fingerprint.update(json.dumps(row, sort_keys=True, separators=(",", ":")).encode() + b"\n")
    result = {
        "basis": "present_checkout",
        "catalog_sha256": fingerprint.hexdigest(),
        "complete_coverage_established": False,
        "counts": [{"layer": layer, "kind": kind, "status": status, "records": count}
                   for (layer, kind, status), count in sorted(counts.items())],
    }
    if details:
        result["federal_sections"] = [r for r in rows if r["kind"] == "indexed-section"]
        result["jurisdictions"] = jurisdiction_summary(rows)
        result["operational_manifest"] = [r for r in rows if r["kind"] == "legacy-file" and r["layer"] == "operational"]
    return result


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


def crossover_method_status(method, sources, supplied, cutoff, audience):
    """Evaluate the dates actually supplied. Missing events never receive a proxy date."""
    requirements = method["requirements"]
    series = method.get("source_series", [])
    triggers = {r["event"] for r in [*requirements, *series]}
    present = {k: v for k, v in supplied.items() if k in triggers}
    pending = sorted(triggers - present.keys())
    # select() verifies active release and audience evidence together on each event.
    partial = method | {"requirements": [r for r in requirements if r["event"] in present],
                        "source_series": [r for r in series if r["event"] in present]}
    packet = select(partial, sources, present, cutoff, audience)
    if packet["status"] != "sources_selected":
        status = "supplied_events_unresolved"
    elif pending:
        status = "additional_events_required"
    else:
        status = "sources_selected"
    return {"method": method["id"], "status": status, "uses_service_date": "service" in triggers,
            "events_checked": present, "events_needed": pending,
            "unavailable_requirements": packet["required_sources_without_access_evidence_at_cutoff"],
            "outside_reviewed_interval": packet["sources_without_a_reviewed_interval_for_event"],
            "unresolved_release_series": packet["unresolved_release_series"]}


def crossover_reach(sources, methods, service, cutoff, processing=None, audience="reviewer",
                    additional_events=None, details=False):
    civil_day(service)
    civil_day(cutoff)
    supplied = {"service": service}
    if processing is not None:
        if civil_day(processing) < civil_day(service):
            raise ValueError("Processing cannot precede service.")
        supplied["processing"] = processing
    links = json.loads(LINKS.read_text())
    keys = links["topics"]["qmb_crossover"]
    extra = additional_events or {}
    triggers = {r["event"] for key in keys for r in
                [*methods[key]["requirements"], *methods[key].get("source_series", [])]}
    if extra.keys() - triggers or extra.keys() & {"service","processing"}:
        raise ValueError("Use the service and processing options for those dates. Other events must be registered crossover triggers.")
    for value in extra.values():
        civil_day(value)
    supplied.update(extra)
    places = {links["jurisdictions"][key] for key in keys}
    jurisdictions = {r["jurisdiction"] for r in jurisdiction_summary(catalog())}
    ready, missing = [], {}
    assessments = {j: [] for j in sorted(jurisdictions)}
    for key in keys:
        item = crossover_method_status(methods[key], sources, supplied, cutoff, audience)
        assessments[links["jurisdictions"][key]].append(item)
        if item["events_needed"]:
            missing[key] = item["events_needed"]
        if item["status"] == "sources_selected" and item["uses_service_date"]:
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
            "msp_scope": scope,
            **({"supplied_events":supplied, "jurisdiction_details":assessments,
                "methods_selecting_sources_for_supplied_events":sorted(
                    r["method"] for rows in assessments.values() for r in rows if r["status"] == "sources_selected"),
                "jurisdictions_with_service_sources_selected":sorted(
                    j for j, rows in assessments.items() if any(
                        r["uses_service_date"] and r["status"] == "sources_selected" for r in rows)),
                "method_status_counts":dict(Counter(r["status"] for rows in assessments.values() for r in rows))}
               if details or extra else {})}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="ISO civil date for the retrospective comparison")
    parser.add_argument("--details", action="store_true", help="Show event dates and withheld source counts by method")
    parser.add_argument("--source-coverage", action="store_true", help="Count the checked-out four-layer source inventory. Add --details for individual federal sections, jurisdiction summaries and operational files.")
    parser.add_argument("--crossover-service", help="Inspect the QMB registry for a specific ISO service date")
    parser.add_argument("--crossover-processing", help="Independent claim-processing date, when known")
    parser.add_argument("--crossover-event", action="append", default=[], metavar="NAME=DATE",
                        help="Additional documented event such as payment or state_receipt (repeatable)")
    parser.add_argument("--crossover-audience", choices=("reviewer", "public"), default="reviewer")
    args = parser.parse_args()
    if (args.crossover_processing or args.crossover_event) and not args.crossover_service:
        parser.error("Additional crossover event dates require --crossover-service")
    sources, methods = read_registry()
    cases = json.loads((ROOT / "checks/payment-cases.json").read_text())
    result = audit(sources, methods, cases, args.as_of)
    result["method_inventory"] = checkout_provenance()
    if not args.details:
        del result["method_inventory"]["files_sha256"]
    if args.source_coverage:
        result["source_coverage"] = source_coverage(args.details)
    if args.crossover_service:
        result["qmb_crossover"] = crossover_reach(sources, methods, args.crossover_service, args.as_of,
                                                  args.crossover_processing, args.crossover_audience,
                                                  parse_events(args.crossover_event), args.details)
    if not args.details:
        del result["method_details"]
    print(json.dumps(result, indent=2))
