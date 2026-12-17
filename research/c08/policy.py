"""C08 public policy clocks. No outcome series enter this program.

Default replay needs only the signed moves, the committed calendars and pandas.
--capture reconstructs moves from the source archives described in policy_notes.
--freeze writes calendars once, in advance of any analysis.
"""
from __future__ import annotations

import argparse
import json
import re
from html import unescape
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

from snapshots import CACHE, END, ROOT, STUDY, blob

DATA = CACHE / "policy"
MOVES = ROOT / "policy_moves.csv"
EVENTS = ROOT / "events" / "policy.csv"
COVERAGE = ROOT / "policy_coverage.csv"
PHASES = CACHE / "policy.csv"
DAY = pd.Timedelta(days=1)
SIX = pd.DateOffset(months=6)
TS = pd.Timestamp
BANKS = {
    "USA": "Fed", "DEU": "Bundesbank", "EMU": "ECB", "JPN": "BoJ",
    "GBR": "BoE", "CAN": "BoC", "AUS": "RBA", "NZL": "RBNZ", "CHE": "SNB",
    "NOR": "Norges", "SWE": "Riksbank", "KOR": "BoK", "IND": "RBI", "IDN": "BI",
    "PHL": "BSP", "THA": "BoT", "MYS": "BNM", "SGP": "MAS", "CHN": "PBoC",
    "TWN": "CBC", "MEX": "Banxico", "BRA": "BCB", "ZAF": "SARB", "CHL": "BCCh",
    "VNM": "SBV",
}
ISO = dict(zip("US DE XM JP GB CA AU NZ CH NO SE KR IN ID PH TH MY SG CN TW MX BR ZA CL VN".split(),
               BANKS, strict=True))
BIS = "https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip"
META = "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.?lastNObservations=1&format=csv"
ECB = "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.{}.LEV?format=csvdata"
FED = "https://www.federalreserve.gov/monetarypolicy/"
RBA = "https://www.rba.gov.au/statistics/cash-rate/"
RAW = "https://raw.githubusercontent.com/"
IRD = RAW + "Interest-Rate-Decision/central-bank-interest-rates/de549a3c5aaaf9f5611b1cd0d31aa8a09550f68a/data/decisions.csv"
WY = RAW + "henryrweiland/Central-Bank-Meeting-Dates/944e8194ca42e0a3026c7fafffef737976799d22/individual_central_banks/"
EA = RAW + "marekjarocinski/jkshocks_update_ecb/f7ffc821b0ade71dd38539e4044e25368dfb4dc1/shocks_ecb_mpd_me_d.csv"
WYCODES = dict(TWN="cbrc", ZAF="sarb", MEX="banxico", CHL="cbc", NZL="rbnz", CAN="boc",
               KOR="bok", THA="bot", IND="rbi", EMU="ecb")
G10 = dict(GBR="boe", JPN="boj", CAN="boc", AUS="rba", NZL="rbnz", CHE="snb",
           NOR="norges", SWE="riksbank", EMU="ecb")
LINKS = {
    "bis_bulk": BIS, "bis_date": META, "ecb": ECB.format("DFR"), "rba": RBA,
    "MRR_FR": ECB.format("MRR_FR"), "MRR_MBR": ECB.format("MRR_MBR"),
    "fed_older": FED + "openmarket_archive.htm", "fed_latest": FED + "openmarket.htm",
    "decisions.csv": IRD, "shocks_ecb_mpd_me_d.csv": EA,
}
for bank in WYCODES.values():
    filename = bank + "_meeting_dates.csv"
    LINKS[filename] = WY + filename


def download():
    import requests
    DATA.mkdir(exist_ok=True, parents=True)
    for key, url in LINKS.items():
        path = DATA / key
        if path.exists():
            continue
        response = requests.get(url, timeout=90)
        response.raise_for_status()
        path.write_bytes(response.content)


def indexed(name, article=0):
    """Public tables and dated notices read as indexed text, never a vendor feed."""
    text = (DATA / name).read_text().split("\n---\n\nTitle:")[article]
    url = re.search(r"(?m)^URL: (\S+)", text)[1]
    return text, url


def notice(name, article=0):
    text, url = indexed(name, article)
    return TS(re.search(r"Published: (\d{4}-\d\d-\d\d)", text)[1]), url


def bis():
    # C04 event_policy.py, columns normalized before reading the explanatory notes.
    use = {"FREQ", "REF_AREA", "TIME_PERIOD", "OBS_VALUE"}
    frame = pd.read_csv(DATA / "bis_bulk", compression="zip", dtype=str,
                        usecols=lambda s: s.partition(":")[0] in use)
    frame.columns = [s.partition(":")[0] for s in frame]
    frame = frame[frame.FREQ.str.startswith("D:")].copy()
    frame["code"] = frame.REF_AREA.str.partition(":")[0]
    frame["date"] = pd.to_datetime(frame.TIME_PERIOD)
    frame["rate"] = pd.to_numeric(frame.OBS_VALUE, errors="raise")
    meta = pd.read_csv(DATA / "bis_date", dtype=str).set_index("REF_AREA")
    series = {}
    for code, group in frame[frame.code.isin(ISO)].groupby("code"):
        series[code] = group.set_index("date").rate.dropna().sort_index().loc[:END]
        assert series[code].index.is_unique
    return series, meta


def local(name):
    pairs = json.loads(blob("countries-data", "hist/" + name + ".json"))["policy_rate"]["p"]
    return pd.Series({TS(d): float(v) for d, v in pairs}).sort_index().loc[:END]


def signed(values):
    """The first observed setting establishes a baseline. No change across a break."""
    assert values.index.is_unique and values.index.is_monotonic_increasing
    assert np.isfinite(values).all()
    s = np.sign(values.diff().round(7)).dropna()
    return s[s.ne(0)].astype(int)


def add_segment(rows, country, first, last, actions, segment=1, ref=BIS, clock="effective"):
    assert first <= last <= END
    rows.extend(dict(economy=country, segment=segment, date=t, move=0, effective=pd.NaT,
                     clock=tag, source=ref, published=t, eligible=1)
                for tag, t in (("open", first), ("close", last)))
    for t, side in actions.items():
        assert first <= t <= last and side in (-1, 1)
        rows.append(dict(economy=country, segment=segment, date=t, move=int(side), effective=t,
                         clock=clock, source=ref, published=t, eligible=1))


def match(row, t, ref, clock="announcement", *, exact=True):
    """Replace implementation date only with dated source evidence."""
    if exact:
        row["published"] = t
    if row["source"] != ref:
        row["basis"] = row["source"]
    row.update(date=t, source=ref, clock=clock)


def action(rows, country, t=None):
    return [r for r in rows if r["economy"] == country and r["move"] and
            (t is None or r["effective"] == t)]


def united_states(rows, fetch=False):
    # Meeting-by-meeting sign of DTARG, *not* a difference of ex post monthly averages.
    # Preserve the publication boundary for inferred pre-announcement intentions.
    text, rr = indexed("rrtx2")
    table = re.findall(r"\| (\d+/\d+/\d\d) \| [\d.]+ \| ([-.\d]+) ", text)
    dates = pd.to_datetime([s for s, _ in table], format="%m/%d/%y")
    delta = pd.Series([float(x) for _, x in table], index=dates).sort_index()
    assert delta.index.is_unique and delta.index.to_series().diff().dt.days.max() < 100
    rr_published = TS(re.search(r"Review, (\w+ \d{4}),", indexed("rrtx")[0])[1]) + pd.offsets.MonthEnd(0)
    # The St Louis Fed's retired daily target starts before the BIS target.
    page, fred = indexed("dfedtar")
    fred_updated = TS(re.search(r"Last Updated \| (\d{4}-\d\d-\d\d)", page)[1])
    daily = pd.Series({TS(d): float(v) for d, v in re.findall(
        r"(\d{4}-\d\d-\d\d) \| ([\d.]+)", page + indexed("dfedtar2")[0])}).sort_index()
    assert daily.index.to_series().diff().dt.days.max() == 1
    bstart = daily.index.min()
    pre = delta.loc[:bstart-DAY]
    actions = np.sign(pre[pre.ne(0)]).astype(int)
    first_public, _ = notice("firstfed")
    # Reuse C04 backdrop._fed point then upper-bound directions.
    board = {}
    for key in ("fed_older", "fed_latest"):
        doc = (DATA / key).read_text(encoding="utf-8-sig")
        for year, table in re.findall(r"<h4>\s*(\d{4})\s*</h4>.*?<tbody>(.*?)</tbody>", doc, re.S):
            for row in re.findall(r"<tr.*?>(.*?)</tr>", table, re.S):
                when, inc, dec, _ = (unescape(re.sub("<[^>]*>", "", v)).strip()
                                     for v in re.findall(r"<td.*?>(.*?)</td>", row, re.S))
                t = TS(year + " " + re.match(r"\w+ \d+", when)[0])
                sign = int(np.sign(int((re.findall(r"\d+", inc) or ["0"])[0]) -
                                   int((re.findall(r"\d+", dec) or ["0"])[0])))
                assert t not in board and sign != 0
                if t <= END:
                    board[t] = sign, LINKS[key]
    assert daily.index.max() >= min(board)
    old = signed(daily.loc[:min(board)-DAY])
    moves = {**actions.to_dict(), **old.to_dict(), **{t: v[0] for t, v in board.items()}}
    add_segment(rows, "USA", pre.index.min(), END, moves, ref=LINKS["fed_latest"])
    fomc = pd.read_csv(CACHE / "c01_macro" / "fed.csv", parse_dates=["release", "effective_date"])
    early = {}
    for year in range(first_public.year, fomc.release.min().year):
        file = DATA / f"fomc-{year}"
        if fetch and not file.exists():
            import requests
            resp = requests.get(FED + f"fomchistorical{year}.htm", timeout=30)
            resp.raise_for_status()
            file.write_bytes(resp.content)
        for link in re.findall(r'<a href="([^"]+)">Statement</a>', file.read_text()):
            d = pd.to_datetime(re.search(r"(\d{8})", link)[1], format="%Y%m%d")
            early[d] = "https://www.federalreserve.gov" + link
    released = fomc[fomc.value.ne(0)].set_index("effective_date")
    assert {t for t in board if t >= fomc.release.min()} == set(released.index)
    for row in action(rows, "USA"):
        t = row["date"]
        if t < first_public:
            row.update(clock="retrospective", published=rr_published if t < bstart else fred_updated,
                       source=rr if t < bstart else board[t][1] if t in board else fred, eligible=0)
            if t < bstart:
                row.update(effective=pd.NaT)
        elif t in released.index:
            row["source"] = board[t][1]
            assert np.sign(released.at[t, "value"]) == row["move"]
            match(row, released.at[t, "release"], released.at[t, "statement_url"])
        else:
            row["source"] = board[t][1]
            match(row, t, early[t])


