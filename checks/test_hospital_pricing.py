"""Regression checks for selecting the corrected DRG weight and IFR hospital wage."""
import io
import os
from pathlib import Path
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from hospital_pricing import official_rows, read_registry, wage_row, weight_row


def wage_line(ccn="00B001", wage="0.9042", transition="", county="01001"):
    fields = [""] * 22
    fields[0], fields[4], fields[5], fields[6], fields[16], fields[18] = (
        ccn, "0.8700", wage, transition, "0.0100", county)
    return ("\t".join(fields) + "\r\n").encode("ascii")


class TestHospitalPricing(unittest.TestCase):
    def test_corrected_capped_column_and_geometric_length(self):
        row = b'001\tYes\tNo\tNA\tMED\tEXAMPLE\t1.0000\t1.1000\t3.7\t4.2\r\n'
        data = b"heading\r\n" + row
        r = weight_row(io.BytesIO(data), "001")
        self.assertEqual((r["weight_10000"], r["geometric_los_10"], r["one_based_line"]), (11000, 37, 2))
        self.assertEqual(r["postacute_drg"], "yes")
        self.assertEqual(weight_row(io.BytesIO(data + row), "001")["status"], "unresolved")
        self.assertEqual(weight_row(io.BytesIO(data), "002")["status"], "unresolved")
        with self.assertRaises(ValueError):
            weight_row(io.BytesIO(data), "1")

    def test_invalid_groups_carry_no_payable_weight(self):
        invalid = b"999\tNo\tNo\t \t**\tUNGROUPABLE\t\t\t\t\r\n"
        r = weight_row(io.BytesIO(invalid), "999")
        self.assertEqual(r["status"], "unresolved")
        self.assertNotIn("weight_10000", r)

    def test_campus_key_and_separate_transition(self):
        regular = wage_row(io.BytesIO(wage_line()), "00B001")
        self.assertEqual((regular["wage_10000"], regular["exception_wage_10000"]), (9042, 0))
        row = wage_line(transition="0.9277")
        trans = wage_row(io.BytesIO(row), "00B001")
        self.assertEqual((trans["wage_10000"], trans["exception_wage_10000"]), (9042, 9277))
        self.assertEqual(wage_row(io.BytesIO(row + row), "00B001")["status"], "unresolved")
        self.assertEqual(wage_row(io.BytesIO(row), "000001")["status"], "unresolved")

    def test_hospital_geography(self):
        for prefix in ("02", "15", "24", "72"):
            r = wage_row(io.BytesIO(wage_line(county=prefix + "001")), "00B001")
            self.assertEqual(r["status"], "unresolved")

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Set PAYMENT_EVIDENCE_DIR to use the official archives")
    def test_verified_actual_rows(self):
        sources, _ = read_registry()
        d, h = official_rows(Path(os.environ["PAYMENT_EVIDENCE_DIR"]), sources, "291", "010011")
        self.assertEqual((d["weight_10000"], d["geometric_los_10"], d["one_based_line"]), (13048, 39, 238))
        self.assertEqual((h["wage_10000"], h["exception_wage_10000"], h["one_based_line"]), (7742, 7764, 8))
        self.assertEqual(d["row_sha256_with_line_ending"], "2c1e1ae4073c379cc39864820f47d26cbdcdfefabae4586e636cd741c62005bf")
        self.assertEqual(h["row_sha256_with_line_ending"], "0189d1b56927f12b1f3f2f1ec32f12e73c120128911f60fda29b0694fa781b44")


if __name__ == "__main__":
    unittest.main()
