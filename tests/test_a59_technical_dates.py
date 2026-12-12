"""Offline checks for the completed-bar boundary, chart roster and slope turn."""
import importlib.util
import json
import subprocess
from datetime import date

import pandas as pd
import pytest

from scripts import freshness
from technicals import data, fixing_feed, publish
from technicals.indicators import CATALOG


def test_aged_snapshot_loses_rank_on_resume():
    subprocess.run(["node", "-e", """
      const assert = require('node:assert/strict'), fs = require('node:fs');
      const {JSDOM} = require('./tests/node_modules/jsdom');
      const {window:w} = new JSDOM('<main></main>', {runScripts:'outside-only', pretendToBeVisual:true});
      let now = '2026-12-11T10:45Z';
      const Clock = w.Date;
      w.Date = class extends Clock {
        constructor(...args){ super(...(args.length ? args : [now])); }
        static now(){ return Clock.parse(now); }
      };
      const vote = {net:1,bull:1,bear:0,fresh:1,available:1,bull_studies:['rsi'],fresh_studies:['rsi']};
      const doc = {schema:1,build_id:'a'.repeat(20),as_of:'2026-12-11',snapshot_utc:now,
        studies:[{id:'rsi',name:'RSI',unit:'RSI',help:'RSI',flags:{}}],
        assets:[{id:'EURUSD',daily:'2026-12-10',status:'fresh',group:'FX G10',
                 weekly:'2026-12-04',weeklySession:'2026-12-04',weeklyStatus:'fresh'}],
        confluence:{D:{EURUSD:vote},W:{EURUSD:vote}}};
      w.fetch=async()=>({ok:true,json:async()=>doc});
      for (const f of ['lag','technicals']) w.eval(fs.readFileSync('site/'+f+'.js','utf8'));
      (async()=>{
        const main = w.document.querySelector('main');
        const row = () => main.querySelector('[data-block=bull] [data-row=EURUSD]');
        now='2026-12-11T14:00Z'; // Friday before Singapore midnight
        await w.MacroDeskTechnicals.render(main,{esc:String,active:()=>true});
        assert.ok(row());
        now='2026-12-12T00:00Z';
        w.document.dispatchEvent(new w.Event('visibilitychange'));
        await new Promise(setImmediate);
        assert.ok(!row());
        assert.match(main.textContent,/stale by 1 trading day/);
        main.querySelector('[data-frame=W]').click();
        await new Promise(setImmediate);
        assert.ok(!row());
        assert.match(main.textContent,/stale by 5 trading days/);
        doc.assets[0].weeklySession = doc.assets[0].weekly = '2026-12-18';
        now='2027-01-02T01:00Z';
        w.document.dispatchEvent(new w.Event('visibilitychange'));
        await new Promise(setImmediate);
        assert.ok(row());
        w.close();
      })().catch(e=>{ console.error(e); process.exitCode=1; w.close(); });
    """], check=True)


def test_weekly_ledger_skips_only_short_fx_weeks(tmp_path):
    a = {"id": "EURUSD", "daily": "2026-12-31", "weeklySession": "2026-12-18"}
    doc = {"assets": [a]}
    (tmp_path / "index.json").write_text(json.dumps(doc))

    def weekly(day):
        return list(freshness.technicals(doc, tmp_path, day))[1]

    for day in (date(2026, 12, 26), date(2027, 1, 2)):
        w = weekly(day)
        assert w["expected"] == a["weeklySession"]
        assert (w["status"], w["reason"]) == ("fresh", "short_fx_week")
        target, friday = data.clock(a["id"], pd.Timestamp(day, tz="UTC"))
        fx = {"asset": a["id"], "asset_class": "FX G10", "status": "stale", "reason": "",
              "expected": str(target.date()), "last_week": str(friday.date()),
              "last": str((friday - pd.Timedelta(days=1)).date())}
        idx = pd.bdate_range("2026-12-14", fx["last"]).difference([pd.Timestamp("2026-12-25")])
        bars = pd.DataFrame(1., index=idx, columns=data.OHLC)
        bars.attrs.update(asset=a["id"], asset_class="FX G10")
        frames = {"D": bars, "W": data.weekly_bars(bars, fx["last_week"])}
        meta = publish.generate_shard(tmp_path, fx, [], {}, str(day), frames)[0]
        assert meta["weeklyStatus"] == "fresh"
    assert weekly(date(2027, 1, 9))["status"] == "stale"


def test_slope_does_not_require_a_future_year(monkeypatch, tmp_path):
    def annual(url, stem):
        header = "Date,2 Yr,5 Yr,10 Yr,30 Yr\n"
        if stem == "ust2027":
            return header.encode()
        return (header + f"12/31/{stem[-4:]},1,1,1,1\n").encode()

    monkeypatch.setattr(fixing_feed, "_download", annual)

    def read(t):
        return data.get("US2Y10Y", tmp_path, pd.Timestamp(t), "refresh")[0]

    assert read("2026-12-31T22:15Z")["status"] == "fresh"
    for t in ("2027-01-01T10:45Z", "2027-01-01T22:15Z"):
        rec = read(t)
        assert rec["last"] == "2026-12-31"
        meta = publish.generate_shard(tmp_path, rec, [], {}, t[:10])[0]
        assert meta["status"] == "fresh" and meta["expected"] == rec["last"]
    assert read("2027-01-04T22:15Z")["status"] != "fresh"


def test_declared_but_undecoded_studies_fail(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("parity", "tests/technicals/a53_chart_parity.py")
    parity = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parity)
    bars = pd.DataFrame(index=pd.date_range("2026-12-10", periods=2))
    inputs = {"build_id": "x", "build": "x", "snapshot": "s", "snapshot_utc": "s",
              "assets": [{"id": "test", "daily": "2026-12-11"}], "studies": CATALOG}
    parts = {"studyParts": {"D": {s["id"]: "h" for s in CATALOG}}}
    monkeypatch.setattr(parity, "read", lambda _: inputs)
    monkeypatch.setattr(parity, "verified_gzip", lambda *_: {"asset": "test", "frame": "D", "studies": {}})
    monkeypatch.setattr(parity, "sample_frames", lambda *_: [("test", "D", parts, bars, [0])] * 10)
    monkeypatch.setattr(parity, "latest", lambda *_: {})
    monkeypatch.setattr(parity, "evaluate", lambda *_: ({}, {}))
    with pytest.raises(ValueError, match="Decoded"):
        parity.check_archive(tmp_path, tmp_path)
