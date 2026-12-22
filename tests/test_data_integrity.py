"""
Data-integrity tests against the main loaded database.

These assume the database has been built (`python scripts/init_db.py`). If the
DB is unreachable or empty, the tests skip rather than fail.
"""
from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.connection import ping, run_query  # noqa: E402


def _built() -> bool:
    if not ping():
        return False
    return int(run_query("SELECT COUNT(*) AS n FROM portfolios").iloc[0]["n"]) > 0


pytestmark = pytest.mark.skipif(
    not _built(), reason="Main DB not built (run scripts/init_db.py).")


def _count(sql: str) -> int:
    return int(run_query(sql).iloc[0]["n"])


def test_all_validation_checks_pass():
    from scripts.validate_data import run_checks
    assert run_checks() is True


def test_no_orphan_foreign_keys():
    assert _count(
        "SELECT COUNT(*) AS n FROM holdings h "
        "LEFT JOIN securities s ON s.security_id = h.security_id "
        "WHERE s.security_id IS NULL") == 0
    assert _count(
        "SELECT COUNT(*) AS n FROM transactions t "
        "LEFT JOIN portfolios p ON p.portfolio_id = t.portfolio_id "
        "WHERE p.portfolio_id IS NULL") == 0


def test_no_negative_prices():
    assert _count("SELECT COUNT(*) AS n FROM prices WHERE close_price <= 0") == 0


def test_only_valid_transaction_types():
    assert _count(
        "SELECT COUNT(*) AS n FROM transactions "
        "WHERE transaction_type NOT IN ('BUY','SELL')") == 0


def test_row_counts_meet_spec_minimums():
    assert _count("SELECT COUNT(*) AS n FROM portfolios") >= 5
    assert _count("SELECT COUNT(*) AS n FROM securities") >= 100
    # at least ~12 months of daily prices for the held universe
    assert _count("SELECT COUNT(DISTINCT price_date) AS n FROM prices") >= 240


def test_dates_within_range():
    assert _count(
        "SELECT COUNT(*) AS n FROM holdings "
        "WHERE as_of_date < (SELECT MIN(price_date) FROM prices) "
        "   OR as_of_date > (SELECT MAX(price_date) FROM prices)") == 0
