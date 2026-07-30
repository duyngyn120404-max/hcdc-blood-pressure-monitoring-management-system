-- ============================================================================
-- SEED: HBPM-only data — test home-based stage classification (-5 mmHg rule)
-- User: fb98c1d3-ae8c-42bc-b328-68fa893f80f3 (duyngyn1204.04@gmail.com)
-- Run on Supabase SQL Editor or: psql $DATABASE_URL -f db/seed_hbpm_only.sql
-- ============================================================================
--
-- Scenario: User đo tại nhà 7 ngày, sáng + tối, không có dữ liệu phòng khám.
-- Expected stage1 output: home_sys avg ~145 → stage1 (>= 135), confidence medium
-- ============================================================================

DO $$
DECLARE
    v_user_id UUID := 'fb98c1d3-ae8c-42bc-b328-68fa893f80f3';
    today     DATE := CURRENT_DATE;
BEGIN

-- ============================================================
-- MEASUREMENT SESSIONS — 7 ngày, sáng + tối, HBPM only
-- Stage1 range: 135-154 / 85-94 (home adjusted)
-- ============================================================
WITH source_readings(session_id, measured_at, day_period, systolic, diastolic) AS (
    VALUES
        (gen_random_uuid(), (today - 6 + time '07:00')::timestamptz, 'morning', 148, 92),
        (gen_random_uuid(), (today - 6 + time '19:00')::timestamptz, 'evening', 145, 90),
        (gen_random_uuid(), (today - 5 + time '07:00')::timestamptz, 'morning', 150, 93),
        (gen_random_uuid(), (today - 5 + time '19:00')::timestamptz, 'evening', 147, 91),
        (gen_random_uuid(), (today - 4 + time '07:00')::timestamptz, 'morning', 143, 88),
        (gen_random_uuid(), (today - 4 + time '19:00')::timestamptz, 'evening', 146, 90),
        (gen_random_uuid(), (today - 3 + time '07:00')::timestamptz, 'morning', 152, 94),
        (gen_random_uuid(), (today - 3 + time '19:00')::timestamptz, 'evening', 149, 92),
        (gen_random_uuid(), (today - 2 + time '07:00')::timestamptz, 'morning', 144, 89),
        (gen_random_uuid(), (today - 2 + time '19:00')::timestamptz, 'evening', 141, 87),
        (gen_random_uuid(), (today - 1 + time '07:00')::timestamptz, 'morning', 146, 91),
        (gen_random_uuid(), (today - 1 + time '19:00')::timestamptz, 'evening', 143, 89),
        (gen_random_uuid(), (today + time '07:00')::timestamptz, 'morning', 147, 92),
        (gen_random_uuid(), (today + time '19:00')::timestamptz, 'evening', 145, 90)
),
inserted_sessions AS (
    INSERT INTO measurement_sessions (
        id, user_id, measured_at, measured_date, day_period, source,
        position, rested_minutes, device_type, device_name,
        device_validated, status, created_at, updated_at
    )
    SELECT
        session_id, v_user_id, measured_at,
        (measured_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date,
        day_period, 'HBPM', 'sitting', 5, 'upper_arm',
        NULL::text, true, 'accepted', measured_at, CURRENT_TIMESTAMP
    FROM source_readings
    ON CONFLICT (user_id, measured_date, day_period) DO NOTHING
    RETURNING id
)
INSERT INTO bp_readings (session_id, systolic, diastolic, reading_order, created_at)
SELECT source_readings.session_id, source_readings.systolic, source_readings.diastolic, 1, source_readings.measured_at
FROM source_readings
JOIN inserted_sessions ON inserted_sessions.id = source_readings.session_id;

-- ============================================================
-- CLINICAL FACTS — risk factors cho user này
-- ============================================================
INSERT INTO clinical_facts (user_id, fact_group, fact_key, value, status, source)
VALUES
    (v_user_id, 'risk_factor', 'overweight',                   true,  'accepted', 'ingestion'),
    (v_user_id, 'risk_factor', 'familyHistoryOfHypertension',  true,  'accepted', 'ingestion'),
    (v_user_id, 'risk_factor', 'sedentaryLifestyle',           true,  'accepted', 'ingestion'),
    (v_user_id, 'risk_factor', 'diabetes',                     false, 'accepted', 'ingestion'),
    (v_user_id, 'risk_factor', 'smoking',                      false, 'accepted', 'ingestion')
ON CONFLICT DO NOTHING;

RAISE NOTICE 'Seed HBPM-only completed for user %', v_user_id;
RAISE NOTICE 'Expected: home avg ~146/91, stage1 via home-adjusted threshold, confidence=medium';

END $$;
