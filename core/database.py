"""
core/database.py
─────────────────────────────────────────────────────────────────────────────
Persistence layer backed by Supabase PostgreSQL.

Required Streamlit secrets (`.streamlit/secrets.toml`):

    [supabase]
    url = "https://<project>.supabase.co"
    key = "<service-role-or-anon-key>"

Required Supabase tables:
  - users (username, email, password, balance)
  - portfolios (username, holdings, history)
─────────────────────────────────────────────────────────────────────────────
"""

import streamlit as st
from supabase import Client, create_client


class AmbiguousProfileEmailError(ValueError):
    """Raised when an email maps to multiple Supabase profiles."""


@st.cache_resource(show_spinner=False)
def _get_client() -> Client:
    """Return a cached Supabase client. Reads credentials from st.secrets."""
    url: str = st.secrets["supabase"]["url"]
    key: str = st.secrets["supabase"]["key"]
    return create_client(url, key)


def get_username_by_email(email: str) -> str | None:
    """Find an existing profile matching a Google-verified email."""
    normalized_email = email.strip()
    if not normalized_email:
        return None

    pattern = (
        normalized_email
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    result = (
        _get_client()
        .table("users")
        .select("username")
        .ilike("email", pattern)
        .limit(2)
        .execute()
    )
    if not result.data:
        return None
    if len(result.data) > 1:
        raise AmbiguousProfileEmailError(
            "Multiple Supabase profiles match the Google email"
        )
    return result.data[0]["username"]


def get_user_data(username: str) -> dict | None:
    """Fetch balance, holdings, and trade history for a user."""
    client = _get_client()
    try:
        user_res = (
            client.table("users")
            .select("balance")
            .eq("username", username)
            .execute()
        )
        if not user_res.data:
            return None

        balance = round(float(user_res.data[0]["balance"]), 2)

        port_res = (
            client.table("portfolios")
            .select("holdings, history")
            .eq("username", username)
            .execute()
        )
        if not port_res.data:
            return {"balance": balance, "holdings": {}, "history": []}

        port = port_res.data[0]
        holdings = port["holdings"] if isinstance(port["holdings"], dict) else {}
        history = port["history"] if isinstance(port["history"], list) else []

        return {"balance": balance, "holdings": holdings, "history": history}

    except Exception:
        return None


def save_user_data(
    username: str,
    balance: float,
    holdings: dict,
    history: list,
) -> None:
    """Persist rounded balance, holdings, and trade history for a user."""
    client = _get_client()
    clean_balance = round(float(balance), 2)
    try:
        client.table("users").update({"balance": clean_balance}).eq("username", username).execute()
        client.table("portfolios").update({"holdings": holdings, "history": history}).eq("username", username).execute()
    except Exception:
        pass
