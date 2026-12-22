-- Top-N holdings for a portfolio, ranked by market value with ROW_NUMBER().
-- Weight is each position's share of total portfolio value (windowed SUM).
-- Params: :portfolio_id, :as_of_date, :top_n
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
    SELECT s.security_id, s.ticker, s.security_name, s.asset_class, s.sector,
           lh.quantity,
           lp.close_price,
           lh.quantity * lp.close_price AS market_value
    FROM latest_holding lh
    JOIN latest_price   lp ON lp.security_id = lh.security_id
    JOIN securities     s  ON s.security_id  = lh.security_id
),
ranked AS (
    SELECT ticker, security_name, asset_class, sector, quantity,
           close_price, market_value,
           market_value / NULLIF(SUM(market_value) OVER (), 0) AS weight,
           ROW_NUMBER() OVER (ORDER BY market_value DESC)      AS rank
    FROM positions
)
SELECT rank, ticker, security_name, asset_class, sector,
       quantity, close_price, market_value, weight
FROM ranked
WHERE rank <= :top_n
ORDER BY rank;