def euro_area(rows):
    # MRO (fixed or minimum bid), then the deposit facility at the first negative DFR.
    # Compute changes separately so switching the instrument cannot create an event.
    def read(key):
        d = pd.read_csv(DATA / key, parse_dates=["TIME_PERIOD"])
        assert d.KEY.nunique() == 1
        return d.set_index("TIME_PERIOD").OBS_VALUE.sort_index().dropna().loc[:END]

    dfr, fixed, auction = map(read, ("ecb", "MRR_FR", "MRR_MBR"))
    mro = fixed.combine_first(auction)
    floor = dfr.index[dfr.lt(0)][0]
    assert signed(mro).at[floor] == signed(dfr).at[floor]
    sides = pd.concat([signed(mro).loc[:floor-DAY], signed(dfr).loc[floor:]])
    add_segment(rows, "EMU", mro.index.min(), dfr.index.max(), sides, ref=LINKS["ecb"])
    for row in action(rows, "EMU"):
        t = row["date"]
        if t < floor:
            row["source"] = LINKS["MRR_MBR" if t in auction.index else "MRR_FR"]


def bundesbank(rows, rates):
    # Keep one administered instrument. The BIS series turns into an auction repo
    # rate. Read the discount column of the Bundesbank's dated transition table.
    text, url = indexed("bb")
    lines = text.split("Transition\xa0Act\xa05 6 7", 1)[1].strip().split("* Special")[0].splitlines()
    pattern = r"(?:(\d{4}) )?([A-Z][a-z]{2,3}) (\d{1,2}) (\d{1,2}(?: [¼½¾])?)(?![\d.])"
    # Row offsets and column numbers in the three historical panels, before the
    # transition-act basic rate panel begins. A year may be printed only once.
    left = [0,2,3,5,7,8,10,11,13,15,17,18,19,21,22,24,25,27,28,29,31,32,34,35,
            37,38,40,42,43,44,45,46,48,49,50,51,52]
    mid = {0:1, 1:0, 2:1, 3:1, 5:1, 6:0, 7:1, 9:0, 10:1, 11:1, 12:0, 14:0, 15:1, 16:0,
           17:1, 19:1, 20:0, 21:1, 22:1, 23:0, 24:1, 25:1, 27:1, 28:1, 29:1, 30:0, 31:1,
           32:1, 34:1, 35:1, 37:1, 38:1, 39:0, 40:1, 41:0, 43:1, 44:1, 45:1, 47:0, 48:1, 49:1,
           51:1, 52:1, 53:0, 54:0, 55:0, 56:0}
    right = [0,1,3,5,6,8,10,11,12,14,15,16,17,19,20,21,22,24,26,27,28,30,31,33,34,35,
             36,37,38,39,41,42,43,45,46,47,49]
    data = {}
    for panel in (dict.fromkeys(left, 0), mid, dict.fromkeys(right, -1)):
        year = None
        for idx, column in panel.items():
            y, mon, d, value = re.findall(pattern, lines[idx])[column]
            year = y or year
            t = TS(f"{year} {mon} {d}")
            a, _, b = value.partition(" ")
            assert not data or t > max(data)
            data[t] = int(a) + {"":0, "¼":.25, "½":.5, "¾":.75}[b]
    add_segment(rows, "DEU", min(data), rates["DE"].index.max(), signed(pd.Series(data)), ref=url)


def australia(rows, fetch=False):
    # C04 event_policy._australia avoids transitory BIS observations.
    text = (DATA / "rba").read_text().split('id="datatable"', 1)[1].split("</table>")[0]
    settings, statements, moves = {}, {}, {}
    if fetch:
        import requests
        session = requests.Session()
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", text, re.S | re.I):
        cells = [unescape(re.sub("<[^>]*>", "", c)).strip()
                 for c in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.S | re.I)]
        if len(cells) < 3 or not re.fullmatch(r"\d{1,2} [A-Za-z]+ \d{4}", cells[0]):
            continue
        day = TS(cells[0])
        assert day not in settings
        settings[day] = np.mean([float(x) for x in cells[2].replace("−", "-").split(" to ")])
        delta = np.mean([float(x) for x in cells[1].replace("−", "-").split(" to ")])
        if not delta:
            continue
        moves[day] = int(np.sign(delta))
        link = re.search(r'href="(/media-releases/[^"]+\.html)"', row)
        if not link:
            continue
        path = DATA / Path(link[1]).name
        url = "https://www.rba.gov.au" + link[1]
        if fetch and not path.exists():
            response = session.get(url, timeout=30)
            response.raise_for_status()
            path.write_bytes(response.content)
        if path.exists():
            stamp = re.search(r'name="dc.date" content="(\d{4}-\d\d-\d\d)"', path.read_text())
            if stamp:
                statements[day] = TS(stamp[1]), url
    full = pd.Series(settings).sort_index().loc[:END]
    assert signed(full).to_dict() == {k: v for k, v in moves.items() if full.index.min() < k <= END}
    latest = local("australia")
    assert latest.iloc[-1] == full.iloc[-1]
    add_segment(rows, "AUS", full.index.min(), max(full.index.max(), latest.index.max()),
                {k: v for k, v in moves.items() if k <= END}, ref=RBA)
    for row in action(rows, "AUS"):
        t = row["date"]
        if t in statements:
            assert 0 <= (t - statements[t][0]).days <= 4
            match(row, *statements[t])


def brazil(rows, meta):
    text, url = indexed("bcb")
    # Explicit announcement to start-of-validity match, including governor actions.
    pat = r"\| (\d+/\d+/\d{4}) \| [^|]+ \| (\d+/\d+/\d{4}) [^|]+\| ([\d.]+) \|"
    table = {TS(eff): (TS(d), float(rate)) for d, eff, rate in re.findall(pat, text)}
    start = TS(re.search(r"From (\d+ \w+ \d+)", meta.COMPILATION.BR)[1])
    v = pd.Series({t: rate for t, (_, rate) in table.items()}).sort_index().loc[start:END]
    assert v.index.min() == start and v.index.to_series().diff().dt.days.max() < 75
    latest = local("brazil")
    assert latest.iloc[-1] == v.iloc[-1] and latest.index.max() >= v.index.max()
    add_segment(rows, "BRA", v.index.min(), latest.index.max(), signed(v), ref=url)
    for row in action(rows, "BRA"):
        match(row, table[row["effective"]][0], url)


