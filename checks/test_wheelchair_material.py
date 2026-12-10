import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from payment_review import read_registry, select

METHOD="medicare-wheelchair-material-cy2028"


class Wheelchair(unittest.TestCase):
    def test_furnishing_and_audience_clocks(self):
        src,methods=read_registry()
        for day,when,ok in [("2027-12-31","2026-12-09",False),("2028-01-01","2026-12-09",True),
                            ("2028-01-01","2026-11-10",False)]:
            self.assertEqual(select(methods[METHOD],src,{"furnishing":day},when)["status"]=="sources_selected",ok)

    @unittest.skipUnless(shutil.which("lake"),"Requires Lean")
    def test_rental_difference_and_protections(self):
        examples=json.loads((ROOT/"checks/payment-cases.json").read_text())[METHOD]["examples"]
        for edits,expected,cents in [
            ({}, "statutory_difference_evaluated",4000),
            ({"base_material":"carbon-fiber","supplier_charge_cents":"7000"},"statutory_difference_evaluated",0),
            ({"base_material":"neither"},"material_group_only",None),
            ({"base_material":"unknown"},"unresolved",None),
            ({"prior_notice":"required-given-after-rental"},"unresolved",None),
            ({"coverage":"qmb"},"unresolved",None),
            ({"record":"2026-12-10/late"},"unresolved",None)]:
            cmd=[sys.executable,"scripts/payment_review.py","calculate",METHOD,"--event","furnishing=2028-01-01","--as-of","2026-12-09"]
            for k,v in (examples["hypothetical titanium rental"]|edits).items():
                cmd.extend(["--input",f"{k}={v}"])
            result=json.loads(json.loads(subprocess.check_output(cmd,cwd=ROOT))["calculations"][0]["lean_output"])
            self.assertEqual(result["status"],expected)
            self.assertEqual(result.get("maximum_difference_under_clause_ii_cents"),cents)
