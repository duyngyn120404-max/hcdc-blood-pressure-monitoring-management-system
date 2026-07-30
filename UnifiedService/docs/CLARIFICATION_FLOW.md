# Clarification Flow

## Tại sao cần clarification

Ingestion pipeline cần data đầy đủ để clinic engine tính toán chính xác.
User nhắn tự nhiên thường thiếu context — không nói đo ở đâu, tư thế gì, hay nhập nhầm số.
Thay vì reject data hoặc âm thầm insert thiếu, pipeline hỏi lại user tối đa 2 lần trước khi tiếp tục.

---

## Hai loại clarification

### 1. Completeness clarification
**Khi nào:** BP readings thiếu ít nhất một trong 5 critical fields:
`source`, `position`, `rested_minutes`, `datetime`, `day_period`

**Lưu ý:** `datetime` và `day_period` được extractor tự fill (now + infer từ giờ),
nên trong thực tế chỉ còn 3 fields có thể missing: `source`, `position`, `rested_minutes`.

**Câu hỏi mẫu:**
```
- Bạn đo ở đâu? (tại nhà / phòng khám / máy theo dõi 24h)
- Bạn đo huyết áp ở tư thế nào? (ngồi / đứng / nằm)
- Bạn đã nghỉ ngơi bao nhiêu phút trước khi đo?
```

Gộp tất cả câu hỏi missing vào 1 message — LLM đủ khả năng extract nhiều answers từ 1 reply.

### 2. Validity clarification
**Khi nào:** BP readings có giá trị sinh lý bất khả thi:
- `systolic > 300` hoặc `< 50`
- `diastolic > 200` hoặc `< 30`
- `systolic < diastolic`
- `systolic - diastolic < 10` (pulse pressure quá hẹp)

**Câu hỏi mẫu:**
```
Chỉ số huyết áp có vẻ bất thường. Bạn có thể kiểm tra lại máy đo và nhập lại không?
Chi tiết: systolic 400 out of range [50–300]
```

---

## Tại sao giới hạn 2 lần

Nếu hỏi mãi đến khi đủ data, user có thể bị kẹt — không biết hoặc không muốn cung cấp thông tin.
Sau 2 lần hỏi, pipeline tiếp tục với data hiện có.

Hậu quả: clinic engine nhận data thiếu → report kém chính xác hơn.
Đây là **lỗi của user**, không phải lỗi hệ thống — hệ thống đã làm đúng trách nhiệm.

---

## Cơ chế tracking — `_clarification_attempts`

State session lưu một object theo dõi số lần đã hỏi mỗi loại:

```python
"_clarification_attempts": {
    "completeness": 0,  # số lần đã hỏi về missing fields
    "validity": 0,      # số lần đã hỏi về invalid values
}
```

Hai counter độc lập nhau — hết lượt completeness không ảnh hưởng đến validity và ngược lại.

```
Turn 1: BP incomplete → hỏi completeness (attempts["completeness"] = 1)
Turn 2: user bỏ qua, BP vẫn incomplete → hỏi lại (attempts["completeness"] = 2)
Turn 3: hết lượt completeness → pipeline tiếp tục dù vẫn incomplete
         → nếu BP invalid → hỏi validity (attempts["validity"] = 1)
```

Counter bị reset về `{}` ngay khi pipeline pass thành công — session mới bắt đầu sạch.

---

## Thứ tự ưu tiên

Completeness check **trước** validity check trong orchestrator.
Lý do: không có ý nghĩa validate range của một reading thiếu context.
Hỏi completeness trước để có đủ data, rồi mới validate giá trị.

```
extract()
    ↓
completeness check → blocked? → hỏi completeness
    ↓ pass
validity check → blocked? → hỏi validity
    ↓ pass
labeling → curation → insert DB
```

---

## Điều gì xảy ra khi pipeline bị block

```python
return IngestionResult(
    needs_clarification=True,
    clarification=ClarificationRequest(questions=[...]),
    extraction=extraction,  # data đã extract được, lưu vào state
    safety=None,            # chưa chạy đến
    label=None,
    curation=None,
)
```

- State được **save trước khi return** — data turn này không bị mất
- Turn sau user reply → extract lại → merge vào state cũ → check lại từ đầu
- Nếu user trả lời đủ → readings trở thành complete → pipeline tiếp tục

---

## Chỗ dễ nhầm

**1. Clarification không xóa state cũ**

Khi pipeline bị block, state vẫn được lưu đầy đủ (kể cả BP readings từ turn này).
Turn sau extract thêm → merge vào → không bị mất data.

**2. `datetime` và `day_period` hiếm khi missing**

Extractor tự fill 2 field này nên completeness clarification thực tế chỉ hỏi về
`source`, `position`, `rested_minutes`. Nếu thấy clarification hỏi về datetime/day_period
thì có thể có bug ở `_fill_reading_defaults()`.

**3. Validity clarification chạy sau completeness**

Nếu readings vừa incomplete vừa invalid, user sẽ thấy completeness questions trước.
Validity questions chỉ xuất hiện sau khi completeness pass (hoặc hết lượt).
