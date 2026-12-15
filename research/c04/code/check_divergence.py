"""Offline divergence checks. Run with WORK and PHASE1 after building the atlas.

Re-read the hourly archives, enumerate every expected NY candle and reassemble
the screen and dated moves independently of the window and reporting routines.
Boundary cases exercise those routines in memory only. The sole output is
WORK/divergence_checks.csv. No quotes, new requests or sample edits.
"""
from __future__ import annotations

import argparse
from functools import cached_property
import gzip
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import divergence as screen
import divergence_charts as charts
from hybrid import duka_guard

NY = ZoneInfo("America/New_York")
HOUR = pd.Timedelta(hours=1)
FX = ("GBPUSD", "EURUSD")
END = {"futures": 9, "cfd": 9, "us_hours": 16, "daily": 17}
HORIZONS = (1, 5, 10, 20, 60)
OHLC = ["open", "high", "low", "close"]
FRONT = "ES=F"


def require(ok, detail):
    if not ok:
        raise AssertionError(detail)


def same(a, b, detail, *, public=False):
    # Public CSV is %.9g, HTML moves are rounded to eight decimal places.
    tol = {"atol": 5.1e-9, "rtol": 5.1e-9} if public else {"atol": 2e-10, "rtol": 1e-12}
    x, y = (np.asarray(v, dtype=float) for v in (a, b))
    require(x.shape == y.shape and np.allclose(x, y, equal_nan=True, **tol), detail)


def expiry(cut, clock):
    day = cut.tz_convert(NY).tz_localize(None).normalize()
    while day.dayofweek >= 5 or (day + END[clock]*HOUR).tz_localize(NY) > cut:
        day -= pd.Timedelta(days=1)
    return day


def bars(body, symbol):
    obj = json.loads(body)["chart"]["result"][0]
    meta = obj["meta"]
    future = symbol not in FX
    require(meta["symbol"] == (symbol if future else symbol+"=X")
            and meta["instrumentType"] == ("FUTURE" if future else "CURRENCY")
            and meta["dataGranularity"] in {"60m", "1h"}, symbol+" identity or granularity")
    index = pd.to_datetime(obj["timestamp"], unit="s", utc=True)
    frame = pd.DataFrame(obj["indicators"]["quote"][0], index=index)
    return frame[OHLC+["volume"]] if future else frame[OHLC]


def hour_indices(days, clock):
    """Build a matrix from the requested wall-clock end, not observed bar positions."""
    ends = (days + END[clock]*HOUR).tz_localize(NY).tz_convert("UTC")
    n = 7 if clock == "us_hours" else 15
    utc = ends.to_numpy("datetime64[s]")[:, None] - np.arange(n, 0, -1)*np.timedelta64(1, "h")
    return pd.to_datetime(utc.ravel(), utc=True).as_unit(days.unit), n


def reconstruct(inputs, clock, cutoff):
    """Only dates with a complete Cartesian product of hours and legs survive."""
    days = pd.bdate_range(max(x.index.min() for x in inputs.values()).tz_convert(NY).date(),
                          expiry(cutoff, clock))
    flat, n = hour_indices(days, clock)
    result = pd.DataFrame(index=days)
    aligned = np.ones(len(days), dtype=bool)
    for asset, frame in inputs.items():
        pos = frame.index.get_indexer(flat).reshape(len(days), n)
        aligned &= (pos >= 0).all(axis=1)
        start = frame.open.to_numpy()[pos[:, 0]]
        end = frame.close.to_numpy()[pos[:, -1]]
        result[asset], result[asset+"_pct"] = end, 100*(end/start-1)
    return result[aligned]


def roll_calendar(ix):
    return (ix.month % 3 == 0) & (ix.day >= 10) & (ix.day <= 26)


def delivery(day):
    return f'ES{"HMUZ"[(day.month-1)//3]}{day:%y}.CME'


def get_payload(file, compressed, original):
    payload = file.read_bytes()
    require(sha256(payload).hexdigest() == compressed, "Archive SHA-256")
    body = gzip.decompress(payload)
    require(sha256(body).hexdigest() == original, "Response SHA-256")
    return body


