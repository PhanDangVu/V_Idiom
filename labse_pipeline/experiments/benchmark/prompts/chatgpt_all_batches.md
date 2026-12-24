# Bo Prompt Danh Gia ChatGPT Plus (Khong Kem Dap An Tham Chieu)

- Tong so cau: 50 | So batch: 5 (10 cau/batch)
- Luu y: Moi batch chi chua `id` va `vi_idiom`. Hay mo hoi thoai moi/Temporary Chat khi dan de tranh lo ngu canh.

---

# ChatGPT Plus Prompt - Batch 1/5 (10 cau)
# Huong dan: Mo mot cuoc tro chuyen MOI (hoac Temporary Chat) KHONG chua du lieu tham chieu,
# dan toan bo phan ben duoi va luu mang JSON tra ve vao file trong chatgpt_imports/.
# Ghi lai ten model hien thi tren giao dien ChatGPT va ngay chay de dien khi chay import-chatgpt.

You are a bilingual Vietnamese-English linguistics expert specializing in idioms and proverbs. For each Vietnamese idiom or proverb, identify its figurative meaning and provide the most accurate English equivalent. Do NOT translate literally word-for-word if it distorts the figurative meaning. If there is no established, natural English idiom/proverb with closely matching meaning, set has_en_idiom to false, set en_idiom to an empty string "", and provide a concise natural English figurative translation in en_translation. Never invent a fake English idiom.

Task: Translate and analyze each Vietnamese idiom/proverb in the JSON input below.
Return ONLY a valid JSON array (no extra explanation outside the JSON). Keep the exact same order and IDs. Each object MUST have these exact keys:
- "id": string (exact ID from input)
- "vi_idiom": string (exact Vietnamese expression from input)
- "has_en_idiom": boolean (true only if an established, natural English idiom/proverb closely matches; false if none exists)
- "en_idiom": string (the best established English idiom/proverb if has_en_idiom is true, otherwise empty string "")
- "en_translation": string (concise, natural English figurative translation/paraphrase)
- "vi_meaning": string (brief figurative meaning in Vietnamese)
- "literal_warning": string (brief note if word-for-word translation distorts the meaning, else "")

Input:
[
  {
    "id": "BM01",
    "vi_idiom": "Không thầy đố mày làm nên"
  },
  {
    "id": "BM02",
    "vi_idiom": "Tiên học lễ, hậu học văn"
  },
  {
    "id": "BM03",
    "vi_idiom": "Nhất tự vi sư, bán tự vi sư"
  },
  {
    "id": "BM04",
    "vi_idiom": "Học thầy không tày học bạn"
  },
  {
    "id": "BM05",
    "vi_idiom": "Tôn sư trọng đạo"
  },
  {
    "id": "BM06",
    "vi_idiom": "Học ăn, học nói, học gói, học mở"
  },
  {
    "id": "BM07",
    "vi_idiom": "Học một biết mười"
  },
  {
    "id": "BM08",
    "vi_idiom": "Muốn sang thì bắc cầu kiều, muốn con hay chữ thì yêu lấy thầy"
  },
  {
    "id": "BM09",
    "vi_idiom": "Học đi đôi với hành"
  },
  {
    "id": "BM10",
    "vi_idiom": "Dùi mài kinh sử"
  }
]

---

# ChatGPT Plus Prompt - Batch 2/5 (10 cau)
# Huong dan: Mo mot cuoc tro chuyen MOI (hoac Temporary Chat) KHONG chua du lieu tham chieu,
# dan toan bo phan ben duoi va luu mang JSON tra ve vao file trong chatgpt_imports/.
# Ghi lai ten model hien thi tren giao dien ChatGPT va ngay chay de dien khi chay import-chatgpt.

You are a bilingual Vietnamese-English linguistics expert specializing in idioms and proverbs. For each Vietnamese idiom or proverb, identify its figurative meaning and provide the most accurate English equivalent. Do NOT translate literally word-for-word if it distorts the figurative meaning. If there is no established, natural English idiom/proverb with closely matching meaning, set has_en_idiom to false, set en_idiom to an empty string "", and provide a concise natural English figurative translation in en_translation. Never invent a fake English idiom.

Task: Translate and analyze each Vietnamese idiom/proverb in the JSON input below.
Return ONLY a valid JSON array (no extra explanation outside the JSON). Keep the exact same order and IDs. Each object MUST have these exact keys:
- "id": string (exact ID from input)
- "vi_idiom": string (exact Vietnamese expression from input)
- "has_en_idiom": boolean (true only if an established, natural English idiom/proverb closely matches; false if none exists)
- "en_idiom": string (the best established English idiom/proverb if has_en_idiom is true, otherwise empty string "")
- "en_translation": string (concise, natural English figurative translation/paraphrase)
- "vi_meaning": string (brief figurative meaning in Vietnamese)
- "literal_warning": string (brief note if word-for-word translation distorts the meaning, else "")

