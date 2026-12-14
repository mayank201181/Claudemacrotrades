"""Audit policy announcements, timed nulls and alignment with official rates."""

import argparse
import shutil
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from policy import (
    CURRENCY,
    CUTOFF,
    START,
    add_extensions,
    jp_metadata,
    levels,
    ny_day_end,
    policy_events,
    verify,
)
from policy_compare import bis_panel


def audit(root, without_us=False):
    verify(root)
    raw = root / "raw"
    daily = bis_panel(raw / "bis_bulk")
    if without_us:
        panel = pd.DataFrame(
            [r for code in CURRENCY if code != "US" for r in policy_events(raw, daily, code)]
        )
    else:
        panel = pd.read_csv(root / "rates.csv", keep_default_na=False)
    panel["clock"] = pd.to_datetime(panel.available_utc, utc=True, format="mixed")
    panel["rate"] = pd.to_numeric(panel.rate, errors="coerce")
    assert not panel.duplicated(["currency", "clock"]).any()
    assert panel.clock.max() <= CUTOFF
    print(panel.groupby(["currency", "quality"]).size().unstack(fill_value=0).to_string())
    unknown = panel.loc[panel.quality.isin(["effective_only", "pending_official"])]
    print("Effective only or unresolved by country")
    for ccy, group in unknown.groupby("currency"):
        print(ccy, group.available_utc.str.slice(0, 10).tolist())
    print("JPY state dates")
    print(panel.loc[panel.currency == "JPY"].to_string(index=False))
    stats = []
    for code, (currency, tz) in CURRENCY.items():
        if code == "US" and without_us:
            continue
        rows = panel.loc[panel.currency == currency].sort_values("clock")
        assert rows.clock.is_monotonic_increasing and len(rows) > 0
        for row in rows.itertuples():
            if row.decision_date:
                assert row.clock.tz_convert(tz).date().isoformat() >= row.decision_date
            if row.quality == "effective_only":
                assert not row.decision_date and row.clock >= ny_day_end(
                    pd.Timestamp(row.effective_date)
                )
            if not np.isfinite(row.rate):
                assert row.quality in ["no_policy_target", "pending_official"]
        if code == "US":
            fed = pd.read_csv(root.parent / "macro" / "fed.csv")
            fed["clock"] = pd.to_datetime(fed.available_utc, utc=True, format="mixed")
            back = pd.merge_asof(fed[["clock", "rate"]], rows[["clock", "rate"]], on="clock")
            assert np.allclose(back.rate_x, back.rate_y)
            continue
        official, _ = levels(raw, daily, code)
        official = add_extensions(official, code)
        dates = pd.to_datetime(rows["effective_date"])
        use = rows.rate.notna()
        assert np.allclose(official.loc[dates[use]], rows.loc[use, "rate"])
        # Make sure every official rate observation can be reconstructed on
        # effective dates including the absence of a quantitative BOJ target.
        official = official.loc[START:]
        effective = (
            rows.assign(effective=dates).dropna(subset=["effective"]).set_index("effective").rate
        )
        assert effective.index.is_monotonic_increasing
        assert np.allclose(effective.reindex(official.index, method="ffill"), official)
        if code == "JP":
            gaps, _ = jp_metadata(raw)
            for a, b in gaps:
                gapdays = pd.date_range(max(START, a), b)
                assert effective.reindex(gapdays, method="ffill").isna().all()
        stats.append((currency, len(official), len(rows)))
    print("All effective reconstructions agree", stats)


def rebuild(root):
    """Independent filesystem replay with only checked raw material and metadata."""
    from policy import build, sha
    from policy_calendar import build as calendar_build

    with tempfile.TemporaryDirectory(prefix="replay-", dir=root) as d:
        clean = Path(d) / "policy"
        clean.mkdir()
        (clean.parent / "macro").mkdir()
        for part in ("raw", "official"):
            shutil.copytree(root / part, clean / part)
        shutil.copyfile(root / "sources.csv", clean / "sources.csv")
        shutil.copyfile(root.parent / "macro" / "fed.csv", clean.parent / "macro" / "fed.csv")
        verify(clean)
        dates = calendar_build(clean)
        dates.to_csv(clean / "policy_calendar.csv", index=False, float_format="%.10g")
        for fname, ref in [
            ("policy_calendar.csv", "policy_calendar.csv"),
            ("calendar_sources.csv", "policy_calendar_sources.csv"),
        ]:
            assert (clean / fname).read_bytes() == Path(__file__).with_name(ref).read_bytes(), fname
        build(clean)
        for fname in ("rates.csv", "coverage.csv"):
            assert (clean / fname).read_bytes() == (root / fname).read_bytes(), fname
            print(f"{fname} clean replay SHA256", sha((clean / fname).read_bytes()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--without-us", action="store_true")
    p.add_argument(
        "--rebuild", action="store_true", help="Requires the optional indexed official/ snapshots"
    )
    a = p.parse_args()
    audit(a.root, a.without_us)
    if a.rebuild:
        rebuild(a.root)
