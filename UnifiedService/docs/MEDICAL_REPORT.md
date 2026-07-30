# Medical Report — Tài liệu kỹ thuật

> Code giải thích *cái gì* đang xảy ra — tài liệu này giải thích *tại sao* nó được thiết kế như vậy.
>
> Tài liệu tồn tại vì 3 lý do:
> - **Logic y tế có nguồn gốc rõ ràng** — các ngưỡng như 135/85 mmHg cho HBPM đến từ hướng dẫn lâm sàng ESC/ESH, không phải số tùy tiện. Ghi lại để tránh thay đổi sai về sau.
> - **Hệ thống có nhiều lớp phụ thuộc** — một thay đổi nhỏ ở quality scoring có thể kéo theo source selection → classification → risk. Tài liệu giúp hiểu impact trước khi sửa.
> - **Giảm chi phí onboarding** — dev mới hoặc chính tác giả sau vài tháng cần hiểu lại hệ thống nhanh hơn là đọc từng file code và rulebook YAML.

---

## 1. Overview

### Mục đích

Medical Report là đầu ra tổng hợp của hệ thống phân tích lâm sàng. Nó trả lời 3 câu hỏi cốt lõi dựa trên dữ liệu huyết áp và yếu tố lâm sàng của người dùng:

1. **Huyết áp thuộc nhóm nào?** — bình thường, tiền tăng huyết áp, hay tăng huyết áp
2. **Nếu tăng huyết áp, ở giai đoạn mấy?** — độ 1 hay độ 2
3. **Nguy cơ tim mạch tổng thể là bao nhiêu?** — thấp, trung bình, cao, hay rất cao

Báo cáo giúp người dùng hiểu tình trạng huyết áp của mình và biết bước tiếp theo cần làm — không thay thế chẩn đoán của bác sĩ.

---

### Luồng xử lý tổng thể

```
BP Records (DB)          Clinical Facts (DB)
      │                         │
      ▼                         │
 fetch_accepted_               ▼
 bp_readings()        fetch_accepted_
      │                clinical_facts()
      │                         │
      └──────────┬──────────────┘
                 ▼
          ┌─────────────┐
          │   Stage 1   │  Phân loại huyết áp
          │             │  · Quality scoring
          │             │  · Source selection (ABPM > Home > Clinic)
          │             │  · Category + Stage + Phenotype
          └──────┬──────┘
                 │
         tăng huyết áp?
          ┌──────┴──────┐
         Có            Không
          │              │
          ▼              ▼
   ┌─────────────┐   bỏ qua Stage 2
   │   Stage 2   │  Phân tầng nguy cơ tim mạch
   │             │  · 4 quy tắc symbolic
   │             │  · low / medium / high / very_high
   └──────┬──────┘
          │
          ▼
   ┌─────────────┐
   │   ML Risk   │  Dự đoán nguy cơ bằng machine learning — tham khảo thêm
   └──────┬──────┘
          │
          ▼
   ┌─────────────┐
   │   Report    │  JSON tổng hợp → lưu vào healthcare_reports
   └─────────────┘
```

**Giải thích các bước:**

**BP Records** — Lịch sử đo huyết áp của người dùng, gồm 3 loại nguồn:
- **OBPM** (Office Blood Pressure Monitoring): đo tại phòng khám, do nhân viên y tế thực hiện
- **HBPM** (Home Blood Pressure Monitoring): đo tại nhà, do người dùng tự đo
- **ABPM** (Ambulatory Blood Pressure Monitoring): đo lưu động 24h, thiết bị tự động đo theo chu kỳ

**Clinical Facts** — Các yếu tố lâm sàng đã được xác nhận của người dùng, gồm yếu tố nguy cơ (thừa cân, hút thuốc...), tổn thương cơ quan đích, và bệnh tim mạch đã có.

**Stage 1 — Phân loại huyết áp:** Tổng hợp tất cả chỉ số đo được, đánh giá chất lượng từng nguồn, chọn nguồn tin cậy nhất, rồi phân loại huyết áp vào một trong các nhóm: bình thường, tiền tăng huyết áp, hoặc tăng huyết áp. Nếu tăng huyết áp thì xác định thêm giai đoạn (độ 1 hay độ 2).

**Stage 2 — Phân tầng nguy cơ tim mạch:** Chỉ chạy khi Stage 1 kết luận tăng huyết áp. Kết hợp giai đoạn huyết áp với các yếu tố lâm sàng để xếp người dùng vào 1 trong 4 mức nguy cơ: thấp / trung bình / cao / rất cao. Áp dụng theo thứ tự ưu tiên:

| Quy tắc | Điều kiện | Nguy cơ điển hình |
|---|---|---|
| **Rule 3** | Có bất kỳ bệnh tim mạch nào (đột quỵ, suy tim, bệnh thận mạn giai đoạn 4-5...) | Cao |
| **Rule 2** | ≥ 3 yếu tố nguy cơ thông thường, HOẶC có tiểu đường, tăng cholesterol gia đình, bệnh thận giai đoạn 3, hoặc tổn thương cơ quan đích | Cao (nếu THA độ 1-2) |
| **Rule 1** | 1–2 yếu tố nguy cơ thông thường | Cao (nếu THA độ 1-2) |
| **Default** | Không có yếu tố nguy cơ nào | Cao (nếu THA độ 1-2), Thấp (nếu tiền THA) |

Quy tắc được đánh giá theo thứ tự Rule 3 → Rule 2 → Rule 1 → Default, quy tắc đầu tiên khớp sẽ được áp dụng.

