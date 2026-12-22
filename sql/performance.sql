-- Daily portfolio value, daily return (LAG), and cumulative return.
-- Daily value = SUM(quantity x close price) using the snapshot for that day.
-- Daily return uses LAG(value); cumulative return compounds the daily returns
-- with a log-sum window: EXP(SUM(LN(1+r)) OVER (ORDER BY date)) - 1.
-- Params: :portfolio_id, :start_date, :end_date
WITH daily_value AS (
    SELECT h.as_of_date AS d,
           SUM(h.quantity * p.close_price) AS value
    FROM holdings h
    JOIN prices p
      ON p.security_id = h.security_id
     AND p.price_date  = h.as_of_date
    WHERE h.portfolio_id = :portfolio_id
      AND h.as_of_date BETWEEN :start_date AND :end_date
    GROUP BY h.as_of_date
),
with_return AS (
    SELECT d,
           value,
           value / NULLIF(LAG(value) OVER (ORDER BY d), 0) - 1 AS daily_return
    FROM daily_value
)
SELECT
    d AS date,
    value AS portfolio_value,
    daily_return,
    EXP(SUM(LN(1 + COALESCE(daily_return, 0))) OVER (ORDER BY d)) - 1
        AS cumulative_return
FROM with_return
ORDER BY d;
