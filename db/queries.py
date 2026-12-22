"""
Analytical query layer.

Loads the .sql files in ../sql once, exposes them by name, and provides thin
typed helpers that each run exactly one parameterized query. The Streamlit pages
and the test-suite both call these helpers, so the app and the tests exercise the
*same* SQL.
"""
from __future__ import annotations

import os
from functools import lru_cache

import pandas as pd

from db.connection import run_query

SQL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sql")


@lru_cache(maxsize=None)
def load_sql(name: str) -> str:
    """Return the text of sql/<name>.sql (cached)."""
    path = os.path.join(SQL_DIR, f"{name}.sql")
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def list_query_files() -> list[str]:
    return sorted(
        f[:-4] for f in os.listdir(SQL_DIR)
        if f.endswith(".sql") and f != "schema.sql"
    )


# --- Reference lists for UI selectors ---------------------------------------
def get_portfolios() -> pd.DataFrame:
    return run_query(
        "SELECT portfolio_id, portfolio_name, portfolio_type, base_currency, "
        "inception_date FROM portfolios ORDER BY portfolio_id"
    )


def get_benchmarks() -> list[str]:
    df = run_query("SELECT DISTINCT benchmark_name FROM benchmarks ORDER BY benchmark_name")
    return df["benchmark_name"].tolist()


def get_data_date_range() -> tuple:
    df = run_query("SELECT MIN(price_date) AS min_d, MAX(price_date) AS max_d FROM prices")
    return df.iloc[0]["min_d"], df.iloc[0]["max_d"]


def get_portfolio_securities(portfolio_id: int) -> pd.DataFrame:
    """Securities a portfolio has ever held (for the Security Explorer selector)."""
    return run_query(
        """
        SELECT DISTINCT s.security_id, s.ticker, s.security_name
        FROM holdings h
        JOIN securities s ON s.security_id = h.security_id
        WHERE h.portfolio_id = :portfolio_id
        ORDER BY s.ticker
        """,
        {"portfolio_id": portfolio_id},
    )


# --- Analytical helpers (one query each) ------------------------------------
def portfolio_value(portfolio_id: int, as_of_date) -> pd.DataFrame:
    return run_query(load_sql("portfolio_value"),
                     {"portfolio_id": portfolio_id, "as_of_date": as_of_date})


def allocation(portfolio_id: int, as_of_date) -> pd.DataFrame:
    return run_query(load_sql("allocation"),
                     {"portfolio_id": portfolio_id, "as_of_date": as_of_date})


def top_holdings(portfolio_id: int, as_of_date, top_n: int = 10) -> pd.DataFrame:
    return run_query(load_sql("top_holdings"),
                     {"portfolio_id": portfolio_id, "as_of_date": as_of_date, "top_n": top_n})


def performance(portfolio_id: int, start_date, end_date) -> pd.DataFrame:
    return run_query(load_sql("performance"),
                     {"portfolio_id": portfolio_id, "start_date": start_date,
                      "end_date": end_date})


def benchmark_comparison(portfolio_id: int, benchmark_name: str, start_date, end_date) -> pd.DataFrame:
    return run_query(load_sql("benchmark_comparison"),
                     {"portfolio_id": portfolio_id, "benchmark_name": benchmark_name,
                      "start_date": start_date, "end_date": end_date})


def pnl(portfolio_id: int, as_of_date) -> pd.DataFrame:
    return run_query(load_sql("pnl"),
                     {"portfolio_id": portfolio_id, "as_of_date": as_of_date})


def turnover(portfolio_id: int, start_date, end_date) -> pd.DataFrame:
    return run_query(load_sql("turnover"),
                     {"portfolio_id": portfolio_id, "start_date": start_date,
                      "end_date": end_date})


def concentration(portfolio_id: int, as_of_date) -> pd.DataFrame:
    return run_query(load_sql("concentration"),
                     {"portfolio_id": portfolio_id, "as_of_date": as_of_date})


def sector_concentration(portfolio_id: int, as_of_date, threshold: float) -> pd.DataFrame:
    return run_query(load_sql("sector_concentration"),
                     {"portfolio_id": portfolio_id, "as_of_date": as_of_date,
                      "threshold": threshold})


def transactions_monthly(portfolio_id: int, start_date, end_date) -> pd.DataFrame:
    return run_query(load_sql("transactions"),
                     {"portfolio_id": portfolio_id, "start_date": start_date,
                      "end_date": end_date})


def transaction_list(portfolio_id: int, start_date, end_date) -> pd.DataFrame:
    return run_query(load_sql("transaction_list"),
                     {"portfolio_id": portfolio_id, "start_date": start_date,
                      "end_date": end_date})


def price_history(security_id: int, start_date, end_date) -> pd.DataFrame:
    return run_query(load_sql("price_history"),
                     {"security_id": security_id, "start_date": start_date,
                      "end_date": end_date})


def security_drilldown(portfolio_id: int, security_id: int, as_of_date) -> pd.DataFrame:
    return run_query(load_sql("security_drilldown"),
                     {"portfolio_id": portfolio_id, "security_id": security_id,
                      "as_of_date": as_of_date})


def security_transactions(portfolio_id: int, security_id: int, start_date, end_date) -> pd.DataFrame:
    return run_query(load_sql("security_transactions"),
                     {"portfolio_id": portfolio_id, "security_id": security_id,
                      "start_date": start_date, "end_date": end_date})
