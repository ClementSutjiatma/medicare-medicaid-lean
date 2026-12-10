"""Reconstruct the CMS Medicaid DSH state-plan-rate-year archive census offline."""
import argparse
from collections import Counter
import csv
from datetime import date
from decimal import Decimal
from hashlib import sha256
from html.parser import HTMLParser
import io
import json
from pathlib import Path, PurePosixPath
import re
from urllib.parse import urljoin
from xml.etree import ElementTree as ET
from zipfile import ZipFile

DOCS = Path(__file__).resolve().parents[1] / "docs"
SOURCES = DOCS / "dsh-hospital-sources.json"
CENSUS = DOCS / "dsh-hospital-index.json"
STATES = frozenset("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())
SS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
NATIVE_CA = "SPRY13/CA-13-Annual DSH Report, 1 of 3 rev 5.16.17.xlsx"
CSV_FIELDS = {
    "I": "Regular IP/OP Medicaid FFS Rate Payments",
    "L": "Total Medicaid IP/OP Medicaid Payments",
    "M": "Total Cost of Care - Medicaid IP/OP Services",
    "N": "Total Medicaid Uncompensated Care Costs",
    "S": "Total Eligible Uncompensated Care Costs",
    "U": "Total In-State DSH Payments Received",
    "V": "Total Out-of-State DSH Payments Received",
}


def read_source(folder, source):
    path = folder / source["file"]
    if not path.exists():
        path = folder / source["sha256"]
    data = path.read_bytes()
    if sha256(data).hexdigest() != source["sha256"] or len(data) != source["bytes"]:
        raise ValueError(f"Source bytes do not match {source['id']}")
    return data


class AnnualLinks(HTMLParser):
    def __init__(self, base_url):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.link = None
        self.links = {}

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.link = (dict(attrs).get("href", ""), [])

    def handle_data(self, data):
        if self.link is not None:
            self.link[1].append(data)

    def handle_endtag(self, tag):
        if tag != "a" or self.link is None:
            return
        url, parts = self.link
        self.link = None
        label = " ".join("".join(parts).split())
        match = re.fullmatch(r"SPRY (\d{4}) DSH Reports", label)
        if match:
            year = int(match[1])
            if year in self.links:
                raise ValueError(f"Ambiguous index links for {year}")
            self.links[year] = (label, urljoin(self.base_url, url))


def member_role(name, raw, nested):
    base = PurePosixPath(name).name
    suffix = PurePosixPath(base).suffix.lower()
    if base.startswith("~$"):
        return "office_lock", None
    if suffix == ".lnk":
        return "shortcut", None
    if suffix == ".zip":
        return "nested_archive", None
    match = re.match(r"([A-Z]{2})(?=[^A-Z])", base)
    if not match or match[1] not in STATES:
        raise ValueError(f"Unclassified jurisdiction label: {name}")
    if suffix not in {".xls", ".xlsm", ".xlsx", ".xlk"}:
        raise ValueError(f"Unclassified file format: {name}")
    if not raw.startswith((b"PK\x03\x04", bytes.fromhex("d0cf11e0a1b11ae1"))):
        raise ValueError(f"Unrecognized workbook signature: {name}")
    if suffix == ".xlk":
        return "workbook_backup", match[1]
    return ("nested_workbook" if nested else "posted_workbook"), match[1]


def enumerate_members(raw, container=None):
    records = []
    with ZipFile(io.BytesIO(raw)) as archive:
        names = set()
        for info in archive.infolist():
            if info.filename in names:
                raise ValueError(f"Duplicate ZIP member {info.filename}")
            names.add(info.filename)
            if info.is_dir():
                continue
            data = archive.read(info)  # ZipFile.read also validates the CRC.
            role, state = member_role(info.filename, data, container is not None)
            entry = {"name": info.filename, "role": role, "state": state,
                     "bytes": len(data), "sha256": sha256(data).hexdigest()}
            if container is not None:
                entry["container"] = container
            records.append(entry)
            if role == "nested_archive":
                if container is not None:
                    raise ValueError("Unexpected additional nesting")
                records.extend(enumerate_members(data, info.filename))
    return records


def annual_report(source, raw):
    year = source["state_plan_rate_year"]
    members = enumerate_members(raw)
    outer = [m for m in members if m["role"] == "posted_workbook"]
    for member in outer:
        stem = PurePosixPath(member["name"]).name
        if not re.match(rf"^[A-Z]{{2}}[- /_]+(?:{year}|{str(year)[2:]})(?!\d)", stem):
            raise ValueError(f"Workbook label disagrees with index year: {stem}")
    nested = [m for m in members if m["role"] == "nested_workbook"]
    outer_hashes = {m["sha256"] for m in outer}
    present = {m["state"] for m in outer}
    return {"state_plan_rate_year": year, "source_id": source["id"],
            "present": sorted(present), "absent": sorted(STATES - present),
            "posted_workbooks": len(outer), "nested_workbooks": len(nested),
            "nested_byte_identical_to_posted": sum(m["sha256"] in outer_hashes for m in nested),
            "members": members}


def california_sheet(raw):
    with ZipFile(io.BytesIO(raw)) as year_zip:
        native = year_zip.read(NATIVE_CA)
    with ZipFile(io.BytesIO(native)) as workbook:
        sheets = list(ET.fromstring(workbook.read("xl/workbook.xml")).iter(SS + "sheet"))
        if len(sheets) != 1 or sheets[0].get("name") != "Annual Reporting Requirements":
            raise ValueError("California workbook structure changed")
        strings = ["".join(t.text or "" for t in item.iter(SS + "t"))
                   for item in ET.fromstring(workbook.read("xl/sharedStrings.xml")).iter(SS + "si")]
        data = ET.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
    rows = {}
    for row in data.iter(SS + "row"):
        cells = {}
        for cell in row.iter(SS + "c"):
            value = cell.findtext(SS + "v")
            if value is not None:
                column = re.fullmatch(r"([A-Z]+)\d+", cell.attrib["r"])[1]
                cells[column] = strings[int(value)] if cell.get("t") == "s" else value
        rows[int(row.attrib["r"])] = cells
    for column, field in CSV_FIELDS.items():
        label = " ".join(rows[5][column].split()).removesuffix(" (c) (d)")
        if label != field:
            raise ValueError(f"Native column header differs for {field}")
    return sha256(native).hexdigest(), rows


def canonical_name(name):
    return name.strip().rstrip("*").rstrip()


def compare_csv(data, california_archive):
    digest, rows = california_sheet(california_archive)
    native_names = {}
    for number, cells in rows.items():
        if name := cells.get("A"):
            native_names.setdefault(canonical_name(name), []).append((number, cells))
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    groups, matches, counts = Counter(), set(), {f: Counter() for f in CSV_FIELDS.values()}
    sample = None
    for record in reader:
        groups[(record["Year"], record["State"])] += 1
        if (record["Year"], record["State"]) != ("2013", "California"):
            continue
        name = canonical_name(record["Hospital Name"])
        candidates = native_names.get(name, [])
        if len(candidates) != 1 or name in matches:
            raise ValueError(f"Ambiguous hospital name join for {name}")
        number, native = candidates[0]
        matches.add(name)
        cells = {}
        for column, field in CSV_FIELDS.items():
            v1, v2 = native.get(column), record[field]
            if v1 in (None, "") or v2 == "":
                status = "blank_in_one_or_both"
            else:
                status = "same" if Decimal(v1) == Decimal(v2) else "different"
            counts[field][status] += 1
            cells[field] = {"cell": f"{column}{number}", "workbook_value": v1,
                            "csv_value": v2, "comparison": status}
        if name == "ARROWHEAD REGIONAL MEDICAL CENTER":
            sample = {"hospital": name, "csv_line": reader.line_num, "workbook_row": number,
                      "native_medicaid_provider": native["W"], "csv_medicaid_provider": record["Medicaid Provider Number"],
                      "native_medicare_provider": native["X"], "csv_medicare_provider": record["Medicare Provider Number"],
                      "fields": cells}
    return {"dataset_id": "cms-dsh-hospital-data-csv",
            "rows_by_year_and_state": [{"year": y, "state": st, "rows": n} for (y, st), n in sorted(groups.items())],
            "workbook_source_id": "cms-dsh-hospital-spry-2013", "workbook_name": NATIVE_CA, "workbook_sha256": digest,
            "matched_california_2013_hospital_names": len(matches), "field_counts": counts, "example": sample}


def cutoff_date(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"Expected YYYY-MM-DD, got {value!r}")
    return date.fromisoformat(value)


def require_access(sources, public_as_of=None, reviewer_as_of=None):
    for cutoff, key in [(public_as_of, "exact_edition_public_by"), (reviewer_as_of, "reviewer_local_date")]:
        if cutoff is None:
            continue
        missing = [s["id"] for s in sources
                   if not s.get(key) or cutoff_date(s[key]) > cutoff]
        if missing:
            raise ValueError(f"No complete census at {key} cutoff {cutoff}: "
                             f"{len(missing)} exact editions unavailable, including {missing[0]}")


def build(manifest, folder, public_as_of=None, reviewer_as_of=None):
    require_access(manifest["sources"], public_as_of, reviewer_as_of)
    sources = {r["id"]: r for r in manifest["sources"]}
    if len(sources) != len(manifest["sources"]):
        raise ValueError("Duplicate source ID")
    directory = sources["cms-dsh-hospital-report-index"]
    parser = AnnualLinks(directory["url"])
    parser.feed(read_source(folder, directory).decode("utf-8"))
    annual = [s for s in sources.values() if s["state_plan_rate_year"] is not None]
    registered = {s["state_plan_rate_year"]: (s["label"], s["url"]) for s in annual}
    if len(registered) != len(annual) or registered != parser.links:
        raise ValueError("Annual links and source manifest disagree")
    national = sources["cms-dsh-hospital-data-catalog"]
    catalog = json.loads(read_source(folder, national))
    catalog_entry, = (s for s in catalog["dataset"] if s["identifier"] == manifest["catalog_dataset"]["identifier"])
    csv_source = sources["cms-dsh-hospital-data-csv"]
    if (csv_source["url"] not in [d.get("downloadURL") for d in catalog_entry["distribution"]]
        or any(catalog_entry[k] != v for k, v in manifest["catalog_dataset"].items())):
        raise ValueError("Catalog distribution metadata does not match")
    reports = []
    for source in sorted(annual, key=lambda row: row["state_plan_rate_year"]):
        raw = read_source(folder, source)
        reports.append(annual_report(source, raw))
        if source["state_plan_rate_year"] == 2013:
            california_archive = raw
    comparison = compare_csv(read_source(folder, csv_source), california_archive)
    return {"jurisdictions": sorted(STATES), "annual": reports, "catalog_comparison": comparison}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_directory", type=Path)
    parser.add_argument("--check", action="store_true", help="Compare with the checked-in census")
    parser.add_argument("--public-as-of", type=cutoff_date, metavar="YYYY-MM-DD",
                        help="Require every exact edition to have public access evidence by this local date")
    parser.add_argument("--reviewer-as-of", type=cutoff_date, metavar="YYYY-MM-DD",
                        help="Require reviewer acquisition of every exact edition by this local date")
    args = parser.parse_args()
    try:
        result = build(json.loads(SOURCES.read_text()), args.source_directory, args.public_as_of, args.reviewer_as_of)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    if args.check:
        if result != json.loads(CENSUS.read_text()):
            raise SystemExit("Reconstructed census differs")
        print("Verified linked annual ZIPs, member digests, jurisdiction labels and California CSV comparison.")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
