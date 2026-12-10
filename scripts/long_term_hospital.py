"""Price a fully covered FY2025 Medicare FFS LTCH discharge using the actual CMS rows."""
import argparse
import csv
from decimal import Decimal, localcontext, ROUND_HALF_UP
import io
import json
from pathlib import Path
import re
import subprocess
import sys

from payment_review import ROOT, civil_day, read_registry, select
from published_fee import verified_member

METHOD = "medicare-ltch-pps-fy2025"
PSF, CAPS, IP, LT = "ltch-psf-20251001","ltch-capped-index-fy25","ltch-table5-fy25","ltch-table11-fy25"


class Unresolved(ValueError):
    pass


def number(raw, digits):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?",raw):
        raise Unresolved("Verify the numeric CMS field.")
    v = Decimal(raw)*10**digits
    if v != v.to_integral_value():
        raise Unresolved("The field exceeds its published precision.")
    return int(v)


def rows(cache,sources,key,member):
    digest=sources[key]["sha256"]
    with verified_member(cache/digest,digest,member) as fp:
        with io.TextIOWrapper(fp,encoding="cp1252",newline="") as text:
            if key==PSF:
                rr=csv.DictReader(text,strict=True)
            else:
                reader=csv.reader(text,delimiter="\t",strict=True)
                next(reader)
                header=[h.strip() for h in next(reader)]
                rr=(dict(zip(header,row)) for row in reader)
            for record,row in enumerate(rr,2 if key==PSF else 3):
                yield record,{k:v.strip() for k,v in row.items() if k}


def single(cache,sources,key,member,column,value):
    hits=[(i,r) for i,r in rows(cache,sources,key,member) if r[column]==value]
    if len(hits)!=1:
        raise Unresolved(f"Verify an unambiguous {value} in {member}.")
    i,r=hits[0]
    return r,dict(source=key,sha256=sources[key]["sha256"],member=member,record=i,key=value)


