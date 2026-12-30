"""Korea early exports. From research/d06 run python code/t03.py after shared inputs.

Keep the publication-day screen independent of market responses. Numerical wire
pairs, date-only matches and scheduled windows are separately labelled throughout.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import re
from urllib.parse import urlparse
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pyarrow.compute as pc
import pyarrow.parquet as pq
import requests

from common import (BRICK, CODE, END, GREY, TEAL, WORK, chart, finish, fmt,
                    price, publish, record, states, table)
from markets import h10
from sources import CACHE, NY, verify

BASE = WORK / "t03"
ID = "03"
RECENT = ("2026-07-21", "2026-08-11", "2026-08-21", "2026-09-11",
          "2026-09-21", "2026-10-12", "2026-10-21", "2026-11-11")
CLOSE_HASH = "45e2b2c4bf4822aa0cddee0d5367787f52f13906a9f492e6194c8832da8669e6"


def load():
    BASE.mkdir(exist_ok=True, parents=True)
    for r in pd.read_csv(CODE / "t03_sources.csv").itertuples():
        assert pd.Timestamp(r.as_of_utc) <= pd.Timestamp("2026-12-18T22:00Z")
        assert r.file == Path(r.file).name and urlparse(r.url).scheme == "https"
        if r.file == "wires.zip":
            p = WORK / "t02" / r.file
            if not p.exists():
                from t02_sources import wires
                p = wires()
        else:
            p = BASE / r.file
            if not p.exists() and r.file == "usdkrwhour.json" and (WORK / "t02" / "KRW.json").exists():
                p.write_bytes((WORK / "t02" / "KRW.json").read_bytes())
            if not p.exists():
                assert urlparse(r.url).hostname in {"raw.githubusercontent.com", "query1.finance.yahoo.com"}
                resp = requests.get(r.url, timeout=60, allow_redirects=False)
                if resp.status_code != 200:
                    raise RuntimeError(f"{r.file} returned {resp.status_code}. Restore the dated cache.")
                p.write_bytes(resp.content)
        # Yahoo metadata changes on re-fetch. Verify the series itself in ny_close().
        if r.file != "usdkrwhour.json":
            with p.open("rb") as stream:
                h = sha256()
                for chunk in iter(lambda: stream.read(2**20), b""):
                    h.update(chunk)
            assert h.hexdigest() == r.sha256, r.file


def save(d, name):
    d.to_csv(CODE / f"t03_{name}.csv", index=False, date_format="%Y-%m-%d",
             float_format="%.10g", lineterminator="\n")


def customs():
    """Latest-vintage paired USD growth. Do not impute a December outturn."""
    raw = pd.read_csv(BASE / "tenday.csv", dtype={"yymm": str}).query("cnty == 'TOTAL'")
    data = json.loads((BASE / "metrics.json").read_bytes())
    assert data["latest"] == {"ym": "202612", "period": "D10"}
    total = raw.pivot(index="yymm", columns="period", values="exp")
    first = raw.pivot(index="yymm", columns="period", values="exp_first")
    assert first.at["202611", "D20"] != total.at["202611", "D20"]
    assert first.at["202612", "D10"] == total.at["202612", "D10"]
    out = pd.DataFrame(index=total.index)
    for cut in (10, 20):
        key = f"D{cut}"
        s = pd.DataFrame(data["tenday"]["TOTAL"][key]).set_index("ym")
        assert s.v.eq(total.loc[s.index, key]).all()
        out[f"wd{cut}"] = s.wd
        out[f"ly{cut}"] = s.wd.shift(12)
        out[f"rev{cut}"] = total[key].pct_change(12, fill_method=None) * 100
        out[f"day{cut}"] = (100 + out[f"rev{cut}"]) * s.wd.shift(12) / s.wd - 100
        assert np.allclose(out.loc[s.index, f"rev{cut}"].round(1), s.yoy, equal_nan=True)
        assert np.allclose(out.loc[s.index, f"day{cut}"].round(1), s.dyoy, equal_nan=True)
    out.index = pd.to_datetime(out.index, format="%Y%m")
    out = out.loc["2017-01":].copy()
    assert out.index.equals(pd.date_range("2017-01-01", "2026-12-01", freq="MS"))
    # For both Decembers up to day 20, weekdays plus half Saturdays, no holiday.
    def days(year, cut):
        return sum((1, 1, 1, 1, 1, .5, 0)[d.weekday()]
                   for d in pd.date_range(f"{year}-12-01", periods=cut))
    now = out.iloc[-1].copy()
    assert pd.isna(now.rev20) and days(2026, 10) == now.wd10 == now.ly10
    now["ly20"] = days(2025, 20)
    assert now.ly20 == out.loc["2025-12-01", "wd20"]
    now["wd20"] = days(2026, 20)
    now["hurdle"] = (100 + now.day10) * now.wd20 / now.ly20 - 100
    x = out.iloc[:-1].rename_axis("month").reset_index()
    assert x.notna().all().all()
    x["raw_pp"] = x.rev20 - x.rev10
    x["day_pp"] = x.day20 - x.day10
    return x, now


def wires_archive():
    """Use the archive's literal publication day. Do not roll US copies to a guessed Korean day."""
    with ZipFile(WORK / "t02" / "wires.zip") as z:
        for name in z.namelist():
            if "/headlines/" not in name or not name.endswith(".parquet"):
                continue
            q = pq.read_table(BytesIO(z.read(name)),
                              columns=["publication_day", "headline", "provider", "article_id",
                                       "headline_semantics"])
            q = q.filter(pc.match_substring_regex(q["headline"], "(?i)korea"))
            q = q.filter(pc.match_substring_regex(q["headline"], "(?i)export"))
            for a in q.to_pylist():
                text = a["headline"].lower()
                if not a["publication_day"]:
                    continue
                day = pd.Timestamp(a["publication_day"])
                cut = 10 if 11 <= day.day <= 17 else 20 if 21 <= day.day <= 27 else None
                if cut is None or day.year < 2017:
                    continue
                if not re.search(rf"1[-– ]{cut}\b|first {cut} days|{cut}-day export|early trade data|early exports",
                                 text):
                    continue
                # Numeric claims use explicit direction and a percentage in the headline.
                hit = re.search(r"(surge|rise|expand|grow|jump|soar|down|drop|fall|shrink|tumble|\+)"
                                r"\s*(\d+(?:\.\d+)?)\s*(%|pct|percent)", text)
                rate = np.nan
                if hit:
                    rate = float(hit[2]) * (-1 if hit[1] in ("down", "drop", "fall", "shrink", "tumble") else 1)
                yield [day, cut, a["provider"], a["article_id"], a["headline_semantics"], rate, ""]


