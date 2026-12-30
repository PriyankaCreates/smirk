import pandas as pd

from smirkvol import db
from smirkvol.data import load_fo, load_index


def _rows():
    d = pd.Timestamp("2025-06-16")
    rows = []
    for exp, dte in ((pd.Timestamp("2025-06-19"), 3), (pd.Timestamp("2025-06-26"), 10), (pd.Timestamp("2026-12-31"), 563)):
        rows.append(dict(date=d, expiry=exp, strike=0.0, kind="FUT", open=1, high=1, low=1, close=24_900.0 + dte,
                         settle=1, contracts=10, oi=100, underlying=None))
        for k, kind in ((24_800.0, "PE"), (25_000.0, "CE")):
            rows.append(dict(date=d, expiry=exp, strike=k, kind=kind, open=1, high=1, low=1, close=50.0, settle=50.0,
                             contracts=7 if dte < 400 else 0, oi=5, underlying=24_850.5))
    return pd.DataFrame(rows)


def test_round_trip_and_queries(tmp_path):
    con = db.connect(tmp_path / db.DB_NAME)
    assert db.insert_fo(con, _rows()) == 9
    assert db.insert_fo(con, _rows()) == 9          # rerun replaces, does not duplicate
    db.insert_fo(con, _rows().assign(symbol="BANKNIFTY"))   # another underlying, same contracts
    idx = pd.DataFrame({"nifty": [24_850.5], "india_vix": [13.2]}, index=pd.to_datetime(["2025-06-16"]))
    db.insert_index(con, idx)
    con.close()

    fo = load_fo(tmp_path)                           # reads the database because it exists
    assert len(fo) == 9
    assert fo["date"].dtype.kind == "M" and fo["contracts"].dtype == "int64"
    assert fo.loc[fo["kind"] == "FUT", "underlying"].isna().all()
    assert load_index(tmp_path).loc["2025-06-16", "nifty"] == 24_850.5

    con = db.connect(tmp_path / db.DB_NAME, read_only=True)
    day = db.surface_inputs(con, "2025-06-16", 2, 400)
    assert set(day["kind"]) == {"FUT", "CE", "PE"}
    assert (day.loc[day["kind"] != "FUT", "expiry"] < pd.Timestamp("2026-01-01")).all()   # 563-day options excluded
    assert len(day.loc[day["kind"] == "FUT"]) == 3                                         # every future kept
    cov = db.coverage(con)
    assert cov.loc[0, "trading_days"] == 1 and cov.loc[0, "avg_expiries_listed"] == 3
    assert db.trading_days(con) == [pd.Timestamp("2025-06-16")]
    assert len(db.load_fo(con, symbol="BANKNIFTY")) == 9
    assert con.execute("SELECT COUNT(*) FROM fo_bhavcopy").fetchone()[0] == 18
