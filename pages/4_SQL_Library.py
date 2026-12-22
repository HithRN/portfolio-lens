"""SQL Library — the exact analytical SQL behind every dashboard component."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st  # noqa: E402

from app_common import setup_page  # noqa: E402
from db.queries import list_query_files, load_sql  # noqa: E402

setup_page("SQL Library")

st.title("SQL Library")
st.write("Each dashboard KPI is produced by one of these parameterized queries. "
         "They are the same `.sql` files the application executes at runtime. "
         "Parameters use `:name` placeholders.")

EXPLANATIONS = {
    "portfolio_value": "Total AUM: quantity × latest close price over current "
                       "positions. `DISTINCT ON` selects the newest snapshot/price "
                       "on or before the as-of date.",
    "allocation": "Market value by asset class **and** sector in one result. "
                  "Weights use a windowed `SUM() OVER (PARTITION BY dimension)`.",
    "top_holdings": "Positions ranked by market value with `ROW_NUMBER()`; returns "
                    "the top N with each position's portfolio weight.",
    "performance": "Daily value, daily return via `LAG`, and cumulative return via "
                   "a log-sum window `EXP(SUM(LN(1+r)) OVER (ORDER BY date))`.",
    "benchmark_comparison": "Portfolio and benchmark cumulative returns rebased with "
                            "`FIRST_VALUE()` and aligned by date with an `INNER JOIN`.",
    "pnl": "Weighted-average cost P&L: WAC = Σ(buy_qty×price)/Σ(buy_qty); unrealized "
           "and realized P&L per held security.",
    "turnover": "0.5 × (buy + sell notional) ÷ average daily portfolio value. "
                "Conditional aggregation with `CASE` splits buys/sells.",
    "concentration": "Largest position and top-5 / top-10 combined weights using "
                     "`ROW_NUMBER()` + `SUM() FILTER (WHERE rn <= N)`.",
    "sector_concentration": "Sectors whose weight exceeds a threshold — `GROUP BY` "
                            "+ `HAVING` against a subquery total.",
    "transactions": "Monthly buy/sell counts and notional via `date_trunc` bucketing "
                    "and conditional aggregation.",
    "transaction_list": "Filterable transaction detail joined to the security master.",
    "price_history": "Daily close price for one security with day-over-day return "
                     "(`LAG`).",
    "security_drilldown": "One security's quantity, market value, and portfolio weight "
                          "as of a date (weight via a correlated subquery total).",
    "security_transactions": "Transaction history for one security within a portfolio.",
}

for name in list_query_files():
    with st.expander(f"{name}.sql", expanded=False):
        if name in EXPLANATIONS:
            st.write(EXPLANATIONS[name])
        st.code(load_sql(name), language="sql")

st.divider()
with st.expander("schema.sql (tables, constraints, indexes)"):
    st.code(load_sql("schema"), language="sql")
