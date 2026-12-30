"""Offline, independent D07 replay check. Uses memberships, never the producer's scores."""
import gzip
from hashlib import sha256
from itertools import islice, product
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "selection"
M = 1000


def read(file):
    return pd.read_csv(OUT / file, float_precision="round_trip")


def near(x, y):
    np.testing.assert_allclose(x, y, rtol=0, atol=6e-11, equal_nan=True)


def memberships():
    # Original menu and memberships retain the same prefix and IDs. These
    # hashes are for uncompressed CSV bytes, including the column headings.
    for filename, rows, expected in [
        ("menu", 13447, "70548e241c6ed31dc782107aa74b1634f26996364aefe74f2aa069589e0d9554"),
        ("observations", 260916, "9e8466811c8d66c75212c022d36c8642fab9714f2bf1fc5d22cc4591c2c3d4b7"),
        ("weights", 4000, "732478295c1b32fcd94f2cb02881d8ec62058c4de91dab1cf183e2d76e09c72c")
    ]:
        with gzip.open(OUT / (filename + ".csv.gz"), "rb") as f:
            assert sha256(b"".join(islice(f, rows + 1))).hexdigest() == expected
            if filename == "weights":
                assert not f.read()
    menu = read("menu.csv.gz").set_index("id", verify_integrity=True)
    e = read("observations.csv.gz")
    assert (len(menu), len(e)) == (13676, 296605)
    assert menu.loc[13447:].groupby("topic").size().to_dict() == {
        1: 3, 2: 5, 3: 7, 5: 29, 6: 2, 7: 5, 8: 4, 10: 3, 11: 2, 12: 169}
    for group, sizes in {
        "t03_checks": [12, 1425, 1410, 1382, 1367, 1352, 1331],
        "t08_baseline": [5280, 5280, 5240, 5240],
        "t12_other_finals": [52], "t11_paired_january": [20, 20],
        "t10_auxiliary": [102, 102, 53],
    }.items():
        assert menu.loc[menu.origin == group, "n"].tolist() == sizes
    assert menu.index.equals(pd.RangeIndex(len(menu)))
    assert not e.duplicated(["id", "date"]).any() and e.date.max() <= "2026-12-18"
    assert np.isfinite(e.y).all()
    assert set(menu.topic) == set(range(1, 13))
    tally = e.groupby("id").y.agg(["size", "mean", "median"]).reindex(menu.index)
    near(tally["size"].fillna(0), menu.n)
    near(tally["mean"], menu["mean"])
    near(tally["median"], menu["median"])
    for label, sign in [("up", 1), ("down", -1), ("flat", 0)]:
        near(np.bincount(e.id[np.sign(e.y) == sign], minlength=len(menu)), menu[label])
    coverage = read("coverage.csv").set_index("origin")
    near(menu.groupby("origin").size().reindex(coverage.index), coverage.rows)
    assert (coverage.archived_aggregates_verified <= coverage.rows).all()
    expected = {1: 272, 2: 1258, 3: 408, 4: 1836, 5: 442, 6: 272, 7: 646,
                8: 612, 9: 136, 11: 102, 12: 748}
    for i, n in expected.items():
        assert coverage.loc[f"t{i:02}_splits"].eq(n).all()
    bullets = menu[menu.headline > 0].sort_values("headline")
    assert bullets.headline.tolist() == list(range(1, 11))
    assert bullets.topic.tolist() == [5, 6, 1, 12, 2, 9, 10, 7, 11, 3]
    assert bullets.n.tolist() == [14, 64, 8, 17, 15, 189, 102, 21, 15, 16]
    assert bullets.index.tolist() == read("headlines.csv").id.tolist()
    for lead, n, hits, side in [("Gold", 15, 14, "up"), ("EURGBP", 23, 18, "down"),
                                ("KOSPI", 20, 17, "up")]:
        key, = menu.index[menu.lead == lead]
        assert menu.at[key, "n"] == n and menu.at[key, side] == hits
    uk = pd.read_csv(ROOT / "uk/events.csv")
    uk = uk[(uk.variant == "eurgbp_up") & (uk.era == "main")].sort_values("date")
    cross = e[e.id == menu.index[menu.lead == "EURGBP"][0]]
    assert uk.date.tolist() == cross.date.tolist() and (uk.revision_pp > 0).all()
    near(cross.y.to_numpy(), uk.proxy_gross.to_numpy())
    direct = pd.DataFrame({"id": len(menu), "date": uk.date, "y": uk.gross})
    e = pd.concat([e, direct], ignore_index=True)
    return menu, e


