"""
Data-validation checks against the loaded database.

Each check is a SQL query that should return ZERO offending rows (or satisfy a
stated condition). Prints a PASS/FAIL report and exits non-zero on any failure,
so it doubles as a CI/data-integrity gate.

Usage:
    python scripts/validate_data.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.connection import run_query  # noqa: E402

# name -> (sql returning a single integer `n`, expected condition on n)
# Every check is phrased so that n == 0 means PASS.
ZERO_CHECKS = {
    "no orphan holdings.security_id":
        "SELECT COUNT(*) AS n FROM holdings h "
        "LEFT JOIN securities s ON s.security_id = h.security_id "
        "WHERE s.security_id IS NULL",
    "no orphan holdings.portfolio_id":
        "SELECT COUNT(*) AS n FROM holdings h "
        "LEFT JOIN portfolios p ON p.portfolio_id = h.portfolio_id "
        "WHERE p.portfolio_id IS NULL",
    "no orphan transactions.security_id":
        "SELECT COUNT(*) AS n FROM transactions t "
        "LEFT JOIN securities s ON s.security_id = t.security_id "
        "WHERE s.security_id IS NULL",
    "no orphan transactions.portfolio_id":
        "SELECT COUNT(*) AS n FROM transactions t "
        "LEFT JOIN portfolios p ON p.portfolio_id = t.portfolio_id "
        "WHERE p.portfolio_id IS NULL",
    "no orphan prices.security_id":
        "SELECT COUNT(*) AS n FROM prices pr "
        "LEFT JOIN securities s ON s.security_id = pr.security_id "
        "WHERE s.security_id IS NULL",
    "no negative or zero prices":
        "SELECT COUNT(*) AS n FROM prices WHERE close_price <= 0",
    "no non-positive transaction quantities":
        "SELECT COUNT(*) AS n FROM transactions WHERE quantity <= 0",
    "no non-positive transaction prices":
        "SELECT COUNT(*) AS n FROM transactions WHERE price <= 0",
    "no negative holdings quantities":
        "SELECT COUNT(*) AS n FROM holdings WHERE quantity < 0",
    "only BUY/SELL transaction types":
        "SELECT COUNT(*) AS n FROM transactions "
        "WHERE transaction_type NOT IN ('BUY','SELL')",
    "no duplicate (security, price_date)":
        "SELECT COUNT(*) AS n FROM (SELECT security_id, price_date "
        "FROM prices GROUP BY security_id, price_date HAVING COUNT(*) > 1) d",
    "no duplicate (portfolio, security, as_of_date)":
        "SELECT COUNT(*) AS n FROM (SELECT portfolio_id, security_id, as_of_date "
        "FROM holdings GROUP BY portfolio_id, security_id, as_of_date "
        "HAVING COUNT(*) > 1) d",
    "holdings dates within price date range":
        "SELECT COUNT(*) AS n FROM holdings "
        "WHERE as_of_date < (SELECT MIN(price_date) FROM prices) "
        "   OR as_of_date > (SELECT MAX(price_date) FROM prices)",
    "transaction dates within price date range":
        "SELECT COUNT(*) AS n FROM transactions "
        "WHERE transaction_date < (SELECT MIN(price_date) FROM prices) "
        "   OR transaction_date > (SELECT MAX(price_date) FROM prices)",
}

# Checks phrased as "n should be > 0" (presence checks).
NONZERO_CHECKS = {
    "portfolios present":   "SELECT COUNT(*) AS n FROM portfolios",
    "securities present":   "SELECT COUNT(*) AS n FROM securities",
    "prices present":       "SELECT COUNT(*) AS n FROM prices",
    "holdings present":     "SELECT COUNT(*) AS n FROM holdings",
    "transactions present": "SELECT COUNT(*) AS n FROM transactions",
    "benchmarks present":   "SELECT COUNT(*) AS n FROM benchmarks",
}


def run_checks() -> bool:
    all_ok = True
    print("-" * 60)
    for name, sql in ZERO_CHECKS.items():
        n = int(run_query(sql).iloc[0]["n"])
        ok = n == 0
        all_ok &= ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name:<48} n={n}")
    for name, sql in NONZERO_CHECKS.items():
        n = int(run_query(sql).iloc[0]["n"])
        ok = n > 0
        all_ok &= ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name:<48} n={n}")

    # Portfolio weights (top holdings) should sum to ~100% for a fully-valued
    # portfolio as of the latest date.
    weight_sql = """
        WITH lh AS (
            SELECT DISTINCT ON (h.security_id) h.security_id, h.quantity
            FROM holdings h
            WHERE h.portfolio_id = 1
              AND h.as_of_date <= (SELECT MAX(as_of_date) FROM holdings WHERE portfolio_id = 1)
            ORDER BY h.security_id, h.as_of_date DESC
        ),
        lp AS (
            SELECT DISTINCT ON (p.security_id) p.security_id, p.close_price
            FROM prices p
            WHERE p.price_date <= (SELECT MAX(price_date) FROM prices)
            ORDER BY p.security_id, p.price_date DESC
        )
        SELECT COALESCE(SUM(lh.quantity * lp.close_price), 0) AS total
        FROM lh JOIN lp ON lp.security_id = lh.security_id
    """
    total = float(run_query(weight_sql).iloc[0]["total"])
    ok = total > 0
    all_ok &= ok
    print(f"[{'PASS' if ok else 'FAIL'}] {'portfolio 1 has positive total value':<48} "
          f"total={total:,.2f}")
    print("-" * 60)
    print("RESULT:", "ALL CHECKS PASSED" if all_ok else "SOME CHECKS FAILED")
    return all_ok


if __name__ == "__main__":
    raise SystemExit(0 if run_checks() else 1)