**ML Risk** — Mô hình LightGBM chạy song song với Stage 2, dùng 27 đặc trưng (chỉ số đo, yếu tố lâm sàng, thiết bị...) để cho ra điểm nguy cơ độc lập. Kết quả này mang tính tham khảo, không ghi đè kết quả symbolic.

**Report** — Tổng hợp toàn bộ kết quả từ Stage 1, Stage 2, và ML Risk thành một JSON duy nhất, được lưu vào bảng `healthcare_reports` để hiển thị lên màn hình "Trực quan".

---

### Hai cách lấy báo cáo

| Endpoint | Hành vi |
|---|---|
| `POST /generate_healthcare_report` | Chạy toàn bộ pipeline, persist kết quả mới vào DB |
| `GET /healthcare_report` | Đọc báo cáo gần nhất từ bảng `healthcare_reports`, không chạy pipeline |

Mobile gọi `POST` khi người dùng nhấn "Tạo báo cáo mới", và `GET` khi load màn hình lần đầu.

---

### Nguồn dữ liệu đầu vào

Pipeline đọc từ 2 bảng trong DB:

**`measurement_sessions` + `bp_readings`** — chỉ lấy các session có `status = 'accepted'`, trong time window:
- Clinic (OBPM): 30 ngày gần nhất
- Home (HBPM): 30 ngày gần nhất — sau đó lấy cửa sổ `last_date - 6 ngày` đến `last_date`, tính trung bình trên các readings nằm trong khoảng đó. Không yêu cầu 7 ngày liên tục — user đo cách ngày vẫn được tính, miễn là nằm trong window. Ngày đầu tiên trong window bị bỏ để giảm bias (trừ khi chỉ có 1 ngày duy nhất). Số ngày thực tế có data ảnh hưởng trực tiếp đến quality score: ≥ 7 ngày → high, ≥ 3 ngày → medium, < 3 ngày → low (có thể bị loại khỏi source selection).
- ABPM: 14 ngày gần nhất

**`clinical_facts`** — chỉ lấy các row có `status = 'accepted'`, gồm 3 nhóm:
- `risk_factor`: các yếu tố nguy cơ (thừa cân, hút thuốc, tiểu đường...)
- `hmod`: tổn thương cơ quan đích (thận, tim, não...)
- `cardiovascular_disease`: bệnh tim mạch đã có (đột quỵ, suy tim...)

---

### Trường hợp không có dữ liệu

| Tình huống | Kết quả |
|---|---|
| Không có measurement_sessions nào accepted | Pipeline không chạy, report trả về null |
| Chỉ có HBPM, không có clinic | Stage 1 dùng home data với ngưỡng điều chỉnh -5 mmHg (ESC/ESH), confidence tối đa là medium |
| Có data nhưng quality thấp | Source bị bỏ qua, fallback xuống source có quality cao hơn |
| bp_category != hypertension | Stage 2 không chạy, risk = null |

---

### Kết quả đầu ra — JSON đầy đủ

```jsonc
{
  // ── Phân loại huyết áp (Stage 1) ─────────────────────────────────────
  "classification": {

    // Nhóm huyết áp tổng thể
    "bp_category": "hypertension",
    // Giá trị: "normal" | "elevated" | "hypertension" | "unknown"

    // Giai đoạn tăng huyết áp (chỉ có ý nghĩa khi bp_category = hypertension)
    "bp_stage": "stage1",
    // Giá trị: "stage1" | "stage2" | "none" | "unknown"

    // Kiểu hình huyết áp — so sánh giữa đo tại nhà và tại phòng khám
    "phenotype": "unknown",
    // Giá trị: "none" | "white_coat" | "masked" | "unknown"
    // · none         — cả hai nguồn đều tăng hoặc đều bình thường
    // · white_coat   — tăng tại phòng khám nhưng bình thường tại nhà
    // · masked       — bình thường tại phòng khám nhưng tăng tại nhà
    // · unknown      — thiếu một trong hai nguồn để so sánh

    // Loại THA tổng hợp (dùng nội bộ để tóm tắt kết quả)
    "tha_type": "stage_1",
    // Giá trị: "normal" | "elevated" | "stage_1" | "stage_2" | "hypertension" | "unknown"

    // Nguồn đo được dùng để ra quyết định phân loại
    "source_used": "home",
    // Giá trị: "clinic" | "home" | "abpm_24h" | "unknown"
    // Ưu tiên: ABPM > Home > Clinic

    // Giá trị trung bình sys/dia của nguồn được chọn
    "source_value": "145.2 / 90.4",

    // Độ tin cậy của kết quả phân loại
    "confidence": "medium",
    // Giá trị: "low" | "medium" | "high"
    // Bị giảm xuống nếu: dữ liệu chất lượng thấp, giá trị gần ngưỡng (borderline),
    // hoặc dùng HBPM thay clinic (tự động cap ở medium)

    // Các cờ ảnh hưởng đến kết quả — dùng để debug hoặc hiển thị cảnh báo
    "flags": {
      "category": [],                         // VD: ["borderline", "quality_low"]
      "stage": ["home_adjusted_threshold"],   // VD: ["missing_clinic"]
      "phenotype": ["missing_clinic"]         // VD: ["missing_out_of_office"]
    },

    // Giá trị trung bình theo từng nguồn đo (null nếu không có dữ liệu)
    "averages": {
      "clinic": { "sys": null,  "dia": null  },
      "home":   { "sys": 145.2, "dia": 90.4  },
      "abpm":   { "sys": null,  "dia": null  }
    },

    // Chất lượng dữ liệu theo từng nguồn
    "measurement_quality": [
      {
        "source": "home",
        "quality_score": 0.72,       // Điểm chất lượng 0–1
        "quality_level": "medium",   // "low" | "medium" | "high"
        "usable": true,              // false nếu quality_level = "low"
        "flags": [                   // Lý do giảm điểm
          "temporal_coverage_medium",
          "repeated_measurement_per_session_medium"
        ]
      }
    ],

    // Nguồn của dữ liệu classification này
    "data_source": "live",           // "live" = vừa chạy pipeline | "stored" = đọc từ DB cũ
    "data_timestamp": null           // null nếu live, ISO timestamp nếu stored
  },

  // ── Lý giải lâm sàng (Stage 1 reasoning) ────────────────────────────
  "clinical_reasoning": {
    "explanation": "Home BP average 145/90 mmHg vượt ngưỡng tăng huyết áp...",
    "recommendation": "Khuyến cáo theo dõi thêm và tái khám sau 4 tuần...",
    "confidence": "medium"
  },
  // null nếu pipeline chưa chạy hoặc không có dữ liệu

  // ── Nguy cơ tim mạch (Stage 2) ───────────────────────────────────────
  "risk": {
    "risk_level": "high",
    // Giá trị: "low" | "medium" | "high" | "very_high"
    // null toàn bộ block nếu bp_category != hypertension

    "explanation": "Rule 2 applied: overweight + familyHistoryOfHypertension...",
    "recommendation": "Nguy cơ cao (>10%): cần thay đổi lối sống tích cực...",
    "confidence": "high",

    "data_source": "live",
    "data_timestamp": null
  },

  // ── Nguy cơ từ mô hình ML ────────────────────────────────────────────
  "ml_risk": {
    "risk_score": 0.72,      // Xác suất nguy cơ cao (0–1)
    "risk_label": "high",    // "low" (<0.40) | "medium" (0.40–0.65) | "high" (>=0.65)
    "model_version": "1.0"
  },
  // null nếu model lỗi hoặc không đủ features

  // ── Yếu tố lâm sàng đã xác nhận ─────────────────────────────────────
  "clinical_facts": {
    "risk_factor": {
      "overweight": true,
      "familyHistoryOfHypertension": true,
      "sedentaryLifestyle": true,
      "diabetes": false,
      "smoking": false
    },
    "hmod": {
      "leftVentricularHypertrophy": false,
      "kidneyDamage": false
    },
    "cardiovascular_disease": {
      "coronaryArteryDisease": false,
      "stroke": false
    }
  },

  // ── Metadata ─────────────────────────────────────────────────────────
  "user_id": "2bd9ae3e-...",
  "pipeline_ran": true
  // true  = báo cáo vừa được tạo từ pipeline chạy mới nhất
  // false = không có readings để chạy, dùng dữ liệu cũ trong DB
}
```

