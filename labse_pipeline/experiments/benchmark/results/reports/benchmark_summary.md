# Bao cao Benchmark Dich & Doi chieu Thanh ngu Viet - Anh
- Dataset: `/Users/phandangvu/Desktop/ontology/onto-python/labse_pipeline/experiments/benchmark/data/50_new_idioms_benchmark.csv` (N=50)
- Thoi diem tong hop (UTC): 2026-11-23T03:05:38.761759+00:00
- Luu y quan trong:
  1. Ban tham chieu trong CSV dang o trang thai `draft` (can nguoi co chuyen mon duyet).
  2. So khop chuoi tu dong voi danh sach tham chieu CHI la chi so phu; mot cach dien dat tieng Anh khac van co the dung nghia. Cham thu cong an danh (`blind_review_sheet.csv`) la tieu chi chinh.
  3. `lookup_ontology_record` duoc giu nguyen tren server; 50 cau OOV KHONG duoc nap vao `v-idiomV6.rdf` hay `200_idioms-v5.csv`.
  4. Trong `labse_engine.py`, nhanh `hard_onto_match` (`s_onto == 1.0`) dat `s_hybrid = 1.0` va bo qua san `S_Gloss >= 0.60`; vi vay bao cao ghi rieng so luong `hard_onto_match` de phan tich loi trung khung gia.
  5. Moi chu de chi co 10 cau — chi dien giai mo ta, khong suy rong thong ke qua muc.

## 1. Toc do & Van hanh (chi tinh request/API-CLI thanh cong)

| Provider | Model | OK / Total | Errors | Retries | Client Mean (ms) | Client P50 (ms) | Client P95 (ms) | Server llm_ms P50 | Server onto_ms P50 | Avg Total Tokens |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `agy_cli` | gemini-4-neon-high | 50/50 | 0 | 0 | 12785.1 | 11534.3 | 17917.9 | N/A | N/A | 2300.3 |
| `codex_cli` | gpt-6.1-sol | 50/50 | 0 | 0 | 4044.0 | 3769.6 | 4361.2 | N/A | N/A | 2141.8 |
| `pipeline_labse` | sentence-transformers/LaBSE + qwen/qwen3.8-27b | 50/50 | 0 | 1 | 3047.1 | 2942.7 | 3479.4 | 893.0 | 2011.5 | N/A |

*Ghi chu: `chatgpt_plus_web` co `client_latency_ms = null`, khong dua vao so sanh toc do API. Voi `codex_cli`/`agy_cli`, latency va token moi cau la tong cua batch chia cho so cau trong batch; `batch_latency_ms` va usage batch van duoc luu trong JSONL.*

## 2. Phan tich Pipeline Neuro-Symbolic (Tach rieng Truy xuat Kho vs Goi y LLM)

| Pipeline | OK | ONTOLOGY_V6 Hit | LLM Call | KB Exact (EN) | KB Near (EN) | KB Abstain | hard_onto_match (EN top1) | Filtered False Pos (EN) | OOV-Near-KB Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `pipeline_labse` | 50 | 0 | 50 | 2 | 0 | 48 | 2 | 2 | 0/8 |

*Ghi chu: 'KB Abstain' tren cac chu de moi ngoai kho phan anh gioi han do phu cua kho 200 cau hien tai, KHONG co nghia la tieng Anh khong co thanh ngu tuong duong.*

## 3. Chi so phu: So khop chuoi voi tham chieu `draft` (KHONG thay the cham thu cong)

| Track | Co dap an (N) | Khop Exact/Near Idiom (phu) | Tu choi idiom tren nhom paraphrase_only |
|---|---:|---:|---:|
| `agy_cli` | 50 | 15/29 | 20/21 |
| `codex_cli` | 50 | 9/29 | 20/21 |
| `pipeline_labse__hybrid_final` | 50 | 5/29 | 0/21 |
| `pipeline_labse__kb_retrieval` | 50 | 0/29 | 21/21 |
| `pipeline_labse__llm_suggestion` | 50 | 6/29 | 0/21 |

## 4. Danh gia thu cong an danh (Tieu chi chinh)

Trang thai: **PENDING** — chua co file cham thu cong (KHONG gan diem 0 tu dong).
Hay mo `/Users/phandangvu/Desktop/ontology/onto-python/labse_pipeline/experiments/benchmark/results/reports/blind_review_sheet.csv`, cham an danh roi chay lai `report --human-scores <file_da_cham>.csv`.
