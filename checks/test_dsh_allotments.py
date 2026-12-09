"""Federal DSH state ceilings, matching, retroactive appropriation and reduction calendars."""

import csv
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import read_registry, select

PUB = "medicaid-dsh-federal-published-allotment"
MATCH = "medicaid-dsh-quarterly-match-and-allotment"
SCHEDULE = "medicaid-dsh-national-reduction-schedule"
TN = "medicaid-dsh-tennessee-statutory-allotment"
STATE = "medicaid-dsh-assigned-quarterly-reduction"


class PublishedStateTables(unittest.TestCase):
    def test_all_rows_match_the_checked_lean_directory_and_national_totals(self):
        path = ROOT / "data/medicaid-dsh/federal-allotments-2023-notice.csv"
        with path.open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 204)
        self.assertEqual(len({(r["federal_fy"], r["jurisdiction"]) for r in rows}), 204)
        expected = {}
        years = {}
        for row in rows:
            year, state = int(row["federal_fy"]), row["jurisdiction"]
            low, fm, j, k, l, pg = (int(row[key]) for key in
                ["low_dsh", "regular_fmap_basis_points", "unadjusted_federal_dollars", "arp_adjusted_federal_dollars",
                 "total_computable_dollars", "printed_federal_register_page"])
            expected[year, state] = (bool(low), fm, j, k, l, pg)
            years.setdefault(year, []).append((low, j, k, l))
            # Each displayed whole-dollar amount has two independently displayed controls.
            self.assertLessEqual(abs(j * 10000 - l * fm), 10000)
            self.assertLessEqual(abs(k * 10000 - l * (fm + 620)), 10000)
        # National controls as printed and exact residual dollars after summing rounded rows.
        controls = {2020: ((12828949100, 14224775447, 22513328175), (0, 1, 0)),
                    2021: ((13020586837, 14433338845, 22786322716), (0, -3, 1)),
                    2022: ((13448513901, 14905298900, 23496532235), (0, -3, -1)),
                    2023: ((14466565356, 16041485127, 25401931788), (0, -4, 0))}
        for year, (printed, diffs) in controls.items():
            self.assertEqual(len(years[year]), 51)
            self.assertEqual(sum(row[0] for row in years[year]), 17)
            self.assertEqual(tuple(sum(row[i + 1] for row in years[year]) - total
                                   for i, total in enumerate(printed)), diffs)
        actual = {}
        for line in (ROOT / "Rules/DSHAllotmentData.lean").read_text().splitlines():
            if found := re.fullmatch(r"  \| (\d{4}) => \[", line):
                year = int(found.group(1))
            if found := re.search(r'⟨"([A-Z]{2})", (true|false), ([\d, ]+)⟩', line):
                actual[year, found[1]] = (found[2] == "true", *map(int, found[3].split(", ")))
        self.assertEqual(actual, expected)

    def test_publication_reviewer_receipt_fiscal_and_legislative_clocks(self):
        src, methods = read_registry()
        event = {"funding_date": "2020-03-20"}
        for audience, day, result in [("public", "2023-04-13", "unresolved"),
                                      ("public", "2023-04-14", "sources_selected"),
                                      ("reviewer", "2026-12-08", "unresolved"),
                                      ("reviewer", "2026-12-09", "sources_selected")]:
            self.assertEqual(select(methods[PUB], src, event, day, audience)["status"], result)
        early = methods["medicaid-dsh-earlier-preliminary-allotment"]
        self.assertEqual(select(early, src, event, "2022-03-15", "public")["status"], "unresolved")
        self.assertEqual(select(early, src, event, "2022-03-16", "public")["status"], "sources_selected")
        for day, suffix in [("2025-03-14", "pl118158"), ("2025-03-15", "pl1194"),
                            ("2025-11-12", "pl11937"), ("2026-02-02", "pl11937"), ("2026-02-03", "pl11975")]:
            result = select(methods[SCHEDULE], src, {"statutory_snapshot": day}, "2026-12-09")
            self.assertEqual(result["status"], "sources_selected")
            self.assertEqual(result["basis"][0]["id"], "medicaid-dsh-allot-" + suffix)


