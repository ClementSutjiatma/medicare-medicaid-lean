"""Rebuild the return values of the HHS historical FMAP table from its pinned HTML."""
import argparse
import csv
from decimal import Decimal
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
TABLE_HASH = 'd4069c4e03b425c28f6b2dc7fcb65ec5c605900cde2efd87eb9ff6ab092f721d'
REGISTERS = ROOT / 'data/medicaid-fmap/fy1987-register.csv'
TARGET = ROOT / 'Rules/HistoricalFMAPData.lean'


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.rows = self.row = self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self.rows = []
        elif self.rows is not None and tag == 'tr':
            self.row = []
        elif self.row is not None and tag in ('td', 'th'):
            self.cell = []

    def handle_data(self, value):
        if self.cell is not None:
            self.cell.append(value)

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.rows.append(self.row)
            self.row = None
        elif tag == 'table' and self.rows is not None:
            self.tables.append(self.rows)
            self.rows = None


def basis_points(raw):
    if not raw:
        return None
    if not re.fullmatch(r'\d+(?:\.\d{1,2})?', raw):
        raise ValueError(f'Unexpected rate cell {raw!r}')
    result = int(Decimal(raw) * 100)
    if result > 10000:
        raise ValueError('Rate exceeds 100 percent')
    return result


def extract(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != TABLE_HASH:
        raise ValueError('HHS historical table digest mismatch')
    parser = Tables()
    parser.feed(raw.decode('utf-8'))
    (table,) = [t for t in parser.tables if t and 'fmfy87*' in t[0]]
    labels = table[0]
    expected = (['State','fpfy61','fpfy6263','fpfy6465','fpfy6667']
                + [f'fmfy{y}{y+1}' for y in range(66,87,2)]
                + ['fmfy87','fmfy87*'] + [f'fmfy{y%100:02}' for y in range(1988,2001)]
                + [f'fy{y:02}' for y in range(1,12)] + ['fmfy12','fefy12'])
    if labels != expected:
        raise ValueError('Unrecognized HHS table headers')
    names = {name:code for code,name in re.findall(r'\("([A-Z]{2})", "([^"]+)",', (ROOT/'Rules/FederalMatch.lean').read_text())}
    rows = {}
    for state,*cells in table[1:]:
        code = names[state]
        if code in rows or len(cells) != len(labels)-1:
            raise ValueError(f'Duplicate or malformed state row {state}')
        rows[code] = dict(zip(labels[1:],map(basis_points,cells),strict=True))
    if len(rows) != 50:
        raise ValueError('Expected one row per state')
    return labels,rows


def render(path):
    labels, rows = extract(path)
    # Historical columns are held once per biennium. The annual 1987 and
    # exceptional starred column are independent fields in the publication.
    base = labels[5:17]+labels[18:-2]
    lines = ['-- Generated from the pinned HHS table and the two printed Federal Register tables.',
             'namespace Rules.HistoricalFMAP','', 'def historicalRows : List (String × Array Nat × Option Nat) := [']
    for code,fields in rows.items():
        values = [fields[k] for k in base]
        if None in values or fields['fmfy12'] is not None or fields['fefy12'] is not None:
            raise ValueError(f'Unexpected missing or newly populated source field {code}')
        star = fields['fmfy87*']
        lines.append(f'  ("{code}", #[{", ".join(map(str,values))}], '+('none' if star is None else f'some {star}')+'),')
    lines[-1] = lines[-1][:-1]+']'
    lines += ['', 'def registeredRates1987 : List (String × Nat × Nat) := [']
    with REGISTERS.open() as f:
        records=list(csv.DictReader(f))
    if len(records)!=56 or len({r['jurisdiction'] for r in records})!=56:
        raise ValueError('Invalid number of printed 1987 jurisdiction rows')
    for row in records:
        code = row['jurisdiction']
        a,b = (int(row[k]) for k in ('biennial_bp','annual_bp'))
        if code not in set(rows) | {'DC','AS','GU','MP','PR','VI'} or not (5000 <= a <= 8300 and 5000 <= b <= 8300):
            raise ValueError(f'Invalid Register row {code}')
        lines.append(f'  ("{code}", {a}, {b}),')
    lines[-1] = lines[-1][:-1]+']'
    return '\n'.join(lines+['','end Rules.HistoricalFMAP',''])


def audit(path):
    _,rows = extract(path)
    with REGISTERS.open() as f:
        original = {r['jurisdiction']:(int(r['biennial_bp']),int(r['annual_bp'])) for r in csv.DictReader(f)}
    differences, absent, supported = [], [], []
    for state, cells in rows.items():
        old, annual = original[state]
        for label, expected in [('fmfy8687',old),('fmfy87',annual)]:
            if cells[label]!=expected:
                differences.append(dict(state=state,column=label,aspe_bp=cells[label],register_bp=expected))
        star = cells['fmfy87*']
        if old>annual and star is None:
            absent.append(state)
        elif old>annual and star==old:
            supported.append(state)
        elif star is not None:
            raise ValueError(f'Unexpected printed starred entry for {state}')
    return dict(state_rows=len(rows),state_fiscal_years_1966_2011=len(rows)*46,
                register_jurisdictions=len(original),printed_base_differences=differences,
                matched_stars=supported,lower_annual_rate_missing_star=absent,
                blank_fy2012_regular_cells=sum(x['fmfy12'] is None for x in rows.values()),
                blank_fy2012_enhanced_cells=sum(x['fefy12'] is None for x in rows.values()))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('html',type=Path)
    ap.add_argument('--write-lean',action='store_true')
    args=ap.parse_args()
    if args.write_lean:
        TARGET.write_text(render(args.html))
    print(json.dumps(audit(args.html),indent=2))
