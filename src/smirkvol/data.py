"""Loading the NSE bhavcopy rows and index levels.

The pipeline reads from the SQLite database ``smirk.db`` in the data directory (built by
``scripts/build_db.py``). If there is no database yet, the per-year parquet cache is used.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import db


def db_path(data_dir: Path) -> Path:
    return Path(data_dir) / db.DB_NAME


def load_fo(data_dir: Path, years=None) -> pd.DataFrame:
    path = db_path(data_dir)
    if path.exists():
        con = db.connect(path, read_only=True)
        try:
            return db.load_fo(con, years)
        finally:
            con.close()
    return load_fo_parquet(data_dir, years)


def load_fo_parquet(data_dir: Path, years=None) -> pd.DataFrame:
    files = sorted(Path(data_dir).glob("nifty_fo_*.parquet"))
    if years is not None:
        files = [f for f in files if int(f.stem[-4:]) in set(years)]
    if not files:
        raise FileNotFoundError(f"no nifty_fo_*.parquet in {data_dir}; run scripts/download_data.py")
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    df["date"] = pd.to_datetime(df["date"])
    df["expiry"] = pd.to_datetime(df["expiry"])
    df["underlying"] = pd.to_numeric(df["underlying"], errors="coerce")
    return df


def load_index(data_dir: Path) -> pd.DataFrame:
    path = db_path(data_dir)
    if path.exists():
        con = db.connect(path, read_only=True)
        try:
            return db.load_index(con)
        finally:
            con.close()
    idx = pd.read_csv(Path(data_dir) / "index_daily.csv", parse_dates=["date"], index_col="date")
    return idx.sort_index()


def days_to_expiry(date: pd.Series, expiry: pd.Series) -> pd.Series:
    """Calendar days from the 15:30 close to expiry at 15:30 (both are end of day)."""
    return (expiry - date).dt.days


def monthly_expiries(day: pd.DataFrame) -> list[pd.Timestamp]:
    """Monthly expiries are the ones that also have a futures contract."""
    return sorted(day.loc[day["kind"] == "FUT", "expiry"].unique())


def log_returns(close: pd.Series) -> pd.Series:
    return np.log(close).diff().dropna()
