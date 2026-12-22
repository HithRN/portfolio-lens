"""
Rebuild the database from scratch (idempotent):
  1. apply sql/schema.sql (drops + recreates all tables + indexes)
  2. generate deterministic synthetic data and load it
  3. run the data-validation checks

Usage:
    python scripts/init_db.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.connection import execute_script, get_engine, ping  # noqa: E402
from scripts import generate_data  # noqa: E402


SCHEMA_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sql", "schema.sql"
)


def apply_schema() -> None:
    with open(SCHEMA_PATH, "r", encoding="utf-8") as fh:
        execute_script(fh.read())


def main() -> int:
    if not ping():
        print("ERROR: cannot reach the database. Is Postgres running "
              "(docker compose up -d) and DATABASE_URL correct?", file=sys.stderr)
        return 2

    print("[1/3] Applying schema ...")
    apply_schema()

    print("[2/3] Generating + loading synthetic data ...")
    data = generate_data.generate(generate_data.SEED)
    print(generate_data._summary(data))
    generate_data.load(get_engine(), data)

    print("[3/3] Validating ...")
    from scripts.validate_data import run_checks
    ok = run_checks()
    if not ok:
        print("Validation FAILED.", file=sys.stderr)
        return 1

    print("\nDatabase ready. Launch the app with:  streamlit run app.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
