# Five-fold Hybrid Holdout (200 idioms)

- Model: `sentence-transformers/LaBSE`
- Records: 200/200 successful
- Lookup leaks: 0
- Accepted coverage: 100.0%
- Recall@1: 88.0%
- Recall@3: 100.0%
- Recall@5: 100.0%
- MRR: 0.9383
- Mean latency: 101.91 ms
- P50 latency: 83.19 ms
- P95 latency: 238.44 ms

Held-out Vietnamese records are removed before vectorization and lookup. All English candidates remain available. The query uses the annotated Vietnamese gloss and BC/HD/KQ/MD frame, but never the English gloss/reference. Therefore this is an oracle-annotation upper bound for the Hybrid retrieval core, not a direct end-to-end comparison with raw-prompt LLMs.