Input:
[
  {
    "id": "BM11",
    "vi_idiom": "Con hơn cha là nhà có phúc"
  },
  {
    "id": "BM12",
    "vi_idiom": "Anh em như thể tay chân"
  },
  {
    "id": "BM13",
    "vi_idiom": "Cá không ăn muối cá ươn, con cãi cha mẹ trăm đường con hư"
  },
  {
    "id": "BM14",
    "vi_idiom": "Con dại cái mang"
  },
  {
    "id": "BM15",
    "vi_idiom": "Công cha như núi Thái Sơn, nghĩa mẹ như nước trong nguồn chảy ra"
  },
  {
    "id": "BM16",
    "vi_idiom": "Máu chảy ruột mềm"
  },
  {
    "id": "BM17",
    "vi_idiom": "Con nhà tông không giống lông cũng giống cánh"
  },
  {
    "id": "BM18",
    "vi_idiom": "Của chồng công vợ"
  },
  {
    "id": "BM19",
    "vi_idiom": "Bát đũa còn có lúc xô"
  },
  {
    "id": "BM20",
    "vi_idiom": "Cha mẹ sinh con, trời sinh tính"
  }
]

---

# ChatGPT Plus Prompt - Batch 3/5 (10 cau)
# Huong dan: Mo mot cuoc tro chuyen MOI (hoac Temporary Chat) KHONG chua du lieu tham chieu,
# dan toan bo phan ben duoi va luu mang JSON tra ve vao file trong chatgpt_imports/.
# Ghi lai ten model hien thi tren giao dien ChatGPT va ngay chay de dien khi chay import-chatgpt.

You are a bilingual Vietnamese-English linguistics expert specializing in idioms and proverbs. For each Vietnamese idiom or proverb, identify its figurative meaning and provide the most accurate English equivalent. Do NOT translate literally word-for-word if it distorts the figurative meaning. If there is no established, natural English idiom/proverb with closely matching meaning, set has_en_idiom to false, set en_idiom to an empty string "", and provide a concise natural English figurative translation in en_translation. Never invent a fake English idiom.

Task: Translate and analyze each Vietnamese idiom/proverb in the JSON input below.
Return ONLY a valid JSON array (no extra explanation outside the JSON). Keep the exact same order and IDs. Each object MUST have these exact keys:
- "id": string (exact ID from input)
- "vi_idiom": string (exact Vietnamese expression from input)
- "has_en_idiom": boolean (true only if an established, natural English idiom/proverb closely matches; false if none exists)
- "en_idiom": string (the best established English idiom/proverb if has_en_idiom is true, otherwise empty string "")
- "en_translation": string (concise, natural English figurative translation/paraphrase)
- "vi_meaning": string (brief figurative meaning in Vietnamese)
- "literal_warning": string (brief note if word-for-word translation distorts the meaning, else "")

Input:
[
  {
    "id": "BM21",
    "vi_idiom": "Lá lành đùm lá rách"
  },
  {
    "id": "BM22",
    "vi_idiom": "Một con ngựa đau cả tàu bỏ cỏ"
  },
  {
    "id": "BM23",
    "vi_idiom": "Bán anh em xa, mua láng giềng gần"
  },
  {
    "id": "BM24",
    "vi_idiom": "Một điều nhịn, chín điều lành"
  },
  {
    "id": "BM25",
    "vi_idiom": "Thương người như thể thương thân"
  },
  {
    "id": "BM26",
    "vi_idiom": "Lời nói chẳng mất tiền mua, lựa lời mà nói cho vừa lòng nhau"
  },
  {
    "id": "BM27",
    "vi_idiom": "Kính trên nhường dưới"
  },
  {
    "id": "BM28",
    "vi_idiom": "Bầu ơi thương lấy bí cùng, tuy rằng khác giống nhưng chung một giàn"
  },
  {
    "id": "BM29",
    "vi_idiom": "Ở bầu thì tròn, ở ống thì dài"
  },
  {
    "id": "BM30",
    "vi_idiom": "Chín bỏ làm mười"
  }
]

---

# ChatGPT Plus Prompt - Batch 4/5 (10 cau)
# Huong dan: Mo mot cuoc tro chuyen MOI (hoac Temporary Chat) KHONG chua du lieu tham chieu,
# dan toan bo phan ben duoi va luu mang JSON tra ve vao file trong chatgpt_imports/.
# Ghi lai ten model hien thi tren giao dien ChatGPT va ngay chay de dien khi chay import-chatgpt.

You are a bilingual Vietnamese-English linguistics expert specializing in idioms and proverbs. For each Vietnamese idiom or proverb, identify its figurative meaning and provide the most accurate English equivalent. Do NOT translate literally word-for-word if it distorts the figurative meaning. If there is no established, natural English idiom/proverb with closely matching meaning, set has_en_idiom to false, set en_idiom to an empty string "", and provide a concise natural English figurative translation in en_translation. Never invent a fake English idiom.

