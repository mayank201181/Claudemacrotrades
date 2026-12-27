"""Stage paths and controls, expressed in domestic-strength log bp before applying the sign."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .design import (
    DAYS,
    FLOOR,
    MAIN,
    WINDOWS,
    N,
    cost,
    event_index,
    frame,
    idx,
    label,
    normal,
    qualify,
    ranges,
    split_of,
    weights,
)
from .evidence.prepare_norway import workdays


def calendar():
    """Global and Oslo session ranks. December 31 need not be the publication date."""
    month = DAYS.strftime("%Y-%m")
    tmp = pd.Series(month)
    first = tmp.groupby(tmp).cumcount().to_numpy() + 1
    final = tmp.groupby(tmp).cumcount(ascending=False).to_numpy() + 1
    # The last partial month in the sample cannot enter a historical control.
    zone = np.select([first <= 3, final <= 3], [1, -1], default=0)
    dates = {m: workdays(m) for m in set(month)}
    oslo = np.array([min(abs((d.date() - dt).days) for dt in dates[m][-2:]) for m, d in zip(month, DAYS)])
    return first, final, zone, oslo, month


FIRST, FINAL, ZONE, OSLO, MONTH = calendar()
WEEKDAY = DAYS.weekday.to_numpy()


@dataclass
class Book:
    value: np.ndarray
    scale: np.ndarray
    daily_z: np.ndarray
    trend: np.ndarray
    cost: float
    missing: np.ndarray
    long_gap: np.ndarray
    all_21: np.ndarray
    floor: float

    def valid(self, starts, length):
        """Require both endpoints. A missing interior mark never becomes a flat return."""
        i = np.asarray(starts)
        b = i + length - 1
        ok = (i > 0) & (b < N) & (length > 0)
        i, b = i.clip(1, N - 1), b.clip(1, N - 1)
        return (
            ok
            & np.isfinite(self.value[i - 1])
            & np.isfinite(self.value[b])
            & np.isfinite(self.scale[i])
            & ((self.missing[b] - self.missing[i - 1]) <= length * 0.1)
            & (self.long_gap[b] == self.long_gap[i - 1])
        )

    def measure(self, a, b, sign):
        base = dict(
            cost_bp=self.cost, n_days=(b - a + 1 if a is not None and b is not None and a <= b else 0)
        )
        if a is None or b is None:
            return dict(**base, reason="missing date")
        if b < a:
            return dict(**base, reason="empty interval")
        if a <= 0 or b >= N:
            return dict(**base, reason="outside completed sessions")
        if not sign:
            return dict(**base, reason="no sign")
        if not np.isfinite(self.value[[a - 1, b]]).all():
            return dict(**base, reason="missing exact endpoint")
        if not np.isfinite(self.scale[a]):
            return dict(**base, reason="missing prior normal")
        if not self.valid(a, b - a + 1):
            return dict(**base, reason="incomplete path")
        p = sign * (self.value[a - 1 : b + 1] - self.value[a - 1])
        z = self.daily_z[a : b + 1]
        low, high = int(np.nanargmin(p)), int(np.nanargmax(p))
        gross, worst, best = p[-1], p[low], p[high]
        scale = self.scale[a]
        return dict(
            **base,
            reason="",
            gross_bp=gross,
            net_bp=gross - self.cost,
            normal_bp=scale,
            consecutive_21=bool(self.all_21[a]),
            at_floor=bool(scale <= self.floor),
            z=gross / scale,
            net_z=(gross - self.cost) / scale,
            right=int(gross > 0),
            beats_cost=int(gross > self.cost),
            worst_bp=worst,
            worst_z=worst / scale,
            worst_net_bp=worst - self.cost,
            worst_date=label(a - 1 + low),
            best_bp=best,
            best_date=label(a - 1 + high),
            big_days=int((np.abs(z) >= 2).sum()),
            n_marks=int(np.isfinite(p[1:]).sum()),
            n_daily_z=int(np.isfinite(z).sum()),
        )


class Engine:
    def __init__(self, usd, terms, source="NY17"):
        self.usd = usd.reindex(DAYS)
        self.source = source
        self.terms = terms
        self.books, self.exclusions = {}, {}
        self.terms_by_id = {r["id"]: r for r in terms}
        self.neutral = []
        for r in terms:
            c, i = r["currency"], event_index(r)
            banned = self.exclusions.setdefault(c, np.zeros(N, dtype=bool))
            if i is not None and i < N:
                banned[i] = True
            if c != "NOK" and r["start"] and r["news"] and qualify(r) == "scheduled":
                a = idx(r["start"])
                b = ranges(r)["rest"][1]
                if b is None and r.get("end"):
                    # A historical change was already known by the control cut-off.
                    b = ranges(r, observed=True)["rest"][1]
                banned[i : min(N, b + 1 if b is not None else a + 20)] = True
            if (
                c == "NOK"
                and r.get("release_class") == "monthly"
                and r["delta_nok_m"] == "0"
                and r.get("date_conflict") != "yes"
                and r["news"]
            ):
                self.neutral.append(r)

    def book(self, c, which="main", no_oil=False):
        key = (c, which, no_oil)
        if key not in self.books:
            terms = weights(c, which, no_oil)
            values = sum(self.usd.get(k, pd.Series(np.nan, index=DAYS)) * v for k, v in terms.items())
            change = values.diff()
            # Ignore a missing bar AND the return straddling it. No price forward fill.
            valid = change.dropna()
            # Last 21 actual one-session changes before each date, including when today has no return.
            after = (valid.abs().rolling(21).mean() * 1.2533).clip(lower=FLOOR[c])
            scale = after.reindex(DAYS).ffill().shift(1)
            count = change.notna().rolling(32, min_periods=21).sum().shift(1)
            scale = scale.where(count >= 21)
            miss = values.isna()
            self.books[key] = Book(
                values.to_numpy(),
                scale.to_numpy(),
                (change / scale).to_numpy(),
                values.diff(63).shift(1).to_numpy(),
                cost(c, which, no_oil),
                miss.cumsum().to_numpy(),
                (miss.rolling(3).sum() == 3).cumsum().to_numpy(),
                normal(change, FLOOR[c]).notna().to_numpy(),
                FLOOR[c],
            )
        return self.books[key]

    def window(self, r, which, stage, a, b, sign=None, no_oil=False):
        c = r["currency"]
        direction = int(r["sign"]) if sign is None else int(sign)
        book = self.book(c, which, no_oil)
        metrics = book.measure(a, b, direction)
        i = event_index(r)
        group = qualify(r)
        denominator = MAIN[c] if which == "main" else which
        if which == "Nordic_peer":
            denominator = "NOK" if c != "NOK" else "SEK"
        return dict(
            id=r["id"],
            sample=group,
            source_clock=self.source,
            currency=c,
            instrument=r["kind"],
            original=r["original"],
            news_ny=label(i),
            book=which,
            pair="basket" if which == "basket" else denominator + c,
            stage=stage,
            sign=direction,
            base=label(a - 1) if a is not None else "",
            first=label(a),
            last=label(b),
            period=split_of(a, b),
            news_in_flow=(
                stage in ("first20", "fixed20", "month", "before_next")
                and i is not None
                and a is not None
                and b is not None
                and a <= i <= b
            ),
            **metrics,
        )

    def stages(self, no_oil=False, late_clock=False, complete_terms=False, observed=False):
        all_stages, norway = [], []
        for r in self.terms:
            if complete_terms and r.get("full_terms_day") and r["full_terms_day"] > r["news"]:
                r = dict(
                    r, news=r["full_terms_day"], hour=r.get("full_terms_hour", ""), time_basis="full terms"
                )
            unknown = (
                not r["hour"]
                and r["time_basis"] not in ("before NY close", "after NY close")
                or any(x in r["time_basis"].lower() for x in ("proxy", "scheduled", "unknown"))
            )
            bounds = ranges(r, shift=int(late_clock and unknown), observed=observed)
            for stage in (*WINDOWS, "fixed20"):
                for which in ["main", "basket"]:
                    ob = self.window(r, which, stage, *bounds[stage], no_oil=no_oil)
                    if late_clock and unknown:
                        news = bounds["news"][0]
                        ob["news_ny"] = label(news)
                        a, b = bounds[stage]
                        if stage in ("first20", "fixed20") and None not in (a, b, news):
                            ob["news_in_flow"] = a <= news <= b
                    all_stages.append(ob)
            if r["currency"] == "NOK" and r.get("release_class") in ("monthly", "revision", "restart"):
                delta = r["delta_nok_m"]
                horizons = ("news", "remainder") if r["release_class"] == "revision" else ("news", "month")
                if r["release_class"] == "monthly":
                    horizons += ("before_next",)
                for stage in horizons:
                    for sign_type in ("change", "level", "unsigned"):
                        sign = (
                            (np.sign(int(delta)) if delta else 0)
                            if sign_type == "change"
                            else (int(r["sign"]) if sign_type == "level" else 1)
                        )
                        ob = self.window(r, "main", stage, *bounds[stage], sign=sign)
                        if not r["news"] or r["date_conflict"] == "yes":
                            ob = {
                                k: ob[k]
                                for k in (
                                    "id",
                                    "period",
                                    "stage",
                                    "book",
                                    "currency",
                                    "news_ny",
                                    "first",
                                    "last",
                                    "sign",
                                    "cost_bp",
                                    "original",
                                    "source_clock",
                                    "pair",
                                    "n_days",
                                )
                            }
                            ob["reason"] = "unresolved release date"
                        norway.append(
                            dict(
                                **ob,
                                sign_type=sign_type,
                                month=r["month"],
                                delta_nok_m=delta,
                                release_class=r["release_class"],
                                firm_news=r["firm_news"],
                                replaced_on=r["replaced_on"],
                                time_basis=r["time_basis"],
                                prior_nok_m=r["prior_nok_m"],
                                prior_original=r["prior_original"],
                                material=r["change50"],
                            )
                        )
        return all_stages, norway

    def nordics(self):
        rows = []
        for r in self.terms:
            c = r["currency"]
            if c not in ("SEK", "NOK"):
                continue
            for stage, (a, b) in ranges(r).items():
                if stage not in WINDOWS:
                    continue
                for book in ("EUR", "USD", "NOK" if c == "SEK" else "SEK"):
                    item = self.window(r, book, stage, a, b)
                    rows.append(dict(**item, quoted_pair_bp=-item.get("gross_bp", np.nan) * int(r["sign"])))
                if c == "NOK":
                    # A cash-commodity leg shown separately, only on joint endpoints.
                    item = self.window(r, "basket", stage, a, b)
                    if not item["reason"]:
                        oil = self.usd.Brent.iloc[b] - self.usd.Brent.iloc[a - 1]
                        no_oil = self.window(r, "basket", stage, a, b, no_oil=True)
                        rows.append(
                            dict(
                                **item,
                                brent_cash_bp=oil,
                                oil_contribution_bp=-0.1 * int(r["sign"]) * oil,
                                ex_oil_bp=no_oil.get("gross_bp"),
                                ex_oil_cost_bp=no_oil["cost_bp"],
                            )
                        )
        frame("nordic_components", rows)
        return rows

    def match(self, row):
        """Select controls from wholly prior history using pre-stage features only."""
        c, a, n = row["currency"], idx(row["first"]), int(row["n_days"])
        book = self.book(c, row["book"])
        # Every control must have finished before both the release and the stage.
        cutoff = min(a, idx(row["news_ny"]))
        start_at = max(65, a - 8 * 260)
        controls = {}
        if c == "NOK":
            target = self.terms_by_id[row["id"]]
            if target["release_class"] != "monthly":
                return []  # no unchanged emergency revisions available
            for r in self.neutral:
                bounds = ranges(r)
                j, end = bounds[row["stage"]]
                if j is None or end is None or j > end or j < start_at:
                    continue
                if row["stage"] in ("month", "before_next"):
                    if abs(end - j + 1 - n) > 2:
                        continue
                else:
                    if end - j + 1 < n:
                        continue
                    end = j + n - 1
                if end < cutoff and book.valid(j, end - j + 1):
                    controls[j] = (r, end)
            pool = np.array(sorted(controls), dtype=int)
        else:
            pool = np.arange(start_at, cutoff - n + 1)
            banned = np.r_[0, self.exclusions[c].cumsum()]
            keep = (banned[pool + n] == banned[pool]) & book.valid(pool, n) & (ZONE[pool] == ZONE[a])
            pool = pool[keep]
        if not len(pool):
            return []
        # No conditioning on the contemporary Brent assessment. Use FX only for NOK matching.
        compare = self.book(c, row["book"], no_oil=True)

        def descriptors(i):
            return np.log(compare.scale[i]), compare.trend[i] / (np.sqrt(63) * compare.scale[i])

        l, t = descriptors(pool)
        l0, t0 = descriptors(a)
        metric = np.abs(l - l0) + 0.25 * np.abs(t - t0) + 0.5 * (WEEKDAY[pool] != WEEKDAY[a])
        if c == "NOK":
            # Only the PREVIOUS pace is known entering a notice. No use of today's size.
            prior = int(target["prior_nok_m"] or 0)
            history = np.array([int(controls[j][0]["prior_nok_m"]) for j in pool])
            metric += 0.25 * (np.sign(history) != np.sign(prior))
            metric += 0.10 * abs(np.arcsinh(history / 500.0) - np.arcsinh(prior / 500.0))
            metric += 0.25 * (DAYS[pool].quarter != DAYS[a].quarter)
            metric += 0.25 * (ZONE[pool] != ZONE[a])
            if row["stage"] == "news":
                metric += 0.25 * abs(OSLO[pool] - OSLO[a])
                metric += 0.25 * np.array(
                    [controls[j][0]["firm_news"] != target["firm_news"] for j in pool]
                )
            elif row["stage"] in ("month", "before_next"):
                metric += 0.1 * abs(np.array([controls[j][1] - j + 1 for j in pool]) - n)
        chosen, taken = [], np.zeros(N, bool)
        for k in np.argsort(metric, kind="stable"):
            if not np.isfinite(metric[k]):
                continue
            j = int(pool[k])
            reference, end = controls.get(j, ({}, j + n - 1))
            if taken[j : end + 1].any() or end >= cutoff:
                continue
            m = book.measure(j, end, row["sign"])
            if m["reason"]:
                continue
            taken[j : end + 1] = True
            chosen.append(
                dict(
                    test=row["test"],
                    id=row["id"],
                    target=row["first"],
                    comparator=reference.get("id", ""),
                    known_before=label(cutoff),
                    control_press=reference.get("firm_news", ""),
                    sign=row["sign"],
                    target_normal_bp=book.scale[a],
                    target_trend63_bp=compare.trend[a],
                    control_trend63_bp=compare.trend[j],
                    target_zone=ZONE[a],
                    control_zone=ZONE[j],
                    weekday_match=bool(WEEKDAY[a] == WEEKDAY[j]),
                    target_prior_m=target["prior_nok_m"] if c == "NOK" else "",
                    control_prior_m=reference.get("prior_nok_m", ""),
                    first=label(j),
                    last=label(end),
                    distance=metric[k],
                    **m,
                )
            )
            if len(chosen) == 5:
                break
        return chosen if len(chosen) >= 3 else []


def eligible(rows, norway):
    selected = []
    for r in rows:
        if (
            r["sample"] == "scheduled"
            and r["stage"] in WINDOWS
            and not r["reason"]
            and r["period"] in ("early", "late")
            and r["first"] >= r["news_ny"]
            and not r["news_in_flow"]
        ):
            selected.append(dict(r, test=r["book"] + "." + r["stage"]))
    for r in norway:
        if (
            r["release_class"] == "monthly"
            and r["stage"] in ("news", "month")
            and r["sign_type"] == "change"
            and r["news_ny"]
            and r["sign"]
            and not r["reason"]
            and r["period"] in ("early", "late")
            and r["first"] >= r["news_ny"]
            and not r["news_in_flow"]
        ):
            selected.append(dict(r, test="NO." + r["stage"]))
    return selected