def sterling(rows, rates):
    # The dated historical table and BIS agree on all overlapping change dates.
    text, url = indexed("boebank")
    pat = r"\| (\d+ [A-Z][a-z]+ \d\d) \| ([\d.]+) \|"
    archive = pd.Series({pd.to_datetime(t, format="%d %b %y"): float(v)
                         for t, v in re.findall(pat, text)}).sort_index().loc[:END]
    full = rates["GB"]
    changes = signed(full)
    assert changes.loc[archive.index.min():].index.equals(archive.index)
    assert np.allclose(full.loc[archive.index], archive, atol=0.005)
    assert signed(full.loc[archive.index]).to_dict() == signed(archive).to_dict()
    latest = local("united_kingdom")
    assert latest.iloc[-1] == full.iloc[-1]
    add_segment(rows, "GBR", full.index.min(), latest.index.max(), changes)
    for row in action(rows, "GBR"):
        if row["date"] in archive.index:
            row["source"] = url


def norway(rows, rates):
    text, url = indexed("nor1")
    # Norges Bank's announcement table already identifies the instrument used
    # each year. BIS can show several daily adjustments for a single decision.
    pairs = re.findall(r"\| (\d{4}-\d\d-\d\d) \| ([\d.]+) \|", text)
    x = pd.Series({TS(t): float(rate) for t, rate in pairs}).sort_index().loc[:END]
    assert x.iloc[-1] == rates["NO"].iloc[-1]
    add_segment(rows, "NOR", x.index.min(), rates["NO"].index.max(), signed(x),
                ref=url, clock="announcement")
    for row in action(rows, "NOR"):
        row["effective"] = pd.NaT


def korea(rows, rates):
    text, url = indexed("kr1")
    pat = r"\| (\d{4}) \| (\d+)월 (\d+)일 \| ([\d.]+) \|"
    dates = {TS(f"{y}-{m}-{d}"): float(v) for y, m, d, v in re.findall(pat, text)}
    full = rates["KR"]
    # One anomalous website row contradicts BIS and both adjacent statements.
    exceptions = [d for d, v in dates.items() if d in full.index and full.at[d] != v]
    assert len(exceptions) == 1
    bad = exceptions[0]
    assert notice("kr18")[0] < bad < notice("kr18", 1)[0]
    assert "leave the Base Rate unchanged" in indexed("kr18")[0]
    assert "raise the Base Rate" in indexed("kr18", 1)[0]
    del dates[bad]
    clean = signed(pd.Series(dates).sort_index().loc[:END])
    assert clean.to_dict() == signed(full).to_dict()
    add_segment(rows, "KOR", full.index.min(), full.index.max(), clean, ref=url)
    for row in action(rows, "KOR", notice("kr18", 1)[0]):
        match(row, *notice("kr18", 1))


def japan(rows, rates, meta):
    x = rates["JP"]
    gaps = x.index[x.index.to_series().diff().dt.days.gt(14)]
    assert len(gaps) == 3 and gaps[0] == notice("jp2000")[0]
    stop = notice("jp2001s")[0]
    zstart = notice("jp1999")[0]
    assert x.index[x.index.get_loc(gaps[0])-1] + DAY == zstart
    assert "ease further" in indexed("jp1999")[0] and "zero interest rate" in indexed("jp2000")[0]
    segment1 = x.loc[:stop-DAY]
    changes = signed(segment1).to_dict()
    assert not {zstart, gaps[0]}.intersection(changes)
    # Explicit move to a rate as low as possible, then exit from ZIRP.
    changes.update({zstart: -1, gaps[0]: 1})
    add_segment(rows, "JPN", segment1.index.min(), segment1.index.max(), changes)
    qqe = TS(re.search(r"(\w+ \d+, \d{4})\nBank of Japan", indexed("jp2013")[0])[1])
    segment2 = x.loc[gaps[1]:qqe-DAY]
    assert segment1.index.max()+DAY == stop and segment2.index.max()+DAY == qqe
    add_segment(rows, "JPN", gaps[1], segment2.index.max(), signed(segment2), 2)
    text, ref = indexed("jp1")
    adoption = TS(re.search(r"(\w+ \d+, \d{4})\nBank of Japan", text)[1])
    effective = TS(re.search(r"commences from (\w+\s*\d+, \d{4})", text)[1])
    assert adoption < effective < gaps[2] and "introduce" in text and "negative interest rate" in text
    segment3 = x.loc[gaps[2]:]
    add_segment(rows, "JPN", adoption, segment3.index.max(), {effective: -1, **signed(segment3)}, 3)
    introduction, = action(rows, "JPN", effective)
    introduction["source"] = ref
    match(introduction, adoption, ref)
    # As in C04, use the BOJ decision links supplied by the BIS metadata.
    links = re.findall(r"https://www.boj.or.jp/en/mopo/mpmdeci/mpr_\d{4}/(?:k|mpr)\d{6}[a-z]*\.(?:pdf|htm)",
                       meta.SUPP_INFO_BREAKS.JP)
    meetings = {pd.to_datetime(re.search(r"(\d{6})[a-z]*\.", u)[1], format="%y%m%d"): u for u in links}
    for row in action(rows, "JPN"):
        t = row["effective"]
        if t < min(meetings) or t == effective:
            continue
        date, = [d for d in meetings if 0 <= (t-d).days <= 7]
        if date in (zstart, gaps[0]):
            row["source"] = meetings[date]
        match(row, date, meetings[date])


def china(rows, rates, meta):
    x = rates["CN"]
    # Introduction of the reformed LPR is a change in instrument.
    boundary = TS(re.search(r"From (\d+ \w+ \d+)", meta.COMPILATION.CN)[1])
    assert boundary in signed(x)
    v = signed(x).drop(boundary)
    # A BIS feed gap spans two dated, unchanged LPR publications.
    t, = x.index[x.index.to_series().diff().dt.days.gt(14)]
    assert notice("cngap", 1)[0] < t < notice("cngap")[0]
    for i in (0, 1):
        text = re.sub(r"\s+", "", indexed("cngap", i)[0])
        level = float(re.search(r"1年期LPR为([\d.]+)%", text)[1])
        assert x.loc[t] == x.iloc[x.index.get_loc(t)-1] == level
    add_segment(rows, "CHN", x.index.min(), x.index.max(), v)
    weekend = {d for d in v.index if d >= boundary and d.dayofweek >= 5}
    for i in (0, 1):
        day, url = notice("cn0", i)
        reported, = [t for t in weekend if 0 < (day-t).days <= 2]
        weekend.remove(reported)
        row, = action(rows, "CHN", reported)
        match(row, day, url)
        row["effective"] = day
    assert not weekend


def singapore(rows):
    text, ref = indexed("mas")
    pat = r"\| (\d+ \w+ \d+)\*? \| ([^|]+) \| [^|]+ \| ([^|]+) \|"
    table = re.findall(pat, text)
    assert len(table) == len(re.findall(r"(?m)^\| \d+ ", text))
    changes, observed = {}, []
    for date, slope, centre in table:
        t = TS(date)
        if t > END:
            continue
        observed.append(t)
        signs = set()
        if slope != "-":
            assert slope.startswith(("Increase", "Reduce", "Set at 0%"))
            signs.add(1 if slope.startswith("Increase") else -1)
        if centre != "-":
            assert centre.startswith(("Re-centre upwards", "Re-centre downwards"))
            signs.add(1 if "upwards" in centre else -1)
        assert len(signs) <= 1
        if signs:
            changes[t] = signs.pop()
    add_segment(rows, "SGP", min(observed), max(observed), changes, ref=ref, clock="announcement")
    for row in action(rows, "SGP"):
        row["effective"] = pd.NaT


def taiwan(rows):
    table, refs = {}, {}
    for key in ("cbc", "cbc2", "cbc3"):
        text, url = indexed(key)
        for d, rate in re.findall(r"\| (\d{4}/\d+/\d+) \| ([\d.]+) \|", text):
            t = TS(d)
            assert t not in table
            table[t], refs[t] = float(rate), url
    # The board release and the dated spreadsheet agree. Page two transposes
    # the day in this one row.
    corrected, release = notice("cbcf")
    old, = [t for t in table if t.to_period("M") == corrected.to_period("M")]
    assert old != corrected and "decided to raise" in indexed("cbcf")[0]
    table[corrected], refs[corrected] = table.pop(old), release
    x = pd.Series(table).sort_index().loc[:END]
    archive = {TS(t): float(v) for t, v in re.findall(
        r"(?m)^(\d{4}/\d+/\d+) ([\d.]+) ", indexed("cbc0", 2)[0])}
    assert corrected in archive and all(x.at[t] == v for t, v in archive.items())
    assert np.allclose(x.loc[local("taiwan").index], local("taiwan"))
    last = notice("tw2")[0]
    assert last > x.index.max()
    # The CBC's older chronology prints actions and their magnitudes. Read only
    # the discount rate and require overlap with the setting table before joining.
    text, chronology = indexed("twarch")
    text += indexed("twarch2")[0]
    early, checks = {}, {}
    start = None
    for line in text.splitlines():
        stamp = re.match(r"\| (?:(\d{4}) )?\| ([A-Z][a-z]+)\.? (\d+) \|", line)
        if stamp:
            if stamp[1]:
                year = int(stamp[1])
            day = TS(f"{year} {stamp[2]} {stamp[3]}")
            if start is None:
                start = day
        if "discount rate" not in line:
            continue
        desc = re.search(r"The Bank (lowered|raised) the discount rate.+?by ([\d.]+) basis points", line)
        assert desc and day not in early
        side = 1 if desc[1] == "raised" else -1
        early[day] = side
        result = re.search(r"to ([\d.]+)(?: percent| \|)", line)
        if result:
            checks[day] = float(result[1])
        if day in x.index:
            assert result and x.at[day] == float(result[1])
        if len(early) > 1:
            level += side * float(desc[2])/100
            if result:
                assert np.isclose(level, float(result[1]))
        else:
            level = checks[day]
    assert x.index.min() in early
    assert {t: v for t, v in early.items() if t > x.index.min()} == signed(x).loc[:max(early)].to_dict()
    changes = {**early, **signed(x).to_dict()}
    add_segment(rows, "TWN", start, last, changes, ref=chronology)
    for row in action(rows, "TWN"):
        row["source"] = refs.get(row["date"], chronology)
    match(action(rows, "TWN", corrected)[0], corrected, release)
    for i in (0, 2):
        t, url = notice("tw1", i)
        match(action(rows, "TWN", t+DAY)[0], t, url)


