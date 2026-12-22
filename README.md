# PortfolioLens — SQL-Driven Portfolio Analytics Dashboard

PortfolioLens is a portfolio-analytics dashboard in which **SQL is the primary
analytical layer**. It models portfolios, securities, holdings, prices,
transactions and benchmarks in PostgreSQL, and every KPI on the screen —
valuation, allocation, returns, benchmark comparison, P&L, turnover and
concentration — is produced by a parameterized SQL query. Python and Streamlit
are a thin layer that passes user filters into SQL and renders the results.

> **Note:** the application ships with a generated sample dataset (a deterministic,
> seeded price simulation) so it runs out of the box without any external data
> feed. Point `DATABASE_URL` at your own data to use real figures — the SQL is
> unchanged.

---

**Live demo:** https://portfolio-lens-six.vercel.app

## Web demo

`web/` is a browser version for static hosting (Vercel). It loads the same synthetic
data into PostgreSQL running in the browser ([PGlite](https://pglite.dev)) and runs the
same files in `sql/`, so no server or database account is needed.

```bash
cd web
npm install
npm run dev      # local development
npm test         # checks all 14 queries against results from a PostgreSQL server
```

## Features

- Portfolio overview with a KPI row (value, period return, benchmark return, top
  holding weight, turnover), value trend, cumulative-return-vs-benchmark chart,
  allocation charts and top holdings.
- Portfolio analytics: asset/sector allocation, concentration (top-5 / top-10
  weights), sector-concentration threshold, turnover, and weighted-average-cost
  P&L (realized and unrealized).
- Security explorer: price history, current position, portfolio weight, and
  per-security transaction history.
- Transactions: monthly buy/sell activity and a filterable, exportable detail table.
- SQL library: the exact parameterized queries behind every dashboard component.
- CSV export on the analytical tables.

## Architecture

```
   Streamlit UI (app.py + pages/)        filters, KPI tiles, charts, CSV export
        |  parameterized SQL (:params)
   db/queries.py  ->  db/connection.py   pooled SQLAlchemy engine
        |
   PostgreSQL 17  (6 tables + indexes)   analytics computed at the DB layer
        ^  loaded once, deterministically
   scripts/generate_data.py              seeded sample-data generator
```

The analytical calculations run in PostgreSQL; the application layer does not
recompute KPIs in Python. Each dashboard value maps to a `.sql` file in `sql/`.

## Technology stack

- **PostgreSQL 17** — database and analytical engine
- **SQL** — 14 parameterized analytical queries
- **Python 3.12** — data generation and application glue (SQLAlchemy, psycopg2, pandas)
- **Streamlit** — multi-page frontend
- **Plotly** — charts
- **pytest** — SQL/data tests
- **Docker Compose** — reproducible PostgreSQL instance

## Data model

| Table | Purpose | Key columns |
|-------|---------|-------------|
| `portfolios` | Portfolio master | `portfolio_id` PK, `portfolio_name`, `portfolio_type`, `base_currency`, `inception_date` |
| `securities` | Security master | `security_id` PK, `ticker`, `security_name`, `asset_class`, `sector`, `country` |
| `holdings` | Daily position snapshot | `holding_id` PK, `portfolio_id` FK, `security_id` FK, `as_of_date`, `quantity` |
| `prices` | Daily security prices | `price_id` PK, `security_id` FK, `price_date`, `close_price` |
| `transactions` | Portfolio trades | `transaction_id` PK, `portfolio_id` FK, `security_id` FK, `transaction_date`, `transaction_type`, `quantity`, `price` |
| `benchmarks` | Benchmark daily observations | `benchmark_id` PK, `benchmark_name`, `benchmark_date`, `index_value` |

**Relationships**

```
portfolios 1 --< holdings >-- 1 securities
portfolios 1 --< transactions >-- 1 securities
securities 1 --< prices
benchmarks : one row per (benchmark_name, benchmark_date)
```

`holdings` is derived from `transactions`: the snapshot quantity for a
(portfolio, security) on a date is the running sum of BUY minus SELL quantities
up to that date, which keeps holdings, valuation and P&L mutually consistent.

## Metric definitions

| Metric | Definition |
|--------|------------|
| Portfolio value (AUM) | Sum of `quantity x latest close price` over current holdings. |
| Asset / sector allocation | Market value grouped by `asset_class` / `sector`, each as a % of portfolio value. |
| Top holdings | Securities ranked by market value within a portfolio (`ROW_NUMBER`), top N. |
| Daily return | `(value_t / value_{t-1}) - 1`, where `value_{t-1}` uses `LAG`. |
| Cumulative return | Compounded daily returns from the start date via a log-sum window. |
| Benchmark comparison | Portfolio and benchmark cumulative returns aligned by date. |
| Cost basis (WAC) | Weighted-average cost = `sum(buy_qty x buy_price) / sum(buy_qty)` per (portfolio, security). Sells execute at the prevailing WAC and do not change the remaining average cost. |
| Unrealized P&L | `current_qty x latest_price - current_qty x WAC`. |
| Realized P&L | `sum over sells of sell_qty x (sell_price - WAC)`. |
| Turnover | `0.5 x (buy notional + sell notional) / average daily portfolio value` over the period. |
| Concentration | Top-5 / top-10 combined weight and the single largest position. |
| Sector concentration | Sectors whose portfolio weight exceeds a user-selected threshold. |

The P&L convention is weighted-average cost, long-only. Where it cannot produce a
meaningful number (e.g. a security with no buy history in scope), the UI shows a
note rather than a misleading value.

## Setup

### Prerequisites
- Docker Desktop (for the PostgreSQL container), or an existing PostgreSQL 17.
- Python 3.12.

### Steps

```bash
cd portfolio-lens

# 1. create a virtual environment and install dependencies
py -3.12 -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# 2. copy the env template (defaults already match docker-compose)
copy .env.example .env            # macOS/Linux: cp .env.example .env

# 3. start PostgreSQL
docker compose up -d

# 4. build the database: schema -> generate + load data -> validate
python scripts/init_db.py

# 5. run the dashboard
streamlit run app.py
```

`python scripts/init_db.py` is idempotent — it drops and recreates everything, so
the database can be rebuilt from scratch at any time.

To use your own data instead of the sample generator, point `DATABASE_URL` in
`.env` at your instance and load your data into the schema in `sql/schema.sql`.

## Tests

```bash
python scripts/validate_data.py     # data-integrity report against the loaded DB
pytest -q                           # SQL-output tests against a hand-verifiable fixture
```

The `pytest` suite creates an isolated `fixture` schema, loads a small
hand-calculated dataset, runs the same production SQL, and asserts exact values
(portfolio filtering, date filtering, top-N ranking, LAG returns, benchmark
alignment, allocation percentages, transaction aggregation, P&L, and
empty/invalid-input cases).

## Repository structure

```
portfolio-lens/
├── app.py                     # Streamlit entry (Overview)
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── docker-compose.yml
├── sql/                       # schema + one file per analytical query
│   ├── schema.sql
│   ├── portfolio_value.sql
│   ├── allocation.sql
│   ├── top_holdings.sql
│   ├── performance.sql
│   ├── benchmark_comparison.sql
│   ├── pnl.sql
│   ├── turnover.sql
│   ├── concentration.sql
│   ├── sector_concentration.sql
│   ├── transactions.sql
│   ├── transaction_list.sql
│   ├── price_history.sql
│   ├── security_drilldown.sql
│   └── security_transactions.sql
├── data/README.md
├── scripts/
│   ├── generate_data.py       # deterministic, seeded generation + load
│   ├── init_db.py             # schema -> load -> validate (rebuild entrypoint)
│   └── validate_data.py       # integrity + business-rule checks
├── pages/                     # Streamlit multipage
│   ├── 1_Portfolio_Analytics.py
│   ├── 2_Security_Explorer.py
│   ├── 3_Transactions.py
│   └── 4_SQL_Library.py
├── db/
│   ├── connection.py          # pooled SQLAlchemy engine + query helpers
│   └── queries.py             # loads .sql files, exposes named analytics
├── tests/
│   ├── conftest.py
│   ├── fixture.py
│   ├── test_data_integrity.py
│   └── test_sql_outputs.py
└── assets/README.md
```

## SQL concepts demonstrated

`INNER`/`LEFT JOIN` · `GROUP BY`/`HAVING` · `CASE WHEN` · CTEs · subqueries ·
window functions (`ROW_NUMBER`, `LAG`, `FIRST_VALUE`, `SUM() OVER`, `FILTER`) ·
`DISTINCT ON` · date filtering and arithmetic · conditional aggregation ·
`NULL` handling (`COALESCE`, `NULLIF`) · primary/foreign keys and CHECK
constraints · indexes · parameterized queries.

## Known limitations

- Portfolio growth in `performance.sql` and `benchmark_comparison.sql` is based on total
  value, so it includes money added or withdrawn. It is not a time-weighted return.
- Long-only; short positions are not supported.
- Weighted-average cost basis (no FIFO/LIFO or lot-level tax accounting).
- No FX conversion; `base_currency` is stored but values are reported in nominal
  price units.
- No authentication or deployment infrastructure (local-first).