def factors(cache,sources,ccn,drg,discharge,ccr_basis="provider"):
    if not re.fullmatch(r"[0-9]{6}",ccn) or not re.fullmatch(r"[0-9]{3}",drg):
        raise Unresolved("Verify a six-digit provider and a three-digit discharge DRG.")
    ds=civil_day(discharge).strftime("%Y%m%d")
    member="IPSF_LTCH_2025-10-01.csv"
    hits=[(i,r) for i,r in rows(cache,sources,PSF,member) if r["providerCcn"]==ccn and r["effectiveDate"]<=ds]
    latest=max((r["effectiveDate"] for _,r in hits),default="")
    hits=[(i,r) for i,r in hits if r["effectiveDate"]==latest]
    if latest<"20241001" or len(hits)!=1:
        raise Unresolved("Verify a unique applicable FY2025 LTCH provider row.")
    i,p=hits[0];cbsa=p["cbsaActualGeographicLocation"]
    if (p["providerType"]!="02" or p["waiverIndicator"]!="N" or p["federalPpsBlend"]!="8" or
        (p["terminationDate"] and p["terminationDate"]<=ds) or p["exportDate"]!="20251001" or
        p["ltchDppIndicator"] not in ("","N","Y") or p["hospitalQualityIndicator"] not in ("","0","1") or
        p["specialPaymentIndicator"] not in ("","1","2") or p["supplementalWageIndexIndicator"] not in ("","1","2","3") or
        not re.fullmatch(r"(?:[0-9]{2}|[0-9]{5})",cbsa)):
        raise Unresolved("Verify an active ordinary type-02 LTCH with supported flags, geometry and no phase-in.")
    refs=[dict(source=PSF,sha256=sources[PSF]["sha256"],member=member,record=i,key=ccn,effective=latest,
               export=p["exportDate"],geography=cbsa,dpp=p["ltchDppIndicator"] or "blank")]
    wages=[]
    state=""
    for filename in ("FY 2025 Final Rule - LTCH PPS Wage Index.txt","FY 2025 Correction Notice - Comparable IPPS Wage Index.txt"):
        row,ref=single(cache,sources,CAPS,filename,"Provider Number",ccn)
        if row["CBSA"].lstrip("0")!=cbsa.lstrip("0") or row["State Code"].zfill(2)!=p["stateCode"]:
            raise Unresolved("The CCN wage row and provider-specific file must agree on geography.")
        state=row["State"]
        col=next(k for k in row if k.endswith("(capped)")); w=number(row[col],4)
        wages.append(w);refs.append(ref|dict(column=col,wage_10000=w))
    wage,ip_wage=wages
    if p["specialPaymentIndicator"] in ("1","2") and wage!=number(p["specialWageIndex"] or "0",4):
        raise Unresolved("Resolve the difference between the facility-specific wage and the final published wage.")
    lt,ref=single(cache,sources,LT,"CMS-1808-F Table 11.txt","MS-LTC-DRG",drg)
    refs.append(ref)
    ip,ref=single(cache,sources,IP,"FY2025 IPPS Correction Notice Table 5.txt","MS-DRG",drg)
    refs.append(ref)
    rural=len(cbsa)==2
    ccr=number(p["operatingCostToChargeRatio"] or "0",3)
    if ccr_basis not in ("provider","new-no-report","mac-unavailable"):
        raise Unresolved("Verify the CCR basis.")
    if ccr>1368 or ccr_basis!="provider":
        # Use Table 8C only when the published jurisdiction figure is numeric.
        names=dict(zip("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR".split(),
            "Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|District of Columbia|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming|Puerto Rico".split("|")))
        row,ref=single(cache,sources,"ltch-table8c-fy25","CMS-1808-F Table 8C.txt","State",names.get(state,"?"))
        ccr=number(row["Rural" if rural else "Urban"],3);refs.append(ref|dict(basis=ccr_basis if ccr_basis!="provider" else "above-ceiling",ccr_1000=ccr))
    if ccr==0:
        raise Unresolved("Verify a positive approved claim CCR.")
    def d(k): return Decimal(p[k] or "0")
    ratio=d("medicaidRatio")+d("supplementalSecurityIncomeRatio")
    beds=int(p["bedSize"])
    if beds<=0 or any(d(k)<0 for k in ("medicaidRatio","supplementalSecurityIncomeRatio","internsToBedsRatio","capitalIndirectMedicalEducationRatio")):
        raise Unresolved("Verify the provider bed count and ratios.")
    def power(base, exponent):
        # CMS BigDecimalMath.pow rounds the power to 10 significant figures before the rate transformation.
        with localcontext() as ctx:
            ctx.prec=10
            return +(base**exponent)
    def fixed(v,n):return int((v*10**n).to_integral_value(rounding=ROUND_HALF_UP))
    e=Decimal("2.7183")
    geographic=fixed(power(Decimal(ip_wage)/10000,Decimal("0.6848")),4)
    op_teacher=fixed(Decimal("1.35")*(power(1+d("internsToBedsRatio"),Decimal("0.405"))-1),9)
    cap_teacher=fixed(power(e,Decimal("0.2822")*min(Decimal("1.5"),d("capitalIndirectMedicalEducationRatio")))-1,9)
    cap_dsh=fixed(power(e,Decimal("0.2025")*ratio)-1,4) if not rural and beds>=100 else 0
    return dict(quality="full" if p["hospitalQualityIndicator"]=="1" else "reduced",
        lt_weight_10000=number(lt["Relative Weight"],4),lt_los_10=number(lt["Geometric Average Length of Stay"],1),
        ip_weight_10000=number(ip["Weights - 10% Cap Applied"],4),ip_los_10=number(ip["Geometric mean LOS"],1),
        wage_10000=wage,ip_wage_10000=ip_wage,cola_1000=number(p["costOfLivingAdjustment"],3) if p["stateCode"] in ("02","12") else 1000,
        geo_10000=geographic,op_teaching_billion=op_teacher,cap_teaching_billion=cap_teacher,cap_dsh_10000=cap_dsh,
        dsh_10000=fixed(ratio,4),beds=beds,rural="yes" if rural else "no",ccr_1000=ccr,dpp="yes" if p["ltchDppIndicator"]=="Y" else "no"),refs


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache",type=Path,required=True)
    for key in ("as-of","discharge","admission","prior-discharge","direct","icu-days","vent-code","drg","grouper",
                "days","charges-cents","ccn","facts-record","ordinary-facts"):
        ap.add_argument("--"+key,required=True)
    ap.add_argument("--ccr-basis",choices=("provider","new-no-report","mac-unavailable"),default="provider")
    ap.add_argument("--audience",choices=("reviewer","public"),default="reviewer")
    a=ap.parse_args();sources,methods=read_registry()
    packet=select(methods[METHOD],sources,{"discharge":a.discharge},a.as_of,a.audience)
    if packet["status"]!="sources_selected":
        print(json.dumps(packet,indent=2));return 3
    try:
        if a.grouper!=("42.0" if a.discharge<"2025-04-01" else "42.1") or a.vent_code not in ("5A1955Z","absent"):
            raise Unresolved("Verify the effective final grouper and the LTCH bill's ventilator code.")
        f,refs=factors(a.cache,sources,a.ccn,a.drg,a.discharge,a.ccr_basis)
    except (ValueError,KeyError) as ex:
        print(json.dumps(packet|{"calculation_status":"unresolved","reason":str(ex)},indent=2));return 3
    inputs=vars(a)|f|{"vent":"yes" if a.vent_code=="5A1955Z" else "no"}
    cmd=[sys.executable,str(ROOT/"scripts/payment_review.py"),"calculate",METHOD,"--event","discharge="+a.discharge,
         "--as-of",a.as_of,"--audience",a.audience]
    for key in methods[METHOD]["inputs"]:cmd.extend(("--input",f"{key}={inputs[key]}"))
    result=json.loads(subprocess.check_output(cmd,cwd=ROOT,text=True))
    ledger=json.loads(result["calculations"][0]["lean_output"])
    print(json.dumps(result|{"ltch_payment":ledger,"source_rows":refs,"grouper":a.grouper},indent=2))
    return 0 if ledger["status"]=="conditional_on_verified_final_claim" else 3


if __name__=="__main__":
    sys.exit(main())
