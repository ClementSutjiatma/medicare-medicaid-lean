"""FY 2025 final Original Medicare inpatient psychiatric bill, from verified federal tables."""
import argparse
import csv
from decimal import Decimal, ROUND_HALF_UP, localcontext
import io
import json
from pathlib import Path
import re
import subprocess
import sys

from payment_review import ROOT, civil_day, read_registry, select
from published_fee import verified_member

METHOD = "medicare-ipf-pps-fy2025"
PSF, WAGE, CODES, FIRST, ECT = ("ipf-psf-20251001","ipf-wages-20241108","ipf-fy25-b3","ipf-fy25-b2","ipf-fy25-b1")

# Category identifiers used by the CMS Pricer. The published B-3 files supply the code and start date.
DIAG = {"Artificial Openings Digestive and Urinary":15, "Cardiac Conditions":12,
        "Chronic Obstructive Pulmonary Disease and Sleep Apnea Diagnoses":14,"Developmental Disabilities":1,
        "Eating Disorders":9,"Gangrene":13,"Intensive Management for High-Risk Behavior":18,
        "Oncology Treatment Diagnosis Codes":6,"Poisoning":17,"Renal Failure Acute":4,
        "Renal Failure Chronic":5,"Severe Musculoskeletal and Connective Tissue Diseases":16,
        "Severe Protein Calorie Malnutrition":8,"Tracheostomy":3,
        "Uncontrolled Diabetes Mellitus with or without complications":7}
PROC = {"Chronic Obstructive Pulmonary Disease and Sleep Apnea Procedures":14,"Oncology Treatment Procedure Codes":6}
DIRECT_DRG = {56,57,876,880,881,882,883,884,885,886,887,894,895,896,897,917,918,947,948}


class Unresolved(ValueError):
    pass


def amount(value, digits):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1," + str(digits) + "})?", value):
        raise Unresolved("Verify the numerical provider or published rate field.")
    return int(Decimal(value)*10**digits)


def records(cache, sources, key, member):
    digest = sources[key]["sha256"]
    with verified_member(cache/digest,digest,member) as stream:
        with io.TextIOWrapper(stream,encoding="latin-1",newline="") as text:
            for i,r in enumerate(csv.DictReader(text,strict=True),2):
                yield i,r


def reference(sources,key,member,record):
    return dict(source=key,sha256=sources[key]["sha256"],member=member,record=record)


def outlier_ccr(raw,rural,basis):
    median,ceiling = (572,23181) if rural else (420,18287)
    if basis in ("new-no-first-report","mac-incomplete"):
        return median,basis
    ratio=amount(raw,3)
    if basis!="provider" or ratio==0:
        raise Unresolved("Verify the approved facility CCR or a documented national median basis.")
    return (median,"above-ceiling") if 10*ratio>ceiling else (ratio,"provider")


