"""D07 oil sources. Keep raw material in scratch and version compact evidence keys only."""
from datetime import datetime
from hashlib import file_digest
from html import unescape
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import csv
import json
import re
import time

import numpy as np
import pandas as pd
import requests

from news import PIN, URL, headlines, wires
from sources import CACHE, CODE, END, NY, WORK

ROOT = WORK / "t05"
START = pd.Timestamp("2019-01-01")
CUT = END.tz_localize(NY) + pd.Timedelta(hours=17)
HOSTS = {"raw.githubusercontent.com", "www.eia.gov", "query1.finance.yahoo.com"}
SITES = {
    "COL": ("colombia.html", "Caño Limón", "port of Coveñas"),
    "SAU": ("country_SAU.html", "East-West crude oil pipeline", "Yanbu"),
    "RUS": ("country_RUS.html", "Druzhba", "Primorsk", "Ust-Luga", "Novorossiysk"),
    "IRQ": ("country_IRQ.html", "oil export infrastructure offshore of Basra", "mooring point"),
    "ARE": ("country_ARE.html", "Abu Dhabi Crude Oil Pipeline", "port of Fujairah"),
    "YEM": ("country_YEM.html", "Hodeidah", "Ash Shihr", "Ras Isa"),
    "E41413": ("EIA41413.html", "Saturday, September 14, 2019", "Abqaiq", "Khurais"),
    "E63446": ("EIA63446.html", "Bab el-Mandeb", "Cape of Good Hope"),
    "E10031": ("EIA10031.html", "December 31", "ad valorem taxes", "Texas and Louisiana"),
}

# RE2. Evaluate the location and action screens separately. Keep updates in the
# review panel for dating disputes and qualification, never a second signal.
PLACE = (
    r"(?i)pipeli|oleoduct|oil port|oil facilit|oil infrastructure|terminals?|anchorage|tanker|"
    r"oil field|oil install|oil process|loading|red sea|hormuz|hodeid|hudaid|hudayd|aramco|"
    r"saudi oil|fujairah|kharg|khark|yanbu|primorsk|tuapse|ras tan|ras isa|caspi[ay]|"
    r"druzhba|abqaiq|novoross|ust.luga|oil storage|oil hub|oil expor|oil produc|"
    r"energy infrastr|oil pump|oil depot|oil plant|oil region|transneft|oil link|oil rout|"
    r"port of|crude expor|basra|ceyhan|niger delta|saudi port|sea port|export facil|"
    r"crude oil|oil tanker|pumping station|off yemen|mukha|mokha|\bcpc\b|east.west|"
    r"oil ship|oil transport|petrolera|cove.as|taman|somo|ash shihr|khafji|duba.{0,6}oil"
)
ACTION = (
    r"(?i)attack|sabot|missile|strik|struck|bomb|drone|claim|hit\b|fire|damag|intercept|"
    r"projectile|mine\b|target|blast|explos|militant|clash|halt|cut|suspend|disrupt|"
    r"blew|armed|burn|blaze|miss|plunge|outage|shut|shelling|"
    r"ataque|ata[qc]|bomba|rocket|incident|destru|debris|destr[ou]|alert|probe|raids?"
)
MANIFEST = pd.read_csv(CODE / "t05_sources.csv", dtype=str).set_index("file", verify_integrity=True)


def inputs():
    ROOT.mkdir(parents=True, exist_ok=True)
    paths = {}
    for file, rec in MANIFEST.iterrows():
        assert Path(file).name == file
        if file == "wires.zip":
            assert rec.url == URL and rec.sha256 == PIN
            paths[file] = wires()
            continue
        path, uri = ROOT / file, urlsplit(rec.url)
        assert uri.scheme == "https" and uri.hostname in HOSTS
        if not path.exists():
            reply = requests.get(rec.url, timeout=120, allow_redirects=False,
                                 headers={"User-Agent": "D07-public-research/1.0"})
            if reply.status_code != 200:
                raise ValueError(f"{file} HTTP {reply.status_code}")
            path.write_bytes(reply.content)
            time.sleep(2 if uri.hostname == "query1.finance.yahoo.com" else .25)
        with path.open("rb") as f:
            digest = file_digest(f, "sha256").hexdigest()
        if uri.hostname == "raw.githubusercontent.com" or file.startswith("T4_"):
            assert digest == rec.sha256, f"Changed frozen input {file}"
        elif digest != rec.sha256:
            print(f"{file} response changed. Rechecking dated fields.")
        paths[file] = path
    for file, *required in SITES.values():
        text = unescape(re.sub(r"<[^>]*>", " ", paths[file].read_text()))
        text = " ".join(text.split())
        dt = pd.Timestamp(MANIFEST.at[file, "used_dates"]).strftime("%B %-d, %Y")
        assert all(k in text for k in required + [dt]), file
    return paths


