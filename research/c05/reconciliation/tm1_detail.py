"""Independent offline states, events, FX probability board and Carver calculations.
Values move through a local in-memory pipe. The outputs contain dates, comparison
counts and numeric differences only.
"""

import argparse
import datetime as dt
import hashlib
import json
import math
import subprocess
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from collect_policy import AREAS
from tl1_check import NY, SG, us
from tm1_check import ensemble, prepare

SPEEDS = [(8, 5.3), (16, 3.75), (32, 2.65), (64, 1.87)]
TOL = 1e-9


def tape(c, rates):
    z = -100 * c if rates else np.log(c)
    s = ensemble(c, rates)
    x = s.rename(columns=dict(ma="ma_ens", ts="ts_ens", channel="don_ens", score="all_ens")).drop(columns="middle")
    x["state"] = x.state.astype(object)
    x["prev_state"] = x.state.shift()
    x["state_age"] = x.groupby(x.state.ne(x.prev_state).cumsum()).cumcount() + 1
    x["level"] = c
    for a, b in [(10, 50), (20, 100), (50, 200)]:
        spread = z.rolling(a).mean() - z.rolling(b).mean()
        x[f"ma_{a}_{b}"] = np.sign(spread.where(spread.abs() > 1e-9, 0))
    for n in (21, 63, 126, 252):
        x[f"ts_{n}"] = np.sign(z.diff(n))
    for n in (20, 55, 120, 250):
        prior = z.shift().rolling(n)
        side = (z > prior.max()).astype(int) - (z < prior.min()).astype(int)
        x[f"don_{n}"] = side.where(side != 0).ffill().fillna(0)
    r = z.diff()
    for n in (20, 60):
        x[f"rv{n}"] = np.sqrt(252 * r.pow(2).rolling(n).mean()) * (1 if rates else 100)
    x["rv20_pct3y"] = x.rv20.rolling(756, min_periods=1).apply(
        lambda v: 100 * np.nanmean(np.where(np.isnan(v), np.nan, v <= v[-1] * (1 + 1e-9))), raw=True
    )
    x["rv20_pct_chg5d"] = x.rv20_pct3y.diff(5)
    x["dist200_sig"] = (z - z.rolling(200).mean()) / (r.rolling(60).std() * math.sqrt(21))
    previous = c.shift().rolling(252)
    x["high_52w"] = previous.min() if rates else previous.max()
    x["low_52w"] = previous.max() if rates else previous.min()
    x["new_52w_high"] = (z > z.shift().rolling(252).max()).astype(int)
    x["new_52w_low"] = (z < z.shift().rolling(252).min()).astype(int)
    return x, r.abs() > 6 * r.shift().rolling(60).std()


def status(a, now, x, suspect):
    last = dt.date.fromisoformat(x.index[-1])
    cls = a["asset_class"]
    if a.get("exch_close", {}).get("tz") == NY:
        # These pseudo-runs all occur after the latest NY finality buffer.
        expected = now.date()
        while expected.weekday() > 4 or expected in us(expected.year):
            expected -= dt.timedelta(days=1)
        late = last < expected
    else:
        late = np.busday_count(last + dt.timedelta(days=1), now.astimezone(SG).date()) > 3
    if late or (cls != "rates" and x.level.tail(3).nunique() == 1):
        return "STALE"
    return "SUSPECT" if suspect.loc[x.index[-1]] else "OK"