def facility(cache,sources,ccn,discharge,ccr_basis="provider"):
    if not re.fullmatch(r"[0-9A-Z]{6}",ccn):
        raise Unresolved("Verify the IPF CCN.")
    date = civil_day(discharge).strftime("%Y%m%d")
    member = "IPSF_IPF_2025-10-01.csv"
    rows = [(i,r) for i,r in records(cache,sources,PSF,member) if r["providerCcn"]==ccn and r["effectiveDate"]<=date]
    latest = max((r["effectiveDate"] for _,r in rows),default="")
    hits = [(i,r) for i,r in rows if r["effectiveDate"]==latest]
    if len(hits)!=1 or latest<"20241001":
        raise Unresolved("A single supported FY 2025 provider edition is required at discharge.")
    i,raw = hits[0]
    r = {k:v.strip() for k,v in raw.items()}
    if (r["providerType"] not in ("03","49") or r["waiverIndicator"]!="N" or r["exportDate"]!="20251001"
            or (r["terminationDate"] and r["terminationDate"]<=date)):
        raise Unresolved("Requires an active non-waiver type-03 or type-49 IPF.")
    geo = r["cbsaActualGeographicLocation"]
    if not re.fullmatch(r"(?:\d{2}|\d{5})",geo) or r["supplementalWageIndexIndicator"] not in ("","1","3"):
        raise Unresolved("Verify the IPF geography and prior-wage indicator.")
    rural = len(geo)==2
    if r["temporaryReliefIndicator"] not in ("","N","Y") or r["hospitalQualityIndicator"] not in ("","0","1"):
        raise Unresolved("Verify the qualifying emergency department and IPFQR record.")
    pref=reference(sources,PSF,member,i) | {"provider":ccn,"effective":latest,"export":r["exportDate"],
          "geography":geo,"prior_wage":r["supplementalWageIndex"],"prior_flag":r["supplementalWageIndexIndicator"],
          "operating_ccr":r["operatingCostToChargeRatio"],"interns_to_beds_ratio":r["internsToBedsRatio"]}
    refs=[pref]
    if r["specialPaymentIndicator"] in ("1","2"):
        wage=amount(r["specialWageIndex"],4)
    elif not r["specialPaymentIndicator"]:
        member = "Table C - No counties.csv"
        hits=[(i,row) for i,row in records(cache,sources,WAGE,member) if row["CBSA or State Code"].strip()==str(int(geo))]
        if len(hits)!=1:
            raise Unresolved("Verify the corrected CBSA wage index.")
        i,row=hits[0]; wage=amount(row["Wage Index"].strip(),4)
        refs.append(reference(sources,WAGE,member,i)|{"geography":geo,"wage_10000":wage})
    else:
        raise Unresolved("Verify the special wage indicator.")
    if wage==0:
        raise Unresolved("Missing positive wage index.")
    if r["supplementalWageIndexIndicator"] in ("1","3"):
        prior=amount(r["supplementalWageIndex"],4)
        if prior==0:
            raise Unresolved("Missing positive prior wage in provider record.")
        decline=(Decimal(prior-wage)/prior).quantize(Decimal(".0001"),rounding=ROUND_HALF_UP)
        if decline>Decimal(".05"):
            wage=(prior*95+50)//100
    rural_factor=1170 if rural else (1113 if r["supplementalWageIndexIndicator"]=="3" else 1000)
    ccr,basis=outlier_ccr(r["operatingCostToChargeRatio"],rural,ccr_basis)
    pref["applied_ccr_basis"]=basis
    cola=amount(r["costOfLivingAdjustment"],3) if ccn[:2] in ("02","12") else 1000
    intern=Decimal(amount(r["internsToBedsRatio"] or "0",4))/10000
    with localcontext() as ctx:
        ctx.prec=40
        teaching=int(((1+intern)**Decimal(".5150")).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)*100)
    return dict(wage_10000=wage,rural_1000=rural_factor,cola_1000=cola,teaching_100=teaching,ccr_1000=ccr,ccr_basis=basis,
                ed="yes" if r["temporaryReliefIndicator"]=="Y" else "no",
                quality="full" if r["hospitalQualityIndicator"]=="1" else "reduced"),refs


def codes(value,pattern,empty=False):
    values=[] if empty and value=="none" else value.upper().split(",")
    if len(values)>25 or len(set(values))!=len(values) or not all(re.fullmatch(pattern,c) for c in values):
        raise Unresolved("Use distinct established ICD codes in claim order; diagnoses include the principal.")
    return values


