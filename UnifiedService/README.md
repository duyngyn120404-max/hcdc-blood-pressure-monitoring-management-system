# Health Platform API

Unified backend service combining **Chatbot** (RAG-powered health Q&A) and **Clinic** (cardiovascular clinical engine) into a single FastAPI application.

## Architecture Overview

```
Health Platform API (port 8000)
├── Chat domain          — conversational AI with RAG, memory, intent routing
│   ├── Intent classifier → routes to RAG / action / chitchat agent
│   ├── Hybrid retrieval  → Qdrant Cloud (dense) + Elastic Cloud (BM25) + Cohere rerank
│   └── Long-term memory  → Qdrant vector store + PostgreSQL
└── Clinic domain        — neural-symbolic clinical assessment
    ├── Stage 1           → BP measurement classification (rule-based)
    ├── Stage 2           → Cardiovascular risk assessment (rule-based + LLM reasoning)
    └── Ingestion         → Entity extraction → safety check → labeling → curation
```

### Infrastructure (all cloud-managed, no local containers)

| Service | Cloud Provider |
|---|---|
| PostgreSQL | Supabase (Session mode pooler, port 5432) |
| Vector DB | Qdrant Cloud |
| Search | Elastic Cloud |
| Reranker | Cohere API (`rerank-v3.5`) |
| LLM | Self-hosted vLLM (via Cloudflare tunnel) or OpenAI |
| Embeddings | OpenAI (`text-embedding-3-large`) |
| Observability | Langfuse Cloud |

---

## Setup

### 1. Prerequisites

- Python 3.11+
- Accounts on: Supabase, Qdrant Cloud, Elastic Cloud, Cohere, OpenAI, Langfuse

### 2. Clone and install

```bash
cd unified-service
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env with your credentials (see Environment Variables section below)
```

### 4. Run database migrations

Open Supabase dashboard → **SQL Editor**, run each file in order:

```
db/migrations/001_chatbot_core.sql
db/migrations/002_chatbot_long_term_memories.sql
db/migrations/003_chatbot_users.sql
db/migrations/004_clinic_patients.sql
db/migrations/005_clinic_stage1_input.sql
db/migrations/006_clinic_stage1_output.sql
db/migrations/007_clinic_stage2_output.sql
```

### 5. Index RAG documents

Place source files before running:

```
data/raw_files/passage.csv                  ← text passages
data/temp_files/flatten_tables/*.json       ← table chunks
```

Then run the ingestion script:

```bash
chmod +x scripts/ingest_rag.sh
./scripts/ingest_rag.sh

# Optional flags (defaults from .env / ai_config.yaml):
./scripts/ingest_rag.sh \
  --chunk-size 512 \
  --chunk-overlap 64 \
  --collection-name BloodPressureDoc \
  --es-index-name bloodpressuredoc
```

Result is saved to `data/temp_files/ingestion_result.json`.

### 6. Run the service

```bash
# Development
python main.py

# Production (Docker)
docker compose up -d
```

API is available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

---

## Environment Variables

```env
# Supabase — Session mode connection string (Project Settings → Database → URI)
DATABASE_URL=postgresql://postgres.[ref]:[password]@aws-0-[region].pooler.supabase.com:5432/postgres?sslmode=require

# LLM — self-hosted vLLM endpoint (or set LLM_PROVIDER=openai to use OpenAI)
AI_SERVICE_API_KEY=development-ai-service-key
LLM_API_KEY=dummy
LLM_BASE_URL=https://your-vllm-tunnel.trycloudflare.com/v1
LLM_MODEL=cyankiwi/Qwen3-30B-A3B-Instruct-2507-AWQ-4bit
LLM_PROVIDER=self_hosted          # "self_hosted" | "openai"

# Embeddings
OPENAI_API_KEY=sk-...

# Qdrant Cloud (cloud.qdrant.io)
QDRANT_URL=https://your-cluster.sa-east-1-0.aws.cloud.qdrant.io
QDRANT_API_KEY=your-qdrant-api-key
QDRANT_COLLECTION_NAME=BloodPressureDoc

# Elastic Cloud (cloud.elastic.co)
ELASTICSEARCH_URL=https://your-deployment.us-central1.gcp.cloud.es.io:443
ELASTICSEARCH_API_KEY=your-es-api-key
ELASTICSEARCH_INDEX_NAME=bloodpressuredoc

# Cohere
COHERE_API_KEY=your-cohere-api-key

# Langfuse Cloud
LANGFUSE_ENABLED=true
LANGFUSE_HOST=https://cloud.langfuse.com
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
```

