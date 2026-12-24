#!/usr/bin/env python3
"""Five-fold holdout evaluation for the LaBSE + Ontology retrieval core.

Each fold removes the held-out Vietnamese records from lookup and the vector corpus,
while retaining all English candidates. Queries use only the annotated Vietnamese gloss
and BC/HD/KQ/MD frame; the English reference text is never used to build the query.
This isolates the retrieval method as an oracle-annotation upper bound and preserves the
required order: lookup miss -> frame_and_gloss vectorization -> Ontology -> Hybrid score.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import random
import re
import statistics
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set

BENCHMARK_DIR = Path(__file__).resolve().parent
LABSE_DIR = BENCHMARK_DIR.parent.parent
REPO_ROOT = LABSE_DIR.parent
DEFAULT_DATASET = LABSE_DIR / "data" / "200_idioms-v5.csv"
DEFAULT_OUTPUT_DIR = BENCHMARK_DIR / "results" / "holdout_200" / "hybrid"


def normalize_en(text: str) -> str:
    value = unicodedata.normalize("NFC", text or "")
    value = value.replace("’", "'").replace("‘", "'").replace("_", " ")
    value = re.sub(r"[^a-zA-Z0-9'\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip().casefold()


def make_folds(total: int, n_folds: int = 5, seed: int = 42) -> List[List[int]]:
    if total < 1:
        raise ValueError("total must be >= 1")
    if n_folds < 2 or n_folds > total:
        raise ValueError("n_folds must be between 2 and total")
    indices = list(range(total))
    random.Random(seed).shuffle(indices)
    base, remainder = divmod(total, n_folds)
    folds: List[List[int]] = []
    start = 0
    for fold_idx in range(n_folds):
        size = base + (1 if fold_idx < remainder else 0)
        folds.append(sorted(indices[start : start + size]))
        start += size
    return folds


def filter_records_for_fold(
    records: Sequence[Dict[str, Any]], heldout_row_ids: Set[int]
) -> List[Dict[str, Any]]:
    return [
        dict(record)
        for record in records
        if not (
            str(record.get("lang") or "").lower() == "vi"
            and int(record.get("row_id") or 0) in heldout_row_ids
        )
    ]


def accepted_english_candidates(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    accepted: List[Dict[str, Any]] = []
    for tier, key in (("exact", "exact_synonyms"), ("near", "near_synonyms")):
        for candidate in result.get(key) or []:
            if str(candidate.get("lang") or "").lower() != "en":
                continue
            compact = dict(candidate)
            compact["retrieval_tier"] = tier
            accepted.append(compact)
    return accepted


def rank_reference_en(result: Dict[str, Any], reference_en: str) -> Dict[str, Any]:
    candidates = accepted_english_candidates(result)
    reference_norm = normalize_en(reference_en)
    rank: Optional[int] = None
    matched_tier = "abstain"
    for idx, candidate in enumerate(candidates, 1):
        if normalize_en(str(candidate.get("idiom") or "")) == reference_norm:
            rank = idx
            matched_tier = str(candidate.get("retrieval_tier") or "")
            break
    top1 = str(candidates[0].get("idiom") or "") if candidates else ""
    return {
        "rank": rank,
        "tier": matched_tier if rank is not None else (candidates[0]["retrieval_tier"] if candidates else "abstain"),
        "top1": top1,
        "top1_correct": bool(candidates and normalize_en(top1) == reference_norm),
        "accepted_count": len(candidates),
        "hard_top1": bool(candidates and candidates[0].get("hard_onto_match")),
        "candidates": candidates,
    }


def load_source_rows(path: Path) -> List[Dict[str, str]]:
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        rows = [
            {key: (value or "").strip() for key, value in row.items() if key is not None}
            for row in csv.DictReader(handle)
        ]
    required = {
        "Thành Ngữ Việt Nam",
        "Giải nghĩa tiếng Việt",
        "Bối cảnh",
        "Mục đích",
        "Hành động",
        "Kết quả",
        "Thành ngữ Tiếng Anh",
    }
    missing = required.difference(rows[0].keys() if rows else set())
    if missing:
        raise ValueError(f"Dataset missing columns: {sorted(missing)}")
    return rows


def percentile(values: Sequence[float], pct: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(float(value) for value in values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    position = (len(ordered) - 1) * pct / 100.0
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return round(ordered[lower], 2)
    value = ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)
    return round(value, 2)


def summarize(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    successful = [record for record in records if record.get("status") == "ok"]
    ranks = [int(record["reference_rank"]) for record in successful if record.get("reference_rank")]
    latencies = [float(record["latency_ms"]) for record in successful]
    return {
        "n": len(records),
        "ok": len(successful),
        "errors": len(records) - len(successful),
        "lookup_leaks": sum(bool(record.get("lookup_leak")) for record in records),
        "accepted_coverage": round(
            sum(bool(record.get("retrieved_en_top1")) for record in successful) / max(1, len(successful)), 4
        ),
        "recall_at_1": round(sum(rank <= 1 for rank in ranks) / max(1, len(successful)), 4),
        "recall_at_3": round(sum(rank <= 3 for rank in ranks) / max(1, len(successful)), 4),
        "recall_at_5": round(sum(rank <= 5 for rank in ranks) / max(1, len(successful)), 4),
        "mrr": round(sum(1.0 / rank for rank in ranks) / max(1, len(successful)), 4),
        "reference_found": len(ranks),
        "exact_top1": sum(record.get("retrieved_tier") == "exact" for record in successful),
        "near_top1": sum(record.get("retrieved_tier") == "near" for record in successful),
        "abstain": sum(record.get("retrieved_tier") == "abstain" for record in successful),
        "hard_top1": sum(bool(record.get("hard_top1")) for record in successful),
        "latency_mean_ms": round(statistics.mean(latencies), 2) if latencies else None,
        "latency_p50_ms": percentile(latencies, 50),
        "latency_p95_ms": percentile(latencies, 95),
    }


def _precompute_fold_embeddings(engine: Any) -> None:
    from core.text_builder import build_labse_input

    engine.embeddings_cache = {}
    for mode in ("frame_and_gloss", "gloss_only", "raw_and_frame", "raw_only"):
        texts = [
            build_labse_input(
                idiom_surface=record["idiom"],
                gloss=record["gloss"],
                bc=record["bc"],
                hd=record["hd"],
                kq=record["kq"],
                md=record["md"],
                lang=record["lang"],
                mode=mode,
            )
            for record in engine.records
        ]
        engine.embeddings_cache[mode] = engine.encode_texts(texts)


def run_holdout(args: argparse.Namespace) -> int:
    sys.path.insert(0, str(LABSE_DIR))
    from core.labse_engine import LaBSEOntologyEngine

    dataset_path = Path(args.dataset)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    rows = load_source_rows(dataset_path)
    folds = make_folds(len(rows), args.folds, args.seed)

    engine = LaBSEOntologyEngine(model_name=args.model, csv_path=dataset_path)
    engine._ensure_model()
    original_records = [dict(record) for record in engine.records]
    all_records: List[Dict[str, Any]] = []

    results_path = output_dir / "hybrid_holdout_oracle_vi.jsonl"
    with open(results_path, "w", encoding="utf-8") as output:
        for fold_number, test_indices in enumerate(folds, 1):
            heldout_row_ids = {index + 1 for index in test_indices}
            engine.records = filter_records_for_fold(original_records, heldout_row_ids)
            _precompute_fold_embeddings(engine)
            print(
                f"[fold {fold_number}/{len(folds)}] test={len(test_indices)}, "
                f"corpus={len(engine.records)} (held-out VI removed; EN retained)"
            )

            for item_number, row_index in enumerate(test_indices, 1):
                row = rows[row_index]
                vi_idiom = row["Thành Ngữ Việt Nam"]
                reference_en = row["Thành ngữ Tiếng Anh"]
                lookup_leak = engine.lookup_ontology_record(vi_idiom) is not None
                started = time.perf_counter()
                try:
                    result = engine.match_idiom(
                        idiom_surface=vi_idiom,
                        gloss_vi=row["Giải nghĩa tiếng Việt"],
                        gloss_en="",
                        bc=row["Bối cảnh"],
                        hd=row["Hành động"],
                        kq=row["Kết quả"],
                        md=row["Mục đích"],
                        lang="vi",
                        mode="frame_and_gloss",
                        top_k=args.top_k,
                    )
                    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
                    ranked = rank_reference_en(result, reference_en)
                    record = {
                        "id": f"V5_{row_index + 1:03d}",
                        "row_id": row_index + 1,
                        "fold": fold_number,
                        "vi_idiom": vi_idiom,
                        "reference_en": reference_en,
                        "provider": "pipeline_labse_holdout_oracle_vi",
                        "model": args.model,
                        "annotation_mode": "gold_vi_gloss_and_frame_no_en_gloss",
                        "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                        "status": "ok",
                        "error": None,
                        "lookup_leak": lookup_leak,
                        "latency_ms": elapsed_ms,
                        "retrieved_en_top1": ranked["top1"],
                        "retrieved_tier": ranked["tier"],
                        "reference_rank": ranked["rank"],
                        "top1_correct": ranked["top1_correct"],
                        "accepted_en_count": ranked["accepted_count"],
                        "hard_top1": ranked["hard_top1"],
                        "recall_at_1": bool(ranked["rank"] and ranked["rank"] <= 1),
                        "recall_at_3": bool(ranked["rank"] and ranked["rank"] <= 3),
                        "recall_at_5": bool(ranked["rank"] and ranked["rank"] <= 5),
                        "accepted_en_candidates": ranked["candidates"],
                        "query_frame": result.get("query_frame"),
                    }
                except Exception as exc:
                    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
                    record = {
                        "id": f"V5_{row_index + 1:03d}",
                        "row_id": row_index + 1,
                        "fold": fold_number,
                        "vi_idiom": vi_idiom,
                        "reference_en": reference_en,
                        "provider": "pipeline_labse_holdout_oracle_vi",
                        "model": args.model,
                        "annotation_mode": "gold_vi_gloss_and_frame_no_en_gloss",
                        "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                        "status": "error",
                        "error": str(exc),
                        "lookup_leak": lookup_leak,
                        "latency_ms": elapsed_ms,
                    }
                all_records.append(record)
                output.write(json.dumps(record, ensure_ascii=False) + "\n")
                output.flush()
                print(
                    f"[fold {fold_number}] {item_number}/{len(test_indices)} "
                    f"{record['id']} {record['status']} rank={record.get('reference_rank')}"
                )

    engine.records = original_records
    engine.embeddings_cache = {}
    summary = summarize(all_records)
    summary.update(
        {
            "dataset": str(dataset_path),
            "model": args.model,
            "folds": args.folds,
            "seed": args.seed,
            "method": "Remove held-out Vietnamese records; retain English candidates; query with annotated Vietnamese gloss and frame only.",
            "caveat": "Oracle-annotation retrieval upper bound, not an end-to-end raw-text translation score.",
        }
    )
    summary_path = output_dir / "hybrid_holdout_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown_path = output_dir / "hybrid_holdout_summary.md"
    markdown_path.write_text(
        "# Five-fold Hybrid Holdout (200 idioms)\n\n"
        f"- Model: `{args.model}`\n"
        f"- Records: {summary['ok']}/{summary['n']} successful\n"
        f"- Lookup leaks: {summary['lookup_leaks']}\n"
        f"- Accepted coverage: {summary['accepted_coverage']:.1%}\n"
        f"- Recall@1: {summary['recall_at_1']:.1%}\n"
        f"- Recall@3: {summary['recall_at_3']:.1%}\n"
        f"- Recall@5: {summary['recall_at_5']:.1%}\n"
        f"- MRR: {summary['mrr']:.4f}\n"
        f"- Mean latency: {summary['latency_mean_ms']} ms\n"
        f"- P50 latency: {summary['latency_p50_ms']} ms\n"
        f"- P95 latency: {summary['latency_p95_ms']} ms\n\n"
        "Held-out Vietnamese records are removed before vectorization and lookup. All English candidates remain available. "
        "The query uses the annotated Vietnamese gloss and BC/HD/KQ/MD frame, but never the English gloss/reference. "
        "Therefore this is an oracle-annotation upper bound for the Hybrid retrieval core, not a direct end-to-end comparison with raw-prompt LLMs.\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Results: {results_path}")
    print(f"Summary: {summary_path}")
    return 0 if summary["errors"] == 0 and summary["lookup_leaks"] == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Five-fold holdout for LaBSE + Ontology retrieval")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--model", default="sentence-transformers/LaBSE")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--top-k", type=int, default=50)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run_holdout(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
