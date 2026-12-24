import sys
import unittest
from pathlib import Path

BENCHMARK_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCHMARK_DIR))

import report_holdout_200 as report  # noqa: E402


class HoldoutReportTests(unittest.TestCase):
    def test_direct_metrics_count_normalized_exact_matches(self):
        dataset = {
            "V5_001": {"acceptable_en_idioms": "Call a spade a spade"},
            "V5_002": {"acceptable_en_idioms": "Beat around the bush"},
        }
        records = {
            "V5_001": {
                "status": "ok",
                "client_latency_ms": 100.0,
                "parsed": {"en_idiom": "Call a spade a spade!", "en_translation": "x"},
            },
            "V5_002": {
                "status": "ok",
                "client_latency_ms": 300.0,
                "parsed": {"en_idiom": "", "en_translation": "y"},
            },
        }
        metrics = report.direct_metrics(records, dataset)
        self.assertEqual(metrics["ok"], 2)
        self.assertEqual(metrics["exact_match"], 1)
        self.assertEqual(metrics["coverage"], 0.5)
        self.assertEqual(metrics["precision_when_covered"], 1.0)
        self.assertEqual(metrics["latency_mean_ms"], 200.0)

    def test_hybrid_metrics_use_top1_correct_and_coverage(self):
        records = [
            {"status": "ok", "latency_ms": 10, "retrieved_en_top1": "A", "top1_correct": True},
            {"status": "ok", "latency_ms": 30, "retrieved_en_top1": "", "top1_correct": False},
        ]
        metrics = report.hybrid_metrics(records)
        self.assertEqual(metrics["ok"], 2)
        self.assertEqual(metrics["exact_match"], 1)
        self.assertEqual(metrics["coverage"], 0.5)
        self.assertEqual(metrics["precision_when_covered"], 1.0)
        self.assertEqual(metrics["latency_mean_ms"], 20.0)


if __name__ == "__main__":
    unittest.main()
