import logging
import pandas as pd
import streamlit as st
import yfinance as yf

logger = logging.getLogger(__name__)
OHLCV = ["Open", "High", "Low", "Close", "Volume"]


class NoDataError(Exception):
    pass


def _normalize(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = df.columns.get_level_values(0)
    df = df.sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None)
    cols = [c for c in OHLCV if c in df.columns]
    return df[cols].dropna(subset=["Close"]) if "Close" in cols else pd.DataFrame()


@st.cache_data(ttl=3600, show_spinner="Fetching market data...")
def _fetch(ticker: str, period: str, interval: str) -> pd.DataFrame:
    df = _normalize(yf.download(ticker, period=period, interval=interval,
                                auto_adjust=True, progress=False))
    if df.empty:
        raise NoDataError(ticker)  # exceptions are not cached
    return df


def get_stock_data(ticker: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
    try:
        return _fetch(ticker.strip().upper(), period, interval)
    except NoDataError:
        logger.warning("No data for %s", ticker)
        return pd.DataFrame()


def fetch_batch_stock_data(tickers, period="1y", interval="1d") -> dict[str, pd.DataFrame]:
    out = {}
    for t in dict.fromkeys(t.strip().upper() for t in tickers if t and t.strip()):
        df = get_stock_data(t, period, interval)
        if not df.empty:
            out[t] = df
    return out


@st.cache_data(ttl=86400)
def get_company_info(ticker: str) -> dict:
    info = yf.Ticker(ticker).info
    if not info:
        raise NoDataError(ticker)
    keys = ["marketCap", "totalCash", "longName", "shortName", "sector", "industry"]
    return {k: info.get(k) for k in keys}


def validate_ticker(ticker: str) -> bool:
    return not get_stock_data(ticker, period="5d").empty
