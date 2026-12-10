"""Price one Original Medicare FY 2025 SNF PDPM revenue line from official facility and area records."""
import argparse
import csv
from decimal import Decimal
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import BadZipFile

from payment_review import ROOT, civil_day, read_registry, select
from published_fee import verified_member

METHOD = "medicare-snf-pdpm-fy2025"
PSF = "snf-psf-oct2025"
WAGE = "snf-wages-fy2025-cn"
CMG = "snf-component-rates-fy2025"


class Unresolved(ValueError):
    """The evidence does not establish this claim or facility input."""


def number(value, places):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1," + str(places) + "})?", value):
        raise Unresolved("Missing or unsupported numerical facility or table record.")
    return int(Decimal(value) * 10**places)


def provider(rows, ccn, start, through):
    header = next(rows)
    if header[:2] != ["providerCcn","effectiveDate"]:
        raise ValueError("Unexpected historical SNF PSF header.")
    start, through = (civil_day(d).strftime("%Y%m%d") for d in (start,through))
    candidates = [(r[1], i, r) for i,r in enumerate(rows,2) if r and r[0] == ccn and r[1] <= through]
    if not candidates:
        raise Unresolved("No historical SNF record for this provider at line end.")
    latest = max(v[0] for v in candidates)
    hits = [(i,r) for d,i,r in candidates if d == latest]
    if len(hits) != 1 or latest < "20241001" or latest > start:
        raise Unresolved("A single supported FY 2025 provider row must apply throughout the segment.")
    idx,row = hits[0]
    r = {k:v.strip() for k,v in zip(header,row,strict=True)}
    if r["exportDate"] != "20251001" or r["waiverIndicator"] != "N" or r["providerType"] != "38":
        raise Unresolved("Requires the reviewed nonwaiver type-38 SNF provider record.")
    if r["terminationDate"] and r["terminationDate"] <= through:
        raise Unresolved("Verify the terminating provider's eligibility.")
    if (r["federalPpsBlend"] not in ("1","4") or r["supplementalWageIndexIndicator"] not in ("","1")
            or r["specialPaymentIndicator"] not in ("","1","Y")):
        raise Unresolved("Verify the QRP, geographic override or prior-wage indicator.")
    return idx,r


def wage_row(rows, cbsa, col):
    header = next(rows)
    if "wage index" not in header[col].lower():
        raise ValueError("Unexpected geographic wage table.")
    hits = [(i,r) for i,r in enumerate(rows,2) if r and r[0].strip() == cbsa]
    if len(hits) != 1:
        raise Unresolved("No unique corrected wage index for the provider's geographic area.")
    i,r = hits[0]
    return i, number(r[col].strip(),4)


def effective_wage(row, area):
    if row["specialPaymentIndicator"] in ("Y","1"):
        special = number(row["specialWageIndex"],4)
        if special == 0:
            raise Unresolved("A positive verified facility-specific wage override is required.")
        return special,"provider override"
    if not area:
        raise Unresolved("Missing corrected area wage.")
    if row["supplementalWageIndexIndicator"] == "1":
        prior = number(row["supplementalWageIndex"],4)
        if prior == 0:
            raise Unresolved("Flagged provider lacks a positive prior wage index.")
        # CMS compares the relative decline after truncating it to four decimal places.
        if area < prior and (prior-area)*10000//prior > 500:
            return (prior*95+50)//100,"5 percent cap"
    return area,"corrected area table"


def component_rows(rows, hipps, b20):
    table = list(rows)
    if len(table) < 5 or table[2][:3] != ["PDPM Group","PT CMI","PT Component Rate"]:
        raise ValueError("Unexpected FY 2025 component table.")
    code = "PAYF1" if hipps == "ZZZZZ" else hipps
    if not re.fullmatch(r"[A-P][A-L][A-Y][A-F][01]",code):
        raise Unresolved("A supported HIPPS code is required.")
    geo = {r[0].strip():(i,r) for i,r in enumerate(table[4:],5) if r and r[0].strip()}
    nta = dict(A="A",B="A",C="A",D="A",E="B",F="C")[code[3]] if b20 else code[3]
    result = {}
    for comp,group,idx in (("PT",code[0],1),("OT",code[0],3),("SLP",code[1],5),
                           ("nursing",code[2],8),("NTA",nta,10)):
        i,r = geo[group]
        result[comp] = {"hipps_letter":group, "record":i, "cmi":r[idx],
                        "published_full_qrp_standard_cents":number(r[idx+1],2)}
        if comp == "nursing":
            result[comp]["nursing_group"] = r[7]
    return result


