-- ============================================================================
-- v8: healthcare_reports week bounds
-- ============================================================================

ALTER TABLE healthcare_reports
    ADD COLUMN IF NOT EXISTS week_start DATE,
    ADD COLUMN IF NOT EXISTS week_end DATE,
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

UPDATE healthcare_reports
SET
    week_start = COALESCE(
        week_start,
        (created_at::date - (((EXTRACT(DOW FROM created_at)::int + 6) % 7))::int)
    ),
    week_end = COALESCE(
        week_end,
        (created_at::date - (((EXTRACT(DOW FROM created_at)::int + 6) % 7))::int + 6)
    )
WHERE week_start IS NULL OR week_end IS NULL;

ALTER TABLE healthcare_reports
    ALTER COLUMN week_start SET NOT NULL,
    ALTER COLUMN week_end SET NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_healthcare_reports_user_week_unique
    ON healthcare_reports (user_id, week_start);

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
   NEW.updated_at = CURRENT_TIMESTAMP;
   RETURN NEW;
END;
$$ language 'plpgsql';

DROP TRIGGER IF EXISTS set_updated_at_healthcare_reports ON healthcare_reports;
CREATE TRIGGER set_updated_at_healthcare_reports
BEFORE UPDATE ON healthcare_reports
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
