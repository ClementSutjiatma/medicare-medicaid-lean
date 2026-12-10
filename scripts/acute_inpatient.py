"""Price an ordinary fully covered FY2025 inpatient national-rate hospital claim from CMS files."""
import argparse
import csv
from decimal import Decimal,localcontext,ROUND_HALF_UP
import io
import json
from pathlib import Path
import re
import subprocess
import sys

import hospital_pricing as tables
from payment_review import ROOT,civil_day,read_registry,select
from published_fee import verified_member

METHOD="medicare-ipps-claim-fy2025"
PSF="acute-ipsf-20251205"
IP="acute-table5-fy25"
WAGE="acute-table2-ifc-fy25"

class Unresolved(ValueError):
    pass


def fixed(raw,n):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?",raw):
        raise Unresolved("Verify the numeric source field.")
    v=Decimal(raw)*10**n
    if v!=v.to_integral_value():raise Unresolved("Verify the source precision.")
    return int(v)


def rounded(v,n):
    return int((v*10**n).to_integral_value(rounding=ROUND_HALF_UP))


def quality_factors(p):
    if p["hospitalQualityIndicator"] not in ("","0","1") or p["ehrReductionIndicator"] not in ("","N","Y"):
        raise Unresolved("Verify the IQR and meaningful EHR indicators.")
    quality=p["hospitalQualityIndicator"]=="1";ehr=p["ehrReductionIndicator"]!="Y"
    update={ (True,True):"quality-ehr",(True,False):"quality-only",(False,True):"ehr-only",(False,False):"neither" }[quality,ehr]
    vbp=p["vbpParticipantIndicator"];hrr=p["hrrParticipantIndicator"];hac=p["hacReductionParticipantIndicator"]
    if vbp not in ("Y","N") or hrr not in ("0","1") or hac not in ("","N","Y"):
        raise Unresolved("Verify hospital performance program indicators.")
    if (vbp=="Y" and not quality) or (hrr=="0" and Decimal(p["hrrAdjustment"] or "0")!=0):
        raise Unresolved("Verify the participation record and supplied adjustment.")
    return dict(update=update,vbp_100b=fixed(p["vbpAdjustment"],11) if vbp=="Y" else 10**11,
                hrr_10000=fixed(p["hrrAdjustment"],4) if hrr=="1" else 10000,hac="yes" if hac=="Y" else "no")


def provider(cache,sources,ccn,discharge):
    ds=civil_day(discharge).strftime("%Y%m%d");dig=sources[PSF]["sha256"];member="IPSF_INP_2025-12-05.csv"
    with verified_member(cache/dig,dig,member) as f:
        with io.TextIOWrapper(f,encoding="utf-8-sig",newline="") as stream:
            hits=[(i,r) for i,r in enumerate(csv.DictReader(stream,strict=True),2)
                  if r["providerCcn"]==ccn and r["effectiveDate"]<=ds]
    latest=max((r["effectiveDate"] for _,r in hits),default="")
    hits=[(i,r) for i,r in hits if r["effectiveDate"]==latest]
    if len(hits)!=1 or latest<"20241001":raise Unresolved("Verify a unique applicable FY2025 PSF record.")
    i,r=hits[0];p={k:v.strip() for k,v in r.items()}
    if (p["providerType"]!="00" or p["waiverIndicator"]!="N" or p["capitalPpsPaymentCode"]!="B" or
        p["newHospital"]=="Y" or (p["terminationDate"] and p["terminationDate"]<=ds) or
        p["specialPaymentIndicator"] not in ("","Y") or p["temporaryReliefIndicator"] not in ("","N","Y") or
        Decimal(p["bundleModel1Discount"] or "0")!=0):
        raise Unresolved("Verify an active non-waiver type-00 hospital with federal capital method B, ordinary wage, and no bundle.")
    geo=p["cbsaActualGeographicLocation"]
    field="cbsaWageIndexLocation" if p["specialPaymentIndicator"]=="Y" else "cbsaStandardizedAmountLocation"
    paygeo=p[field] if p[field] and p[field]!="00000" else geo
    if not all(re.fullmatch(r"(?:[0-9]{2}|[0-9]{5})",s) for s in (geo,paygeo)):
        raise Unresolved("Verify the geographic and wage reclassification basis.")
    return p,dict(source=PSF,sha256=dig,member=member,record=i,provider=ccn,effective=latest,
        export=p["exportDate"],updated=p["lastUpdated"],geography=geo,wage_location=paygeo,county=p["countyCode"])


