# App Backend

Express TypeScript backend đứng giữa Mobile App và các dịch vụ bên ngoài.

Backend chịu trách nhiệm verify Supabase JWT, chuẩn hóa response/error, xử lý Profile API và proxy các request AI sang AI Service. Backend không chạy logic phân tích y tế và không thay Mobile quản lý session.

## Tech Stack

- Node.js
- Express
- TypeScript
- Supabase Auth/JWT
- AI Service proxy

## Cài Đặt

Yêu cầu:

- Node.js
- npm

Cài dependencies:

```bash
cd app-backend
npm install
```

Tạo file `app-backend/.env`:

```env
PORT=8000
CORS_ALLOWED_ORIGINS=http://localhost:8081,http://localhost:19006

SUPABASE_URL=your_supabase_url
SUPABASE_ANON_KEY=your_supabase_anon_key

ODOO_WEBHOOK_API_KEY=development-odoo-webhook-key

AI_SERVICE_BASE_URL=http://localhost:8001/api/v1
AI_SERVICE_API_KEY=development-ai-service-key
AI_SERVICE_TIMEOUT_MS=30000
```

Trong môi trường dev, backend có thể đọc Supabase env từ `mobile/.env.local`, nhưng khi deploy nên cấu hình env riêng cho backend.

## Chạy Backend

Chạy từ thư mục `app-backend/`:

```bash
npm run dev
```

Hoặc chạy từ root project:

```bash
npm run backend
```

Build và chạy production build:

```bash
npm run build
npm run start
```

Health check:

```bash
curl http://localhost:8000/api/v1/health
```

## Odoo Webhook Endpoint

Odoo chi goi truc tiep vao app-backend qua endpoint sync review case:

```http
POST /api/v1/odoo/review-cases
```

Base URL can cau hinh trong Odoo la URL app-backend kem prefix `/api/v1`, vi du:

```text
http://localhost:8000/api/v1
```

Khi Odoo sync, URL thuc te se la:

```text
http://localhost:8000/api/v1/odoo/review-cases
```

Request bat buoc co header:

```http
Content-Type: application/json
X-Internal-Api-Key: <ODOO_WEBHOOK_API_KEY>
```

Endpoint nay duoc trigger tu Odoo khi doctor:

- assign case cho minh
- complete review
- refer reviewed case

Payload Odoo gui sang app-backend:

```json
{
  "odooCaseId": 12,
  "odooCaseName": "Review Case 12",
  "externalClassificationId": "report:3f0c1c62-8a20-4f35-8c0f-2fbef7976a3e",
  "healthcareReportId": "3f0c1c62-8a20-4f35-8c0f-2fbef7976a3e",
  "userId": "7ecafb6f-7ea6-4a0f-9623-d57df3ed81ea",
  "externalHealthRecordId": "health-record-123",
  "state": "reviewed",
  "aiRiskLevel": "urgent",
  "finalRiskLevel": "need_attention",
  "doctorDecision": "change_risk",
  "reviewNote": "Follow up in 1 week",
  "assignedDoctorName": "Doctor A",
  "reviewedByName": "Doctor A",
  "reviewedAt": "2026-06-26T10:30:00Z",
  "isReferred": true,
  "referralDepartment": "cardiology",
  "referralReason": "Needs specialist review",
  "referredByName": "Doctor A",
  "referredAt": "2026-06-26T10:35:00Z"
}
```

App-backend validate internal key va payload, sau do forward cung payload sang AI Service:

```http
POST <AI_SERVICE_BASE_URL>/doctor-review-cases
```

Dashboard sync cua Odoo cung di qua app-backend:

```http
GET /api/v1/odoo/sync-data
```

Request bat buoc co cung internal header:

```http
X-Internal-Api-Key: <ODOO_WEBHOOK_API_KEY>
```

App-backend forward request nay xuong AI Service:

```http
GET <AI_SERVICE_BASE_URL>/odoo/sync-data
```

## Current Data Flows

Odoo chi goi app-backend. App-backend la gateway xuong AI Service va Supabase.

| Luong | Source | App-backend endpoint | Downstream | Odoo hien tai |
| --- | --- | --- | --- | --- |
| Doctor review sync | Odoo | `POST /api/v1/odoo/review-cases` | `POST <AI_SERVICE_BASE_URL>/doctor-review-cases` | Co goi HTTP sang app-backend |
| Dashboard sync data | Odoo | `GET /api/v1/odoo/sync-data` | `GET <AI_SERVICE_BASE_URL>/odoo/sync-data` | Co goi HTTP sang app-backend |
| Patient/profile | Mobile app | `GET /api/v1/profile/me`, `PATCH /api/v1/profile/me` | Supabase REST table `users` | Odoo nhan qua dashboard sync data |
| Health measurements | Mobile app | `/api/v1/ai/health-data/measurement-sessions` | AI Service `/health-data/measurement-sessions` | Odoo nhan qua dashboard sync data |
| Risk profile | Mobile app | `/api/v1/ai/health-data/risk-profile` | AI Service `/health-data/risk-profile` | Chua sync ve Odoo dashboard |
| Healthcare reports | Mobile app | `/api/v1/ai/reports`, `/api/v1/ai/reports/latest` | AI Service `/reports`, `/reports/latest` | Odoo nhan qua dashboard sync data |
| Odoo dashboard | Odoo | None | Local Odoo models | Tinh tu `res.partner`, `medical.health.record`, `medical.review.case`, `medical.sync.log` da sync ve Odoo |
