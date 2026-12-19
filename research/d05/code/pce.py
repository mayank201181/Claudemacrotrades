"""D05 topic 4. Run python code/pce.py from research/d05 after prices.py.

Read C03's published D0 cells, recover them from dated events and market marks,
then condition on pre-event information. USDJPY is a new 17:00 NY extension.
No C03 study or scoring script is executed.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
import requests

from common import nearest, price, states

WORK = Path("work/pce")
C03 = Path("work/research/c03")
CODE = Path("code")
ASSETS = {"US2Y": "US_2Y", "DXY": "DXY", "USDJPY": None, "SPX": "US_EQ"}
CUT = pd.Timestamp("2026-12-18 22:00:00Z")
DUE = pd.Timestamp("2026-12-23 13:30:00Z")
HOT, COLD, INK, GRID = "#b34727", "#007f79", "#16324f", "#dce5eb"


def save(frame, name):
    frame.to_csv(CODE / f"pce_{name}.csv", index=False, float_format="%.10g",
                 date_format="%Y-%m-%d", lineterminator="\n")


def inputs():
    """Every extra source here is a public, dated, immutable file on the allowlist."""
    WORK.mkdir(parents=True, exist_ok=True)
    for row in pd.read_csv(CODE / "pce_sources.csv").itertuples():
        assert pd.Timestamp(row.commit_utc) <= CUT
        assert re.fullmatch(r"https://raw\.githubusercontent\.com/[^/]+/[^/]+/[0-9a-f]{40}/.+", row.url)
        if row.source == "C03":
            path = C03 / row.file
        else:
            path = WORK / row.file
            if not path.exists():
                data = requests.get(row.url, timeout=60, allow_redirects=False)
                if data.status_code != 200 or sha256(data.content).hexdigest() != row.sha256:
                    raise ValueError(f"Missing or changed public archive {row.file}")
                path.write_bytes(data.content)
        if sha256(path.read_bytes()).hexdigest() != row.sha256:
            raise ValueError(f"Changed snapshot {row.file}")


def calendar():
    """Check the live month, contemporaneous calendar expectations and wire prints."""
    dates = pd.read_csv(C03 / "code/calendar_schedule.csv")
    due = dates.loc[(dates.event == "US_CORE_PCE") & (dates.release_utc == DUE.strftime("%Y-%m-%dT%H:%M:%SZ"))]
    assert len(due) == 1 and due.status.iloc[0] == "scheduled"
    q = {}
    for f in ["forexfactory", "myfxbook"]:
        data = json.loads((WORK / f).read_text())
        assert pd.Timestamp(data["updated_at"]) <= CUT
        q.update({r["id"]: r for r in data["events"] if r["country"] == "USD"})
    for i in ["ff_148238", "mfb_319261", "mfb_319265", "ff_148189", "ff_148177",
              "ff_148313", "ff_148250", "ff_148262"]:
        assert pd.Timestamp(q[i]["datetime"]) == DUE and not q[i]["actual"]
    assert "(Nov)" in q["mfb_319261"]["title"] and "YoY" in q["mfb_319265"]["title"]
    tv, = (r for r in json.loads((WORK / "tv18").read_text())
           if r["ulke"] == "US" and r["olay"] == "Core PCE Price Index MoM"
           and r["tarih"] == "2026-12-23" and r["saat"] == "16:30")
    assert tv["gercek"] is None
    num = lambda i, key: float(q[i][key].removesuffix("%"))
    mm = num("ff_148238", "consensus")
    assert mm == num("mfb_319261", "consensus") == tv["tahmin"]
    assert num("ff_148406", "actual") == num("mfb_318658", "actual")
    assert num("ff_148406", "consensus") == num("mfb_318658", "consensus")
    wire = {x["guid"]: x for day in (10, 15)
            for x in json.loads((WORK / f"fj{day}.json").read_text())}
    out = dict(mm=mm, yy=num("mfb_319265", "consensus"), prior=num("ff_148238", "previous"))
    for key, i, guid in [("cpi", "ff_148341", "9888659"), ("core_cpi", "ff_148370", "9888661"),
                         ("ppi", "ff_148394", "9894984"), ("core_ppi", "ff_148406", "9894985")]:
        time = pd.Timestamp(wire[guid]["published_at"])
        assert pd.Timestamp(q[i]["datetime"]) <= time < CUT
        msg = wire[guid]["headline"]
        assert f'Actual {q[i]["actual"]} (Forecast {q[i]["consensus"]},' in msg
        out[key] = num(i, "actual")
        out[key + "_forecast"] = num(i, "consensus")
    return out


def panel(now):
    """Join earlier CPI by economic reference month and separately by release month."""
    events = pd.read_csv(C03 / "events.csv", low_memory=False)
    e = events.loc[events.event.isin(["US_CORE_PCE", "US_CPI", "US_CORE_CPI"])
                   & events["sample"].ne("warmup")].copy()
    e["date"] = pd.to_datetime(e.release_local_date)
    e["ref"] = pd.to_datetime(e.evidence_period, format="mixed", errors="coerce").dt.to_period("M")
    e["month"] = e.date.dt.to_period("M")
    # The combined Oct/Nov 2025 release does not have a single CPI reference month.
    assert list(e.loc[e.ref.isna(), "evidence_period"]) == ["October and November 2025"]
    p = e.loc[e.event == "US_CORE_PCE"].set_index("date")[
        ["release_utc", "ref", "month", "actual", "consensus", "surprise", "timing",
         "sd_3y", "z", "pre_z"]].copy()
    assert p.index.is_unique and p.index.is_monotonic_increasing
    assert np.allclose(p.actual - p.consensus, p.surprise)
    assert np.allclose(p.surprise / p.sd_3y, p.z)
    clocks = pd.to_datetime(p.release_utc, utc=True)
    ny = clocks.dt.tz_convert("America/New_York")
    assert ny.dt.strftime("%H:%M").isin(["08:30", "10:00"]).all()
    assert np.array_equal(ny.dt.tz_localize(None).dt.normalize(), p.index)
    scale = p.loc[(clocks >= DUE - pd.DateOffset(years=3)) & (clocks < DUE), "surprise"]
    now.update(sd=scale.std(), sd_n=len(scale))
    for event, prefix in [("US_CPI", "cpi"), ("US_CORE_CPI", "core_cpi")]:
        c = e.loc[e.event == event, ["ref", "month", "date", "actual", "consensus", "surprise"]]
        assert c.ref.is_unique and c.month.is_unique
        actual = c.loc[c.ref == pd.Period("2026-11", freq="M")].iloc[0]
        assert actual.actual == now[prefix] and actual.consensus == now[prefix + "_forecast"]
        p = p.join(c.set_index("ref")[["date", "actual", "surprise"]].add_prefix(prefix + "_"), on="ref")
        prev = p[prefix + "_date"]
        assert (prev.isna() | (prev < p.index)).all()
        # An earlier CPI in the same calendar month is a different question.
        alt = prefix + "_calendar_"
        p = p.join(c.set_index("month")[["date", "surprise"]].add_prefix(alt), on="month")
        future = p[alt + "date"] >= p.index
        p.loc[future, alt + "date"] = pd.NaT
        p.loc[future, alt + "surprise"] = np.nan
    return p


def bridge(p, now):
    """Aggregate monthly association. No component data or reconstructed weights."""
    names = ["time", "currency", "impact", "name", "value", "forecast", "previous"]
    q = pd.read_csv(WORK / "gb_events.csv", names=names, low_memory=False)
    q = q[(q.currency == "USD") & (q.name == "Core PPI m/m")].copy()
    q["core_ppi_date"] = pd.to_datetime(q.time, utc=True).dt.tz_localize(None).dt.normalize()
    # Calendar rows lack a reference period. Infer prior month only for unique,
    # regular releases within eight days of that period's CPI. Exclude backlogs.
    q["ref"] = q.core_ppi_date.dt.to_period("M") - 1
    q = q.loc[~q.ref.duplicated(keep=False)].set_index("ref")
    q["core_ppi_actual"] = q.value.str.rstrip("%").astype(float)
    p = p.join(q[["core_ppi_date", "core_ppi_actual"]], on="ref")
    valid = ((p.ref >= pd.Period("2014-01", freq="M")) & (p.core_ppi_date < p.index)
             & ((p.core_ppi_date - p.core_cpi_date).dt.days.abs() <= 8))
    p.loc[~valid, "core_ppi_date"] = pd.NaT
    p.loc[~valid, "core_ppi_actual"] = np.nan
    sample = p.loc[valid]
    x = np.column_stack([np.ones(len(sample)), sample.core_cpi_actual, sample.core_ppi_actual])
    coeff = np.linalg.lstsq(x, sample.actual, rcond=None)[0]
    p.loc[valid, "bridge_fit"] = x @ coeff
    p["bridge_residual"] = p.actual - p.bridge_fit
    same = sample.loc[(sample.core_cpi_actual == now["core_cpi"]) &
                      (sample.core_ppi_actual == now["core_ppi"])]
    now.update(fit=np.dot(coeff, [1, now["core_cpi"], now["core_ppi"]]), beta=coeff,
               n=len(sample), mae=p.bridge_residual.abs().mean(), same_n=len(same),
               same_median=same.actual.median(), ppi_effect=coeff[2] * (
                   now["core_ppi"] - now["core_ppi_forecast"]))
    return p


def marks(p, now):
    """All PCE announcements precede these NY marks. Keep each actual endpoint."""
    panels, targets = {}, {}
    for asset in ASSETS:
        px = price(asset)
        if asset == "US2Y":
            # 15:30 CMT marks can coincide with CFTC publication. Use the last
            # unambiguously earlier report in each historical feature row.
            state = states(asset, px=px, kind="yield", y2=px, local=True)
        else:
            state = states(asset)
        assert px.index[-1] == CUT.tz_localize(None).normalize()
        i = px.index.searchsorted(p.index)
        assert (i > 0).all() and (i < len(px)).all()
        pre, end = px.index[i - 1], px.index[i]
        assert (pre < p.index).all() and (end >= p.index).all()
        assert (p.index - pre).days.max() < 7 and (end - p.index).days.max() < 7
        a, b = px.to_numpy()[i - 1], px.to_numpy()[i]
        p[asset + "_pre"], p[asset + "_end"] = pre, end
        p[asset] = np.round(100 * (b - a), 8) if asset == "US2Y" else 100 * np.log(b / a)
        s = state.loc[pre].copy()
        s.index = p.index
        s["d0"] = p[asset]
        panels[asset] = s
        # The provisional snapshot is as of Friday 17 NY, after publication.
        targets[asset] = (states(asset, kind="yield").iloc[-1]
                          if asset == "US2Y" else state.iloc[-1])
        if asset == "US2Y":
            p["y5_start"] = px.index[i - 6]
            p["y5_bp"] = np.round(100 * (a - px.to_numpy()[i - 6]), 8)
            assert np.allclose(p.y5_bp, s.y5, equal_nan=True)
            now.update(y5=targets[asset].y5, y5_start=px.index[-6], y5_end=px.index[-1])
    return panels, targets


def groups(p):
    """Every CPI split uses a print known before that PCE release."""
    yield "Pooled", p.z.notna(), p.z
    yield "Strict pre-release", p.pre_z.notna(), p.pre_z
    for name, select in [("up", p.y5_bp > 0), ("flat", p.y5_bp == 0),
                         ("down", p.y5_bp < 0), ("flat/down", p.y5_bp <= 0)]:
        yield "2y " + name, select, p.z
    for kind, col in [("CPI", "cpi_surprise"), ("Core CPI", "core_cpi_surprise"),
                      ("Calendar CPI", "cpi_calendar_surprise"),
                      ("Calendar core CPI", "core_cpi_calendar_surprise")]:
        x = p[col]
        for sign, take in [("low", x < 0), ("inline", x == 0), ("high", x > 0)]:
            label = kind + " " + sign
            yield label, take, p.z
            for rate, include in [("up", p.y5_bp > 0), ("flat/down", p.y5_bp <= 0)]:
                yield label + " / 2y " + rate, take & include, p.z


def estimate(y, z):
    """OLS with intercept, as C03. No coefficient on a constant or n below five."""
    ok = y.notna() & z.notna()
    x, y = z[ok], y[ok]
    values = dict(n=len(y), misses=int(x.ne(0).sum()), upside=int(x.gt(0).sum()),
                  downside=int(x.lt(0).sum()), slope_1sd=np.nan, mean_d0=y.mean(),
                  median_d0=y.median(), up=int(y.gt(0).sum()), down=int(y.lt(0).sum()),
                  flat=int(y.eq(0).sum()), mean_upside=y[x > 0].mean(),
                  mean_downside=y[x < 0].mean(), max_weight=np.nan)
    if len(y) >= 5 and x.nunique() > 1:
        z0 = x - x.mean()
        values.update(slope_1sd=(z0 @ (y - y.mean())) / (z0 @ z0),
                      max_weight=(z0 ** 2).max() / (z0 @ z0))
    return values


def condition(x, side, threshold):
    if side == ">":
        return x > threshold
    if side == "<=":
        return x <= threshold
    if side == "<":
        return x < 0
    if side == "=":
        return x == 0
    if side == "<-1":
        return x < -1
    if side == "-1..+1":
        return x.between(-1, 1)
    if side == ">+1":
        return x > 1
    raise ValueError(side)


def results(p, panels, targets):
    from common import LIMIT, split

    table = pd.read_csv(C03 / "reaction_table.csv", usecols=[
        "event", "asset", "window", "regime", "n", "n_nonzero", "slope_1sd", "n_pos", "n_neg"])
    table = table[(table.event == "US_CORE_PCE") & (table.window == "D0")].set_index(["asset", "regime"])
    assert not {"JP_FX", "USDJPY"}.intersection(table.index.get_level_values("asset"))
    rows, neighbours = [], []
    windows = {"US2Y": "US 2y ~15:30 ET", "DXY": "DXY daily 21 UTC proxy",
               "USDJPY": "USDJPY 17 NY", "SPX": "SPX cash close"}
    for asset, c03_asset in ASSETS.items():
        s, t = panels[asset], targets[asset]
        base = dict(asset=asset, window="last before to first after, " + windows[asset],
                    unit="bp" if asset == "US2Y" else "log %")
        assert s.index.equals(p.index) and np.allclose(s.y5, p.y5_bp)
        assert s.pre.lt(s.index).all() and s.released.le(s.pre).all()
        for name, mask, z in groups(p):
            stats = estimate(p.loc[mask, asset], z.loc[mask])
            orig = np.nan
            if c03_asset and name in {"Pooled", "Strict pre-release"}:
                regime = "all" if name == "Pooled" else "pre_only/all"
                row = table.loc[(c03_asset, regime)]
                assert stats["n"] == row.n and stats["misses"] == row.n_nonzero
                assert stats["upside"] == row.n_pos and stats["downside"] == row.n_neg
                assert abs(stats["slope_1sd"] - row.slope_1sd) < 1e-8
                orig = row.slope_1sd
            rows.append(dict(**base, split=name, bucket="", **stats, c03_published=orig))
        # Keep the standard D05 split's raw counts and compute per-SD slopes too.
        for row in split(s, ["d0"]).itertuples():
            value = s[row.feature].astype(float)
            threshold = LIMIT.get(row.feature, 0)
            select = condition(value, row.bucket, threshold)
            stats = estimate(s.loc[select, "d0"], p.loc[select, "z"])
            assert stats["n"] == row.n and stats["up"] == row.up and stats["flat"] == row.flat
            rows.append(dict(**base, split=row.feature, bucket=row.bucket,
                             threshold=threshold if row.bucket in {">", "<="} else np.nan,
                             pre_median=value[select].median(), **stats))
        near = nearest(s, t, ["d0"], k=7, own_2y=asset == "US2Y").copy()
        assert len(near) == 7 and near.index.is_unique and near.distance.is_monotonic_increasing
        # Leave the target outcome blank, never use it in the distance.
        for rank, (date, r) in enumerate([(DUE.tz_localize(None).normalize(), t), *near.iterrows()]):
            entry = dict(**base, rank=rank, release_date=date, **r.to_dict())
            entry.update({key: (p.loc[date, key] if rank else None)
                          for key in [asset + "_end", "surprise", "z", "cpi_surprise"]})
            entry["end"] = entry.pop(asset + "_end")
            neighbours.append(entry)
    ledger = pd.DataFrame(rows)
    save(ledger, "splits")
    save(pd.DataFrame(neighbours), "nearest")
    event_log = p.reset_index().rename(columns={"date": "release_date"})
    for k in ["ref", "month"]:
        event_log[k] = event_log[k].astype("string")
    save(event_log, "events")
    return ledger


def chart(p):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.65), dpi=165)
    fig.subplots_adjust(left=.07, right=.97, top=.745, bottom=.24, wspace=.22)
    fig.text(.028, .93, "Core PCE  |  Few upside surprises in Friday’s setup",
             fontsize=16, color=INK, fontweight="bold", ha="left")
    mask = (p.cpi_surprise == 0) & (p.y5_bp > 0)
    n = int(mask.sum())
    fig.text(.028, .865,
             f"Jan 2012 – Nov 2026    •    {len(p)} releases    •    {n} after in-line headline CPI and a higher 2y over the prior five sessions",
             color="#40576a", fontsize=10)
    palette = [("#91a5b7", p), (COLD, p.loc[mask]), (HOT, p.loc[mask & (p.z > 0)])]
    for ax, asset, title in zip(axes, ["US2Y", "DXY"], ["2y Treasury yield  ·  bp", "DXY  ·  log %"]):
        ax.set_title(title, loc="left", color=INK, fontsize=11.5, weight="bold", pad=9)
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=GRID, linewidth=.75)
        ax.axvline(0, color="#a3b6c2", linewidth=.7)
        ax.axhline(0, color="#a3b6c2", linewidth=.7)
        for j, (color, subset) in enumerate(palette):
            ax.scatter(subset.z, subset[asset], s=[20, 31, 61][j], color=color,
                       edgecolor="white", linewidth=.5, alpha=[.56, .90, 1][j], zorder=3 + j)
        z = p.loc[mask, "z"]
        y = p.loc[mask, asset]
        b = estimate(y, z)["slope_1sd"]
        xs = np.array([z.min(), z.max()])
        ax.plot(xs, y.mean() + b * (xs - z.mean()), color=COLD, linewidth=1.75, zorder=2)
        ax.set_xlim(-3.5, 3.5)
        ax.margins(y=.11)
        ax.tick_params(axis="both", colors=INK, labelsize=9, length=0, pad=5)
        ax.set_xlabel("Core PCE surprise  ·  prior 3y SD", fontsize=9.5, color=INK, labelpad=7)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x, pos: f"{x:g}"))
    for x, color, label in [
        (.03, "#91a5b7", "All releases"),
        (.21, COLD, f"Setup and fitted slope (n={n})"),
        (.575, HOT, f"Upside surprises within setup (n={sum(mask & (p.z > 0))})"),
    ]:
        fig.text(x, .108, "●", color=color, fontsize=11, va="center")
        fig.text(x + .019, .106, label, color=INK, fontsize=9.5, va="center")
    fig.text(.03, .034,
             "D0 runs from the last mark before release to the first after. Overlapping dots. C03, Treasury / Fed H.15, Yahoo.",
             fontsize=8.3, color="#40576a")
    fig.savefig("charts/pce.png", facecolor="white", metadata={"Software": "D05"})
    plt.close(fig)


def report(p, now, ledger, targets):
    cells = ledger.loc[ledger.bucket == ""].set_index(["split", "asset"])
    key = "CPI inline / 2y up"
    joint = cells.loc[(key, "US2Y")]
    actual = p.loc[(p.cpi_surprise == 0) & (p.y5_bp > 0) & (p.z > 0), "US2Y"]
    assert len(actual) == joint.upside and now["y5"] > 0 and now["sd"] > 0
    assert now["cpi"] == now["cpi_forecast"] and now["core_cpi"] == now["core_cpi_forecast"]
    assert round(now["fit"], 1) == now["mm"]
    # 15 Dec is five Treasury observations before 22 Dec if 21 and 22 Dec both print.
    ust = price("US2Y")
    threshold = ust.loc["2026-12-15"]
    assert len(ust.loc["2026-12-15":]) == 4
    rows = [
        ("All", "Pooled"), ("2y up", "2y up"), ("2y flat/down", "2y flat/down"),
        ("CPI below", "CPI low"), ("CPI in line", "CPI inline"), ("CPI above", "CPI high"),
        ("**In line, 2y up**", key), ("In line, 2y flat/down", "CPI inline / 2y flat/down"),
        ("Strict survey timing", "Strict pre-release"),
    ]
    table = ["| Pre-release split | n / nonzero | 2y bp | DXY % | USDJPY % | SPX % |",
             "|---|---:|---:|---:|---:|---:|"]
    for label, name in rows:
        x = cells.loc[name].reindex(list(ASSETS))
        assert x.n.nunique() == x.misses.nunique() == 1
        numbers = " | ".join(f"{v:+.2f}" if k == "US2Y" else f"{v:+.3f}"
                             for k, v in x.slope_1sd.items())
        table.append(f"| {label} | {x.n.iloc[0]} / {x.misses.iloc[0]} | {numbers} |")
    body = "\n".join(table)
    direct = "https://github.com/mayank201181/Claudemacrotrades/tree/9d8052a742960f610468e3fbab950ae261984177/research/c03"
    changes = ", ".join(f"{v:+.0f}" for v in actual).replace("-", "−")
    u = targets["US2Y"]
    retrospective = p.timing.eq("retrospective").sum()
    unmatched = p.cpi_surprise.isna().sum()
    text = f"""## 4. US core PCE · Wed 23 Dec, 08:30 New York / 21:30 Singapore

