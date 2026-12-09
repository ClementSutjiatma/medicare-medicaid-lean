"""FY 2025 SNF PDPM source, Pricer, service-day and access-cutoff regressions."""
import csv
from datetime import date, timedelta
from decimal import Decimal
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from payment_review import read_registry, select
from published_fee import verified_member
from snf_pdpm import CMG, METHOD, WAGE, Unresolved, effective_wage, from_member, wage_row


class SNFReview(unittest.TestCase):
    def test_source_intervals_and_access(self):
        sources, methods = read_registry()
        for through, cutoff, audience, status in (
            ("2024-09-30", "2026-12-09", "reviewer", "unresolved"),
            ("2024-10-01", "2026-12-09", "reviewer", "sources_selected"),
            ("2025-09-30", "2026-12-09", "public", "sources_selected"),
            ("2025-10-01", "2026-12-09", "public", "unresolved"),
            ("2025-01-15", "2025-01-15", "public", "unresolved"),
            ("2025-01-15", "2026-12-08", "reviewer", "unresolved")):
            with self.subTest(through=through, cutoff=cutoff, audience=audience):
                self.assertEqual(select(methods[METHOD], sources, {"through": through}, cutoff, audience)["status"], status)
        self.assertEqual(sources["snf-cn-inspection"]["public_by"]["date"], "2024-09-27")
        corr = sources["snf-fy2025-cn"]
        self.assertEqual((corr["effective_from"], corr["public_by"]["date"], corr["reviewer_by"]["date"]),
                         ("2024-10-01", "2024-10-02", "2026-12-09"))

    def test_five_percent_cap_and_facility_override(self):
        row = {"specialPaymentIndicator": "", "supplementalWageIndexIndicator": "1",
               "supplementalWageIndex": "1.0000"}
        self.assertEqual(effective_wage(row, 9500), (9500, "corrected area table"))
        self.assertEqual(effective_wage(row, 9499), (9500, "5 percent cap"))
        row["supplementalWageIndex"] = ""
        with self.assertRaises(Unresolved):
            effective_wage(row, 9499)
        row.update(specialPaymentIndicator="1", specialWageIndex="1.1000")
        self.assertEqual(effective_wage(row, None), (11000, "provider override"))

    @unittest.skipUnless(shutil.which("lake"), "Add the pinned Lake toolchain to PATH")
    def test_claim_gates(self):
        case = json.loads((ROOT / "checks/payment-cases.json").read_text())[METHOD]
        for overrides, message in (
            ({"b20": "unknown"}, "claim diagnosis"),
            ({"hipps": "AAAA3"}, "HIPPS"),
            ({"units": 2}, "service units"),
            ({"ordinary_facts": "unknown"}, "covered Part A"),
            ({"facts_record": "2026-12-10/late"}, "review cutoff"),
            ({"facts_record": "2025-01-14/early"}, "review cutoff"),
            ({"from_day": "2024-09-30"}, "FY 2025")):
            with self.subTest(overrides=overrides):
                inputs = case["examples"]["urban3"] | overrides
                cmd = [sys.executable, str(ROOT/"scripts/payment_review.py"), "calculate", METHOD,
                       "--event", "through=2025-01-15", "--as-of", "2026-12-09"]
                for name, value in inputs.items():
                    cmd.extend(("--input", f"{name}={value}"))
                packet = json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True))
                answer = json.loads(packet["calculations"][0]["lean_output"])
                self.assertEqual(answer["status"], "unresolved")
                self.assertIn(message, answer["reason"])


@unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"), "Set PAYMENT_EVIDENCE_DIR to the verified source archive")
class SNFArchives(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources, _ = read_registry()
        cls.cache = Path(os.environ["PAYMENT_EVIDENCE_DIR"])

    def test_all_lean_component_rates_against_both_official_tables(self):
        formulas = (ROOT/"Rules/SnfPDPM.lean").read_text()
        digest = self.sources["snf-pricer-source-fy2025"]["sha256"]
        names = [
            ("pt", "ptot", 2, "physicalTherapyRate", "qualityAdjustedPhysicalTherapyRate"),
            ("ot", "ptot", 4, "occupationalTherapyRate", "qualityAdjustedoccupationalTherapyRateRate"),
            ("slp", "slp", 6, "rate", "qualityAdjustedRate"),
            ("nursing", "nursing", 9, "rate", "qualityAdjustedRate"),
            ("nursingB20", "nursing", None, "aidsAdjustedRate", "aidsAndQualityAdjustedRate"),
            ("nta", "nta", 11, "rate", "qualityAdjustedRate")]
        with verified_member(self.cache/digest, digest, "snf-pricer-application-2.7.1-sources.zip") as nested:
            with ZipFile(io.BytesIO(nested.read())) as z:
                for lean_name, source_name, column, ordinary, reduced in names:
                    with self.subTest(component=lean_name):
                        with z.open(source_name+"-rates-2025.csv") as fh:
                            rates = list(csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8")))
                        table = re.search(r"def "+lean_name+r"Rates : RateTable := ⟨(.*?)⟩", formulas, re.S)[1]
                        arrays = [json.loads(a) for a in re.findall(r"#(\[[^\]]*\])", table)]
                        expected = []
                        for loc in ("Urban", "Rural"):
                            groups = [r for r in rates if r["region"] == loc.upper()]
                            self.assertEqual([r["group"] for r in groups], [chr(65+i) for i in range(len(groups))])
                            standard = [int(Decimal(r[ordinary])*100) for r in groups]
                            expected.extend((standard, [int(Decimal(r[reduced])*100) for r in groups]))
                            if column is not None:
                                member = f"CMS-1802-Final Case-Mix-Adjusted-Rates-and-Associated-Indexes-{loc}-508.csv"
                                archive = self.sources[CMG]["sha256"]
                                with verified_member(self.cache/archive, archive, member) as fh:
                                    published = list(csv.reader(io.TextIOWrapper(fh, encoding="latin-1")))[4:]
                                self.assertEqual([int(Decimal(r[column])*100) for r in published if r[column].strip() not in ("", "-")], standard)
                        self.assertEqual(arrays, expected)

    def test_original_and_corrected_rural_missouri(self):
        for source, member, expected in (
            ("snf-wages-fy2025-original", "FY2025-FR-WAGE-INDEX_TableB_508.csv", 7887),
            (WAGE, "508 Compliant Files/FY2025-CMS1802-CN-wageindex-tableB_508.csv", 7941)):
            with self.subTest(source=source):
                (_, area), _ = from_member(self.cache,self.sources,source,member,wage_row,"26",2)
                self.assertEqual(area, expected)

    @unittest.skipUnless(shutil.which("lake"), "Add the pinned Lake toolchain to PATH")
    def test_facility_route_against_cms_java_pricer(self):
        # CMS v2.7.1 /v2/price-claim returned calculationVersion 2025.0 for each witness.
        cases = (
            ("015014", "AAAD1", 2,  1, "absent", 101959, 0, "D"),
            ("015014", "AAAD1", 3,  1, "absent", 81135, 0, "D"),
            ("015014", "AAAD1", 19, 1, "absent", 81135, 0, "D"),
            ("015014", "AAAD1", 20, 1, "absent", 80788, 0, "D"),
            ("015014", "AAAD1", 2,  2, "absent", 183094, 0, "D"),
            ("015014", "AAAD1", 99, 3, "absent", 76970, 0, "D"),
            ("015014", "AAAD1", 2,  1, "present", 154149, 0, "A"),
            ("015009", "DCHF0", 20, 8, "absent", 446103, -8985, "F"),
            ("015015", "AAAE0", 20, 1, "present", 95820, 0, "B"),
            ("265091", "AAAD1", 2,  1, "absent", 100851, 0, "D"),
            ("015014", "ZZZZZ", 3,  1, "absent", 36152, 0, "F"))
        through = date(2025, 1, 15)
        for ccn, hipps, prior, units, b20, expected, difference, nta in cases:
            with self.subTest(ccn=ccn, prior=prior, units=units, hipps=hipps, b20=b20):
                run = subprocess.run([sys.executable, str(ROOT/"scripts/snf_pdpm.py"), "--cache", str(self.cache),
                                      "--as-of", "2026-12-09", "--ccn", ccn, "--hipps", hipps, "--b20", b20,
                                      "--prior-days", str(prior), "--units", str(units), "--ordinary-facts", "yes",
                                      "--facts-record", "2025-01-15/synthetic", "--through", through.isoformat(),
                                      "--from-day", (through-timedelta(days=units-1)).isoformat()],
                                     text=True, capture_output=True, cwd=ROOT)
                self.assertEqual(run.returncode, 0, run.stderr)
                packet = json.loads(run.stdout)
                p = packet["snf_payment"]
                self.assertEqual((p["prospective_cents"], p["vbp_difference_cents"], p["paid_nta_group"]),
                                 (expected, difference, nta))
                self.assertEqual(p["paid_days"], min(units,100-prior))
                rows = packet["source_rows"]
                self.assertEqual(rows[0]["provider"], ccn)
                self.assertEqual(rows[2]["component_rows"]["NTA"]["hipps_letter"], nta)


if __name__ == "__main__":
    unittest.main()
