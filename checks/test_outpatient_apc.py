"""Test OPPS code/APC joins, claim-dependent statuses and the correct wage column."""
import io
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from outpatient_apc import addendum_row, lookup, opps_wage, read_registry, supported_row


class TestOPPS(unittest.TestCase):
    def setUp(self):
        self.code = ["Z0001","synthetic","S","5499","1.1234","$100.00",".","$20.00","","","","",""]
        self.apc = ["5499","synthetic","S","1.1234","$100.000",".","$20.00","","","","",""]

    def test_ordinary_and_code_specific_cost_sharing(self):
        for status in ("S","T","V"):
            self.code[2] = status
            self.assertEqual(supported_row(self.code, self.apc)["national_cents"], 10000)
        for national in ("$0.00","$25.00"):
            self.code[6] = national
            self.assertEqual(supported_row(self.code, self.apc)["status"], "unresolved")

    def test_redirects_even_if_numeric_rate_is_present(self):
        for status in ("J1","J2","Q1","Q2","Q3","Q4","N","A","E1","K"):
            self.code[2]=status
            self.assertEqual(supported_row(self.code,self.apc)["status"], "unresolved")
        self.code[2]="S"
        self.apc[3]=""
        self.assertEqual(supported_row(self.code,self.apc)["status"], "unresolved")
        self.apc[3]="1.1234"
        self.apc[4]="$99.00"
        self.assertEqual(supported_row(self.code,self.apc)["status"], "unresolved")

    def test_multiline_csv_and_duplicate_keys(self):
        data = b'Heading,number\r\nZ0001,"two\r\nlines",T\r\n'
        row, found = addendum_row(data, "Z0001")
        self.assertEqual(row[2], "T")
        self.assertEqual((found["first_text_line"],found["last_text_line"]), (2,3))
        self.assertEqual(addendum_row(data + data, "Z0001")[1]["status"], "unresolved")

    def test_quartile_and_cap_not_pre_cap_column(self):
        row = [""] * 22
        row[0],row[4],row[5],row[6],row[18] = "010001","0.8001","0.8052","0.8111","01001"
        data = ("\t".join(row) + "\r\n").encode("ascii")
        self.assertEqual(opps_wage(io.BytesIO(data),"010001")["wage_10000"],8111)

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Set PAYMENT_EVIDENCE_DIR to use official releases")
    def test_actual_corrected_cms_sources(self):
        sources,_ = read_registry()
        rule,proof = lookup(Path(os.environ["PAYMENT_EVIDENCE_DIR"]), sources, "93306", "010011")
        self.assertEqual((rule["national_cents"],rule["wage_10000"]), (54830,8376))
        self.assertEqual(proof["addendum_b"]["apc"], "5524")
        self.assertEqual(proof["hospital_wage"]["member"], "CMS-1808-CN Tables 2.txt")
        redirect,_ = lookup(Path(os.environ["PAYMENT_EVIDENCE_DIR"]), sources, "G0463", "010011")
        self.assertEqual(redirect["status"], "unresolved")


if __name__ == "__main__":
    unittest.main()
