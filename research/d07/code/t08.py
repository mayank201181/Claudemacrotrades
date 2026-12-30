"""D07/08. Asian hike clusters. Run from research/d07 after the common readers.

Rerun uses t08_sources.csv as a pinned public manifest. All event definitions are
formed on announcement dates. A pre-completion return includes the last decision.
"""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
import numpy as np
import pandas as pd
import requests

from common import BRICK, GREY, INK, TEAL, chart, finish, fmt, price, publish, record, states, table
from sources import CACHE, CODE, END, OUTPUT, WORK, verify

ROOT = WORK / "t08"
BANK = {"ID": "BI", "PH": "BSP", "TW": "CBC", "KR": "BoK",
        "MY": "BNM", "TH": "BoT", "IN": "RBI"}
FX = ["IDR", "PHP", "TWD", "KRW", "MYR", "THB", "INR"]
ASSETS = ["Asia", *FX, "DXY"]
START = pd.Timestamp("2005-07-05")
DAY = pd.Timedelta(days=1)
N = (20, 60)
LIVE = pd.Timestamp("2026-12-17")
TITLE = "Asian central-bank hike clusters"
WINDOW = ("From the last common mark before the third bank hikes through the 20th and 60th "
          "common marks strictly after that date. Ties count together. Three or more banks in "
          "14 calendar dates, then reset. USD value of local currency, daily equal weights "
          "for Asia. DXY uses venue daily marks. Figures in percent.")


def load(name):
    return json.loads((ROOT / name).read_text())


def save(name, frame):
    frame.to_csv(CODE / f"t08_{name}.csv", index=False, float_format="%.10g", date_format="%Y-%m-%d")


def acquire():
    verify()
    ROOT.mkdir(parents=True, exist_ok=True)
    sources = pd.read_csv(CODE / "t08_sources.csv")
    assert sources.file.is_unique
    market = pd.read_csv(CODE / "market_sources.csv").set_index("file")
    for r in sources.itertuples():
        if r.scope == "shared":
            assert market.at[r.file, "sha256"] == r.sha256
            if r.file == "asian_policy.csv":
                assert sha256((CACHE / r.file).read_bytes()).hexdigest() == r.sha256
            continue
        assert r.scope == "t08" and Path(r.file).name == r.file
        u = urlsplit(r.url)
        assert u.scheme == "https" and u.hostname in {"raw.githubusercontent.com", "api.github.com"}
        assert re.search(r"/[a-f0-9]{40}(?:/|$)", u.path)
        f = ROOT / r.file
        if not f.exists():
            data = requests.get(r.url, timeout=120, allow_redirects=False)
            assert data.status_code == 200, (r.file, data.status_code)
            assert sha256(data.content).hexdigest() == r.sha256
            f.write_bytes(data.content)
        assert sha256(f.read_bytes()).hexdigest() == r.sha256, r.file
    return sources.set_index("file").url.to_dict()


def current(urls):
    """Actuals and separately timestamped expectation snapshots. No hindsight forecasts."""
    def commit(stem):
        info = load("commit-" + stem + ".json")
        assert info["sha"] in urls[stem + ".json"]
        ts = pd.Timestamp(info["committer"]["date"])
        assert ts <= pd.Timestamp("2026-12-18T22:00:00Z")
        return ts

    def fx(stem, key):
        item, = (e for e in load(stem + ".json") if e["id"] == key)
        return item

    def capital(stem, key):
        item, = (e for w in load(stem + ".json")["weeks"] for d in w["dates"]
                 for e in d["events"] if e["fid"] == key)
        return item

    snap = "fx-Dec18"
    after = commit(snap)
    rows = []
    for cc, bank, key in (
        ("IN", "RBI", "701db485-0ef3-42e4-ac26-46bc51ee3bf0"),
        ("ID", "BI", "69736a30-14c5-44ea-ba51-da03883c5795"),
        ("PH", "BSP", "9c05cfde-7aad-4e1a-9594-41ee4a397e54"),
        ("TW", "CBC", "5b1af314-03ab-430b-ab29-846f50159a23"),
        ("TH", "BoT", "76e92c79-7a11-480b-845b-32f3e2a4a391"),
    ):
        pre_file = {"TH": snap, "PH": "fx-CBC"}.get(cc, "fx-" + bank)
        pre, post = fx(pre_file, key), fx(snap, key)
        before = commit(pre_file)
        ts = pd.Timestamp(post["date_utc"])
        assert before < min(ts, pd.Timestamp(pre["date_utc"])) and not pre["actual"]
        assert pre["country"] == post["country"] == cc and pre["previous"] == post["previous"]
        assert pre["consensus"] == post["consensus"]
        actual = float(post["actual"]) if post["actual"] else np.nan
        if cc == "TH":
            assert np.isnan(actual) and ts > after
            bot = capital("finnews-cal", "1179780")
            assert pd.Timestamp(bot["datetime"], tz="Asia/Taipei") == ts
        else:
            assert ts < after and np.isfinite(actual)
        source = snap + ".json"
        if cc == "TW":
            cna = (ROOT / "cna.html").read_text()
            assert "中央銀行17日" in cna and "0.125個百分點" in cna and "連10凍" in cna
            actual = float(re.search(r"重貼現率升至([\d.]+)%", cna)[1])
            assert round(actual, 1) == float(post["actual"])
            source = "cna.html"
        rows.append(dict(area=cc, date=ts.date(), prior=float(pre["previous"]),
                         pre_forecast=float(pre["consensus"]), actual=actual, id=key,
                         snapshot_utc=before.isoformat(), snapshot=pre_file + ".json",
                         actual_source=source if cc != "TH" else None))
    recent = pd.DataFrame(rows).sort_values(["date", "area"])
    # Capital's 17 December pre-release forecast is empty. FXStreet has it.
    prev, final = capital("capital-BSP", "1179684"), capital("finnews-cal", "1179684")
    assert commit("capital-BSP") < pd.Timestamp(final["datetime"], tz="Asia/Taipei") < commit("finnews-cal")
    assert prev["actual"] == prev["forecast"] == "-- %"
    assert float(final["actual"].split()[0]) == recent[recent.area.eq("PH")].actual.item()
    recent["bp"] = ((recent.actual - recent.prior) * 100).round(4)
    recent["surprise_bp"] = ((recent.actual - recent.pre_forecast) * 100).round(4)
    recent["bank"] = recent.area.map(BANK)
    assert recent.bp.dropna().tolist() == [50., 25., 25., 12.5]
    assert recent.surprise_bp.dropna().tolist() == [25., 25., 0., 0.]
    save("decisions", recent)
    return recent


