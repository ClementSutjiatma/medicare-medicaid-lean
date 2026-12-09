"""Price one standard participating physician line using CMS's verified PFREV25A file."""
import argparse
from contextlib import contextmanager
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import BadZipFile, ZipFile

from payment_review import ROOT, read_registry, select

METHOD = 'medicare-pfs-published-2025-jan'
RELEASE = 'mpfs-2025-jan-prices'
MEMBER = 'PFALL25.txt'
RVU_RELEASE = 'mpfs-2025-jan-rvu'
RVU_MEMBER = 'PPRRVU25_JAN.csv'


def lookup_price(rows, carrier, locality, code, setting):
    """Read only the requested blank-modifier key, then check for a second match."""
    if not re.fullmatch(r'[0-9]{5}', carrier) or not re.fullmatch(r'[0-9]{2}', locality):
        raise ValueError('Provide the five-digit CMS carrier and two-digit locality, including leading zeros.')
    if not re.fullmatch(r'[A-Z0-9]{5}', code):
        raise ValueError('Provide one five-character uppercase code without a modifier.')
    if setting not in ('office', 'facility'):
        raise ValueError('Choose office or facility.')
    prefix = f'"2025","{carrier}","{locality}","{code}","  ",'.encode('ascii')
    result = None
    for number, row in enumerate(rows, 1):
        if not row.startswith(prefix):
            continue
        if result is not None:
            return {'status': 'unresolved', 'reason': 'More than one row matches the supplied key.'}
        record = row.rstrip(b'\r\n')
        if len(record) != 130:
            raise ValueError(f'Unexpected CMS record layout at row {number}.')
        # PF25PA.pdf uses 1-based positions 35–44 and 48–57 for the two prices.
        digits = record[34:44] if setting == 'office' else record[47:57]
        if not re.fullmatch(rb'[0-9]{7}\.[0-9]{2}', digits):
            raise ValueError(f'Unrecognized CMS price at row {number}.')
        result = {'status': 'matched', 'member': MEMBER, 'one_based_row': number,
                  'row_sha256_with_line_ending': hashlib.sha256(row).hexdigest(),
                  'carrier': carrier, 'locality': locality, 'code': code, 'modifier': '',
                  'setting': setting, 'pfs_status': record[68:69].decode('ascii'),
                  'fee_cents': int(digits.replace(b'.', b''))}
    if result is None:
        return {'status': 'unresolved', 'reason': 'No matching blank-modifier row in this release.'}
    if result['pfs_status'] == 'R':
        result.update(status='unresolved', reason='The January status definition requires contractor coverage and pricing review.')
    elif result['fee_cents'] == 0 or result['pfs_status'] not in ('A', 'T'):
        result.update(status='unresolved', reason='No supported positive price for this status and setting.')
    return result


def lookup_setting(rows, code, setting, price_status):
    """Match the blank-modifier national RVU row and its applicable setting indicator."""
    flag_column = {'office': 7, 'facility': 9}[setting]
    prefix = (code + ',').encode('ascii')
    match = None
    for number, raw in enumerate(rows, 1):
        if not raw.startswith(prefix):
            continue
        record = next(csv.reader([raw.decode('latin-1')]))
        if record[1].strip():
            continue
        if match is not None:
            return {'status': 'unresolved', 'reason': 'Multiple blank-modifier RVU rows for the code.'}
        flag = record[flag_column].strip()
        match = {'status': 'matched', 'member': RVU_MEMBER, 'one_based_row': number,
                 'row_sha256_with_line_ending': hashlib.sha256(raw).hexdigest(),
                 'code': code, 'modifier': '', 'pfs_status': record[3], 'setting': setting,
                 'na_indicator': flag}
        if record[3] != price_status:
            match.update(status='unresolved', reason='The price and RVU releases give different statuses.')
        elif flag:
            reason = ('CMS marks this setting NA (rarely or never performed); review the service and setting.'
                      if flag == 'NA' else 'Unrecognized RVU setting indicator.')
            match.update(status='unresolved', reason=reason)
    if match is None:
        return {'status': 'unresolved', 'reason': 'No matching blank-modifier RVU row for the code.'}
    return match