---

## 2. Stage 1 — Phân loại huyết áp

Stage 1 là bước đầu tiên của pipeline. Nó nhận các chỉ số đo huyết áp thô, đánh giá chất lượng từng nguồn, chọn nguồn tin cậy nhất, rồi phân loại huyết áp thành category, stage, và phenotype.

---

### Bước 1 — Đánh giá chất lượng dữ liệu (Quality Scoring)

Trước khi phân loại, pipeline chấm điểm chất lượng cho từng nguồn đo. Chỉ nguồn có quality đủ tốt mới được dùng để ra quyết định.

#### Home (HBPM)

Điểm chất lượng tính theo công thức có trọng số:

| Tiêu chí | Trọng số | Cách tính | High | Medium | Low |
|---|---|---|---|---|---|
| Số ngày có data | 30% | Đếm số ngày thực tế có ít nhất 1 reading (ngày không đo không tính) | ≥ 6 ngày có cả sáng + tối | ≥ 3 ngày có cả sáng + tối | < 3 ngày |
| Có đo sáng + tối | 20% | Đếm số ngày có đủ cả morning lẫn evening | Có cả hai buổi, ≥ 2 ngày đủ cặp | Chỉ có một buổi | Không xác định buổi nào |
| Số lần đo mỗi buổi | 15% | Trung bình số readings trên tất cả buổi thực tế có đo | avg ≥ 2 lần/buổi | avg 1–2 lần/buổi | 0 |
| Chất lượng thiết bị | 15% | `device_validated` = true chỉ khi **tất cả** readings đều validated. `device_type` = giá trị chung nếu tất cả dùng cùng loại, ngược lại = unknown | Tất cả validated + upper arm | Tất cả validated + wrist | Có ít nhất 1 reading không validated, hoặc device_type không đồng nhất |
| Điều kiện đo | 10% | `position`: nếu tất cả readings cùng tư thế thì lấy giá trị đó, khác nhau thì = unknown. `rested_minutes`: lấy giá trị nhỏ nhất trong tất cả readings | Ngồi + min rested ≥ 5 phút | Ngồi + min rested ≥ 3 phút | Ngồi nhưng không rõ / rested < 3 phút / tư thế không đồng nhất / không phải ngồi |
| Đầy đủ dữ liệu | 10% | Kiểm tra toàn bộ readings, không phải trung bình | Tất cả có đủ sys/dia/timestamp | Thiếu timestamp | Thiếu sys hoặc dia |

**Tổng hợp score theo trọng số:**

```
overall_score = 0.30 × temporal_coverage_score
              + 0.20 × within_day_pattern_score
              + 0.15 × repeated_measurement_score
              + 0.15 × device_quality_score
              + 0.10 × measurement_condition_score
              + 0.10 × completeness_score
```

**Score → Level:**
- `>= 0.80` → `high`
- `0.60 – 0.79` → `medium`
- `< 0.60` → `low`

Level này quyết định source có được dùng để phân loại không — source có `quality_level = low` bị loại khỏi source selection (trừ clinic).

