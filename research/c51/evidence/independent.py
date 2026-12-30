"""Independent C51 reconstruction, limited to five requested numbers and NO.news matches.

Offline. Reads the frozen unpriced evidence and raw vendor files under C51_HOME.
Requires Python 3.11+, pandas, numpy, pyarrow. Run with python independent.py.
All outputs in C51_HOME/check, no library or file dependency on the main analysis.
"""
import csv
import hashlib
import io
import json
import math
import os
import re
import struct
from datetime import date, datetime, time, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HOME = Path(os.environ.get("C51_HOME", "/workspace/scratch/c51"))
CHECK = HOME / "check"
RAW = HOME / "fx" / "raw"
NY = ZoneInfo("America/New_York")
ONE_DAY = timedelta(days=1)
LAST = pd.Timestamp("2026-12-24")
x = pd.bdate_range("1999-01-01", LAST)
FX = x[~x.strftime("%m%d").isin(["0101", "1225"]) &
       ~x.isin(pd.to_datetime(["2016-12-26", "2017-01-02", "2022-12-26"]))]
DIGESTS = {}
INPUT_INFO = []
COVERAGE = []


def read_bytes(path):
    b = path.read_bytes()
    DIGESTS[str(path.relative_to(HOME))] = hashlib.sha256(b).hexdigest()
    return b


def evidence(name):
    with io.StringIO(read_bytes(CHECK / name).decode("utf8")) as buf:
        return list(csv.DictReader(buf))


def dump(records, name):
    frame = pd.DataFrame(records)
    frame.to_csv(CHECK / ("independent_" + name + ".csv"), index=False,
                 date_format="%Y-%m-%d", float_format="%.13g")
    return frame


def source(path, pair):
    data = read_bytes(path)
    meta = json.loads(read_bytes(Path(str(path) + ".meta")))
    if DIGESTS[str(path.relative_to(HOME))] != meta["sha256"]:
        raise ValueError(f"File and metadata disagree for {path.name}")
    INPUT_INFO.append(dict(file=path.name, pair=pair, sha256=meta["sha256"],
                           retrieved=meta["fetched_utc"]))
    return data, meta["url"]


def close_series(frame, *, origin, daily=False):
    # UTC integer stamps mark the start of each vendor bar. Only use exact opens.
    instant = pd.to_datetime(frame["time"], unit="ms" if origin == "Duka" else "s",
                             utc=True).dt.tz_convert(NY).dt.tz_localize(None)
    marks = instant.dt.normalize() + (ONE_DAY if daily else timedelta(0))
    clock = instant == instant.dt.normalize() + timedelta(hours=17 if daily else 16)
    price = frame[["open", "high", "low", "close"]]
    valid = ((price > 0).all(axis=1) & np.isfinite(price).all(axis=1)
             & (price.high > price.low) & (price.low <= price.open)
             & (price.low <= price.close) & (price.high >= price.open)
             & (price.high >= price.close))
    if origin != "Yahoo":
        valid &= frame.volume > 0
    keep = clock & valid & marks.isin(FX)
    if daily:
        keep &= marks.between("2005-01-01", "2026-11-30")
    values = pd.Series(frame.close[keep].to_numpy(), index=marks[keep].to_numpy())
    if values.index.has_duplicates:
        if values.groupby(level=0).nunique().max() > 1:
            raise ValueError("Conflicting overlapping closes")
        values = values[~values.index.duplicated()]
    return values.reindex(FX)


