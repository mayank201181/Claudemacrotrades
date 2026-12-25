"""Independent reconstruction of the published fit and holdout from six ledgers."""
import argparse
import csv
from datetime import date
import io
from math import isclose, sqrt
from pathlib import Path
from statistics import mean, median

CODE = Path(__file__).resolve().parent
# Event filter, split, decision, close, measure, units, reported aggregate, subset keys.
SPECS = {
    1: ({"variant": "Brent_rally_narrow_20"}, "split", "signal", "exit", "pnl",
        "USD/bbl short", "robustness.csv", "subset", "full"),
    2: ({"turn": "True"}, "set", "signal", "exit", "rank_15",
        "spot USD per 100/side", "stats.csv", "group", "full"),
    3: ({"pair": "USDJPY"}, "period", "pre", "exit10", "J10",
        "spot %", "robustness.csv", "sample", "All NY"),
    4: ({"grid": "10y round"}, "sample", "signal", "end20", "long20",
        "CMT yield decline bp", "diagnostics.csv", "cut", "original"),
    5: ({"variant": "annual"}, "split", "event", "exit", "bp",
        "cash yield rise less swap rise bp", "splits.csv", "split", "all"),
    6: ({"variant": "ES high"}, "sample", "signal", "expiry", "be_bp",
        "required credit bp", "robustness.csv", "cut", "full"),
}
REPORT_KEYS = {
    1: ({"variant": "Brent_rally_narrow_20"}, "hit_pct", "median", "mean", "t"),
    2: ({"variant": "rank_15"}, "hit", "median", "mean", "t"),
    3: ({"horizon": "J10"}, "hit_pct", "median_pct", "mean_pct", "cluster_t"),
    4: ({"grid": "10y round", "h": "20"}, "hit", "median", "mean", "t"),
    5: ({"variant": "annual"}, "hit_pct", "median_bp", "mean_bp", "t_cluster"),
    6: ({"variant": "ES high"}, "inside_pct", "median_bp", "mean_bp", "t_cost"),
}


def rows(path, **matches):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return [r for r in csv.DictReader(stream) if all(r[k] == v for k, v in matches.items())]


def active(i):
    where, tag, signal, end, measure, *_ = SPECS[i]
    events = rows(CODE / f"i{i}/events.csv", **where)
    events = sorted((r for r in events if r[tag] in ("fit", "holdout")), key=lambda r: r[signal])
    for j, row in enumerate(events):
        assert row[tag] == ("fit" if j < len(events)*7//10 else "holdout"), (i, row)
        assert date.fromisoformat(row[signal]) < date.fromisoformat(row["entry"])
        assert row["entry"] < row[end] <= "2026-12-21"
        if j:
            assert row[signal] > events[j-1][end], (i, row)
    return events


def cluster_t(data):
    """Intercept-only, CR1 by transitive date overlap, endpoints included."""
    g, last = [], ""
    m = mean(v for start, end, v in data)
    for start, end, v in sorted(data):
        if start > last:
            g.append(0.0)
        g[-1] += v - m
        last = max(last, end)
    var = len(g) / (len(g)-1) * sum(x*x for x in g) / len(data)**2
    return len(g), m / sqrt(var)


def calculate(i):
    _, tag, signal, end, measure, units, summary, key, whole = SPECS[i]
    where, hit, med, avg, t = REPORT_KEYS[i]
    events = active(i)
    for subset in ("fit", "holdout", "full"):
        group = [e for e in events if subset == "full" or e[tag] == subset]
        data = [(e["entry"], e[end], float(e[measure])) for e in group]
        n, values = len(data), [v for _, _, v in data]
        clusters, statistic = cluster_t(data)
        hits = sum((v < 200 if i == 6 else v > 0) for v in values)
        label = whole if subset == "full" else (subset.title() if i == 3 else subset)
        reference, = rows(CODE / f"i{i}" / summary, **where, **{key: label})
        assert n == clusters == int(reference["n"]), (i, subset)
        for field, expected in [(hit, hits / n * (100 if hit.endswith("_pct") else 1)),
                                (med, median(values)), (avg, mean(values)), (t, statistic)]:
            assert isclose(float(reference[field]), expected, rel_tol=1e-7, abs_tol=1e-7), (i, field)
        yield dict(item=i, group=subset, measure=units, from_signal=group[0][signal],
                   last_exit=group[-1][end], n=n, clusters=clusters,
                   count_definition="inside wings" if i == 6 else "positive", count=hits,
                   share_pct=f"{100*hits/n:.6f}", median=f"{median(values):.8f}",
                   mean=f"{mean(values):.8f}", t_cluster=f"{statistic:.8f}",
                   strict_executions=0, source=f"i{i}/events.csv")


def run(check=False):
    results = [r for i in SPECS for r in calculate(i)]
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=results[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
    dst = CODE / "scorecard.csv"
    if check:
        assert dst.read_text() == stream.getvalue(), "Regenerate scorecard.csv"
    else:
        dst.write_text(stream.getvalue())
    print(sum(r["n"] for r in results if r["group"] == "full"),
          "original-period proxy events · chronological splits, overlaps and 18 aggregates verified")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    run(parser.parse_args().check)