def timed_reports():
    for day in RECENT:
        data = json.loads((BASE / f"fj{day}.json").read_bytes())
        matches = []
        for r in data:
            text = r["headline"].lower()
            if "korea" not in text or "customs agency" not in text:
                continue
            hit = re.search(r"exports (?:surge|rise|climb) (\d+(?:\.\d+)?)%", text)
            if not hit or re.search(r"semiconductor|chip", text):
                continue
            t = pd.Timestamp(r["published_at"]).tz_convert("Asia/Seoul")
            assert str(t.date()) == day and t.hour == 9
            cut = 20 if t.day >= 21 else 10
            assert f"1-{cut}" in text
            matches.append([pd.Timestamp(day), cut, "FinancialJuice", str(r["guid"]),
                            "timestamped", float(hit[1]), t.isoformat()])
        event, = matches
        yield event
    for day, item, cut, pattern in [
        ("2026-11-23", "qqdnpo", 20, r"韩国11月出口20天同比\s*([\d.]+)%"),
        ("2026-12-11", "z2ioth", 10, r"韩国12月1-10日出口同比增长([\d.]+)%"),
    ]:
        obj = json.loads((BASE / f"archive{day}.json").read_bytes())
        r, = [a for a in obj["items"] if a["id"] == item]
        t = pd.Timestamp(r["time"]).tz_convert("Asia/Seoul")
        assert str(t.date()) == day and t.hour == 9
        assert r["source"] == "华尔街见闻"
        yield [pd.Timestamp(day), cut, "Wallstreetcn", item, "timestamped",
               float(re.search(pattern, r["title"])[1]), t.isoformat()]


