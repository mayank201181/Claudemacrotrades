"""Independent attacks on C08 timing and sample construction.

Run from the repository root against the archived public inputs. --inputs
never opens an outcome file. --cache checks outcomes before publication.
Both options write only under .cache/redteam/.
"""
from __future__ import annotations

import argparse
import csv
from functools import lru_cache
import gzip
import hashlib
import json
import re
from urllib.parse import parse_qs, urlsplit

import numpy as np
import pandas as pd

from snapshots import CACHE, DRAWS, END, ROOT, SEED, STUDY

TMP = CACHE / "redteam"
ONE = pd.Timedelta(days=1)


class Audit:
    def __init__(self):
        self.rows = []

    def check(self, key, n, errors, note, sample=None):
        if n < 1:
            raise ValueError("Empty test " + key)
        digest = "" if sample is None else hashlib.sha256(
            sample.to_csv(index=False, lineterminator="\n").encode()).hexdigest()
        self.rows.append(dict(status=STUDY, check=key, n=int(n), errors=int(errors),
                              result="FAIL" if errors else "PASS", evidence=note, sample_sha256=digest))

    def save(self, private):
        tab = pd.DataFrame(self.rows)
        assert tab.check.is_unique and tab.errors.ge(0).all()
        target = TMP if private else ROOT
        target.mkdir(exist_ok=True)
        tab.to_csv(target / "redteam_checks.csv", index=False)
        if "25 release replays" in tab.check.values:
            (target / "redteam.md").write_text(report(tab))
        print(tab[["check", "n", "errors", "result"]].to_string(index=False))
        if tab.errors.any():
            raise RuntimeError("Investigate failed red-team checks")


def wide(stem):
    return pd.read_csv(CACHE / (stem + ".csv"), index_col="date", parse_dates=["date"],
                       low_memory=False, float_precision="round_trip")


def calendar(stem):
    return pd.read_csv(ROOT / "events" / (stem + ".csv"), parse_dates=["date", "known"])


def chronology(checks):
    pieces = [calendar(p.stem) for p in sorted((ROOT / "events").glob("*.csv"))]
    q = pd.concat(pieces, ignore_index=True)
    broken = (~q.date.le(q.known) | ~q.known.le(END) | ~q.source.str.startswith("https://", na=False) |
              q.duplicated(["economy", "instrument", "family", "event", "date"]))
    checks.check("timing", len(q), broken.sum(),
                 "Unique event keys, source URLs and recognition between reference date and cutoff.")


def equity(checks):
    """Jump between drawdown and breakout times using arrays, with no later extrema."""
    prices, q = wide("markets"), calendar("equity")
    coverage = pd.read_csv(ROOT / "markets_coverage.csv")
    expected = set()
    for symbol in coverage.loc[coverage.kind.eq("equity"), "instrument"]:
        s = prices[symbol].dropna()
        days = s.index
        start = np.r_[0, np.flatnonzero(np.diff(days).astype("timedelta64[D]").astype(int) > 30) + 1]
        for subset in np.split(np.arange(len(days)), start[1:]):
            x = s.to_numpy()[subset]
            if len(x) < 21:
                raise ValueError("Short equity segment, check resetting convention")
            high20 = np.lib.stride_tricks.sliding_window_view(x[:-1], 20).max(axis=1)
            valid = np.array((days[subset[20:]] - days[subset[:-20]]).days) <= 60
            breaks = np.flatnonzero((x[20:] > high20) & valid) + 20
            for pct in (15, 10):
                left = 0
                while left < len(x):
                    high = np.maximum.accumulate(x[left:])
                    hits = np.flatnonzero(x[left:] <= high * (1 - pct/100))
                    if not len(hits):
                        break
                    j = left + hits[0]
                    top = j - np.argmax(x[left:j+1][::-1])
                    expected.add((symbol, pct, "peak", days[subset[top]], days[subset[j]]))
                    after = breaks[breaks > j]
                    if not len(after):
                        break
                    k = after[0]
                    low = k - np.argmin(x[j:k+1][::-1])
                    expected.add((symbol, pct, "trough", days[subset[low]], days[subset[k]]))
                    expected.add((symbol, pct, "stabilisation", days[subset[k]], days[subset[k]]))
                    left = k
    actual = set(q[["instrument", "threshold", "event", "date", "known"]].itertuples(index=False, name=None))
    unconfirmed = q.episode.nunique() - q.event.eq("stabilisation").sum()
    checks.check("equity redraw", len(actual), len(actual ^ expected),
                 f"First threshold breach and first close above the preceding 20 closes. "
                 f"{unconfirmed} episodes end without a confirmed trough.")


def reversals(s):
    """Enumerate impulses then jump directly to the next cancellation, expiry or recognition."""
    if len(s) < 127:
        return
    days = pd.bdate_range(s.index.min(), s.index.max())
    path = np.log(s.reindex(days).to_numpy())
    observed = np.flatnonzero(np.isfinite(path))
    tape_id = np.zeros(len(days))
    tape_id[observed] = np.cumsum(np.r_[False, np.diff(s.index) > np.timedelta64(7, "D")])
    # Calendar-bounded one-year volatility using additive moments.
    r = np.diff(path, prepend=np.nan)
    begin, end = days.searchsorted(days - 364*ONE), np.arange(len(days))+1
    def trailing(v):
        total = np.r_[0., np.nancumsum(v)]
        return total[end] - total[begin]
    count = trailing(np.isfinite(r))
    risk = np.full(len(days), np.nan)
    ok = (count >= 126) & (days >= days[0] + 365*ONE)
    risk[ok] = np.sqrt(np.maximum(0, (trailing(r*r)[ok] - trailing(r)[ok]**2/count[ok])/(count[ok]-1)))
    choices = {}
    for h in [21, 42, 63]:
        q = np.lib.stride_tricks.sliding_window_view(path, h+1)
        move = path[h:] - path[:-h]
        required = (np.isfinite(q).sum(axis=1) >= .8*(h+1)) & (tape_id[h:] == tape_id[:-h])
        required &= (risk[:-h] > 0) & (np.abs(move) >= 2*np.sqrt(h)*risk[:-h])
        for start in np.flatnonzero(required):
            signed = np.sign(move[start]) * q[start]
            if signed[-1] == np.nanmax(signed):
                size = abs(move[start]) / (np.sqrt(h)*risk[start])
                choices.setdefault(start+h, []).append((size, start, np.sign(move[start])))
    locked, next_date = -1, 0
    for i in sorted(choices):
        if i < next_date:
            continue
        valid = [v for v in choices[i] if v[1] >= locked]
        if not valid:
            continue
        _, start, sign = max(valid)
        next_date = i+22
        for j in range(i+1, min(next_date, len(path))):
            if not np.isfinite(path[j]):
                continue
            back = (path[i] - path[j]) * sign
            if tape_id[i] != tape_id[j] or back <= 0:
                next_date = j
                break
            if back >= np.sqrt(21)*risk[start]:
                locked = next_date = j
                yield s.name, "peak" if sign > 0 else "trough", days[start], days[i], days[j], i-start
                break


