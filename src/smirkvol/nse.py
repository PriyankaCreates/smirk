"""Download and parse NSE F&O bhavcopies (end-of-day derivatives files).

NSE publishes one file per trading day, in two layouts:

* the legacy file, e.g. ``fo05JUL2024bhav.csv.zip``, up to 5 July 2024
* the UDiFF file, e.g. ``BhavCopy_NSE_FO_0_0_0_20240708_F_0000.csv.zip``, from 8 July 2024

:func:`fetch_bhavcopy` returns either one as the same tidy table, with one row
per contract. Nothing is bundled with this package: every file is downloaded
from NSE's public archive on your own machine, subject to NSE's terms of use.
"""
from __future__ import annotations

import io
import time
import zipfile
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

UDIFF_START = pd.Timestamp("2024-07-08")
COLUMNS = ["date", "symbol", "instrument", "expiry", "strike", "kind", "open", "high", "low", "close",
           "settle", "contracts", "oi", "underlying"]
_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
# legacy instrument codes -> UDiFF codes
_LEGACY_TYPES = {"OPTIDX": "IDO", "FUTIDX": "IDF", "OPTSTK": "STO", "FUTSTK": "STF"}


def bhavcopy_url(date) -> str:
    """Archive URL of the F&O bhavcopy for ``date``, in whichever layout NSE used that day."""
    d = pd.Timestamp(date)
    if d >= UDIFF_START:
        return f"https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{d:%Y%m%d}_F_0000.csv.zip"
    mon = d.strftime("%b").upper()
    return f"https://archives.nseindia.com/content/historical/DERIVATIVES/{d:%Y}/{mon}/fo{d:%d}{mon}{d:%Y}bhav.csv.zip"


def _select(symbols: Iterable[str] | None, sym: pd.Series) -> pd.Series:
    return pd.Series(True, index=sym.index) if symbols is None else sym.isin(set(symbols))


def parse_legacy(raw: pd.DataFrame, symbols: Iterable[str] | None = ("NIFTY",)) -> pd.DataFrame:
    """Tidy a legacy-layout bhavcopy (columns INSTRUMENT, SYMBOL, EXPIRY_DT, ...)."""
    raw = raw.rename(columns=str.strip)
    raw = raw[raw["INSTRUMENT"].isin(list(_LEGACY_TYPES)) & _select(symbols, raw["SYMBOL"])]
    return pd.DataFrame({
        "date": pd.to_datetime(raw["TIMESTAMP"], format="%d-%b-%Y"),
        "symbol": raw["SYMBOL"],
        "instrument": raw["INSTRUMENT"].map(_LEGACY_TYPES),
        "expiry": pd.to_datetime(raw["EXPIRY_DT"], format="%d-%b-%Y"),
        "strike": raw["STRIKE_PR"].astype(float),
        "kind": raw["OPTION_TYP"].replace({"XX": "FUT"}),
        "open": raw["OPEN"], "high": raw["HIGH"], "low": raw["LOW"],
        "close": raw["CLOSE"], "settle": raw["SETTLE_PR"],
        "contracts": raw["CONTRACTS"], "oi": raw["OPEN_INT"], "underlying": float("nan"),
    })[COLUMNS].reset_index(drop=True)


def parse_udiff(raw: pd.DataFrame, symbols: Iterable[str] | None = ("NIFTY",)) -> pd.DataFrame:
    """Tidy a UDiFF-layout bhavcopy (columns TradDt, TckrSymb, FinInstrmTp, ...)."""
    raw = raw.rename(columns=str.strip)
    raw = raw[raw["FinInstrmTp"].isin(list(_LEGACY_TYPES.values())) & _select(symbols, raw["TckrSymb"])]
    is_fut = raw["FinInstrmTp"].isin(["IDF", "STF"])
    return pd.DataFrame({
        "date": pd.to_datetime(raw["TradDt"]),
        "symbol": raw["TckrSymb"],
        "instrument": raw["FinInstrmTp"],
        "expiry": pd.to_datetime(raw["XpryDt"]),
        "strike": pd.to_numeric(raw["StrkPric"], errors="coerce").fillna(0.0).astype(float),
        "kind": raw["OptnTp"].where(~is_fut, "FUT"),
        "open": raw["OpnPric"], "high": raw["HghPric"], "low": raw["LwPric"],
        "close": raw["ClsPric"], "settle": raw["SttlmPric"],
        "contracts": raw["TtlTradgVol"], "oi": raw["OpnIntrst"],
        "underlying": pd.to_numeric(raw["UndrlygPric"], errors="coerce"),
    })[COLUMNS].reset_index(drop=True)


def parse_bhavcopy(content: bytes, date, symbols: Iterable[str] | None = ("NIFTY",)) -> pd.DataFrame:
    """Parse the zipped bytes of one bhavcopy file."""
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        raw = pd.read_csv(z.open(z.namelist()[0]), low_memory=False)
    return parse_udiff(raw, symbols) if pd.Timestamp(date) >= UDIFF_START else parse_legacy(raw, symbols)


def fetch_bhavcopy(date, symbols: Iterable[str] | None = ("NIFTY",), session: requests.Session | None = None,
                   retries: int = 3, timeout: float = 40.0) -> pd.DataFrame | None:
    """Download one day's F&O bhavcopy and return the rows for ``symbols``.

    ``symbols=None`` keeps every underlying. Returns ``None`` when NSE has no
    file for that date (a holiday or weekend).

    >>> df = fetch_bhavcopy("2025-06-16", symbols=["NIFTY"])          # doctest: +SKIP
    >>> df[df["kind"] == "FUT"][["expiry", "close"]]                  # doctest: +SKIP
    """
    s = session or requests.Session()
    url = bhavcopy_url(date)
    last_err: Exception | None = None
    for k in range(retries + 1):
        try:
            r = s.get(url, headers=_UA, timeout=timeout)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return parse_bhavcopy(r.content, date, symbols)
        except (requests.RequestException, zipfile.BadZipFile) as e:   # network hiccup or truncated file
            last_err = e
            time.sleep(2 + 3 * k)
    raise RuntimeError(f"could not download the bhavcopy for {pd.Timestamp(date):%Y-%m-%d}: {last_err}")


def fetch_range(start, end, symbols: Iterable[str] | None = ("NIFTY",), workers: int = 3,
                days: Iterable | None = None) -> pd.DataFrame:
    """Download every bhavcopy between ``start`` and ``end`` (inclusive) and stack them.

    Weekdays without a file (exchange holidays) are skipped. Pass ``days`` to
    fetch an exact list of dates instead. Keep ``workers`` small; NSE throttles.
    """
    todo = list(pd.DatetimeIndex(days)) if days is not None else list(pd.bdate_range(start, end))
    session = requests.Session()
    with ThreadPoolExecutor(max(1, workers)) as ex:
        parts = [p for p in ex.map(lambda d: fetch_bhavcopy(d, symbols, session), todo) if p is not None]
    if not parts:
        return pd.DataFrame(columns=COLUMNS)
    return pd.concat(parts, ignore_index=True).sort_values(["date", "symbol", "expiry", "kind", "strike"]).reset_index(drop=True)
