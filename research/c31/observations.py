"""C31 line definitions. Only the tab's state and public prices enter dashboard_lines."""
from __future__ import annotations

from dataclasses import dataclass
import datetime as dt
from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd

from asiaflows import build, context
from .calendars import flags, published, exchange_open

LOCALES = {   # currency, home share index, local sovereign
    "KR": ("USDKRW", "KOSPI", "KR10"), "TW": ("USDTWD", "TAIEX", "TW10"),
    "JP": ("USDJPY", "N225", "JP10Y"), "IN": ("USDINR", "NIFTY", "IN10"),
    "HK": ("USDHKD", "HSI", "HK10"), "VN": ("USDVND", "VNINDEX", "VN10"),
    "PH": ("USDPHP", "PSEI", "PH10"),
}
MARKET = dict(kospi="KR", kosdaq="KR", ksd="KR", twse="TW", mof="JP", nsdl="IN",
              ph="PH", hk="HK", vn="VN")
WARM = {"daily": 60, "weekly": 52, "monthly": 24}
WINDOWS = {"daily": (1, 5, 20, 60), "weekly": (1, 4, 5, 12, 13, 20, 60),
           "monthly": (1, 3, 12)}
MONTHS = {"kr_bok_hh": -1, "tw_foreign_monthly": 1, "in_fpi_equity_monthly": 1,
          "in_fpi_debt_monthly": 1, "in_rbi_fpi": 1}
KR, TW, JP = "kr_foreign_kospi", "tw_foreign", "jp_res_bonds"
ASIA = [KR, TW, "in_fpi_equity", "hk_southbound", "ph_foreign", "vn_foreign"]
NOT_DAILY = "MOF reports weekly. No day is inferred."

def past_rank(values):
    """Exact midrank against valid past observations. No midrank for a first print."""
    x = pd.Series(values, copy=False, dtype=float)
    count = x.notna().cumsum().shift(fill_value=0).to_numpy()
    inclusive = x.expanding().rank(method="average").to_numpy()
    pct = 100 * (inclusive - 1) / np.where(count > 0, count, np.nan)
    pct[x.isna().to_numpy()] = np.nan
    return pct, count


def run_lengths(values):
    """Signed one-way streak. Zero or an unavailable observation breaks it."""
    x = np.asarray(values, dtype=float)
    signs = np.where(np.isfinite(x), np.sign(x), 0).astype(int)
    out = np.zeros(len(signs), dtype=int)
    for i, sign in enumerate(signs):
        if sign:
            out[i] = sign + (out[i-1] if i and sign == signs[i-1] else 0)
    return out


@dataclass
class Line:
    id: str
    market: str
    freq: str
    src: str
    fx_sign: int
    frame: pd.DataFrame
    closures: tuple = ()

    @property
    def home(self):
        fx, eq, y = LOCALES[self.market]
        return fx, ("KOSDAQ" if self.src == "kosdaq" else eq), y

    @property
    def reference(self):
        # Match on the security transacted. MOF foreign instruments lack a country breakdown.
        if self.id in ("kr_res_us_equity", "jp_res_equity", "kr_bok_hh"):
            return "SPX"
        if self.id == JP:
            return "US10Y"
        if self.id in ("jp_nonres_bonds", "in_fpi_debt", "in_fpi_debt_monthly"):
            return self.home[2]
        return self.home[1]

    @property
    def targets(self):
        extra = {JP: ("US10Y", "FR10"), "jp_res_equity": ("SPX",),
                 "kr_res_us_equity": ("SPX",), "kr_bok_hh": ("SPX",)}.get(self.id, ())
        return (*self.home, *extra)

    @cached_property
    def special(self):
        return flags(self.market, self.frame.index, self.freq, self.closures)

    def window(self, w, *, raw_tab=False):
        f = self.frame.copy()
        # The state includes one monthly reconciliation residual. Keep it for
        # accounting in the tab, exclude it from tests of daily observations.
        if self.src == "ksd" and not raw_tab:
            f.loc[f.index == "2026-11-26", "flow"] = np.nan
        f["total"] = f.flow.rolling(w, min_periods=w).sum().round(2)
        f["pct"], f["past"] = past_rank(f.total)
        f["rank"] = f.pct.where(f.past >= WARM[self.freq])
        f["run"] = run_lengths(f.flow)
        f["begin"] = f.index.to_series().shift(w)
        # Even a later observation cannot retrospectively un-delay a window.
        f["known"] = pd.to_datetime(f["known"].astype("datetime64[ns]").astype("int64")
                                     .rolling(w, min_periods=1).max(), unit="ns")
        return f


def cut_date(state):
    return (pd.Timestamp(state["built_at"]).tz_convert("America/New_York")
            .tz_localize(None).normalize())


