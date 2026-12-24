# Phương pháp nghiên cứu (Methodology)

## 1. Bài toán

Cho một thành ngữ hoặc tục ngữ tiếng Việt $q$, hệ thống cần tìm trong kho tri thức các thành ngữ tiếng Anh (và tiếng Việt) có **cùng nghĩa bóng**, rồi xếp chúng vào một trong ba mức:

1. **Đồng nghĩa tuyệt đối**: tương đương về cả nghĩa bóng lẫn cấu trúc khái niệm.
2. **Đồng nghĩa mềm / cận nghĩa**: gần nghĩa và có chung một phần cấu trúc khái niệm.
3. **Khác nghĩa**: không tương đương, kể cả các trường hợp "trùng khung giả", tức là khớp cấu trúc nhưng khác nghĩa bóng.

Phương pháp đề xuất là hệ **lai Neuro-Symbolic**, gồm hai thành phần:
- **Thành phần ký hiệu (symbolic):** một Ontology OWL biểu diễn mỗi thành ngữ bằng một *khung khái niệm* bốn trục, lấy giá trị từ một bể tiêu chí có kiểm soát.
- **Thành phần nơ-ron (neural):** một mô hình sentence embedding đa ngôn ngữ (mặc định LaBSE) dùng để đo độ gần ngữ nghĩa giữa các chuỗi biểu diễn.

> Ghi chú về dữ liệu: phần này chỉ mô tả *định dạng* dữ liệu và *quy trình*. Bộ dữ liệu cụ thể (số lượng câu, nguồn, phân bố chủ đề) sẽ được bổ sung sau, ký hiệu chung là $N$ cặp thành ngữ.

---

## 2. Biểu diễn dữ liệu

### 2.1. Đơn vị dữ liệu: bản ghi cặp thành ngữ

Mỗi bản ghi trong bộ dữ liệu là một cặp thành ngữ Việt và Anh tương đương, kèm giải nghĩa và khung khái niệm:

| Trường | Ý nghĩa | Bắt buộc |
|---|---|---|
| Thành ngữ Việt Nam | Mặt chữ của thành ngữ/tục ngữ tiếng Việt | Có |
| Giải nghĩa tiếng Việt | Nghĩa bóng (gloss) bằng tiếng Việt | Có |
| Giải nghĩa tiếng Anh | Nghĩa bóng (gloss) bằng tiếng Anh | Khuyến nghị |
| Bối cảnh (BC) | Mã tiêu chí trục Bối cảnh | Ít nhất 2 trên 4 trục |
| Hành động (HD) | Mã tiêu chí trục Hành động | 〃 |
| Kết quả (KQ) | Mã tiêu chí trục Kết quả | 〃 |
| Mục đích (MD) | Mã tiêu chí trục Mục đích | 〃 |
| Thành ngữ Tiếng Anh | Thành ngữ tiếng Anh tương đương | Có (nếu tồn tại) |

Ví dụ một bản ghi:

| Thành ngữ VN | Giải nghĩa VN | BC | HD | KQ | MD | Thành ngữ EN |
|---|---|---|---|---|---|---|
| Nói toạc móng heo | Nói thẳng sự thật, không né tránh cách gọi có thể khó nghe. | `BC_Giao_tiếp` | `HD_Nói_thẳng` | – | – | *Call a spade a spade* |

### 2.2. Tách thành cá thể độc lập

Mỗi bản ghi được tách thành **hai cá thể Ontology độc lập**:
- Một cá thể thuộc lớp `Vietnamese_idiom`.
- Một cá thể thuộc lớp `English_Idiom`.

Hai cá thể này dùng chung khung $F = (bc, hd, kq, md)$. Các bản ghi có cùng bộ bốn mã được gom vào cùng một **Khung** (được đặt tên `Khung1`, `Khung2`, …). Nhờ vậy, việc truy xuất diễn ra trên từng câu riêng lẻ chứ không trên từng cặp, và một thành ngữ tiếng Anh có thể được truy xuất cho nhiều thành ngữ tiếng Việt cùng khung.

Tên cá thể (IRI) được chuẩn hóa từ mặt chữ: bỏ ký tự đặc biệt, thay khoảng trắng bằng `_`. Giải nghĩa được lưu trong thuộc tính `rdfs:comment`.

