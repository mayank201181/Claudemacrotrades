"""Frozen question grid. No route or parameter is chosen by a measured return."""
from __future__ import annotations

from collections import defaultdict
from itertools import product

import numpy as np
import pandas as pd

from .curves import scale, BASIS, CRACKS, SPREADS, TENORS, WINTER, Market
from .features import (DAYS, FLOWS, WEATHER, collapse, flow, lookup, news, positions,
                       regime, seasonal, space, stocks, weather)
from .inference import Book, CLASSES, PERIODS, PLACES
from .inputs import END

H = (0, 1, 5, 20)
FORWARD = (1, 5, 20)
PAIR = {"crude": ("WTI", "BRENT"), "cushing": ("WTI",), "gasoline": ("RB",),
        "distillate": ("HO",), "gas": ("NG",), "eu": ("TTF", "ICE")}
EXTRA = {"gasoline": ("RB_WTI",), "distillate": ("HO_WTI",),
         "gas": ("NG_JF", "NG_MA"), "eu": ("TTF_JF", "TTF_MA")}
CLASS = {**{k: name for name, keys in PAIR.items() for k in keys}, "BRENT": "crude",
         "WTI": "cushing"}
BIG = 2.
MACRO = dict(US2=1, BE5=1, BE10=1, USDNOK=-1, USDCAD=-1, USDINR=1, USDJPY=1)
FLOW_MAP = {"BRENT_WTI": ("freight", "aframax", "vlcc", "crude_exports"),
            "TTF_NG": ("lng_freight", "gas_exports", "feedgas", "vessels")}
KINK = (0, .10, .25, .50, .75, .90, 1.)
GAS_KEYS = ("NG", "NG_JF", "NG_MA", "NG_1_2", "TTF", "TTF_JF", "TTF_MA", "TTF_1_2",
            "TTF_1_6", "TTF_1_12")


def states(v):
    return {"low": v.le(.20), "mid": v.gt(.20) & v.lt(.80), "high": v.ge(.80)}


def simple(z, mask):
    a = z.loc[mask & z.notna()].rename("z").to_frame()
    return a.loc[a.index.isin(DAYS)]


def signed(f, mask):
    cols = [c for c in ("z", "obs", "fact", "vintage", "condition", "prior") if c in f]
    out = f.loc[mask & np.isfinite(f.z) & f.z.ne(0), cols].copy()
    out["side"] = np.sign(out.z)
    return out


def first_close(s, dates, strict=False):
    x = s.copy()
    x["obs"] = s.index
    x["fact"] = x.known
    return collapse(x, dates, strict=strict)


def rank_at(x, ix, *, age=14):
    return lookup(x.known, x.rank5, ix, prior=True, age=age)


def cot_at(cot, key, ix):
    if key not in cot:
        return pd.Series(np.nan, index=ix)
    x = cot[key]
    return lookup(x.known, x.pct, ix, prior=True, age=14)


def prior_slope(frame, ix):
    return lookup(frame.known, frame.close, ix, prior=True, age=7)


def gulf_window(gulf, year, previous_close):
    """Three prints visible in December and, separately, the January outcome."""
    result = {}
    three = gulf[(gulf.known.dt.year == year-1) & (gulf.known.dt.month == 12)
                 & (gulf.known < previous_close)].tail(3)
    after = gulf[(gulf.index.year == year) & (gulf.index.month == 1)].head(3)
    for key, x in (("prior", three), ("after", after)):
        if len(x) != 3 or (x.index[-1]-x.index[0]).days != 14 or x.actual_change.isna().any():
            continue
        if key == "prior" and (previous_close-x.known.iloc[-1]).days > 14:
            continue
        result[key+"_gulf_kbbl"] = x.actual_change.sum()
        result[key+"_gulf_known"] = x.known.iloc[-1]
        result[key+"_gulf_firsts"] = int(x.vintage.str.startswith("first").sum())
    return result


