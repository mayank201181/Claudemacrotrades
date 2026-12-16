"""Synthetic publisher calendar and quote carry tests. Never reach a network."""
from datetime import datetime, timedelta
import json

import pytest

from asiaflows import build, sources


SEED = 20261216
DAY = datetime.strptime(str(SEED), "%Y%m%d").date()


def mof_row(first, explicit):
    last = first + timedelta(days=6)
    end = f"{last.year}．" if explicit else ""
    label = f"{first.year}．{first.month}．{first.day}～ {end}{last.month}．{last.day}"
    return label + "," + ",".join(str(k) for k in range(1, 23))


@pytest.mark.parametrize("explicit", [True, False])
def test_mof_includes_the_first_saturday_even_with_second_year(explicit):
    jan = DAY.replace(month=1, day=1)
    sat = jan + timedelta(days=(5-jan.weekday()) % 7)
    weeks = [sat+timedelta(weeks=k) for k in range(-3, 2)]
    csv = "\n".join(mof_row(day-timedelta(days=6), explicit and day==sat) for day in weeks)
    raw = sources.parse_mof(csv)
    assert list(raw) == [str(day) for day in weeks]
    assert raw[str(sat)] == dict(res_equity=3, res_bonds=6, nonres_equity=14, nonres_bonds=17)
    spec = next(s for s in build.SERIES if s["id"]=="jp_res_equity")
    rows = [(d, v["res_equity"]) for d,v in raw.items()]
    st = build.stats(spec, rows, {}, DAY)
    assert st["sum_mid"] == 12 and st["ytd"] == 6
    aligned, missing = build.align(spec, [r for r in rows if r[0]!=str(sat)], set())
    assert missing == 1 and build.stats(spec, aligned, {}, DAY)["sum_mid"] is None


def test_publish_only_derived_fx_and_carry_on_unchanged_history(monkeypatch):
    spec = next(s for s in build.SERIES if s["id"]=="kr_foreign_kospi")
    monkeypatch.setattr(build, "SERIES", [spec])
    monkeypatch.setattr(build, "FX_SYM", {"KRW":"KRW=X"})
    monkeypatch.setattr(build, "per_day", lambda *args: 0)
    monkeypatch.setattr(build, "ph_fill", lambda *args: 0)
    monkeypatch.setattr(build, "nsdl_fill", lambda *args: None)
    monkeypatch.setattr(sources, "mof_weekly", lambda: {})
    monkeypatch.setattr(build, "now_sgt", lambda: datetime.combine(DAY, datetime.max.time(), build.SGT))
    days = [DAY-timedelta(days=i) for i in range(50,-1,-1) if (DAY-timedelta(days=i)).weekday()<5]
    trades = {str(d): {"foreign":1.} for d in days}
    monkeypatch.setattr(build, "BULK", {"kospi":lambda since: dict(trades)})
    monkeypatch.setattr(build, "BULK_START", str(days[0]))
    rates = {str(d): 3.1415926535+i/100 for i,d in enumerate(days[:-1])}
    monkeypatch.setattr(sources, "yahoo_fx", lambda sym: dict(rates))
    first, state, summary = build.build({}, DAY)
    panel = first["series"][0]
    assert panel["as_of"] == str(DAY) and panel["sum_mid"] is not None
    assert panel["fx_window_end"] == panel["fx_conversion_date"] == str(days[-2])
    assert panel["fx_window_end"] in summary and panel["fx_window_start"] in summary
    assert state["fx"] == {}
    for x in rates.values():
        assert str(x) not in json.dumps([first,state,summary])

    def failed(sym):
        raise ValueError("fixture offline")
    monkeypatch.setattr(sources, "yahoo_fx", failed)
    future = DAY+timedelta(days=1)
    trades[str(future)] = {"foreign":1.}
    carried, carry_state, text = build.build(state, future)
    last = carried["series"][0]
    assert last["as_of"] == panel["as_of"] and last["sum_mid"] == panel["sum_mid"]
    assert "carried" in last["warning"] and "carried" in text
    assert carry_state["fx"] == {}
    # Historical revisions must invalidate the fallback. Legacy quotes cannot
    # convert fresh flows even if a previous cache still contains them.
    trades[str(DAY)] = {"foreign":2.}
    for prev in [carry_state, {"fx":{"KRW":dict(rates)}}]:
        doc, exported, _ = build.build(prev, future)
        assert doc["series"][0].get("error") and exported["fx"] == {}


