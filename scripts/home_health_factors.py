"""Reconcile the CY 2025 HHVBP public agency percentage to field 30 of the HHA PSF."""
import argparse
from collections import Counter
import csv
from datetime import date
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

from payment_evidence import verify
from payment_review import read_registry, select

METHOD = "medicare-home-health-value-2025"
PDC = "hh-value-pdc-apr-20250423"
PSF = "hh-value-historical-psf-20261209"
OCTOBER_PSF = "hh-value-psf-october2025"
OCTOBER_MEMBER = "IPSF_HHA_2025-10-01.csv"
MEMBER = "HHVBP_Provider_PerformanceYear_2023.csv"
CCN = "CMS Certification Number (CCN)"
APP = "Adjusted Payment Percentage (APP)"
INELIGIBLE = ("HHA ineligible to receive an APR due to Medicare certification date and/or no or "
              "insufficient data on at least five measures to calculate a Total Performance Score (TPS).")


def public_rows(raw, wanted=None):
    entries = {}
    with ZipFile(raw) as archive, archive.open(MEMBER) as data, io.TextIOWrapper(data, encoding="utf-8-sig", newline="") as text:
        reader = csv.DictReader(text)
        for row in reader:
            raw_ccn = row[CCN]
            if not re.fullmatch(r"[0-9]{5,6}", raw_ccn):
                raise ValueError("Unrecognized agency identifier in the CMS archive")
            ccn = raw_ccn.zfill(6)
            if wanted is not None and ccn != wanted:
                continue
            status, factor = "unresolved", None
            percentage = row[APP]
            if row["Payment Year"] == "2025" and re.fullmatch(r"-?[0-9]+\.[0-9]{3}%", percentage):
                factor = 100000 + int(percentage[:-1].replace(".", ""))
                if 95000 <= factor <= 105000:
                    status = "numeric"
            elif row["Payment Year"] == percentage == "NA" and row["Footnote Payment Year"] == row["Footnote " + APP] == INELIGIBLE:
                status, factor = "ineligible", 100000
            if ccn in entries:
                raise ValueError(f"Duplicate agency {ccn} in the performance-year archive")
            entries[ccn] = dict(ccn=ccn, raw_ccn=raw_ccn, record_end_line=reader.line_num, percentage=percentage,
                                payment_year=row["Payment Year"], footnote=row["Footnote " + APP],
                                status=status, factor_100000=factor)
    return entries


def psf_rows(text, through, wanted=None, *, ccn_column="oscarNumber"):
    """Retain the latest effective record(s) in each MAC relationship, including termination."""
    by_mac = {}
    reader = csv.DictReader(text)
    for row in reader:
        ccn, mac = row[ccn_column], row["intermediaryNumber"]
        if row["providerType"] != "36" or (wanted is not None and ccn != wanted):
            continue
        effective = row["effectiveDate"]
        if not re.fullmatch(r"[0-9]{8}", effective) or effective > through:
            continue
        rows = by_mac.setdefault(ccn, {}).setdefault(mac, [])
        if rows and rows[0]["effective"] > effective:
            continue
        if rows and rows[0]["effective"] < effective:
            rows.clear()
        rows.append(dict(ccn=ccn, mac=mac, effective=effective, termination=row["terminationDate"],
                         value=row["specialProviderUpdateFactor"], last_updated=row["lastUpdated"],
                         record_end_line=reader.line_num))
    return by_mac


def reconcile(public, by_mac, through):
    if public is None or public["status"] not in {"numeric", "ineligible"}:
        return {"status": "public_percentage_unresolved", "publication": public}
    candidates = [row for rows in by_mac.values() for row in rows]
    result = dict(publication=public, provider_records=candidates)
    active = []
    for row in candidates:
        term = row["termination"]
        # Field 6 names the last day serviced by the outgoing MAC. CMS permits zero-fill.
        if term not in {"", "00000000"} and (not re.fullmatch(r"[0-9]{8}", term) or term < row["effective"]):
            return result | {"status": "termination_unresolved"}
        if term in {"", "00000000"} or term >= through:
            active.append(row)
    if not active:
        return result | {"status": "no_active_psf"}
    if any(r["effective"] < "20250101" for r in active):
        return result | {"status": "no_current_payment_year_factor"}
    factors = {r["value"] for r in active}
    if len(factors) != 1:
        return result | {"status": "ambiguous_active_psf"}
    value = factors.pop()
    if not re.fullmatch(r"[01]\.[0-9]{5}", value):
        return result | {"status": "psf_factor_unresolved"}
    psf_value = int(value.replace(".", ""))
    if not 95000 <= psf_value <= 105000:
        return result | {"status": "psf_factor_unresolved"}
    status = "matched" if psf_value == public["factor_100000"] else "sources_disagree"
    return result | {"status": status, "psf_factor_100000": psf_value}


