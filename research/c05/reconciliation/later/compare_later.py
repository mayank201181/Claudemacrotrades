"""Verify a second unmodified A51 release against the fixed TL1 and public TM1 replay.

No network calls. Read the two A51 checkouts, the TL1 checkout and recovered
public histories. The temporary directory contains symlinks and derived data.
"""
import argparse
import csv
import hashlib
import json
from itertools import combinations
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from collect_extra import check
from reconcile import KEYS, compare, read, read_bars, window


def commit(path):
    return subprocess.check_output(["git", "-C", path, "rev-parse", "HEAD"], text=True).strip()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(a, b, source, links):
    """Select later histories by dates and source rules before checking published results."""
    manifest = read(source / "supplemental/manifest.json")
    with (source / "fresh-v2/coverage.csv").open() as f:
        actual = {r["asset"]: r for r in csv.DictReader(f)}
    for directory in ("tech", "supplemental"):
        (links / directory).mkdir()
    for directory in ("official", "tm1", "tl1"):
        (links / directory).symlink_to(source / directory)
    early = {item["id"]: item for item in read(a / "indicators.json")["assets"]}
    rows = []
    for asset in read(b / "indicators.json")["assets"]:
        key = asset["id"]
        first, last = early[key]["daily"] or "", asset["daily"] or ""
        change = "advanced" if last > first else "regressed" if last < first else "unchanged"
        path = source / "tech" / (key + ".csv")
        fields = dict(asset=key, incident_date=first, later_date=last, move=change,
                      later_status=asset["status"])
        if change != "unchanged":
            # For a date regression, end the series at the reported close.
            # Do not use a later supplemental quote with an older date.
            manifest.pop(key, None)
        if change == "advanced":
            source_row = actual[key]
            assert source_row["status"] == "fresh" and source_row["state_last"] == last
            assert "17:00 America/New_York" in source_row["source"]
            earlier = read_bars(path).close.loc[:first]
            path = next(p for p in (source / "fresh-v2" / d / path.name for d in ("states", "bars")) if p.exists())
            current = read_bars(path).close.loc[:last]
            assert current.index[-1] == last and current.loc[earlier.index].equals(earlier)
            assert len(current.loc[first:].iloc[1:]) == 1
            fields.update(extra_prior_dates=len(current.loc[:first])-len(earlier),
                          shared_dates=len(earlier), revised_closes=0)
        if manifest.get(key, {}).get("accepted"):
            path = source / "supplemental" / path.name
            (links / "supplemental" / path.name).symlink_to(path)
        elif path.exists():
            (links / "tech" / path.name).symlink_to(path)
        if path.exists() and last:
            c = read_bars(path).close.loc[:last]
            fields.update(source_path=str(path.relative_to(source)), sha256=sha(path), bars=len(c),
                          recovered_date=c.index[-1] if not c.empty else None)
            if len(c) >= 200 and c.index[-1] == last:
                test = check(c, read(b / "indicator-assets" / path.with_suffix(".json").name)["rows"])
                fields.update(**test, all_checks=all(test.values()))
                if change != "unchanged":
                    assert fields["all_checks"], key
        rows.append(fields)
    (links / "supplemental/manifest.json").write_text(json.dumps(manifest))
    metadata = pd.DataFrame(rows).sort_values("asset").set_index("asset")
    assert metadata.loc[metadata.move != "unchanged", "all_checks"].eq(True).all()
    return metadata


def write(frame, path):
    frame.to_csv(path, float_format="%.8g", lineterminator="\n")