def get_quotes(symbol):
    """symbol is a local currency code or a named Nordic EUR cross."""
    pair = (symbol if len(symbol) == 6 else
            "EURUSD" if symbol == "EUR" else "USD" + symbol)
    cache = pd.DataFrame(index=FX)
    files = sorted(RAW.glob(f"*OANDA_{pair}_{pair}_D_*.parquet"))
    if files:
        frames = []
        for file in files:
            data, url = source(file, pair)
            assert pair in url
            frames.append(pd.read_parquet(io.BytesIO(data), engine="pyarrow"))
        cache["OANDA"] = close_series(pd.concat(frames, ignore_index=True),
                                      origin="OANDA", daily=True)
    rows = []
    for file in sorted(RAW.glob(f"{symbol}_bid_*.json")):
        data, url = source(file, pair)
        query = parse_qs(urlsplit(url).query)
        assert query["instrument"][0].replace("/", "") == pair
        assert query["offer_side"] == ["BID"] and query["interval"] == ["1HOUR"]
        bars = json.loads(data[data.index(b"(")+1:data.rindex(b")")])
        rows.extend(b for b in bars if b)
    if rows:
        quotes = pd.DataFrame(rows, columns="time open high low close volume".split())
        cache["Duka"] = close_series(quotes, origin="Duka")
    if len(symbol) == 3:
        data, _ = source(RAW / f"{symbol}_hour.json", pair)
        obj = json.loads(data)["chart"]["result"][0]
        assert obj["meta"]["longName"].replace("/", "") == pair
        quotes = pd.DataFrame(obj["indicators"]["quote"][0])
        quotes["time"] = obj["timestamp"]
        cache["Yahoo"] = close_series(quotes, origin="Yahoo")
    marks = pd.Series(np.nan, index=FX, dtype=float)
    labels = pd.Series("", index=FX)
    for name in cache:
        picked = cache[name].notna() & marks.isna()
        marks.loc[picked] = cache.loc[picked, name]
        labels.loc[picked] = name
        COVERAGE.append(dict(pair=pair, origin=name, available=cache[name].count(),
                             selected=picked.sum(), first=cache[name].first_valid_index(),
                             last=cache[name].last_valid_index()))
    assert marks.notna().equals(labels != "")
    return marks, labels


def markets(currencies):
    rates, origins = {}, {}
    for ccy in sorted(currencies):
        marks, labels = get_quotes(ccy)
        rates[ccy] = np.log(marks) if ccy == "EUR" else -np.log(marks)
        origins[ccy] = labels
    for ccy in ("NOK", "SEK"):
        crosses, labels = get_quotes("EUR" + ccy)
        implied = rates["EUR"] - np.log(crosses)
        use = rates[ccy].isna() & implied.notna()
        rates[ccy].loc[use] = implied.loc[use]
        origins[ccy].loc[use] = ("EURUSD/" + origins["EUR"].loc[use]
                                  + "+EUR" + ccy + "/" + labels.loc[use])
        COVERAGE.append(dict(pair="USD" + ccy, origin="EUR cross backfill",
                             available=implied.count(), selected=use.sum(),
                             first=implied[use].first_valid_index(),
                             last=implied[use].last_valid_index()))
    # Only the Norwegian series could use pre-2005 Nordic minute archives in
    # these five tests. Verify that there is no earlier USDNOK minute data,
    # and no need for EURUSD minutes on a day with a usable USDNOK close.
    nok_archive, _ = source(RAW / "qhs_USDNOK.qhs4", "USDNOK")
    pos, = struct.unpack_from("<I", nok_archive)
    count, = struct.unpack_from("<I", nok_archive, pos)
    assert pos + count * 10 + 8 == len(nok_archive)
    earliest_day = min(k for k, _, _ in struct.iter_unpack("<HII", nok_archive[pos+4:-4]))
    assert date(1970, 1, 1) + timedelta(days=earliest_day) >= date(2005, 1, 1)
    assert not ((FX.year < 2005) & rates["NOK"].notna() & rates["EUR"].isna()).any()
    return pd.DataFrame(rates), pd.DataFrame(origins)


def notice_day(day, clock, zone, bound=""):
    # Without a reliable hour use the printed local date unless after-close evidence exists.
    printed = date.fromisoformat(day)
    if clock:
        local = datetime.combine(printed, time.fromisoformat(clock), ZoneInfo(zone))
        ny = local.astimezone(NY)
        first = ny.date() + ONE_DAY * (ny.time() >= time(17))
    else:
        first = printed + ONE_DAY * (bound == "after NY close")
    return FX[FX.searchsorted(pd.Timestamp(first))]


