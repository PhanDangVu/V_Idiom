import csv
import http.server
import json
import socketserver
import sys
import tempfile
import threading
import unittest
from pathlib import Path

BENCHMARK_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCHMARK_DIR))

import benchmark_cli as cli  # noqa: E402


class _MockAPIHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        return

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        body = json.loads(raw) if raw else {}

        if self.path == "/api/pipeline/full-flow":
            idiom = body.get("idiom", "")
            model_choice = body.get("model_choice", "labse")
            # Gia lap 1 cau co hard_onto_match, 1 cau abstain, va top_candidates co cau tieng Viet o vi tri dau
            if "Giật đầu cá" in idiom:
                exact_list = [
                    {"lang": "vi", "idiom": "Giật gấu vá vai", "s_hybrid": 1.0, "s_onto": 1.0, "hard_onto_match": True, "status": "ĐỒNG_NGHĨA_TUYỆT_ĐỐI", "frame_name": "F_110"},
                    {"lang": "en", "idiom": "Rob Peter to pay Paul", "s_hybrid": 1.0, "s_onto": 1.0, "hard_onto_match": True, "status": "ĐỒNG_NGHĨA_TUYỆT_ĐỐI", "frame_name": "F_110"},
                ]
                near_list = []
            else:
                exact_list = []
                near_list = []

            resp = {
                "ok": True,
                "active_model": "BAAI/bge-m3" if "bge" in model_choice else "sentence-transformers/LaBSE",
                "timing": {"llm_ms": 120.5, "labse_ontology_ms": 18.2, "total_ms": 138.7},
                "llm_step": {
                    "source": "LLM",
                    "model": "mock-groq-model",
                    "thanh_ngu_vn": idiom,
                    "thanh_ngu_en_goi_y": "LLM Suggested Idiom",
                    "boi_canh": "BC_Test",
                    "hanh_dong": "HD_Test",
                    "ket_qua": "",
                    "muc_dich": "",
                    "giai_thich_vn": "Nghia bong thu nghiem",
                    "giai_thich_en": "Mock figurative gloss",
                },
                "hybrid_step": {
                    "frame_status": "KHUNG_MỚI",
                    "matched_frame_name": "",
                    "query_frame": {"bc": "BC_Test", "hd": "HD_Test", "kq": "", "md": ""},
                    "exact_synonyms": exact_list,
                    "near_synonyms": near_list,
                    "filtered_false_positives": [
                        {"lang": "en", "idiom": "False Frame Idiom", "s_hybrid": 0.81, "s_onto": 0.85, "s_gloss_pure": 0.42, "hard_onto_match": False, "status": "LOẠI_BỎ_TRÙNG_KHUNG_GIẢ"}
                    ],
                    "top_candidates": [
                        {"lang": "vi", "idiom": "Rejected VI Candidate", "s_hybrid": 0.55, "status": "KHÔNG_ĐỒNG_NGHĨA"}
                    ],
                },
            }
            payload = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        self.send_response(404)
        self.end_headers()