def sources(paths):
    """Build immutable article pointers for manual screen replay, without redistributing text."""
    required = ["article_id", "provider", "headline_semantics", "publication_day", "headline"]
    wire = headlines(PLACE, START, END)[required]
    wire["day"] = pd.to_datetime(wire.publication_day)
    wire["key"] = "W" + wire.article_id.str[:12]
    w = wire.set_index("key", verify_integrity=True)
    leads = w.loc[w.headline.str.contains(ACTION), ["day", "provider"]].copy()
    recent = {}
    for line in paths["fj.jsonl"].open():
        item = json.loads(line)
        assert item["source"] == "financialjuice"
        stamp = pd.Timestamp(item["ts"]).tz_convert(NY)
        if stamp > CUT:
            continue
        key = "F" + str(item["guid"])
        row = stamp, item["headline"]
        assert key not in recent or recent[key] == row
        recent[key] = row
    extra = {k: (t.tz_localize(None).normalize(), "FinancialJuice")
             for k, (t, txt) in recent.items() if re.search(PLACE, txt) and re.search(ACTION, txt)}
    alerts = pd.read_csv(paths["hormuz-incident-log_incidents.csv"])
    alerts["time"] = pd.to_datetime(alerts.reported_utc, utc=True).dt.tz_convert(NY)
    alerts = alerts[alerts.time.le(CUT)].sort_values("time")
    alerts["key"] = "U" + alerts.ukmto_number.astype(str)
    # This incident changed status. Retain the dates of both bulletins.
    ix = alerts.key.eq("U249")
    assert list(alerts.loc[ix, "type"]) == ["Suspicious Activity", "Attack"]
    alerts.loc[ix, "key"] = ["U249a", "U249b"]
    for row in alerts.itertuples():
        if re.search(r"anch|moor|berth|dock|Basra|oil terminal|Fujairah", str(row.details), re.I):
            extra[row.key] = (row.time.tz_localize(None).normalize(), "Maritime log")
    leads = pd.concat([leads, pd.DataFrame.from_dict(extra, orient="index", columns=leads.columns)])
    leads.sort_values("day").rename_axis("key").to_csv(ROOT / "candidate_keys.csv")
    refs = []

    def cite(key, focus):
        clock, source_id = None, key
        if key in SITES:
            file = SITES[key][0]
            day = pd.Timestamp(MANIFEST.at[file, "used_dates"])
            kind = "EIA background"
        elif key.startswith("W"):
            record = w.loc[key]
            file, day, source_id = "wires.zip", record.day, record.article_id
            kind = f"{record.provider} · {record.headline_semantics}"
        elif key.startswith("F"):
            clock, _ = recent[key]
            file, source_id, kind = "fj.jsonl", key[1:], "FinancialJuice"
            day = clock.tz_localize(None).normalize()
        else:
            event, = list(alerts[alerts.key.eq(key)].itertuples())
            clock = event.time
            file, source_id = "hormuz-incident-log_incidents.csv", event.ukmto_number
            day = clock.tz_localize(None).normalize()
            kind = f"Maritime alert · {event.type} · {event.place}"
            if key in {"U14", "U233", "U249a", "U249b"}:
                assert "anchor" in event.details.lower()
        assert day <= END and (clock is None or clock <= CUT)
        refs.append(dict(trigger=focus, key=key, purpose="date" if focus == key else "context",
                         file=file, source_id=source_id, source=kind, published=day.date(),
                         clock_NY="" if clock is None else clock.isoformat()))
        return day, clock, kind

    review = pd.read_csv(CODE / "t05_review.csv", keep_default_na=False, parse_dates=["date"])
    assert review.key.is_unique and review.date.between(START, END).all()
    assert set(review.scope) == {"direct", "claim", "exclude", "transit", "unclear", "upgrade"}
    selected = []
    for row in review.itertuples(index=False):
        day, clock, origin = cite(row.key, row.key)
        assert row.date == day, row
        for corroboration in row.evidence.split():
            cite(corroboration, row.key)
        if row.scope in {"exclude", "unclear"}:
            continue
        assert row.key in leads.index, f"Review trigger outside screen {row.key}"
        late = clock is not None and (clock.hour, clock.minute) >= (14, 30)
        selected.append(dict(**row._asdict(), eligible=day + pd.Timedelta(days=int(late)),
                             clock_NY="" if clock is None else clock.isoformat(),
                             metadata_flag="quarantined" in origin, timed=clock is not None))
    pd.DataFrame(refs).to_csv(CODE / "t05_evidence.csv", index=False)
    return pd.DataFrame(selected).sort_values(["eligible", "date", "key"])