def norway_inventory():
    """Recover changes from the raw official side and the bank's press text."""
    records = []
    for r in evidence("bank.csv"):
        if not r["api_row"]:  # 1999 restart has no comparable prior amount.
            continue
        day, amount, valid_from, month, operation, _ = r["api_row"].split(";")[-6:]
        fiscal = {"B": -1, "S": 1}[operation] * int(amount)
        net = fiscal
        if month >= "2025-03":
            text = re.search(r"daily net (purchases|sales).*?NOK (\d+) million", r["terms"])
            net = (1 if text[1] == "sales" else -1) * int(text[2])
            assert net - fiscal == (126 if month < "2026-03" else 124)
        issued = r["press_day"] or day
        records.append(dict(month=month, valid_from=valid_from[:10], api_day=day,
                            issued=issued, press=bool(r["press_day"]),
                            news=notice_day(issued, r["press_time"], "Europe/Oslo"),
                            fiscal_m=fiscal, net_m=net))
    records.sort(key=lambda r: (r["month"], r["valid_from"]))
    monthly = []
    for j, r in enumerate(records):
        prev = records[j-1] if j else None
        if prev and r["month"] == prev["month"]:  # Revision affects the next prior.
            continue
        assert not prev or pd.Period(r["month"], "M") == pd.Period(prev["month"], "M") + 1
        change = r["net_m"] - prev["net_m"] if prev else None
        monthly.append(dict(id="NO" + r["month"].replace("-", ""), **r,
                            prior_m=prev["net_m"] if prev else None, change_m=change,
                            sign=int(np.sign(change)) if change is not None else None))
    assert len(monthly) == 324 and len(records) == 329
    assert sum(bool(r["sign"]) for r in monthly) == 167
    assert sum(r["issued"] != r["api_day"] for r in monthly) == 7
    return monthly


def programme_filter(r):
    if r["original"] != "yes" or not r["news"] or not r["start"]:
        return "missing original dated terms"
    if r["start_status"] not in {"announced", "subsequent circular"}:
        return "inferred or later terms"
    if r["start_status"] == "subsequent circular":
        if not r["full_terms_day"] or r["full_terms_day"] >= r["start"]:
            return "late circular"
    if r["programme_role"] in {"quarterly reset", "first quarterly schedule"}:
        return "continuing formula or duplicate first schedule"
    if r["kind"] not in {"spot", "hedge", "auction"}:
        return "outside spot, outright hedge or regular auction"
    if int(r["sign"]) == 0 or not (r["pace"] or r["total"]):
        return "missing direction or size"
    if r["start"] < r["news"]:
        return "disclosed after start"
    if r["start"] > str(LAST.date()):
        return "outside sample"
    return ""


def programme_inventory():
    exclusions, candidates = [], []
    for r in evidence("announcements.csv"):
        if r["currency"] == "NOK":
            continue
        reason = programme_filter(r)
        if reason:
            exclusions.append(dict(id=r["id"], reason=reason))
            continue
        news = notice_day(r["news"], r["hour"], r["zone"], r["time_basis"])
        j = FX.searchsorted(pd.Timestamp(r["start"]))
        end = j + 19
        if r["plan_end"]:
            end = min(end, FX.searchsorted(pd.Timestamp(r["plan_end"]), side="right") - 1)
        if not j <= end < len(FX):
            exclusions.append(dict(id=r["id"], reason="empty or incomplete horizon"))
            continue
        candidates.append(dict(id=r["id"], currency=r["currency"], news=news,
                               sign=int(r["sign"]), first=FX[j], last=FX[end]))
    dump(exclusions, "excluded_programmes")
    return candidates


def read_budgets():
    books = {}
    for row in evidence("assumptions.csv"):
        key = (row["currency"], row["book"])
        if key not in books:
            books[key] = dict(weights={}, budget=float(row["round_trip_bp"]),
                              floor=float(row["normal_floor_bp"]))
        book = books[key]
        book["weights"][row["leg"]] = float(row["weight"])
        assert book["budget"] == float(row["round_trip_bp"])
        assert float(row["contribution_bp"]) == abs(float(row["weight"])) * float(row["leg_budget_bp"])
    assert books["NOK", "main"]["budget"] == 10
    return books


class Book:
    """Positive marks represent appreciation of the named local currency."""
    def __init__(self, rates, origins, weights, budget, floor):
        self.mark = sum(w * rates[c] for c, w in weights.items()) * 10000
        self.budget = budget
        self.floor = floor
        self.legs = list(weights)
        self.origins = origins
        self.moves = self.mark.diff()

    def scale(self, start):
        obs = self.moves.iloc[max(0, start - 32):start].dropna().iloc[-21:]
        if len(obs) < 21:
            return math.nan
        return max(self.floor, 1.2533 * obs.abs().mean())

    def window(self, first, last, sign, cost=True):
        i, j = FX.get_loc(first), FX.get_loc(last)
        if i < 1 or j < i:
            raise ValueError("No entry or nonpositive length")
        dur = j - i + 1
        x = self.mark.iloc[i-1:j+1].to_numpy()
        missing = np.isnan(x)
        holes = int(missing[1:-1].sum())
        normal = self.scale(i)
        issue = ""
        if missing[0] or missing[-1]:
            issue = "missing endpoint"
        elif holes * 10 > dur - 1:
            issue = "more than 10% missing interior"
        elif np.any(missing[:-2] & missing[1:-1] & missing[2:]):
            issue = "three missing in a row"
        elif not np.isfinite(normal):
            issue = "fewer than 21 observed moves in prior 32"
        elif first.year <= 2018 < last.year:
            issue = "window straddles periods"
        move = x[-1] - x[0]
        gross = sign * move
        budget = self.budget if cost else 0
        net = gross - budget
        vendor = lambda day: " ".join(f"{c}={self.origins.at[day, c] or '-'}" for c in self.legs)
        return dict(first=first, last=last, prior_close=FX[i-1], sessions=dur, holes=holes,
                    valid_moves=int(np.isfinite(np.diff(x)).sum()), sign=sign,
                    start_source=vendor(FX[i-1]), end_source=vendor(last),
                    normal_bp=normal, local_move_bp=move, gross_bp=gross, cost_bp=budget,
                    net_bp=net, score=net / (normal * math.sqrt(dur)), issue=issue)


