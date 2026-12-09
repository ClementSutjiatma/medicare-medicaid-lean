"""Home health PDGM record matching, geographic transitions, evidence clocks and payer cross-checks."""
import hashlib
import io
import os
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from home_health import COUNTY_MEMBER, CT_MEMBER, GROUP_MEMBER, METHOD, WAGES, WEIGHTS, county, four_places, group, records
from payment_review import read_registry, select


def sample_archive(member, content):
    raw = io.BytesIO()
    with ZipFile(raw, "w") as writer:
        writer.writestr(member, content)
    raw.seek(0)
    return ZipFile(raw)


class HomeHealth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources, cls.methods = read_registry()

    def test_source_and_record_cutoffs(self):
        method = self.methods[METHOD]
        events = {"period_start": "2025-05-01", "period_end": "2025-05-30"}
        self.assertEqual(select(method, self.sources, events, "2026-12-08")["status"], "unresolved")
        self.assertEqual(select(method, self.sources, events, "2026-12-09")["status"], "sources_selected")
        for overrides in [{"period_start": "2024-12-31"}, {"period_end": "2026-01-01"}]:
            self.assertEqual(select(method, self.sources, events | overrides, "2026-12-09")["status"], "unresolved")

    def test_ambiguous_wage_and_missing_rate(self):
        header = "FIPS Code,Final CY 2025 CBSA / Transition Code,CY 2025 Wage Index with 5% Cap\n"
        for lines in ["01001,33860,0.8475\n01001,33860,0.8455\n", "01001,33860,\n",
                      "01001,33860,0.8475\n01001,50001,0.8475\n"]:
            with sample_archive(COUNTY_MEMBER, header + lines) as archive:
                self.assertEqual(county(archive, "01001")["status"], "unresolved")

    def test_duplicate_group_withholds(self):
        header = ("HIPPS,Clinical Group and Functional Level,Admission Source and Timing,Recalibrated Weight for 2025,"
                  "LUPA Visit Threshold (LUPAs have fewer visits than the threshold)\n")
        row = "1FC11,example,example,1.0912,4\n"
        with sample_archive(GROUP_MEMBER, header + row * 2) as archive:
            self.assertEqual(group(archive, "1FC11")["status"], "unresolved")

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Supply the verified evidence cache")
    def test_all_group_rates_match_the_independent_pricer_table(self):
        def official(source):
            digest = self.sources[source]["sha256"]
            data = (Path(os.environ["PAYMENT_EVIDENCE_DIR"]) / digest).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
            return ZipFile(io.BytesIO(data))

        with official("hh-pricer-260-2025") as outer:
            with ZipFile(io.BytesIO(outer.read("hha-pricer-application-2.6.0-sources.zip"))) as inner:
                pricer = {r["code"]: (four_places(r["weight"]), r["threshold"]) for _, r in records(inner, "hrg-2025.csv")}
        with official(WEIGHTS) as archive:
            final = {r["HIPPS"]: (four_places(r["Recalibrated Weight for 2025"]),
                     r["LUPA Visit Threshold (LUPAs have fewer visits than the threshold)"])
                     for _, r in records(archive, GROUP_MEMBER)}
            self.assertEqual(len(final), 432)
            self.assertTrue(all(v[0] is not None for v in final.values()))
            self.assertEqual(final, pricer)
            self.assertEqual(group(archive, "1FC11")["weight_10000"], 10912)
            self.assertEqual(group(archive, "ZZZZZ")["status"], "unresolved")
        with official(WAGES) as archive:
            for fips, cbsa, w in [("01001", "33860", 8475), ("01129", "50001", 7158),
                                  ("09110", "25540", 10601), ("09150", "50003", 10197),
                                  ("06037", "31084", 12969)]:
                row = county(archive, fips)
                self.assertEqual((row["area_or_transition_code"], row["wage_10000"]), (cbsa, w))
                if fips.startswith("09"):
                    self.assertEqual(row["member"], CT_MEMBER)
            for old_or_missing in ["09009", "99999", "34990"]:
                self.assertEqual(county(archive, old_or_missing)["status"], "unresolved")


if __name__ == "__main__":
    unittest.main()
