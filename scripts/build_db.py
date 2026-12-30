"""Load the cached bhavcopy extracts and index levels into $SMIRK_DATA_DIR/smirk.db (SQLite).

The schema is smirkvol/sql/schema.sql. Rerunning replaces rows for the same contract and day,
so it is safe after every download. Also writes results/data_coverage.csv and .md from sql/coverage.sql.

    python scripts/build_db.py
"""
from __future__ import annotations

import time

import pandas as pd

from _common import ROOT, data_dir
from smirkvol import db
from smirkvol.data import db_path, load_fo_parquet


def coverage_table(c: pd.DataFrame) -> str:
    out = pd.DataFrame({
        "year": c["year"].astype(str),
        "trading days": c["trading_days"].astype(int).astype(str),
        "expiries listed (avg)": c["avg_expiries_listed"].map("{:.1f}".format),
        "options traded per day (avg)": c["avg_traded_options"].map("{:,.0f}".format),
        "option contracts per day, millions (avg)": c["avg_contracts_millions"].map("{:.1f}".format),
        "days without India VIX close": c["days_missing_india_vix"].astype(int).astype(str)})
    return out.to_markdown(index=False, colalign=["left"] + ["right"] * 5, disable_numparse=True)


def main() -> None:
    t0 = time.time()
    con = db.connect(db_path(data_dir()))
    years = sorted(int(f.stem[-4:]) for f in data_dir().glob("nifty_fo_*.parquet"))
    for y in years:
        n = db.insert_fo(con, load_fo_parquet(data_dir(), [y]))
        print(f"{y}: {n:,} rows")
    idx = pd.read_csv(data_dir() / "index_daily.csv", parse_dates=["date"], index_col="date")
    print(f"index levels: {db.insert_index(con, idx):,} days")
    con.execute("ANALYZE")
    cov = db.coverage(con)
    con.close()
    (ROOT / "results").mkdir(exist_ok=True)
    cov.to_csv(ROOT / "results" / "data_coverage.csv", index=False)
    md = coverage_table(cov)
    (ROOT / "results" / "data_coverage.md").write_text(md + "\n")
    print(md)
    print(f"built {db_path(data_dir())} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
