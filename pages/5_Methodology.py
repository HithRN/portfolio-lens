"""Methodology — synthetic-data notice, schema, metric definitions, limitations."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st  # noqa: E402

from app_common import setup_page  # noqa: E402
from db.queries import get_data_date_range  # noqa: E402

setup_page("Methodology")

st.title("Methodology & Data Dictionary")

st.warning(
    "**Synthetic data disclaimer.** Every figure in PortfolioLens is generated "
    "deterministically from a fixed random seed. It is **not** real market data, "
    "does **not** represent any real portfolio, security, price, or investment "
    "outcome, and implies **no** affiliation with any financial institution. The "
    "financial vocabulary exists only to create a realistic relational-analytics "
    "problem."
)

try:
    mn, mx = get_data_date_range()
    st.caption(f"Loaded price history spans **{mn} → {mx}** (business days).")
except Exception:
    pass

st.header("Schema")
st.markdown(
    """
| Table | Purpose | Key columns |
|---|---|---|
| `portfolios` | Portfolio master | `portfolio_id` PK, name, type, `base_currency`, `inception_date` |
| `securities` | Security master | `security_id` PK, `ticker`, name, `asset_class`, `sector`, `country` |
| `holdings` | Daily position snapshot | `holding_id` PK, `portfolio_id` FK, `security_id` FK, `as_of_date`, `quantity` |
| `prices` | Daily security prices | `price_id` PK, `security_id` FK, `price_date`, `close_price` |
| `transactions` | Portfolio trades | `transaction_id` PK, `portfolio_id` FK, `security_id` FK, `transaction_date`, `transaction_type`, `quantity`, `price` |
| `benchmarks` | Benchmark daily observations | `benchmark_id` PK, `benchmark_name`, `benchmark_date`, `index_value` |

`holdings` is **derived** from `transactions`: the snapshot quantity for a
(portfolio, security) on a date is the running sum of BUY − SELL up to that date.
This keeps holdings, valuation, and P&L mutually consistent.
"""
)

st.header("Metric definitions")
st.markdown(
    """
- **Portfolio value (AUM)** — Σ (quantity × latest close price on/at the as-of date).
- **Asset / sector allocation** — market value grouped by `asset_class` / `sector`, each as a % of portfolio value (weights computed in SQL).
- **Top holdings** — securities ranked by market value (`ROW_NUMBER`), top N.
- **Daily return** — `value_t / value_{t-1} − 1` using `LAG`.
- **Cumulative return** — compounded daily returns from the start date, `EXP(SUM(LN(1+r)) OVER …) − 1`.
- **Benchmark comparison** — portfolio and benchmark cumulative returns, each rebased to its first in-range value and aligned by date.
- **Turnover** — `0.5 × (buy notional + sell notional) ÷ average daily portfolio value` over the period.
- **Concentration** — largest single-position weight and combined top-5 / top-10 weights.
- **Sector concentration** — sectors whose weight exceeds a user-selected threshold (`HAVING`).
"""
)

st.header("Cost-basis convention (P&L)")
st.markdown(
    """
PortfolioLens uses a single, explicit **weighted-average cost (WAC)** method for
long-only positions:

- **WAC** = Σ(buy_qty × buy_price) ÷ Σ(buy_qty), per (portfolio, security).
- **Current quantity** = Σ(BUY qty) − Σ(SELL qty).
- **Cost basis** = current_qty × WAC.
- **Market value** = current_qty × latest price.
- **Unrealized P&L** = market value − cost basis.
- **Realized P&L** = Σ over sells of sell_qty × (sell_price − WAC).

Sells are assumed executed at the prevailing WAC, so they do **not** change the
average cost of the remaining shares. Where a security has no BUY history in
scope, the P&L query returns no row for it rather than a misleading number.
"""
)

st.header("Validation")
st.markdown(
    """
`scripts/validate_data.py` enforces: no orphan foreign keys; no duplicate/null
primary keys; no negative or zero prices; only `BUY`/`SELL` types; holdings and
transaction dates within the price range; and positive portfolio value. The
`pytest` suite additionally checks metric outputs against a hand-calculated
fixture.
"""
)

st.header("Known limitations")
st.markdown(
    """
- **Synthetic data only** — prices are a seeded random walk, not a market model.
- **Long-only** — short positions are intentionally unsupported in v1.
- **Weighted-average cost** — FIFO/LIFO and lot-level tax accounting are out of scope.
- **No FX conversion** — `base_currency` is stored but values are nominal price units.
- **No authentication / deployment infrastructure** by design (local-first v1).
"""
)
