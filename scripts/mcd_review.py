"""Look up a named CMS coverage edition, its service interval and its contractor."""
import argparse
import csv
import hashlib
import io
import json
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from zipfile import ZipFile
from payment_review import ROOT, read_registry, select

FORMATS = {"ncd": ("ncd", "ncd_trkg"), "lcd": ("all_lcd", "lcd"),
           "article": ("all_article", "article")}


@contextmanager
def open_release(path, digest, filename):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError("CMS export digest differs from the reviewed release.")
        stream.seek(0)
        with ZipFile(stream) as outer:
            member = filename + "_csv.zip"
            if outer.namelist().count(member) != 1:
                raise ValueError("Expected a single nested CMS CSV release.")
            with ZipFile(io.BytesIO(outer.read(member))) as archive:
                yield archive


def rows(archive, table):
    name = table + ".csv"
    if archive.namelist().count(name) != 1:
        raise ValueError(f"Expected one copy of {name}.")
    csv.field_size_limit(16_000_000)
    with archive.open(name) as binary, io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as text:
        reader = csv.DictReader(text)
        fields = reader.fieldnames or []
        if not fields or any(not f for f in fields) or len(set(fields)) != len(fields):
            raise ValueError(f"Ambiguous or missing column headings in {name}.")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Row width differs from headings in {name}.")
            yield row


def day(value):
    return value.split(" ")[0] if value else None


def contractor_numbers(archive, kind, record):
    foreign = ("contractor_id", "contractor_type_id", "contractor_version")
    def key(row):
        return tuple(row[name] for name in foreign)
    refs = set()
    for row in rows(archive, kind + "_x_contractor"):
        if (row[kind + "_id"], row[kind + "_version"]) != (record[kind + "_id"], record[kind + "_version"]):
            continue
        if kind == "article" and row["article_type"] != record["article_type"]:
            return None
        ref = key(row)
        if not all(ref) or ref in refs:
            return None
        refs.add(ref)
    numbers = {}
    for row in rows(archive, "contractor"):
        k = key(row)
        if k in refs:
            if k in numbers or not row["contractor_number"]:
                return None
            numbers[k] = row["contractor_number"]
    if set(numbers) != refs or not refs:
        return None
    return sorted(set(numbers.values()))


def article_type_label(archive, code):
    labels = [r["description"] for r in rows(archive, "article_type_lookup") if r["article_type_id"] == code]
    if len(labels) != 1 or not labels[0]:
        return None
    return labels[0]


def describe(kind, record, contractors, contract):
    if kind == "ncd":
        number, version = record["NCD_id"], record["NCD_vrsn_num"]
        facts = dict(edition_start=day(record["NCD_efctv_dt"]) or "unknown",
                     boundary=day(record["NCD_trmntn_dt"]) or "open",
                     final_status="final" if record["natl_cvrg_type"] == "True" else "unknown",
                     jurisdiction="national", coverage_level=record["cvrg_lvl_cd"])
        return {"document_id": number, "version": version, "title": record["NCD_mnl_sect_title"],
                "termination_first_inactive": day(record["NCD_trmntn_dt"]),
                "manual_section": record["NCD_mnl_sect"], "implementation": day(record["NCD_impltn_dt"]),
                "url": f"https://www.cms.gov/medicare-coverage-database/view/ncd.aspx?ncdid={number}&ncdver={version}"}, facts
    number, version = record[kind + "_id"], record[kind + "_version"]
    if kind == "lcd":
        start = day(record["rev_eff_date"])
        # The original effective date can establish the first version only.
        if not start and version == "1":
            start = day(record["orig_det_eff_date"])
        ends = [day(record[k]) for k in ("rev_end_date", "ent_det_end_date", "date_retired")]
    else:
        start = day(record["article_eff_date"])
        ends = [day(record[k]) for k in ("article_rev_end_date", "article_end_date", "date_retired")]
    status = record["status"]
    draft = bool(record["display_id"]) or status == "P"
    bound = min((v for v in ends if v), default="open" if status == "A" else "unknown")
    facts = dict(edition_start=start or "unknown", boundary=bound,
                 final_status="proposal" if draft else "final" if status in ("R", "A") else "unknown",
                 jurisdiction="unknown" if not contract or not contractors else
                 ("match" if contract in contractors else "mismatch"), coverage_level="0")
    return {"document_id": number, "version": version, "title": record["title"], "contractors": contractors,
            "raw_status": status, "display_id": record["display_id"] or None,
            "end_fields": {key: day(record[key]) for key in (
                ("rev_end_date", "ent_det_end_date", "date_retired") if kind == "lcd" else
                ("article_rev_end_date", "article_end_date", "date_retired"))},
            "url": f"https://www.cms.gov/medicare-coverage-database/view/{kind}.aspx?{kind}id={number}&ver={version}"}, facts


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kind", choices=tuple(FORMATS))
    cli.add_argument("id", help="Numeric CMS record ID")
    cli.add_argument("--version", help="Require an exact version")
    cli.add_argument("--contract", help="CMS contractor number for a local record")
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--service", required=True)
    cli.add_argument("--as-of", required=True)
    cli.add_argument("--audience", default="reviewer", choices=["reviewer","public"])
    a = cli.parse_args()
    if not a.id.isascii() or not a.id.isdecimal():
        cli.error("Use the numeric CMS document ID.")
    if a.version is not None and (not a.version.isascii() or not a.version.isdecimal()):
        cli.error("Use the numeric CMS version.")
    kind = a.kind
    method = f"medicare-mcd-{kind}-edition"
    sources, methods = read_registry()
    review = select(methods[method], sources, {"service":a.service}, a.as_of, a.audience)
    if review["status"] != "sources_selected":
        print(json.dumps(review, indent=2))
        return 3
    src = sources[f"mcd-20261129-{kind}"]
    digest = src["sha256"]
    filename, table = FORMATS[kind]
    prefix = "NCD" if kind == "ncd" else kind
    with open_release(a.cache / digest, digest, filename) as archive:
        matched = [r for r in rows(archive, table) if r[prefix+"_id"] == a.id and
                   (not a.version or r["NCD_vrsn_num" if kind == "ncd" else kind+"_version"] == a.version)]
        if len(matched) != 1:
            review["edition_selection"] = "missing_or_ambiguous_in_this_release"
            print(json.dumps(review, indent=2))
            return 3
        record = matched[0]
        contractors = None if kind == "ncd" else contractor_numbers(archive, kind, record)
        edition, inputs = describe(kind, record, contractors, a.contract)
        if kind == "article":
            edition["article_type_id"] = record["article_type"]
            edition["article_type"] = article_type_label(archive, record["article_type"])
    command = [sys.executable, str(ROOT/"scripts/payment_review.py"), "calculate", method,
               "--event", "service="+a.service, "--as-of", a.as_of, "--audience", a.audience]
    for key,val in inputs.items():
        command.extend(["--input",f"{key}={val}"])
    reviewed = json.loads(subprocess.check_output(command, cwd=ROOT, text=True))
    reviewed["cms_record"] = edition | {"table": table, "archive_sha256": digest}
    reviewed["lookup_script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    print(json.dumps(reviewed, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
        sys.exit(f"Coverage review failed: {e}")