def make_blocks(e, mode, size):
    """Group dates independently from the production NumPy accumulation."""
    shift = pd.DateOffset(months=0 if mode == "wild_january" else 6)
    year = (pd.to_datetime(e.date) - shift).dt.year
    y = np.sign(e.y) if mode == "sign_july" else e.y
    rows = y.groupby([e.id, year]).agg(["sum", "size"]).unstack()
    years = range(year.min(), year.max()+1)
    total, count = [rows[field].reindex(index=range(size), columns=years).fillna(0).to_numpy()
                    for field in ("sum", "size")]
    return total, count, years


def validate_plan(mode, plan, years):
    assert plan.draw.tolist() == list(range(1, M+1))
    indices = [str(y) for y in years]
    weights = plan[indices].to_numpy()
    seed = dict(wild_july=1, wild_january=3, sign_july=1, resample_july=2)[mode]
    rng = np.random.default_rng([20261221, seed])
    if mode == "resample_july":
        sampled = rng.integers(len(years), size=(M, len(years)))
        compare = np.array([(sampled == j).sum(1) for j in range(len(years))]).T
        assert np.array_equal(compare, weights)
        return weights, sampled
    assert np.array_equal(np.where(rng.integers(2, size=weights.shape), 1, -1), weights)
    return weights, None


def calculate(ids, total, count, plan, sampled):
    """Compute signed scores with indexed block copies for the replacement draws."""
    s, n = total[ids], count[ids]
    denom = np.linalg.norm(s, axis=1)
    assert (denom > 0).all()
    a = np.empty((len(ids), M+1))
    a[:, 0] = s.sum(1) / denom
    if sampled is None:
        a[:, 1:] = np.einsum("ij,kj->ik", s/denom[:, None], plan)
    else:
        centered = s - (s.sum(1)/n.sum(1))[:, None] * n
        for i in range(0, len(s), 32):
            segment = slice(i, i+32)
            copied = centered[segment][:, sampled]
            active = np.einsum("ij,kj->ik", (n[segment] > 0).astype(int), plan > 0)
            sd = np.linalg.norm(copied, axis=-1)
            a[segment, 1:] = np.divide(copied.sum(-1), sd, out=np.full_like(sd, np.nan),
                                      where=(sd > 0) & (active >= 3))
    assert np.nanmax(np.abs(a)) <= np.sqrt(s.shape[1]) + 1e-10
    return np.round(a, 12)


def compare_winners(ids, signed, keys, scores):
    maximum = np.nan_to_num(np.abs(signed), nan=-1).max(0)
    valid = (maximum >= 0)
    assert np.array_equal(valid, keys != -1)
    near(maximum[valid], np.abs(scores[valid]))
    pos = np.searchsorted(ids, keys[valid])
    assert np.array_equal(ids[pos], keys[valid])
    near(signed[pos, np.where(valid)[0]], scores[valid])
    # Identical cells retain the earliest id. Round-off can split ties
    # at the last comparison decimal in this independent implementation.
    best = np.argmax(np.nan_to_num(np.abs(signed), nan=-1), axis=0)
    return int((ids[best[valid]] != keys[valid]).sum())


