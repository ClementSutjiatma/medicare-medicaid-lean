"""Rebuild public Texas FY22/23 hospital tables from the registered PDFs and XLSX."""
import argparse
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree
from zipfile import ZipFile


def pdf_text(path):
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], check=True, capture_output=True).stdout.decode()


def integer(s):
    return -int(s[1:-1].replace(",", "")) if s.startswith("(") else int(s.replace(",", ""))


def cents(value):
    return int((Decimal(value) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def roster(path):
    text = pdf_text(path)
    results = {}
    tail = re.compile(r"([\d,]+)\s+(\d+[.]\d+)%\s+([\d,]+)\s+(Yes|No)\s+(\d+[.]\d+)%\s+(Yes|No)\s+\d+\s+\d+\s*$")
    for ccn, overall, rest in re.findall(r"^\s*(\d{6})\s+.+?\s+(Yes|No)\s+TX\b(.*)$", text, re.M):
        match = tail.search(rest)
        if not match or ccn in results:
            raise ValueError(f"Invalid annual roster row {ccn}")
        days, percent, day_cut, yes_days, percent_cut, yes_percent = match.groups()
        by_days, by_percent, qualifies = yes_days == "Yes", yes_percent == "Yes", overall == "Yes"
        if qualifies != (by_days or by_percent):
            raise ValueError(f"Published selection columns disagree for {ccn}")
        results[ccn] = dict(qualifies=qualifies, ssi_days=integer(days),
                            ssi_percent_basis_points=cents(percent), national_days_threshold=integer(day_cut),
                            national_percent_threshold_basis_points=cents(percent_cut),
                            qualifies_by_days=by_days, qualifies_by_percent=by_percent)
    return results


def audited_providers(report, workbook):
    audit = {}
    pattern = (r"^\s*(.+?)\s+Yes\s+\$\s*([\d,()]+)\s+\$\s*([\d,()]+)\s+"
               r"\$\s*([\d,()]+)\s+(Yes|No)\s+(?:Yes|No)")
    canonical = lambda text: re.sub("[^A-Z0-9]", "", text.upper())
    for name, paid, raw, difference, compliant in re.findall(pattern, pdf_text(report), re.M):
        label = canonical(name)
        if label in audit:
            raise ValueError(f"Ambiguous audit hospital name {name}")
        audit[label] = dict(audit_dsh_paid_dollars=integer(paid), audit_uncompensated_cost_dollars=integer(raw),
                            audit_remaining_or_excess_dollars=integer(difference), audit_complies=compliant == "Yes")
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    results = {}
    with ZipFile(workbook) as archive:
        strings = ["".join(t.text or "" for t in x.findall(".//m:t", ns))
                   for x in ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))]
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        for row in sheet.findall(".//m:row", ns):
            data = {}
            for cell in row.findall("m:c", ns):
                value = cell.findtext("m:v", None, ns)
                if value is not None:
                    column = re.sub(r"\d+", "", cell.attrib["r"])
                    data[column] = strings[int(value)] if cell.get("t") == "s" else value
            ccn = data.get("B", "")
            if not re.fullmatch(r"\d{6}", ccn) or "AD" not in data:
                continue
            name = data["C"]
            if ccn in results:
                raise ValueError(f"Ambiguous workbook CCN {ccn}")
            values = audit.pop(canonical(name))
            columns = {"X": "net_medicaid", "AB": "net_uninsured", "AC": "total_uncompensated",
                       "AD": "dsh_paid", "T": "dual_ffs_cost", "I": "dual_ffs_medicaid_revenue",
                       "J": "dual_ffs_other_revenue"}
            for column, field in columns.items():
                values["workbook_" + field + "_cents"] = cents(data[column])
            results[ccn] = {"hospital": name, **values}
    if audit or len(results) != 162:
        raise ValueError("Incomplete audit/workbook crosswalk")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("fy22-list", "fy23-list", "audit", "workbook", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = {"exceptions_2022": roster(args.fy22_list), "exceptions_2023": roster(args.fy23_list),
              "audit_2022": audited_providers(args.audit, args.workbook)}
    if (len(result["exceptions_2022"]), len(result["exceptions_2023"])) != (587, 582):
        raise ValueError("Incomplete exception roster")
    # One hospital per line keeps individual CCN changes visible in review.
    sections = ['  "sources": []', '  "methods": []']
    for table, rows in result.items():
        entries = [f'    "{ccn}": ' + json.dumps(row, ensure_ascii=False) for ccn, row in sorted(rows.items())]
        sections.append(f'  "{table}": {{\n' + ",\n".join(entries) + "\n  }")
    args.output.write_text("{\n" + ",\n".join(sections) + "\n}\n")


if __name__ == "__main__":
    main()