def events(row, x):
    now, prev = x.iloc[-1], x.iloc[-2]
    if row["status"] == "STALE":
        yield "DATA_STALE", None, row["last_date"], None
        return
    if row["status"] == "SUSPECT":
        yield "DATA_SUSPECT", "XCHECK_NA", row["last_date"], None
    if now.state != prev.state:
        yield "STATE_CHANGE", prev.state + "->" + now.state, now.all_ens, prev.all_ens
    for prefix, name in [("ma_", "MA_CROSS"), ("ts_", "TS_FLIP"), ("don_", "DON_FLIP")]:
        cols = [k for k in x if k.startswith(prefix) and k[-1].isdigit()]
        for k in sorted(cols, key=lambda v: int(v.split("_")[-1]), reverse=True):
            if now[k] != prev[k]:
                yield name, k, now[k], prev[k]
    for extreme in ("high", "low"):
        k = "new_52w_" + extreme
        if now[k] and x[k].iloc[-21:-1].sum() == 0:
            yield k.upper(), None, now.level, now[extreme + "_52w"]
    if now.rv20_pct3y >= 90 > prev.rv20_pct3y:
        yield "VOL_HIGH", None, now.rv20_pct3y, prev.rv20_pct3y
    if now.rv20_pct_chg5d >= 25 - 1e-9 > prev.rv20_pct_chg5d:
        yield "VOL_JUMP", None, now.rv20_pct3y, x.rv20_pct3y.iloc[-6]
    d, old = now.dist200_sig, prev.dist200_sig
    if d > 2 >= old:
        yield "STRETCH_UP", None, d, old
    if d < -2 <= old:
        yield "STRETCH_DN", None, d, old
    if abs(d) <= 2 < abs(old):
        yield "STRETCH_END", None, d, old


def probability_board(a, row, params):
    for side in ("up", "down"):
        for k in (1, 2):
            scale = params["touch_lookup"].get(f"{a['fx_group']}|{k:.2f}|{side}")
            multiple = scale if scale is not None else 1.0
            prob = math.erfc(k / (multiple * math.sqrt(2)))
            d = (1 if side == "up" else -1) * k * row["rv60"] / 100 / math.sqrt(12)
            yield dict(
                run_date=row["run_date"],
                pair=a["asset_id"],
                last_date=row["last_date"],
                spot=row["level"],
                h=21,
                k=k,
                side=side,
                barrier=row["level"] * math.exp(d),
                p_model=math.erfc(k / math.sqrt(2)),
                rv60=row["rv60"],
                vol_mult=multiple,
                lookup_hit="Y" if scale is not None else "N",
                p_adj=prob,
                fair_per100=prob * 100,
            )


def carver(c, rates):
    p = -100 * c if rates else c
    d = p.diff().iloc[1:]
    # The seed includes one extra squared first move. Add the decaying
    # initial variance term to a standard exponentially weighted variance.
    var = d.ewm(span=35, adjust=False).var(bias=True) + d.iloc[0] ** 2 * (17 / 18) ** np.arange(len(d))
    raw = np.sqrt(var)
    floor = raw.rolling(500, min_periods=1).quantile(0.05, interpolation="lower")
    i = np.arange(1, len(p))
    fixed = floor.where((i == 1) | (i % 20 == 0)).ffill()

    def ew(n):
        return p.ewm(span=n, adjust=False).mean()

    spreads = pd.DataFrame({n: (ew(n) - ew(4 * n)) * s for n, s in SPEEDS})

    def matrix(minimum):
        vol = np.maximum(raw, minimum)
        return spreads.div(vol, axis=0).clip(-20, 20).to_numpy(), vol.to_numpy()

    history, _ = matrix(fixed)
    current, vol = matrix(floor)
    return history, current, vol


def forecasts(rows, inputs, policy, cutoff):
    pooled, outputs = [], []
    for row in rows:
        name, last = row["asset_id"], row["last_date"]
        result = dict(
            asset_id=name, last_date=last, ewmac=[None] * 4, trend=None, carry=None, carry_note=None, combined=None
        )
        outputs.append(result)
        if row["status"] == "STALE":
            continue
        (x, _), (h, tail, vol) = inputs[name]
        i = x.index.get_loc(last)
        pool = h[max(300, i + 1 - 1260) : i + 1].copy()
        pool[-1] = tail[i]
        pooled.append(pool[np.isfinite(pool).all(axis=1)])
        result["ewmac"] = tail[i].tolist()
        if row["asset_class"] == "fx":
            fx = (name[:3], name[3:])
            rates = []
            for symbol in fx:
                observations = policy.get(AREAS[symbol], {})
                prior = [d for d in observations if d <= cutoff]
                if not prior:
                    result["carry_note"] = "no BIS policy rate for " + symbol
                    break
                rates.append(observations[max(prior)])
            if len(rates) == 2:
                ann = vol[i - 1] * 1600 / row["level"]
                result["carry"] = float(np.clip((rates[0] - rates[1]) * 30 / ann, -20, 20))
                result["carry_note"] = " ".join(f"{ccy} {rate:g}" for ccy, rate in zip(fx, rates))
    corr = np.corrcoef(np.vstack(pooled), rowvar=False)
    fdm = float(1 / np.sqrt(np.maximum(corr, 0).mean()))
    for result in outputs:
        if result["ewmac"][0] is not None:
            result["trend"] = float(np.clip(fdm * np.mean(result["ewmac"]), -20, 20))
            carry = result["carry"]
            combo = result["trend"] if carry is None else (3 * result["trend"] + 2 * carry) / math.sqrt(13)
            result["combined"] = float(np.clip(combo, -20, 20))
    return dict(rows=outputs, fdm=fdm)


