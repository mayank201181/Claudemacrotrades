"""Rebuild the BoJ panel with C12 clocks, signals and neighbour distance.

Run --replay for the event ledger only. For a full rebuild unpack pinned C12
in work/c12 and fetch D03. Run --offline for cached raw input. The target has
no post-event prices. All horizons start at the last pre-meeting mark.
"""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO

import numpy as np
import pandas as pd

from t02_sources import C12, CACHE, ROOT, WORK, acquire, verify_c12


def use_c12():
    """Only raw reconstruction needs the two historical PRs."""
    global early_fx, fx, neighbours, rates, tff
    verify_c12()
    sys.path.insert(0, str(C12 / "code"))
    import early_fx
    import fx
    import neighbours
    import rates
    import tff


PRE = pd.Timestamp("2026-12-17")
EVENT = pd.Timestamp("2026-12-18")
H = (0, 1, 5, 20)
FX = [f"fx_{h}_pct" for h in H]
Y2 = [f"post_{h}_bp" for h in H]


def markets():
    """C12's NY price samples in the requested USDJPY direction."""
    fx.CACHE = early_fx.CACHE = CACHE
    fx.END = PRE
    early = early_fx.marks("BoJ", early_fx.minute_prices("BoJ", False)).set_index("date")
    data = pd.concat([pd.read_parquet(f, columns=["time", "close"])
                      for f in sorted(CACHE.glob("OANDA_USDJPY*.parquet"))], ignore_index=True)
    start = pd.to_datetime(data.time, unit="s", utc=True).dt.tz_convert(fx.NY)
    assert start.dt.hour.eq(17).all() and start.dt.minute.eq(0).all()
    end = start.dt.tz_localize(None).dt.normalize() + fx.DAY
    daily = pd.Series(data.close.to_numpy(), index=end).dropna()
    daily = daily[daily.index.weekday < 5]
    hourly = fx.yahoo("USDJPY")
    common = hourly.index.intersection(daily.index)
    assert len(common) >= 4 and (daily[common] / hourly[common] - 1).abs().max() < .005
    assert hourly.index.equals(pd.bdate_range("2026-12-02", PRE))
    x = pd.concat([1 / early.home_value, daily.loc[daily.index < hourly.index.min()], hourly]).sort_index()
    fx.check_prices(x)
    dxy = fx.yahoo("DXY")
    assert dxy.index[-1] == x.index[-1] == PRE
    yields = []
    for file in ["jgb.csv", "jgbcur.csv"]:
        part = pd.read_csv(CACHE / file, encoding="cp932", skiprows=1, na_values="-")
        dates = pd.to_datetime(part.Date, errors="coerce", format="%Y/%m/%d")
        yields.append(pd.Series(part["2Y"].to_numpy(), index=dates))
    y = pd.concat(yields).dropna()
    y = y[y.index.notna() & ~y.index.duplicated(keep="last")].sort_index().loc["1998":PRE]
    assert y.index.is_unique and y.index[-1] == PRE
    return x, y, dxy


def positioning():
    """Last available TFF net, percentile and weekly change. Verify gross changes too."""
    with (C12 / "code" / "tff_inputs.csv").open() as f:
        pins = {r["file"]: r["selected_sha256"] for r in csv.DictReader(f)}
    panel = {}
    # The oldest hike after TFF's July 2010 introduction was in March 2024.
    for yr in range(2021, 2027):
        file = f"tff{yr}.zip"
        data = tff.annual(CACHE / file)
        assert tff.digest(data) == pins[file]
        panel.update(data)
    with (C12 / "code" / "tff_calendar.csv").open() as f:
        updates = {date.fromisoformat(r["position_date"]): date.fromisoformat(r["updated"])
                   for r in csv.DictReader(f)}
    for d in [date(2026, 12, 8), tff.LAST]:
        assert tff.weekly(CACHE / f"cftc{d:%d%m}.htm", d, panel) == updates[d]
    history = tff.history(panel, updates)
    # Build gates *before* allowing a later lookup. C12's CUT also gates the new Monday report.
    assert history[2][tff.MARKETS["BoJ"], tff.LAST] == date(2026, 12, 16)

    def snapshot(day):
        # CFTC lists 16 and 18 December, no 17th report. Day 17 has the same gate as 16.
        out = tff.state("BoJ", min(day.date(), tff.CUT), history)
        if "tff_date" in out:
            out["tff_age_days"] = (day.date() - out["tff_date"]).days
            previous, latest = [panel[out[k], out["tff_code"]] for k in ("tff_change_from", "tff_date")]
            out["gross_short_change"] = latest[1] - previous[1]
            out["gross_long_change"] = latest[0] - previous[0]
            assert out["gross_long_change"] - out["gross_short_change"] == out["tff_change"]
        return out

    return snapshot


