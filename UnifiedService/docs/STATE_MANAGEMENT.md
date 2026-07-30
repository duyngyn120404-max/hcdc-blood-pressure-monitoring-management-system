# State Management

## Vấn đề cần giải quyết

User nhắn tin theo nhiều turn — đo huyết áp sáng, chiều nhắn thêm, tối hỏi thêm thông tin.
Pipeline cần gom tất cả lại thành một bức tranh hoàn chỉnh thay vì xử lý từng tin độc lập.

State management giải quyết: **dữ liệu từ nhiều tin nhắn thuộc cùng một session được cộng dồn lại.**

---

## Kiến trúc tổng quan

```
Turn 1: message → extract() → merge(None, partial)  → save_state()
Turn 2: message → extract() → merge(state, partial) → save_state()
Turn 3: message → extract() → merge(state, partial) → save_state() → clear_state()
                                                                        ↑
                                                              (pipeline pass)
```

Mỗi turn: extract partial từ tin nhắn mới → merge vào state cũ → lưu lại → pipeline xử lý tiếp.

---

## State store — `services/ingestion/state_store.py`

### Lưu ở đâu

Postgres, bảng `ingestion_state`, một row per user:

```sql
user_id    UUID  (PK)
state      JSONB
expires_at TIMESTAMPTZ
updated_at TIMESTAMPTZ
```

### TTL

`STATE_TTL_HOURS = 2` — session hết hạn sau 2 giờ không có tin nhắn mới.

`load_state()` trả về `None` nếu row không tồn tại **hoặc** đã expired.
`save_state()` upsert và reset `expires_at` về `NOW() + 2h` mỗi lần ghi.

Không có background job xóa expired rows — chỉ cần `WHERE expires_at > NOW()` là đủ.

### Functions

```python
load_state(db, user_id) → dict | None   # None = fresh session
save_state(db, user_id, state)          # upsert + reset TTL
clear_state(db, user_id)               # xóa thủ công (chưa dùng)
```

---

## Cấu trúc state dict

```python
{
    # Data fields — accumulated từ nhiều turns
    "bp_readings": [...],
    "patient_info": {"age": 55, "gender": "male", ...},
    "risk_factors": {"diabetes": True, "smoking": False, ...},
    "hmod": {"lvh": False, ...},
    "cardiovascular_disease": {"stroke": True, ...},
    "symptoms": ["headache", "dizziness"],
    "signals": {
        "uncertainty": False,
        "negation": False,
        "temporal": ["hôm qua", "buổi sáng"],
    },

    # Control fields — không phải data lâm sàng
    "_clarification_attempts": {
        "completeness": 1,  # số lần đã hỏi về missing fields
        "validity": 0,      # số lần đã hỏi về invalid values
    },
}
```

`_clarification_attempts` chỉ tồn tại trong state khi đang trong quá trình clarification.
Khi completeness pass, key này bị xóa để counter reset về 0 — phòng trường hợp user đo thêm lần nữa trong cùng session (trong vòng 2 tiếng). Nếu không xóa, reading mới bị incomplete sẽ không được hỏi vì counter đã đạt MAX từ lần đo trước.

---

## Merge strategies — `services/ingestion/merger.py`

Mỗi field có chiến lược merge riêng vì semantic khác nhau:

| Field | Strategy | Lý do |
|---|---|---|
| `bp_readings` | append + dedup | Mỗi reading là một event độc lập, không ghi đè |
| `risk_factors` / `hmod` / `cvd` | True wins | Một khi user xác nhận có bệnh, không thể "bỏ" bằng tin sau |
| `patient_info` | last non-null wins | User có thể cập nhật tuổi, giới tính |
| `symptoms` | append + dedup (case-insensitive) | Mỗi symptom là thông tin mới |
| `signals.temporal` | append | Timestamp/context từ mỗi turn đều có giá trị |
| `signals.uncertainty/negation` | OR (True wins) | Đã nói không chắc thì session này vẫn có uncertainty |

### Dedup bp_readings

Key dedup là tuple `(systolic, diastolic, source, day_period, datetime)`.
Nếu user nhắn lại đúng số đó — không thêm duplicate.

---

## Vòng đời state trong một pipeline run

```
load_state(db, user_id)
    ↓
accumulated = None hoặc dict từ turns trước

extract(message, llm)         ← chỉ xử lý tin nhắn hiện tại
    ↓
partial = ExtractionResult

merge(accumulated, partial)   ← gộp lại
    ↓
merged_state = dict đầy đủ

extraction = state_to_extraction(merged_state)
extraction.reading_quality = check_reading_completeness(...)
    ↓

[completeness check]
    → blocked → save_state(merged_state + updated attempts) → return early
    → pass    → pop _clarification_attempts từ merged_state

save_state(db, user_id, merged_state)   ← luôn save trước khi tiếp tục

[safety check]
    → blocked → save_state(updated attempts) → return early
    → pass

[labeling → curation → insert DB]
```

State luôn được save **trước khi return** — dù pipeline bị block hay pass.
Data turn này không bao giờ bị mất.

---

## Khi nào session kết thúc

Session kết thúc theo một trong hai cách:

**1. TTL tự nhiên** — 2 giờ không hoạt động → `load_state()` trả về None → turn sau bắt đầu session mới.

**2. Manual clear** — `clear_state()` tồn tại nhưng hiện chưa được gọi ở đâu.
Pipeline không tự clear sau khi insert DB thành công — state tự hết hạn theo TTL.

Pipeline không tự clear state sau khi insert DB thành công vì session vẫn đang còn sống.
User có thể đo BP lần 2 trong vòng 2 tiếng — turn đó vẫn thuộc cùng session, cần merge vào state hiện tại.
Nếu clear ngay sau khi pass, turn tiếp theo sẽ load được `None` → state rỗng → BP readings, patient_info, risk_factors từ các turn trước bị mất.

---

## Điểm cần chú ý

**1. `state_to_extraction()` không giữ `reading_quality`**

```python
extraction = state_to_extraction(merged_state)
extraction.reading_quality = check_reading_completeness(extraction.bp_readings)
```

`reading_quality` không lưu vào state — được tính lại mỗi turn từ `bp_readings` hiện tại.
Lý do: sau khi merge, danh sách readings có thể thay đổi → quality phải recalculate.

**2. `_clarification_attempts` reset khi pass**

```python
merged_state.pop("_clarification_attempts", None)
await save_state(db, user_id, merged_state)
```

Reset xảy ra ngay tại completeness check pass — **trước** safety check.
Nếu safety check sau đó bị block, `attempts["validity"]` lấy từ state vừa save (đã reset completeness về 0 nhưng validity vẫn đúng vì pop chỉ xóa key, và attempts được đọc từ `accumulated` ban đầu).

**3. TTL 2 giờ có thể không đủ**

User có thể đo huyết áp sáng, chiều mới nhắn. 2 giờ có thể không đủ trong trường hợp này.
Session-boundary tốt hơn nên dựa trên ngữ cảnh (đã nhắn đủ data chưa) hơn là thời gian cố định — nhưng chưa implement.