**Ví dụ thực tế** — user đo 1 ngày duy nhất, sáng + tối, 1 lần/buổi, thiết bị validated upper arm, ngồi nghỉ 5 phút, đủ sys/dia:

| Tiêu chí | Score |
|---|---|
| temporal_coverage (1 ngày) | 0.20 |
| within_day_pattern (có cả sáng + tối) | 1.00 |
| repeated_measurement (1 lần/buổi) | 0.50 |
| device_quality (validated + upper arm) | 1.00 |
| measurement_condition (ngồi + 5 phút) | 1.00 |
| completeness (đủ hết) | 1.00 |

```
overall = 0.30×0.20 + 0.20×1.00 + 0.15×0.50 + 0.15×1.00 + 0.10×1.00 + 0.10×1.00
        = 0.06 + 0.20 + 0.075 + 0.15 + 0.10 + 0.10
        = 0.685 → medium
```

Đủ để được chọn làm source (không bị loại), nhưng confidence sẽ bị cap ở medium.

#### Phân loại flags chất lượng (Home)

Flags được sinh ra theo format `{tiêu_chí}_{level}` khi tiêu chí đó không đạt `high`. Chúng là nguồn để reasoning và recommendation giải thích tại sao confidence bị giảm.

| Flag | Ý nghĩa |
|---|---|
| `temporal_coverage_medium` | Số ngày đo đủ sáng + tối chỉ ở mức trung bình (3–5 ngày) |
| `temporal_coverage_low` | Quá ít ngày có dữ liệu (< 3 ngày) |
| `temporal_coverage_unmatched` | Không khớp bất kỳ rule nào — không xác định được |
| `within_day_pattern_medium` | Chỉ có một buổi đo (sáng hoặc tối), thiếu cặp |
| `within_day_pattern_low` | Không xác định được buổi đo |
| `repeated_measurement_medium` | Trung bình < 2 lần/buổi |
| `repeated_measurement_low` | Không có lần đo nào |
| `device_quality_medium` | Thiết bị validated nhưng dùng cổ tay (wrist) |
| `device_quality_low` | Có ít nhất 1 reading không validated hoặc loại thiết bị không đồng nhất |
| `measurement_condition_medium` | Ngồi nghỉ 3–4 phút (chưa đủ 5 phút) |
| `measurement_condition_low` | Ngồi nhưng không rõ thời gian nghỉ / nghỉ < 3 phút / tư thế không phải ngồi |
| `completeness_medium` | Thiếu timestamp trong một số readings |
| `completeness_low` | Thiếu sys hoặc dia |

Ngoài flags chất lượng, còn có **flags phân loại** sinh ra ở các bước category / stage / phenotype:

| Flag | Sinh ra ở bước | Ý nghĩa |
|---|---|---|
| `borderline` | Category, Stage | Giá trị nằm trong ±5 mmHg với ngưỡng quyết định |
| `quality_low` | Category, Stage, Phenotype | Nguồn được chọn có quality = low |
| `unknown_source` | Category | Không chọn được nguồn nào |
| `home_adjusted_threshold` | Stage | Dùng HBPM để phân stage thay clinic (ngưỡng -5 mmHg) |
| `not_hypertension` | Stage | bp_category != hypertension, không cần phân stage |
| `missing_clinic` | Stage, Phenotype | Không có dữ liệu clinic |
| `missing_home` | Stage | Không có dữ liệu home |
| `missing_out_of_office` | Phenotype | Không có nguồn ngoài phòng khám để so sánh |

---

#### Clinic (OBPM)

Chấm điểm đơn giản hơn dựa trên số lần đo và thời gian nghỉ:

| Điều kiện | Level |
|---|---|
| ≥ 2 lần đo + nghỉ ≥ 5 phút | `high` |
| ≥ 1 lần đo | `medium` |
| Không có data | `low` |

#### ABPM (24h)

Đánh giá dựa trên thời lượng đo, số readings hợp lệ, có đủ data ban ngày và ban đêm, và khoảng cách giữa các lần đo.

---

### Bước 2 — Chọn nguồn (Source Selection)

Pipeline chọn nguồn theo thứ tự ưu tiên **ABPM → Home → Clinic**. Nguồn được chọn khi có data và quality không phải `low`:

```
if ABPM available AND quality != low  →  dùng ABPM
elif Home available AND quality != low →  dùng Home
elif Clinic available                  →  dùng Clinic (không yêu cầu quality tối thiểu)
else                                   →  source = unknown → bp_category = unknown
```

> Clinic không bị loại theo quality vì trong thực tế phòng khám ít khi có đủ điều kiện lý tưởng, nhưng vẫn là nguồn có giá trị lâm sàng.

---

### Bước 3 — Phân loại huyết áp (BP Category)

Sau khi chọn được nguồn, áp ngưỡng tương ứng:

| Nguồn | Normal | Elevated | Hypertension |
|---|---|---|---|
| **Clinic (OBPM)** | sys < 120 và dia < 70 | 120–139 hoặc 70–89 | sys ≥ 140 hoặc dia ≥ 90 |
| **Home (HBPM)** | sys < 120 và dia < 70 | 120–134 hoặc 70–84 | sys ≥ 135 hoặc dia ≥ 85 |
| **ABPM (24h)** | sys < 115 và dia < 65 | 115–129 hoặc 65–79 | sys ≥ 130 hoặc dia ≥ 80 |

> Nếu sys và dia rơi vào hai nhóm khác nhau, ưu tiên nhóm **nặng hơn**. Ví dụ sys = normal nhưng dia = hypertension → kết quả là hypertension.

---

### Bước 4 — Xác định giai đoạn (BP Stage)