def test_fx_requires_a_verified_hourly_source(monkeypatch):
    label = int(datetime.combine(DAY,datetime.min.time(),sources.NY).timestamp())
    daily = {"meta":{"symbol":"KRW=X","dataGranularity":"1d"},
             "timestamp":[label],"indicators":{"quote":[{"open":[1.]}]}}
    for hourly in [
        {"meta":{"symbol":"KRW=X","dataGranularity":"60m"},"timestamp":[],"indicators":{"quote":[{"close":[]}]}},
        {"meta":{"symbol":"JPY=X","dataGranularity":"60m"},"timestamp":[label],"indicators":{"quote":[{"close":[1.]}]}}
    ]:
        monkeypatch.setattr(sources,"_chart",lambda sym, query: daily if "1d" in query else hourly)
        with pytest.raises(ValueError):
            sources.yahoo_fx("KRW=X",now=datetime.combine(DAY,datetime.max.time(),sources.NY))
    hourly["meta"]["symbol"] = "USDKRW=X"
    assert str(DAY) in sources.yahoo_fx("KRW=X", now=datetime.combine(DAY,datetime.max.time(),sources.NY))


@pytest.mark.parametrize(("missing","flat_fx","flat_flow"), [(True,False,False),(False,True,False),(False,False,True)])
def test_no_agreement_claim_on_absent_or_zero_flow_or_fx(missing, flat_fx, flat_flow):
    spec = next(s for s in build.SERIES if s["id"]=="kr_foreign_kospi")
    days = [str(DAY-timedelta(days=i)) for i in range(35,-1,-1)]
    rows = [(d,0. if flat_flow else 1.) for d in days]
    if missing:
        rows[-5] = (days[-5],None)
    fx = {"KRW":{days[-21]:1., days[-1]:1. if flat_fx else 1.05}}
    st = build.stats(spec, rows, fx, DAY)
    assert st["fx_chg_mid"] == (0 if flat_fx else 5)
    text = build.read(spec, st)
    assert not any(w in text for w in ("agree","against the flow","strengthened"))


def test_currency_direction_uses_local_per_usd_and_resident_sign():
    spec = next(s for s in build.SERIES if s["id"]=="jp_res_equity")
    days = [str(DAY-timedelta(weeks=i)) for i in range(20,-1,-1)]
    rows = [(d,1.) for d in days]
    fx = {"JPY":{days[-5]:1., days[-1]:1.05}}
    st = build.stats(spec, rows, fx, DAY)
    assert "USD/JPY +5.00%" in build.read(spec, st)
    assert "agree" in build.read(spec, st)
    assert "against the flow" in build.read(dict(spec,fx_sign=1), st)


def test_twse_requires_both_foreign_legs_and_matching_trade_date(monkeypatch):
    ordinary = [sources.TWSE_FOREIGN+"(Foreign Dealers excluded)", "5", "1", "4"]
    dealer = ["Foreign Dealers", "0", "0", "0"]
    assert sources.parse_twse({"stat":"OK","data":[ordinary,dealer]})["foreign"] == 4
    for rows in [[ordinary], [ordinary,dealer[:3]+["--"]], [dealer]]:
        with pytest.raises(ValueError):
            sources.parse_twse({"stat":"OK","data":rows})
    for response in [{}, {"stat":"server error"}]:
        with pytest.raises(ValueError):
            sources.parse_twse(response)

    class Response:
        text = "{}"
        def json(self):
            return {"stat":"OK","date":(DAY-timedelta(days=1)).strftime("%Y%m%d"),"data":[ordinary,dealer]}
    monkeypatch.setattr(sources,"get",lambda *a,**kw: Response())
    with pytest.raises(ValueError):
        sources.twse_day(DAY)