def add_pool(m, keys, tag):
    """Equal class weights then one value per date, in own prior normal days."""
    grouped = defaultdict(list)
    for key in keys:
        grouped[m[key].asset].append(key)
    groups, costs, sizes = [], [], []
    for group in sorted(grouped):
        names = grouped[group]
        def orientation(k):
            if group == "FX":
                # Dollar rises against net importers, falls against commodity FX.
                return 1 if k in ("AUDUSD", "NZDUSD", "USDJPY", "USDCHF", "USDSEK", "USDCNH",
                                  "USDKRW", "USDINR", "USDTHB", "USDSGD", "USDTWD", "USDPHP") else -1
            return -1 if group == "equity" else 1
        values = pd.DataFrame({k: orientation(k)*m[k].f.z for k in names}).reindex(DAYS)
        hurdle = pd.DataFrame({k: m[k].cost/m[k].f.normal for k in names}).reindex(DAYS)
        valid = values.notna().sum(axis=1)
        sizes.append(valid)
        groups.append(values.mean(axis=1))
        costs.append(hurdle.where(values.notna()).mean(axis=1))
    f = pd.DataFrame(index=DAYS)
    f["members"] = sum(sizes)
    z = pd.concat(groups, axis=1)
    f["move"] = z.mean(axis=1).where(z.notna().sum(axis=1) >= 3)
    f["charge"] = pd.concat(costs, axis=1).mean(axis=1)
    f["close"] = np.nan
    m[tag] = Market(tag, f, "normal days", 0., .01, "pool")