Chỉ chạy khi `bp_category = hypertension`. Giai đoạn được xác định theo nguồn có sẵn:

**Ưu tiên clinic:**

| Ngưỡng | Stage |
|---|---|
| sys ≥ 160 hoặc dia ≥ 100 | `stage2` |
| sys ≥ 140 hoặc dia ≥ 90 | `stage1` |

**Fallback về Home khi không có clinic — ESC/ESH -5 mmHg rule:**

Ngưỡng HBPM thấp hơn clinic 5 mmHg vì đo tại nhà trong điều kiện thư giãn hơn:

| Ngưỡng Home | Stage tương đương |
|---|---|
| sys ≥ 155 hoặc dia ≥ 95 | `stage2` |
| sys ≥ 135 hoặc dia ≥ 85 | `stage1` |

Khi dùng home để phân stage, confidence tự động bị **cap ở medium** và thêm flag `home_adjusted_threshold`.

---

### Bước 5 — Xác định kiểu hình (Phenotype)

So sánh huyết áp tại phòng khám với huyết áp ngoài phòng khám (ưu tiên ABPM, fallback Home):

| Clinic | Ngoài phòng khám | Phenotype |
|---|---|---|
| Cao | Bình thường | `white_coat` — tăng huyết áp áo choàng trắng |
| Bình thường | Cao | `masked` — tăng huyết áp ẩn |
| Cao | Cao | `none` — tăng huyết áp duy trì |
| Bình thường | Bình thường | `none` |
| Thiếu clinic hoặc thiếu nguồn ngoài | — | `unknown` |

Ngưỡng "cao" theo từng nguồn: Clinic ≥ 140/90, Home ≥ 135/85, ABPM ≥ 130/80.

---

### Điều chỉnh độ tin cậy (Confidence)

Không phải bước riêng — mỗi step (category, stage, phenotype) tự tính confidence của mình ngay sau khi ra kết quả. Confidence ban đầu bằng quality level của nguồn được chọn, sau đó bị giảm xuống trong các trường hợp:

| Tình huống | Tác động |
|---|---|
| Giá trị nằm trong vòng ±5 mmHg với ngưỡng quyết định (borderline) | Giảm 1 mức |
| Dùng HBPM để phân stage thay clinic | Cap tối đa ở `medium` |
| Quality của nguồn = `low` | Confidence = `low` |
| Source = `unknown` | Confidence = `low` |

---

### Chưa được ghi lại

- **ABPM quality scoring** — tiêu chí và trọng số cho nguồn ABPM 24h (duration_hours, valid_readings, has_day_data, has_night_data, interval_minutes...)
- **Clinic quality scoring chi tiết** — bảng đầy đủ với clinic_readings_count và clinic_rest_minutes
- **Home averages tính theo session** — group by ngày + buổi trước rồi mới tính mean, không phải trung bình thô toàn bộ readings
- **Edge cases** — sys/dia lệch nhóm chọn nhóm nặng hơn; clinic white-coat vẫn stage theo clinic; phenotype unknown khi thiếu clinic dù có home/ABPM

---

## 3. Stage 2 — Phân tầng nguy cơ tim mạch

Stage 2 chỉ chạy khi Stage 1 kết luận `bp_category = hypertension`. Mục tiêu là xếp người dùng vào 1 trong 4 mức nguy cơ tim mạch tổng thể dựa trên **giai đoạn huyết áp** kết hợp với **yếu tố lâm sàng**.

---

### Đầu vào

Stage 2 nhận 4 nhóm dữ liệu:

| Nhóm | Ý nghĩa | Nguồn |
|---|---|---|
| `bp_stage` | Giai đoạn huyết áp từ Stage 1 (`stage1` / `stage2`) | Stage1Result |
| `riskFactors` | Toàn bộ yếu tố nguy cơ — gồm **thông thường** và **đặc biệt** (xem bên dưới) | clinical_facts["risk_factor"] |
| `hmod` | Tổn thương cơ quan đích (thận, tim, não...) | clinical_facts["hmod"] |
| `cardiovascularDisease` | Bệnh tim mạch đã có | clinical_facts["cardiovascular_disease"] |

`riskFactors` chứa 2 loại yếu tố nguy cơ với cách đếm khác nhau trong các rule:

**Yếu tố nguy cơ thông thường** (dùng để đếm `non_special_rf_count` trong Rule 1 và Rule 2):
tuổi > 65, giới tính nam, nhịp tim > 80, thừa cân, mỡ máu cao, tiền sử gia đình tăng huyết áp, mãn kinh sớm, hút thuốc, yếu tố kinh tế xã hội, mãn kinh, ít vận động.

**Yếu tố nguy cơ đặc biệt** (được kiểm tra riêng trong Rule 2, không tính vào `non_special_rf_count`):
- `diabetes` — tiểu đường
- `familialHypercholesterolemia` — tăng cholesterol gia đình

Lý do tách riêng: hai yếu tố này có trọng lượng lâm sàng cao hơn — chỉ cần 1 trong 2 là đủ để kích hoạt Rule 2, không cần đến ngưỡng 3 yếu tố thông thường.

Các giá trị boolean trong clinical_facts được chuẩn hoá trước khi đánh giá: chuỗi `"true"/"yes"/"1"`, số nguyên `1`, đều được chấp nhận là `True`.

---

### Logic phân tầng — 4 quy tắc theo thứ tự ưu tiên

Quy tắc được đánh giá theo thứ tự từ Rule 3 → Rule 2 → Rule 1 → Default. Quy tắc đầu tiên khớp thì dừng.

#### Rule 3 — Bệnh tim mạch đã có

**Điều kiện:** Có ít nhất 1 trong các bệnh sau:

