-- Smirk database: NSE F&O bhavcopy rows (NIFTY by default) and daily index levels.
-- Dates are ISO text (YYYY-MM-DD), which sorts and compares correctly in SQLite.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS fo_bhavcopy (
    symbol      TEXT    NOT NULL,           -- underlying, e.g. NIFTY or BANKNIFTY
    date        TEXT    NOT NULL,           -- trading day
    expiry      TEXT    NOT NULL,
    strike      REAL    NOT NULL,           -- 0 for futures
    kind        TEXT    NOT NULL CHECK (kind IN ('CE', 'PE', 'FUT')),
    open        REAL,
    high        REAL,
    low         REAL,
    close       REAL,                       -- VWAP of the last 30 minutes for F&O
    settle      REAL,
    contracts   INTEGER NOT NULL DEFAULT 0,
    oi          INTEGER NOT NULL DEFAULT 0,
    underlying  REAL,                       -- index level reported by NSE (UDiFF files only)
    PRIMARY KEY (symbol, date, expiry, strike, kind)
);

CREATE INDEX IF NOT EXISTS fo_by_expiry ON fo_bhavcopy (symbol, expiry, date);

CREATE TABLE IF NOT EXISTS index_daily (       -- NIFTY 50 and India VIX closes
    date       TEXT PRIMARY KEY,
    nifty      REAL,                        -- NIFTY 50 close
    india_vix  REAL                         -- India VIX close
);

-- One row per underlying, trading day and expiry: what traded and how much.
CREATE VIEW IF NOT EXISTS expiry_activity AS
SELECT symbol,
       date,
       expiry,
       CAST(julianday(expiry) - julianday(date) AS INTEGER)          AS dte,
       MAX(kind = 'FUT')                                              AS has_future,
       SUM(CASE WHEN kind <> 'FUT' AND contracts > 0 THEN 1 ELSE 0 END) AS traded_options,
       SUM(CASE WHEN kind <> 'FUT' THEN contracts ELSE 0 END)         AS option_contracts,
       SUM(CASE WHEN kind <> 'FUT' THEN oi ELSE 0 END)                AS option_oi
FROM fo_bhavcopy
GROUP BY symbol, date, expiry;