def vietnam(rows):
    text, ref = indexed("vnm")
    pat = r"\| (\d+/\d+/\d+) \| ([\d.]+)% \|"
    x = pd.Series({pd.to_datetime(t, format="%m/%d/%Y"): float(v)
                   for t, v in re.findall(pat, text)}).sort_index().loc[:END]
    early, govt = indexed("vnm0")
    pat = r"([\d.,]+)%(?:/năm)?\s+[^\n]+\s+(\d+/\d+/\d{4})\s"
    y = pd.Series({pd.to_datetime(t, format="%d/%m/%Y"): float(v.replace(",", "."))
                   for v, t in re.findall(pat, early)}).sort_index()
    assert y.index.min() == x.index.min() and signed(y).to_dict() == signed(x.loc[:y.index.max()]).to_dict()
    central, sbv = indexed("vnm3")
    value, day = re.search(r"Refinancing rate \| ([\d.]+)% \| [^|]+ \| ([\d-]+)", central).groups()
    last = pd.to_datetime(day, format="%m-%d-%Y")
    assert x.index.max() == last and x.iloc[-1] == float(value)
    quarter, _ = indexed("vn4")
    assert TS(re.search(r"Unchanged since (\d+ \w+ \d+)", quarter)[1]) == last
    period_end = pd.offsets.QuarterEnd().rollback(TS(re.search(r"Issue date: (\d+ \w+ \d+)", quarter)[1]))
    add_segment(rows, "VNM", x.index.min(), period_end, signed(x), ref=ref)
    for row in action(rows, "VNM"):
        if row["date"] in y.index:
            row["source"] = govt
        if row["date"] == last:
            row["source"] = sbv



def malaysia(rows, rates):
    text, ref = indexed("bnm2")
    opr = pd.Series({TS(t): float(v) for t, v in re.findall(
        r"(?m)^(\d{4}-\d\d-\d\d),([\d.]+),", text)}).sort_index().loc[:END]
    x = rates["MY"].loc[opr.index.min():]
    assert signed(opr).to_dict() == signed(x).to_dict()
    add_segment(rows, "MYS", opr.index.min(), x.index.max(), signed(opr), ref=ref, clock="announcement")


def disputed_obs(code, moves):
    """Remove two short-lived feed reversals contradicted by official reports."""
    if code == "ID":
        text = indexed("id2014")[0]
        first = TS(re.search(r"Pada (\d+ \w+ \d+), Bank Indonesia menaikkan BI Rate", text)[1])
        next_text = indexed("id2014", 2)[0]
        assert "kept the BI Rate unchanged" in next_text
        until = TS(re.search(r"In (\w+ \d{4}), BI normalized", next_text)[1])
        span = moves.loc[first:until]
        assert span.tolist() == [1, -1, 1]
        return moves.drop(span.index[1:])
    if code == "TH":
        text = indexed("th2020")[0]
        end = TS(re.search(r"At the meeting on (\w+ \d+, \d{4}), .*? to cut", text)[1])
        begin = TS(re.search(r"effective on (\w+ \d+, \d{4})", indexed("th2020", 1)[0])[1])
        span = moves.loc[begin:end]
        assert span.tolist() == [-1, -1, 1, -1]
        assert span.index[2] == span.index[1] + DAY
        return moves.drop(span.index[1:3])
    return moves


def bis_controls(rows, rates, meta):
    # Use official instrument starts. Exclude floating auctions, funding rates
    # and interbank placeholders that change even without a policy decision.
    starts = {k: TS(re.search(r"From (\d+ \w+ \d+)", meta.COMPILATION[k])[1])
              for k in ("MX", "NZ", "SE")}
    # BIS starts RBI repo during the variable-price auction regime.
    starts["IN"] = TS(re.search(r"fixed rate' mode from (\w+ \d+, \d{4})", indexed("in2001", 1)[0])[1])
    band = re.search(r"In (\w+ \d+) the target for the overnight rate was defined as the midpoint",
                     meta.SUPP_INFO_BREAKS.CA, re.I)[1]
    starts["CA"] = pd.to_datetime(band, format="%b %Y") + pd.offsets.MonthBegin(1)
    starts["CL"] = TS(re.search(r"as from (\d+ \w+ \d+)", meta.SUPP_INFO_BREAKS.CL)[1])
    starts["ZA"] = TS(re.search(r"effect from (\d+ \w+ \d+)", indexed("za1")[0])[1])
    starts["PH"] = TS(re.search(r"January \d+", indexed("phstart")[0])[0])
    for k in ("TH", "CH", "ID"):
        starts[k] = rates[k].index.min()
    historical = {
        "SE": TS(re.search(r"from (\d+ \w+ \d+) to [^:]+: marginal", meta.COMPILATION.SE)[1]),
        "ZA": TS(re.search(r"on (\d+ \w+ \d+)", indexed("sarb_start")[0])[1]),
    }
    for k, finish in historical.items():
        x = rates[k].loc[:finish-DAY]
        add_segment(rows, ISO[k], x.index.min(), x.index.max(), signed(x))
    rrp = TS(re.search(r"on (\d+ \w+ \d+) to remove the tiering", indexed("ph1")[0])[1])
    irc = TS(re.search(r"On (\d+ \w+ \d+), the BSP made a formal shift", indexed("bsp", 1)[0])[1])
    midpoint = TS(re.search(r"From (\d+ \w+ \d+) to [^;]+mid-point", meta.COMPILATION.CH)[1])
    technical = {"ID": [TS(re.search(r"From (\d+ \w+ \d+)", meta.COMPILATION.ID)[1])],
                 "PH": [rrp + DAY, irc], "CH": [rates["CH"].loc[midpoint:].index.min()]}
    late = {"NZ": ("rbnz0", "agreed to increase the Official Cash Rate"),
            "ID": ("bi0", "BI-Rate Raised"), "CL": ("cl0", "acordó subir la tasa de interés")}
    for k, start in starts.items():
        country = ISO[k]
        x = rates[k].loc[start:]
        assert x.index.to_series().diff().dt.days.max() <= (15 if k == "TH" else 14)
        if k == "TH":
            gap, = x.index[x.index.to_series().diff().dt.days.gt(14)]
            text = indexed("thgap")[0]
            hold = TS(re.search(r"meeting on (\d+ \w+ \d+)", text)[1])
            assert gap-15*DAY < hold < gap and "maintain the policy rate" in text
            assert x.at[gap] == x.at[gap-15*DAY]
        moves = disputed_obs(k, signed(x).drop(technical.get(k, [])))
        last = x.index.max()
        if k in ("CA", "IN"):
            tail = local("canada" if k == "CA" else "india").loc[last:]
            assert tail.iloc[0] == x.iloc[-1] and tail.index.min() == last
            extra, = signed(tail).items()
            moves.at[extra[0]] = extra[1]
            last = tail.index.max()
        if k in late:
            key, phrase = late[k]
            day, url = notice(key)
            assert phrase in indexed(key)[0] and last < day <= END
            moves.at[day] = 1
            last = day
        if k == "SE":
            latest = pd.to_datetime(re.search(r"- (\d+/\d+/\d+) Monetary Policy Decision",
                                               indexed("se0")[0])[1], format="%d/%m/%Y")
            decisions = pd.read_csv(DATA / "decisions.csv", parse_dates=["date"])
            observations = decisions[(decisions.bank == "riksbank") & (decisions.date == latest)]
            assert observations.change_bp.item() == 0 and observations.rate.item() == x.iloc[-1]
            last = latest
        add_segment(rows, country, x.index.min(), last, moves, 2 if k in historical else 1)
        if k in late:
            row, = action(rows, country, day)
            row["source"] = url
            match(row, day, url)
            row["effective"] = pd.NaT
        elif k == "IN":
            day, url = notice("rbi_latest")
            assert "voted to increase the policy repo rate" in indexed("rbi_latest")[0]
            assert extra == (day, 1)
            match(action(rows, country, day)[0], day, url)


