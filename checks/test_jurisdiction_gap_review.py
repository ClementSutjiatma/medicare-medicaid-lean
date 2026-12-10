import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from payment_gap_audit import crossover_reach
from payment_review import read_registry


class JurisdictionGaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources, cls.methods = read_registry()

    def report(self, service="2026-12-09", cutoff="2026-12-09", **opts):
        return crossover_reach(self.sources,self.methods,service,cutoff,details=True,**opts)

    def test_known_outside_interval_is_distinct_from_missing_event(self):
        report = self.report()
        rows = {r["method"]:r for r in report["jurisdiction_details"]["South Carolina"]}
        old = rows["sc-qmb-august-2011-processing"]
        self.assertEqual(old["status"],"supplied_events_unresolved")
        self.assertEqual(old["events_needed"],["processing"])
        self.assertTrue(old["outside_reviewed_interval"])
        self.assertEqual(rows["sc-qmb-comparison-base"]["status"],"additional_events_required")
        self.assertEqual(report["msp_scope"]["mandatory_jurisdictions_without_a_registered_method"],[])

    def test_independent_processing_and_other_event_clocks(self):
        report = self.report(processing="2026-12-09")
        self.assertIn("South Carolina",report["jurisdictions_with_service_sources_selected"])
        maine = self.report(additional_events={"failure_start":"2001-11-15","failure_end":"2003-08-21"})
        row = next(r for r in maine["jurisdiction_details"]["Maine"] if "failed-remittances" in r["method"])
        self.assertEqual(row["status"],"sources_selected")
        self.assertFalse(row["uses_service_date"])
        self.assertIn(row["method"],maine["methods_selecting_sources_for_supplied_events"])
        self.assertNotIn(row["method"],maine["methods_selecting_sources_for_service"])
        self.assertNotIn("Maine",maine["jurisdictions_with_service_sources_selected"])
        self.assertNotIn("service",row["events_checked"])

    def test_withheld_source_identifiers_and_unrecognized_dates(self):
        for row in self.report(cutoff="1990-01-01")["jurisdiction_details"]["South Carolina"]:
            self.assertEqual(row["outside_reviewed_interval"],[])
            self.assertGreater(row["unavailable_requirements"],0)
        for extra in [{"service":"2010-01-01"},{"made_up_event":"2010-01-01"}]:
            with self.assertRaises(ValueError):
                self.report(additional_events=extra)