@unittest.skipUnless(shutil.which("lake"), "requires pinned Lean")
class Calculations(unittest.TestCase):
    def calc(self, method, label, events=None, **changes):
        case = json.loads((ROOT / "checks/payment-cases.json").read_text())[method]
        args = [sys.executable, str(ROOT / "scripts/payment_review.py"), "calculate", method, "--as-of", "2026-12-09"]
        for name, value in (events or case["events"]).items():
            args.extend(["--event", f"{name}={value}"])
        for name, value in (case["examples"][label] | changes).items():
            args.extend(["--input", f"{name}={value}"])
        out = json.loads(subprocess.check_output(args, cwd=ROOT))
        return json.loads(out["calculations"][0]["lean_output"])

    def test_texas_and_hawaii_amounts_and_excluded_jurisdictions(self):
        tx = self.calc(PUB, "Texas FY2023 preliminary")
        self.assertEqual((tx["unadjusted_federal_dollars"], tx["arp_adjusted_maximum_federal_dollars"],
                          tx["total_computable_ceiling_dollars"]), (1261572661, 1392218235, 2107186673))
        self.assertEqual(tx["edition_status"], "preliminary")
        hi = self.calc(PUB, "Hawaii low-DSH state", {"funding_date": "2020-03-01"})
        self.assertTrue(hi["low_dsh_state"])
        self.assertEqual(hi["edition_status"], "final")
        self.assertEqual(self.calc(PUB, "Texas FY2023 preliminary", state="PR")["status"], "unresolved")

    def test_matching_and_distinct_spend_caps(self):
        label = "eligible spring claim"
        self.assertEqual(self.calc(MATCH, label)["payment_fmap_basis_points"], 6487)
        self.assertEqual(self.calc(MATCH, "ineligible spring claim")["payment_fmap_basis_points"], 5987)
        self.assertEqual(self.calc(MATCH, label, payment_date="2023-07-01")["payment_fmap_basis_points"], 6237)
        self.assertEqual(self.calc(MATCH, label, proposed_total_cents="1")["federal_charge_cent_numerator"], 6487)
        spent = self.calc(MATCH, "total ceiling exhausted")
        self.assertFalse(spent["fits_total_ceiling"])
        self.assertTrue(spent["fits_federal_ceiling"])
        self.assertFalse(self.calc(MATCH, label, previous_federal_cents="139221823500")["fits_federal_ceiling"])
        for override in [dict(payment_date="2023-10-01"), dict(quarter_enhancement_eligibility="unknown"),
                         dict(ledger_record="2023-01-01/premature"), dict(ledger_record="2027-01-01/late")]:
            self.assertEqual(self.calc(MATCH, label, **override)["status"], "unresolved")

    def test_historical_schedule_separates_funding_and_legislative_effect(self):
        for law, target, scheduled, first, active in [
            ("2025-03-14", "2025-03-31", 8000000000, 20250401, False),
            ("2025-03-15", "2025-04-01", 0, None, False),
            ("2025-11-11", "2025-12-02", 8000000000, 20251001, True),
            ("2025-11-12", "2025-12-02", 8000000000, 20260131, False),
            ("2026-02-02", "2026-02-01", 8000000000, 20260131, True),
            ("2026-02-03", "2026-02-01", 0, None, False),
            ("2026-02-03", "2028-02-29", 8000000000, 20271001, True)]:
            r = self.calc(SCHEDULE, "repealed FY2027 amount", {"statutory_snapshot": law}, funding_date=target)
            self.assertEqual((r["national_scheduled_reduction_dollars"], r["period_start"],
                              r["funding_date_in_scheduled_period"]), (scheduled, first, active))
            self.assertIsNone(r["actual_federal_draw_reduction"])

    def test_tennessee_and_state_reduction_do_not_invent_federal_draw(self):
        self.assertEqual(self.calc(TN, "first FY2026 segment")["federal_period_dollars"], 17748493)
        self.assertEqual(self.calc(TN, "second FY2026 segment")["federal_period_dollars"], 35351507)
        self.assertEqual(self.calc(TN, "FY2027 annual")["federal_period_dollars"], 53100000)
        self.assertEqual(self.calc(TN, "second FY2026 segment", {"statutory_snapshot": "2026-02-02"})["status"], "unresolved")
        label = "conditional synthetic state distribution"
        q = self.calc(STATE, label)
        self.assertEqual((q["quarterly_draw_reduction_cent_numerator"], q["quarterly_draw_reduction_cent_denominator"]), (270001, 4))
        self.assertEqual(self.calc(STATE, label, cms_assigned_annual_reduction_cents="900001")["status"], "unresolved")
        self.assertEqual(self.calc(STATE, label, state="GU")["status"], "unresolved")