class Review:
    def __init__(self, work, phase):
        self.work, self.phase = Path(work), Path(phase)
        self.core = self.work/"core"
        self.raw = self.work/"raw"

    @cached_property
    def cut(self):
        stamp = pd.Timestamp((self.raw/"as_of.txt").read_text().strip())
        require(stamp == pd.Timestamp((self.core/"as_of.txt").read_text().strip()), "Cutoffs differ")
        return stamp.tz_convert("UTC")

    @cached_property
    def archive(self):
        # Read the released source manifest, not any nearby unused research files.
        where = self.cut.strftime("%Y%m%dT%H%M%SZ")
        paths = pd.read_csv(self.core/"sources_divergence.csv")
        released = pd.read_csv(self.phase/"sources.csv.gz", dtype=str).fillna("")
        lookup = released.loc[released.group.eq("divergence")].set_index("path", verify_integrity=True)
        require(set(paths.path) == set(lookup.index), "Divergence source coverage")
        pages, tape = {}, {}
        for r in paths.itertuples():
            p = Path(r.path)
            require(p.parent == Path(where) and lookup.at[r.path, "sha256"] == r.sha256
                    and lookup.at[r.path, "url"] == r.url, "ES or CFD receipt binding")
            body = get_payload(self.raw/"divergence"/p, r.archive_sha256, r.sha256)
            if p.stem.startswith("usa500_"):
                pages.setdefault("USA500", []).append((body, r.url))
            else:
                name = FRONT if p.stem == "es" else p.stem
                tape[name] = bars(body, name)
        src = pd.read_csv(self.core/"coverage_fx.csv").set_index("asset")
        fx = released.loc[released.group.eq("fx")].set_index("path", verify_integrity=True)
        for asset in FX:
            origin = src.at[asset, "source"]
            provider = "duka" if origin.startswith("Dukascopy") else "yahoo_hour"
            require(provider == "duka" or origin.startswith("Yahoo"), "Missing FX source "+asset)
            files = sorted((self.raw/"fx"/where/"raw"/provider/asset).glob("*.gz"))
            require(files, "Missing hours "+asset)
            chunks = []
            for p in files:
                key = p.relative_to(self.raw/"fx"/where).as_posix()
                row = fx.loc[key]
                body = get_payload(p, row.sha256, row.body_sha256)
                if provider == "duka":
                    pages.setdefault(asset, []).append((body, row.url))
                else:
                    chunks.append(bars(body, asset))
            if chunks:
                tape[asset] = pd.concat(chunks).sort_index(kind="stable").loc[self.cut-pd.Timedelta(days=730):]
        for symbol, blobs in pages.items():
            data = []
            code = "USA500.IDX/USD" if symbol == "USA500" else symbol[:3]+"/"+symbol[3:]
            for body, url in blobs:
                args = parse_qs(urlparse(url).query)
                require(all(args[k] == [v] for k, v in
                            {"instrument": code, "offer_side": "BID", "interval": "1HOUR"}.items()),
                        symbol+" wrong clock, instrument or price side")
                text = body.strip()
                require(text.startswith(b"a45(") and text.endswith(b");"), symbol+" malformed hourly page")
                data.extend(json.loads(text[4:-2]) or [])
            # Retain the repository's quarantine rules, independently apply the clock.
            with duka_guard.capture():
                frame = pd.DataFrame(duka_guard.chart(code, data, placeholders=True),
                                     columns=["stamp", *OHLC, "volume"])
            frame.index = pd.to_datetime(frame.pop("stamp"), unit="ms", utc=True)
            tape[symbol] = frame
        valid = {}
        for name, f in tape.items():
            f = f.loc[~f.index.duplicated(keep="last")].sort_index()
            keep = ((f.index.floor("h") == f.index) & (f.index+HOUR <= self.cut)
                    & np.isfinite(f[OHLC]).all(axis=1) & (f.low > 0)
                    & f.open.between(f.low, f.high) & f.close.between(f.low, f.high))
            if "volume" in f:
                measured = f.volume.gt(0)
                if name == FRONT or name.endswith(".CME"):
                    measured |= f.volume.eq(0) & (f.high > f.low)
                keep &= measured & np.isfinite(f.volume)
            valid[name] = f[keep]
            require(len(valid[name]), "Empty verified archive "+name)
        return valid

    @cached_property
    def panels(self):
        folder = self.core/"divergence"
        self.info = json.loads((folder/"receipt.json").read_text())
        return {k: pd.read_csv(folder/(k+".csv"), index_col="date", parse_dates=["date"],
                               float_precision="round_trip")
                for k, c in self.info["clocks"].items() if c["rows"]}

    @cached_property
    def windows(self):
        return {(symbol, k): reconstruct({symbol: prices, **{a: self.archive[a] for a in FX}}, k, self.cut)
                for symbol, prices in self.archive.items() if symbol not in FX
                for k in ("futures", "us_hours")}

    def sources(self):
        a = self.archive
        for k, name in [("cfd", "USA500"), ("futures", FRONT), ("us_hours", FRONT)]:
            ix = self.windows.get((name, "futures" if k == "cfd" else k))
            require((k in self.panels) == (ix is not None and not ix.empty), k+" source/status mismatch")
        return "Verified instrument, hour granularity, cutoff and both hashes. "+", ".join(
            f"{name} {len(tape):,} hours" for name, tape in sorted(a.items()))

    def coverage(self):
        report = pd.read_csv(self.phase/"coverage_divergence.csv", keep_default_na=False)
        require((self.phase/"coverage_divergence.csv").read_bytes() ==
                (self.core/"coverage_divergence.csv").read_bytes(), "Coverage transfer")
        rows = report.set_index("asset", verify_integrity=True)
        require(set(rows.index) == {"DIVERGENCE_"+k.upper() for k in END}, "Missing clock")
        for clock in END:
            c = rows.loc["DIVERGENCE_"+clock.upper()]
            f = self.panels.get(clock)
            if f is None:
                require(c.n == 0 and c.status == "unavailable", "Absent clock labelled as current")
                continue
            target = expiry(self.cut, clock)
            require(f.index.is_unique and f.index.is_monotonic_increasing and f.index.max() <= target
                    and (f.index.dayofweek < 5).all(), "Invalid calendar "+clock)
            require(c.status == ("fresh" if f.index[-1] == target else "stale") and c.n == len(f)
                    and c["first"] == str(f.index[0].date()) and c["last"] == str(f.index[-1].date())
                    and self.info["clocks"][clock]["eligible"] == int(f.complete.sum()),
                    "Coverage metadata "+clock)
        return f"{len(self.panels)} clocks. Dates, usable counts and availability agree."

    def daily(self):
        close = {}
        for name in ("SPX", *FX):
            b = pd.read_csv(self.core/"bars"/(name+".csv"), parse_dates=["date"],
                            index_col="date", float_precision="round_trip")
            if name in FX:
                marks = (b.index+17*HOUR).tz_localize(NY).tz_convert("UTC")
                require((marks == pd.to_datetime(b.cut_utc, utc=True)).all() and marks.max() <= self.cut,
                        name+" close timestamp")
                expected = self.archive[name].close.reindex(marks-HOUR)
                same(expected, b.close, name+" 17:00 close differs from recorded hour")
            close[name] = b.close
        common = pd.concat(close, join="inner", axis=1).dropna()
        observed = self.panels["daily"]
        require(observed.index.equals(common.index), "Common daily dates")
        for name in close:
            same(common[name], observed[name], name+" daily marks")
            move = (common[name]/common[name].shift()-1)*100
            move[common.index.to_series().diff().dt.days > 7] = np.nan
            same(move, observed[name+"_pct"], name+" daily changes")
        return f"{len(common):,} common cash dates. Both spot closes traced to the NY 16:00 hourly bar."

    def hourly(self):
        counts = []
        for clock, frame in self.panels.items():
            if clock == "daily":
                continue
            kind = "us_hours" if clock == "us_hours" else "futures"
            key = "USA500" if clock == "cfd" else FRONT
            expected = self.windows[key, kind]
            require(frame.index.equals(expected.index), "Aligned window dates "+clock)
            for label, target in ((key, frame.columns[0]), *((a, a) for a in FX)):
                output = target if target != "ES" else "ES_raw_close"
                change = target+"_pct" if target != "ES" else "ES_raw_pct"
                same(expected[label], frame[output], clock+" "+label+" mark")
                same(expected[label+"_pct"], frame[change], clock+" "+label+" move")
            counts.append(f"{clock} {len(frame):,}")
        return "All scheduled stamps verified, no missing hours carried. "+", ".join(counts)

    def rolls(self):
        findings = []
        for clock in ("futures", "us_hours"):
            if clock not in self.panels:
                continue
            f = self.panels[clock]
            idx = f.index
            compare = self.windows.get(("USA500", clock), pd.DataFrame(columns=["USA500", "USA500_pct"]))
            c = compare.reindex(idx)
            same(f.CFD, c.USA500, clock+" CFD mark")
            same(f.CFD_pct, c.USA500_pct, clock+" CFD change")
            needs = roll_calendar(idx) & ((f.ES_raw_pct - c.USA500_pct).abs().gt(.45) | c.USA500_pct.isna())
            repaired = 0
            for day in idx[needs]:
                name = delivery(day)
                direct = self.windows.get((name, clock))
                valid = (direct is not None and day in direct.index and
                         (pd.isna(f.at[day, "CFD_pct"]) or
                          abs(direct.at[day, name+"_pct"] - f.at[day, "CFD_pct"]) <= .45))
                if valid:
                    require(f.at[day, "source"] == name, "Incorrect delivery "+str(day.date()))
                    same([f.at[day, "ES"], f.at[day, "ES_pct"]],
                         [direct.at[day, name], direct.at[day, name+"_pct"]], "Partial ES repair")
                    repaired += 1
                else:
                    require(f.loc[day, ["ES", "ES_pct"]].isna().all() and not f.at[day, "complete"],
                            "Unverified roll retained")
            require((f.source[~needs] == FRONT).all(), "Unnecessary substitution")
            same(f.ES_raw_pct[~needs], f.ES_pct[~needs], "Changes outside repair")
            same(f.ES_raw_close[~needs], f.ES[~needs], "Marks outside repair")
            ratio = (f.ES/f.CFD).to_numpy()
            inside = roll_calendar(idx)
            required = np.zeros(len(idx), dtype=bool)
            required[1:] = (inside[1:] & ((np.abs(ratio[1:]/ratio[:-1]-1) > .0045)
                                           | ~np.isfinite(ratio[1:]) | ~np.isfinite(ratio[:-1])))
            required[1:] |= inside[:-1] & ~np.isfinite(ratio[:-1])
            require(f.roll_seen[required].all(), "Missing roll edge "+clock)
            findings.append(f"{clock} {repaired} repaired, {needs.sum()-repaired} excluded, "
                            f"{f.roll_seen.sum()} breaks")
        return ". ".join(findings) or "ES unavailable. No substitute used."

    def prior_week(self):
        if "futures" not in self.panels:
            return "No ES receipt. Synthetic transfer checks remain active."
        f = self.panels["futures"]
        days = f.index[f.source.str.endswith(".CME") | f.roll_seen]
        if not len(days):
            return "No ES roll in this snapshot. Synthetic transfer checks remain active."
        day = days[-1]
        recent = f.loc[:day].tail(6)
        require(len(recent) == 6, "Fewer than five earlier ES windows")
        ix, _ = hour_indices(recent.index, "futures")
        front = self.archive[FRONT].loc[ix]
        if f.at[day, "source"] != delivery(day):
            return f"Latest ES break {day.date()} and previous five nights verified from {len(ix)} front hours."
        name = delivery(day)
        direct = self.archive[name].reindex(ix)
        require(direct.tail(15).notna().all().all(), "Latest direct delivery is missing hours")
        discrepant = (front.open != direct.open) | (front.close != direct.close)
        times = ix[-15:][discrepant.iloc[-15:]].tz_convert(NY)
        earlier = (~discrepant.iloc[:-15]).sum()
        starts = (front.open.iloc[:-15:15] == direct.open.iloc[:-15:15]).to_numpy()
        ends = (front.close.iloc[14:-15:15] == direct.close.iloc[14:-15:15]).to_numpy()
        agree = int(np.sum(starts & ends))
        # Only describe front/direct agreement. A later vendor revision can change the switch time.
        observed = str(times[0]) if len(times) else "none"
        return (f"{day.date()} uses 15 {name} hours. Prior windows agree at both endpoints {agree}/5, "
                f"{earlier}/75 hourly open-close pairs. First different NY hour on repair night {observed}.")

    def daylight(self):
        # Transition weekends are found from the local offsets. Test exact close and one second earlier.
        days = pd.bdate_range(end=self.cut.tz_convert(NY).date(), periods=530)
        noon = (days+12*HOUR).tz_localize(NY)
        shift = np.diff([t.utcoffset().total_seconds() for t in noon])
        require(np.any(shift < 0) and np.any(shift > 0), "Need spring and autumn")
        dates = days[np.flatnonzero(shift)]
        dates = dates.union(days[np.flatnonzero(shift)+1])
        for clock, end in END.items():
            for day in dates:
                stamp = (day+end*HOUR).tz_localize(NY).tz_convert("UTC")
                for at in (stamp-pd.Timedelta(seconds=1), stamp):
                    require(screen._expiry_date(at, clock) == expiry(at, clock), "DST cutoff "+clock)
            if clock != "daily":
                flat, n = hour_indices(dates, clock)
                marks = flat.tz_convert(NY)
                require((marks[::n].hour == (9 if n == 7 else 18)).all()
                        and (marks[n-1::n].hour == end-1).all(), "DST start/end")
                tape = pd.DataFrame({"open": np.ones(len(flat)), "close": np.arange(1, len(flat)+1)}, index=flat)
                built = screen._window({a: tape for a in ("ES", *FX)}, clock == "us_hours")
                require(built.index.equals(dates), "DST window date")
                same(built.ES, tape.close.iloc[n-1::n], "DST last hour")
        return f"{np.count_nonzero(shift)} transitions. Spring and fall Friday/Monday windows and exact cutoffs verified."

    def empty_clock(self):
        # No files are created. Exercise a valid provider page with zero synchronized windows.
        empty = dict(rows=0, first="NaT", last="NaT", eligible=0)
        with patch.object(pd.DataFrame, "to_csv", autospec=True) as write:
            screen._coverage(self.raw, self.raw/"divergence", self.core,
                             {"futures": empty}, self.cut, {})
        rows = write.call_args_list[0].args[0]
        require((rows.status == "unavailable").all() and (rows["last"] == "").all(),
                "Empty window labelled current")
        return "An empty clock and missing clock files are unavailable, never fresh."

    def missing_hours(self):
        count = 0
        for clock in ("futures", "us_hours"):
            day = expiry(self.cut, clock)
            hours, n = hour_indices(pd.DatetimeIndex([day]), clock)
            # Dimensionless candle fixtures. No historical observations are changed.
            one = pd.DataFrame(1., index=hours, columns=[*OHLC, "volume"])
            one.high += .01
            legs = {a: one[["open", "close"]] for a in ("ES", *FX)}
            def observe(parts):
                return screen._window(parts, clock == "us_hours")
            require(len(observe(legs)) == 1, "Complete fixture rejected")
            for name, stamp in product(legs, hours):
                altered = {**legs, name: legs[name].drop(stamp)}
                require(observe(altered).empty, "Missing hourly mark bridged "+name)
                count += 1
            news = hours[-1]  # Includes the hour containing 08:30 NY releases.
            for key, value in [("volume", -1.), ("volume", np.nan), ("high", np.inf),
                               ("open", 0.), ("close", np.nan), ("low", 2.)]:
                broken = one.copy()
                broken.at[news, key] = value
                require(observe({**legs, "ES": screen._valid(broken, True)}).empty,
                        "Invalid release-hour candle retained "+key)
            bad = one.copy()
            bad.at[hours[0], "volume"] = 0
            require(len(screen._valid(bad, True)) == n and len(screen._valid(bad)) == n-1,
                    "ES range exception applied to wrong feed")
            bad.at[hours[0], "high"] = 1.
            require(len(screen._valid(bad, True)) == n-1, "Flat zero-volume candle retained")
            off = one.copy()
            off.index = off.index + pd.Timedelta(minutes=1)
            require(screen._valid(off, True).empty, "Off-hour marks kept")
        return f"{count} missing-leg/hour cases. Zero-volume ES range exception, empty, off-hour and invalid prints."

    def thresholds(self):
        calendar = pd.bdate_range(end=expiry(self.cut, "daily"), periods=64)
        reference = np.r_[np.tile([1., -1.], 31), 0.]
        def around(limit):
            return np.nextafter(limit, -np.inf), limit, np.nextafter(limit, np.inf)
        names = ("ES", *FX)
        for values in product(around(-1.5), around(-.25), around(-.25)):
            panel = pd.DataFrame({name: np.ones(64) for name in names}, index=calendar)
            for v, name in zip(values, names):
                panel[name+"_pct"] = np.r_[reference, v]
            tested = screen._state(panel)
            expected = values[0] <= -1.5 and min(values[1:]) >= -.25
            require(tested.complete.sum() == 1 and tested.trigger.iloc[-1] == expected
                    and (tested.shortfall.iloc[-1] == 0.) == expected, "Threshold boundary failed")
        panel.iloc[0, panel.columns.get_loc("EURUSD_pct")] = np.nan
        require(not screen._state(panel).complete.any(), "Partial FX window counted")
        panel["EURUSD_pct"] = 0.
        require(not screen._state(panel).complete.any(), "Zero dispersion retained")
        return "All 27 exact and one-ULP threshold cases, 63 prior complete windows, zero dispersion."

    def transfer(self):
        """Model substitution, failed repair and the subsequent delivery change."""
        days = pd.bdate_range(end=expiry(self.cut, "daily"), periods=530)
        candidates = days[roll_calendar(days) & (days.dayofweek <= 4)]
        for month in range(3, 13, 3):
            day = candidates[candidates.month == month][-1]
            require(screen._quarter(day) == delivery(day), "Mislabelled ES delivery")
        interior = candidates[(candidates.day >= 14) & (candidates.day <= 20)][-1]
        outside = candidates[(candidates+pd.offsets.BDay()).day > 26][-1]
        for repair_day, daytime in product([interior, outside], [False, True]):
            ix = pd.bdate_range(end=repair_day+pd.offsets.BDay(), periods=3)
            stamps, _ = hour_indices(ix, "us_hours" if daytime else "futures")
            base = pd.DataFrame(1., index=stamps, columns=["open", "close"])
            spot = {a: base for a in FX}
            raw = screen._window({"ES": base, **spot}, daytime)
            cfd = screen._window({"USA500": base, **spot}, daytime)
            name = delivery(repair_day)
            for jump in (.45, -.45, np.nextafter(.45, 1.), np.nextafter(-.45, -1.)):
                raw.at[repair_day, "ES_pct"] = jump
                r = screen._repair(raw, cfd, spot, {}, daytime)
                require(pd.isna(r.at[repair_day, "ES"]) == (abs(jump) > .45),
                        "0.45 percentage-point boundary")
            raw.at[repair_day, "ES_pct"] = 2*.45
            raw.loc[repair_day:, "ES"] += 2*.0045
            broken = base.drop(stamps[len(stamps)//2])
            for direct in ({}, {name: broken}):
                rejected = screen._repair(raw, cfd, spot, direct, daytime)
                require(rejected.loc[repair_day, ["ES", "ES_pct"]].isna().all()
                        and rejected.roll_seen.iloc[-2:].all(), "Mixed delivery or CFD substituted")
            for absent in (False, True):
                ctrl = cfd.drop(repair_day) if absent else cfd
                result = screen._repair(raw, ctrl, spot, {name: base}, daytime)
                require(result.at[repair_day, "source"] == name and result.at[repair_day, "ES_pct"] == 0
                        and result.at[repair_day, "ES"] == 1, "Partial day delivery replacement")
                if absent:
                    require(result.roll_seen.iloc[-2:].all(), "Return crosses absent roll comparator")
                elif repair_day == interior:
                    require(not result.roll_seen.iloc[1] and result.roll_seen.iloc[2], "Delivery transfer")
                else:
                    continue  # Only missing control data requires the post-calendar extra edge.
                # Force an episode in this tiny fixture to probe the published transfer.
                state = screen._state(result)
                state.loc[repair_day, "trigger"] = True
                clock = "us_hours" if daytime else "futures"
                episode = screen._episodes(clock, state, self.cut).set_index("date").loc[repair_day]
                require(episode.roll_1 and pd.isna(episode.equity_1_pct)
                        and episode[["gbpusd_1_pct", "eurusd_1_pct"]].notna().all(),
                        "Ledger transfer across a roll")
                require(charts.trace(state, "ES", 1)["forward"] == 0
                        and charts.trace(state, "GBPUSD", 1)["forward"] == 1,
                        "Chart transfer across a roll")
        return ("HMUZ codes, strict roll cutoff, single delivery, missing mid-window hour, "
                "no CFD substitution and both edges with missing comparison, including after day 26.")

    def prior_scale(self):
        count = 0
        for clock, frame in self.panels.items():
            names = [frame.columns[0], *FX]
            r = frame[[n+"_pct" for n in names]].to_numpy()
            z = np.full_like(r, np.nan)
            gaps = np.flatnonzero(frame.index.to_series().diff().dt.days > 7)
            for seg in np.split(np.arange(len(frame)), gaps):
                ok = seg[np.isfinite(r[seg]).all(axis=1)]
                if len(ok) <= 63:
                    continue
                histories = np.lib.stride_tricks.sliding_window_view(r[ok[:-1]], 63, axis=0)
                sigma = histories.std(axis=2, ddof=1)
                z[ok[63:]] = r[ok[63:]]/np.where(sigma > 0, sigma, np.nan)
            ready = np.isfinite(z).all(axis=1)
            hit = ready & (z[:, 0] <= -1.5) & (z[:, 1:] >= -.25).all(axis=1)
            same(z, frame[[n+"_sd" for n in names]], clock+" preceding-window scales")
            require(np.array_equal(ready, frame.complete) and np.array_equal(hit, frame.trigger),
                    clock+" classification")
            count += ready.sum()
        return f"{count:,} complete windows. Prior sample SD, shared observations, seven-day resets and trigger flags."

    def ledger(self):
        data = pd.read_csv(self.phase/"divergence_episodes.csv", parse_dates=["date"])
        require(set(data.clock) == set(self.panels) and (pd.to_datetime(data.as_of_utc, utc=True)
                == self.cut).all(), "Episode cutoff or clock")
        checked = excluded = 0
        for clock, frame in self.panels.items():
            dates, eq = frame.index, frame.columns[0]
            rows = data[data.clock.eq(clock)].set_index("date", verify_integrity=True)
            selected = {d: "trigger" for d in dates[frame.trigger]}
            eligible = frame.complete & ~frame.trigger & (frame[eq+"_sd"] < 0)
            eligible &= (frame.GBPUSD_sd >= -.25) & (frame.EURUSD_sd >= -.25)
            misses = frame.loc[eligible].sort_values(eq+"_sd", kind="stable").index
            selected.update({d: "near_miss" for d in misses[:3]})
            recent = misses[(dates[-1]-misses).days <= 14]
            if len(recent):
                selected[recent[0]] = "recent_near_miss"
            selected.setdefault(dates[-1], "latest")
            require(rows.kind.to_dict() == selected and rows.index[rows.latest].tolist() == [dates[-1]],
                    clock+" ledger membership")
            idx = dates.get_indexer(rows.index)
            group = (dates.to_series().diff().dt.days > 7).cumsum().to_numpy()
            for name, leg in [("equity", eq), ("gbpusd", FX[0]), ("eurusd", FX[1])]:
                for unit in ("pct", "sd"):
                    same(rows[name+"_"+unit], frame[leg+"_"+unit].to_numpy()[idx],
                         "Window transfer "+clock+" "+name, public=True)
            if eq == "ES":
                require(np.array_equal(rows.equity_source, frame.source.to_numpy()[idx]),
                        "Direct contract label")
            for h in HORIZONS:
                end = np.minimum(idx+h, len(dates)-1)
                valid = (idx+h < len(dates)) & (group[end] == group[idx])
                actual = pd.to_datetime(rows[f"date_{h}"])
                require(np.array_equal(actual.notna(), valid) and np.array_equal(actual[valid], dates[end[valid]]),
                        clock+" dated horizon")
                cross = np.zeros(len(idx), dtype=bool)
                legs = [("equity", eq), ("gbpusd", FX[0]), ("eurusd", FX[1])]
                if eq == "ES":
                    legs.extend([("vendor_front", "ES_raw_close"), ("same_clock_cfd", "CFD")])
                    cross = np.array([frame.roll_seen.iloc[i+1:j+1].any() for i, j in zip(idx, end)])
                    require(np.array_equal(rows[f"roll_{h}"][valid].to_numpy(bool), cross[valid]),
                            "Roll indicator")
                    excluded += int((cross & valid).sum())
                for name, leg in legs:
                    track = frame[leg].to_numpy()
                    want = 100*(track[end]/track[idx]-1)
                    want[~valid | (cross & (name == "equity"))] = np.nan
                    same(rows[f"{name}_{h}_pct"], want, f"{clock} {name} +{h}", public=True)
                    checked += len(want)
        return f"{len(data)} dated rows and {checked:,} leg horizons. {excluded} crossed ES returns suppressed."

    def plots(self):
        html = (self.phase/"divergence_paths.html").read_text()
        note = (self.phase/"divergence_now.md").read_text()
        obj = json.loads(html.split('id="model">', 1)[1].split("</script>", 1)[0])
        require(pd.Timestamp(obj["asof"]) == self.cut and set(obj["latest"]) == set(self.panels),
                "Chart snapshot")
        ids = {v["id"] for v in obj["views"]}
        require(set(re.findall(r"divergence_paths\.html#([^)]*)", note)) <= ids, "Note references missing chart")
        chart_ids = set()
        total = 0
        for event in [*obj["views"], *({**v, "clock": k} for k, v in obj["latest"].items())]:
            clock, historical = event["clock"], "id" in event
            f = self.panels[clock]
            ix = f.index
            match = event["date"] if historical else str(ix[-1].date())
            i = ix.get_loc(pd.Timestamp(match))
            require([t["asset"] for t in event["traces"]] == [f.columns[0], *FX], "Missing market")
            for t in event["traces"]:
                leg = t["asset"]
                if historical:
                    chart_ids.add(event["id"]+"-"+leg)
                levels = f[leg].to_numpy()
                valid = np.isfinite(levels)
                gap = np.r_[False, (ix[1:]-ix[:-1]).days > 7]
                edge = gap | ~valid | np.r_[False, ~valid[:-1]]
                if leg == "ES":
                    edge |= f.roll_seen.to_numpy()
                prior = np.flatnonzero(gap[:i+1])
                context = max(0, i-30, prior[-1] if len(prior) else 0)
                barriers = np.flatnonzero(edge)
                left = max([context, *barriers[barriers <= i]]) if valid[i] else i
                right = min([len(f)-1, i+60, *(barriers[barriers > i]-1)]) if historical and valid[i] else i
                require(t["match"] == match and t["start"] == str(ix[left].date())
                        and t["end"] == str(ix[right].date()) and t["forward"] == right-i
                        and t["context_start"] == str(ix[context].date()), "Chart span "+leg+" "+match)
                points = t["points"]
                pos = np.arange(context, right+1)
                require([row[0] for row in points] == (pos-i).tolist()
                        and [row[1] for row in points] == (ix[pos]-ix[i]).days.tolist()
                        and [row[2] for row in points] == list(ix[pos].strftime("%Y-%m-%d")),
                        "Day or session offsets "+leg)
                path = np.where(pos >= left, 100*(levels[pos]/levels[i]-1), np.nan)
                inside = np.where(pos <= i, f[leg+"_pct"].to_numpy()[pos], np.nan)
                same([p[3] for p in points], path, "Rebased path "+leg, public=True)
                same([p[4] for p in points], inside, "Within-window path "+leg, public=True)
                total += len(points)
        if chart_ids:
            index = pd.read_csv(self.phase/"divergence_chart_map.csv")
            require(len(index) == len(chart_ids) and set(index.chart_id) == chart_ids, "Chart map")
        return f"{len(chart_ids):,} historical traces and current overlays. {total:,} plotted timestamps reconciled."


def run(work: Path, phase: Path) -> bool:
    """Report all independent checks, including failure names, without exposing provider data."""
    review = Review(work, phase)
    results = []
    for name, routine in [
        ("Source receipts", review.sources), ("Clock availability", review.coverage),
        ("Daily FX closes", review.daily), ("Synchronized hours", review.hourly),
        ("Historical rolls", review.rolls), ("Most recent ES roll", review.prior_week),
        ("Daylight saving and cutoff", review.daylight), ("Empty source windows", review.empty_clock),
        ("Missing news or zero hours", review.missing_hours), ("Threshold boundaries", review.thresholds),
        ("Roll protection", review.transfer), ("Prior-only scaling", review.prior_scale),
        ("Published episodes", review.ledger), ("Dated overlay transfer", review.plots),
    ]:
        try:
            detail = routine()
            status = "PASS"
        except Exception as exc:
            status = "FAIL"
            detail = str(exc) if isinstance(exc, AssertionError) else f"{type(exc).__name__} in {routine.__name__}"
        results.append(dict(check=name, status=status, detail=detail))
    pd.DataFrame(results).to_csv(Path(work)/"divergence_checks.csv", index=False, lineterminator="\n")
    return all(r["status"] == "PASS" for r in results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("phase", type=Path)
    args = parser.parse_args()
    raise SystemExit(0 if run(args.work, args.phase) else 1)