class Study:
    def __init__(self, markets, raw, cot, shocks, calendar):
        self.m = markets
        self.b = Book(self.m)
        self.raw = raw
        self.inv = {k: stocks(k, raw[k]) for k in (*PAIR, "singapore")}
        self.pos = positions(cot)
        self.flow = {k: flow(k, raw[k]) for k in FLOWS}
        self.wx = {k: weather(k, raw[k]) for k in WEATHER}
        self.news = news(shocks, calendar)
        self.calendar = calendar
        self.kinks, self.supply, self.january, self.regimes = [], [], [], []
        self.percentiles = {}
        self.analog = {}
        self.jump = {}
        self.giveback = []

    def grid(self, family, rule, target, event, direction=1, horizons=H, *, price=False, **kwargs):
        for h in horizons:
            mode = "next" if price and h else "event"
            self.b.test(family, rule, target, h, event, direction, mode=mode, **kwargs)

    def inventories(self):
        for name, roots in PAIR.items():
            for root in roots:
                targets = [root] + [f"{root}_1_{n}" for n in TENORS]
                targets += list(EXTRA.get(name, ())) if root != "ICE" else []
                for key in targets:
                    f = self.m[key].f
                    reports = self.inv[name].copy()
                    if name == "eu":
                        # Monday noon NY is later than some TTF closes.
                        reports["known"] += pd.offsets.BDay()
                    x = first_close(reports, f.index, strict=True)
                    x = x[~x.co].copy()
                    c = cot_at(self.pos, root, x.index)
                    ref = prior_slope(self.m[f"{root}_1_2"].f, x.index)
                    bands = states(x.pre_rank)
                    masks = {**bands, "back": ref.gt(0), "contango": ref.lt(0),
                             "crowded": c.ge(.80) | c.le(.20),
                             "ordinary_pos": c.gt(.20) & c.lt(.80),
                             "crowded_long": c.ge(.80), "crowded_short": c.le(.20)}
                    for label, sign in [("tight", 1), ("loose", -1)]:
                        ev = x.loc[x.z*sign >= 1, ["z", "obs", "fact", "vintage"]]
                        self.grid("stocks", name+"_"+label, key, ev, sign,
                                  donors=x.index[x.z.abs().lt(1)], comparison="ordinary seasonal reports")
                    for metric in (["z", "poll_z"] if name != "eu" else ["z"]):
                        v = x.copy()
                        v["z"] = x[metric]
                        mask = v.z.abs().ge(1)
                        ordinary = v.index[v.z.abs().lt(1)]
                        label = "season" if metric == "z" else "survey"
                        self.grid("inventory", name+"_"+label, key, signed(v, mask),
                                  donors=ordinary, comparison="ordinary "+label+" reports")
                        if (root+"_10ET") in self.m and key == root:
                            at = (v.released.dt.hour.eq(10) & v.released.dt.minute.eq(30)
                                  & v.released.dt.normalize().eq(v.index))
                            self.grid("hour", name+"_"+label, root+"_10ET", signed(v, mask & at),
                                      horizons=(0,), donors=v.index[at & v.z.abs().lt(1)],
                                      comparison="ordinary 10:30 reports")
                    if name != "eu":
                        survey = x.copy()
                        survey["z"] = survey.poll_z
                        joint = x.z.notna() & x.poll_z.notna()
                        for what, which in (("oppose", x.z*x.poll_z < 0), ("agree", x.z*x.poll_z > 0)):
                            self.grid("consensus", name+"_"+what, key, signed(survey, joint & which),
                                      donors=x.index[joint & ~which], comparison="other surveyed reports")
                    if not key.startswith(root+"_1_"):
                        continue
                    big = x.z.abs().ge(1)
                    other = x.index[x.z.abs().lt(1)]
                    if root == "BRENT":
                        foreign = cot_at(self.pos, "ICE_BRENT", x.index)
                        masks["ice_crowded"] = foreign.ge(.80) | foreign.le(.20)
                        masks["ice_ordinary"] = foreign.gt(.20) & foreign.lt(.80)
                    for state, mask in masks.items():
                        self.grid("state", name+"_"+state, key, signed(x, big & mask),
                                  donors=other, comparison="ordinary seasonal reports")
                    for inv, shape in product(("low", "high"), ("back", "contango")):
                        hit = big & masks[inv] & masks[shape]
                        self.grid("state", name+"_"+inv+"_"+shape, key, signed(x, hit),
                                  donors=other, comparison="ordinary seasonal reports")
                    for label, flag in (("verified", x.vintage.str.startswith(("first", "GIE earliest"))),
                                        ("large", x.z.abs().ge(2))):
                        self.grid("vintage", name+"_"+label, key, signed(x, big & flag),
                                  donors=other, comparison="ordinary seasonal reports")
                    self.kink(name, key, x)

        # Non-equivalent fuel oil and insufficient history for season.
        # Keep raw-change checks separate, never impute a five-year norm.
        sg = self.inv["singapore"].copy()
        sg["z"] = -sg.delta/scale(sg.delta, 100.)
        for key in ("BRENT", "BRENT_1_2", "HO_WTI"):
            a = first_close(sg, self.m[key].f.index, strict=True)
            self.grid("regional_proxy", "singapore_fuel_unadjusted", key,
                      signed(a, a.z.abs().ge(1)), donors=a.index[a.z.abs().lt(1)],
                      comparison="other fuel oil weeks")

    def kink(self, name, key, x):
        """Steepening of the first-day response at fixed stock and shock bands."""
        f = self.m[key].f.reindex(x.index)
        ok = x.z.abs().ge(1) & f.z.notna()
        for sign, label in ((1, "tight"), (-1, "loose"), (0, "both"), (0, "1_to_2"), (0, "over_2")):
            for era, date in PERIODS:
                keep = ok & x.index.isin(DAYS[date])
                if sign:
                    keep &= x.z.mul(sign).gt(0)
                if label == "1_to_2":
                    keep &= x.z.abs().lt(2)
                if label == "over_2":
                    keep &= x.z.abs().ge(2)
                for i, j in zip(KINK, KINK[1:]):
                    which = keep & (x.pre_rank.ge(i) if i == 0 else x.pre_rank.gt(i)) & x.pre_rank.le(j)
                    selected = f[which]
                    r = x.z[which]
                    self.kinks.append(dict(inventory=name, target=key, period=era or "all",
                                           shock=label, lo=i, hi=j, n=len(r),
                                           first=r.index.min(), last=r.index.max(), z_stock=r.abs().median(),
                                           impact_z=(np.sign(r)*selected.z).median(),
                                           response_per_unit=(selected.z/r).median(),
                                           gross=(np.sign(r)*selected.move).median(),
                                           unit=self.m[key].unit, rt=self.m[key].cost))

    def analogs(self):
        for key in SPREADS:
            f = self.m[key].f
            x = seasonal(f.close, f.known)
            self.percentiles[key] = x
            events = states(x.rank5)
            for cond, mask in events.items():
                # Repeated levels are sampled with a 20-session exclusion.
                hits = space(mask, 20)
                event = pd.DataFrame({"z": f.z, "obs": f.index, "fact": f.known,
                                      "condition": x.rank5, "state_n": x.peers}, index=f.index)
                event = event.loc[hits & (f.known <= END)].copy()
                # A GLBX bin may end in the evening after the settlement.
                event["known"] = event.fact
                event = collapse(event, f.index)
                if cond == "mid":
                    event["side"] = np.where(event.condition >= .50, -1, 1)
                self.grid("analog", cond, key, event, 1 if cond == "low" else -1, (5, 20), price=True)
                self.analog[key, cond] = event

    def carry(self):
        for key in SPREADS:
            frame = self.m[key].f
            sym = key.split("_")[0]
            source = self.inv[CLASS[sym]]
            x = frame.loc[frame.z.abs().ge(BIG) & frame.known.le(END)].copy()
            x = first_close(x, frame.index)
            rank = rank_at(source, pd.DatetimeIndex(x.obs))
            pct = cot_at(self.pos, sym, pd.DatetimeIndex(x.obs))
            rank.index = pct.index = x.index
            # The state precedes the move even for a split UTC day.
            old = prior_slope(frame, pd.DatetimeIndex(x.obs)).to_numpy()
            masks = {"up": x.z.gt(0), "down": x.z.lt(0)}
            if "_1_" in key:
                masks.update({"scarce": rank.le(.20), "abundant": rank.ge(.80),
                              "crowded": pct.ge(.80) | pct.le(.20),
                              "neutral": pct.gt(.20) & pct.lt(.80),
                              "back": old > 0, "contango": old < 0})
                for label, direction in (("rise", 1), ("fall", -1)):
                    for cond in ("scarce", "abundant", "back", "contango"):
                        masks[label+"_"+cond] = masks[cond] & x.z.mul(direction).gt(0)
            for condition, keep in masks.items():
                ev = signed(x, keep)
                self.grid("carry", condition, key, ev, horizons=FORWARD, price=True)
            self.jump[key] = x

    def shocks(self):
        usable = self.news[self.news.eligible]
        groups = {
            "disruption": usable.tag.isin(["attack", "closure", "sanctions"]),
            **{k: usable.tag.eq(k) for k in ("relief", "closure", "sanctions", "attack", "meeting")},
            "opec_cut": usable.tag.eq("target") & usable.sign.eq(1),
            "opec_raise": usable.tag.eq("target") & usable.sign.eq(-1),
            "timed": usable.tag.isin(["attack", "closure", "sanctions"]) & usable.precision.isin(["minute", "hour"])
        }
        # Mixed or repeated target decisions are handled in features.news.
        targets = ["WTI", "BRENT", "WTI_1_2", "BRENT_1_2", "WTI_1_6", "BRENT_1_6",
                   "WTI_1_12", "BRENT_1_12", *CRACKS, "RB_1_2", "HO_1_2"]
        for name, group in groups.items():
            for key in targets:
                f = self.m[key].f
                a = collapse(usable[group], f.index)
                a["obs"], a["fact"] = pd.to_datetime(a.event), a.known
                a["z"] = f.z.reindex(a.index)
                a["vintage"] = a.precision
                if name != "meeting":
                    direction = -1 if name in ("relief", "opec_raise") else 1
                    self.grid("supply", name, key, a, direction)
                # Once the move is known, compare retention of that move.
                hit = signed(a, a.z.notna() & f.move.reindex(a.index).round(PLACES).ne(0))
                hit["known"] = f.known.reindex(hit.index)
                hit["fact"] = hit.known
                hit = collapse(hit, f.index)
                self.grid("persistence", name, key, hit, horizons=(5, 20), price=True)
                for h in (5, 20):
                    response = self.b.window(key, h, "event").frame.reindex(a.index)
                    first = self.b.window(key, 0, "event").frame.reindex(a.index)
                    total = (first.y+response.y).round(PLACES)
                    keep = first.y.abs().gt(first.cost) & total.notna()
                    b = pd.DataFrame({"target": key, "shock": name, "h": h, "initial": first.y,
                                      "z": first.day_z, "post": response.y, "cum": total,
                                      "retained": total/first.y.where(keep), "exit": response.exit,
                                      "rt": response.cost+first.cost-self.m[key].cost,
                                      "cleared": keep, "unit": self.m[key].unit,
                                      "event": a.event, "precision": a.precision}, index=a.index)
                    self.supply.append(b.dropna(subset=["cum"]))
        # No date can be inferred from the wording of a later report.
        # Keep retrospective events only in the dated source ledger.

    def products(self):
        r = self.raw["runs"].copy()
        r["next"] = r.value.diff().where(r.index.to_series().diff().dt.days.between(6, 8))
        # A week must start after the shock. Label the observation by the
        # last decision day before its first full Saturday–Friday week.
        run_dates = r.index-pd.Timedelta(days=7)
        f = pd.DataFrame({"close": np.nan, "move": r["next"].to_numpy(),
                          "known": r.known.to_numpy(), "observed": r.index, "before": run_dates}, index=run_dates)
        f = f[(f.index.weekday < 5) & f.index.isin(DAYS)]
        runs = Market("RUNS", f, "kbbl/day", 0., 25., "physical")
        self.m[runs.key] = runs
        for crack in CRACKS:
            for lead, follow in [(crack, "WTI"), ("WTI", crack)]:
                z = self.m[lead].f.z
                other = self.m[follow].f.z.reindex(z.index)
                for name, mask in (("all", z.le(-BIG)), ("alone", z.le(-BIG) & other.gt(-1))):
                    ev = simple(z, mask)
                    self.grid("products", lead+"_down_"+name, follow, ev, -1, FORWARD, price=True)
                if lead == crack:
                    ev = simple(z, z.le(-BIG))
                    ev["known"] = ev.index
                    ev["obs"] = ev.index
                    # Keep only the first trigger eligible for a given week.
                    ev["target_week"] = runs.f.index[runs.f.index.searchsorted(ev.index).clip(
                        max=len(runs.f)-1)]
                    ev = ev[(ev.target_week >= ev.known) & ((ev.target_week-ev.known).dt.days < 7)]
                    ev = ev.drop_duplicates("target_week").set_index("target_week")
                    self.grid("refining", crack+"_down", "RUNS", ev, -1, (0,))

    def gas(self):
        for key in GAS_KEYS:
            us = key.startswith("NG")
            f = self.m[key].f
            stock = self.inv["gas" if us else "eu"]
            for kind in (("forecast", "hdd") if us else ("eu_forecast", "eu_noaa", "eu_hdd")):
                x = self.wx[kind].copy()
                if kind == "eu_forecast":
                    # The European archive may post after the local close.
                    x["known"] += pd.offsets.BDay()
                x = first_close(x, f.index, False)
                previous = x.z.shift()
                fresh = x.obs.diff().dt.days.le(4)
                turn = x.z.mul(previous).lt(0) & fresh
                x["prior"] = previous
                if "forecast" in kind:
                    self.weather_path(key, kind, x)
                cold = previous.ge(BIG)
                large = previous.abs().ge(BIG)
                rank = rank_at(stock, x.index)
                winter = (x.index.month >= 10) | (x.index.month <= 3)
                for label, mask in {
                    "colder": x.z.ge(BIG), "warmer": x.z.le(-BIG),
                    "turn": turn, "turn_big": turn & large, "turn_small": turn & ~large,
                    "cold_reversal": turn & cold, "warm_reversal": turn & previous.le(-BIG),
                    "turn_big_low": turn & large & rank.le(.2),
                    "turn_big_high": turn & large & rank.ge(.8),
                    "big_low": x.z.abs().ge(BIG) & rank.le(.2),
                    "big_high": x.z.abs().ge(BIG) & rank.ge(.8),
                }.items():
                    ev = signed(x, winter & mask)
                    self.grid("weather", kind+"_"+label, key, ev,
                              donors=x.index[winter & x.z.notna() & ~turn & x.z.abs().lt(BIG)],
                              comparison="ordinary winter weather")
            # Pure low versus high stock expectation, no forecast required.
            prior = rank_at(stock, f.index)
            for cond, mask in states(prior).items():
                if cond == "mid":
                    continue
                active = mask & f.close.notna() & ((f.index.month >= 10) | (f.index.month <= 3))
                a = pd.DataFrame({"z": f.z, "condition": prior}, index=f.index).loc[space(active, 20)]
                self.grid("winter_gap", cond, key, a, 1 if cond == "low" else -1,
                          horizons=(5, 20), price=True)

    def weather_path(self, key, kind, x):
        """How much of the previous aligned move was given back by each close?"""
        frame = self.m[key].f
        prev = x.swing.shift()
        independent = ((x.swing*prev < 0) & x.obs.diff().dt.days.le(4)
                       & ((x.index.month >= 10) | (x.index.month <= 3)))
        last_close = pd.Series(x.index, index=x.index).shift()
        first = self.b.window(key, 0, "event").frame.reindex(x.index)
        adjacent = frame.before.reindex(x.index).eq(last_close)
        opt = x.loc[adjacent & independent].copy()
        opt["side"] = np.sign(opt.swing)
        # This test also admits unscaled turns before 21 issues are available.
        self.grid("turn", kind+"_all", key, opt, horizons=H)
        initial = first.day.shift()
        initial_cost = first.cost.shift()
        paid = initial*np.sign(prev) > initial_cost
        self.grid("giveback", kind+"_aligned", key, opt.loc[paid.reindex(opt.index)],
                  horizons=H, donors=x.index[~independent], comparison="other forecast days")
        for h in H:
            future = self.b.window(key, h, "event").frame.reindex(x.index)
            give = first.y if h == 0 else (first.y+future.y).round(PLACES)
            # Include only a move in the last forecast's direction larger than its friction.
            good = independent & adjacent & (initial*np.sign(prev) > initial_cost) & give.notna()
            d = pd.DataFrame({"target": key, "source": kind, "h": h, "obs": x.obs, "fact": x.known,
                              "prior_z": x.prior, "z": x.z, "prior_hdd": prev, "hdd": x.swing,
                              "prior_change": initial, "prior_rt": initial_cost, "cum": give,
                              "rt": first.cost + (0 if not h else future.cost-self.m[key].cost),
                              "unit": self.m[key].unit, "exit": future.exit}, index=x.index)
            d["fraction_back"] = -give/initial.where(good)
            self.giveback.append(d.loc[good])

    def across(self):
        for key in BASIS:
            for cond, direction in (("high", -1), ("low", 1)):
                base = self.analog[key, cond]
                for source in FLOW_MAP[key]:
                    data = self.flow[source]
                    pct = lookup(data.known, data.pct, base.index, prior=True, age=FLOWS[source])
                    for label, mask in (("high", pct.ge(.5)), ("low", pct.lt(.5))):
                        a = base[mask].copy()
                        a["condition"] = pct[mask]
                        self.grid("across", cond+"_"+source+"_"+label, key, a,
                                  direction, FORWARD, price=True,
                                  classes=("energy", "FX") if key == "TTF_NG" else ("energy",))

    def macro(self):
        regimes = regime(self.m["BE5"], self.m["SPX"])
        for field in ("above", "below", "risk_on", "risk_off"):
            active = regimes[field] & ~regimes[field].shift(fill_value=False)
            self.regimes.extend(dict(date=d, rule=field) for d in regimes.index[active])
        for source in ("WTI", "BRENT", "NG", "TTF"):
            s = self.m[source].f.z
            jump = simple(s, s.ge(BIG))
            for target, sign in MACRO.items():
                for gate in ("all", *regimes.columns):
                    ev = jump if gate == "all" else jump.loc[regimes[gate].reindex(jump.index)]
                    cl = ("energy",) if gate == "all" else ("energy", "rates" if gate in ("above", "below") else "equity")
                    self.grid("macro", source+"_"+gate, target, ev, sign, price=True, classes=cl)
        # Broad test of transmission with ONE observation per disruption.
        # Class removal is repeated on the whole set of primary price targets.
        keys = [k for k, m in self.m.items() if m.f.attrs.get("requested", False)]
        keys += ["WTI", "BRENT", "NG", "TTF"]
        keys = sorted(set(keys))
        disrupted = self.news[self.news.eligible & self.news.tag.isin(["attack", "closure", "sanctions"])]
        x = collapse(disrupted, DAYS)
        x["z"] = self.m["WTI"].f.z.reindex(x.index)
        for omit in ("none", *CLASSES):
            used = [k for k in keys if self.m[k].asset != omit]
            name = "PANEL_"+omit
            add_pool(self.m, used, name)
            self.grid("panel", "disruption", name, x, horizons=(1, 5), price=True,
                      classes=tuple(sorted({self.m[k].asset for k in used})))

    def january_grid(self):
        for root in ("WTI", "BRENT", "NG", "TTF"):
            ix = self.m[root].f.index
            targets = [root]+[f"{root}_1_{n}" for n in TENORS]
            if root in ("NG", "TTF"):
                targets += [root+"_MA"]
            market = "NATGAS" if root == "NG" else root
            rolls = self.calendar.loc[self.calendar.market.eq(market)]
            rollset = {k: pd.DatetimeIndex(rolls.loc[rolls.kind.eq(k), "date"]) for k in ("gsci_roll", "bcom_roll")}
            index_dates = pd.Series(rollset["gsci_roll"]).sort_values()
            index_open = pd.DatetimeIndex(index_dates.groupby(index_dates.dt.to_period("M")).first())
            wx = self.wx["forecast" if root == "NG" else "eu_forecast"]
            for key in targets:
                f = self.m[key].f
                flags = defaultdict(list)
                for year in range(2000, 2027):
                    dates = ix[(ix.year == year) & (ix.month == 1)][:10]
                    use = len(dates) == 10 and dates[0].day <= 7
                    record = dict(year=year, target=key, unit=self.m[key].unit,
                                  first=dates.min(), last=dates.max(), sessions=len(dates))
                    if use:
                        dates = pd.DatetimeIndex(dates)
                        for k, days in rollset.items():
                            flags[k].extend(dates.intersection(days))
                            record[k+"_n"] = len(dates.intersection(days))
                        flags["index_window"].extend(dates.intersection(index_open))
                        if root in ("WTI", "BRENT"):
                            prev = ix[ix < dates[0]]
                            if len(prev):
                                info = gulf_window(self.raw["gulf"], year, prev[-1])
                                record.update(info)
                                if "prior_gulf_kbbl" in info:
                                    tag = "gulf_draw" if info["prior_gulf_kbbl"] < 0 else "gulf_no_draw"
                                    flags[tag].append(dates[0])
                        if root in ("NG", "TTF"):
                            latest = lookup(wx.known, wx.z, dates, prior=True, age=4)
                            record["weather_n"] = latest.count()
                            record["weather_z"] = latest.mean()
                            for tag, mask in (("colder", latest.ge(1)), ("warmer", latest.le(-1))):
                                flags[tag].extend(dates[mask])
                        step = f.move.reindex(dates)
                        record["valid"] = int(step.notna().sum())
                        for label, anchor, size in (("ten", 0, 10), ("days_1_2", 0, 2),
                                                    ("days_3_5", 2, 3), ("days_6_10", 5, 5)):
                            a = self.b.window(key, size, "calendar").frame.loc[dates[anchor]]
                            if a.exit == dates[anchor+size-1]:
                                flags[label].append(dates[anchor])
                            if pd.notna(a.y) and a.exit == dates[anchor+size-1]:
                                record[label], record[label+"_rt"] = a.y, a.cost
                                record[label+"_z"] = a.y/a.scale
                        record["status"] = "complete" if "ten" in record else "missing link or year boundary"
                    else:
                        record["status"] = "no complete early January calendar"
                    self.january.append(record)
                labels = dict(ten=10, days_1_2=2, days_3_5=3, days_6_10=5, gsci_roll=1, bcom_roll=1)
                if root in ("WTI", "BRENT"):
                    labels.update(gulf_draw=10, gulf_no_draw=10)
                if root != "TTF":
                    labels.update(index_window=5)
                if root in ("NG", "TTF"):
                    labels.update(colder=1, warmer=1)
                for label, h in labels.items():
                    dates = pd.DatetimeIndex(flags[label]).unique()
                    ev = f.z.reindex(dates).to_frame()
                    sign = 1 if label in ("colder", "gulf_no_draw") else -1
                    control = (dict(donors=index_open[index_open.month != 1],
                                    comparison="non-January GSCI starts") if label == "index_window" else {})
                    self.b.test("january", label, key, h, ev, sign, mode="calendar", **control)

    def run(self):
        for step in ("inventories", "analogs", "carry", "shocks", "products", "gas",
                     "across", "macro", "january_grid"):
            print("Computing", step, flush=True)
            getattr(self, step)()
        return self.b.finish()