def swedish_observations(sek):
    out = []
    for label, entry, last, sign in [
            ("EURSEK.2026", "2026-12-16", "2026-12-24", -1),
            ("SEKvsEUR.2023", "2023-09-22", "2024-01-26", 1)]:
        prior = pd.Timestamp(entry)
        final = pd.Timestamp(last)
        win = sek.window(FX[FX.get_loc(prior) + 1], final, sign, cost=False)
        assert not win["issue"]
        start_quote = math.exp(-sek.mark.loc[prior] / 10000)
        end_quote = math.exp(-sek.mark.loc[final] / 10000)
        assert math.isclose(-sign * 10000 * math.log(end_quote / start_quote),
                            win["net_bp"], abs_tol=1e-9)
        out.append(dict(test=label, id=label, start_EURSEK=start_quote,
                        end_EURSEK=end_quote, **win))
    return out


def ex_norway(candidates, books):
    out = []
    for r in candidates:
        book = books[r["currency"], "basket"]
        row = book.window(r["first"], r["last"], r["sign"])
        if r["first"] <= r["news"] <= r["last"]:
            row["issue"] = "news in implementation"
        out.append(dict(test="exNO_basket.first20", id=r["id"], news=r["news"],
                        currency=r["currency"], **row))
    return out


def norwegian_events(notices, nok):
    out = []
    for r in notices:
        if not r["sign"]:
            continue
        news = r["news"]
        calendar = pd.Period(r["month"], "M")
        months = FX[FX.to_period("M") == calendar]
        for test, a, b in [("NO.news", news, news), ("NO.month", months[0], months[-1])]:
            win = nok.window(a, b, r["sign"])
            if test == "NO.month":
                if calendar.end_time.normalize() > LAST:
                    win["issue"] = "incomplete calendar month"
                if a <= news <= b:
                    win["issue"] = "news in implementation"
            out.append({**r, "test": test, "currency": "NOK", **win})
    return out


