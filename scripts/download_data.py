"""Download NSE F&O bhavcopies and keep the NIFTY index options and futures.

NSE publishes one end-of-day file per trading day. Two formats exist:
  * the legacy file (fo05JUL2024bhav.csv.zip), used up to 5 July 2024
  * the UDiFF file (BhavCopy_NSE_FO_0_0_0_20240708_F_0000.csv.zip), from 8 July 2024

Both are reduced to one tidy table and saved as one parquet file per year in
$SMIRK_DATA_DIR (default ./data). India VIX and the NIFTY 50 index level come
from Yahoo Finance and are saved next to them.

    python scripts/download_data.py --start 2019-01-01
"""
from __future__ import annotations

import argparse
import time

import pandas as pd
import requests

from _common import data_dir
from smirkvol.nse import COLUMNS, fetch_range

UA = {"User-Agent": "Mozilla/5.0"}


def yahoo_daily(symbol: str, start: str) -> pd.Series:
    t0 = int(pd.Timestamp(start).timestamp())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?period1={t0}&period2={int(time.time())}&interval=1d"
    js = requests.get(url, headers=UA, timeout=40).json()["chart"]["result"][0]
    idx = pd.to_datetime(js["timestamp"], unit="s", utc=True).tz_convert("Asia/Kolkata").normalize().tz_localize(None)
    s = pd.Series(js["indicators"]["quote"][0]["close"], index=idx, name=symbol).dropna()
    s = s[~s.index.duplicated(keep="last")]
    # drop today's bar while the session may still be open (NSE closes 15:30 IST)
    now = pd.Timestamp.now(tz="Asia/Kolkata")
    if now.hour * 60 + now.minute < 16 * 60 + 30:
        s = s[s.index < now.normalize().tz_localize(None)]
    return s


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2019-01-01")
    ap.add_argument("--end", default=None)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    out = data_dir()
    out.mkdir(parents=True, exist_ok=True)

    nifty = yahoo_daily("%5ENSEI", a.start)
    vix = yahoo_daily("%5EINDIAVIX", a.start)
    pd.DataFrame({"nifty": nifty, "india_vix": vix}).rename_axis("date").to_csv(out / "index_daily.csv")
    print(f"index data: {len(nifty)} NIFTY days, {len(vix)} VIX days")

    days = nifty.index
    if a.end:
        days = days[days <= pd.Timestamp(a.end)]
    for year in sorted(set(days.year)):
        path = out / f"nifty_fo_{year}.parquet"
        yd = days[days.year == year]
        have = pd.read_parquet(path) if path.exists() else pd.DataFrame(columns=COLUMNS)
        todo = [d for d in yd if d not in set(pd.to_datetime(have["date"]).unique())]
        if not todo:
            continue
        print(f"{year}: fetching {len(todo)} days")
        got = fetch_range(None, None, symbols=["NIFTY"], workers=a.workers, days=todo)
        df = pd.concat([have, got], ignore_index=True) if len(got) else have
        df = df.drop_duplicates(["date", "expiry", "strike", "kind"]).sort_values(["date", "expiry", "kind", "strike"])
        df.to_parquet(path, index=False)
        print(f"{year}: {df['date'].nunique()} days saved")


if __name__ == "__main__":
    main()
