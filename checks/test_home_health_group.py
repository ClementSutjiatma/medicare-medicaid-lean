"""Validate both CMS 2025 Home Health Grouper editions and the normal HIPPS-to-payment path."""
from datetime import date
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from home_health_group import EDITIONS, METHOD, datespan, inputs, read_tables
from payment_review import read_registry, select


class Timelines(unittest.TestCase):
    def test_two_operative_editions_and_rescinded_april_instruction(self):
        sources, methods = read_registry()
        for day,version in [("2025-01-01","06025"),("2025-04-01","06025"),("2025-09-30","06025"),("2025-10-01","06125")]:
            events = {"period_start":day,"period_end":day}
            packet = select(methods[METHOD],sources,events,"2026-12-09")
            ids = {s["id"] for s in packet["basis"]}
            self.assertIn(EDITIONS[version],ids)
            self.assertNotIn("hh-group-cr13892-original",ids)
            self.assertEqual(select(methods[METHOD],sources,events,"2025-12-31")["status"],"unresolved")
        self.assertEqual(sources[EDITIONS["06125"]]["public_by"]["date"],"2025-08-15")


@unittest.skipUnless(shutil.which("lake") and os.environ.get("PAYMENT_EVIDENCE_DIR"), "Requires Lean and the verified CMS archives")
class GrouperValidation(unittest.TestCase):
    def test_cms_200_published_vectors(self):
        sources,_ = read_registry()
        requests, expected = [],[]
        for version,source in EDITIONS.items():
            path = Path(os.environ["PAYMENT_EVIDENCE_DIR"])/sources[source]["sha256"]
            with ZipFile(path) as z:
                tables = read_tables(z,version)
                fixture = z.read(f"HomeHealthGrouperSoftware/test/TestDataV{version}.txt").decode("cp1252")
            for line_no,line in enumerate(fixture.splitlines(),1):
                # Claim_Layout.txt uses one-based positions. The eighth diagnosis cell character is POA.
                a, b = date.fromisoformat(line[24:32]), date.fromisoformat(line[349:357])
                secondary = [line[i:i+7].strip() for i in range(43,235,8) if line[i:i+7].strip()]
                row = inputs(tables,version,line[35:42].strip(),secondary,datespan(a.isoformat(),b.isoformat()))["table_facts"]
                adls = "/".join(str(int(line[i:i+2])) for i in range(285,299,2))
                requests.append([METHOD,*map(str,[a.year,a.month,a.day,b.year,b.month,b.day]),"2026-12-09",version,
                                 "2026-12-09/fixture","2026-12-09/fixture","2026-12-09/fixture",
                                 "0329",{"1":"early","2":"late"}[line[32]],line[33:35].strip() or "community",
                                 line[275:285],adls,*(row[k] for k in ("pdx_profile","sdx_profiles","interaction_pairs"))])
                expected.append((version,line_no,re.search(r"HIPPS=(.{5})",line).group(1)))
        runner = ("import Rules.HomeHealthGroupCLI\n"
                  "def main : IO Unit := do\n  let input ← IO.getStdin\n  repeat\n    let line ← input.getLine\n"
                  "    if line.isEmpty then break\n    match Lean.Json.parse line >>= (fun j => Lean.fromJson? (α := List String) j) with\n"
                  "    | .ok args => runHomeHealthGroup args\n    | .error e => throw <| IO.userError e\n")
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp)/"Batch.lean"
            script.write_text(runner)
            res = subprocess.run(["lake","env","lean","--run",str(script)], cwd=ROOT,check=True,text=True,capture_output=True,
                                 input="".join(json.dumps(r)+"\n" for r in requests))
        self.assertEqual(len(expected),200)
        for (version,line_no,hipps),out in zip(expected,res.stdout.splitlines(),strict=True):
            with self.subTest(version=version,line=line_no):
                self.assertEqual(json.loads(out).get("hipps","00000"),hipps)

    def test_real_diagnosis_oasis_to_synthetic_final_claim(self):
        facts = dict(ccn="017000",fips="01001",eligibility="verified",quality="met",first_visit="subsequent",
                     period_class="standard",span_days="30",visit_lines=",".join("2025-05-"+d+"/sn/1" for d in ["01","05","12","19"]),
                     agency_record="unknown",prior_payments="unknown",prior_outliers="unknown")
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"payment.json";path.write_text(json.dumps(facts))
            cmd=[sys.executable,"scripts/home_health_group.py","--cache",os.environ["PAYMENT_EVIDENCE_DIR"],
                 "--period-start","2025-05-01","--period-end","2025-05-30","--as-of","2026-12-09",
                 "--claim-record","2025-06-01/synthetic","--assessment-record","2025-05-01/matched-oasis",
                 "--timing-record","2025-06-01/fiss","--bill-type","0329","--timing","early","--referral","community",
                 "--principal","F33.1","--risk","0000000001","--adls","0/0/2/5/2/0/4","--payment-facts",str(path)]
            data=json.loads(subprocess.check_output(cmd,cwd=ROOT,text=True))
        self.assertEqual((data["classification"]["hipps"],data["classification"]["functional_points"]),("1FB11",44))
        self.assertEqual((data["official_group_row"]["weight_10000"],data["official_group_row"]["lupa_threshold"]),(9916,4))
        result=json.loads(data["payment_review"]["calculations"][0]["lean_output"])
        self.assertEqual((result["pre_adjustment_gross_cents"],result["gross_cents"],result["value_code_qv_cents"]),(180705,180291,-414))


if __name__ == "__main__":
    unittest.main()
