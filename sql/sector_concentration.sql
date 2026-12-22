-- Sectors whose portfolio weight EXCEEDS a user-selected threshold.
-- Demonstrates GROUP BY + HAVING against a subquery total.
-- Params: :portfolio_id, :as_of_date, :threshold  (e.g. 0.20 for 20%)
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
    SELECT s.sector,
           lh.quantity * lp.close_price AS market_value
    FROM latest_holding lh
    JOIN latest_price   lp ON lp.security_id = lh.security_id
    JOIN securities     s  ON s.security_id  = lh.security_id
)
SELECT
    sector,
    SUM(market_value) AS market_value,
    SUM(market_value) / (SELECT SUM(market_value) FROM positions) AS weight
FROM positions
GROUP BY sector
HAVING SUM(market_value) / (SELECT SUM(market_value) FROM positions) > :threshold
ORDER BY weight DESC;