def fx(checks):
    prices, q = wide("fx"), calendar("fx")
    q["start"] = pd.to_datetime(q.start)
    expected = {v for k in prices for v in reversals(prices[k].dropna())}
    fields = ["instrument", "event", "start", "date", "known", "horizon"]
    actual = set(q[fields].itertuples(index=False, name=None))
    overlap = (q.start < q.sort_values("date").groupby("instrument").known.shift().reindex(q.index)).sum()
    checks.check("FX reversal", len(q), len(expected ^ actual),
                 "Rebuilt all dates, including cancellations, simultaneous impulses and expiry, with independent volatility.")
    checks.check("FX overlap", len(q), overlap, "A later impulse cannot start before the previous reversal.")
    wide_gaps = {}
    for k in prices:
        gap = prices[k].dropna().index.to_series().diff().dt.days.max()
        if gap > 90:
            wide_gaps[k] = int(gap)
    log = pd.read_csv(CACHE / "fx/cleaning_log.csv")
    out = log[log.action == "quarantine"]
    leaks = sum(pd.Timestamp(r.date) in prices[r.asset].dropna().index for r in out.itertuples())
    checks.check("FX selection", len(out), leaks,
                 "Quarantines stayed excluded, including " +
                 ", ".join(f"{r.asset} {r.date}" for r in out[out.reason.str.endswith("range")].itertuples()) +
                 ". Largest gaps over 90 days are " + ", ".join(f"{k} {v:,}d" for k, v in wide_gaps.items()) + ".")
    urls = pd.read_csv(CACHE / "fx/sources.csv")
    bad = sum(parse_qs(urlsplit(s).query).get("interval", [""])[0] not in {"1HOUR", "60m", "1h"}
              for s in urls.url)
    checks.check("FX frequency", len(urls), bad, "Only hourly spot requests enter the input archive. DXY is separate.")
    # Spot-check raw provider bytes in both New York offsets and both source types.
    tested, bad = 0, 0
    spot = q[q.instrument.ne("DXY")]
    for url, g in spot.groupby("source"):
        file = CACHE / "fx" / urls.loc[urls.url.eq(url), "path"].item()
        body = gzip.decompress(file.read_bytes())
        if "dukascopy" in url:
            data = json.loads(body[body.index(b"["):body.rindex(b"]")+1])
            quotes = {row[0] // 1000: row[4] for row in data if row and row[5] > 0}
        else:
            data = json.loads(body)["chart"]["result"][0]
            quotes = dict(zip(data["timestamp"], data["indicators"]["quote"][0]["close"], strict=True))
        for e in g.itertuples():
            roll = (e.date + pd.Timedelta(hours=17)).tz_localize("America/New_York")
            begin = int(roll.timestamp()) - 3600
            tested += 1
            bad += quotes.get(begin) != prices.at[e.date, e.instrument]
    checks.check("FX close", tested, bad,
                 "Spot extreme dates checked against raw opening timestamps of the hour ending at 17:00 New York.")


def macro(checks):
    x = pd.read_csv(CACHE / "macro.csv", parse_dates=["date", "available"])
    q = calendar("macro")
    m = q[q.instrument.isin(x.series)]
    expected, supported = set(), set()
    for key, series in x.groupby("series"):
        h = series.sort_values("date").set_index("date")
        freq = h.freq.iloc[0]
        width, side, length = (3, 5, 15) if freq == "M" else (1, 2, 5)
        if key == "IP_CHN":
            h = h[h.index.month >= 3]
        dates = h.index.to_period(freq).asi8
        cadence = h.index.year.to_numpy()*10 + h.index.month.to_numpy() if key == "IP_CHN" else dates
        cuts = h.vintage.ne(h.vintage.shift()).to_numpy() | (np.diff(cadence, prepend=-2) != 1)
        k = width + 2*side
        for ids in np.split(np.arange(len(h)), np.flatnonzero(cuts)[1:]):
            if len(ids) < k:
                continue
            v = h.value.to_numpy()[ids]
            smooth = np.lib.stride_tricks.sliding_window_view(v, width).mean(axis=1).round(10)
            windows = np.lib.stride_tricks.sliding_window_view(smooth, 2*side+1)
            calls = []
            for j, w in enumerate(windows):
                i = ids[j+k-side-1]
                a = ids[j]
                known = h.available.to_numpy()[a:a+k].max()
                usable = int(h.vintage.to_numpy()[a] == "first")
                item = (key, h.index[i], pd.Timestamp(known), usable)
                supported.add(item)
                direction = 0
                for sign in (1, -1):
                    left, right = sign*(w[side]-w[:side]), sign*(w[side]-w[side+1:])
                    if left.min() > 0 and right.min() >= 0 and right.max() > 0:
                        direction = sign
                if not direction or (calls and (direction == calls[-1][1] or i - calls[-1][0] < side)):
                    continue
                if len(calls) >= 2 and dates[i] - dates[calls[-2][0]] < length:
                    continue
                calls.append((i, direction))
                expected.add((*item, "peak" if direction == 1 else "trough"))
    names = ["instrument", "date", "known", "eligible", "event"]
    actual = set(m[names].itertuples(index=False, name=None))
    cover = pd.read_csv(CACHE / "macro_support.csv", parse_dates=["date", "known"])
    claims = set(cover[["series", "date", "known", "eligible"]].itertuples(index=False, name=None))
    checks.check("macro recognition", len(m), len(expected ^ actual),
                 f"Rebuilt alternating turns from complete flanks. {len(m)-m.eligible.sum():,} revised rows are retrospective.")
    checks.check("macro windows", len(claims), len(claims ^ supported),
                 "Checked all eligible centre periods, dates and vintages, including windows without a turn.")
    committees = q[~q.instrument.isin(x.series)]
    errors = 0
    for e in committees.itertuples():
        text = " ".join((CACHE / "macro" / (e.instrument.lower()+".md")).read_text().lower().split())
        if e.instrument == "NBER":
            record = text.partition(e.known.strftime("%B %-d, %Y").lower())[2][:75]
            match = e.date.strftime("%B %Y").lower() in record and e.event in record
        else:
            match = (f"{e.date.year} q{e.date.quarter} {e.event} "
                     f"{e.known.strftime('%-d %B %Y').lower()}") in text
        batch = ((committees.instrument == e.instrument) & (committees.known == e.known)).sum() > 1
        errors += not (match and bool(e.eligible) == (not batch))
    checks.check("committee dates", len(committees), errors,
                 "Announcement text cross-checked. Same-day retrospective batches are ineligible.")


def moves_file():
    source = ROOT / "policy_moves.csv"
    if not source.is_file():
        source = CACHE / "policy/moves.csv"
    return pd.read_csv(source, parse_dates=["date", "published"])


def policy(checks):
    """Independent spell partition and forward-censor check on the signed ledger."""
    moves = moves_file()
    events = calendar("policy")
    states = pd.read_csv(CACHE / "policy.csv", parse_dates=["date", "last_move"])
    decisions = set()
    phase_errors = 0
    six = pd.DateOffset(months=6)
    for (code, segment), z in moves.groupby(["economy", "segment"]):
        a, b = z.loc[z.clock.eq("open"), "date"].item(), z.loc[z.clock.eq("close"), "date"].item()
        changes = z[z.move.ne(0)].sort_values("date").reset_index(drop=True)
        restarts = (changes.move != changes.move.shift()) | (changes.date >= changes.date.shift() + six)
        for _, spell in changes.groupby(restarts.cumsum()):
            first, last = spell.iloc[0], spell.iloc[-1]
            label = "hike" if first.move > 0 else "cut"
            if (first.name > 0 or first.date >= a + six or code == "EMU" or
                    (code == "JPN" and segment == 3)):
                decisions.add((code, "first_" + label, first.date, first.published, first.eligible))
                if len(spell) > 1:
                    pair = spell.iloc[:2]
                    decisions.add((code, "second_" + label, pair.date.max(),
                                   pair.published.max(), pair.eligible.min()))
            due = last.date + six
            test = changes[(changes.date > last.date) & (changes.date < due)]
            if due > b or test.move.eq(last.move).any():
                continue
            for offset, kind in [(1, "last_"), (2, "penultimate_")]:
                if len(spell) >= offset:
                    bundle = pd.concat([spell.tail(offset), test])
                    decisions.add((code, kind + label, bundle.date.min(),
                                   max(bundle.published.max(), due), bundle.eligible.min()))
        daily = states[(states.economy == code) & (states.segment == segment)].copy()
        times = pd.DatetimeIndex(daily.date)
        info = changes[changes.eligible.eq(1)].sort_values("published")
        known = pd.DatetimeIndex(info.published)
        idx = known.searchsorted(times, side="right") - 1
        ref = pd.DatetimeIndex(known.take(np.maximum(0, idx))).where(idx >= 0)
        direction = np.where(info.move.to_numpy()[np.maximum(0, idx)] > 0, "hiking", "cutting")
        baseline = np.where((times >= a + six) & (code != "USA"), "pause", "")
        expected = np.where(idx < 0, baseline, np.where(times >= ref + six, "pause", direction))
        phase_errors += np.count_nonzero((expected != daily.phase.fillna("").to_numpy()) |
                                         ~((ref == daily.last_move) | (ref.isna() & daily.last_move.isna())))
    actual = set(events[["economy", "event", "date", "known", "eligible"]].itertuples(index=False, name=None))
    n_repeat = events.duplicated(["economy", "date"]).sum()
    checks.check("policy timing", len(actual), len(actual ^ decisions),
                 f"Repeated moves reset the six-month clock. {n_repeat:,} event labels share an earlier row’s decision date.")
    checks.check("policy states", len(states), phase_errors,
                 "Rebuilt daily phases from latest eligible published action. No retrospective Fed changes used.")
    ledger = moves[moves.move.ne(0)]
    proxy = ledger[ledger.clock.isin(["effective", "calendar"])]
    implementation = pd.to_datetime(proxy.effective)
    hidden = ledger.clock.eq("retrospective") & ledger.eligible.eq(1)
    wrong = (implementation != proxy.published) | (proxy.date > implementation)
    checks.check("policy proxies", len(proxy), hidden.sum() + wrong.sum(),
                 f"{proxy.clock.eq('effective').sum():,} effective-date and {proxy.clock.eq('calendar').sum():,} "
                 "calendar-matched actions wait for implementation. These dates can lag the announcement. "
                 "The replay verifies the stated convention and cannot recover the first tradable news time.")


def prefixes(checks):
    """Challenge the actual constructors with no history after a recognition cutoff."""
    from markets import drawdowns
    from fx_data import make_calendar
    from macro_data import turns
    from policy import get_events
    moves = moves_file()
    data = pd.read_csv(CACHE / "macro.csv", parse_dates=["date", "available"])
    rng = np.random.default_rng(SEED)
    bad = total = 0
    for category, amount in [("equity", 6), ("fx", 6), ("macro", 6), ("policy", 7)]:
        full = calendar(category)
        if "eligible" in full:
            full = full[full.eligible.eq(1)]
        if category == "macro":
            full = full[full.instrument.isin(data.series)]
        batch = full.iloc[rng.choice(len(full), amount, replace=False)]
        for e in batch.itertuples():
            for lag in (1, 0):
                cut = e.known - lag*ONE
                if category == "equity":
                    s = tape("markets")[e.instrument].loc[:cut].dropna()
                    rows = drawdowns(e.instrument, s, pd.Series(e.source, index=s.index), e.threshold)
                elif category == "fx":
                    rows = make_calendar(tape("fx")[e.instrument].loc[:cut])
                elif category == "macro":
                    x = data[data.series.eq(e.instrument) & data.available.le(cut)]
                    if e.instrument == "IP_CHN":
                        x = x[x.date.dt.month >= 3]
                    if len(x) < (13 if e.freq == "M" else 5):
                        rows = []
                    else:
                        rows = turns(x)[0].to_dict("records")
                else:
                    seg = int(e.episode.split(".")[1])
                    x = moves[moves.economy.eq(e.economy) & moves.segment.eq(seg)]
                    a = x.loc[x.clock.eq("open"), "date"].item()
                    info = x[x.move.ne(0) & x.published.le(cut)].sort_values("date")
                    rows = get_events(info, a, cut)
                present = any(row["event"] == e.event and pd.Timestamp(row["date"]) == e.date
                              and pd.Timestamp(row["known"]) <= cut for row in rows)
                total += 1
                bad += int(present != (lag == 0))
    checks.check("event prefixes", total, bad,
                 "Cut the input history a day before recognition and on recognition for 25 seeded events across four families.")


def support(checks):
    """Probe every long FX outage and every macro window in the input calendar."""
    import panel
    q = wide("fx")
    holes, bad = 0, 0
    for symbol in q:
        valid = q[symbol].dropna().index
        intervals = np.flatnonzero((valid[1:] - valid[:-1]).days > 7)
        for known in (True, False):
            mask = panel.support("", "fx", symbol, "peak", known)
            for i in intervals:
                start, end = valid[i], valid[i+1]
                bad += int(mask.loc[start+ONE:end-ONE].any())
                bad += int(panel.complete(mask, [start], [end])[0])
                holes += 1
    checks.check("FX blackout dates", holes, bad,
                 "Every gap over seven days tested on both clocks. Neither a gap nor a window across it is complete.")
    window = pd.read_csv(CACHE / "macro_support.csv", parse_dates=["date", "known"])
    bad, count = 0, 0
    for instrument, rows in window.groupby("series"):
        for known in (True, False):
            mask = panel.support("", "macro", instrument, "peak", known)
            dates = rows.loc[rows.eligible.eq(1) | (not known), "known" if known else "date"]
            bad += (~mask.reindex(dates, fill_value=False)).sum()
            count += len(dates)
    checks.check("macro support", count, bad, "A complete macro flank belongs to the appropriate support calendar.")


def seasonality(checks):
    """Matched calendar months can still differ in holiday and weekday content."""
    import holidays
    x = pd.read_csv(CACHE / "alt.csv", parse_dates=["date", "available"])
    a = x[x.series.isin(["kr_exp10", "kr_exp20"])].copy()
    calendar = holidays.country_holidays("KR", years=a.date.dt.year.unique().tolist(), language="en_US")
    lunar = {d.year: d for d, tag in calendar.items() if tag == "Korean New Year"}
    changed, unequal, seen, invalid = 0, 0, 0, 0
    for _, rows in a.groupby("series"):
        obs = set(rows.date)
        for r in rows.itertuples():
            d, prior = r.date, r.date - pd.DateOffset(years=1)
            if prior not in obs:
                continue
            now = pd.bdate_range(d.replace(day=1), d)
            base = pd.bdate_range(prior.replace(day=1), prior)
            festival = lambda t: t.replace(day=1).date() <= lunar[t.year] <= t.date()
            unequal += int(len(now) != len(base))
            changed += int(festival(d) != festival(prior))
            invalid += int(r.available <= d)
            seen += 1
    checks.check("Korea flash dates", seen, invalid,
                 f"Of {seen} Korean export flash YoY comparisons, {unequal} differ in weekday count and {changed} "
                 "include Lunar New Year on only one side. Month matching leaves that exposure.")


def universe(checks):
    """Inspect coverage before any filtering on evaluability or outcomes."""
    from altdata.registry import SERIES
    from snapshots import git
    ref = json.loads((ROOT / "revisions.json").read_text())["main"]
    source = git("show", ref+":site/altdata.js").decode()
    links = json.JSONDecoder().raw_decode(source.partition("const snapshots = ")[2].lstrip())[0]
    ids = {s["id"] for s in SERIES}
    mapping = pd.read_csv(ROOT / "alt_map.csv")
    declared = mapping[mapping.assignment.eq("A69")]
    names = ["a69_economy", "a69_indicator", "series", "a69_freq"]
    expected = {(a, b, k, freq) for a, b, k, *_, freq in links}
    actual = set(declared[names].itertuples(index=False, name=None))
    coverage = pd.read_csv(ROOT / "lead_coverage.csv")
    rows = coverage[coverage.origin.eq("alt")].set_index("series")
    releases = pd.read_csv(ROOT / "lead_calendar.csv.gz", parse_dates=["available"])
    strict = releases[releases.eligible.eq(1) & releases.series.isin(ids)]
    old = set(strict.series[strict.available.dt.year.between(2000, 2017)])
    recent = set(strict.series[strict.available.dt.year >= 2018])
    bad = len(ids ^ set(mapping.series)) + len(ids ^ set(rows.index))
    bad += rows.n_eligible.ne(strict.groupby("series").size().reindex(rows.index, fill_value=0)).sum()
    checks.check("A69 reuse", len(expected), len(expected ^ actual),
                 "Original economy, official indicator, source and frequency links compared with the pinned A69 tab.")
    both = sorted(old & recent)
    checks.check("alt survivorship", len(ids), bad,
                 f"{rows.n_usable.gt(0).sum()} of {len(ids)} tab series have usable windows and "
                 f"{strict.series.nunique()} have a strict window. Requiring a strict release in both eras "
                 f"leaves {len(both)} ({', '.join(both) or 'none'}) before market coverage and event-count filters.")


def vintages(checks):
    # Match numerator, denominator and date to actual downloaded ALFRED tables.
    raw = CACHE / "classic"
    first = pd.read_csv(raw / "first.csv")
    stamps, releases = {}, {}
    for file in sorted((raw / "vintage").glob("*.txt")):
        active = None
        for line in file.read_text().splitlines():
            if line.startswith("observation_date,"):
                name, day = line.partition(",")[2].split("_")
                active = name, f"{day[:4]}-{day[4:6]}-{day[6:8]}"
                stamps.setdefault(active, {})
            elif active and re.fullmatch(r"\d{4}-\d\d-\d\d,[\d.]+", line):
                ref, val = line.split(",")
                if val != ".":
                    stamps[active][ref] = float(val)
                    key = active[0], ref
                    releases[key] = min(releases.get(key, active[1]), active[1])
            else:
                active = None
    errors = 0
    for row in first.itertuples():
        archive = stamps.get((row.series, row.available), {})
        prior = str(int(row.date[:4])-1) + row.date[4:]
        errors += not (archive.get(row.date) == row.value and archive.get(prior) == row.base and
                       releases.get((row.series, row.date)) == row.available)
    checks.check("payrolls and permits", len(first), errors,
                 "First observed ALFRED stamp and both YoY legs checked in the same vintage.")
    raw = CACHE / "alt"
    history = {}
    for p in sorted((raw / "vintages").glob("*.csv")):
        with p.open() as f:
            rows = csv.reader(f)
            codes = [s.split("_") for s in next(rows)[1:]]
            for rec in rows:
                if rec:
                    for (series, stamp), val in zip(codes, rec[1:], strict=True):
                        if val not in ("", "."):
                            history[series, rec[0], stamp] = float(val)
    used = pd.read_csv(raw / "weekly_vintage.csv")
    errors, dual = 0, 0
    for row in used.itertuples():
        d, av = pd.Timestamp(row.date), pd.Timestamp(row.available)
        exact = history.get((row.series, row.date, av.strftime("%Y%m%d"))) == row.value
        path = raw / av.strftime("dol%m%d%y.txt")
        dol = False
        if path.exists():
            text = " ".join(path.read_text().replace("*", "").split()).lower()
            dol = av.strftime("%B %-d, %Y").lower() in text and f"{row.value:,}" in text
        dual += int(dol and exact)
        lag = (av-d).days - (7 if row.series == "CCSA" else 0)
        errors += not ((exact or dol) and 0 < lag < 7 and d.weekday() == 5)
    changes = pd.read_csv(raw / "weekly_audit.csv").groupby(["series", "date"]).value.nunique()
    checks.check("claims vintages", len(used), errors,
                 f"{dual:,} prints also match both DOL and ALFRED. {changes.gt(1).sum():,} reference weeks "
                 "by series have differing values across observed vintages.")


def positions(checks):
    stamps = pd.read_csv(CACHE / "positions.csv", parse_dates=["report_date", "release_date", "available"])
    raw = pd.read_csv(CACHE / "cot/clean.csv", dtype={"contract": str},
                      parse_dates=["report_date", "week_end", "release_date"])
    stamp_errors = (~stamps.report_date.lt(stamps.release_date) |
                    ~stamps.available.eq(stamps.release_date + ONE) | stamps.available.gt(END) |
                    (stamps.release_date - stamps.report_date).gt(14 * ONE) |
                    stamps.duplicated(["asset", "group", "available"]))
    annual = pd.read_csv(CACHE / "cot/timing.csv")
    estimated = annual.quality.str.contains("_est").sum()
    confirmed = annual.quality.str.contains("archive_match").sum()
    checks.check("CFTC labels", len(stamps), stamp_errors.sum(),
                 f"CFTC positions enter the day after recorded release. {estimated:,} of {len(annual):,} report dates "
                 f"use reconstructed schedules. {confirmed:,} release dates match archive headers.")
    week = pd.to_datetime(annual.set_index("report_date").week_end)
    week.index = pd.to_datetime(week.index)
    invalid, faults = 0, 0
    for who, records in stamps.groupby("group"):
        x = raw[raw.group.eq(who)]
        usd, shares, pub = basket(x)
        for (symbol, basis), labels in records.groupby(["asset", "basis"]):
            if basis == "direct":
                feed = x[x.asset.eq(symbol)].set_index("report_date")
                values, available = feed.net * feed.sign, feed.release_date
            elif basis == "relative_OI":
                legs = [symbol[:3], symbol[3:]]
                values = (shares[legs[0]] - shares[legs[1]]).dropna()
                available = pub[legs].max(axis=1)
            else:
                assert basis == "G10_USD"
                values, available = usd, pub.max(axis=1)
            q = pd.DataFrame(dict(value=values, published=available, wk=week)).dropna().sort_index()
            q = q.drop_duplicates("wk", keep="last")
            net = q.value.to_numpy()
            releases, weeks = q.published.to_numpy(), q.wk.to_numpy()
            labels = labels.sort_values("available")
            ids = q.index.get_indexer(labels.report_date)
            assert (ids >= 0).all()
            rank, sd = np.full(len(ids), np.nan), np.full(len(ids), np.nan)
            for j, i in enumerate(ids):
                if i < 155 or weeks[i] - weeks[i-155] != np.timedelta64(7*155, "D"):
                    continue
                block = net[i-155:i+1]
                less = np.count_nonzero(block < block[-1])
                equal = np.count_nonzero(block == block[-1])
                rank[j], sd[j] = (less + (equal-1)*.5) / 155, np.std(block, ddof=1)
                faults += int(releases[i-155:i+1].max() >= labels.available.iloc[j].to_datetime64())
            faults += np.count_nonzero(~np.isclose(rank, labels.percentile, atol=1e-12, rtol=0, equal_nan=True))
            # Enumerate each fresh entry, then search its own uninterrupted six-week path.
            gap = np.r_[True, np.diff(weeks[ids]) != np.timedelta64(7, "D")]
            zone = np.select([rank > .9, rank < .1], [1, -1])
            start = (zone != 0) & (gap | (zone != np.roll(zone, 1)))
            expected = np.zeros(len(zone))
            for i in np.flatnonzero(start):
                for j in range(i+1, min(i+7, len(zone))):
                    if start[j] or gap[j] or np.isnan(sd[j]):
                        break
                    top = i + np.argmax(zone[i] * net[ids[i:j]])
                    if zone[i] * (net[ids[top]] - net[ids[j]]) >= .5 * sd[top]:
                        expected[j] = zone[i]
                        break
            invalid += np.count_nonzero(expected != labels.unwind.to_numpy())
    checks.check("CFTC unwind", len(stamps), invalid,
                 f"Recovered {stamps.unwind.ne(0).sum():,} unwind starts from observable fresh extremes and "
                 "half a rolling standard deviation within six uninterrupted reports.")
    checks.check("CFTC ranks", len(stamps), faults,
                 "Direct, cross and USD ranks rebuilt from 156 consecutive weeks. Every release must precede use.")
    iv = pd.read_csv(CACHE / "iv.csv", parse_dates=["available", "ref"])
    faults = sum((iv.ref >= iv.available) | (iv.available > END))
    for _, h in iv.groupby("symbol"):
        values = h.iv.to_numpy()
        for i, cut in enumerate(h.cut):
            faults += int(pd.notna(cut) if i < 12 else
                          not np.isclose(cut, np.quantile(values[i-12:i], .8), rtol=1e-12))
    checks.check("IV clock", len(iv), faults,
                 "Prior 12 archived marks only. The monthly publication assumption is separate from the trade date.")


def basket(x):
    """Price all contract legs on or before the report and return the two basket inputs."""
    from positioning import specs
    fx_panel = tape("fx")
    legs, assets, shares = {}, {}, {}
    for code, contract, size, _, reciprocal in specs():
        leg = x[x.contract == contract].set_index("report_date").sort_index()
        symbol, = leg.asset.unique()
        series = fx_panel[symbol].dropna()
        quote = series.asof(leg.index)
        age = leg.index - series.index.to_series().asof(leg.index)
        multiplier = quote if symbol.endswith("USD") else 1 / quote
        assert bool(reciprocal) == bool(symbol.endswith("USD"))
        legs[code] = (-leg.net * size * multiplier).where(age <= 4*ONE)
        shares[code] = leg.net / leg.oi
        assets[code] = leg.release_date
    return pd.DataFrame(legs).dropna().sum(axis=1), pd.DataFrame(shares), pd.DataFrame(assets)


def aggregate(checks):
    """Check simultaneous stabilisations separately from the position construction."""
    p = pd.read_csv(CACHE / "positions.csv", parse_dates=["report_date", "available"])
    observed = p[(p.asset == "USD7") & (p.group == "lev")].sort_values("report_date")
    index = observed.set_index("available")
    eq, joint = calendar("equity"), calendar("crowded")
    eq = eq[(eq.family == "equity10") & (eq.event == "stabilisation") &
            eq.peak_to_trough_sessions.between(21, 42)]
    cutoff = pd.DatetimeIndex([pd.offsets.BDay().rollback(t) for t in eq.date])
    z = index.reindex(cutoff, method="ffill")
    fresh = (cutoff - z.report_date) <= 14*ONE
    expected = set(eq.loc[(fresh & (z.percentile > .8)).to_numpy(), "episode"])
    actual = set(joint.episode)
    dates = pd.DatetimeIndex(joint.date.unique()).sort_values()
    clusters = 1 + np.count_nonzero(dates[1:] > dates[:-1] + pd.offsets.BDay(40))
    checks.check("crowding overlap", len(eq), len(expected ^ actual),
                 f"{len(actual)} qualifying index observations fall on {len(dates)} dates. Chaining dates within "
                 f"40 weekdays gives {clusters} clusters across all indices. SPX contributes "
                 f"{joint.instrument.eq('SPX').sum()} observations. The estimates keep indices separate.")


def regime_clocks(checks):
    """Challenge the timing of both daily and weekly masks without using pairwise returns."""
    labels = pd.read_csv(CACHE / "c01_regimes.csv", index_col="date", parse_dates=["date"])
    cut = (labels.index + pd.Timedelta(hours=17)).tz_localize("America/New_York").tz_convert("UTC")
    valid, bad = 0, 0
    for col in labels.filter(regex="_available_utc$"):
        clock = pd.to_datetime(labels[col], utc=True)
        bad += (clock > cut).sum() + (labels[col.removesuffix("_available_utc")].notna() & clock.isna()).sum()
        valid += clock.notna().sum()
    checks.check("C01 timestamp", valid, bad,
                 "Converted the New York cutoff across both offsets. No C01 regime can use a later record.")
    positions = pd.read_csv(CACHE / "positions.csv", parse_dates=["report_date", "available"])
    iv = pd.read_csv(CACHE / "iv.csv", parse_dates=["available", "ref"])
    eligible, bad, expiries = 0, 0, 0
    for file in sorted((CACHE / "states").glob("*.csv")):
        symbol, freq = file.stem.split("_")
        mask = pd.read_csv(file, index_col="date", parse_dates=["date"])
        t = mask.index
        observed = tape("fx")[symbol].dropna().index
        periods = observed[observed.weekday == 4] if freq == "W" else observed
        gap = pd.Timedelta(days=7) if freq == "W" else pd.offsets.BDay(1)
        bad += len(t.symmetric_difference(periods[(periods-gap).isin(periods)]))
        eligible += len(t)
        for group in ("nc", "lev", "am"):
            p = positions[positions.group.eq(group)]
            q = p[p.asset.eq(symbol)]
            if q.percentile.notna().sum() == 0 and symbol.startswith("USD"):
                q = p[p.asset.eq("USD7")]
            release = q.set_index("available").sort_index()
            recent = release.reindex(t, method="ffill")
            ok = ((t - recent.report_date) <= 14*ONE) & recent.percentile.notna()
            for tag, side in [("long", 1), ("short", -1)]:
                dates = release.index[release.unwind.eq(side)]
                last = pd.Series(dates, index=dates).reindex(t, method="ffill")
                live = (t - last) < 42*ONE
                extreme = recent.percentile.gt(.9) if side > 0 else recent.percentile.lt(.1)
                for field, source in [("90" if side > 0 else "10", extreme), ("_exit", live)]:
                    expected = source.astype(float).where(ok)
                    expiries += (~np.isclose(mask[group+"_"+tag+field], expected, equal_nan=True)).sum()
        v = iv[iv.symbol.eq(symbol)].set_index("available").sort_index().reindex(t, method="ffill")
        # Include the month-end release horizon as well as the trade date's age.
        quotes = iv[iv.symbol.eq(symbol)].available
        published = pd.Series(quotes.to_numpy(), index=quotes).reindex(t, method="ffill")
        good = (t-published <= 30*ONE) & (t-v.ref <= 45*ONE) & v.cut.notna()
        for tag, high in [("hi", v.iv > v.cut), ("lo", v.iv <= v.cut)]:
            expiries += (~np.isclose(mask["iv_"+tag], high.astype(float).where(good), equal_nan=True)).sum()
    checks.check("FX support", eligible, bad,
                 "Each pair uses adjacent weekday or Friday endpoints. A missing endpoint removes the return.")
    checks.check("position expiry", eligible, expiries,
                 "Checked release and stale-date limits on every CFTC and IV state, including the USD basket fallback.")


def synthetic(checks):
    """Demonstrate the distinction between a variance shock and joint truncation."""
    import association as study
    from extremes import normal_tail
    import turning
    from scipy.stats import norm
    from scipy.integrate import quad
    rng = np.random.default_rng(SEED)
    errors = 0
    for n in (7, 22, 61, 257, 1200):
        x = rng.normal(size=n)
        y = .45*x+rng.normal(size=n)
        rows = study.moments(x, y)
        mask = rng.random(n) > .75
        expected = np.array([rows[np.roll(mask, k)].sum(axis=0) for k in study.shifts(n)[:10]])
        errors += np.count_nonzero(~np.isclose(expected, study.rotated(rows, mask)[:10], atol=1e-9))
    checks.check("circular shift", 50, errors,
                 "Brute-force rotations checked against the FFT on odd and even synthetic panels.")
    # Independent analytical pivot in the one-factor scaling model.
    base = .6
    ratio = np.array([.25, .5, 2., 4., 10.])
    raw = base*np.sqrt(ratio)/np.sqrt(base*base*ratio + (1-base*base))
    errors = np.count_nonzero(~np.isclose(study.adjust(raw, ratio, 1.), base, atol=1e-12))
    checks.check("variance shock", len(ratio), errors,
                 "A linear one-factor model with stable residual risk recovers the original coefficient after adjustment.")
    # Fixed Gaussian dependence, with exact upper-tail moments by quadrature.
    def direct(r, mass):
        bound = norm.ppf(1-mass)
        sigma = np.sqrt(1-r**2)
        def weight(t):
            return norm.pdf(t)*norm.sf((bound-r*t)/sigma)
        def integral(h):
            return quad(h, bound, np.inf, epsabs=1e-12)[0]
        prob = integral(weight)
        mean = integral(lambda t: t*weight(t))/prob
        var = integral(lambda t: t*t*weight(t))/prob - mean**2
        cov = integral(lambda t: r*t*t*weight(t) + t*sigma*norm.pdf(t)*
                       norm.pdf((bound-r*t)/sigma))/prob - mean**2
        partial = cov/var
        return partial, partial/np.sqrt(var + (1-var)*partial**2), prob

    grid = [(r, mass) for mass in (.1, .2) for r in (-.6, -.2, 0, .2, base)]
    errors = sum(not np.allclose(direct(*p), normal_tail(*p), atol=1e-8, rtol=1e-7) for p in grid)
    partial, corrected, _ = direct(base, .2)
    checks.check("joint truncation", len(grid), errors,
                 f"For constant Gaussian ρ={base:.2f}, selecting both upper quintiles gives {partial:.3f}, "
                 f"or {corrected:.3f} after variance correction. Direct integration verifies this reference.")
    # Dense overlaps, exact window endpoints, and fixed dates in the synthetic null.
    errors = 0
    for n in range(1, 16):
        cols = turning.sample_index(rng, n+3, n)
        errors += np.count_nonzero(np.diff(np.sort(cols, axis=1), axis=1) <= 0)
        errors += np.count_nonzero((cols < 0) | (cols >= n+3))
        events = cols * 42
        fixed = np.array([480])
        alarms = np.array([-271, -270, -60, -30, -29, 210, 240, 450, 451, 800])
        dates = np.column_stack([events, np.broadcast_to(fixed, (len(cols), 1))])
        delta = dates[:, None, :] - alarms[None, :, None]
        mean = (~((delta >= 30) & (delta <= 270)).any(axis=2)).sum(axis=1).mean()
        errors += not np.isclose(mean, turning.null_failures(alarms, fixed, events))
    checks.check("overlapping null", 15*len(cols), errors,
                 "Synthetic matched subsets without replacement. Recounted missed alarms at both boundaries "
                 "and across overlapping dates, including a fixed event.")


def lead_clocks(checks):
    """Examine every admitted seven-month history, including all transformed denominators."""
    wide_inputs = []
    for stem in ["alt", "classic", "macro", "china_orders"]:
        q = pd.read_csv(CACHE / f"{stem}.csv", parse_dates=["date", "available"], float_precision="round_trip")
        wide_inputs.append(q)
    x = pd.concat(wide_inputs, ignore_index=True)
    x = x[(x.available <= END) & (x.date.dt.to_period("M") < END.to_period("M"))].copy()
    x["month"] = x.date.dt.to_period("M")
    x["live"] = x.vintage.ne("prelaunch")
    release = x.groupby(["series", "month"]).agg(
        available=("available", "max"), vintage=("eligible", "min"), raw=("value", "mean"), live=("live", "min"))
    book = pd.read_csv(CACHE / "lead_panel.csv", parse_dates=["month", "available"], float_precision="round_trip")
    labels = pd.read_csv(CACHE / "lead_registry.csv").drop_duplicates("series").set_index("series")
    errors, eligible, directions, seen, simultaneous = 0, 0, 0, 0, 0
    for key, g in book[book.usable].groupby("series"):
        spec = labels.loc[key]
        a = release.loc[key].copy()
        if spec.freq != "M":
            a["available"] = np.maximum(a.available, (a.index + 1).start_time)
        months = pd.PeriodIndex(g.month, freq="M")
        # Explicit lookups for every required reference month and release.
        windows = [a.reindex(months - i) for i in range(7)]
        simultaneous += g.available.duplicated().sum()
        simultaneous += np.count_nonzero(~np.stack([w.live.to_numpy() for w in windows], axis=1).all(axis=1))
        left = np.stack([w.raw.to_numpy() for w in windows], axis=1)
        if spec["transform"] in ("yoy", "delta"):
            windows.extend(a.reindex(months - i - 12) for i in range(7))
            right = np.stack([w.raw.to_numpy() for w in windows[7:]], axis=1)
            left = left - right if spec["transform"] == "delta" else 100*(left/right - 1)
        releases = np.stack([w.available.to_numpy() for w in windows], axis=1)
        allowed = np.stack([w.vintage.to_numpy() for w in windows], axis=1)
        errors += np.count_nonzero(releases.max(axis=1) != g.available.to_numpy())
        eligible += np.count_nonzero((allowed.min(axis=1) == 1) != g.eligible.to_numpy())
        averages = np.lib.stride_tricks.sliding_window_view(left*spec.orientation, 3, axis=1).mean(axis=2).round(10)
        feature = averages[:, 2]
        flanks = averages[:, [0, 1, 3, 4]]
        vote = np.select([feature < flanks.min(axis=1), feature > flanks.max(axis=1)], [1, -1])
        directions += np.count_nonzero(vote != g.direction.to_numpy())
        seen += len(g)
    checks.check("release maxima", seen, errors, "Looked up all seven input months and all applicable YoY base months.")
    checks.check("vintage exclusion", seen, eligible,
                 f"{(~book.loc[book.usable, 'eligible']).sum():,} usable rows excluded from walk-forward use.")
    checks.check("equal observations", seen, directions,
                 "Independent three-month means with ties at 10 decimals. A tied centre cannot turn.")
    checks.check("batch releases", seen, simultaneous,
                 "Only one update per series on a publication date. No prelaunch month in a seven-month path.")
    archive = pd.read_csv(ROOT / "lead_calendar.csv.gz", parse_dates=["month", "available"])
    claimed = book[book.usable][list(archive)].copy()
    claimed["eligible"] = claimed.eligible.astype(int)
    mismatch = claimed.merge(archive, how="outer", indicator=True, validate="1:1")._merge.ne("both")
    checks.check("release archive", len(claimed), mismatch.sum(),
                 "The dated decision tape includes every usable update and retains release and vintage fields.")


def phases(checks):
    """Re-expand the published phase changes. Challenge every fallback and age limit."""
    from panel import EURO, LOCAL
    q = pd.read_csv(ROOT / "phase_changes.csv.gz", parse_dates=["date"], keep_default_na=False)
    daily = pd.read_csv(CACHE / "policy.csv", parse_dates=["date"])
    daily = daily[daily.eligible.eq(1)].pivot(index="date", columns="economy", values="phase")
    inputs = pd.read_csv(CACHE / "macro.csv", parse_dates=["date", "available"])
    inputs = inputs[inputs.eligible.eq(1) & inputs.freq.eq("M")].copy()
    inputs["mon"] = inputs.date.dt.to_period("M")
    previous = inputs[["series", "mon", "available", "value"]].copy()
    previous["mon"] += 3
    qtr = inputs.merge(previous, how="left", on=["series", "mon"], suffixes=("", "_prev"), validate="1:1")
    px = tape("markets")
    release = tape("markets_available")
    dates = pd.date_range(q.date.min(), END)
    tested, bad = 0, 0

    def available_direction(code, av, value, days):
        d = pd.DataFrame(dict(av=np.asarray(av), v=np.asarray(value)))
        z = d.drop_duplicates("av", keep="last").set_index("av").sort_index().v
        v = z.reindex(dates, method="ffill", tolerance=days*ONE)
        return v.map({1: code+"+", -1: code+"-"})

    for country, g in q.groupby("economy"):
        owner = daily.reindex(index=dates, columns=[country])[country]
        if country in EURO:
            common = daily.EMU.reindex(dates)
            owner = owner.where(dates < common.first_valid_index(), common)
        state = "CB_" + owner
        _, equity, _ = LOCAL[country]
        if equity:
            s = px[equity].dropna()
            av = pd.to_datetime(release[equity].reindex(s.index))
            age = s.index.to_series().diff(126)
            delayed = av - s.index
            keep = age.le(220*ONE) & delayed.dt.days.between(0, 7)
            bad += int((av.shift(126)[keep] > av[keep]).sum())
            state = available_direction("EQ", av[keep], np.sign(s.diff(126)[keep]), 10).fillna(state)
        for kind in ("PMI", "IP", "CLI"):
            x = qtr[qtr.series.eq(kind + "_" + country)].sort_values("date")
            if len(x):
                av = x[["available", "available_prev"]].max(axis=1)
                bad += int((av > x.available).sum())
                state = available_direction(kind, av, np.sign(x.value-x.value_prev), 75).fillna(state)
        observed = g.set_index("date").phase.reindex(dates, method="ffill")
        bad += state.fillna("").ne(observed).sum()
        tested += len(dates)
    checks.check("phase clocks", tested, bad,
                 "Daily cycle labels rebuilt from both available macro legs, then local closes and eligible policy. "
                 "Scoring uses the preceding day.")


@lru_cache(None)
def tape(stem):
    return wide(stem)


@lru_cache(None)
def actions(symbol, method):
    """Independent MA5/A58 reconstruction from rolling arrays and dated quotes."""
    source = next(k for k in ("markets", "fx", "fx_other") if symbol in tape(k))
    s = tape(source)[symbol].loc[:END].dropna()
    t = s.index
    when = (pd.to_datetime(tape("markets_available")[symbol].reindex(t)) if source == "markets"
            else t.to_series())
    assert when.notna().all() and (when >= t).all()
    n = 6 if method == "MA5" else 36
    window = lambda x: np.lib.stride_tricks.sliding_window_view(np.asarray(x), n)
    q = window(s)
    ready = window(when).max(axis=1)
    ok = np.diff(window(t), axis=1).max(axis=1) <= np.timedelta64(7, "D")
    ok &= ready <= np.asarray(t[n-1:]) + np.timedelta64(7, "D")
    ok &= ready <= END.to_datetime64()
    # Discard an old print if any newer observation was available by this date.
    ok[:-1] &= ready[:-1] < np.minimum.accumulate(when.to_numpy()[::-1])[::-1][n:]

    def side(a, b):
        tolerance = 1e-12 * np.maximum(1, np.maximum(np.abs(a), np.abs(b)))
        return np.where(abs(a-b) <= tolerance, 0, np.sign(a-b))

    sma = lambda k, j: q[:, n-k-j:n-j].mean(axis=1)
    cross = [side(q[:, -j-1], sma(5, j)) for j in (0, 1)]
    if method == "MA5":
        direction = np.where(cross[0]*cross[1] <= 0, cross[0], 0)
    else:
        trend = [side(sma(5, j), sma(35, j)) for j in (0, 1)]
        ok &= (trend[0] != 0) & (trend[1] != 0)
        basis = []
        for field in ["low", "high"]:
            if source == "fx_other":
                basis.append(np.full_like(q, np.nan))
            else:
                basis.append(window(tape(source+"_"+field)[symbol].reindex(t)))
        low, high = basis
        use = ((low <= q) & (q <= high))[:, -7:-1].all(axis=1)
        if method.endswith("_C"):
            ok &= ~use
            low = high = q
        else:
            ok &= use
        states = []
        for j in (0, 1):
            bottom = low[:, n-6-j:n-1-j].min(axis=1)
            top = high[:, n-6-j:n-1-j].max(axis=1)
            broke = np.where(trend[j] > 0, q[:, -1-j] < bottom, q[:, -1-j] > top)
            states.append(np.select([trend[j]*cross[j] >= 0, broke], [0, 2], default=1))
        level = int(method[1])
        fires = (states[0] == level) & (states[1] < level) & (trend[0] == trend[1])
        direction = np.where(fires, -trend[0], 0)
    return pd.Series(direction[ok], index=pd.DatetimeIndex(ready[ok])).sort_index()


def null_mean(labels, success, selected, empirical):
    """Analytical expectation and Monte Carlo uncertainty of matched-subset precision."""
    expected = variance = 0.
    for label in np.unique(labels[selected]):
        mask = labels == label
        N, n = mask.sum(), selected[mask].sum()
        p = success[mask].mean()
        expected += n*p
        if N > 1:
            variance += n*p*(1-p)*(N-n)/(N-1)
    return abs(empirical * selected.sum() - expected) <= 6*np.sqrt(variance/1000) + 1e-5


def day_gap(later, earlier):
    a, b = np.asarray(later, dtype="datetime64[D]"), np.asarray(earlier, dtype="datetime64[D]")
    return (a[:, None] - b[None, :]).astype(int)


def ledger(checks):
    """Check that price-action dates were preserved on both sides of recognition."""
    keys = ["family", "instrument", "event", "date", "known"]
    led = pd.read_csv(ROOT / "confirmation_timing.csv.gz", keep_default_na=False,
                      parse_dates=["date", "known"], dtype={"all_date_d": str, "all_known_d": str})
    source = pd.concat([calendar(k) for k in ("policy", "macro", "equity", "fx")], ignore_index=True)
    expected = source.set_index(keys).eligible.fillna(1)
    observed = led.set_index(keys).eligible
    errors = expected.index.difference(observed.index).size
    errors += np.count_nonzero(expected.reindex(observed.index).to_numpy() != observed.to_numpy())
    errors += np.count_nonzero(led.groupby(["economy"] + keys).desk.nunique() != 8)
    checks.check("desk clocks", len(led), errors,
                 "All event dates, recognition dates and eligibility fields checked against the timing ledger.")
    scores = led[led.proxy.ne("") & ~led.desk.str.startswith("TL1")]
    n, bad = 0, 0
    for (symbol, method, sign), g in scores.groupby(["proxy", "desk", "direction"]):
        stream = actions(symbol, method)
        days = stream.index.to_numpy(dtype="datetime64[D]").astype(int)
        fires = days[stream.to_numpy() == sign]
        n += len(g)
        for target in ("date", "known"):
            t = g[target].to_numpy(dtype="datetime64[D]").astype(int)
            lo, mid, hi = np.searchsorted(fires, [t-63, t, t+64])
            a, b, c = np.searchsorted(days, [t-63, t, t+64])
            ok = (g["obs_pre_"+target] == b-a) & (g["obs_from_"+target] == c-b)
            ok &= (g["n_pre_"+target] == mid-lo) & (g["n_from_"+target] == hi-mid)
            offsets = ["|".join(map(str, fires[i:j]-u)) for i, j, u in zip(lo, hi, t, strict=True)]
            ok &= g["all_"+target+"_d"].eq(offsets)
            bad += int((~ok).sum())
    checks.check("price offsets", 2*n, bad,
                 "Rebuilt every MA5 and A58 offset and observation count around both timestamps for available proxies.")


def turning_points(checks):
    """Recount both denominators from direct date differences and daily coverage."""
    from turning import support_alarm

    fields = ["economy", "family", "instrument", "event", "series", "period"]
    x = pd.read_csv(CACHE / "turning_point_table.csv")
    x = x[(x.n_events > 0) & (x.n_turns > 0)].sort_values(fields)
    rows = x.iloc[np.random.default_rng(SEED).choice(len(x), size=25, replace=False)]
    leads = pd.read_csv(ROOT / "lead_calendar.csv.gz", parse_dates=["available"])
    phases = pd.read_csv(ROOT / "phase_changes.csv.gz", parse_dates=["date"], keep_default_na=False)
    events = pd.concat([calendar(k) for k in ("equity", "fx", "macro", "policy")], ignore_index=True)
    missed, extra, repeats, observed = 0, 0, 0, 0
    for r in rows.itertuples():
        a, b = pd.Timestamp("1900-01-01"), END
        if r.period == "2000-17":
            a, b = pd.Timestamp("2000-01-01"), pd.Timestamp("2017-12-31")
        if r.period == "2018+":
            a = pd.Timestamp("2018-01-01")
        strict = r.period == "strict"
        key = (r.economy, r.family, r.instrument, r.event)
        phase = phases[phases.economy == r.economy].set_index("date").phase.sort_index()
        turns = events[(events.instrument == r.instrument) & (events.family == r.family) &
                       (events.event == r.event) & events.date.between(a, b)]
        pub = leads[leads.series == r.series]
        ok = len(turns) == r.n_calendar
        if strict:
            turns = turns[turns.eligible.fillna(1).eq(1)]
            pub = pub[pub.eligible.eq(1)]
        dates = pd.DatetimeIndex(turns.date)
        lag = day_gap(dates, pub.available)
        window = (lag >= 30) & (lag <= 270)
        enough = window.sum(axis=1) >= 7
        eligible = enough & phase.reindex(dates - ONE, method="ffill", fill_value="").ne("").to_numpy()
        sign = -1 if r.event in {"first_cut", "second_cut", "penultimate_hike", "last_hike", "peak"} else 1
        if r.family == "fx" and r.instrument.startswith("USD"):
            sign *= -1
        aligned = pub.direction.to_numpy() == sign
        select = window & aligned[None, :]
        ages = np.where(select, lag, 9999).min(axis=1)
        ages = ages[eligible & (ages < 9999)]
        ok &= (sign == r.direction and enough.sum() == r.n_released and eligible.sum() == r.n_events and
               len(ages) == r.n_hit and np.isclose(len(ages)/eligible.sum(), r.hit_rate, atol=1e-6))
        if len(ages):
            ok &= (ages.min() == r.lead_min and ages.max() == r.lead_max and np.median(ages) == r.lead_median)
        dates_ok = support_alarm(key, strict)
        mature = pub.available[aligned & pub.available.between(a, b-270*ONE)]
        complete = [d for d in mature if dates_ok.reindex(
            pd.date_range(d + 30*ONE, d + 270*ONE), fill_value=False).all()]
        distance = day_gap(dates, complete)
        covered = (distance >= 30) & (distance <= 270)
        failures = (~covered.any(axis=0)).sum()
        ok &= (len(complete) == r.n_turns and failures == r.n_false and
               np.isclose(failures/len(complete), r.false_alarm, atol=1e-6))
        missed += int(not ok)
        extra += int((covered.sum(axis=0) > 1).sum())
        repeats += int((select[eligible].sum(axis=1) > 1).sum())
        observed += len(complete)
    checks.check("25 alarm replays", len(rows), missed,
                 f"Checked direct lags, previous-day phase and every date of mature windows on the study support. "
                 f"{extra:,} of {observed:,} alarms covered multiple dates. {repeats:,} events had multiple prior turns.",
                 rows[fields])


def confirmation(checks):
    """Seeded release and overlap challenge, independent of confirmation.py."""
    import panel
    f = pd.read_csv(CACHE / "confirmation.csv")
    cols = ["economy", "family", "instrument", "event", "proxy", "period", "desk", "series"]
    f = f[f.n_plus.gt(0)].sort_values(cols).reset_index(drop=True)
    rows = f.iloc[np.random.default_rng(SEED).choice(len(f), size=25, replace=False)]
    leads = pd.read_csv(ROOT / "lead_calendar.csv.gz", parse_dates=["available"])
    phases = pd.read_csv(ROOT / "phase_changes.csv.gz", parse_dates=["date"], keep_default_na=False)
    events = pd.concat([calendar(k) for k in ("equity", "fx", "macro", "policy")], ignore_index=True)
    events = events[events.eligible.fillna(1).eq(1)]
    missed, null_errors, repeats, fire_n, guarded = 0, 0, 0, 0, 0
    for r in rows.itertuples():
        support = panel.support(r.economy, r.family, r.instrument, r.event, known=True)
        allowed = support.iloc[::-1].rolling(64).sum().eq(64)
        early = r.period == "2000-17"
        a, b = (pd.Timestamp("2000-01-01"), pd.Timestamp("2017-12-31")) if early else (
            pd.Timestamp("2018-01-01"), END)
        candidates = actions(r.proxy, r.desk).loc[a:b-63*ONE]
        use = allowed.reindex(candidates.index, fill_value=False)
        candidates = candidates[use]
        changes = phases[phases.economy.eq(r.economy)].set_index("date").phase.sort_index()
        phase = changes.reindex(candidates.index - ONE, method="ffill", fill_value="").to_numpy()
        pub = leads[(leads.series == r.series) & leads.eligible.eq(1)]
        sign = -r.direction if r.proxy.startswith("USD") and len(r.proxy) == 6 else r.direction
        arrivals = pd.DatetimeIndex(pub.available.unique())
        votes = pd.DatetimeIndex(pub.loc[pub.direction == sign, "available"].unique())
        t = candidates.index
        late, selected = day_gap(t, arrivals), day_gap(t, votes)
        valid = (phase != "") & (((late >= 30) & (late <= 270)).sum(axis=1) >= 7)
        yes = ((selected >= 30) & (selected <= 270)).any(axis=1)[valid]
        fired = (candidates.to_numpy()[valid] == r.direction)
        both = fired & yes
        t = t[valid]
        m = events[(events.instrument == r.instrument) & (events.family == r.family) &
                   (events.event == r.event)].known
        delta = day_gap(m, t).T
        within = (delta > 0) & (delta <= 63)
        success = within.any(axis=1)
        count = within.any(axis=0).sum()
        ok = (r.n_events == count and r.n_days == m[within.any(axis=0)].nunique() and r.n_eligible == len(t))
        for suffix, subset in [("", fired), ("_plus", both)]:
            n, hits = subset.sum(), success[subset].sum()
            ok &= n == getattr(r, "n"+suffix) and hits == getattr(r, "n"+suffix+"_hit")
            if n:
                ok &= np.isclose(1-hits/n, getattr(r, "false_alarm"+suffix), atol=1e-6)
            if count:
                ok &= np.isclose(within[subset].any(axis=0).sum()/count, getattr(r, "hit_rate"+suffix), atol=1e-6)
        missed += int(not ok)
        repeats += (within[fired].sum(axis=0) > 1).sum()
        fire_n += int(fired.sum())
        guarded += int(both.sum())
        strata = np.array([f"{p}|{month}" for p, month in zip(phase[valid], t.month, strict=True)])
        null_errors += int(not null_mean(strata, success, fired, r.desk_null_precision))
        null_errors += int(not null_mean(strata[fired], success[fired], yes[fired], r.placebo_precision))
    checks.check("25 release replays", len(rows), missed,
                 f"Independent price clocks and [30, 270] day lag filter. {fire_n:,} baseline fires, "
                 f"{guarded:,} with prior releases. {repeats:,} event instances had multiple preceding fires.", rows[cols])
    checks.check("confirmation matching", 2 * len(rows), null_errors,
                 "Compared simulated precision with the exact month × phase expectation within six Monte Carlo SE.")


GRIDS = {
    "turning_point_table": ("economy", "family", "instrument", "event", "series", "period"),
    "confirmation": ("economy", "family", "instrument", "event", "proxy", "direction", "period", "desk", "series"),
    "tail_corr": ("series", "economy", "kind", "target", "window"),
    "fx_regime_corr": ("pair", "freq", "driver", "regime"),
    "stabilisation": ("pair", "equity", "comparison", "sessions"),
}


def receipt(checks):
    from snapshots import git
    opened = json.loads((ROOT / "analysis_start.json").read_text())
    body = (ROOT / "manifest.json").read_bytes()
    sealed = json.loads(body)
    bad = hashlib.sha256(body).hexdigest() != opened["manifest_sha256"]
    for name, expected in sealed["sha256"].items():
        old = git("show", opened["freeze_commit"]+":research/c08/"+name)
        bad += int(old != (ROOT/name).read_bytes() or hashlib.sha256(old).hexdigest() != expected)
    first = min((CACHE / (stem+".csv")).stat().st_mtime for stem in GRIDS)
    bad += int(not pd.Timestamp(sealed["sealed_utc"]).timestamp() < pd.Timestamp(opened["opened_utc"]).timestamp() < first)
    checks.check("freeze receipt", len(sealed["sha256"]), bad,
                 "Re-read every calendar and the definitions at the freeze commit. Both receipts precede all raw grids.")


def correlations(checks):
    for name in ("tail_corr", "fx_regime_corr"):
        x = pd.read_csv(CACHE / (name + ".csv"), low_memory=False)
        ok = (x.n <= x.n_full) & (x.n >= 0) & x.fr.isna().eq(x.r.isna())
        ok &= x.r.isna() | ((x.n >= 3) & x.r.abs().le(1) & x.fr.abs().le(1) & x.var_ratio.gt(0))
        adjusted = x.r / np.sqrt(1 + (x.var_ratio-1)*(1-x.r**2))
        for expected, actual in [(adjusted, x.fr), (adjusted-x.r_full, x.fr_diff), (x.r-x.r_full, x["diff"])]:
            ok &= np.isclose(expected, actual, rtol=1e-9, atol=1e-9, equal_nan=True)
        if name == "fx_regime_corr":
            ok &= (x.n <= x.n_all) & (x.n_strict <= x.n)
        checks.check(name + " moments", len(x), (~ok).sum(),
                     "Checked nesting, bounds and exact raw and adjusted differences wherever defined.")


def overlap(checks):
    x = pd.read_csv(CACHE / "stabilisation.csv")
    prices = tape("fx")
    changed = 0
    joint = x[x.comparison.eq("joint")]
    conditional = x[x.comparison.eq("joint_vs_unstretched")]
    audited = x[x.comparison.isin(["joint", "joint_vs_unstretched"])]
    cases = calendar("crowded").groupby("instrument").size()
    admitted = audited.equity.map(cases).fillna(0)
    window_count = audited.n + audited.n_unmatched + audited.n_no_phase + audited.n_overlap
    bad = (admitted.ne(audited.n_calendar) | (audited.n_raw > admitted) | window_count.ne(audited.n_raw))
    checks.check("joint concentration", len(audited), bad.sum(),
                 f"Joint cells have at most {joint.n.max()} matched events. {joint.n.eq(0).sum():,} empty, "
                 f"{joint.n.eq(1).sum():,} singletons and {joint.n.eq(2).sum():,} with two. "
                 f"{joint.p.lt(.05).sum():,} nominal p values below 5% cannot establish breadth. "
                 f"{conditional.n.eq(0).sum():,} of {len(conditional):,} comparisons against stabilisations "
                 "without stretched USD positioning are empty.")
    for row in x[x.n.gt(0)].itertuples():
        s = prices[row.pair].dropna()
        dates = pd.DatetimeIndex(pd.to_datetime(row.matched_dates.split("|")))
        i = s.index.get_indexer(dates)
        end = i + row.sessions
        ok = ((i >= 0).all() and (np.diff(i) >= row.sessions).all() and len(i) == row.n and
              (end < len(s)).all())
        if ok:
            moves = 100 * (np.log(s.to_numpy()[end]) - np.log(s.to_numpy()[i]))
            ok &= np.isclose(moves.mean(), row.obs, atol=1e-9, rtol=1e-9)
        changed += int(not ok)
    checks.check("forward overlap", x.n.gt(0).sum(), changed,
                 f"Mapped each matched entry back to its FX tape and recomputed forward returns. "
                 f"{int(x.n_overlap.sum()):,} overlapping case windows dropped across all cells, including repeated horizons.")


def published(checks, digits):
    from scipy.stats import false_discovery_control
    raw_p = [pd.read_csv(CACHE / (name+".csv"), usecols=["p"], float_precision="round_trip").p
             for name in GRIDS]
    adjusted = false_discovery_control(pd.concat(raw_p).fillna(1.).to_numpy(), method="bh")
    offset, errors = 0, 0
    for name, key in GRIDS.items():
        def table(folder):
            x = pd.read_csv(folder / (name+".csv"), float_precision="round_trip", low_memory=False)
            return x.set_index(list(key), verify_integrity=True)
        full, shown = table(CACHE), table(ROOT).sort_index()
        full["q"] = adjusted[offset:offset+len(full)]
        offset += len(full)
        full.sort_index(inplace=True)
        if not full.index.equals(shown.index):
            raise ValueError("Published key mismatch for " + name)
        errors += np.count_nonzero((full.q <= .10) != shown.bh10)
        invalid = shown.status.ne(STUDY).to_numpy()
        metrics = full.select_dtypes("number").columns.intersection(shown.columns)
        for field in metrics:
            a, b = full[field], shown[field]
            if field == "gauss_n":
                tiny = a.lt(0)
                ok = a.ge(-1e-12) & full.n.eq(0) & full.p.isna() & b.eq(0)
                checks.check("Gaussian counts", a.count(), (tiny & ~ok).sum() + b.lt(0).sum(),
                             f"{tiny.sum()} negative roundoff values in empty tails displayed as zero. "
                             "None contributes a test.")
                a = a.mask(tiny, 0)
            d = 7 if field in {"p", "q", "p_shift", "p_boot", "p_gauss", "ls_p"} else digits
            exact = field == "n" or field.startswith("n_") or pd.api.types.is_integer_dtype(a)
            if exact:
                invalid |= ~np.isclose(a, b, atol=0., rtol=0., equal_nan=True)
            else:
                with np.errstate(divide="ignore"):
                    unit = 10 ** (np.floor(np.log10(a.abs())) - d + 1)
                distance = (a - b).abs()
                invalid |= ((distance > unit * .5000001) | (a.isna() != b.isna())).to_numpy()
        checks.check(name + " publication", len(full), invalid.sum(),
                     f"All {len(metrics)} shared numeric fields checked after publication rounding. Counts must match exactly.")
    checks.check("whole-grid BH", len(adjusted), errors,
                 f"Independently adjusted all five grids in SciPy, including missing tests at p = 1. "
                 f"{np.count_nonzero(adjusted <= .10):,} flags at 10%.")
    floor = 1/(DRAWS+1)
    needed = int(np.ceil(len(adjusted)*floor/.1))
    p = pd.concat(raw_p)
    equal = np.isclose(p, floor, atol=1e-12, rtol=0)
    below = (p < floor) & ~equal
    exact = pd.read_csv(CACHE / "stabilisation.csv")
    enumerated = exact.exact_sets.notna() & exact.p.lt(floor-1e-12)
    checks.check("screen resolution", p.count(), abs(int(below.sum())-int(enumerated.sum())),
                 f"With {len(adjusted):,} rows, p = 1/{DRAWS+1:,} requires rank {needed:,} for a 10% BH cutoff. "
                 f"{equal.sum():,} rows sit at that simulation floor and {below.sum():,} exact comparisons lie below it.")


def concentration(checks):
    """Count event hits sharing the same most recent lead publication on shortlisted rows."""
    picks = pd.read_csv(ROOT / "shortlist.csv")
    keys = ["series", "economy", "family", "instrument", "event"]
    grid = pd.read_csv(CACHE / "turning_point_table.csv").set_index(keys + ["period"])
    phases = pd.read_csv(ROOT / "phase_changes.csv.gz", parse_dates=["date"], keep_default_na=False)
    events = pd.concat([calendar(k) for k in ("equity", "fx", "macro", "policy")], ignore_index=True)
    leads = pd.read_csv(ROOT / "lead_calendar.csv.gz", parse_dates=["available"])
    thin, repeats, errors = [], [], 0
    for r in picks.itertuples():
        key = tuple(getattr(r, k) for k in keys)
        full = grid.loc[key + ("all",)]
        if grid.loc[key + ("strict",), "n_events"] < 5:
            thin.append(r.series)
        dates = pd.DatetimeIndex(events.date[(events.family == r.family) &
                                             (events.instrument == r.instrument) & (events.event == r.event)])
        phase = phases[phases.economy == r.economy].set_index("date").phase.sort_index()
        ready = phase.reindex(dates - ONE, method="ffill", fill_value="").ne("").to_numpy()
        pub = leads[leads.series == r.series].sort_values("available")
        lag = day_gap(dates, pub.available)
        seen = (lag >= 30) & (lag <= 270)
        aligned = seen & (pub.direction.to_numpy() == full.direction)
        admitted = (seen.sum(axis=1) >= 7) & ready
        hits = aligned[admitted & aligned.any(axis=1)]
        distinct = len(np.unique(np.argmax(hits[:, ::-1], axis=1)))
        errors += int(len(hits) != full.n_hit or admitted.sum() != r.n_events)
        if distinct < len(hits):
            repeats.append(f"{r.series} {distinct}/{len(hits)}")
    if len(picks):
        checks.check("shortlist dependence", len(picks), errors,
                     f"{len(thin)} shortlisted comparisons have fewer than five strict events "
                     f"({', '.join(thin) or 'none'}). For rows where multiple hits share a release, "
                     f"the counts of distinct latest releases / hits are {', '.join(repeats) or 'none'}.")


def report(tab):
    result = "FAIL" if tab.errors.any() else "PASS"
    tests = tab.set_index("check")
    notes = tests.evidence
    lines = [
        "# Red team · " + STUDY, "",
        f"**{result}** on {tab.result.eq('PASS').sum()} of {len(tab)} checks. "
        "Interpretation is limited by the vintage archive, missing tails and repeated events.", "",
        "## What could still mislead", "",
        "- **Vintage coverage.** " + notes["alt survivorship"] + " A lagged revised series still embeds revisions.",
        "- **Dependence.** " + notes["crowding overlap"] + " Treating nearby recoveries as independent would overstate breadth.",
        "- **Forward sample.** " + notes["joint concentration"],
        "- **Spot extremes.** " + notes["FX selection"] + " Range filters can remove genuine dislocations.",
        "- **Seasonality.** " + notes["Korea flash dates"],
        "- **Committee dates.** A future NBER or EABCN announcement could backdate a turn inside a recently "
        "completed alarm window. That could reduce Part 1 false alarms. Part 3 uses the announcement date.",
        "- **Policy proxies.** " + notes["policy proxies"],
        "- **Release uncertainty.** " + notes["CFTC labels"] + " Passing clock checks establishes consistency "
        "with the recorded or assumed availability date. Reconstructed days lack historical timestamp proof.",
        "- **Joint selection.** " + notes["joint truncation"] + " A change after the variance correction alone "
        "does not establish a new dependence regime.",
        *["- **" + title + ".** " + notes[name] for name, title in (
            ("shortlist dependence", "Shortlist"), ("screen resolution", "Resolution")) if name in notes], "",
        "## What changed before scoring", "",
        "- Gaps in a target calendar now censor windows that cross the outage. The strict alarm count uses eligible events.",
        "- Smoothed ties are rounded before deciding a turn. Only the newest complete update in a publication batch "
        "can change direction, and the turn path excludes prelaunch months.",
        "- The positioning clock now resets across suppressed reports. A launch bundle can seed historical ranks "
        "without arming an unwind on a hidden observation.",
        "- The logistic tail test falls back to the block comparison at the independence boundary.", "",
        "## Replay design", "",
        f"Seed {SEED}. Picked {tests.at['25 release replays', 'n']} rows without replacement from sorted desk cells "
        "with at least one combined fire. Rebuilt price transitions and their release clocks, used yesterday’s phase, "
        "then required seven eligible publication days and a matching turn 30–270 calendar days earlier. "
        "Only a recognition strictly after the fire and within 63 days earns credit. "
        "One event can credit several fires. Coverage counts that event once.", "",
        f"Separately picked {tests.at['25 alarm replays', 'n']} rows with dated events and mature alarms. "
        "Recounted both denominators by calendar-day differences. These checks share the study’s support masks. "
        "Blackout and complete-window probes test those masks separately. "
        "The [check ledger](redteam_checks.csv) includes counts, discrepancies and hashes of the sampled cell keys. "
        "Run [redteam.py](redteam.py) after publication to regenerate both files.", "",
        "## Attempted breaks", "",
        "| Check | Tested | Result | Evidence |", "| --- | ---: | --- | --- |",
    ]
    for r in tab.itertuples():
        lines.append(f"| {r.check} | {r.n:,} | {r.result} | {r.evidence} |")
    return "\n".join(lines)+"\n"


def main():
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--inputs", action="store_true")
    mode.add_argument("--cache", action="store_true")
    p.add_argument("--digits", type=int, choices=[4, 5, 6], default=4)
    args = p.parse_args()
    if not args.inputs:
        from freeze import verify
        verify()
    checks = Audit()
    for run in [chronology, equity, fx, macro, vintages, positions]:
        run(checks)
    if not args.inputs or (ROOT / "events/crowded.csv").is_file():
        aggregate(checks)
    synthetic(checks)
    if not args.inputs or (CACHE / "alt.csv").is_file():
        seasonality(checks)
    if not args.inputs or (CACHE / "macro_support.csv").is_file():
        support(checks)
    if not args.inputs or ((ROOT / "events/policy.csv").is_file() and (CACHE / "policy.csv").is_file()):
        policy(checks)
        prefixes(checks)
    if not args.inputs or (CACHE / "lead_panel.csv").is_file():
        lead_clocks(checks)
        phases(checks)
        universe(checks)
    if not args.inputs or len(list((CACHE / "states").glob("*.csv"))) == 36:
        regime_clocks(checks)
    if not args.inputs:
        receipt(checks)
        turning_points(checks)
        confirmation(checks)
        ledger(checks)
        correlations(checks)
        overlap(checks)
        if not args.cache:
            published(checks, args.digits)
            concentration(checks)
    checks.save(args.inputs or args.cache)


if __name__ == "__main__":
    main()
