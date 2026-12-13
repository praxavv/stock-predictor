import logging
import pandas as pd
import streamlit as st
import yfinance as yf

logger = logging.getLogger(__name__)
OHLCV = ["Open", "High", "Low", "Close", "Volume"]


class NoDataError(Exception):
    pass


def _clean_tickers(tickers) -> list[str]:
    if not tickers:
        return []
    return list(dict.fromkeys(t.strip().upper() for t in tickers if t and t.strip()))


def _normalize(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = df.columns.get_level_values(0)
    df = df.sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None)
    cols = [c for c in OHLCV if c in df.columns]
    return df[cols].dropna(subset=["Close"]) if "Close" in cols else pd.DataFrame()


@st.cache_data(ttl=3600, show_spinner="Fetching market data...")
def _fetch_history(ticker: str, period: str, interval: str) -> pd.DataFrame:
    df = _normalize(
        yf.download(ticker, period=period, interval=interval, auto_adjust=True, progress=False)
    )
    if df.empty:
        raise NoDataError(ticker)
    return df


@st.cache_data(ttl=300)
def _fetch_batch_raw(tickers_tuple: tuple[str, ...], period: str, interval: str) -> pd.DataFrame:
    if not tickers_tuple:
        return pd.DataFrame()
    try:
        df = yf.download(
            list(tickers_tuple),
            period=period,
            interval=interval,
            group_by="column",
            auto_adjust=True,
            progress=False,
        )
        return df if isinstance(df, pd.DataFrame) else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


def get_stock_data(ticker: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
    try:
        return _fetch_history(ticker.strip().upper(), period, interval)
    except NoDataError:
        logger.warning("No data for %s", ticker)
        return pd.DataFrame()


@st.cache_data(ttl=60)
def get_live_price(ticker: str) -> float | None:
    df = get_stock_data(ticker, period="1d", interval="1m")
    if df.empty:
        df = get_stock_data(ticker, period="5d", interval="15m")
    return float(df["Close"].iloc[-1]) if not df.empty else None


def get_batch_prices(tickers) -> dict[str, float]:
    clean = _clean_tickers(tickers)
    if not clean:
        return {}

    prices: dict[str, float] = {}

    def _extract(raw: pd.DataFrame, targets: list[str]) -> list[str]:
        if raw.empty:
            return targets
        still_missing = []
        if isinstance(raw.columns, pd.MultiIndex) and "Close" in raw.columns.get_level_values(0):
            close_df = raw["Close"]
            for t in targets:
                if t in close_df.columns:
                    s = close_df[t].dropna()
                    if not s.empty:
                        prices[t] = float(s.iloc[-1])
                    else:
                        still_missing.append(t)
                else:
                    still_missing.append(t)
        else:
            norm = _normalize(raw)
            if not norm.empty and len(targets) == 1:
                prices[targets[0]] = float(norm["Close"].iloc[-1])
            else:
                still_missing.extend(targets)
        return still_missing

    missing = _extract(_fetch_batch_raw(tuple(clean), "1d", "1m"), clean)
    if missing:
        _extract(_fetch_batch_raw(tuple(missing), "5d", "15m"), missing)
    return prices


def get_heatmap_data(tickers) -> pd.DataFrame:
    clean = _clean_tickers(tickers)
    if not clean:
        return pd.DataFrame()
    return _fetch_batch_raw(tuple(clean), "5d", "1d")


@st.cache_data(ttl=86400)
def get_company_info(ticker: str) -> dict:
    info = yf.Ticker(ticker.strip().upper()).info
    if not info:
        raise NoDataError(ticker)
    keys = ["marketCap", "totalCash", "longName", "shortName", "sector", "industry"]
    return {k: info.get(k) for k in keys}


def validate_ticker(ticker: str) -> bool:
    return not get_stock_data(ticker, period="5d").empty