def clinical(cache,sources,discharge,drg,diagnoses,procedures,units):
    if not re.fullmatch(r"\d{3}",drg) or drg=="000":
        raise Unresolved("Verify the grouped three-digit MS-DRG.")
    dx=codes(diagnoses,r"[A-Z][0-9A-Z]{2,6}")
    pcs=codes(procedures,r"[0-9A-HJ-NP-Z]{7}",True)
    date=civil_day(discharge).strftime("%Y%m%d")
    refs=[]; groups={}; procgroups={}
    for collection,submitted,matches in ((DIAG,dx[1:],groups),(PROC,pcs,procgroups)):
        if not submitted:
            continue
        for table,group in collection.items():
            member=table+".csv"
            for rownum,row in records(cache,sources,CODES,member):
                code=next(iter(row.values())).strip()
                if code in submitted and row["START_DATE"]<=date:
                    if code in matches and matches[code]!=group:
                        raise Unresolved("Multiple payable comorbidity categories need review.")
                    matches[code]=group
                    refs.append(reference(sources,CODES,member,rownum)|{"code":code,"category":group,"start":row["START_DATE"]})
    ordered=[groups[code] for code in dx[1:] if code in groups and (groups[code]!=6 or 6 in procgroups.values())]
    if 14 in procgroups.values():
        ordered.append(14)
    fallback=100
    if int(drg) not in DIRECT_DRG and len(dx)>1:
        member="FY2025 Code First Code.csv"
        candidates=[(i,r) for i,r in records(cache,sources,FIRST,member) if r["CODE"]==dx[1]]
        if candidates:
            hits=[(i,r) for i,r in candidates if r["CODE_FIRST_CODE"]==dx[0]]
            if len(hits)!=1:
                raise Unresolved("The underlying principal and first secondary codes must match a published code-first pair.")
            i,r=hits[0]; fallback=amount(r["ADJUSTMENT_FACTOR"],2)
            refs.append(reference(sources,FIRST,member,i)|{"principal":dx[0],"secondary":dx[1],"associated_drg":r["ASSOCIATED_DRG"]})
    if not re.fullmatch(r"[0-9]+",units):
        raise Unresolved("Verify the number of ECT treatments.")
    member="Electroconvulsive Therapy without Adjustment Factor.csv"
    ect=[(i,r) for i,r in records(cache,sources,ECT,member) if r["ICD_10_CM_PROCEDURE"] in pcs]
    if bool(int(units))!=bool(ect):
        raise Unresolved("ECT units and the bill's eligible ECT procedure codes require reconciliation.")
    refs.extend(reference(sources,ECT,member,i)|{"code":r["ICD_10_CM_PROCEDURE"]} for i,r in ect)
    return dict(fallback_100=fallback,groups=",".join(map(str,dict.fromkeys(ordered))) or "none"), refs


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path,required=True)
    for k in ("as-of","discharge","admission","ccn","days","prior","age","drg","diagnoses","procedures",
              "ect","source","charges-cents","facts-record","ordinary-facts"):
        p.add_argument("--"+k,required=True)
    p.add_argument("--ccr-basis",choices=("provider","new-no-first-report","mac-incomplete"),default="provider")
    p.add_argument("--audience",choices=("public","reviewer"),default="reviewer")
    a=p.parse_args()
    sources,methods=read_registry()
    packet=select(methods[METHOD],sources,{"discharge":a.discharge},a.as_of,a.audience)
    if packet["status"]!="sources_selected":
        print(json.dumps(packet,indent=2));return 3
    try:
        provider,pr=facility(a.cache,sources,a.ccn,a.discharge,a.ccr_basis)
        coding,cr=clinical(a.cache,sources,a.discharge,a.drg,a.diagnoses,a.procedures,a.ect)
    except Unresolved as exc:
        print(json.dumps(packet|{"calculation_status":"unresolved","reason":str(exc)},indent=2));return 3
    inputs=vars(a)|provider|coding
    cmd=[sys.executable,str(ROOT/"scripts/payment_review.py"),"calculate",METHOD,"--event","discharge="+a.discharge,
         "--as-of",a.as_of,"--audience",a.audience]
    for k in methods[METHOD]["inputs"]:
        cmd.extend(("--input",f"{k}={inputs[k]}"))
    result=json.loads(subprocess.check_output(cmd,cwd=ROOT,text=True))
    ledger=json.loads(result["calculations"][0]["lean_output"])
    print(json.dumps(result|{"ipf_payment":ledger,"source_rows":pr+cr},indent=2))
    return 0 if ledger["status"]=="conditional_on_verified_final_claim" else 3


if __name__=="__main__":
    sys.exit(main())
