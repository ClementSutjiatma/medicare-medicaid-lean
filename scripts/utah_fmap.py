"""Select and execute the FY2018 Utah FMAP edition evidenced at a given cutoff."""
import argparse
import json
import subprocess
import sys
from payment_review import ROOT, published_editions, read_registry, select

METHOD = "medicaid-fmap-utah-fy2018-correction"
ROUTES = {
    "fmap-utah-fy2018-initial-inspection": "medicaid-fmap-utah-fy2018-original-filing",
    "fmap-annual-fy2018": "medicaid-published-annual-fmap",
    "fmap-utah-fy2018-correction-inspection": "medicaid-fmap-utah-fy2018-correction-filing",
    "fmap-utah-fy2018-correction": METHOD,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expenditure-date", required=True)
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--audience", choices=["public","reviewer"], default="reviewer")
    args = parser.parse_args()
    events = {"expenditure_date": args.expenditure_date}
    sources, methods = read_registry()
    history = published_editions(methods[METHOD], sources, events, args.as_of, args.audience)
    source = history["history"][0]["selected_source"]
    if source is None:
        print(json.dumps(history, indent=2))
        return 3
    method = methods[ROUTES[source]]
    decision = select(method, sources, events, args.as_of, args.audience)
    if decision["status"] != "sources_selected":
        print(json.dumps({"history":history, "decision":decision}, indent=2))
        return 3
    command = [sys.executable, str(ROOT / "scripts/payment_review.py"), "calculate", method["id"],
               "--as-of", args.as_of, "--audience", args.audience, "--event", "expenditure_date="+args.expenditure_date,
               "--input", "jurisdiction=UT"]
    packet=json.loads(subprocess.check_output(command, cwd=ROOT, text=True))
    packet["publication_history"] = history
    print(json.dumps(packet, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Utah FMAP review failed: {exc}")