def official(rows):
    # Verify direction as well as proximity for each dated short archive.
    def align(code, dates, ref, tolerance=1):
        for d, sign in dates.items():
            targets = [r for r in action(rows, code) if r["clock"] == "effective"
                       and 0 <= (r["date"]-d).days <= tolerance and r["move"] == sign]
            if targets:
                row, = targets
                match(row, d, ref)

    day, url = notice("ecb911")
    assert "will be reduced" in indexed("ecb911")[0]
    align("EMU", {day: -1}, url)
    text, url = indexed("boc0")
    dates = {TS(t): int(np.sign(float(step))) for t, step in re.findall(
        r"\| (\w+ \d+, \d+) \| [\d.]+ \| ([-+][\d.]+) \|", text)}
    align("CAN", dates, url)
    text, url = indexed("bsp1")
    dates = {TS(t): 1 if v == "raise" else -1 for t, v in re.findall(
        r"\| (\d{4}-\d\d-\d\d) \| [^|]+ decided to (raise|reduce)", text)}
    align("PHL", dates, url)
    text, url = indexed("phstart")
    align("PHL", {TS(d): -1 for d in re.findall(
        r"(\d+ \w+ \d+)\s+The Monetary Board (?:decided to reduce|opted to lower)", text)}, url)
    text, url = indexed("mxdec1")
    dates = {pd.to_datetime(t, format="%m/%d/%y"): 1 if step == "increased" else -1
             for t, step in re.findall(r"\| (\d+/\d+/\d\d) \| [^|]+ is (increased|decreased)", text)}
    align("MEX", dates, url, 4)
    text, url = indexed("id1")
    table = pd.Series({TS(t): float(v) for t, v in re.findall(
        r"\| \d+ \| (\d+ \w+ \d+) \| ([\d.]+) %", text)}).sort_index()
    align("IDN", signed(table).to_dict(), url)
    for key, i in (("in2025", 0), ("in2025", 2), ("in2025", 3), ("indec", 0), ("in2026", 2)):
        day, url = notice(key, i)
        verb = re.search(r"(reduce|increase) the policy repo rate", indexed(key, i)[0])[1]
        align("IND", {day: 1 if verb == "increase" else -1}, url)
    for key in ("phaug", "phoct"):
        text, url = indexed(key)
        t = TS(re.search(r"HELD ON (\d+ [A-Z]+ \d{4})", text)[1])
        assert "reduce" in text.lower()
        align("PHL", {t: -1}, url)
    for key, article in (("bspfull", 0), ("bsp24", 1)):
        text, url = indexed(key, article)
        pat = (r"\| (\d+ \w+ \d+) \| [\d.]+ \| [\d.]+ \| [\d.]+ \| .*?"
               r"decided to (?:take-off cycle action to )?(raise|increase|cut|reduce)")
        dates = {TS(t): 1 if verb in ("raise", "increase") else -1
                 for t, verb in re.findall(pat, text)}
        align("PHL", dates, url)
    for name, articles in (("sar24", [0, 1]), ("sar25", [1, 4, 5]),
                           ("za0", [0]), ("sar26", [0, 1])):
        for i in articles:
            text, url = indexed(name, i)
            t = TS(re.search(r"(?m)^(?:## )?(\d+ \w+ \d{4})\s*$", text)[1])
            verb = re.search(r"decided to (raise|increase|reduce) the policy rate", text)[1]
            align("ZAF", {t: -1 if verb == "reduce" else 1}, url, 3)
    months = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
    for i in (0, 1, 2, 4, 5):
        text, url = indexed("cldec", i)
        day, month, year = re.search(r"(\d+) de (\w+) de (\d{4})", text).groups()
        t = TS(year=int(year), month=months.index(month)+1, day=int(day))
        assert "acordó reducir" in text
        align("CHL", {t: -1}, url)
    for name, article, side in (("twd0", 2, -1), ("twd0", 3, 1), ("tw22a", 0, 1),
                                ("tw22b", 0, 1), ("tw22c", 0, 1)):
        t, url = notice(name, article)
        assert "discount rate" in indexed(name, article)[0].lower()
        align("TWN", {t: side}, url)
    t, url = notice("kr2020", 2)
    assert "Base Rate cut" in indexed("kr2020", 2)[0]
    align("KOR", {t: -1}, url)
    text, url = indexed("id2014")
    align("IDN", {TS(re.search(r"Pada (\d+ \w+ \d+), Bank Indonesia menaikkan BI Rate", text)[1]): 1}, url)
    text, url = indexed("th2020")
    align("THA", {TS(re.search(r"At the meeting on (\w+ \d+, \d{4}), .*? to cut", text)[1]): -1}, url)
    text, url = indexed("th2020", 1)
    align("THA", {TS(re.search(r"Later on (\w+ \d+, \d{4})", text)[1]): -1}, url, 3)
    text, url = indexed("th2013")
    t = TS(re.search(r"policy rate reduction of [^ ]+ percent was on (\w+ \d+, \d+)", text)[1])
    reported, = action(rows, "THA", t-DAY)
    assert reported["move"] == -1
    match(reported, t, url)
    reported["effective"] = t


def align(rows):
    """Prefer actual decisions, then a closely matched meeting, else implementation."""
    official(rows)
    archive = pd.read_csv(DATA / "decisions.csv", parse_dates=["date"])
    archive["instant"] = pd.to_datetime(archive.time_utc, utc=True)
    for country, bank in G10.items():
        sub = archive[archive.bank.eq(bank) & archive.change_bp.ne(0)].copy()
        # Events are in the bank's civil time. A New Zealand decision may be
        # dated the previous day in UTC.
        if country == "NZL":
            sub["date"] = sub.instant.dt.tz_convert("Pacific/Auckland").dt.tz_localize(None).dt.normalize()
        seen = set()
        for row in action(rows, country):
            if row["clock"] != "effective":
                continue
            if country == "SWE":
                radius = 22 if row["date"].month == 1 else 10
            else:
                radius = 8 if country in ("EMU", "JPN") else 4
            age = (row["date"] - sub.date).dt.days
            candidate = sub.loc[age.between(0, radius) & np.sign(sub.change_bp).eq(row["move"]), "date"]
            if len(candidate) == 1:
                assert candidate.item() not in seen
                seen.add(candidate.item())
                match(row, candidate.item(), IRD)
    for country, code in WYCODES.items():
        file = code + "_meeting_dates.csv"
        meetings = pd.read_csv(DATA / file, parse_dates=["date"])
        days = meetings.loc[meetings[code + "_meeting_date_indicator"].eq(1), "date"]
        schedule = {d: LINKS[file] for d in days}
        if country == "EMU":
            # Only the date column enters. No surprises or return series.
            dates = pd.read_csv(DATA / "shocks_ecb_mpd_me_d.csv", usecols=["date"],
                                parse_dates=["date"]).date
            schedule.update(dict.fromkeys(dates, EA))
        max_days = 7 if country == "EMU" else 4 if country in ("MEX", "CHL", "ZAF", "TWN") else 1
        for row in action(rows, country):
            if row["clock"] != "effective":
                continue
            dates = [d for d in schedule if 0 <= (row["date"]-d).days <= max_days]
            if len(dates) == 1:
                d, = dates
                match(row, d, schedule[d], "calendar", exact=False)



def prior_overlap(moves):
    """C04 uses implementation dates. Carry the actual inventory keys forward."""
    anchors = pd.read_csv(BytesIO(blob("astra/c04-analogs", "research/c04/phase4/event_inventory.csv")),
                          parse_dates=["anchor_date"])
    anchors = anchors[(anchors.cohort == "policy") & anchors.event.isin(["first_hike", "first_cut"])]
    keys = {(r.clock, r.anchor_date, r.event) for r in anchors.itertuples()}
    assert len(keys) == len(anchors)
    labels = []
    for r in moves.itertuples():
        event = "first_hike" if r.move == 1 else "first_cut"
        key = BANKS[r.economy], r.effective, event
        labels.append(event if key in keys else "")
        keys.discard(key)
    # Deposit-facility corridor adjustments that do not change MRO.
    assert {k[0] for k in keys} == {"ECB"}
    return labels


