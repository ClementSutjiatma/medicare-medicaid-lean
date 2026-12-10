"""Download additional publisher documents from the bundled state inventories."""
import argparse, csv, hashlib, json, shutil, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, quote, unquote
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor

ROOT=Path(__file__).resolve().parents[1]

def targets(jurisdictions, collection):
    with (ROOT/"docs/waivers.csv").open() as f:
        states={r["node"]:r["jurisdiction"] for r in csv.DictReader(f)}
    filename="amendments.csv" if collection=="amendments" else "waiver-documents.csv"
    with (ROOT/"docs"/filename).open() as f:
        seen=set()
        for r in csv.DictReader(f):
            state=r["jurisdiction"] if collection=="amendments" else states[r["waiver_node"]]
            if jurisdictions and state not in jurisdictions: continue
            links=r["linked_documents"].split(" | ") if collection=="amendments" else [r["document_url"]]
            for link in links:
                parts=urlsplit(link)
                if parts.scheme not in ("http","https"): continue
                url=urlunsplit((parts.scheme,parts.netloc,quote(parts.path,safe="/%:@!$&'()*+,;=-._~"),parts.query,""))
                if url in seen: continue
                seen.add(url)
                yield state,url

def archive(row, directory):
    state,url=row
    tag=hashlib.sha256(url.encode()).hexdigest()[:20]
    name=Path(unquote(urlsplit(url).path)).name
    dest=directory/state.replace("/","-")/(tag+"-"+name)
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix(dest.suffix+".part")
    for attempt in range(3):
        try:
            acquired_at = None
            if not dest.exists():
                with urlopen(Request(url,headers={"User-Agent":"Public-policy-research/1.0"}),timeout=45) as r, tmp.open("wb") as f:
                    shutil.copyfileobj(r,f)
                with tmp.open("rb") as f:
                    header=f.read(8)
                if dest.suffix.lower()==".pdf" and not header.startswith(b"%PDF"):
                    raise ValueError("expected PDF")
                if dest.suffix.lower() in {".zip",".docx",".xlsx"} and not header.startswith(b"PK"):
                    raise ValueError("expected ZIP-format container")
                tmp.replace(dest)
                acquired_at = datetime.now(timezone.utc).isoformat()
            with dest.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
            return dict(state=state,url=url,path=str(dest),sha256=digest,
                        acquired_at_utc=acquired_at,observed_at_utc=datetime.now(timezone.utc).isoformat())
        except (OSError, ValueError) as e:
            tmp.unlink(missing_ok=True)
            if attempt==2:return dict(state=state,url=url,error=str(e))
            time.sleep(2**attempt)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("collection",choices=["amendments","waivers"])
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--jurisdiction",action="append")
    g.add_argument("--all",action="store_true")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    errors=0
    with (a.out/(a.collection+"-receipts.jsonl")).open("a") as log, ThreadPoolExecutor(4) as pool:
        for r in pool.map(lambda row:archive(row,a.out),targets(a.jurisdiction,a.collection)):
            log.write(json.dumps(r)+"\n");log.flush();errors+=int("error" in r)
    if errors:raise SystemExit(f"{errors} publisher downloads failed; see receipts.")
if __name__=="__main__":main()
