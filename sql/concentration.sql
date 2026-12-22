-- Concentration metrics for a portfolio as of a date:
--   largest single-position weight (+ its ticker), and the combined weight of
--   the top-5 and top-10 positions. ROW_NUMBER ranks positions by market value;
--   FILTER restricts the SUM to the top-N ranks.
-- Params: :portfolio_id, :as_of_date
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
    SELECT s.ticker,
           lh.quantity * lp.close_price AS market_value
    FROM latest_holding lh
    JOIN latest_price   lp ON lp.security_id = lh.security_id
    JOIN securities     s  ON s.security_id  = lh.security_id
),
weighted AS (
    SELECT ticker,
           market_value / NULLIF(SUM(market_value) OVER (), 0) AS weight,
           ROW_NUMBER() OVER (ORDER BY market_value DESC)      AS rn
    FROM positions
)
SELECT
    COUNT(*)                                    AS position_count,
    MAX(weight)                                 AS largest_position_weight,
    (SELECT ticker FROM weighted WHERE rn = 1)  AS largest_position_ticker,
    SUM(weight) FILTER (WHERE rn <= 5)          AS top5_weight,
    SUM(weight) FILTER (WHERE rn <= 10)         AS top10_weight
FROM weighted;