def capture(fetch=False):
    if fetch:
        download()
    rates, meta = bis()
    rows = []
    united_states(rows, fetch)
    euro_area(rows)
    bundesbank(rows, rates)
    australia(rows, fetch)
    brazil(rows, meta)
    sterling(rows, rates)
    norway(rows, rates)
    korea(rows, rates)
    japan(rows, rates, meta)
    china(rows, rates, meta)
    singapore(rows)
    taiwan(rows)
    vietnam(rows)
    malaysia(rows, rates)
    bis_controls(rows, rates, meta)
    align(rows)
    pinned = json.loads((ROOT / "revisions.json").read_text())["countries-data"]
    extension = {code: RAW + f"mayank201181/Claudemacrotrades/{pinned}/hist/{name}.json"
                 for code, name in (("CAN", "canada"), ("AUS", "australia"), ("IND", "india"),
                                    ("GBR", "united_kingdom"), ("BRA", "brazil"))}
    for r in rows:
        code = r["economy"]
        if r["move"] and code in ("IND", "CAN") and r["effective"] > rates["IN" if code == "IND" else "CA"].index.max():
            r["basis"] = extension[code]
        if r["clock"] == "close" and code in extension:
            r["basis"] = extension[code]
        if r["clock"] == "open" and r["economy"] == "USA":
            r.update(source=indexed("rrtx2")[1], eligible=0)
        if r["clock"] == "close":
            supplement = {"NZL": "rbnz0", "IDN": "bi0", "CHL": "cl0", "TWN": "tw2",
                          "VNM": "vn4", "SWE": "se0"}.get(r["economy"])
            if supplement:
                r["source"] = indexed(supplement)[1]
    ledger = pd.DataFrame(rows)
    ledger["basis"] = ledger.basis.fillna("")
    ledger["c04"] = prior_overlap(ledger)
    order = ledger.clock.map({"open": -1, "close": 1}).fillna(0)
    return (ledger.assign(_order=order).sort_values(["economy", "segment", "date", "_order"])
            .drop(columns="_order").reset_index(drop=True))


def read_moves(path=MOVES):
    rows = pd.read_csv(path, dtype={"c04": str}, parse_dates=["date", "published", "effective"])
    rows["c04"] = rows.c04.fillna("")
    rows["basis"] = rows.basis.fillna("")
    return rows


def get_events(ledger, start, stop):
    """A spell can have both a first and a last, including on the same day."""
    rows = []
    decisions = list(ledger.itertuples(index=False))
    seq = 0
    seq_start = 0
    for i, r in enumerate(decisions):
        initial = i == 0
        prev = decisions[i-1] if not initial else None
        restart = initial or r.move != prev.move or r.date >= prev.date + SIX
        if restart:
            seq += 1
            seq_start = i
            # Short initial spells are left-censored except a new institution
            # or the explicit introduction of negative reserve remuneration.
            observable = (not initial or r.date >= start + SIX or r.economy == "EMU"
                          or (r.economy == "JPN" and r.segment == 3))
        direction = "hike" if r.move > 0 else "cut"

        def emit(item, position, known, eligible):
            event = position + "_" + direction
            rows.append(dict(economy=item.economy, family="policy", instrument=BANKS[item.economy],
                             event=event, date=item.date, known=known, source=item.source,
                             episode=f"{item.economy}.{item.segment}.{seq:03d}", clock=item.clock,
                             effective=item.effective, c04=int(event == item.c04), eligible=eligible,
                             basis=item.basis))

        if restart and observable:
            emit(r, "first", r.published, r.eligible)
        elif not restart and observable and i == seq_start + 1:
            emit(r, "second", max(prev.published, r.published), min(prev.eligible, r.eligible))
        deadline = r.date + SIX
        if deadline > stop:
            continue
        # A short-lived reversal does not establish a last hike/cut if the
        # original direction resumes before its six-month anniversary.
        intervening = []
        for j in range(i+1, len(decisions)):
            if decisions[j].date >= deadline:
                break
            intervening.append(decisions[j])
        if any(k.move == r.move for k in intervening):
            continue
        known = max([deadline, r.published] + [k.published for k in intervening])
        eligible = min([r.eligible] + [k.eligible for k in intervening])
        emit(r, "last", known, eligible)
        if not restart:
            emit(prev, "penultimate", max(known, prev.published), min(eligible, prev.eligible))
    return rows


def get_phase(ledger, start, stop):
    """State on the dated information clock only. Do not label periods outside coverage."""
    code, segment = ledger.economy.iloc[0], ledger.segment.iloc[0]
    dates = pd.date_range(start, stop)
    known = ledger[ledger.eligible.eq(1)].set_index("published")
    assert known.index.is_unique and known.index.is_monotonic_increasing
    moves = known.move.reindex(dates, fill_value=0)
    moving = moves.ne(0)
    previous = pd.Series(dates.where(moving), index=dates).ffill()
    direction = moves.where(moving).ffill()
    pause = (dates >= previous + SIX) | (previous.isna() & (dates >= start+SIX))
    phase = direction.map({1: "hiking", -1: "cutting"})
    phase.loc[pause] = "pause"
    if code == "USA":
        phase.loc[previous.isna()] = None
    return pd.DataFrame(dict(date=dates, economy=code, instrument=BANKS[code], phase=phase,
                             last_move=previous, move=moves, segment=segment,
                             eligible=phase.notna().astype(int))).reset_index(drop=True)


def build(moves):
    assert set(moves.economy.unique()) == set(BANKS)
    assert moves.source.str.startswith(("https://", "http://")).all()
    assert moves.date.notna().all() and moves.published.between(moves.date, END).all()
    assert (moves.date <= END).all() and moves.move.isin([-1, 0, 1]).all()
    assert (moves.effective.isna() | moves.effective.between(moves.date, END)).all()
    assert not moves[moves.move.ne(0)].duplicated(["date", "economy"]).any()
    assert moves[moves.clock.eq("retrospective")].eligible.eq(0).all()
    calendar = moves[moves.clock.eq("calendar")]
    assert calendar.effective.eq(calendar.published).all()
    assert calendar.basis.str.startswith(("https://", "http://")).all()
    assert moves.loc[moves.move.ne(0) & moves.clock.ne("retrospective"), "eligible"].eq(1).all()
    events, daily = [], []
    for (code, segment), panel in moves.groupby(["economy", "segment"]):
        start = panel.loc[panel.clock.eq("open"), "date"].item()
        stop = panel.loc[panel.clock.eq("close"), "date"].item()
        ledger = panel[panel.move.ne(0)].sort_values("date")
        assert ledger.date.between(start, stop).all()
        assert ledger[ledger.eligible.eq(1)].published.between(start, stop).all()
        events.extend(get_events(ledger, start, stop))
        daily.append(get_phase(ledger, start, stop))
    events = pd.DataFrame(events).sort_values(["economy", "date", "event"]).reset_index(drop=True)
    daily = pd.concat(daily, ignore_index=True)
    assert not daily.duplicated(["economy", "date"]).any()
    assert not events.duplicated(["economy", "event", "date"]).any()
    assert events.known.between(events.date, END).all()
    assert set(events.economy) == set(BANKS) and events.groupby("economy").event.nunique().min() > 0
    prior = events.event.str.startswith(("last", "penultimate"))
    assert (events.loc[prior, "known"] >= events.loc[prior, "date"] + SIX).all()
    assert not (events.eligible.eq(1) & events.clock.eq("retrospective")).any()
    coverage = []
    for code, d in daily.groupby("economy"):
        x = moves[moves.economy.eq(code) & moves.move.ne(0)]
        e = events[events.economy.eq(code)]
        coverage.append(dict(study=STUDY, economy=code, instrument=BANKS[code], start=d.date.min(),
                             end=d.date.max(), age_days=(END-d.date.max()).days,
                             segments=d.segment.nunique(), last_move=d.last_move.iloc[-1],
                             move=int(x.move.iloc[-1]), phase=d.phase.iloc[-1],
                             moves=len(x), events=len(e), unique_dates=e.date.nunique(),
                             eligible_events=e.eligible.sum(), c04_matched=x.c04.ne("").sum(),
                             c04_retained=e.c04.sum(),
                             **{k: x.clock.eq(k).sum() for k in
                                ("announcement", "calendar", "effective", "retrospective")}))
    return events, pd.DataFrame(coverage), daily


def audit_prefixes(moves, events):
    """Re-run every eligible publication date and the eve of each release."""
    count = 0
    for (code, segment), group in moves.groupby(["economy", "segment"]):
        start = group.loc[group.clock.eq("open"), "date"].item()
        changes = group[group.move.ne(0)].sort_values("date")
        # No last can be retroactively invalidated by a meeting that arrived
        # only after the previous action's six-month recognition date.
        for _, same in changes[changes.eligible.eq(1)].groupby("move"):
            due = same.date + SIX
            assert not (same.date.shift(-1).lt(due) & same.published.shift(-1).gt(due)).any()
        prefix = f"{code}.{segment}."
        rows = events[events.episode.str.startswith(prefix) & events.eligible.eq(1)]
        for day in rows.known.unique():
            for lag in (DAY, DAY*0):
                cut = TS(day) - lag
                available = changes[changes.published.le(cut)]
                interim = get_events(available, start, cut)
                observed = {(r["date"], r["event"], r["known"]) for r in interim if r["eligible"]}
                expected = {(r.date, r.event, r.known) for r in rows[rows.known.le(cut)].itertuples()}
                assert observed == expected, (code, cut, observed ^ expected)
                count += 1
    return count


