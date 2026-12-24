# Benchmark So Sanh V-Idiom (`labse_pipeline`) vs LLM Thuan (Groq, Gemini, ChatGPT Plus)

Thu muc nay chua bo du lieu 50 cau moi ngoai kho (OOV) va cong cu CLI doc lap de so sanh:
1. `pipeline_labse`: `/api/pipeline/full-flow` voi `LaBSE` + Ontology `v-idiomV6.rdf`.
2. `pipeline_bge_m3`: `/api/pipeline/full-flow` voi `BAAI/bge-m3` + Ontology `v-idiomV6.rdf`.
3. `groq_direct`: Goi truc tiep Groq API dich thang (khong qua Ontology/Embedding).
4. `gemini_direct`: Goi truc tiep Gemini API dich thang.
5. `codex_cli`: Codex CLI da dang nhap bang ChatGPT subscription, mac dinh `gpt-6.1-sol`.
6. `agy_cli`: AGY CLI da dang nhap, mac dinh `gemini-4-neon-high`.
7. `chatgpt_plus_web`: Danh gia ChatGPT Plus bang quy trinh xuat 5 batch prompt -> dan vao web -> import JSON (chi danh gia chat luong, KHONG tinh toc do API).

## Nguyen tac thiet ke & Cac diem can luu y

1. **Giu nguyen `lookup_ontology_record` va khong ghi vao kho chinh:**
   - Cong cu goi nguyen endpoint `/api/pipeline/full-flow` cua server, KHONG tat/monkey-patch `lookup_ontology_record` va KHONG goi `/api/pipeline/save`.
   - Voi 50 cau OOV, `lookup_ontology_record` tu tra ve `None`, server di qua nhanh `LLM -> [Khung 4 truc tam thoi + Gloss] -> LaBSE/BGE-M3 + Ontology` de doi chieu voi 382 ca the trong kho `v-idiomV6.rdf`. Khong can nap cau test vao kho de phan nhom.
   - Neu sau nay muon thu kich ban **In-KB**, chi can truyen `--dataset labse_pipeline/data/200_idioms-v5.csv` vao lenh `run`.

2. **Nhanh `hard_onto_match` da bat buoc qua vector/nghia:**
   - Ke ca khi `s_onto == 1.0` (`TRÙNG_KHUNG_TUYỆT_ĐỐI`), he thong van tinh LaBSE va `S_Gloss`, sau do ap dung san `S_Gloss >= 0.60` truoc khi chap nhan.
   - Bao cao van luu rieng `hard_onto_match` de phan tich cac truong hop trung khung nhung co nguy co sai nghia.

3. **Tach bach ket qua Truy xuat Kho vs Goi y LLM:**
   - `llm_step.thanh_ngu_en_goi_y` la ban dich do LLM sinh ra, KHONG phai ket qua truy xuat Ontology.
   - Ket qua truy xuat Ontology (`kb_retrieval`) chi lay ung vien `lang == 'en'` trong `exact_synonyms` / `near_synonyms` (khong lay `top_candidates[0]` vi mang nay gom ca cau bi loai va cau tieng Viet; neu rong thi ghi `abstain`, khong am tham fallback sang LLM).
   - Tren cac chu de moi chua co trong kho 200 cau, `abstain` phan anh do phu cua kho hien tai, khong dong nghia tieng Anh khong co thanh ngu tuong duong.

4. **Trang thai tap du lieu 50 cau (`draft`):**
   - `data/50_new_idioms_benchmark.csv` gom 50 cau (5 chu de x 10 cau: `thay_tro_hoc_tap`, `gia_dinh`, `xa_hoi_ung_xu`, `kinh_nghiem_song`, `lao_dong_doi_song`), phan loai ro `thanh_ngu` / `tuc_ngu` va tach `acceptable_en_idioms` (thanh ngu/tuc ngu Anh co that) khoi `reference_gloss_en` (dien giai nghia).
   - Da kiem tra tu dong 0 trung chuoi chuan hoa voi toan bo 303 cau hien co trong repo (CSV v5, CSV v4 cot `Thành_ngữ_Tiếng_Việt`, va tat ca file RDF v2..v6). Tuy nhien cac cot tham chieu duoc danh dau `review_status=draft` va nen duoc nguoi co chuyen mon ra soat truoc khi chot bao cao nghien cuu.

## Quy trinh chay tung buoc

### Buoc 1: Kiem tra tap du lieu va tao 5 prompt ChatGPT
```bash
python3 labse_pipeline/experiments/benchmark/benchmark_cli.py prepare
```

