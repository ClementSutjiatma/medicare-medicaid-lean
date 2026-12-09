"""Index CMS's paginated SPA and waiver directories with publisher record IDs."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import urljoin
import csv, html, re, time

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://www.medicaid.gov"
DIRECTORIES = {
    "amendments": "/medicaid/medicaid-state-plan-amendments",
    "waivers": "/medicaid/section-1115-demo/demonstration-and-waiver-list",
}

def extract(pattern, text):
    m = re.search(pattern, text, re.S | re.I)
    return " ".join(html.unescape(re.sub("<[^>]+>", " ", m[1])).split()) if m else ""

def get(url):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent":"Medicaid-policy-research/1.0"}), timeout=35) as r:
                return r.read().decode()
        except OSError:
            if attempt == 2: raise
            time.sleep(2 ** attempt)

def catalog(group, path):
    first_url = BASE + path + "?limit=100&page="
    first = get(first_url + "0")
    last = max(map(int, re.findall(r'page=(\d+)', first)))
    def page(n):
        text = first if n == 0 else get(first_url + str(n))
        chunks = re.split(r'aria-controls="node-(\d+)"', text)
        rows = []
        for node, body in zip(chunks[1::2], chunks[2::2]):
            content = body.split('href="mailto:')[0]
            name = extract(r'^\s*>(.*?)</button>', content)
            state = extract(r'margin-top-1em">\s*(.*?)</div>', content)
            date = extract(r'<b>Effective Date:</b>(.*?)</div>', content)
            approval = extract(r'<b>Approval Date:</b>(.*?)</div>', content)
            links = re.findall(r'<a\s+href="([^"]+)"', content, re.I)
            urls = [urljoin(BASE, html.unescape(x)) for x in links if not x.startswith(('#','mailto:'))]
            if not state or not name: raise ValueError((group, n, node, state, name))
            rows.append((node, state, name, date, approval, " | ".join(urls), first_url+str(n)))
        if not rows: raise ValueError((group, n, "empty page"))
        return rows
    seen = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for rows in pool.map(page, range(last+1)):
            for row in rows: seen.setdefault(row[0], row)
    target = ROOT / "docs" / (group + ".csv")
    with target.open("w", newline="") as f:
        w = csv.writer(f); w.writerow(("node","jurisdiction","title","effective","approved","linked_documents","index_page"))
        w.writerows(seen.values())
    print(group,last+1,len(seen),len(set(x[1] for x in seen.values())),flush=True)

if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda item: catalog(*item), DIRECTORIES.items()))
