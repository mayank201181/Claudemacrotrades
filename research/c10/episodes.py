"""C10 event study. Run after daily.csv. Returns are signed USDJPY moves.

The event day's session is day one. Retention is a signed, unclipped ratio
of changes, undefined when its denominator is zero. Only complete windows
can contribute a lowest low. No future BoJ stance is a forecast input.
"""
from pathlib import Path
from hashlib import sha256
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
UNKNOWN = "unknown"
UNIT = "episode"


def frame(name):
    f = pd.read_csv(ROOT / name, parse_dates=["date"])
    assert f.date.is_monotonic_increasing
    return f


def save(frame_, name):
    frame_.to_csv(ROOT / name, index=False, float_format="%.9f", date_format="%Y-%m-%d")


def starts(indicator):
    i = np.flatnonzero(np.asarray(indicator, dtype=bool))
    return i[np.r_[True, np.diff(i) > 20]] if len(i) else i


def ratio(numerator, denominator):
    if pd.isna(denominator) or denominator == 0:
        return np.nan
    return 100.0 * numerator / denominator


def change(prefix, value, ref):
    return {prefix: value, prefix + "_yen": value - ref,
            prefix + "_pct": ratio(value - ref, ref)}


def source_at(d, column, i):
    if column == "close_source" and column not in d:
        column = "source"
    return d[column].iat[i] if column in d else ""


def text_date(date):
    return date.strftime("%Y-%m-%d")


def event_path(d, k, ref):
    fields = {}
    for h in (1, 5, 10):
        sub = d.iloc[k:k+h]
        n = int(sub.low.notna().sum())
        j = int(sub.low.idxmin()) if n == h else None
        low = d.low.iat[j] if j is not None else np.nan
        fields.update(change(f"low{h}", low, ref))
        fields.update({f"low{h}_n_bars": n,
                       f"low{h}_date": d.date.iat[j] if j is not None else pd.NaT,
                       f"low{h}_source": source_at(d, "low_source", j) if j is not None else ""})
    for h in (1, 5, 10, 20):
        j = k + h - 1
        valid = j < len(d)
        fields.update(change(f"close{h}", d.close.iat[j] if valid else np.nan, ref))
        fields[f"close{h}_date"] = d.date.iat[j] if valid else pd.NaT
        fields[f"close{h}_source"] = source_at(d, "close_source", j) if valid else ""
    fields["retained_close1_at10_pct"] = ratio(fields["close10_yen"], fields["close1_yen"])
    fields["retained_low1_at10_pct"] = ratio(fields["close10_yen"], fields["low1_yen"])
    return fields


def supplemental_lows(d, e):
    """Separate, post-protocol OHLC check. Never change the primary path."""
    extra = frame("early_lows.csv").set_index("date")
    assert extra.index.is_unique and extra.low.gt(0).all() and extra.low_source.notna().all()
    alternate = d.copy()
    mask = alternate.low.isna() & alternate.date.isin(extra.index)
    for field in ("low", "low_source"):
        alternate.loc[mask, field] = alternate.loc[mask, "date"].map(extra[field])
    for row, k in enumerate(starts(d.buy)):
        if not mask.iloc[k:k+10].any():
            continue
        path = event_path(alternate, k, e.prior_close.iat[row])
        for key, value in path.items():
            if key.startswith("low") or key == "retained_low1_at10_pct":
                label = "supplemental_" + key
                if label not in e and key.endswith(("_date", "_source")):
                    e[label] = pd.Series(index=e.index, dtype=object)
                e.at[row, label] = text_date(value) if isinstance(value, pd.Timestamp) else value