**Skip the pre-release 2y short.** November core CPI met expectations at {now['core_cpi']:+.1f}% m/m. Core PPI printed {now['core_ppi']:+.1f}% vs {now['core_ppi_forecast']:+.1f}%, adding {now['ppi_effect']:.3f} pp to the [core CPI/PPI regression](code/pce_events.csv). The aggregate fit puts core PCE at **{now['fit']:+.3f}%** vs [three calendars](code/pce_sources.csv) at {now['mm']:+.1f}% m/m (Myfxbook {now['yy']:+.1f}% y/y, panels unknown). Jan 2014–Oct 2026, n={now['n']}, in-sample MAE {now['mae']:.3f} pp. PPI reference months are inferred from release dates. The {now['same_n']} exact input matches had median PCE of {now['same_median']:+.1f}%.

**D0 change per +1 SD surprise**, Jan 2012–Nov 2026. [C03]({direct}) slopes with intercepts from the last mark before to the first after each release. Treasury ~15:30 ET, DXY daily proxy, SPX cash close. USDJPY extends the same shocks to 17:00 NY. FX and equity moves are log returns. The 2y split uses five sessions through the prior mark. One SD now equals {now['sd']:.3f} pp (prior three years, n={now['sd_n']}).

{body}

Headline CPI matched consensus at {now['cpi']:+.1f}% m/m. The 2y rose {now['y5']:.0f} bp to {u.level:.2f}% from 11 to 18 Dec. Switch rows if the 22 Dec mark is at or below the 15 Dec {threshold:.2f}% close. Among {joint.n} matching cases, just {joint.upside} upside PCE surprises saw D0 yield moves of {changes} bp. GDP and durables coincide. A 0.3% print would be about +2 SD on the rounded calendar, so require a confirming front-end selloff. Leveraged funds were net short {abs(u.net):,.0f} 2y futures on 16 Dec, released 18 Dec (net balance at the {u.pctile:.0f}th percentile over three years, a small short by recent standards).

