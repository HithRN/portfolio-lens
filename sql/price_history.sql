-- Daily close-price history for a single security over a period, with the
-- day-over-day return (LAG) for the Security Explorer price chart.
-- Params: :security_id, :start_date, :end_date
SELECT
    p.price_date AS date,
    p.close_price,
    p.close_price / NULLIF(LAG(p.close_price) OVER (ORDER BY p.price_date), 0) - 1
        AS daily_return
FROM prices p
WHERE p.security_id = :security_id
  AND p.price_date BETWEEN :start_date AND :end_date
ORDER BY p.price_date;
