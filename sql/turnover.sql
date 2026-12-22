-- Transaction-based turnover for a period.
--   numerator   = 0.5 x (buy notional + sell notional)   [traded value]
--   denominator = average daily portfolio value in the period
-- Conditional aggregation (CASE) splits buy/sell notional in one pass.
-- Params: :portfolio_id, :start_date, :end_date
WITH traded AS (
    SELECT
        COALESCE(SUM(CASE WHEN transaction_type = 'BUY'
                 THEN quantity * price ELSE 0 END), 0) AS buy_notional,
        COALESCE(SUM(CASE WHEN transaction_type = 'SELL'
                 THEN quantity * price ELSE 0 END), 0) AS sell_notional
    FROM transactions
    WHERE portfolio_id = :portfolio_id
      AND transaction_date BETWEEN :start_date AND :end_date
),
daily_value AS (
    SELECT h.as_of_date,
           SUM(h.quantity * p.close_price) AS value
    FROM holdings h
    JOIN prices p
      ON p.security_id = h.security_id
     AND p.price_date  = h.as_of_date
    WHERE h.portfolio_id = :portfolio_id
      AND h.as_of_date BETWEEN :start_date AND :end_date
    GROUP BY h.as_of_date
),
avg_value AS (
    SELECT AVG(value) AS average_portfolio_value FROM daily_value
)
SELECT
    t.buy_notional,
    t.sell_notional,
    0.5 * (t.buy_notional + t.sell_notional)            AS traded_notional,
    a.average_portfolio_value,
    0.5 * (t.buy_notional + t.sell_notional)
        / NULLIF(a.average_portfolio_value, 0)          AS turnover
FROM traded t
CROSS JOIN avg_value a;
