"""Unit screens run offline. Set both cache variables for pinned-source regressions."""
from datetime import date
from hashlib import sha256
import os
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from statutory_amendment_screen import (checked_law, compare_subdivisions, direct_mapping, law_id,
                                       run, scope_targets, selector, review_receipt, method_access)


class AmendmentScreenTests(unittest.TestCase):
    def test_direct_mapping_rejects_indirect_and_conflicting_hrefs(self):
        make = ET.fromstring
        self.assertIsNone(direct_mapping(make('<section><p><editorialNote role="uscRef">[42 U.S.C. 1395]</editorialNote></p></section>'))[0])
        target, _, status = direct_mapping(make('<section><editorialNote role="uscRef">[42 U.S.C.1396r–4]</editorialNote></section>'))
        self.assertEqual((target,status),("/us/usc/t42/s1396r-4","direct_print_only"))
        conflict = make('<section><editorialNote role="uscRef">[42 U.S.C. <ref href="/us/usc/t42/s1395cc">1395cc</ref>– 7]</editorialNote></section>')
        self.assertEqual(direct_mapping(conflict)[2], "printed_citation_and_href_disagree")

    def test_subdivision_comparisons_preserve_ambiguity(self):
        self.assertEqual(selector("2026—Subsec. (g)(1)(A). Pub. L."), ("(g)(1)(A)", "Subsec. (g)(1)(A)."))
        self.assertEqual(selector("Subsec. (a)(3), (4). Pub. L."), (None,"Subsec. (a)(3), (4)."))
        self.assertEqual(scope_targets("SSA § 1923", "§1923(g) limits and (j) reports; §1902(a) coverage."), ["(g)"])
        links = [dict(method=k, literal_scope_targets=t, node_pins=[]) for k,t in
                 [("hospital",["(g)"]),("allotment",["(f)"]),("unknown",[]),("exempt",["(g)(1)"])]]
        self.assertEqual(compare_subdivisions("(g)(1)",links), {
            "ancestor_or_descendant":["hospital"],"different_from_literal_targets":["allotment"],
            "section_only":["unknown"], "same_subdivision":["exempt"]})
        self.assertEqual(law_id("/us/pl/119/75/s6106/b"),"/us/pl/119/75")
        self.assertIsNone(law_id("/us/bill/119/hr/123"))

    def test_future_and_mismatched_method_index_do_not_cross_the_cutoff(self):
        receipt = review_receipt()
        today = date.today().isoformat()
        self.assertEqual(method_access(receipt, today, "reviewer"), "matched_dated_project_snapshot")
        self.assertEqual(method_access(receipt, "1950-01-01", "reviewer"), "project_snapshot_unavailable_at_cutoff")
        self.assertEqual(method_access(receipt, today, "public"), "project_snapshot_unavailable_at_cutoff")
        stale = dict(receipt, files_sha256={})
        self.assertEqual(method_access(stale, today, "reviewer"), "project_snapshot_differs_from_worktree")
        self.assertEqual(scope_targets("SSA § 1902","Subsections (a)(90) and (yy) govern relocation."),
                         ["(a)(90)", "(yy)"])

    def test_cutoffs_precede_cache_reads_and_dates_are_validated(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp)
            for audience in ("public","reviewer"):
                report = run(empty,empty,"2026-02-03","2026-11-10","2026-12-08",audience)
                self.assertEqual(report["status"], "unresolved_at_cutoff")
                self.assertNotIn("records",report)
            with self.assertRaises(ValueError):
                run(empty,empty,"2026-02-04","2026-02-03","2026-12-09")
            self.assertEqual(checked_law({"reviewer_by":"2026-12-10"},empty,"2026-12-09","reviewer"),
                             "original_unavailable_at_cutoff")
            original = {"reviewer_by":"2026-12-09","reference":"/us/pl/119/75",
                        "pdf":{"sha256":"a"*64}, "metadata":{"sha256":"b"*64}}
            self.assertEqual(checked_law(original,empty,"2026-12-09","reviewer"), "original_missing_from_cache")
            (empty/("a"*64)).write_bytes(b"incorrect")
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                checked_law(original,empty,"2026-12-09","reviewer")


@unittest.skipUnless(os.environ.get("FEDERAL_CORPUS_CACHE") and os.environ.get("PUBLIC_LAW_CACHE"),
                     "Set FEDERAL_CORPUS_CACHE and PUBLIC_LAW_CACHE for the pinned-source run.")
class AmendmentScreenSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = run(Path(os.environ["FEDERAL_CORPUS_CACHE"]),Path(os.environ["PUBLIC_LAW_CACHE"]),
                         "2026-02-03","2026-11-10",max(date.today().isoformat(),"2026-12-09"))

    def rows(self, target, kind="amendment"):
        return [r for r in self.report["records"] if r["kind"] == kind and
                any(ref["target"] == target for ref in r["references"])]

    def test_inventory_missing_refs_and_full_law_identity(self):
        r = self.report
        self.assertEqual((len(r["code_sections"]),len(r["ssa_crosswalk"])), (200,180))
        self.assertEqual({m["ssa_section"] for m in r["ssa_crosswalk"] if not m["joined_to_unique_code_section"]},
                         {"SSA § 1845","SSA § 1866G"})
        self.assertTrue(any(not m["explicit_ssa_sections"] for m in r["methods"].values()))
        self.assertTrue(any(not s["ssa_mapping_candidates"] for s in r["code_sections"]))
        self.assertTrue(any(row["reason"]=="no_linked_law_in_record" for row in r["unresolved_records"]))
        self.assertEqual(r["law_originals"]["/us/pl/119/75"]["law_date_in_catalog"],"2026-02-03")
        self.assertEqual(r["law_originals"]["/us/pl/119/140"]["law_date_in_catalog"],"2026-11-10")
        for row in r["records"]:
            self.assertEqual(sha256(row["text"].encode()).hexdigest(),row["text_sha256"])
            self.assertTrue(row["locator"])

    def test_dsh_amendments_within_one_omnibus_remain_distinct(self):
        [hospital] = self.rows("/us/pl/119/75/s6106/a/1/A/i")
        [allotment] = self.rows("/us/pl/119/75/s6105/a")
        self.assertEqual(hospital["ssa_section"],"SSA § 1923")
        self.assertEqual(hospital["parsed_subdivision"],"(g)(1)(A)")
        self.assertIn("medicaid-dsh-post-caa-limit",hospital["subdivision_comparisons"]["ancestor_or_descendant"])
        self.assertIn("medicaid-dsh-post-caa-limit",allotment["subdivision_comparisons"]["different_from_literal_targets"])
        [timing] = self.rows("/us/pl/119/75/dJ/tI/s6106/b","effectiveDateOfAmendment")
        self.assertIn("October 1, 2022",timing["text"])
        self.assertIn("State option",timing["text"])
        self.assertNotIn("subdivision_comparisons",timing)

    def test_old_edition_and_missing_original_are_separate_limits(self):
        cache = Path(os.environ["FEDERAL_CORPUS_CACHE"])
        old = run(cache,Path(os.environ["PUBLIC_LAW_CACHE"]),"2026-11-10","2026-11-10",
                  "2026-12-09","public","119-118")
        self.assertTrue(old["enactment_window_extends_beyond_code_release"])
        self.assertIsNone(old["methods"])
        self.assertEqual(old["project_method_snapshot"]["status"],"project_snapshot_unavailable_at_cutoff")
        self.assertNotIn("/us/pl/119/140",old["law_originals"])
        with tempfile.TemporaryDirectory() as tmp:
            missing = run(cache,Path(tmp),"2026-11-10","2026-11-10","2026-12-09")
        self.assertFalse(missing["records"])
        self.assertTrue(any(r.get("reference")=="/us/pl/119/140" and r["reason"]=="original_missing_from_cache"
                            for r in missing["unresolved_records"]))

    def test_wheelchair_and_future_residency_are_review_candidates(self):
        [wheelchair] = self.rows("/us/pl/119/140")
        self.assertEqual(wheelchair["ssa_section"],"SSA § 1834")
        self.assertEqual(wheelchair["current_edition_body"]["identifier"],"/us/usc/t42/s1395m/a/24")
        self.assertIn("January 1, 2028",wheelchair["current_edition_body"]["snippet"])
        self.assertIn("medicare-wheelchair-material-cy2028",wheelchair["subdivision_comparisons"]["same_subdivision"])
        [military] = self.rows("/us/pl/119/75/s6103/a/1")
        self.assertEqual(military["parsed_subdivision"],"(a)(90)")
        self.assertIn("January 1, 2030",military["current_edition_body"]["snippet"])
        self.assertIn("medicaid-military-hcbs-relocation-2030", military["subdivision_comparisons"]["same_subdivision"])
        self.assertIn("qmb-crossover",military["subdivision_comparisons"]["different_from_literal_targets"])
        self.assertEqual(self.report["service_applicability"],"unassessed")


if __name__ == "__main__":
    unittest.main()
