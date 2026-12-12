"""Synthetic pair data, offline builds and default Evolving renderer."""
import json
import subprocess

import numpy as np
import pandas as pd
import pytest

from hybrid import cache, corr_shift, daily, evolving, implied

DAY = "2026-12-11"


@pytest.fixture
def pair(tmp_path, monkeypatch):
    monkeypatch.setattr(evolving, "CTX", {})
    raw = tmp_path / "raw"
    rng = np.random.default_rng(20261212)
    x = rng.normal(0, .01, 440)
    y = x + rng.normal(0, .001, len(x))
    y[-20:] -= 2*x[-20:]

    def make(day, last, name, previous=None):
        dates = pd.bdate_range(end=last, periods=len(x)).strftime("%Y-%m-%d")
        output = tmp_path / name
        metadata = []
        for symbol, changes in (("EURUSD", x), ("USDJPY", y)):
            sample = {} if previous else dict(zip(dates, np.exp(changes.cumsum())))
            metadata.append(cache.refresh_one(raw, symbol, day, lambda *_: sample,
                                              dict(unit="%", asset_class="fx")))
        result = evolving.build(raw, metadata, day, output, {}, workers=1, previous=previous)
        return output, result, metadata
    return make


def test_joint_session_required_without_penalising_a_closed_day(pair):
    _, result, rows = pair(DAY, "2026-12-10", "late")
    assert all(not m["stale"] for m in rows)
    assert result["coverage"]["current_pairs"] == 0
    assert not corr_shift.build({})["all"]
    _, result, _ = pair("2026-12-25", "2026-12-24", "closed")
    assert result["coverage"]["current_pairs"] == 1


def test_carried_pair_does_not_appear_in_shift_email(pair):
    prior, _, _ = pair(DAY, DAY, "first")
    current = corr_shift.build({})
    assert current["significant"] == 1
    later, _, _ = pair("2026-12-14", DAY, "second", previous=prior)
    shift = corr_shift.build({})
    assert not shift["all"] and not corr_shift.email(later, shift)[0]["lines"]
    assert DAY in corr_shift.email(prior, current)[0]["lines"][0]


def test_new_triangle_does_not_revive_carried_hit_rates(pair, monkeypatch, tmp_path):
    prior, _, _ = pair(DAY, DAY, "first")
    later, _, _ = pair("2026-12-14", DAY, "second", previous=prior)

    def fresh(a, b, tenor, *_):
        if tenor != 21:
            return None, ""
        return dict(age_days=0, quote_date="2026-12-14", rho=0, iv_a=.1, iv_b=.1, t_years=1/12), ""

    monkeypatch.setattr(implied, "pick", fresh)
    result = implied.build("2026-12-14", later, tmp_path / "raw")
    assert result["coverage"]["stale_rows"] == 4 and not result["eligible"]
    rows = json.loads((later / "implied/EURUSD_up.json").read_text())["rows"]
    [row] = [r for r in rows if r["tenor"] == 21]
    assert row["realised_end"] == DAY and row["gap_full"] is None


def test_compact_brief_and_evolving_render_pair_dates(pair):
    path, result, metadata = pair(DAY, DAY, "fresh")
    row = dict(a="EURUSD", b="USDJPY", adir="up", bdir="down", tenor=21, cohort="1Y",
               metric="lift", end=DAY, delta=.1, sig=True, reading="fixture")
    result["strengthening"] = [row]
    opts = dict(coverage={}, top=[], top_abs=[dict(row, realised_end=DAY)])
    original = dict(best_partners_related=[], unusual_now_related=[])
    daily.build_summary(path, metadata, DAY, [], [], [], (result, opts, {}, original))
    brief = json.loads((path / "brief.json").read_text())
    assert brief["strengthening"][0]["end"] == brief["implied_gaps"][0]["realised_end"] == DAY
    subprocess.run(["node", "-e", """
      const assert = require('node:assert/strict');
      const sink = () => ({ setAttribute(){}, addEventListener(){}, replaceChildren(x){this.child=x;},
                            querySelector(){return this.body ??= sink();}, querySelectorAll(){return [];} });
      global.window=global;
      global.document={createElement:sink};
      global.fetch=async()=>({ok:true,json:async()=>require(process.argv[1])});
      global.MacroDeskLagLabel=(...args)=>args.join('/')==='2026-12-11/EURUSD/USDJPY'?'stale by 1':'';
      require('./site/hybrid.js');
      const el=sink();
      MacroDeskHybrid.render(el,{esc:String,store:()=>'{"view":"evolving"}',active:()=>true})
          .then(()=>assert.match(el.child.body.innerHTML,/through 2026-12-11.*stale by 1/));
    """, str(path / "hybrid.json")], check=True)
