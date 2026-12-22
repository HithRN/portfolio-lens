-- Portfolio value (AUM) for a portfolio as of a date.
--   value = SUM(quantity x latest close price) over current positions.
-- "Latest" = most recent holdings snapshot and most recent price on or before
-- the as-of date (DISTINCT ON picks the newest row per security).
-- Params: :portfolio_id, :as_of_date
WITH latest_holding AS (
    SELECT DISTINCT ON (h.security_id)
           h.security_id,
           h.quantity
    FROM holdings h
    WHERE h.portfolio_id = :portfolio_id
      AND h.as_of_date  <= :as_of_date
    ORDER BY h.security_id, h.as_of_date DESC
),
latest_price AS (
    SELECT DISTINCT ON (p.security_id)
           p.security_id,
           p.close_price
    FROM prices p
    WHERE p.price_date <= :as_of_date
    ORDER BY p.security_id, p.price_date DESC
)
SELECT
    COALESCE(SUM(lh.quantity * lp.close_price), 0) AS portfolio_value,
    COUNT(*)                                       AS position_count
FROM latest_holding lh
JOIN latest_price   lp ON lp.security_id = lh.security_id;
