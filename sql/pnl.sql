-- Profit & Loss using a WEIGHTED-AVERAGE COST (WAC) convention (long-only v1).
--   WAC             = SUM(buy_qty x buy_price) / SUM(buy_qty)   per security
--   current_qty     = SUM(buy_qty) - SUM(sell_qty)
--   cost_basis      = current_qty x WAC
--   market_value    = current_qty x latest_price
--   unrealized_pnl  = market_value - cost_basis
--   realized_pnl    = sell_proceeds - (sell_qty x WAC)
-- Sells are assumed executed at the prevailing WAC, so they do not change the
-- average cost of the remaining shares. Returns one row per held security.
-- Params: :portfolio_id, :as_of_date
WITH buys AS (
    SELECT security_id,
           SUM(quantity)          AS buy_qty,
           SUM(quantity * price)  AS buy_cost
    FROM transactions
    WHERE portfolio_id = :portfolio_id
      AND transaction_type = 'BUY'
      AND transaction_date <= :as_of_date
    GROUP BY security_id
),
sells AS (
    SELECT security_id,
           SUM(quantity)          AS sell_qty,
           SUM(quantity * price)  AS sell_proceeds
    FROM transactions
    WHERE portfolio_id = :portfolio_id
      AND transaction_type = 'SELL'
      AND transaction_date <= :as_of_date
    GROUP BY security_id
),
latest_price AS (
    SELECT DISTINCT ON (security_id) security_id, close_price
    FROM prices
    WHERE price_date <= :as_of_date
    ORDER BY security_id, price_date DESC
),
position AS (
    SELECT b.security_id,
           b.buy_qty,
           b.buy_cost / NULLIF(b.buy_qty, 0)         AS avg_cost,
           COALESCE(s.sell_qty, 0)                    AS sell_qty,
           COALESCE(s.sell_proceeds, 0)               AS sell_proceeds,
           b.buy_qty - COALESCE(s.sell_qty, 0)        AS current_qty
    FROM buys b
    LEFT JOIN sells s ON s.security_id = b.security_id
)
SELECT
    sec.ticker,
    sec.security_name,
    p.current_qty,
    p.avg_cost,
    lp.close_price                                        AS latest_price,
    p.current_qty * lp.close_price                        AS market_value,
    p.current_qty * p.avg_cost                            AS cost_basis,
    p.current_qty * lp.close_price
        - p.current_qty * p.avg_cost                      AS unrealized_pnl,
    p.sell_proceeds - p.sell_qty * p.avg_cost             AS realized_pnl
FROM position p
JOIN securities   sec ON sec.security_id = p.security_id
JOIN latest_price lp  ON lp.security_id  = p.security_id
WHERE p.current_qty > 0
ORDER BY unrealized_pnl DESC;
