import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

BENCHMARK_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCHMARK_DIR))

import run_cli_baselines as runner  # noqa: E402


ITEMS = [
    {"id": "BM01", "vi_idiom": "Không thầy đố mày làm nên", "topic": "thay_tro_hoc_tap"},
    {"id": "BM02", "vi_idiom": "Tiên học lễ, hậu học văn", "topic": "thay_tro_hoc_tap"},
]

OUTPUT = [
    {
        "id": "BM01",
        "vi_idiom": "Không thầy đố mày làm nên",
        "has_en_idiom": False,
        "en_idiom": "",
        "en_translation": "Without a teacher, you cannot succeed.",
        "vi_meaning": "Đề cao vai trò của người thầy.",
        "literal_warning": "Không dịch đố mày theo nghĩa đen.",
    },
    {
        "id": "BM02",
        "vi_idiom": "Tiên học lễ, hậu học văn",
        "has_en_idiom": False,
        "en_idiom": "",
        "en_translation": "Learn manners before academic knowledge.",
        "vi_meaning": "Học đạo đức trước kiến thức.",
        "literal_warning": "",
    },
]


class CliBaselineTests(unittest.TestCase):
    def test_schema_and_validation_preserve_ids_and_order(self):
        schema = runner.build_batch_schema(2)
        self.assertEqual(schema["type"], "object")
        items_schema = schema["properties"]["items"]
        self.assertEqual(items_schema["minItems"], 2)
        self.assertEqual(items_schema["maxItems"], 2)
        parsed = runner.validate_batch_output({"items": list(reversed(OUTPUT))}, ITEMS)
        self.assertEqual([item["id"] for item in parsed], ["BM01", "BM02"])

    def test_parse_agy_structured_output_and_usage(self):
        envelope = {
            "conversation_id": "conv-test",
            "status": "SUCCESS",
            "response": json.dumps(OUTPUT, ensure_ascii=False),
            "structured_output": {"items": OUTPUT},
            "usage": {"input_tokens": 100, "output_tokens": 40, "total_tokens": 140},
        }
        raw, usage, conversation_id = runner.parse_agy_envelope(json.dumps(envelope))
        self.assertEqual(raw, {"items": OUTPUT})
        self.assertIsNotNone(usage)
        assert usage is not None
        self.assertEqual(usage["total_tokens"], 140)
        self.assertEqual(conversation_id, "conv-test")

    @mock.patch.object(runner.shutil, "which", return_value="/opt/homebrew/bin/codex")
    @mock.patch.object(runner, "_run_subprocess")
    def test_codex_batch_reads_output_file(self, run_subprocess, _which):
        def fake_run(args, **kwargs):
            output_path = Path(args[args.index("--output-last-message") + 1])
            output_path.write_text(
                json.dumps({"items": OUTPUT}, ensure_ascii=False), encoding="utf-8"
            )
            return subprocess.CompletedProcess(
                args=args,
                returncode=0,
                stdout="",
                stderr="tokens used\n12,345\n",
            )

        run_subprocess.side_effect = fake_run
        parsed, elapsed, usage, meta = runner.run_codex_batch(
            ITEMS,
            {"CODEX_CLI_MODEL": "gpt-test", "CODEX_CLI_REASONING_EFFORT": "low"},
            30,
        )
        self.assertEqual([item["id"] for item in parsed], ["BM01", "BM02"])
        self.assertGreaterEqual(elapsed, 0)
        self.assertIsNotNone(usage)
        assert usage is not None
        self.assertEqual(usage["total_tokens"], 12345)
        self.assertEqual(meta["model"], "gpt-test")
        self.assertEqual(run_subprocess.call_args.kwargs["input_text"].count("BM01"), 1)

    @mock.patch.object(runner.shutil, "which", return_value="/Users/test/.local/bin/agy")
    @mock.patch.object(runner, "_run_subprocess")
    def test_agy_batch_parses_json_envelope(self, run_subprocess, _which):
        envelope = {
            "conversation_id": "conv-test",
            "status": "SUCCESS",
            "structured_output": {"items": OUTPUT},
            "usage": {"total_tokens": 456},
        }
        run_subprocess.return_value = subprocess.CompletedProcess(
            args=["agy"], returncode=0, stdout=json.dumps(envelope), stderr=""
        )
        parsed, elapsed, usage, meta = runner.run_agy_batch(
            ITEMS,
            {"AGY_CLI_MODEL": "gemini-test", "AGY_CLI_EFFORT": "medium"},
            30,
        )
        self.assertEqual([item["id"] for item in parsed], ["BM01", "BM02"])
        self.assertGreaterEqual(elapsed, 0)
        self.assertIsNotNone(usage)
        assert usage is not None
        self.assertEqual(usage["total_tokens"], 456)
        self.assertEqual(meta["conversation_id"], "conv-test")

    def test_make_records_amortizes_batch_latency(self):
        records = runner.make_records(
            "agy_cli",
            ITEMS,
            OUTPUT,
            batch_latency_ms=2000.0,
            usage={"total_tokens": 300},
            meta={"model": "gemini-test", "reasoning_effort": "high"},
            batch_number=1,
        )
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["client_latency_ms"], 1000.0)
        self.assertEqual(records[0]["batch_latency_ms"], 2000.0)
        self.assertEqual(records[0]["parsed"]["id"], "BM01")


if __name__ == "__main__":
    unittest.main()
