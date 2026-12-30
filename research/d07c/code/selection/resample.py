"""Run the predeclared D07 block search. No network or previous-study checkout."""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from archived_controls import ORIGINAL

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "selection"
N = 1000
SEED = 20261221
METHODS = ("wild_july", "resample_july", "wild_january", "sign_july")
DIRECTION = {"Gold": 1, "EURGBP": -1, "KOSPI": 1}
TOPICS = np.arange(1, 13)
PRECISION = 12


def save(frame, stem, *, zipped=False):
    opts = {"compression": {"method": "gzip", "compresslevel": 6, "mtime": 0}} if zipped else {}
    frame.to_csv(OUT / (stem + (".csv.gz" if zipped else ".csv")), index=False,
                 float_format="%.14g", **opts)


def inputs():
    m = pd.read_csv(OUT / "menu.csv.gz", keep_default_na=False)
    events = pd.read_csv(OUT / "observations.csv.gz", float_precision="round_trip")
    assert np.array_equal(m.id, np.arange(len(m)))
    assert events.id.between(0, len(m)-1).all()
    # The new direct OANDA tape is a fixed comparison only. It cannot win a D07 search.
    uk = pd.read_csv(ROOT / "uk/events.csv")
    uk = uk[(uk.variant == "eurgbp_up") & (uk.era == "main")].sort_values("date")
    original = events[events.id == m.index[m.lead == "EURGBP"][0]]
    assert len(uk) == 23 and uk.date.tolist() == original.date.tolist()
    np.testing.assert_allclose(original.y, uk.proxy_gross, atol=5e-10, rtol=0)
    direct = pd.DataFrame({"id": len(m), "date": uk.date, "y": uk.gross})
    return m, pd.concat([events, direct], ignore_index=True)


def panels(m, events, mode):
    """All candidates share a single block clock. Last row is the direct cross."""
    dates = pd.to_datetime(events.date)
    block = dates.dt.year if mode == "wild_january" else dates.dt.year - dates.dt.month.lt(7)
    names = np.arange(block.min(), block.max() + 1)
    loc = (events.id.to_numpy(), (block - names[0]).to_numpy())
    y = np.sign(events.y) if mode == "sign_july" else events.y
    totals = np.zeros((len(m) + 1, len(names)))
    counts = np.zeros_like(totals)
    np.add.at(totals, loc, y)
    np.add.at(counts, loc, 1)
    assert np.array_equal(counts[:-1].sum(1), m.n)
    return totals, counts, names


def generate(mode, names):
    # Use the same July sign vectors for the magnitude and hit-direction checks.
    stream = {"wild_july": 1, "resample_july": 2, "wild_january": 3, "sign_july": 1}[mode]
    rng = np.random.Generator(np.random.PCG64([SEED, stream]))
    b = len(names)
    if mode == "resample_july":
        indices = rng.integers(b, size=(N, b), dtype=np.int64)
        weights = np.stack([np.bincount(draw, minlength=b) for draw in indices])
    else:
        weights = 2 * rng.integers(2, size=(N, b), dtype=np.int64) - 1
    return weights


def scores(total, count, weights, pairs):
    """Column zero is the historical sample. Later columns are resampled scores."""
    active = count > 0
    norm = np.sqrt((total * total).sum(axis=1))
    valid = (active.sum(axis=1) >= 3) & (norm > 0)
    base = np.full(len(total), np.nan)
    np.divide(total.sum(axis=1), norm, out=base, where=valid)
    out = np.full((len(total), len(weights) + 1), np.nan)
    out[:, 0] = base
    if pairs:
        avg = np.divide(total.sum(1), count.sum(1), out=np.zeros(len(total)), where=count.sum(1) > 0)
        residual = total - avg[:, None] * count
        assert np.allclose(residual.sum(1), 0, atol=1e-8)
        used = active.astype(float) @ (weights.T > 0)
        sd = np.sqrt((residual ** 2) @ weights.T)
        ok = valid[:, None] & (used >= 3) & (sd > 0)
        np.divide(residual @ weights.T, sd, out=out[:, 1:], where=ok)
    else:
        np.divide(total @ weights.T, norm[:, None], out=out[:, 1:], where=valid[:, None])
    assert np.nanmax(np.abs(out)) <= np.sqrt(total.shape[1]) + 1e-10
    return np.round(out, PRECISION)


def evaluate(obs, null):
    """Midrank for display. Ties are adverse in the finite-sample tail."""
    null = np.round(null, PRECISION)
    obs = np.round(obs, PRECISION)
    assert np.isfinite(obs) and len(null) == N
    null = null[np.isfinite(null)]
    trials = len(null)
    assert trials
    gt, eq = (null > obs).sum(), (null == obs).sum()
    q50, q95 = np.quantile(null, [.5, .95])
    ci = binomtest(int(gt + eq), trials).proportion_ci(confidence_level=.95, method="exact")
    return dict(score=obs, trials=trials, null50=q50, null95=q95, above=gt, ties=eq,
                rank_pct=100 * (1 - (gt + 0.5 * eq)/trials), p=(gt + eq + 1)/(trials + 1),
                mc95_lo=ci.low, mc95_hi=ci.high)


