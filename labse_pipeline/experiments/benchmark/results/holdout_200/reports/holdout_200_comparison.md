# Comparison on 200 existing idioms

| System | OK | Mean ms/item | P50 | P95 | Exact reference string | Output coverage | Precision when covered |
|---|---:|---:|---:|---:|---:|---:|---:|
| Codex CLI (gpt-6.1-sol) | 200/200 | 3023.76 | 2963.28 | 3433.67 | 92/200 | 81.0% | 56.8% |
| AGY CLI (gemini-4-neon-high) | 200/200 | 7719.27 | 7616.37 | 9895.46 | 65/200 | 84.0% | 38.7% |
| Hybrid 5-fold (oracle VI frame/gloss) | 200/200 | 101.91 | 83.19 | 238.43 | 176/200 | 100.0% | 88.0% |

Hybrid protocol: held-out Vietnamese records are removed before lookup and vectorization; all English candidates remain. The query uses annotated Vietnamese gloss and BC/HD/KQ/MD, but never the English reference text. This is an oracle-annotation upper bound for retrieval, not a fully end-to-end raw-text comparison.

Blind review sheet: `/Users/phandangvu/Desktop/ontology/onto-python/labse_pipeline/experiments/benchmark/results/holdout_200/reports/blind_main_3/blind_review_sheet.csv`
Blind key: `/Users/phandangvu/Desktop/ontology/onto-python/labse_pipeline/experiments/benchmark/results/holdout_200/reports/blind_main_3/blind_review_key.json`
