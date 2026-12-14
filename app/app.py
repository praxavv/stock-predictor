import streamlit as st
import sys
import os
import json
from datetime import datetime
from urllib.parse import urlparse

import yfinance as yf
import extra_streamlit_components as stx

# Add the project root and app directory to the python path
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(root_dir)
sys.path.append(os.path.join(root_dir, 'app'))

from core.config import MARKET_SEGMENTS

# Page Configuration
st.set_page_config(
    page_title="Financial Market Analysis Lab",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded",
)

from components.components import render_sidebar

# Styling
st.markdown("""
<style>
.block-container { max-width: 1100px; padding-top: 3rem; padding-bottom: 3rem; }
[data-testid="stSidebar"] { background-color: #11141C; }

.hero-title {
    font-size: 2.8rem; font-weight: 700; letter-spacing: -0.02em;
    margin: 0 0 0.4rem 0; color: #F5F7FA;
}
.hero-rule {
    width: 64px; height: 4px; border-radius: 2px;
    background: #00FFA3; margin: 0 0 2rem 0;
}
.about h3 {
    font-size: 1.05rem; font-weight: 600; letter-spacing: 0.06em;
    text-transform: uppercase; color: #00FFA3; margin: 2rem 0 0.6rem 0;
}
.about p { font-size: 1.02rem; line-height: 1.75; color: #C9D1DC; margin: 0 0 0.8rem 0; }
.about a { color: #00FFA3; text-decoration: none; border-bottom: 1px solid rgba(0,255,163,0.4); }

.section-label {
    font-size: 1.05rem; font-weight: 600; letter-spacing: 0.06em;
    text-transform: uppercase; color: #00FFA3; margin: 3rem 0 0.3rem 0;
}
.section-sub { color: #8A94A6; font-size: 0.9rem; margin-bottom: 1.2rem; }

.market-grid {
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px;
    width: 100%; max-width: 560px; aspect-ratio: 1 / 1;
}
.tile {
    border-radius: 6px; display: flex; flex-direction: column;
    align-items: center; justify-content: center; text-align: center;
    padding: 6px; color: #FFFFFF; border: 1px solid rgba(255,255,255,0.06);
}
.tile .name { font-size: 0.78rem; font-weight: 600; line-height: 1.2; }
.tile .region { font-size: 0.62rem; opacity: 0.75; margin-top: 2px; }
.tile .chg { font-size: 1rem; font-weight: 700; margin-top: 6px; }

.stats { display: flex; gap: 12px; margin-top: 1rem; max-width: 560px; }
.stat {
    flex: 1; background: #161A23; border: 1px solid #1E2430;
    border-radius: 10px; padding: 12px 14px;
}
.stat .label { font-size: 0.72rem; color: #8A94A6; text-transform: uppercase; letter-spacing: 0.05em; }
.stat .value { font-size: 1.25rem; font-weight: 700; color: #F5F7FA; margin-top: 2px; }
.caption { color: #6B7587; font-size: 0.78rem; margin-top: 0.9rem; }
</style>
""", unsafe_allow_html=True)


# Global equity benchmarks (4 x 4 grid)
INDICES = [
    ("S&P 500", "USA", "^GSPC"),
    ("Nasdaq", "USA", "^IXIC"),
    ("Dow Jones", "USA", "^DJI"),
    ("TSX", "Canada", "^GSPTSE"),
    ("Nifty 50", "India", "^NSEI"),
    ("Sensex", "India", "^BSESN"),
    ("Nikkei 225", "Japan", "^N225"),
    ("Hang Seng", "Hong Kong", "^HSI"),
    ("Shanghai", "China", "000001.SS"),
    ("KOSPI", "S. Korea", "^KS11"),
    ("ASX 200", "Australia", "^AXJO"),
    ("Bovespa", "Brazil", "^BVSP"),
    ("FTSE 100", "UK", "^FTSE"),
    ("DAX", "Germany", "^GDAXI"),
    ("CAC 40", "France", "^FCHI"),
    ("Euro Stoxx 50", "Eurozone", "^STOXX50E"),
]


