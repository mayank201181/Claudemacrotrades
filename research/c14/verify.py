"""Offline audit of the archived evidence and its links to C13, without price downloads."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from . import conditions, sample
from .meetings import known_schedule


def validate_prices(frame, features, peers, joint):
    """Check timing, quote sign and the price-only triggers independently of the table."""
    cut = sample.days(frame.known_date) - frame.bar_utc.notna().to_numpy().astype(int)
    paired = frame.role.eq("joint").to_numpy()
    for suffix in ("", "_a", "_b"):
        group = paired if suffix else ~paired
        px = features.loc[group]
        side = joint.loc[px.index, "side" + suffix] if suffix else frame.loc[px.index, "direction"]
        stamps = px["price_date" + suffix]
        assert ((sample.days(pd.to_datetime(stamps)) <= cut[group]) | stamps.isna()).all()
        for name, field in (("turn", "ma_cross"), ("runup", "run5_sd")):
            z = px[field + suffix] * side
            expected = (z < 0) if name == "turn" else (z >= 1.5 - 1e-12)
            expected = expected.astype(float).where(z.notna() & side.ne(0))
            pd.testing.assert_series_equal(expected, px[name + suffix], check_names=False)
        if suffix == "_a":
            for name in ("turn", "runup", "seasonal"):
                leg_a, leg_b = (conditions.code(px[name + leg]) for leg in ("_a", "_b"))
                np.testing.assert_array_equal(conditions.either(leg_a, leg_b), conditions.code(px[name]))
    hit = peers.peer.eq(1)
    assert (hit == peers.lead.notna()).all()
    assert (peers.loc[hit, "lead"] != peers.loc[hit, "focal"]).all()
    assert peers.loc[hit, "rho"].between(.5, 1.).all()
    assert (sample.days(peers.loc[hit, "cross_date"]) <= cut[hit]).all()
    assert features.loc[hit, "turn"].eq(0).all()


def verify(c13, work):
    f, catalog = sample.events(c13, work)
    maps = sample.read(c13, "mapping.csv", "map")
    joint = sample.read(c13, "joint_events.csv", "event")
    f["known_date"] = sample.cutoffs(f, maps)
    tags = sample.read(work, "tags.csv", "event")
    assert len(tags) == len(f)
    tags = tags.loc[f.index]
    identity = ["cell", "map", "entry_date", "known_date", "band", "change_kind", "changed"]
    pd.testing.assert_frame_equal(tags[identity], f[identity], check_dtype=False)
    px = sample.read(work, "price_features.csv", "event").loc[f.index]
    peer = sample.read(work, "peers.csv", "event").loc[f.index]
    validate_prices(f, px, peer, joint)
    schedule = sample.read(work, "schedule.csv", "event")
    assert len(schedule) == len(tags)
    schedule = schedule.loc[f.index]
    pd.testing.assert_frame_equal(conditions.schedule(f, maps, joint).fillna(""),
                                  schedule.fillna(""), check_dtype=False)
    combined = pd.concat([f[["role", "changed"]], px, peer, schedule], axis=1)
    pd.testing.assert_frame_equal(conditions.flags(combined), tags[conditions.FLAGS], check_dtype=False)
    conditions.tests(tags[conditions.FLAGS].to_numpy())
    meetings = pd.read_csv(work / "meetings.csv")
    assert not meetings.duplicated(["event", "date"]).any()
    assert known_schedule(meetings).equals(meetings.schedule_known)
    print(f"Verified {len(tags):,} observations in {len(catalog):,} cells and {len(meetings):,} meetings.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("c13", type=Path)
    parser.add_argument("work", type=Path)
    verify(**vars(parser.parse_args()))
