"""Group a CY 2025 HH PPS claim from diagnoses, reconciled OASIS and FISS classifications."""
import argparse
import csv
from datetime import date
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

from home_health import WEIGHTS, group as rate_group, verified_lookup
from payment_evidence import verify
from payment_review import read_registry, select, ROOT

METHOD = "medicare-home-health-group-2025"
EDITIONS = {"06025": "hh-group-06025", "06125": "hh-group-06125"}
DX = "Diagnosis_Codes"


def read_tables(archive, version):
    def records(table):
        path = f"HomeHealthGrouperSoftware/tables/Versions/{version}/RT/{table}.txt"
        with archive.open(path) as f, io.TextIOWrapper(f, encoding="cp1252", newline="") as text:
            reader = csv.DictReader(text, delimiter="\t")
            for row in reader:
                yield dict(row, line=reader.line_num)
    return ({row["DIAGNOSIS"]: row for row in records(DX)},
            {row["NAME"]: row for row in records("Comorbidity_Groups")}, list(records("Comorbidity_Interactions")))


def code(s):
    if not isinstance(s, str):
        raise ValueError("An ICD-10-CM code must be a string")
    normalized = s.strip().upper()
    if not re.fullmatch(r"[A-Z][0-9][0-9A-Z](?:\.?[0-9A-Z]{1,4})?", normalized):
        raise ValueError("Expected a three- to seven-character ICD-10-CM code")
    return normalized.replace(".", "")


def inputs(tables, version, pdx, sdx, crosses_edition):
    diagnoses, subgroups, interactions = tables
    all_codes = [code(pdx), *[code(s) for s in sdx]]
    if len(sdx) > 24:
        raise ValueError("At most 24 secondary diagnoses can appear on the institutional claim")
    evidence, rendered, present_groups = [], [], set()
    for i, c in enumerate(all_codes):
        row = diagnoses.get(c)
        if not row:
            evidence.append(dict(code=c, role="primary" if i == 0 else "secondary", status="absent_in_edition"))
            if crosses_edition:
                return {"status": "spanning_predecessor_review", "diagnoses": evidence}
            rendered.append("NA/absent/No_group/0/0/0")
            continue
        group = row["COMORBIDITY_GROUP"]
        if group != "No_group" and group not in subgroups:
            raise ValueError(f"Missing named comorbidity table entry for {c}")
        low = subgroups[group]["LOW_COMORBIDITY"] if group in subgroups else "0"
        flags = [k for k in ["MANIFESTATION_FLAG", "ECOI_FLAG", "UNACCEPTABLE_PDX", "UNSPECIFIED_PDX"] if row[k] != "0"]
        valid = row["CLINICAL_GROUP"] != "NA" and not flags
        evidence.append(dict(code=c, role="primary" if i == 0 else "secondary", row=row["line"], clinical_group=row["CLINICAL_GROUP"],
                             subchapter=row["SUBCHAPTER"], comorbidity_group=group, code_first_condition=row["CODE_FIRST"],
                             primary_errors=flags, primary_awarding=row["PRIMARY_AWARDING_FLAG"],
                             subgroup_row=subgroups[group]["line"] if group in subgroups else None))
        rendered.append("/".join([row["CLINICAL_GROUP"],row["SUBCHAPTER"],group,low,row["PRIMARY_AWARDING_FLAG"],str(int(valid))]))
        if i:
            present_groups.add(group)
    pairs = [r for r in interactions if r["GROUP1"] in present_groups and r["GROUP2"] in present_groups]
    facts = dict(edition=version, pdx_profile=rendered[0], sdx_profiles=",".join(rendered[1:]) or "none",
                 interaction_pairs=",".join(r["GROUP1"]+"/"+r["GROUP2"] for r in pairs) or "none")
    return {"status":"resolved_rows", "diagnoses":evidence, "interactions":pairs, "table_facts":facts}


