-- Monthly buy/sell activity summary for a portfolio over a period.
-- Uses date_trunc for the monthly bucket and conditional aggregation
-- (COUNT/SUM with FILTER and CASE) to split buys from sells in one scan.
-- Params: :portfolio_id, :start_date, :end_date
SELECT
    CAST(date_trunc('month', t.transaction_date) AS date) AS month,
    COUNT(*) FILTER (WHERE t.transaction_type = 'BUY')     AS buy_count,
    COUNT(*) FILTER (WHERE t.transaction_type = 'SELL')    AS sell_count,
    SUM(CASE WHEN t.transaction_type = 'BUY'
             THEN t.quantity * t.price ELSE 0 END)         AS buy_notional,
    SUM(CASE WHEN t.transaction_type = 'SELL'
             THEN t.quantity * t.price ELSE 0 END)         AS sell_notional,
    SUM(t.quantity * t.price)                              AS total_notional
FROM transactions t
WHERE t.portfolio_id = :portfolio_id
  AND t.transaction_date BETWEEN :start_date AND :end_date
GROUP BY CAST(date_trunc('month', t.transaction_date) AS date)
ORDER BY month;
