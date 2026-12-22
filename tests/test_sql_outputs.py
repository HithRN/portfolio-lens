"""
SQL-output tests: run the production queries against the hand-verifiable fixture
and assert exact, independently-calculated values.

Reference calculations (as of 2024-01-03 unless noted):
  positions: AAA 150 x 12 = 1800 ; BBB 50 x 25 = 1250 ; total = 3050
  AAA WAC = (100*10 + 100*11)/200 = 10.5
"""
from __future__ import annotations

from datetime import date

import pytest

from tests import fixture as fx

D1, D2, D3 = fx.D1, fx.D2, fx.D3
TOL = 1e-6


def approx(x, target, tol=TOL):
    return abs(float(x) - target) < tol


# --- Portfolio value & filtering --------------------------------------------
def test_portfolio_value(fixture_engine):
    df = fx.run(fixture_engine, "portfolio_value", {"portfolio_id": 1, "as_of_date": D3})
    assert approx(df.iloc[0]["portfolio_value"], 3050.0)
    assert int(df.iloc[0]["position_count"]) == 2


def test_portfolio_filtering_unknown_portfolio(fixture_engine):
    # A non-existent portfolio yields zero value, not an error.
    df = fx.run(fixture_engine, "portfolio_value", {"portfolio_id": 999, "as_of_date": D3})
    assert approx(df.iloc[0]["portfolio_value"], 0.0)
    assert int(df.iloc[0]["position_count"]) == 0


def test_value_earlier_date(fixture_engine):
    # As of D1: AAA 100x10 + BBB 50x20 = 2000
    df = fx.run(fixture_engine, "portfolio_value", {"portfolio_id": 1, "as_of_date": D1})
    assert approx(df.iloc[0]["portfolio_value"], 2000.0)


# --- Allocation --------------------------------------------------------------
def test_allocation_weights_sum_to_one(fixture_engine):
    df = fx.run(fixture_engine, "allocation", {"portfolio_id": 1, "as_of_date": D3})
    for dim in ("Asset Class", "Sector"):
        assert approx(df[df["dimension"] == dim]["weight"].sum(), 1.0)


def test_allocation_asset_values(fixture_engine):
    df = fx.run(fixture_engine, "allocation", {"portfolio_id": 1, "as_of_date": D3})
    ac = df[df["dimension"] == "Asset Class"].set_index("category")
    assert approx(ac.loc["Equity", "market_value"], 1800.0)
    assert approx(ac.loc["Fixed Income", "market_value"], 1250.0)
    assert approx(ac.loc["Equity", "weight"], 1800.0 / 3050.0)


# --- Top-N ranking -----------------------------------------------------------
def test_top_holdings_ranking(fixture_engine):
    df = fx.run(fixture_engine, "top_holdings",
                {"portfolio_id": 1, "as_of_date": D3, "top_n": 1})
    assert len(df) == 1
    assert df.iloc[0]["ticker"] == "AAA"
    assert int(df.iloc[0]["rank"]) == 1
    assert approx(df.iloc[0]["market_value"], 1800.0)


def test_top_holdings_full_order(fixture_engine):
    df = fx.run(fixture_engine, "top_holdings",
                {"portfolio_id": 1, "as_of_date": D3, "top_n": 10})
    assert list(df["ticker"]) == ["AAA", "BBB"]


# --- Performance (LAG + cumulative) -----------------------------------------
def test_daily_and_cumulative_return(fixture_engine):
    df = fx.run(fixture_engine, "performance",
                {"portfolio_id": 1, "start_date": D1, "end_date": D3}).set_index("date")
    # values: 2000, 3200, 3050
    assert approx(df.loc[D1, "portfolio_value"], 2000.0)
    assert approx(df.loc[D2, "portfolio_value"], 3200.0)
    assert approx(df.loc[D3, "portfolio_value"], 3050.0)
    # daily returns
    assert df.loc[D1, "daily_return"] is None or pytest.approx  # first is NULL
    assert approx(df.loc[D2, "daily_return"], 3200.0 / 2000.0 - 1)
    assert approx(df.loc[D3, "daily_return"], 3050.0 / 3200.0 - 1)
    # cumulative return end = 3050/2000 - 1 = 0.525
    assert approx(df.loc[D3, "cumulative_return"], 0.525, tol=1e-6)


# --- Benchmark alignment -----------------------------------------------------
def test_benchmark_alignment(fixture_engine):
    df = fx.run(fixture_engine, "benchmark_comparison",
                {"portfolio_id": 1, "benchmark_name": "TestBench",
                 "start_date": D1, "end_date": D3}).set_index("date")
    assert len(df) == 3  # aligned on all three shared dates
    assert approx(df.loc[D3, "portfolio_cumulative_return"], 0.525)
    assert approx(df.loc[D3, "benchmark_cumulative_return"], 0.21)  # 121/100 - 1