### 2.3. Bể tiêu chí (Criteria Catalog)

Khung khái niệm được gán bằng các mã lấy từ một bể tiêu chí có kiểm soát, gồm 4 trục:

| Trục | Tiền tố mã | Số mã | Vai trò |
|---|---|---:|---|
| Bối cảnh | `BC_` | 28 | Phạm vi, tình huống mà thành ngữ đề cập |
| Hành động | `HD_` | 97 | Hành vi hoặc quá trình chính |
| Kết quả | `KQ_` | 90 | Trạng thái, hệ quả, nguy cơ hoặc triển vọng |
| Mục đích | `MD_` | 21 | Ý định của chủ thể |
| **Tổng** | | **236** | |

Mỗi mã tiêu chí có các thuộc tính sau:
- `label_vi`, `label_en`: nhãn song ngữ.
- `desc_vi`: định nghĩa phạm vi sử dụng, có quy tắc *không suy diễn quá nghĩa câu*.
- `type`: loại tiêu chí.
- `examples`: các thành ngữ minh họa.

Ví dụ: `KQ_Bấp_bênh` có nhãn *"Bấp bênh / Precarious and Hanging by a Thread"*, định nghĩa *"Tình trạng thiếu ổn định, có thể thất bại hoặc gặp tai họa chỉ bởi một thay đổi nhỏ"*, ví dụ *"Ngàn cân treo sợi tóc"*.

**Quy tắc gán nhãn:**
- Mỗi trục nhận tối đa một mã, hoặc để trống nếu nghĩa câu không nêu trục đó.
- Mỗi bản ghi cần ít nhất 2 trục khác rỗng.
- Chỉ gán mã khi nội dung đó thuộc nghĩa bóng của câu (không gán theo nghĩa đen).

**Ma trận liên quan giữa các tiêu chí.** Các mô tả tiêu chí được mã hóa bằng chính mô hình embedding. Với hai mã khác nhau trên **cùng một trục**, độ tương đồng cosine giữa hai mô tả được tính trước. Chỉ những cặp có độ tương đồng $\geq 0.70$ mới được lưu lại; các cặp này được coi là *tiêu chí liên quan* (related criteria).

---

## 3. Quy trình xử lý (Pipeline)

```
Câu đầu vào q
   │
   ▼
[B1] Tra cứu Ontology ──có sẵn──► lấy gloss + khung từ Ontology
   │ không có
   ▼
[B2] LLM trích xuất: gloss VI/EN + 4 trục tiêu chí (+ gợi ý thành ngữ EN)
   │
   ▼
[B3] Ghép chuỗi biểu diễn "[Khung] : <Gloss>"
   │
   ├──► [B4A] Mã hóa vector (LaBSE) → S_Transformer, S_Gloss
   └──► [B4B] Đối soát khung Ontology 4 trục → S_onto
   │
   ▼
[B5] Tính S_hybrid, lọc sàn ngữ nghĩa, phân 3 nhánh
   │
   ▼
Kết quả: Đồng nghĩa tuyệt đối / Đồng nghĩa mềm / Khác nghĩa
```

### B1. Tra cứu Ontology

Câu đầu vào được so khớp với kho theo ba dạng: mặt chữ (không phân biệt hoa thường), tên IRI đã chuẩn hóa, và biến thể bỏ từ *"always"*.

- Nếu câu **đã có trong Ontology**, hệ thống lấy trực tiếp giải nghĩa (`rdfs:comment`) và khung bốn trục đã gán, không gọi LLM.
- Mục đích: (i) giữ dữ liệu chuẩn đã được kiểm duyệt; (ii) xếp câu vào đúng nhóm Khung hiện có.

### B2. Trích xuất bằng LLM (với câu mới)

Nếu câu chưa có trong Ontology, hệ thống gọi một LLM theo cấu hình sau:
- Model được cấu hình qua biến môi trường.
- `temperature = 0.1`.
- Đầu ra ép theo định dạng JSON.

System prompt yêu cầu LLM trả về:
- giải nghĩa bóng tiếng Việt và tiếng Anh;
- bốn trục BC/HD/KQ/MD, chọn mã từ bể tiêu chí;
- thành ngữ tiếng Anh gợi ý, nếu có.