def dates(urls, recent):
    """Join independent meeting evidence to each positive BIS step within one day.

    For BI and CBC, use their dated change ledgers. Keep the two unconfirmed
    reversals in the reconciliation notes. A missing date for any other step
    is a hard error. Also look for calendar hikes absent in BIS.
    """
    levels = pd.read_csv(CACHE / "asian_policy.csv", parse_dates=["TIME_PERIOD"]).dropna()
    levels = levels.sort_values(["REF_AREA", "TIME_PERIOD"])
    levels["bp"] = (levels.groupby("REF_AREA").OBS_VALUE.diff()*100).round(4)
    rates = levels[levels.bp.gt(0) & levels.TIME_PERIOD.between(START, END)]
    assert set(rates.REF_AREA) == set(BANK) - {"TW"}
    miss = {("TH", pd.Timestamp("2020-05-07")), ("ID", pd.Timestamp("2014-12-01"))}
    evidence = defaultdict(list)
    rows = {}

    def meeting(cc, day, name):
        evidence[cc, pd.Timestamp(day)].append(name)

    def add(cc, day, rate, bp, rate_source, effective=pd.NaT):
        key = cc, pd.Timestamp(day)
        assert key not in rows and START <= key[1] <= END and bp > 0
        assert key in evidence
        rows[key] = dict(date=key[1], bank=BANK[cc], area=cc, after_pct=rate,
                         bp=bp, bis_step=effective, rate_source=rate_source)

    # BNM, BoT, BSP, BoK, RBI. Meeting end dates, not the publication dates of minutes.
    f = "cbtone.parquet"
    c = pd.read_parquet(ROOT / f, columns=["bank", "date", "language"])
    for d in c.query('bank=="bnm" and language=="en"').date:
        meeting("MY", d, f)
    f = "boes0-bot_meeting_dates.csv"
    for d in pd.read_csv(ROOT / f).query("bot_meeting_date_indicator==1").date:
        meeting("TH", d, f)
    for cc, f in (("PH", "central_bank_of_the_philippines.json"), ("KR", "bank_of_korea.json")):
        for year in load(f).values():
            for entry in year:
                meeting(cc, pd.to_datetime(entry["end_date"], format="%d-%m-%Y"), f)
    f = "kr6-minutes_tones.csv"
    for day in pd.read_csv(ROOT / f, sep="|").mdate.str[:10]:
        meeting("KR", day, f)
    for name in urls:
        if name.startswith("rbi-"):
            day = name[4:14]
            raw = (ROOT / name).read_text()
            assert day in urls[name] and "repo" in raw.lower() and "Press-Releases_" in raw
            meeting("IN", day, name)
    for d, guid in [("2026-08-27", "9737870"), ("2026-11-26", "9868605")]:
        f = "fj-" + d + ".json"
        item, = (i for i in load(f) if i["guid"] == guid)
        assert item["published_at"][:10] == d and "Korea Base Rate Actual" in item["headline"]
        meeting("KR", d, f)
    f = "fx-Oct.json"
    item, = (e for e in load(f) if e["id"] == "01b45f40-8022-470e-b94b-812fb713908d")
    assert float(item["actual"]) > float(item["previous"]) and item["country"] == "IN"
    meeting("IN", item["date_utc"][:10], f)
    f = "finnews-cal.json"
    cap = {e["fid"]: e for w in load(f)["weeks"] for date in w["dates"] for e in date["events"]}
    for cc, key, months in [("PH", "1179684", ["08/27", "10/22"]), ("ID", "1179641", ["11/18"])]:
        for md in months:
            item, = (e for e in cap[key]["history"] if e["date"] == md)
            assert float(item["actual"]) > float(item["previous"])
            meeting(cc, "2026-" + md.replace("/", "-"), f)

    # Exclude month-only backfills. Retain real day-one events e.g. 1 Aug 2018.
    seen = {}
    for y in range(2011, 2027):
        name = f"calendar-{y}.csv"
        cal = pd.read_csv(ROOT / name, usecols=["Date", "Event", "Cur.", "Actual", "Previous"])
        x = cal[cal["Cur."].isin(FX) & cal.Event.str.startswith("Interest Rate", na=False)]
        for day, ccy, event, actual, previous in x[["Date", "Cur.", "Event", "Actual", "Previous"]].dropna().values:
            if day.endswith("-01") and "(" in event:
                continue
            if float(actual.rstrip("%")) <= float(previous.rstrip("%")):
                continue
            key = ccy[:2], pd.Timestamp(day)
            meeting(*key, name)
            seen[key] = float(actual.rstrip("%"))

    # Indonesia. BIS collapses 30 Aug and 6 Sep 2005. 1 Dec 2014 has no decision.
    bi = pd.read_csv(ROOT / "bi.csv", parse_dates=["announce_date"])
    bi = bi[bi.iso3.eq("IDN")]
    assert bi.announce_date.min() == START and bi.announce_date.max() == pd.Timestamp("2026-10-21")
    for row in bi[bi.change_bp.gt(0)].itertuples():
        meeting("ID", row.announce_date, "bi.csv")
        add("ID", row.announce_date, row.rate_after_pct, row.change_bp, "bi.csv")

    # Read the discount rate itself, not the secured lending rate in column 3.
    html = BeautifulSoup((ROOT / "rates.html").read_text(), "html.parser")
    levels_tw = {}
    for tr in html.find_all("tr"):
        fields = [td.get_text(strip=True) for td in tr.find_all("td")]
        if not fields:
            continue
        effective = pd.Timestamp(fields[0].replace("2004/12/13", "2004/12/31"))
        levels_tw[effective] = float(fields[1])
    tw = pd.Series(levels_tw).sort_index()
    releases = pd.read_csv(ROOT / "cbc.csv", parse_dates=["effective_date", "announce_date"])
    assert set(tw.loc[releases.effective_date.min():].index) == set(releases.effective_date)
    diff = tw.diff().mul(100)
    for r in releases.itertuples():
        if r.announce_date >= START and diff[r.effective_date] > 0:
            meeting("TW", r.announce_date, "cbc.csv")
            add("TW", r.announce_date, tw[r.effective_date], diff[r.effective_date], "rates.html")

    skipped = set()
    for r in rates.itertuples():
        cc, d = r.REF_AREA, r.TIME_PERIOD
        keys = [(cc, t) for t in (d-DAY, d) if (cc, t) in evidence]
        if (cc, d) in miss:
            assert not keys
            skipped.add((cc, d))
            continue
        assert len(keys) == 1, (cc, d, keys)
        key, = keys
        if key in rows:
            assert cc == "ID" and rows[key]["after_pct"] == r.OBS_VALUE
            rows[key]["bis_step"] = d
            if rows[key]["bp"] != r.bp:
                assert key[1] == pd.Timestamp("2005-09-06") and r.bp == 125
        else:
            add(*key, r.OBS_VALUE, r.bp, "asian_policy.csv", d)
    assert skipped == miss
    for r in recent.dropna(subset=["actual"]).itertuples():
        meeting(r.area, r.date, r.actual_source)
        if r.area in ("ID", "PH"):
            meeting(r.area, r.date, "finnews-cal.json")
        add(r.area, r.date, r.actual, r.bp, r.actual_source)
    for key, level in seen.items():
        assert key in rows and rows[key]["after_pct"] == level, key
    for key, r in rows.items():
        r["date_sources"] = " + ".join(evidence[key])
    hikes = pd.DataFrame(rows.values()).sort_values(["date", "bank"]).reset_index(drop=True)
    assert hikes.loc[hikes.area.ne("TW") & hikes.bis_step.isna(), "date"].dt.strftime("%Y-%m-%d").tolist() == [
        "2005-08-30", "2026-12-04", "2026-12-16", "2026-12-17"]
    save("hikes", hikes)
    return hikes, levels.groupby("REF_AREA").TIME_PERIOD.max()