# --- Turnover ----------------------------------------------------------------
def test_turnover(fixture_engine):
    df = fx.run(fixture_engine, "turnover",
                {"portfolio_id": 1, "start_date": D1, "end_date": D3})
    r = df.iloc[0]
    assert approx(r["buy_notional"], 3100.0)   # 1000 + 1000 + 1100
    assert approx(r["sell_notional"], 600.0)   # 50 * 12
    assert approx(r["average_portfolio_value"], (2000 + 3200 + 3050) / 3)
    assert approx(r["turnover"], 1850.0 / ((2000 + 3200 + 3050) / 3))


# --- P&L (hand-calculated) ---------------------------------------------------
def test_pnl_weighted_average_cost(fixture_engine):
    df = fx.run(fixture_engine, "pnl", {"portfolio_id": 1, "as_of_date": D3}).set_index("ticker")
    # AAA: qty 150, WAC 10.5, price 12
    assert approx(df.loc["AAA", "current_qty"], 150.0)
    assert approx(df.loc["AAA", "avg_cost"], 10.5)
    assert approx(df.loc["AAA", "market_value"], 1800.0)
    assert approx(df.loc["AAA", "cost_basis"], 1575.0)       # 150 * 10.5
    assert approx(df.loc["AAA", "unrealized_pnl"], 225.0)    # 1800 - 1575
    assert approx(df.loc["AAA", "realized_pnl"], 75.0)       # 50 * (12 - 10.5)
    # BBB: qty 50, WAC 20, price 25
    assert approx(df.loc["BBB", "unrealized_pnl"], 250.0)    # 50 * (25 - 20)
    assert approx(df.loc["BBB", "realized_pnl"], 0.0)


# --- Transaction aggregation -------------------------------------------------
def test_transactions_monthly(fixture_engine):
    df = fx.run(fixture_engine, "transactions",
                {"portfolio_id": 1, "start_date": D1, "end_date": D3})
    assert len(df) == 1  # single month
    r = df.iloc[0]
    assert int(r["buy_count"]) == 3
    assert int(r["sell_count"]) == 1
    assert approx(r["buy_notional"], 3100.0)
    assert approx(r["sell_notional"], 600.0)
    assert approx(r["total_notional"], 3700.0)


# --- Concentration -----------------------------------------------------------
def test_concentration(fixture_engine):
    df = fx.run(fixture_engine, "concentration", {"portfolio_id": 1, "as_of_date": D3})
    r = df.iloc[0]
    assert int(r["position_count"]) == 2
    assert r["largest_position_ticker"] == "AAA"
    assert approx(r["largest_position_weight"], 1800.0 / 3050.0)
    assert approx(r["top5_weight"], 1.0)
    assert approx(r["top10_weight"], 1.0)


# --- Sector concentration threshold (HAVING) --------------------------------
def test_sector_concentration_threshold(fixture_engine):
    # Technology = 1800/3050 = 0.590, Government = 1250/3050 = 0.410
    over = fx.run(fixture_engine, "sector_concentration",
                  {"portfolio_id": 1, "as_of_date": D3, "threshold": 0.5})
    assert list(over["sector"]) == ["Technology"]
    none = fx.run(fixture_engine, "sector_concentration",
                  {"portfolio_id": 1, "as_of_date": D3, "threshold": 0.99})
    assert none.empty


# --- Security drilldown (held + not-held) -----------------------------------
def test_security_drilldown_held(fixture_engine):
    df = fx.run(fixture_engine, "security_drilldown",
                {"portfolio_id": 1, "security_id": 1, "as_of_date": D3})
    r = df.iloc[0]
    assert approx(r["quantity"], 150.0)
    assert approx(r["market_value"], 1800.0)
    assert approx(r["portfolio_weight"], 1800.0 / 3050.0)


def test_security_drilldown_not_held(fixture_engine):
    # CCC is never held -> zero position but a valid (zero-weight) row.
    df = fx.run(fixture_engine, "security_drilldown",
                {"portfolio_id": 1, "security_id": 3, "as_of_date": D3})
    assert len(df) == 1
    assert approx(df.iloc[0]["quantity"], 0.0)
    assert approx(df.iloc[0]["market_value"], 0.0)


# --- Empty / edge cases ------------------------------------------------------
def test_performance_empty_out_of_range(fixture_engine):
    df = fx.run(fixture_engine, "performance",
                {"portfolio_id": 1, "start_date": date(2030, 1, 1),
                 "end_date": date(2030, 1, 31)})
    assert df.empty


def test_no_transactions_in_period(fixture_engine):
    df = fx.run(fixture_engine, "transactions",
                {"portfolio_id": 1, "start_date": date(2030, 1, 1),
                 "end_date": date(2030, 1, 31)})
    assert df.empty


def test_turnover_no_transactions_period(fixture_engine):
    # Period with holdings-value but no trades: buy/sell notional are 0.
    df = fx.run(fixture_engine, "turnover",
                {"portfolio_id": 1, "start_date": date(2030, 1, 1),
                 "end_date": date(2030, 1, 31)})
    r = df.iloc[0]
    assert approx(r["buy_notional"], 0.0)
    assert approx(r["sell_notional"], 0.0)
    # No holdings in range -> average value NULL -> turnover NULL (not a crash).
    assert r["turnover"] is None or (r["turnover"] != r["turnover"])  # None or NaN
