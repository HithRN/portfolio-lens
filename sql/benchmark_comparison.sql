-- Portfolio vs benchmark cumulative return, aligned by date (INNER JOIN keeps
-- only dates present in both series). Each series is rebased to its first
-- in-range observation with FIRST_VALUE().
-- Params: :portfolio_id, :benchmark_name, :start_date, :end_date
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
pf AS (
    SELECT d,
           value / NULLIF(FIRST_VALUE(value) OVER (ORDER BY d), 0) - 1
               AS portfolio_cumulative_return
    FROM daily_value
),
bm AS (
    SELECT benchmark_date AS d,
           index_value
               / NULLIF(FIRST_VALUE(index_value) OVER (ORDER BY benchmark_date), 0)
               - 1 AS benchmark_cumulative_return
    FROM benchmarks
    WHERE benchmark_name = :benchmark_name
      AND benchmark_date BETWEEN :start_date AND :end_date
)
SELECT pf.d AS date,
       pf.portfolio_cumulative_return,
       bm.benchmark_cumulative_return
FROM pf
JOIN bm ON bm.d = pf.d
ORDER BY pf.d;
