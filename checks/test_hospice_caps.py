"""Hospice provider-level cap, source chronology, MAC workbook and worked examples."""
import csv
from fractions import Fraction
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from payment_review import read_registry, select
from published_fee import verified_member

INPATIENT = "medicare-hospice-inpatient-cap-fy2025"
AGGREGATE = "medicare-hospice-cgs-self-cap-fy2025"
SHARE = "medicare-hospice-beneficiary-share-fy2025"
EXAMPLE = "medicare-hospice-cap-example-2018"


def run_method(method, changes, which=0):
    case = json.loads((ROOT/"checks/payment-cases.json").read_text())[method]
    cmd = [sys.executable, str(ROOT/"scripts/payment_review.py"), "calculate", method, "--as-of", "2026-12-09"]
    for name, value in case["events"].items():
        cmd.extend(("--event", name+"="+value))
    for name, value in (list(case["examples"].values())[which] | changes).items():
        cmd.extend(("--input", f"{name}={value}"))
    out = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
    return json.loads(out["calculations"][0]["lean_output"])


def fraction(rec):
    return Fraction(rec["numerator"], rec["denominator"])


class HospiceCapEvidence(unittest.TestCase):
    def test_source_clock_is_independent_of_cap_and_example_dates(self):
        sources, methods = read_registry()
        dates = {"cap_end":"2018-09-30", "example_effective":"2018-12-17"}
        self.assertEqual(select(methods[EXAMPLE],sources,dates,"2026-12-09")["status"], "sources_selected")
        self.assertEqual(select(methods[EXAMPLE],sources,dates,"2018-12-17")["status"], "unresolved")
        self.assertEqual(select(methods[EXAMPLE],sources,dates|{"example_effective":"2018-12-16"},"2026-12-09")["status"], "unresolved")
        r = sources["hcaps-rev246"]
        self.assertEqual((r["issued_on"], r["effective_from"],r["reviewer_by"]["date"]),
                         ("2018-09-14","2018-12-17","2026-12-09"))
        self.assertEqual(select(methods[AGGREGATE],sources,{"cap_end":"2025-09-30"},"2025-10-01","public")["status"],"unresolved")

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Set PAYMENT_EVIDENCE_DIR for official rate and worksheet checks")
    def test_official_wage_record_and_mac_workbook(self):
        cache = Path(os.environ["PAYMENT_EVIDENCE_DIR"])
        sources, _ = read_registry()
        wage = sources["hcaps-fy18-wages"]["sha256"]
        with verified_member(cache/wage, wage, "FY 2018 Hospice wage index urban areas.csv") as f:
            rows = list(csv.reader(io.TextIOWrapper(f,encoding="latin-1")))
        self.assertEqual(rows[1197], ["39820", "Redding, CA", "Shasta County, California", "1.4968"])
        wb = sources["hcaps-cgs-workbook"]["sha256"]
        ns = {"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        with verified_member(cache/wb,wb,"xl/worksheets/sheet1.xml") as f:
            cells = {c.get("r"):c for c in ElementTree.parse(f).findall(".//s:c",ns)}
        self.assertEqual(cells["K22"].findtext("s:f",None,ns), "K15*K20")
        self.assertEqual(cells["K26"].findtext("s:f",None,ns), "IF(K22-K24>0,0,(K22-K24))")
        with verified_member(cache/wb,wb,"xl/styles.xml") as f:
            style = ElementTree.parse(f)
        num_id = style.find("s:cellXfs",ns)[int(cells["K26"].get("s"))].get("numFmtId")
        fmt = next(n.get("formatCode") for n in style.findall(".//s:numFmt",ns) if n.get("numFmtId")==num_id)
        self.assertIn("#,##0",fmt)
        self.assertNotIn(".00",fmt)


@unittest.skipUnless(shutil.which("lake"), "Add the pinned Lake toolchain to PATH")
class HospiceCapLedger(unittest.TestCase):
    def test_inpatient_boundaries_fraction_and_location(self):
        out = run_method(INPATIENT,{})
        self.assertEqual(out["refund"]["nearest_cents"], 2876900)
        self.assertEqual(fraction(out["excess_days"]),50)
        self.assertEqual(run_method(INPATIENT,{},1)["refund"]["nearest_cents"],0)
        out = run_method(INPATIENT,{"total_days":1001})
        excess = Fraction(250)-Fraction(1001,5)
        expected = 20000000 - (Fraction(1001,1250)*20000000 + excess*22462)
        self.assertEqual(fraction(out["refund"]["exact_cents"]), expected)
        self.assertEqual(run_method(INPATIENT,{"approved_rhc_cents":"unknown"})["status"],"unresolved")
        self.assertEqual(run_method(INPATIENT,{"total_days":240})["status"],"unresolved")
        self.assertEqual(run_method(INPATIENT,{"gip_days":0,"respite_days":0})["status"],"unresolved")

    def test_aggregate_worksheet_amount_and_display(self):
        out = run_method(AGGREGATE,{})
        allowed = Fraction(102500*3446534,10000)
        self.assertEqual(fraction(out["allowable"]["exact_cents"]), allowed)
        self.assertEqual(fraction(out["positive_excess"]["exact_cents"]),36100000-allowed)
        self.assertEqual(out["worksheet_K26_negative_display_magnitude_dollars"],7730)
        self.assertEqual(run_method(AGGREGATE,{},1)["positive_excess"]["nearest_cents"],0)

    def test_snapshot_eligibility(self):
        for changes in ({"paid_through":"2025-12-30"}, {"psr_record":"2025-12-30/impossible"},
                        {"psr_record":"2026-12-10/future"}, {"ordinary_facts":"unknown"},
                        {"period_start":"2024-09-01"}, {"provider_ccn":"123ab2"}, {"mac":"other"}):
            with self.subTest(changes=changes):
                self.assertEqual(run_method(AGGREGATE,changes)["status"],"unresolved")

    def test_proportional_and_legacy_shares(self):
        self.assertEqual(fraction(run_method(SHARE,{})["share"]),Fraction(76,123))
        self.assertEqual(fraction(run_method(SHARE,{},1)["share"]),Fraction(76,360))
        legacy = {"count_method":"legacy-streamlined"}
        self.assertEqual(fraction(run_method(SHARE,legacy)["share"]),1)
        self.assertEqual(fraction(run_method(SHARE,legacy|{"counted_before":"yes"})["share"]),0)
        self.assertEqual(fraction(run_method(SHARE,legacy|{"hospices":"multiple","counted_before":"unknown"})["share"]),Fraction(76,123))
        self.assertEqual(run_method(SHARE,legacy|{"counted_before":"unknown"})["status"],"unresolved")
        self.assertEqual(run_method(SHARE,{"provider_year_days":124})["status"],"unresolved")

    def test_historical_manual_example(self):
        out = run_method(EXAMPLE,{})
        self.assertEqual((out["published_rate_cents"],out["ordinary_rate_cents"]),(28855,25859))
        self.assertEqual((out["published_refund_cents"],out["conditional_refund_cents"]),(22290000,28282000))
        self.assertEqual(out["conditional_refund_cents"] - out["published_refund_cents"],5992000)


if __name__ == "__main__":
    unittest.main()
