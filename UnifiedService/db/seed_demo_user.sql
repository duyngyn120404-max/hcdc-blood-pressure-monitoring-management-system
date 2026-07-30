-- Demo health profile for the current mobile test user.
-- This script intentionally replaces only this user's health data.
-- It leaves the user account and chat conversations untouched.

BEGIN;

DELETE FROM ingestion_state
WHERE conversation_id IN (
    SELECT id
    FROM conversations
    WHERE user_id = 'fb98c1d3-ae8c-42bc-b328-68fa893f80f3'::uuid
);

DELETE FROM measurement_sessions
WHERE user_id = 'fb98c1d3-ae8c-42bc-b328-68fa893f80f3'::uuid;

DELETE FROM clinical_facts
WHERE user_id = 'fb98c1d3-ae8c-42bc-b328-68fa893f80f3'::uuid;

WITH demo_sessions(day_offset, measured_time, day_period, readings) AS (
    VALUES
        (-7, time '07:15', 'morning',   ARRAY[[139, 87], [137, 86]]),
        (-7, time '19:30', 'evening',   ARRAY[[138, 85], [136, 84]]),
        (-6, time '07:10', 'morning',   ARRAY[[137, 85], [135, 84]]),
        (-6, time '19:20', 'evening',   ARRAY[[136, 84], [134, 83]]),
        (-5, time '07:20', 'morning',   ARRAY[[135, 84], [133, 82]]),
        (-5, time '19:15', 'evening',   ARRAY[[134, 83], [132, 82]]),
        (-4, time '07:05', 'morning',   ARRAY[[133, 83], [131, 81]]),
        (-4, time '19:25', 'evening',   ARRAY[[132, 82], [130, 81]]),
        (-3, time '07:25', 'morning',   ARRAY[[131, 82], [129, 80]]),
        (-3, time '19:10', 'evening',   ARRAY[[130, 81], [128, 80]]),
        (-2, time '07:15', 'morning',   ARRAY[[130, 81], [128, 79]]),
        (-2, time '19:30', 'evening',   ARRAY[[129, 80], [127, 79]])
),
inserted AS (
    INSERT INTO measurement_sessions (
        user_id,
        measured_at,
        measured_date,
        day_period,
        source,
        position,
        rested_minutes,
        device_type,
        device_name,
        device_validated,
        status
    )
    SELECT
        'fb98c1d3-ae8c-42bc-b328-68fa893f80f3'::uuid,
        ((CURRENT_DATE + day_offset) + measured_time) AT TIME ZONE 'Asia/Ho_Chi_Minh',
        CURRENT_DATE + day_offset,
        day_period,
        'HBPM',
        'sitting',
        5,
        'upper_arm',
        'Omron HEM-7156',
        true,
        'accepted'
    FROM demo_sessions
    RETURNING id, measured_date, day_period
)
INSERT INTO bp_readings (
    session_id,
    systolic,
    diastolic,
    reading_order
)
SELECT
    inserted.id,
    demo_sessions.readings[reading_order][1],
    demo_sessions.readings[reading_order][2],
    reading_order
FROM inserted
JOIN demo_sessions
  ON CURRENT_DATE + demo_sessions.day_offset = inserted.measured_date
 AND demo_sessions.day_period = inserted.day_period
CROSS JOIN generate_series(1, 2) AS reading_order;

INSERT INTO clinical_facts (
    user_id,
    fact_group,
    fact_key,
    value,
    status,
    source
)
VALUES
    (
        'fb98c1d3-ae8c-42bc-b328-68fa893f80f3'::uuid,
        'risk_factor',
        'familyHistoryOfHypertension',
        true,
        'accepted',
        'demo_seed'
    ),
    (
        'fb98c1d3-ae8c-42bc-b328-68fa893f80f3'::uuid,
        'risk_factor',
        'overweight',
        true,
        'accepted',
        'demo_seed'
    ),
    (
        'fb98c1d3-ae8c-42bc-b328-68fa893f80f3'::uuid,
        'risk_factor',
        'smoking',
        false,
        'accepted',
        'demo_seed'
    ),
    (
        'fb98c1d3-ae8c-42bc-b328-68fa893f80f3'::uuid,
        'risk_factor',
        'diabetes',
        false,
        'accepted',
        'demo_seed'
    );

COMMIT;
