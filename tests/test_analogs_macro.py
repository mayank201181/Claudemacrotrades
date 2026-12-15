"""Offline boundary cases for the weekly state refresh. Synthetic observations only."""
from hashlib import sha256
from io import BytesIO
import json
import re
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from analogs import macro as m
from analogs import publish

SEED = 20261215
NOW = pd.to_datetime(str(SEED), format="%Y%m%d", utc=True)
DAY = NOW.tz_localize(None)
END = DAY.to_period("M")


def test_equal_blocks_midrank_and_spacing():
    # Two identical fields in a block cannot double its weight.
    t = pd.period_range(end=END, periods=100, freq="M")
    r = np.random.default_rng(SEED).integers(-4, 5, (len(t), 2))
    pool = pd.DataFrame(r, index=t, columns=["a", "b"]).assign(c=r[:, 0])
    query = pool.iloc[-1]
    for rank in (False, True):
        result = m._nearest(pool, query, [("a", "c"), ("b",)], rank)
        expected = []
        scale = np.subtract(*np.percentile(r, [75, 25], axis=0))/1.349
        def ecdf(x):
            return ((r < x).mean(axis=0)+(r <= x).mean(axis=0))/2
        gap = ([ecdf(row)-ecdf(r[-1]) for row in r] if rank else (r-r[-1])/scale)
        distance = np.sqrt((np.asarray(gap)**2).mean(axis=1))
        for i in sorted(range(len(r)), key=lambda j: distance[j]):
            if all(abs(i-j) >= 12 for j in expected):
                expected.append(i)
                if len(expected) == 5:
                    break
        assert [d for d, _ in result] == list(t[expected])
        np.testing.assert_allclose([d for _, d in result], distance[expected])


def test_calendar_lags_and_no_country_hole_fill():
    dates = pd.period_range(end=END-1, periods=36, freq="M")
    base = pd.Series(np.arange(len(dates))+1., index=dates)
    cpi = base.drop(END-7)
    sh = pd.DataFrame({k: base for k in ("SP500", "Long Interest Rate", "Consumer Price Index",
                                         "Earnings", "PE10")})
    country = {"IP": base, "CPI": cpi, "Jobless": base}
    x, _ = m._features({}, {"country": country, "shiller": sh}, DAY)
    assert x.at[END, "IP"] == base.loc[END-2] and x.at[END, "Jobless"] == base.loc[END-1]
    assert pd.isna(x.at[END-6, "CPI"]) and pd.isna(x.at[END, "ΔCPI"])
    assert x.at[END, "EPS"] == pytest.approx(100*(base.at[END-3]/base.at[END-15]-1))
    assert x.at[END, "CAPE"] == base.at[END-1]


def test_cli_uses_same_edition_and_no_gap_or_current_issue():
    rows = []
    for issue, scale in ((END-3, 1), (END-2, 2), (END-1, 3), (END, 4)):
        for lag in range(1, 5):
            if issue == END-2 and lag == 2:
                continue
            rows.append(dict(REF_AREA="USA", FREQ="M", MEASURE="LI_AA", ACTIVITY="_T",
                             UNIT_MEASURE="IX", EDITION=issue.strftime("%Y%m"),
                             TIME_PERIOD=str(issue-lag), OBS_VALUE=scale*(5-lag)))
    cli = m._cli(pd.DataFrame(rows[::-1]).to_csv(index=False).encode(), "USA")
    x, _ = m._features({}, {"US CLI": cli}, DAY)
    assert x.at[END-2, "US CLI"] == 3 and x.at[END, "US CLI"] == 9
    assert END-1 not in x.index or pd.isna(x.at[END-1, "US CLI"])
    assert x.index.max() == END


