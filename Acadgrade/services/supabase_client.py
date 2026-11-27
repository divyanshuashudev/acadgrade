import time
from typing import Any, Dict, List, Optional
import httpx
import jwt
import pandas as pd
import streamlit as st
from supabase import Client, create_client
from supabase import ClientOptions


def _build_fresh_client() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_PUBLISHABLE_KEY"]
    options = ClientOptions(auto_refresh_token=False, persist_session=False)
    return create_client(url, key, options=options)


def _decode_jwt_role(access_token: str) -> str:
    # Signature is already verified by Supabase Auth/PostgREST on every API call.
    payload = jwt.decode(access_token, options={"verify_signature": False})
    return str(payload.get("user_role") or "student")


def sign_in_user(email: str, password: str) -> Dict[str, Any]:
    client = _build_fresh_client()
    res = client.auth.sign_in_with_password({"email": email, "password": password})
    session = res.session
    user = res.user
    if not session or not user:
        raise ValueError("Invalid login credentials.")

    role = _decode_jwt_role(session.access_token)
    client.postgrest.auth(session.access_token)

    prof_res = (
        client.table("profiles")
        .select("id, institutional_id, full_name, email, department, semester")
        .eq("id", user.id)
        .maybe_single()
        .execute()
    )
    profile = prof_res.data or {
        "id": user.id,
        "institutional_id": "UNASSIGNED",
        "full_name": email.split("@")[0].title(),
        "email": email,
        "department": "Computer Science",
        "semester": 5,
    }

    st.session_state["auth"] = {
        "user_id": user.id,
        "email": user.email,
        "role": role,
        "profile": profile,
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
        "expires_at": session.expires_at or (int(time.time()) + 3500),
    }
    st.session_state["sb_client"] = client
    return st.session_state["auth"]


def sign_out_user() -> None:
    st.session_state.pop("auth", None)
    st.session_state.pop("sb_client", None)
    st.cache_data.clear()


def _refresh_tokens_direct(refresh_token: str) -> Dict[str, Any]:
    url = f"{st.secrets['SUPABASE_URL']}/auth/v1/token?grant_type=refresh_token"
    headers = {
        "apikey": st.secrets["SUPABASE_PUBLISHABLE_KEY"],
        "Content-Type": "application/json",
    }
    resp = httpx.post(url, headers=headers, json={"refresh_token": refresh_token}, timeout=15.0)
    resp.raise_for_status()
    return resp.json()


def get_supabase_client() -> Client:
    auth = st.session_state.get("auth")
    if not auth:
        raise PermissionError("User is not authenticated.")

    # Proactively refresh if token expires within 120 seconds
    if time.time() >= float(auth["expires_at"]) - 120:
        try:
            refreshed = _refresh_tokens_direct(auth["refresh_token"])
            auth["access_token"] = refreshed["access_token"]
            auth["refresh_token"] = refreshed["refresh_token"]
            auth["expires_at"] = refreshed.get("expires_at", int(time.time()) + 3500)
            auth["role"] = _decode_jwt_role(auth["access_token"])
            st.session_state["auth"] = auth
        except Exception:
            sign_out_user()
            st.rerun()

    client: Optional[Client] = st.session_state.get("sb_client")
    if client is None:
        client = _build_fresh_client()
        st.session_state["sb_client"] = client

    client.postgrest.auth(auth["access_token"])
    return client


def require_role(allowed_roles: List[str]) -> Dict[str, Any]:
    auth = st.session_state.get("auth")
    if not auth or auth.get("role") not in allowed_roles:
        st.error("Access denied. You do not have permission to view this page.")
        st.stop()
    return auth


@st.cache_data(ttl=90, max_entries=60, show_spinner=False)
def _cached_table_fetch(user_id: str, role: str, table_name: str, order_col: Optional[str] = None) -> pd.DataFrame:
    client = get_supabase_client()
    query = client.table(table_name).select("*")
    if order_col:
        query = query.order(order_col, desc=True)
    res = query.execute()
    return pd.DataFrame(res.data or [])


def fetch_overall_summary() -> pd.DataFrame:
    auth = st.session_state["auth"]
    return _cached_table_fetch(auth["user_id"], auth["role"], "v_student_overall_summary")


def fetch_subject_summary() -> pd.DataFrame:
    auth = st.session_state["auth"]
    return _cached_table_fetch(auth["user_id"], auth["role"], "v_student_subject_summary")


def fetch_attendance_history() -> pd.DataFrame:
    auth = st.session_state["auth"]
    return _cached_table_fetch(auth["user_id"], auth["role"], "attendance_records")


def fetch_marks_history() -> pd.DataFrame:
    auth = st.session_state["auth"]
    return _cached_table_fetch(auth["user_id"], auth["role"], "assessment_marks")


def fetch_subjects() -> pd.DataFrame:
    auth = st.session_state["auth"]
    return _cached_table_fetch(auth["user_id"], auth["role"], "subjects")


def fetch_ingestion_logs() -> pd.DataFrame:
    auth = st.session_state["auth"]
    return _cached_table_fetch(auth["user_id"], auth["role"], "ingestion_logs", order_col="created_at")