def tail(r, draws, score):
    near(r.score, score)
    v = draws[np.isfinite(draws)]
    assert len(v) == r.trials
    near([r.null50, r.null95], np.quantile(v, [.5, .95]))
    count = int((v >= score-1e-11).sum())
    tied = int((np.abs(v-score) <= 1e-11).sum())
    assert r.above + r.ties == count and r.ties == tied, (r, count, tied)
    near(r.p, (count+1)/(len(v)+1))
    near(r.rank_pct, 100*(len(v)-count+0.5*tied)/len(v))
    lo = 0 if count == 0 else beta.ppf(.025, count, len(v)-count+1)
    hi = 1 if count == len(v) else beta.ppf(.975, count+1, len(v)-count)
    near([r.mc95_lo, r.mc95_hi], [lo, hi])


def check_mode(mode, menu, e):
    total, count, years = make_blocks(e, mode, len(menu)+1)
    weights = read("weights.csv.gz")
    plan, drawn = validate_plan(mode, weights[weights["mode"] == mode], years)
    records = read("draws.csv.gz")
    replay = records[records["mode"] == mode].set_index("draw")
    assert replay.index.tolist() == list(range(M+1))
    topics = read("topics.csv")
    checks = topics[topics["mode"] == mode].set_index("topic")
    valid = ((count[:-1] > 0).sum(1) >= 3) & (np.linalg.norm(total[:-1], axis=1) > 0) & menu.exclude.isna()
    fixed = menu.index[menu.headline.gt(0) | menu.lead.notna()].tolist() + [len(menu)]
    special = calculate(np.array(fixed), total, count, plan, drawn)
    by_id = dict(zip(fixed, special, strict=True))
    eligible_scores = np.full(len(menu), np.nan)
    prefix = np.full(M+1, -np.inf)
    order_diffs = 0
    for t in range(1, 13):
        ids = menu.index[(menu.topic == t) & valid].to_numpy()
        assert len(ids) == checks.at[t, "eligible"]
        x = calculate(ids, total, count, plan, drawn)
        prefix = np.fmax(prefix, np.fmax.reduce(np.abs(x[ids < 13447]), axis=0))
        eligible_scores[ids] = x[:, 0]
        keys = replay[f"id_{t:02}"].to_numpy()
        score = replay[f"s_{t:02}"].to_numpy()
        order_diffs += compare_winners(ids, x, keys, score)
        assert keys[0] == checks.at[t, "winner"]
        tail(checks.loc[t], np.abs(score[1:]), abs(score[0]))
    ordered = replay[[f"s_{t:02}" for t in range(1, 13)]].abs().to_numpy()
    expected = np.argsort(-ordered, kind="stable", axis=1)[:, :3]
    assert np.array_equal(expected+1, replay[["topic1", "topic2", "topic3"]])
    maxima = np.take_along_axis(ordered, expected, axis=1)
    near(maxima, replay[["top1", "top2", "top3"]])
    near(maxima.sum(axis=1), replay.top3_sum)
    assert np.isfinite(prefix).all()
    audit = read("impact.csv")
    audit = audit[audit["mode"] == mode]
    target = {"Gold_plain": 11975, "EURGBP_direct": len(menu)}
    target.update({menu.at[i, "lead"]: i for i in menu.index[menu.lead.notna()]})
    assert set(target) == set(audit.name)
    for r in audit.itertuples():
        assert (r.labels_before, r.labels_after, r.draws) == (13447, len(menu), M)
        assert (r.eligible_before, r.eligible_after) == (valid.iloc[:13447].sum(), valid.sum())
        # A candidate with the same score after independent floating-point
        # rounding does not count as a stronger winner.
        assert r.stronger_winners == np.count_nonzero(maxima[1:, 0] > prefix[1:] + 1e-11)
        key = target[r.name]
        threshold = by_id[key][0] if key == len(menu) else eligible_scores[key]
        near(r.score, threshold * (-1 if r.name.startswith("EURGBP") else 1))
        for k, v in [("before", prefix[1:]), ("after", maxima[1:, 0])]:
            above, ties = (v > r.score+1e-11).sum(), (abs(v-r.score) < 1e-11).sum()
            assert above == getattr(r, "above_" + k) and ties == getattr(r, "ties_" + k)
            near(getattr(r, "rank_pct_" + k), 100 * (M - above - .5 * ties)/M)
            near(getattr(r, "p_" + k), (above + ties + 1)/(M+1))
    for _, row in checks.iterrows():
        ties = np.sum(np.abs(maxima[1:, 0]-row.score) < 1e-11)
        above = np.sum(maxima[1:, 0] > row.score+1e-11)
        assert ties == row.scan_ties and above == row.scan_above
        near(row.scan_p, (above+ties+1)/(M+1))
        near(row.scan_rank_pct, 100 * (M-above-.5*ties)/M)
    keys = menu.index[menu.headline > 0]
    for label in ["headlines", "ten"]:
        if label == "ten":
            keys = menu.index[(menu.headline.gt(0) & ~menu.topic.isin([3, 12])) | menu.lead.notna()]
        assert len(keys) == 10
        z = np.stack([by_id[k] for k in keys])
        order_diffs += compare_winners(keys.to_numpy(), np.abs(z), replay[label + "_id"].to_numpy(),
                                      replay[label + "_score"].to_numpy())
    primary = menu.index[menu.lead.notna()]
    trio = sum(by_id[i][0] * (-1 if menu.at[i, "lead"] == "EURGBP" else 1) for i in primary)
    summary = read("summary.csv")
    for r in summary[summary["mode"] == mode].itertuples():
        assert r.trials == M
        if r.id < 0:
            assert r.name in ("trio", "observed_winners")
            threshold = trio if r.name == "trio" else replay.top3_sum.iat[0]
            null = replay.top3_sum
        else:
            assert r.blocks == np.count_nonzero(count[r.id]) and r.n == count[r.id].sum()
            threshold = by_id[r.id][0] * r.direction
            if r.benchmark == "fixed":
                null = replay[r.name + "_fixed"]
                near(null.to_numpy(), by_id[r.id] * r.direction)
            elif r.benchmark == "topic_best":
                null = replay[f"s_{r.topic:02}"].abs()
            elif r.benchmark in ("ten_primary", "ten_headlines"):
                null = replay["ten_score" if r.benchmark == "ten_primary" else "headlines_score"]
            elif r.benchmark.startswith("place_"):
                null = replay["top" + r.benchmark[-1]]
            else:
                assert r.benchmark == "scan_best"
                null = replay.top1
        tail(r, null.to_numpy()[1:], threshold)
    if mode == "wild_july":
        ranking = read("ranked.csv.gz").set_index("id")
        near(eligible_scores, ranking.signed)
        near(pd.Series(abs(eligible_scores)).rank(ascending=False, method="min"), ranking.scan_order)
        assert set(read("winners.csv").id) == set(checks.winner)
        assert set(ranking.index[ranking.observed_winner]) == set(checks.winner)
        for r in read("exact_fixed.csv").itertuples():
            v = total[r.id, count[r.id] > 0]
            assert 2**len(v) == r.assignments and len(v) == r.blocks
            norm = np.linalg.norm(v)
            assert abs(abs(v.sum())/norm - r.score) < 1e-11
            # Exhaustively score every assignment in small batches, including
            # the unfiltered December comparator with 67 million assignments.
            a, b = np.array_split(v, 2)
            left, right = [np.array(list(product((-1, 1), repeat=len(z)))) @ z for z in (a, b)]
            kept = 0
            for start in range(0, len(left), 64):
                scores = (left[start:start+64, None] + right[None, :]) / norm
                kept += np.sum(np.round(scores, 12) >= r.score)
            assert kept == r.at_least
            near(r.unadjusted_p, r.at_least/r.assignments)
    print(mode, "ranked", valid.sum(), "labels. All 1,000 selections agree.",
          order_diffs, "equivalent ID ties")
    assert order_diffs == 0


if __name__ == "__main__":
    assert __debug__
    m, data = memberships()
    for method in ["wild_july", "resample_july", "wild_january", "sign_july"]:
        check_mode(method, m, data)
