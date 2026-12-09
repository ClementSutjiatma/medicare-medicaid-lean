"""Inventory documents behind inventoried CMS waiver records. Record the approved
application for each encoded age band when the publisher supplies one."""
from pathlib import Path
from urllib.parse import urljoin, quote, urlsplit, urlunsplit
import csv
from lxml import html

ROOT=Path(__file__).resolve().parents[1]
def safe_url(url):
    parts=urlsplit(url)
    return urlunsplit((parts.scheme,parts.netloc,quote(parts.path,safe="%/;:@!$&'()*+,-._~"),parts.query,""))

def inventory():
    rows=[]
    for p in sorted((ROOT/"evidence/waivers").glob("*.html")):
        for a in html.parse(str(p)).xpath("//main//a[@href]"):
            url=safe_url(urljoin("https://www.medicaid.gov",a.get("href")))
            path=urlsplit(url).path.lower()
            if not path.endswith((".pdf",".doc",".docx",".zip",".xlsx")):continue
            rows.append((p.stem," ".join(a.text_content().split()),url))
    dest=ROOT/"docs/waiver-documents.csv"
    with dest.open("w",newline="") as f:
        w=csv.writer(f); w.writerow(("waiver_node","publisher_label","document_url")); w.writerows(rows)
    return rows

if __name__=="__main__": inventory()
