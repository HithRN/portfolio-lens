-- Transaction history for a single security within a portfolio (Security
-- Explorer). LEFT-JOIN-free straight filter; ordered chronologically.
-- Params: :portfolio_id, :security_id, :start_date, :end_date
SELECT
    t.transaction_date,
    t.transaction_type,
    t.quantity,
    t.price,
    t.quantity * t.price AS notional
FROM transactions t
WHERE t.portfolio_id = :portfolio_id
  AND t.security_id  = :security_id
  AND t.transaction_date BETWEEN :start_date AND :end_date
ORDER BY t.transaction_date, t.transaction_id;
