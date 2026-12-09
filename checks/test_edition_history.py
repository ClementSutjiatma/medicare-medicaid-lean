"""Reconstruct values a specified audience could see for the same legal event."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from payment_review import published_editions, read_registry, validate_edition_history


class EditionHistory(unittest.TestCase):
    def setUp(self):
        self.sources = {}
        self.entries = []
        for key, when, value in [("first", "2024-11-12", "1.00"), ("second", "2025-07-02", "1.25")]:
            self.sources[key] = dict(edition=key, url=key, sha256=key,
                                     public_by=dict(date=when), reviewer_by=dict(date="2026-12-09"))
            self.entries.append(dict(source=key, applicable_from="2025-01-01", applicable_until="2025-10-01",
                                     publication_status="original" if key == "first" else "correction",
                                     value=value, unit="USD per treatment"))
        self.entries[1]["supersedes"] = "first"
        self.method = dict(id="test", requirements=[dict(event="service", source="second")],
                           edition_history=[dict(name="base", event="service", entries=self.entries)])

    def inspect(self, as_of, audience="public", service="2025-01-15"):
        return published_editions(self.method, self.sources, dict(service=service), as_of, audience)

    def test_retroactive_replacement_and_separate_reviewer_access(self):
        early = self.inspect("2025-01-15")
        self.assertEqual(early["history"][0]["selected_source"], "first")
        self.assertNotIn("second", json.dumps(early))
        corrected = self.inspect("2025-07-02")["history"][0]
        self.assertEqual(corrected["selected_source"], "second")
        self.assertEqual(corrected["editions"][1]["supersedes"], "first")
        blocked = self.inspect("2025-07-02", audience="reviewer")
        self.assertEqual(blocked["status"], "unresolved")
        self.assertEqual(blocked["history"][0]["editions"], [])
        self.assertEqual(self.inspect("2026-12-09", "reviewer")["history"][0]["selected_source"], "second")
        self.assertEqual(self.inspect("2026-12-09", service="2025-10-01")["status"], "unresolved")

    def test_common_access_date_does_not_establish_precedence(self):
        self.entries[1].pop("supersedes")
        self.assertEqual(self.inspect("2026-12-09", "reviewer")["history"][0]["selected_source"], None)
        self.sources["first"]["reviewer_by"] = None
        visible = self.inspect("2026-12-09", "reviewer")["history"][0]
        self.assertEqual(visible["selected_source"], "second")
        self.assertNotIn("first", json.dumps(visible))

    def test_invalid_and_cyclic_metadata(self):
        validate_edition_history(self.method, self.sources)
        for mutation in [dict(supersedes="absent"), dict(supersedes="second"), dict(applicable_until="2024-12-31")]:
            with self.subTest(mutation=mutation):
                method = deepcopy(self.method)
                method["edition_history"][0]["entries"][0].update(mutation)
                with self.assertRaises(ValueError):
                    validate_edition_history(method, self.sources)

    def test_published_dialysis_amount_and_observed_correction(self):
        sources, methods = read_registry()
        method = methods["medicare-esrd-pps-2025"]
        service = dict(service="2025-02-20")
        for cutoff, expected in [("2025-02-20", "0.4601"), ("2025-07-02", "0.4684")]:
            result = published_editions(method, sources, service, cutoff, "public")["history"][0]
            self.assertEqual(next(x["value"] for x in result["editions"]
                                  if x["source"] == result["selected_source"]), expected)
        self.assertEqual(published_editions(method, sources, service, "2025-07-02", "reviewer")["status"],
                         "unresolved")
