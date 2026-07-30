from __future__ import annotations

from pathlib import Path

import pandas as pd

from .schema import MeasurementQuality, Stage1Result
from .summary import summarize_patient_rules


def run_symbolic_pipeline(df: pd.DataFrame) -> list[Stage1Result]:
    """Run Stage 1 symbolic BP classification pipeline.

    Takes a DataFrame of raw BP readings (one row per measurement) and returns
    one Stage1Result per patient_id found in the data.
    """
    df = df.copy()
    if "source" not in df.columns:
        raise ValueError("Input DataFrame must contain a 'source' column")

    summary_df = summarize_patient_rules(df)
    results: list[Stage1Result] = []

    for _, row in summary_df.iterrows():
        quality: list[MeasurementQuality] = []
        for source, src_key in (("clinic", "clinic"), ("home", "home"), ("abpm_24h", "abpm")):
            score = row.get(f"{src_key}_quality_score")
            level = row.get(f"{src_key}_quality_level")
            if score is None and level is None:
                continue
            usable = row.get(f"{src_key}_quality_usable")
            flags = row.get(f"{src_key}_quality_flags") or []
            quality.append(MeasurementQuality(
                source=source,
                quality_score=float(score) if score is not None else None,
                quality_level=level,
                usable=bool(usable) if usable is not None else None,
                flags=list(flags) if flags else [],
            ))

        results.append(Stage1Result(
            patient_id=str(row.get("patient_id", "")),
            bp_category=str(row.get("bp_category", "unknown")),
            bp_stage=str(row.get("bp_stage", "unknown")),
            phenotype=str(row.get("phenotype", "unknown")),
            tha_type=str(row.get("tha_type", "unknown")),
            source_used_category=row.get("source_used_category"),
            source_value_used=row.get("source_value_used"),
            category_confidence=row.get("category_confidence"),
            category_quality_level=row.get("category_quality_level"),
            category_flags=list(row.get("category_flags") or []),
            stage_confidence=row.get("stage_confidence"),
            stage_quality_level=row.get("stage_quality_level"),
            stage_flags=list(row.get("stage_flags") or []),
            phenotype_confidence=row.get("phenotype_confidence"),
            phenotype_quality_level=row.get("phenotype_quality_level"),
            phenotype_flags=list(row.get("phenotype_flags") or []),
            clinic_sys=_float_or_none(row.get("clinic_sys")),
            clinic_dia=_float_or_none(row.get("clinic_dia")),
            home_sys=_float_or_none(row.get("home_sys")),
            home_dia=_float_or_none(row.get("home_dia")),
            abpm_sys=_float_or_none(row.get("abpm_24h_sys")),
            abpm_dia=_float_or_none(row.get("abpm_24h_dia")),
            measurement_quality=quality,
        ))

    return results


def _float_or_none(value: object) -> float | None:
    import math
    if value is None:
        return None
    try:
        f = float(value)
        return None if math.isnan(f) else f
    except (TypeError, ValueError):
        return None


def load_symbolic_dataset(csv_path: Path | str) -> pd.DataFrame:
    return pd.read_csv(csv_path, parse_dates=["datetime"])
