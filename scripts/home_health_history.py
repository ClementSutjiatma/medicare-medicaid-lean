"""Resolve home health timing and admission source at a historical processing event."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from payment_review import ROOT

METHOD = "medicare-home-health-history-2025"


def snapshot(s):
    return "/".join(s[k] for k in ("start","finish","processing","known","id")) if s else "unknown"


def history(rows):
    if rows is None:
        return "unknown"
    return ",".join("/".join(r[k] for k in ("key","kind","start","finish","posted","known","state")) for r in rows) or "none"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",type=Path,required=True,help="One beneficiary's de-identified, reconciled ledger JSON")
    parser.add_argument("--as-of",required=True)
    parser.add_argument("--audience",choices=["reviewer","public"],default="reviewer")
    parser.add_argument("--group-facts",type=Path,help="Matched diagnosis and assessment inputs for downstream classification")
    parser.add_argument("--payment-facts",type=Path,help="Final claim factors for the downstream payment wrapper")
    parser.add_argument("--initial-certification",type=Path,help="Initial face-to-face record for the same admission and payment period")
    parser.add_argument("--cache",type=Path)
    args=parser.parse_args()
    if (args.group_facts and not args.cache) or (args.payment_facts and not args.group_facts):
        parser.error("Grouping requires --cache and payment requires --group-facts")
    d=json.loads(args.record.read_text())
    if args.initial_certification is not None:
        if not args.payment_facts:
            parser.error("--initial-certification requires --payment-facts")
        if d["admission"] != d["period_start"]:
            parser.error("The initial certification must refer to the period starting on admission.")
    events={k:d[k] for k in ("period_start","period_end","processing")}
    claim=d["claim"]
    occurrences=d["occurrences"]
    facts=dict(admission=d["admission"],claim_record="/".join([claim["known"],claim["id"]]),
               hh_snapshot=snapshot(d["hh_snapshot"]),stay_snapshot=snapshot(d["stay_snapshot"]),
               hh_history=history(d["hh_history"]),stay_history=history(d["stay_history"]),
               occurrences=("unknown" if occurrences is None else ",".join(r["date"]+"/"+r["code"] for r in occurrences) or "none"))
    cmd=[sys.executable,str(ROOT/"scripts/payment_review.py"),"calculate",METHOD,"--as-of",args.as_of,"--audience",args.audience]
    for k,v in events.items():
        cmd.extend(["--event",f"{k}={v}"])
    for k,v in facts.items():
        cmd.extend(["--input",f"{k}={v}"])
    run=subprocess.run(cmd,cwd=ROOT,text=True,stdout=subprocess.PIPE)
    if run.returncode not in {0,3}:
        raise ValueError("Invalid history inputs")
    packet=json.loads(run.stdout)
    if not packet.get("calculations"):
        print(json.dumps(packet,indent=2))
        return 3
    result=json.loads(packet["calculations"][0]["lean_output"])
    # Temporal evidence is filtered inside Lean. The dated ledger may contain later versions;
    # show only the matched calculation, without echoing the private input history to callers.
    del packet["calculations"]
    packet["history_result"]=result
    if result["status"]!="classified" or not args.group_facts:
        print(json.dumps(packet,indent=2))
        return 0 if result["status"]=="classified" else 3
    g=json.loads(args.group_facts.read_text())
    expected={"assessment_record","bill_type","principal","risk","adls","secondary"}
    if not isinstance(g,dict) or g.keys()!=expected or not isinstance(g["secondary"],list):
        parser.error("Group JSON requires assessment_record, bill_type, principal, risk, adls and a secondary array")
    known=[d["hh_snapshot"]["known"],claim["known"]]
    if result["referral_basis"]=="claim_and_history":
        known.append(d["stay_snapshot"]["known"])
    cmd=[sys.executable,str(ROOT/"scripts/home_health_group.py"),"--as-of",args.as_of,"--audience",args.audience,
         "--cache",str(args.cache.resolve()),"--period-start",d["period_start"],"--period-end",d["period_end"],
         "--timing-record",max(known)+"/"+d["hh_snapshot"]["id"],"--timing",result["timing"],"--referral",result["referral"],
         "--claim-record",facts["claim_record"]]
    for k in sorted(expected-{"secondary"}):
        cmd.extend(["--"+k.replace("_","-"),g[k]])
    for code in g["secondary"]:
        cmd.extend(["--secondary",code])
    if args.payment_facts:
        cmd.extend(["--payment-facts",str(args.payment_facts.resolve())])
    if args.initial_certification is not None:
        cmd.extend(["--initial-certification",str(args.initial_certification.resolve())])
    run=subprocess.run(cmd,cwd=ROOT,text=True,stdout=subprocess.PIPE)
    if run.returncode not in {0,3}:
        raise ValueError("Invalid downstream group or payment facts")
    packet["group_review"]=json.loads(run.stdout)
    print(json.dumps(packet,indent=2))
    return run.returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError,TypeError,OSError,ValueError) as exc:
        raise SystemExit(f"Home health history review failed: {exc}")