def test_gdp_annual_sum_and_missing_quarter():
    t = pd.period_range(end=END.asfreq("Q")-1, periods=10, freq="Q")
    q = pd.Series(np.arange(1., 11.), index=t).drop(t[3])
    code = "FU086902005.Q"
    body = BytesIO()
    with ZipFile(body, "w") as z:
        z.writestr("data_dictionary/S1_1_i_q.txt", code+"\tGross domestic product (GDP)\t"
                   "Millions of dollars; transactions, not seasonally adjusted")
        z.writestr("csv/S1_1_i_q.csv", pd.DataFrame(dict(date=q.index.strftime("%Y:Q%q"),
                                                        **{code: q.to_numpy()})).to_csv(index=False))
    g = m._gdp(body.getvalue())
    for quarter in t:
        mark = quarter.asfreq("M", "end")+3
        expected = q.reindex(pd.period_range(end=quarter, periods=4, freq="Q")).sum(min_count=4)
        np.testing.assert_allclose(g.loc[mark:mark+2], expected)
    monthly = pd.Series(-1., pd.period_range(end=END-1, periods=12, freq="M"))
    x, _ = m._features({}, {"GDP": g, "country": {"Balance": monthly}}, DAY)
    assert x.at[END, "Deficit"] == pytest.approx(1200/q.tail(4).sum())
    monthly.iloc[-3] = np.nan
    x, _ = m._features({}, {"GDP": g, "country": {"Balance": monthly}}, DAY)
    assert pd.isna(x.at[END, "Deficit"])


def test_reduced_panel_no_market_reranking_or_forward_overlap():
    rng = np.random.default_rng(SEED)
    idx = pd.period_range(end=END, periods=200, freq="M")
    x = pd.DataFrame({k: rng.normal(size=len(idx)) for g in m.BROAD for k in g}, index=idx)
    x = x.drop(columns="Deficit")
    x.loc[END, "CPI"] = np.nan
    periods = pd.period_range(idx[0]-12, idx[-1], freq="M")
    marks = periods.to_timestamp("M")
    market = pd.DataFrame({"v": 100+rng.normal(size=len(periods)), "date": marks}, index=periods)
    page = m._panel(x, {"SPX": market}, DAY, m.BROAD)[0]
    assert "Excludes Deficit" in page["subtitle"] and "stale by" in page["subtitle"]
    lines = page["lines"]
    assert len(lines) == 6 and lines[0]["end"] == lines[0]["through"] == str(marks[-2].date())
    assert lines[0]["x"][-1] == 0 and all(p["y"][p["zero"]] == 0 for p in lines)
    assert all(hist["through"] < lines[0]["start"] and hist["x"][-1] == 6 for hist in lines[1:])
    # If the winner lacks a follow-through, keep ranks 2–5. No replacement.
    past = pd.Period(lines[1]["end"], freq="M")
    truncated = market.drop(past+2)
    revised = m._panel(x, {"SPX": truncated}, DAY, m.BROAD)[0]["lines"]
    assert lines[1]["label"] not in [p["label"] for p in revised]
    assert all(p in lines for p in revised)
    # The last complete state is one month behind. This market traded in
    # the newest month but has a hole at that anchor, unlike the other legs.
    sparse = {"SPX": market.drop(END-1), "NDX": market}
    check = m._panel(x, sparse, DAY, m.BROAD, due={"SPX": DAY, "NDX": DAY})
    assert not any(p["id"] == "macro-broad-SPX" for p in check)
    assert any(p["id"] == "macro-broad-NDX" for p in check)


def test_missing_state_month_has_no_readout_or_value():
    idx = pd.period_range(end=END, periods=360, freq="M")
    rng = np.random.default_rng(SEED)
    x = pd.DataFrame({k: rng.normal(size=len(idx)) for g in m.BROAD for k in g}, index=idx)
    pages = m._panel(x.drop(END-5), {}, DAY, m.BROAD)
    assert pages
    for page in pages:
        publish.check_page(page)
        line = page["lines"][0]
        gap = line["x"].index(-5)
        assert line["dates"][gap] is None and line["y"][gap] is None
    line["y"][gap] = 0
    with pytest.raises(ValueError, match="inspection dates"):
        publish.check_page(page)


def test_monthly_close_and_partial_month():
    idx = pd.bdate_range(end=DAY+pd.Timedelta(days=8), periods=85)
    series = pd.Series(np.arange(len(idx), dtype=float), index=idx)
    days = idx.to_period("M")
    # A sparse month and quotes beyond the cutoff may not enter the tape.
    f = m._market(series.drop(idx[days == END-1][1:]), DAY)
    assert END-1 not in f.index and f.index[-1] == END
    assert f.at[END, "date"] == series.loc[:DAY].index[-1]
    assert f.at[END, "v"] == series.loc[:DAY].iloc[-1]


