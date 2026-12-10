"""Test state formulas, evidence cutoffs and the published alternate Oklahoma percentages."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from xml.etree import ElementTree
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import corroboration, read_registry, select

OK = "ok-qmb-part-b-crossover"
OLD = "ok-qmb-dialysis-2016"
TN = "tn-qmb-professional-2015"
KY = "ky-qmb-part-b-crossover"
NC = "nc-qmb-part-b-crossover"
OR = "or-qmb-part-b-crossover"


class Sources(unittest.TestCase):
    def test_oklahoma_supersession_and_access(self):
        sources, methods = read_registry()
        prior = sources["ok-spa-16-13-crossover"]
        later = sources["ok-spa-19-0002-crossover"]
        self.assertEqual((prior["effective_until"], later["effective_from"], later["submitted_on"], later["approved_on"]),
                         ("2019-04-01", "2019-04-01", "2019-05-01", "2019-07-16"))
        self.assertEqual(select(methods[OLD], sources, {"service": "2016-01-12"}, "2016-04-20")["status"], "unresolved")
        self.assertEqual(corroboration(methods[OK], sources, "2026-12-08", "reviewer")["available_validation_sources"], [])
        checked = corroboration(methods[OK], sources, "2026-12-09", "reviewer")
        index = {r["id"]: r for r in checked["available_validation_sources"]}
        history = index["macpac-2025-ok-physician-crossover"]["reported_history"]
        self.assertEqual((history["older_source"], history["superseding_source"]), (prior["id"], later["id"]))
        self.assertIsNone(index["ok-march-2019-crossover-notice"]["reported_history"]["first_implemented_on"])

    def test_compendium_physician_row_against_original_xlsx(self):
        src, _ = read_registry()
        edition = src["macpac-2025-ok-physician-crossover"]
        cache = Path(os.environ.get("PAYMENT_EVIDENCE_CACHE", ROOT.parent / "payment-evidence"))
        body = cache / edition["sha256"]
        if not body.is_file():
            self.skipTest("requires verified MACPAC compendium cache")
        self.assertEqual(hashlib.sha256(body.read_bytes()).hexdigest(), edition["sha256"])
        with ZipFile(body) as book:
            texts = ["".join(e.itertext()) for e in ElementTree.fromstring(book.read("xl/sharedStrings.xml"))]
            tree = ElementTree.fromstring(book.read("xl/worksheets/sheet7.xml"))
            cells = {c.get("r"): texts[int(c.find("{*}v").text)] for c in tree.findall(".//{*}c")
                     if c.get("t") == "s" and c.get("r") in {"A39", "B39", "C39"}}
        self.assertEqual(cells["A39"], "Oklahoma")
        self.assertIn("OK-16-13.pdf", cells["B39"])
        self.assertIn("75%", cells["C39"])
        self.assertIn("25%", cells["C39"])
        self.assertNotIn("OK-19-0002", cells["B39"])

    def test_nc_plan_has_unresolved_cross_reference(self):
        src, _ = read_registry()
        edition = src["nc-spa-01-22-crossover"]
        self.assertEqual((edition["effective_from"], edition["approved_on"]), ("2001-10-01", "2002-03-21"))
        self.assertEqual(edition["reported_history"]["page"], 1134)
        self.assertIsNone(edition["reported_history"]["item_number"])


@unittest.skipUnless(shutil.which("lake"), "requires the pinned Lean toolchain")
class Payments(unittest.TestCase):
    def calc(self, method, label, **overrides):
        case = json.loads((ROOT / "checks/payment-cases.json").read_text())[method]
        args = [sys.executable, "scripts/payment_review.py", "calculate", method,
                "--event", "service=" + case["events"]["service"], "--as-of", "2026-12-09"]
        for key, value in (case["examples"][label] | overrides).items():
            args += ["--input", f"{key}={value}"]
        out = subprocess.run(args, cwd=ROOT, check=True, text=True, capture_output=True)
        return json.loads(json.loads(out.stdout)["calculations"][0]["lean_output"])

    def test_oklahoma_rate_change_floor_and_fractional_component(self):
        self.assertEqual(self.calc(OLD, "twenty dollar coinsurance")["medicaid_cents"], 500)
        self.assertEqual(self.calc(OLD, "state floor binds")["medicaid_cents"], 1200)
        self.assertEqual(self.calc(OLD, "state floor binds", medicaid_fee=11000)["status"], "unresolved")
        self.assertEqual(self.calc(OK, "dialysis after successor")["medicaid_cents"], 925)
        self.assertEqual(self.calc(OK, "eligible IHS clinic")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(OK, "dialysis after successor", medicare_allowed=10001, coinsurance=2001)["status"], "unresolved")

    def test_kentucky_categories_oregon_deductible_and_nc_open_item(self):
        self.assertEqual(self.calc(KY, "outside all thirteen categories")["medicaid_cents"], 2000)
        self.assertEqual(self.calc(KY, "capped transportation at ceiling")["medicaid_cents"], 0)
        self.assertEqual(self.calc(NC, "Medicare-only unresolved")["status"], "unresolved")
        self.assertEqual(self.calc(OR, "fully deductible Medicare-only service")["protected_unpaid_cost_sharing_cents"], 4900)
        self.assertEqual(self.calc(OR, "ordinary physician", service_class="verified-medicare-only", medicaid_fee="unknown")["status"], "unresolved")

    def test_tennessee_prior_payer_and_unit_caps(self):
        name = "professional second ceiling and third-party cash"
        self.assertEqual(self.calc(TN, name)["medicaid_cents"], 400)
        self.assertEqual(self.calc(TN, name, medicare_cash=7800)["provider_cash_cents"], 8300)
        self.assertEqual(self.calc(TN, "full-benefit pharmacy", other_insurer_cash=200)["medicaid_cents"], 1800)
        self.assertEqual(self.calc(TN, name, facts_record="2026-12-10/future")["status"], "unresolved")
