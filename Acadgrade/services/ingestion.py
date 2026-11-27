from datetime import datetime, timezone
import io
from typing import Tuple
import pandas as pd
import pandera.pandas as pa
from services.supabase_client import get_supabase_client
from services.storage import archive_bytes_to_s3

ATTENDANCE_SCHEMA = pa.DataFrameSchema(
    {
        "institutional_id": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=2)),
        "subject_code": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=2)),
        "academic_term": pa.Column(str, nullable=False, required=False, default="2026-FALL"),
        "period_key": pa.Column(str, nullable=False),
        "period_date": pa.Column(str, nullable=False),
        "classes_held": pa.Column(int, nullable=False, coerce=True, checks=pa.Check.ge(0)),
        "classes_attended": pa.Column(int, nullable=False, coerce=True, checks=pa.Check.ge(0)),
    },
    checks=[
        pa.Check(
            lambda df: df["classes_attended"] <= df["classes_held"],
            error="classes_attended cannot exceed classes_held",
            element_wise=False,
        )
    ],
    strict="filter",
)

MARKS_SCHEMA = pa.DataFrameSchema(
    {
        "institutional_id": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=2)),
        "subject_code": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=2)),
        "academic_term": pa.Column(str, nullable=False, required=False, default="2026-FALL"),
        "assessment_type": pa.Column(str, nullable=False),
        "marks_obtained": pa.Column(float, nullable=True, coerce=True, checks=pa.Check.ge(0)),
        "max_marks": pa.Column(float, nullable=False, coerce=True, checks=pa.Check.gt(0)),
    },
    checks=[
        pa.Check(
            lambda df: df["marks_obtained"].isna() | (df["marks_obtained"] <= df["max_marks"]),
            error="marks_obtained cannot exceed max_marks",
            element_wise=False,
        )
    ],
    strict="filter",
)


def read_uploaded_spreadsheet(uploaded_file) -> Tuple[pd.DataFrame, bytes, str]:
    raw_bytes = uploaded_file.getvalue()
    name = uploaded_file.name.lower()
    if name.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(raw_bytes))
        source_kind = "csv_upload"
    else:
        df = pd.read_excel(io.BytesIO(raw_bytes), engine="openpyxl")
        source_kind = "excel_upload"

    # Normalize headers & strip accidental '%' symbols
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].astype(str).str.strip().str.rstrip("%")
        df.loc[df[col].isin(["", "nan", "None", "NULL"]), col] = None

    if "academic_term" not in df.columns:
        df["academic_term"] = "2026-FALL"
    return df, raw_bytes, source_kind


def validate_and_partition(df: pd.DataFrame, dataset_type: str) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Splits incoming rows into clean_df and quarantined_df with explicit failure reasons."""
    schema = ATTENDANCE_SCHEMA if dataset_type == "attendance" else MARKS_SCHEMA
    required_cols = [k for k, col in schema.columns.items() if col.required]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        err_df = df.copy()
        err_df["rejection_reason"] = f"Missing required columns: {', '.join(missing)}"
        return pd.DataFrame(), err_df

    df = df.reset_index(drop=True)
    bad_reasons = {}

    try:
        clean_df = schema.validate(df, lazy=True)
        return clean_df, pd.DataFrame()
    except pa.errors.SchemaErrors as exc:
        fc = exc.failure_cases
        for _, frow in fc.iterrows():
            idx = frow.get("index")
            reason = f"{frow.get('column', 'row')}: {frow.get('check', 'validation failed')}"
            if pd.notna(idx) and isinstance(idx, (int, float)):
                bad_reasons.setdefault(int(idx), []).append(reason)

    # Secondary row-level guard for cross-column bounds
    if dataset_type == "attendance":
        for idx, r in df.iterrows():
            try:
                if int(r["classes_attended"]) > int(r["classes_held"]):
                    bad_reasons.setdefault(idx, []).append("classes_attended > classes_held")
            except Exception:
                bad_reasons.setdefault(idx, []).append("Non-integer attendance value")
    else:
        for idx, r in df.iterrows():
            try:
                m_max = float(r["max_marks"])
                if pd.notna(r["marks_obtained"]) and float(r["marks_obtained"]) > m_max:
                    bad_reasons.setdefault(idx, []).append("marks_obtained > max_marks")
            except Exception:
                bad_reasons.setdefault(idx, []).append("Invalid numeric mark")

    bad_indices = sorted(bad_reasons.keys())
    quarantined = df.loc[bad_indices].copy()
    quarantined["rejection_reason"] = ["; ".join(set(bad_reasons[i])) for i in bad_indices]

    clean_candidates = df.drop(index=bad_indices).reset_index(drop=True)
    clean_df = schema.validate(clean_candidates) if not clean_candidates.empty else pd.DataFrame()
    return clean_df, quarantined


def commit_clean_batch(
    clean_df: pd.DataFrame,
    quarantined_df: pd.DataFrame,
    dataset_type: str,
    source_kind: str,
    raw_bytes: bytes,
    filename: str,
    user_id: str,
) -> dict:
    client = get_supabase_client()
    now_iso = datetime.now(timezone.utc).isoformat()
    storage_path = archive_bytes_to_s3(
        raw_bytes,
        object_key=f"raw-uploads/{dataset_type}/{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{filename}",
    )

    payload_rows = clean_df.where(pd.notna(clean_df), None).to_dict(orient="records")
    for row in payload_rows:
        row["source_updated_at"] = now_iso

    rpc_name = "upsert_attendance_batch" if dataset_type == "attendance" else "upsert_marks_batch"

    total_upserted = 0
    db_rejected = []
    chunk_size = 250
    for i in range(0, len(payload_rows), chunk_size):
        res = client.rpc(
            rpc_name,
            {"p_rows": payload_rows[i : i + chunk_size], "p_source_system": source_kind},
        ).execute()
        result = res.data or {}
        total_upserted += int(result.get("rows_upserted", 0))
        db_rejected.extend(result.get("rejected", []))

    total_received = len(clean_df) + len(quarantined_df)
    total_rejected = len(quarantined_df) + len(db_rejected)
    err_summary = db_rejected[:20] + (
        quarantined_df[["institutional_id", "rejection_reason"]].head(20).to_dict(orient="records")
        if not quarantined_df.empty and "institutional_id" in quarantined_df.columns
        else []
    )

    client.table("ingestion_logs").insert(
        {
            "source": source_kind,
            "triggered_by": user_id,
            "file_storage_path": storage_path,
            "rows_received": total_received,
            "rows_upserted": total_upserted,
            "rows_rejected": total_rejected,
            "error_summary": err_summary,
        }
    ).execute()

    return {
        "rows_received": total_received,
        "rows_upserted": total_upserted,
        "rows_rejected": total_rejected,
        "db_rejected": db_rejected,
        "storage_path": storage_path,
    }