-- v9: persist report protocol completion summary for patient guidance

ALTER TABLE healthcare_reports
ADD COLUMN IF NOT EXISTS protocol_check JSONB;