def reference(now, assets, inputs, params, policy):
    run_date = now.astimezone(SG).date().isoformat()
    day = now.date().isoformat()
    result = dict(states=[], events=[], barriers=[])
    for a in assets:
        name, cls = a["asset_id"], a["asset_class"]
        (all_rows, suspect), _ = inputs[name]
        x = all_rows.loc[:day]
        r = x.iloc[-1].to_dict()
        r.update(
            run_date=run_date,
            asset_id=name,
            asset_class=cls,
            last_date=x.index[-1],
            bar_final="Y",
            status=status(a, now, x, suspect),
            xcheck_move=None,
            oos_hit21=params["state_stats"][cls + "|" + r["state"]],
        )
        result["states"].append(r)
        for kind, detail, val, prev in events(r, x):
            result["events"].append(
                dict(
                    seq=len(result["events"]),
                    run_date=run_date,
                    asset_id=name,
                    event_type=kind,
                    detail=detail,
                    value=val,
                    prev=prev,
                )
            )
        if cls == "fx" and r["status"] != "STALE":
            result["barriers"].extend(probability_board(a, r, params))
    counts = Counter(r["status"] for r in result["states"])
    n = len(assets)
    coverage = 1 - counts["STALE"] / n
    last = defaultdict(Counter)
    for r in result["states"]:
        last[r["asset_class"]][r["last_date"]] += 1
    result["meta"] = dict(
        run_date=run_date,
        run_utc=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        params_version=params["params_version"],
        n_assets=n,
        n_ok=counts["OK"],
        n_stale=counts["STALE"],
        n_suspect=counts["SUSPECT"],
        n_events=len(result["events"]),
        last_bar_utc=None,
        data_path="server",
        status="OK" if coverage >= 0.9 else "PARTIAL" if coverage >= 0.5 else "NO_DATA",
        as_of={k: max(x, key=lambda d: (x[d], d)) for k, x in last.items()},
    )
    result["forecasts"] = forecasts(result["states"], inputs, policy, day)
    return result


