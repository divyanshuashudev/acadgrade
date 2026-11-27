import streamlit as st
from services.supabase_client import sign_out_user
from ui.theme import inject_cinematic_css

st.set_page_config(
    page_title="SW-12 | Student Attendance & Performance Insights",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_cinematic_css()


def logout_action():
    sign_out_user()
    st.rerun()


auth = st.session_state.get("auth")

if not auth:
    login_page = st.Page("views/auth_login.py", title="Sign In", icon=":material/login:", url_path="login", default=True)
    pg = st.navigation([login_page], position="hidden")
    pg.run()
else:
    role = auth["role"]
    profile = auth["profile"]

    with st.sidebar:
        st.markdown(
            f"""
            <div style="padding:12px 14px; border-radius:14px; background:rgba(0,245,212,0.08); border:1px solid rgba(0,245,212,0.22); margin-bottom:14px;">
                <div style="font-size:11px; letter-spacing:0.1em; color:#00F5D4; font-weight:700; text-transform:uppercase;">{role} workspace</div>
                <div style="font-size:15px; font-weight:700; color:#F8FAFC; margin-top:2px;">{profile['full_name']}</div>
                <div style="font-size:12px; color:#94A3B8;">ID: {profile['institutional_id']} • {profile['department']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    logout_page = st.Page(logout_action, title="Sign Out", icon=":material/logout:", url_path="logout")

    if role in ("faculty", "admin"):
        pages = {
            "Analytics": [
                st.Page("views/faculty/overview.py", title="Cohort Overview", icon=":material/monitoring:", url_path="faculty-overview", default=True),
                st.Page("views/faculty/subject_analytics.py", title="Subject Analytics", icon=":material/bar_chart:", url_path="faculty-subjects"),
                st.Page("views/faculty/at_risk_ml.py", title="At-Risk ML Studio", icon=":material/psychology:", url_path="faculty-ml"),
            ],
            "Operations": [
                st.Page("views/faculty/upload_sync.py", title="Upload & Sheets Sync", icon=":material/cloud_sync:", url_path="faculty-sync"),
                st.Page("views/faculty/reports.py", title="PDF Report Center", icon=":material/picture_as_pdf:", url_path="faculty-reports"),
            ],
            "Account": [logout_page],
        }
    else:
        pages = {
            "My Academics": [
                st.Page("views/student/my_dashboard.py", title="My Dashboard", icon=":material/dashboard:", url_path="student-dashboard", default=True),
                st.Page("views/student/my_subjects.py", title="Subjects & Trends", icon=":material/menu_book:", url_path="student-subjects"),
                st.Page("views/student/my_report.py", title="Download PDF Report", icon=":material/download:", url_path="student-report"),
            ],
            "Account": [logout_page],
        }

    pg = st.navigation(pages)
    pg.run()