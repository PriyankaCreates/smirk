"""SQLite storage for the bhavcopy rows and index levels.

The schema and the queries live as plain SQL files in ``smirkvol/sql``; this module only
opens the database, runs those files and converts columns to the types the rest of the
package expects. Uses the standard library's ``sqlite3``, so it needs nothing extra.
"""
from __future__ import annotations

import sqlite3
from importlib import resources
from pathlib import Path

import pandas as pd

FO_COLUMNS = ["symbol", "date", "expiry", "strike", "kind", "open", "high", "low", "close", "settle",
              "contracts", "oi", "underlying"]
DB_NAME = "smirk.db"


def sql(name: str) -> str:
    """The text of ``smirkvol/sql/<name>.sql``."""
    return resources.files("smirkvol").joinpath("sql", f"{name}.sql").read_text(encoding="utf-8")


def connect(path: str | Path, read_only: bool = False) -> sqlite3.Connection:
    """Open (and, unless read-only, create) the database and make sure the schema exists."""
    path = Path(path)
    if read_only:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(path)
        con.executescript(sql("schema"))
    return con


def _iso(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s).dt.strftime("%Y-%m-%d")


def insert_fo(con: sqlite3.Connection, df: pd.DataFrame, symbol: str = "NIFTY") -> int:
    """Insert bhavcopy rows (the frame returned by :func:`smirkvol.fetch_bhavcopy` or the cached
    parquet files). Rows without a ``symbol`` column are stored under ``symbol``. Existing rows
    for the same contract and day are replaced."""
    d = df.assign(symbol=df["symbol"] if "symbol" in df else symbol)[FO_COLUMNS].copy()
    d["date"], d["expiry"] = _iso(d["date"]), _iso(d["expiry"])
    d["underlying"] = pd.to_numeric(d["underlying"], errors="coerce")
    rows = d.astype(object).where(d.notna(), None).itertuples(index=False, name=None)
    with con:
        con.executemany(f"INSERT OR REPLACE INTO fo_bhavcopy ({', '.join(FO_COLUMNS)}) "
                        f"VALUES ({', '.join('?' * len(FO_COLUMNS))})", rows)
    return len(d)


def insert_index(con: sqlite3.Connection, idx: pd.DataFrame) -> int:
    """Insert daily index levels: a frame indexed by date with columns ``nifty`` and ``india_vix``."""
    d = idx[["nifty", "india_vix"]].copy()
    d.index = pd.to_datetime(d.index).strftime("%Y-%m-%d")
    rows = [(i, *(None if pd.isna(v) else float(v) for v in r)) for i, r in zip(d.index, d.to_numpy())]
    with con:
        con.executemany("INSERT OR REPLACE INTO index_daily (date, nifty, india_vix) VALUES (?, ?, ?)", rows)
    return len(rows)


def _fo_frame(con: sqlite3.Connection, query: str, params: dict) -> pd.DataFrame:
    df = pd.read_sql_query(query, con, params=params).drop(columns="symbol", errors="ignore")
    df["date"] = pd.to_datetime(df["date"])
    df["expiry"] = pd.to_datetime(df["expiry"])
    for c in ("strike", "open", "high", "low", "close", "settle", "underlying"):
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    for c in ("contracts", "oi"):
        df[c] = df[c].astype("int64")
    return df


def load_fo(con: sqlite3.Connection, years=None, symbol: str = "NIFTY") -> pd.DataFrame:
    """Bhavcopy rows of one underlying for the given calendar years (all if ``None``), in insertion order."""
    if years is None:
        start, end = "0000-01-01", "9999-12-31"
    else:
        start, end = f"{min(years)}-01-01", f"{max(years)}-12-31"
    df = _fo_frame(con, sql("load_fo"), {"symbol": symbol, "start": start, "end": end})
    if years is not None:
        df = df[df["date"].dt.year.isin(set(years))].reset_index(drop=True)
    return df


def surface_inputs(con: sqlite3.Connection, date, min_days: int = 2, max_days: int = 400,
                   symbol: str = "NIFTY") -> pd.DataFrame:
    """The rows :func:`smirkvol.build_day` needs for one day: futures plus options inside the window."""
    return _fo_frame(con, sql("surface_inputs"), {"symbol": symbol, "date": pd.Timestamp(date).strftime("%Y-%m-%d"),
                                                  "min_days": min_days, "max_days": max_days})


def trading_days(con: sqlite3.Connection, years=None, symbol: str = "NIFTY") -> list[pd.Timestamp]:
    days = pd.to_datetime(pd.read_sql_query("SELECT DISTINCT date FROM fo_bhavcopy WHERE symbol = ? ORDER BY date",
                                            con, params=(symbol,))["date"])
    if years is not None:
        days = days[days.dt.year.isin(set(years))]
    return list(days)


def load_index(con: sqlite3.Connection) -> pd.DataFrame:
    idx = pd.read_sql_query(sql("load_index"), con, parse_dates=["date"], index_col="date")
    return idx.astype(float).sort_index()


def coverage(con: sqlite3.Connection, symbol: str = "NIFTY") -> pd.DataFrame:
    """Trading days, listed expiries and traded strikes by year (``sql/coverage.sql``)."""
    return pd.read_sql_query(sql("coverage"), con, params={"symbol": symbol})
