"""Same-day six-tab scores from frozen C13 alerts, clocks and C14 catalyst evidence.

Select one common path and space the baskets before reading any forward outcome.
The only learned coefficients use mature paths from the first eleven years.
"""
from __future__ import annotations

import argparse
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import BANDS, HORIZONS
from research.c13.aggregate import IDENTITY
from research.c13.model import external
from research.c14 import calendar_events, conditions, prices, sample

# Priority for the price and tag anchor, never a ranking by performance.
TABS = ("trend", "technicals", "hybrid", "countries", "cftc", "analogs")
METHODS = ("equal", "count", "max", "fitted", "positioning", "technical")
SIGNALS = ("agree", "disagree", "one_signed", "unsigned", "single")
COUNT_BANDS = ("0", "1", "2", "3+")
START, SPLIT, AS_OF = "2005-01-01", "2016-01-01", "2026-12-16"
FIT_END = "2015-12-01"  # Last eligible *exit* is in November. Allow a month for publication.
KEY = ["asset", "entry_date", "known_date"]
FLAGS = conditions.FLAGS
FIELDS = [f"{field}{h}" for h in HORIZONS for field in ("r", "mfe", "mae")]


# SHA-256 of the chart pinned in C13 and the three C14 public-report responses.
# See research/c14/changes.md. Only the resulting signed vote leaves scratch.
REPORT_HASHES = {
    "inputs/cftc-data/hist.json": "c9c87532e3d8642552eb462a10841e2b99201bd87c3ea4c36fe030476ec8d93c",
    "cache/cftc/disagg-2026-12-16.csv": "f3982688b0de3a4ac0ce74f7b8334488f4cb55746a8f2a1e3d69ab9f7812b74d",
    "cache/cftc/legacy-2026-12-16.csv": "eaeb78ae684deb3e74cbf3df3a988ae7728f6dbba254391a8de44b1c427e8fe1",
    "cache/cftc/tff-2026-12-16.csv": "b5263a0e65c9a924704490f36b569cc593eaffa05a6180548d0e9c968c4d05ea",
}


