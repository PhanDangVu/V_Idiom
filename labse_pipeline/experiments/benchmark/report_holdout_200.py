#!/usr/bin/env python3
"""Build a three-system report for the 200-item holdout experiment."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

BENCHMARK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCHMARK_DIR))

import benchmark_cli as cli  # noqa: E402

DEFAULT_DATASET = cli.LABSE_DIR / "data" / "200_idioms-v5.csv"
DEFAULT_RESULTS_DIR = cli.DEFAULT_RESULTS_DIR / "holdout_200"


def direct_metrics(
    records: Dict[str, Dict[str, Any]], dataset: Dict[str, Dict[str, str]]
) -> Dict[str, Any]:
    ok = [record for record in records.values() if record.get("status") == "ok"]
    latencies = [
        float(record["client_latency_ms"])
        for record in ok
        if record.get("client_latency_ms") is not None
    ]
    exact_match = 0
    covered = 0
    for rid, record in ((rid, record) for rid, record in records.items() if record.get("status") == "ok"):
        parsed = record.get("parsed") or {}
        candidate = str(parsed.get("en_idiom") or "").strip()
        if candidate:
            covered += 1
        references = cli.split_pipes((dataset.get(rid) or {}).get("acceptable_en_idioms", ""))
        if cli.aux_matches_reference(candidate, references):
            exact_match += 1
    return {
        "ok": len(ok),
        "errors": len(records) - len(ok),
        "exact_match": exact_match,
        "coverage": round(covered / max(1, len(ok)), 4),
        "precision_when_covered": round(exact_match / max(1, covered), 4),
        "latency_mean_ms": round(statistics.mean(latencies), 2) if latencies else None,
        "latency_p50_ms": cli.percentile(sorted(latencies), 50),
        "latency_p95_ms": cli.percentile(sorted(latencies), 95),
    }


def hybrid_metrics(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    ok = [record for record in records if record.get("status") == "ok"]
    latencies = [float(record["latency_ms"]) for record in ok]
    covered = sum(bool(record.get("retrieved_en_top1")) for record in ok)
    exact_match = sum(bool(record.get("top1_correct")) for record in ok)
    return {
        "ok": len(ok),
        "errors": len(records) - len(ok),
        "exact_match": exact_match,
        "coverage": round(covered / max(1, len(ok)), 4),
        "precision_when_covered": round(exact_match / max(1, covered), 4),
        "latency_mean_ms": round(statistics.mean(latencies), 2) if latencies else None,
        "latency_p50_ms": cli.percentile(sorted(latencies), 50),
        "latency_p95_ms": cli.percentile(sorted(latencies), 95),
    }


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                records.append(json.loads(line))
    return records


def build_tracks(
    codex: Dict[str, Dict[str, Any]],
    agy: Dict[str, Dict[str, Any]],
    hybrid: Sequence[Dict[str, Any]],
) -> Dict[str, Dict[str, Dict[str, str]]]:
    tracks: Dict[str, Dict[str, Dict[str, str]]] = {}
    for name, latest in (("codex_cli", codex), ("agy_cli", agy)):
        track: Dict[str, Dict[str, str]] = {}
        for rid, record in latest.items():
            if record.get("status") != "ok":
                continue
            parsed = record.get("parsed") or {}
            track[rid] = {
                "en_idiom": str(parsed.get("en_idiom") or ""),
                "en_translation": str(parsed.get("en_translation") or ""),
                "flag": f"has_en_idiom={parsed.get('has_en_idiom', False)}",
            }
        tracks[name] = track

    hybrid_track: Dict[str, Dict[str, str]] = {}
    for record in hybrid:
        if record.get("status") != "ok":
            continue
        hybrid_track[str(record["id"])] = {
            "en_idiom": str(record.get("retrieved_en_top1") or ""),
            "en_translation": "",
            "flag": (
                f"holdout_oracle_vi|tier={record.get('retrieved_tier')}|"
                f"rank={record.get('reference_rank')}|hard={record.get('hard_top1')}"
            ),
        }
    tracks["hybrid_holdout_oracle_vi"] = hybrid_track
    return tracks


def run(args: argparse.Namespace) -> int:
    dataset_rows = cli.load_dataset(Path(args.dataset))
    dataset = {row["id"]: row for row in dataset_rows}
    results_dir = Path(args.results_dir)
    direct_dir = results_dir / "direct_llm"
    hybrid_path = results_dir / "hybrid" / "hybrid_holdout_oracle_vi.jsonl"
    codex_path = direct_dir / "codex_cli.jsonl"
    agy_path = direct_dir / "agy_cli.jsonl"
    missing = [path for path in (codex_path, agy_path, hybrid_path) if not path.exists()]
    if missing:
        print(f"Missing result files: {[str(path) for path in missing]}", file=sys.stderr)
        return 2

    codex = cli.load_jsonl_latest_by_id(codex_path)
    agy = cli.load_jsonl_latest_by_id(agy_path)
    hybrid = load_jsonl(hybrid_path)
    systems = {
        "Codex CLI (gpt-6.1-sol)": direct_metrics(codex, dataset),
        "AGY CLI (gemini-4-neon-high)": direct_metrics(agy, dataset),
        "Hybrid 5-fold (oracle VI frame/gloss)": hybrid_metrics(hybrid),
    }

    reports_dir = results_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    tracks = build_tracks(codex, agy, hybrid)
    sheet_path, key_path = cli.generate_blind_review_files(
        dataset_rows, tracks, reports_dir / "blind_main_3", seed=args.seed
    )

    summary_json = reports_dir / "holdout_200_comparison.json"
    summary_json.write_text(
        json.dumps(
            {
                "dataset": str(args.dataset),
                "systems": systems,
                "hybrid_protocol": (
                    "5-fold: remove held-out Vietnamese records, retain English candidates, "
                    "use annotated Vietnamese gloss/frame only, then vectorize and apply Ontology/Hybrid."
                ),
                "caveat": (
                    "Hybrid is an oracle-annotation retrieval upper bound; Codex/AGY receive raw idioms. "
                    "Exact string match is auxiliary; blind human review is the final quality measure."
                ),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    markdown = [
        "# Comparison on 200 existing idioms\n\n",
        "| System | OK | Mean ms/item | P50 | P95 | Exact reference string | Output coverage | Precision when covered |\n",
        "|---|---:|---:|---:|---:|---:|---:|---:|\n",
    ]
    for name, metrics in systems.items():
        markdown.append(
            f"| {name} | {metrics['ok']}/200 | {metrics['latency_mean_ms']} | "
            f"{metrics['latency_p50_ms']} | {metrics['latency_p95_ms']} | "
            f"{metrics['exact_match']}/200 | {metrics['coverage']:.1%} | "
            f"{metrics['precision_when_covered']:.1%} |\n"
        )
    markdown.extend(
        [
            "\nHybrid protocol: held-out Vietnamese records are removed before lookup and vectorization; "
            "all English candidates remain. The query uses annotated Vietnamese gloss and BC/HD/KQ/MD, "
            "but never the English reference text. This is an oracle-annotation upper bound for retrieval, "
            "not a fully end-to-end raw-text comparison.\n\n",
            f"Blind review sheet: `{sheet_path}`\n",
            f"Blind key: `{key_path}`\n",
        ]
    )
    summary_md = reports_dir / "holdout_200_comparison.md"
    summary_md.write_text("".join(markdown), encoding="utf-8")
    print(summary_md.read_text(encoding="utf-8"))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compare Codex, AGY, and Hybrid on 200 idioms")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET))
    parser.add_argument("--results-dir", default=str(DEFAULT_RESULTS_DIR))
    parser.add_argument("--seed", type=int, default=42)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
