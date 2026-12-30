-- All bhavcopy rows of one underlying for a range of days, in load order. :start and :end are inclusive ISO dates.
SELECT date, expiry, strike, kind, open, high, low, close, settle, contracts, oi, underlying
FROM fo_bhavcopy
WHERE symbol = :symbol
  AND date BETWEEN :start AND :end
ORDER BY rowid;