class BenchmarkOfflineTests(unittest.TestCase):
    def test_dataset_valid_and_zero_overlap_with_repo(self):
        res = cli.validate_benchmark_dataset(
            dataset_path=cli.DEFAULT_DATASET,
            repo_root=cli.REPO_ROOT,
            expected_count=50,
        )
        self.assertTrue(res["ok"], f"Validation failed: {res['errors']}")
        self.assertEqual(res["total_rows"], 50)
        self.assertEqual(res["overlaps"], [])
        self.assertGreaterEqual(res["existing_repo_unique_vi"], 300)
        self.assertEqual(len(res["topic_counts"]), 5)
        for topic, cnt in res["topic_counts"].items():
            self.assertEqual(cnt, 10, f"Topic {topic} has {cnt} != 10")

    def test_prepare_prompts_do_not_leak_reference_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            prompts_dir = Path(tmp) / "prompts"
            rc = cli.main([
                "prepare",
                "--dataset", str(cli.DEFAULT_DATASET),
                "--prompts-dir", str(prompts_dir),
                "--batch-size", "10",
            ])
            self.assertEqual(rc, 0)
            batch_files = sorted(prompts_dir.glob("chatgpt_prompt_batch_*.txt"))
            self.assertEqual(len(batch_files), 5)
            full_text = "\n".join(p.read_text(encoding="utf-8") for p in batch_files)
            # Dam bao khong lo dap an tham chieu vao prompt ChatGPT
            self.assertNotIn("Rob Peter to pay Paul", full_text)
            self.assertNotIn("acceptable_en_idioms", full_text)
            self.assertNotIn("reference_gloss_en", full_text)
            self.assertIn("BM01", full_text)
            self.assertIn("BM50", full_text)

    def test_mock_pipeline_run_separates_kb_retrieval_from_llm_suggestion_and_resumes(self):
        with socketserver.TCPServer(("127.0.0.1", 0), _MockAPIHandler) as httpd:
            port = httpd.server_address[1]
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_path = Path(tmp)
                    # Tao tap 2 cau gom BM01 (abstain) va BM44 (Giật đầu cá -> hard_onto_match EN)
                    all_rows = cli.load_dataset(cli.DEFAULT_DATASET)
                    subset = [r for r in all_rows if r["id"] in ("BM01", "BM44")]
                    sub_csv = tmp_path / "sub.csv"
                    with open(sub_csv, "w", encoding="utf-8", newline="") as f:
                        w = csv.DictWriter(f, fieldnames=list(subset[0].keys()))
                        w.writeheader()
                        w.writerows(subset)

                    env_file = tmp_path / "test.env"
                    env_file.write_text(f"PIPELINE_BASE_URL=http://127.0.0.1:{port}\n", encoding="utf-8")
                    out_dir = tmp_path / "results"

                    rc = cli.main([
                        "run",
                        "--providers", "pipeline_labse",
                        "--dataset", str(sub_csv),
                        "--output-dir", str(out_dir),
                        "--env-file", str(env_file),
                        "--delay", "0",
                    ])
                    self.assertEqual(rc, 0)

                    latest = cli.load_jsonl_latest_by_id(out_dir / "pipeline_labse.jsonl")
                    self.assertEqual(set(latest.keys()), {"BM01", "BM44"})

                    # BM01: KB abstain (khong fallback sang llm_suggested_en hay top_candidates[0])
                    p01 = latest["BM01"]["parsed"]
                    self.assertEqual(p01["kb_retrieved_tier"], "abstain")
                    self.assertEqual(p01["kb_retrieved_en_top1"], "")
                    self.assertEqual(p01["llm_suggested_en"], "LLM Suggested Idiom")
                    self.assertEqual(len(p01["kb_filtered_false_positives_en"]), 1)

                    # BM44: KB chon dung ung vien lang=='en' va ghi nhan co hard_onto_match
                    p44 = latest["BM44"]["parsed"]
                    self.assertEqual(p44["kb_retrieved_tier"], "exact")
                    self.assertEqual(p44["kb_retrieved_en_top1"], "Rob Peter to pay Paul")
                    self.assertTrue(p44["kb_top1_hard_onto_match"])

                    # Kiem tra import-chatgpt + report (bao gom trang thai PENDING khi chua cham)
                    cg_file = tmp_path / "cg.json"
                    cg_file.write_text(
                        "```json\n"
                        + json.dumps([
                            {
                                "id": "BM01",
                                "vi_idiom": subset[0]["vi_idiom"],
                                "has_en_idiom": False,
                                "en_idiom": "",
                                "en_translation": "Without a teacher you cannot succeed.",
                                "vi_meaning": "Khong co thay kho thanh cong",
                                "literal_warning": "",
                            },
                            {
                                "id": "BM44",
                                "vi_idiom": subset[1]["vi_idiom"],
                                "has_en_idiom": True,
                                "en_idiom": "Rob Peter to pay Paul",
                                "en_translation": "Borrow from one place to cover another.",
                                "vi_meaning": "Vay cho nay dap cho kia",
                                "literal_warning": "",
                            },
                        ], ensure_ascii=False)
                        + "\n```",
                        encoding="utf-8",
                    )
                    rc_imp = cli.main([
                        "import-chatgpt",
                        "--input", str(cg_file),
                        "--model-label", "ChatGPT Plus TestModel",
                        "--dataset", str(sub_csv),
                        "--output", str(out_dir / "chatgpt_plus_web.jsonl"),
                    ])
                    self.assertEqual(rc_imp, 0)

                    cg_latest = cli.load_jsonl_latest_by_id(out_dir / "chatgpt_plus_web.jsonl")
                    self.assertIsNone(cg_latest["BM01"]["client_latency_ms"])

                    rep_dir = tmp_path / "reports"
                    rc_rep = cli.main([
                        "report",
                        "--dataset", str(sub_csv),
                        "--results-dir", str(out_dir),
                        "--reports-dir", str(rep_dir),
                    ])
                    self.assertEqual(rc_rep, 0)
                    summary_md = (rep_dir / "benchmark_summary.md").read_text(encoding="utf-8")
                    self.assertIn("PENDING", summary_md)
                    self.assertIn("pipeline_labse__kb_retrieval", summary_md)
                    self.assertIn("pipeline_labse__llm_suggestion", summary_md)
                    self.assertIn("pipeline_labse__hybrid_final", summary_md)
                    self.assertTrue((rep_dir / "blind_review_sheet.csv").exists())
            finally:
                httpd.shutdown()

    def test_missing_api_key_returns_clear_error_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / "empty.env"
            env_file.write_text("GEMINI_API_KEY=\nGEMINI_MODEL=gemini-2.5-flash\n", encoding="utf-8")
            # Dam bao khong co GEMINI_API_KEY trong process env gay anh huong test
            old_key = cli.os.environ.pop("GEMINI_API_KEY", None)
            try:
                rc = cli.main([
                    "run",
                    "--providers", "gemini_direct",
                    "--env-file", str(env_file),
                    "--limit", "1",
                ])
                self.assertEqual(rc, 2)
            finally:
                if old_key is not None:
                    cli.os.environ["GEMINI_API_KEY"] = old_key


if __name__ == "__main__":
    unittest.main()