**Dự phòng zero-shot:** nếu đầu vào có ít hơn 2 trục tiêu chí, hệ thống tự dự đoán khung bằng embedding:
1. Mã hóa gloss.
2. Với mỗi trục, chọn mã tiêu chí có mô tả gần nhất.
3. Giữ lại các trục có độ tương đồng $\geq 0.42$.
4. Nếu sau bước 3 vẫn còn ít hơn 2 trục, lấy 2 trục có điểm cao nhất.

### B3. Ghép chuỗi biểu diễn

Mỗi câu (cả câu truy vấn lẫn từng cá thể trong kho) được biểu diễn bằng chuỗi:

$$
\text{text}_{FG} = \texttt{[}\,\text{Bối cảnh: } \ell_{bc} \mid \text{Hành động: } \ell_{hd} \mid \text{Kết quả: } \ell_{kq} \mid \text{Mục đích: } \ell_{md}\,\texttt{]} \;:\; \text{Gloss}
$$

Trong đó $\ell_x$ là nhãn tự nhiên của mã tiêu chí. Nhãn tiếng Việt dùng cho cá thể tiếng Việt và nhãn tiếng Anh (*Context / Action / Result / Purpose*) dùng cho cá thể tiếng Anh, để không ghép lẫn hai ngôn ngữ. Trục rỗng được bỏ qua.

Khung đóng vai trò **mỏ neo cấu trúc** (structural anchor) cho embedding. Ngoài chuỗi chính, hệ thống tạo thêm ba chuỗi phụ để phân tích:

| Chế độ | Chuỗi | Dùng cho |
|---|---|---|
| `frame_and_gloss` | `[Khung] : Gloss` | $S_{Transformer}$ (chính) |
| `gloss_only` | `Gloss` | $S_{Gloss}$ (sàn ngữ nghĩa) |
| `raw_and_frame` | `Câu gốc \| [Khung]` | Phân tích ablation |
| `raw_only` | `Câu gốc` | Phân tích ablation |

### B4A. Mã hóa vector

Mọi chuỗi được mã hóa bằng mô hình sentence embedding đa ngôn ngữ (mặc định `sentence-transformers/LaBSE`; có thể thay bằng BGE-M3 để so sánh). Các vector được chuẩn hóa L2, nên độ tương đồng cosine bằng tích vô hướng. Vector của toàn bộ kho được tính trước và lưu cache theo từng chế độ.

Với câu truy vấn $q$ và cá thể ứng viên $c$:

$$
S_{Transformer}(q,c) = \max\big(\cos(\mathbf{v}^{vi}_{FG}(q), \mathbf{v}_{FG}(c)),\; \cos(\mathbf{v}^{en}_{FG}(q), \mathbf{v}_{FG}(c))\big)
$$

$$
S_{Gloss}(q,c) = \max\big(\cos(\mathbf{v}^{vi}_{G}(q), \mathbf{v}_{G}(c)),\; \cos(\mathbf{v}^{en}_{G}(q), \mathbf{v}_{G}(c))\big)
$$

Phiên bản VI và EN của truy vấn chỉ được dùng khi có cả gloss tiếng Việt và gloss tiếng Anh. Nếu chỉ có một ngôn ngữ, hai biến thể này trùng nhau.

### B4B. Đối soát khung Ontology

Với khung truy vấn $F_q$ và khung ứng viên $F_c$, gọi $A$ là tập các trục **có giá trị ở ít nhất một trong hai khung**. Điểm khớp của từng trục là:

$$
m_x =
\begin{cases}
1.0 & \text{nếu } F_q[x] = F_c[x] \neq \varnothing \quad \text{(trùng mã)}\\
0.75 & \text{nếu khác mã nhưng } \text{sim}(F_q[x], F_c[x]) \geq 0.70 \quad \text{(tiêu chí liên quan)}\\
0 & \text{ngược lại}
\end{cases}
$$

$$
S_{onto}(q,c) = \frac{\sum_{x \in A} m_x}{|A|}
$$

Các trục có trọng số bằng nhau. Ví dụ: khớp 2 trên 3 trục thì $S_{onto} = 0.67$, khớp 2 trên 4 trục thì $S_{onto} = 0.50$.