def boj_fields(date, k, meetings):
    near = meetings[(meetings.session - k).abs() <= 2].copy()
    status = UNKNOWN if date.year < 1998 else "Y" if len(near) else "N"
    if status != "Y":
        empty = "no_meeting" if status == "N" else UNKNOWN
        return dict(boj_pm2=status, boj_date="", boj_delta_sessions="", boj_release_jst="",
                    boj_hawkish="", boj_hike="", boj_tighter_guidance="",
                    boj_split=empty, boj_hike_split=empty, boj_reason="", boj_source="", boj_outlook="")
    # A positive offset means the decision came AFTER the operation.
    near["offset"] = near.session - k
    near["distance"] = near.offset.abs()
    near = near.sort_values(["distance", "date"])
    assert len(near) == 1, "Multiple decisions need individual review"
    m = near.iloc[0]
    if pd.isna(m.hawkish):
        raise ValueError(f"No public BoJ classification for {m.date}")
    assert m.hawkish in ("Y", "N") and m.hike in ("Y", "N")
    return dict(boj_pm2=status, boj_date=text_date(m.date),
                boj_delta_sessions=int(m.offset), boj_release_jst=m.release_jst,
                boj_hawkish=m.hawkish, boj_hike=m.hike, boj_tighter_guidance=m.tighter_guidance,
                boj_split="hawkish" if m.hawkish == "Y" else "other_decision",
                boj_hike_split="hike" if m.hike == "Y" else "no_hike",
                boj_reason=m.rationale, boj_source=m.source, boj_outlook=m.outlook_source)


def gdelt_tier(d):
    g = frame("verbal.csv")
    if g.tier.notna().sum() == 0:
        return pd.Series(np.nan, index=d.index)
    # Unobserved dates cannot be zero. Non-session articles attach to the next session.
    g["session"] = d.date.searchsorted(g.date)
    t = g.groupby("session").tier.agg(lambda v: v.max() if v.notna().all() else np.nan)
    return t.reindex(d.index).rolling(5, min_periods=5).max()


def buy_episodes(d):
    begin = starts(d.buy)
    assert np.array_equal(begin, np.flatnonzero(d.episode))
    assert len(begin) and begin[0] > 0
    meetings = frame("boj.csv")[["date"]].merge(frame("boj_stance.csv"), how="left", on="date",
                                               validate="one_to_one")
    meetings["session"] = d.date.searchsorted(meetings.date)
    releases = frame("us_dates.csv")
    gdelt = gdelt_tier(d)
    out = []
    previous = np.nan
    for order, k in enumerate(begin):
        date = d.date.iat[k]
        end = begin[order + 1] if order + 1 < len(begin) else len(d)
        block = d.iloc[k:end]
        buys = block[block.buy == 1]
        p = d.iloc[k-1]
        ref = p.close
        on = releases[releases.date == date]
        before = releases[releases.date == p.date]
        all_us = set(on.series) | set(before.series)
        result = dict(date=date, cluster_unit=UNIT, n_episodes=1, episode_id=order+1,
                      prior_date=p.date, prior_close=ref,
                      prior_source=source_at(d, "close_source", k-1),
                      first_buy_100m=d.buy_100m.iat[k], buy_days=len(buys),
                      last_buy=buys.date.iloc[-1], episode_buy_100m=buys.buy_100m.sum(),
                      move5_pct=p.move5_pct, move20_pct=p.move20_pct, move5_sd=p.move5_sd,
                      move20_sd=p.move20_sd, rv20_pct=p.rv20, previous_trigger=previous,
                      vs_previous_yen=ref-previous, vs_previous_pct=ratio(ref-previous, previous),
                      vs_previous_sd=ratio(ref-previous, previous)*np.sqrt(252)/p.rv20
                      if p.rv20 else np.nan,
                      line_2y=p.line, gap_pct=p.gap_pct, gap_sd=p.gap_sd,
                      us_day_or_prior="Y" if all_us else "N",
                      cpi_day_or_prior="Y" if "CPI" in all_us else "N",
                      payroll_day_or_prior="Y" if "NFP" in all_us else "N",
                      us_day="|".join(on.series), us_prior="|".join(before.series),
                      gdelt_tier_prior5=gdelt.iat[k-1], mof_fsa_proxy_tier_prior5=p.verbal)
        result.update(boj_fields(date, k, meetings))
        result.update(event_path(d, k, ref))
        previous = ref
        out.append(result)
    e = pd.DataFrame(out)
    assert e.buy_days.sum() == d.buy.sum()
    assert np.isclose(e.episode_buy_100m.sum(), d.buy_100m.sum())
    return e