def test_public_pages_asof_json_and_stable_order(monkeypatch, tmp_path):
    rng = np.random.default_rng(SEED)
    dates = pd.period_range(end=END-1, periods=360, freq="M")
    shiller = pd.DataFrame({k: rng.uniform(1., 3., len(dates))
                            for k in ("SP500", "Long Interest Rate", "Consumer Price Index", "Earnings", "PE10")},
                           index=dates)
    monkeypatch.setattr(m, "_sources", lambda *args: {"shiller": shiller})
    d = pd.bdate_range(start=dates[0].start_time, end=DAY)
    prices = {s: pd.Series(rng.uniform(1, 3, size=len(d)), d) for s in ("US10Y", "SPX")}
    a = m.pages(prices, NOW, tmp_path, offline=True)
    b = m.pages(dict(reversed(prices.items())), NOW, tmp_path, offline=True)
    assert a == b and json.loads(json.dumps(a, allow_nan=False)) == a
    assert len({p["id"] for p in a}) == len(a) and a[0]["id"] == "macro-long-SPX"
    assert next(p for p in a if p["id"] == "macro-long-US10Y")["unit"] == "bp"
    for page in a:
        assert re.fullmatch("[a-zA-Z0-9-]+", page["id"]) and 2 <= len(page["lines"]) <= 6
        for line in page["lines"]:
            assert line["start"] < line["end"] <= line["through"] <= DAY.date().isoformat()
            assert len(line["x"]) == len(line["y"]) and line["x"][line["zero"]] == 0


def test_denial_stops_host_and_reused_helpers(monkeypatch, tmp_path):
    visited = []
    def denied(url, **kwargs):
        visited.append(url)
        return SimpleNamespace(status_code=403)
    monkeypatch.setattr(m.requests, "get", denied)
    assert not m.pages({}, NOW, tmp_path)
    assert m.paper_bill(NOW, tmp_path).empty and not m.treasury(NOW, tmp_path)
    assert len(visited) == len({m.urlsplit(s).hostname for s in m.URLS.values()})
    assert set(visited) <= set(m.URLS.values())


def test_offline_h15_original_dates_integrity_and_no_network(monkeypatch, tmp_path):
    monkeypatch.setattr(m.requests, "get", lambda *a, **kw: pytest.fail("offline requested network"))
    codes = {"RIFSPPFAAD90_N.B": 3, "RIFSGFSM03_N.B": 2, "RIFLGFCY10_N.B": 4, "RIFLGFCY20_N.B": 5}
    days = pd.date_range(end=DAY+pd.Timedelta(days=1), periods=4)
    s = '<root xmlns="test">'
    for code, rate in codes.items():
        s += f'<Series FREQ="9" UNIT="Percent" UNIT_MULT="1" SERIES_NAME="{code}">'
        for i, day in enumerate(days):
            status = "ND" if i == 1 and "FSM03" in code else "A"
            s += f'<Obs TIME_PERIOD="{day.date()}" OBS_STATUS="{status}" OBS_VALUE="{rate}"/>'
        s += "</Series>"
    path = tmp_path/"macro"/"H15"
    path.parent.mkdir()
    with ZipFile(path, "w") as z:
        z.writestr("H15_data.xml", s+"</root>")
    meta = dict(url=m.URLS["H15"], sha256=sha256(path.read_bytes()).hexdigest())
    path.with_suffix(".json").write_text(json.dumps(meta))
    spread = m.paper_bill(NOW, tmp_path, offline=True)
    rates = m.treasury(NOW, tmp_path, offline=True)
    assert list(spread.index) == [days[0], days[2]] and (spread == 100).all()
    assert (rates["DGS10"] == 400).all() and (rates["DGS20"] == 500).all()
    assert all(x.index.max() == DAY for x in rates.values())
    path.write_bytes(b"altered")
    with pytest.raises(ValueError, match="cache mismatch"):
        m._get("H15", path.parent, True, set())



def test_core_macro_assets():
    expected = set(("SPX NDX SX5E DAX NKY HSI KOSPI TAIEX ASX200 EURUSD GBPUSD USDJPY AUDUSD "
                    "USDCAD USDCNH USDKRW DXY EURGBP AUDJPY US2Y US10Y US2Y10Y JP10Y UK10Y "
                    "BRENT WTI GOLD COPPER").split())
    assert expected <= set(m.MARKETS)
    assert all(m.UNITS[s] == "bp" for s in ("US2Y", "US10Y", "US2Y10Y", "JP10Y", "UK10Y"))