def machine_row_check(records, dictionaries, digits, diffs):
    """Compare each published monitor token with independently rounded Python fields.

    Symbols, dates and sequence order are part of the test. Numerical values
    are never printed or written. A difference leaves only a field count.
    """
    for tokens, (block, row) in zip(records, dictionaries, strict=True):
        assert tokens[0] == block
        pxdp = digits.get(row.get("asset_id", row.get("pair")))
        if block == "META":
            spec = "run_date run_utc params_version n_assets n_ok n_stale n_suspect n_events last_bar_utc data_path"
        elif block == "STATE":
            spec = (
                "run_date asset_id asset_class last_date bar_final status xcheck_move:2 level:px "
                "ma_ens:2 ts_ens:2 don_ens:2 all_ens:2 state prev_state state_age "
                "ma_10_50 ma_20_100 ma_50_200 ts_21 ts_63 ts_126 ts_252 don_20 don_55 don_120 don_250 "
                "dist200_sig:2 rv20:1 rv60:1 rv20_pct3y:0 rv20_pct_chg5d:0 high_52w:px low_52w:px "
                "new_52w_high new_52w_low oos_hit21:3"
            )
        elif block == "EVENT":
            kind = row["event_type"]
            dp = (
                "0"
                if kind.startswith("VOL") or kind in {"MA_CROSS", "TS_FLIP", "DON_FLIP"}
                else ("px" if kind.startswith("NEW_") else "2")
            )
            spec = f"run_date asset_id event_type detail value:{dp} prev:{dp}"
        elif block == "BARRIER":
            spec = (
                "run_date pair last_date spot:px rv60:1 h k:1 side barrier:px p_model:3 "
                "vol_mult:2 lookup_hit p_adj:3 fair_per100:1"
            )
        else:
            raise ValueError("Unknown report row")
        for actual, item in zip(tokens[1:], spec.split(), strict=True):
            key, _, fmt = item.partition(":")
            value = row[key]
            if value is None:
                expected = "NA"
            elif isinstance(value, str):
                expected = value
            else:
                dp = pxdp if fmt == "px" else int(fmt or 0)
                d = Decimal(str(value)).quantize(Decimal(1).scaleb(-dp), rounding=ROUND_HALF_UP)
                expected = format(d if d else abs(d), f".{dp}f")
            compare(actual, expected, diffs, f"machine.{block}.{key}")


def machine_rows(output):
    yield "META", output["meta"]
    for section, block in [("states", "STATE"), ("events", "EVENT"), ("barriers", "BARRIER")]:
        for row in output[section]:
            yield block, row


def forecast_block_check(machine, output, diffs):
    """Check the one-decimal signed report separately from unrounded forecasts."""

    def token(value):
        if value is None:
            return "NA"
        # Number.toFixed rounds the actual binary number, unlike fmtNum.
        precise = Decimal.from_float(float(value))
        d = precise.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        return format(d, "+.1f")

    for tokens, row in zip(machine, output["forecasts"]["rows"], strict=True):
        assert tokens[0] == "FORECAST"
        values = dict(run_date=output["meta"]["run_date"], asset_id=row["asset_id"], last_date=row["last_date"])
        values.update({f"ewmac{k}": token(v) for (k, _), v in zip(SPEEDS, row["ewmac"], strict=True)})
        values.update({k: token(row[k]) for k in ("trend", "carry", "combined")})
        for actual, (key, expected) in zip(tokens[1:], values.items(), strict=True):
            compare(actual, expected, diffs, f"machine.FORECAST.{key}")


def compare(x, y, diffs, k=""):
    if isinstance(x, dict) and isinstance(y, dict):
        assert set(x) == set(y), (k, set(x) ^ set(y))
        for key in x:
            compare(x[key], y[key], diffs, k + "." + key if k else key)
        return
    if isinstance(x, list) and isinstance(y, list):
        assert len(x) == len(y), (k, len(x), len(y))
        for i, (a, b) in enumerate(zip(x, y)):
            name = k + str(SPEEDS[i][0]) if k.endswith("ewmac") else k
            compare(a, b, diffs, name)
        return
    rec = diffs[k]
    rec["n"] += 1
    rec["observed"] += int(x is not None)
    if isinstance(x, (float, int)) and isinstance(y, (float, int)):
        delta = abs(x - y)
        assert math.isfinite(delta)
        rec["max_abs_diff"] = max(delta, rec["max_abs_diff"] or 0.0)
        rec["different"] += int(delta > TOL)
    else:
        rec["different"] += int(x != y)


