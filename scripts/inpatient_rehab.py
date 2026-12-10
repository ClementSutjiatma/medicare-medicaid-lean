"""Price the FY 2025 IRF prospective component from CMS's CMG, wage and provider files."""
import argparse
import csv
from decimal import Decimal, localcontext, ROUND_HALF_UP
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import BadZipFile

from payment_review import ROOT, civil_day, evaluate_claim_record, read_registry, select
from published_fee import verified_member

METHOD = "medicare-irf-pps-fy2025"
OUTLIER_METHOD = "medicare-irf-outlier-fy2025"
RECONCILIATION_METHOD = "medicare-irf-outlier-reconciliation-fy2025"
CMG = ("irf-fy25-cmg", "508_Compliant_Files/FY25_FR_CMG_ALOS_STDEV_508.csv")
PSF = ("irf-psf-oct2025", "IPSF_IRF_2025-10-01.csv")
WAGE = "irf-fy25-corrected-wages"
WAGE_PREFIX = "508_Compliant_Files/FY2025-CN-WAGE-INDEX_Table"
FOUR = Decimal("0.0001")


class Unresolved(ValueError):
    """The selected official files do not establish a supported price."""


def decimal_value(value):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
        raise Unresolved("Missing or unsupported numeric field in a selected CMS row.")
    return Decimal(value)


def scaled(value):
    return int(value.quantize(FOUR, rounding=ROUND_HALF_UP) * 10000)


def find_cmg(rows, code, tier):
    header = next(rows)
    shift = {"1": 0, "2": 1, "3": 2, "none": 3}[tier]
    if header[0] != "CMG" or "Relative Weight" not in header[2+shift] or "Average Length of Stay" not in header[6+shift]:
        raise ValueError("Unexpected CMS CMG table columns.")
    hits = [(n, r) for n, r in enumerate(rows, 2) if r and r[0] == code]
    if len(hits) != 1 or code.startswith("5"):
        raise Unresolved("A unique ordinary initial-assessment CMG is required.")
    n, row = hits[0]
    weight, length = scaled(decimal_value(row[2+shift])), int(row[6+shift])
    if weight == 0 or length <= 0:
        raise Unresolved("No positive published weight and ALOS for the submitted tier.")
    return {"cmg": code, "tier": tier, "weight_10000": weight, "alos": length, "source_record": n}


def find_facility(rows, ccn, discharge):
    day = civil_day(discharge).strftime("%Y%m%d")
    header = next(rows)
    date_col = header.index("effectiveDate")
    if header[0] != "providerCcn":
        raise ValueError("Unexpected PSF columns.")
    candidates = [(row[date_col], n, row) for n, row in enumerate(rows, 2)
                  if row[0] == ccn and row[date_col] <= day]
    if not candidates:
        raise Unresolved("No dated IRF provider record for this CCN.")
    latest = max(c[0] for c in candidates)
    hits = [(n, row) for effective, n, row in candidates if effective == latest]
    if len(hits) != 1 or latest < "20241001":
        raise Unresolved("A unique FY 2025 provider row effective by discharge is required.")
    n, row = hits[0]
    r = {k: v.strip() for k, v in zip(header, row, strict=True)}
    if r["exportDate"] != "20251001" or (r["terminationDate"] and r["terminationDate"] <= day):
        raise Unresolved("The provider record requires termination or edition review.")
    if r["waiverIndicator"] != "N" or r["federalPpsBlend"] != "4":
        raise Unresolved("Only confirmed non-waiver, full federal IRF records are supported.")
    if r["specialPaymentIndicator"] or r["supplementalWageIndexIndicator"] not in ("", "1", "3"):
        raise Unresolved("A special wage override or unrecognized PSF indicator requires review.")
    if r["hospitalQualityIndicator"] not in ("1", ""):
        raise Unresolved("Unrecognized provider quality indicator.")
    return n, r