def current_price(policy):
    """C12 JSDA term proxy. No assumption about a probability distribution."""
    repo = pd.read_csv(CACHE / "mesa_trr_1m.csv", index_col="date", parse_dates=["date"]).trr_1m
    b = rates.basis_history(repo, policy, 30)
    quotes = []
    for at in (PRE, PRE - 7 * fx.DAY):
        w, prior = rates.last(repo, at), rates.last(policy, at, lag=6)
        basis = b.loc[w - 365 * fx.DAY:w - fx.DAY]
        assert w == at and len(basis) >= 20 and prior <= w < EVENT < w + 30 * fx.DAY
        quotes.append(100 * (repo.at[w] - policy.at[prior] - basis.median()))
    return dict(priced_bp=quotes[0], repricing_bp=quotes[0] - quotes[1],
                price_quote_pct=repo.at[PRE], price_base_pct=policy.iloc[-1],
                price_base_date=policy.index[-1], price_basis_bp=b.loc[PRE-365*fx.DAY:PRE-fx.DAY].median()*100)


def yen_buys():
    """Cap the quarterly source at 2026Q3. October's zero covers the Sep hike tail."""
    with (CACHE / "feio.csv").open(encoding="cp932") as f:
        rows = list(csv.reader(f))
    assert any(r[3] == "July - September 2026" for r in rows)
    oct_report = (CACHE / "oct.html").read_text()
    assert "September 29, 2026 through October 28, 2026" in oct_report
    assert "&yen;0</p>" in "".join(oct_report.split())
    buys = []
    year = month = day = None
    for row in rows:
        if "bought" not in row[8]:
            continue
        if row[3]:
            year = row[3]
        if row[4]:
            month = row[4]
        if row[5]:
            day = row[5]
        if "Japanese yen (bought)" in row[8]:
            stamp = datetime.strptime(f"{year}-{month}-{day}", "%Y-%b-%d")
            assert int(row[6].replace(",", "")) > 0
            buys.append(stamp)
    dates = pd.DatetimeIndex(buys)
    assert dates.is_monotonic_increasing and dates.max() >= pd.Timestamp("2026-08-03")
    return dates[dates <= "2026-09-30"]


def reactions(s, date0, before, kind):
    j = s.index.get_loc(date0)
    assert s.index[j-1] == before and s.index[j+20] <= min(PRE, date0 + 40 * fx.DAY)
    out = {}
    for h in H:
        v = s.iloc[j+h]
        out[f"{kind}_{h}_date"] = s.index[j+h].date().isoformat()
        if kind == "fx":
            out[f"fx_{h}_pct"] = (v / s.loc[before] - 1) * 100
        else:
            out[f"post_{h}_bp"] = (v - s.loc[before]) * 100
    return out


