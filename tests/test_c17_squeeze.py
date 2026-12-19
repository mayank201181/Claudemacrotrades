"""C17 C4. Synthetic observations only. The cut spans the COT cadence switch."""
from datetime import UTC, date, datetime, timedelta
import json
from statistics import mean, stdev

import numpy as np
import pandas as pd
import pytest

from attention import squeeze
from cftc_live import attention as cot
from cftc_live.build import stats
from cftc_live.schedule import SEMIWEEKLY_FROM, expected_report
from scripts.freshness import prior_close
from scripts.trendlabels import desk as trenddesk, squeeze as trend, ta_metrics, ta_summary, trendlabels as tl
from technicals import attention as technical, h4

SEED = 20261219
CUT = datetime.strptime(str(SEED), "%Y%m%d").replace(hour=1, tzinfo=UTC)
DAY = CUT.date() - timedelta(days=1)
END = datetime.combine(DAY, datetime.min.time(), tl.NY).replace(hour=17).astimezone(UTC)


def cot_inputs(key="JPY", side=1, cut=CUT):
    due, released = expected_report(cut)
    end = date.fromisoformat(due)
    dates = [end - timedelta(days=end.weekday(), weeks=w) for w in range(259, 0, -1)]
    dates = [str(d + timedelta(days=1 if d < SEMIWEEKLY_FROM else 2)) for d in dates] + [due]
    values = [int(v) for v in np.random.default_rng(SEED).integers(-50, 50, 259)] + [side * 100]
    group, report = ("mm", "disagg") if key in squeeze.PHYSICAL else ("lev", "tff")
    g = dict(net=values[-1], chg=values[-1]-values[-2], chg_last=None, **stats(values))
    m = dict(key=key, report=report, d=due, g={group: g}, prev=dates[-2], wk_ago=dates[-2])
    table = dict(meta=dict(generated=released, report_date=due, expected_report=due), rows=[m])
    return table, {key: dict(d=dates, **{group: values})}


@pytest.mark.parametrize("key,group", [("JPY", "lev"), ("WTI", "mm")])
def test_tab_and_chart_share_one_complete_weekly_window(key, group):
    table, hist = cot_inputs(key)
    # A more extreme C11 participant must not change which group we measure.
    if group == "lev":
        values = hist[key]["am"] = [*hist[key][group][:-1], -1000]
        table["rows"][0]["g"]["am"] = dict(net=-1000, chg=-1000-values[-2], chg_last=None, **stats(values))
    doc = cot.build(table, hist)
    v = hist[key][group][-156:]
    assert doc["positioning"] == {key: dict(group=group, obs_date=table["meta"]["report_date"], net_side=1,
                                            z=(v[-1]-mean(v))/stdev(v), pctl=100)}
    assert set(doc["positioning"][key]) == {"group", "obs_date", "net_side", "z", "pctl"}


@pytest.mark.parametrize("fault", ["net", "history", "gap", "twice", "missing", "z", "rank", "early", "old", "repeat"])
def test_bad_chart_or_release_gets_no_position(fault):
    table, hist = cot_inputs()
    group = table["rows"][0]["g"]["lev"]
    if fault == "net":
        group["net"] = None
    elif fault == "history":
        hist["JPY"]["lev"][-1] -= 1
    elif fault == "gap":
        del hist["JPY"]["lev"][-10], hist["JPY"]["d"][-10]
    elif fault == "twice":
        hist["JPY"]["d"][-2] = SEMIWEEKLY_FROM.isoformat()  # same week as Wednesday
    elif fault == "missing":
        hist["JPY"]["lev"][-30] = None
    elif fault == "z":
        group["z3y"] += .01
    elif fault == "rank":
        group["p3y"] -= .1
    elif fault in {"early", "old"}:
        stamp = datetime.fromisoformat(table["meta"]["generated"])
        table["meta"]["generated"] = (stamp + timedelta(seconds=-1 if fault == "early" else 7*86400)).isoformat()
    else:
        table["rows"] *= 2
    assert squeeze.positioning(table, hist) == {}


def daily_inputs(asset="EURUSD", *, down=True, continued=False, gap=0):
    spec = next(x for x in tl.ASSETS if x["id"] == asset)
    days = [DAY]
    for _ in range(259):
        days.append(prior_close(days[-1], ta_metrics.calendar_for(asset), "daily"))
    raw = 1 + np.arange(len(days)) * .001
    if down:
        raw[-1] -= .026
    if continued:
        raw[-2] -= .024
    bars = [(d, float(x), None, None) for i, (d, x) in enumerate(zip(days[::-1], raw))
            if not gap or i != len(days)-gap-1]
    label = tl.make_row(spec, bars, "test", None, CUT)
    labels = dict(generated_utc=CUT.isoformat(), run_date=str(CUT.date()), rows=[label])
    panel = ta_summary.Panel.from_inputs(labels, {asset: bars}, {}, {})
    summary = ta_summary.build(panel)
    summary["rows"] = [r for r in summary["rows"] if r["asset"] == asset]
    return panel, summary, bars