### Buoc 2: Dien API key va model trong `labse_pipeline/.env`
Tham khao `labse_pipeline/.env.example`. Cac bien chinh:
- `GROQ_API_KEY`, `GROQ_MODEL` (va tuy chon `GROQ_BASELINE_MODEL`)
- `GEMINI_API_KEY`, `GEMINI_MODEL` (han muc free tier tuy model/khu vuc tren Google AI Studio)
- `PIPELINE_BASE_URL` (mac dinh `http://127.0.0.1:8001`)

### Buoc 3: Khoi dong server `labse_pipeline` (o terminal rieng)
```bash
unset PYTHONPATH && cd labse_pipeline && /opt/anaconda3/bin/python3 app.py
```

### Buoc 4: Chay benchmark qua API (chon provider tuong minh, co ho tro `--limit` va `--resume`)
Thu nhanh 2 cau truoc:
```bash
python3 labse_pipeline/experiments/benchmark/benchmark_cli.py run --providers pipeline_labse,groq_direct --limit 2
```
Chay du 50 cau cho cac provider ban muon:
```bash
python3 labse_pipeline/experiments/benchmark/benchmark_cli.py run --providers pipeline_labse,pipeline_bge_m3,groq_direct,gemini_direct --resume
```

### Buoc 5: Chay baseline bang Codex/AGY CLI subscription
Khong can API key. Script gom mac dinh 10 cau/request de giam context va token co dinh cua agent CLI. Toc do moi cau trong bao cao la latency batch chia cho so cau trong batch; `batch_latency_ms` van duoc luu de doi chieu.

Thu 2 cau truoc:
```bash
python3 labse_pipeline/experiments/benchmark/run_cli_baselines.py \
  --providers codex_cli,agy_cli --limit 2 --batch-size 2
```

Chay du 50 cau:
```bash
python3 labse_pipeline/experiments/benchmark/run_cli_baselines.py \
  --providers codex_cli,agy_cli --batch-size 10 --resume
```

Model va reasoning effort doc tu `labse_pipeline/.env`: `CODEX_CLI_MODEL`, `CODEX_CLI_REASONING_EFFORT`, `AGY_CLI_MODEL`, `AGY_CLI_EFFORT`.

### Benchmark cong bang tren bo 200 cau bang 5-fold holdout
Khong dung ket qua lookup truc tiep cua cau test. Moi fold loai 40 ban ghi tieng Viet khoi lookup va vector corpus, nhung van giu kho ung vien tieng Anh. Query chi dung gloss tieng Viet va khung BC/HD/KQ/MD da gan nhan, khong dung gloss/dap an tieng Anh:
```bash
unset PYTHONPATH
/opt/anaconda3/bin/python3 labse_pipeline/experiments/benchmark/run_holdout_benchmark.py
```
Day la upper bound cho loi truy xuat Hybrid voi annotation chuan, khong phai so sanh end-to-end raw text hoan toan ngang bang voi Codex/AGY. Nhanh `hard_onto_match` van bat buoc tinh vector va qua san `S_Gloss >= 0.60`.

Chay Codex/AGY tren cung 200 cau:
```bash
unset PYTHONPATH
/opt/anaconda3/bin/python3 labse_pipeline/experiments/benchmark/run_cli_baselines.py \
  --providers codex_cli,agy_cli \
  --dataset labse_pipeline/data/200_idioms-v5.csv \
  --output-dir labse_pipeline/experiments/benchmark/results/holdout_200/direct_llm \
  --batch-size 20 --resume
```

Tao bao cao ba he thong:
```bash
unset PYTHONPATH
/opt/anaconda3/bin/python3 labse_pipeline/experiments/benchmark/report_holdout_200.py
```

### Buoc 6: Lay ket qua ChatGPT Plus (thu cong, khong ton phi API)
1. Mo hoi thoai moi/Temporary Chat tren ChatGPT Plus (khong chua dap an tham chieu).
2. Dan lan luot 5 file trong `prompts/chatgpt_prompt_batch_1.txt` .. `batch_5.txt`.
3. Luu 5 mang JSON tra ve vao `chatgpt_imports/batch_1.json` .. `batch_5.json`.
4. Import va kiem tra tinh hop le (ghi dung ten model hien thi tren giao dien ChatGPT):
```bash
python3 labse_pipeline/experiments/benchmark/benchmark_cli.py import-chatgpt \
  --input labse_pipeline/experiments/benchmark/chatgpt_imports \
  --model-label "ChatGPT Plus (dien ten model hien thi)"
```

### Buoc 7: Xuat bao cao & bang cham an danh
```bash
python3 labse_pipeline/experiments/benchmark/benchmark_cli.py report
```
Sau khi cham diem thu cong tren `results/reports/blind_review_sheet.csv`, chay lai de tong hop diem da giai ma:
```bash
python3 labse_pipeline/experiments/benchmark/benchmark_cli.py report \
  --human-scores labse_pipeline/experiments/benchmark/results/reports/blind_review_sheet.csv
```
