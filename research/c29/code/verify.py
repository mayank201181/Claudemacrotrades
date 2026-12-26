"""Post-run audit. Checks saved artifacts against event ledgers, membership and clocks."""

from __future__ import annotations
import json

import numpy as np
import pandas as pd
from PIL import Image
import providers as p
import ledger
import panel
import market_data as md
import study
import randomization as rr
from providers import OUT, WORK
from panel import SHEET, KEYS, CORE, Panel
from scaling import dates_known, days


def dates():
    s = pd.read_parquet(WORK / "ledger.parquet")
    ledger.check(s)
    b = Panel.open()
    x = b.meta
    primary = x.primary.values
    assert len(s) == primary.sum() and x.loc[primary, "event_id"].is_unique
    assert x.loc[primary, "event_id"].isin(s.event_id).all()
    assert np.array_equal(x.public.values, dates_known(s)[x.row.values])
    for w in range(len(KEYS)):
        v = b.dates_valid(w)
        assert not v[~x.historical.values].any()
        assert (x.public.values[v] < b.a[v, w]).all()
        assert (b.b[v, w] <= days(p.ASOF)).all()
        assert np.isfinite(b.fee[v, w]).all() and (b.fee[v, w] > 0).all()
        assert (b.norm[v, w] > 0).all()
        assert (b.b[v, w] > b.a[v, w]).all()
        np.testing.assert_allclose(b.bp[v, w, 0] / b.norm[v, w], b.z[v, w, 0], rtol=1e-5, atol=1e-5)
        # Verify that a dated input before entry exists for every numeric size.
        sized = np.flatnonzero(v & np.isfinite(b.sz[:, w]))
        r = s.iloc[x.row.values[sized]]
        when = np.minimum(panel.known(r.amount_known), panel.known(r.planned_known))
        assert (when < b.a[sized, w]).all()
        assert (b.sz[sized, w] > 0).all()
    assert (
        ~(x.family.eq("hedge") & x.lens.isin(["reference", "ref_peer"])) | (b.anchor == panel.MISSING)
    ).all()
    return s


def markets():
    m = pd.read_csv(OUT / "markets.csv", keep_default_na=False)
    names = set(
        p.FX + p.EQ + p.FUT + ["VIX"] + "US2Y US5Y US10Y US30Y UK10Y AU10Y JP10Y DE2Y DE10Y".split()
    )
    assert m.market.is_unique
    assert names <= set(m.market)
    assert len(m[(m.asset_class != "share") & (m.full_ohlc > 0)]) >= 55
    assert m.mark_clock.str.contains(" ").all()
    assert m.source.ne("").all() and m.cost_source.ne("").all()
    assert m.round_trip_pre2019.gt(0).all() and m.round_trip_2019_plus.gt(0).all()
    assert m.denominator_floor.gt(0).all()
    assert m[m.asset_class == "fx"].mark_clock.eq("17:00 America/New_York").all()
    for row in m[m.market.isin(names)].itertuples():
        x = md.load(row.market)
        assert x.index.is_unique and x.index.is_monotonic_increasing
        assert x.index.max() <= pd.Timestamp(p.ASOF) if len(x) else True
        # Recompute using a trailing unshifted sum then shift one session.
        vol = (
            x.move.abs().rolling(21).sum().div(21).mul(1.2533).shift(1).clip(lower=row.denominator_floor)
        )
        np.testing.assert_allclose(vol, x.normal, equal_nan=True)
        np.testing.assert_allclose(x.move / vol, x.z, equal_nan=True)
        assert (x.z.abs() >= 2).sum() == row.big_days
        assert x[md.OHLC].notna().all(axis=1).sum() == row.full_ohlc
    clocks = pd.read_csv(OUT / "clock_checks.csv")
    daily = clocks[clocks.comparison == "Yahoo daily labels"]
    assert set(daily.market) == set(p.FX)
    assert daily.groupby("market").size().eq(5).all() and daily.used_for_primary.eq("No").all()
    roll = pd.read_csv(OUT / "roll_days.csv")
    assert set(p.FUT) <= set(roll.market)
    assert not roll.duplicated(["market", "removed_at"]).any()
    for symbol, rows in roll.groupby("market"):
        t = md.load(symbol)
        assert set(t[t.roll].index) == set(pd.to_datetime(rows.removed_at))
    print(
        "Requested markets",
        len(names),
        "with any full OHLC",
        m[m.market.isin(names)].full_ohlc.gt(0).sum(),
        "including additional non-issuer series",
        m[(m.asset_class != "share") & (m.full_ohlc > 0)].shape[0],
    )
    return names