def completions(hikes):
    """Retain every hike date with 3 banks, including any same-day fourth.

    A first trigger consumes all its dated decisions. Later waves need fresh
    announcements. Also mark crossings of the unreset rolling count.
    """
    bars = pd.crosstab(hikes.date, hikes.bank).reindex(pd.date_range(START, END), fill_value=0)
    rows = []
    for length in (14, 15):
        count = bars.rolling(length, min_periods=1).sum().gt(0).sum(axis=1)
        previous = START - DAY
        for day in hikes.date.unique():
            if count[day] < 3:
                continue
            begin = day - (length - 1)*DAY
            member = hikes[hikes.date.between(begin, day)]
            assert count[day] == member.bank.nunique()
            fresh = member[member.date > previous]
            keep = fresh.bank.nunique() >= 3
            if keep:
                previous = day
                assert len(member) == len(fresh)
            rows.append(dict(event=day, calendar_dates=length, window_start=begin,
                             span_days=(day-member.date.min()).days, banks=count[day],
                             reset=keep, crossing=count[day-DAY] < 3,
                             members=" / ".join(f"{r.date.date()} {r.bank}" for r in member.itertuples()),
                             context=" ".join(member.bank)))
    frame = pd.DataFrame(rows)
    main = frame[frame.reset & frame.calendar_dates.eq(14)]
    assert main.event.iloc[-1] == LIVE and main.banks.iloc[-1] == 4
    assert main.banks.iloc[:-1].eq(3).all()
    assert main.event.diff().dropna().dt.days.ge(14).all()
    return frame


