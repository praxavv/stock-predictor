"""
app/components/components.py
Shared UI components: sidebar, account management, metric cards, etc.
"""

import logging
from typing import Dict
import streamlit as st
from core.config import MARKET_SEGMENTS
import core.database as db

logger = logging.getLogger(__name__)


def _save_market_selection() -> None:
    st.session_state.market = st.session_state["_market_widget"]


def _save_ticker_selection() -> None:
    st.session_state.ticker = st.session_state["_ticker_widget"]


def _reset_session() -> None:
    st.session_state.user = None
    st.session_state.auth_email = None
    st.session_state.profile_mapping_error = None
    st.session_state.paper_balance = 1_000_000.0
    st.session_state.paper_holdings = {}
    st.session_state.paper_history = []


def _load_user_into_session(username: str) -> bool:
    data = db.get_user_data(username)
    if not data:
        return False
    st.session_state.user = username
    st.session_state.paper_balance = data["balance"]
    st.session_state.paper_holdings = data["holdings"]
    st.session_state.paper_history = data["history"]
    return True


def _oidc_is_configured() -> bool:
    auth_config = st.secrets.get("auth", {})
    required_keys = (
        "redirect_uri",
        "cookie_secret",
        "client_id",
        "client_secret",
        "server_metadata_url",
    )
    return all(auth_config.get(key) for key in required_keys)


def _google_login_button(label: str) -> None:
    if _oidc_is_configured():
        st.button(label, width="stretch", type="primary", on_click=st.login)
    else:
        st.error("Google sign-in is not configured. See the OIDC setup instructions.")


@st.dialog("🔐 Account Management")
def account_management_dialog():
    st.write("Sign in with the Google account linked to your existing profile.")
    _google_login_button("Continue with Google")


def render_account_section():
    st.query_params.pop("auth", None)

    if not getattr(st.user, "is_logged_in", False):
        if "user" not in st.session_state or st.session_state.user is not None:
            _reset_session()
        _google_login_button("🔐 Sign in with Google")
        return

    email = st.user.get("email")
    if not email or st.user.get("email_verified") is not True:
        _reset_session()
        st.error("Google did not provide a verified email address.")
        st.button("Sign out", width="stretch", on_click=st.logout)
        return

    if st.session_state.get("auth_email") == email:
        username = st.session_state.get("user")
        mapping_error = st.session_state.get("profile_mapping_error")
    else:
        try:
            username = db.get_username_by_email(email)
            mapping_error = None
            st.session_state.profile_mapping_error = None
        except db.AmbiguousProfileEmailError:
            logger.error("Multiple Supabase profiles match the verified Google email")
            _reset_session()
            st.session_state.auth_email = email
            st.session_state.profile_mapping_error = "ambiguous"
            mapping_error = "ambiguous"
        except Exception:
            logger.exception("Google account lookup in Supabase failed")
            _reset_session()
            st.error("Could not verify your account against Supabase. Check the app logs.")
            st.button("Sign out", width="stretch", on_click=st.logout)
            return

    if mapping_error == "ambiguous":
        st.error(
            "Multiple Supabase profiles match this Google email. "
            "An administrator must resolve the duplicate profiles before sign-in."
        )
        st.button("Sign out", width="stretch", on_click=st.logout)
        return

    if not username:
        _reset_session()
        st.session_state.auth_email = email
        st.error("No existing profile matches this Google email.")
        st.button("Sign out", width="stretch", on_click=st.logout)
        return

    if st.session_state.get("user") != username and not _load_user_into_session(username):
        _reset_session()
        st.error("Could not load your profile from Supabase.")
        st.button("Sign out", width="stretch", on_click=st.logout)
        return

    st.session_state.auth_email = email
    st.success(f"Logged in: **{username}**")
    st.button("Logout", width="stretch", on_click=st.logout)


def render_metric_cards(metrics: Dict, symbol: str = "$"):
    """Render professional KPI cards."""
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Latest Price", f"{symbol}{metrics['price']:,.2f}")

    with col2:
        color = "normal" if metrics["change"] >= 0 else "inverse"
        st.metric(
            "Day Change",
            f"{metrics['change'] * 100:.2f}%",
            delta=f"{metrics['change'] * 100:.2f}%",
            delta_color=color,
        )

    with col3:
        st.metric("RSI (14)", f"{metrics['rsi']:.1f}")

    with col4:
        st.metric(
            "MA20 Status",
            "Above" if metrics["price"] > metrics["ma20"] else "Below",
        )


def render_sidebar():
    """Consistent sidebar with branding and ticker selection."""

    # Keep URL state refresh-safe while the entrypoint keeps these widgets stable
    # across page navigation.
    if "market" not in st.session_state:
        requested_market = st.query_params.get("market", "USA")
        st.session_state.market = (
            requested_market if requested_market in MARKET_SEGMENTS else "USA"
        )

    if "ticker" not in st.session_state:
        st.session_state.ticker = st.query_params.get("ticker", "AAPL")

    st.session_state["_market_widget"] = st.session_state.market
    st.session_state["_ticker_widget"] = st.session_state.ticker

    with st.sidebar:
        render_account_section()

        market_options = list(MARKET_SEGMENTS.keys())

        market = st.selectbox(
            "Market Segment",
            market_options,
            key="_market_widget",
            on_change=_save_market_selection,
        )

        tickers = [
            t
            for sector in MARKET_SEGMENTS[market].values()
            for t in sector
        ]

        # Reset ticker if current one doesn't exist in chosen market
        if st.session_state.ticker not in tickers:
            st.session_state.ticker = tickers[0]
            st.session_state["_ticker_widget"] = tickers[0]

        ticker = st.selectbox(
            "Select Ticker",
            tickers,
            key="_ticker_widget",
            on_change=_save_ticker_selection,
        )

        st.session_state.market = market
        st.session_state.ticker = ticker

        # Restore query parameters cleared by Streamlit during page navigation.
        st.query_params["market"] = market
        st.query_params["ticker"] = ticker

        st.info(
            "Pranav's Analysis Lab uses real-time market data "
            "to generate analytical insights and trading signals."
        )

    return ticker, market


def render_backtest_report(metrics: Dict):
    """Formatted report for strategy backtesting."""
    st.subheader("Performance Analytics")

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Return", f"{metrics['Total Return'] * 100:.2f}%")
    col2.metric("Sharpe Ratio", f"{metrics['Sharpe Ratio']:.2f}")
    col3.metric("Win Rate", f"{metrics['Win Rate'] * 100:.2f}%")

    col4, col5, col6 = st.columns(3)
    col4.metric("Benchmark Return", f"{metrics['Benchmark Return'] * 100:.2f}%")
    col5.metric("Max Drawdown", f"{metrics['Max Drawdown'] * 100:.2f}%")
    col6.metric("Annualized Vol", f"{metrics['Volatility'] * 100:.2f}%")