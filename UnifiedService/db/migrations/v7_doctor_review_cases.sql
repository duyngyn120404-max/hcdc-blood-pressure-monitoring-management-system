-- ============================================================================
-- v7: doctor_review_cases — doctor decisions synced from Odoo
-- ============================================================================

CREATE TABLE IF NOT EXISTS doctor_review_cases (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    odoo_case_id                INTEGER NOT NULL UNIQUE,
    odoo_case_name              TEXT,
    external_classification_id  TEXT,
    healthcare_report_id        UUID REFERENCES healthcare_reports(id) ON DELETE SET NULL,
    user_id                     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    external_health_record_id   TEXT,
    state                       TEXT NOT NULL,
    ai_risk_level               TEXT,
    final_risk_level            TEXT,
    doctor_decision             TEXT,
    review_note                 TEXT,
    assigned_doctor_name        TEXT,
    reviewed_by_name            TEXT,
    reviewed_at                 TIMESTAMPTZ,
    is_referred                 BOOLEAN NOT NULL DEFAULT FALSE,
    referral_department         TEXT,
    referral_reason             TEXT,
    referred_by_name            TEXT,
    referred_at                 TIMESTAMPTZ,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_doctor_review_cases_user_updated
    ON doctor_review_cases (user_id, updated_at DESC);

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
   NEW.updated_at = CURRENT_TIMESTAMP;
   RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS set_updated_at_doctor_review_cases ON doctor_review_cases;
CREATE TRIGGER set_updated_at_doctor_review_cases
BEFORE UPDATE ON doctor_review_cases
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
