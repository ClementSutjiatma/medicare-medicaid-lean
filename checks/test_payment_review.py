"""Cutoff regression tests. Run with python3 -m unittest discover -s checks."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from payment_review import legacy_inventory, read_registry, select, parse_events, ROOT, FAMILIES


class SourceSelection(unittest.TestCase):
    def setUp(self):
        self.source = {"id": "retro", "edition": "fixture", "role": "fixture", "issuer": "fixture",
                       "url": "fixture", "pinpoint": "fixture", "effective_from": "2017-07-01",
                       "effective_until": None, "reviewed_from": "2017-07-01", "reviewed_until": "2018-01-01",
                       "sha256": "fixture", "public_by": {"date": "2017-10-20", "evidence": "fixture"},
                       "reviewer_by": {"date": "2017-12-01", "evidence": "fixture"}}
        self.method = {"id": "retro-rule", "requirements": [{"event": "service", "source": "retro"}]}

    def run_case(self, cutoff, audience="reviewer", service="2017-07-01"):
        return select(self.method, {"retro": self.source}, {"service": service}, cutoff, audience)

    def test_retroactive_and_later_access(self):
        early = self.run_case("2017-07-01")
        self.assertEqual(early["status"], "unresolved")
        self.assertEqual(early["basis"], [])
        self.assertEqual(self.run_case("2017-11-01", "public")["status"], "sources_selected")
        self.assertEqual(self.run_case("2017-11-01")["status"], "unresolved")
        self.assertEqual(self.run_case("2017-12-01")["status"], "sources_selected")

    def test_no_substitution_for_unknown_access_or_review_window(self):
        self.source["reviewer_by"] = None
        self.assertEqual(self.run_case("2026-12-09")["status"], "unresolved")
        self.source["reviewed_until"] = None
        self.assertEqual(self.run_case("2026-12-09", "public")["status"], "unresolved")

    def test_half_open_and_trigger_specific(self):
        self.assertEqual(self.run_case("2018-01-01", service="2018-01-01")["status"], "unresolved")
        with self.assertRaises(ValueError):
            select(self.method, {"retro": self.source}, {"discharge": "2017-07-01"}, "2017-12-01")
        with self.assertRaises(ValueError):
            parse_events(["service=2017-07-01", "service=2017-08-01"])

    def test_each_required_dependency_must_pass(self):
        prior = copy.deepcopy(self.source)
        prior["id"] = "prior"
        prior["reviewer_by"] = None
        self.method["requirements"].append({"event": "service", "source": "prior"})
        packet = select(self.method, {"retro": self.source, "prior": prior},
                        {"service": "2017-07-01"}, "2017-12-01")
        self.assertEqual(packet["required_sources_without_access_evidence_at_cutoff"], 1)
        self.assertEqual(packet["status"], "unresolved")

    def test_all_case_dependencies_and_families(self):
        sources, methods = read_registry()
        cases = json.loads((ROOT / "checks/payment-cases.json").read_text())
        self.assertEqual(set(cases), set(methods))
        self.assertEqual({f for m in methods.values() for f in m["families"]}, FAMILIES)
        for key, case in cases.items():
            with self.subTest(method=key):
                for inputs in case["examples"].values():
                    self.assertEqual(set(inputs), set(methods[key]["inputs"]))
                result = select(methods[key], sources, case["events"], "2026-12-09")
                self.assertEqual(result["status"], "sources_selected", result)

    def test_legacy_inventory_preserves_unknowns(self):
        rows = legacy_inventory()
        self.assertTrue(rows)
        self.assertTrue(all(row["reviewer_by"] is None and row["effective_from"] is None for row in rows))


class PaymentCommand(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, "scripts/payment_review.py", *args], cwd=ROOT,
                              text=True, capture_output=True)

    def test_withheld_source_suppresses_calculations(self):
        p = self.cli("replay", "qmb-crossover", "--as-of", "2017-10-13")
        self.assertEqual(p.returncode, 3, p.stderr)
        packet = json.loads(p.stdout)
        self.assertNotIn("calculations", packet)
        self.assertEqual(packet["basis"], [])

    @unittest.skipUnless(shutil.which("lake"), "requires the pinned Lean toolchain and lake build")
    def test_replay_registered_models(self):
        _, methods = read_registry()
        for name in methods:
            with self.subTest(method=name):
                p = self.cli("replay", name, "--as-of", "2026-12-09")
                self.assertEqual(p.returncode, 0, p.stderr)
                for case in json.loads(p.stdout)["calculations"]:
                    self.assertTrue(case["lean_output"])

    @unittest.skipUnless(shutil.which("lake"), "requires the pinned Lean toolchain and lake build")
    def test_unknown_fee_keeps_patient_protection(self):
        p = self.cli("crossover", "--as-of", "2026-12-09", "--service", "2017-07-01",
                     "--approved", "12000", "--medicare", "9600", "--coinsurance", "2400")
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)["calculations"][0]["lean_output"]
        self.assertIn("needsMedicaidFee 0", result)
