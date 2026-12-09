"""Row selection and review boundaries for the Iowa MD professional schedule."""
from datetime import date
import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from state_fee import HEADER, active_rows, select_state


def row(factor, amount, start='01012025', end='99999999', modifier='', service_type='1'):
    return f'02,PHYSICIAN MD,{service_type},99214,visit,{amount},{factor},{modifier},{start},{end}\r\n'


def groups(data):
    return active_rows(io.BytesIO((','.join(HEADER) + '\r\n' + data).encode()), date(2025, 1, 15))


class IowaRows(unittest.TestCase):
    pair = row('F', '00066.80') + row('X', '00049.07')

    def select(self, one, two=None, pos=11):
        return select_state([groups(one), groups(one if two is None else two)], '99214', pos)

    def test_keys_and_dated_rows(self):
        records = self.pair + row('F', '00091.00', modifier='AF') + row('M', '00000.00', service_type='D')
        records += row('F', '00090.00', start='01062024', end='01012025')
        records += row('F', '00107.00', start='01022026')
        self.assertEqual(self.select(records)['fee_cents'], 6680)
        self.assertEqual(self.select(records, pos=22)['fee_cents'], 4907)
        self.assertEqual(self.select(records, pos=21)['status'], 'unresolved')
        self.assertEqual(len(self.select(records)['rows']), 2)

    def test_ambiguity_and_snapshot_disagreement(self):
        for bad in [row('F', '00066.80'), self.pair + row('F', '00066.80'), self.pair + row('M', '00066.80'),
                    row('F', '00066.80') + row('X', '00067.00'), row('F', '00066.80') + row('X','00000.00'),
                    row('F', '00066.80', end='01152025') + row('X', '00049.07')]:
            self.assertEqual(self.select(bad)['status'], 'unresolved')
        self.assertEqual(self.select(self.pair, self.pair.replace('00066.80', '00068.00'))['status'], 'unresolved')
