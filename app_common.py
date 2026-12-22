"""
Shared Streamlit helpers: page config, the sidebar filter panel (shared across
pages via session_state), number formatting, cached query execution, and CSV
download.

All analytical values rendered by the app are computed in SQL through
`cached_query` (or the db.queries helpers); Python only formats the results.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from db.connection import ping, run_query
from db.queries import (get_benchmarks, get_data_date_range, get_portfolios,
                        load_sql)


def setup_page(title: str) -> None:
    st.set_page_config(page_title=f"PortfolioLens — {title}", layout="wide")
    if not ping():
        st.error(
            "Cannot reach the database. Start it with `docker compose up -d` and "
            "build it with `python scripts/init_db.py`, then reload this page."
        )
        st.stop()


# --- Cached reference data (cheap, read-mostly) ------------------------------
@st.cache_data(ttl=600, show_spinner=False)
def _portfolios() -> pd.DataFrame:
    return get_portfolios()


@st.cache_data(ttl=600, show_spinner=False)
def _benchmarks() -> list[str]:
    return get_benchmarks()


@st.cache_data(ttl=600, show_spinner=False)
def _date_range():
    return get_data_date_range()


@st.cache_data(ttl=300, show_spinner=False)
def cached_query(name: str, params: dict) -> pd.DataFrame:
    """Run a named .sql query with caching keyed on (name, params)."""
    return run_query(load_sql(name), params)


# --- Sidebar filter panel (shared across all pages) --------------------------
def sidebar_filters(show_benchmark: bool = True, show_threshold: bool = False) -> dict:
    pf = _portfolios()
    min_d, max_d = _date_range()

    st.sidebar.header("Filters")
    ids = pf["portfolio_id"].tolist()
    names = dict(zip(pf["portfolio_id"], pf["portfolio_name"]))
    portfolio_id = st.sidebar.selectbox(
        "Portfolio", ids, format_func=lambda i: names[i], key="flt_portfolio")

    start = st.sidebar.date_input("Start date", value=min_d, min_value=min_d,
                                  max_value=max_d, key="flt_start")
    end = st.sidebar.date_input("End date", value=max_d, min_value=min_d,
                                max_value=max_d, key="flt_end")

    benchmark = None
    if show_benchmark:
        benchmark = st.sidebar.selectbox("Benchmark", _benchmarks(), key="flt_benchmark")

    threshold = None
    if show_threshold:
        # Slider works in whole percent for a readable label; convert to a fraction.
        pct = st.sidebar.slider("Sector concentration threshold", 0, 50, 20, 1,
                                format="%d%%", key="flt_threshold")
        threshold = pct / 100.0

    if start > end:
        st.sidebar.error("Start date must be on or before end date.")
        st.stop()

    row = pf[pf["portfolio_id"] == portfolio_id].iloc[0]
    return {
        "portfolio_id": int(portfolio_id),
        "portfolio_name": row["portfolio_name"],
        "portfolio_type": row["portfolio_type"],
        "currency": row["base_currency"],
        "start": start,
        "end": end,
        "benchmark": benchmark,
        "threshold": threshold,
    }


# --- Formatting --------------------------------------------------------------
def fmt_currency(x, currency: str = "USD") -> str:
    if x is None or pd.isna(x):
        return "—"
    return f"{currency} {x:,.2f}"


def fmt_pct(x, digits: int = 2) -> str:
    if x is None or pd.isna(x):
        return "—"
    return f"{x * 100:.{digits}f}%"


def fmt_qty(x) -> str:
    if x is None or pd.isna(x):
        return "—"
    return f"{x:,.2f}"


def download_button(df: pd.DataFrame, filename: str, label: str = "Download CSV") -> None:
    st.download_button(label, df.to_csv(index=False).encode("utf-8"),
                       file_name=filename, mime="text/csv")


def empty_note(df: pd.DataFrame, message: str) -> bool:
    """Show an info note and return True if the frame is empty."""
    if df is None or df.empty:
        st.info(message)
        return True
    return False
