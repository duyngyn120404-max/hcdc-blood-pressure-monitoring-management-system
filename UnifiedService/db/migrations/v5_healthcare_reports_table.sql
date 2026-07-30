-- ============================================================================
-- v5: healthcare_reports — persist each pipeline inference result
-- ============================================================================

CREATE TABLE IF NOT EXISTS healthcare_reports (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                 UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    week_start              DATE NOT NULL,
    week_end                DATE NOT NULL,

    -- Classification snapshot
    bp_category             TEXT,
    bp_stage                TEXT,
    phenotype               TEXT,
    source_used             TEXT,
    source_value            TEXT,
    classification_confidence TEXT,
    classification_flags    JSONB,

    -- Averages
    clinic_sys              NUMERIC,
    clinic_dia              NUMERIC,
    home_sys                NUMERIC,
    home_dia                NUMERIC,
    abpm_sys                NUMERIC,
    abpm_dia                NUMERIC,

    -- Measurement quality
    measurement_quality     JSONB,

    -- Clinical reasoning
    clinical_reasoning      JSONB,

    -- Risk snapshot
    risk_level              TEXT,
    risk_recommendation     TEXT,
    risk_explanation        TEXT,
    risk_confidence         TEXT,

    -- ML risk
    ml_risk                 JSONB,

    -- Clinical facts snapshot at time of inference
    clinical_facts          JSONB,

    -- Pipeline metadata
    pipeline_ran            BOOLEAN NOT NULL DEFAULT FALSE,
    readings_count          INTEGER NOT NULL DEFAULT 0,

    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_healthcare_reports_user_created
    ON healthcare_reports (user_id, created_at DESC);