def cta(r):
    return {x["model"]: x["side"] for x in r["cta"]}


def test_actual_tl1_change_and_cta_reversals_are_observed_and_price_free(tmp_path):
    panel, summary, bars = daily_inputs()
    trenddesk.publish_attention(tmp_path, panel.labels, {"EURUSD": bars}, panel, summary)
    doc = json.loads((tmp_path / "attention.json").read_text())
    r = doc["reversals"]["EURUSD"]
    assert r["bar_end_utc"] == END.isoformat()
    assert r["obs_date"] == str(DAY) and r["previous"] == str(DAY - timedelta(days=1))
    assert r["momentum"] == -1 and cta(r) == {"ma20": -1, "ma50": -1, "donchian20": -1}
    assert set(r) == {"obs_date", "previous", "bar_end_utc", "stale_after", "momentum", "cta"}
    ta_summary.guard(doc)
    assert str(bars[-1][1]) not in json.dumps(doc)
    # No changes on a retained tail state, despite the label "Momentum turned".
    p, s, _ = daily_inputs(continued=True)
    assert s["rows"][0]["mom_state"] == -2 and s["rows"][0]["momentum"] == "Momentum turned"
    r = trend.reversals(p, s)["EURUSD"]
    assert not r["momentum"] and "ma20" not in cta(r) and "donchian20" not in cta(r)
    # Predictions on the unobserved next close cannot cause a trigger.
    p, s, _ = daily_inputs(down=False)
    s["rows"][0]["flips"]["roll_through"] = [{"model": "ma20", "from": 1, "to": -1}]
    s["rows"][0]["grid"]["flips"] = {"20_100": dict(now=True, to=-1)}
    r = trend.reversals(p, s)["EURUSD"]
    assert not r["momentum"] and not r["cta"]


def test_stale_or_nonconsecutive_daily_closes_cannot_turn():
    for gap in (1, 20):
        p, s, _ = daily_inputs(gap=gap)
        assert not trend.reversals(p, s)
    p, s, _ = daily_inputs(gap=45)
    assert "ma50" not in cta(trend.reversals(p, s)["EURUSD"])
    for overrides in [dict(history_warning=True), dict(bar_note="provisional"), dict(sessions_behind=1),
                      dict(status="stale"), dict(as_of=(CUT+timedelta(seconds=1)).isoformat())]:
        assert not trend.reversals(p, dict(s, rows=[dict(s["rows"][0], **overrides)]))


def h4_source():
    end = pd.Timestamp(END)
    price = 1 + np.arange(160) * .001
    price[-1] -= .026
    frame = pd.DataFrame(dict(close=price, high=price, low=price),
                         index=pd.date_range(end=end, periods=len(price), freq="4h"))
    row = dict(id="EURUSD", trend=h4.trend_states(frame, "fx"), current=True, calendar_year={},
               last_bar_end_utc=END.isoformat(), prior_bar_end_utc=(END-timedelta(hours=4)).isoformat(),
               last_trade_utc=(END-timedelta(minutes=1)).isoformat(), last_hour_end_utc=END.isoformat())
    return dict(frame="H4", generated_utc=(END+timedelta(minutes=40)).isoformat(), assets={"EURUSD": row})


def test_h4_producer_requires_fresh_real_turn_and_preserves_audit(tmp_path):
    source = h4_source()
    technical.Scanner().publish(tmp_path, source)
    doc = json.loads((tmp_path / "attention.json").read_text())
    assert doc["reversals"]["EURUSD"]["momentum"] == -1
    doc["reversals"]["EURUSD"]["private"] = [1]
    with pytest.raises(ValueError):
        technical.audit(doc, source)
    row = source["assets"]["EURUSD"]
    row["trend"]["prev_m"] = row["trend"]["m"]
    assert not technical._h4_reversals(source)
    row["trend"]["turned"] = False
    assert technical._h4_reversals(source)["EURUSD"]["momentum"] == 0
    for broken in [dict(current=False), dict(calendar_year={"blocked": True}),
                   dict(prior_bar_end_utc=(END-timedelta(hours=8)).isoformat()),
                   dict(last_hour_end_utc=(END-timedelta(hours=4)).isoformat()),
                   dict(last_trade_utc=(END+timedelta(hours=1)).isoformat())]:
        assert not technical._h4_reversals(dict(source, assets={"EURUSD": dict(row, **broken)}))
