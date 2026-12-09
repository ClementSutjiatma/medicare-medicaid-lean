"""Index complete publisher sections, keeping the executable inventory separate."""
import json
from pathlib import Path
from lxml import etree, html

ROOT=Path(__file__).resolve().parents[1]
TARGET=ROOT/"docs/federal-provisions"

def clean(node):
    return " ".join("".join(node.itertext()).split())

def records():
    rel="ecfr/chapter-IV-2026-12-07.xml"
    root=etree.parse(str(ROOT/"evidence"/rel))
    ch=root.xpath('//*[@TYPE="CHAPTER" and @N="IV"]')[0]
    for section in ch.xpath('.//*[@TYPE="SECTION" or @TYPE="APPENDIX"]'):
        yield {"citation":"42 CFR "+section.get('N'),"source":rel,
               "heading":section.findtext("HEAD","").strip(),
               "paragraphs":[clean(n) for n in section if isinstance(n.tag,str) and n.tag!="HEAD"]}
    for group in ("ssa-18","ssa-19"):
        for path in sorted((ROOT/"evidence"/group).glob("*.htm")):
            title=path.stem
            if title=="1800": continue
            body=html.parse(str(path)).xpath('//*[@id="content"]')[0]
            nodes=[n for n in body if isinstance(n.tag,str) and "toc" not in (n.get('class') or '')]
            if title=="1900":
                start=next(i for i,n in enumerate(nodes) if n.get("id")=="act-1900")
                nodes=nodes[start:]
            yield {"citation":"SSA § "+title,"source":str(path.relative_to(ROOT/"evidence")),
                   "heading":next((clean(n) for n in nodes if n.get("class")=="section" and n.tag=="h1"),title),
                   "paragraphs":[clean(n) for n in nodes if clean(n)]}

def write_parts(lines, directory):
    """Split only between complete records and preserve the original byte stream."""
    directory.mkdir(parents=True, exist_ok=True)
    size = part = 0
    current = None
    try:
        for line in lines:
            if current is None or size + len(line) > 3_500_000:
                if current is not None:
                    current.close()
                part += 1
                current = (directory / f"part-{part:03}.jsonl").open("wb")
                size = 0
            current.write(line)
            size += len(line)
    finally:
        if current is not None:
            current.close()
    for path in directory.glob("part-*.jsonl"):
        if int(path.stem.split("-")[-1]) > part:
            path.unlink()

def main():
    write_parts(((json.dumps(r, ensure_ascii=False) + "\n").encode() for r in records()), TARGET)

if __name__ == "__main__":
    main()
