"""Pytest fixtures: an isolated `fixture` schema built once per test session."""
from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.connection import ping  # noqa: E402
from tests import fixture as fx  # noqa: E402


def _db_available() -> bool:
    return ping()


@pytest.fixture(scope="session")
def fixture_engine():
    if not _db_available():
        pytest.skip("Database not reachable (docker compose up -d && init_db).")
    engine = fx.make_engine()
    fx.build(engine)
    yield engine
    fx.teardown(engine)
    engine.dispose()