@contextmanager
def verified_member(path, digest, member):
    with path.open('rb') as fp:
        actual = hashlib.file_digest(fp, 'sha256').hexdigest()
        if actual != digest:
            raise ValueError(f'CMS release hash mismatch. Expected {digest}, got {actual}.')
        fp.seek(0)
        with ZipFile(fp) as archive:
            if archive.namelist().count(member) != 1:
                raise ValueError(f'Expected exactly one {member} member.')
            with archive.open(member) as rows:
                yield rows


def verified_lookup(path, digest, carrier, locality, code, setting):
    with verified_member(path, digest, MEMBER) as rows:
        return lookup_price(rows, carrier, locality, code, setting)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True, help='Directory populated by payment_evidence.py')
    for key in ('service', 'as-of', 'carrier', 'locality', 'code'):
        parser.add_argument('--' + key, required=True)
    parser.add_argument('--setting', choices=('office', 'facility'), required=True)
    parser.add_argument('--audience', choices=('reviewer', 'public'), default='reviewer')
    parser.add_argument('--charge-cents', type=int, required=True)
    parser.add_argument('--standard-line', choices=('yes', 'no', 'unknown'), required=True,
                        help='Covered assigned one-unit line, deductible met, no special adjustment')
    parser.add_argument('--status-conditions', choices=('yes', 'no', 'unknown'), default='unknown',
                        help='For status T: no other payable same-day PFS service billed by this provider.')
    args = parser.parse_args()
    if args.charge_cents < 0:
        parser.error('Charge must be nonnegative cents.')
    sources, methods = read_registry()
    events = {'service': args.service}
    review = select(methods[METHOD], sources, events, args.as_of, args.audience)
    if review['status'] != 'sources_selected':
        print(json.dumps(review, indent=2))
        return 3
    source = sources[RELEASE]
    digest = source['sha256']
    row = verified_lookup(args.cache / digest, digest, args.carrier, args.locality, args.code, args.setting)
    review['official_row'] = row | {'release': RELEASE, 'archive_sha256': digest}
    if row['status'] == 'matched':
        rvu_digest = sources[RVU_RELEASE]['sha256']
        with verified_member(args.cache / rvu_digest, rvu_digest, RVU_MEMBER) as rows:
            setting = lookup_setting(rows, args.code, args.setting, row['pfs_status'])
        review['official_setting_row'] = setting | {'release': RVU_RELEASE, 'archive_sha256': rvu_digest}
        if setting['status'] != 'matched':
            review['calculation_status'] = 'unresolved'
            print(json.dumps(review, indent=2))
            return 3
    if row['status'] == 'matched' and row['pfs_status'] == 'T' and args.status_conditions != 'yes':
        row.update(status='unresolved', reason='The code-specific T condition must be established.')
        review['official_row'].update(row)
    if row['status'] != 'matched':
        review['calculation_status'] = 'unresolved'
        print(json.dumps(review, indent=2))
        return 3
    # The normal review command also enforces the dates in its Lean context.
    cmd = [sys.executable, str(ROOT / 'scripts/payment_review.py'), 'calculate', METHOD,
           '--event', f'service={args.service}', '--as-of', args.as_of, '--audience', args.audience,
           '--input', f'fee_cents={row["fee_cents"]}', '--input', f'charge_cents={args.charge_cents}',
           '--input', f'standard_line={args.standard_line}']
    response = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, text=True, check=True)
    result = json.loads(response.stdout)
    result['official_row'] = review['official_row']
    result['official_setting_row'] = review['official_setting_row']
    result['calculation_status'] = 'calculated' if args.standard_line == 'yes' else 'unresolved'
    result['status_conditions'] = args.status_conditions
    result['lookup_script_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    print(json.dumps(result, indent=2))
    return 0 if result['calculation_status'] == 'calculated' else 3


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, BadZipFile, subprocess.CalledProcessError) as error:
        sys.exit(f'Published fee review failed: {error}')