def verified_rows(cache, selected, through, wanted=None):
    day = date.fromisoformat(through).strftime("%Y%m%d")
    def path(key):
        p = cache / selected[key]["sha256"]
        verify(p, selected[key]["sha256"])
        return p
    with path(PDC).open("rb") as raw:
        published = public_rows(raw, wanted)
    with path(PSF).open(encoding="utf-8-sig", newline="") as text:
        providers = psf_rows(text, day, wanted)
    return {ccn: reconcile(published.get(ccn), providers.get(ccn, {}), day)
            for ccn in ([wanted] if wanted is not None else sorted(published.keys() | providers.keys()))}


def compare_october(cache, source, through, rows, wanted=None):
    """Compare the same service-date records in the two independently pinned CMS exports."""
    path = cache / source["sha256"]
    verify(path, source["sha256"])
    day = date.fromisoformat(through).strftime("%Y%m%d")
    with ZipFile(path) as archive, archive.open(OCTOBER_MEMBER) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as text:
        earlier = psf_rows(text, day, wanted, ccn_column="providerCcn")
    comparisons = []
    for ccn, latest in sorted(rows.items()):
        if latest["status"] != "sources_disagree":
            continue
        original = reconcile(latest["publication"], earlier.get(ccn, {}), day)
        status = original["status"]
        if status == "sources_disagree":
            status = ("same_discrepancy" if latest["psf_factor_100000"] == original["psf_factor_100000"]
                      else "different_discrepancy")
        comparisons.append({"ccn": ccn, "october_comparison": status,
                            "public_factor_100000": latest["publication"]["factor_100000"],
                            "publication_record_end_line": latest["publication"]["record_end_line"],
                            "historical_factor_100000": latest["psf_factor_100000"],
                            "october_factor_100000": original.get("psf_factor_100000"),
                            "historical_provider_records": latest["provider_records"],
                            "october_provider_records": original["provider_records"]})
    return comparisons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--through", required=True)
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--audience", choices=["public", "reviewer"], default="reviewer")
    parser.add_argument("--ccn", help="One six-digit CCN. Omit for aggregate screening of the public and PSF files.")
    parser.add_argument("--compare-october", action="store_true",
                        help="Check each disagreement against the archived October 1, 2025 provider file.")
    parser.add_argument("--details", action="store_true",
                        help="Include one evidence record per disagreement in the October comparison.")
    args = parser.parse_args()
    if args.details and not args.compare_october:
        parser.error("--details requires --compare-october")
    if args.compare_october and args.through > "2025-10-01":
        parser.error("The October snapshot cannot establish later service-date records.")
    if args.ccn and not re.fullmatch(r"[0-9]{6}", args.ccn):
        parser.error("A six-digit agency CCN is required")
    sources, _ = read_registry()
    factors = {"id": METHOD, "requirements": [{"source": s, "event": "through"} for s in [PDC, PSF, "hh-value-psf-field30"]]}
    if args.compare_october:
        factors["requirements"].append({"source": OCTOBER_PSF, "event": "through"})
    packet = select(factors, sources, {"through": args.through}, args.as_of, args.audience)
    if packet["status"] != "sources_selected":
        print(json.dumps(packet, indent=2))
        return 3
    selected = {s["id"]: s for s in packet["basis"]}
    rows = verified_rows(args.cache, selected, args.through, args.ccn)
    if args.ccn:
        result = rows[args.ccn]
    else:
        totals = Counter(r["status"] for r in rows.values())
        matched = Counter(r["publication"]["status"] for r in rows.values() if r["status"] == "matched")
        differences = Counter(abs(r["psf_factor_100000"] - r["publication"]["factor_100000"])
                              for r in rows.values() if r["status"] == "sources_disagree")
        result = {"compared_ccns": len(rows), "status_counts": dict(sorted(totals.items())),
                  "matched_by_kind": matched, "absolute_difference_in_0_001_percentage_points": dict(sorted(differences.items()))}
    if args.compare_october:
        details = compare_october(args.cache, selected[OCTOBER_PSF], args.through, rows, args.ccn)
        result["october_comparison_counts"] = dict(sorted(Counter(d["october_comparison"] for d in details).items()))
        if args.details or args.ccn:
            result["october_comparisons"] = details
    print(json.dumps(packet | {"reconciliation": result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
