"""Capture or verify the exact official files used by the payment review methods.

The user supplies the destination directory. This command appends acquisition or
verification receipts. It never sets a rule-effective date or historical access date.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlparse

from payment_review import ROOT, read_registry
from rule_history import load_series


def verify(path, expected):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"Expected SHA-256 {expected}, received {actual}")


def capture(source, directory, offline, downloads=None):
    digest = source["sha256"]
    final_path = directory / digest
    receipt = {"source": source["id"], "sha256": digest, "url": source["url"],
               "acquired_at_utc": None, "observed_at_utc": None}
    if final_path.exists() or offline:
        verify(final_path, digest)
    else:
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as temp:
            temporary_path = Path(temp.name)
        try:
            filename = unquote(Path(urlparse(source["url"]).path).name)
            supplied = downloads / filename if downloads else None
            if supplied and supplied.is_file():
                shutil.copyfile(supplied, temporary_path)
                receipt["imported_filename"] = filename
            elif source.get("license_url"):
                page = source.get("publisher_download_page") or source["license_url"]
                raise ValueError(f"Download {filename} from {page}, then rerun with --from-downloads DIRECTORY.")
            else:
                run = subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                                      "--proto", "=https", "--proto-redir", "=https",
                                      "--max-time", "180", "--retry", "2", "--output", str(temporary_path),
                                      "--write-out", "%{url_effective}", source["url"]],
                                     check=True, capture_output=True, text=True)
                receipt["retrieved_url"] = run.stdout
            verify(temporary_path, digest)
            temporary_path.replace(final_path)
            if "imported_filename" in receipt:
                receipt["imported_at_utc"] = datetime.now(timezone.utc).isoformat()
            else:
                receipt["acquired_at_utc"] = datetime.now(timezone.utc).isoformat()
        finally:
            temporary_path.unlink(missing_ok=True)
    receipt["observed_at_utc"] = datetime.now(timezone.utc).isoformat()
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--source", action="append", help="Fetch a named registered source or source collection (repeatable)")
    scope.add_argument("--method", help="Only fetch the sources required by this method")
    parser.add_argument("--offline", action="store_true", help="Verify existing files and record observation")
    parser.add_argument("--from-downloads", type=Path, help="Import publisher-named files after verifying their registered checksums")
    args = parser.parse_args()
    if args.from_downloads and not args.from_downloads.is_dir():
        parser.error("--from-downloads requires an existing directory")
    sources, methods = read_registry()
    if args.method and args.method not in methods:
        parser.error("Unknown payment method")
    if not args.method:
        proposal = load_series()["proposed"]
        if proposal["id"] in sources:
            parser.error("Historical proposal ID collides with a payment source")
        sources[proposal["id"]] = proposal
        for collection in json.loads((ROOT / "docs/source-collections.json").read_text()):
            if collection["id"] in sources:
                parser.error(f"Duplicate source collection {collection['id']}")
            sources[collection["id"]] = collection
    ids = set(args.source or sources)
    if ids - sources.keys():
        parser.error("Unknown source IDs: " + ", ".join(sorted(ids - sources.keys())))
    if args.method:
        method = methods[args.method]
        ids = {r["source"] for r in method["requirements"]} | set(method.get("validation_sources", []))
        for series in method.get("source_series", []):
            ids.update(series["editions"])
        for history in method.get("edition_history", []):
            ids.update(entry["source"] for entry in history["entries"])
    args.directory.mkdir(parents=True, exist_ok=True)
    errors = 0
    with (args.directory / "receipts.jsonl").open("a") as log:
        for key in sorted(ids):
            try:
                row = capture(sources[key], args.directory, args.offline, args.from_downloads)
            except (OSError, ValueError, subprocess.CalledProcessError) as error:
                row = {"source": key, "url": sources[key]["url"], "error": str(error),
                       "checked_at_utc": datetime.now(timezone.utc).isoformat()}
                print(f"{key}: {error}", file=sys.stderr)
                errors += 1
            log.write(json.dumps(row) + "\n")
            log.flush()
    print(f"{len(ids)-errors}/{len(ids)} source versions verified")
    return int(errors > 0)


if __name__ == "__main__":
    sys.exit(main())