def summarize(e):
    result = dict(cluster_unit=UNIT, n_episodes=len(e), n_buy_days=int(e.buy_days.sum()))
    for field in ("low1_pct", "low5_pct", "low10_pct", "close1_pct", "close5_pct", "close10_pct",
                  "close20_pct", "low1_yen", "low5_yen", "low10_yen", "close1_yen", "close5_yen",
                  "close10_yen", "close20_yen", "retained_close1_at10_pct", "retained_low1_at10_pct"):
        data = e[field].dropna()
        result["n_" + field] = len(data)
        result["median_" + field] = data.median() if len(data) else np.nan
    first_down = e[(e.close1_pct < 0) & e.close10_pct.notna()]
    result["n_first_close_down"] = len(first_down)
    result["n_still_down_after10_given_first_down"] = int((first_down.close10_pct < 0).sum())
    result["median_retained_close1_at10_given_first_down_pct"] = (
        first_down.retained_close1_at10_pct.median() if len(first_down) else np.nan)
    result["n_close10_below_prior"] = int((e.close10_pct < 0).sum())
    return result


def split_table(e):
    output = []
    for period, data in [("1991-2026", e), ("2022-2026", e[e.date.dt.year >= 2022])]:
        output.append(dict(period=period, split="all", group="all", **summarize(data)))
        for field, labels in (("boj_split", ("hawkish", "other_decision", "no_meeting", UNKNOWN)),
                              ("boj_hike_split", ("hike", "no_hike", "no_meeting", UNKNOWN))):
            assert data[field].isin(labels).all()
            for label in labels:
                output.append(dict(period=period, split=field, group=label,
                                   **summarize(data[data[field] == label])))
    return pd.DataFrame(output)


def sales_table(d):
    # Yearly counts are by operation date. Episode metrics use start year
    # even when the clustered sales extend into the next calendar year.
    years = range(1991, 2012)
    sell_starts = starts(d.sell)
    first = d.iloc[sell_starts]
    out = []
    for yr in [*years, None]:
        eligible = (d.date.dt.year == yr) if yr else d.date.dt.year.isin(years)
        days = d[eligible & d.sell.eq(1)]
        k = first.index[eligible.loc[first.index]].to_numpy()
        entry = dict(year=str(yr or "1991-2011"), cluster_unit="yen-selling episode", n_episodes=len(k),
                     n_sessions=int(eligible.sum()), n_sell_days=len(days),
                     sell_100m=days.sell_100m.sum(),
                     first_sale=days.date.iloc[0] if len(days) else pd.NaT,
                     last_sale=days.date.iloc[-1] if len(days) else pd.NaT)
        for field in ("close", "move5_pct", "move20_pct", "move5_sd", "move20_sd", "rv20"):
            values = d[field].shift(1).iloc[k].dropna()
            entry["median_prior_" + field] = values.median() if len(values) else np.nan
        for h in (1, 5, 10, 20):
            moves = 100 * (d.close.shift(1-h) / d.close.shift(1) - 1)
            observed = moves.iloc[k].dropna()
            entry[f"n_close{h}"] = len(observed)
            entry[f"median_close{h}_pct"] = observed.median() if len(observed) else np.nan
            entry[f"n_close{h}_above_prior"] = int((observed > 0).sum())
        out.append(entry)
    f = pd.DataFrame(out)
    for field in ("n_sell_days", "n_episodes", "sell_100m"):
        assert np.isclose(f[field].iloc[:-1].sum(), f[field].iloc[-1])
    return f


def main():
    protocol = json.loads((ROOT / "manifest.json").read_text())
    assert sha256((ROOT / "definitions.md").read_bytes()).hexdigest() == protocol["definitions_sha256"]
    d = frame("daily.csv")
    assert d.date.is_unique and d.close.dropna().gt(0).all()
    assert d.buy.isin([0, 1]).all() and d.sell.isin([0, 1]).all()
    e = buy_episodes(d)
    splits = split_table(e)
    sales = sales_table(d)
    if (ROOT / "early_lows.csv").is_file():
        supplemental_lows(d, e)
    save(e, "episodes.csv")
    save(splits, "episode_splits.csv")
    save(sales, "yen_selling.csv")
    print(e[["date", "prior_close", "boj_pm2", "boj_split", "low1_pct", "close10_pct"]].to_string(index=False))
    print(splits[["period", "split", "group", "n_episodes", "median_low1_pct",
                  "median_close10_pct", "median_retained_close1_at10_pct"]].to_string(index=False))
    print(sales.tail(1).T)


if __name__ == "__main__":
    main()