def series(path):
    """Parse EIA's Monday-Friday quote table. Blanks remain missing."""
    rows = {}
    for block in re.findall(r"<tr.*?>(.*?)</tr>", path.read_text(encoding="latin1"), re.S):
        m = re.search(r"class='B6'>&nbsp;&nbsp;(\d{4} \w{3}- ?\d+) to ", block)
        if not m:
            continue
        monday = pd.Timestamp(datetime.strptime(m[1].replace("- ", "-"), "%Y %b-%d"))
        if not 2011 <= monday.year <= 2025:
            continue
        cols = re.findall("<td class='B3'>(.*?)</td>", block, re.S)
        assert monday.weekday() == 0 and len(cols) == 5
        for i, value in enumerate(cols):
            t = monday + pd.Timedelta(days=i)
            if t.month == 12 and re.fullmatch(r"-?[0-9.]+", value.strip()):
                assert t not in rows
                rows[t] = float(value)
    return pd.Series(rows).sort_index()


def quote(path, symbol, field):
    rec, = json.loads(path.read_bytes())["chart"]["result"]
    assert rec["meta"]["symbol"] == symbol
    dates = pd.to_datetime(rec["timestamp"], unit="s", utc=True)
    dates = dates.tz_convert(rec["meta"]["exchangeTimezoneName"]).tz_localize(None).normalize()
    x = pd.Series(rec["indicators"]["quote"][0][field], index=dates)
    assert x.index.is_unique
    return x.loc[:END]


def contract_check(paths, px):
    rows = []
    for asset, nearby, following in [("WTI", "CLF27.NYM", "CLG27.NYM"),
                                     ("Brent", "BZG27.NYM", "BZH27.NYM")]:
        first, second = (quote(paths[name + ".json"], name, "close") for name in (nearby, following))
        assert first.index.equals(pd.bdate_range("2026-12-03", END)) and second.index.equals(first.index)
        assert np.allclose(first, px[asset].reindex(first.index), atol=.001, rtol=0)
        rows.append(dict(asset=asset, nearby=nearby, following=following, n=len(first),
                         front=first.iloc[-1], second=second.iloc[-1],
                         front_week=100 * (first.iloc[-1] / first.iloc[-6] - 1),
                         next_week=100 * (second.iloc[-1] / second.iloc[-6] - 1),
                         switch=100 * (second.iloc[-1] / first.iloc[-1] - 1)))
    c = pd.DataFrame(rows).set_index("asset")
    feb = quote(paths["CLG27.NYM.json"], "CLG27.NYM", "close")
    mar = quote(paths["CLH27.NYM.json"], "CLH27.NYM", "close")
    assert mar.index.equals(feb.index) and mar.notna().all()
    spread = feb - mar
    c.at["WTI", "march"] = mar.loc[END]
    for day in (11, 15, 16, 18):
        c.at["WTI", f"spread{day}"] = spread.loc[f"2026-12-{day}"]
    return c


