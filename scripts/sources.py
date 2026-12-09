"""Verify the bundled corpus, or fetch missing documents from the listed official URLs."""
import argparse
import gzip
import hashlib
import json
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / "docs/sources.json").read_text())
LOCK = ROOT / "docs/manifest.json"

def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()

def fetch(item):
    name, url = item
    dest = ROOT / "evidence" / name
    if dest.is_file():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": "Public-source-research/1.0", "Accept-Encoding": "gzip"}), timeout=90) as response:
                if response.geturl().rstrip("/").endswith("/error"):
                    raise ValueError("publisher error page")
                data = response.read()
                if data.startswith(b"\x1f\x8b"):
                    data = gzip.decompress(data)
            if dest.suffix == ".xml":
                ET.fromstring(data)
            if dest.suffix == ".pdf" and not data.startswith(b"%PDF-"):
                raise ValueError("expected PDF")
            if dest.suffix == ".zip":
                from io import BytesIO
                with zipfile.ZipFile(BytesIO(data)) as archive:
                    if archive.testzip():
                        raise ValueError("bad archive")
            if dest.suffix in {".html", ".htm"} and b"<html" not in data[:8192].lower():
                raise ValueError("expected HTML")
            tmp = dest.with_suffix(dest.suffix + ".part")
            tmp.write_bytes(data)
            tmp.replace(dest)
            return
        except Exception as error:
            if attempt == 2:
                return name, str(error)
            time.sleep(attempt + 1)

def main():
    args = argparse.ArgumentParser()
    args.add_argument("action", choices=["fetch", "verify", "snapshot"])
    action = args.parse_args().action
    if action == "fetch":
        with ThreadPoolExecutor(max_workers=8) as pool:
            failures = [result for result in pool.map(fetch, CATALOG.items()) if result]
        if failures:
            raise SystemExit(str(failures))
    actual = {}
    for name in CATALOG:
        path = ROOT / "evidence" / name
        if not path.exists():
            raise SystemExit(f"Missing {name}")
        actual[name] = {"sha256": digest(path), "bytes": path.stat().st_size}
    if action == "snapshot":
        LOCK.write_text(json.dumps(actual, indent=2) + "\n")
    elif LOCK.exists() and actual != json.loads(LOCK.read_text()):
        raise SystemExit("Source snapshot mismatch. Inspect changed publisher versions.")
    elif action == "verify" and not LOCK.is_file():
        raise SystemExit("No manifest")
    print(f"{len(actual)} documents, {sum(row['bytes'] for row in actual.values()):,} bytes")
if __name__ == "__main__":
    main()