def factors(cache,sources,ccn,drg,discharge):
    if not re.fullmatch(r"[0-9]{6}",ccn):raise Unresolved("Verify an acute hospital CCN.")
    # Reuse the established strict parsing and nested archive checks; these new edition
    # records capture the full fiscal-year interval for discharge-date grouped claims.
    weight,hospital=tables.official_rows(cache,{tables.WEIGHTS:sources[IP],tables.WAGES:sources[WAGE]},drg,ccn)
    if any(r.get("status")=="unresolved" for r in (weight,hospital)):
        raise Unresolved("An applicable corrected DRG and supported contiguous-US hospital row are required.")
    weight["source"]=IP;hospital["source"]=WAGE
    p,ref=provider(cache,sources,ccn,discharge)
    if p["countyCode"]!=hospital["fips_county"]:raise Unresolved("The Table 2 county and applicable PSF disagree.")
    wi=hospital["wage_10000"];ex=hospital["exception_wage_10000"]
    beds=int(p["bedSize"]);actualUrban=len(p["cbsaActualGeographicLocation"])>2
    payUrban=len(ref["wage_location"])>2
    if beds<=0:raise Unresolved("Verify the bed count used for DSH.")
    dsh=Decimal(p["supplementalSecurityIncomeRatio"] or "0")+Decimal(p["medicaidRatio"] or "0")
    with localcontext() as ctx:
        ctx.prec=100;ctx.rounding=ROUND_HALF_UP;e=Decimal("2.7183")
        def gaf(w):return rounded((Decimal(w)/10000)**Decimal("0.6848"),4)
        op_ime=rounded(Decimal("1.35")*((1+Decimal(p["internsToBedsRatio"] or "0"))**Decimal("0.405")-1),9)
        cap_ime=rounded(e**(Decimal("0.2822")*min(Decimal("1.5"),Decimal(p["capitalIndirectMedicalEducationRatio"] or "0")))-1,9)
        cap_dsh=rounded(e**(Decimal("0.2025")*dsh)-1,4) if (actualUrban or payUrban) and beds>=100 else 0
    oc=fixed(p["operatingCostToChargeRatio"] or "0",3);cc=fixed(p["capitalCostToChargeRatio"] or "0",3)
    if not (0<oc<=1283 and 0<cc<=132):raise Unresolved("Verify the approved alternative operating/capital CCR and effective date.")
    result=dict(weight_10000=weight["weight_10000"],geometric_los_10=weight["geometric_los_10"],postacute=weight["postacute_drg"],
        special=weight["special_pay_drg"],wage_10000=wi,geo_10000=gaf(wi),exception_wage_10000=ex,exception_geo_10000=gaf(ex) if ex else 0,
        op_ccr_1000=oc,cap_ccr_1000=cc,op_ime_billion=op_ime,cap_ime_billion=cap_ime,dsh_share_10000=rounded(dsh,4),
        dsh_limited="yes" if beds<(100 if payUrban else 500) else "no",cap_dsh_10000=cap_dsh,
        uncompensated_cents=fixed(p["uncompensatedCareAmount"],2),low_volume_million=fixed(p["lowVolumeAdjustmentFactor"] or "0",6) if p["temporaryReliefIndicator"]=="Y" else 0)
    return result|quality_factors(p),[weight,hospital,ref]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache",required=True,type=Path)
    for arg in ("as-of","admission","discharge","grouper","ccn","drg","disposition","days","charges-cents","facts-record","ordinary-facts"):
        ap.add_argument("--"+arg,required=True)
    ap.add_argument("--audience",choices=("reviewer","public"),default="reviewer")
    a=ap.parse_args();sources,methods=read_registry();packet=select(methods[METHOD],sources,{"discharge":a.discharge},a.as_of,a.audience)
    if packet["status"]!="sources_selected":print(json.dumps(packet,indent=2));return 3
    try:f,refs=factors(a.cache,sources,a.ccn,a.drg,a.discharge)
    except (ValueError,KeyError) as ex:
        print(json.dumps(packet|{"calculation_status":"unresolved","reason":str(ex)},indent=2));return 3
    inputs=vars(a)|f
    cmd=[sys.executable,str(ROOT/"scripts/payment_review.py"),"calculate",METHOD,"--event","discharge="+a.discharge,"--as-of",a.as_of,"--audience",a.audience]
    for k in methods[METHOD]["inputs"]:cmd.extend(("--input",f"{k}={inputs[k]}"))
    result=json.loads(subprocess.check_output(cmd,cwd=ROOT,text=True));ledger=json.loads(result["calculations"][0]["lean_output"])
    print(json.dumps(result|{"ipps_payment":ledger,"source_rows":refs},indent=2));return 0 if ledger["status"]=="conditional_on_verified_final_claim" else 3

if __name__=="__main__":
    sys.exit(main())