def releases(d, now, sessions):
    """Tag exact dates only. No use of price moves to choose candidate days or signs."""
    news = pd.DataFrame([*wires_archive(), *timed_reports()],
                        columns=["published", "cut", "provider", "key", "semantics", "rate", "kst"])
    news["untimed"] = news.semantics.ne("timestamped")
    news["no_rate"] = news.rate.isna()
    news["flag"] = news.semantics.str.contains("quarantined")
    news = news.sort_values(["published", "untimed", "no_rate", "flag", "key"])
    live = news[news.published == "2026-12-11"]
    assert live.rate.item() == round(now.rev10, 1)
    for cut in (10, 20):
        # First KRX session after the subtotal. This rule alone is only a proxy.
        key = "event" if cut == 20 else "d10_date"
        d[key] = sessions[sessions.searchsorted(d.month + pd.Timedelta(days=cut))]
        q = news[news.cut.eq(cut)].drop_duplicates("published").set_index("published")
        for field in ("key", "provider", "semantics", "rate", "kst", "flag"):
            d[f"{field}{cut}"] = d[key].map(q[field])
        d[f"adjusted{cut}"] = ((100 + d[f"rate{cut}"]) * d[f"ly{cut}"] / d[f"wd{cut}"] - 100)
    d["reported_pp"] = d.rate20 - d.rate10
    d["reported_day_pp"] = d.adjusted20 - d.adjusted10
    d["paired"] = d.reported_pp.notna()
    d["matched"] = d.key20.notna()
    d["quality"] = np.select([d.paired, d.matched], ["two reports", "D20 date"], "calendar only")
    assert (d.d10_date < d.event).all() and d.event.is_unique and d.event.max() < END
    assert (len(d), d.matched.sum(), d.paired.sum()) == (119, 47, 9)
    assert (d.flag20.eq(True).sum(), d.kst20.eq("").sum(), d.semantics20.eq("timestamped").sum()) == (17, 42, 5)
    assert (d.loc[d.paired, "day_pp"].gt(0) == d.loc[d.paired, "reported_day_pp"].gt(0)).all()
    return d


def korean_inputs(kospi):
    def run(file):
        ks = pd.read_csv(BASE / file, parse_dates=["date"]).query("market == 'kospi'")
        f = ks.set_index("date").foreign
        assert f.index.equals(kospi.loc[f.index[0]:].index) and f.notna().all()
        sell = f.lt(0)
        return sell.astype(int).groupby((~sell).cumsum()).cumsum()
    streak = run("kr_investors_krx.csv")
    consolidated = run("kr_investors.csv")
    assert streak.iloc[-1] == consolidated.iloc[-1] == 11
    yields = pd.read_csv(BASE / "rates.csv", parse_dates=["date"]).set_index("date").ktb2.dropna()
    assert yields.index[0] == pd.Timestamp("2021-03-10") and yields.index[-1] == END
    # Check actual TFF contracts. Equity selling is a distinct flow, not CFTC positioning.
    files = sorted(CACHE.glob("tff*.zip"))
    assert len(files) == 17
    for f in files:
        with ZipFile(f) as z:
            names = {r.split(b'"', 2)[1] for r in z.read(z.namelist()[0]).splitlines()
                     if r.startswith(b'"')}
        assert any(b"JAPANESE YEN" in n for n in names)
        assert not any(re.search(rb"KOREA|KOSPI|\bWON\b|KRW|KRX", n, re.I) for n in names)
    report = (CACHE / "financial_lf121626.htm").read_bytes()
    assert b"JAPANESE YEN" in report and not re.search(rb"KOREA|KOSPI|\bWON\b|KRW|KRX", report, re.I)
    return streak, yields


def ny_close():
    obj, = json.loads((BASE / "usdkrwhour.json").read_bytes())["chart"]["result"]
    assert obj["meta"]["symbol"] == "KRW=X" and obj["meta"]["dataGranularity"] == "1h"
    t = pd.to_datetime(obj["timestamp"], utc=True, unit="s").tz_convert(NY)
    q = pd.DataFrame(obj["indicators"]["quote"][0], index=t)
    q = q[(t.hour == 16) & (t.minute == 0) & (t.weekday < 5)].dropna(subset=["close"])
    assert q.close.between(q.low, q.high).all()
    q.index = q.index.tz_localize(None).normalize()
    x = q.close.loc[:END]
    blob = x.to_csv(header=False, date_format="%Y-%m-%d", float_format="%.10g", lineterminator="\n")
    assert sha256(blob.encode()).hexdigest() == CLOSE_HASH
    assert np.allclose(x.loc["2026-12":], price("USDKRW").loc["2026-12":], rtol=1e-9)
    return x[~x.index.strftime("%m-%d").isin(["12-25", "01-01"])]