def run(repo, cache, data, later, out):
    early, trend = data / "technicals-data", data / "trend-data"
    ids = {k: commit(v) for k, v in dict(main=repo, incident=early, later=later, trend=trend).items()}
    expected = read(HERE.parents[1] / "feed_review/releases.json")
    for path, name in ((early, "early"), (later, "late")):
        index = read(path / "indicators.json")
        digest = hashlib.sha256(json.dumps(index, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        assert digest == expected[name]["canonical_sha256"]
    labels = read(trend / "labels.json")
    assert sha(trend / "labels.json") == read(HERE.parents[1] / "context_checks.json")["labels_sha256"]
    assert expected["early"]["snapshot_utc"] < labels["generated_utc"] < expected["late"]["snapshot_utc"]
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as d:
        root = Path(d)
        (root / "trend-data").symlink_to(trend)
        (root / "technicals-data").symlink_to(later)
        metadata = stage(early, later, cache, root)
        compare(repo, root, root, root)
        states, pairs, attr = [pd.read_csv(root / (f + ".csv"), index_col="asset") for f in
                               ("states", "disagreement", "attribution")]
    prior = pd.read_csv(HERE.parent / "states.csv", index_col="asset")
    assert prior.index.equals(states.index) and states.index.equals(metadata.index)
    pd.testing.assert_frame_equal(prior.filter(regex="^(TL1|TM1)_"), states.filter(regex="^(TL1|TM1)_"))
    states = states.join(metadata[["move", "incident_date", "later_status"]])
    shifts = states.move.ne("unchanged")
    states.loc[states.move.eq("advanced"), "A58_source"] = "reacquired NY17 hourly roll"
    assert states.loc[shifts, "A51_replay"].eq("agrees").all()
    assert (states.loc[shifts, "A58_fast"] == states.loc[shifts, "A51_fast"]).all()
    assert metadata.later_date.eq(states.last_bar_date.fillna("")).all()
    # Exclude the duplicate TM1 exposures on separate ETF rows from aggregate M figures.
    unique = states.TM1_id.isna() | states.TL1_id.notna()
    assert states.loc[unique, "TM1_id"].count() == states.TM1_id.nunique()
    headline = []
    for left, right in combinations(KEYS, 2):
        tag = left + right
        view = pairs.loc[unique] if left == "M" else pairs
        n, count = int(view[tag + "_n"].sum()), int(view[tag + "_diff"].sum())
        assert 0 <= count <= n
        headline.append(dict(pair=tag, assets=view[tag + "_n"].count(), common_dates=n,
                             different=count, disagreement_pct=100 * count / n))
    assert attr.fast_diff.sum() == pairs.SF_diff.sum() == attr[["hysteresis_only", "bars_only", "both"]].sum().sum()
    assert pairs.FA_diff.sum() == 0
    tl = states.loc[states.TL1_id.notna()]
    assert len(tl) == len(labels["rows"]) and tl.A51_fast.notna().all()
    signed = tl.TL1_short.ne(tl.A51_fast)
    dates = tl.last_bar_date.ne(tl.TL1_last)
    current = tl.later_status.eq("fresh") & tl.TL1_lag.eq(0) & tl.sessions_behind.eq(0) & ~dates
    states["lag_as_of"] = read(later / "freshness.json")["as_of"]
    states.loc[tl.index, "short_comparison"] = "stale_common_date"
    states.loc[tl.index[dates], "short_comparison"] = "different_dates"
    states.loc[tl.index[current], "short_comparison"] = "fresh_common_date"
    states.loc[tl.index, "short_signs"] = signed.map({True: "differ", False: "agree"})
    receipts = dict(checkouts=ids, clock=labels["generated_utc"], session_window=window(labels),
                    snapshots={k:expected[k]["snapshot_utc"] for k in ("early", "late")},
                    published_sign_changes={k:int(states[k].fillna("").ne(prior[k].fillna("")).sum())
                                            for k in ("A51_fast", "A51_slow")},
                    mapped=len(tl), mapped_sign_diffs=int(signed.sum()), mapped_date_diffs=int(dates.sum()),
                    fresh_common_dates=int(current.sum()), fresh_sign_diffs=int((current & signed).sum()))
    for frame, name in [(states, "states"), (pairs, "disagreement"), (attr, "attribution"), (metadata, "inputs"),
                        (pd.DataFrame(headline).set_index("pair"), "totals")]:
        write(frame, out / (name + ".csv"))
    (out / "receipt.json").write_text(json.dumps(receipts, indent=2) + "\n")
    print(json.dumps(receipts, indent=2))
    report(out, states, pairs, attr, metadata, receipts)


def report(out, states, pairs, attr, meta, r):
    t = states[states.TL1_id.notna()]
    prior = pd.read_csv(HERE.parent / "states.csv", index_col="asset").loc[t.index]
    old_counts = pd.read_csv(HERE.parent / "disagreement.csv", index_col="asset")
    advanced = meta[meta.move.eq("advanced")]
    diff = (pairs["SF_n"] - old_counts["SF_n"]).fillna(0)
    added = len(t.index.intersection(advanced.index))
    historical = int(advanced.loc[advanced.index.intersection(t.index), "extra_prior_dates"].sum())
    assert diff.sum() == added + historical and (diff >= 0).all()
    stale = ", ".join(t.index[t.short_comparison.eq("stale_common_date")])
    waiting = ", ".join(states.index[states.A51_replay.eq("date_gap")])
    cutoff_gap = (states.later_status.eq("fresh") & states.sessions_behind.gt(0)).sum()
    blocks = states.A51_replay.value_counts()
    same = meta.move.eq("unchanged")
    prior_n = int(old_counts["SF_n"].sum())
    dates = ", ".join(t.index[t.last_bar_date.ne(t.TL1_last)])
    regressed = ", ".join(meta.index[meta.move.eq("regressed")])
    additions = ", ".join(f"{k} +{v:.0f}" for k, v in advanced.extra_prior_dates.dropna().items() if v)
    fast = int(pairs.SF_diff.sum())
    n = int(pairs.SF_n.sum())
    cutoff = r["snapshots"]["late"]
    rows = pd.read_csv(out / "totals.csv", index_col="pair")
    summary = "\n".join(f"| {key[0]} / {key[1]} | {s.assets:,.0f} | {s.different:,.0f} / "
                        f"{s.common_dates:,.0f} | {s.disagreement_pct:.2f}% |" for key, s in rows.iterrows())
    base = "https://github.com/mayank201181/Claudemacrotrades/tree/"
    lines = f"""# Second A51 cutoff

**{r['mapped_sign_diffs']}/{len(t)} latest short signs disagree.** Bar dates differ for {r['mapped_date_diffs']}, down from {(prior.last_bar_date != prior.TL1_last).sum()} in the [incident comparison](../README.md). Only {r['fresh_common_dates']} pairs of observations are both current and on the same date. Among those, {r['fresh_sign_diffs']} signs differ.

The [second unpatched A51 snapshot]({base}{r['checkouts']['later']}) at {cutoff} follows the unchanged [TL1 release]({base}{r['checkouts']['trend']}) at {r['clock']}. The [incident snapshot]({base}{r['checkouts']['incident']}) was sampled at {r['snapshots']['early']}. All three cutoffs remain separate. The later build had {states.A51_fast.count()}/{len(states)} fast signs and {states.A51_slow.count()}/{len(states)} slow signs. Across builds {r['published_sign_changes']['A51_fast']} fast and {r['published_sign_changes']['A51_slow']} slow signs changed.

- Different latest dates occur on {dates}. Pairs on the same stale date are {stale}.
- [States](states.csv) covers the full A51 roster, with the actual A51 and TL1 labels, public TM1 replay and independently recomputed A58 formula where recoverable. A58 implied by A51 is a separate algebraic proxy. The [input ledger](inputs.csv) pins the selected history, dates, bar count and digest. The [paired date review](../../feed_review/README.md) explains the two regressions.
- `later_status` is the A51 release status. `sessions_behind` and `A51_status` reproduce the lag and reason from its accompanying `freshness.json` on the Singapore clock (`lag_as_of`). The two deadlines differ on {cutoff_gap} release-current rows. The current-pair count requires both sources to be timely and the dates to agree.
- Every advancing FX endpoint ({len(advanced)}) matched the later card's rounded RSI14, both SMA directions and both durations. Every shared historical close matched the first reconstruction. The corrected state histories also contain earlier observations ({additions}). Comparing sample sizes across cutoffs must account for these dates. For the two regressions ({regressed}) the calculation stops at the earlier bar in the second build.
- Of {len(states)} rows, {blocks.get('agrees', 0)} recovered histories match the reported date and SMA directions. Date gaps affect {waiting}, and {blocks.get('short_or_missing', 0)} lack sufficient history. Among {same.sum()} rows with unchanged dates, {int((same & meta.all_checks.eq(False)).sum())} endpoint checks differ on RSI or age despite matching trend signs. These captures cannot establish exact historical data vintages. A blank denotes a check without a usable input.
- [Attribution](attribution.csv) assigns {fast:,}/{n:,} short-versus-fast disagreements to the TL1 buffer alone ({int(attr.hysteresis_only.sum()):,}), differing closes alone ({int(attr.bars_only.sum())}) or both ({int(attr.both.sum())}). They offset on {int(attr.offset.sum())} other dates. The denominator grew from {prior_n:,} to {n:,} through {added} newly aligned FX closes and {historical} additional historical matches.

## Two-year overlap

[Pairwise fractions for each market](disagreement.csv) use exact common observations in ({r['session_window'][0]}, {r['session_window'][1]}]. [Totals](totals.csv) pool asset dates and count each TM1 model once. See the [method](../README.md#reading-the-evidence) for instrument proxies, retained observations and sign conventions. M is the TM1 public replica oriented to yield or quote, P and S are TL1 primary and short, F and L are A51 5/35 and 50/200, A is the A58 5/35 formula. Historical readings are reconstructions. No authenticated TM1 rows were read.

| Pair | Markets | Differences / common dates | Share |
|---|---:|---:|---:|
{summary}

## Reproduce

Use the [original cache](../README.md#reproduce) and [fresh-v2 hourly replay](../../freshness/reproduce.md). From this directory, point T at pinned main, C at the cache, D at the original release directories and B at the later Technicals checkout from [receipt.json](receipt.json). The runner rejects any snapshot with different index or label content. A replay requires access to the captured public histories. No network access is used by this script.

```sh
python compare_later.py --repo "$T" --cache "$C" --data "$D" --later "$B" --out .
```
"""
    (out / "README.md").write_text(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("repo", "cache", "data", "later", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    run(**{k: v.resolve() for k, v in vars(parser.parse_args()).items()})
