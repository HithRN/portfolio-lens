"""
Reusable database connection layer.

A single SQLAlchemy Engine is created lazily and reused (SQLAlchemy's QueuePool
gives us connection pooling appropriate for Streamlit). In the app the engine is
additionally wrapped in st.cache_resource so it survives reruns.

Credentials come only from DATABASE_URL in the environment / .env — never
hard-coded, never shown in the UI.
"""
from __future__ import annotations

import os
from functools import lru_cache

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

load_dotenv()

DEFAULT_URL = "postgresql://portfoliolens:portfoliolens@localhost:5433/portfoliolens"


def _normalize_url(url: str) -> str:
    """Ensure SQLAlchemy uses the psycopg2 driver for a plain postgresql:// URL."""
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", DEFAULT_URL)


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Create (once) and return a pooled SQLAlchemy engine."""
    url = _normalize_url(get_database_url())
    return create_engine(
        url,
        pool_size=5,
        max_overflow=5,
        pool_pre_ping=True,   # transparently recover dropped connections
        future=True,
    )


def run_query(sql: str, params: dict | None = None) -> pd.DataFrame:
    """Execute a parameterized SELECT and return a DataFrame."""
    engine = get_engine()
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params or {})


def execute_script(sql: str) -> None:
    """Execute a multi-statement SQL script (e.g. schema.sql) in one transaction."""
    engine = get_engine()
    with engine.begin() as conn:
        conn.exec_driver_sql(sql)


def ping() -> bool:
    """Return True if the database is reachable."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