def find_wage(rows, cbsa, rural):
    column = 2 if rural else 3
    header = next(rows)
    if "Wage Index" not in header[column]:
        raise ValueError("Unexpected corrected wage table header.")
    hits = [(n, r) for n, r in enumerate(rows, 2) if r and r[0] == cbsa]
    if len(hits) != 1:
        raise Unresolved("The provider's geographic area has no unique corrected wage row.")
    n, r = hits[0]
    value = decimal_value(r[column].strip())
    if value <= 0:
        raise Unresolved("No positive wage for this area.")
    return n, value


def facility_factors(r, area_wage):
    wage = area_wage
    flag = r["supplementalWageIndexIndicator"]
    if flag in ("1", "3"):
        prior = decimal_value(r["supplementalWageIndex"])
        if not prior:
            raise Unresolved("A flagged record requires a positive prior wage index.")
        decline = ((wage-prior)/prior).quantize(FOUR, rounding=ROUND_HALF_UP)
        if decline < Decimal("-0.05"):
            wage = prior * Decimal("0.95")
    rural = len(r["cbsaActualGeographicLocation"]) == 2
    rural_factor = 11490 if rural else 10993 if flag == "3" else 10000
    ssi = decimal_value(r["supplementalSecurityIncomeRatio"])
    medicaid = decimal_value(r["medicaidRatio"])
    teaching = decimal_value(r["capitalIndirectMedicalEducationRatio"] or "0")
    if ssi > 1 or medicaid > 1:
        raise Unresolved("A PSF low-income ratio requires verification.")
    base = (ssi + medicaid).quantize(FOUR, rounding=ROUND_HALF_UP)
    with localcontext() as prec:
        # CMS BigDecimalUtils.pow uses MathContext(10) before four-decimal rounding.
        prec.prec = 10
        prec.rounding = ROUND_HALF_UP
        lip = (1 + base) ** Decimal("0.3177")
        teach = (1 + teaching) ** Decimal("1.0163")
    return {"quality": "full" if r["hospitalQualityIndicator"] == "1" else "reduced",
            "wage_10000": scaled(wage), "rural_10000": rural_factor,
            "lip_10000": scaled(lip - 1), "teaching_10000": scaled(teach - 1)}


def records(cache, sources, release, lookup, *args):
    key, member = release
    digest = sources[key]["sha256"]
    with verified_member(cache / digest, digest, member) as data:
        # These CMS files use multiline fields. Use one-based logical records including header.
        rows = csv.reader(io.TextIOWrapper(data, encoding="latin-1", newline=""), strict=True)
        result = lookup(rows, *args)
    return result, {"source": key, "sha256": digest, "member": member}


