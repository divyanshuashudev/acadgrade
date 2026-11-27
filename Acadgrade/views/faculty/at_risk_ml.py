import plotly.graph_objects as go
import streamlit as st
from ml.pipeline import (
    compute_student_feature_frame,
    load_risk_model,
    score_and_explain,
)
from services.supabase_client import (
    fetch_attendance_history,
    fetch_marks_history,
    fetch_overall_summary,
    get_supabase_client,
    require_role,
)
from ui.theme import PALETTE, render_hero, risk_pill_html, style_plotly_dark


def render():
    require_role(["faculty", "admin"])
    render_hero(
        "EXPLAINABLE ML ENGINE • SKOPS.IO PERSISTENCE",
        "At-Risk Student Predictor & Recovery Simulator",
        "Standardized Logistic Regression scores each student using attendance, marks momentum, and missing assessments—with exact per-feature attribution.",
    )

    overall_df = fetch_overall_summary()
    if overall_df.empty:
        st.info("No students found.")
        return

    try:
        pipe = load_risk_model()
    except Exception as exc:
        st.error(str(exc))
        return

    att_df = fetch_attendance_history()
    mk_df = fetch_marks_history()
    feat_df = compute_student_feature_frame(overall_df, att_df, mk_df)

    # Batch Rescore & Save Back to Supabase
    col_action, col_info = st.columns([1.2, 2.8])
    with col_action:
        if st.button("Re-Score Entire Cohort & Save to DB", type="primary", width="stretch"):
            client = get_supabase_client()
            rows_to_upsert = []
            for _, row in feat_df.iterrows():
                prob, tier, drivers = score_and_explain(pipe, row.to_dict())
                rows_to_upsert.append(
                    {
                        "student_id": row["student_id"],
                        "academic_term": row.get("academic_term", "2026-FALL"),
                        "model_version": "logreg-v1.0",
                        "risk_probability": prob,
                        "risk_tier": tier,
                        "top_factors": drivers,
                    }
                )
            client.table("ml_risk_predictions").upsert(
                rows_to_upsert, on_conflict="student_id,academic_term,model_version"
            ).execute()
            st.cache_data.clear()
            st.success(f"Updated ML risk predictions for {len(rows_to_upsert)} students.")
            st.rerun()

    with col_info:
        st.caption(
            "Model securely deserialized from `models/risk_model_v1.skops` using explicit type allowlisting (zero pickle execution)."
        )

    st.markdown("---")
    st.markdown("### Individual Student Explainability & What-If Recovery Simulator")

    student_labels = [
        f"{r['institutional_id']} — {r['full_name']} ({r['risk_tier']} Risk)"
        for _, r in feat_df.sort_values("risk_probability", ascending=False).iterrows()
    ]
    selected_label = st.selectbox("Select Student to Inspect", student_labels)
    sel_roll = selected_label.split(" — ")[0]
    row = feat_df[feat_df["institutional_id"] == sel_roll].iloc[0].to_dict()

    c_left, c_right = st.columns([1.15, 1.35])
    with c_left:
        st.markdown("#### Simulate Academic Recovery")
        sim_att = st.slider(
            "Projected Overall Attendance (%)",
            30.0,
            100.0,
            float(row.get("overall_attendance_pct") or 70.0),
            0.5,
        )
        sim_min_att = st.slider(
            "Lowest Subject Attendance (%)",
            20.0,
            100.0,
            float(row.get("min_subject_attendance_pct") or 60.0),
            0.5,
        )
        sim_marks = st.slider(
            "Projected Internal Marks Average (%)",
            10.0,
            100.0,
            float(row.get("overall_marks_avg_pct") or 50.0),
            0.5,
        )
        sim_trend = st.slider(
            "Recent Attendance Trend Delta (%)",
            -35.0,
            35.0,
            float(row.get("attendance_trend_delta") or 0.0),
            1.0,
        )

        sim_row = dict(row)
        sim_row["overall_attendance_pct"] = sim_att
        sim_row["min_subject_attendance_pct"] = sim_min_att
        sim_row["overall_marks_avg_pct"] = sim_marks
        sim_row["attendance_trend_delta"] = sim_trend

        prob, tier, drivers = score_and_explain(pipe, sim_row)

    with c_right:
        gauge_color = PALETTE["coral"] if tier == "High" else PALETTE["amber"] if tier == "Medium" else PALETTE["cyan"]
        gauge = go.Figure(
            go.Indicator(
                mode="gauge+number",
                value=round(prob * 100, 1),
                number={"suffix": "%", "font": {"size": 40, "family": "JetBrains Mono"}},
                title={"text": f"Predicted At-Risk Probability ({tier} Tier)", "font": {"size": 15}},
                gauge={
                    "axis": {"range": [0, 100], "tickcolor": "#94A3B8"},
                    "bar": {"color": gauge_color},
                    "bgcolor": "rgba(15,23,42,0.7)",
                    "steps": [
                        {"range": [0, 35], "color": "rgba(0,245,212,0.14)"},
                        {"range": [35, 65], "color": "rgba(245,158,11,0.16)"},
                        {"range": [65, 100], "color": "rgba(244,63,94,0.18)"},
                    ],
                },
            )
        )
        st.plotly_chart(style_plotly_dark(gauge, height=270), width="stretch")

        st.markdown(f"**Standing:** {risk_pill_html(tier)}", unsafe_allow_html=True)
        st.markdown("**Top Contributing Factors (Log-Odds Attribution):**")
        for d in drivers:
            icon = "🔴" if d["contribution"] > 0 else "🟢"
            st.markdown(
                f"{icon} **{d['label']}** (`{d['value']}`) → `{d['contribution']:+.2f}` ({d['direction']})"
            )


render()