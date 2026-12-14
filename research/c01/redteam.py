"""C01 adversarial checks on inputs and frozen split summaries. No event engine.

Run with --inputs PATH --out DIR to inspect pre-computation evidence.
Add --summary DIR --development for IS and validation, omitting the switch
only inside the coordinator's sealed evaluation to challenge final labels.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
KEY = ["asset", "asset_class", "family", "variant", "h", "regime", "bucket"]
POOL = ["asset_class", "family", "variant", "h", "regime", "bucket"]
SPLITS = ["is", "validation", "holdout"]
TERMS = ["atr_mean", "atr_median", "atr_hit", "atr_p05", "atr_p95",
         "unit_mean", "unit_median", "unit_hit", "unit_p05", "unit_p95",
         "ev_gross", "ev_net", "delta_atr", "delta_unit", "delta_ev"]
AVG = ["atr_mean", "atr_hit", "unit_mean", "unit_hit", "ev_gross", "ev_net",
       "delta_atr", "delta_unit", "delta_ev"]
P = ["p_raw", "rw_p", "q"]
PCT = ["pct_a", "pct_b"]
ZONE = {"AUD": "Australia/Sydney", "CAD": "America/Toronto", "CHF": "Europe/Zurich",
        "EUR": "Europe/Berlin", "GBP": "Europe/London", "JPY": "Asia/Tokyo",
        "KRW": "Asia/Seoul", "NOK": "Europe/Oslo", "NZD": "Pacific/Auckland",
        "SEK": "Europe/Stockholm", "USD": "America/New_York"}


def read(path, **opts):
    return pd.read_csv(path, float_precision="round_trip", **opts)


def match(first, second, tol=1e-9):
    return np.isclose(first, second, rtol=0, atol=tol, equal_nan=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clock(col):
    return pd.to_datetime(col, utc=True, format="mixed")


def is_cutoff(timestamp, date):
    ny = timestamp.dt.tz_convert("America/New_York").dt.tz_localize(None)
    return ny.eq(date + pd.Timedelta(hours=17))


def bh(raw):
    """Independent BH rank calculation, counting empty keys."""
    ordered = np.argsort(raw, kind="stable")
    n = len(raw)
    q = np.empty(n)
    q[ordered] = np.minimum.accumulate(
        np.minimum(1, raw[ordered] * n / np.arange(1, n+1))[::-1])[::-1]
    return q


def build_ids(inv):
    """Expected key universe from first principles, including inapplicable observations."""
    rules = {"ts21": "TSMOM", "ts63": "TSMOM", "ts252": "TSMOM",
             "rev5": "Reversal", "M0": "Trend", "M1": "Trend", "M2": "Trend"}
    marginal = ["up", "down"]
    quadrants = ["up_up", "up_down", "down_up", "down_down"]
    buckets = {"all": ["all"], "growth_us": marginal, "growth_oecd": marginal,
               "inflation": marginal, "quad_us": quadrants, "quad_oecd": quadrants,
               "fed": ["hiking", "hold", "cutting"], "dollar": marginal,
               "vix": ["above", "below"]}
    rows = []
    for group, block in inv.groupby("asset_class"):
        members = block.has_cot.to_dict()
        members["@" + group] = block.has_cot.max()
        for asset, cot in members.items():
            variants = dict(rules)
            if group == "FX":
                variants["carry"] = "Carry"
            if cot:
                variants.update(follow="Positioning", fade="Positioning")
            for v, f in variants.items():
                for h in (5, 20, 60):
                    for regime, options in buckets.items():
                        for bucket in options:
                            name = f"{asset}|{v}|{h}|{regime}|{bucket}"
                            rows.append([name, asset, group, f, v, h, regime, bucket])
    return pd.DataFrame(rows, columns=["cell", *KEY]).set_index("cell").sort_index()


class Audit:
    def __init__(self, inputs, registration):
        self.inputs = inputs
        self.registration = registration
        self.lock = json.loads((registration / "manifest.json").read_text())
        self.inv = read(inputs / "inventory.csv").set_index("asset")
        self.grid = read(registration / "grid.csv").set_index("cell").sort_index()
        self.cutoff = pd.Timestamp(self.lock["cutoff_utc"])
        self.checks = []
        self.limits = {}
        self.observed = {}
        self.policy_proxies = set()
        self.tail_stats = []

    def check(self, name, ok, detail):
        self.checks.append(dict(check=name, status="PASS" if ok else "FAIL", detail=str(detail)))

    def every(self, name, tests, detail):
        results = np.asarray(tests, dtype=bool).reshape(-1)
        bad = int((~results).sum())
        self.check(name, not bad, f"{bad:,} exceptions in {len(results):,} comparisons. {detail}")

    def coverage(self):
        files = self.lock["registration"]
        self.every("signed registration", [digest(self.registration / p) == sha for p, sha in files.items()],
                   "Signed files must match the pre-outcome receipt.")
        self.check("signed instrument list",
                   digest(self.inputs / "inventory.csv") == files["inventory.csv"],
                   "The normalized inventory must match the committed grid inputs.")
        self.check("grid completeness", self.grid[KEY].equals(build_ids(self.inv)) and
                   len(self.grid) == self.lock["total_cells"],
                   f"Regenerated {len(self.grid):,} unique IDs, including empty markets and controls.")
        expected = {"FX": 48, "Rates": 6, "Equities": 8, "Commodities": 3}
        self.check("universe breadth", self.inv.asset_class.value_counts().to_dict() == expected
                   and self.inv.index.is_unique, expected)
        direct = read(self.registration / "contracts.csv", dtype={"contract": str}).set_index("asset")
        self.check("contract coverage", direct.index.is_unique and direct.contract.is_unique and
                   set(direct.index) == set(self.inv.index[self.inv.has_cot == 1]),
                   f"{len(direct)} direct reports, including contracts with short histories.")
        charges = read(HERE.parents[1] / "technicals/a33_cost_map.csv").set_index("asset")
        mapped = charges.round_trip_quote_units.reindex(self.inv.index)
        fallback = pd.Series(np.where(self.inv.asset_class.eq("FX") |
                                      self.inv.index.isin(["GOLD_FUT"]), .04, .06),
                             index=self.inv.index).where(mapped.isna())
        self.every("A33 identity and units",
                   match(mapped, self.inv.cost_quote, 1e-13) &
                   match(fallback, self.inv.fallback_atr, 1e-13),
                   f"{mapped.notna().sum()} mapped. {fallback.notna().sum()} require ATR costs.")

    def evidence(self):
        tests = []
        for name in ["growth_us", "growth_oecd", "inflation", "fed"]:
            rows = read(self.inputs / (name + ".csv"))
            t = clock(rows.available_utc)
            release = pd.to_datetime(rows.release, utc=True)
            valid = (t <= self.cutoff) & (t >= release)
            tests.append(t.is_unique and t.is_monotonic_increasing and valid.all())
            if name.startswith("growth"):
                earliest = (pd.to_datetime(rows.reference).dt.to_period("M") +
                            2).dt.start_time.dt.tz_localize("UTC")
                self.every(name + " publication lag", t.ge(earliest),
                           "Use after the full calendar month following reference.")
            elif name == "inflation":
                ny = t.dt.tz_convert("America/New_York").dt.tz_localize(None)
                local = release.dt.tz_localize(None)
                self.every("CPI release clock", ny.ge(local + pd.Timedelta(hours=8, minutes=30)),
                           f"{rows.value.isna().sum()} uncomputable changes require an explicit null.")
            else:
                self.every("Fed dated target changes", match(rows.rate.diff().iloc[1:], rows.value.iloc[1:]),
                           "Point rate or upper-bound move, with unchanged meetings retained.")
        self.every("macro chronology", tests, "Release ≤ use ≤ cutoff and unique information clocks.")
        rates = read(self.inputs / "rates.csv")
        daily = []
        for currency, rows in rates.groupby("currency"):
            t = clock(rows.available_utc)
            dated = pd.to_datetime(rows.decision_date.fillna(rows.effective_date))
            # A date-only event can be held to the NY close, even when that
            # advances the local calendar day. It must never precede that date.
            earliest = dated.dt.tz_localize(ZONE[currency]).dt.tz_convert("UTC")
            daily.append(t.is_unique and t.is_monotonic_increasing and (t >= earliest).all()
                         and (t <= self.cutoff).all())
            if rows.quality.eq("effective_only").any():
                self.policy_proxies.add(currency)
        self.every("FX policy chronology", daily,
                   f"{int(rates.quality.eq('effective_only').sum())} changes use effective dates. "
                   "The check cannot establish every intraday announcement clock.")
        self.check("noncomparable currencies", not {"CNH", "SGD"}.intersection(rates.currency),
                   "No rate manufactured for CNH or SGD.")
        pos = read(self.inputs / "positions.csv", dtype={"contract": str})
        contracts = read(self.registration / "contracts.csv", dtype={"contract": str}).set_index("asset")
        expected = pos.asset.map(contracts.contract)
        report, release = pd.to_datetime(pos.report_date), pd.to_datetime(pos.release_date)
        week = pd.to_datetime(pos.week_end)
        self.every("positioning source lag", release.gt(report) & week.dt.weekday.eq(4) &
                   week.gt(report) & (week - report).dt.days.le(7) &
                   release.dt.tz_localize("UTC").lt(self.cutoff), "Publication after report is necessary.")
        self.every("positioning signs", pos.contract.eq(expected) &
                   pos.orientation.eq(np.where(pos.asset.isin(
                       ["US10Y", "US2Y", "USDJPY", "USDCAD", "USDCHF"]), -1, 1)),
                   "Inverse FX quotes and long bond futures have negative loading.")
        self.every("positioning revision order",
                   [x.week_end.is_unique and x.week_end.is_monotonic_increasing and
                    x.release_date.is_monotonic_increasing for _, x in pos.groupby("asset")],
                   "An earlier rolling input cannot have a later release than its terminal report.")
        for name in ["VIX", "DXY"]:
            x = read(self.inputs / (name + ".csv"))
            self.every(name + " input clock", is_cutoff(clock(x.available_utc), pd.to_datetime(x.date))
                       & (clock(x.available_utc) <= self.cutoff),
                       "17:00 New York in both DST regimes is an availability convention.")
        archive = self.inputs.parent
        if (archive / "macro/raw/cli_vintage.csv").exists():
            from redteam_sources import first_editions
            editions = first_editions(archive)
            self.every("CLI vintage substitution",
                       editions[["values_agree", "first_edition", "lag_safe"]].all(axis=1),
                       "Both legs verified in the first eligible publication, by edition and country.")

    def dates(self):
        """Bound counts using only dates and missingness. No return paths or trade simulations."""
        fx_checks, bar_checks, tick = [], [], []
        for asset, row in self.inv.iterrows():
            bars = read(self.inputs / "bars" / (asset + ".csv"))
            if bars.empty:
                self.observed[asset] = "unavailable"
                continue
            dates, t = pd.to_datetime(bars.date), clock(bars.cut_utc)
            bar_checks.append(dates.is_monotonic_increasing and dates.is_unique and
                              dates.dt.weekday.lt(5).all() and (t <= self.cutoff).all()
                              and t.is_unique and t.is_monotonic_increasing)
            if row.asset_class == "FX":
                fx_checks.append(is_cutoff(t, dates).all())
            if bars[["open", "high", "low"]].isna().all().all():
                self.observed[asset] = "close-only"
                continue
            self.observed[asset] = "ohlc"
            tick.append(np.isfinite(bars[["open", "high", "low", "close"]].to_numpy()).all()
                        and bars.high.gt(bars.low).all()
                        and bars.high.ge(bars[["open", "close"]].max(axis=1)).all()
                        and bars.low.le(bars[["open", "close"]].min(axis=1)).all())
            segment = dates.diff().dt.days.gt(7).cumsum()
            # Earliest eligible t is the 269th observed day (20 + 250 − 1).
            warmed = dates.groupby(segment).cumcount().ge(268)
            for phase, (first, last) in self.lock["splits"].items():
                in_phase = dates.between(first, last)
                for h in [5, 20, 60]:
                    slots = warmed & in_phase & in_phase.shift(-h, fill_value=False) & segment.eq(segment.shift(-h))
                    self.limits[(phase, asset, h)] = int(slots.sum())
        self.every("daily session cuts", bar_checks, "Ascending, weekday, unique and completed before cutoff.")
        self.every("FX session cut", fx_checks, "Test all normalized FX timestamps against 17:00 New York.")
        self.every("OHLC integrity", tick, "Ranges enclose both open and close. Missing ranges are kept separate.")

    def table(self, path, phase):
        rows = read(path / f"cells_{phase}.csv.gz").set_index("cell").sort_index()
        self.check(phase + " trial integrity", rows[KEY].equals(self.grid[KEY]),
                   f"All {len(self.grid):,} trial identities must survive.")
        measured = rows.n.gt(0)
        individual = ~rows.asset.str.startswith("@")
        self.every(phase + " count semantics",
                   rows.n.ge(0) & rows.n.eq(rows.n.round()) &
                   rows.members.ge(0) & rows.members.eq(rows.members.round()) &
                   rows.members.le(rows.n) & (measured == rows.members.gt(0)) &
                   (~individual | rows.members.eq(measured.astype(int))),
                   "Positive counts require contributing members.")
        self.every(phase + " missingness",
                   np.isfinite(rows.loc[measured, TERMS + PCT].to_numpy()),
                   "Every measured key needs both distributions, deltas, EVs and placebos.")
        empty = rows.loc[~measured]
        self.every(phase + " empty-cell controls",
                   empty[TERMS + PCT].isna().all(axis=1) & empty[P].eq(1).all(axis=1),
                   "Empty keys remain in the family with p and q equal to one.")
        tested = rows.loc[measured]
        self.every(phase + " units and quantiles",
                   tested.atr_hit.between(0, 1) & match(tested.atr_hit, tested.unit_hit) &
                   tested.atr_p05.le(tested.atr_median) & tested.atr_median.le(tested.atr_p95) &
                   tested.unit_p05.le(tested.unit_median) & tested.unit_median.le(tested.unit_p95),
                   "Hit fractions agree across unit transforms and percentile tails do not cross.")
        self.every(phase + " positive costs", tested.ev_gross.gt(tested.ev_net),
                   "A positive round-trip cost reduces stopped expectancy.")
        singles = rows.loc[individual]
        ceilings = [self.limits.get((phase, a, h), 0) for a, h in zip(singles.asset, singles.h)]
        self.every(phase + " eligibility upper bound", singles.n.le(ceilings),
                   "Exclude gaps, warm-up, missing OHLC and cross-split expiry dates.")
        proxies = singles.loc[singles.n.gt(0) & singles.asset.map(self.inv.fallback_atr).notna()]
        self.every(phase + " proxy charge", match(proxies.ev_gross - proxies.ev_net,
                                                   proxies.asset.map(self.inv.fallback_atr) / 1.5),
                   "Fallback cost deducted once in units of 1.5 ATR.")
        ref_key = ["asset", "variant", "h"]
        control = singles.loc[singles.regime.eq("all")].set_index(ref_key)
        base = singles.join(control[["n", "atr_mean", "unit_mean", "ev_net"]], on=ref_key, rsuffix="_all")
        base = base[base.n.gt(0)]
        self.every(phase + " paired controls",
                   match(base.atr_mean - base.atr_mean_all, base.delta_atr) &
                   match(base.unit_mean - base.unit_mean_all, base.delta_unit) &
                   match(base.ev_net - base.ev_net_all, base.delta_ev),
                   "Match all three increments to the same asset, signal and horizon.")
        counts = singles.groupby(ref_key + ["regime"]).n.sum().reset_index()
        totals = counts.join(control.n.rename("reference"), on=ref_key)
        self.every(phase + " bucket partition", totals.n.le(totals.reference),
                   "Disjoint buckets cannot jointly contain more than the unconditional count.")
        widths = singles[singles.n.gt(0)].groupby(POOL)
        pools = rows.loc[~individual].set_index(POOL)
        self.every(phase + " pool membership",
                   pools.n.eq(widths.n.sum().reindex(pools.index, fill_value=0)) &
                   pools.members.eq(widths.n.size().reindex(pools.index, fill_value=0)),
                   "Trade counts sum over eligible members.")
        self.every(phase + " pool weighting", match(pools[AVG], widths[AVG].mean().reindex(pools.index)),
                   "Validate simple cross-member weights and matching control composition.")
        self.every(phase + " placebo range", tested[PCT].ge(0) & tested[PCT].le(100) &
                   match(tested[PCT]*20, (tested[PCT]*20).round()),
                   "One thousand draws and half-weight ties imply a 0.05-point lattice.")
        controls = tested.loc[tested.regime.eq("all")]
        self.every(phase + " unconditional placebo", controls.pct_a.eq(50),
                   "The reference never earns a label-timing advantage.")
        self.every(phase + " stepdown bounds", rows.p_raw.gt(0) & rows.rw_p.le(1) &
                   rows.rw_p.add(1e-12).ge(rows.p_raw) &
                   match(rows.rw_p*1001, (rows.rw_p*1001).round()),
                   "Check one-sided adjustment and the plus-one draw correction.")
        self.every(phase + " search denominator", match(rows.q, bh(rows.p_raw.to_numpy())),
                   f"Reconstructed BH q over {len(rows):,} keys, including unavailable series.")
        grouped = rows.groupby(["asset_class", "family"])
        self.every(phase + " SPA scope",
                   grouped.spa_p.nunique().eq(1) & grouped.spa_p.min().gt(0) & grouped.spa_p.max().le(1),
                   "One family diagnostic per asset class and split.")
        # These are diagnoses of the existing trials, never a second search.
        conditional = rows.regime.ne("all") & measured
        short = rows.n.lt(30)
        top = rows.t_stat.eq(grouped.t_stat.transform("max")) & rows.t_stat.gt(0)
        group_key = ["asset_class", "family"]
        count = lambda mask: len(rows.loc[mask, group_key].drop_duplicates())
        eligible = rows.n_eff.ge(2) & np.isfinite(rows.sr)
        centered = rows.sr.where(eligible)
        squares = (centered - centered.mean())**2
        ratio = squares[rows.n_eff.lt(30)].sum()/squares.sum() if squares.sum() > 0 else np.nan
        self.tail_stats.append(dict(split=phase,
                                    conditional_measured=int(conditional.sum()),
                                    singleton=int((conditional & rows.n.eq(1)).sum()),
                                    n_below_30=int((conditional & short).sum()),
                                    rw_below_10pct=int((conditional & rows.rw_p.lt(.10)).sum()),
                                    rw_below_10pct_n_below_30=int((conditional & rows.rw_p.lt(.10) & short).sum()),
                                    q_below_10pct=int((conditional & rows.q.lt(.10)).sum()),
                                    q_below_10pct_n_below_30=int((conditional & rows.q.lt(.10) & short).sum()),
                                    positive_spa_max_groups=count(top),
                                    sparse_spa_max_groups=count(top & short),
                                    significant_spa_groups=count(top & rows.spa_p.lt(.1)),
                                    sparse_significant_spa_groups=count(top & rows.spa_p.lt(.1) & short),
                                    deflation_sharpe_count=int(eligible.sum()),
                                    dispersion_share_n_eff_below_30=ratio))
        return rows

    def screening(self, summary, data):
        candidates = read(summary / "candidates.csv").set_index("cell").sort_index()
        screen = self.grid.regime.ne("all") & data["is"].ev_net.gt(0) & data["validation"].ev_net.gt(0)
        required = self.grid.loc[screen]
        self.check("candidate additions and omissions", candidates[KEY].equals(required[KEY]),
                   f"{len(candidates):,} candidates. Require precisely the positive IS and validation intersection.")
        return screen

    def label_gate(self, summary, data, screen):
        final = data["holdout"]
        observed = read(summary / "labels.csv").set_index("cell").sort_index()
        self.check("label coverage", observed[KEY].equals(self.grid[KEY]),
                   f"Require a disposition on all {len(self.grid):,} keys.")
        observed = observed.label.reindex(self.grid.index)
        pool = final.asset.str.startswith("@")
        base = final.regime.eq("all")
        median = screen & final.ev_net.gt(0) & final.pct_a.gt(50) & final.pct_b.gt(50)
        gates = pd.DataFrame(dict(positive_ev=final.ev_net.gt(0), positive_delta=final.delta_atr.gt(0),
                                  count_30=final.n.ge(30), placebo_A=final.pct_a.gt(95),
                                  placebo_B=final.pct_b.gt(95), romano_wolf=final.rw_p.lt(.10),
                                  bh=final.q.lt(.10), signed_dsr=final.dsr_z.gt(0),
                                  breadth=(~pool) | final.members.ge(2)))
        strong = screen & gates.all(axis=1)
        sibling = ("@" + final.asset_class + "|" + final.variant + "|" + final.h.astype(str) +
                   "|" + final.regime + "|" + final.bucket)
        class_pass = sibling.map(strong).eq(True)
        # "Regime-only" is a uniqueness test across both bucket and split.
        identifying = [final.asset, final.variant, final.h, final.regime]
        candidates_by_phase = pd.DataFrame({
            phase: d.n.ge(30) & d.ev_net.gt(0) & d.delta_atr.gt(0) & d.pct_a.gt(95) & d.pct_b.gt(95)
            for phase, d in data.items()})
        support = pd.DataFrame({phase: d.n.gt(0) for phase, d in data.items()})
        covered = support.groupby(identifying).transform("any").all(axis=1)
        unique = candidates_by_phase.sum(axis=1).groupby(identifying).transform("sum").eq(1)
        alone = covered & unique & candidates_by_phase.any(axis=1)
        required = pd.Series(np.select([base, strong & ~pool & ~class_pass, strong, median, alone],
                                       ["BASELINE", "ISOLATED", "PASS", "WATCH", "REGIME-ONLY"],
                                       default="NO EDGE"), index=final.index)
        self.every("independent label challenge", observed.eq(required),
                   "Jointly rebuild PASS, ISOLATED, WATCH, REGIME-ONLY and control precedence.")
        self.every("no rescue of rejected cells",
                   ~(observed.isin(["WATCH", "PASS", "ISOLATED"]) & ~screen),
                   "No positive holdout can revive a failed development screen.")
        self.every("no significance by proxy", (~observed.eq("PASS")) | (strong & class_pass),
                   "Require a positive effect, both placebos, corrections, DSR and pooled support.")
        self.every("no fragile pool promotion",
                   ~(observed.eq("PASS") & pool & final.members.lt(2)),
                   "A single constituent cannot corroborate itself.")
        report = self.grid.loc[screen].copy()
        report["label"] = observed
        report["gate_reconstruction"] = required
        report["gate_match"] = required.eq(observed)
        report["holdout_measured"] = final.n.gt(0)
        report["positive_unstopped"] = final.atr_mean.gt(0)
        report["increment_positive_in_three_splits"] = pd.DataFrame(
            {s: x.delta_atr.gt(0) for s, x in data.items()}).all(axis=1)
        report["class_pass"] = class_pass
        report["single_member_pool"] = pool & final.members.eq(1)
        report["pool_membership_changed"] = pool & self.pool_changes(data)
        report["raw_count_below_30"] = final.n.lt(30)
        report["oecd_short_history"] = final.regime.isin(["growth_oecd", "quad_oecd"])
        report["cost_fallback"] = np.where(report.asset.str.startswith("@"), "see_members",
                                           np.where(report.asset.map(self.inv.fallback_atr).notna(),
                                                    "ATR", "A33"))
        report["position_date_risk"] = report.family.eq("Positioning")
        report["carry_effective_date_risk"] = report.family.eq("Carry") & (
            report.asset.eq("@FX") | report.asset.str[:3].isin(self.policy_proxies)
            | report.asset.str[3:].isin(self.policy_proxies))
        report["front_contract_risk"] = report.asset_class.eq("Commodities")
        report["same_cut_fx_open"] = report.asset_class.eq("FX")
        report["failed_pass_conditions"] = (~gates.loc[screen]).apply(
            lambda r: "|".join(r.index[r]), axis=1) if len(report) else ""
        return report

    @staticmethod
    def pool_changes(data):
        members = []
        for d in data.values():
            include = ~d.asset.str.startswith("@") & d.n.gt(0)
            groups = d.loc[include].groupby(POOL).asset.agg(lambda rows: tuple(sorted(rows)))
            members.append(groups.reindex(pd.MultiIndex.from_frame(d[POOL])).reset_index(drop=True))
        shifted = pd.concat(members, axis=1).nunique(axis=1, dropna=False) > 1
        shifted.index = data["holdout"].index
        return shifted


def write_detail(report, path):
    with path.open("wb") as f:
        with gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
                report.to_csv(stream, index=True, lineterminator="\n")


def run(inputs, registration, summary, out, development):
    audit = Audit(inputs, registration)
    audit.coverage()
    audit.evidence()
    audit.dates()
    out.mkdir(parents=True, exist_ok=True)
    if summary:
        splits = SPLITS[:2] if development else SPLITS
        data = {name: audit.table(summary, name) for name in splits}
        pd.DataFrame(audit.tail_stats).to_csv(out / "redteam_sparse.csv", index=False)
        if not development or (summary / "candidates.csv").is_file():
            screen = audit.screening(summary, data)
            if not development:
                report = audit.label_gate(summary, data, screen)
                write_detail(report, out / "redteam_candidates.csv.gz")
    results = pd.DataFrame(audit.checks)
    results.to_csv(out / "redteam_checks.csv", index=False)
    failed = results.loc[results.status.eq("FAIL")]
    print(f"Challenges {len(results)}, failed {len(failed)}")
    if len(failed):
        print(failed.to_string(index=False))
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--registration", type=Path, default=HERE)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--development", action="store_true")
    raise SystemExit(run(**vars(parser.parse_args())))
