"""Exercise ambiguous, modified, and setting-specific pricing keys without CMS data."""
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from published_fee import lookup_price, lookup_setting


def synthetic_row(modifier='  ', status='A', facility='0000009.00'):
    fields = ['2025','00001','02','Z9999',modifier,'0000010.50',facility,' ','0',status,'0',
              '0000000.00','0000000.00',' ','0000000.00','0000000.00']
    return (','.join('"' + field + '"' for field in fields) + '\r\n').encode('ascii')


class TestPublishedLookup(unittest.TestCase):
    def lookup(self, data, setting='facility'):
        return lookup_price(io.BytesIO(data), '00001', '02', 'Z9999', setting)

    def test_setting_and_unique_global_row(self):
        rows = synthetic_row('26') + synthetic_row()
        self.assertEqual(self.lookup(rows)['one_based_row'], 2)
        self.assertEqual(self.lookup(rows)['fee_cents'], 900)
        self.assertEqual(self.lookup(rows, 'office')['fee_cents'], 1050)
        self.assertEqual(self.lookup(rows + synthetic_row())['status'], 'unresolved')
        self.assertEqual(self.lookup(synthetic_row('TC'))['status'], 'unresolved')

    def test_zero_setting_or_ineligible_status_requires_review(self):
        self.assertEqual(self.lookup(synthetic_row(facility='0000000.00'))['status'], 'unresolved')
        self.assertEqual(self.lookup(synthetic_row(status='P'))['status'], 'unresolved')
        self.assertEqual(self.lookup(synthetic_row(status='R'))['status'], 'unresolved')

    def test_rvu_setting_and_status_need_unique_matching_edition_row(self):
        def rvu(modifier='', office='', facility='', status='A'):
            return f'Z9999,{modifier},"Visit, example",{status},,1,1,{office},1,{facility},1\r\n'.encode()

        def check(rows, setting='office'):
            return lookup_setting(io.BytesIO(rows), 'Z9999', setting, 'A')['status']

        self.assertEqual(check(rvu('26', office='NA') + rvu()), 'matched')
        self.assertEqual(check(rvu(office='NA')), 'unresolved')
        self.assertEqual(check(rvu(office='NA'), 'facility'), 'matched')
        self.assertEqual(check(rvu(facility='NA'), 'facility'), 'unresolved')
        self.assertEqual(check(rvu(status='T')), 'unresolved')
        self.assertEqual(check(rvu() + rvu()), 'unresolved')
        self.assertEqual(check(rvu('TC')), 'unresolved')