def dashboard_lines(state, fx):
    """Rebuild all flows in USD mn from raw fields. Do not consume any cached statistics."""
    latest = cut_date(state)
    raw = state["raw"]
    result = {}
    for spec in build.SERIES:
        src, key = spec["src"], spec["id"]
        have = raw.get(src, {})
        if not have:
            raise ValueError(f"state missing {src}")
        closed = tuple(state.get("closed_days", {}).get(src, ()))
        converted = dict(build.to_usd(spec, raw, fx))
        reports = {context.trade_day(d) if src == "nsdl" else d: d for d in sorted(have)}
        if len(reports) != len(have):
            raise ValueError("two NSDL reports map to one session")
        # Include also the leading/trailing unconverted rows. Never present the
        # last convertible day as though it were the last received observation.
        rows = [(d, converted.get(r)) for d, r in sorted(reports.items())]
        rows, _ = build.align(spec, rows, set(closed), reports)
        dates = pd.DatetimeIndex([d for d, _ in rows], name="date")
        known, quotes = [], []
        for d, _ in rows:
            day = dt.date.fromisoformat(d)
            report = dt.date.fromisoformat(reports[d]) if d in reports else None
            known.append(published(src, day, report))
            quotes.append(None if src in build.USD_SRC else build.fx_date(fx[spec["ccy"]], d))
        f = pd.DataFrame(dict(flow=[x for d, x in rows], known=pd.to_datetime(known),
                              converted_at=pd.to_datetime(quotes)), index=dates)
        # Publication labels are NY day gates. Future raw data are never used.
        f = f.loc[(f.index <= latest) & ((f.known <= latest) | ((src == "ksd") & (f.index == "2026-11-26")))].copy()
        if f.empty:
            raise ValueError(f"no published {key}")
        if src == "ksd" and latest < pd.Timestamp("2026-12-01"):
            f.loc[f.index == "2026-11-26", "flow"] = np.nan
        f["known"] = f.known.cummax()
        f["flow"] = pd.to_numeric(f.flow, errors="raise").astype(float)
        result[key] = Line(key, MARKET[src], spec["freq"], src, spec["fx_sign"], f, closed)
    return result


def monthly_lines(work, fx, asof):
    a = pd.read_csv(Path(work)/"monthly"/"series.csv")
    if set(a.id.unique()) != set(MONTHS):
        raise ValueError("Unexpected monthly identifiers")
    result = {}
    for key, b in a.groupby("id"):
        q = b.sort_values("period").copy()
        mk = q.market.iat[0]
        q.index = pd.PeriodIndex(q.period, freq="M").to_timestamp("M")
        if q.index.has_duplicates:
            raise ValueError(key)
        q["known"] = pd.to_datetime(q.available)
        q = q.loc[q.known <= asof]
        q = q.reindex(pd.date_range(q.index.min(), q.index.max(), freq="ME"))
        v = pd.to_numeric(q.flow, errors="raise").astype(float)
        ccy, = set(q.unit.dropna())
        if ccy in {"TWD mn", "INR mn"}:
            rates = [build.fx_at(fx[ccy[:3]], str(t.date())) for t in q.index]
            v /= np.asarray(rates, dtype=float)
        elif ccy != "USD mn":
            raise ValueError(f"{key} in {ccy}")
        # A gap remains a row, so no rolling window crosses it.
        df = pd.DataFrame(dict(flow=v.round(2), known=q.known.fillna(q.index.to_series())), index=q.index)
        result[key] = Line(key, mk, "monthly", "monthly", MONTHS[key], df)
    return result


def extend_history(lines, work, fx):
    """Public corroboration prefixes alter research histories only, never tab sums or ranks."""
    path = Path(work)/"monthly"/"extensions.csv"
    if not path.exists():
        return lines
    sources = pd.read_csv(path)
    exceptions = pd.read_csv(path.with_name("extension_calendar.csv"))
    full = dict(lines)
    for key, prefix in sources.groupby("id"):
        line = lines[key]
        sp = next(s for s in build.SERIES if s["id"] == key)
        p = prefix.sort_values("date").copy()
        if p.date.duplicated().any() or p.date.max() >= str(line.frame.index.min().date()):
            raise ValueError(f"bad {key} join")
        history = {d: {sp["key"]: float(v), "nsdl_v2": True} for d, v in zip(p.date, p.value) if pd.notna(v)}
        amounts = dict(build.to_usd(sp, {line.src: history}, fx))
        # Pad the join on the same public exchange calendar. Missing reports
        # remain missing even when an index quote happened to be available.
        ts = pd.date_range(p.date.min(), line.frame.index[0], inclusive="left")
        audit = exceptions.loc[exceptions.id == key]
        closed = set(line.closures) | set(audit.loc[audit.kind == "verified_closed", "date"])
        venue = build.VENUE[line.src][0]
        if not isinstance(venue, str):
            raise ValueError("A single exchange is required for prefixes")
        sessions = {str(t.date()) for t in ts
                    if str(t.date()) not in closed and exchange_open(t.date(), venue)}
        missing = set(audit.loc[audit.kind.isin(["absent_from_mirror", "missing_report"]), "date"])
        dates = sorted(sessions | set(p.date) | missing)
        release = dict(zip(p.date, p.known))
        df = pd.DataFrame(dict(flow=[amounts.get(k, np.nan) for k in dates],
                               known=pd.to_datetime([release.get(k, k) for k in dates]),
                               converted_at=pd.NaT), index=pd.to_datetime(dates))
        if (df.known < df.index).any() or df.known.max() > line.frame.known.iloc[0]:
            raise ValueError("early publication in prefix")
        frame = pd.concat([df, line.frame])
        frame["known"] = frame.known.cummax()
        full[key] = Line(key, line.market, line.freq, line.src, line.fx_sign, frame, tuple(sorted(closed)))
    return full