def reactions(d, px, name, ktb, clock):
    """Pre < release < D0. +5 means five more observed venue marks after D0."""
    panel = states(name, px=px, y2=ktb, local=clock != "17:00 NY")
    if clock == "17:00 NY":
        d = d[d.event >= "2025-01-01"].reset_index(drop=True)
    idx = px.index
    i = idx.searchsorted(d.event)
    assert (i > 0).all() and (i + 5 < len(idx)).all()
    z = pd.concat([d.copy(), panel.iloc[i - 1].reset_index(drop=True)], axis=1)
    z["clock"] = clock
    z["date0"] = idx[i]
    z["date5"] = idx[i + 5]
    assert (z.pre < z.event).all() and (z.event - z.pre).dt.days.max() <= 8
    assert (z.date5 - z.date0).dt.days.max() <= 13
    assert z.net.isna().all() and z.pctile.isna().all()
    # A same-day quote is required. Do not carry an H.10 holiday into the next day.
    valid = z.date0.eq(z.event)
    z["reason"] = np.where(valid, "", "no same-day fixing")
    if clock == "17:00 NY":
        missing_pre = z.pre.ne(z.event - pd.offsets.BDay())
        valid &= ~missing_pre
        z.loc[missing_pre, "reason"] = "prior NY weekday absent"
    for h in (0, 5):
        ok = valid.copy()
        if h == 5 and clock == "17:00 NY":
            # Do not let missed hours extend a window. Jan 1 and Dec 25 are excluded.
            bday = pd.offsets.CustomBusinessDay(holidays=["2025-12-25", "2026-01-01"])
            gap = z.date5 != z.event.map(lambda v: v + 5 * bday)
            z.loc[gap & ok, "reason"] = "missing NY observation inside +5"
            ok &= ~gap
        z[f"D{h}"] = (100 * (px.to_numpy()[i+h] / z.level - 1)).where(ok)
        z.loc[~ok, f"date{h}"] = pd.NaT
    return z, panel.iloc[-1]


def build_panels():
    kospi = price("KOSPI")
    x, now = customs()
    d = releases(x, now, kospi.index)
    streak, ktb = korean_inputs(kospi)
    d["flow_end"] = kospi.index[kospi.index.searchsorted(d.event) - 1]
    d["sell"] = d.flow_end.map(streak)
    assert d.sell.notna().all() and (d.flow_end < d.event).all()
    now["sell"] = int(streak.iloc[-1])
    save(d, "months")
    panels, refs = {}, {}
    for label, px, asset, clock in [
        ("KOSPI", kospi, "KOSPI", "Seoul"),
        ("H10", h10("KO"), "USDKRW", "NY noon"),
        ("NY17", ny_close(), "USDKRW", "17:00 NY"),
    ]:
        z, refs[label] = reactions(d, px, asset, ktb, clock)
        # The long KOSPI and noon-FX panels share the same pre-print KRW trend.
        z["asset"] = asset
        panels[label] = z
    trend = panels["H10"].set_index("event").ma200
    for name, z in panels.items():
        z["krw200"] = z.ma200 if name == "NY17" else z.event.map(trend)
    ny = panels["NY17"]
    assert ny.loc[ny.D0.isna(), "event"].dt.strftime("%Y-%m").tolist() == ["2025-02", "2026-03"]
    assert (ny.D0.count(), ny.D5.count()) == (21, 18)
    assert (panels["H10"].D0.count(), panels["KOSPI"].D0.count()) == (117, 119)
    assert refs["NY17"].pre == refs["KOSPI"].pre == END and refs["NY17"].ma200 == 0
    assert not ((panels["KOSPI"].sell >= 8) & (panels["KOSPI"].krw200 == 0)).any()
    # Only admissible states enter the nearest-state calculation. Preserve failures.
    gaps = pd.concat([z[z.reason.ne("")] for z in panels.values()])
    save(gaps[["event", "clock", "reason", "pre", "date0", "date5"]], "gaps")
    panels["NY17"] = ny[ny.D0.notna()].copy()
    # A stale H.10 mark is never the current reference. Use the 18 Dec NY close for both.
    refs["H10"] = refs["NY17"]
    return panels, refs, now


SAMPLES = {"Reports": "Paired reported growth", "Dates": "Matched D20 dates, revised growth",
           "Calendar": "Scheduled windows, revised growth"}
CLOCKS = {"KOSPI": "KOSPI Seoul", "NY17": "USDKRW 17:00 NY", "H10": "USDKRW H.10 noon NY"}


def sample(z, tag):
    if tag == "Reports":
        return z.loc[z.paired]
    if tag == "Dates":
        return z.loc[z.matched]
    return z


def pace(tag, adjusted):
    if tag == "Reports":
        return "reported_day_pp" if adjusted else "reported_pp"
    return "day_pp" if adjusted else "raw_pp"


