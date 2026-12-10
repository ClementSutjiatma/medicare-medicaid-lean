"""Dated FY2025 IRF assessment-to-pricing verification."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import inpatient_rehab as irf


class IRFAssessmentLink(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "assessment.json"
        self.cache = Path(os.environ.get("PAYMENT_EVIDENCE_DIR", ROOT.parent / "payment-evidence"))
        self.sources, self.methods = irf.read_registry()
        self.identity = dict(claim_id="sample-claim", ccn="013025", admission="2025-01-05",
                             discharge="2025-01-15", submitted_hipps="A0101")
        self.inputs = dict(processing="2025-02-12", scope="part-a-primary-final", response="accepted",
                           repository_hipps="A0101", transmission="2025-02-12", waiver="none",
                           facts_record="2025-02-12/assessment-repository-response")

    def write_record(self, identity=None, **updates):
        envelope = self.identity | (identity or {}) | {"inputs": self.inputs | updates}
        self.path.write_text(json.dumps(envelope))

    def call(self, *extra):
        argv = ["inpatient_rehab.py","--cache",str(self.cache),"--as-of","2026-12-09","--ccn","013025",
                "--admission","2025-01-05","--discharge","2025-01-15","--facts-record","2025-01-15/sample-claim",
                "--cmg","0101","--tier","none","--disposition","home","--ordinary-facts","yes",
                "--interruption","none","--assessment-record",str(self.path),*extra]
        out = io.StringIO()
        with patch.object(sys,"argv",argv), contextlib.redirect_stdout(out):
            code = irf.main()
        return code, json.loads(out.getvalue())

    def require_rate_files(self):
        if not all((self.cache / self.sources[k]["sha256"]).is_file() for k in (irf.CMG[0],irf.PSF[0],irf.WAGE)):
            self.skipTest("requires three hash-verified FY2025 IRF payment releases")

    def test_accepted_encounter_uses_original_price(self):
        self.require_rate_files()
        self.write_record()
        code, packet = self.call()
        self.assertEqual((code,packet["calculation_status"]), (0,"conditional_component"))
        self.assertIn("gross prospective component cents 1269364.",packet["calculations"][0]["lean_output"])
        self.assertEqual(packet["source_rows"][0]["tier"],"none")
        self.assertIn("irf-pai-hipps-positions",[s["id"] for s in packet["basis"]])
        self.assertEqual(len(packet["assessment_reviews"]),1)
        self.assertEqual(packet["assessment_reviews"][0]["claim_identity"],self.identity)

    def test_changed_hipps_reprices_same_single_record_snapshot(self):
        self.require_rate_files()
        self.write_record(repository_hipps="B0101")
        read_text = Path.read_text
        reads = []
        def observe(path, *args, **kwargs):
            value = read_text(path, *args, **kwargs)
            if path == self.path:
                reads.append(path)
                self.write_record(repository_hipps="C0101")
            return value
        with patch.object(Path,"read_text",observe):
            code,packet = self.call()
        self.assertEqual((code,reads),(0,[self.path]))
        reviews=[json.loads(p["calculations"][0]["lean_output"]) for p in packet["assessment_reviews"]]
        self.assertEqual([r["status"] for r in reviews], ["reprice_selected_hipps","assessment_supported"])
        self.assertEqual((packet["source_rows"][0]["tier"],reviews[-1]["pricing_hipps"]), ("1","B0101"))
        self.assertIn("gross prospective component cents 1680698.",packet["calculations"][0]["lean_output"])

    def test_missing_response_withholds_payment(self):
        self.write_record(response="missing",transmission="none",repository_hipps="none")
        with patch.object(irf,"official_facts",side_effect=AssertionError("attempted premature pricing")):
            code,packet=self.call()
        self.assertEqual((code,packet["calculation_status"]),(3,"assessment_unresolved"))
        self.assertNotIn("calculations",packet)
        self.assertNotIn("source_rows",packet)

    def test_identity_and_collision(self):
        for field,replacement in [("claim_id","other-claim"),("ccn","013026"),("admission","2025-01-04"),
                                  ("discharge","2025-01-16"),("submitted_hipps","B0101")]:
            with self.subTest(field=field):
                self.write_record({field:replacement})
                with self.assertRaisesRegex(ValueError,"does not match"):
                    self.call()
        self.write_record()
        missing=json.loads(self.path.read_text())
        del missing["claim_id"]
        self.path.write_text(json.dumps(missing))
        with self.assertRaisesRegex(ValueError,"matching identifiers"):
            self.call()

    def test_mapping_must_be_visible_and_applicable_before_reading_claim(self):
        key="irf-pai-hipps-positions"
        for update in [{"public_by":None},{"reviewed_until":"2025-01-15"}]:
            with self.subTest(update=update):
                sources=self.sources | {key:self.sources[key] | update}
                with patch.object(irf,"read_registry",return_value=(sources,self.methods)):
                    code,packet=self.call("--audience","public")
                self.assertEqual((code,packet["status"]),(3,"unresolved"))
                self.assertNotIn("calculations",packet)
                self.assertNotIn("assessment_reviews",packet)
                self.assertNotIn(key,[s["id"] for s in packet["basis"]])


if __name__ == "__main__":
    unittest.main()
