import streamlit as st
from services.supabase_client import sign_in_user
from ui.theme import render_hero


def render():
    col_l, col_c, col_r = st.columns([1.1, 1.8, 1.1])
    with col_c:
        render_hero(
            "SW-12 ACADEMIC INTELLIGENCE • SUPABASE RBAC",
            "Student Attendance & Performance Insights",
            "Sign in with your institutional credentials. Faculty and Student workspaces load dynamically from verified JWT claims.",
        )

        with st.container(border=True):
            st.markdown("### Portal Sign In")
            with st.form("login_form", clear_on_submit=False):
                email = st.text_input("Institutional Email", placeholder="faculty@sw12.edu or stu001@sw12.edu")
                password = st.text_input("Password", type="password", placeholder="••••••••")
                submitted = st.form_submit_button("Launch Workspace", type="primary", width="stretch")

            if submitted:
                if not email or not password:
                    st.warning("Enter both email and password.")
                else:
                    with st.spinner("Authenticating via Supabase Auth & verifying JWT role..."):
                        try:
                            sign_in_user(email.strip(), password)
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Authentication failed: {exc}")

        st.caption(
            "Seeded demo credentials (after running `scripts/generate_synthetic_data.py`): "
            "`faculty@sw12.edu` / `Faculty@1234`  •  `stu001@sw12.edu` / `Student@1234`"
        )


render()