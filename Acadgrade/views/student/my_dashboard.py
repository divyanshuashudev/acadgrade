import plotly.graph_objects as go
import streamlit as st
from services.supabase_client import fetch_overall_summary, fetch_subject_summary, require_role
from ui.theme import PALETTE, render_hero, render_kpi_card, risk_pill_html, style_plotly_dark


def render():
    auth = require_role(["student"])
    profile = auth["profile"]
    render_hero(
        f"STUDENT PORTAL • ROLL {profile['institutional_id']} • RLS ISOLATED",
        f"Welcome back, {profile['full_name']}",
        f"{profile['department']} • Semester {profile['semester']} • Only your personal records are visible via PostgreSQL Row-Level Security.",
    )

    overall_df = fetch_overall_summary()
    subj_df = fetch_subject_summary()
    if overall_df.empty:
        st.info("Your attendance and internal marks have not been published yet.")
        return

    row = overall_df.iloc[0].to_dict()
    tier = row.get("risk_tier", "Low")
    prob = row.get("risk_probability")
    prob_str = f"{float(prob) * 100:.0f}%" if prob is not None else "N/A"

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        att = float(row.get("overall_attendance_pct") or 0)
        render_kpi_card("My Attendance", f"{att:.1f}%", "Min required: 75%", PALETTE["coral"] if att < 75 else PALETTE["cyan"])
    with k2:
        mks = float(row.get("overall_marks_avg_pct") or 0)
        render_kpi_card("My Internal Avg", f"{mks:.1f}%", "Pass benchmark: 40%", PALETTE["violet"])
    with k3:
        flagged = int(row.get("low_attendance_subjects", 0)) + int(row.get("below_pass_subjects", 0))
        render_kpi_card("Active Alerts", str(flagged), "Subjects needing focus", PALETTE["amber"] if flagged else PALETTE["emerald"])
    with k4:
        render_kpi_card("AI Risk Standing", tier, f"Predicted probability: {prob_str}", PALETTE["coral"] if tier == "High" else PALETTE["cyan"])

    st.markdown("<br>", unsafe_allow_html=True)

    # Subject-wise bar chart
    fig = go.Figure()
    fig.add_trace(go.Bar(x=subj_df["subject_code"], y=subj_df["attendance_pct"], name="Attendance %", marker_color=PALETTE["cyan"]))
    fig.add_trace(go.Bar(x=subj_df["subject_code"], y=subj_df["avg_marks_pct"], name="Marks %", marker_color=PALETTE["violet"]))
    fig.add_hline(y=75, line_dash="dash", line_color=PALETTE["coral"], annotation_text="75% Attendance Floor")
    fig.update_layout(barmode="group", title="My Subject Performance Overview", yaxis_range=[0, 108])
    st.plotly_chart(style_plotly_dark(fig, height=380), width="stretch")

    # Personalized AI Guidance
    factors = row.get("top_factors") or []
    st.markdown(f"### Personalized Risk Insights {risk_pill_html(tier)}", unsafe_allow_html=True)
    if factors:
        for f in factors[:3]:
            icon = "⚠️" if f.get("contribution", 0) > 0 else "✅"
            st.markdown(f"{icon} **{f.get('label')}**: `{f.get('value')}` ({f.get('direction')})")
    else:
        st.success("All metrics look steady. Keep maintaining >75% attendance across subjects.")


render()