def best(panel, ids):
    """A candidate can be long or short. Break ties by the first archived id."""
    index = np.array(sorted(ids), dtype=int)
    z = np.nan_to_num(np.abs(panel[index]), nan=-np.inf)
    pos = np.argmax(z, axis=0)
    cols = np.arange(z.shape[1])
    x = index[pos]
    y = panel[x, cols]
    assert np.isfinite(y[0])
    x[~np.isfinite(y)] = -1
    return x, y


def coverage_effect(mode, old_peak, top, chosen, plain, eligible):
    """Re-score the first inventory on the same draws. No changes to the null."""
    old = np.nanmax(np.stack(old_peak), axis=0)[1:]
    now = top[0, 1:]
    assert np.isfinite(old).all() and np.all(now >= old)
    rows = []
    tests = [(lead["name"], lead["t"]) for lead in chosen] + [("Gold_plain", plain)]
    for label, score in tests:
        row = dict(mode=mode, name=label, score=score,
                   labels_before=ORIGINAL, labels_after=len(eligible),
                   eligible_before=eligible[:ORIGINAL].sum(), eligible_after=eligible.sum(),
                   stronger_winners=int((now > old).sum()), draws=N)
        for key, maxima in [("before", old), ("after", now)]:
            result = evaluate(score, maxima)
            for column in ("above", "ties", "rank_pct", "p"):
                row[f"{column}_{key}"] = result[column]
        rows.append(row)
    return pd.DataFrame(rows)


def run(mode, menu, events):
    total, count, names = panels(menu, events, mode)
    weights = generate(mode, names)
    draw = np.arange(N+1)
    scores_all = scores(total, count, weights.astype(float), mode == "resample_july")
    scores_all[np.flatnonzero(menu.exclude != "")] = np.nan
    eligible = np.isfinite(scores_all[:-1, 0])
    targets = {lead: int(menu.index[menu.lead == lead][0]) for lead in DIRECTION}
    topics, columns, scores_by_topic, old_peak = [], {}, [], []
    for topic in TOPICS:
        pool = menu.index[menu.topic == topic]
        ids, signed = best(scores_all, pool)
        _, before = best(scores_all, pool[pool < ORIGINAL])
        old_peak.append(np.abs(before))
        columns[f"id_{topic:02}"], columns[f"s_{topic:02}"] = ids, signed
        scores_by_topic.append(np.abs(signed))
        topics.append(dict(mode=mode, topic=topic, labels=len(pool), eligible=eligible[pool].sum(),
                           winner=ids[0], direction=int(np.sign(signed[0])),
                           **evaluate(abs(signed[0]), abs(signed[1:]))))
    peak = np.stack(scores_by_topic)
    assert (np.isfinite(peak).sum(0) >= 3).all()
    order = np.argsort(-peak, axis=0, kind="stable")
    top = np.take_along_axis(peak, order[:3], axis=0)
    ordered = {f"topic{k+1}": order[k] + 1 for k in range(3)}
    ordered.update({f"top{k+1}": top[k] for k in range(3)})
    ordered["top3_sum"] = np.round(top.sum(0), PRECISION)

    for row in topics:
        placed = evaluate(row["score"], top[0, 1:])
        row.update({"scan_" + key: placed[key] for key in ("above", "ties", "rank_pct", "p", "mc95_lo", "mc95_hi")})

    # A restricted comparison uses one representative historical comparison
    # for each of the ten bullets, then replaces the two changed definitions.
    anchors = menu[menu.headline > 0].sort_values("headline")
    assert anchors.topic.nunique() == 10
    editorial = dict(zip(anchors.topic, anchors.id))
    replaced = dict(editorial)
    replaced.update({int(menu.at[i, "topic"]): i for i in targets.values()})
    for label, pool in [("headlines", editorial), ("ten", replaced)]:
        ids, signed = best(scores_all, pool.values())
        columns[label + "_id"], columns[label + "_score"] = ids, np.abs(signed)

    # The chosen trio is ordered among itself. This is not the ex-post top three.
    def fixed(label, index, sign):
        topic = 12 if index == len(menu) else int(menu.at[index, "topic"])
        signed = sign * scores_all[index]
        if mode != "resample_july":
            columns[label + "_fixed"] = signed
        return dict(name=label, id=index, topic=topic, n=int(count[index].sum()), direction=sign,
                    blocks=int((count[index] > 0).sum()), t=signed[0])

    chosen = [fixed(k, i, DIRECTION[k]) for k, i in targets.items()]
    direct = fixed("EURGBP_direct", len(menu), -1)
    old = [fixed("EURGBP_01", editorial[12], -1), fixed("KOSPI_11", editorial[3], 1)]
    rows = []
    for lead in chosen + [direct] + old:
        score, topic = lead["t"], lead["topic"]
        named = {k: v for k, v in lead.items() if k != "t"}
        comparisons = {"scan_best": top[0], "topic_best": peak[topic-1],
                       "ten_headlines" if lead in old else "ten_primary": columns[
                           "headlines_score" if lead in old else "ten_score"]}
        if mode != "resample_july":
            comparisons["fixed"] = columns[lead["name"] + "_fixed"]
        for basis, z in comparisons.items():
            rows.append(dict(mode=mode, **named, benchmark=basis, **evaluate(score, z[1:])))
    for pos, lead in enumerate(sorted(chosen, key=lambda r: -r["t"])):
        named = {k: v for k, v in lead.items() if k != "t"}
        rows.append(dict(mode=mode, **named, benchmark="place_" + str(pos+1),
                         **evaluate(lead["t"], top[pos, 1:])))
    rows.append(dict(mode=mode, name="trio", id=-1, topic=0, n=3, direction=1, blocks=0,
                     benchmark="three_best_sum",
                     **evaluate(sum(x["t"] for x in chosen), ordered["top3_sum"][1:])))
    rows.append(dict(mode=mode, name="observed_winners", id=-1, topic=0, n=3, direction=1, blocks=0,
                     benchmark="three_best_sum",
                     **evaluate(ordered["top3_sum"][0], ordered["top3_sum"][1:])))
    frame = pd.DataFrame(dict(mode=mode, draw=draw, **ordered, **columns))
    plans = pd.DataFrame(weights, columns=names.astype(str))
    plans.insert(0, "draw", draw[1:])
    plans.insert(0, "mode", mode)
    observed = pd.DataFrame(dict(id=menu.id, blocks=(count[:-1] > 0).sum(1), signed=scores_all[:-1, 0]))
    observed["scan_order"] = observed.signed.abs().rank(method="min", ascending=False)
    observed["topic_order"] = observed.signed.abs().groupby(menu.topic).rank(method="min", ascending=False)
    observed["observed_winner"] = observed.id.isin([x["winner"] for x in topics])
    # Same signed or reversed normalized block vector gives an identical
    # absolute score for every wild draw. Count once to describe duplication.
    first = {}
    aliases = []
    for j in range(len(menu)):
        if not eligible[j]:
            aliases.append(-1)
            continue
        u = total[j]
        z = u / u[np.argmax(np.abs(u))]
        signature = tuple(np.round(z, 12))
        aliases.append(first.setdefault(signature, j))
    observed["same_wild_test_as"] = aliases
    audit = coverage_effect(mode, old_peak, top, chosen + [direct], scores_all[11975, 0], eligible)
    return pd.DataFrame(rows), pd.DataFrame(topics), frame, plans, observed, audit


