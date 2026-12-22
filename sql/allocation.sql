-- Allocation by asset class AND by sector in a single result set.
-- Each dimension's weights are computed at the DB layer with a windowed
-- SUM() OVER (PARTITION BY dimension). Filter on the `dimension` column in the
-- app to get either breakdown.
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
    SELECT s.asset_class,
           s.sector,
           lh.quantity * lp.close_price AS market_value
    FROM latest_holding lh
    JOIN latest_price   lp ON lp.security_id = lh.security_id
    JOIN securities     s  ON s.security_id  = lh.security_id
),
by_asset AS (
    SELECT 'Asset Class' AS dimension, asset_class AS category,
           SUM(market_value) AS market_value
    FROM positions GROUP BY asset_class
),
by_sector AS (
    SELECT 'Sector' AS dimension, sector AS category,
           SUM(market_value) AS market_value
    FROM positions GROUP BY sector
),
combined AS (
    SELECT * FROM by_asset
    UNION ALL
    SELECT * FROM by_sector
)
SELECT
    dimension,
    category,
    market_value,
    market_value
        / NULLIF(SUM(market_value) OVER (PARTITION BY dimension), 0) AS weight
FROM combined
ORDER BY dimension, market_value DESC;
