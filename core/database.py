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
  - auth_tokens (token, username)
─────────────────────────────────────────────────────────────────────────────
"""

import hashlib
import bcrypt
import streamlit as st
from supabase import create_client, Client


@st.cache_resource(show_spinner=False)
def _get_client() -> Client:
    """Return a cached Supabase client. Reads credentials from st.secrets."""
    url: str = st.secrets["supabase"]["url"]
    key: str = st.secrets["supabase"]["key"]
    return create_client(url, key)


def init_db() -> None:
    """No-op. Tables are managed in Supabase."""
    pass


def _hash_password(password: str) -> str:
    """Hash a plain-text password with bcrypt. Returns a str-encoded hash."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def _verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a bcrypt or legacy SHA-256 hash."""
    if stored_hash.startswith(("$2b$", "$2a$", "$2y$")):
        try:
            return bcrypt.checkpw(password.encode(), stored_hash.encode())
        except Exception:
            return False
    return hashlib.sha256(password.encode()).hexdigest() == stored_hash


def _upgrade_to_bcrypt(username: str, password: str, stored_hash: str) -> None:
    """Silently re-hash a legacy SHA-256 password to bcrypt on successful login."""
    if stored_hash.startswith(("$2b$", "$2a$", "$2y$")):
        return

    new_hash = _hash_password(password)
    try:
        _get_client().table("users") \
            .update({"password": new_hash}) \
            .eq("username", username) \
            .execute()
    except Exception as exc:
        st.warning(f"Password upgrade deferred: {exc}", icon="⚠️")


def create_user(username: str, email: str, password: str) -> bool:
    """Register a new user in Supabase."""
    client = _get_client()
    try:
        existing = (
            client.table("users")
            .select("username")
            .eq("username", username)
            .execute()
        )
        if existing.data:
            return False

        client.table("users").insert({
            "username": username,
            "email":    email,
            "password": _hash_password(password),
            "balance":  1000000.0,
        }).execute()

        client.table("portfolios").insert({
            "username": username,
            "holdings": {},
            "history":  [],
        }).execute()

        return True

    except Exception as exc:
        st.error(f"Signup database error: {type(exc).__name__}: {exc}")
        return False


def authenticate_user(username: str, password: str) -> bool:
    """Verify credentials and upgrade legacy hashes to bcrypt."""
    client = _get_client()
    try:
        result = (
            client.table("users")
            .select("password")
            .eq("username", username)
            .execute()
        )
        if not result.data:
            return False

        stored_hash: str = result.data[0]["password"]

        if _verify_password(password, stored_hash):
            _upgrade_to_bcrypt(username, password, stored_hash)
            return True

        return False

    except Exception:
        return False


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

        port     = port_res.data[0]
        holdings = port["holdings"] if isinstance(port["holdings"], dict) else {}
        history  = port["history"]  if isinstance(port["history"],  list) else []

        return {"balance": balance, "holdings": holdings, "history": history}

    except Exception:
        return None


def save_user_data(
    username: str,
    balance:  float,
    holdings: dict,
    history:  list,
) -> None:
    """Persist rounded balance, holdings, and trade history for a user."""
    client = _get_client()
    clean_balance = round(float(balance), 2)
    try:
        client.table("users") \
            .update({"balance": clean_balance}) \
            .eq("username", username) \
            .execute()

        client.table("portfolios") \
            .update({"holdings": holdings, "history": history}) \
            .eq("username", username) \
            .execute()

    except Exception:
        pass


def save_auth_token(username: str, token: str) -> None:
    """Store a session token for a logged-in user."""
    client = _get_client()
    try:
        client.table("auth_tokens").insert({
            "token": token,
            "username": username,
        }).execute()
    except Exception:
        pass


def get_user_by_token(token: str) -> str | None:
    """Look up the username associated with a session token."""
    if not token:
        return None
    client = _get_client()
    try:
        res = (
            client.table("auth_tokens")
            .select("username")
            .eq("token", token)
            .execute()
        )
        if res.data:
            return res.data[0]["username"]
        return None
    except Exception:
        return None


def delete_auth_token(token: str) -> None:
    """Delete a session token on logout."""
    if not token:
        return
    client = _get_client()
    try:
        client.table("auth_tokens") \
            .delete() \
            .eq("token", token) \
            .execute()
    except Exception:
        pass


init_db()