def exact_fixed(menu, events):
    """Exact unadjusted sign tails. These do not search for a better rule."""
    total, count, _ = panels(menu, events, "wild_july")
    rows = []
    def record(name, index, side):
        v = total[index, count[index] > 0] * side
        assert 1 <= len(v) <= 26
        def subset_sums(values):
            x = np.array([0.])
            for y in values:
                x = np.r_[x - y, x + y]
            return np.sort(x)
        # Split the 26-block unfiltered reference into two 13-block halves.
        # Count the full Cartesian product without storing 2**26 outcomes.
        left, right = [subset_sums(a) for a in np.array_split(v, 2)]
        norm = np.linalg.norm(v)
        observed = np.round(v.sum() / norm, PRECISION)
        floor = (observed - .5 * 10**(-PRECISION)) * norm
        hits = int((len(right) - np.searchsorted(right, floor-left, side="left")).sum())
        assignments = 2**len(v)
        rows.append(dict(name=name, id=index, n=int(count[index].sum()), blocks=len(v), score=observed,
                         at_least=hits, assignments=assignments, unadjusted_p=hits/assignments))
    for label, side in DIRECTION.items():
        record(label, menu.index[menu.lead == label][0], side)
    record("EURGBP_direct", len(menu), -1)
    record("EURGBP_01", menu.index[menu.headline == 4][0], -1)
    record("KOSPI_11", menu.index[menu.headline == 10][0], 1)
    plain, = menu.index[menu.origin.eq("t11_events") & menu.field.eq("ThroughJan")]
    record("Gold_plain", plain, 1)
    save(pd.DataFrame(rows), "exact_fixed")


def main():
    assert __debug__
    m, e = inputs()
    exact_fixed(m, e)
    results = [run(mode, m, e) for mode in METHODS]
    for i, name in enumerate(["summary", "topics", "draws", "weights"]):
        frame = pd.concat([item[i] for item in results], ignore_index=True)
        if i == 3:
            frame.iloc[:, 2:] = frame.iloc[:, 2:].fillna(0)
        save(frame, name, zipped=i >= 2)
    save(pd.concat([result[5] for result in results], ignore_index=True), "impact")
    ranks = results[0][4]
    save(ranks, "ranked", zipped=True)
    selected = ranks.merge(m, on="id")
    bullets = selected[selected.headline.gt(0)].sort_values("headline")
    save(bullets, "headlines")
    save(selected[selected.observed_winner].sort_values("scan_order"), "winners")
    print(results[0][0].to_string(index=False))
    print("Primary eligible cells", ranks.signed.notna().sum(), "of", len(ranks))


if __name__ == "__main__":
    main()
