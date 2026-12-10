"""Prospective statutory ceiling, with dates and uncertain non-generic evidence."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from payment_review import read_registry, select
METHOD="medicare-partd-lis-lower-copay-cy2028"
ASOF="2026-12-09"


class Sources(unittest.TestCase):
    def test_future_plan_year_is_separate_from_access(self):
        sources,methods=read_registry()
        m=methods[METHOD]
        self.assertFalse(any(dep["source"].startswith("lis-proposed") for dep in m["requirements"]))
        for date,asof,ok in [("2027-12-31",ASOF,False),("2028-01-01","2026-12-08",False),("2028-01-01",ASOF,True)]:
            self.assertEqual(select(m,sources,{"plan_date":date},asof)["status"]=="sources_selected",ok)


@unittest.skipUnless(shutil.which("lake"),"Requires Lean")
class Ceiling(unittest.TestCase):
    def calc(self, **edits):
        fixture=json.loads((ROOT/"checks/payment-cases.json").read_text())[METHOD]["examples"]["preferred nongeneric with hypothetical flat CPI"]
        args=[sys.executable,"scripts/payment_review.py","calculate",METHOD,"--event","plan_date=2028-01-01","--as-of",ASOF]
        for key,value in (fixture|edits).items():
            args.extend(["--input",f"{key}={value}"])
        row=json.loads(subprocess.check_output(args,cwd=ROOT))["calculations"][0]
        return json.loads(row["lean_output"])

    def test_distinct_drug_classes_and_rounding(self):
        self.assertEqual(self.calc(drug_class="generic",september_cpi_multiplier_denominator="unknown")["plan_year_copayment_ceiling_cents"],0)
        self.assertEqual(self.calc()["plan_year_copayment_ceiling_cents"],165)
        self.assertEqual(self.calc(september_cpi_multiplier_numerator="102")["plan_year_copayment_ceiling_cents"],170)
        self.assertEqual(self.calc(drug_class="other-nonbiological",preceding_year_class_cap_cents="500",september_cpi_multiplier_numerator="102")["plan_year_copayment_ceiling_cents"],510)
        self.assertEqual(self.calc(clause_iii_cap_cents="150")["plan_year_copayment_ceiling_cents"],150)

    def test_unverified_inputs_or_rounding(self):
        for facts in [dict(record="2027-12-30/late"), dict(facts_effective_through="2027-12-31"),
                      dict(september_cpi_multiplier_denominator="0"),dict(september_cpi_multiplier_numerator="unknown"),
                      dict(drug_class="351k-biological"),dict(established_tier="institutional"),dict(residence="PR"),
                      dict(preceding_year_class_cap_cents="100",september_cpi_multiplier_numerator="1025",september_cpi_multiplier_denominator="1000")]:
            self.assertEqual(self.calc(**facts)["status"],"unresolved")