- Bệnh động mạch vành (`coronaryArteryDisease`)
- Suy tim (`heartFailure`)
- Đột quỵ (`stroke`)
- Bệnh mạch máu ngoại vi (`peripheralVascularDisease`)
- Rung nhĩ (`atrialFibrillation`)
- Bệnh thận mạn giai đoạn 4 (`ckdStage4`)
- Bệnh thận mạn giai đoạn 5 (`ckdStage5`)

**Kết quả theo bp_stage:**

| bp_stage | Nguy cơ |
|---|---|
| prehypertension 120–129/70–79 | `medium` |
| Tất cả còn lại | `high` |

#### Rule 2 — Hồ sơ nguy cơ phức tạp

**Điều kiện:** Thoả mãn ít nhất 1 trong các tiêu chí:
- ≥ 3 yếu tố nguy cơ thông thường, HOẶC
- Có tiểu đường (`diabetes`), HOẶC
- Tăng cholesterol gia đình (`familialHypercholesterolemia`), HOẶC
- Bệnh thận mạn giai đoạn 3 (`ckdStage3`), HOẶC
- Có bất kỳ tổn thương cơ quan đích nào (HMOD)

**Kết quả theo bp_stage:**

| bp_stage | Nguy cơ |
|---|---|
| prehypertension 120–129/70–79 | `low` |
| prehypertension 130–139/80–89 | `medium` |
| stage1 | `high` |
| stage2 | `high` |
| unknown | `medium` |

#### Rule 1 — 1–2 yếu tố nguy cơ thông thường

**Điều kiện:** Số yếu tố nguy cơ thông thường = 1 hoặc 2 (tiểu đường và tăng cholesterol gia đình không được tính ở rule này).

**Kết quả theo bp_stage:**

| bp_stage | Nguy cơ |
|---|---|
| prehypertension 120–129/70–79 | `low` |
| prehypertension 130–139/80–89 | `low` |
| stage1 | `high` |
| stage2 | `high` |
| unknown | `low` |

#### Default — Không có yếu tố nguy cơ nào

**Điều kiện:** Không khớp với Rule 3, 2, 1.

| bp_stage | Nguy cơ |
|---|---|
| stage1 | `high` |
| stage2 | `high` |
| Tất cả còn lại | `low` |

> **Lưu ý thiết kế:** THA giai đoạn 1 và 2 luôn cho kết quả `high` ở cả Rule 1 và Default — không có trường hợp nào THA đã được xác nhận mà nguy cơ thấp hơn `high`. Điều này phản ánh quan điểm lâm sàng: một khi đã tăng huyết áp, dù không có yếu tố nguy cơ kèm theo, nguy cơ tim mạch dài hạn vẫn ở mức cao.

---

### Độ tin cậy Stage 2

Confidence Stage 2 kế thừa từ confidence Stage 1 — vì `bp_stage` là đầu vào quyết định của Stage 2, nếu Stage 1 không chắc chắn về giai đoạn thì Stage 2 cũng không thể tự tin hơn:

| Stage 1 confidence | Stage 2 confidence |
|---|---|
| `high` | `high` |
| `medium` | `medium` |
| `low` | `low` |
| Không có dữ liệu | `low` |


---

### Giải thích tự động (Explanation)

Stage 2 sinh text giải thích bằng tiếng Việt, gồm 3 phần: giá trị huyết áp thực tế → yếu tố phát hiện → kết luận nguy cơ.

**Rule 3** — có bệnh tim mạch:
> *"Huyết áp 145/90 mmHg đo tại nhà — tăng huyết áp độ 1. Có bệnh tim mạch đã xác định: đột quỵ, suy tim. Đây là yếu tố nguy cơ cao nhất — nguy cơ tim mạch tổng thể: cao."*

**Rule 2** — hồ sơ phức tạp:
> *"Huyết áp 152/95 mmHg đo tại nhà — tăng huyết áp độ 2. Phát hiện: 3 yếu tố nguy cơ (thừa cân/béo phì, hút thuốc lá, ít vận động); tiểu đường; tổn thương cơ quan đích (tổn thương thận). Nguy cơ tim mạch tổng thể: cao."*

**Rule 1** — 1–2 yếu tố nguy cơ:
> *"Huyết áp 142/91 mmHg đo tại nhà — tăng huyết áp độ 1. Có 2 yếu tố nguy cơ: thừa cân/béo phì, tiền sử gia đình tăng huyết áp. Nguy cơ tim mạch tổng thể: cao."*

**Default** — không có yếu tố nguy cơ:
> *"Huyết áp 141/90 mmHg đo tại nhà — tăng huyết áp độ 1. Không phát hiện yếu tố nguy cơ bổ sung. Nguy cơ tim mạch tổng thể: cao."*

---

## 4. ML Risk — Dự đoán nguy cơ bằng Machine Learning

ML Risk chạy song song với Stage 2, độc lập với logic symbolic. Kết quả của nó là **tham khảo thêm** — không ghi đè kết quả từ Stage 2.

---

### Mô hình

**LightGBM** — gradient boosting tree model, được load từ file `ml_models/risk_classification_model.txt`. Model được load lazy (chỉ load lần đầu khi gọi, sau đó cache trong memory).

---

### 27 đặc trưng đầu vào

Đặc trưng được xây dựng từ 3 nguồn: Stage1Result, clinical facts, và reading gần nhất.

**Chỉ số huyết áp (7 features):**