**Trùng khung tuyệt đối:** nếu $F_q = F_c$ (có ít nhất một trục khác rỗng) thì $S_{onto} = 1.0$.

### B5. Tính điểm lai và phân nhánh

**Trường hợp 1: trùng khung tuyệt đối** ($S_{onto} = 1.0$). Ứng viên được kết luận ngay là **Đồng nghĩa cứng / tuyệt đối** với $S_{hybrid} = 1.0$, không cần tính embedding. Đây là nhánh ưu tiên tri thức ký hiệu: hai câu có khung khái niệm giống hệt nhau thì được coi là đồng nghĩa.

**Trường hợp 2: khung không trùng hoàn toàn.** Điểm lai được tính bằng tổ hợp tuyến tính với trọng số cân bằng:

$$
S_{hybrid} = \alpha \cdot S_{Transformer} + (1-\alpha)\cdot S_{onto}, \qquad \alpha = 0.50
$$

Sau đó ứng viên được phân nhánh theo bảng sau:

| Nhánh | Điều kiện |
|---|---|
| **Loại bỏ – trùng khung giả** | $S_{hybrid} \geq 0.80$ **và** $S_{Gloss} < 0.60$ |
| **Đồng nghĩa tuyệt đối** | $S_{hybrid} \geq 0.80$ **và** $S_{onto} \geq 0.75$ **và** $S_{Gloss} \geq 0.60$ |
| **Đồng nghĩa mềm / cận nghĩa** | $S_{hybrid} \geq 0.62$ **và** $S_{onto} \geq 0.50$ **và** $S_{Gloss} \geq 0.60$ |
| **Khác nghĩa** | Các trường hợp còn lại |

**Sàn ngữ nghĩa** $S_{Gloss} \geq 0.60$ là điều kiện bắt buộc với hai nhánh chấp nhận ở Trường hợp 2. Sàn này chặn những ứng viên có điểm lai cao nhờ khung giống nhau nhưng nghĩa bóng thực sự khác.

Trong mỗi nhánh, các ứng viên được sắp xếp giảm dần theo $S_{hybrid}$; hệ thống trả về top-$k$ ứng viên của mỗi nhánh.

**Bảng tham số:**

| Tham số | Giá trị |
|---|---|
| $\alpha$ (trọng số Transformer) | 0.50 |
| $1-\alpha$ (trọng số Ontology) | 0.50 |
| Ngưỡng đồng nghĩa tuyệt đối ($S_{hybrid}$) | 0.80 |
| Ngưỡng $S_{onto}$ cho nhánh tuyệt đối | 0.75 |
| Ngưỡng đồng nghĩa mềm ($S_{hybrid}$) | 0.62 |
| Ngưỡng $S_{onto}$ cho nhánh mềm | 0.50 |
| Sàn ngữ nghĩa $S_{Gloss}$ | 0.60 |
| Ngưỡng tiêu chí liên quan | 0.70 (điểm khớp 0.75) |
| Ngưỡng dự đoán tiêu chí zero-shot | 0.42 |

### B6. Cập nhật tri thức

Một câu mới đã được phân tích và xác nhận có thể được ghi vào kho dưới dạng hai cá thể mới (VI và EN). Nếu khung của câu đã tồn tại, cá thể được gắn vào Khung hiện có; nếu chưa, hệ thống tạo **Khung mới**. Các mã tiêu chí mới, nếu có, được bổ sung vào bể tiêu chí. Nhờ vậy kho tri thức mở rộng dần mà vẫn giữ cấu trúc phân nhóm.

---

## 4. Thiết kế thực nghiệm

### 4.1. Các hệ thống so sánh

| Hệ thống | Mô tả |
|---|---|
| **Hybrid (đề xuất)** | Toàn bộ pipeline B1–B5 |
| LLM trực tiếp | Một hoặc nhiều LLM thương mại nhận câu tiếng Việt thô, trả JSON gồm: thành ngữ EN tương đương (nếu có), bản dịch, giải nghĩa, cờ cảnh báo dịch nghĩa đen |
| Ablation: Transformer-only | Xếp hạng chỉ bằng $S_{Transformer}$ ($\alpha = 1$) |
| Ablation: Ontology-only | Xếp hạng chỉ bằng $S_{onto}$ ($\alpha = 0$) |
| Ablation: chế độ chuỗi | So sánh `frame_and_gloss` với `gloss_only`, `raw_and_frame`, `raw_only` |
| Ablation: mô hình embedding | LaBSE so với BGE-M3 |