@st.cache_data(ttl=900, show_spinner=False)
def fetch_global_markets():
    rows = []
    for name, region, ticker in INDICES:
        change = None
        try:
            hist = yf.Ticker(ticker).history(period="5d")["Close"].dropna()
            if len(hist) >= 2:
                change = float((hist.iloc[-1] / hist.iloc[-2] - 1) * 100)
        except Exception:
            change = None
        rows.append((name, region, change))
    return rows, datetime.now().strftime("%d %b %Y, %H:%M")


def tile_color(change):
    if change is None:
        return "#2A2F3A"
    strength = min(abs(change) / 2.0, 1.0)  # saturates at +/-2%
    alpha = 0.30 + 0.60 * strength
    base = "0, 168, 107" if change >= 0 else "214, 48, 49"
    return f"rgba({base}, {alpha:.2f})"


def render_market_chart():
    st.markdown('<div class="section-label">Global Equity Market Snapshot</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">Daily change across major equity benchmarks.</div>', unsafe_allow_html=True)

    with st.spinner("Fetching market data..."):
        rows, stamp = fetch_global_markets()

    tiles = ""
    for name, region, change in rows:
        label = "N/A" if change is None else f"{change:+.2f}%"
        tiles += (
            f'<div class="tile" style="background:{tile_color(change)}">'
            f'<div class="name">{name}</div><div class="region">{region}</div>'
            f'<div class="chg">{label}</div></div>'
        )
    st.markdown(f'<div class="market-grid">{tiles}</div>', unsafe_allow_html=True)

    valid = [c for _, _, c in rows if c is not None]
    if valid:
        up = sum(1 for c in valid if c >= 0)
        avg = sum(valid) / len(valid)
        st.markdown(
            f'<div class="stats">'
            f'<div class="stat"><div class="label">Advancing</div><div class="value">{up} / {len(valid)}</div></div>'
            f'<div class="stat"><div class="label">Average Move</div><div class="value">{avg:+.2f}%</div></div>'
            f'</div>',
            unsafe_allow_html=True,
        )
    st.markdown(
        f'<div class="caption">Source: Yahoo Finance via yfinance. Last refreshed {stamp}. '
        f'Latest session versus previous close; data may be delayed.</div>',
        unsafe_allow_html=True,
    )


def _read_navigation_preferences(value):
    empty_preferences = {"page": None, "market": None, "ticker": None}
    if not isinstance(value, str):
        return empty_preferences
    try:
        preferences = json.loads(value)
    except json.JSONDecodeError:
        return empty_preferences
    if not isinstance(preferences, dict):
        return empty_preferences

    page_title = preferences.get("page")
    if page_title not in {"Home", "Dashboard", "Analysis", "Backtester", "AI"}:
        page_title = None

    market = preferences.get("market")
    if market not in MARKET_SEGMENTS:
        market = None

    ticker = preferences.get("ticker")
    if not isinstance(ticker, str):
        ticker = None

    return {"page": page_title, "market": market, "ticker": ticker}


def main():
    st.markdown('<div class="hero-title">Financial Market Analysis Lab</div>', unsafe_allow_html=True)
    st.markdown('<div class="hero-rule"></div>', unsafe_allow_html=True)

    st.markdown("""
<div class="about">
<h3>About This Lab</h3>
<p>This application was developed by Pranav Dalvi for research and analytical purposes. Users are advised to exercise caution when interpreting its tools, outputs and findings.</p>
<p>Currently, users cannot build or integrate their own custom functions within the application. However, if there is sufficient demand, we may introduce a fully integrated terminal, allowing users to write and execute their own code.</p>
<p>Regarding AI: Neurex is currently under maintenance. Until further notice, users are advised to use ChatGPT for AI-generated summaries rather than relying on Neurex.</p>

<h3>Our Objective</h3>
<p>The goal of this lab is to simplify complex financial analysis through compelling charts, visualisations and analytical tools. By making market data easier to explore and interpret, we aim to uncover meaningful insights and develop a deeper understanding of asset price behaviour.</p>

<h3>Contribute to the Lab</h3>
<p>This is an evolving research project, and we welcome suggestions, feedback and constructive criticism.</p>
<p>To share your ideas or advice, contact: <a href="mailto:praxavv@gmail.com">praxavv@gmail.com</a></p>
<p>This lab is open to investors and research enthusiasts who are interested in contributing to its development and shaping its future.</p>
</div>
""", unsafe_allow_html=True)

    render_market_chart()


