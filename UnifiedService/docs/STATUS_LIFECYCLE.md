# Status Lifecycle

## Tổng quan

Mỗi record trong `measurement_sessions` và `clinical_facts` có một `status` field
quyết định record đó có được dùng trong clinic engine không và có cần bác sĩ review không.

## Các giá trị status

| Status | Ý nghĩa | Ai set |
|---|---|---|
| `pending` | Chờ bác sĩ review | Labeler (khi readings incomplete) |
| `accepted` | Đã được xác nhận — vào clinic engine | Labeler (auto) hoặc bác sĩ qua `/ingest/review` |
| `rejected` | Bác sĩ từ chối — không dùng | Bác sĩ qua `/ingest/review` |

## Luồng chuyển status

```
ingest()
    │
    ├─ readings complete   → status = "accepted"  → clinic engine dùng ngay
    │
    └─ readings incomplete → status = "pending"   → chờ bác sĩ
                                    │
                                    ├─ PATCH /ingest/review { decision: "accepted" } → "accepted"
                                    └─ PATCH /ingest/review { decision: "rejected" } → "rejected"
```

## Quy tắc đặc biệt cho clinical_facts

Clinical facts (risk_factors, hmod, cardiovascular_disease) có logic khác measurement_sessions:

```
value = True  → status theo labeler (accepted / pending)
value = False → status = "accepted" tự động
```

**Lý do:** fact `value = False` (ví dụ `diabetes: false`) không mang thông tin lâm sàng nguy hiểm
— không cần bác sĩ xác nhận rằng user *không* bị tiểu đường.

## Ai đọc status

### Clinic engine (assessment_repository.py)

```sql
-- measurement_sessions: chỉ lấy accepted
WHERE status = 'accepted'

-- clinical_facts: chỉ lấy accepted
WHERE status = 'accepted'
```

Stage 1 và Stage 2 chỉ tính toán trên data đã được xác nhận.
Data `pending` hoặc `rejected` không ảnh hưởng đến report.

### Ingestion pipeline (ingestion_repository.py)

```sql
-- Đếm pending để báo cho caller
WHERE status = 'pending'
```

### Review endpoint (PATCH /ingest/review)

```sql
UPDATE measurement_sessions SET status = $1 WHERE id = $2
UPDATE clinical_facts SET status = $1 WHERE id = $2
```

## Tại sao không có status "pass"

Trước v3, pipeline dùng `"pass"` cho data LOW severity — nhưng clinic engine không query `"pass"`,
dẫn đến data LOW severity không bao giờ được dùng. Đây là dead state.

Từ v3:
- `"pass"` bị xóa khỏi DB enum
- Data cũ có `status = 'pass'` được migrate → `'accepted'` (migration v3)
- Logic mới: `accepted` = complete readings, `pending` = incomplete readings

## DB constraint

```sql
-- measurement_sessions
CONSTRAINT measurement_sessions_status_check CHECK (status IN ('pending', 'accepted', 'rejected'))

-- clinical_facts
CONSTRAINT clinical_facts_status_check CHECK (status IN ('pending', 'accepted', 'rejected'))
```

## Lưu ý sau migration

Huyết áp dùng `measurement_sessions` + `bp_readings` làm source of truth.
Không thêm endpoint hoặc writer mới cho schema huyết áp legacy.
