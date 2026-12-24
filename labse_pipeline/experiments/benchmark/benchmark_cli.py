#!/usr/bin/env python3
"""
Cong cu benchmark so sanh labse_pipeline (LaBSE / BGE-M3 + Ontology v6)
voi LLM dich thang (Groq API, Gemini API) va ChatGPT Plus (xuat/nhap thu cong).

Thiet ke uu tien:
- Dung thu vien chuan Python (chay duoc o ca .venv lan Anaconda, khong can tai model o client).
- Giu nguyen 100% lookup_ontology_record tren server (/api/pipeline/full-flow), khong goi /api/pipeline/save.
- Tach bach ket qua truy xuat Ontology (hybrid_step) voi ban goi y sinh boi LLM (llm_step.thanh_ngu_en_goi_y).
- Khong bao gio in hoac ghi API key ra stdout/stderr/log/JSONL/report.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import os
import random
import re
import statistics
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

BENCHMARK_DIR = Path(__file__).resolve().parent
LABSE_DIR = BENCHMARK_DIR.parent.parent
REPO_ROOT = LABSE_DIR.parent

DEFAULT_DATASET = BENCHMARK_DIR / "data" / "50_new_idioms_benchmark.csv"
DEFAULT_PROMPTS_DIR = BENCHMARK_DIR / "prompts"
DEFAULT_RESULTS_DIR = BENCHMARK_DIR / "results"
DEFAULT_REPORTS_DIR = DEFAULT_RESULTS_DIR / "reports"

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

VALID_TOPICS = {
    "thay_tro_hoc_tap",
    "gia_dinh",
    "xa_hoi_ung_xu",
    "kinh_nghiem_song",
    "lao_dong_doi_song",
}
VALID_EXPRESSION_TYPES = {"thanh_ngu", "tuc_ngu"}
VALID_EQUIVALENCE_TYPES = {"exact_idiom", "near_idiom", "paraphrase_only"}

SUPPORTED_PROVIDERS = (
    "pipeline_labse",
    "pipeline_bge_m3",
    "groq_direct",
    "gemini_direct",
)

DIRECT_SYSTEM_PROMPT = (
    "You are a bilingual Vietnamese-English linguistics expert specializing in idioms and proverbs. "
    "For each Vietnamese idiom or proverb, identify its figurative meaning and provide the most accurate "
    "English equivalent. Do NOT translate literally word-for-word if it distorts the figurative meaning. "
    "If there is no established, natural English idiom/proverb with closely matching meaning, set "
    "has_en_idiom to false, set en_idiom to an empty string \"\", and provide a concise natural English "
    "figurative translation in en_translation. Never invent a fake English idiom."
)


# ---------------------------------------------------------------------------
# Text normalization & env helpers
# ---------------------------------------------------------------------------

def normalize_vi_text(text: str) -> str:
    """Chuan hoa Unicode NFC, doi '_' -> space, bo dau cau, gop space, casefold."""
    s = unicodedata.normalize("NFC", text or "")
    s = s.replace("_", " ")
    s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)
    s = re.sub(r"\s+", " ", s).strip().casefold()
    return s


def normalize_en_text(text: str) -> str:
    """Chuan hoa chuoi tieng Anh de so khop phu (auxiliary reference match)."""
    s = unicodedata.normalize("NFC", text or "")
    s = s.replace("’", "'").replace("‘", "'").replace("_", " ")
    s = re.sub(r"[^a-zA-Z0-9'\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip().casefold()
    return s


def parse_dotenv_file(path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if not key:
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        values[key] = val
    return values


def load_config(explicit_env: Optional[Path] = None) -> Dict[str, str]:
    """
    Nap bien moi truong theo thu tu uu tien giong labse_pipeline/app.py:
    - Neu truyen --env-file: chi nap file do + process env (cach ly sach cho test/profile rieng).
    - Mac dinh: process env > labse_pipeline/.env > idiom-web/.env > <repo_root>/.env.
    """
    merged: Dict[str, str] = {}
    if explicit_env is not None:
        env_files: List[Path] = [explicit_env]
    else:
        env_files = [
            LABSE_DIR / ".env",
            REPO_ROOT / "idiom-web" / ".env",
            REPO_ROOT / ".env",
        ]

    # Nap tu thap den cao de file uu tien cao ghi de file thap neu co gia tri non-empty
    for path in reversed(env_files):
        parsed = parse_dotenv_file(path)
        for k, v in parsed.items():
            if v != "" or k not in merged:
                merged[k] = v

    for k, v in os.environ.items():
        if v != "":
            merged[k] = v
    return merged


def get_cfg_float(cfg: Dict[str, str], key: str, default: float) -> float:
    raw = (cfg.get(key) or "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def get_cfg_int(cfg: Dict[str, str], key: str, default: int) -> int:
    raw = (cfg.get(key) or "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


# ---------------------------------------------------------------------------
# Dataset loading & repo-wide deduplication check
# ---------------------------------------------------------------------------

def load_dataset(csv_path: Path) -> List[Dict[str, str]]:
    """
    Doc tap benchmark (50_new_idioms_benchmark.csv) hoac tap goc 200_idioms-v5.csv
    (cho kich ban In-KB neu nguoi dung chi dinh --dataset).
    """
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        rows = list(reader)

    if "vi_idiom" in fieldnames and "id" in fieldnames:
        out = []
        for r in rows:
            item = {k: (v or "").strip() for k, v in r.items() if k is not None}
            if item.get("vi_idiom"):
                out.append(item)
        return out

    # Fallback: dinh dang 200_idioms-v5.csv cho kich ban In-KB
    if "Thành Ngữ Việt Nam" in fieldnames:
        out = []
        for idx, r in enumerate(rows, 1):
            vi = (r.get("Thành Ngữ Việt Nam") or "").strip()
            if not vi:
                continue
            en = (r.get("Thành ngữ Tiếng Anh") or "").strip()
            out.append({
                "id": f"V5_{idx:03d}",
                "topic": "in_kb_v5",
                "topic_vi": "Kho v5 (In-KB)",
                "expression_type": "thanh_ngu",
                "vi_idiom": vi,
                "test_category": "in_kb",
                "equivalence_type": "exact_idiom" if en else "paraphrase_only",
                "reference_meaning_vi": (r.get("Giải nghĩa tiếng Việt") or "").strip(),
                "reference_gloss_en": (r.get("giải nghĩa tiếng Anh") or "").strip(),
                "acceptable_en_idioms": en,
                "acceptable_en_paraphrases": (r.get("giải nghĩa tiếng Anh") or "").strip(),
                "kb_v5_related_candidates": en,
                "nuance_notes": "In-KB corpus record",
                "review_status": "in_kb",
            })
        return out

    raise ValueError(f"Khong nhan dien duoc cot du lieu trong {csv_path}: {fieldnames}")


def collect_existing_repo_idioms(repo_root: Path = REPO_ROOT) -> Dict[str, List[str]]:
    """
    Thu thap tat ca cau tieng Viet hien co trong repo de kiem tra trung:
    - labse_pipeline/data/200_idioms-v5.csv & <repo_root>/200_idioms-v5.csv
    - labse_pipeline/data/thanh_ngu_tuc_ngu_100_cau_v4.csv (dung cot Thành_ngữ_Tiếng_Việt)
    - Tat ca file *.rdf (v-idiomV2..V6.rdf trong labse_pipeline/data va ontology_protege)
    """
    existing: Dict[str, List[str]] = {}

    def add_item(raw_text: str, source: str) -> None:
        norm = normalize_vi_text(raw_text)
        if not norm:
            return
        bucket = existing.setdefault(norm, [])
        if source not in bucket:
            bucket.append(source)

    v5_paths = [
        repo_root / "labse_pipeline" / "data" / "200_idioms-v5.csv",
        repo_root / "200_idioms-v5.csv",
    ]
    for p in v5_paths:
        if p.exists():
            with open(p, "r", encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    vi = (r.get("Thành Ngữ Việt Nam") or "").strip()
                    if vi:
                        add_item(vi, str(p.relative_to(repo_root)))

    v4_path = repo_root / "labse_pipeline" / "data" / "thanh_ngu_tuc_ngu_100_cau_v4.csv"
    if v4_path.exists():
        with open(v4_path, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                vi = (r.get("Thành_ngữ_Tiếng_Việt") or "").strip()
                if vi:
                    add_item(vi, str(v4_path.relative_to(repo_root)))

    ns = {
        "owl": "http://www.w3.org/2002/07/owl#",
        "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    }
    rdf_dirs = [
        repo_root / "labse_pipeline" / "data",
        repo_root / "ontology_protege",
    ]
    for rdir in rdf_dirs:
        if not rdir.exists():
            continue
        for rdf_path in sorted(rdir.glob("*.rdf")):
            try:
                root = ET.parse(rdf_path).getroot()
            except ET.ParseError:
                continue
            rel = str(rdf_path.relative_to(repo_root))
            for ind in root.findall("owl:NamedIndividual", ns):
                about = ind.attrib.get(
                    "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about", ""
                ).split("#")[-1]
                types = [
                    t.attrib.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}resource", "")
                    for t in ind.findall("rdf:type", ns)
                ]
                if any("vietnamese" in t.lower() for t in types):
                    add_item(about, rel)

    return existing


def validate_benchmark_dataset(
    dataset_path: Path = DEFAULT_DATASET,
    repo_root: Path = REPO_ROOT,
    expected_count: int = 50,
) -> Dict[str, Any]:
    rows = load_dataset(dataset_path)
    existing = collect_existing_repo_idioms(repo_root)

    errors: List[str] = []
    warnings: List[str] = []
    seen_ids: set[str] = set()
    seen_norms: Dict[str, str] = {}
    topic_counts: Dict[str, int] = {}
    expr_counts: Dict[str, int] = {}
    eq_counts: Dict[str, int] = {}
    cat_counts: Dict[str, int] = {}
    overlaps: List[Dict[str, Any]] = []

    if expected_count and len(rows) != expected_count:
        errors.append(f"So dong thuc te ({len(rows)}) != expected ({expected_count})")

    for idx, r in enumerate(rows, 1):
        rid = r.get("id", "")
        vi = r.get("vi_idiom", "")
        topic = r.get("topic", "")
        expr_type = r.get("expression_type", "")
        eq_type = r.get("equivalence_type", "")
        test_cat = r.get("test_category", "")

        if not rid:
            errors.append(f"Dong {idx}: thieu id")
        elif rid in seen_ids:
            errors.append(f"Trung id: {rid}")
        seen_ids.add(rid)

        if not vi:
            errors.append(f"{rid or idx}: thieu vi_idiom")
            continue

        norm = normalize_vi_text(vi)
        if norm in seen_norms:
            errors.append(f"Trung noi bo trong tap test: {rid} va {seen_norms[norm]} ({vi})")
        seen_norms[norm] = rid

        if norm in existing:
            overlaps.append({"id": rid, "vi_idiom": vi, "sources": existing[norm]})
            errors.append(f"Trung kho hien co: {rid} '{vi}' -> {existing[norm]}")

        if topic not in VALID_TOPICS:
            warnings.append(f"{rid}: topic ngoai danh sach mac dinh '{topic}'")
        topic_counts[topic] = topic_counts.get(topic, 0) + 1

        if expr_type not in VALID_EXPRESSION_TYPES:
            errors.append(f"{rid}: expression_type khong hop le '{expr_type}'")
        expr_counts[expr_type] = expr_counts.get(expr_type, 0) + 1

        if eq_type not in VALID_EQUIVALENCE_TYPES:
            errors.append(f"{rid}: equivalence_type khong hop le '{eq_type}'")
        eq_counts[eq_type] = eq_counts.get(eq_type, 0) + 1
        cat_counts[test_cat] = cat_counts.get(test_cat, 0) + 1

        if eq_type in ("exact_idiom", "near_idiom") and not r.get("acceptable_en_idioms", ""):
            errors.append(f"{rid}: equivalence_type={eq_type} nhung thieu acceptable_en_idioms")
        if eq_type == "paraphrase_only" and r.get("acceptable_en_idioms", ""):
            errors.append(f"{rid}: equivalence_type=paraphrase_only nhung acceptable_en_idioms khong rong")
        if not r.get("reference_meaning_vi", "") or not r.get("reference_gloss_en", ""):
            errors.append(f"{rid}: thieu reference_meaning_vi hoac reference_gloss_en")

    return {
        "ok": len(errors) == 0,
        "total_rows": len(rows),
        "existing_repo_unique_vi": len(existing),
        "overlaps": overlaps,
        "topic_counts": topic_counts,
        "expression_type_counts": expr_counts,
        "equivalence_type_counts": eq_counts,
        "test_category_counts": cat_counts,
        "errors": errors,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Subcommand: prepare
# ---------------------------------------------------------------------------

def build_chatgpt_batch_prompt(
    batch_items: Sequence[Dict[str, str]], batch_index: int, total_batches: int
) -> str:
    items_payload = [{"id": r["id"], "vi_idiom": r["vi_idiom"]} for r in batch_items]
    items_json = json.dumps(items_payload, ensure_ascii=False, indent=2)
    return (
        f"# ChatGPT Plus Prompt - Batch {batch_index}/{total_batches} ({len(batch_items)} cau)\n"
        "# Huong dan: Mo mot cuoc tro chuyen MOI (hoac Temporary Chat) KHONG chua du lieu tham chieu,\n"
        "# dan toan bo phan ben duoi va luu mang JSON tra ve vao file trong chatgpt_imports/.\n"
        "# Ghi lai ten model hien thi tren giao dien ChatGPT va ngay chay de dien khi chay import-chatgpt.\n\n"
        f"{DIRECT_SYSTEM_PROMPT}\n\n"
        "Task: Translate and analyze each Vietnamese idiom/proverb in the JSON input below.\n"
        "Return ONLY a valid JSON array (no extra explanation outside the JSON). "
        "Keep the exact same order and IDs. Each object MUST have these exact keys:\n"
        "- \"id\": string (exact ID from input)\n"
        "- \"vi_idiom\": string (exact Vietnamese expression from input)\n"
        "- \"has_en_idiom\": boolean (true only if an established, natural English idiom/proverb closely matches; false if none exists)\n"
        "- \"en_idiom\": string (the best established English idiom/proverb if has_en_idiom is true, otherwise empty string \"\")\n"
        "- \"en_translation\": string (concise, natural English figurative translation/paraphrase)\n"
        "- \"vi_meaning\": string (brief figurative meaning in Vietnamese)\n"
        "- \"literal_warning\": string (brief note if word-for-word translation distorts the meaning, else \"\")\n\n"
        "Input:\n"
        f"{items_json}\n"
    )


def cmd_prepare(args: argparse.Namespace) -> int:
    dataset_path = Path(args.dataset)
    prompts_dir = Path(args.prompts_dir)
    batch_size = args.batch_size

    report = validate_benchmark_dataset(
        dataset_path=dataset_path,
        repo_root=REPO_ROOT,
        expected_count=args.expected_count,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["ok"]:
        print("FAIL: Tap du lieu khong dat kiem tra validate/dedup.", file=sys.stderr)
        return 1

    rows = load_dataset(dataset_path)
    prompts_dir.mkdir(parents=True, exist_ok=True)
    total_batches = math.ceil(len(rows) / batch_size)
    combined_parts: List[str] = [
        "# Bo Prompt Danh Gia ChatGPT Plus (Khong Kem Dap An Tham Chieu)\n\n",
        f"- Tong so cau: {len(rows)} | So batch: {total_batches} ({batch_size} cau/batch)\n",
        "- Luu y: Moi batch chi chua `id` va `vi_idiom`. "
        "Hay mo hoi thoai moi/Temporary Chat khi dan de tranh lo ngu canh.\n\n",
    ]

    for b_idx in range(total_batches):
        chunk = rows[b_idx * batch_size : (b_idx + 1) * batch_size]
        prompt_text = build_chatgpt_batch_prompt(chunk, b_idx + 1, total_batches)
        out_file = prompts_dir / f"chatgpt_prompt_batch_{b_idx + 1}.txt"
        out_file.write_text(prompt_text, encoding="utf-8")
        combined_parts.append(f"---\n\n{prompt_text}\n")

    (prompts_dir / "chatgpt_all_batches.md").write_text(
        "".join(combined_parts), encoding="utf-8"
    )
    print(f"OK: Da tao {total_batches} file prompt tai {prompts_dir}")
    return 0


# ---------------------------------------------------------------------------
# JSON parsing & HTTP transport (stdlib only, no secret logging)
# ---------------------------------------------------------------------------

def parse_json_from_text(text: str) -> Any:
    cleaned = (text or "").strip()
    # Bo block <think>...</think> neu model reasoning sinh ra truoc JSON
    cleaned = re.sub(r"<think>.*?</think>", "", cleaned, flags=re.DOTALL | re.IGNORECASE).strip()
    fence_match = re.search(r"```(?:json)?\s*(.*?)\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Thu trich phan [...] hoac {...} ngoai cung
    for open_ch, close_ch in (("[", "]"), ("{", "}")):
        start = cleaned.find(open_ch)
        end = cleaned.rfind(close_ch)
        if start != -1 and end > start:
            snippet = cleaned[start : end + 1]
            try:
                return json.loads(snippet)
            except json.JSONDecodeError:
                continue
    raise ValueError("Khong the parse JSON tu phan hoi cua model.")


def _sanitize_error_text(text: str, secrets: Sequence[str]) -> str:
    sanitized = text
    for sec in secrets:
        if sec and len(sec) >= 6:
            sanitized = sanitized.replace(sec, "***REDACTED***")
    return sanitized[:1200]


def http_post_json(
    url: str,
    payload: Dict[str, Any],
    headers: Optional[Dict[str, str]] = None,
    timeout_s: float = 60.0,
    max_retries: int = 3,
    secrets_to_redact: Sequence[str] = (),
) -> Tuple[int, Dict[str, Any], float, int]:
    """
    Gui HTTP POST JSON voi retry backoff cho 429/5xx/loi mang tam thoi.
    Tra ve (status_code, json_body, elapsed_ms, retries_used).
    """
    req_headers = {"Content-Type": "application/json"} | (headers or {})
    body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    retryable_statuses = {429, 500, 502, 503, 504}

    attempt = 0
    last_err = ""
    last_status = 0

    while True:
        req = urllib.request.Request(url, data=body_bytes, headers=req_headers, method="POST")
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                parsed = json.loads(raw) if raw.strip() else {}
                return int(resp.status), parsed, elapsed_ms, attempt
        except urllib.error.HTTPError as e:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            last_status = int(e.code)
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="replace")
            except Exception:
                err_body = str(e)
            last_err = f"HTTP {last_status}: {_sanitize_error_text(err_body, secrets_to_redact)}"
            if last_status in retryable_statuses and attempt < max_retries:
                retry_after = e.headers.get("Retry-After") if e.headers else None
                try:
                    wait_s = float(retry_after) if retry_after else min(30.0, 2.0 ** (attempt + 1))
                except ValueError:
                    wait_s = min(30.0, 2.0 ** (attempt + 1))
                time.sleep(wait_s)
                attempt += 1
                continue
            raise RuntimeError(last_err) from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last_err = f"Network/Timeout error: {_sanitize_error_text(str(e), secrets_to_redact)}"
            if attempt < max_retries:
                time.sleep(min(15.0, 2.0 ** (attempt + 1)))
                attempt += 1
                continue
            raise RuntimeError(last_err) from None


# ---------------------------------------------------------------------------
# Provider runners & output normalization
# ---------------------------------------------------------------------------

def build_single_item_user_prompt(item_id: str, vi_idiom: str) -> str:
    return (
        "Translate and analyze this Vietnamese idiom/proverb. "
        "Return ONLY a valid JSON object with keys:\n"
        "- \"id\": string\n"
        "- \"vi_idiom\": string\n"
        "- \"has_en_idiom\": boolean (true only if an established English idiom/proverb closely matches; false if none fits)\n"
        "- \"en_idiom\": string (established English idiom/proverb if has_en_idiom is true, else \"\")\n"
        "- \"en_translation\": string (concise natural English figurative translation/paraphrase)\n"
        "- \"vi_meaning\": string (brief figurative meaning in Vietnamese)\n"
        "- \"literal_warning\": string (brief note if literal translation distorts meaning, else \"\")\n\n"
        f"id: {item_id}\nvi_idiom: {vi_idiom}"
    )


def extract_pipeline_parsed(resp: Dict[str, Any]) -> Dict[str, Any]:
    """
    Tach bach 2 lop ket qua cua labse_pipeline:
    1. llm_suggested_en: ban goi y do LLM sinh (khong phai truy xuat Ontology).
    2. kb_retrieved_en_top1: ung vien lang=='en' tu danh sach duoc chap nhan
       (exact_synonyms -> near_synonyms), giu nguyen ranking va ghi 'abstain' neu rong.
       KHONG lay top_candidates[0] (co ca cau bi loai va cau tieng Viet),
       KHONG tu y fallback sang llm_suggested_en.
    """
    llm_step = resp.get("llm_step") or {}
    hybrid_step = resp.get("hybrid_step") or {}

    def _compact_en(items: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out = []
        for c in items:
            if (c.get("lang") or "").lower() != "en":
                continue
            out.append({
                "idiom": c.get("idiom", ""),
                "status": c.get("status", ""),
                "s_hybrid": c.get("s_hybrid"),
                "s_onto": c.get("s_onto"),
                "s_labse": c.get("s_labse"),
                "s_gloss_pure": c.get("s_gloss_pure"),
                "hard_onto_match": bool(c.get("hard_onto_match", False)),
                "frame_name": c.get("frame_name", ""),
            })
        return out

    exact_all = hybrid_step.get("exact_synonyms") or []
    near_all = hybrid_step.get("near_synonyms") or []
    filtered_all = hybrid_step.get("filtered_false_positives") or []

    kb_exact_en = _compact_en(exact_all)
    kb_near_en = _compact_en(near_all)
    kb_filtered_en = _compact_en(filtered_all)

    if kb_exact_en:
        kb_top1 = kb_exact_en[0]["idiom"]
        kb_tier = "exact"
        kb_top1_hard_onto = kb_exact_en[0]["hard_onto_match"]
    elif kb_near_en:
        kb_top1 = kb_near_en[0]["idiom"]
        kb_tier = "near"
        kb_top1_hard_onto = False
    else:
        kb_top1 = ""
        kb_tier = "abstain"
        kb_top1_hard_onto = False

    hard_onto_all_count = sum(1 for c in exact_all if bool(c.get("hard_onto_match", False)))
    hard_onto_en_count = sum(1 for c in kb_exact_en if c["hard_onto_match"])

    return {
        "source": llm_step.get("source", ""),
        "llm_model": llm_step.get("model", ""),
        "active_embedding_model": resp.get("active_model", ""),
        "query_frame": hybrid_step.get("query_frame") or {
            "bc": llm_step.get("boi_canh", ""),
            "hd": llm_step.get("hanh_dong", ""),
            "kq": llm_step.get("ket_qua", ""),
            "md": llm_step.get("muc_dich", ""),
        },
        "frame_status": hybrid_step.get("frame_status", ""),
        "matched_frame_name": hybrid_step.get("matched_frame_name", ""),
        "llm_suggested_en": (llm_step.get("thanh_ngu_en_goi_y") or "").strip(),
        "llm_gloss_vi": (llm_step.get("giai_thich_vn") or "").strip(),
        "llm_gloss_en": (llm_step.get("giai_thich_en") or "").strip(),
        "kb_retrieved_en_top1": kb_top1,
        "kb_retrieved_tier": kb_tier,
        "kb_top1_hard_onto_match": kb_top1_hard_onto,
        "kb_exact_en": kb_exact_en,
        "kb_near_en": kb_near_en,
        "kb_filtered_false_positives_en": kb_filtered_en,
        "kb_hard_onto_match_all_count": hard_onto_all_count,
        "kb_hard_onto_match_en_count": hard_onto_en_count,
        "kb_exact_vi_count": sum(1 for c in exact_all if (c.get("lang") or "").lower() == "vi"),
        "kb_near_vi_count": sum(1 for c in near_all if (c.get("lang") or "").lower() == "vi"),
    }


def normalize_direct_llm_parsed(obj: Any, expected_id: str, expected_vi: str) -> Dict[str, Any]:
    if not isinstance(obj, dict):
        raise ValueError(f"Phan hoi JSON phai la object, nhan duoc {type(obj).__name__}")
    en_idiom = str(obj.get("en_idiom", "") or "").strip()
    if en_idiom.lower() in {"none", "null", "n/a", "na", "khong co", "không có"}:
        en_idiom = ""
    raw_has = obj.get("has_en_idiom")
    if isinstance(raw_has, bool):
        has_en_idiom = raw_has and bool(en_idiom)
    else:
        has_en_idiom = bool(en_idiom)
    if not has_en_idiom:
        en_idiom = ""
    return {
        "id": str(obj.get("id") or expected_id).strip(),
        "vi_idiom": str(obj.get("vi_idiom") or expected_vi).strip(),
        "has_en_idiom": has_en_idiom,
        "en_idiom": en_idiom,
        "en_translation": str(obj.get("en_translation", "") or "").strip(),
        "vi_meaning": str(obj.get("vi_meaning", "") or "").strip(),
        "literal_warning": str(obj.get("literal_warning", "") or "").strip(),
    }


def run_single_provider_item(
    provider: str,
    item: Dict[str, str],
    cfg: Dict[str, str],
    timeout_s: float,
    max_retries: int,
) -> Dict[str, Any]:
    item_id = item["id"]
    vi_idiom = item["vi_idiom"]
    ts_utc = dt.datetime.now(dt.timezone.utc).isoformat()

    record: Dict[str, Any] = {
        "id": item_id,
        "vi_idiom": vi_idiom,
        "topic": item.get("topic", ""),
        "provider": provider,
        "model": "",
        "timestamp_utc": ts_utc,
        "status": "error",
        "error": None,
        "retries": 0,
        "http_status": None,
        "client_latency_ms": None,
        "server_timing": None,
        "usage": None,
        "parsed": None,
        "raw_response": None,
    }

    try:
        if provider in ("pipeline_labse", "pipeline_bge_m3"):
            base_url = (cfg.get("PIPELINE_BASE_URL") or "http://127.0.0.1:8001").rstrip("/")
            top_k = get_cfg_int(cfg, "PIPELINE_TOP_K", 10)
            model_choice = "bge-m3" if provider == "pipeline_bge_m3" else "labse"
            url = f"{base_url}/api/pipeline/full-flow"
            payload = {"idiom": vi_idiom, "model_choice": model_choice, "top_k": top_k}
            status, body, elapsed_ms, retries = http_post_json(
                url, payload, timeout_s=timeout_s, max_retries=max_retries
            )
            parsed = extract_pipeline_parsed(body)
            record.update({
                "model": f"{body.get('active_model', model_choice)} + {(body.get('llm_step') or {}).get('model', '')}",
                "status": "ok",
                "retries": retries,
                "http_status": status,
                "client_latency_ms": elapsed_ms,
                "server_timing": body.get("timing"),
                "usage": None,
                "parsed": parsed,
                "raw_response": body,
            })
            return record

        if provider == "groq_direct":
            api_key = (cfg.get("GROQ_API_KEY") or "").strip()
            model = (cfg.get("GROQ_BASELINE_MODEL") or cfg.get("GROQ_MODEL") or "").strip()
            if not api_key:
                raise RuntimeError("Thieu GROQ_API_KEY trong .env")
            if not model:
                raise RuntimeError("Thieu GROQ_MODEL (hoac GROQ_BASELINE_MODEL) trong .env")
            record["model"] = model
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": DIRECT_SYSTEM_PROMPT},
                    {"role": "user", "content": build_single_item_user_prompt(item_id, vi_idiom)},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.1,
            }
            status, body, elapsed_ms, retries = http_post_json(
                GROQ_API_URL,
                payload,
                headers={"Authorization": f"Bearer {api_key}"},
                timeout_s=timeout_s,
                max_retries=max_retries,
                secrets_to_redact=(api_key,),
            )
            content = (((body.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
            parsed_json = parse_json_from_text(content)
            parsed = normalize_direct_llm_parsed(parsed_json, item_id, vi_idiom)
            usage = body.get("usage")
            record.update({
                "status": "ok",
                "retries": retries,
                "http_status": status,
                "client_latency_ms": elapsed_ms,
                "usage": usage,
                "parsed": parsed,
                "raw_response": {
                    "id": body.get("id"),
                    "model": body.get("model", model),
                    "content": content,
                    "usage": usage,
                },
            })
            return record

        if provider == "gemini_direct":
            api_key = (cfg.get("GEMINI_API_KEY") or "").strip()
            model = (cfg.get("GEMINI_MODEL") or "").strip()
            if not api_key:
                raise RuntimeError("Thieu GEMINI_API_KEY trong .env")
            if not model:
                raise RuntimeError("Thieu GEMINI_MODEL trong .env")
            record["model"] = model
            url = f"{GEMINI_API_BASE}/{model}:generateContent"
            payload = {
                "systemInstruction": {"parts": [{"text": DIRECT_SYSTEM_PROMPT}]},
                "contents": [
                    {"role": "user", "parts": [{"text": build_single_item_user_prompt(item_id, vi_idiom)}]},
                ],
                "generationConfig": {
                    "temperature": 0.1,
                    "responseMimeType": "application/json",
                },
            }
            status, body, elapsed_ms, retries = http_post_json(
                url,
                payload,
                headers={"x-goog-api-key": api_key},
                timeout_s=timeout_s,
                max_retries=max_retries,
                secrets_to_redact=(api_key,),
            )
            candidates = body.get("candidates") or []
            parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
            content = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
            parsed_json = parse_json_from_text(content)
            parsed = normalize_direct_llm_parsed(parsed_json, item_id, vi_idiom)
            um = body.get("usageMetadata") or {}
            usage = {
                "prompt_tokens": um.get("promptTokenCount"),
                "completion_tokens": um.get("candidatesTokenCount"),
                "total_tokens": um.get("totalTokenCount"),
                "thoughts_tokens": um.get("thoughtsTokenCount"),
            } if um else None
            record.update({
                "status": "ok",
                "retries": retries,
                "http_status": status,
                "client_latency_ms": elapsed_ms,
                "usage": usage,
                "parsed": parsed,
                "raw_response": {
                    "modelVersion": body.get("modelVersion", model),
                    "content": content,
                    "usageMetadata": um,
                },
            })
            return record

        raise RuntimeError(f"Provider khong duoc ho tro: {provider}")
    except Exception as e:
        record["status"] = "error"
        record["error"] = str(e)
        return record


def load_jsonl_latest_by_id(path: Path) -> Dict[str, Dict[str, Any]]:
    """Doc JSONL, uu tien ban ghi ok moi nhat cho moi id (phuc vu resume & report)."""
    latest: Dict[str, Dict[str, Any]] = {}
    if not path.exists():
        return latest
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                rec = json.loads(s)
            except json.JSONDecodeError:
                continue
            rid = rec.get("id")
            if not rid:
                continue
            prev = latest.get(rid)
            if prev is None or rec.get("status") == "ok" or prev.get("status") != "ok":
                latest[rid] = rec
    return latest


def check_provider_config_ready(provider: str, cfg: Dict[str, str]) -> Optional[str]:
    if provider == "groq_direct":
        if not (cfg.get("GROQ_API_KEY") or "").strip():
            return "Thieu GROQ_API_KEY trong labse_pipeline/.env"
        if not (cfg.get("GROQ_BASELINE_MODEL") or cfg.get("GROQ_MODEL") or "").strip():
            return "Thieu GROQ_MODEL (hoac GROQ_BASELINE_MODEL) trong labse_pipeline/.env"
    elif provider == "gemini_direct":
        if not (cfg.get("GEMINI_API_KEY") or "").strip():
            return "Thieu GEMINI_API_KEY trong labse_pipeline/.env"
        if not (cfg.get("GEMINI_MODEL") or "").strip():
            return "Thieu GEMINI_MODEL trong labse_pipeline/.env"
    elif provider in ("pipeline_labse", "pipeline_bge_m3"):
        if not (cfg.get("PIPELINE_BASE_URL") or "http://127.0.0.1:8001").strip():
            return "Thieu PIPELINE_BASE_URL trong labse_pipeline/.env"
    return None


def cmd_run(args: argparse.Namespace) -> int:
    cfg = load_config(Path(args.env_file) if args.env_file else None)
    providers = [p.strip() for p in args.providers.split(",") if p.strip()]
    invalid = [p for p in providers if p not in SUPPORTED_PROVIDERS]
    if invalid:
        print(f"Loi: provider khong hop le {invalid}. Ho tro: {list(SUPPORTED_PROVIDERS)}", file=sys.stderr)
        return 1

    # Kiem tra cau hinh truoc khi chay
    missing_cfg = []
    for p in providers:
        err = check_provider_config_ready(p, cfg)
        if err:
            missing_cfg.append((p, err))
    if missing_cfg:
        for p, err in missing_cfg:
            print(f"[CAU HINH THIEU] {p}: {err}", file=sys.stderr)
        return 2

    dataset_path = Path(args.dataset)
    rows = load_dataset(dataset_path)
    if args.limit is not None and args.limit > 0:
        rows = rows[: args.limit]

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    timeout_s = args.timeout if args.timeout is not None else get_cfg_float(cfg, "BENCHMARK_TIMEOUT_S", 60.0)
    max_retries = args.max_retries if args.max_retries is not None else get_cfg_int(cfg, "BENCHMARK_MAX_RETRIES", 3)
    default_delay = get_cfg_float(cfg, "BENCHMARK_REQUEST_DELAY_S", 0.5)
    gemini_delay = get_cfg_float(cfg, "GEMINI_REQUEST_DELAY_S", 4.5)

    overall_errors = 0
    for provider in providers:
        out_file = output_dir / f"{provider}.jsonl"
        done_ok_ids: set[str] = set()
        if args.resume and out_file.exists():
            latest = load_jsonl_latest_by_id(out_file)
            done_ok_ids = {rid for rid, rec in latest.items() if rec.get("status") == "ok"}
            print(f"[{provider}] Resume: bo qua {len(done_ok_ids)} cau da thanh cong truoc do.")

        delay_s = args.delay if args.delay is not None else (gemini_delay if provider == "gemini_direct" else default_delay)
        mode = "a" if args.resume else "w"

        ok_count = 0
        err_count = 0
        with open(out_file, mode, encoding="utf-8") as fh:
            for idx, item in enumerate(rows, 1):
                rid = item["id"]
                if rid in done_ok_ids:
                    continue
                rec = run_single_provider_item(provider, item, cfg, timeout_s=timeout_s, max_retries=max_retries)
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
                if rec["status"] == "ok":
                    ok_count += 1
                    print(f"[{provider}] ({idx}/{len(rows)}) {rid} OK - {rec['client_latency_ms']} ms")
                else:
                    err_count += 1
                    overall_errors += 1
                    print(f"[{provider}] ({idx}/{len(rows)}) {rid} ERROR - {rec['error']}", file=sys.stderr)
                if delay_s > 0 and idx < len(rows):
                    time.sleep(delay_s)
        print(f"[{provider}] Hoan tat: ok={ok_count}, error={err_count} -> {out_file}")

    return 0 if overall_errors == 0 else 1


# ---------------------------------------------------------------------------
# Subcommand: import-chatgpt
# ---------------------------------------------------------------------------

def _collect_json_files(inputs: Sequence[str]) -> List[Path]:
    files: List[Path] = []
    for raw in inputs:
        p = Path(raw)
        if p.is_dir():
            files.extend(sorted(x for x in p.glob("*.json") if x.name != "example_chatgpt_response.json"))
        elif p.exists():
            files.append(p)
        else:
            raise FileNotFoundError(f"Khong tim thay file/thu muc: {p}")
    return files


def cmd_import_chatgpt(args: argparse.Namespace) -> int:
    dataset_rows = load_dataset(Path(args.dataset))
    expected_by_id = {r["id"]: r for r in dataset_rows}
    files = _collect_json_files(args.input)
    if not files:
        print("Loi: Khong tim thay file JSON nao de import.", file=sys.stderr)
        return 1

    imported: Dict[str, Dict[str, Any]] = {}
    duplicate_ids: List[str] = []
    unknown_ids: List[str] = []
    field_errors: List[str] = []

    run_date = args.run_date or dt.date.today().isoformat()
    ts_utc = dt.datetime.now(dt.timezone.utc).isoformat()

    for fpath in files:
        raw_text = fpath.read_text(encoding="utf-8")
        try:
            data = parse_json_from_text(raw_text)
        except ValueError as e:
            print(f"Loi parse JSON trong {fpath}: {e}", file=sys.stderr)
            return 1
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            data = data["items"]
        if not isinstance(data, list):
            print(f"Loi: {fpath} phai chua mot mang JSON [...].", file=sys.stderr)
            return 1

        for idx, entry in enumerate(data, 1):
            if not isinstance(entry, dict):
                field_errors.append(f"{fpath.name}[{idx}]: phan tu khong phai object")
                continue
            rid = str(entry.get("id", "")).strip()
            if not rid:
                field_errors.append(f"{fpath.name}[{idx}]: thieu truong 'id'")
                continue
            if rid not in expected_by_id:
                unknown_ids.append(rid)
                continue
            if rid in imported:
                duplicate_ids.append(rid)
                continue
            if "has_en_idiom" not in entry or "en_translation" not in entry:
                field_errors.append(f"{fpath.name} ({rid}): thieu has_en_idiom hoac en_translation")
                continue

            ds_row = expected_by_id[rid]
            parsed = normalize_direct_llm_parsed(entry, rid, ds_row["vi_idiom"])
            if not parsed["en_translation"]:
                field_errors.append(f"{fpath.name} ({rid}): en_translation rong")
                continue

            imported[rid] = {
                "id": rid,
                "vi_idiom": ds_row["vi_idiom"],
                "topic": ds_row.get("topic", ""),
                "provider": "chatgpt_plus_web",
                "model": args.model_label,
                "run_date": run_date,
                "timestamp_utc": ts_utc,
                "status": "ok",
                "error": None,
                "retries": 0,
                "http_status": None,
                "client_latency_ms": None,
                "server_timing": None,
                "usage": None,
                "parsed": parsed,
                "raw_response": {"source_file": fpath.name, "entry": entry},
            }

    missing_ids = [rid for rid in expected_by_id if rid not in imported]
    summary = {
        "files_read": [str(f) for f in files],
        "imported_count": len(imported),
        "expected_count": len(expected_by_id),
        "missing_ids": missing_ids,
        "duplicate_ids": sorted(set(duplicate_ids)),
        "unknown_ids": sorted(set(unknown_ids)),
        "field_errors": field_errors,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    if duplicate_ids or unknown_ids or field_errors:
        print("FAIL: Co loi ID trung/la hoac thieu truong bat buoc.", file=sys.stderr)
        return 1
    if missing_ids and not args.allow_partial:
        print("FAIL: Thieu ID so voi bo 50 cau (them --allow-partial neu muon import tam thoi).", file=sys.stderr)
        return 1

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        for rid in expected_by_id:
            if rid in imported:
                fh.write(json.dumps(imported[rid], ensure_ascii=False) + "\n")
    print(f"OK: Da ghi {len(imported)} ban ghi ChatGPT Plus vao {out_path} (latency=null).")
    return 0


# ---------------------------------------------------------------------------
# Subcommand: report (metrics + blind review sheet + human eval aggregation)
# ---------------------------------------------------------------------------

def percentile(sorted_vals: Sequence[float], pct: float) -> Optional[float]:
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return round(float(sorted_vals[0]), 2)
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(float(sorted_vals[int(k)]), 2)
    val = sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)
    return round(float(val), 2)


def split_pipes(raw: str) -> List[str]:
    return [x.strip() for x in (raw or "").split("|") if x.strip()]


def aux_matches_reference(candidate: str, acceptable_list: Sequence[str]) -> bool:
    c_norm = normalize_en_text(candidate)
    if not c_norm:
        return False
    ref_norms = {normalize_en_text(r) for r in acceptable_list if r.strip()}
    return c_norm in ref_norms


def _load_all_provider_runs(results_dir: Path) -> Dict[str, List[Dict[str, Any]]]:
    runs: Dict[str, List[Dict[str, Any]]] = {}
    if not results_dir.exists():
        return runs
    for jf in sorted(results_dir.glob("*.jsonl")):
        records: List[Dict[str, Any]] = []
        with open(jf, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                try:
                    records.append(json.loads(s))
                except json.JSONDecodeError:
                    continue
        if records:
            pname = records[-1].get("provider") or jf.stem
            runs[pname] = records
    return runs


def _latest_by_id_from_list(records: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for rec in records:
        rid = rec.get("id")
        if not rid:
            continue
        prev = out.get(rid)
        if prev is None or rec.get("status") == "ok" or prev.get("status") != "ok":
            out[rid] = rec
    return out


def _extract_eval_tracks(
    provider: str, latest: Dict[str, Dict[str, Any]]
) -> List[Tuple[str, Dict[str, Dict[str, str]]]]:
    """
    Tach track danh gia de khong danh dong KB retrieval voi LLM generation.
    """
    if provider in ("pipeline_labse", "pipeline_bge_m3"):
        kb_track: Dict[str, Dict[str, str]] = {}
        llm_track: Dict[str, Dict[str, str]] = {}
        hybrid_final_track: Dict[str, Dict[str, str]] = {}
        for rid, rec in latest.items():
            if rec.get("status") != "ok":
                continue
            p = rec.get("parsed") or {}
            kb_idiom = p.get("kb_retrieved_en_top1", "")
            llm_idiom = p.get("llm_suggested_en", "")
            kb_tier = p.get("kb_retrieved_tier", "abstain")
            kb_track[rid] = {
                "en_idiom": kb_idiom,
                "en_translation": p.get("llm_gloss_en", ""),
                "flag": f"kb_{kb_tier}|hard_onto={p.get('kb_top1_hard_onto_match', False)}",
            }
            llm_track[rid] = {
                "en_idiom": llm_idiom,
                "en_translation": p.get("llm_gloss_en", ""),
                "flag": f"llm_step_suggestion|source={p.get('source', '')}",
            }
            final_idiom = kb_idiom or llm_idiom
            final_source = f"kb_{kb_tier}" if kb_idiom else "llm_fallback"
            hybrid_final_track[rid] = {
                "en_idiom": final_idiom,
                "en_translation": p.get("llm_gloss_en", ""),
                "flag": f"hybrid_final|source={final_source}",
            }
        return [
            (f"{provider}__kb_retrieval", kb_track),
            (f"{provider}__llm_suggestion", llm_track),
            (f"{provider}__hybrid_final", hybrid_final_track),
        ]

    direct_track: Dict[str, Dict[str, str]] = {}
    for rid, rec in latest.items():
        if rec.get("status") != "ok":
            continue
        p = rec.get("parsed") or {}
        direct_track[rid] = {
            "en_idiom": p.get("en_idiom", ""),
            "en_translation": p.get("en_translation", ""),
            "flag": f"has_en_idiom={p.get('has_en_idiom', False)}",
        }
    return [(provider, direct_track)]


def generate_blind_review_files(
    dataset_rows: Sequence[Dict[str, str]],
    all_tracks: Dict[str, Dict[str, Dict[str, str]]],
    reports_dir: Path,
    seed: int = 42,
) -> Tuple[Path, Path]:
    reports_dir.mkdir(parents=True, exist_ok=True)
    track_names = sorted(all_tracks.keys())
    rng = random.Random(seed)
    shuffled = list(track_names)
    rng.shuffle(shuffled)
    code_to_track = {f"SYS_{chr(65 + i)}": name for i, name in enumerate(shuffled)}
    track_to_code = {v: k for k, v in code_to_track.items()}

    key_path = reports_dir / "blind_review_key.json"
    key_path.write_text(
        json.dumps({"seed": seed, "code_to_track": code_to_track}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    sheet_path = reports_dir / "blind_review_sheet.csv"
    fieldnames = [
        "item_id",
        "topic",
        "expression_type",
        "vi_idiom",
        "system_code",
        "output_en_idiom",
        "output_en_translation",
        "output_flag",
        "figurative_accuracy_1_5",
        "naturalness_1_5",
        "nuance_preservation_1_5",
        "literal_translation_error_0_1",
        "hallucinated_idiom_0_1",
        "notes",
    ]
    with open(sheet_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in dataset_rows:
            rid = row["id"]
            codes_order = list(code_to_track.keys())
            rng.shuffle(codes_order)
            for code in codes_order:
                tname = code_to_track[code]
                out = all_tracks[tname].get(rid)
                if out is None:
                    continue
                writer.writerow({
                    "item_id": rid,
                    "topic": row.get("topic", ""),
                    "expression_type": row.get("expression_type", ""),
                    "vi_idiom": row["vi_idiom"],
                    "system_code": code,
                    "output_en_idiom": out["en_idiom"],
                    "output_en_translation": out["en_translation"],
                    "output_flag": out["flag"],
                    "figurative_accuracy_1_5": "",
                    "naturalness_1_5": "",
                    "nuance_preservation_1_5": "",
                    "literal_translation_error_0_1": "",
                    "hallucinated_idiom_0_1": "",
                    "notes": "",
                })
    return sheet_path, key_path


def aggregate_human_scores(
    scored_csv: Path, key_json: Path
) -> Dict[str, Dict[str, Any]]:
    key_data = json.loads(key_json.read_text(encoding="utf-8"))
    code_to_track: Dict[str, str] = key_data.get("code_to_track", {})
    per_track: Dict[str, Dict[str, List[float]]] = {}
    pending_rows = 0

    with open(scored_csv, "r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            code = (r.get("system_code") or "").strip()
            tname = code_to_track.get(code, code)
            fig_raw = (r.get("figurative_accuracy_1_5") or "").strip()
            nat_raw = (r.get("naturalness_1_5") or "").strip()
            nua_raw = (r.get("nuance_preservation_1_5") or "").strip()
            lit_raw = (r.get("literal_translation_error_0_1") or "").strip()
            hal_raw = (r.get("hallucinated_idiom_0_1") or "").strip()
            if not fig_raw and not nat_raw and not nua_raw:
                pending_rows += 1
                continue
            bucket = per_track.setdefault(tname, {
                "fig": [], "nat": [], "nua": [], "lit": [], "hal": []
            })
            if fig_raw:
                bucket["fig"].append(float(fig_raw))
            if nat_raw:
                bucket["nat"].append(float(nat_raw))
            if nua_raw:
                bucket["nua"].append(float(nua_raw))
            if lit_raw:
                bucket["lit"].append(float(lit_raw))
            if hal_raw:
                bucket["hal"].append(float(hal_raw))

    summary: Dict[str, Dict[str, Any]] = {"_meta": {"pending_rows": pending_rows}}
    for tname, vals in sorted(per_track.items()):
        summary[tname] = {
            "scored_n": len(vals["fig"]),
            "figurative_mean": round(statistics.mean(vals["fig"]), 2) if vals["fig"] else None,
            "naturalness_mean": round(statistics.mean(vals["nat"]), 2) if vals["nat"] else None,
            "nuance_mean": round(statistics.mean(vals["nua"]), 2) if vals["nua"] else None,
            "literal_error_rate": round(100.0 * statistics.mean(vals["lit"]), 1) if vals["lit"] else None,
            "hallucination_rate": round(100.0 * statistics.mean(vals["hal"]), 1) if vals["hal"] else None,
        }
    return summary


def cmd_report(args: argparse.Namespace) -> int:
    dataset_path = Path(args.dataset)
    results_dir = Path(args.results_dir)
    reports_dir = Path(args.reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)

    dataset_rows = load_dataset(dataset_path)
    ds_by_id = {r["id"]: r for r in dataset_rows}
    runs = _load_all_provider_runs(results_dir)

    if not runs:
        print(f"Chua co file ket qua .jsonl nao trong {results_dir}.")
        return 0

    latest_per_provider = {p: _latest_by_id_from_list(recs) for p, recs in runs.items()}

    all_tracks: Dict[str, Dict[str, Dict[str, str]]] = {}
    for p, latest in latest_per_provider.items():
        for tname, tdata in _extract_eval_tracks(p, latest):
            all_tracks[tname] = tdata

    sheet_path, key_path = generate_blind_review_files(
        dataset_rows, all_tracks, reports_dir, seed=args.seed
    )

    # Xuat bang so sanh chi tiet theo tung cau
    detail_path = reports_dir / "detailed_comparison.csv"
    track_names = sorted(all_tracks.keys())
    detail_fields = [
        "id", "topic", "expression_type", "test_category", "equivalence_type",
        "vi_idiom", "acceptable_en_idioms", "reference_gloss_en", "kb_v5_related_candidates",
    ]
    for tn in track_names:
        detail_fields.extend([f"{tn}__en_idiom", f"{tn}__en_translation", f"{tn}__flag"])

    with open(detail_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=detail_fields)
        writer.writeheader()
        for r in dataset_rows:
            rid = r["id"]
            out_row = {k: r.get(k, "") for k in detail_fields[:9]}
            for tn in track_names:
                item = all_tracks[tn].get(rid, {})
                out_row[f"{tn}__en_idiom"] = item.get("en_idiom", "")
                out_row[f"{tn}__en_translation"] = item.get("en_translation", "")
                out_row[f"{tn}__flag"] = item.get("flag", "")
            writer.writerow(out_row)

    # Xay dung bao cao Markdown
    md: List[str] = [
        "# Bao cao Benchmark Dich & Doi chieu Thanh ngu Viet - Anh\n",
        f"- Dataset: `{dataset_path}` (N={len(dataset_rows)})\n",
        f"- Thoi diem tong hop (UTC): {dt.datetime.now(dt.timezone.utc).isoformat()}\n",
        "- Luu y quan trong:\n",
        "  1. Ban tham chieu trong CSV dang o trang thai `draft` (can nguoi co chuyen mon duyet).\n",
        "  2. So khop chuoi tu dong voi danh sach tham chieu CHI la chi so phu; "
        "mot cach dien dat tieng Anh khac van co the dung nghia. Cham thu cong an danh "
        "(`blind_review_sheet.csv`) la tieu chi chinh.\n",
        "  3. `lookup_ontology_record` duoc giu nguyen tren server; 50 cau OOV KHONG "
        "duoc nap vao `v-idiomV6.rdf` hay `200_idioms-v5.csv`.\n",
        "  4. `hard_onto_match` van duoc ghi rieng, nhung ke ca khi `s_onto == 1.0`, "
        "ung vien van phai qua vector LaBSE va san `S_Gloss >= 0.60` truoc khi duoc chap nhan.\n",
        "  5. Moi chu de chi co 10 cau — chi dien giai mo ta, khong suy rong thong ke qua muc.\n\n",
    ]

    # Bang 1: Toc do & van hanh (API va authenticated CLI)
    md.append("## 1. Toc do & Van hanh (chi tinh request/API-CLI thanh cong)\n\n")
    md.append(
        "| Provider | Model | OK / Total | Errors | Retries | Client Mean (ms) | "
        "Client P50 (ms) | Client P95 (ms) | Server llm_ms P50 | "
        "Server onto_ms P50 | Avg Total Tokens |\n"
    )
    md.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for p in sorted(latest_per_provider.keys()):
        latest = latest_per_provider[p]
        all_recs = list(latest.values())
        ok_recs = [r for r in all_recs if r.get("status") == "ok"]
        err_count = len(all_recs) - len(ok_recs)
        retries_sum = sum(int(r.get("retries", 0) or 0) for r in all_recs)
        model_name = next((r.get("model", "") for r in ok_recs if r.get("model")), "N/A")

        latencies = sorted(
            float(r["client_latency_ms"])
            for r in ok_recs
            if r.get("client_latency_ms") is not None
        )
        llm_ms_vals = sorted(
            float((r.get("server_timing") or {}).get("llm_ms"))
            for r in ok_recs
            if (r.get("server_timing") or {}).get("llm_ms") is not None
        )
        onto_ms_vals = sorted(
            float((r.get("server_timing") or {}).get("labse_ontology_ms"))
            for r in ok_recs
            if (r.get("server_timing") or {}).get("labse_ontology_ms") is not None
        )
        tok_vals = [
            float((r.get("usage") or {}).get("total_tokens"))
            / max(1, int(r.get("batch_size") or 1))
            for r in ok_recs
            if (r.get("usage") or {}).get("total_tokens") is not None
        ]

        def fmt(v: Optional[float]) -> str:
            return "N/A" if v is None else f"{v:.1f}"

        mean_lat = round(statistics.mean(latencies), 2) if latencies else None
        p50_lat = percentile(latencies, 50)
        p95_lat = percentile(latencies, 95)
        p50_llm = percentile(llm_ms_vals, 50)
        p50_onto = percentile(onto_ms_vals, 50)
        avg_tok = round(statistics.mean(tok_vals), 1) if tok_vals else None

        md.append(
            f"| `{p}` | {model_name} | {len(ok_recs)}/{len(all_recs)} | {err_count} | {retries_sum} | "
            f"{fmt(mean_lat)} | {fmt(p50_lat)} | {fmt(p95_lat)} | {fmt(p50_llm)} | "
            f"{fmt(p50_onto)} | {fmt(avg_tok)} |\n"
        )
    md.append(
        "\n*Ghi chu: `chatgpt_plus_web` co `client_latency_ms = null`, "
        "khong dua vao so sanh toc do API. Voi `codex_cli`/`agy_cli`, latency va token "
        "moi cau la tong cua batch chia cho so cau trong batch; `batch_latency_ms` va "
        "usage batch van duoc luu trong JSONL.*\n\n"
    )

    # Bang 2: Phan tich rieng labse_pipeline (KB Retrieval vs LLM Suggestion)
    pipe_providers = [
        p for p in sorted(latest_per_provider.keys())
        if p in ("pipeline_labse", "pipeline_bge_m3")
    ]
    if pipe_providers:
        md.append(
            "## 2. Phan tich Pipeline Neuro-Symbolic "
            "(Tach rieng Truy xuat Kho vs Goi y LLM)\n\n"
        )
        md.append(
            "| Pipeline | OK | ONTOLOGY_V6 Hit | LLM Call | KB Exact (EN) | "
            "KB Near (EN) | KB Abstain | hard_onto_match (EN top1) | "
            "Filtered False Pos (EN) | OOV-Near-KB Coverage |\n"
        )
        md.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
        for p in pipe_providers:
            ok_recs = [r for r in latest_per_provider[p].values() if r.get("status") == "ok"]
            onto_hits = sum(1 for r in ok_recs if (r.get("parsed") or {}).get("source") == "ONTOLOGY_V6")
            llm_calls = sum(1 for r in ok_recs if (r.get("parsed") or {}).get("source") == "LLM")
            kb_exact = sum(1 for r in ok_recs if (r.get("parsed") or {}).get("kb_retrieved_tier") == "exact")
            kb_near = sum(1 for r in ok_recs if (r.get("parsed") or {}).get("kb_retrieved_tier") == "near")
            kb_abs = sum(1 for r in ok_recs if (r.get("parsed") or {}).get("kb_retrieved_tier") == "abstain")
            hard_top1 = sum(1 for r in ok_recs if (r.get("parsed") or {}).get("kb_top1_hard_onto_match"))
            filt_en = sum(len((r.get("parsed") or {}).get("kb_filtered_false_positives_en", [])) for r in ok_recs)

            near_kb_recs = [
                r for r in ok_recs
                if (ds_by_id.get(r["id"], {}).get("test_category") == "oov_near_kb")
            ]
            near_kb_cov = sum(
                1 for r in near_kb_recs
                if (r.get("parsed") or {}).get("kb_retrieved_tier") in ("exact", "near")
            )
            cov_str = f"{near_kb_cov}/{len(near_kb_recs)}" if near_kb_recs else "N/A"
            md.append(
                f"| `{p}` | {len(ok_recs)} | {onto_hits} | {llm_calls} | {kb_exact} | "
                f"{kb_near} | {kb_abs} | {hard_top1} | {filt_en} | {cov_str} |\n"
            )
        md.append(
            "\n*Ghi chu: 'KB Abstain' tren cac chu de moi ngoai kho phan anh gioi han "
            "do phu cua kho 200 cau hien tai, KHONG co nghia la tieng Anh khong co "
            "thanh ngu tuong duong.*\n\n"
        )

    # Bang 3: Chi so phu tu dong so voi tap tham chieu draft
    md.append(
        "## 3. Chi so phu: So khop chuoi voi tham chieu `draft` "
        "(KHONG thay the cham thu cong)\n\n"
    )
    md.append(
        "| Track | Co dap an (N) | Khop Exact/Near Idiom (phu) | "
        "Tu choi idiom tren nhom paraphrase_only |\n"
    )
    md.append("|---|---:|---:|---:|\n")
    for tn in track_names:
        tdata = all_tracks[tn]
        idiom_group_total = 0
        idiom_group_match = 0
        para_group_total = 0
        para_group_abstain = 0
        for rid, out in tdata.items():
            ds_row = ds_by_id.get(rid)
            if not ds_row:
                continue
            eq_type = ds_row.get("equivalence_type", "")
            cand = (out.get("en_idiom") or "").strip()
            if eq_type in ("exact_idiom", "near_idiom"):
                idiom_group_total += 1
                if aux_matches_reference(cand, split_pipes(ds_row.get("acceptable_en_idioms", ""))):
                    idiom_group_match += 1
            elif eq_type == "paraphrase_only":
                para_group_total += 1
                if not cand:
                    para_group_abstain += 1
        m_str = f"{idiom_group_match}/{idiom_group_total}" if idiom_group_total else "N/A"
        a_str = f"{para_group_abstain}/{para_group_total}" if para_group_total else "N/A"
        md.append(f"| `{tn}` | {len(tdata)} | {m_str} | {a_str} |\n")
    md.append("\n")

    # Bang 4: Cham thu cong an danh
    md.append("## 4. Danh gia thu cong an danh (Tieu chi chinh)\n\n")
    if args.human_scores:
        scored_path = Path(args.human_scores)
        h_key = Path(args.blind_key) if args.blind_key else key_path
        if not scored_path.exists() or not h_key.exists():
            md.append(
                "Trang thai: **PENDING** "
                "(khong tim thay file diem thu cong hoac blind_review_key.json).\n"
            )
        else:
            h_sum = aggregate_human_scores(scored_path, h_key)
            pending_n = (h_sum.get("_meta") or {}).get("pending_rows", 0)
            scored_tracks = {k: v for k, v in h_sum.items() if k != "_meta"}
            if not scored_tracks:
                md.append(
                    f"Trang thai: **PENDING** ({pending_n} dong chua cham; "
                    "KHONG tu dong gan diem 0).\n"
                )
            else:
                md.append(f"Dong chua cham (pending): {pending_n}\n\n")
                md.append(
                    "| Track | Da cham (N) | Nghia bong (1-5) | Tu nhien (1-5) | "
                    "Giu sac thai (1-5) | Loi dich nghia den (%) | Bia idiom (%) |\n"
                )
                md.append("|---|---:|---:|---:|---:|---:|---:|\n")
                for tn, st in scored_tracks.items():
                    md.append(
                        f"| `{tn}` | {st['scored_n']} | {st['figurative_mean']} | "
                        f"{st['naturalness_mean']} | {st['nuance_mean']} | "
                        f"{st['literal_error_rate']} | {st['hallucination_rate']} |\n"
                    )
    else:
        md.append(
            "Trang thai: **PENDING** — chua co file cham thu cong "
            "(KHONG gan diem 0 tu dong).\n"
            f"Hay mo `{sheet_path}`, cham an danh roi chay lai "
            "`report --human-scores <file_da_cham>.csv`.\n"
        )

    summary_path = reports_dir / "benchmark_summary.md"
    summary_path.write_text("".join(md), encoding="utf-8")
    print(f"OK: Da xuat bao cao tai {summary_path}")
    print(f"OK: Da xuat bang so sanh chi tiet tai {detail_path}")
    print(f"OK: Da xuat bang cham an danh tai {sheet_path} (khoa giai ma: {key_path})")
    return 0


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Benchmark V-Idiom labse_pipeline vs Groq/Gemini API & ChatGPT Plus Web"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_prep = sub.add_parser("prepare", help="Validate & kiem tra trung 50 cau + xuat 5 prompt ChatGPT")
    p_prep.add_argument("--dataset", default=str(DEFAULT_DATASET))
    p_prep.add_argument("--prompts-dir", default=str(DEFAULT_PROMPTS_DIR))
    p_prep.add_argument("--batch-size", type=int, default=10)
    p_prep.add_argument("--expected-count", type=int, default=50)
    p_prep.set_defaults(func=cmd_prepare)

    p_run = sub.add_parser("run", help="Chay benchmark qua HTTP cho cac provider duoc chon tuong minh")
    p_run.add_argument(
        "--providers",
        required=True,
        help=f"Danh sach provider cach nhau bang dau phay: {','.join(SUPPORTED_PROVIDERS)}",
    )
    p_run.add_argument("--dataset", default=str(DEFAULT_DATASET))
    p_run.add_argument("--output-dir", default=str(DEFAULT_RESULTS_DIR))
    p_run.add_argument("--env-file", default=None)
    p_run.add_argument("--limit", type=int, default=None)
    p_run.add_argument("--delay", type=float, default=None)
    p_run.add_argument("--timeout", type=float, default=None)
    p_run.add_argument("--max-retries", type=int, default=None)
    p_run.add_argument("--resume", action="store_true")
    p_run.set_defaults(func=cmd_run)

    p_imp = sub.add_parser("import-chatgpt", help="Nhap & kiem tra JSON copy tu ChatGPT Plus web")
    p_imp.add_argument("--input", nargs="+", required=True, help="File JSON hoac thu muc chua cac batch JSON")
    p_imp.add_argument("--model-label", required=True, help="Ten model hien thi tren giao dien ChatGPT Plus")
    p_imp.add_argument("--run-date", default=None, help="Ngay chay YYYY-MM-DD (mac dinh hom nay)")
    p_imp.add_argument("--dataset", default=str(DEFAULT_DATASET))
    p_imp.add_argument("--output", default=str(DEFAULT_RESULTS_DIR / "chatgpt_plus_web.jsonl"))
    p_imp.add_argument("--allow-partial", action="store_true")
    p_imp.set_defaults(func=cmd_import_chatgpt)

    p_rep = sub.add_parser("report", help="Tong hop bao cao, xuat bang cham an danh & tinh diem thu cong")
    p_rep.add_argument("--dataset", default=str(DEFAULT_DATASET))
    p_rep.add_argument("--results-dir", default=str(DEFAULT_RESULTS_DIR))
    p_rep.add_argument("--reports-dir", default=str(DEFAULT_REPORTS_DIR))
    p_rep.add_argument("--human-scores", default=None)
    p_rep.add_argument("--blind-key", default=None)
    p_rep.add_argument("--seed", type=int, default=42)
    p_rep.set_defaults(func=cmd_report)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