def make_panel():
    x, y, dxy = markets()
    states = fx.state(x)
    tff_at, buys = positioning(), yen_buys()
    policy = pd.read_csv(CACHE / "bisJP.csv", index_col="TIME_PERIOD",
                         parse_dates=["TIME_PERIOD"]).OBS_VALUE.dropna().loc[:PRE]
    events = pd.read_csv(C12 / "events.csv", low_memory=False)
    events = events.query("bank == 'BoJ' and kind == 'decision' and action == 'hike'").copy()
    raw = subprocess.check_output(["git", "show", f"{fx.D03}:research/d03/code/t1_events.csv"], cwd=ROOT)
    assert sha256(raw).hexdigest() == fx.D03_LEDGER
    d03 = pd.read_csv(BytesIO(raw)).query("bank == 'BoJ'").set_index("decision")
    effective = policy[policy.diff().gt(0)].loc["2000":].index
    # BIS resumes the short-rate series in August 2000 after the zero-rate hiatus.
    assert list(effective) == list(pd.to_datetime(d03.effective.iloc[1:]))
    assert policy.loc["2000":].index[0].date().isoformat() == d03.effective.iloc[0]
    assert list(events.date) == list(d03.index) and len(events) == 9
    rows = []
    for _, event in events.iterrows():
        clock = fx.roll(event.release_utc)
        day, pre = pd.Timestamp(event.date), pd.Timestamp(event.pre_date)
        assert clock.pre == pre and clock.day0 == day and not clock.tie
        r = event.to_dict()
        r.update(states.loc[pre].to_dict())
        r.update(tff_at(pre))
        r.update(rates.yield_window(y, pre, "MoF JGB"))
        r.update(reactions(x, day, pre, "fx"))
        r.update(reactions(y, day, r["y2_date"], "post"))
        for h in (0, 1, 5):
            # Cross-check the C12 reciprocal convention and D03 yields independently.
            assert np.isclose((1 + r[f"fx_{h}_pct"]/100) * (1 + event[f"fx_{h}_pct"]/100), 1, rtol=1e-9)
            assert r[f"fx_{h}_date"] == event[f"fx_{h}_date"]
            old = d03.at[event.date, f"y2_{h}_bp"]
            assert pd.isna(old) or np.isclose(old, r[f"post_{h}_bp"])
        for key in ("y2_5_bp", "y2_21_bp", "rv_ratio", "tff_net", "tff_pctile", "tff_change"):
            assert np.isclose(r[key], event[key], equal_nan=True), (event.date, key, r[key], event[key])
        r["fx_asset"] = "USDJPY"
        r["effective"] = d03.at[event.date, "effective"]
        r["intervention_source"] = "MoF FEIO" + (" + 30 Oct monthly" if day.month == 9 else "")
        assert r["y2_date"] == pre
        r["mof_end"] = x.index[x.index.get_loc(day) + 10]
        assert r["mof_end"] <= pd.Timestamp("2026-10-28")
        r["bought"] = bool(((buys > day) & (buys <= r["mof_end"])).any())
        rows.append(r)
    hist = pd.DataFrame(rows)
    latest = pd.Series({"kind": "setup", "bank": "BoJ", "date": str(EVENT.date()), "pre_date": str(PRE.date()),
                        "source": "D04 brief + 17 Dec recap", "price_method": "JSDA Tokyo repo 1m",
                        "fx_mark": "Yahoo hourly 17 NY", "action": "pending", "price_date": str(PRE.date()),
                        **states.loc[PRE].to_dict(), **rates.yield_window(y, PRE, "MoF JGB"),
                        **current_price(policy), **tff_at(PRE),
                        "y2_level": y.iloc[-1], "dxy_5d_pct": (dxy.iloc[-1]/dxy.iloc[-6] - 1) * 100})
    assert hist[FX + Y2].notna().all().all() and hist.fx_20_date.max() <= latest.pre_date
    neighbours.AS_OF = "2026-12-17T22:00:00Z"
    ranks = neighbours.ranked(hist, latest, None)
    assert set(ranks.date) == set(hist.date)
    hist = hist.join(ranks[["distance", "matched_fields", "active_fields"]])
    hist["rank"] = hist.distance.rank(method="first").astype(int)
    return hist, latest


