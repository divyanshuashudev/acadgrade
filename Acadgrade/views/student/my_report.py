import streamlit as st
from reporting.pdf_builder import build_student_pdf
from services.supabase_client import fetch_overall_summary, fetch_subject_summary, require_role
from ui.theme import render_hero


def render():
    auth = require_role(["student"])
    render_hero(
        "PERSONAL ACADEMIC REPORT",
        "Download Your Official Performance PDF",
        "Export a print-ready summary of your attendance percentages, internal marks, and AI risk indicators.",
    )

    overall_df = fetch_overall_summary()
    subj_df = fetch_subject_summary()
    if overall_df.empty:
        st.info("No records available for export yet.")
        return

    student_row = overall_df.iloc[0].to_dict()
    roll = auth["profile"]["institutional_id"]

    with st.container(border=True):
        st.markdown(f"### Report Ready for `{roll}` — {student_row['full_name']}")
        st.write(
            f"Overall Attendance: **{student_row['overall_attendance_pct']:.1f}%**  •  "
            f"Average Marks: **{student_row['overall_marks_avg_pct']:.1f}%**  •  "
            f"ML Risk Tier: **{student_row['risk_tier']}**"
        )
        pdf_bytes = build_student_pdf(student_row, subj_df)
        st.download_button(
            "Download My Academic Report (PDF)",
            data=pdf_bytes,
            file_name=f"SW12_My_Report_{roll}.pdf",
            mime="application/pdf",
            type="primary",
        )


render()