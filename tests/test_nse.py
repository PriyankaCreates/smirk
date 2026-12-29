"""Parsing both NSE bhavcopy layouts, with small in-memory files (no network)."""
import io
import zipfile

import pandas as pd
import pytest

from smirkvol import nse

LEGACY = """INSTRUMENT,SYMBOL,EXPIRY_DT,STRIKE_PR,OPTION_TYP,OPEN,HIGH,LOW,CLOSE,SETTLE_PR,CONTRACTS,VAL_INLAKH,OPEN_INT,CHG_IN_OI,TIMESTAMP,
FUTIDX,NIFTY,26-Mar-2020,0,XX,7850.8,8189,7551,7581.55,7581.55,295519,1724234.6,11596800,-2814675,23-MAR-2020,
OPTIDX,NIFTY,26-Mar-2020,7500,PE,300,420,250,310.5,310.5,1200,100,5000,10,23-MAR-2020,
OPTIDX,NIFTY,26-Mar-2020,7700,CE,200,260,150,190.25,190.25,900,100,4000,10,23-MAR-2020,
OPTIDX,BANKNIFTY,26-Mar-2020,17000,CE,400,500,300,420,420,10,1,100,0,23-MAR-2020,
OPTSTK,INFY,26-Mar-2020,600,CE,10,12,9,11,11,5,1,100,0,23-MAR-2020,
"""

UDIFF = """TradDt,BizDt,Sgmt,Src,FinInstrmTp,FinInstrmId,ISIN,TckrSymb,SctySrs,XpryDt,FininstrmActlXpryDt,StrkPric,OptnTp,FinInstrmNm,OpnPric,HghPric,LwPric,ClsPric,LastPric,PrvsClsgPric,UndrlygPric,SttlmPric,OpnIntrst,ChngInOpnIntrst,TtlTradgVol,TtlTrfVal,TtlNbOfTxsExctd,SsnId,NewBrdLotQty,Rmks,Rsvd1,Rsvd2,Rsvd3,Rsvd4
2026-12-24,2026-12-24,FO,NSE,IDF,58875,,NIFTY,,2026-12-29,2026-12-29,,,NIFTY26DECFUT,25475.00,25515.80,25272.50,25309.80,25277.00,25502.20,25280.40,25309.80,8544705,-2314780,57754,95223187910.50,36923,F1,65,,,,,
2026-12-24,2026-12-24,FO,NSE,IDO,1,,NIFTY,,2026-12-29,2026-12-29,25000.00,PE,X,30,40,20,32.5,32,35,25280.40,32.5,100,0,500,1,1,F1,65,,,,,
2026-12-24,2026-12-24,FO,NSE,STO,2,,ABCAPITAL,,2026-12-29,2026-12-29,320.00,PE,X,0,0,0,0.2,0.2,0.2,401.85,0.01,21700,0,0,0,0,F1,1550,,,,,
"""


def zipped(text: str, name: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(name, text)
    return buf.getvalue()


def test_urls_switch_layout_on_8_july_2024():
    assert nse.bhavcopy_url("2024-07-05").endswith("/2024/JUL/fo05JUL2024bhav.csv.zip")
    assert nse.bhavcopy_url("2024-07-08").endswith("BhavCopy_NSE_FO_0_0_0_20240708_F_0000.csv.zip")


def test_legacy_layout():
    df = nse.parse_bhavcopy(zipped(LEGACY, "fo23MAR2020bhav.csv"), "2020-03-23")
    assert list(df.columns) == nse.COLUMNS
    assert set(df["symbol"]) == {"NIFTY"} and len(df) == 3
    fut = df[df["kind"] == "FUT"].iloc[0]
    assert fut["instrument"] == "IDF" and fut["close"] == 7581.55 and fut["expiry"] == pd.Timestamp("2020-03-26")
    put = df[df["kind"] == "PE"].iloc[0]
    assert put["strike"] == 7500 and put["contracts"] == 1200 and put["date"] == pd.Timestamp("2020-03-23")


def test_udiff_layout_and_all_symbols():
    content = zipped(UDIFF, "BhavCopy_NSE_FO_0_0_0_20261224_F_0000.csv")
    df = nse.parse_bhavcopy(content, "2026-12-24")
    assert len(df) == 2 and df["underlying"].iloc[0] == 25280.40
    assert df.loc[df["kind"] == "FUT", "strike"].iloc[0] == 0.0
    every = nse.parse_bhavcopy(content, "2026-12-24", symbols=None)
    assert set(every["symbol"]) == {"NIFTY", "ABCAPITAL"} and set(every["instrument"]) == {"IDF", "IDO", "STO"}


def test_layouts_give_identical_columns_and_types():
    a = nse.parse_bhavcopy(zipped(LEGACY, "a.csv"), "2020-03-23")
    b = nse.parse_bhavcopy(zipped(UDIFF, "b.csv"), "2026-12-24")
    assert list(a.columns) == list(b.columns)
    for c in ("date", "expiry"):
        assert a[c].dtype.kind == b[c].dtype.kind == "M"
    assert a["strike"].dtype == b["strike"].dtype == float


class FakeResponse:
    def __init__(self, status, content=b""):
        self.status_code, self.content = status, content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise nse.requests.HTTPError(str(self.status_code))


class FakeSession:
    def __init__(self, responses):
        self.responses, self.urls = list(responses), []

    def get(self, url, **kw):
        self.urls.append(url)
        return self.responses.pop(0)


def test_holiday_returns_none_and_file_is_parsed():
    assert nse.fetch_bhavcopy("2026-12-25", session=FakeSession([FakeResponse(404)])) is None
    s = FakeSession([FakeResponse(200, zipped(UDIFF, "x.csv"))])
    df = nse.fetch_bhavcopy("2026-12-24", session=s)
    assert len(df) == 2 and s.urls[0] == nse.bhavcopy_url("2026-12-24")


def test_persistent_failure_raises(monkeypatch):
    monkeypatch.setattr(nse.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError):
        nse.fetch_bhavcopy("2026-12-24", session=FakeSession([FakeResponse(500)] * 4), retries=3)