LEDGER = ROOT / "code" / "t02_events.csv"
FIELDS = """kind date pre_date action effective delivered_bp source release_utc clock_note
            fx_mark y2_source intervention_source rank distance matched_fields active_fields
            fx_5d_start fx_5d_pct z_5d fx_21d_start fx_21d_pct z_21d fx_63d_pct z_63d
            above_50 above_200 mom_20_sign from_high_pct from_low_pct rv_20_pct rv_median_pct
            rv_ratio dxy_5d_pct y2_date y2_5_date y2_5_bp y2_21_date y2_21_bp
            price_date price_method priced_bp repricing_bp tff_date tff_release tff_change_from
            tff_net tff_change tff_n tff_pctile tff_age_days gross_long_change gross_short_change
            fx_0_date fx_0_pct fx_1_date fx_1_pct fx_5_date fx_5_pct fx_20_date fx_20_pct
            post_0_date post_0_bp post_1_date post_1_bp post_5_date post_5_bp post_20_date post_20_bp
            mof_end bought""".split()
DISPLAY = ["fx_pre", "y2_level", "price_quote_pct", "price_base_pct", "price_base_date", "price_basis_bp"]


def write_ledger(hist, target):
    """Derived responses, input dates, evidence labels and displayed setup quotes only."""
    ledger = pd.DataFrame([*hist[FIELDS].to_dict("records"), target.reindex(FIELDS + DISPLAY).to_dict()])
    ledger.to_csv(LEDGER, index=False, date_format="%Y-%m-%d", float_format="%.12g", lineterminator="\n")


def read_ledger():
    ledger = pd.read_csv(LEDGER, parse_dates=["mof_end", "y2_date", "price_base_date"])
    h = ledger.loc[ledger.kind.eq("decision")].copy()
    h["bought"] = h.bought.astype(bool)
    h[["rank", "active_fields", "matched_fields"]] = h[["rank", "active_fields", "matched_fields"]].astype(int)
    t, = [r for _, r in ledger[ledger.kind.eq("setup")].iterrows()]
    assert h.date.is_unique and h.date.lt(t.date).all() and len(h) == 9
    assert h.y2_date.eq(pd.to_datetime(h.pre_date)).all()
    assert h.fx_0_date.eq(h.date).all() and h.post_0_date.eq(h.date).all()
    assert h.tff_net.isna().equals(h.date.lt("2010-07-23"))
    assert h.tff_net.dropna().lt(0).all() and t.tff_net < 0
    assert t.tff_date == "2026-12-14" and t.tff_release == "2026-12-16"
    assert h[FX + Y2].notna().all().all() and t[FX + Y2].isna().all()
    assert sorted(h["rank"]) == list(range(1, len(h) + 1))
    assert h.pre_date.lt(h.date).all() and h.fx_20_date.le(t.pre_date).all()
    assert h.post_20_date.le(t.pre_date).all() and h.tff_release.fillna("").le(h.pre_date).all()
    assert t.pre_date == str(PRE.date()) and t.tff_release <= t.pre_date
    return h, t


def main(offline, replay):
    WORK.mkdir(exist_ok=True, parents=True)
    if not replay:
        use_c12()
        acquire(offline)
        write_ledger(*make_panel())
    h, t = read_ledger()
    cols = ["date", "rank", "distance", "fx_5d_pct", "fx_21d_pct", "rv_ratio", "tff_net",
            "tff_change", "gross_short_change", "bought", *FX, *Y2]
    print(h[cols].round(3).to_string(index=False))
    print(f"Setup {t.date}, prior close {t.pre_date}, prior MoF quote {t.y2_date:%Y-%m-%d}")
    from t02_report import report
    report(h, t, FX, Y2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="Use cached raw inputs")
    mode.add_argument("--replay", action="store_true", help="Render published event ledger only")
    main(**vars(parser.parse_args()))