def oslo_distance(day):
    # The only movable holidays potentially affecting a last-two-workday
    # calculation are Easter, Ascension and Whit Monday. Gregorian computus.
    y = day.year
    a, b, c = y % 19, y // 100, y % 100
    h = (19*a + b - b//4 - (b - (b+8)//25 + 1)//3 + 15) % 30
    l = (32 + 2*(b % 4) + 2*(c // 4) - h - c % 4) % 7
    z = h + l - 7*((a + 11*h + 22*l)//451) + 114
    sunday = date(y, z//31, z % 31 + 1)
    holidays = {sunday + timedelta(days=k) for k in (-3, -2, 1, 39, 50)}
    holidays.update(date(y, m, d) for m, d in [(1, 1), (5, 1), (5, 17), (12, 24),
                                                 (12, 25), (12, 26)])
    d = day.to_period("M").end_time.date()
    gaps = []
    while len(gaps) < 2:
        if d.weekday() < 5 and d not in holidays:
            gaps.append(abs((d-day.date()).days))
        d -= ONE_DAY
    return min(gaps)


def features(r, nok):
    t = r["news"]
    i = FX.get_loc(t)
    window = nok.window(t, t, 1)
    if window["issue"] or i < 64 or t == pd.Timestamp("2002-03-29"):
        return
    momentum = nok.mark.iloc[i-1] - nok.mark.iloc[i-64]
    if not math.isfinite(momentum):
        return
    same_month = FX[FX.to_period("M") == t.to_period("M")]
    zone = 1 if t in same_month[:3] else -1 if t in same_month[-3:] else 0
    return {**r, "i": i, "normal": window["normal_bp"],
            "scaled_trend": momentum / (window["normal_bp"] * math.sqrt(63)),
            "zone": zone, "quarter": t.quarter, "oslo_gap": oslo_distance(t),
            "local_move_bp": window["local_move_bp"]}


def news_distance(e, c):
    return (abs(math.log(e["normal"] / c["normal"]))
            + 0.25 * abs(e["scaled_trend"] - c["scaled_trend"])
            + 0.50 * (e["news"].weekday() != c["news"].weekday())
            + 0.25 * (np.sign(e["prior_m"]) != np.sign(c["prior_m"]))
            + 0.25 * (e["quarter"] != c["quarter"])
            + 0.25 * (e["zone"] != c["zone"])
            + 0.10 * abs(math.asinh(e["prior_m"] / 500) - math.asinh(c["prior_m"] / 500))
            + 0.25 * abs(e["oslo_gap"] - c["oslo_gap"])
            + 0.25 * (e["press"] != c["press"]))


def notice_matches(notices, nok):
    usable = [g for r in notices if r["sign"] is not None and (g := features(r, nok))]
    controls = [r for r in usable if r["sign"] == 0]
    assert len({c["news"] for c in controls}) == len(controls)
    matches, detail = [], []
    for e in usable:
        if not e["sign"]:
            continue
        valid = [c for c in controls if 0 < e["i"] - c["i"] <= 8 * 260]
        nearest = sorted(valid, key=lambda c: (news_distance(e, c), c["news"]))[:5]
        if len(nearest) < 3:
            continue
        actual = e["sign"] * e["local_move_bp"] - nok.budget
        values = []
        for rank, c in enumerate(nearest, 1):
            control_net = e["sign"] * c["local_move_bp"] - nok.budget
            values.append(control_net)
            detail.append(dict(id=e["id"], news=e["news"], event_sign=e["sign"],
                               control_id=c["id"], control_date=c["news"], rank=rank,
                               distance=news_distance(e, c), control_net_bp=control_net))
        matched_bp = float(np.mean(values))
        matches.append(dict(test="NO.news.matched_excess", id=e["id"], first=e["news"],
                            last=e["news"], controls=len(nearest), event_bp=actual,
                            control_bp=matched_bp, net_bp=actual-matched_bp, issue=""))
    dump(detail, "control_pairs")
    return matches


def summarize(events):
    df = pd.DataFrame(events)
    usable = df[df.issue == ""]
    ans, votes = [], []
    for test, group in usable.groupby("test", sort=False):
        times = group.groupby("first").net_bp.mean()
        for day, v in times.items():
            votes.append(dict(test=test, first=day, net_bp=v,
                              ids=" ".join(group[group["first"] == day].id)))
        ans.append(dict(test=test, tickets=len(group), dates=len(times),
                        start=times.index.min(), end=group["last"].max(), mean_bp=times.mean(),
                        median_bp=times.median(), positives=int((times > 0).sum()),
                        early_dates=int((times.index.year <= 2018).sum()),
                        early_mean_bp=times[times.index.year <= 2018].mean(),
                        late_dates=int((times.index.year > 2018).sum()),
                        late_mean_bp=times[times.index.year > 2018].mean()))
    dump(votes, "date_means")
    return dump(ans, "summary")


def main():
    read_bytes(CHECK / "design.md")
    read_bytes(CHECK / "norway.md")
    bank = norway_inventory()
    dump(bank, "bank_inventory")
    pool = programme_inventory()
    specification = read_budgets()
    keys = {("NOK", "main"), ("SEK", "main")} | {(r["currency"], "basket") for r in pool}
    legs = set().union(*(specification[key]["weights"] for key in keys))
    rates, tags = markets(legs)
    books = {k: Book(rates, tags, **specification[k]) for k in keys}
    sweden = swedish_observations(books["SEK", "main"])
    norwegian = norwegian_events(bank, books["NOK", "main"])
    first20 = ex_norway(pool, books)
    matches = notice_matches(bank, books["NOK", "main"])
    events = sweden + norwegian + first20
    dump(events, "events")
    dump(matches, "matches")
    print(summarize(events + matches).to_string(index=False))
    dump(COVERAGE, "coverage")
    dump(INPUT_INFO, "sources")
    (CHECK / "independent_inputs.sha256").write_text(
        "".join(f"{h}  {file}\n" for file, h in sorted(DIGESTS.items())))


if __name__ == "__main__":
    main()