---

## API Reference

### Health

```
GET /health
```

Returns service status and database connectivity.

```json
{
  "status": "ok",
  "version": "1.0.0",
  "services": { "api": "ok", "database": "ok" }
}
```

---

### Chat — Users

```
POST   /api/v1/users              Create a user
GET    /api/v1/users              List all users
GET    /api/v1/users/{user_id}    Get a user
PATCH  /api/v1/users/{user_id}    Update a user
```

**Create user:**
```bash
curl -X POST http://localhost:8000/api/v1/users \
  -H "Content-Type: application/json" \
  -d '{"name": "Nguyen Van A", "metadata": {}}'
```

---

### Chat — Conversations

```
POST   /api/v1/conversations                           Create conversation
GET    /api/v1/conversations?user_id=<id>              List conversations (optionally filtered by user)
GET    /api/v1/conversations/{conversation_id}         Get conversation
PATCH  /api/v1/conversations/{conversation_id}         Update conversation
DELETE /api/v1/conversations/{conversation_id}         Delete conversation
```

**Create conversation:**
```bash
curl -X POST http://localhost:8000/api/v1/conversations \
  -H "Content-Type: application/json" \
  -d '{"user_id": "user-uuid", "title": "Health Q&A"}'
```

---

### Chat — Messages

```
POST  /api/v1/conversations/{conversation_id}/messages    Send message & get AI reply
GET   /api/v1/conversations/{conversation_id}/messages    List messages
POST  /api/v1/messages/{message_id}/feedback              Submit feedback on a message
```

**Send a message (triggers RAG pipeline):**
```bash
curl -X POST http://localhost:8000/api/v1/conversations/<conv-id>/messages \
  -H "Content-Type: application/json" \
  -d '{
    "role": "user",
    "content": "Huyết áp 140/90 có nguy hiểm không?"
  }'
```

**Response** includes the assistant's reply with retrieved context.

---

### Clinic — Stage 1: BP Classification

```
POST /api/v1/stage1
```

Classifies blood pressure readings using a rule-based engine (JNC 8 / ACC/AHA 2017 guidelines).

```bash
curl -X POST http://localhost:8000/api/v1/stage1 \
  -H "Content-Type: application/json" \
  -d '{
    "patient_id": "patient-uuid",
    "readings": [
      {"systolic": 142, "diastolic": 91, "pulse": 78, "measured_at": "2024-01-15T08:00:00"},
      {"systolic": 138, "diastolic": 88, "pulse": 76, "measured_at": "2024-01-15T08:05:00"},
      {"systolic": 145, "diastolic": 93, "pulse": 80, "measured_at": "2024-01-15T08:10:00"}
    ]
  }'
```

**Response:**
```json
{
  "classification": "Stage 1 Hypertension",
  "average_systolic": 141.7,
  "average_diastolic": 90.7,
  "usability": "valid",
  "reasonings": ["..."],
  "record_ids": ["uuid1", "uuid2", "uuid3"]
}
```

---

### Clinic — Stage 2: Cardiovascular Risk Assessment

```
POST /api/v1/stage2
```

Comprehensive cardiovascular risk assessment combining BP classification with patient clinical profile.

```bash
curl -X POST http://localhost:8000/api/v1/stage2 \
  -H "Content-Type: application/json" \
  -d '{
    "patient_id": "patient-uuid",
    "stage1_result": {
      "classification": "Stage 1 Hypertension",
      "average_systolic": 141.7,
      "average_diastolic": 90.7
    },
    "clinical_profile": {
      "age": 55,
      "sex": "male",
      "smoking": true,
      "diabetes": false,
      "bmi": 27.5,
      "total_cholesterol": 220,
      "hdl_cholesterol": 45,
      "ldl_cholesterol": 145,
      "comorbidities": ["dyslipidemia"]
    }
  }'
```

