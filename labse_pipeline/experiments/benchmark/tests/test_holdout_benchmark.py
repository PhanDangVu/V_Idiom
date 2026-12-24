import sys
import unittest
from pathlib import Path

BENCHMARK_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCHMARK_DIR))

import run_holdout_benchmark as holdout  # noqa: E402


class HoldoutBenchmarkTests(unittest.TestCase):
    def test_make_folds_is_deterministic_complete_and_disjoint(self):
        folds_a = holdout.make_folds(200, n_folds=5, seed=42)
        folds_b = holdout.make_folds(200, n_folds=5, seed=42)
        self.assertEqual(folds_a, folds_b)
        self.assertEqual([len(fold) for fold in folds_a], [40] * 5)
        flattened = [idx for fold in folds_a for idx in fold]
        self.assertEqual(sorted(flattened), list(range(200)))
        self.assertEqual(len(flattened), len(set(flattened)))

    def test_filter_records_removes_only_heldout_vietnamese_records(self):
        records = [
            {"row_id": 1, "lang": "vi", "idiom": "VI 1"},
            {"row_id": 1, "lang": "en", "idiom": "EN 1"},
            {"row_id": 2, "lang": "vi", "idiom": "VI 2"},
            {"row_id": 2, "lang": "en", "idiom": "EN 2"},
        ]
        filtered = holdout.filter_records_for_fold(records, {1})
        self.assertEqual(
            [(r["row_id"], r["lang"]) for r in filtered],
            [(1, "en"), (2, "vi"), (2, "en")],
        )

    def test_rank_reference_uses_only_accepted_english_candidates(self):
        result = {
            "exact_synonyms": [
                {"lang": "vi", "idiom": "Câu Việt"},
                {"lang": "en", "idiom": "Wrong answer"},
            ],
            "near_synonyms": [
                {"lang": "en", "idiom": "Call a spade a spade"},
            ],
            "top_candidates": [
                {"lang": "en", "idiom": "Call a spade a spade"},
            ],
        }
        ranked = holdout.rank_reference_en(result, "Call a spade a spade")
        self.assertEqual(ranked["rank"], 2)
        self.assertEqual(ranked["tier"], "near")
        self.assertEqual(ranked["top1"], "Wrong answer")

    def test_rank_reference_abstains_when_no_accepted_english_candidate(self):
        result = {
            "exact_synonyms": [],
            "near_synonyms": [],
            "top_candidates": [{"lang": "en", "idiom": "Reference answer"}],
        }
        ranked = holdout.rank_reference_en(result, "Reference answer")
        self.assertIsNone(ranked["rank"])
        self.assertEqual(ranked["tier"], "abstain")
        self.assertEqual(ranked["top1"], "")


if __name__ == "__main__":
    unittest.main()
