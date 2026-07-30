-- ============================================================================
-- SUPABASE DATABASE SCHEMA (OPTIMIZED)
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ============================================================================
-- 1. USERS
-- ============================================================================
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    full_name TEXT,

    email TEXT,
    phone_number TEXT UNIQUE,

    date_of_birth DATE,

    gender TEXT CHECK (gender IN ('male', 'female', 'other')),

    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- case-insensitive email
CREATE UNIQUE INDEX users_email_unique_lower
ON users (LOWER(email));

-- ============================================================================
-- 2. CHATBOT
-- ============================================================================

CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    title TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_conversations_user_id ON conversations(user_id);

-- Messages
CREATE TABLE IF NOT EXISTS messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    conversation_id UUID NOT NULL
        REFERENCES conversations(id) ON DELETE CASCADE,

    role TEXT NOT NULL
        CHECK (role IN ('user', 'assistant', 'system')),

    content TEXT NOT NULL,

    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_messages_conversation_id ON messages(conversation_id);

-- Feedback
CREATE TABLE IF NOT EXISTS feedback (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    message_id UUID NOT NULL
        REFERENCES messages(id) ON DELETE CASCADE,

    is_liked BOOLEAN,
    comment TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_feedback_message_id ON feedback(message_id);

-- ============================================================================
-- 3. CLINIC
-- ============================================================================

CREATE TABLE IF NOT EXISTS measurement_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    measured_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    measured_date DATE,
    day_period TEXT,
    source TEXT,
    position TEXT,

    rested_minutes FLOAT,
    device_type TEXT,
    device_name TEXT,
    device_validated BOOLEAN,

    status TEXT NOT NULL DEFAULT 'accepted'
        CHECK (status IN ('pending', 'accepted', 'rejected')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_measurement_sessions_user_id ON measurement_sessions(user_id);
CREATE INDEX idx_measurement_sessions_measured_at ON measurement_sessions(measured_at);
CREATE INDEX idx_measurement_sessions_status ON measurement_sessions(status);

CREATE TABLE IF NOT EXISTS bp_readings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    session_id UUID NOT NULL
        REFERENCES measurement_sessions(id) ON DELETE CASCADE,

    systolic INT NOT NULL,
    diastolic INT NOT NULL,
    reading_order INT NOT NULL DEFAULT 1,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_bp_readings_session_id ON bp_readings(session_id);

-- Clinical facts
CREATE TABLE IF NOT EXISTS clinical_facts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    fact_group TEXT,
    fact_key TEXT,
    value BOOLEAN,

    status TEXT,
    severity TEXT,
    source TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_clinical_facts_user_id ON clinical_facts(user_id);

-- Classifications
CREATE TABLE IF NOT EXISTS clinical_classifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    bp_run_id UUID,

    bp_category TEXT,
    bp_stage TEXT,
    phenotype TEXT,

    source_used TEXT,
    source_value TEXT,

    confidence TEXT,
    flags JSONB,

    rule_version TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_clinical_classifications_user_id
ON clinical_classifications(user_id);

-- Measurement evaluation
CREATE TABLE IF NOT EXISTS measurement_evaluation (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    classification_id UUID NOT NULL
        REFERENCES clinical_classifications(id) ON DELETE CASCADE,

    source TEXT,

    quality_score FLOAT,
    quality_level TEXT,
    usable BOOLEAN,

    flags JSONB,
    details JSONB,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_measurement_evaluation_user_id
ON measurement_evaluation(user_id);

-- Reasonings
CREATE TABLE IF NOT EXISTS clinical_reasonings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    classification_id UUID NOT NULL
        REFERENCES clinical_classifications(id) ON DELETE CASCADE,

    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    explanation TEXT,
    recommendation TEXT,

    confidence TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_clinical_reasonings_user_id
ON clinical_reasonings(user_id);

-- Risk
CREATE TABLE IF NOT EXISTS risk_assessments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    classification_id UUID NOT NULL
        REFERENCES clinical_classifications(id) ON DELETE CASCADE,

    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    risk_level TEXT,
    rule_version TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_risk_assessments_user_id ON risk_assessments(user_id);

-- Risk reasoning
CREATE TABLE IF NOT EXISTS risk_reasonings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    risk_assessment_id UUID NOT NULL
        REFERENCES risk_assessments(id) ON DELETE CASCADE,

    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    explanation TEXT,
    recommendation TEXT,

    confidence TEXT,
    rule_version TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_risk_reasonings_user_id
ON risk_reasonings(user_id);

-- ML Risk predictions
CREATE TABLE IF NOT EXISTS ml_risk_predictions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    classification_id UUID NOT NULL
        REFERENCES clinical_classifications(id) ON DELETE CASCADE,

    risk_score FLOAT NOT NULL,
    risk_label TEXT NOT NULL,
    model_version TEXT NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_ml_risk_predictions_user_id ON ml_risk_predictions(user_id);

-- ============================================================================
-- TRIGGER updated_at
-- ============================================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
   NEW.updated_at = CURRENT_TIMESTAMP;
   RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER set_updated_at_users
BEFORE UPDATE ON users
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER set_updated_at_conversations
BEFORE UPDATE ON conversations
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER set_updated_at_clinical_facts
BEFORE UPDATE ON clinical_facts
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