**Response:**
```json
{
  "risk_level": "High",
  "risk_score": 0.72,
  "confidence": 0.85,
  "recommendations": ["..."],
  "explanation": "..."
}
```

---

### Clinic — Ingestion

```
POST  /api/v1/ingest           Ingest a patient message through the full pipeline
PATCH /api/v1/ingest/review    Accept or reject a pending record
```

The ingestion pipeline processes free-text patient messages:
1. **Entity extraction** — extracts BP readings, symptoms, medications (LLM)
2. **Safety check** — classifies severity: LOW / MEDIUM / HIGH (LLM)
3. **Labeling** — LOW → `status=pass`; MEDIUM/HIGH → `status=pending` (requires review)
4. **Data curation** — normalises and structures the extracted payload (LLM)
5. **Persist** — inserts into `measurement_sessions` + `bp_readings` / `clinical_facts`

**Ingest a message:**
```bash
curl -X POST http://localhost:8000/api/v1/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "patient_id": "patient-uuid",
    "message": "Hôm nay đo huyết áp sáng được 145/92, nhịp tim 80. Hơi đau đầu nhẹ."
  }'
```

**Response:**
```json
{
  "status": "pending",
  "severity": "MEDIUM",
  "records": [
    {"table": "measurement_sessions", "record_id": "uuid1"},
    {"table": "clinical_facts", "record_id": "uuid2"}
  ],
  "message": "Records require clinical review before acceptance."
}
```

**Review a pending record:**
```bash
curl -X PATCH http://localhost:8000/api/v1/ingest/review \
  -H "Content-Type: application/json" \
  -d '{
    "table": "measurement_sessions",
    "record_id": "uuid1",
    "decision": "accepted"
  }'
```

`decision` values: `"accepted"` | `"rejected"`

---

## Project Structure