def releases(paths):
    """Release dates come from issue links, checked against issue headers and archived table 4."""
    archive = paths["archive.html"].read_text()
    pattern = r'href="(/petroleum/supply/weekly/archive/(20\d\d)/(20\d\d_\d\d_\d\d)/wpsr_[^"]+)"'
    rows, calendar = [], []
    for uri, year, token in sorted(re.findall(pattern, archive)):
        day = pd.Timestamp(token.replace("_", "-"))
        if not 2011 <= day.year <= 2025:
            continue
        assert int(year) == day.year
        calendar.append(day)
        if day.month != 12 or day.day < 18:
            continue
        file, table = "wpsr" + token + ".html", "T4_" + token + ".csv"
        issue = paths[file].read_text(encoding="latin1")
        link = "https://www.eia.gov" + uri
        assert MANIFEST.at[file, "url"] == link
        assert day.strftime("%B %-d, %Y") in " ".join(issue.replace("&nbsp;", " ").split())
        assert 'href="csv/table4.csv"' in issue
        assert MANIFEST.at[table, "url"] == urljoin(link, "csv/table4.csv")
        with paths[table].open(encoding="latin1") as src:
            header, *data = list(csv.reader(src))
        observed, prior = [pd.Timestamp(datetime.strptime(t, "%m/%d/%y")) for t in header[1:3]]
        assert header[3] == "Difference" and (observed - prior).days == 7
        assert observed.weekday() == 4 and 4 <= (day - observed).days <= 10
        deltas = {}
        for field, row, label in [("commercial_mmbbl", data[1], "Commercial (Excluding SPR)"),
                                  ("PADD3_mmbbl", data[5], "Gulf Coast (PADD 3)")]:
            assert row[0] == label
            a, b, change = map(float, row[1:4])
            if day == pd.Timestamp("2023-12-28"):
                # EIA published a discrepancy notice. The Difference field uses a
                # revised previous week, unlike the two displayed levels.
                assert "calculated using the revisions" in issue
                assert np.isclose(a - b - change, -.203 if field.startswith("commercial") else -.202)
            else:
                assert abs(a - b - change) < .0011
            deltas[field] = change
        for field, label in [("gasoline_mmbbl", "Total Motor Gasoline"),
                             ("distillates_mmbbl", "Distillate Fuel Oil")]:
            product, = [r for r in data if r[0] == label]
            deltas[field] = float(product[3])
        rows.append(dict(event=day, day=day.day_name(), week_ending=observed, prior_week=prior,
                         non_wed=day.weekday() != 2, early=day.day < 25,
                         issue=file, table4=table, **deltas))
    frame = pd.DataFrame(rows).set_index("event", verify_integrity=True)
    assert len(frame) == 30 and frame.groupby(frame.index.year).size().eq(2).all()
    assert list(frame.index[-2:].day) == [29, 31] and frame.non_wed.sum() == 11
    # The dates in the holiday table marked as alternatives supersede Wednesdays.
    schedule = " ".join(paths["schedule.html"].read_text().split())
    assert "10:30 a.m. eastern time on Wednesday" in schedule
    alt = re.findall(r"<td>([A-Z][a-z]+ [0-9]+, 2026)</td>", schedule)
    # Current release notices can roll forward after the dated snapshot.
    if len(alt) >= 6:
        assert not any(month.startswith("December") for month in alt)
    else:
        assert "no remaining December exceptions" in MANIFEST.at["schedule.html", "role"]
        assert re.search(r"[A-Z][a-z]+ [0-9]+, 202[7-9]", schedule)
    dates = pd.date_range(END + pd.Timedelta(days=1), "2026-12-31", freq="W-WED")
    assert list(dates.day) == [23, 30]
    notice = paths["RCLC1d.htm"].read_text(encoding="latin1")
    published = pd.Timestamp(re.search(r">Release Date: ([0-9/]+)<", notice).group(1))
    if published == pd.Timestamp("2026-12-16"):
        assert "Next Release Date: 12/23/2026" in notice
    else:
        assert published > END and "23 Dec 2026" in MANIFEST.at["RCLC1d.htm", "role"]
    return frame, pd.DatetimeIndex(calendar).sort_values()


def surprises(paths, frame):
    """Pair the issue with archived forecasts. Never infer a forecast's publication date."""
    names = {"commercial": "Crude Oil Inventories", "gasoline": "Gasoline Inventories",
             "distillates": "EIA Weekly Distillates Stocks"}
    cols = ["Date", "Time", "Cur.", "Event", "Actual", "Forecast"]
    cal = pd.concat([pd.read_csv(paths[f"xau{yr}.csv"], usecols=cols) for yr in range(2011, 2026)])
    port = cal[cal.Event.isin(names.values()) & cal["Cur."].eq("USD") & cal.Date.str.contains("-12-")].copy()
    # Inferred clock offset in December. Check against every known official
    # issue date and actual value, including the holiday reschedulings.
    port["clock"] = pd.to_datetime(port.Date + " " + port.Time) - pd.Timedelta(hours=13)
    port = port[port.clock.dt.normalize().isin(frame.index)].copy()
    data = frame.copy()
    for key, name in names.items():
        item = port[port.Event == name]
        item = item.set_index(item.clock.dt.normalize(), verify_integrity=True)
        expected = data.index[data.index.year >= (2013 if key == "distillates" else 2011)]
        assert item.index.equals(expected)
        if key == "commercial":
            data["calendar_NY_inferred"] = item.clock.dt.strftime("%H:%M")
            assert data.loc[~data.non_wed, "calendar_NY_inferred"].eq("10:30").all()
        else:
            assert item.clock.dt.strftime("%H:%M").equals(data.loc[expected, "calendar_NY_inferred"])
        for c in ["Actual", "Forecast"]:
            assert item[c].str.endswith("M").all() and item[c].notna().all()
            data[key + "_xau_" + c.lower()] = item[c].str.rstrip("M").astype(float)
        actual = data[key + "_mmbbl"]
        reported = data[key + "_xau_actual"]
        forecast = data[key + "_xau_forecast"]
        # Reporting precision is coarser in 2011. A revised difference appeared
        # in WPSR on 28 December 2023. Check that neither changes the split.
        diff = (actual - reported).abs()
        assert diff[data.index.year == 2011].dropna().le(.0501).all()
        assert diff[(data.index.year >= 2012) & (data.index != "2023-12-28")].dropna().le(.0011).all()
        assert diff.loc["2023-12-28"] < .204
        assert np.sign(actual - forecast).equals(np.sign(reported - forecast))
        data[key + "_surprise"] = (actual - forecast).round(3)
    data["late_clock"] = data.calendar_NY_inferred >= "14:30"
    assert list(data[data.late_clock].index) == [pd.Timestamp("2025-12-29")]
    return data


