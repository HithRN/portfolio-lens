-- Single-security drilldown WITHIN a portfolio as of a date: current quantity,
-- latest price, market value, and the security's weight in the portfolio.
-- The portfolio total is computed via a correlated subquery over the same
-- latest-snapshot / latest-price logic (LEFT JOIN so a not-held security still
-- returns a row with zero position rather than nothing).
-- Params: :portfolio_id, :security_id, :as_of_date
WITH latest_holding AS (
    SELECT DISTINCT ON (h.security_id) h.security_id, h.quantity
    FROM holdings h
    WHERE h.portfolio_id = :portfolio_id
      AND h.as_of_date  <= :as_of_date
    ORDER BY h.security_id, h.as_of_date DESC
),
latest_price AS (
    SELECT DISTINCT ON (p.security_id) p.security_id, p.close_price
    FROM prices p
    WHERE p.price_date <= :as_of_date
    ORDER BY p.security_id, p.price_date DESC
),
positions AS (
    SELECT lh.security_id,
           lh.quantity,
           lp.close_price,
           lh.quantity * lp.close_price AS market_value
    FROM latest_holding lh
    JOIN latest_price   lp ON lp.security_id = lh.security_id
),
portfolio_total AS (
    SELECT SUM(market_value) AS total_value FROM positions
)
SELECT
    s.ticker,
    s.security_name,
    s.asset_class,
    s.sector,
    s.country,
    COALESCE(pos.quantity, 0)                              AS quantity,
    lp.close_price                                         AS latest_price,
    COALESCE(pos.market_value, 0)                          AS market_value,
    COALESCE(pos.market_value, 0)
        / NULLIF((SELECT total_value FROM portfolio_total), 0) AS portfolio_weight
FROM securities s
LEFT JOIN positions   pos ON pos.security_id = s.security_id
LEFT JOIN latest_price lp  ON lp.security_id  = s.security_id
WHERE s.security_id = :security_id;