def selftest():
    # Use arbitrary offsets, including a reversal, a six-month boundary and
    # an unconfirmed right edge. These dates are never included in the ledger.
    t = END - pd.DateOffset(years=3)
    times = [t, t+DAY, t+2*DAY, t+3*DAY, t+3*DAY+SIX, END-DAY]
    test = pd.DataFrame(dict(date=times, move=[1, 1, -1, 1, 1, -1], published=times, eligible=1,
                             economy="GBR", segment=1, source="synthetic", clock="effective",
                             effective=times, c04="", basis=""))
    events = get_events(test, t-SIX, END)
    by_day = {d: {e["event"] for e in events if e["date"] == d} for d in times}
    assert by_day[t] == {"first_hike"} and by_day[t+DAY] == {"second_hike"}
    assert by_day[t+2*DAY] == {"first_cut", "last_cut"}
    assert by_day[t+3*DAY] == {"first_hike", "last_hike"}
    assert by_day[t+3*DAY+SIX] == {"first_hike", "last_hike"}
    assert by_day[END-DAY] == {"first_cut"}
    test = test.iloc[:2].copy()
    test.loc[test.index[1], "published"] += 2*DAY
    events = get_events(test, t-SIX, END)
    assert {e["known"] for e in events if e["event"].startswith(("last", "penultimate"))} == {t+DAY+SIX}
    daily = get_phase(test, t-SIX, END).set_index("date")
    assert daily.at[t+DAY, "last_move"] == t and daily.at[t+3*DAY, "last_move"] == t+3*DAY
    assert daily.at[t+3*DAY+SIX-DAY, "phase"] == "hiking"
    assert daily.at[t+3*DAY+SIX, "phase"] == "pause"


def csv_bytes(frame):
    return frame.to_csv(index=False, date_format="%Y-%m-%d", lineterminator="\n").encode()


def definitions(moves, events, coverage):
    directions = moves[moves.move.ne(0)]
    resume = directions[directions.economy.eq("USA") & directions.eligible.eq(1)].date.min()
    return f"""## Policy turns

The [signed action ledger](policy_moves.csv) contains {len(directions):,} moves across {len(coverage)} authorities. [Policy coverage](policy_coverage.csv) reports exact sample boundaries, the number of events and how many dates use each timing convention. [Policy notes](policy_notes.md) describe the sources, exceptions and C04 overlap. G10 decision dates also use [InterestRateDecision.com](https://interestratedecision.com).

- Each move is tightening (+1) or easing (−1). For Singapore these are S$NEER slope increases or upward re-centring, and their converses. For China use the one-year official lending rate then the reformed one-year LPR. Exclude the instrument switch and reserve requirements. The ECB uses the MRO up to the first negative deposit rate and the DFR from that date. The Bundesbank discount series ends at monetary union.
- Within a continuous segment, a new spell begins on reversal or when the next action falls on or after the previous action’s six-calendar-month anniversary. Its opening action is first. Its next action is second only if it belongs to the same spell. Suppress first and second labels for the initial left-censored spell unless there are six months of observed history before the first change, the institution is the newly established ECB or the BoJ explicitly introduces negative reserve remuneration.
- A last hike requires observed coverage through the six-month anniversary and no further hike strictly before that anniversary. An intervening cut alone does not qualify it. Reverse signs for last cut. Penultimate means the action immediately before a qualifying last within the same spell. Both become knowable at the last action’s anniversary or later if the underlying evidence arrived later. Single-action spells may be both first and last. The {len(events):,} event rows describe {len(events.drop_duplicates(["economy", "date"])):,} distinct authority-dates. Overlapping roles are separate comparisons.
- Use local civil dates. The date field takes an announcement where available, a matched meeting date where supported by a subsequent implementation, otherwise the implementation day. For a calendar match, the publication clock waits for implementation. First and second use that publication clock, with both records required for second. Pre-{resume.date()} Fed changes are retrospective, with conservative archive dates and eligible=0. Use known for walk-forward comparisons and exclude ineligible rows.
- The daily local phase switches at publication to hiking or cutting, then to pause at the latest published change’s six-month anniversary if there has been no new change. A segment that has yet to observe a move needs six months of coverage before pause. No state before the public Fed boundary, through breaks or after the last observation. This separate local-state history leaves C01’s published Fed regime unchanged.
"""