cookie_manager = stx.CookieManager(key="stock_predictor_navigation")
preferences = _read_navigation_preferences(
    cookie_manager.get("stock_predictor_navigation")
)

VALID_PAGES = {"Home", "Dashboard", "Analysis", "Backtester", "AI"}


def build_pages(default_page):
    return [
        st.Page(main, title="Home", icon="🏠", default=default_page == "Home"),
        st.Page("pages/02_Dashboard.py", title="Dashboard", icon="🌎", default=default_page == "Dashboard"),
        st.Page("pages/03_Analysis.py", title="Analysis", icon="🔍", default=default_page == "Analysis"),
        st.Page("pages/04_Backtester.py", title="Backtester", icon="🧪", default=default_page == "Backtester"),
        st.Page("pages/01_Ai.py", title="AI", icon="🤖", default=default_page == "AI"),
    ]


# Count reruns in this session. CookieManager returns None on its first render
# and triggers a rerun once hydrated, so by the second run the cookie is trustworthy.
st.session_state["_nav_runs"] = st.session_state.get("_nav_runs", 0) + 1

requested_page = st.query_params.get("_selected_page")
if requested_page not in VALID_PAGES:
    requested_page = None

# Fallback for when the cookie hasn't hydrated yet: the page tracked in this session.
session_page = st.session_state.get("active_page")
if session_page not in VALID_PAGES:
    session_page = None

current_path = urlparse(st.context.url or "").path.strip("/")

# A path that matches a real page (e.g. /dashboard) is an explicit deep link and
# is respected. Anything else (empty path, or an unknown path such as a post-login
# redirect target) falls through to restoring the last visited page.
known_paths = {p.url_path.strip("/") for p in build_pages("Home") if p.url_path}
is_deep_link = current_path in known_paths

saved_page = session_page or preferences["page"]
restore_page = saved_page if not requested_page and not is_deep_link else None
default_page = requested_page or restore_page or "Home"

pages = build_pages(default_page)

page = st.navigation(pages, position="hidden")

if "market" not in st.session_state and "market" not in st.query_params and preferences["market"]:
    st.session_state.market = preferences["market"]
if "ticker" not in st.session_state and "ticker" not in st.query_params and preferences["ticker"]:
    st.session_state.ticker = preferences["ticker"]

if restore_page and restore_page != "Home":
    target_page = next(nav_page for nav_page in pages if nav_page.title == restore_page)
    st.switch_page(
        target_page,
        query_params={
            "market": st.session_state.get("market") or preferences["market"] or "USA",
            "ticker": st.session_state.get("ticker") or preferences["ticker"] or "AAPL",
            "_selected_page": restore_page,
        },
    )

render_sidebar()

# Only persist once the page is known for certain. On the first run the cookie
# may not have hydrated, so "Home" would just be the fallback and writing it
# would overwrite the saved page before it can be restored.
navigation_settled = bool(
    requested_page
    or is_deep_link
    or session_page
    or preferences["page"]
    or st.session_state["_nav_runs"] >= 2
)
if navigation_settled:
    st.session_state["active_page"] = page.title
    cookie_manager.set(
        "stock_predictor_navigation",
        json.dumps({
            "page": page.title,
            "market": st.session_state.market,
            "ticker": st.session_state.ticker,
        }),
        max_age=24 * 60 * 60,
        secure=(st.context.url or "").startswith("https://"),
        same_site="lax",
        key="save_stock_predictor_navigation",
    )

with st.sidebar:
    for nav_page in pages:
        if st.button(nav_page.title, key=f"navigate_{nav_page.title}", width="stretch"):
            query_params = {
                "market": st.session_state.market,
                "ticker": st.session_state.ticker,
                "_selected_page": nav_page.title,
            }
            st.switch_page(nav_page, query_params=query_params)

page.run()