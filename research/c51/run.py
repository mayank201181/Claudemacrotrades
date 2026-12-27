"""Run from repo root with python -m research.c51.run [--offline]."""

from __future__ import annotations

import argparse
import subprocess

import numpy as np
import pandas as pd

from . import acquire, archive, inference, release_hours, sweden
from .design import (
    OUT,
    REPO,
    budgets,
    frame,
    idx,
    ranges,
)
from .features import augment, programme_sizes, read_terms
from .paths import Engine, eligible


def supplement(reference, stages, terms):
    """Quarantined benchmark check. No same-day claims from untimed BIS reference rates."""
    ref = Engine(reference, terms, "BIS local reference, time varies")
    by_id = {r["id"]: r for r in terms}
    out = []
    for x in stages:
        r = by_id[x["id"]]
        if not (
            x["reason"]
            and r["news"]
            and r["start"]
            and x["stage"] not in ("news", "wait")
            and x["currency"] not in ("SEK", "NOK")
        ):
            continue
        a, b = ranges(r)[x["stage"]]
        if a is None or b is None or a <= idx(r["news"]) or a > b:
            continue
        # Timing of a local fix vs first auction is unknown. Keep in its own table.
        rec = ref.window(r, x["book"], x["stage"], a, b)
        out.append(dict(**rec, ny_gap=x["reason"]))
    if out:
        frame("fix_diagnostic", out)


def norway_output(engine, norway, events):
    changes = {(r["id"], r["stage"]): r for r in events if r["test"].startswith("NO.")}
    rows, checks = [], []
    for r in norway:
        if r["sign_type"] == "change":
            other = changes.get((r["id"], r["stage"]), {})
            for k in ("matches", "control_net_bp", "control_score", "excess_bp", "excess_score"):
                r[k] = other.get(k)
            if (
                r["stage"] == "before_next"
                and not r["reason"]
                and r["period"] in ("early", "late")
                and r["news_ny"]
                and r["news_ny"] < r["first"]
            ):
                extra = engine.match(dict(r, test="NO.before_next"))
                checks.extend(extra)
                r.update(
                    matches=len(extra),
                    control_net_bp=inference.mean(x["net_bp"] for x in extra),
                    control_score=inference.mean(inference.score(x) for x in extra),
                )
                r["excess_bp"] = r["net_bp"] - r["control_net_bp"]
                r["excess_score"] = inference.score(r) - r["control_score"]
        if r.get("gross_bp") is not None:
            r["eur_nok_bp"] = -r["gross_bp"] * r["sign"]
        rows.append(r)
    frame("norway", rows)
    if checks:
        frame("norway_control_cut", checks)
    groups = []
    for horizon in ("news", "month", "before_next"):
        for period in inference.PERIODS:
            for key in ("higher", "lower", "flat", "new_level", "large_change", "both_original", "change"):
                clean = [
                    r
                    for r in rows
                    if r["stage"] == horizon
                    and not r["reason"]
                    and r["release_class"] == "monthly"
                    and not r["news_in_flow"]
                    and r["news_ny"]
                    and r["delta_nok_m"] != ""
                    and r["period"] in ("early", "late")
                ]
                clean = inference.filter_period(clean, period)
                if key == "new_level":
                    sub = [r for r in clean if r["sign_type"] == "level" and int(r["delta_nok_m"])]
                elif key == "change":
                    sub = [r for r in clean if r["sign_type"] == "change" and r["news_ny"] <= r["first"]]
                elif key in ("large_change", "both_original"):
                    sub = [
                        r
                        for r in clean
                        if r["sign_type"] == "change"
                        and (
                            r["material"] == "yes"
                            if key == "large_change"
                            else r["original"] == "yes" and r["prior_original"] == "yes"
                        )
                    ]
                else:
                    sign = {"higher": 1, "lower": -1, "flat": 0}[key]
                    sub = [
                        r
                        for r in clean
                        if r["sign_type"] == "unsigned" and np.sign(int(r["delta_nok_m"])) == sign
                    ]
                groups.append(
                    dict(
                        stage=horizon,
                        period=period,
                        group=key,
                        basis="NOK strength"
                        if key in ("higher", "lower", "flat")
                        else "level sign"
                        if key == "new_level"
                        else "change sign",
                        ids="|".join(r["id"] for r in sub),
                        **inference.summary(sub),
                        **(inference.matched(sub) if key == "change" else {}),
                    )
                )
    frame("norway_groups", groups)


def run(offline=False):
    if not (OUT / "frozen.md").is_file():
        raise ValueError("Missing design freeze")
    subprocess.run(
        ["git", "cat-file", "-e", "HEAD:research/c51/frozen.md"],
        cwd=REPO,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    terms = read_terms()
    late = archive.read_notices(terms)
    budgets({r["currency"] for r in terms})
    fx, cot = acquire.loaders()
    rx = fx.Receipts(offline)
    pub = acquire.Public(offline)
    try:
        survey = acquire.turnover(pub)
        refs = pub.attempt(
            "BIS secondary clock", lambda: acquire.bis_daily(pub, "reference"), pd.DataFrame()
        )
        spreads, hourly, direct_bid = acquire.spreads(pub, fx, rx)
        usd = acquire.prices(pub, fx, rx, {r["currency"] for r in terms}, refs, direct_bid)
        usd["Brent"] = acquire.brent(pub)
        policy = acquire.bis_daily(pub)
        positions = acquire.positions(pub, cot, terms)
        world = acquire.world(pub)
        yields = acquire.yields(pub)
    finally:
        pub.save(rx.rows)
    engine = Engine(usd, terms)
    print("1 · Schedule, original documents and size")
    programmes = programme_sizes(terms, engine, survey, refs)
    read_terms()  # derived values must never change the underlying list
    print("2 · Four stages and alternative endpoints")
    stages, norway = engine.stages()
    frame("stages", stages)
    nordics = engine.nordics()
    observed, _ = engine.stages(observed=True)
    frame("reported_ends", [x for x in observed if x["stage"] in ("first20", "rest")])
    if len(refs):
        supplement(refs, stages, terms)
    events = eligible(stages, norway)
    inference.alternatives(stages)
    print("3 · Swedish hedge")
    se = sweden.history(engine, policy, world, yields)
    print("4 · Predetermined characteristics")
    features = augment(programmes, engine, policy, positions)
    inference.describe(events, features)
    print("5 · Matched controls, Norway and family inference")
    controls = inference.add_matches(engine, events)
    release_hours.measure(engine, hourly, events, controls)
    norway_output(engine, norway, events)
    tests = inference.primary(engine, events)
    extra = eligible(*engine.stages(no_oil=True))
    shifted = eligible(*engine.stages(late_clock=True))
    complete = eligible(*engine.stages(complete_terms=True))
    inference.robustness(engine, events, extra, shifted, complete, spreads, eligible(observed, norway))
    print("6 · Same-session comparisons, current moves and calendar")
    elapsed, comparisons = sweden.analogous(engine)
    sweden.live(engine, comparisons, programmes)
    print("Appendix · Later issuer evidence, descriptive windows only")
    other_paths = archive.report(late, programmes, usd, survey, refs, policy, positions)
    read_terms()
    inference.detail(
        engine,
        stages + [r for r in nordics if r["book"] != "basket"] + other_paths,
        events,
        norway,
        elapsed,
        features,
    )
    frame("rolls", [], ["market", "date", "jump_removed_bp", "source"])
    from .charts import figures

    figures(engine, tests, events, se, world, yields, policy)
    print(tests[tests.period == "all"][["test", "n", "mean_net_bp", "q", "grade"]].to_string(index=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    run(offline=args.offline)