def register(panels, refs):
    for tag, sample_label in SAMPLES.items():
        for name, panel in panels.items():
            z = sample(panel, tag).copy()
            measure = pace(tag, True)
            z["context"] = [f"{'faster' if u > 0 else 'slower'}, sold {n}d"
                            for u, n in zip(z[measure], z.sell)]
            description = (f"{sample_label}. Last {z.clock.iat[0]} mark before the 1–20 report date "
                           "to that day's mark (D0) and five further sessions (D5), %. "
                           "Faster means higher y/y USD exports per workday than days 1–10. "
                           "Sold = consecutive prior KRX foreign net selling sessions. Domestic KTB 2y.")
            if name == "H10":
                description += " Historical noon fix only. The 18 Dec reference uses the 17:00 NY series."
            if tag == "Calendar":
                description += " First KRX session on/after the 21st, including unverified dates."
            cols = ["event", "context", "quality", "sell", "krw200", "flow_end", "clock",
                    "date0", "date5", "reason", "D0", "D5", *z.loc[:, "pre":"mean200"].columns]
            record(ID, z.asset.iat[0], z[cols], refs[name], ["D0", "D5"], description,
                   label=f"{CLOCKS[name]} · {sample_label}")


def cross_tabs(panels):
    """Both rates, both directions, every KRW trend × sell-run cell, including n=0."""
    rows = []
    for tag in SAMPLES:
        for name, panel in panels.items():
            z = sample(panel, tag)
            trend = {"all": z.sell.notna(), "below": z.krw200.eq(0), "above": z.krw200.eq(1)}
            if name == "NY17":
                trend["unavailable"] = z.krw200.isna()
            runs = {"all": z.sell.notna(), "0": z.sell.eq(0), "1–4": z.sell.between(1, 4),
                    "5–7": z.sell.between(5, 7), "8+": z.sell.ge(8)}
            for adjusted in (False, True):
                diff = z[pace(tag, adjusted)]
                assert diff.notna().all() and diff.ne(0).all()
                for faster in (False, True):
                    for side, cond in trend.items():
                        for run, hit in runs.items():
                            g = z[diff.gt(0).eq(faster) & cond & hit]
                            row = {"sample": SAMPLES[tag], "clock": CLOCKS[name],
                                   "basis": "per workday" if adjusted else "headline",
                                   "pace": "faster" if faster else "slower",
                                   "USDKRW_vs_200": side, "prior_sells": run}
                            for col in ("D0", "D5"):
                                v = g[col].dropna()
                                row.update({f"{col}_n": len(v), f"{col}_median_pct": v.median() if len(v) else np.nan,
                                            f"{col}_up": v.gt(0).sum(), f"{col}_down": v.lt(0).sum()})
                            rows.append(row)
    save(pd.DataFrame(rows), "conditioning")


def cell(z):
    """Median pre→D0 / pre→+5 in %, n for each non-missing outcome."""
    if z.D0.count() == 0:
        return "— (0)"
    vals = [z[k].dropna() for k in ("D0", "D5")]
    if len(vals[0]) == len(vals[1]):
        return " / ".join(fmt(v.median()) for v in vals) + f" ({len(vals[0])})"
    return " / ".join(f"{fmt(v.median())} ({len(v)})" if len(v) else "— (0)" for v in vals)


def row(panels, tag, faster, name, condition=lambda z: z.event.notna(), adjusted=True):
    out = [name]
    for clock in ("KOSPI", "NY17", "H10"):
        z = sample(panels[clock], tag)
        if faster is not None:
            z = z[z[pace(tag, adjusted)].gt(0).eq(faster)]
        out.append(cell(z[condition(z)]))
    return out


LABELS = ["D20 vs D10", "KOSPI Seoul", "USDKRW 17:00 NY", "USDKRW noon NY"]


def comparison(panels):
    rows = []
    for tag in SAMPLES:
        for adjusted in (False, True):
            for faster, side in [(True, "faster"), (False, "slower")]:
                label = f"{tag} · {'per day' if adjusted else 'headline'} {side}"
                rows.append(row(panels, tag, faster, label, adjusted=adjusted))
    return table(LABELS, rows)


def state_contrasts(panels, tag):
    groups = [
        ("KRW pair below 200d", lambda z: z.krw200.eq(0)),
        ("KRW pair above 200d", lambda z: z.krw200.eq(1)),
        ("No net sell", lambda z: z.sell.eq(0)),
        ("1–4 sells", lambda z: z.sell.between(1, 4)),
        ("5–7 sells", lambda z: z.sell.between(5, 7)),
        ("8+ sells", lambda z: z.sell.ge(8)),
        ("Below 200d & 8+", lambda z: z.krw200.eq(0) & z.sell.ge(8)),
    ]
    return table(LABELS, [row(panels, tag, f, f"{name} · {side}", condition)
                         for name, condition in groups
                         for f, side in [(True, "faster"), (False, "slower")]])