def markets():
    """Keep all nine endpoints synchronous by *date*. No mark is carried forward."""
    local = {cc: 1 / price("USD" + cc) for cc in FX}
    dxy = price("DXY")
    panel = pd.concat({**local, "DXY": dxy}, axis=1, join="inner").sort_index()
    assert panel.index.max() == END and not panel.isna().any().any()
    # Equal dollar amounts rebalanced every observed common date. No carry.
    change = panel[FX].pct_change(fill_method=None).iloc[1:].mean(axis=1, skipna=False)
    panel["Asia"] = 100 * (1 + change.reindex(panel.index, fill_value=0)).cumprod()
    # C12 moves/volatility/trend use each original observed series. The basket
    # can only trade in the scan on the common calendar. The earlier basket
    # marks and the DXY venue daily proxy use previous-day US controls.
    prior = {"Asia": states("Asia", px=panel.Asia, local=panel.index < END),
             "DXY": states("DXY", local=True)}
    for cc, x in local.items():
        prior[cc] = states("USD" + cc, px=x)
        assert prior[cc].net.isna().all()
    return panel[ASSETS], prior


def measure(events, panel, prior):
    ix = panel.index
    details = []
    dxy = prior["DXY"]
    for d in events.event.unique():
        left, right = ix.searchsorted(d), ix.searchsorted(d, side="right")
        pre, first = ix[left-1], ix[left]
        # For the evaluated 14-day sample the last common date agrees with
        # every individual prior mark. Preserve distinct pre and DXY clocks.
        dx = dxy.index[dxy.index.searchsorted(d)-1]
        assert pre < d <= first and dx < d
        state = dxy.loc[dx]
        row = dict(event=d, pre=pre, first_at_or_after=first, dxy_pre_date=dx, dxy_level=state.level,
                   dxy_above50=state.ma50, dxy_above200=state.ma200, dxy_21pct=state.m,
                   dxy_TFF_k=state.net / 1000, dxy_TFF_rank=state.pctile)
        for n in N:
            if right + n > len(ix):
                continue
            end = ix[right+n-1]
            assert (ix[(ix > d) & (ix <= end)]).size == n
            row[f"end{n}"] = end
            for a in ASSETS:
                row[f"{a}{n}"] = 100 * (panel.at[end, a] / panel.at[pre, a] - 1)
            row[f"Asia_from_first{n}"] = 100 * (panel.at[end, "Asia"] / panel.at[first, "Asia"] - 1)
            row[f"equal_at_entry{n}"] = np.mean([row[f"{a}{n}"] for a in FX])
        details.append(row)
    all_windows = events.merge(pd.DataFrame(details), on="event", how="left", validate="many_to_one")
    main = all_windows[all_windows.calendar_dates.eq(14) & all_windows.reset].copy()
    for a, z in prior.items():
        last = z.index[z.index.searchsorted(main.event)-1]
        assert (last == main.pre).all(), a
    assert main.pre.equals(main.dxy_pre_date)
    assert main.loc[main.event.ne(LIVE), ["end20", "end60"]].notna().all().all()
    assert main.loc[main.event.eq(LIVE), ["end20", "end60"]].isna().all().all()
    # Greedy disjoint forward paths, to illustrate the loss of independent dates.
    for n in N:
        through = START - DAY
        flag = f"disjoint{n}"
        all_windows[flag] = False
        for i, r in main.iterrows():
            if r.pre >= through and pd.notna(r[f"end{n}"]):
                all_windows.loc[i, flag] = True
                through = r[f"end{n}"]
        main[flag] = all_windows.loc[main.index, flag]
    save("windows", all_windows)
    return all_windows, main


def summary(windows):
    """Matched +20/+60 pairs and DXY regime splits, including sensitivity checks."""
    base = windows[windows.calendar_dates.eq(14)]
    wider = windows[windows.calendar_dates.eq(15)]
    main = base[base.reset]
    views = {
        "Primary": main, "Crossings": base[base.crossing], "All completions": base,
        "Allow 14 elapsed days": wider[wider.reset],
        "Allow 14 elapsed days, crossings": wider[wider.crossing],
        "Allow 14 elapsed days, all": wider,
        "Disjoint +60": main[main.disjoint60],
    }
    rows = []
    for name, v in views.items():
        for n in N:
            d = v.dropna(subset=[f"end{n}"])
            tests = {
                "All": d.index.notna(),
                "Above 50": d.dxy_above50.eq(1),
                "At/below 50": d.dxy_above50.eq(0),
                "Above 200": d.dxy_above200.eq(1),
                "At/below 200": d.dxy_above200.eq(0),
                "Above both": d.dxy_above50.eq(1) & d.dxy_above200.eq(1),
                "21 up": d.dxy_21pct.gt(0),
                "21 down": d.dxy_21pct.lt(0),
                "21 flat": d.dxy_21pct.eq(0),
            }
            for rule, keep in tests.items():
                if name != "Primary" and rule not in ("All", "Above 50", "At/below 50"):
                    continue
                z = d[keep]
                assets = [*ASSETS, "Asia_from_first", "equal_at_entry"] if name == "Primary" else ["Asia", "DXY"]
                for asset in assets:
                    x = z[f"{asset}{n}"]
                    same_origin = asset != "Asia_from_first"
                    assert x.notna().all()
                    rows.append(dict(definition=name, dxy_prior=rule, asset=asset,
                                     entry="last before" if same_origin else "first on or after",
                                     end=f"{n} common sessions strictly after",
                                     n=len(x), median=x.median(), mean=x.mean(),
                                     up=x.gt(0).sum(), down=x.lt(0).sum(), flat=x.eq(0).sum(),
                                     opposite_dxy=(x*z[f"DXY{n}"]).lt(0).sum()
                                     if asset != "DXY" and same_origin else None))
    result = pd.DataFrame(rows)
    save("trends", result)


