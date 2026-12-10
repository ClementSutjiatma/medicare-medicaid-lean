"""Published regular Title XIX DSH reports, signed source rows, and cross-year screens."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from extract_dsh_fmr import JURIS, validate
from payment_review import read_registry, select

RECORD = "medicaid-dsh-reported-net-expenditure"
SCREEN = "medicaid-dsh-allotment-report-screen"


def packed_rows():
    data = {}
    for line in (ROOT / "Rules/DSHExpenditureData.lean").read_text().splitlines():
        if line.startswith("  | ") and '=> "' in line and "  | _" not in line:
            left,line = line.split('=> "', 1)
            year = int(left.split("|")[1])
        if "|" not in line or line.lstrip().startswith("|"):
            continue
        values = line.rstrip('"').split("|")
        if len(values) != 11:
            continue
        state, cat, tab, row, *funds = values
        data[year, state, cat] = dict(sheet=tab, row=int(row), **{k:int(x) for k,x in
          zip(["total", "federal", "state", "medicaid", "arra", "bipp", "covid"], funds) if x})
    return data


class SourceData(unittest.TestCase):
    def test_all_29_years_and_every_printed_national_total(self):
        data = packed_rows()
        self.assertEqual(len(data), 3316)
        validate(data)
        self.assertEqual({y for y,s,k in data if s == "MA-BLIND"}, {1997, 1998, 1999, 2000, 2009})
        self.assertEqual(sum(r["federal"] < 0 for (y,s,k),r in data.items() if s!="US"), 41)
        # Individual federal component columns first appear in FY2009. Both mismatches
        # locate the same underlying state report, and the national roll-up preserves it.
        residual = {}
        for key, row in data.items():
            if "medicaid" in row:
                delta = row["federal"] - sum(row.get(k, 0) for k in ("medicaid", "arra", "bipp", "covid"))
                if delta:
                    residual[key] = delta
        self.assertEqual(residual, {(2011,"MN","inpatient"):-223317200, (2011,"US","inpatient"):-223317200})
        self.assertEqual(data[2003,"MN","inpatient"]["total"], 5619538666)

    def test_selector_separates_old_report_and_reviewer_receipt(self):
        sources, methods = read_registry()
        for year, suffix in [(1997, "1997-2001"), (2011,"2002-2011"), (2013,"2012-2013"), (2025,"2025")]:
            event = {"reporting_period": f"{year}-09-30"}
            self.assertEqual(select(methods[RECORD], sources, event, "2026-12-08")["status"], "unresolved")
            ready = select(methods[RECORD], sources, event, "2026-12-09")
            self.assertEqual([r["id"] for r in ready["basis"]], ["medicaid-dsh-fmr-"+suffix])
        self.assertEqual(select(methods[SCREEN], sources, {"reporting_period":"2025-09-30"}, "2026-12-09")["status"], "unresolved")


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean")
class Ledger(unittest.TestCase):
    def calc(self, method, year, unit, category=None):
        args = [sys.executable, "scripts/payment_review.py", "calculate", method, "--event",f"reporting_period={year}-09-30",
                "--as-of","2026-12-09","--input",f"reporting_unit={unit}"]
        if category is not None:
            args.extend(["--input","category="+category])
        return json.loads(json.loads(subprocess.check_output(args, cwd=ROOT))["calculations"][0]["lean_output"])

    def test_signed_cents_and_detail_reported_only_as_available(self):
        r = self.calc(RECORD,2011,"MN","inpatient")
        self.assertEqual((r["sheet"], r["row"], r["federal_less_published_components_cents"]), ("2011",4931,-223317200))
        self.assertEqual((r["federal_medicaid_cents"],r["federal_arra_cents"],r["state_share_cents"]),
                         (4690396700,0,4467078600))
        self.assertIsNone(r["federal_covid_cents"])
        early = self.calc(RECORD,2003,"MN","inpatient")
        self.assertIsNone(early["federal_less_published_components_cents"])
        self.assertEqual(early["total_computable_cents"],5619538666)
        self.assertLess(self.calc(RECORD,2025,"KY","inpatient")["federal_share_cents"],0)
        self.assertEqual(self.calc(RECORD,2025,"AS","mental")["federal_share_cents"],0)
        self.assertEqual(self.calc(RECORD,2000,"MA-BLIND","mental")["federal_share_cents"],0)
        self.assertEqual(self.calc(RECORD,2025,"MA-BLIND","mental")["status"],"unresolved")
        self.assertEqual(self.calc(RECORD,2025,"TX","C-inpatient")["status"],"unresolved")

    def test_comparison_needs_adjustment_attribution(self):
        r = self.calc(SCREEN,2020,"MI")
        self.assertEqual((r["federal_report_total_cents"], r["published_federal_ceiling_cents"],
                          r["report_less_ceiling_cents"]), (55510451800,33988286500,21522165300))
        self.assertTrue(r["report_above_same_year_ceiling"])
        self.assertFalse(r["original_allotment_year_reconciled"])
        self.assertIsNone(r["disallowed_federal_amount_cents"])
        self.assertEqual(self.calc(SCREEN,2023,"HI")["allotment_edition_status"],"preliminary")
        self.assertEqual(self.calc(SCREEN,2023,"GU")["status"],"unresolved")

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_CACHE"), "original archive check needs the source cache")
    def test_rebuild_from_original_official_archives(self):
        subprocess.run([sys.executable,"scripts/extract_dsh_fmr.py",os.environ["PAYMENT_EVIDENCE_CACHE"],"--check"],
                       cwd=ROOT, check=True, stdout=subprocess.PIPE)