def evidence(panels, now):
    k, h, c = (panels[key] for key in ("KOSPI", "H10", "NY17"))
    h = h.set_index("event")
    c = c.set_index("event")
    def both(z, dt):
        return " / ".join(fmt(z.at[dt, f]) for f in ("D0", "D5")) if dt in z.index else "—"
    paired = k[k.paired]
    rows = [[str(a.event.date()) + (" †" if a.flag20 or a.flag10 else ""),
             f"{fmt(a.rate10, 1)} → {fmt(a.rate20, 1)}", fmt(a.reported_day_pp, 1),
             "above" if a.krw200 else "below", a.sell, f"{fmt(a.D0)} / {fmt(a.D5)}",
             both(c, a.event), both(h, a.event)] for a in paired.itertuples()]
    dates = table(["Wire day", "1–10 → 1–20 y/y %", "Per day Δ pp", "FX noon vs 200d", "Sells",
                   "KOSPI", "FX 17 NY", "FX noon NY"], rows)
    runs = [[str(a.event.date()), "yes" if a.matched else "no", a.sell, fmt(a.day_pp, 1),
             "above" if a.krw200 else "below", f"{fmt(a.D0)} / {fmt(a.D5)}",
             both(c, a.event), both(h, a.event)] for a in k[k.sell.ge(8)].itertuples()]
    run_table = table(["D0", "D20 news", "Sells", "Per day Δ pp", "FX noon vs 200d", "KOSPI",
                       "FX 17 NY", "FX noon NY"], runs)
    flick = (k.raw_pp.gt(0) != k.day_pp.gt(0)).sum()
    alt = paired[paired.flag10.eq(False) & paired.flag20.eq(False)]
    clean = alt[alt.reported_day_pp > 0]
    assert len(alt) == 7 and len(clean) == 3
    note = f"""# Korea · Export growth per workday and the foreign selling streak

[Scan](../stands_out.md) · [Source receipts](t03_sources.csv) · [Market receipts](market_sources.csv) · [Monthly inputs and headline IDs](t03_months.csv) · [C12 states and nearest dates](t03_states.md) · [Full cross-tabulation](t03_conditioning.csv) · [Quote gaps](t03_gaps.csv)

**An unchanged y/y pace per workday implies {fmt(now.hurdle, 1)}% y/y for days 1–20.** Days 1–10 were {fmt(now.rev10, 1)}% y/y on {now.wd10:g} working days in both Decembers. Multiply the gross growth factor by {now.wd20:g}/{now.ly20:g} and subtract one. For 1–20 Dec 2026 count weekdays plus half Saturdays, assuming no holiday closures. The threshold is independent of poll expectations. A different Customs working-day count or revised base changes it. The 11 Dec Wallstreetcn report (ID z2ioth) agrees with the partial Korea Customs Service (KCS) total.

**Window for all returns below.** Last observed mark strictly before the Korean date to that day’s mark (D0) / five additional sessions (+5), percent in quoted direction. Each cell gives the two medians and n, shared only where equal. KOSPI uses Seoul cash closes. USDKRW NY 17 uses the hour ending at 17:00 New York, available for 2025–26 only. FX noon uses the Fed H.10 New York noon reference. It is a historical proxy. The two FX series are kept separate.

## Nine pairs of numerical reports

{dates}

Faster compares the cumulative 1–20 y/y rate with the overlapping 1–10 rate for that month. Per-day growth uses each y/y factor times its prior-year workdays divided by current workdays. A higher partial growth rate does not establish an upside surprise versus expectations. † Two pairs use Reuters text flagged as quarantined metadata by the archive. Removing those leaves seven pairs. The three faster daily observations all fall in Aug–Oct 2026, with KOSPI up {int(clean.D0.gt(0).sum())}/{len(clean)} on D0 and {int(clean.D5.gt(0).sum())}/{len(clean)} to +5. These are reported figures, without a complete KCS first-release file.

## How the sample changes the reaction

- **Reports** use both headline numbers on matched dates, Jun 2020–Nov 2026 (9). Five have date-only archive labels. Four have time-stamped dispatches from Aug–Nov 2026.
- **Dates** use all 47 months with matching dated D20 coverage, Apr 2017–Nov 2026, but classify by the same revised KCS series throughout. FinancialJuice and Wallstreetcn give 5 time-stamped D20 dispatches. Other matches use Reuters or Bloomberg publication days, including early-trade headlines, without proof of the exact hour. Seventeen selected D20 items have the archive’s quarantined metadata label.
- **Calendar** uses all 119 months, Jan 2017–Nov 2026, on the first KRX session after the 20th. This adds 72 dates without a matching headline. Days 1–10 use the analogous rule after the 10th. KCS inputs use 18 Dec 2026 vintage USD totals, including revisions. The per-day adjustment changes the direction in {flick}/{len(k)} months. These three samples overlap.

{comparison(panels)}

## Pre-print split by FX trend and KOSPI foreign selling

These tables use per-workday pace. KOSPI and H.10 use the last pre-date H.10 fix vs its trailing 200 observations. NY 17 uses its own 200 observed closes where available. The 18 Dec 17:00 NY close is below. A sell count is the uninterrupted number of KRX KOSPI sessions with net foreign sales through the last Seoul close before release. No post-release flow enters the count. The 18 Dec streak is {int(now.sell)} sessions on both KRX and KRX plus NXT. The history uses KRX only.

### Every run of eight or more prior selling sessions

Only 23 Mar 2020 reached the current streak length or longer. For these six scheduled windows, the change in per-day y/y growth uses revised 1–20 vs 1–10 totals. Three have D20 news and none has both quoted numbers. Returns run from the last prior mark to D0 / D0 plus five sessions.

{run_table}

[All combinations](t03_conditioning.csv) include nominal y/y pace, the missing NY trend bucket, counts and direction. Each row refers to the same pre→D0 / pre→+5 window. Empty cells are zeros for n, never zero returns.

### Reports · Pairs of quoted figures

{state_contrasts(panels, "Reports")}

### Dates · Matching D20 news, revised KCS rates

{state_contrasts(panels, "Dates")}

### Calendar · All 119 scheduled windows, revised KCS rates

{state_contrasts(panels, "Calendar")}

## Timing and source limits

- First identify news on the reported publication date. Require an exact match to the first KRX session on or after the 11th or 21st. Never shift an overseas date to force a match. Assume a morning release for date-only items. Dispatch times need not be the first public timestamp. Government releases on exchange holidays or delayed postings may fall outside the screen. Coverage is selective.
- No hour is forward-filled. Two US holidays lack same-day noon observations. For the shorter NY 17 series require a prior weekday mark, exact D0 and a complete +5 sequence, omitting 25 Dec and 1 Jan from the weekday calendar. Of 23 candidate months, 21 have D0 and 18 have +5. See [excluded dates](t03_gaps.csv). Do not treat indicative FX observations as executions.
- KTB 2y controls use the domestic ECOS series from 10 Mar 2021. Earlier changes are unavailable. The CFTC TFF futures-only files show no KRW or KOSPI contract. Missing positioning stays blank. The export results and flow streaks are excluded from the C12 distance. The 18 Dec NY close is the current reference, including for the comparison to historical noon states.
- **Sources wanted** — Korea Customs (customs.go.kr) release timestamps, first bulletins and official day-count histories, KRX (data.krx.co.kr) daily classifications and ECOS (ecos.bok.or.kr) direct observations are outside the allowed hosts. A complete 17:00 NY series is also missing. The public archives used are pinned in [the source ledger](t03_sources.csv). No issuer link inside an archive is fetched."""
    (CODE / "t03_korea.md").write_text(note + "\n")