def test_twse_an_empty_latest_session_after_cutoff_stays_overdue(monkeypatch):
    now = datetime.combine(DAY, datetime.max.time(), build.SGT)
    monkeypatch.setattr(build,"now_sgt",lambda: now)
    monkeypatch.setattr(build,"START",DAY-timedelta(days=2))
    monkeypatch.setattr(build.time,"sleep",lambda *args: None)
    raw,closed = {},set()
    build.per_day("twse",raw,closed,DAY,lambda d: None if d==DAY else {"foreign":1.})
    expected = build.expected_asof("twse",now,closed)
    assert expected == DAY and build.overdue("twse",max(raw),expected,closed) == 1
    # A subsequent print turns a no-record day inside the range into
    # the existing desk closure convention.
    build.per_day("twse",raw,closed,DAY+timedelta(days=1),lambda d: None if d==DAY else {"foreign":1.})
    assert closed == {str(DAY)}


def test_ny_hourly_bar_must_end_by_the_close():
    clock = datetime.combine(DAY, datetime.max.time(), sources.NY)
    stamps = [int(clock.replace(hour=h,minute=m,second=0,microsecond=0).timestamp())
              for h,m in ((15,0),(16,0),(16,30))]
    hourly = {"timestamp":stamps,"indicators":{"quote":[{"close":[1.,2.,3.]}]}}
    daily = {"timestamp":[],"indicators":{"quote":[{"open":[]}]}}
    assert sources.completed_fx(daily,hourly,clock)[str(DAY)] == 2.


def test_ytd_does_not_treat_no_previous_new_year_print_as_zero():
    spec = next(s for s in build.SERIES if s["id"]=="jp_res_equity")
    jan = DAY.replace(day=1,month=1)
    sat = jan + timedelta(days=(5-jan.weekday())%7)
    rows = [(str(sat-timedelta(weeks=k)),1.) for k in reversed(range(60))]
    st = build.stats(spec, rows, {}, sat)
    assert st["ytd"] == 1 and st["ytd_prev"] is None
    text = build.read(spec, st)
    assert "prior YTD unavailable" in text and "same point last year" not in text


def test_short_only_ranks_complete_windows_and_weekly_one_equals_last():
    daily = next(s for s in build.SERIES if s["id"]=="kr_foreign_kospi")
    weekly = next(s for s in build.SERIES if s["id"]=="jp_res_equity")
    rows = [(str(DAY-timedelta(days=20-i)),float(i)) for i in range(1,21)]
    st = build.stats(daily, rows, {}, DAY)
    assert st["pct_last"] == 97.5
    assert st["pct_short"] == round(100*15.5/16,1)
    rows[-3] = (rows[-3][0],None)
    assert build.stats(daily, rows, {}, DAY)["pct_short"] is None
    st = build.stats(weekly, rows, {}, DAY)
    assert st["pct_short"] == st["pct_last"]


@pytest.mark.parametrize("src", ["twse","ph","kospi","mof"])
def test_ytd_needs_first_eligible_day_even_at_start_of_history(src):
    spec = next(s for s in build.SERIES if s["src"]==src)
    first = DAY.replace(year=DAY.year-1,month=1,day=1)
    days = [first+timedelta(days=i) for i in range(21)]
    eligible = [d for d in days if (d.weekday()==5 if src=="mof" else build.is_session(src,d,set()))]
    rows = [(str(day),1.) for day in eligible]
    assert build.stats(spec,rows,{},DAY)["ytd"] == len(rows)
    assert build.stats(spec,rows[1:],{},DAY)["ytd"] is None
    current = rows + [(str(DAY),1.)]
    assert build.stats(spec,current,{},DAY)["ytd_prev"] == len(rows)
    assert build.stats(spec,current[1:],{},DAY)["ytd_prev"] is None
    if src != "mof":
        confirmed = {str(eligible[0])}
        assert build.stats(spec,current[1:],{},DAY,closed=confirmed)["ytd_prev"] == len(rows)-1
