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
import io
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

from _common import data_dir

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
UDIFF_START = pd.Timestamp("2024-07-08")
COLS = ["date", "expiry", "strike", "kind", "open", "high", "low", "close", "settle", "contracts", "oi", "underlying"]


def bhav_url(d: pd.Timestamp) -> str:
    if d >= UDIFF_START:
        return f"https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{d:%Y%m%d}_F_0000.csv.zip"
    mon = d.strftime("%b").upper()
    return f"https://archives.nseindia.com/content/historical/DERIVATIVES/{d:%Y}/{mon}/fo{d:%d}{mon}{d:%Y}bhav.csv.zip"


def parse_legacy(raw: pd.DataFrame) -> pd.DataFrame:
    raw = raw[(raw["SYMBOL"] == "NIFTY") & raw["INSTRUMENT"].isin(["OPTIDX", "FUTIDX"])]
    out = pd.DataFrame({
        "date": pd.to_datetime(raw["TIMESTAMP"], format="%d-%b-%Y"),
        "expiry": pd.to_datetime(raw["EXPIRY_DT"], format="%d-%b-%Y"),
        "strike": raw["STRIKE_PR"].astype(float),
        "kind": raw["OPTION_TYP"].replace({"XX": "FUT"}),
        "open": raw["OPEN"], "high": raw["HIGH"], "low": raw["LOW"],
        "close": raw["CLOSE"], "settle": raw["SETTLE_PR"],
        "contracts": raw["CONTRACTS"], "oi": raw["OPEN_INT"], "underlying": float("nan"),
    })
    return out


def parse_udiff(raw: pd.DataFrame) -> pd.DataFrame:
    raw = raw[(raw["TckrSymb"] == "NIFTY") & raw["FinInstrmTp"].isin(["IDO", "IDF"])]
    kind = raw["OptnTp"].where(raw["FinInstrmTp"] == "IDO", "FUT")
    out = pd.DataFrame({
        "date": pd.to_datetime(raw["TradDt"]),
        "expiry": pd.to_datetime(raw["XpryDt"]),
        "strike": raw["StrkPric"].fillna(0).astype(float),
        "kind": kind,
        "open": raw["OpnPric"], "high": raw["HghPric"], "low": raw["LwPric"],
        "close": raw["ClsPric"], "settle": raw["SttlmPric"],
        "contracts": raw["TtlTradgVol"], "oi": raw["OpnIntrst"], "underlying": raw["UndrlygPric"],
    })
    return out


def fetch_day(d: pd.Timestamp, session: requests.Session, tries: int = 4) -> pd.DataFrame | None:
    url = bhav_url(d)
    for k in range(tries):
        try:
            r = session.get(url, headers=UA, timeout=40)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                raw = pd.read_csv(z.open(z.namelist()[0]), low_memory=False)
            raw.columns = [c.strip() for c in raw.columns]
            df = parse_udiff(raw) if d >= UDIFF_START else parse_legacy(raw)
            return df[COLS]
        except Exception:  # network hiccup or a truncated file: back off and retry
            time.sleep(2 + 3 * k)
    print(f"  gave up on {d:%Y-%m-%d}")
    return None


def yahoo_daily(symbol: str, start: str) -> pd.Series:
    t0 = int(pd.Timestamp(start).timestamp())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?period1={t0}&period2={int(time.time())}&interval=1d"
    js = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=40).json()["chart"]["result"][0]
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
    session = requests.Session()
    for year in sorted(set(days.year)):
        path = out / f"nifty_fo_{year}.parquet"
        yd = days[days.year == year]
        have = pd.read_parquet(path) if path.exists() else pd.DataFrame(columns=COLS)
        todo = [d for d in yd if d not in set(pd.to_datetime(have["date"]).unique())]
        if not todo:
            continue
        print(f"{year}: fetching {len(todo)} days")
        with ThreadPoolExecutor(a.workers) as ex:
            got = [g for g in ex.map(lambda d: fetch_day(d, session), todo) if g is not None]
        df = pd.concat([have] + got, ignore_index=True) if got else have
        df = df.drop_duplicates(["date", "expiry", "strike", "kind"]).sort_values(["date", "expiry", "kind", "strike"])
        df.to_parquet(path, index=False)
        print(f"{year}: {df['date'].nunique()} days saved")


if __name__ == "__main__":
    main()