def plot(k):
    """The small set with actual headline pairs and the wider proxy samples overlap."""
    fig, original = chart("KOSPI gains on faster export growth depend on the sample",
                          "Median KOSPI return from the last Seoul close before days 1–20 results, %. "
                          "Pace compares y/y exports per workday with days 1–10.", height=4.0)
    original.remove()
    fig.text(.04, .745, "Sample", color=GREY, weight="bold")
    fig.text(.04, .695, "n faster / slower", color=GREY, fontsize=8.5)
    for j, (field, title, start) in enumerate([("D0", "D0 close", .28),
                                               ("D5", "Five sessions after D0", .65)]):
        ax = fig.add_axes([start, .205, .31, .47])
        ax.set_title(title, fontsize=10.5, pad=11)
        ax.set_xlim(-1.1, 1.7)
        ax.set_ylim(-.54, 2.55)
        ax.set_xticks(np.arange(-1, 1.75, .5))
        ax.set_yticks([])
        ax.axvline(0, lw=1.05, color=GREY)
        ax.grid(axis="x", color="#e2e9ed")
        for tag, name, y in [("Reports", "Paired headlines", 2), ("Dates", "D20 date matched", 1),
                             ("Calendar", "Scheduled windows", 0)]:
            subset = sample(k, tag)
            rates = subset[pace(tag, True)]
            fast = subset.loc[rates > 0, field]
            slow = subset.loc[rates < 0, field]
            if j == 0:
                loc = ax.get_position()
                ty = loc.y0 + loc.height * (y + .54) / 3.09
                fig.text(.04, ty + .018, name, fontsize=9.5, va="center", weight="bold")
                fig.text(.04, ty - .036, f"{len(fast)} / {len(slow)}", fontsize=9, va="center", color=GREY)
            for v, offset, color in [(fast.median(), .165, TEAL), (slow.median(), -.165, BRICK)]:
                ax.hlines(y + offset, 0, v, lw=3, color=color, alpha=.6)
                ax.scatter(v, y + offset, s=35, color=color, zorder=3)
                ax.text(v + (.08 if v >= 0 else -.08), y + offset, fmt(v),
                        fontsize=9, color=color, va="center", ha="left" if v >= 0 else "right")
    fig.text(.64, .758, "●  Faster", color=TEAL, fontsize=9.5, weight="bold")
    fig.text(.80, .758, "●  Slower", color=BRICK, fontsize=9.5, weight="bold")
    finish(fig, ID, "KCS via trade-stat, archived news and Naver. Jan 2017–Nov 2026. "
           "The bottom two samples use revised data. Dates overlap across rows.")


