-- ============================================================================
-- SEED DATA — user fb98c1d3-ae8c-42bc-b328-68fa893f80f3 (duyngyn1204.04@gmail.com)
-- Run: psql $DATABASE_URL -f db/seed.sql
-- ============================================================================

DO $$
DECLARE
    v_user_id          UUID := 'fb98c1d3-ae8c-42bc-b328-68fa893f80f3';
    v_conv_id          UUID;
    v_msg1_id          UUID;
    v_msg2_id          UUID;
    v_msg3_id          UUID;
    v_classification_id UUID;
    v_evaluation_id    UUID;
    v_reasoning_id     UUID;
    v_risk_id          UUID;
BEGIN

-- ============================================================================
-- 1. USERS
-- ============================================================================
INSERT INTO users (id, full_name, email, gender, date_of_birth)
VALUES (
    v_user_id,
    'Nguyen Van Duy',
    'duyngyn1204.04@gmail.com',
    'male',
    '1990-04-12'
)
ON CONFLICT (id) DO UPDATE
    SET full_name    = EXCLUDED.full_name,
        email        = EXCLUDED.email,
        gender       = EXCLUDED.gender,
        date_of_birth = EXCLUDED.date_of_birth;

-- ============================================================================
-- 2. CONVERSATIONS + MESSAGES + FEEDBACK
-- ============================================================================
INSERT INTO conversations (id, user_id, title)
VALUES (
    'aaaaaaaa-0001-0001-0001-000000000001',
    v_user_id,
    'Theo dõi huyết áp tháng 4/2026'
)
ON CONFLICT (id) DO NOTHING;

v_conv_id := 'aaaaaaaa-0001-0001-0001-000000000001';

INSERT INTO messages (id, conversation_id, role, content)
VALUES (
    'bbbbbbbb-0001-0001-0001-000000000001',
    v_conv_id,
    'user',
    'Huyết áp 150/95 đo sáng nay, tôi có bị tăng huyết áp không?'
)
ON CONFLICT (id) DO NOTHING;

v_msg1_id := 'bbbbbbbb-0001-0001-0001-000000000001';

INSERT INTO messages (id, conversation_id, role, content)
VALUES (
    'bbbbbbbb-0001-0001-0001-000000000002',
    v_conv_id,
    'assistant',
    'Chỉ số 150/95 mmHg của bạn nằm trong mức tăng huyết áp độ 1. Bạn nên theo dõi thêm và tham khảo ý kiến bác sĩ.'
)
ON CONFLICT (id) DO NOTHING;

v_msg2_id := 'bbbbbbbb-0001-0001-0001-000000000002';

INSERT INTO messages (id, conversation_id, role, content)
VALUES (
    'bbbbbbbb-0001-0001-0001-000000000003',
    v_conv_id,
    'user',
    'Tôi cần làm gì để giảm huyết áp?'
)
ON CONFLICT (id) DO NOTHING;

v_msg3_id := 'bbbbbbbb-0001-0001-0001-000000000003';

INSERT INTO messages (id, conversation_id, role, content)
VALUES (
    'bbbbbbbb-0001-0001-0001-000000000004',
    v_conv_id,
    'assistant',
    'Bạn có thể giảm huyết áp bằng cách: giảm muối trong chế độ ăn, tập thể dục đều đặn 30 phút/ngày, giảm cân nếu thừa cân, hạn chế rượu bia và không hút thuốc.'
)
ON CONFLICT (id) DO NOTHING;

-- Feedback cho tin nhắn assistant
INSERT INTO feedback (message_id, is_liked, comment)
VALUES (v_msg2_id, true, 'Trả lời rõ ràng')
ON CONFLICT DO NOTHING;

-- ============================================================================
-- 3. MEASUREMENT SESSIONS (HBPM + OBPM readings tháng 4/2026)
-- ============================================================================
WITH source_readings(session_id, measured_at, source, day_period, systolic, diastolic, status) AS (
    VALUES
        (gen_random_uuid(), '2026-04-01 08:00:00+07'::timestamptz, 'OBPM', 'morning', 152, 96, 'accepted'),
        (gen_random_uuid(), '2026-04-01 08:05:00+07'::timestamptz, 'OBPM', 'morning', 148, 94, 'accepted'),
        (gen_random_uuid(), '2026-04-02 07:00:00+07'::timestamptz, 'HBPM', 'morning', 145, 92, 'accepted'),
        (gen_random_uuid(), '2026-04-02 19:00:00+07'::timestamptz, 'HBPM', 'evening', 150, 95, 'accepted'),
        (gen_random_uuid(), '2026-04-03 07:00:00+07'::timestamptz, 'HBPM', 'morning', 143, 90, 'accepted'),
        (gen_random_uuid(), '2026-04-03 19:00:00+07'::timestamptz, 'HBPM', 'evening', 147, 93, 'accepted'),
        (gen_random_uuid(), '2026-04-04 07:00:00+07'::timestamptz, 'HBPM', 'morning', 149, 94, 'accepted'),
        (gen_random_uuid(), '2026-04-04 19:00:00+07'::timestamptz, 'HBPM', 'evening', 146, 91, 'accepted'),
        (gen_random_uuid(), '2026-04-05 07:00:00+07'::timestamptz, 'HBPM', 'morning', 151, 96, 'pending'),
        (gen_random_uuid(), '2026-04-05 19:00:00+07'::timestamptz, 'HBPM', 'evening', 155, 99, 'pending')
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
        day_period, source, 'sitting', 5, 'upper_arm',
        NULL::text, true, status, measured_at, CURRENT_TIMESTAMP
    FROM source_readings
    ON CONFLICT (user_id, measured_date, day_period) DO NOTHING
    RETURNING id
)
INSERT INTO bp_readings (session_id, systolic, diastolic, reading_order, created_at)
SELECT source_readings.session_id, source_readings.systolic, source_readings.diastolic, 1, source_readings.measured_at
FROM source_readings
JOIN inserted_sessions ON inserted_sessions.id = source_readings.session_id;