def eia_checks(paths, frame, px):
    data = surprises(paths, frame)
    for asset in ("WTI", "Brent"):
        mark = px[asset]
        ix = mark.index.get_indexer(data.index)
        assert (ix > 0).all()
        before = mark.index[ix-1]
        data[asset + "_pre"] = before
        data[asset + "_D0"] = (100 * mark.pct_change().reindex(data.index))
        data[asset + "_next"] = (100 * mark.pct_change().shift(-1).reindex(data.index))
        data[asset + "_next_day"] = mark.index[ix+1]
        data[asset + "_first_affected"] = data[asset + "_D0"].where(
            ~data.late_clock, data[asset + "_next"])
        vol = quote(CACHE / (asset + ".json"), {"WTI": "CL=F", "Brent": "BZ=F"}[asset], "volume")
        vol = vol.reindex(mark.index).where(lambda v: v > 0)
        data[asset + "_vol_ratio"] = (vol / vol.shift().rolling(20).median()).reindex(data.index)
    for key, contract in [("RWTCd", "WTI_spot"), ("RCLC1d", "WTI_1"), ("RCLC2d", "WTI_2")]:
        source = series(paths[key + ".htm"])
        # Require precisely the same two dates as in the main nearby-futures path.
        data[contract] = 100 * (source.reindex(data.index) / source.reindex(data.WTI_pre).to_numpy() - 1)
    assert data.WTI_1.count() == 26 and data.WTI_2.count() == 26
    assert (data.WTI_D0 - data.WTI_1).abs().max() < .001
    data.to_csv(CODE / "t05_calendar.csv", float_format="%.9g", date_format="%Y-%m-%d")
    return data


def inventory_snapshot(paths, px):
    """Only use the release and calendar available by Friday's 17:00 NY cutoff."""
    issue = paths["wpsr2026_12_16.html"].read_text(encoding="latin1")
    assert "December 16, 2026" in issue and 'href="download/psw00.csv"' in issue
    url = urljoin(MANIFEST.at["wpsr2026_12_16.html", "url"], "download/psw00.csv")
    assert MANIFEST.at["psw00.csv", "url"] == url
    latest = pd.read_csv(paths["psw00.csv"], parse_dates=["Date"])
    assert latest.Release_Date.eq("2026-12-16").all()
    us = latest[latest.Sourcekey.eq("WCESTUS1") & latest.Region.eq("U.S.")]
    us = us.set_index("Date", verify_integrity=True).sort_index().Value / 1000
    assert list(us.index[-2:]) == [pd.Timestamp("2026-12-04"), pd.Timestamp("2026-12-11")]
    prior = us.loc["2021":"2025"]
    prior = prior[(prior.index.month == 12) & (np.abs(prior.index.day-11) <= 3)]
    assert prior.index.year.tolist() == list(range(2021, 2026))
    econ = json.loads(paths["finnews-cal.json"].read_bytes())
    clock = pd.Timestamp(econ["updated"], tz=econ["timezone"]).tz_convert(NY)
    assert clock <= CUT
    old, new = [r for r in econ["items"] if "當週EIA原油庫存(萬桶)" in r["title"]]
    assert old["date"] == "2026-12-16" and old["actual_released"]
    assert new["date"] == "2026-12-23" and new["time"] == "23:30" and new["forecast"] == "--"
    assert np.isclose(float(old["actual"]) / 100, us.diff().iloc[-1])
    assert np.isclose(float(old["previous"]) / 100, us.diff().iloc[-2])
    return dict(stock=us.iloc[-1], change=us.diff().iloc[-1], forecast=float(old["forecast"]) / 100,
                avg=prior.mean(), gap=100*(us.iloc[-1] / prior.mean()-1), clock=clock,
                wti=100*px["WTI"].pct_change().loc["2026-12-16"])
