"""Check the CMS facility wages, measured-size inputs and the two clocks on the rate correction."""
import hashlib
import io
import os
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from dialysis_fee import FACILITY_SOURCE, MEMBER, METHOD, body_size, facility
from payment_review import read_registry, select


class Dialysis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources, cls.methods = read_registry()

    def test_measured_size_and_bmi_truncation(self):
        self.assertEqual(body_size("170", "70"),
                         {"bsa_m2": "1.8097", "bsa_factor_10000": 9720, "bmi_tenths": 242})
        self.assertEqual(body_size("170", "53.46")["bmi_tenths"], 184)
        self.assertEqual(body_size("170", "53.47")["bmi_tenths"], 185)
        for height, weight in [("0","70"), ("301","70"), ("170","501"), ("NaN","50"), ("1e2","50")]:
            with self.subTest(height=height, weight=weight), self.assertRaises(ValueError):
                body_size(height, weight)

    def test_duplicate_missing_and_bad_wages_are_unresolved(self):
        header = "Provider ID\tFinal 2025 Wage Index, Capped\tState\n"
        row = "012500\t0.8400\tAL\n"
        self.assertEqual(facility(io.StringIO(header + row),"012500")["wage_10000"],8400)
        for data in [header, header + row * 2, header + row.replace("0.8400", "0.4000")]:
            self.assertEqual(facility(io.StringIO(data),"012500")["status"], "unresolved")

    def test_published_correction_and_review_access(self):
        m = self.methods["medicare-esrd-post-tdapa-comparison"]
        event = {"service":"2025-02-01"}
        early = select(m,self.sources,event,"2025-07-01","public")
        self.assertEqual(early["status"],"unresolved")
        self.assertNotIn("dialysis-cr13865-corrected", [s["id"] for s in early["basis"]])
        self.assertEqual(select(m,self.sources,event,"2025-07-02","public")["status"],"sources_selected")
        self.assertEqual(select(m,self.sources,event,"2025-07-02","reviewer")["status"],"unresolved")
        history, = self.methods[METHOD]["edition_history"]
        self.assertEqual([i["value"] for i in history["entries"]],["0.4601","0.4684"])
        self.assertEqual(history["entries"][1]["supersedes"],history["entries"][0]["source"])

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Supply the verified evidence cache")
    def test_actual_cms_facility_row(self):
        digest = self.sources[FACILITY_SOURCE]["sha256"]
        data = (Path(os.environ["PAYMENT_EVIDENCE_DIR"]) / digest).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(),digest)
        with ZipFile(io.BytesIO(data)) as archive, archive.open(MEMBER) as member:
            row = facility(io.TextIOWrapper(member,encoding="cp1252",newline=""),"012500")
        self.assertEqual((row["state"],row["record_end_line"],row["wage_10000"]),("AL",12,8400))


if __name__ == "__main__":
    unittest.main()
