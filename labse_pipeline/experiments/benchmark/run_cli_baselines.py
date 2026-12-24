#!/usr/bin/env python3
"""Benchmark Vietnamese idiom translation through authenticated Codex and AGY CLIs.

The runner uses the user's existing CLI subscriptions instead of API keys. Requests are
batched to amortize the large fixed agent context. It writes the same JSONL record shape
used by benchmark_cli.py, so the existing report command can compare these providers.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

BENCHMARK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCHMARK_DIR))

import benchmark_cli as cli  # noqa: E402

SUPPORTED_CLI_PROVIDERS = ("codex_cli", "agy_cli")


def build_batch_prompt(items: Sequence[Dict[str, str]]) -> str:
    payload = [{"id": item["id"], "vi_idiom": item["vi_idiom"]} for item in items]
    return (
        "Do not use tools, browse the web, inspect files, or modify the workspace. "
        "Perform only the linguistic task below.\n\n"
        f"{cli.DIRECT_SYSTEM_PROMPT}\n\n"
        "Translate and analyze every Vietnamese idiom/proverb in the JSON input. "
        "Return only one JSON object with exactly one top-level key named items. "
        "The items value must be an array in the same order. Each array object must contain exactly: "
        "id, vi_idiom, has_en_idiom, en_idiom, en_translation, vi_meaning, literal_warning. "
        "Keep id and vi_idiom exactly as provided.\n\n"
        "Input:\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
    )


def build_batch_schema(item_count: int) -> Dict[str, Any]:
    item_schema = {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "id",
            "vi_idiom",
            "has_en_idiom",
            "en_idiom",
            "en_translation",
            "vi_meaning",
            "literal_warning",
        ],
        "properties": {
            "id": {"type": "string"},
            "vi_idiom": {"type": "string"},
            "has_en_idiom": {"type": "boolean"},
            "en_idiom": {"type": "string"},
            "en_translation": {"type": "string"},
            "vi_meaning": {"type": "string"},
            "literal_warning": {"type": "string"},
        },
    }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "additionalProperties": False,
        "required": ["items"],
        "properties": {
            "items": {
                "type": "array",
                "minItems": item_count,
                "maxItems": item_count,
                "items": item_schema,
            }
        },
    }


def parse_codex_usage(output: str) -> Optional[Dict[str, int]]:
    match = re.search(r"tokens used\s*([\d,]+)", output, flags=re.IGNORECASE)
    if not match:
        return None
    return {"total_tokens": int(match.group(1).replace(",", ""))}


def parse_agy_envelope(stdout: str) -> Tuple[Any, Optional[Dict[str, Any]], Optional[str]]:
    envelope = json.loads(stdout)
    if not isinstance(envelope, dict):
        raise ValueError("AGY output envelope is not a JSON object")
    if envelope.get("status") not in (None, "SUCCESS"):
        raise RuntimeError(str(envelope.get("error") or envelope.get("status")))
    structured = envelope.get("structured_output")
    if structured is None:
        structured = cli.parse_json_from_text(str(envelope.get("response") or ""))
    usage = envelope.get("usage") if isinstance(envelope.get("usage"), dict) else None
    conversation_id = str(envelope.get("conversation_id") or "") or None
    return structured, usage, conversation_id


def validate_batch_output(
    raw_output: Any, items: Sequence[Dict[str, str]]
) -> List[Dict[str, Any]]:
    if isinstance(raw_output, dict):
        raw_output = raw_output.get("items")
    if not isinstance(raw_output, list):
        raise ValueError("CLI structured output must contain an items JSON array")
    if len(raw_output) != len(items):
        raise ValueError(
            f"CLI returned {len(raw_output)} items; expected {len(items)}"
        )

    expected = {item["id"]: item for item in items}
    parsed_by_id: Dict[str, Dict[str, Any]] = {}
    for obj in raw_output:
        if not isinstance(obj, dict):
            raise ValueError("CLI array contains a non-object item")
        rid = str(obj.get("id") or "").strip()
        if rid not in expected:
            raise ValueError(f"CLI returned unknown id: {rid!r}")
        if rid in parsed_by_id:
            raise ValueError(f"CLI returned duplicate id: {rid}")
        expected_vi = expected[rid]["vi_idiom"]
        parsed = cli.normalize_direct_llm_parsed(obj, rid, expected_vi)
        if parsed["id"] != rid or parsed["vi_idiom"] != expected_vi:
            raise ValueError(f"CLI changed id or vi_idiom for {rid}")
        if not parsed["en_translation"] or not parsed["vi_meaning"]:
            raise ValueError(f"CLI omitted required translation/meaning for {rid}")
        parsed_by_id[rid] = parsed

    return [parsed_by_id[item["id"]] for item in items]


def _run_subprocess(
    args: Sequence[str], *, input_text: Optional[str], timeout_s: float, cwd: Path
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(args),
        input=input_text,
        text=True,
        capture_output=True,
        timeout=timeout_s,
        cwd=str(cwd),
        check=False,
    )


def run_codex_batch(
    items: Sequence[Dict[str, str]], cfg: Dict[str, str], timeout_s: float
) -> Tuple[List[Dict[str, Any]], float, Optional[Dict[str, Any]], Dict[str, Any]]:
    binary = (cfg.get("CODEX_CLI_BIN") or "codex").strip()
    model = (cfg.get("CODEX_CLI_MODEL") or "gpt-6.1-sol").strip()
    effort = (cfg.get("CODEX_CLI_REASONING_EFFORT") or "medium").strip()
    if shutil.which(binary) is None:
        raise RuntimeError(f"Cannot find Codex CLI binary: {binary}")

    prompt = build_batch_prompt(items)
    schema = build_batch_schema(len(items))
    with tempfile.TemporaryDirectory(prefix="idiom-codex-") as tmp:
        tmp_path = Path(tmp)
        schema_path = tmp_path / "schema.json"
        output_path = tmp_path / "result.json"
        schema_path.write_text(json.dumps(schema, ensure_ascii=False), encoding="utf-8")
        args = [
            binary,
            "exec",
            "--ephemeral",
            "--sandbox",
            "read-only",
            "--ignore-rules",
            "--model",
            model,
            "-c",
            f'model_reasoning_effort="{effort}"',
            "--output-schema",
            str(schema_path),
            "--output-last-message",
            str(output_path),
            "-",
        ]
        started = time.perf_counter()
        proc = _run_subprocess(args, input_text=prompt, timeout_s=timeout_s, cwd=cli.REPO_ROOT)
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        combined_log = f"{proc.stdout}\n{proc.stderr}"
        if proc.returncode != 0:
            clean_error = combined_log.strip()[-2000:]
            raise RuntimeError(f"Codex CLI exited {proc.returncode}: {clean_error}")
        if not output_path.exists():
            raise RuntimeError("Codex CLI did not create --output-last-message file")
        raw = cli.parse_json_from_text(output_path.read_text(encoding="utf-8"))
        parsed = validate_batch_output(raw, items)
        usage = parse_codex_usage(combined_log)
        meta = {"model": model, "reasoning_effort": effort}
        return parsed, elapsed_ms, usage, meta


def run_agy_batch(
    items: Sequence[Dict[str, str]], cfg: Dict[str, str], timeout_s: float
) -> Tuple[List[Dict[str, Any]], float, Optional[Dict[str, Any]], Dict[str, Any]]:
    binary = (cfg.get("AGY_CLI_BIN") or "agy").strip()
    model = (cfg.get("AGY_CLI_MODEL") or "gemini-4-neon-high").strip()
    effort = (cfg.get("AGY_CLI_EFFORT") or "high").strip()
    if shutil.which(binary) is None:
        raise RuntimeError(f"Cannot find AGY CLI binary: {binary}")

    prompt = build_batch_prompt(items)
    schema = build_batch_schema(len(items))
    with tempfile.TemporaryDirectory(prefix="idiom-agy-") as tmp:
        schema_path = Path(tmp) / "schema.json"
        schema_path.write_text(json.dumps(schema, ensure_ascii=False), encoding="utf-8")
        args = [
            binary,
            "--print",
            prompt,
            "--model",
            model,
            "--effort",
            effort,
            "--mode",
            "plan",
            "--disable-slash-commands",
            "--output-format",
            "json",
            "--json-schema",
            str(schema_path),
            "--print-timeout",
            f"{max(1, int(timeout_s))}s",
        ]
        started = time.perf_counter()
        proc = _run_subprocess(args, input_text=None, timeout_s=timeout_s + 15, cwd=cli.REPO_ROOT)
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        if proc.returncode != 0:
            clean_error = f"{proc.stdout}\n{proc.stderr}".strip()[-2000:]
            raise RuntimeError(f"AGY CLI exited {proc.returncode}: {clean_error}")
        raw, usage, conversation_id = parse_agy_envelope(proc.stdout)
        parsed = validate_batch_output(raw, items)
        meta = {
            "model": model,
            "reasoning_effort": effort,
            "conversation_id": conversation_id,
        }
        return parsed, elapsed_ms, usage, meta


def run_provider_batch(
    provider: str,
    items: Sequence[Dict[str, str]],
    cfg: Dict[str, str],
    timeout_s: float,
) -> Tuple[List[Dict[str, Any]], float, Optional[Dict[str, Any]], Dict[str, Any]]:
    if provider == "codex_cli":
        return run_codex_batch(items, cfg, timeout_s)
    if provider == "agy_cli":
        return run_agy_batch(items, cfg, timeout_s)
    raise ValueError(f"Unsupported CLI provider: {provider}")


def make_records(
    provider: str,
    items: Sequence[Dict[str, str]],
    parsed_items: Sequence[Dict[str, Any]],
    batch_latency_ms: float,
    usage: Optional[Dict[str, Any]],
    meta: Dict[str, Any],
    batch_number: int,
) -> List[Dict[str, Any]]:
    amortized_ms = round(batch_latency_ms / max(1, len(items)), 2)
    timestamp = dt.datetime.now(dt.timezone.utc).isoformat()
    records: List[Dict[str, Any]] = []
    for item, parsed in zip(items, parsed_items):
        records.append(
            {
                "id": item["id"],
                "vi_idiom": item["vi_idiom"],
                "topic": item.get("topic", ""),
                "provider": provider,
                "model": meta.get("model", ""),
                "timestamp_utc": timestamp,
                "status": "ok",
                "error": None,
                "retries": 0,
                "http_status": None,
                "client_latency_ms": amortized_ms,
                "batch_latency_ms": batch_latency_ms,
                "batch_number": batch_number,
                "batch_size": len(items),
                "server_timing": None,
                "usage": usage,
                "parsed": parsed,
                "raw_response": {
                    "transport": "authenticated_cli",
                    "reasoning_effort": meta.get("reasoning_effort"),
                    "conversation_id": meta.get("conversation_id"),
                },
            }
        )
    return records


def make_error_records(
    provider: str,
    items: Sequence[Dict[str, str]],
    error: str,
    batch_number: int,
    model: str,
) -> List[Dict[str, Any]]:
    timestamp = dt.datetime.now(dt.timezone.utc).isoformat()
    return [
        {
            "id": item["id"],
            "vi_idiom": item["vi_idiom"],
            "topic": item.get("topic", ""),
            "provider": provider,
            "model": model,
            "timestamp_utc": timestamp,
            "status": "error",
            "error": error[:2000],
            "retries": 0,
            "http_status": None,
            "client_latency_ms": None,
            "batch_latency_ms": None,
            "batch_number": batch_number,
            "batch_size": len(items),
            "server_timing": None,
            "usage": None,
            "parsed": None,
            "raw_response": {"transport": "authenticated_cli"},
        }
        for item in items
    ]


def chunked(items: Sequence[Dict[str, str]], size: int) -> List[List[Dict[str, str]]]:
    return [list(items[i : i + size]) for i in range(0, len(items), size)]


def run(args: argparse.Namespace) -> int:
    cfg = cli.load_config(Path(args.env_file) if args.env_file else None)
    providers = [p.strip() for p in args.providers.split(",") if p.strip()]
    invalid = [p for p in providers if p not in SUPPORTED_CLI_PROVIDERS]
    if invalid:
        print(f"Unsupported providers: {invalid}", file=sys.stderr)
        return 2

    rows = cli.load_dataset(Path(args.dataset))
    if args.limit and args.limit > 0:
        rows = rows[: args.limit]
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    batch_size = args.batch_size or cli.get_cfg_int(cfg, "CLI_BENCHMARK_BATCH_SIZE", 10)
    timeout_s = args.timeout or cli.get_cfg_float(cfg, "CLI_BENCHMARK_TIMEOUT_S", 600.0)
    if batch_size < 1:
        print("batch-size must be >= 1", file=sys.stderr)
        return 2

    overall_errors = 0
    for provider in providers:
        output_path = output_dir / f"{provider}.jsonl"
        existing = cli.load_jsonl_latest_by_id(output_path) if args.resume else {}
        pending = [
            row for row in rows
            if not (args.resume and existing.get(row["id"], {}).get("status") == "ok")
        ]
        mode = "a" if args.resume else "w"
        model_key = "CODEX_CLI_MODEL" if provider == "codex_cli" else "AGY_CLI_MODEL"
        default_model = "gpt-6.1-sol" if provider == "codex_cli" else "gemini-4-neon-high"
        model = (cfg.get(model_key) or default_model).strip()
        batches = chunked(pending, batch_size)
        print(
            f"[{provider}] model={model}, pending={len(pending)}, "
            f"batches={len(batches)}, batch_size={batch_size}"
        )
        with open(output_path, mode, encoding="utf-8") as out:
            for batch_number, batch in enumerate(batches, 1):
                ids = f"{batch[0]['id']}..{batch[-1]['id']}"
                try:
                    parsed, elapsed_ms, usage, meta = run_provider_batch(
                        provider, batch, cfg, timeout_s
                    )
                    records = make_records(
                        provider,
                        batch,
                        parsed,
                        elapsed_ms,
                        usage,
                        meta,
                        batch_number,
                    )
                    token_text = (
                        str((usage or {}).get("total_tokens") or (usage or {}).get("totalTokens") or "N/A")
                    )
                    print(
                        f"[{provider}] batch {batch_number}/{len(batches)} {ids} OK "
                        f"- {elapsed_ms} ms, tokens={token_text}"
                    )
                except (subprocess.TimeoutExpired, Exception) as exc:
                    overall_errors += len(batch)
                    print(
                        f"[{provider}] batch {batch_number}/{len(batches)} {ids} ERROR: {exc}",
                        file=sys.stderr,
                    )
                    records = make_error_records(
                        provider, batch, str(exc), batch_number, model
                    )
                for record in records:
                    out.write(json.dumps(record, ensure_ascii=False) + "\n")
                out.flush()
        print(f"[{provider}] wrote {output_path}")

    return 0 if overall_errors == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Benchmark authenticated Codex and AGY CLIs in token-efficient batches"
    )
    parser.add_argument(
        "--providers",
        default="codex_cli,agy_cli",
        help="Comma-separated: codex_cli,agy_cli",
    )
    parser.add_argument("--dataset", default=str(cli.DEFAULT_DATASET))
    parser.add_argument("--output-dir", default=str(cli.DEFAULT_RESULTS_DIR))
    parser.add_argument("--env-file", default=None)
    parser.add_argument("--batch-size", type=int, default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--timeout", type=float, default=None)
    parser.add_argument("--resume", action="store_true")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
