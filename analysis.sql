-- Параметр :step задаёт ширину диапазона в USD.
-- Все суммы от миллиона входят в последнюю открытую группу.
WITH amounts AS (
    SELECT MIN(CAST(loan_amount / :step AS INTEGER) * :step, 1000000) AS lower_usd,
           action_taken
    FROM decisions
)
SELECT lower_usd, COUNT(*) AS decisions, SUM(action_taken = 3) AS denials
FROM amounts
GROUP BY lower_usd
ORDER BY lower_usd;