def register(main, panel, prior):
    """The observed December setup has no forward result and is excluded from every n."""
    recent = []
    for a in ASSETS:
        state = prior[a].loc[main.pre].reset_index(drop=True)
        kept = ["event", "context", "banks", "members", "dxy_pre_date", "dxy_level", "dxy_above50",
                "dxy_above200", "dxy_21pct", "dxy_TFF_k", "dxy_TFF_rank", "first_at_or_after"]
        data = state.join(main[kept].reset_index(drop=True))
        for n in N:
            data[f"end{n}"] = main[f"end{n}"].to_numpy()
            data[f"+{n}"] = main[f"{a}{n}"].to_numpy()
            data[f"level{n}"] = panel[a].reindex(data[f"end{n}"]).to_numpy()
            filled = data[f"end{n}"].notna()
            np.testing.assert_allclose(data.loc[filled, f"+{n}"],
                                       100 * (data.loc[filled, f"level{n}"]/data.level[filled]-1))
        assert (data.pre < data.event).all() and data.event.iloc[-1] == LIVE
        target = data.iloc[-1].copy()
        label = {"Asia": "Equal-weight Asia FX", "DXY": "DXY · venue daily"}.get(a, a+" · USD per local unit")
        record(8, a, data, target, ["+20", "+60"], WINDOW, label=label)
        r = prior[a].loc[END]
        recent.append(dict(asset=a, mark="local per USD" if a in FX else "index",
                           pre=target.pre, pre_mark=(1 / target.level if a in FX else target.level),
                           as_of=END, last=(1/r.level if a in FX else r.level),
                           home_return_pct=(r.level / target.level-1)*100,
                           w=r.w, m=r.m, ma50=r.ma50, ma200=r.ma200, rv=r.rv, ydate=r.ydate,
                           y5=r.y5, y21=r.y21, report=r.report, released=r.released, net=r.net, pctile=r.pctile))
    live = pd.DataFrame(recent)
    save("live", live)
    return live.set_index("asset")


def context(panel, main):
    """All rolling common dates for scale. Overlap is deliberate and disclosed."""
    bench = []
    for n in N:
        r = (panel.shift(-n)/panel.shift()-1).loc[START:].dropna()
        ix = panel.index.get_indexer(r.index)
        opposite = r.Asia*r.DXY < 0
        bench.append(dict(horizon=n, first_event=r.index[0], last_event=r.index[-1],
                          first_pre=panel.index[ix[0]-1], last_exit=panel.index[ix[-1]+n],
                          n=len(r), opposite=int(opposite.sum()),
                          share=opposite.mean(), Asia_median=100*r.Asia.median(),
                          DXY_median=100*r.DXY.median()))
    bench = pd.DataFrame(bench).set_index("horizon")
    save("baseline", bench.reset_index())

    # Friday's last available NY bars vs retaining both ECB reference crosses.
    raw = {k: pd.read_csv(CACHE / k, index_col="TIME_PERIOD").OBS_VALUE.at[str(END.date())]
           for k in ("USDIDR", "USDPHP", "ECB_USD.csv")}
    p = panel.iloc[-1].copy()
    p[["IDR", "PHP"]] = [raw["ECB_USD.csv"] / raw["USD"+cc] for cc in ["IDR", "PHP"]]
    path = panel.iloc[-2].Asia * (p[FX] / panel.iloc[-2][FX]).mean()
    alt = 100*(path/panel.loc[main.pre.iloc[-1], "Asia"] - 1)
    pos = pd.read_csv(OUTPUT / "positions.csv")
    fresh = pos[pos.asset.eq("DXY")].iloc[-1]
    assert fresh.released == str(END.date()) and fresh.report == "2026-12-16"
    return bench, alt, fresh


def center(data, key):
    return " / ".join(fmt(data[f"{key}{n}"].median()) for n in N)


def counts(d):
    return " / ".join(str(int((d[f"Asia{n}"]*d[f"DXY{n}"] < 0).sum())) for n in N)