| Feature | Nguồn | Mô tả |
|---|---|---|
| `systolic` | reading cuối hoặc clinic_sys | Huyết áp tâm thu |
| `diastolic` | reading cuối hoặc clinic_dia | Huyết áp tâm trương |
| `pulse_pressure` | sys – dia | Áp lực mạch |
| `map` | dia + pulse_pressure/3 | Mean arterial pressure |
| `rested_minutes` | reading cuối | Thời gian nghỉ trước khi đo |
| `device_validated` | reading cuối | Thiết bị đã được kiểm định (0/1) |
| `num_risk_facts` | tổng hợp clinical facts | Số yếu tố nguy cơ lâm sàng có = True |

**Biến categorical (one-hot, 10 features):**

| Feature | Giá trị |
|---|---|
| `day_period_morning/evening/night` | Buổi đo của reading cuối |
| `position_sitting/standing` | Tư thế đo |
| `device_type_manual/microlife/omron` | Loại thiết bị |
| `bp_source_clinic/manual` | Nguồn đo |

**Yếu tố lâm sàng (10 features):**

Mỗi feature là 0/1, tương ứng với 10 nhóm nguy cơ được gộp lại từ các key DB camelCase:

| Feature model | Key DB nguồn |
|---|---|
| `fact_ckd` | `kidneyDamage`, `ckdStage3`, `ckdStage4`, `ckdStage5` |
| `fact_cvd` | `coronaryArteryDisease`, `heartFailure`, `stroke`, `peripheralVascularDisease`, `atrialFibrillation` |
| `fact_diabetes` | `diabetes` |
| `fact_dyslipidemia` | `highLDLOrTriglyceride`, `familialHypercholesterolemia` |
| `fact_family_history_htn` | `familyHistoryOfHypertension` |
| `fact_high_salt_diet` | `highSaltDiet` |
| `fact_obesity` | `overweight` |
| `fact_sedentary_lifestyle` | `sedentaryLifestyle` |
| `fact_sleep_apnea` | `sleepApnea` |
| `fact_smoking` | `smoking` |

Khi nhiều DB key cùng map vào 1 model feature, áp dụng OR-combine: nếu bất kỳ key nào là `True` thì feature = 1.

---

### Đầu ra

| Trường | Loại | Mô tả |
|---|---|---|
| `risk_score` | float 0–1 | Xác suất nguy cơ cao từ model |
| `risk_label` | string | `"high"` (≥ 0.65) / `"medium"` (0.40–0.64) / `"low"` (< 0.40) |
| `model_version` | string | Phiên bản model hiện tại (`"1.0"`) |

---

### Khi nào ML Risk bị bỏ qua

ML Risk được wrap trong try/except — nếu xảy ra bất kỳ lỗi nào (thiếu thư viện, thiếu model file, feature không hợp lệ...) thì `ml_risk = null` trong report, pipeline vẫn tiếp tục bình thường.

---

## 5. Vòng đời dữ liệu

### Dữ liệu được lưu ở đâu

Mỗi lần `POST /generate_healthcare_report` chạy, flow đọc/ghi như sau:

**Đầu POST — đọc từ DB:**

Pipeline tự đọc tất cả dữ liệu cần thiết, không nhận input từ client:
- `measurement_sessions JOIN bp_readings` (status = accepted, trong time window) — nguồn chính để chạy pipeline
- `clinical_facts` (status = accepted) — yếu tố lâm sàng đã xác nhận

**Trong POST — ghi kết quả mới:**

| Bảng | Nội dung | Ghi khi nào |
|---|---|---|
| `clinical_classifications` | bp_category, bp_stage, phenotype, source, confidence, flags | Sau Stage 1 |
| `measurement_evaluation` | quality_score, quality_level, usable, flags theo từng nguồn | Sau Stage 1 |
| `clinical_reasonings` | Lý giải lâm sàng text, recommendation, confidence | Sau Stage 1 |
| `risk_assessments` + `risk_reasonings` | risk_level, explanation, recommendation | Sau Stage 2 (chỉ khi hypertension) |
| `ml_risk_predictions` | risk_score, risk_label, model_version | Sau ML Risk |
| `healthcare_reports` | Snapshot toàn bộ report JSON — tất cả kết quả trên gộp lại | Cuối pipeline |

**GET — chỉ đọc snapshot:**

`GET /healthcare_report` chỉ đọc `healthcare_reports`, không đọc các bảng lịch sử. Các bảng lịch sử tồn tại để truy vết từng lần chạy pipeline và cho `assessment_comparison` so sánh 2 phiên.

---

### Khi dữ liệu cũ vẫn hiển thị

`GET /healthcare_report` chỉ đọc row mới nhất trong `healthcare_reports`. Nếu pipeline vừa fix bug, dữ liệu cũ trong `healthcare_reports` sẽ vẫn hiển thị cho đến khi user nhấn "Tạo báo cáo mới".

Các bảng lịch sử (`clinical_classifications`, `measurement_evaluation`, `clinical_reasonings`...) có thể chứa row cũ từ các lần chạy trước — nhưng không ảnh hưởng đến report hiển thị vì GET không đọc các bảng này.

Nếu cần reset về sạch (thường khi debug hoặc sau khi fix bug nghiêm trọng), chỉ cần DELETE row trong `healthcare_reports` theo `user_id` — các bảng lịch sử không cần thiết phải xoá.

---

### Hướng dẫn debug

#### Report hiển thị sai hoặc cũ

Kiểm tra row mới nhất trong `healthcare_reports`:

```sql
SELECT created_at, pipeline_ran, bp_category, bp_stage, risk_level
FROM healthcare_reports
WHERE user_id = '<user_id>'
ORDER BY created_at DESC
LIMIT 5;
```

Nếu `measured_at` cũ → user chưa nhấn "Tạo báo cáo mới" sau khi có dữ liệu mới. Nếu `pipeline_ran = false` → pipeline không chạy được, xem measurement_sessions bên dưới.