def events(s):
    use = "event_id date asset_class market known_date amount foreign_share turnover_multiple reaction type_reaction source day_z day_test upcoming".split()
    e = pd.read_csv(OUT / "events.csv.gz", usecols=use, dtype=str, keep_default_na=False)
    assert list(e.event_id) == list(s.event_id)
    for f in ["market", "date", "asset_class", "source"]:
        assert list(e[f]) == list(s[f]), f
    for f in ["amount", "foreign_share", "turnover_multiple", "source", "reaction", "type_reaction"]:
        assert e[f].ne("").all()
    # The threshold is evaluated before rounding in the CSV.
    z = pd.read_parquet(SHEET / "inventory.parquet", columns=["day_z"]).day_z
    assert (
        np.select([z.isna(), z.abs() >= 2], ["too few cases", "moved"], default="did not move")
        == e.reaction
    ).all()
    assert e.reaction.nunique() == 3
    assert not (e.day_test.eq("True") & e.upcoming.eq("True")).any()
    c = pd.read_csv(OUT / "coverage.csv", keep_default_na=False)
    assert c.records.sum() == len(e)
    assert c.big.sum() + c.no_move.sum() + c.unresolved.sum() == len(e)
    print("Inventory", len(e), "|", e.reaction.value_counts().to_dict())
    u = pd.read_csv(OUT / "upcoming.csv", dtype=str, keep_default_na=False)
    expected = s[s.date.between(ledger.START, ledger.STOP) & ~s.flow_status.eq("cancelled")]
    assert u.event_id.is_unique and set(u.event_id) == set(expected.event_id)
    assert set(u.asset_class) == set(ledger.ASSETS)
    assert u.knowledge.isin(["exact", "by", "rule"]).all()
    assert u.reaction.eq("too few cases").all()
    assert u.date.is_monotonic_increasing
    for k in ["amount", "foreign_share", "turnover_multiple", "same_size_n", "type_day_n"]:
        assert u[k].ne("").all()
    for prefix in ("", "fix_"):
        whole = u[prefix + ("size_n" if prefix else "same_size_n")].astype(int)
        local = u[prefix + "market_size_n"].astype(int)
        assert (local <= whole).all()
        assert (local <= u[prefix + "day_n" if prefix else "market_day_n"].astype(int)).all()
        assert u.loc[local.eq(0), prefix + "market_size_gross"].eq("").all()
        assert u.loc[whole.eq(0), prefix + ("size_gross" if prefix else "same_size_gross")].eq("").all()
    picked = u[u.market_choice_n.ne("")]
    assert picked.market_choice_fit_n.astype(int).ge(10).all()
    assert picked.market_choice_window.isin(CORE).all()
    assert picked.measure.eq("direction").all()
    assert picked.loc[picked.asset_class.ne("fx"), "market_choice_peer_grade"].eq("").all()
    for field in (
        "date",
        "market",
        "asset_class",
        "amount",
        "foreign_share",
        "turnover_multiple",
        "source",
    ):
        assert u[field].equals(e.set_index("event_id").loc[u.event_id, field].reset_index(drop=True)), (
            field
        )
    best = json.loads((OUT / "today.json").read_text())
    u["value"] = pd.to_numeric(u.turnover_multiple.replace("not published", np.nan))
    assert u.value.dropna().ge(0).all()
    ranked = (
        u.dropna(subset=["value"])
        .sort_values(["value", "date", "asset_class", "event_id"], ascending=[False, True, True, True])
        .head(10)
    )
    assert [r["event_id"] for r in best["flows"]] == list(ranked.event_id)
    assert [r["rank"] for r in best["flows"]] == list(range(1, 11))
    for name in [
        "events.csv.gz",
        "upcoming.csv",
        "tests.csv",
        "thin.csv",
        "paired.csv",
        "markets.csv",
        "size.csv",
        "timing.csv",
        "ranking.csv",
        "takeover_paths.csv",
    ]:
        fields = set(pd.read_csv(OUT / name, nrows=0).columns)
        assert not fields.intersection({"open", "high", "low", "close", "price", "px", "px_close"})
    print("Calendar", len(u), "|", u.groupby("asset_class").size().to_dict())


