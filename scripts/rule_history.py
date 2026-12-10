"""Replay public issue editions or the review team's observations for the CY 2025 PFS factor."""
import argparse
import json
from pathlib import Path

from payment_review import civil_day

ROOT = Path(__file__).resolve().parents[1]
SERIES_FILE = ROOT / "docs/payment-history/pfs-2025.json"


def load_series():
    series = json.loads(SERIES_FILE.read_text())
    final = series["final"]
    registry_file = ROOT / "docs/payment-models" / final["payment_source_file"]
    payment_sources = json.loads(registry_file.read_text())["sources"]
    matching = [s for s in payment_sources if s["id"] == final["payment_source_id"]]
    if len(matching) != 1:
        raise ValueError("Final edition must resolve to one registered payment source.")
    series["final"] = matching[0] | final
    return series


def usd_per_rvu(units):
    sign = "-" if units < 0 else ""
    dollars, fraction = divmod(abs(units), 10000)
    return f"{sign}{dollars}.{fraction:04}"


def visible_edition(source, cutoff, audience, stage):
    public = source["edition_public_by"]
    reviewer = source["reviewer_by"]
    if cutoff < civil_day(public["date"]):
        return None
    reviewer_has_source = reviewer is not None and civil_day(reviewer["date"]) <= cutoff
    if audience == "reviewer" and not reviewer_has_source:
        return None

    row = {k: source[k] for k in ("id", "edition", "issuer", "url", "pinpoint",
                                   "effective_from", "effective_until")}
    row.update(stage=stage, factor_usd_per_rvu=usd_per_rvu(source["factor_usd_1e4_per_rvu"]),
               edition_public_by=public)
    if stage == "proposed":
        row.update(legal_status="proposal_only", target_from=source["target_from"],
                   target_until=source["target_until"])
    else:
        row["legal_status"] = ("published_future_effective" if cutoff < civil_day(source["effective_from"])
                               else "final_rule")
    # A historical public edition and the specific bytes inspected in this review
    # have different evidence. Return the byte receipt only once it was observed.
    if reviewer_has_source:
        row["verified_bytes"] = {"sha256": source["sha256"], "observed_by": reviewer["date"]}
        if audience == "reviewer":
            row["reviewer_by"] = reviewer
    return row


def history(service, as_of, audience="reviewer", review_cutoff=None):
    day = civil_day(service)
    cutoff = civil_day(as_of)
    if review_cutoff is not None:
        cutoff = min(cutoff, civil_day(review_cutoff))
    if audience not in ("public", "reviewer"):
        raise ValueError("Audience must be public or reviewer.")
    series = load_series()
    result = {"series": series["series"], "service_date": service, "audience": audience,
              "knowledge_cutoff": cutoff.isoformat(), "status": "no_visible_edition",
              "editions": [], "final_factor_for_service_usd_per_rvu": None}
    if not civil_day(series["reviewed_from"]) <= day < civil_day(series["reviewed_until"]):
        result["status"] = "service_outside_reviewed_window"
        return result

    for stage in ("proposed", "final"):
        source = series[stage]
        edition = visible_edition(source, cutoff, audience, stage)
        if edition is None:
            continue
        if stage == "proposed":
            if not civil_day(source["target_from"]) <= day < civil_day(source["target_until"]):
                continue
            result["status"] = "proposal_only"
        else:
            if not civil_day(source["effective_from"]) <= day < civil_day(source["effective_until"]):
                continue
            if not civil_day(source["reviewed_from"]) <= day < civil_day(source["reviewed_until"]):
                continue
            result["status"] = "final_rule_for_service_date"
            result["final_factor_for_service_usd_per_rvu"] = edition["factor_usd_per_rvu"]
        result["editions"].append(edition)

    if len(result["editions"]) == 2:
        delta = series["final"]["factor_usd_1e4_per_rvu"] - series["proposed"]["factor_usd_1e4_per_rvu"]
        result["final_minus_proposed_usd_per_rvu"] = usd_per_rvu(delta)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", required=True, help="Civil date of the service")
    parser.add_argument("--as-of", required=True, help="Latest day evidence may enter the query")
    parser.add_argument("--audience", choices=("public", "reviewer"), default="reviewer")
    parser.add_argument("--review-cutoff", help="Optional earlier day limit for a historical review")
    args = parser.parse_args()
    try:
        result = history(args.service, args.as_of, args.audience, args.review_cutoff)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
