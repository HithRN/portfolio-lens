"""
Deterministic synthetic-data generator for PortfolioLens.

Given a fixed seed, this produces the *identical* dataset on every run, so the
database can be rebuilt reproducibly. Nothing here is real market data.

Design choices that keep the tables mutually consistent:
  * Prices are a seeded geometric random walk per security (strictly positive).
  * Transactions are long-only. A SELL is always a fraction of the current
    position, so a position can never go negative (no short selling in v1).
  * Holdings snapshots are DERIVED from transactions: the quantity for a
    (portfolio, security) on a date is the running sum of BUY - SELL up to that
    date. This makes valuation, allocation, and P&L consistent by construction.

Run standalone to load into the database:
    python scripts/generate_data.py               # generate + load into Postgres
    python scripts/generate_data.py --export-csv  # also write data/*.csv
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date

import numpy as np
import pandas as pd

# Make the project root importable when run as a script.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# --- Reproducibility knobs ---------------------------------------------------
SEED = int(os.getenv("DATA_SEED", "42"))
START_DATE = date(2024, 8, 1)
END_DATE = date(2025, 7, 31)

N_PORTFOLIOS = 8
N_SECURITIES = 120

ASSET_CLASSES = {
    # asset_class: (annual_drift, annual_vol, weight in universe)
    "Equity":       (0.08, 0.22, 0.55),
    "Fixed Income": (0.03, 0.06, 0.22),
    "REIT":         (0.05, 0.18, 0.10),
    "Commodity":    (0.02, 0.25, 0.08),
    "Cash":         (0.01, 0.004, 0.05),
}

SECTORS = [
    "Technology", "Financials", "Healthcare", "Energy", "Consumer",
    "Industrials", "Utilities", "Materials", "Communication",
    "Real Estate", "Government",
]
COUNTRIES = ["US", "UK", "Germany", "Japan", "Canada", "France", "Australia", "Switzerland"]

PORTFOLIO_TYPES = ["Balanced", "Growth", "Income", "Global Equity", "Conservative",
                   "Aggressive", "Diversified", "Core"]
CURRENCIES = ["USD", "USD", "USD", "EUR", "GBP", "USD", "EUR", "USD"]

TRADING_DAYS_PER_YEAR = 252.0


# ---------------------------------------------------------------------------
def _business_days() -> list[date]:
    return [d.date() for d in pd.bdate_range(START_DATE, END_DATE)]


def _generate_securities(rng: np.random.Generator) -> pd.DataFrame:
    classes = list(ASSET_CLASSES.keys())
    class_weights = np.array([ASSET_CLASSES[c][2] for c in classes])
    class_weights = class_weights / class_weights.sum()

    rows = []
    for i in range(1, N_SECURITIES + 1):
        asset_class = rng.choice(classes, p=class_weights)
        if asset_class == "Fixed Income":
            sector = "Government"
        elif asset_class == "REIT":
            sector = "Real Estate"
        elif asset_class == "Cash":
            sector = "Government"
        else:
            sector = rng.choice([s for s in SECTORS if s not in ("Real Estate", "Government")])
        rows.append({
            "security_id": i,
            "ticker": f"SYQ{i:04d}",
            "security_name": f"Synthetic {asset_class} {i:03d}",
            "asset_class": asset_class,
            "sector": sector,
            "country": rng.choice(COUNTRIES),
        })
    return pd.DataFrame(rows)


def _generate_prices(rng: np.random.Generator, securities: pd.DataFrame,
                     days: list[date]) -> pd.DataFrame:
    n_days = len(days)
    frames = []
    price_id = 1
    for _, sec in securities.iterrows():
        drift, vol, _ = ASSET_CLASSES[sec["asset_class"]]
        mu = drift / TRADING_DAYS_PER_YEAR
        sigma = vol / np.sqrt(TRADING_DAYS_PER_YEAR)
        base = float(rng.uniform(20, 400))
        shocks = rng.normal(mu - 0.5 * sigma ** 2, sigma, size=n_days)
        path = base * np.exp(np.cumsum(shocks))
        path = np.round(path, 4)
        ids = np.arange(price_id, price_id + n_days)
        price_id += n_days
        frames.append(pd.DataFrame({
            "price_id": ids,
            "security_id": sec["security_id"],
            "price_date": days,
            "close_price": path,
        }))
    return pd.concat(frames, ignore_index=True)


def _generate_portfolios(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for i in range(1, N_PORTFOLIOS + 1):
        rows.append({
            "portfolio_id": i,
            "portfolio_name": f"{PORTFOLIO_TYPES[i - 1]} Portfolio {i:02d}",
            "portfolio_type": PORTFOLIO_TYPES[i - 1],
            "base_currency": CURRENCIES[i - 1],
            "inception_date": START_DATE,
        })
    return pd.DataFrame(rows)


def _price_lookup(prices: pd.DataFrame) -> dict:
    """(security_id, date) -> close_price, for transaction pricing."""
    return {
        (int(r.security_id), r.price_date): float(r.close_price)
        for r in prices.itertuples(index=False)
    }


def _generate_transactions(rng: np.random.Generator, portfolios: pd.DataFrame,
                           securities: pd.DataFrame, prices: pd.DataFrame,
                           days: list[date]):
    """
    Returns (transactions_df, baskets) where baskets maps portfolio_id -> list
    of security_ids held. Transactions are long-only and never oversell.
    """
    px = _price_lookup(prices)
    sec_ids = securities["security_id"].tolist()

    # First business day of each month = rebalancing dates (after inception).
    rebal_dates = []
    seen = set()
    for d in days:
        key = (d.year, d.month)
        if key not in seen:
            seen.add(key)
            rebal_dates.append(d)
    rebal_dates = [d for d in rebal_dates if d > START_DATE]

    rows = []
    baskets: dict[int, list[int]] = {}
    txn_id = 1
    # running position per (portfolio, security) to prevent overselling
    position: dict[tuple[int, int], float] = {}

    for pid in portfolios["portfolio_id"]:
        n_hold = int(rng.integers(15, 31))
        basket = list(rng.choice(sec_ids, size=n_hold, replace=False))
        baskets[int(pid)] = [int(s) for s in basket]

        # Initial buy basket on inception.
        for sid in basket:
            price = px[(int(sid), START_DATE)]
            qty = float(np.round(rng.uniform(50, 1000), 2))
            rows.append({
                "transaction_id": txn_id, "portfolio_id": int(pid),
                "security_id": int(sid), "transaction_date": START_DATE,
                "transaction_type": "BUY", "quantity": qty, "price": price,
            })
            position[(int(pid), int(sid))] = qty
            txn_id += 1

        # Monthly rebalancing: a handful of BUY/SELL trades.
        for d in rebal_dates:
            n_trades = int(rng.integers(1, 5))
            traded = rng.choice(basket, size=min(n_trades, len(basket)), replace=False)
            for sid in traded:
                sid = int(sid)
                price = px[(sid, d)]
                held = position.get((int(pid), sid), 0.0)
                # Prefer buys; only sell when we actually hold something.
                if held > 1 and rng.random() < 0.4:
                    qty = float(np.round(held * rng.uniform(0.1, 0.4), 2))
                    if qty < 0.01:
                        continue
                    ttype = "SELL"
                    position[(int(pid), sid)] = held - qty
                else:
                    qty = float(np.round(rng.uniform(20, 400), 2))
                    ttype = "BUY"
                    position[(int(pid), sid)] = held + qty
                rows.append({
                    "transaction_id": txn_id, "portfolio_id": int(pid),
                    "security_id": sid, "transaction_date": d,
                    "transaction_type": ttype, "quantity": qty, "price": price,
                })
                txn_id += 1

    txns = pd.DataFrame(rows)
    return txns, baskets


def _generate_holdings(transactions: pd.DataFrame, baskets: dict,
                       days: list[date]) -> pd.DataFrame:
    """Daily position snapshot = running BUY-SELL quantity as of each date."""
    days_arr = np.array(days)
    rows = []
    holding_id = 1
    signed = transactions.copy()
    signed["signed_qty"] = np.where(
        signed["transaction_type"] == "BUY",
        signed["quantity"], -signed["quantity"]
    )

    for pid, basket in baskets.items():
        for sid in basket:
            sub = signed[(signed["portfolio_id"] == pid) &
                         (signed["security_id"] == sid)]
            if sub.empty:
                continue
            ev_dates = sub["transaction_date"].to_numpy()
            ev_qty = sub["signed_qty"].to_numpy()
            # cumulative position as of each business day
            for d in days_arr:
                if d < ev_dates.min():
                    continue
                qty = float(ev_qty[ev_dates <= d].sum())
                qty = round(qty, 4)
                if qty > 0:
                    rows.append({
                        "holding_id": holding_id, "portfolio_id": int(pid),
                        "security_id": int(sid), "as_of_date": d.item()
                        if hasattr(d, "item") else d, "quantity": qty,
                    })
                    holding_id += 1
    return pd.DataFrame(rows)


def _generate_benchmarks(rng: np.random.Generator, days: list[date]) -> pd.DataFrame:
    series = {
        "Global Equity Index": (0.07, 0.16),
        "Balanced 60/40 Index": (0.05, 0.09),
    }
    rows = []
    bid = 1
    for name, (drift, vol) in series.items():
        mu = drift / TRADING_DAYS_PER_YEAR
        sigma = vol / np.sqrt(TRADING_DAYS_PER_YEAR)
        shocks = rng.normal(mu - 0.5 * sigma ** 2, sigma, size=len(days))
        path = 100.0 * np.exp(np.cumsum(shocks))
        path = np.round(path, 4)
        for d, v in zip(days, path):
            rows.append({
                "benchmark_id": bid, "benchmark_name": name,
                "benchmark_date": d, "index_value": float(v),
            })
            bid += 1
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
def generate(seed: int = SEED) -> dict[str, pd.DataFrame]:
    """Build the full synthetic dataset. Deterministic for a given seed."""
    rng = np.random.default_rng(seed)
    days = _business_days()

    securities = _generate_securities(rng)
    prices = _generate_prices(rng, securities, days)
    portfolios = _generate_portfolios(rng)
    transactions, baskets = _generate_transactions(rng, portfolios, securities, prices, days)
    holdings = _generate_holdings(transactions, baskets, days)
    benchmarks = _generate_benchmarks(rng, days)

    return {
        "portfolios": portfolios,
        "securities": securities,
        "prices": prices,
        "holdings": holdings,
        "transactions": transactions,
        "benchmarks": benchmarks,
    }


# Load order respects foreign-key dependencies.
LOAD_ORDER = ["portfolios", "securities", "prices", "holdings",
              "transactions", "benchmarks"]


def load(engine, data: dict[str, pd.DataFrame]) -> None:
    """Truncate and bulk-load all tables. Assumes schema.sql has been applied."""
    from sqlalchemy import text
    with engine.begin() as conn:
        conn.execute(text(
            "TRUNCATE transactions, holdings, prices, benchmarks, "
            "securities, portfolios RESTART IDENTITY CASCADE"
        ))
    for name in LOAD_ORDER:
        df = data[name]
        df.to_sql(name, engine, if_exists="append", index=False,
                  chunksize=2000, method="multi")


def export_csv(data: dict[str, pd.DataFrame], out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    for name, df in data.items():
        df.to_csv(os.path.join(out_dir, f"{name}.csv"), index=False)


def _summary(data: dict[str, pd.DataFrame]) -> str:
    total = sum(len(df) for df in data.values())
    lines = [f"  {name:<13} {len(df):>8,} rows" for name, df in data.items()]
    return "\n".join(lines) + f"\n  {'TOTAL':<13} {total:>8,} rows"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic PortfolioLens data.")
    parser.add_argument("--export-csv", action="store_true",
                        help="also write CSV copies into data/")
    parser.add_argument("--no-load", action="store_true",
                        help="generate only; do not load into the database")
    args = parser.parse_args()

    print(f"Generating synthetic data (seed={SEED}, {START_DATE}..{END_DATE}) ...")
    data = generate(SEED)
    print(_summary(data))

    if args.export_csv:
        out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
        export_csv(data, out)
        print(f"Exported CSVs to {out}")

    if not args.no_load:
        from db.connection import get_engine
        engine = get_engine()
        print("Loading into database ...")
        load(engine, data)
        print("Load complete.")


if __name__ == "__main__":
    main()