def plot(past, bench):
    fig, ax = chart("Asia FX moved opposite DXY in 16 of 19 cases at each horizon",
                    "Last marks before cluster completion to +20 and +60 common sessions. Each dot is one cluster.", 4.9)
    ax.remove()
    for i, n in enumerate(N):
        x = f"DXY{n}"
        y = f"Asia{n}"
        a = fig.add_axes([.085+.475*i, .247, .395, .455])
        a.grid(True)
        a.spines["bottom"].set_visible(False)
        a.axvline(0, lw=1, color="#94a6b1")
        a.axhline(0, lw=1, color="#94a6b1")
        for state, colour, marker, label in ((1, BRICK, "o", "DXY above its 50-day mean"),
                                              (0, TEAL, "D", "DXY at or below")):
            s = past[past.dxy_above50.eq(state)]
            a.scatter(s[x], s[y], marker=marker, c=colour, s=48 if state else 36,
                      edgecolor="white", linewidth=.85, alpha=.95, zorder=4,
                      label=f"{label} (n={len(s)})")
        a.set_xlabel("DXY return (%)", labelpad=5)
        a.set_ylabel("Asia FX return (%)", labelpad=6)
        a.set_title(f"+{n} sessions", fontsize=11.7, loc="left", pad=10)
        b = bench.loc[n]
        a.text(1, 1.066, f"All dates  {b.share:.0%} opposite (n={b.n:,})",
               transform=a.transAxes, fontsize=8.3, ha="right", color=GREY)
        if i == 0:
            a.set(xlim=(-5.1, 7.6), ylim=(-4.6, 4.8), xticks=np.arange(-4, 8, 2),
                  yticks=np.arange(-4, 5, 2))
            labels = [("2005-12-08", 10, -1), ("2008-07-29", -50, 1)]
            fig.legend(*a.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(.055, .836),
                       ncol=2, columnspacing=2, handletextpad=.3, fontsize=9)
        else:
            a.set(xlim=(-8.6, 20), ylim=(-14, 6.8), xticks=np.arange(-5, 21, 5),
                  yticks=np.arange(-12, 7, 3))
            labels = [("2008-07-29", -39, 12), ("2008-09-04", -50, -5)]
        for stamp, dx, dy in labels:
            pt = past[past.event.eq(stamp)].iloc[0]
            a.annotate(pt.event.strftime("%d %b %y"), xy=(pt[x], pt[y]), xytext=(dx, dy),
                       textcoords="offset points", fontsize=8, color=INK, va="center")
    finish(fig, 8, "Reset once three distinct banks hike in 14 calendar dates. Seven equal-weight currencies, positive for appreciation. "
           "All dates use overlapping windows from July 2005. Both axes show realized returns. DXY trend uses the prior venue close.")


