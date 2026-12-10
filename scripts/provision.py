"""Look up a legal section and the Lean implementation status by citation."""
import argparse, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
arg=argparse.ArgumentParser()
arg.add_argument("citation",help='Exact citation, for example "42 CFR 409.65" or "SSA § 1902".')
args=arg.parse_args()
coverage=json.loads((ROOT/"docs/coverage.json").read_text())
links=json.loads((ROOT/"docs/policy-links.json").read_text())["sections"]
from fileinput import FileInput
parts = sorted((ROOT/"docs/federal-provisions").glob("part-*.jsonl"))
with FileInput(files=parts or [ROOT/"docs/federal-provisions.jsonl"], encoding="utf-8") as f:
    for line in f:
        row=json.loads(line)
        if row["citation"].casefold()==args.citation.casefold():
            print(row["heading"])
            print("Publisher source:",row["source"])
            legacy = coverage.get(row["citation"])
            methods = links.get(row["citation"], [])
            if legacy:
                print("Original Lean coverage:", legacy)
            for method in methods:
                print(f"Scoped method {method['method']}: {method['scope']}")
            if not legacy and not methods:
                print("Source text only")
            if methods:
                print("Select historical editions and event dates through scripts/payment_review.py.")

            print("\n".join(row["paragraphs"]))
            break
    else: raise SystemExit("Citation absent from this snapshot.")
