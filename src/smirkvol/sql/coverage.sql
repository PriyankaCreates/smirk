-- Data coverage by year: trading days, expiries listed, and how much of the option chain traded.
WITH per_day AS (
    SELECT date,
           COUNT(DISTINCT expiry)                                   AS expiries,
           SUM(has_future)                                          AS monthly_expiries,
           SUM(traded_options)                                      AS traded_options,
           SUM(option_contracts)                                    AS option_contracts
    FROM expiry_activity
    WHERE symbol = :symbol
    GROUP BY date
)
SELECT substr(p.date, 1, 4)                                         AS year,
       COUNT(*)                                                     AS trading_days,
       ROUND(AVG(p.expiries), 1)                                    AS avg_expiries_listed,
       ROUND(AVG(p.monthly_expiries), 1)                            AS avg_monthly_expiries,
       ROUND(AVG(p.traded_options), 0)                              AS avg_traded_options,
       ROUND(AVG(p.option_contracts) / 1e6, 2)                      AS avg_contracts_millions,
       SUM(i.nifty IS NULL)                                         AS days_missing_nifty_close,
       SUM(i.india_vix IS NULL)                                     AS days_missing_india_vix
FROM per_day AS p
LEFT JOIN index_daily AS i ON i.date = p.date
GROUP BY year
ORDER BY year;
