import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from payment_review import read_registry,select

METHOD="medicaid-military-hcbs-relocation-2030"

class Relocation(unittest.TestCase):
    def test_effective_date_is_independent_of_review(self):
        sources, methods=read_registry()
        for event,cutoff,status in [("2029-12-31","2026-12-09","unresolved"),("2030-01-01","2026-12-09","sources_selected"),
                                    ("2030-01-01","2026-02-03","unresolved")]:
            self.assertEqual(select(methods[METHOD],sources,{"decision":event},cutoff)["status"],status)

    @unittest.skipUnless(shutil.which("lake"),"Requires Lean")
    def test_record_and_independent_duties(self):
        packet=json.loads((ROOT/"checks/payment-cases.json").read_text())[METHOD]
        base=packet["examples"]["listed dependent with hearing open"]
        def review(**fields):
            cmd=[sys.executable,"scripts/payment_review.py","calculate",METHOD,"--as-of","2026-12-09",
                 "--event","decision=2030-12-01"]
            for k,v in (base|fields).items():cmd.extend(["--input",f"{k}={v}"])
            out=json.loads(subprocess.check_output(cmd,cwd=ROOT))
            return json.loads(out["calculations"][0]["lean_output"])
        held=review(residency_election="voluntary-opt-out")
        self.assertEqual((held["residency_treatment"],held["waiting_list_duty"],held["out_of_state_payment_condition"]),
                         ("special-residency-treatment-declined","retain-on-list","unresolved"))
        self.assertEqual(review(list_action="slot-assessed-denied-hearing-exhausted")["waiting_list_duty"],
                         "federal-retention-requirement-ended")
        self.assertEqual(review(evidence_mode="verified-record")["status"],"unresolved")
        self.assertEqual(review(record="2026-12-10/late")["status"],"unresolved")
        self.assertEqual(review(at_relocation="receiving-defined-hcbs")["status"],"outside_this_relocation_provision")
