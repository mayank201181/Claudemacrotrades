"""Three states for each catalyst: present (1), absent (0), unobserved (-1)."""
import argparse
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from . import peers, prices, sample

NUMBERS = tuple(range(1, 8))
PAIRS = tuple(combinations(NUMBERS, 2))
TESTS = tuple(map(str, NUMBERS)) + tuple(f"{a}+{b}" for a, b in PAIRS) + ("3+",)
FLAGS = [f"c{k}" for k in NUMBERS]


def code(series):
    array = np.asarray(series, dtype=float)
    if not np.isin(array[np.isfinite(array)], [-1, 0, 1]).all() or np.isinf(array).any():
        raise ValueError("Invalid catalyst indicator")
    return np.where(np.isnan(array), -1, array).astype("int8")


def either(a, b):
    """One known hit suffices. Both must be measured to certify absence."""
    return np.where((a == 1) | (b == 1), 1, np.minimum(a, b))


def both(a, b):
    """A comparison requires both inputs observed, including its negative arm."""
    return np.minimum(a, b)


def tests(indicators, exact=False):
    """Columns ordered as TESTS. Pair 4+5 is mechanically impossible.

    For the inclusive 3+ split, observed hits and the maximum feasible total
    bound the answer. Never count an unknown catalyst as a negative.
    """
    if indicators.shape[1] != 7 or not np.isin(indicators, [-1, 0, 1]).all():
        raise ValueError("Bad catalyst matrix")
    f = indicators.T
    if np.any((f[3] == 1) & (f[4] == 1)):
        raise ValueError("Focal turn and leader-only turn are mutually exclusive")
    count = np.sum(f == 1, axis=0)
    missing = np.sum(f == -1, axis=0)
    possible = count + missing - ((f[3] != 0) & (f[4] != 0)).astype(int)
    triples = np.where(count >= 3, 1, np.where(possible < 3, 0, -1))
    single = list(f)
    pairs = [both(f[a-1], f[b-1]) for a, b in PAIRS]
    if exact:
        # Literal singletons and exact pairs, compared to events with none
        # of the named set jointly present. Supersets are outside either arm.
        def alone(x, n):
            return np.where((missing > 0) | ((x == 1) & (count > n)), -1, x)
        single = [alone(x, 1) for x in single]
        pairs = [alone(x, 2) for x in pairs]
        triples = np.where(missing > 0, -1, triples)
    return np.column_stack([*single, *pairs, triples]).astype("int8")


def schedule(frame, maps, joint):
    from . import calendar_events as calendar
    cal = calendar.load()
    metadata = maps.to_dict("index")
    # A joint uses the two mapped assets, not merely an unordered pair name.
    result = pd.DataFrame(index=frame.index)
    pair = frame.role.eq("joint")
    for suffix in ("", "_a", "_b"):
        idx = frame.index[pair if suffix else ~pair]
        ids = joint.loc[idx, "map" + suffix] if suffix else frame.loc[idx, "map"]
        records = []
        for market, day, entry in zip(ids, frame.loc[idx, "known_date"], frame.loc[idx, "entry_date"]):
            events = calendar.events_for(metadata[market], cal, day, after=entry)
            fields = []
            for k in ("meeting", "data"):
                hit = events[k]
                if hit is None or hit is False:
                    fields.extend((-1 if hit is None else 0, None, None))
                else:
                    when, label = hit
                    if str(when) <= entry:
                        raise ValueError("Calendar event is not in the future")
                    fields.extend((1, str(when), label))
            records.append(fields)
        columns = [key + suffix for key in ("meeting", "meeting_date", "meeting_name",
                                             "data", "data_date", "data_name")]
        result[columns] = pd.DataFrame(records, index=idx, columns=columns)
    return result


def flags(features):
    """The event and the aligned five-day move must be on the same Hybrid leg."""
    joint = features.role.eq("joint").to_numpy()

    def get(name):
        a, b = (code(features[name + k]) for k in ("_a", "_b"))
        return np.where(joint, either(a, b), code(features[name]))

    def run(suffix):
        gate = either(code(features["meeting"+suffix]), code(features["data"+suffix]))
        return both(gate, code(features["runup"+suffix]))

    meeting, data = get("meeting"), get("data")
    return pd.DataFrame(dict(c1=meeting, c2=data, c3=code(features.seasonal), c4=code(features.turn),
                             c5=code(features.peer), c6=both(either(meeting, data), code(features.changed)),
                             c7=np.where(joint, either(run("_a"), run("_b")), run(""))),
                        index=features.index)


def build(c13, work, tapes, stage):
    df, _ = sample.events(c13, work)
    maps = sample.read(c13, "mapping.csv", "map")
    joint = sample.read(c13, "joint_events.csv", "event")
    df["known_date"] = sample.cutoffs(df, maps)
    info = df[["known_date", "map", "role", "direction", "tab", "band", "entry_date", "bar_utc", "changed"]]
    if stage in ("calendar", "all"):
        schedule(info, maps, joint).to_csv(work / "schedule.csv", float_format="%.0f")
    if stage == "calendar":
        return
    px = sample.read(work, "price_features.csv", "event").loc[info.index]
    info = info.join(px, validate="1:1")
    if stage in ("peers", "all"):
        peer = peers.scan(info, maps, joint, prices.load(tapes))
        peer.to_csv(work / "peers.csv", float_format="%.8g")
    if stage == "peers":
        return
    for file in ("peers.csv", "schedule.csv"):
        more = sample.read(work, file, "event")
        if not more.index.sort_values().equals(info.index.sort_values()):
            raise ValueError(f"Different event population in {file}")
        info = info.join(more, validate="1:1")
    tags = flags(info)
    tests(tags.to_numpy())
    audit = df[["cell", "map", "entry_date", "known_date", "band", "change_kind", "changed"]].join(tags)
    audit.to_csv(work / "tags.csv", index_label="event")
    print(tags.apply(pd.Series.value_counts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("c13", "work", "tapes"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--stage", choices=["all", "calendar", "peers", "flags"], default="all")
    build(**vars(parser.parse_args()))