-- ============================================================================
-- 4. CLINICAL FACTS (risk factors, HMOD, CVD)
-- ============================================================================
INSERT INTO clinical_facts (user_id, fact_group, fact_key, value, status, severity, source)
VALUES
    -- Risk factors
    (v_user_id, 'risk_factor', 'diabetes',                      false, 'pass', 'low',    'ingestion'),
    (v_user_id, 'risk_factor', 'smoking',                       false, 'pass', 'low',    'ingestion'),
    (v_user_id, 'risk_factor', 'overweight',                    true,  'pass', 'medium', 'ingestion'),
    (v_user_id, 'risk_factor', 'heartRateOver80',               true,  'pass', 'medium', 'ingestion'),
    (v_user_id, 'risk_factor', 'highLDLOrTriglyceride',         false, 'pass', 'low',    'ingestion'),
    (v_user_id, 'risk_factor', 'familialHypercholesterolemia',  false, 'pass', 'low',    'ingestion'),
    (v_user_id, 'risk_factor', 'familyHistoryOfHypertension',   true,  'pass', 'medium', 'ingestion'),
    (v_user_id, 'risk_factor', 'sedentaryLifestyle',            true,  'pass', 'medium', 'ingestion'),
    -- HMOD
    (v_user_id, 'hmod', 'leftVentricularHypertrophy', false, 'pass', 'low', 'ingestion'),
    (v_user_id, 'hmod', 'kidneyDamage',               false, 'pass', 'low', 'ingestion'),
    (v_user_id, 'hmod', 'pulsePressureOver60',        false, 'pass', 'low', 'ingestion'),
    -- Cardiovascular disease
    (v_user_id, 'cardiovascular_disease', 'coronaryArteryDisease', false, 'pass', 'low', 'ingestion'),
    (v_user_id, 'cardiovascular_disease', 'heartFailure',          false, 'pass', 'low', 'ingestion'),
    (v_user_id, 'cardiovascular_disease', 'stroke',                false, 'pass', 'low', 'ingestion')
ON CONFLICT DO NOTHING;

-- ============================================================================
-- 5. CLINICAL CLASSIFICATIONS (stage 1 output)
-- ============================================================================
INSERT INTO clinical_classifications (
    id, user_id, bp_category, bp_stage, phenotype,
    source_used, source_value, confidence, flags, rule_version
)
VALUES (
    'cccccccc-0001-0001-0001-000000000001',
    v_user_id,
    'hypertension',
    'stage1',
    'none',
    'clinic',
    '150.0/95.0',
    'high',
    '{"category_flags": [], "stage_flags": [], "phenotype_flags": []}'::jsonb,
    '1.0'
)
ON CONFLICT (id) DO NOTHING;

v_classification_id := 'cccccccc-0001-0001-0001-000000000001';

-- ============================================================================
-- 6. MEASUREMENT EVALUATION
-- ============================================================================
INSERT INTO measurement_evaluation (
    user_id, classification_id, source,
    quality_score, quality_level, usable, flags, details
)
VALUES
    (v_user_id, v_classification_id, 'clinic',
     85.0, 'high', true, '[]'::jsonb, '{}'::jsonb),
    (v_user_id, v_classification_id, 'home',
     72.0, 'medium', true,
     '["some_missing_evening_sessions"]'::jsonb, '{}'::jsonb)
ON CONFLICT DO NOTHING;

-- ============================================================================
-- 8. CLINICAL REASONINGS
-- ============================================================================
INSERT INTO clinical_reasonings (
    classification_id, user_id, explanation, recommendation, confidence
)
VALUES (
    v_classification_id,
    v_user_id,
    'Clinic BP average 150/95 mmHg exceeds stage 1 hypertension threshold (≥140/90). Home BP average 148/93 mmHg confirms the classification. No ABPM data available.',
    'Bệnh nhân có tăng huyết áp độ 1. Khuyến cáo thay đổi lối sống (giảm muối, tăng vận động) và theo dõi huyết áp định kỳ. Tái khám sau 4 tuần để đánh giá cần dùng thuốc hay không.',
    'high'
)
ON CONFLICT DO NOTHING;

-- ============================================================================
-- 9. RISK ASSESSMENTS (stage 2 output)
-- ============================================================================
INSERT INTO risk_assessments (
    id, classification_id, user_id, risk_level, rule_version
)
VALUES (
    'dddddddd-0001-0001-0001-000000000001',
    v_classification_id,
    v_user_id,
    'medium',
    '1.0'
)
ON CONFLICT (id) DO NOTHING;

v_risk_id := 'dddddddd-0001-0001-0001-000000000001';

-- ============================================================================
-- 10. RISK REASONINGS
-- ============================================================================
INSERT INTO risk_reasonings (
    risk_assessment_id, user_id, explanation, recommendation, confidence, rule_version
)
VALUES (
    v_risk_id,
    v_user_id,
    'Rule 2 applied: overweight + heartRateOver80 + familyHistoryOfHypertension + sedentaryLifestyle (4 regular risk factors ≥ 3). Blood pressure stage is hypertension stage 1; therefore risk level is medium.',
    'Nguy co trung binh (5-10%): can thay doi loi song tich cuc (giam can, tap the duc deu dan, giam muoi) ket hop theo doi huyet ap sat. Chua can dieu tri thuoc ngay nhung can tai kham sau 1-3 thang.',
    'high',
    '1.0'
)
ON CONFLICT DO NOTHING;

RAISE NOTICE 'Seed completed for user %', v_user_id;

END $$;