def datespan(start, end):
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    return a < date(2025,10,1) <= b


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    for field in ["period-start","period-end","as-of","claim-record","assessment-record","timing-record",
                  "bill-type","timing","referral","principal","risk","adls"]:
        parser.add_argument("--"+field,required=True)
    parser.add_argument("--secondary",action="append",default=[],help="Repeat in actual claim order")
    parser.add_argument("--audience",choices=["public","reviewer"],default="reviewer")
    parser.add_argument("--initial-certification", type=Path, help="Pass an initial start-of-care encounter record to the payment calculation.")
    parser.add_argument("--payment-facts", type=Path, help="Optional JSON fields for the home health value-based payment wrapper")
    args = parser.parse_args()
    if args.initial_certification is not None and args.payment_facts is None:
        parser.error("--initial-certification requires --payment-facts.")
    events = {"period_start": args.period_start, "period_end": args.period_end}
    sources, methods = read_registry()
    packet = select(methods[METHOD], sources, events, args.as_of, args.audience)
    if packet["status"] != "sources_selected":
        print(json.dumps(packet,indent=2))
        return 3
    selected = {r["id"]: r for r in packet["basis"]}
    version = next(v for v,key in EDITIONS.items() if key in selected)
    source = selected[EDITIONS[version]]
    path = args.cache / source["sha256"]
    verify(path,source["sha256"])
    with ZipFile(path) as z:
        matched = inputs(read_tables(z,version),version,args.principal,args.secondary,datespan(args.period_start,args.period_end))
    result = packet | {"diagnosis_lookup":matched, "edition_member_root":f"HomeHealthGrouperSoftware/tables/Versions/{version}/RT/"}
    if matched["status"] != "resolved_rows":
        print(json.dumps(result,indent=2))
        return 3
    facts = {k:getattr(args,k) for k in ["claim_record","assessment_record","timing_record","bill_type","timing","referral","risk","adls"]}
    cmd = [sys.executable, str(ROOT/"scripts/payment_review.py"), "calculate", METHOD, "--audience",args.audience,"--as-of",args.as_of]
    for k,v in events.items():
        cmd.extend(["--event", f"{k}={v}"])
    for k,v in (facts | matched["table_facts"]).items():
        cmd.extend(["--input", f"{k}={v}"])
    calculation = json.loads(subprocess.check_output(cmd,cwd=ROOT,text=True))
    assignment = json.loads(calculation["calculations"][0]["lean_output"])
    result |= {"classification":assignment,"model_and_registry_sha256":calculation["model_and_registry_sha256"]}
    if assignment["status"] != "classified":
        print(json.dumps(result,indent=2))
        return 3
    rate = verified_lookup(args.cache,selected[WEIGHTS],rate_group,assignment["hipps"])
    result["official_group_row"] = rate
    if rate["status"] != "matched":
        print(json.dumps(result | {"status":"rate_unresolved"},indent=2))
        return 3
    if args.payment_facts:
        fields = json.loads(args.payment_facts.read_text())
        expected = {"ccn","fips","eligibility","quality","first_visit","period_class","span_days","visit_lines",
                    "agency_record","prior_payments","prior_outliers"}
        if not isinstance(fields,dict) or fields.keys()!=expected:
            parser.error("Payment JSON must contain exactly " + ", ".join(sorted(expected)))
        # Use the assigned HIPPS and the same service period, evidence cutoff and claim record.
        command = [sys.executable,str(ROOT/"scripts/home_health.py"),"--method","medicare-home-health-value-2025",
                   "--cache",str(args.cache.resolve()),"--period-start",args.period_start,"--period-end",args.period_end,
                   "--as-of",args.as_of,"--audience",args.audience,"--hipps",assignment["hipps"],"--claim-record",args.claim_record]
        if args.initial_certification is not None:
            command.extend(["--initial-certification", str(args.initial_certification.resolve())])
        for k,v in fields.items():
            command.extend(["--"+k.replace("_","-"),str(v)])
        run = subprocess.run(command,cwd=ROOT,text=True,stdout=subprocess.PIPE)
        if run.returncode not in {0,3}:
            raise ValueError("The downstream payment input could not be evaluated.")
        payment = json.loads(run.stdout)
        result["payment_review"] = payment
        print(json.dumps(result,indent=2))
        if run.returncode or not payment.get("calculations"):
            return 3
        priced = json.loads(payment["calculations"][0]["lean_output"])
        return 0 if priced["status"] == "conditional_on_verified_claim" else 3
    print(json.dumps(result,indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError,OSError,ValueError,subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Home health classification failed: {exc}")
