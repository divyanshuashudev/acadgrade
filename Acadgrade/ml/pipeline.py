from pathlib import Path
from typing import Any, Dict, List, Tuple
import numpy as np
import pandas as pd
import skops.io as sio
import streamlit as st
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

MODEL_PATH = Path("models/risk_model_v1.skops")

FEATURE_COLS = [
    "overall_attendance_pct",
    "min_subject_attendance_pct",
    "attendance_trend_delta",
    "overall_marks_avg_pct",
    "marks_trend_delta",
    "marks_std_dev",
    "total_missing_assessments",
]

FEATURE_LABELS = {
    "overall_attendance_pct": "Overall attendance %",
    "min_subject_attendance_pct": "Lowest subject attendance %",
    "attendance_trend_delta": "Recent 4-week attendance trend",
    "overall_marks_avg_pct": "Average internal marks %",
    "marks_trend_delta": "IA2 vs IA1 marks momentum",
    "marks_std_dev": "Cross-subject marks volatility",
    "total_missing_assessments": "Missed/ungraded assessments",
}

ALLOWED_SKOPS_TYPES = {
    "sklearn.pipeline.Pipeline",
    "sklearn.impute._base.SimpleImputer",
    "sklearn.preprocessing._data.StandardScaler",
    "sklearn.linear_model._logistic.LogisticRegression",
    "numpy.dtype",
    "numpy.ndarray",
    "numpy.float64",
    "numpy.int64",
    "builtins.tuple",
    "builtins.list",
    "builtins.dict",
    "builtins.str",
    "builtins.float",
    "builtins.int",
}


def build_training_pipeline() -> Pipeline:
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(class_weight="balanced", C=1.0, max_iter=500, random_state=42)),
        ]
    )


def train_and_persist_model(features_df: pd.DataFrame, target_col: str = "at_risk") -> Dict[str, float]:
    X = features_df[FEATURE_COLS]
    y = features_df[target_col].astype(int)

    pipe = build_training_pipeline()
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    scores = cross_validate(pipe, X, y, cv=cv, scoring=["recall", "precision", "roc_auc", "f1"])

    pipe.fit(X, y)
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    sio.dump(pipe, MODEL_PATH)

    return {
        "cv_recall": float(np.mean(scores["test_recall"])),
        "cv_precision": float(np.mean(scores["test_precision"])),
        "cv_roc_auc": float(np.mean(scores["test_roc_auc"])),
        "cv_f1": float(np.mean(scores["test_f1"])),
    }


@st.cache_resource(show_spinner=False)
def load_risk_model() -> Pipeline:
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Model file {MODEL_PATH} not found. Run `python scripts/generate_synthetic_data.py` first."
        )
    untrusted = sio.get_untrusted_types(file=MODEL_PATH)
    disallowed = set(untrusted) - ALLOWED_SKOPS_TYPES
    if disallowed:
        raise RuntimeError(f"Blocked untrusted types in skops artifact: {disallowed}")
    return sio.load(MODEL_PATH, trusted=untrusted)


def compute_student_feature_frame(
    overall_df: pd.DataFrame,
    attendance_df: pd.DataFrame,
    marks_df: pd.DataFrame,
) -> pd.DataFrame:
    df = overall_df.copy()
    if df.empty:
        return df

    # Attendance trend: recent 4 weeks minus earlier weeks
    att_trends = {}
    if not attendance_df.empty:
        a = attendance_df.copy()
        a["period_date"] = pd.to_datetime(a["period_date"], errors="coerce")
        for sid, grp in a.groupby("student_id"):
            grp = grp.sort_values("period_date")
            dates = sorted(grp["period_date"].dropna().unique())
            if len(dates) >= 4:
                cutoff = dates[-4]
                recent = grp[grp["period_date"] >= cutoff]
                early = grp[grp["period_date"] < cutoff]
                r_pct = 100.0 * recent["classes_attended"].sum() / max(1, recent["classes_held"].sum())
                e_pct = 100.0 * early["classes_attended"].sum() / max(1, early["classes_held"].sum())
                att_trends[sid] = round(r_pct - e_pct, 2)
            else:
                att_trends[sid] = 0.0

    # Marks trend: IA2 % minus IA1 %
    mk_trends = {}
    if not marks_df.empty:
        m = marks_df.dropna(subset=["marks_obtained"]).copy()
        m["pct"] = 100.0 * m["marks_obtained"].astype(float) / m["max_marks"].astype(float)
        for sid, grp in m.groupby("student_id"):
            ia1 = grp[grp["assessment_type"].str.upper() == "IA1"]["pct"].mean()
            ia2 = grp[grp["assessment_type"].str.upper() == "IA2"]["pct"].mean()
            mk_trends[sid] = round(ia2 - ia1, 2) if (pd.notna(ia1) and pd.notna(ia2)) else 0.0

    df["attendance_trend_delta"] = df["student_id"].map(att_trends).fillna(0.0)
    df["marks_trend_delta"] = df["student_id"].map(mk_trends).fillna(0.0)
    for col in FEATURE_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def score_and_explain(pipe: Pipeline, feature_row: Dict[str, float]) -> Tuple[float, str, List[Dict[str, Any]]]:
    X_df = pd.DataFrame([{c: feature_row.get(c, np.nan) for c in FEATURE_COLS}])
    prob = float(pipe.predict_proba(X_df)[0, 1])
    tier = "High" if prob >= 0.65 else "Medium" if prob >= 0.35 else "Low"

    X_imp = pipe.named_steps["imputer"].transform(X_df)
    X_std = pipe.named_steps["scaler"].transform(X_imp)[0]
    coefs = pipe.named_steps["clf"].coef_[0]

    drivers = []
    for idx, col in enumerate(FEATURE_COLS):
        contrib = float(coefs[idx] * X_std[idx])
        drivers.append(
            {
                "feature": col,
                "label": FEATURE_LABELS[col],
                "value": None if pd.isna(feature_row.get(col)) else round(float(feature_row[col]), 2),
                "contribution": round(contrib, 3),
                "direction": "Increases Risk" if contrib > 0 else "Reduces Risk",
            }
        )
    drivers.sort(key=lambda d: d["contribution"], reverse=True)
    return round(prob, 4), tier, drivers[:3]