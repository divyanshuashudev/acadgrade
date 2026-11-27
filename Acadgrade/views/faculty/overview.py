import pandas as pd
import plotly.express as px
import streamlit as st
from services.supabase_client import fetch_overall_summary, require_role
from ui.theme import PALETTE, render_hero, render_kpi_card, style_plotly_dark


def render():
    auth = require_role(["faculty", "admin"])
    render_hero(
        f"FACULTY COMMAND CENTER • {auth['profile']['full_name'].upper()}",
        "Cohort Attendance & Performance Pulse",
        "Real-time KPIs hydrated from RLS-protected PostgreSQL views. Adjust sliders below to simulate intervention thresholds.",
    )

    df = fetch_overall_summary()
    if df.empty:
        st.info("No student records found yet. Run the synthetic data seeder or upload a CSV/Excel file.")
        return

    # Interactive Filters + What-If Thresholds
    f1, f2, f3, f4 = st.columns([1.2, 1, 1.1, 1.1])
    depts = ["All Departments"] + sorted(df["department"].dropna().unique().tolist())
    sel_dept = f1.selectbox("Department", depts)
    tiers = ["All Risk Tiers", "High", "Medium", "Low"]
    sel_tier = f2.selectbox("ML Risk Tier", tiers)
    att_cutoff = f3.slider("Attendance Flag Cutoff (%)", 50, 90, 75, 1)
    pass_cutoff = f4.slider("Pass Mark Cutoff (%)", 25, 65, 40, 1)

    filtered = df.copy()
    if sel_dept != "All Departments":
        filtered = filtered[filtered["department"] == sel_dept]
    if sel_tier != "All Risk Tiers":
        filtered = filtered[filtered["risk_tier"] == sel_tier]

    filtered["sim_low_att"] = filtered["overall_attendance_pct"] < att_cutoff
    filtered["sim_low_marks"] = filtered["overall_marks_avg_pct"] < pass_cutoff
    filtered["needs_attention"] = filtered["sim_low_att"] | filtered["sim_low_marks"] | (filtered["risk_tier"] == "High")

    # KPI Bento Row
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Active Students", f"{len(filtered)}", f"{sel_dept}", PALETTE["cyan"])
    with k2:
        avg_att = filtered["overall_attendance_pct"].mean() if len(filtered) else 0
        below_att = int(filtered["sim_low_att"].sum())
        render_kpi_card("Cohort Attendance", f"{avg_att:.1f}%", f"{below_att} below {att_cutoff}% cutoff", PALETTE["blue"])
    with k3:
        avg_mk = filtered["overall_marks_avg_pct"].mean() if len(filtered) else 0
        below_mk = int(filtered["sim_low_marks"].sum())
        render_kpi_card("Average Marks", f"{avg_mk:.1f}%", f"{below_mk} below {pass_cutoff}% pass", PALETTE["violet"])
    with k4:
        high_cnt = int((filtered["risk_tier"] == "High").sum())
        render_kpi_card("High ML Risk", f"{high_cnt}", "Priority intervention roster", PALETTE["coral"])

    st.markdown("<br>", unsafe_allow_html=True)

    # Quadrant Scatter + Risk Tier Donut
    c1, c2 = st.columns([1.85, 1])
    with c1:
        fig = px.scatter(
            filtered,
            x="overall_attendance_pct",
            y="overall_marks_avg_pct",
            color="risk_tier",
            size="enrolled_subjects",
            hover_name="full_name",
            hover_data={"institutional_id": True, "department": True, "risk_probability": ":.2%"},
            color_discrete_map={"High": PALETTE["coral"], "Medium": PALETTE["amber"], "Low": PALETTE["cyan"]},
            title="Attendance vs. Marks Risk Matrix",
            labels={"overall_attendance_pct": "Overall Attendance (%)", "overall_marks_avg_pct": "Average Internal Marks (%)"},
        )
        fig.add_vline(x=att_cutoff, line_dash="dash", line_color=PALETTE["coral"], annotation_text=f"{att_cutoff}% Att")
        fig.add_hline(y=pass_cutoff, line_dash="dash", line_color=PALETTE["amber"], annotation_text=f"{pass_cutoff}% Pass")
        st.plotly_chart(style_plotly_dark(fig, height=420), width="stretch")

    with c2:
        tier_counts = filtered["risk_tier"].value_counts().reindex(["High", "Medium", "Low"], fill_value=0).reset_index()
        tier_counts.columns = ["Risk Tier", "Students"]
        pie = px.pie(
            tier_counts,
            names="Risk Tier",
            values="Students",
            hole=0.62,
            color="Risk Tier",
            color_discrete_map={"High": PALETTE["coral"], "Medium": PALETTE["amber"], "Low": PALETTE["cyan"]},
            title="Risk Distribution",
        )
        pie.update_traces(textinfo="percent+label", textfont_size=12)
        st.plotly_chart(style_plotly_dark(pie, height=420), width="stretch")

    # Flagged Students Action Roster
    st.markdown("### Students Requiring Immediate Attention")
    flagged = filtered[filtered["needs_attention"]].sort_values(
        by=["risk_probability", "overall_attendance_pct"], ascending=[False, True]
    )
    display_cols = [
        "institutional_id",
        "full_name",
        "department",
        "overall_attendance_pct",
        "overall_marks_avg_pct",
        "low_attendance_subjects",
        "below_pass_subjects",
        "risk_probability",
        "risk_tier",
    ]
    st.dataframe(
        flagged[display_cols],
        width="stretch",
        hide_index=True,
        column_config={
            "institutional_id": "Roll No",
            "full_name": "Student Name",
            "department": "Department",
            "overall_attendance_pct": st.column_config.ProgressColumn("Attendance %", min_value=0, max_value=100, format="%.1f%%"),
            "overall_marks_avg_pct": st.column_config.ProgressColumn("Marks %", min_value=0, max_value=100, format="%.1f%%"),
            "risk_probability": st.column_config.NumberColumn("ML Risk Prob", format="%.2f"),
            "risk_tier": "ML Tier",
        },
    )


render()