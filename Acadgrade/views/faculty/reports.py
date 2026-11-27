import streamlit as st
from reporting.pdf_builder import build_class_pdf, build_student_pdf
from services.supabase_client import fetch_overall_summary, fetch_subject_summary, require_role
from ui.theme import render_hero


def render():
    require_role(["faculty", "admin"])
    render_hero(
        "HEADLESS PDF REPORT FACTORY • FPDF2 + MATPLOTLIB",
        "Download Student & Class Executive Reports",
        "Generate browser-free, print-ready PDF summaries streamed directly from memory.",
    )

    overall_df = fetch_overall_summary()
    subj_df = fetch_subject_summary()
    if overall_df.empty:
        st.info("No data available to generate reports.")
        return

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.markdown("### Class / Department Report")
            depts = ["All Departments"] + sorted(overall_df["department"].dropna().unique().tolist())
            sel_dept = st.selectbox("Cohort Scope", depts)
            scope_df = overall_df if sel_dept == "All Departments" else overall_df[overall_df["department"] == sel_dept]
            st.caption(f"Includes KPI summary, risk quadrant plot, and top {min(35, len(scope_df))} priority students.")

            if st.button("Generate Class PDF", type="primary", width="stretch"):
                with st.spinner("Rendering high-DPI chart & building PDF..."):
                    pdf_bytes = build_class_pdf(scope_df, scope_label=sel_dept)
                st.download_button(
                    label="Download Class Report PDF",
                    data=pdf_bytes,
                    file_name=f"SW12_Class_Report_{sel_dept.replace(' ', '_')}.pdf",
                    mime="application/pdf",
                    width="stretch",
                )

    with c2:
        with st.container(border=True):
            st.markdown("### Individual Student Report Card")
            labels = [
                f"{r['institutional_id']} — {r['full_name']}"
                for _, r in overall_df.sort_values("institutional_id").iterrows()
            ]
            chosen = st.selectbox("Select Student", labels)
            roll = chosen.split(" — ")[0]
            s_row = overall_df[overall_df["institutional_id"] == roll].iloc[0].to_dict()
            s_subjs = subj_df[subj_df["institutional_id"] == roll]
            st.caption("Includes subject-wise table, 75% attendance reference chart, and ML risk drivers.")

            if st.button("Generate Student PDF", type="primary", width="stretch"):
                with st.spinner("Building student report card..."):
                    pdf_bytes = build_student_pdf(s_row, s_subjs)
                st.download_button(
                    label=f"Download {roll} Report Card PDF",
                    data=pdf_bytes,
                    file_name=f"SW12_Report_{roll}.pdf",
                    mime="application/pdf",
                    width="stretch",
                )


render()