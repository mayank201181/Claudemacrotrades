"""Validate dated macro inputs and calendars before running the C08 scan."""
from __future__ import annotations

from hashlib import sha256
import re

import numpy as np
import pandas as pd

from macro_data import CACHE, CUT, ROOT, STUDY
from macro_fetch import receipts
from macro_pmi import parse_document
from macro_surveys import DOCS, capture


def verify_china(docs, x):
    """Match both monthly NBS columns to annual summary tables, without backdating."""
    cn = x[x.series.eq("PMI_CHN")].set_index("date")
    orders = pd.read_csv(CACHE.parent / "china_orders.csv", parse_dates=["date", "available"])
    oi = orders.set_index("date")
    assert oi.available.equals(cn.available)
    checked = 0
    for year in range(cn.index.min().year, CUT.year+1):
        name = "cn2012c.md" if year == 2012 else f"cn{year}.md"
        text = capture(docs[name])
        marker = re.search(rf"{year}(?:- ?January|年 ?1月)", text)
        cells = re.findall(r"(?<!\d)\d{2}\.\d(?!\d)", text[marker.end():])
        for date in cn.index[cn.index.year == year]:
            first = 6*(date.month-1)
            assert float(cells[first]) == cn.at[date, "value"]
            assert float(cells[first+2]) == oi.at[date, "value"]
            checked += 1
    assert len(cn) == len(orders) == checked
    return checked


def check_sp(docs, x):
    """Compare overlapping translations, country standings and quoted prior reports."""
    rows = []
    for doc in docs.values():
        if doc.file.startswith("pm"):
            rows.extend(parse_document(doc.file, capture(doc)))
    q = pd.DataFrame(rows, columns=["country", "period", "announced", "headline", "clock"])
    cross = q.groupby(["country", "period"]).headline
    assert cross.nunique().max() == 1
    p = x[x.clock.str.startswith("S&P")].set_index(["economy", "date"])
    assert len(p) == len(cross.size())
    for (country, ref), value in cross.first().items():
        assert value == p.at[(country, ref.end_time.normalize()), "value"]
    return int((cross.size() >= 2).sum())


def check_inputs(x):
    assert x.economy.nunique() == len(STUDY)
    assert (x.available >= x.date).all() and (x.available <= CUT).all()
    assert not x.duplicated(["series", "date"]).any()
    assert x.eligible.eq(x.vintage.eq("first").astype(int)).all()
    assert x.value.notna().all() and x.source.str.startswith("https://").all()
    assert all(g.available.is_monotonic_increasing for _, g in x.groupby("series"))
    oecd = x[x.clock.str.match(r"OECD \w+ \d{4}-\d{2}$")]
    edition = pd.PeriodIndex(oecd.clock.str.split().str[-1], freq="M")
    assert (oecd.available == (edition+1).start_time).all()
    assert (edition > oecd.date.dt.to_period("M")).all()
    assert not oecd.source.str.contains("revised", case=False).any()
    register = pd.read_csv(DOCS, keep_default_na=False)
    assert register.file.is_unique
    docs = {r.file: r for r in register.itertuples()}
    for row in docs.values():
        if (CACHE / row.file).exists():
            assert sha256((CACHE / row.file).read_bytes()).hexdigest() == row.sha256
    pd.testing.assert_frame_equal(pd.DataFrame(receipts()), pd.read_csv(ROOT / "macro_sources.csv"))
    alfred = pd.to_datetime(re.findall(r"\b\d{4}-\d\d-\d\d\b", capture(docs["alfred.txt"])))
    board = x[x.clock.eq("G17")]
    conflicts = board.loc[~board.available.isin(alfred)]
    assert len(conflicts) == 1
    mismatch = conflicts.iloc[0].available
    assert mismatch + pd.Timedelta(days=1) in alfred
    return (verify_china(docs, x), check_sp(docs, x), len(board), mismatch.date(),
            len(oecd), len(register))


def check_calendar(x, e, support):
    """Reverse-check every observed center, and reconstruct accepted dates in issue order."""
    assert (e.known >= e.date).all() and (e.known <= CUT).all()
    assert e.source.str.startswith("https://").all() and e.known.notna().all()
    assert not e.duplicated(["instrument", "date"]).any()
    windows = []
    events = []
    for key, group in x.groupby("series"):
        if key == "IP_CHN":
            group = group[group.date.dt.month >= 3]
        freq = group.freq.iat[0]
        positions = group.date.dt.to_period(freq).astype(int)
        sequence = positions.copy()
        if key == "IP_CHN":
            sequence -= group.date.dt.year * 2
        reset = sequence.diff().ne(1) | group.eligible.diff().ne(0)
        half, smooth, cycle = (5, 3, 15) if freq == "M" else (2, 1, 5)
        for _, block in group.groupby(reset.cumsum()):
            series = block.value.rolling(smooth).mean().round(10).values
            dates = block.date.tolist()
            stamps = block.available.tolist()
            flags = block.eligible.tolist()
            last_event = ""
            last_i = -half
            last_date = {}
            # Stop at each release. Only the now-complete window is considered.
            for j in range(smooth+2*half-1, len(block)):
                i = j - half
                windows.append((key, dates[i], stamps[j], flags[j]))
                assert stamps[j] == max(stamps[j-2*half-smooth+1:j+1])
                for name, direction in (("peak", 1), ("trough", -1)):
                    if last_event == name or i - last_i < half:
                        continue
                    when = dates[i].to_period(freq).ordinal
                    if name in last_date and when - last_date[name] < cycle:
                        continue
                    a = direction*series[j-2*half:i]
                    b = direction*series[i+1:j+1]
                    v = direction*series[i]
                    if v > np.max(a) and v >= np.max(b) and v > np.min(b):
                        events.append((key, name, dates[i], stamps[j], flags[j]))
                        last_i, last_event, last_date[name] = i, name, when
                        break
    expected = [tuple(r) for r in support.to_numpy()]
    assert sorted(windows) == sorted(expected)
    targets = e[e.segment.ne(0)][["instrument", "event", "date", "known", "eligible"]]
    assert sorted(events) == sorted(tuple(r) for r in targets.to_numpy())
    official = e[e.segment.eq(0)]
    assert set(official.instrument) == {"NBER", "EABCN"}
    assert official.eligible.eq(~official.duplicated(["instrument", "known"], keep=False)).all()
    return len(events)


def audit():
    x = pd.read_csv(CACHE.parent / "macro.csv", parse_dates=["date", "available"])
    e = pd.read_csv(ROOT / "events/macro.csv", parse_dates=["date", "known"])
    support = pd.read_csv(CACHE.parent / "macro_support.csv", parse_dates=["date", "known"])
    tests = check_inputs(x)
    n = check_calendar(x, e, support)
    print("PASS macro calendar", n, "accepted,", len(support), "complete windows")
    print("PASS macro sources", tests)
    return x, e, support, tests


if __name__ == "__main__":
    audit()
