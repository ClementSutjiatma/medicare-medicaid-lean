"""Review a standard Iowa MD claim against both archived state schedule extracts."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import BadZipFile

from payment_review import ROOT, civil_day, read_registry, select
from published_fee import MEMBER, RELEASE, RVU_MEMBER, RVU_RELEASE, lookup_price, lookup_setting, verified_lookup, verified_member

STATE_RELEASE = "ia-md-schedule-2025-jan"
STATE_MEMBERS = tuple(f"January 2025 Fee Schedule/Files - {stamp}/C02.CSV"
                      for stamp in ("01062025", "01212025"))
HEADER = ["Prov Type", "Prov Desc", "Type Srvc", "Proc Code", "Desc", "Factor", "Factor Code",
          "Proc Modifier", "Eff Date", "End Date"]


def schedule_day(raw):
    if not re.fullmatch(r"[0-9]{8}", raw):
        raise ValueError("Malformed service-date bound in the state schedule")
    return date(int(raw[4:]), int(raw[:2]), int(raw[2:4]))


def active_rows(lines, service, target=None):
    """Collect the active blank-modifier medical rows; the two pinned CSVs use one physical line per record."""
    if next(csv.reader([next(lines).decode("latin-1")])) != HEADER:
        raise ValueError("Unrecognized Iowa physician schedule header")
    groups = {}
    for number, raw in enumerate(lines, 2):
        row = next(csv.reader([raw.decode("latin-1")], strict=True))
        if len(row) != len(HEADER):
            raise ValueError(f"Unexpected Iowa CSV layout at record {number}")
        provider, _, service_type, code, _, amount, factor, modifier, effective, end = row
        if provider != "02" or service_type != "1" or modifier or (target is not None and code != target):
            continue
        start = schedule_day(effective)
        last = None if end == "99999999" else schedule_day(end)
        if last is not None and start > last:
            raise ValueError(f"Reversed Iowa row interval at record {number}")
        if service < start or (last is not None and service > last):
            continue
        if not re.fullmatch(r"[0-9]+\.[0-9]{2}", amount):
            raise ValueError(f"Unexpected Iowa factor format at record {number}")
        groups.setdefault(code, []).append({
            "factor": factor, "factor_amount_hundredths": int(amount.replace(".", "")),
            "effective_from": start.isoformat(), "end_date_field": end,
            "at_finite_end": last == service, "one_based_record": number,
            "row_sha256_with_line_ending": hashlib.sha256(raw).hexdigest(),
        })
    return groups


def select_pair(records):
    """Require one ordinary dollar fee plus one explicit site differential, with no competing factor."""
    if sorted(r["factor"] for r in records) != ["F", "X"]:
        return None
    by_factor = {r["factor"]: r for r in records}
    if any(r["at_finite_end"] for r in records):
        return None
    if not 0 < by_factor["X"]["factor_amount_hundredths"] <= by_factor["F"]["factor_amount_hundredths"]:
        return None
    return by_factor


def select_state(snapshots, code, pos):
    if pos not in (11, 22):
        return {"status": "unresolved", "reason": "Reviewed POS are 11 and 22"}
    factor = "F" if pos == 11 else "X"
    pairs = [select_pair(groups.get(code, [])) for groups in snapshots]
    if any(pair is None for pair in pairs):
        return {"status": "unresolved", "reason": "Both extracts must show one active unmodified F/X pair, no competing factor, and 0 < X <= F before a finite row end"}
    def terms(pair):
        return [(pair[f]["factor_amount_hundredths"], pair[f]["effective_from"], pair[f]["end_date_field"])
                for f in ("F", "X")]
    if len(pairs) != 2 or terms(pairs[0]) != terms(pairs[1]):
        return {"status": "unresolved", "reason": "The two January extracts do not agree on the dated price pair"}
    return {"status": "matched", "provider_type": "02", "type_of_service": "1", "code": code, "modifier": "",
            "place_of_service": pos, "fee_cents": pairs[0][factor]["factor_amount_hundredths"],
            "rows": [dict(member=n, **p[factor]) for n, p in zip(STATE_MEMBERS, pairs)]}


def public_state_row(cache, sources, service, code, pos):
    digest = sources[STATE_RELEASE]["sha256"]
    snapshots = []
    for name in STATE_MEMBERS:
        with verified_member(cache / digest, digest, name) as stream:
            snapshots.append(active_rows(stream, service, code))
    return select_state(snapshots, code, pos) | {"release": STATE_RELEASE, "archive_sha256": digest}


def public_medicare_rows(cache, sources, code, pos, conditions):
    setting = "office" if pos == 11 else "facility"
    digest = sources[RELEASE]["sha256"]
    price = verified_lookup(cache / digest, digest, "05102", "00", code, setting)
    rows = {"price": price | {"release": RELEASE, "archive_sha256": digest}}
    if price["status"] != "matched":
        return "unresolved", rows
    rvu_digest = sources[RVU_RELEASE]["sha256"]
    with verified_member(cache / rvu_digest, rvu_digest, RVU_MEMBER) as stream:
        applicability = lookup_setting(stream, code, setting, price["pfs_status"])
    rows["setting"] = applicability | {"release": RVU_RELEASE, "archive_sha256": rvu_digest}
    if applicability["status"] != "matched":
        return "unresolved", rows
    if price["pfs_status"] == "T" and conditions != "yes":
        rows["reason"] = "Status T needs verified same-day billing conditions"
        return "unresolved", rows
    return "matched", rows


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("route", choices=("ffs", "qmb"))
    p.add_argument("--cache", required=True, type=Path)
    p.add_argument("--service", required=True)
    p.add_argument("--as-of", required=True)
    p.add_argument("--audience", choices=("public", "reviewer"), default="reviewer")
    p.add_argument("--code", required=True)
    p.add_argument("--place-of-service", type=int, required=True)
    p.add_argument("--coverage-program", choices=("medicaid-only", "full-qmb", "managed", "other", "unknown"), required=True)
    for field in ("coverage-from", "coverage-through", "age-years"):
        p.add_argument("--" + field, required=True, help="YYYYMMDD / whole years, or unknown")
    for field in ("enrolled-md", "clinical-coverage", "ordinary-billing", "coordination-clear"):
        p.add_argument("--" + field, choices=("yes", "no", "unknown"), required=True)
    p.add_argument("--charge-cents", type=int, required=True)
    p.add_argument("--medicare-status", choices=("assigned-deductible-met", "other", "unknown"))
    p.add_argument("--status-conditions", choices=("yes", "no", "unknown"), default="unknown",
                   help="For a Medicare T row, verify no other payable same-day PFS service by this provider")
    args = p.parse_args()
    if not re.fullmatch(r"[A-Z0-9]{5}", args.code) or args.charge_cents < 0:
        p.error("Supply one uppercase five-character billing code and nonnegative charge cents.")
    if args.route == "ffs" and args.medicare_status is not None:
        p.error("Medicare status only applies to QMB crossover.")
    return args


def inventory():
    """Count the available state/Medicare setting intersection with the same row filters as a claim."""
    p = argparse.ArgumentParser(description="Count January Iowa physician schedule rows available for review")
    p.add_argument("--cache", required=True, type=Path)
    p.add_argument("--service", required=True)
    p.add_argument("--as-of", required=True)
    p.add_argument("--audience", choices=("public", "reviewer"), default="reviewer")
    a = p.parse_args(sys.argv[2:])
    sources, methods = read_registry()
    review = select(methods["ia-md-schedule-qmb"], sources, {"service": a.service}, a.as_of, a.audience)
    if review["status"] != "sources_selected":
        print(json.dumps(review, indent=2))
        return 3
    state_hash = sources[STATE_RELEASE]["sha256"]
    snapshots = []
    for member in STATE_MEMBERS:
        with verified_member(a.cache / state_hash, state_hash, member) as stream:
            snapshots.append(active_rows(stream, civil_day(a.service)))
    state_codes = set(snapshots[0]) | set(snapshots[1])
    priced = {code for code in state_codes if select_state(snapshots, code, 11)["status"] == "matched"}
    rvu_hash = sources[RVU_RELEASE]["sha256"]
    national = defaultdict(list)
    with verified_member(a.cache / rvu_hash, rvu_hash, RVU_MEMBER) as rows:
        for raw in rows:
            code = raw.split(b",", 1)[0].decode("latin-1")
            if code in priced:
                national[code].append(raw)
    prices = defaultdict(list)
    price_hash = sources[RELEASE]["sha256"]
    with verified_member(a.cache / price_hash, price_hash, MEMBER) as rows:
        for raw in rows:
            if raw.startswith(b'"2025","05102","00",'):
                code = raw[21:26].decode("ascii")
                if code in priced:
                    prices[code].append(raw)
    by_setting = Counter()
    by_status = Counter()
    for code, rows in prices.items():
        eligible_status = None
        for setting in ("office", "facility"):
            fee = lookup_price(rows, "05102", "00", code, setting)
            if fee["status"] != "matched":
                continue
            status = fee["pfs_status"]
            if lookup_setting(national[code], code, setting, status)["status"] == "matched":
                eligible_status = status
                by_setting[setting] += 1
        if eligible_status:
            by_status[eligible_status] += 1
    review["counts"] = {"active_unmodified_md_medical_codes": len(state_codes),
                        "verified_iowa_code_pairs": len(priced), "verified_iowa_setting_prices": 2 * len(priced),
                        "crossover_codes_with_a_setting": sum(by_status.values()),
                        "crossover_codes_by_status": dict(by_status), "crossover_prices_by_setting": dict(by_setting)}
    print(json.dumps(review, indent=2))
    return 0


def main():
    if sys.argv[1:2] == ["inventory"]:
        return inventory()
    a = arguments()
    method = f"ia-md-schedule-{a.route}"
    sources, methods = read_registry()
    review = select(methods[method], sources, {"service": a.service}, a.as_of, a.audience)
    if review["status"] != "sources_selected":
        print(json.dumps(review, indent=2))
        return 3
    state = public_state_row(a.cache, sources, civil_day(a.service), a.code, a.place_of_service)
    receipts = {"state": state}
    facts = {key: getattr(a, key) for key in methods[method]["inputs"]
             if key not in ("state_fee_cents", "medicare_fee_cents", "medicare_status")}
    status = state["status"]
    if status == "matched":
        facts["state_fee_cents"] = state["fee_cents"]
        if a.route == "qmb":
            status, receipts["medicare"] = public_medicare_rows(a.cache, sources, a.code, a.place_of_service, a.status_conditions)
            if status == "matched":
                facts.update(medicare_fee_cents=receipts["medicare"]["price"]["fee_cents"],
                             medicare_status=a.medicare_status or "unknown")
    if status == "matched":
        cmd = [sys.executable, str(ROOT / "scripts/payment_review.py"), "calculate", method,
               "--as-of", a.as_of, "--audience", a.audience, "--event", f"service={a.service}"]
        for key, val in facts.items():
            cmd.extend(["--input", f"{key}={val}"])
        completed = subprocess.run(cmd, cwd=ROOT, text=True, check=True, stdout=subprocess.PIPE)
        review = json.loads(completed.stdout)
        ledger = json.loads(review["calculations"][0]["lean_output"])
        review["claim_decision"] = ledger
        status = "calculated" if ledger["status"] == "conditional_on_prices_and_facts" else "unresolved"
    review.update(calculation_status=status, verified_rows=receipts, status_conditions=a.status_conditions,
                  lookup_script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  medicare_reader_sha256=hashlib.sha256((ROOT / "scripts/published_fee.py").read_bytes()).hexdigest())
    print(json.dumps(review, indent=2))
    return 0 if status == "calculated" else 3


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, BadZipFile, csv.Error, subprocess.CalledProcessError) as exc:
        sys.exit(f"Iowa physician claim review failed: {exc}")