def run(repo, cache, release, out):
    doc = json.loads((release / "labels.json").read_text())
    anchor = dt.datetime.fromisoformat(doc["generated_utc"])
    frames, _ = prepare(doc, cache)
    policy = json.loads((cache / "tm1-policy/policy.json").read_text())
    receipt = json.loads((cache / "tm1-policy/receipt.json").read_text())
    raw = (cache / "tm1-policy/raw" / receipt["key"]).read_bytes() if receipt["included"] else b""
    if raw:
        record = json.loads((cache / "tm1-policy/raw" / (receipt["key"] + ".json")).read_text())
        assert hashlib.sha256(raw).hexdigest() == record["sha256"]
    days = sorted({d for f in frames.values() for d in f.index[-60:]})
    clocks = [dt.datetime.combine(dt.date.fromisoformat(d), anchor.timetz()) for d in days]
    assert all(
        x.astimezone(SG).date() > x.date() and x.astimezone(ZoneInfo(NY)).time() >= dt.time(17, 30) and x <= anchor
        for x in clocks
    )
    args = dict(
        series={a: list(f.items()) for a, f in frames.items()},
        cutoffs=[x.isoformat() for x in clocks],
        policy=raw.decode("utf-8-sig"),
    )
    script = Path(__file__).with_name("verify_tm1_detail.mjs")
    command = subprocess.run(
        ["node", script, repo], input=json.dumps(args), text=True, stdout=subprocess.PIPE, check=True
    )
    actual = json.loads(command.stdout)
    inputs = {}
    for a in actual["assets"]:
        k = a["asset_id"]
        rates = a["asset_class"] == "rates"
        inputs[k] = (tape(frames[k], rates), carver(frames[k], rates))
    diffs = defaultdict(lambda: dict(n=0, observed=0, different=0, max_abs_diff=None))
    rows_by_asset = defaultdict(set)
    statuses, events_by_kind = Counter(), Counter()
    digits = {a["asset_id"]: a["px_dp"] for a in actual["assets"]}
    for now, production in zip(clocks, actual["runs"], strict=True):
        expected = reference(now, actual["assets"], inputs, actual["params"], policy)
        machine = production.pop("machine")
        signed_tokens = production.pop("forecastMachine")
        compare(production, expected, diffs)
        forecast_block_check(signed_tokens, expected, diffs)
        machine_row_check(machine, machine_rows(expected), digits, diffs)
        for r in production["states"]:
            rows_by_asset[r["asset_id"]].add(r["last_date"])
            statuses[r["status"]] += 1
        events_by_kind.update(row["event_type"] for row in production["events"])
    observed = {k: len(x) for k, x in rows_by_asset.items()}
    assert min(observed.values()) >= 60
    assert frames.keys() == rows_by_asset.keys()
    assert all(set(f.index[-60:]) <= rows_by_asset[k] for k, f in frames.items())
    out.mkdir(parents=True, exist_ok=True)
    stats = pd.DataFrame(diffs).T.sort_index()
    stats.to_csv(out / "tm1_fields.csv", index_label="field", float_format="%.12g")
    info = dict(
        anchor_utc=anchor.isoformat(),
        from_utc=clocks[0].isoformat(),
        through_utc=clocks[-1].isoformat(),
        n_runs=len(clocks),
        n_assets=len(inputs),
        n_policy_areas=len(policy),
        policy_coverage={area: dict(first=min(v), last=max(v), n=len(v)) for area, v in policy.items() if v},
        missing_areas=sorted(set(AREAS.values()) - set(policy)),
        policy_input_sha256=hashlib.sha256(raw).hexdigest() if raw else None,
        policy_retrieved=record["retrieved_utc"] if raw else None,
        n_observed=int(stats.observed.sum()),
        n_checked=int(stats.n.sum()),
        tolerance=TOL,
        mismatches=int(stats.different.sum()),
        statuses=dict(statuses),
        distinct_sessions=observed,
        events_by_kind=dict(events_by_kind),
        maxima={
            prefix: float(stats.loc[stats.index.str.startswith(prefix + "."), "max_abs_diff"].max())
            for prefix in ("meta", "states", "events", "barriers", "forecasts")
        },
    )
    (out / "tm1_coverage.json").write_text(json.dumps(info, sort_keys=True, indent=2, allow_nan=False) + "\n")
    print("Runs", len(clocks), "assets", len(inputs), "BIS areas", len(policy))
    print(stats[stats.different > 0].to_string())
    assert not info["mismatches"], "The TM1 reference differs from the pinned implementation"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("repo", "cache", "release", "out"):
        parser.add_argument("--" + key, required=True, type=Path)
    run(**vars(parser.parse_args()))
