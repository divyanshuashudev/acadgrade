from datetime import datetime
from typing import Any, Dict
import pandas as pd
from fpdf import FPDF
from fpdf.fonts import FontFace
from reporting.charts import make_class_quadrant_chart_png, make_student_subject_chart_png


def _safe(text: Any) -> str:
    return str(text if text is not None else "-").encode("latin-1", "replace").decode("latin-1")


class AcademicReportPDF(FPDF):
    def __init__(self, doc_title: str):
        super().__init__()
        self.doc_title = doc_title
        self.set_auto_page_break(auto=True, margin=16)

    def header(self):
        self.set_fill_color(10, 18, 42)
        self.rect(0, 0, 210, 24, style="F")
        self.set_text_color(0, 245, 212)
        self.set_font("Helvetica", "B", 13)
        self.set_xy(12, 6)
        self.cell(0, 6, _safe(self.doc_title), new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(203, 213, 225)
        self.set_font("Helvetica", "", 8.5)
        self.set_x(12)
        self.cell(0, 5, f"SW-12 Student Attendance & Performance Insights | Generated {datetime.now().strftime('%d %b %Y %H:%M')}")
        self.ln(14)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(0, 8, f"Confidential Academic Analytics Report  |  Page {self.page_no()}", align="C")


def build_student_pdf(student_row: Dict[str, Any], subj_df: pd.DataFrame) -> bytes:
    pdf = AcademicReportPDF("Individual Student Academic Performance Report")
    pdf.add_page()

    # Student Header Block
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, _safe(f"{student_row['full_name']}  ({student_row['institutional_id']})"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(
        0,
        6,
        _safe(
            f"Department: {student_row['department']}  |  Semester: {student_row['semester']}  |  Term: {student_row.get('academic_term', '2026-FALL')}"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)

    # KPI Strip
    att_val = f"{student_row.get('overall_attendance_pct', 0):.1f}%"
    mk_val = f"{student_row.get('overall_marks_avg_pct', 0):.1f}%"
    prob = student_row.get("risk_probability")
    prob_txt = f"{float(prob) * 100:.1f}%" if prob is not None and pd.notna(prob) else "N/A"
    tier = str(student_row.get("risk_tier", "Low"))

    kpis = [
        ("Overall Attendance", att_val),
        ("Average Marks", mk_val),
        ("Flagged Subjects", str(int(student_row.get("low_attendance_subjects", 0)) + int(student_row.get("below_pass_subjects", 0)))),
        ("ML Risk Score", f"{tier} ({prob_txt})"),
    ]
    start_y = pdf.get_y()
    box_w = 45
    for idx, (lbl, val) in enumerate(kpis):
        x = 12 + idx * (box_w + 2)
        pdf.set_fill_color(241, 245, 249)
        pdf.set_draw_color(203, 213, 225)
        pdf.rect(x, start_y, box_w, 18, style="DF")
        pdf.set_xy(x + 2, start_y + 2)
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(box_w - 4, 5, lbl)
        pdf.set_xy(x + 2, start_y + 8)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(box_w - 4, 7, _safe(val))
    pdf.set_y(start_y + 23)

    # Subject Breakdown Table
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 7, "Subject-Wise Breakdown", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 9)
    heading_style = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=(15, 23, 42))
    with pdf.table(
        headings_style=heading_style,
        col_widths=(22, 56, 26, 26, 26, 30),
        line_height=6,
        text_align=("LEFT", "LEFT", "CENTER", "CENTER", "CENTER", "CENTER"),
    ) as table:
        hdr = table.row()
        for col_name in ["Code", "Subject", "Attended", "Att %", "Marks %", "Status"]:
            hdr.cell(col_name)

        for _, r in subj_df.iterrows():
            row = table.row()
            flags = []
            if r.get("flag_low_attendance"):
                flags.append("Low Att")
            if r.get("flag_below_pass"):
                flags.append("Low Marks")
            status = ", ".join(flags) if flags else "On Track"

            row.cell(_safe(r["subject_code"]))
            row.cell(_safe(r["subject_name"]))
            row.cell(f"{int(r['total_attended'])}/{int(r['total_held'])}")
            row.cell(f"{r['attendance_pct']:.1f}%" if pd.notna(r["attendance_pct"]) else "-")
            row.cell(f"{r['avg_marks_pct']:.1f}%" if pd.notna(r["avg_marks_pct"]) else "-")
            row.cell(status)

    pdf.ln(5)

    # Embedded Matplotlib Chart
    if not subj_df.empty:
        chart_buf = make_student_subject_chart_png(subj_df)
        pdf.image(chart_buf, x=14, w=182)
        pdf.ln(4)

    # Top ML Risk Drivers
    factors = student_row.get("top_factors") or []
    if isinstance(factors, list) and len(factors) > 0:
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(0, 7, "Key Predictive Risk Drivers (Logistic Regression)", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(51, 65, 85)
        for f in factors[:3]:
            line = f"- {f.get('label', f.get('feature'))}: {f.get('value')} ({f.get('direction')}, impact {f.get('contribution'):+.2f})"
            pdf.cell(0, 5.5, _safe(line), new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


def build_class_pdf(overall_df: pd.DataFrame, scope_label: str = "All Departments") -> bytes:
    pdf = AcademicReportPDF(f"Class Cohort Insights & Intervention Report - {scope_label}")
    pdf.add_page()

    total_students = len(overall_df)
    avg_att = overall_df["overall_attendance_pct"].mean() if total_students else 0
    avg_mks = overall_df["overall_marks_avg_pct"].mean() if total_students else 0
    low_att_cnt = int((overall_df["low_attendance_subjects"] > 0).sum()) if total_students else 0
    high_risk_cnt = int((overall_df["risk_tier"] == "High").sum()) if total_students else 0

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 7, f"Executive Cohort Summary ({scope_label})", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(51, 65, 85)
    pdf.cell(
        0,
        6,
        f"Total Students: {total_students}  |  Avg Attendance: {avg_att:.1f}%  |  Avg Marks: {avg_mks:.1f}%  |  <75% Att Flagged: {low_att_cnt}  |  High ML Risk: {high_risk_cnt}",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)

    if not overall_df.empty:
        chart_buf = make_class_quadrant_chart_png(overall_df)
        pdf.image(chart_buf, x=14, w=182)
        pdf.ln(4)

    # Priority Intervention Roster
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 7, "Priority Intervention Roster (Ordered by ML Risk Probability)", new_x="LMARGIN", new_y="NEXT")

    roster = overall_df.sort_values(by=["risk_probability", "overall_attendance_pct"], ascending=[False, True]).head(35)
    pdf.set_font("Helvetica", "", 8.5)
    heading_style = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=(15, 23, 42))
    with pdf.table(
        headings_style=heading_style,
        col_widths=(26, 48, 30, 22, 22, 20, 18),
        line_height=5.5,
        text_align=("LEFT", "LEFT", "LEFT", "CENTER", "CENTER", "CENTER", "CENTER"),
    ) as table:
        hdr = table.row()
        for col_name in ["Roll No", "Student Name", "Dept", "Att %", "Marks %", "Risk %", "Tier"]:
            hdr.cell(col_name)

        for _, r in roster.iterrows():
            row = table.row()
            rp = f"{float(r['risk_probability']) * 100:.0f}%" if pd.notna(r.get("risk_probability")) else "-"
            row.cell(_safe(r["institutional_id"]))
            row.cell(_safe(r["full_name"]))
            row.cell(_safe(r["department"]))
            row.cell(f"{r['overall_attendance_pct']:.1f}%" if pd.notna(r["overall_attendance_pct"]) else "-")
            row.cell(f"{r['overall_marks_avg_pct']:.1f}%" if pd.notna(r["overall_marks_avg_pct"]) else "-")
            row.cell(rp)
            row.cell(_safe(r["risk_tier"]))

    return bytes(pdf.output())