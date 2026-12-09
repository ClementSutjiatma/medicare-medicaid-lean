"""Cross-check CMS summary age bands against the matching revision of Appendix B-1
in downloaded approved applications. Empty upper cells are left unverified."""
import csv, re, subprocess, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
GROUPS=("Aged","Disabled (Physical)","Disabled (Other)","Brain Injury","HIV/AIDS","Medically Fragile",
        "Technology Dependent","Autism","Developmental Disability","Intellectual Disability",
        "Mental Illness","Serious Emotional Disturbance")
ROW=re.compile(r'^\s*('+'|'.join(re.escape(x) for x in GROUPS)+r')\s+(\d{1,3})(?:\s+(\d{1,3}))?\s*$',re.M)
def check(row):
    node=row["cms_node"]; match=re.search(r'\((\d{4})\.R(\d+)\.(\d+)\)',row["waiver_version"])
    if not match:return [(node,"","","","","unrecognized revision","")]
    number,revision,amendment=match.groups()
    key=f'{row["state"]}{number}R{revision}{amendment}'
    archive=ROOT/"evidence/waiver-applications"/(node+".zip")
    if not archive.exists():return [(node,"","","","","archive unavailable","")]
    with zipfile.ZipFile(archive) as bundle:
        files=[n for n in bundle.namelist() if re.sub(r'[^A-Z0-9]','',Path(n).stem.upper())==key]
        if len(files)!=1:return [(node,"","","","","exact PDF filename unavailable","")]
        pdf=files[0]
        run=subprocess.run(["pdftotext","-layout","-","-"],input=bundle.read(pdf),capture_output=True)
    if run.returncode: return [(node,pdf,"","","","extractor failure","")]
    text=run.stdout.decode("utf-8",errors="replace")
    if f'{row["state"]}.{number}.R{revision}.{amendment}' not in text:
        return [(node,pdf,"","","","unconfirmed revision in PDF","")]
    section=re.search(r'served in each subgroup:(.*?)\bb\.\s+Additional Criteria',text,re.S|re.I)
    if not section:return [(node,pdf,"","","","table unavailable","")]
    matches=ROW.findall(section[1]); result=[]
    for group,low,high in matches:
        status=("numeric difference for review" if low!=row["min_age"] or (high and high!=row["max_age_inclusive"])
                else "both bounds agree" if high else "lower agrees; upper cell blank in text extraction")
        result.append((node,pdf,group,low,high,status,row["age_phrase"]))
    return result or [(node,pdf,"","","","no labeled numeric row extracted","")]
def main():
    with (ROOT/"docs/waiver-age-sources.csv").open() as f: rows=list(csv.DictReader(f))
    with (ROOT/"docs/approval-age-checks.csv").open("w",newline="") as f, ThreadPoolExecutor(4) as pool:
        w=csv.writer(f);w.writerow(("node","pdf_member","target_subgroup","min_age","max_age","comparison","summary_age_phrase"))
        for result in pool.map(check,rows):w.writerows(result)
if __name__=="__main__":main()
