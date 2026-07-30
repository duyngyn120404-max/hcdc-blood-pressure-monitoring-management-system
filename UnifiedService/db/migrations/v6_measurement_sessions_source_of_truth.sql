-- Move blood pressure persistence to measurement_sessions + bp_readings.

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
    status TEXT NOT NULL DEFAULT 'accepted',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS bp_readings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES measurement_sessions(id) ON DELETE CASCADE,
    systolic INT NOT NULL,
    diastolic INT NOT NULL,
    reading_order INT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE measurement_sessions ADD COLUMN IF NOT EXISTS measured_date DATE;
ALTER TABLE measurement_sessions ADD COLUMN IF NOT EXISTS day_period TEXT;
ALTER TABLE measurement_sessions ADD COLUMN IF NOT EXISTS source TEXT;
ALTER TABLE measurement_sessions ADD COLUMN IF NOT EXISTS position TEXT;
ALTER TABLE measurement_sessions ADD COLUMN IF NOT EXISTS rested_minutes FLOAT;
ALTER TABLE measurement_sessions ADD COLUMN IF NOT EXISTS device_type TEXT;
ALTER TABLE measurement_sessions ADD COLUMN IF NOT EXISTS device_name TEXT;
ALTER TABLE measurement_sessions ADD COLUMN IF NOT EXISTS device_validated BOOLEAN;
ALTER TABLE measurement_sessions ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'accepted';
ALTER TABLE measurement_sessions ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE measurement_sessions ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP;

ALTER TABLE bp_readings ADD COLUMN IF NOT EXISTS reading_order INT NOT NULL DEFAULT 1;
ALTER TABLE bp_readings ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP;

CREATE INDEX IF NOT EXISTS idx_measurement_sessions_user_id ON measurement_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_measurement_sessions_measured_at ON measurement_sessions(measured_at);
CREATE INDEX IF NOT EXISTS idx_measurement_sessions_status ON measurement_sessions(status);
CREATE INDEX IF NOT EXISTS idx_bp_readings_session_id ON bp_readings(session_id);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'measurement_sessions_status_check'
    ) THEN
        ALTER TABLE measurement_sessions
            ADD CONSTRAINT measurement_sessions_status_check
            CHECK (status IN ('pending', 'accepted', 'rejected')) NOT VALID;
    END IF;
END $$;

UPDATE measurement_sessions
SET measured_date = (measured_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
WHERE measured_date IS NULL;

DO $$
BEGIN
IF to_regclass('public.bp_records') IS NOT NULL THEN
EXECUTE $migration$
WITH source_records AS (
    SELECT
        bp_records.*,
        (bp_records.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS source_measured_date,
        COALESCE(
            bp_records.day_period,
            CASE
                WHEN EXTRACT(HOUR FROM bp_records.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh') >= 5
                 AND EXTRACT(HOUR FROM bp_records.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh') < 12
                    THEN 'morning'
                WHEN EXTRACT(HOUR FROM bp_records.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh') >= 12
                 AND EXTRACT(HOUR FROM bp_records.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh') < 18
                    THEN 'afternoon'
                WHEN EXTRACT(HOUR FROM bp_records.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh') >= 18
                 AND EXTRACT(HOUR FROM bp_records.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh') < 22
                    THEN 'evening'
                ELSE 'night'
            END
        ) AS source_day_period
    FROM bp_records
),
session_groups AS (
    SELECT
        user_id,
        source_measured_date AS measured_date,
        source_day_period AS day_period,
        MIN(created_at) AS measured_at,
        MIN(source) AS source,
        MIN(position) AS position,
        MIN(rested_minutes) AS rested_minutes,
        MIN(device_type) AS device_type,
        bool_or(device_validated) AS device_validated,
        CASE
            WHEN bool_or(COALESCE(NULLIF(status, 'pass'), 'accepted') = 'pending') THEN 'pending'
            WHEN bool_or(COALESCE(NULLIF(status, 'pass'), 'accepted') = 'accepted') THEN 'accepted'
            ELSE 'rejected'
        END AS status
    FROM source_records
    GROUP BY user_id, source_measured_date, source_day_period
),
inserted_sessions AS (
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
        status,
        created_at,
        updated_at
    )
    SELECT
        session_groups.user_id,
        session_groups.measured_at,
        session_groups.measured_date,
        session_groups.day_period,
        session_groups.source,
        session_groups.position,
        session_groups.rested_minutes,
        session_groups.device_type,
        NULL::text,
        session_groups.device_validated,
        session_groups.status,
        session_groups.measured_at,
        CURRENT_TIMESTAMP
    FROM session_groups
    WHERE NOT EXISTS (
        SELECT 1
        FROM measurement_sessions existing
        WHERE existing.user_id = session_groups.user_id
          AND existing.measured_date = session_groups.measured_date
          AND existing.day_period IS NOT DISTINCT FROM session_groups.day_period
    )
    RETURNING id
),
session_map AS (
    SELECT
        source_records.id AS bp_record_id,
        measurement_sessions.id AS session_id,
        source_records.systolic,
        source_records.diastolic,
        source_records.created_at,
        row_number() OVER (
            PARTITION BY measurement_sessions.id
            ORDER BY source_records.created_at, source_records.id
        ) AS source_order
    FROM source_records
    JOIN measurement_sessions
     ON measurement_sessions.user_id = source_records.user_id
     AND measurement_sessions.measured_date = source_records.source_measured_date
     AND measurement_sessions.day_period = source_records.source_day_period
),
existing_counts AS (
    SELECT session_id, COUNT(*) AS existing_count
    FROM bp_readings
    GROUP BY session_id
)
INSERT INTO bp_readings (session_id, systolic, diastolic, reading_order, created_at)
SELECT
    session_map.session_id,
    session_map.systolic,
    session_map.diastolic,
    COALESCE(existing_counts.existing_count, 0) + session_map.source_order,
    session_map.created_at
FROM session_map
LEFT JOIN existing_counts ON existing_counts.session_id = session_map.session_id
WHERE NOT EXISTS (
    SELECT 1
    FROM bp_readings existing_reading
    WHERE existing_reading.session_id = session_map.session_id
      AND existing_reading.systolic = session_map.systolic
      AND existing_reading.diastolic = session_map.diastolic
      AND existing_reading.created_at = session_map.created_at
);
$migration$;
END IF;
END $$;
