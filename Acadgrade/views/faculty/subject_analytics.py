import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from services.supabase_client import fetch_subject_summary, require_role
from ui.theme import PALETTE, render_hero, render_kpi_card, style_plotly_dark


def render():
    require_role(["faculty", "admin"])
    render_hero(
        "SUBJECT-WISE DEEP DIVE",
        "Course Attendance & Internal Marks Breakdown",
        "Compare subject performance across departments and drill into individual student standing per course.",
    )

    df = fetch_subject_summary()
    if df.empty:
        st.info("No subject enrollment records available.")
        return

    # Aggregate by subject
    subj_agg = (
        df.groupby(["subject_code", "subject_name", "min_attendance_pct", "pass_mark_pct"], as_index=False)
        .agg(
            students=("student_id", "nunique"),
            avg_att=("attendance_pct", "mean"),
            avg_marks=("avg_marks_pct", "mean"),
            flagged_att=("flag_low_attendance", "sum"),
            flagged_marks=("flag_below_pass", "sum"),
        )
        .sort_values("avg_att")
    )

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=subj_agg["subject_code"],
            y=subj_agg["avg_att"].round(1),
            name="Avg Attendance %",
            marker_color=PALETTE["cyan"],
            text=subj_agg["avg_att"].round(1).astype(str) + "%",
            textposition="outside",
        )
    )
    fig.add_trace(
        go.Bar(
            x=subj_agg["subject_code"],
            y=subj_agg["avg_marks"].round(1),
            name="Avg Internal Marks %",
            marker_color=PALETTE["violet"],
            text=subj_agg["avg_marks"].round(1).astype(str) + "%",
            textposition="outside",
        )
    )
    fig.add_hline(y=75, line_dash="dash", line_color=PALETTE["coral"], annotation_text="75% Attendance Policy")
    fig.update_layout(barmode="group", title="Subject-Wise Average Attendance vs. Marks", yaxis_range=[0, 112])
    st.plotly_chart(style_plotly_dark(fig, height=400), width="stretch")

    st.markdown("### Inspect Single Subject Roster")
    options = [f"{r['subject_code']} — {r['subject_name']}" for _, r in subj_agg.iterrows()]
    chosen = st.selectbox("Select Subject", options)
    chosen_code = chosen.split(" — ")[0]

    sub_df = df[df["subject_code"] == chosen_code].sort_values("attendance_pct")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Enrolled", str(len(sub_df)), chosen_code, PALETTE["cyan"])
    with c2:
        render_kpi_card("Avg Attendance", f"{sub_df['attendance_pct'].mean():.1f}%", "Policy floor: 75%", PALETTE["blue"])
    with c3:
        render_kpi_card("Below 75% Att", str(int(sub_df["flag_low_attendance"].sum())), "Attendance alerts", PALETTE["coral"])
    with c4:
        render_kpi_card("Below Pass Mark", str(int(sub_df["flag_below_pass"].sum())), "Academic alerts", PALETTE["amber"])

    st.markdown("<br>", unsafe_allow_html=True)
    hist = px.histogram(
        sub_df,
        x="avg_marks_pct",
        nbins=15,
        color="flag_low_attendance",
        color_discrete_map={True: PALETTE["coral"], False: PALETTE["cyan"]},
        title=f"{chosen_code} Marks Distribution (Highlighted by <75% Attendance Flag)",
        labels={"avg_marks_pct": "Internal Marks (%)", "flag_low_attendance": "Below 75% Att"},
    )
    st.plotly_chart(style_plotly_dark(hist, height=340), width="stretch")

    st.dataframe(
        sub_df[
            [
                "institutional_id",
                "full_name",
                "total_attended",
                "total_held",
                "attendance_pct",
                "avg_marks_pct",
                "missing_assessments",
                "flag_low_attendance",
                "flag_below_pass",
            ]
        ],
        width="stretch",
        hide_index=True,
    )


render()