CPI matches the same reference month ({unmatched} combined release excluded). {retrospective}/{len(p)} quotes are retrospective. The strict row uses pre-release quotes and its own scale. [Full splits including core CPI and release-month CPI](code/pce_splits.csv) · [Seven nearest per asset and D0 outcomes using Friday’s provisional state](code/pce_nearest.csv).

![D0 responses to standardized core PCE surprises and the three positive surprises in the matching setup](charts/pce.png)
"""
    digest = dict(topic="US core PCE", headline=(
        f"23 Dec core PCE. November CPI/PPI fit {now['fit']:+.3f}% m/m vs calendars {now['mm']:+.1f}%. "
        f"The core PPI beat adds {now['ppi_effect']:.3f}pp. Skip the pre-release 2y short."),
        n=int(now["n"]), caveat=(
            f"Jan 2014–Oct 2026 aggregate fit, in-sample MAE {now['mae']:.3f} pp. "
            f"Only {joint.upside} upside surprises among {joint.n} in-line CPI / rising 2y cases. GDP and durables coincide."),
        assets=list(ASSETS), as_of="2026-12-18")
    (WORK / "section.md").write_text(text)
    (WORK / "digest.json").write_text(json.dumps(digest, ensure_ascii=False, indent=2) + "\n")
    (WORK / "wanted.md").write_text(
        "- **PCE** — Survey panel, component-level CPI/PPI contributions and current weights. "
        "FRED graph CSV returned HTTP 503 for CPILFESL, PCEPILFE, PPIFIS, WPSFD4131 and PPIFGS. "
        "Calendar figures are rounded and some historical consensus quotes are retrospective.\n")


def main():
    inputs()
    now = calendar()
    p = bridge(panel(now), now)
    panels, targets = marks(p, now)
    ledger = results(p, panels, targets)
    chart(p)
    report(p, now, ledger, targets)
    print(f"PCE: {len(p)} releases, six C03 cells verified, {len(ledger)} splits")
    print("Core PCE fit [constant, core CPI, core PPI]", now["beta"])


if __name__ == "__main__":
    main()
