"""Verify statutory-history enactments and the GovInfo metadata identifying each one."""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

from payment_evidence import capture
from payment_review import ROOT

MANIFEST = ROOT / "docs/statutory-source-archive.json"


def catalog():
    index = json.loads(MANIFEST.read_text())
    rows = index["records"]
    keys = [r["reference"] for r in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate statutory source reference.")
    for row in rows:
        for field in ("pdf","metadata"):
            asset = row[field]
            if not re.fullmatch(r"[0-9a-f]{64}",asset["sha256"]) or not asset["url"].startswith("https://www.govinfo.gov/"):
                raise ValueError(f"Invalid GovInfo asset in {row['reference']}.")
        for field in ("public_by","reviewer_by"):
            date.fromisoformat(row[field])
    return rows


def verify_identity(row, directory):
    with (directory/row["pdf"]["sha256"]).open("rb") as pdf:
        if pdf.read(5) != b"%PDF-":
            raise ValueError(f"{row['reference']} is missing its PDF signature")
    root = ET.parse(directory/row["metadata"]["sha256"]).getroot()
    ref = row["reference"]
    if ref.startswith("/us/pl/"):
        law = "-".join(ref.split("/")[3:5])
        prefix = re.compile(r"Public Law(?: No\.?)? " + re.escape(law),re.I)
        if not any(prefix.fullmatch(" ".join((v.text or "").split())) for v in root.iter()
                   if v.tag.split("}")[-1] in {"identifier","title"}):
            raise ValueError(f"GovInfo metadata does not identify {law}.")
    elif ref.startswith("/us/act/"):
        if root.findtext(".//{*}granuleDate") != ref.split("/")[3]:
            raise ValueError("Statutes at Large granule date differs from the cited Act.")
        if root.findtext(".//{*}chapter") != ref.split("/")[4][2:]:
            raise ValueError("Statutes at Large chapter differs from the cited Act.")
    else:
        raise ValueError("Unknown law reference format.")
    # A Statutes at Large MODS record can also describe the entire parent volume.
    # Only use the PDF rendition of the law's own primary location.
    renditions = {node.text for node in root.findall("./{*}location/{*}url")
                  if node.get("displayLabel") == "PDF rendition" and node.get("access") == "raw object"}
    if row["pdf"]["url"] not in renditions:
        raise ValueError("The cited PDF is not the primary MODS record's law rendition.")
    dates = {n.text for n in root.findall(".//{*}" + row["catalog_date_field"])}
    if row["law_date_in_catalog"] not in dates:
        raise ValueError("Cataloged law date is missing from the retained metadata.")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("directory",type=Path)
    ap.add_argument("--offline",action="store_true")
    ap.add_argument("--reference",help="Exact reference, for example /us/pl/89/97")
    a=ap.parse_args()
    rows=[r for r in catalog() if not a.reference or r["reference"]==a.reference]
    if not rows:ap.error("No matching archived enactment.")
    a.directory.mkdir(parents=True,exist_ok=True)
    errors=0
    with (a.directory/"verification-receipts.jsonl").open("a") as log:
        for row in rows:
            try:
                for field in ("pdf","metadata"):
                    asset=row[field] | {"id":row["reference"]+"/"+field}
                    receipt=capture(asset,a.directory,a.offline)
                    log.write(json.dumps(receipt)+"\n")
                verify_identity(row,a.directory)
            except (OSError,ValueError,ET.ParseError,subprocess.SubprocessError) as err:
                errors+=1
                print(f"{row['reference']}: {err}",file=sys.stderr)
    print(f"{len(rows)-errors}/{len(rows)} statutory sources and their metadata verified")
    return int(errors>0)


if __name__=="__main__":
    sys.exit(main())
