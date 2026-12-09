"""Check impossible SPA directory years against dated, hash-pinned CMS approval letters."""
import argparse
import csv
from datetime import date, datetime
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/spa-date-evidence.json"
MEDICAID_ENACTMENT_YEAR = 1965


def iso_date(value):
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError("Expected YYYY-MM-DD")
    return day


def checked(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch for {path.name}")
    return raw


def directory_day(raw):
    return datetime.strptime(raw, "%B %d, %Y").date()


def classify_rows(text):
    candidates = {}
    missing = []
    count = 0
    for row in csv.DictReader(io.StringIO(text)):
        count += 1
        try:
            day = directory_day(row["effective"])
        except ValueError:
            missing.append({"node": row["node"], "raw_effective": row["effective"]})
            continue
        if day.year < MEDICAID_ENACTMENT_YEAR:
            if row["node"] in candidates:
                raise ValueError(f"Duplicate candidate node {row['node']}")
            candidates[row["node"]] = row
    return count, candidates, missing


def html_day(raw, label):
    pattern = rf'<div class="field__label">{label} Date</div>\s*<div class="field__item"><time datetime="([^"]+)"'
    values = re.findall(pattern, raw.decode("utf-8"))
    if len(values) != 1:
        raise ValueError(f"Expected one structured {label} Date on the pinned CMS listing")
    return iso_date(values[0].split("T", 1)[0])


def approved_day(pdf_bytes, page):
    # Feed the verified bytes to Poppler directly, so replacing a cache path cannot change the result.
    result = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), "-layout", "-", "-"],
                            input=pdf_bytes, capture_output=True, check=True)
    text = " ".join(result.stdout.decode("utf-8").split())
    dates = re.findall(r"\b(?:approved effective|effective date of) ([A-Za-z]+) (\d{1,2})(?:st|nd|rd|th)?, (\d{4})\b",
                       text, re.IGNORECASE)
    if len(dates) != 1:
        raise ValueError("Expected exactly one decision sentence giving the effective date on the approval-letter page")
    month, day, year = dates[0]
    return directory_day(f"{month} {day}, {year}")


def audit(cache, as_of, audience):
    cutoff = iso_date(as_of)
    registry = json.loads(EVIDENCE.read_text())
    source_editions = [registry["snapshot"]]
    for item in registry["editions"]:
        source_editions.extend([item["listing"], item["approval"]])
    if any(not (access := s.get(audience + "_by")) or not access.get("evidence", "").strip()
           or iso_date(access["date"]) > cutoff for s in source_editions):
        return {"status": "access_unestablished", "audience": audience, "as_of": as_of}

    snapshot = registry["snapshot"]
    raw = checked(ROOT / snapshot["path"], snapshot["sha256"])
    count, candidates, missing = classify_rows(raw.decode("utf-8"))
    reviewed = {e["node"]: e for e in registry["editions"]}
    if set(reviewed) != set(candidates) or len(reviewed) != len(registry["editions"]):
        raise ValueError("The flagged directory nodes do not match the reviewed approval packets")
    confirmed = []
    for node, row in candidates.items():
        edition = reviewed[node]
        listing, approval = edition["listing"], edition["approval"]
        html = checked(cache / listing["sha256"], listing["sha256"])
        pdf = checked(cache / approval["sha256"], approval["sha256"])
        raw_effective = directory_day(row["effective"])
        effective = approved_day(pdf, edition["approval_letter_pdf_page"])
        if html_day(html, "Effective") != raw_effective or html_day(html, "Approval") != directory_day(row["approved"]):
            raise ValueError(f"CMS listing disagrees with the frozen directory CSV for {node}")
        if effective != iso_date(edition["legal_effective"]) or effective == raw_effective:
            raise ValueError(f"Approval effective date mismatch for {node}")
        if directory_day(row["approved"]) != iso_date(edition["approval_date"]) or approval["url"] not in row["linked_documents"].split(" | "):
            raise ValueError(f"Approval date or linked document identity mismatch for {node}")
        confirmed.append({"node": node, "directory_row": row, "cms_listing_effective": raw_effective.isoformat(),
                          "approval_letter_effective": effective.isoformat(), "approval_date": edition["approval_date"],
                          "directory_transmittal": edition["directory_transmittal"], "approved_transmittal": edition["approved_transmittal"],
                          "listing": listing, "approval": approval, "approval_letter_pdf_page": edition["approval_letter_pdf_page"],
                          "first_metadata_error_date": None, "individual_claim_identified": False})
    return {"status": "verified", "audience": audience, "as_of": as_of, "snapshot_sha256": snapshot["sha256"],
            "directory_rows": count, "screen": "effective year before 1965", "confirmed_discrepancies": confirmed,
            "unparseable_or_missing_effective_labels": missing}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path, help="Directory of SHA-256-addressed source files")
    parser.add_argument("--as-of", required=True, help="Evidence cutoff, YYYY-MM-DD")
    parser.add_argument("--audience", choices=["public", "reviewer"], default="reviewer")
    args = parser.parse_args()
    try:
        result = audit(args.cache, args.as_of, args.audience)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(json.dumps({"status": "unverified", "reason": str(exc)}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "verified" else 3


if __name__ == "__main__":
    sys.exit(main())
