"""Check which effective-year and evidence editions govern separate collection and travel."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from payment_review import read_registry, select


class CollectionSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources, cls.methods = read_registry()

    def test_boundary_selects_only_matching_manual_and_regulation(self):
        for method in ("medicare-clfs-specimen-collection", "medicare-clfs-specimen-travel"):
            for day in ("2024-12-31", "2025-01-01"):
                with self.subTest(method=method, day=day):
                    review = select(self.methods[method], self.sources, {"service": day}, "2026-12-09")
                    expected = {"clfs-collection-1395l-h3",
                                "clfs-collection-414523-" + day[:4],
                                "clfs-special-iom16-" + day[:4]}
                    if method == "medicare-clfs-specimen-collection":
                        expected.add("clfs-collection-1395m1-b5")
                    self.assertEqual(review["status"], "sources_selected")
                    self.assertEqual({entry["id"] for entry in review["basis"]}, expected)

    def test_manual_effect_does_not_substitute_for_reviewer_access(self):
        retro = select(self.methods["medicare-clfs-specimen-travel"], self.sources,
                       {"service": "2025-01-01"}, "2025-03-25")
        self.assertEqual(retro["status"], "unresolved")
        self.assertFalse(retro["basis"])

    def test_2026_has_no_rate_in_either_series(self):
        result = select(self.methods["medicare-clfs-specimen-travel"], self.sources,
                        {"service": "2026-01-01"}, "2026-12-09")
        self.assertNotEqual(result["status"], "sources_selected")
        self.assertEqual(result["unresolved_release_series"], 2)


if __name__ == "__main__":
    unittest.main()