```
unified-service/
├── main.py                         # FastAPI app entry point, lifespan
├── configs/
│   ├── config.yaml                 # App / server / CORS / database config
│   ├── ai_config.yaml              # LLM profiles, embeddings, RAG, prompts
│   ├── config.py                   # Settings class (reads YAML + env vars)
│   ├── prompts.yaml                # Prompt templates
│   └── rules_config.yaml           # Clinical rule thresholds
├── api/
│   └── routes/
│       ├── health.py               # GET /health
│       ├── chat.py                 # User, conversation, message, feedback endpoints
│       ├── assessment.py           # POST /stage1, /stage2
│       └── ingestion.py            # POST /ingest, PATCH /ingest/review
├── services/
│   ├── chat/                       # Chat orchestrator, intent, memory, RAG, agents
│   │   ├── orchestrator.py
│   │   ├── intent/                 # Intent classifier
│   │   ├── memory/                 # Short-term (PostgreSQL) + long-term (Qdrant)
│   │   ├── rag/
│   │   │   ├── query_pipeline/     # Retriever → reranker → generation
│   │   │   └── data_ingestion/     # Parser → chunker → embedder → indexer
│   │   └── agents/                 # RAG / action / chitchat / router agents
│   ├── clinic_engine/
│   │   ├── stage1_measurement_classification/   # Rule-based BP classification
│   │   └── stage2_comprehensive_assessment/     # Cardiovascular risk scoring
│   └── ingestion/                  # Entity extraction, safety check, labeling, curation
├── integrations/
│   ├── llms/vllm.py                # LangChain ChatOpenAI wrapper (chat domain)
│   ├── clinic_llms/vllm.py         # Async HTTP VLLMClient (clinic domain)
│   ├── vector_db/
│   │   ├── qdrant.py               # Qdrant Cloud semantic search
│   │   └── elasticsearch.py        # Elastic Cloud BM25 search
│   ├── embeds/openai.py            # OpenAI embeddings
│   └── rerankers/cohere.py         # Cohere rerank
├── db/
│   ├── connection.py               # asyncpg pool factory (pgBouncer-safe)
│   └── migrations/                 # 001–007 ordered SQL migrations
├── models/
│   ├── chat/                       # Pydantic models for chat domain
│   └── clinic/                     # Pydantic models for clinic domain
├── middleware/
│   ├── error_handler.py            # Global exception → HTTP response mapping
│   └── logging.py                  # Request logging with x-request-id
├── observability/                  # Langfuse client wrapper
├── repositories/                   # asyncpg DB access layer
├── utils/                          # Logger, time helpers
├── scripts/
│   └── ingest_rag.sh               # RAG document ingestion (run once before serving)
├── data/
│   ├── raw_files/passage.csv       # Source text passages (place before ingestion)
│   └── temp_files/
│       ├── flatten_tables/*.json   # Source table chunks (place before ingestion)
│       └── ingestion_result.json   # Written after successful ingestion run
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

---

## RAG Ingestion Script

The document ingestion pipeline is run as a standalone script (not via the API):

```bash
./scripts/ingest_rag.sh [flags]
```

**Pipeline stages:**

| Stage | Script | Description |
|---|---|---|
| Parse | `data_ingestion/parser.py` | Reads `passage.csv` + table JSON files → LangChain `Document` objects |
| Chunk | `data_ingestion/chunking.py` | Semantic + recursive chunking |
| Embed | `data_ingestion/embedding.py` | OpenAI `text-embedding-3-large` embeddings |
| Index Qdrant | `data_ingestion/index.py` | Upserts vectors into Qdrant Cloud collection |
| Index ES | `data_ingestion/index.py` | Bulk-indexes into Elasticsearch for BM25 search |

**Available flags:**

```
--chunk-size         Token budget per chunk          (default: from ai_config.yaml)
--chunk-overlap      Token overlap between chunks    (default: from ai_config.yaml)
--embed-batch-size   Embedding API batch size        (default: 32)
--qdrant-batch-size  Vectors per Qdrant upsert call  (default: 32)
--collection-name    Qdrant collection name          (default: from .env)
--distance           Vector distance metric          (default: cosine)
--es-index-name      Elasticsearch index name        (default: from .env)
--es-batch-size      Documents per ES bulk call      (default: 128)
--output             Path for result JSON            (default: data/temp_files/ingestion_result.json)
```

**Example result** (`data/temp_files/ingestion_result.json`):

```json
{
  "documents": 158,
  "chunks": 170,
  "embedded_chunks": 170,
  "qdrant_result": { "collection_name": "BloodPressureDoc", "upserted": 170 },
  "es_result": { "index_name": "bloodpressuredoc", "indexed": 170 }
}
```

---

## RAG Pipeline (Chat domain)

```
User message
    │
    ▼
Intent classifier (LLM)
    │
    ├─ "rag"      → Hybrid retrieval
    │                ├── Qdrant Cloud (dense, top-k=10)
    │                ├── Elastic Cloud (BM25, top-k=10)
    │                ├── RRF / weighted fusion
    │                ├── Cohere rerank (top-5)
    │                └── LLM generation
    │
    ├─ "action"   → Tool execution agent
    └─ "chitchat" → Direct LLM response
```

Retrieval mode is controlled by `RETRIEVAL_MODE` env var:
- `hybrid` (default) — both Qdrant + Elasticsearch, fused via RRF
- `semantic` — Qdrant only

---

## Clinical Engine (Clinic domain)

```
Stage 1 — BP Measurement Classification
  Input:  list of BP readings (systolic/diastolic/pulse/timestamp)
  Engine: rule-based (YAML rule files in configs/rules_config.yaml)
  Output: classification, usability score, measurement quality evaluation

Stage 2 — Cardiovascular Risk Assessment
  Input:  Stage 1 result + patient clinical profile
  Engine: rule-based risk scoring + LLM reasoning
  Output: risk level, risk score, confidence, recommendations, explanation
```

---

## Observability

All pipeline steps are traced in Langfuse:
- `rag_pipeline` → `retrieve_qdrant` / `retrieve_elasticsearch` → `merge_results` → `rerank` → `generation`
- `data_ingestion` → `parse` → `chunk` → `embed` → `index_qdrant` → `index_elasticsearch`

Set `LANGFUSE_ENABLED=false` to disable tracing.
