-- Filterable transaction detail for a portfolio over a period, joined to the
-- security master for readable ticker/name. Feeds the Transactions table + CSV.
-- Params: :portfolio_id, :start_date, :end_date
SELECT
    t.transaction_date,
    s.ticker,
    s.security_name,
    s.asset_class,
    t.transaction_type,
    t.quantity,
    t.price,
    t.quantity * t.price AS notional
FROM transactions t
JOIN securities s ON s.security_id = t.security_id
WHERE t.portfolio_id = :portfolio_id
  AND t.transaction_date BETWEEN :start_date AND :end_date
ORDER BY t.transaction_date, t.transaction_id;