def source_notes(moves, events, coverage):
    """Build the source guide from the same captured evidence as the event ledger."""
    settings = moves[moves.move.ne(0)]
    counts = settings.clock.value_counts()
    us = settings[settings.economy.eq("USA")]
    rr_end = us.loc[us.effective.isna(), "date"].max()
    public = us.loc[us.eligible.eq(1), "date"].min()
    daily = TS(re.search(r"Date Range \| (\d{4}-\d\d-\d\d)", indexed("dfedtar")[0])[1])
    c01 = pd.read_csv(CACHE / "c01_macro" / "fed.csv", parse_dates=["release"])
    revisions = json.loads((ROOT / "revisions.json").read_text())
    c04 = "https://github.com/mayank201181/Claudemacrotrades/blob/" + revisions["astra/c04-analogs"] + "/research/c04"
    inv = pd.read_csv(BytesIO(blob("astra/c04-analogs", "research/c04/phase4/event_inventory.csv")))
    anchors = inv[(inv.cohort == "policy") & inv.event.isin(["first_hike", "first_cut"])]
    matched = settings[settings.c04.ne("")]
    keep = events[events.c04.eq(1)]
    lost = matched[~matched.set_index(["economy", "date"]).index.isin(keep.set_index(["economy", "date"]).index)]
    missing = ", ".join(f"{BANKS[r.economy]} {r.date.date()}" for r in lost.itertuples())
    first = coverage.set_index("economy").start.dt.date
    end = coverage.set_index("economy").end.dt.date
    meta = pd.read_csv(DATA / "bis_date", dtype=str).set_index("REF_AREA")
    lpr = TS(re.search(r"From (\d+ \w+ \d+)", meta.COMPILATION.CN)[1]).date()
    dfr = pd.read_csv(DATA / "ecb", parse_dates=["TIME_PERIOD"])
    floor = dfr.loc[dfr.OBS_VALUE.lt(0), "TIME_PERIOD"].min().date()

    def url(name, i=0):
        return indexed(name, i)[1]

    return f"""# Policy calendar and source audit

**{STUDY}** · Cutoff {END.date()}. [Coverage](policy_coverage.csv) gives the actual final observation for each bank. [Definitions](definitions.md) gives the event, confirmation and phase conventions.

## What a date means

| Timing in policy_moves.csv | Actions | Evidence |
| --- | ---: | --- |
| announcement | {counts["announcement"]:,} | Published decision, official dated action table or a direction-matched announcement series. |
| calendar | {counts["calendar"]:,} | A single meeting in the specified interval on or before the change. Date uses the meeting. Published waits for implementation. |
| effective | {counts["effective"]:,} | Implementation proxy. The historical announcement can precede this date. |
| retrospective | {counts["retrospective"]:,} | Fed history before its public statements. Excluded from walk-forward use. |

The clock counts are for directional actions. Open and close rows delimit uninterrupted coverage and have move=0. The source column is the URL for the event clock. Basis gives a second URL when a separate rate table establishes direction. Effective is left empty where only the announcement was established. For retrospective rows, published is a conservative archive boundary. The earliest contemporaneous date of discovery is uncertain. Rate settings and markets are absent from the signed ledger.

Most rates use [BIS daily policy rates]({BIS}), [compilation notes]({url("bisdoc")}) and [series metadata]({META}). We use the direction of a change between observed settings, with the initial level only a baseline. A dated table that explicitly reports a change can identify an action on its first day. The [pinned country history](revisions.json) extends coverage for Australia, Brazil, Canada, India and the UK where supported. The two late directional additions in Canada and India have independent official announcements.

### Matching dates

- G10 dates also use [InterestRateDecision.com](https://interestratedecision.com) and its [pinned public archive]({IRD}). Require one same-direction entry from zero to four days before implementation, up to eight for ECB or BoJ. For the Riksbank allow ten days or twenty-two in January to include December announcements. Each announcement can be used only once. The archive supplies timing only and never creates a move on its own. Convert RBNZ timestamps to Auckland civil dates.
- The [meeting files]({WY.replace("raw.githubusercontent.com/", "github.com/").replace("/individual_central_banks/", "").rsplit("/",1)[0]}) are from Henry Weiland and Megan Yeo, *Who's the Leader? Evaluating International Monetary Policy Spillovers*, Stanford Undergraduate Economic Review. Use only meeting indicators. For ECB also take the date column from [Jarociński and Karadi]({EA}). Require a unique date on or up to one day before implementation, four days for Mexico, Chile, South Africa or Taiwan and seven days for ECB. A calendar match is a timing proxy even if the dates coincide.
- Of {len(anchors)} first-change anchors in [C04’s Phase 4 inventory]({c04}/phase4/event_inventory.csv), {len(matched)} match an action by bank, implementation day and direction. Of those, {len(keep)} remain first under the current definition. The changed first labels are {missing}. The remainder are ECB deposit-corridor changes outside our MRO definition. C04’s 180-day convention can differ from six calendar months. The ledger records the C04 key and the event file flags retained matches.

## Bank-specific choices

| Authority | Dated series, limitations and checks |
| --- | --- |
| Fed | [Romer and Romer’s intended-rate changes]({url("rrtx2")}) start with records from {first["USA"]}. Use the sign of the meeting-level change, last used on {rr_end.date()}. This misses intermeeting moves and captures intentions in reserve-targeting periods. [DFEDTAR]({url("dfedtar")}) supplies daily targets from {daily} to the [Board archive]({LINKS["fed_older"]}), then use [Board changes]({LINKS["fed_latest"]}). Before the [first public statement]({url("firstfed")}) on {public.date()}, assign the appendix publication month-end or DFEDTAR archive update as a conservative information bound. Exclude all {len(events[events.eligible.eq(0)])} such event rows from walk-forward analysis. The historical FOMC statement links precede C01’s release calendar, which starts {c01.release.min().date()}. Match every subsequent change to C01 by effective day and direction. |
| Bundesbank and ECB | Use the [Bundesbank discount column]({url("bb")}) to {end["DEU"]}. ECB [fixed]({LINKS["MRR_FR"]}) and [minimum bid]({LINKS["MRR_MBR"]}) MRO then [DFR]({LINKS["ecb"]}) from {floor}. Difference each instrument separately and require the same sign on transition. This keeps easing during the crisis and excludes temporary corridor reversals. |
| BoJ | Discount rate, then short target or target midpoint. Include [entry]({url("jp1999")}) and [exit]({url("jp2000")}) from the qualitative zero-rate commitment. Break for [reserve targeting]({url("jp2001s")}) until the overnight guideline resumes and for [QQE]({url("jp2013")}) until explicit [negative remuneration]({url("jp1")}). The two breaks prevent a rate comparison across regimes. BoJ release URLs from the BIS notes give the date up to seven days before implementation. |
| BoE and BoC | BIS Bank Rate, minimum lending, dealing, repo and Bank Rate history checked against the [BoE change table]({url("boebank")}). C04’s BoC midpoint convention starts {first["CAN"]}. Compare the latest [BoC announcements]({url("boc0")}). |
| RBA and RBNZ | [RBA implementation calendar]({RBA}) with target ranges at their midpoints, each directional change checked against the linked statement. BIS official cash rate from {first["NZL"]} plus the [last RBNZ statement]({url("rbnz0")}). |
| SNB, Norges and Riksbank | SNB discount, target midpoint then policy rate, excluding the mechanical discount-to-range switch. [Norges announcement table]({url("nor1")}) includes lending before sight deposits. Riksbank discount and fixed repo histories exclude the marginal-rate interval. Check the latest [Riksbank calendar]({url("se0")}). |
| BoK | [Official change table]({url("kr1")}) and BIS call target then base rate. Drop a spurious web row contradicted by BIS and the [hold]({url("kr18")}) and [later increase]({url("kr18", 1)}). Date the emergency change to the [announcement]({url("kr2020", 2)}). |
| RBI and BI | RBI fixed-rate liquidity injection starts {first["IND"]} per [RBI methodological note]({url("in2001", 1)}). Exclude auction-determined rates. BI policy rate then seven-day reverse repo, excluding the technical reset per BIS. Remove a brief reversal absent from [BI’s annual account]({url("id2014")}) and the [following report]({url("id2014", 2)}), which confirms no lasting change between the increase and its subsequent normalisation. Latest [BI decision]({url("bi0")}). |
| BSP | Overnight reverse repo from [inflation targeting]({url("phstart")}). Omit the [neutral tier change]({url("ph1")}) and [corridor reset]({url("bsp", 1)}). Use [dated summaries]({url("bspfull")}) and [decisions]({url("bsp1")}) when available. |
| BoT and BNM | Thai repo rate. Drop a one-day feed reversal between the [emergency cut]({url("th2020", 1)}) and [next cut]({url("th2020")}), date a two-day meeting by the [bank’s decision day]({url("th2013")}) and verify the [hold]({url("thgap")}) in a data gap. [BNM OPR decisions]({url("bnm2")}) match BIS change dates and signs. |
| MAS | [Full decision history]({url("mas")}) through {end["SGP"]}. Count a slope rise or upward re-centring as tightening. A reduction, setting the slope to zero or downward re-centring is easing. A simultaneous same-direction pair counts once. Ignore width-only adjustments and include off-cycle decisions. |
| PBoC | One-year official lending rate then one-year LPR. Skip the {lpr} instrument change. [First]({url("cn0", 1)}) and [second]({url("cn0")}) weekend discrepancies use the actual publication day. Verify the [unchanged rate]({url("cngap", 1)}) through the [next release]({url("cngap")}) in the feed gap. No RRR, five-year LPR or reverse repo. |
| Taiwan CBC | [Chronology]({url("twarch")}) from {first["TWN"]}, checked by accumulating published increments and verifying the overlap with the [change table]({url("cbc")}). Use the [release]({url("cbcf")}) and [CBC spreadsheet]({url("cbc0", 2)}) where the [older page]({url("cbc2")}) transposes the day. Coverage ends at the [latest confirmed meeting]({url("tw2")}). |
| Banxico and BCB | Mexico overnight target from {first["MEX"]} with [statement dates]({url("mxdec1")}). [Copom decisions]({url("bcb")}) use Selic targets after TBC, including governor changes under the stated bias. |
| SARB and Chile | South African bank rate before [floating auctions]({url("sarb_start")}), then repo from the [administrative reset]({url("za1")}), which itself is excluded. Chile nominal policy rate from {first["CHL"]} and [late statement]({url("cl0")}). |
| Vietnam | [Refinancing chronology]({url("vnm")}) checked against the [government archive]({url("vnm0")}) and [SBV]({url("vnm3")}). Stop at {end["VNM"]}, the quarter-end covered by [TCBS’s confirmation]({url("vn4")}). This is a smaller secondary-source extension. |

## Reproduction

Run `python research/c08/policy.py` from the repository root. The default replay rebuilds the calendar from [signed moves](policy_moves.csv), checks both published CSVs byte for byte and writes the private daily phases. It does not need the downloaded input tables. Add `--audit` to re-run all eligible recognition dates and their previous days on publication-truncated histories. The parser option `--capture` requires the original local indexed page extracts, direct downloads and C01 receipts. The additional `--download` option retrieves missing direct URL inputs, without regenerating the indexed extracts. The original one-time `--freeze` creates files exclusively.

The direct DFEDTAR request returned HTTP 503. Direct BoE and BoT connections were blocked. Indexed copies of the public FRED and BoE tables, BIS daily records and indexed central-bank documents supplied the alternatives. Raw source archives are outside the public tree. No historical rate levels are distributed here.
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", action="store_true", help="Reconstruct ledger from local original receipts")
    parser.add_argument("--download", action="store_true", help="Fetch missing direct URLs in capture mode")
    parser.add_argument("--audit", action="store_true", help="Challenge every eligible publication boundary")
    parser.add_argument("--freeze", action="store_true", help="Create the one-time pre-outcome calendar")
    args = parser.parse_args()
    if args.download and not args.capture:
        parser.error("--download requires --capture")
    selftest()
    moves = capture(args.download) if args.capture else read_moves()
    events, coverage, daily = build(moves)
    if args.audit:
        print("Policy publication prefixes checked", audit_prefixes(moves, events))
    if args.freeze:
        EVENTS.parent.mkdir(exist_ok=True)
    output = [(EVENTS, events), (COVERAGE, coverage)]
    if args.capture:
        output.insert(0, (MOVES, moves))
    for path, frame in output:
        if args.freeze:
            with path.open("xb") as f:
                f.write(csv_bytes(frame))
        elif path.read_bytes() != csv_bytes(frame):
            raise ValueError(f"Replay disagrees with {path}")
    if args.capture and args.freeze:
        with (ROOT / "policy_notes.md").open("x") as f:
            f.write(source_notes(moves, events, coverage))
    (CACHE / "policy_def.md").write_text(definitions(moves, events, coverage))
    PHASES.write_bytes(csv_bytes(daily))
    print(STUDY, "policy actions", int(moves.move.ne(0).sum()), "event rows", len(events),
          "economies", len(coverage), "daily states", len(daily))


if __name__ == "__main__":
    main()
