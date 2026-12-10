import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from rule_history import history, load_series


class TestRuleHistory(unittest.TestCase):
    service = "2025-01-15"

    def test_prepublication_has_no_edition_identifiers_or_factors(self):
        result = history(self.service, "2024-07-30", "public")
        self.assertEqual(result["status"], "no_visible_edition")
        self.assertEqual(result["editions"], [])
        self.assertIsNone(result["final_factor_for_service_usd_per_rvu"])
        self.assertNotIn("323", json.dumps(result))
        self.assertNotIn("CMS-1807", json.dumps(result))

    def test_proposal_never_promotes_its_target_to_an_effective_date(self):
        for cutoff in ("2024-07-31", "2024-12-08"):
            result = history(self.service, cutoff, "public")
            self.assertEqual(result["status"], "proposal_only")
            self.assertIsNone(result["final_factor_for_service_usd_per_rvu"])
            proposed, = result["editions"]
            self.assertIsNone(proposed["effective_from"])
            self.assertEqual(proposed["target_from"], "2025-01-01")
            self.assertEqual(proposed["factor_usd_per_rvu"], "32.3562")
            for future_value in ("32.3465", "CMS-1807-F", "2026-12-09", "final_minus_proposed", "sha256"):
                self.assertNotIn(future_value, json.dumps(result))

    def test_published_future_effective_final_for_service(self):
        result = history(self.service, "2024-12-09", "public")
        final = result["editions"][1]
        self.assertEqual(final["legal_status"], "published_future_effective")
        self.assertEqual(final["effective_from"], "2025-01-01")
        self.assertEqual(result["final_factor_for_service_usd_per_rvu"], "32.3465")
        self.assertEqual(result["final_minus_proposed_usd_per_rvu"], "-0.0097")
        self.assertNotIn("sha256", json.dumps(result))
        self.assertEqual(history(self.service, "2025-01-01", "public")["editions"][1]["legal_status"],
                         "final_rule")

    def test_both_cutoffs_limit_public_and_reviewer_outputs(self):
        for as_of, review_cutoff in (("2026-12-09", "2024-08-01"), ("2024-08-01", "2026-12-09")):
            self.assertEqual(history(self.service, as_of, "public", review_cutoff)["status"], "proposal_only")
            self.assertEqual(history(self.service, as_of, "reviewer", review_cutoff)["editions"], [])
        self.assertEqual(history(self.service, "2026-12-08")["editions"], [])
        current = history(self.service, "2026-12-09")
        self.assertEqual(len(current["editions"]), 2)
        for row in current["editions"]:
            self.assertEqual(row["reviewer_by"]["date"], "2026-12-09")
            self.assertEqual(len(row["verified_bytes"]["sha256"]), 64)

    def test_reviewed_service_window_and_canonical_final(self):
        for day in ("2024-12-31", "2025-02-01"):
            self.assertEqual(history(day, "2026-12-09")["status"], "service_outside_reviewed_window")
        for day in ("2025-01-01", "2025-01-31"):
            self.assertEqual(history(day, "2026-12-09")["status"], "final_rule_for_service_date")
        final = load_series()["final"]
        self.assertEqual(final["id"], "mpfs-2025-final")
        self.assertTrue(final["url"].endswith("/2024-25382.pdf"))


if __name__ == "__main__":
    unittest.main()