def official_facts(cache, sources, discharge, ccn, cmg, tier):
    if not re.fullmatch(r"[0-9A-Z]{6}", ccn) or not re.fullmatch(r"[0-9]{4}", cmg):
        raise ValueError("Use a six-character CCN and four-digit CMG, preserving leading zeroes.")
    c, c_ref = records(cache, sources, CMG, find_cmg, cmg, tier)
    (n, provider), p_ref = records(cache, sources, PSF, find_facility, ccn, discharge)
    cbsa = provider["cbsaActualGeographicLocation"]
    if not re.fullmatch(r"(?:[0-9]{2}|[0-9]{5})", cbsa):
        raise Unresolved("A two-digit rural or five-digit urban geographic location is required.")
    rural = len(cbsa) == 2
    member = WAGE_PREFIX + ("B" if rural else "A") + "_508.csv"
    (w, wage), w_ref = records(cache, sources, (WAGE, member), find_wage, cbsa, rural)
    factors = facility_factors(provider, wage)
    p_ref.update(record=n, ccn=ccn, effective=provider["effectiveDate"], last_updated=provider["lastUpdated"],
                 export=provider["exportDate"], supplemental_indicator=provider["supplementalWageIndexIndicator"],
                 supplemental_wage=provider["supplementalWageIndex"],
                 ssi=provider["supplementalSecurityIncomeRatio"], medicaid=provider["medicaidRatio"],
                 teaching_ratio=provider["capitalIndirectMedicalEducationRatio"],
                 operating_ccr=provider["operatingCostToChargeRatio"], quality=provider["hospitalQualityIndicator"])
    w_ref.update(record=w, area=cbsa, uncapped_wage=str(wage))
    c_ref.update(record=c["source_record"], tier=tier, cmg=cmg)
    return {"cmg": cmg, "weight_10000": c["weight_10000"], "alos": c["alos"], **factors}, [c_ref, p_ref, w_ref]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    for key in ("discharge", "as-of", "admission", "ccn", "cmg", "facts-record", "interruption"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--tier", choices=("none","1","2","3"), required=True)
    parser.add_argument("--disposition", choices=("home","transfer","expired","unknown"), required=True)
    parser.add_argument("--ordinary-facts", choices=("yes","other","unknown"), required=True)
    parser.add_argument("--audience", choices=("reviewer","public"), default="reviewer")
    parser.add_argument("--assessment-record", type=Path, help="Dated IRF-PAI response for this final Medicare-primary claim.")
    parser.add_argument("--covered-charges-cents", help="Run the outlier calculation using documented covered charges.")
    parser.add_argument("--ccr-basis", choices=("provider", "national-default", "approved-alternative", "unknown"))
    parser.add_argument("--approved-ccr-1000", help="Documented CMS-authorized alternative CCR in thousandths.")
    parser.add_argument("--outlier-indicator", help="CMS claim outlier special payment indicator.")
    parser.add_argument("--reconciliation", help="Date of the separate cost-report reconciliation action.")
    for key in ("period-from", "period-through", "weighted-prior-ccr-1000", "settled-ccr-1000",
                "period-outliers-cents", "paid-outlier-cents", "approval", "paid-claim", "settlement-record"):
        parser.add_argument("--" + key)
    a = parser.parse_args()
    sources, methods = read_registry()
    events = {"discharge": a.discharge}
    method = METHOD
    settlement_inputs = ("period_from", "period_through", "weighted_prior_ccr_1000", "settled_ccr_1000",
                         "period_outliers_cents", "paid_outlier_cents", "approval", "paid_claim", "settlement_record")
    if any(getattr(a, k) is not None for k in settlement_inputs) and not a.reconciliation:
        parser.error("Reconciliation facts require --reconciliation.")
    if a.covered_charges_cents is not None or a.reconciliation:
        method = OUTLIER_METHOD
        if a.reconciliation:
            events["reconciliation"] = a.reconciliation
            method = RECONCILIATION_METHOD
    elif a.outlier_indicator or a.ccr_basis or a.approved_ccr_1000:
        parser.error("Outlier facts require --covered-charges-cents.")
    if a.approved_ccr_1000 and a.ccr_basis != "approved-alternative":
        parser.error("--approved-ccr-1000 requires --ccr-basis approved-alternative.")
    pricing_method = methods[method]
    if a.assessment_record is not None:
        pricing_method = pricing_method | {"requirements": [*pricing_method["requirements"],
                          {"source": "irf-pai-hipps-positions", "event": "discharge"}]}
    packet = select(pricing_method, sources, events, a.as_of, a.audience)
    if packet["status"] != "sources_selected":
        print(json.dumps(packet, indent=2))
        return 3
    assessment_reviews = []
    if a.assessment_record is not None:
        if not (re.fullmatch(r"[0-9]{2}[TR][0-9]{3}", a.ccn) or
                (re.fullmatch(r"[0-9]{6}", a.ccn) and 3025 <= int(a.ccn[2:]) <= 3099)):
            parser.error("The CCN is outside the reviewed IRF final-claim assessment edit.")
        tiers = {"none":"A", "1":"B", "2":"C", "3":"D"}
        original = tiers[a.tier] + a.cmg
        derived = {"submitted_hipps":original, "priced_hipps":original, "components_cents":"assessment-only"}
        claim_date, separator, claim_id = a.facts_record.partition("/")
        if not separator or not claim_id.strip() or claim_id == "unknown" or "/" in claim_id:
            parser.error("An assessment-linked price requires --facts-record YYYY-MM-DD/claim-id.")
        civil_day(claim_date)
        identity = {"claim_id":claim_id, "ccn":a.ccn, "admission":a.admission,
                    "discharge":a.discharge, "submitted_hipps":original}
        assessment = methods["medicare-irf-pai-after-repeal"]
        assessment_events = {"discharge": a.discharge}
        availability = select(assessment, sources, assessment_events, a.as_of, a.audience)
        if availability["status"] != "sources_selected":
            print(json.dumps(packet | {"assessment_reviews": [availability],
                                       "calculation_status": "assessment_unresolved"}, indent=2))
            return 3
        record = json.loads(a.assessment_record.read_text())

        def check_assessment():
            review, decision = evaluate_claim_record(assessment, assessment_events, a.as_of, a.audience,
                                                     record, identity, derived)
            assessment_reviews.append(review)
            return decision
        decision = check_assessment()
        if decision and decision["status"] == "reprice_selected_hipps":
            derived["priced_hipps"] = decision["pricing_hipps"]
            decision = check_assessment()
        packet["assessment_reviews"] = assessment_reviews
        if decision is None or decision["status"] != "assessment_supported":
            print(json.dumps(packet | {"calculation_status":"assessment_unresolved"}, indent=2))
            return 3
        accepted = decision["pricing_hipps"]
        a.cmg = accepted[1:]
        a.tier = {code:tier for tier,code in tiers.items()}[accepted[0]]
    try:
        official, provenance = official_facts(a.cache, sources, a.discharge, a.ccn, a.cmg, a.tier)
    except Unresolved as exc:
        packet.update(calculation_status="unresolved", reason=str(exc))
        print(json.dumps(packet, indent=2))
        return 3
    facts = {k: ("unknown" if v is None else v) for k,v in vars(a).items()} | official
    if method != METHOD:
        if a.ccr_basis == "provider":
            ratio = provenance[1]["operating_ccr"]
            if re.fullmatch(r"[0-9](?:\.[0-9]{1,3})?", ratio):
                facts["ccr_1000"] = int(decimal_value(ratio) * 1000)
            else:
                facts["ccr_1000"] = "unknown"
        elif a.ccr_basis == "approved-alternative":
            facts["ccr_1000"] = facts["approved_ccr_1000"]
        else:
            facts["ccr_1000"] = "unknown"
    cmd = [sys.executable, str(ROOT / "scripts/payment_review.py"), "calculate", method,
           "--as-of", a.as_of, "--audience", a.audience]
    for event, day in events.items():
        cmd.extend(["--event", f"{event}={day}"])
    for key in methods[method]["inputs"]:
        cmd.extend(["--input", f"{key}={facts[key]}"])
    result = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
    if assessment_reviews:
        result["basis"] = packet["basis"]
        result["assessment_reviews"] = assessment_reviews
    result["source_rows"] = provenance
    output = result["calculations"][0]["lean_output"]
    unresolved = output.startswith("Unresolved")
    if method != METHOD and not unresolved:
        ledger = json.loads(output)
        result["irf_payment"] = ledger
        unresolved = ledger["status"] != "conditional_on_verified_claim"
    result["calculation_status"] = "unresolved" if unresolved else "conditional_component"
    print(json.dumps(result, indent=2))
    return 3 if unresolved else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (BadZipFile, KeyError, ValueError, OSError, csv.Error, subprocess.CalledProcessError) as exc:
        sys.exit(f"IRF pricing failed: {exc}")