def reports(cache):
    """Read only the public C13 chart and C14 report bytes. No raw files in git."""
    import json
    import subprocess
    from hashlib import sha256
    from research.c13 import cftc
    from research.c13.build import PUBLIC

    cache = external(cache)
    ctx = prices._context(cache)
    chart = ctx.inputs / "cftc-data/hist.json"
    if not chart.exists():
        pin = json.loads((Path(__file__).parents[1] / "c13/editions.json").read_text())["cftc-data"]
        repo = str(cache / "editions.git")
        subprocess.run(["git", "init", "--bare", "--quiet", repo], check=True)
        git = ["git", "-C", repo]
        subprocess.run([*git, "fetch", "--no-tags", "--depth=1", "--quiet", PUBLIC, pin], check=True)
        chart.parent.mkdir(parents=True, exist_ok=True)
        chart.write_bytes(subprocess.check_output([*git, "show", f"{pin}:hist.json"]))
    history = cftc.histories(ctx)
    if ctx.missing:
        raise ValueError("CFTC report unavailable. Use archived votes with --locks")
    for name, digest in REPORT_HASHES.items():
        if sha256((cache / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Different CFTC edition for {name}. Use archived votes with --locks")
    return history


def participant_votes(alerts, maps, history, *, audit=False):
    """Sign of the winning group's reported net, expressed in the canonical quote."""
    from attention.forward import direction
    from research.c13 import cftc

    contracts = {row[0]: row for row in cftc.MARKETS}
    lookup = {key: {day: i for i, day in enumerate(data["d"])} for key, data in history.items()}
    votes = {}
    for r in alerts.itertuples():
        key = maps.at[r.map, "id"]
        _, _, code, kind, _, family, _ = contracts[key]
        day = cftc.release_date(r.obs_date, family)
        if (not day or day.isoformat() != r.known_date or
                cftc._available(day, r.outcome, kind, r.source) > r.entry_date):
            raise ValueError("Inconsistent CFTC publication date")
        data = history[code]
        i = lookup[code][r.obs_date]
        net = data[r.metric][i]
        if net is None or not np.isfinite(net):
            raise ValueError("CFTC group not available on report date")
        if audit:
            winner = cftc._winner(key, data, i, day)
            if (not winner or winner["stale"] or winner["x"]["group"] != r.metric or
                    winner["signal"] != r.signal or winner["score"] != r.score or
                    direction(winner) != r.direction):
                raise ValueError("CFTC winner differs from C13")
        votes[r.event] = int(np.sign(net)) * r.orientation
    return pd.Series(votes, dtype=int)


def frozen_votes(locks, selected):
    """Replay derived sides without refetching any positioning history."""
    vote_path = Path(locks).with_name("votes.csv.gz")
    frozen = pd.read_csv(vote_path, usecols=["source_event", "cftc_event", "cftc_vote", "cftc_basis"])
    frozen = frozen[frozen.cftc_event.ne(0)].set_index("cftc_event", verify_integrity=True)
    if (not frozen.source_event.sort_index().equals(selected.source_event.sort_index()) or
            not frozen.cftc_basis.eq("net").all() or not frozen.cftc_vote.isin([-1, 0, 1]).all()):
        raise ValueError("Wrong archived CFTC votes")
    return frozen.cftc_vote.astype(int)


def candidates(root):
    """All retained native scores, including sub-60 readings. No return columns."""
    maps = pd.read_csv(root / "c13/mapping.csv", index_col="map", keep_default_na=False)
    walk = pd.read_csv(root / "crosswalk.csv", index_col="map", keep_default_na=False)
    columns = ["tab", "role", "outcome"]
    if not walk[columns].sort_index().equals(maps[columns].sort_index()):
        raise ValueError("Crosswalk does not match this C13 map")
    catalog = pd.read_csv(root / "c13/forward_table.csv",
                          usecols=["cell", "h", "direction", "unit", "tab", "role", "band", "metric", "signal"])
    catalog = catalog[catalog.h.eq(2)].set_index("cell", verify_integrity=True)
    fields = ["event", "cell", "map", "entry_date", "obs_date", "bar_utc", "score"]
    alerts = pd.read_csv(root / "c13/events.csv", usecols=fields, index_col="event", keep_default_na=False)
    alerts = alerts[alerts.entry_date.between(START, AS_OF) & alerts["map"].isin(walk.index[walk.asset.ne("")])]
    alerts = alerts.join(walk, on="map", validate="m:1")
    types = catalog.loc[alerts.cell]
    if (not alerts.tab.isin(TABS).all() or alerts.role.eq("joint").any() or
            not alerts.orientation.isin([-1, 1]).all() or not alerts.score.between(0, 100).all() or
            not np.array_equal(types[["tab", "role"]], alerts[["tab", "role"]]) or
            not np.array_equal(types.unit, alerts["map"].map(maps.unit)) or
            not np.array_equal(types.band.ne("<60"), alerts.score.ge(60))):
        raise ValueError("Invalid C13 mapping or score")
    alerts["direction"] = types.direction.to_numpy()
    alerts["metric"] = types.metric.to_numpy()
    alerts["signal"] = types.signal.to_numpy()
    alerts["unit"] = types.unit.to_numpy()
    alerts["source"] = alerts["map"].map(maps.source)
    overlay = pd.read_csv(root / "c14/changes_overlay.csv.gz", index_col="event", keep_default_na=False)
    alerts = alerts.join(overlay, validate="1:1")
    if alerts.release_date.isna().any() or alerts.loc[alerts.tab.eq("cftc"), "release_date"].eq("").any():
        raise ValueError("Missing C14 release evidence")
    alerts["known_date"] = sample.cutoffs(alerts, maps)
    return alerts[alerts.known_date.ge(START)].reset_index(), maps


def winners(alerts):
    """One vote per tab. Opposite directions tied at that tab's high abstain."""
    key = [*KEY, "tab"]
    top = alerts[alerts.score.eq(alerts.groupby(key, sort=False).score.transform("max"))].copy()
    # Preserve the C13 anchor side for path orientation and tag alignment.
    # The CFTC net vote is supplied separately after the common freeze.
    cot = top[top.tab.eq("cftc")]
    if cot.duplicated(key).any():
        raise ValueError("Ambiguous CFTC top score")
    top["vote"] = top.direction * top.orientation
    g = top.groupby(key, sort=False).vote
    low, high = g.transform("min"), g.transform("max")
    top["conflict"] = (low < 0) & (high > 0)
    top.loc[top.conflict, "vote"] = 0
    top["neutral"] = top.direction.eq(0)
    top = top.sort_values(["neutral", "event"]).drop_duplicates(key)
    top["n_tabs"] = top.groupby(KEY, sort=False).event.transform("size")
    top["priority"] = top.tab.map({tab: i for i, tab in enumerate(TABS)})
    top["fix"] = top.source.str.contains(r"Fed H\.10|ECB EXR")
    return top.drop(columns="neutral")


def later_bar(asset, stamp, day, source):
    """Avoid entering a multi-tab basket at a bar before the day's other signal.

    The dated daily close is the default. Keep the H4 path only when that bar
    finishes later than the mapped daily cut, including early cash closes.
    """
    import exchange_calendars as xc
    from technicals import data, h4_calendar as clock

    bar = pd.Timestamp(stamp)
    if "Fed H.10" in source:
        close = pd.Timestamp(day, tz=clock.NY) + 12 * clock.HOUR
    elif "ECB EXR" in source:
        close = pd.Timestamp(day, tz="Europe/Berlin") + pd.Timedelta(hours=14, minutes=15)
    else:
        venue = data.WEEK_CALENDARS.get(asset)
        close = None
        if venue:
            try:
                clocks = clock._schedule(venue, int(day[:4]), asset if asset in {"ASX200", "VIX"} else None)
                close = clocks.loc[pd.Timestamp(day)]
            except (KeyError, ValueError, xc.errors.InvalidCalendarName):
                pass
        if close is None:
            zone, hour, minute = data.CLOCKS.get(asset, (clock.NY, 17, 0))
            close = pd.Timestamp(day, tz=zone) + pd.Timedelta(hours=hour, minutes=minute)
    return bar > close


def anchors(top):
    """Use exactly one C13 target for every score variant, regardless of sign."""
    # Prefer a NY close over a reference fixing, then a direct tape over
    # its reciprocal. No merging across known days or target entry dates.
    order = ["intraday", "fix", "inverse", "priority", "event"]
    ranked = top.assign(intraday=top.bar_utc.ne(""), inverse=top.orientation.eq(-1)).sort_values(order)
    anchor = ranked.drop_duplicates(KEY).set_index(KEY)
    mixed = ranked[ranked.intraday & ranked.n_tabs.gt(1)].set_index(KEY)
    if len(mixed):
        if not mixed.index.is_unique:
            raise ValueError("Multiple H4 votes for one basket")
        after = [later_bar(outcome.removeprefix("tech:"), stamp, day, src)
                 for outcome, stamp, day, src in zip(mixed.outcome, mixed.bar_utc, mixed.index.get_level_values(1),
                                                      anchor.loc[mixed.index, "source"], strict=True)]
        use = mixed.index[after]
        anchor.loc[use] = mixed.loc[use]
    # If distinct release dates roll to one entry, keep a genuine meeting
    # of tabs over a singleton. Within each stream keep the first known one.
    rows = anchor.reset_index()
    rows["single"] = rows.n_tabs.eq(1)
    rows = rows.sort_values(["asset", "entry_date", "single", "known_date"])
    return rows.drop_duplicates(["asset", "entry_date"]).set_index("event", verify_integrity=True)


def session_days(tapes, maps, c13):
    """Daily C13 source calendars. An archived entry also proves a session."""
    context = prices.load(tapes)
    days = {s: series.index.to_numpy("datetime64[D]").astype(int) for s, series in context.prices.items()}
    events = pd.read_csv(c13 / "events.csv", usecols=["entry_date", "map"])
    # A rolling intraday source can lose a dated entry. Restore that date
    # only as a session marker, never impute a close or invent a session.
    events["outcome"] = events["map"].map(maps.outcome)
    for name, dates in events[events.outcome.isin(days)].groupby("outcome").entry_date:
        days[name] = np.union1d(days[name], sample.days(dates))
    return days


def spacing(rows, days):
    """C13 spacing on the selected tape. All variants share the same clock."""
    last, result = {}, []
    cutoff = int(np.datetime64(FIT_END).astype(int))
    for row, day in zip(rows.itertuples(), sample.days(rows.entry_date), strict=True):
        key = (row.asset, row.single)
        dates = days.get(row.outcome)
        if dates is None:
            result.append((-1, False, "no_calendar"))
            continue
        pos = dates.searchsorted(day)
        if pos == len(dates) or dates[pos] != day:
            raise ValueError("Entry not on selected calendar")
        gap = int(pos - dates.searchsorted(last[key])) if key in last else -1
        if gap >= 0 and gap < 10:
            result.append((gap, False, "cooldown"))
            continue
        if key in last and day <= last[key]:
            raise ValueError("Entries out of order")
        last[key] = day
        # A five-day endpoint must have matured before the embargo.
        fit = not row.single and day < cutoff and pos + 5 < len(dates) and dates[pos + 5] < cutoff
        result.append((gap, bool(fit), "keep"))
    return pd.DataFrame(result, index=rows.index, columns=["gap", "fit", "status"])


def replay_flags(root, selected, maps):
    """C14 single-market logic, also valid for the sub-60 native sample."""
    features = pd.read_csv(root / "c14/price_features.csv.gz", index_col="event",
                           usecols=["event", "seasonal", "turn", "runup"]).loc[selected.index]
    peer = pd.read_csv(root / "c14/peers.csv.gz", index_col="event", usecols=["event", "peer"])
    schedule = calendar_events.load()
    metadata = maps.to_dict("index")
    statuses = []
    for mapping, known, entry in zip(selected["map"], selected.known_date, selected.entry_date, strict=True):
        events = calendar_events.events_for(metadata[mapping], schedule, known, after=entry)
        statuses.append([int(bool(v)) if v is not None else -1 for v in (events["meeting"], events["data"])])
    meeting, data = np.asarray(statuses, dtype=np.int8).T
    changed = np.where(selected.change_kind.eq("unknown"), -1, selected.change_kind.ne("").astype(int))
    gate = conditions.either(meeting, data)
    replay = pd.DataFrame({
        "c1": meeting, "c2": data, "c3": conditions.code(features.seasonal),
        "c4": conditions.code(features.turn), "c5": conditions.code(peer.loc[selected.index, "peer"]),
        "c6": conditions.both(gate, changed), "c7": conditions.both(gate, conditions.code(features.runup)),
    }, index=selected.index)
    conditions.tests(replay[FLAGS].to_numpy())
    return replay


def evidence(root, selected, maps):
    """Use archived flags wherever present, replay only missing C13 winners."""
    tagged = pd.read_csv(root / "c14/tags.csv.gz", index_col="event")
    idx = selected.index.intersection(tagged.index)
    checks = ["cell", "map", "entry_date", "known_date"]
    if not tagged.index.is_unique or not tagged.loc[idx, checks].equals(selected.loc[idx, checks]):
        raise ValueError("C14 tag clock or identity mismatch")
    missing = selected.drop(idx)
    if missing.score.ge(60).any():
        raise ValueError("Missing archived C14 tags for C13 extreme")
    tags = tagged.loc[idx, FLAGS].assign(archived=True)
    if not len(missing):
        return tags
    replay = replay_flags(root, missing, maps).assign(archived=False)
    return pd.concat([tags, replay], verify_integrity=True)


def check_tags(root, alerts, maps):
    """Test the seven-flag replay against every archived eligible C13 outcome."""
    tagged = pd.read_csv(root / "c14/tags.csv.gz", index_col="event")
    selected = alerts[alerts.event.isin(tagged.index)].set_index("event", verify_integrity=True)
    checks = ["cell", "map", "entry_date", "known_date"]
    if not tagged.loc[selected.index, checks].equals(selected[checks]):
        raise ValueError("Incorrect release or entry date")
    replay = replay_flags(root, selected, maps)
    if not np.array_equal(tagged.loc[selected.index, FLAGS], replay[FLAGS]):
        raise ValueError("Replay differs from archived C14 catalysts")
    print("C14 seven-flag matches", len(replay), flush=True)


def fit_weights(signs, target_returns, training, dates):
    """Odds of a five-session directional hit, giving each date one vote per tab."""
    training = np.asarray(training, dtype=bool)
    dates = np.asarray(dates)
    if np.any(training & ((dates >= FIT_END) | (dates < START))):
        raise ValueError("Training dates outside the first-half embargo")
    learned = []
    for tab, votes in zip(TABS, signs.T, strict=True):
        valid = training & (votes != 0) & np.isfinite(target_returns)
        signed = votes[valid] * target_returns[valid]
        hits = pd.Series((1 + np.sign(signed)) * .5, index=dates[valid]).groupby(level=0).mean()
        h, n = hits.sum(), len(hits)
        # A symmetric prior keeps tabs with sparse histories near equal weight.
        learned.append((tab, int(valid.sum()), n, h, (h + 50.) / (n - h + 50.)))
    return pd.DataFrame(learned, columns=["tab", "n", "dates", "hit_days", "weight"]).set_index("tab")


def score_baskets(scores, signs, learned):
    """Unsigned attention and signed conviction in the anchor's own quote."""
    present = np.isfinite(scores)
    if (not present.any(axis=1).all() or not np.isin(signs, [-1, 0, 1]).all() or
            np.any(~present & (signs != 0)) or np.any((scores < 0) | (scores > 100))):
        raise ValueError("Invalid tab votes")
    s = np.where(present, scores, 0.)
    high = s >= 75
    peak = s.max(axis=1)
    tied = signs * (s == peak[:, None])
    # A tie between opposing maximum scores has no direction, irrespective
    # of the number of tabs on either side. Unsigned maxima do not vote.
    peak_side = np.sign(tied.max(axis=1) + tied.min(axis=1))
    yield "count", high.sum(axis=1), (high * signs).sum(axis=1)
    yield "max", peak, peak_side * peak

    def pm(*heavy):
        return np.array([3 if tab in heavy else 1 for tab in TABS])

    for name, weights in (
            ("equal", np.ones(len(TABS))),
            ("positioning", pm("cftc", "trend")),
            ("technical", pm("technicals", "analogs")),
            ("fitted", learned.loc[list(TABS), "weight"].to_numpy())):
        denom = present @ weights
        raw = np.clip((s @ weights) / denom, 0, 100)
        signed = np.clip(((signs * s) @ weights) / denom, -100, 100)
        yield name, raw.round(10), signed.round(10)


def agreement(signs, n_tabs):
    up, down = (signs > 0).sum(axis=1), (signs < 0).sum(axis=1)
    return np.select([n_tabs == 1, up + down == 0, up + down == 1, (up > 0) & (down > 0)],
                     ["single", "unsigned", "one_signed", "disagree"], default="agree")


def score_band(method, scores):
    if method == "count":
        return np.asarray(COUNT_BANDS)[np.minimum(scores, 3).astype(int)]
    return np.asarray(BANDS)[np.searchsorted([60, 75, 90, 95, 99], scores, side="right")]


def align_outcomes(raw, old_side, side):
    """C13 excursions already carry their old direction. Zero uses up."""
    out = raw[FIELDS].copy()
    reverse = (old_side < 0) != (side < 0)
    for h in HORIZONS:
        favourable, adverse = f"mfe{h}", f"mae{h}"
        out.loc[reverse, [favourable, adverse]] = -raw.loc[reverse, [adverse, favourable]].to_numpy()
    return out


def tag_sources(selected, rows):
    """Lookup by clock, tape and direction. Do not transfer a peer across quotes."""
    ref = rows[["outcome", "bar_utc", "country", "entry_date", "known_date"]]
    aligned = ref.loc[selected.source_event]
    aligned.index = selected.index
    same = selected[ref.columns].eq(aligned).all(axis=1) & selected.direction.eq(selected.vote * selected.orientation)
    match = selected.loc[same, ["source_event", "direction", "priority"]].copy()
    match["alt"] = match.index != match.source_event
    match = match.sort_values(["alt", "priority"]).reset_index()
    match = match.drop_duplicates(["source_event", "direction"])
    return match.set_index(["source_event", "direction"]).event


def align_tags(tags, tag_index, source, direction):
    key = pd.MultiIndex.from_arrays([source, direction])
    matched = tag_index.reindex(key).to_numpy()
    missing = pd.isna(matched)
    ids = np.where(missing, source, matched).astype(int)
    aligned = tags.loc[ids].reset_index(drop=True)
    aligned.loc[missing, ["c3", "c4", "c5", "c6", "c7"]] = -1
    aligned["tag_event"] = ids
    aligned["tag_mode"] = np.select([missing, ids == source], ["calendar", "anchor"], default="aligned")
    return aligned.rename(columns={"archived": "tag_archived"})


def lookup():
    ids = {}
    for method in METHODS:
        for signal, direction, unit, band in product(SIGNALS, (-1, 0, 1), ("%", "bp"),
                                                      COUNT_BANDS if method == "count" else BANDS):
            if signal == "single" and method != "equal":
                continue
            ids[(method, signal, direction, unit, band)] = 200001 + len(ids)
    return ids


def write(table, path):
    opts = {"method": "gzip", "mtime": 0, "compresslevel": 5} if path.suffix == ".gz" else None
    precision = "%.17g" if path.name == "weights.csv" else "%.13g"
    table.to_csv(path, index=False, lineterminator="\n", compression=opts, float_format=precision)


def read_locks(path, rows):
    """Require the frozen spacing record to belong to this exact set of anchors."""
    lock = pd.read_csv(path, index_col="event")
    missing = lock.status.eq("no_calendar")
    keep = lock.status.eq("keep")
    if (not lock.index.equals(rows.index) or lock.isna().any().any() or
            lock.fit.dtype != bool or not lock.status.isin(["keep", "cooldown", "no_calendar"]).all() or
            (lock.fit & (~keep | rows.single | rows.entry_date.ge(FIT_END))).any() or
            (missing & lock.gap.ne(-1)).any() or
            not np.array_equal(keep, ~missing & (lock.gap.eq(-1) | lock.gap.ge(10))) or
            (lock.gap < -1).any()):
        raise ValueError("Wrong or inconsistent spacing archive")
    return lock


def build(root, output, *, tapes=None, locks=None, audit_tags=False, report_cache=None, audit_cftc=False):
    """Recreate from original tapes or a frozen file of derived spacing decisions."""
    root, output = Path(root), external(output)
    output.mkdir(exist_ok=True, parents=True)
    alerts, maps = candidates(root)
    if audit_tags:
        check_tags(root, alerts, maps)
    top = winners(alerts)
    net = None
    if locks is not None and audit_cftc:
        raise ValueError("Replay CFTC reports without --locks")
    cot = alerts[alerts.tab.eq("cftc")]
    if locks is None and len(cot):
        history = reports(report_cache or root / "cftc")
        net = participant_votes(cot, maps, history, audit=audit_cftc)
        diff = cot.direction * cot.orientation != cot.event.map(net)
        multi = top[top.tab.eq("cftc") & top.n_tabs.gt(1)]
        print("Net side differs from C13", int(diff.sum()), "of", len(cot), "and",
              int((multi.vote != multi.event.map(net)).sum()), "of", len(multi), "multitab votes", flush=True)
        del history
    del cot
    print("Eligible C13 readings", len(alerts), "tab votes", len(top), flush=True)
    if audit_tags:
        entry_only = alerts.groupby(["asset", "entry_date"]).tab.nunique().ge(2).sum()
        print("Scores >=60", int(alerts.score.ge(60).sum()), "opposing top ties", int(top.conflict.sum()),
              "multi-tab by entry alone", int(entry_only), flush=True)
    del alerts
    rows = anchors(top)
    print("Multi-tab after matching public date", int((~rows.single).sum()), flush=True)
    if locks is None:
        days = session_days(tapes or root / "tapes", maps, root / "c13")
        lock = spacing(rows, days)
        del days
    else:
        lock = read_locks(locks, rows)
    write(lock.reset_index(), output / "locks.csv.gz")
    print("Spacing", lock.status.value_counts().to_dict(), flush=True)
    rows = rows.loc[lock.index[lock.status.eq("keep")]].copy()
    selected = top.merge(rows.reset_index()[["event", *KEY]].rename(columns={"event": "source_event"}),
                         on=KEY, validate="m:1").set_index("event", verify_integrity=True)
    del top
    cot = selected.tab.eq("cftc")
    if cot.any():
        if locks is not None:
            net = frozen_votes(locks, selected.loc[cot])
        selected.loc[cot, "vote"] = net.loc[selected.index[cot]].to_numpy()
    tags = evidence(root, selected, maps)
    tag_index = tag_sources(selected, rows)

    def panel(column):
        return selected.pivot(index="source_event", columns="tab", values=column).reindex(index=rows.index, columns=TABS)

    levels, votes = panel("score"), panel("vote")
    scores = levels.to_numpy()
    signs = votes.fillna(0).to_numpy(dtype=int) * rows.orientation.to_numpy()[:, None]
    n_tabs = rows.n_tabs.to_numpy()
    if not np.array_equal(np.isfinite(scores).sum(axis=1), n_tabs):
        raise ValueError("Repeated or missing votes")
    signal = agreement(signs, n_tabs)
    selected["origin"] = selected.index
    audit = panel("origin").fillna(0).astype(int).add_suffix("_event").rename_axis(index="source_event")
    audit = audit.join(votes.add_suffix("_vote")).join(levels.add_suffix("_score"))
    audit["cftc_basis"] = np.where(audit.cftc_event.ne(0), "net", "")
    audit["conflicts"] = panel("conflict").eq(True).sum(axis=1)
    audit["n_signed"] = (signs != 0).sum(axis=1)
    audit["n75"] = (scores >= 75).sum(axis=1)
    audit["signal"] = signal
    write(audit.reset_index(), output / "votes.csv.gz")
    if audit_tags:
        multi = rows[~rows.single]
        print("Retained multi-tab", len(multi), "assets", multi.asset.nunique(), "dates",
              multi.entry_date.nunique(), "tabs per observation", multi.n_tabs.value_counts().to_dict(),
              "votes", votes.loc[multi.index].count().to_dict(), flush=True)
    del selected, votes, levels

    # Paths are read only after the clocks, anchors and per-tab votes are fixed.
    raw = pd.read_csv(root / "c13/events.csv", index_col="event",
                      usecols=["event", "sd60", "r2", "r5", "r10"]).loc[rows.index]
    raw = raw.join(pd.read_csv(root / "c13/excursions.csv", index_col="event"), validate="1:1")
    learned = fit_weights(signs, raw.r5.to_numpy(), lock.loc[rows.index, "fit"], rows.entry_date)
    write(learned.reset_index(), output / "weights.csv")
    print("Weights", learned, sep="\n", flush=True)
    common_cols = ["map", "obs_date", "entry_date", "known_date", "bar_utc", "asset", "country",
                   "orientation", "n_tabs", "unit"]
    common = rows[common_cols].assign(sd60=raw.sd60, signal=signal, n75=audit.n75,
                                     tab="combined", role="own", source_event=rows.index)
    output_frames = []
    cells = lookup()
    for method, score, signed in score_baskets(scores, signs, learned):
        include = np.ones(len(rows), bool) if method == "equal" else n_tabs >= 2
        if method == "fitted":
            include &= rows.known_date.ge(SPLIT).to_numpy()
        frame = common.loc[include].copy()
        side = np.sign(signed[include]).astype(int)
        frame["metric"] = method
        frame["direction"] = side
        frame["canonical_direction"] = side * frame.orientation
        frame["score"], frame["signed_score"] = score[include], signed[include]
        frame["band"] = score_band(method, score[include])
        frame["cell"] = [cells[(method, *k)] for k in zip(frame.signal, side, frame.unit, frame.band, strict=True)]
        outcomes = align_outcomes(raw.loc[include], rows.direction.to_numpy()[include], side)
        flags = align_tags(tags, tag_index, frame.index.to_numpy(), side)
        output_frames.append(pd.concat([frame.reset_index(drop=True), outcomes.reset_index(drop=True), flags], axis=1))
    result = pd.concat(output_frames, ignore_index=True)
    result.insert(0, "event", 2000001 + np.arange(len(result)))
    header = ["event", "cell", *IDENTITY]
    write(result[header + [k for k in result if k not in header]], output / "events.csv.gz")
    print("Combined events", result.groupby(["metric", "signal"]).size().unstack(fill_value=0), sep="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--tapes", type=Path)
    parser.add_argument("--locks", type=Path)
    parser.add_argument("--audit-tags", action="store_true")
    parser.add_argument("--report-cache", type=Path)
    parser.add_argument("--audit-cftc", action="store_true", help="Also replay every winning group and score")
    build(**vars(parser.parse_args()))
