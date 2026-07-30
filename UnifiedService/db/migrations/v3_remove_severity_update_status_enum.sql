-- ============================================================================
-- Migration v3: Remove severity column, update status enum
--
-- Changes:
--   1. bp_records:     drop severity, add CHECK constraint on status
--   2. clinical_facts: drop severity, add CHECK constraint on status
--                      replace 'pass' → 'accepted' for false facts (auto-accepted)
-- ============================================================================

BEGIN;

-- ----------------------------------------------------------------------------
-- 1. bp_records
-- ----------------------------------------------------------------------------

DO $$
BEGIN
    IF to_regclass('public.bp_records') IS NOT NULL THEN
        ALTER TABLE bp_records DROP COLUMN IF EXISTS severity;

        IF NOT EXISTS (
            SELECT 1
            FROM pg_constraint
            WHERE conname = 'bp_records_status_check'
        ) THEN
            ALTER TABLE bp_records
                ADD CONSTRAINT bp_records_status_check
                CHECK (status IN ('pending', 'accepted', 'rejected'));
        END IF;
    END IF;
END $$;

-- ----------------------------------------------------------------------------
-- 2. clinical_facts
-- ----------------------------------------------------------------------------

ALTER TABLE clinical_facts DROP COLUMN IF EXISTS severity;

-- false facts were auto-inserted with status='pass' — migrate to 'accepted'
UPDATE clinical_facts SET status = 'accepted' WHERE status = 'pass';

ALTER TABLE clinical_facts
    ADD CONSTRAINT clinical_facts_status_check
    CHECK (status IN ('pending', 'accepted', 'rejected'));

-- ----------------------------------------------------------------------------
-- 3. ingestion_state — drop _clarification_asked flag (replaced by attempts object)
--    No schema change needed — state is JSONB, old rows will just have stale keys
--    that get popped on next pipeline run.
-- ----------------------------------------------------------------------------

COMMIT;