def from_member(cache, sources, key, member, reader, *args):
    digest = sources[key]["sha256"]
    with verified_member(cache/digest,digest,member) as f:
        v = reader(csv.reader(io.TextIOWrapper(f,encoding="latin-1",newline=""),strict=True),*args)
    return v, {"source":key,"sha256":digest,"member":member}


def official_facts(cache, sources, ccn, start, through, hipps, b20):
    if not re.fullmatch(r"\d{6}",ccn):
        raise ValueError("Use a six-digit SNF CCN.")
    (i,r),pref = from_member(cache,sources,PSF,"IPSF_SNF_2025-10-01.csv",provider,ccn,start,through)
    cbsa = r["cbsaActualGeographicLocation"]
    if not re.fullmatch(r"(?:\d{2}|\d{5})",cbsa):
        raise Unresolved("Verify the facility's urban or rural code.")
    rural = len(cbsa) == 2
    location = "rural" if rural else "urban"
    area = None
    refs = [pref]
    if r["specialPaymentIndicator"] == "":
        member = "508 Compliant Files/FY2025-CMS1802-CN-wageindex-table"+("B" if rural else "A")+"_508.csv"
        (w,area),wref = from_member(cache,sources,WAGE,member,wage_row,cbsa,2 if rural else 3)
        wref.update(record=w,cbsa=cbsa,area_10000=area)
        refs.append(wref)
    wage,basis = effective_wage(r,area)
    multiplier = number(r["vbpAdjustment"],11)
    if not multiplier:
        raise Unresolved("A positive VBP multiplier from the provider record is required.")
    pref.update(record=i,provider=ccn,effective=r["effectiveDate"],export=r["exportDate"],
                qrp_blend=r["federalPpsBlend"],vbp=r["vbpAdjustment"],prior_wage=r["supplementalWageIndex"],
                prior_flag=r["supplementalWageIndexIndicator"],geography=cbsa,special=r["specialWageIndex"],
                applied_wage_basis=basis)
    member = f"CMS-1802-Final Case-Mix-Adjusted-Rates-and-Associated-Indexes-{location.title()}-508.csv"
    if b20 not in ("present","absent"):
        raise Unresolved("The claim record must establish whether B20 is present.")
    groups,cref = from_member(cache,sources,CMG,member,component_rows,hipps,b20=="present")
    refs.append(cref | {"component_rows":groups})
    return {"location":location,"quality":"reduced" if r["federalPpsBlend"]=="1" else "full",
            "wage_10000":wage,"vbp_100b":multiplier}, refs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache",type=Path,required=True)
    for key in ("through","from-day","as-of","ccn","hipps","prior-days","units","facts-record",
                "ordinary-facts","b20"):
        parser.add_argument("--"+key,required=True)
    parser.add_argument("--audience",choices=("public","reviewer"),default="reviewer")
    a = parser.parse_args()
    sources,methods = read_registry()
    events = {"through":a.through}
    packet = select(methods[METHOD],sources,events,a.as_of,a.audience)
    if packet["status"] != "sources_selected":
        print(json.dumps(packet,indent=2))
        return 3
    try:
        official, refs = official_facts(a.cache,sources,a.ccn,a.from_day,a.through,a.hipps,a.b20)
    except Unresolved as e:
        print(json.dumps(packet | {"calculation_status":"unresolved","reason":str(e)},indent=2))
        return 3
    cmd = [sys.executable,str(ROOT/"scripts/payment_review.py"),"calculate",METHOD,"--event","through="+a.through,
           "--as-of",a.as_of,"--audience",a.audience]
    inputs = vars(a) | official
    for k in methods[METHOD]["inputs"]:
        cmd.extend(["--input",f"{k}={inputs[k]}"])
    result = json.loads(subprocess.check_output(cmd,text=True,cwd=ROOT))
    ledger = json.loads(result["calculations"][0]["lean_output"])
    print(json.dumps(result | {"snf_payment":ledger,"source_rows":refs},indent=2))
    return 0 if ledger["status"] == "conditional_on_verified_claim" else 3


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, BadZipFile, csv.Error, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"SNF pricing failed: {exc}")
