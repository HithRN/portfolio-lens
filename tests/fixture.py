"""
A tiny, hand-verifiable dataset loaded into an isolated `fixture` schema.

The production `.sql` files use unqualified table names, so by running them on a
connection whose search_path points at `fixture`, the tests exercise the EXACT
same SQL the app runs — just against data small enough to check by hand.

Layout (portfolio 1, three dates 2024-01-01/02/03):

  securities:  1 AAA Equity/Technology   2 BBB Fixed Income/Government
               3 CCC Equity/Healthcare (never held -> tests the not-held path)

  prices:      AAA 10, 11, 12   BBB 20, 20, 25   CCC 100, 100, 100
  benchmark:   TestBench 100, 110, 121

  transactions (pf1):
     01-01 BUY  AAA 100 @10   01-01 BUY  BBB 50 @20
     01-02 BUY  AAA 100 @11   01-03 SELL AAA 50 @12
     => AAA WAC = (100*10 + 100*11)/200 = 10.5 ; current AAA qty = 150 ; BBB = 50

  holdings (daily snapshots derived from the running position):
     AAA: 100 / 200 / 150     BBB: 50 / 50 / 50
"""
from __future__ import annotations

import os
from datetime import date

import pandas as pd
from sqlalchemy import create_engine, text

from db.connection import _normalize_url, get_database_url
from db.queries import load_sql

D1, D2, D3 = date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 3)
SCHEMA = "fixture"


def make_engine():
    url = _normalize_url(get_database_url())
    # Force every connection from this engine onto the fixture schema.
    return create_engine(url, connect_args={"options": f"-csearch_path={SCHEMA}"},
                         future=True)


def _frames() -> dict[str, pd.DataFrame]:
    portfolios = pd.DataFrame([{
        "portfolio_id": 1, "portfolio_name": "Fixture", "portfolio_type": "Test",
        "base_currency": "USD", "inception_date": D1}])

    securities = pd.DataFrame([
        {"security_id": 1, "ticker": "AAA", "security_name": "Alpha",
         "asset_class": "Equity", "sector": "Technology", "country": "US"},
        {"security_id": 2, "ticker": "BBB", "security_name": "Beta",
         "asset_class": "Fixed Income", "sector": "Government", "country": "US"},
        {"security_id": 3, "ticker": "CCC", "security_name": "Gamma",
         "asset_class": "Equity", "sector": "Healthcare", "country": "US"},
    ])

    prices = pd.DataFrame([
        {"security_id": 1, "price_date": D1, "close_price": 10},
        {"security_id": 1, "price_date": D2, "close_price": 11},
        {"security_id": 1, "price_date": D3, "close_price": 12},
        {"security_id": 2, "price_date": D1, "close_price": 20},
        {"security_id": 2, "price_date": D2, "close_price": 20},
        {"security_id": 2, "price_date": D3, "close_price": 25},
        {"security_id": 3, "price_date": D1, "close_price": 100},
        {"security_id": 3, "price_date": D2, "close_price": 100},
        {"security_id": 3, "price_date": D3, "close_price": 100},
    ])
    prices.insert(0, "price_id", range(1, len(prices) + 1))

    holdings = pd.DataFrame([
        {"portfolio_id": 1, "security_id": 1, "as_of_date": D1, "quantity": 100},
        {"portfolio_id": 1, "security_id": 1, "as_of_date": D2, "quantity": 200},
        {"portfolio_id": 1, "security_id": 1, "as_of_date": D3, "quantity": 150},
        {"portfolio_id": 1, "security_id": 2, "as_of_date": D1, "quantity": 50},
        {"portfolio_id": 1, "security_id": 2, "as_of_date": D2, "quantity": 50},
        {"portfolio_id": 1, "security_id": 2, "as_of_date": D3, "quantity": 50},
    ])
    holdings.insert(0, "holding_id", range(1, len(holdings) + 1))

    transactions = pd.DataFrame([
        {"portfolio_id": 1, "security_id": 1, "transaction_date": D1,
         "transaction_type": "BUY", "quantity": 100, "price": 10},
        {"portfolio_id": 1, "security_id": 2, "transaction_date": D1,
         "transaction_type": "BUY", "quantity": 50, "price": 20},
        {"portfolio_id": 1, "security_id": 1, "transaction_date": D2,
         "transaction_type": "BUY", "quantity": 100, "price": 11},
        {"portfolio_id": 1, "security_id": 1, "transaction_date": D3,
         "transaction_type": "SELL", "quantity": 50, "price": 12},
    ])
    transactions.insert(0, "transaction_id", range(1, len(transactions) + 1))

    benchmarks = pd.DataFrame([
        {"benchmark_name": "TestBench", "benchmark_date": D1, "index_value": 100},
        {"benchmark_name": "TestBench", "benchmark_date": D2, "index_value": 110},
        {"benchmark_name": "TestBench", "benchmark_date": D3, "index_value": 121},
    ])
    benchmarks.insert(0, "benchmark_id", range(1, len(benchmarks) + 1))

    return {"portfolios": portfolios, "securities": securities, "prices": prices,
            "holdings": holdings, "transactions": transactions, "benchmarks": benchmarks}


def build(engine) -> None:
    """(Re)create the fixture schema, tables, indexes, and load the tiny dataset."""
    schema_sql = load_sql("schema")
    with engine.begin() as conn:
        conn.exec_driver_sql(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
        conn.exec_driver_sql(f"CREATE SCHEMA {SCHEMA}")
    with engine.begin() as conn:
        conn.exec_driver_sql(schema_sql)  # tables land in fixture via search_path
    for name in ["portfolios", "securities", "prices", "holdings",
                 "transactions", "benchmarks"]:
        _frames()[name].to_sql(name, engine, schema=SCHEMA, if_exists="append",
                               index=False)


def teardown(engine) -> None:
    with engine.begin() as conn:
        conn.exec_driver_sql(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")


def run(engine, name: str, params: dict) -> pd.DataFrame:
    """Run a production query against the fixture schema."""
    with engine.connect() as conn:
        return pd.read_sql(text(load_sql(name)), conn, params=params)
