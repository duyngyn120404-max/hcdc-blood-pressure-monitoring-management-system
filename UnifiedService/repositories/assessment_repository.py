from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any

from services.clinic_engine.assessment_comparison import compare_sessions


class AssessmentRepository:
    def __init__(self, db) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _coerce_date(value: Any, fallback: date) -> date:
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            return date.fromisoformat(value)
        return fallback

    async def _ensure_user(self, user_id: str) -> None:
        await self._db.execute(
            """
            INSERT INTO users (id)
            VALUES ($1::uuid)
            ON CONFLICT (id) DO NOTHING
            """,
            user_id,
        )

    # ------------------------------------------------------------------
    # Healthcare report data fetch
    # ------------------------------------------------------------------

    async def fetch_accepted_bp_readings(self, user_id: str) -> list[dict[str, Any]]:
        """Return accepted BP readings for a user within per-source time windows, oldest first.

        Windows:
          clinic  — 30 days (Stage 1 uses only the 2 most recent clinic readings)
          home    — 30 days (Stage 1 uses a 7-day window from the latest reading)
          abpm_24h — 14 days (single 24h session, rarely repeated)
        """
        rows = await self._db.fetch(
            """
            SELECT br.systolic, br.diastolic, ms.source, ms.day_period,
                   ms.position, ms.rested_minutes, ms.device_type, ms.device_validated,
                   ms.measured_at AS datetime,
                   ms.user_id::text AS patient_id
            FROM measurement_sessions ms
            JOIN bp_readings br ON br.session_id = ms.id
            WHERE ms.user_id = $1::uuid AND ms.status = 'accepted'
              AND (
                (ms.source IN ('clinic', 'OBPM')   AND ms.measured_at >= NOW() - INTERVAL '30 days')
                OR (ms.source IN ('home', 'HBPM')  AND ms.measured_at >= NOW() - INTERVAL '30 days')
                OR (ms.source IN ('abpm_24h', 'ABPM') AND ms.measured_at >= NOW() - INTERVAL '14 days')
              )
            ORDER BY ms.measured_at ASC, br.reading_order ASC
            """,
            user_id,
        )
        _source_map = {"HBPM": "home", "OBPM": "clinic", "ABPM": "abpm_24h"}
        return [{**dict(r), "source": _source_map.get(r["source"], r["source"])} for r in rows]

    async def fetch_accepted_clinical_facts(self, user_id: str) -> dict[str, dict[str, bool]]:
        """Return confirmed clinical facts grouped by fact_group.

        Shape: {"risk_factor": {"diabetes": True, ...}, "hmod": {...}, "cardiovascular_disease": {...}}
        """
        rows = await self._db.fetch(
            """
            SELECT
                fact_group,
                fact_key,
                bool_or(value) AS value
            FROM clinical_facts
            WHERE user_id = $1::uuid AND status = 'accepted'
            GROUP BY fact_group, fact_key
            """,
            user_id,
        )
        result: dict[str, dict[str, bool]] = {}
        for r in rows:
            result.setdefault(r["fact_group"], {})[r["fact_key"]] = r["value"]
        return result

    async def fetch_healthcare_data(self, user_id: str) -> dict[str, Any]:
        """Fetch all clinical data for a user across 6 tables (excluding chat tables).
        Returns the latest classification and all associated records.
        """
        classification = await self._db.fetchrow(
            """
            SELECT id::text, bp_category, bp_stage, phenotype,
                   source_used, source_value, confidence, flags, rule_version, created_at
            FROM clinical_classifications
            WHERE user_id = $1::uuid
            ORDER BY created_at DESC
            LIMIT 1
            """,
            user_id,
        )
        if not classification:
            return {}

        classification_id = classification["id"]
        classification_dict = dict(classification)
        classification_dict["flags"] = json.loads(classification_dict["flags"]) if classification_dict["flags"] else {}
        classification_dict["created_at"] = classification_dict["created_at"].isoformat()

        evaluation_rows = await self._db.fetch(
            """
            SELECT source, quality_score, quality_level, usable, flags, details
            FROM measurement_evaluation
            WHERE classification_id = $1::uuid
            ORDER BY source
            """,
            classification_id,
        )
        evaluations = []
        for r in evaluation_rows:
            row = dict(r)
            row["flags"] = json.loads(row["flags"]) if row["flags"] else []
            row["details"] = json.loads(row["details"]) if row["details"] else {}
            evaluations.append(row)

        reasoning_row = await self._db.fetchrow(
            """
            SELECT explanation, recommendation, confidence
            FROM clinical_reasonings
            WHERE classification_id = $1::uuid
            ORDER BY created_at DESC
            LIMIT 1
            """,
            classification_id,
        )
        clinical_reasoning = dict(reasoning_row) if reasoning_row else None

        risk_row = await self._db.fetchrow(
            """
            SELECT id::text, risk_level, rule_version, created_at
            FROM risk_assessments
            WHERE classification_id = $1::uuid
            ORDER BY created_at DESC
            LIMIT 1
            """,
            classification_id,
        )
        risk_assessment = None
        risk_reasoning = None
        if risk_row:
            risk_assessment = dict(risk_row)
            risk_assessment["created_at"] = risk_assessment["created_at"].isoformat()
            risk_id = risk_assessment["id"]

            risk_reasoning_row = await self._db.fetchrow(
                """
                SELECT explanation, recommendation, confidence
                FROM risk_reasonings
                WHERE risk_assessment_id = $1::uuid
                ORDER BY created_at DESC
                LIMIT 1
                """,
                risk_id,
            )
            if risk_reasoning_row:
                risk_reasoning = dict(risk_reasoning_row)

        return {
            "classification": classification_dict,
            "measurement_evaluations": evaluations,
            "clinical_reasoning": clinical_reasoning,
            "risk_assessment": risk_assessment,
            "risk_reasoning": risk_reasoning,
        }

    async def fetch_assessment_session(self, classification_id: str) -> dict[str, Any]:
        """Fetch one complete assessment session by classification_id."""
        classification = await self._db.fetchrow(
            """
            SELECT id::text, bp_category, bp_stage, phenotype,
                   source_used, source_value, confidence, flags, rule_version, created_at
            FROM clinical_classifications
            WHERE id = $1::uuid
            """,
            classification_id,
        )
        if not classification:
            return {}

        classification_dict = dict(classification)
        classification_dict["flags"] = json.loads(classification_dict["flags"]) if classification_dict["flags"] else {}
        classification_dict["created_at"] = classification_dict["created_at"].isoformat()

        evaluation_rows = await self._db.fetch(
            """
            SELECT source, quality_score, quality_level, usable, flags, details
            FROM measurement_evaluation
            WHERE classification_id = $1::uuid
            ORDER BY source
            """,
            classification_id,
        )
        evaluations = []
        for r in evaluation_rows:
            row = dict(r)
            row["flags"] = json.loads(row["flags"]) if row["flags"] else []
            row["details"] = json.loads(row["details"]) if row["details"] else {}
            evaluations.append(row)

        reasoning_row = await self._db.fetchrow(
            """
            SELECT explanation, recommendation, confidence
            FROM clinical_reasonings
            WHERE classification_id = $1::uuid
            ORDER BY created_at DESC LIMIT 1
            """,
            classification_id,
        )

        risk_row = await self._db.fetchrow(
            """
            SELECT id::text, risk_level, rule_version, created_at
            FROM risk_assessments
            WHERE classification_id = $1::uuid
            ORDER BY created_at DESC LIMIT 1
            """,
            classification_id,
        )
        risk_assessment = None
        risk_reasoning = None
        if risk_row:
            risk_assessment = dict(risk_row)
            risk_assessment["created_at"] = risk_assessment["created_at"].isoformat()
            risk_reasoning_row = await self._db.fetchrow(
                """
                SELECT explanation, recommendation, confidence
                FROM risk_reasonings
                WHERE risk_assessment_id = $1::uuid
                ORDER BY created_at DESC LIMIT 1
                """,
                risk_assessment["id"],
            )
            if risk_reasoning_row:
                risk_reasoning = dict(risk_reasoning_row)

        ml_risk_row = await self._db.fetchrow(
            """
            SELECT risk_score, risk_label, model_version
            FROM ml_risk_predictions
            WHERE classification_id = $1::uuid
            ORDER BY created_at DESC LIMIT 1
            """,
            classification_id,
        )

        return {
            "classification": classification_dict,
            "measurement_evaluations": evaluations,
            "clinical_reasoning": dict(reasoning_row) if reasoning_row else None,
            "risk_assessment": risk_assessment,
            "risk_reasoning": risk_reasoning,
            "ml_risk": dict(ml_risk_row) if ml_risk_row else None,
        }

    async def fetch_assessment_history(
        self,
        user_id: str,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Fetch N most recent complete assessment sessions for a user."""
        rows = await self._db.fetch(
            """
            SELECT id::text
            FROM clinical_classifications
            WHERE user_id = $1::uuid
            ORDER BY created_at DESC
            LIMIT $2
            """,
            user_id, limit,
        )
        sessions = []
        for row in rows:
            session = await self.fetch_assessment_session(row["id"])
            if session:
                sessions.append(session)
        return sessions

    async def fetch_assessment_comparison(
        self,
        user_id: str,
        session_a_id: str | None = None,
        session_b_id: str | None = None,
    ) -> dict[str, Any] | None:
        """Fetch two sessions and return them ready for comparison.

        Defaults: session_a = latest, session_b = previous.
        Returns None if fewer than 2 sessions exist.
        """
        if session_a_id and session_b_id:
            session_a = await self.fetch_assessment_session(session_a_id)
            session_b = await self.fetch_assessment_session(session_b_id)
        else:
            rows = await self._db.fetch(
                """
                SELECT id::text
                FROM clinical_classifications
                WHERE user_id = $1::uuid
                ORDER BY created_at DESC
                LIMIT 2
                """,
                user_id,
            )
            if len(rows) < 2:
                return None
            session_a = await self.fetch_assessment_session(rows[0]["id"])
            session_b = await self.fetch_assessment_session(rows[1]["id"])

        if not session_a or not session_b:
            return None

        return {
            "session_a": session_a,
            "session_b": session_b,
            "diff": compare_sessions(session_a, session_b),
        }

    # ------------------------------------------------------------------
    # Stage 1
    # ------------------------------------------------------------------

    async def persist_stage1(
        self,
        user_id: str,
        summary: dict[str, Any],
        rule_version: str = "1.0",
    ) -> str:
        """Insert clinical_classifications + measurement_evaluation rows.
        Returns the classification UUID string.
        """
        await self._ensure_user(user_id)
        classification_id: str = await self._db.fetchval(
            """
            INSERT INTO clinical_classifications
                (user_id, bp_category, bp_stage, phenotype,
                 source_used, source_value, confidence, flags, rule_version)
            VALUES ($1::uuid, $2, $3, $4, $5, $6, $7, $8::jsonb, $9)
            RETURNING id::text
            """,
            user_id,
            summary.get("bp_category"),
            summary.get("bp_stage"),
            summary.get("phenotype"),
            summary.get("source_used_category"),
            summary.get("source_value_used"),
            summary.get("category_confidence"),
            json.dumps({
                "category_flags": summary.get("category_flags", []),
                "stage_flags": summary.get("stage_flags", []),
                "phenotype_flags": summary.get("phenotype_flags", []),
            }),
            rule_version,
        )

        for source in ("clinic", "home", "abpm_24h"):
            src_key = "abpm" if source == "abpm_24h" else source
            quality_score = summary.get(f"{src_key}_quality_score")
            quality_level = summary.get(f"{src_key}_quality_level")
            usable = summary.get(f"{src_key}_quality_usable")
            flags = summary.get(f"{src_key}_quality_flags")

            if quality_score is None and quality_level is None:
                continue

            await self._db.execute(
                """
                INSERT INTO measurement_evaluation
                    (user_id, classification_id, source,
                     quality_score, quality_level, usable, flags, details)
                VALUES ($1::uuid, $2::uuid, $3, $4, $5, $6, $7::jsonb, $8::jsonb)
                """,
                user_id,
                classification_id,
                source,
                quality_score,
                quality_level,
                usable,
                json.dumps(flags or []),
                json.dumps({}),
            )

        return classification_id

    async def persist_clinical_reasoning(
        self,
        user_id: str,
        classification_id: str,
        reasoning: dict[str, Any],
    ) -> None:
        """Insert a clinical_reasonings row for Stage 1 output."""
        await self._db.execute(
            """
            INSERT INTO clinical_reasonings
                (user_id, classification_id, explanation, recommendation, confidence)
            VALUES ($1::uuid, $2::uuid, $3, $4, $5)
            """,
            user_id,
            classification_id,
            reasoning.get("explanation"),
            reasoning.get("recommendation"),
            reasoning.get("confidence"),
        )

    # ------------------------------------------------------------------
    # Stage 2
    # ------------------------------------------------------------------

    async def persist_stage2(
        self,
        user_id: str,
        classification_id: str,
        result: dict[str, Any],
        rule_version: str = "1.0",
    ) -> str:
        """Insert risk_assessments + risk_reasonings rows.
        Returns the risk_assessment UUID string.
        """
        risk_id: str = await self._db.fetchval(
            """
            INSERT INTO risk_assessments
                (user_id, classification_id, risk_level, rule_version)
            VALUES ($1::uuid, $2::uuid, $3, $4)
            RETURNING id::text
            """,
            user_id,
            classification_id,
            result.get("risk_level"),
            rule_version,
        )

        await self._db.execute(
            """
            INSERT INTO risk_reasonings
                (user_id, risk_assessment_id, explanation, recommendation, confidence, rule_version)
            VALUES ($1::uuid, $2::uuid, $3, $4, $5, $6)
            """,
            user_id,
            risk_id,
            result.get("explanation"),
            result.get("recommendation"),
            result.get("confidence"),
            rule_version,
        )

        return risk_id

    # ------------------------------------------------------------------
    # Analytics queries (used by chat tools)
    # ------------------------------------------------------------------

    async def fetch_bp_readings_range(
        self,
        user_id: str,
        start_date: str,
        end_date: str,
        source: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return accepted BP readings within a date range, optionally filtered by source."""
        source_values = None
        if source:
            source_values = {
                "clinic": ["clinic", "OBPM"],
                "home": ["home", "HBPM"],
                "abpm_24h": ["abpm_24h", "ABPM"],
            }.get(source, [source])
            rows = await self._db.fetch(
                """
                SELECT br.systolic, br.diastolic, ms.source, ms.day_period, ms.measured_at::text AS datetime
                FROM measurement_sessions ms
                JOIN bp_readings br ON br.session_id = ms.id
                WHERE ms.user_id = $1::uuid AND ms.status = 'accepted'
                  AND ms.measured_at >= $2::timestamptz
                  AND ms.measured_at <= $3::timestamptz
                  AND ms.source = ANY($4::text[])
                ORDER BY ms.measured_at ASC, br.reading_order ASC
                LIMIT 500
                """,
                user_id, start_date, end_date, source_values,
            )
        else:
            rows = await self._db.fetch(
                """
                SELECT br.systolic, br.diastolic, ms.source, ms.day_period, ms.measured_at::text AS datetime
                FROM measurement_sessions ms
                JOIN bp_readings br ON br.session_id = ms.id
                WHERE ms.user_id = $1::uuid AND ms.status = 'accepted'
                  AND ms.measured_at >= $2::timestamptz
                  AND ms.measured_at <= $3::timestamptz
                ORDER BY ms.measured_at ASC, br.reading_order ASC
                LIMIT 500
                """,
                user_id, start_date, end_date,
            )
        return [dict(r) for r in rows]

    async def fetch_bp_stats_by_period(
        self,
        user_id: str,
        group_by: str,
    ) -> list[dict[str, Any]]:
        """Return avg sys/dia grouped by time_of_day or day_of_week."""
        if group_by == "time_of_day":
            rows = await self._db.fetch(
                """
                SELECT
                    ms.day_period AS period,
                    ROUND(AVG(br.systolic)::numeric, 1) AS avg_sys,
                    ROUND(AVG(br.diastolic)::numeric, 1) AS avg_dia,
                    COUNT(*) AS count
                FROM measurement_sessions ms
                JOIN bp_readings br ON br.session_id = ms.id
                WHERE ms.user_id = $1::uuid AND ms.status = 'accepted'
                  AND ms.day_period IS NOT NULL
                GROUP BY ms.day_period
                ORDER BY ms.day_period
                """,
                user_id,
            )
        else:
            rows = await self._db.fetch(
                """
                SELECT
                    TO_CHAR(ms.measured_at, 'Day') AS period,
                    EXTRACT(DOW FROM ms.measured_at)::int AS dow,
                    ROUND(AVG(br.systolic)::numeric, 1) AS avg_sys,
                    ROUND(AVG(br.diastolic)::numeric, 1) AS avg_dia,
                    COUNT(*) AS count
                FROM measurement_sessions ms
                JOIN bp_readings br ON br.session_id = ms.id
                WHERE ms.user_id = $1::uuid AND ms.status = 'accepted'
                GROUP BY period, dow
                ORDER BY dow
                """,
                user_id,
            )
        return [dict(r) for r in rows]

    async def fetch_bp_trend(
        self,
        user_id: str,
        period: str,
        source: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return daily avg sys/dia for the last week or month, optionally by source."""
        interval = timedelta(days=7 if period == "week" else 30)
        source_values = None
        if source:
            source_values = {
                "clinic": ["clinic", "OBPM"],
                "home": ["home", "HBPM"],
                "abpm_24h": ["abpm_24h", "ABPM"],
            }.get(source, [source])
            rows = await self._db.fetch(
                """
                SELECT
                    DATE(ms.measured_at) AS date,
                    ROUND(AVG(br.systolic)::numeric, 1) AS avg_sys,
                    ROUND(AVG(br.diastolic)::numeric, 1) AS avg_dia,
                    COUNT(*) AS count
                FROM measurement_sessions ms
                JOIN bp_readings br ON br.session_id = ms.id
                WHERE ms.user_id = $1::uuid AND ms.status = 'accepted'
                  AND ms.measured_at >= NOW() - $2::interval
                  AND ms.source = ANY($3::text[])
                GROUP BY DATE(ms.measured_at)
                ORDER BY date ASC
                """,
                user_id, interval, source_values,
            )
        else:
            rows = await self._db.fetch(
                """
                SELECT
                    DATE(ms.measured_at) AS date,
                    ROUND(AVG(br.systolic)::numeric, 1) AS avg_sys,
                    ROUND(AVG(br.diastolic)::numeric, 1) AS avg_dia,
                    COUNT(*) AS count
                FROM measurement_sessions ms
                JOIN bp_readings br ON br.session_id = ms.id
                WHERE ms.user_id = $1::uuid AND ms.status = 'accepted'
                  AND ms.measured_at >= NOW() - $2::interval
                GROUP BY DATE(ms.measured_at)
                ORDER BY date ASC
                """,
                user_id, interval,
            )
        return [{"date": str(r["date"]), "avg_sys": r["avg_sys"], "avg_dia": r["avg_dia"], "count": r["count"]} for r in rows]

    async def fetch_measurement_count(
        self,
        user_id: str,
        start_date: str,
        end_date: str,
    ) -> list[dict[str, Any]]:
        """Return reading counts grouped by source within a date range."""
        rows = await self._db.fetch(
            """
            SELECT source, COUNT(*) AS count
            FROM measurement_sessions
            WHERE user_id = $1::uuid AND status = 'accepted'
              AND measured_at >= $2::timestamptz
              AND measured_at <= $3::timestamptz
            GROUP BY source
            ORDER BY source
            """,
            user_id, start_date, end_date,
        )
        return [dict(r) for r in rows]

    async def persist_ml_risk(
        self,
        user_id: str,
        classification_id: str,
        result: dict[str, Any],
    ) -> None:
        """Insert a ml_risk_predictions row."""
        await self._db.execute(
            """
            INSERT INTO ml_risk_predictions
                (user_id, classification_id, risk_score, risk_label, model_version)
            VALUES ($1::uuid, $2::uuid, $3, $4, $5)
            """,
            user_id,
            classification_id,
            result["risk_score"],
            result["risk_label"],
            result["model_version"],
        )

    # ------------------------------------------------------------------
    # Healthcare reports (snapshot persistence)
    # ------------------------------------------------------------------

    async def persist_healthcare_report(
        self,
        user_id: str,
        report: dict[str, Any],
        readings_count: int = 0,
    ) -> str:
        """Insert a healthcare_reports row and return the new id."""
        today = date.today()
        default_week_start = today - timedelta(days=today.weekday())
        week_start = self._coerce_date(report.get("week_start"), default_week_start)
        week_end = self._coerce_date(report.get("week_end"), week_start + timedelta(days=6))
        classification = report.get("classification") or {}
        averages = classification.get("averages") or {}
        clinic_avg = averages.get("clinic") or {}
        home_avg = averages.get("home") or {}
        abpm_avg = averages.get("abpm") or {}
        risk = report.get("risk") or {}
        clinical_reasoning = report.get("clinical_reasoning")
        ml_risk = report.get("ml_risk")
        clinical_facts = report.get("clinical_facts")
        protocol_check = report.get("protocol_check")
        flags = classification.get("flags")
        measurement_quality = classification.get("measurement_quality")

        row = await self._db.fetchrow(
            """
            INSERT INTO healthcare_reports (
                user_id,
                week_start, week_end,
                bp_category, bp_stage, phenotype, source_used, source_value,
                classification_confidence, classification_flags,
                clinic_sys, clinic_dia, home_sys, home_dia, abpm_sys, abpm_dia,
                measurement_quality,
                clinical_reasoning,
                risk_level, risk_recommendation, risk_explanation, risk_confidence,
                ml_risk, clinical_facts, protocol_check,
                pipeline_ran, readings_count
            ) VALUES (
                $1::uuid,
                $2::date, $3::date,
                $4, $5, $6, $7, $8,
                $9, $10::jsonb,
                $11, $12, $13, $14, $15, $16,
                $17::jsonb,
                $18::jsonb,
                $19, $20, $21, $22,
                $23::jsonb, $24::jsonb, $25::jsonb,
                $26, $27
            )
            ON CONFLICT (user_id, week_start) DO UPDATE SET
                week_end = EXCLUDED.week_end,
                bp_category = EXCLUDED.bp_category,
                bp_stage = EXCLUDED.bp_stage,
                phenotype = EXCLUDED.phenotype,
                source_used = EXCLUDED.source_used,
                source_value = EXCLUDED.source_value,
                classification_confidence = EXCLUDED.classification_confidence,
                classification_flags = EXCLUDED.classification_flags,
                clinic_sys = EXCLUDED.clinic_sys,
                clinic_dia = EXCLUDED.clinic_dia,
                home_sys = EXCLUDED.home_sys,
                home_dia = EXCLUDED.home_dia,
                abpm_sys = EXCLUDED.abpm_sys,
                abpm_dia = EXCLUDED.abpm_dia,
                measurement_quality = EXCLUDED.measurement_quality,
                clinical_reasoning = EXCLUDED.clinical_reasoning,
                risk_level = EXCLUDED.risk_level,
                risk_recommendation = EXCLUDED.risk_recommendation,
                risk_explanation = EXCLUDED.risk_explanation,
                risk_confidence = EXCLUDED.risk_confidence,
                ml_risk = EXCLUDED.ml_risk,
                clinical_facts = EXCLUDED.clinical_facts,
                protocol_check = EXCLUDED.protocol_check,
                pipeline_ran = EXCLUDED.pipeline_ran,
                readings_count = EXCLUDED.readings_count,
                updated_at = NOW()
            RETURNING id::text
            """,
            user_id,
            week_start,
            week_end,
            classification.get("bp_category"),
            classification.get("bp_stage"),
            classification.get("phenotype"),
            classification.get("source_used"),
            classification.get("source_value"),
            classification.get("confidence"),
            json.dumps(flags) if flags is not None else None,
            clinic_avg.get("sys"),
            clinic_avg.get("dia"),
            home_avg.get("sys"),
            home_avg.get("dia"),
            abpm_avg.get("sys"),
            abpm_avg.get("dia"),
            json.dumps(measurement_quality) if measurement_quality is not None else None,
            json.dumps(clinical_reasoning) if clinical_reasoning is not None else None,
            risk.get("risk_level"),
            risk.get("recommendation"),
            risk.get("explanation"),
            risk.get("confidence"),
            json.dumps(ml_risk) if ml_risk is not None else None,
            json.dumps(clinical_facts) if clinical_facts is not None else None,
            json.dumps(protocol_check) if protocol_check is not None else None,
            report.get("pipeline_ran", False),
            readings_count,
        )
        return row["id"]

    def _healthcare_report_from_row(self, row: Any) -> dict[str, Any]:
        r = dict(row)
        for jsonb_col in ("classification_flags", "measurement_quality", "clinical_reasoning",
                          "ml_risk", "clinical_facts", "protocol_check"):
            val = r.get(jsonb_col)
            if isinstance(val, str):
                r[jsonb_col] = json.loads(val)

        return {
            "id": r["id"],
            "user_id": r["user_id"],
            "week_start": r["week_start"].isoformat() if r.get("week_start") else None,
            "week_end": r["week_end"].isoformat() if r.get("week_end") else None,
            "created_at": r["created_at"].isoformat() if r.get("created_at") else None,
            "updated_at": r["updated_at"].isoformat() if r.get("updated_at") else None,
            "pipeline_ran": r["pipeline_ran"],
            "classification": {
                "bp_category": r["bp_category"],
                "bp_stage": r["bp_stage"],
                "phenotype": r["phenotype"],
                "source_used": r["source_used"],
                "source_value": r["source_value"],
                "confidence": r["classification_confidence"],
                "flags": r["classification_flags"],
                "averages": {
                    "clinic": {"sys": r["clinic_sys"], "dia": r["clinic_dia"]},
                    "home": {"sys": r["home_sys"], "dia": r["home_dia"]},
                    "abpm": {"sys": r["abpm_sys"], "dia": r["abpm_dia"]},
                },
                "measurement_quality": r["measurement_quality"],
                "data_source": "stored",
                "data_timestamp": r["updated_at"].isoformat() if r.get("updated_at") else None,
            },
            "clinical_reasoning": r["clinical_reasoning"],
            "risk": {
                "risk_level": r["risk_level"],
                "recommendation": r["risk_recommendation"],
                "explanation": r["risk_explanation"],
                "confidence": r["risk_confidence"],
                "data_source": "stored",
                "data_timestamp": r["updated_at"].isoformat() if r.get("updated_at") else None,
            } if r.get("risk_level") else None,
            "ml_risk": r["ml_risk"],
            "clinical_facts": r["clinical_facts"] or {},
            "protocol_check": r["protocol_check"],
        }

    async def fetch_healthcare_report_by_id(self, user_id: str, report_id: str) -> dict[str, Any] | None:
        row = await self._db.fetchrow(
            """
            SELECT
                id::text, user_id::text,
                week_start, week_end,
                bp_category, bp_stage, phenotype, source_used, source_value,
                classification_confidence, classification_flags,
                clinic_sys, clinic_dia, home_sys, home_dia, abpm_sys, abpm_dia,
                measurement_quality,
                clinical_reasoning,
                risk_level, risk_recommendation, risk_explanation, risk_confidence,
                ml_risk, clinical_facts, protocol_check,
                pipeline_ran, readings_count,
                created_at, updated_at
            FROM healthcare_reports
            WHERE user_id = $1::uuid AND id = $2::uuid
            LIMIT 1
            """,
            user_id,
            report_id,
        )
        return self._healthcare_report_from_row(row) if row else None

    async def fetch_healthcare_reports(
        self,
        user_id: str,
        from_date: str | None = None,
        to_date: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return stored weekly reports, optionally filtered by overlapping week bounds."""
        filters = ["user_id = $1::uuid"]
        args: list[Any] = [user_id]
        if from_date:
            args.append(date.fromisoformat(from_date))
            filters.append(f"week_end >= ${len(args)}::date")
        if to_date:
            args.append(date.fromisoformat(to_date))
            filters.append(f"week_start <= ${len(args)}::date")

        rows = await self._db.fetch(
            f"""
            SELECT
                id::text, user_id::text,
                week_start, week_end,
                bp_category, bp_stage, phenotype, source_used, source_value,
                classification_confidence, classification_flags,
                clinic_sys, clinic_dia, home_sys, home_dia, abpm_sys, abpm_dia,
                measurement_quality,
                clinical_reasoning,
                risk_level, risk_recommendation, risk_explanation, risk_confidence,
                ml_risk, clinical_facts, protocol_check,
                pipeline_ran, readings_count,
                created_at, updated_at
            FROM healthcare_reports
            WHERE {' AND '.join(filters)}
            ORDER BY week_start DESC, updated_at DESC, created_at DESC
            LIMIT 200
            """,
            *args,
        )
        return [self._healthcare_report_from_row(row) for row in rows]

    async def fetch_latest_healthcare_report(self, user_id: str) -> dict[str, Any] | None:
        """Return the most recent healthcare_reports row for a user, or None."""
        row = await self._db.fetchrow(
            """
            SELECT
                id::text, user_id::text,
                week_start, week_end,
                bp_category, bp_stage, phenotype, source_used, source_value,
                classification_confidence, classification_flags,
                clinic_sys, clinic_dia, home_sys, home_dia, abpm_sys, abpm_dia,
                measurement_quality,
                clinical_reasoning,
                risk_level, risk_recommendation, risk_explanation, risk_confidence,
                ml_risk, clinical_facts, protocol_check,
                pipeline_ran, readings_count,
                created_at, updated_at
            FROM healthcare_reports
            WHERE user_id = $1::uuid
            ORDER BY week_start DESC, updated_at DESC, created_at DESC
            LIMIT 1
            """,
            user_id,
        )
        return self._healthcare_report_from_row(row) if row else None
