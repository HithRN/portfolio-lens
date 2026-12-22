-- ============================================================================
-- PortfolioLens schema
-- ----------------------------------------------------------------------------
-- 6 normalized tables with primary keys, foreign keys, CHECK constraints, and
-- indexes tuned to the dashboard's filter/join patterns.
--
-- All data loaded into this schema is SYNTHETIC (seeded generator). Running this
-- file drops and recreates everything, so the database can be rebuilt from
-- scratch idempotently.
-- ============================================================================

DROP TABLE IF EXISTS transactions CASCADE;
DROP TABLE IF EXISTS holdings     CASCADE;
DROP TABLE IF EXISTS prices       CASCADE;
DROP TABLE IF EXISTS benchmarks   CASCADE;
DROP TABLE IF EXISTS securities   CASCADE;
DROP TABLE IF EXISTS portfolios   CASCADE;

-- ----------------------------------------------------------------------------
-- Master data
-- ----------------------------------------------------------------------------
CREATE TABLE portfolios (
    portfolio_id   INTEGER      PRIMARY KEY,
    portfolio_name TEXT         NOT NULL UNIQUE,
    portfolio_type TEXT         NOT NULL,
    base_currency  CHAR(3)      NOT NULL,
    inception_date DATE         NOT NULL
);

CREATE TABLE securities (
    security_id   INTEGER PRIMARY KEY,
    ticker        TEXT    NOT NULL UNIQUE,
    security_name TEXT    NOT NULL,
    asset_class   TEXT    NOT NULL,
    sector        TEXT    NOT NULL,
    country       TEXT    NOT NULL
);

-- ----------------------------------------------------------------------------
-- Fact / time-series data
-- ----------------------------------------------------------------------------
CREATE TABLE prices (
    price_id    BIGINT PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES securities (security_id),
    price_date  DATE    NOT NULL,
    close_price NUMERIC(14, 4) NOT NULL CHECK (close_price > 0),
    CONSTRAINT uq_prices_security_date UNIQUE (security_id, price_date)
);

CREATE TABLE holdings (
    holding_id  BIGINT PRIMARY KEY,
    portfolio_id INTEGER NOT NULL REFERENCES portfolios (portfolio_id),
    security_id  INTEGER NOT NULL REFERENCES securities (security_id),
    as_of_date   DATE    NOT NULL,
    quantity     NUMERIC(18, 4) NOT NULL CHECK (quantity >= 0),
    CONSTRAINT uq_holdings_pf_sec_date UNIQUE (portfolio_id, security_id, as_of_date)
);

CREATE TABLE transactions (
    transaction_id   BIGINT PRIMARY KEY,
    portfolio_id     INTEGER NOT NULL REFERENCES portfolios (portfolio_id),
    security_id      INTEGER NOT NULL REFERENCES securities (security_id),
    transaction_date DATE    NOT NULL,
    transaction_type TEXT    NOT NULL CHECK (transaction_type IN ('BUY', 'SELL')),
    quantity         NUMERIC(18, 4) NOT NULL CHECK (quantity > 0),
    price            NUMERIC(14, 4) NOT NULL CHECK (price > 0)
);

CREATE TABLE benchmarks (
    benchmark_id   BIGINT PRIMARY KEY,
    benchmark_name TEXT    NOT NULL,
    benchmark_date DATE    NOT NULL,
    index_value    NUMERIC(14, 4) NOT NULL CHECK (index_value > 0),
    CONSTRAINT uq_benchmark_name_date UNIQUE (benchmark_name, benchmark_date)
);

-- ----------------------------------------------------------------------------
-- Indexes: every foreign key, plus the common filter columns used by the
-- dashboard (portfolio_id, security_id, and the various date columns).
-- ----------------------------------------------------------------------------
CREATE INDEX idx_prices_security        ON prices (security_id);
CREATE INDEX idx_prices_date            ON prices (price_date);
CREATE INDEX idx_prices_security_date   ON prices (security_id, price_date);

CREATE INDEX idx_holdings_portfolio     ON holdings (portfolio_id);
CREATE INDEX idx_holdings_security      ON holdings (security_id);
CREATE INDEX idx_holdings_date          ON holdings (as_of_date);
CREATE INDEX idx_holdings_pf_date       ON holdings (portfolio_id, as_of_date);

CREATE INDEX idx_txn_portfolio          ON transactions (portfolio_id);
CREATE INDEX idx_txn_security           ON transactions (security_id);
CREATE INDEX idx_txn_date               ON transactions (transaction_date);
CREATE INDEX idx_txn_pf_date            ON transactions (portfolio_id, transaction_date);

CREATE INDEX idx_benchmarks_name_date   ON benchmarks (benchmark_name, benchmark_date);
