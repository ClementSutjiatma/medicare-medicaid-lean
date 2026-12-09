"""CY2025 sequence, occurrence and as-of processing checks for home health grouping."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from home_health_history import METHOD
from payment_review import corroboration, read_registry, select

FIXTURE=json.loads((ROOT/"checks/payment-cases.json").read_text())[METHOD]


class Timelines(unittest.TestCase):
    def test_reported_error_has_three_distinct_dates(self):
        sources,methods=read_registry()
        correction=sources["hh-history-cr12085"]
        self.assertEqual((correction["effective_from"],correction["issued_on"],correction["implementation_date"]),
                         ("2020-01-01","2021-03-16","2021-07-06"))
        for cutoff,present in [("2021-03-16",False),("2021-03-17",True)]:
            result=corroboration(methods[METHOD],sources,cutoff,"public")
            self.assertEqual("hh-history-mln12085" in {r["id"] for r in result["available_validation_sources"]},present)
        dep=next(r for r in methods[METHOD]["requirements"] if r["source"]=="hh-history-cr12657")
        self.assertEqual(dep["event"],"processing")
        self.assertEqual(select(methods[METHOD],sources,FIXTURE["events"],"2025-05-15")["status"],"unresolved")


@unittest.skipUnless(shutil.which("lake"),"Requires pinned Lean toolchain")
class History(unittest.TestCase):
    def price(self, **updates):
        cmd=[sys.executable,"scripts/payment_review.py","calculate",METHOD,"--as-of","2026-12-09"]
        for k,v in FIXTURE["events"].items():
            cmd.extend(["--event",k+"="+v])
        facts=next(iter(FIXTURE["examples"].values()))|updates
        for k,v in facts.items():
            cmd.extend(["--input",k+"="+v])
        output=json.loads(subprocess.check_output(cmd,text=True,cwd=ROOT))
        return json.loads(output["calculations"][0]["lean_output"])

    def test_sixty_days_cross_hha_msp_partial_and_full_anchors(self):
        for kind in ["ffs-partial","msp-partial"]:
            self.assertEqual(self.price(hh_history=f"a/{kind}/2025-02-05/2025-03-02/2025-04-01/2025-04-02/active")["timing"],"late")
            self.assertEqual(self.price(hh_history=f"a/{kind}/2025-02-05/2025-03-01/2025-04-01/2025-04-02/active")["timing"],"early")
        # Regular period day 30 = March 2 despite an earlier last visit.
        self.assertEqual(self.price(hh_history="a/ffs-full/2025-02-01/2025-02-12/2025-03-05/2025-03-05/active")["timing"],"late")
        self.assertEqual(self.price(hh_history="a/ma/2025-02-05/2025-03-02/2025-04-01/2025-04-02/active")["timing"],"early")

    def test_revision_processing_and_disclosure_order(self):
        a="a/ffs-partial/2025-02-05/2025-03-02/"
        cases=[(a+"2025-06-01/2025-06-02/active,"+a+"2025-06-06/2025-06-06/cancelled","late"),
               (a+"2025-06-01/2025-06-02/active,"+a+"2025-06-05/2025-06-06/cancelled","early"),
               (a+"2025-06-01/2026-12-10/active","early"),
               (a+"2025-06-01/2025-06-02/active,"+a+"2025-06-01/2025-06-02/cancelled",None)]
        for rows,expected in cases:
            self.assertEqual(self.price(hh_history=rows)["timing"],expected)
        self.assertIsNone(self.price(hh_snapshot="unknown")["timing"])

    def test_discharge_window_code_priority_and_claim_evidence(self):
        self.assertEqual(self.price()["referral"],"61")
        def stays(d, kind):return f"b/{kind}/2025-04-01/{d}/2025-05-15/2025-05-15/active"
        for kind in ["snf","swing","ltch","ipf","irf"]:
            self.assertEqual(self.price(stay_history=stays("2025-04-17",kind))["referral"],"62")
            self.assertEqual(self.price(admission="2025-04-01",stay_history=stays("2025-04-17",kind))["referral"],"community")
        for kind in ["er","observation"]:
            self.assertEqual(self.price(stay_history=stays("2025-05-01",kind))["referral"],"community")
        self.assertEqual(self.price(stay_history=stays("2025-04-16","acute"))["referral"],"community")
        self.assertEqual(self.price(stay_history="none",occurrences="2025-05-01/61",stay_snapshot="unknown")["referral_basis"],"claim")
        self.assertIsNone(self.price(occurrences="2025-05-01/61,2025-04-20/62")["referral"])
        self.assertIsNone(self.price(stay_snapshot="unknown",occurrences="none")["referral"])
        self.assertIsNone(self.price(admission="2025-04-01",occurrences="2025-05-01/62")["referral"])

    @unittest.skipUnless(os.environ.get("PAYMENT_EVIDENCE_DIR"),"Requires checked CMS sources")
    def test_reconstruction_to_hipps_and_rate_without_lookahead(self):
        held=dict(start="2025-02-01",finish="2025-05-01",processing="2025-06-05",known="2025-06-15",id="cwf-extract")
        claim=dict(period_start="2025-05-01",period_end="2025-05-30",admission="2025-05-01",processing="2025-06-05",
                   claim={"known":"2025-06-02","id":"example"},hh_snapshot=held,stay_snapshot=held,occurrences=[],stay_history=[],
                   hh_history=[dict(key="a",kind="msp-partial",start="2025-02-05",finish="2025-03-02",posted="2025-06-10",
                                    known="2025-06-15",state="active")])
        g=dict(assessment_record="2025-05-01/matched-oasis",bill_type="0329",principal="F33.1",risk="0000000001",
               adls="0/0/2/5/2/0/4",secondary=[])
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/"g.json").write_text(json.dumps(g))
            for processing,expected in [("2025-06-05",("early","1FB11",4)),("2025-06-12",("late","3FB11",2))]:
                claim["processing"]=held["processing"]=processing
                (p/"r.json").write_text(json.dumps(claim))
                cmd=[sys.executable,"scripts/home_health_history.py","--record",str(p/"r.json"),"--group-facts",str(p/"g.json"),
                     "--as-of","2026-12-09","--cache",os.environ["PAYMENT_EVIDENCE_DIR"]]
                data=json.loads(subprocess.check_output(cmd,text=True,cwd=ROOT))
                self.assertEqual((data["history_result"]["timing"],data["group_review"]["classification"]["hipps"],
                                  data["group_review"]["official_group_row"]["lupa_threshold"]),expected)


if __name__=="__main__":
    unittest.main()