def main():
    verify()
    load()
    panels, refs, now = build_panels()
    register(panels, refs)
    cross_tabs(panels)
    evidence(panels, now)
    k = panels["KOSPI"]
    plot(k)
    switches = int(k.raw_pp.gt(0).ne(k.day_pp.gt(0)).sum())
    paired = k[k.paired]
    report_switches = int(paired.reported_pp.gt(0).ne(paired.reported_day_pp.gt(0)).sum())
    assert (switches, report_switches) == (37, 4)
    n = len(k)
    paired_faster = k[k.reported_day_pp.gt(0)]
    all_fast = k[k.day_pp.gt(0)]
    long = k[k.sell.ge(8)]
    assert (len(paired_faster), len(all_fast), len(long)) == (4, 57, 6)
    assert paired_faster.D0.gt(0).sum() == 4 and all_fast.D0.gt(0).sum() == 30
    assert long.krw200.eq(1).all()
    assert (long.matched.sum(), long.paired.sum()) == (3, 0)
    assert long.loc[long.sell.ge(now.sell), "event"].item() == pd.Timestamp("2020-03-23")
    body_table = table(LABELS, [
        row(panels, "Reports", True, "Faster per day"), row(panels, "Reports", False, "Slower per day")])
    body = f"""**21 Dec, ~08:00 SGT · Discount a headline slowdown above {fmt(now.hurdle, 1)}% y/y.** At that threshold, 1–20 Dec would match 1–10 Dec’s {fmt(now.rev10, 1)}% growth per workday ({now.wd20:g} vs {now.ly20:g} days). Adjustment flips the faster/slower label in {report_switches}/{len(paired)} reported pairs and {switches}/{n} revised months from Jan 2017 to Nov 2026.

Nine paired reports, Jun 2020–Nov 2026, including two with flagged archive metadata. Median % from the last pre-print mark to D0 / five sessions after D0 (n). NY close coverage in these pairs starts Aug 2026. Noon is a separate H.10 proxy.

{body_table}

KOSPI rose on D0 in 4/4 faster pairs, versus 30/57 with revised figures on the first KRX session after the 20th. **No match on both conditions** in 119 calendar windows. In all six with ≥8 straight foreign selling sessions, USDKRW was above its 200-day mean at the prior noon fix. On 18 Dec it closed below at 17:00 NY after {int(now.sell)} selling sessions in Seoul. [Dates, flow and trend splits, source limits](code/t03_korea.md)"""
    publish(ID, title="Korea · Export pace and foreign KOSPI selling", body=body,
            headline=f"Korea 1–20 Dec at {fmt(now.hurdle, 1)}% y/y would match 1–10 Dec’s {fmt(now.rev10, 1)}% per-workday growth. "
                     f"Calendar adjustment changed the direction in {switches}/{n} months, Jan 2017–Nov 2026.",
            n=n, caveat="Revised totals. Only nine numerical report pairs. No ≥8-session foreign selling run "
                         "coincided with USDKRW below its 200-day mean at the prior noon fix.",
            assets=["USDKRW", "KOSPI"],
            wanted=["Korea Customs historical first bulletins, publication clocks and official workdays, "
                    "KRX classifications and ECOS direct data are outside the allowlist. USDKRW 17:00 NY history is incomplete."])


if __name__ == "__main__":
    main()