def audit(hikes, coverage, all_windows, main, live, prior, recent, panel, bench, alt, fresh):
    history = main.dropna(subset=["end60"])
    a = prior["DXY"].loc[main.pre.iloc[-1]]
    p = prior["DXY"].loc[END]
    sections = [
        "# 08 · Does synchronized tightening lift Asia FX?",
        "[Scan](../stands_out.md) · [Hike dates](t08_hikes.csv) · [All qualifying dates](t08_windows.csv) · "
        "[Trend splits](t08_trends.csv) · [C12 states and neighbours](t08_states.md) · "
        "[Dated receipts](t08_sources.csv)",
        f"The 17 December 2026 trigger had four distinct banks. All {len(history)} earlier first triggers "
        "had three under the 14-date rule. Some later windows in those waves reached four or more. "
        "The basket usually moved against the broad dollar. Both returns use the same subsequent "
        "dates, so the relationship gives no advance direction.",
        "## December decisions",
        "Rates in percent. Snapshot time is the archive commit in UTC. The last row is the next scheduled "
        "decision. [Calendar IDs, observed vintages and sources](t08_decisions.csv).",
        table(["Date", "Bank", "Prior", "Pre-release calendar", "Actual", "Hike, bp", "Snapshot UTC"],
              [[r.date, r.bank, f"{r.prior:g}", "—" if pd.isna(r.pre_forecast) else f"{r.pre_forecast:g}",
                "—" if pd.isna(r.actual) else f"{r.actual:g}", "—" if pd.isna(r.bp) else f"{r.bp:g}",
                pd.Timestamp(r.snapshot_utc).strftime("%d %b %H:%M")] for r in recent.itertuples()]),
        "RBI and BI each delivered 25 bp more than the archived FXStreet forecasts. BSP and CBC matched. "
        "For Taiwan use CNA’s precise 2.125% rate. The FXStreet actual rounds to 2.1%. "
        "The pre-release BSP field was populated on FXStreet and blank on Capital Futures. "
        "These calendar forecasts do not measure market-implied pricing. "
        "BoT is scheduled for 23 December at 15:00 Singapore, with the 18 December FXStreet snapshot at 1% unchanged.",
        "## What had already moved",
        f"DXY’s 16 December venue mark was {a.level:.2f}, up {a.m:.2f}% from {a.m_start:%d %b} over "
        f"21 observations and above both its 50- and 200-session means ({a.mean50:.2f} and {a.mean200:.2f}). "
        f"On 18 December those means were {p.mean50:.2f} and {p.mean200:.2f}. "
        f"At the prior-day cutoff for US controls, DXY leveraged funds were net {a.net:+,.0f} contracts "
        f"as of {a.report:%d %b} (three-year percentile rank {a.pctile:.1f}). The 14 December report "
        f"released on 16 December falls after this cutoff. The {fresh.report} report released on 18 "
        f"December showed {fresh.net:+,.0f} (rank {fresh.pctile:.1f}). Neither later release enters the "
        "pre-event state. The seven currencies have no matching "
        "direct series in the TFF set. [Live state](t08_live.csv) · [CFTC inputs](market_sources.csv).",
        "USD pairs below are local units per dollar. The last column measures appreciation of each "
        "currency versus USD, or the index return, from 16 to 18 December. The 17 December live observation "
        "has no +20 or +60 result and contributes to neither denominator.",
        table(["Asset", "16 Dec", "18 Dec", "Change (%)"],
              [[s, f"{r.pre_mark:,.{4 if s in FX else 2}f}", f"{r['last']:,.{4 if s in FX else 2}f}",
                fmt(r.home_return_pct)] for s, r in live.iterrows()]),
        f"Marks differ by hour. On 16 December IDR and PHP are ECB crosses, INR ends at 15:00 NY and the "
        f"other four end at 17:00 NY. On 18 December all seven are 17:00 NY indications. The basket’s "
        f"{fmt(live.at['Asia', 'home_return_pct'])}% becomes {fmt(alt)}% keeping the two ECB crosses on Friday. "
        "DXY uses its earlier venue daily proxy throughout. [Mark clocks](README.md) · "
        "[Primary coverage](market_coverage.csv) · [Additional coverage](reference_coverage.csv).",
        "## Announcement dates and windows",
        f"Start on 5 July 2005, the first BI-rate observation. The scan ends on 18 December 2026. "
        f"{len(hikes)} hikes survive the date and policy checks. Each decision has a source name in "
        "[the hike ledger](t08_hikes.csv), keyed to [the receipts](t08_sources.csv). A short BIS series "
        "can omit a late unscheduled change. No hike is inferred from a stale last mark.",
        table(["Bank", "Hikes", "Latest BIS observation", "Last hike included"],
              [[bank, len(hikes[hikes.area.eq(cc)]), coverage[cc].date() if cc in coverage else "—",
                hikes.loc[hikes.area.eq(cc), "date"].max().date()] for cc, bank in BANK.items()]),
        "- **Rates and dates.** Match positive BIS WS_CBPOL changes to a separately dated announcement or "
        "meeting ending on the same or previous day. Sources include RBI release transcripts, WorldCentralBanks "
        "minutes metadata, the BoK minutes archive, Weiland and Yeo’s BoT dates, CBTone BNM statements and "
        "the XAUUSD calendar. Exclude month-only backfills. RBI’s 4 May 2022 calendar has a stale previous "
        "value. Its release and BIS identify a 40 bp hike.\n"
        "- **BI and BoT.** The em-macro ledger separates BI’s 30 August and 6 September 2005 moves. "
        "BIS combines them. Discard the unmatched 1 December 2014 BI and 7 May 2020 BoT reversals in BIS. "
        "The 2014 calendar and BI archive show a November hike then a December hold. BoT’s calendar "
        "records the May cut on 20 May, and no meeting on 7 May.\n"
        "- **CBC.** Merge discount rates and announcement dates by effective date. Correct the 2004 "
        "day transposition per the dated announcement ledger before differencing. The series runs through "
        "the 14 December 2026 archive. CNA confirms the 17 December hike after ten holds.\n"
        "- **Recent dates.** FinancialJuice confirms BoK on 27 August and 26 November. Capital Futures "
        "covers BSP on 27 August and 22 October and BI on 18 November. FXStreet confirms RBI on 7 October. "
        "The December additions are above.",
        "**Primary rule.** On each hike date t, count the banks that raised rates from t−13 through t, inclusive. "
        "Keep the first date with at least three and restart after t. Group same-day decisions before the reset. "
        "Forward returns can overlap even though no decision is reused. The pre-event mark already "
        "reflects any hikes on earlier dates in the cluster.",
        f"**Return clock.** {WINDOW} The basket rebalances to one seventh per leg at each common mark, "
        f"indexed to 100 on {panel.index[0].date()}. All legs and DXY must print on that date. No fills or "
        "carry. Historical H.10 noon NY references cover KRW, TWD, INR, THB and MYR. IDR and PHP use the "
        "ECB cross. All primary entries equal the last individual observation before completion. "
        "Individual C12 states use native calendars. On 24 November 2022 there was no common mark. "
        "25 November counts as +1. Measuring from the prior mark captures the final decision’s response. "
        "The alternate entry below uses the first common mark dated on or after the decision. "
        "Some same-day fixes can precede a late announcement.",
        "## First completions",
        "DXY trend compares the previous venue close with its trailing 50-session mean. "
        "Returns are percent over the printed dates. All outcomes by currency are in "
        "[the event ledger](t08_events.csv).",
        table(["Completion", "Banks", "DXY > 50", "Entry", "+20 end", "Asia / DXY", "+60 end", "Asia / DXY"],
              [[r.event.date(), r.context, "Yes" if r.dxy_above50 else "No", r.pre.date(),
                r.end20.date(), f"{fmt(r.Asia20)} / {fmt(r.DXY20)}", r.end60.date(),
                f"{fmt(r.Asia60)} / {fmt(r.DXY60)}"] for r in history.itertuples()]),
        "## How much the rule matters",
        "All rows use the last pre-completion mark to +20 / +60 common marks strictly after the event. "
        "Cells give median percent returns. The same n covers both horizons. Crossings retain every "
        "rise from below three on the previous calendar day, even if a prior hike is reused. "
        "All completions count every qualifying hike date. The wider rule permits t−14. "
        "Disjoint paths take the first primary event then require the next entry at or after the previous +60 exit.",
    ]
    rules = []
    for dates_in_window in (14, 15):
        w = all_windows[all_windows.calendar_dates.eq(dates_in_window)].dropna(subset=["end60"])
        for tag, v in [("Reset", w[w.reset]), ("Crossings", w[w.crossing]), ("All completions", w)]:
            rules.append((f"{dates_in_window} dates · {tag}", v))
    rules.append(("14 dates · Disjoint paths", history[history.disjoint60]))
    def row(label, z):
        s = z[z.dxy_above50.eq(1)]
        return [label, len(z), center(z, "Asia"), counts(z), len(s), center(s, "Asia"), center(s, "DXY")]
    sections.append(table(["Rule", "n", "Asia", "Opposite DXY, count", "DXY > 50 n", "Asia if > 50", "DXY if > 50"],
                          [row(tag, v) for tag, v in rules]))
    conditions = [("Above 50", history.dxy_above50.eq(1)), ("At or below 50", history.dxy_above50.eq(0)),
                  ("Above 200", history.dxy_above200.eq(1)), ("At or below 200", history.dxy_above200.eq(0)),
                  ("Above both", history.dxy_above50.eq(1) & history.dxy_above200.eq(1)),
                  ("Up over 21", history.dxy_21pct.gt(0)), ("Down over 21", history.dxy_21pct.lt(0))]
    sections.extend([
        "## Other dollar trends and entry marks",
        "Primary 14-date sample. Each pair is the median +20 / +60 percent return using the prior mark. "
        "The next column shifts entry to the first common mark on or after completion, keeping both "
        "exit dates unchanged. The last column keeps the original prior mark and only weights equally at entry. "
        "[All currency splits, counts and directions](t08_trends.csv).",
        table(["DXY before completion", "n", "DXY", "Asia", "Asia from first mark", "Asia equal at entry"],
              [[name, int(mask.sum()), *(center(history[mask], k) for k in
                ("DXY", "Asia", "Asia_from_first", "equal_at_entry"))] for name, mask in conditions]),
        "## Ordinary daily comparison",
        "For scale, take every common date D from 5 July 2005 with a complete forward path, including cluster dates. "
        "Measure each index from its previous common mark to the specified session strictly after D. "
        "A zero return does not count as opposite. These overlapping windows heavily reuse observations. "
        "[Underlying counts](t08_baseline.csv).",
        table(["Horizon", "First D", "Last D", "Last exit", "Opposite directions", "Share"],
              [[f"+{n}", b.first_event.date(), b.last_event.date(), b.last_exit.date(),
                f"{b.opposite:,}/{b.n:,}", f"{b.share:.1%}"] for n, b in bench.iterrows()]),
    ])
    (CODE / "t08_audit.md").write_text("\n\n".join(sections) + "\n")


