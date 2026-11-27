import pandas as pd
import plotly.express as px
import streamlit as st
from services.supabase_client import fetch_attendance_history, fetch_marks_history, fetch_subject_summary, require_role
from ui.theme import PALETTE, render_hero, style_plotly_dark


def render():
    require_role(["student"])
    render_hero(
        "MY COURSES & TRENDS",
        "Detailed Subject Attendance & Assessment Marks",
        "Track weekly attendance momentum and internal assessment scores for every enrolled subject.",
    )

    subj_df = fetch_subject_summary()
    att_df = fetch_attendance_history()
    mk_df = fetch_marks_history()

    if subj_df.empty:
        st.info("No enrolled subjects found.")
        return

    st.dataframe(
        subj_df[
            [
                "subject_code",
                "subject_name",
                "total_attended",
                "total_held",
                "attendance_pct",
                "avg_marks_pct",
                "flag_low_attendance",
                "flag_below_pass",
            ]
        ],
        width="stretch",
        hide_index=True,
    )

    if not att_df.empty:
        a = att_df.merge(subj_df[["subject_id", "subject_code"]], on="subject_id", how="left")
        a["pct"] = (100.0 * a["classes_attended"] / a["classes_held"].replace(0, pd.NA)).round(1)
        a = a.sort_values("period_date")
        line = px.line(
            a,
            x="period_date",
            y="pct",
            color="subject_code",
            markers=True,
            title="Weekly Attendance Trajectory",
            labels={"period_date": "Week", "pct": "Attendance (%)"},
        )
        line.add_hline(y=75, line_dash="dash", line_color=PALETTE["coral"])
        st.plotly_chart(style_plotly_dark(line, height=360), width="stretch")

    if not mk_df.empty:
        m = mk_df.merge(subj_df[["subject_id", "subject_code"]], on="subject_id", how="left")
        st.markdown("### Internal Assessment Breakdown")
        st.dataframe(
            m[["subject_code", "assessment_type", "marks_obtained", "max_marks"]],
            width="stretch",
            hide_index=True,
        )


render()