---

#### Pipeline không chạy (`pipeline_ran = false`)

Kiểm tra measurement_sessions có data không:

```sql
SELECT source, status, created_at
FROM measurement_sessions
WHERE user_id = '<user_id>' AND status = 'accepted'
ORDER BY created_at DESC
LIMIT 10;
```

Không có row nào → user chưa có dữ liệu huyết áp được chấp nhận → report rỗng là đúng.

---

#### bp_category = unknown

Nguyên nhân thường gặp:
- Không có source nào đủ quality để chọn
- Tất cả readings cùng 1 ngày → quality `temporal_coverage` thấp → source bị loại

Kiểm tra quality của từng source:

```sql
SELECT source, quality_score, quality_level, usable, flags
FROM measurement_evaluation
WHERE classification_id = (
    SELECT id FROM clinical_classifications
    WHERE user_id = '<user_id>'
    ORDER BY created_at DESC LIMIT 1
);
```

Xem cột `flags` để biết tiêu chí nào bị giảm điểm.

---

#### Risk = null dù có bp_category

`risk` chỉ có khi `bp_category = hypertension`. Nếu category là `elevated` hoặc `normal` thì Stage 2 không chạy — đây là behavior đúng.

---

#### Explanation hoặc reasoning sai

Text được sinh tại thời điểm pipeline chạy và persist vào `healthcare_reports`. Nếu vừa fix bug logic → cần user POST lại để tạo report mới. Không có cơ chế tự động tính lại report cũ.

---

#### Reset dữ liệu để test lại

Xoá report cũ để GET trả về null (buộc user phải generate mới):

```sql
DELETE FROM healthcare_reports
WHERE user_id = '<user_id>';
```

Các bảng lịch sử (`clinical_classifications`, `measurement_evaluation`...) không cần xoá — không ảnh hưởng đến report hiển thị.

---

#### Theo dõi pipeline qua Langfuse

Mỗi lần POST chạy sẽ tạo một trace trong Langfuse với tên `generate_healthcare_report`. Trace gồm các span:
- `healthcare_report.fetch_db` — thời gian fetch và số readings tìm được
- `healthcare_report.stage1` — bp_category, bp_stage, confidence đầu ra
- `healthcare_report.ml_risk` — risk_score, hoặc error nếu model lỗi
- `healthcare_report.stage2` — risk_level, confidence (chỉ khi hypertension)

Đây là nơi đầu tiên cần xem khi pipeline cho kết quả bất thường.

---

### Giới hạn hiện tại

| Vấn đề | Chi tiết |
|---|---|
| Không có versioning cho rulebook | Khi thay đổi rulebook YAML, các report cũ không bị tính lại — `healthcare_reports` lưu kết quả tại thời điểm chạy |
| ML Risk là tham khảo | Model LightGBM hiện tại được train trên dữ liệu giả lập — kết quả chưa được validate lâm sàng |
| ABPM hiếm khi có data | Trong thực tế ít user có ABPM 24h — source selection thường fallback về Home hoặc Clinic |
| clinical_facts thưa | Nếu user chưa khai báo yếu tố lâm sàng, Stage 2 và ML Risk chạy với facts rỗng — kết quả vẫn hợp lệ nhưng kém chính xác |

---

## 6. Công việc còn lại để hoàn thiện

### Testing

Hiện tại backend có test cho Stage 1 pipeline và Stage 2 assessment, nhưng còn thiếu:

**Backend:**
- `healthcare_report_service.py` — orchestration chính, chưa có test nào
- `ml_risk/feature_builder.py` — key mapping camelCase → snake_case, OR-combine logic
- `ml_risk/predictor.py` — score → label thresholds, xử lý lỗi load model
- `api/routes/assessment.py` — các endpoint POST/GET chưa có integration test
- `repositories/assessment_repository.py` — các query persist/fetch

**Mobile:**
- Chưa có test framework nào được cấu hình
- `stat.tsx` — conditional rendering phức tạp, chưa có test

---

### UI

Màn hình stat hiện tại hiển thị đủ các block chính. Còn thiếu:

| Hạng mục | Chi tiết |
|---|---|
| Giải thích flags | Flags trong `measurement_quality` hiển thị dạng text thô — chưa có tooltip hoặc chú thích ý nghĩa |
| Màn hình so sánh phiên | API `assessment_comparison` đã có nhưng chưa có màn hình hiển thị diff giữa 2 lần phân tích |
| Lịch sử report | Chỉ hiển thị report mới nhất — chưa có timeline xem lại các lần trước |
| `source_value` | Giá trị trung bình sys/dia của nguồn được chọn có trong report nhưng chưa hiển thị trong classification card |

---

### ML

**Cần làm trước khi dùng thực tế:**

| Hạng mục | Chi tiết |
|---|---|
| Validate feature đầu vào | Chưa có kiểm tra bounds (BP < 0 hoặc > 300), NaN detection trước khi gọi `model.predict` |
| Model versioning | `model_version` đang hardcode `"1.0"` — cần cơ chế track khi retrain |
| Ghi log lỗi ML | Exception hiện tại chỉ set `ml_result = None`, không log feature vector gây lỗi |

**Cần khi có đủ dữ liệu thực:**

| Hạng mục | Chi tiết |
|---|---|
| Retrain với dữ liệu thực | Model hiện tại train trên dữ liệu giả lập — cần ~500–1000 user có outcome thực |
| Thay features BP | `systolic/diastolic` đang lấy từ reading cuối — nên dùng trung bình từ Stage 1 |
| Feature importance | Thêm SHAP hoặc feature importance để giải thích tại sao model cho kết quả đó |
