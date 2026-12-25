import pathlib, sys
import numpy as np, pandas as pd, pytest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import build as B

def days(v, start="2020-01-01"): return pd.Series(np.array(v, float), index=pd.bdate_range(start, periods=len(v)))

def test_a_year_runs_from_the_last_close_of_the_year_before():
    p = pd.Series([100, 110, 90, 121], index=pd.to_datetime(["2020-01-02", "2020-12-31", "2021-01-04", "2021-12-31"]))
    assert B.yearly_returns(p).round(6).tolist() == [0.1, 0.1]

def test_known_years():
    y = B.yearly_returns(B.package().loc[B.START:]); assert 1999 not in y.index
    for year, r in {2000: -0.1014, 2008: -0.3849, 2009: 0.2345, 2013: 0.2960, 2019: 0.2888}.items(): assert abs(y[year] - r) < 0.0005, year

def test_falls_know_when_the_peak_came_back():
    f = B.falls(days([100, 70, 80, 101, 60])); assert [x["back"] is None for x in f] == [False, True]; assert round(f[0]["depth"], 2) == -0.30

def test_a_missing_stretch_is_noticed():
    with pytest.raises(ValueError, match="start again"): B.merge([days([1, 2, 3]), days([4, 5], "2021-01-01")])

def test_today_waits_for_the_close():
    s = days([1, 2, 3], "2026-12-22"); at = lambda h: pd.Timestamp(f"2026-12-24 {h}", tz="America/New_York"); assert len(B.finished(s, at("11:00"))) == 2 and len(B.finished(s, at("17:00"))) == 3

def test_sources_must_agree():
    a = days(np.linspace(100, 200, 400)); assert B.agree(a, a * 1.0002); assert not B.agree(a, a * 1.01); assert not B.agree(a, a.iloc[:50])

@pytest.fixture
def online(monkeypatch):
    """Sources that answer as the real ones do, with closes up to yesterday."""
    old = B.package(); new = pd.bdate_range("2022-12-29", pd.Timestamp.now().normalize() - pd.Timedelta(days=1)); rng = np.random.default_rng(1); full = pd.concat([old, pd.Series(old.iloc[-1] * np.exp(np.cumsum(rng.normal(.0004, .01, len(new)))), index=new)])
    monkeypatch.setattr(B, "yahoo", lambda: full); monkeypatch.setattr(B, "fred", lambda: full.iloc[-2500:]); return full

def test_fresh_data_reach_the_page(online):
    p, src = B.load(strict=True); assert src == ["Yahoo Finance, checked against FRED"]; h = B.page(p, src); assert f"{p.index[-1].day} {p.index[-1]:%B %Y}" in h and "nan" not in h.split("</style>")[1].lower().replace("finance", "")

def test_without_yahoo_the_others_fill_in(online, monkeypatch):
    monkeypatch.setattr(B, "yahoo", lambda: 1 / 0); p, src = B.load(strict=True); assert src == ["FRED and skfolio"] and p.index[0] <= pd.Timestamp("2000-01-03")

def test_old_or_doubtful_data_stop_the_update(online, monkeypatch):
    monkeypatch.setattr(B, "fred", lambda: online.iloc[-2500:] * 1.05)
    with pytest.raises(SystemExit, match="disagree"): B.load(strict=True)
    monkeypatch.setattr(B, "yahoo", lambda: 1 / 0); monkeypatch.setattr(B, "fred", lambda: 1 / 0)
    with pytest.raises(SystemExit, match="days old"): B.load(strict=True)
