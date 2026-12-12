"""Independent clocks for Cboe closes and report-based FX observations."""
import json
import subprocess

import numpy as np
import pandas as pd
import pytest

from vol import cboe, daily, dtcc, engine, publish, sources, views

DAY = "2026-12-11"


@pytest.fixture
def release(tmp_path, monkeypatch):
    root = tmp_path / "vol"
    out = tmp_path / "out"
    (root / "ohlc").mkdir(parents=True)
    days = pd.bdate_range(end=DAY, periods=320)
    rng = np.random.default_rng(20261212)
    series = np.exp(rng.normal(0, .006, len(days)).cumsum())
    pd.DataFrame(dict(date=days, close=series, high=series*1.01, low=series*.99)).to_csv(
        root / "ohlc/SPX.csv", index=False)
    meta = dict(sources.spec("SPX"), status="ok", stale=False, provider="fixture", last_date=DAY)
    cache = root / "iv/cboe"
    cache.mkdir(parents=True)
    pd.DataFrame(dict(DATE=days[:-3].strftime("%m/%d/%Y"), CLOSE=rng.uniform(1, 2, len(days)-3))).to_csv(
        cache / "VIX.csv.gz", index=False)

    def offline(*args):
        raise OSError("offline")

    monkeypatch.setattr(cboe, "_download", offline)
    _, marks, row = cboe._one(tmp_path, cboe.INDICES[0], DAY, True)
    assert row["refresh_status"] == "refresh_failed"
    quotes = publish.cboe_rows({("SPX", 21): marks}, [row])
    result = engine.build(root, [meta], quotes, DAY, out, workers=1, known_on="2026-12-12",
                          now_utc="2026-12-12T01:00Z")
    universe, coverage, brief = publish.brief_and_coverage(out, [meta], result, DAY)
    extra = views.write_views(out, [meta], result)
    daily.generation(out, dict(schema=1, universe=universe, coverage=coverage, as_of=DAY,
                               cboe=publish.public_cboe([row]), **extra), brief)
    return out, row, brief


def test_fresh_asset_cannot_promote_overdue_iv(release):
    out, row, brief = release
    asset = json.loads((out / "assets/SPX.json").read_text())
    assert not asset["stale"] and asset["date"] == DAY
    assert row["status"] == asset["tenors"]["21"]["iv_info"]["status"] == "stale"
    assert all(not brief[key] for key in ("iv_high", "iv_low", "iv_rv_high", "iv_rv_low"))


def test_cboe_session_rule_is_separate_from_last_print():
    cut = engine.day("2026-11-26")  # Thanksgiving

    def status(day, provider="Cboe VIX"):
        book = engine._iv_book([dict(date=day, provider=provider, iv=1)], cut)
        return engine._iv_info(book, cut, cut)["status"]

    assert status("2026-11-25") == "current"
    assert status("2026-11-24") == "stale"
    assert status("2026-11-24", dtcc.SOURCE) == "current"


def test_cached_cboe_lag_on_cross_asset_and_term_views(release):
    out, _, _ = release
    subprocess.run(["node", "-e", """
      const assert = require('node:assert/strict'), path = require('node:path');
      const sink = () => ({setAttribute(){},addEventListener(){},replaceChildren(x){this.child=x;},
                          querySelector(){return this.body ??= sink();},querySelectorAll(){return [];}});
      global.window = global;
      global.document = {createElement:sink};
      global.fetch = async url=>({ok:true,json:async()=>require(
          path.join(process.argv[1],new URL(url).pathname.split('/vol-data/')[1]))});
      global.MacroDeskLagLabel = (d,c)=>d==='2026-12-08' && c==='XNYS'?'stale by 3':'';
      require('./site/vol.js');
      (async()=>{
        for(const view of ['cross','gamma','outcomes']){
          const el = sink();
          await MacroDeskVol.render(el,{esc:String,store:()=>JSON.stringify({view,asset:'SPX'}),active:()=>true});
          const html = el.child.body.innerHTML;
          assert.ok(html.includes('stale by 3'),view);
        }
      })();
    """, str(out)], check=True)