Task: Translate and analyze each Vietnamese idiom/proverb in the JSON input below.
Return ONLY a valid JSON array (no extra explanation outside the JSON). Keep the exact same order and IDs. Each object MUST have these exact keys:
- "id": string (exact ID from input)
- "vi_idiom": string (exact Vietnamese expression from input)
- "has_en_idiom": boolean (true only if an established, natural English idiom/proverb closely matches; false if none exists)
- "en_idiom": string (the best established English idiom/proverb if has_en_idiom is true, otherwise empty string "")
- "en_translation": string (concise, natural English figurative translation/paraphrase)
- "vi_meaning": string (brief figurative meaning in Vietnamese)
- "literal_warning": string (brief note if word-for-word translation distorts the meaning, else "")

Input:
[
  {
    "id": "BM31",
    "vi_idiom": "Đi hỏi già, về nhà hỏi trẻ"
  },
  {
    "id": "BM32",
    "vi_idiom": "Ăn kỹ no lâu, cày sâu tốt lúa"
  },
  {
    "id": "BM33",
    "vi_idiom": "Ở hiền gặp lành"
  },
  {
    "id": "BM34",
    "vi_idiom": "Ăn trông nồi, ngồi trông hướng"
  },
  {
    "id": "BM35",
    "vi_idiom": "Đánh rắn phải đánh dập đầu"
  },
  {
    "id": "BM36",
    "vi_idiom": "Góp gió thành bão"
  },
  {
    "id": "BM37",
    "vi_idiom": "Một lần bất tín, vạn lần bất tin"
  },
  {
    "id": "BM38",
    "vi_idiom": "Trăm hay không bằng tay quen"
  },
  {
    "id": "BM39",
    "vi_idiom": "Chớ thấy đỏ mà tưởng chín"
  },
  {
    "id": "BM40",
    "vi_idiom": "Còn nước còn tát"
  }
]

---

# ChatGPT Plus Prompt - Batch 5/5 (10 cau)
# Huong dan: Mo mot cuoc tro chuyen MOI (hoac Temporary Chat) KHONG chua du lieu tham chieu,
# dan toan bo phan ben duoi va luu mang JSON tra ve vao file trong chatgpt_imports/.
# Ghi lai ten model hien thi tren giao dien ChatGPT va ngay chay de dien khi chay import-chatgpt.

You are a bilingual Vietnamese-English linguistics expert specializing in idioms and proverbs. For each Vietnamese idiom or proverb, identify its figurative meaning and provide the most accurate English equivalent. Do NOT translate literally word-for-word if it distorts the figurative meaning. If there is no established, natural English idiom/proverb with closely matching meaning, set has_en_idiom to false, set en_idiom to an empty string "", and provide a concise natural English figurative translation in en_translation. Never invent a fake English idiom.

Task: Translate and analyze each Vietnamese idiom/proverb in the JSON input below.
Return ONLY a valid JSON array (no extra explanation outside the JSON). Keep the exact same order and IDs. Each object MUST have these exact keys:
- "id": string (exact ID from input)
- "vi_idiom": string (exact Vietnamese expression from input)
- "has_en_idiom": boolean (true only if an established, natural English idiom/proverb closely matches; false if none exists)
- "en_idiom": string (the best established English idiom/proverb if has_en_idiom is true, otherwise empty string "")
- "en_translation": string (concise, natural English figurative translation/paraphrase)
- "vi_meaning": string (brief figurative meaning in Vietnamese)
- "literal_warning": string (brief note if word-for-word translation distorts the meaning, else "")

Input:
[
  {
    "id": "BM41",
    "vi_idiom": "Tay làm hàm nhai, tay quai miệng trễ"
  },
  {
    "id": "BM42",
    "vi_idiom": "Bán mặt cho đất, bán lưng cho trời"
  },
  {
    "id": "BM43",
    "vi_idiom": "Chân lấm tay bùn"
  },
  {
    "id": "BM44",
    "vi_idiom": "Giật đầu cá, vá đầu tôm"
  },
  {
    "id": "BM45",
    "vi_idiom": "Ăn bữa hôm, lo bữa mai"
  },
  {
    "id": "BM46",
    "vi_idiom": "Làm ngày nào xào ngày ấy"
  },
  {
    "id": "BM47",
    "vi_idiom": "Có thực mới vực được đạo"
  },
  {
    "id": "BM48",
    "vi_idiom": "Đứng mũi chịu sào"
  },
  {
    "id": "BM49",
    "vi_idiom": "Một nghề cho chín còn hơn chín nghề"
  },
  {
    "id": "BM50",
    "vi_idiom": "Kiến tha lâu cũng đầy tổ"
  }
]

