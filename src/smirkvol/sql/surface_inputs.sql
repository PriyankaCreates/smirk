-- Contracts the surface can use on one day, with days to expiry: every futures row (for the
-- forward curve) and every option row inside the expiry window. The surface code does the
-- price-dependent steps (parity forward, out-of-the-money filter, arbitrage cleaning) itself.
SELECT f.date, f.expiry, f.strike, f.kind, f.open, f.high, f.low, f.close, f.settle,
       f.contracts, f.oi, f.underlying
FROM fo_bhavcopy AS f
WHERE f.symbol = :symbol
  AND f.date = :date
  AND (f.kind = 'FUT'
       OR CAST(julianday(f.expiry) - julianday(f.date) AS INTEGER) BETWEEN :min_days AND :max_days)
ORDER BY f.rowid;