Mọi baseline LLM dùng cùng một prompt, cùng một JSON schema và cùng thứ tự câu; prompt **không chứa đáp án tham chiếu**.

### 4.2. Kịch bản đánh giá

**(a) Holdout k-fold trên kho có sẵn (In-KB, chống rò rỉ).** Chia $N$ bản ghi thành $k$ fold (mặc định $k = 5$, seed cố định). Với mỗi fold:
1. Loại các cá thể **tiếng Việt** của fold kiểm tra khỏi bảng tra cứu và khỏi kho vector, rồi mã hóa lại kho.
2. Giữ nguyên toàn bộ cá thể **tiếng Anh**, vì đây là không gian ứng viên đích.
3. Truy vấn bằng gloss tiếng Việt và khung bốn trục của câu kiểm tra; **không dùng gloss hoặc đáp án tiếng Anh** khi tạo truy vấn.
4. Kiểm tra rằng mọi câu kiểm tra đều đi qua đường "không có trong Ontology" (chỉ số `lookup_leak = 0`).

Kịch bản này đo năng lực *truy xuất* khi khung đã được gán chuẩn, tức là **cận trên** (upper bound) của lõi Hybrid.

**(b) Tập kiểm tra ngoài kho (Out-of-KB / OOV, end-to-end).** Dùng một tập câu chưa có trong Ontology. Hệ thống chạy đầy đủ B1→B5, kể cả bước LLM trích xuất khung. Mỗi câu kiểm tra được gắn nhãn thêm:
- **chủ đề**;
- **loại tương đương**: `exact_idiom` (có thành ngữ EN 1-1), `near_idiom` (có thành ngữ gần nghĩa), `paraphrase_only` (chỉ có thể diễn giải);
- **loại thử thách**: bẫy nghĩa đen, khái niệm mới, đặc thù văn hóa không có tương đương 1-1, …;
- **danh sách đáp án chấp nhận được**: nhiều thành ngữ EN và nhiều cách diễn giải.

Trước khi dùng, tập này phải được kiểm tra **không trùng** với kho (sau khi chuẩn hóa Unicode NFC, bỏ dấu câu, chuyển chữ thường).

### 4.3. Tách đầu ra của Hybrid

Để không lẫn công sức của LLM với công sức của lõi truy xuất, đầu ra của Hybrid được ghi thành ba track:

| Track | Nội dung |
|---|---|
| `kb_retrieval` | Thành ngữ EN top-1 do lõi LaBSE + Ontology truy xuất từ kho |
| `llm_suggestion` | Thành ngữ EN do LLM gợi ý ở bước B2 |
| `hybrid_final` | Kết quả hợp nhất: ưu tiên `kb_retrieval` nếu có ứng viên được chấp nhận, nếu không thì dùng `llm_suggestion` |

---

## 5. Độ đo đánh giá

### 5.1. Chất lượng truy xuất (kịch bản In-KB)

Gọi $r_i$ là thứ hạng của đáp án tham chiếu trong danh sách ứng viên tiếng Anh được chấp nhận (nhánh tuyệt đối xếp trước, nhánh mềm xếp sau).

$$
\text{Recall@}k = \frac{1}{N}\sum_{i=1}^{N} \mathbb{1}[r_i \leq k], \qquad
\text{MRR} = \frac{1}{N}\sum_{i=1}^{N} \frac{1}{r_i}
$$

(Nếu không tìm thấy đáp án thì $1/r_i = 0$.) Báo cáo kèm theo:
- phân bố top-1 theo nhánh: tuyệt đối, mềm, hay từ chối (abstain);
- số top-1 đến từ nhánh trùng khung tuyệt đối.

### 5.2. Độ phủ và độ chính xác có điều kiện (áp dụng cho mọi hệ thống)