def tests():
    t = pd.read_parquet(SHEET / "tests.parquet")
    assert not t.duplicated(study.ID).any()
    assert (t.n >= 3).all() and (t.fit_n + t.hold_n <= t.n).all()
    assert (t.market_days >= t.n).all() and (t.source_rows >= t.market_days).all()
    np.testing.assert_allclose(t.gross - t.cost, t.net, atol=1e-5)
    assert (t.q.isna() | (t.q.between(0, 1) & (t.p <= t.q + 1e-12))).all()
    assert (t.rotations <= 2000).all()
    assert t.loc[t.p.notna(), "rotations"].ge(1800).all()
    assert t.loc[t.fit_choice, "fit_n"].ge(10).all()
    assert t.loc[t.fit_choice, "window"].isin(CORE).all()
    assert t.loc[t.grade.isin(["C", "D"]), ["appeal", "break_point", "residual"]].ne("").all().all()
    assert t.loc[t.grade == "A", ["passes", "holds", "beats"]].all().all()
    assert not t.query("n<10").grade.ne("C").any()
    assert t[t.grade == "D"].gross.lt(0).all()
    ranking = pd.read_csv(OUT / "ranking.csv", keep_default_na=False)
    main = ranking[ranking.lens.isin(["local", "usd"])]
    assert not main.duplicated(["asset_class", "flow"]).any()
    source = pd.read_csv(OUT / "coverage.csv", keep_default_na=False)
    assert set(zip(main.asset_class, main.flow)) == set(zip(source.asset_class, source.kind))
    assert main[main.grade.isin(["C", "D"])][["appeal", "break_point", "residual"]].ne("").all().all()
    assert main[main.measure == "magnitude"].grade.eq("C").all()
    assert t.query("asset_class=='all' and scope=='pool'").lens.nunique() == 2
    verify = t.copy()
    n = rr.correct(verify)
    for col in [k for k in t.columns if k == "q" or k.endswith("_q")]:
        np.testing.assert_allclose(t[col], verify[col], equal_nan=True)
    print("Probabilities", n, "| test rows", len(t))
    # No 2019+ outcomes enter the score. As a second check, wipe them.
    verify[["hold_net", "q", "hit", "gross", "net"]] = np.nan
    assert study.choose(verify).fit_choice.equals(t.fit_choice)
    full = pd.read_csv(OUT / "tests.csv", low_memory=False)
    assert len(t) == len(full) and set(t.window) == set(KEYS)
    thin = pd.read_csv(OUT / "thin.csv", keep_default_na=False)
    assert thin.n.between(3, 9).all() and thin.scope.eq("market").all()
    grouped = thin.groupby(study.ID + ["period", "n"], dropna=False)
    assert (grouped.date.nunique().values == grouped.n.first().values).all()
    assert (
        len(t[t.scope.eq("market") & t.n.lt(10)])
        == thin[thin.period.eq("all")].groupby(study.ID).ngroups
    )
    assert len(pd.read_csv(OUT / "takeover_paths.csv")) == len(
        pd.read_csv(OUT / "sources/deals_evidence.csv")
    )
    for f in OUT.glob("*.png"):
        with Image.open(f) as picture:
            assert min(picture.size) > 1000
            picture.verify()
    assert len(list(OUT.glob("*.png"))) == 3


def audit():
    s = dates()
    markets()
    events(s)
    tests()
    print("C29 artifact audit passed")


if __name__ == "__main__":
    audit()