def report(windows, main, prior, live, bench):
    hist = main.dropna(subset=["end60"])
    high = hist[hist.dxy_above50.eq(1)]
    low = hist[hist.dxy_above50.eq(0)]
    wide = windows[windows.calendar_dates.eq(15) & windows.reset & windows.dxy_above50.eq(1)].dropna(subset=["end60"])
    trigger = prior["DXY"].loc[main.pre.iloc[-1]]
    n = len(hist)
    assert (n, len(high), len(low), len(wide)) == (19, 7, 12, 10)
    assert counts(hist) == "16 / 16"
    assert trigger.ma50 == trigger.ma200 == 1
    plot(hist, bench)
    tab = table(["Median % · +20 / +60", f"All (n={n})", f"DXY > 50d (n={len(high)})",
                 f"DXY ≤ 50d (n={len(low)})"],
                [[a, center(hist, a), center(high, a), center(low, a)] for a in ASSETS])
    body = f"""**The hikes alone give little reason to buy Asia FX.** From the last common mark before completion to the 20th and 60th common sessions strictly after it, the basket moved opposite DXY in 16/{n} cases at each horizon. The same comparison across all rolling dates gives {bench.at[20, 'share']:.0%} at +20 (n={bench.at[20, 'n']:,}) and {bench.at[60, 'share']:.0%} at +60 (n={bench.at[60, 'n']:,}).

Reset once three distinct banks hike in 14 calendar dates, counting same-day ties. **17 Dec was the only four-bank trigger since 5 July 2005.** RBI on 4 Dec and BI on 16 Dec each exceeded FXStreet forecasts by 25 bp. BSP and CBC matched on 17 Dec. FXStreet’s 18 Dec calendar has BoT unchanged at 1% on 23 Dec at 15:00 SGT.

Daily equal weights, positive for local appreciation. DXY on 16 Dec was {trigger.level:.2f} versus its 50-day mean of {trigger.mean50:.2f}. From 16 to 18 Dec the basket returned {fmt(live.at['Asia','home_return_pct'])}% on mixed clocks and venue DXY {fmt(live.at['DXY','home_return_pct'])}% to {live.at['DXY','last']:.2f}.

{tab}

Allowing 14 elapsed days instead of 13 flips the +60 basket median with DXY above its 50-day mean from {fmt(high.Asia60.median())}% (n={len(high)}) to {fmt(wide.Asia60.median())}% (n={len(wide)}). [Dates, clocks and alternate rules](code/t08_audit.md) · [Sources](code/t08_sources.csv)"""
    publish(8, TITLE, body,
            f"From the last marks before cluster completion, Asia FX moved opposite DXY in 16/{n} cases at +20 common sessions and 16/{n} at +60.",
            n, "Same-window moves and overlapping paths. No earlier four-bank first completion under the 14-date rule.",
            ["Asia FX", *("USD"+cc for cc in FX), "DXY"],
            wanted=["Official decision logs through 18 December to check for any off-cycle changes "
                    "after the last BIS observations, especially for India, Korea and Thailand."])


def run():
    urls = acquire()
    recent = current(urls)
    hikes, coverage = dates(urls, recent)
    events = completions(hikes)
    panel, prior = markets()
    windows, main = measure(events, panel, prior)
    summary(windows)
    live = register(main, panel, prior)
    bench, alt, fresh = context(panel, main)
    audit(hikes, coverage, windows, main, live, prior, recent, panel, bench, alt, fresh)
    report(windows, main, prior, live, bench)


if __name__ == "__main__":
    run()