$$
\text{Coverage} = \frac{\#\{\text{câu hệ thống đưa ra thành ngữ EN}\}}{N}, \qquad
\text{Precision@covered} = \frac{\#\{\text{câu đưa ra và đúng}\}}{\#\{\text{câu đưa ra}\}}
$$

Hai chỉ số này tách *mức sẵn sàng trả lời* khỏi *độ tin cậy khi trả lời*. Điều này quan trọng vì Hybrid có cơ chế từ chối (abstain), còn LLM luôn có xu hướng trả lời.

Riêng với các câu `paraphrase_only`, cần báo cáo thêm **tỷ lệ từ chối đúng**: hệ thống không bịa ra một thành ngữ tiếng Anh không tồn tại.

### 5.3. Chất lượng ngữ nghĩa (đánh giá của con người)

So khớp chuỗi với đáp án mẫu chỉ là chỉ số **phụ**, vì một thành ngữ đồng nghĩa khác mặt chữ vẫn có thể đúng. Chỉ số chính là **chấm ẩn danh**:
- Đầu ra của mọi hệ thống được trộn ngẫu nhiên (seed cố định) và gán mã ẩn danh; khóa giải mã được lưu riêng.
- Tối thiểu 2 người chấm độc lập, chấm thang 0–2 theo các tiêu chí: (i) đúng nghĩa bóng; (ii) tính tự nhiên/thành ngữ của câu tiếng Anh; (iii) không dịch nghĩa đen sai.
- Báo cáo độ đồng thuận giữa người chấm bằng Cohen's $\kappa$ (2 người) hoặc Krippendorff's $\alpha$ (từ 3 người trở lên).

### 5.4. Hiệu năng

- Độ trễ mỗi câu: trung bình, P50, P95 (ms). Với Hybrid, độ trễ được tách thành thời gian LLM (B2) và thời gian LaBSE + Ontology (B3–B5).
- Với baseline chạy theo lô, độ trễ mỗi câu = thời gian cả lô / số câu trong lô (ghi rõ kích thước lô).
- Số token tiêu thụ mỗi câu (nếu có).
- Điều kiện phần cứng và mạng phải được ghi rõ.

### 5.5. Kiểm định thống kê

- Khoảng tin cậy 95% cho Recall@1, Coverage và Precision@covered bằng bootstrap (ví dụ 1.000 lần lấy mẫu lại theo câu).
- So sánh từng cặp hệ thống trên cùng tập câu bằng kiểm định McNemar (đúng/sai top-1).

---

## 6. Tính tái lập

- Cố định seed cho việc chia fold và trộn bảng chấm.
- Ghi lại phiên bản mô hình embedding, tên và phiên bản LLM, nhiệt độ sinh, prompt và JSON schema.
- Lưu kết quả thô từng câu dạng JSONL, gồm: điểm $S_{Transformer}$, $S_{Gloss}$, $S_{onto}$, $S_{hybrid}$, nhánh phân loại, cờ trùng khung tuyệt đối, độ trễ.
- Mọi khóa API đặt trong biến môi trường, không ghi vào mã nguồn hay kết quả.

---

## 7. Giới hạn của phương pháp

- **Phụ thuộc chất lượng gán khung:** sai sót ở bước B2 (LLM gán nhầm tiêu chí) lan sang cả $S_{onto}$ lẫn chuỗi biểu diễn. Kịch bản In-KB, vốn dùng khung chuẩn, chỉ phản ánh cận trên.
- **Hòa điểm trong nhánh trùng khung tuyệt đối:** mọi ứng viên cùng khung đều nhận $S_{hybrid} = 1.0$, nên thứ tự giữa chúng không phân biệt được bằng điểm. Vì vậy Recall@k với $k > 1$ phản ánh năng lực hệ thống sát hơn Recall@1.
- **Phạm vi bể tiêu chí:** một câu mang khái niệm chưa có trong bể sẽ được gán mã gần nhất hoặc mã mới, có thể làm giảm $S_{onto}$.
- **Độ bao phủ của kho:** lõi truy xuất chỉ trả được những thành ngữ tiếng Anh đã có trong kho. Với câu không có tương đương trong kho, hệ thống dựa vào gợi ý của LLM (track `llm_suggestion`).
