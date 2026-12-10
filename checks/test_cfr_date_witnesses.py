import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from cfr_date_witnesses import EDITIONS, audit, key, section_matches, verify_leaf

LEDGER = json.loads((ROOT/"docs/cfr-date-witnesses.json").read_text())
SOURCES = json.loads(EDITIONS.read_text())


class DateWitnessTests(unittest.TestCase):
    def test_scope_and_cutoff(self):
        rows = LEDGER["records"]
        self.assertEqual(len(set(key(r["cfr_note"]) for r in rows)),35)
        self.assertEqual(sum(len(r["cfr_note"]["sections"]) for r in rows),55)
        for r in rows:
            self.assertEqual(set(r["cfr_note"]["sections"]),set(r["observed_annual_editions"]))
            for years in r["observed_annual_editions"].values():
                self.assertEqual(sorted(set(years)),years)
                self.assertIn(2025,years)
        with tempfile.TemporaryDirectory() as d:
            for audience in ("reviewer","public"):
                result=audit(LEDGER,SOURCES,Path(d),Path(d),"2026-12-08",audience)
                self.assertEqual(result["status"],"unresolved_at_cutoff")
                self.assertNotIn("records",result)

    def test_publication_effective_date_and_correction_have_distinct_roles(self):
        by_section=lambda s: next(r for r in LEDGER["records"] if s in r["cfr_note"]["sections"])
        care = by_section("440.167")
        self.assertEqual(care["cfr_note"]["volume"],42)
        self.assertEqual(care["witnesses"][0]["document"],"97-24266")
        self.assertEqual(care["rule_timing"]["date"],"1997-11-10")
        self.assertEqual(care["rule_timing"]["originally_printed"],"1977-11-10")
        self.assertEqual(care["witnesses"][care["rule_timing"]["witness"]]["role"],"published_correction")
        self.assertEqual(care["observed_annual_editions"]["440.167"][0],1997)
        for section,issue,effective in [("431.220","2024-02-08","2024-04-08"),("424.510","2012-05-16","2012-07-16")]:
            [r]=[v for v in LEDGER["records"] if section in v["cfr_note"]["sections"] and v["rule_timing"]]
            self.assertEqual((r["coordinate_resolver"]["issue"],r["cfr_note"]["printed_date"],r["rule_timing"]["date"]),
                             (issue,effective,effective))
        lab = by_section("441.17")
        self.assertEqual(lab["witnesses"][1]["role"],"redesignation")
        self.assertEqual(by_section("412.75")["assessment"],"conflicting_original_leaf_and_bound_issue_dates")

    def test_untagged_2007_html_and_delayed_effective_edition_transition(self):
        by_section=lambda s: next(r for r in LEDGER["records"] if s in r["cfr_note"]["sections"])
        for loc in ("414.65","414.605","414.610"):
            r=by_section(loc)
            self.assertIn(2007,r["observed_annual_editions"][loc])
            self.assertIn(2007,r["annual_matches_outside_parsed_notes"][loc]["bracketed_source_text"])
        example={"text":"Context 68 FR 67693, Dec. 5, 2003 and [67 FR 80041, Dec. 31, 2003].","source_notes":[]}
        self.assertEqual(section_matches(example),{(68,67693,"2003-12-05"):"section_text_only",
                                                    (67,80041,"2003-12-31"):"bracketed_source_text"})
        histories=by_section("423.501")["historical_context"]
        self.assertEqual([r["year"] for r in histories],[2014,2015,2016])
        self.assertIn("79 FR 29963, May 23, 2014",histories[1]["markers"])
        self.assertIn("80 FR 29963, Nov. 6, 2015",histories[2]["markers"])

    @unittest.skipUnless(os.getenv("CFR_ANNUAL_CACHE") and os.getenv("CFR_ORIGINAL_PDF_CACHE"),"Requires both evidence caches")
    def test_original_pages_and_historical_replay(self):
        cache = Path(os.environ["CFR_ORIGINAL_PDF_CACHE"])
        out = audit(LEDGER,SOURCES,Path(os.environ["CFR_ANNUAL_CACHE"]),cache,"2026-12-09",history=True)
        self.assertEqual((out["status"],out["original_pdfs"],out["leaf_checks"]),("verified",48,61))
        leaf = next(r for r in out["records"] if r["cfr_note"]["sections"] == ["440.167"])["witnesses"][0]
        asset = out["originals"][leaf["document"]]
        with self.assertRaisesRegex(ValueError,"Missing page marker"):
            verify_leaf(cache,asset,dict(leaf,markers=["this witness was deliberately changed"]))


if __name__=="__main__":
    unittest.main()
