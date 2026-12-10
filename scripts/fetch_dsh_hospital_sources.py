"""Acquire missing CMS DSH sources explicitly, verifying each original before installation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from dsh_hospital_index import SOURCES, read_source


def fetch_missing(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for s in json.loads(SOURCES.read_text())["sources"]:
        destination = folder / s["file"]
        if destination.exists() or (folder / s["sha256"]).exists():
            read_source(folder, s)
            continue
        with TemporaryDirectory(dir=folder) as tmp:
            path = Path(tmp) / "source"
            subprocess.run(["curl", "--fail", "--location", "--silent", "--show-error",
                            "--retry", "2", "--max-time", "180", "--proto", "=https",
                            "--proto-redir", "=https", "--output", str(path), s["url"]], check=True)
            data = path.read_bytes()
            if len(data) != s["bytes"] or sha256(data).hexdigest() != s["sha256"]:
                raise ValueError(f"Publisher bytes differ from {s['id']}. Archived edition required.")
            path.replace(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_directory", type=Path)
    args = parser.parse_args()
    try:
        fetch_missing(args.source_directory)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
