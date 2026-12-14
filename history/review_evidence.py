"""Independent corroboration for existing findings, never a source of observations.

Evidence must refer to this instrument, date and check. A failed secondary
check is not proof that either quote is wrong. Missing proofs fail closed.
"""
from bisect import bisect_left
from calendar import monthrange
import csv
from datetime import date
from io import BytesIO, TextIOWrapper
from math import isfinite
from statistics import median
from zipfile import ZipFile

from scripts.freshness import is_session
from .accuracy_relative import INDICES, SPOTS
from .jump_evidence import Controls, RATES, matched_ny

ECB = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
RELATED = {**SPOTS, **INDICES, **{v: k for k, v in {**SPOTS, **INDICES}.items()}}
RECHECK = {"Bundesbank", "Sveriges Riksbank", "Bank Negara Malaysia · traded MGS",
           "Bank Negara Malaysia", "Bank of Italy", "ECB", "AsianBondsOnline", "Japan MoF",
           "RBA", "FRED", "EIA", "BNM"}
# US Treasury daily rates footnotes. Retain actual gaps in the private
# inventory and never extend the exemption beyond the documented interval.
SUSPENSIONS = {
    "CRV_US_GOV_20Y": ("20 yr", "1987-01-01", "1993-09-30", "1993-10-01"),
    "CRV_US_GOV_30Y": ("30 yr", "2002-02-18", "2006-02-08", "2006-02-09"),
}
CBOE = {"VIX": "VIXCLS", "VXN": "VXNCLS", "OVX": "OVXCLS", "GVZ": "GVZCLS",
        "VIX3M": "VXVCLS", "VXEEM": "VXEEMCLS", "VXFXI": "VXFXICLS", "VXEWZ": "VXEWZCLS"}


def publisher_dates(spec, batch, data, revalidated, ranges):
    """Match the released file against the fetched publisher, not an old alias."""
    key = spec["id"]
    rows = ()
    if spec.get("source") in RECHECK:
        rows = batch.get("primary", ())
    elif spec.get("asset_class") == "FX" and spec.get("prefix"):
        rows = batch.get("prefix", ())
    if rows:
        native = {r[0]: r[4] for r in rows}
        revalidated[key] = {d for d, v in zip(data["d"], data["c"], strict=True)
                            if native.get(d) == v}
    if batch.get("secondary") and spec.get("asset_class") != "FX":
        ranges[key] = {r[0]: (r[2], r[3]) for r in batch["secondary"]
                       if r[2] is not None and r[3] is not None}


def controls(blob):
    """ECB reference fixes are independent context, never a New York level."""
    by_currency = {}
    with ZipFile(BytesIO(blob)) as archive:
        member = archive.getinfo("eurofxref-hist.csv")
        if member.file_size > 12_000_000:
            raise ValueError("Oversize ECB history")
        with archive.open(member) as data:
            for row in csv.DictReader(TextIOWrapper(data, encoding="utf-8-sig")):
                day = date.fromisoformat(row.pop("Date")).isoformat()
                if day in by_currency.get("EUR", {}):
                    raise ValueError("Duplicate ECB fixing")
                by_currency.setdefault("EUR", {})[day] = 1
                for ccy, raw in row.items():
                    if ccy and len(ccy) == 3 and ccy.isalpha() and raw not in ("N/A", "", None):
                        v = float(raw)
                        if isfinite(v) and v > 0:
                            by_currency.setdefault(ccy, {})[day] = v
    return by_currency


def _download():
    from .accuracy_sample import _download as read
    try:
        return controls(read(ECB, 15))
    except Exception:  # an unavailable independent check cannot certify a move
        return {}


def _strong(value, sample):
    center = median(sample)
    sigma = 1.4826 * median(abs(x - center) for x in sample)
    return abs(value - center) > max(4 * sigma, 10)


def _confirms(primary, other, dates, i, exclude):
    """Require two independent shocks, plus follow-through on the next date.

    Use a strictly prior control window. Split around neither a splice nor a
    missing observation. Earlier fixings may corroborate an economic shock
    but cannot certify a single unusual close or a same-day reversal.
    """
    if i < 21 or i + 1 >= len(dates):
        return False
    prev, day, after = dates[i-1:i+2]
    if (any(d in exclude for d in (prev, day, after)) or
            (date.fromisoformat(after) - date.fromisoformat(prev)).days > 5):
        return False

    def pair(a, b):
        if not all(col.get(d, 0) > 0 for col in (primary, other) for d in (a, b)):
            return None
        return tuple(10000 * (col[b] / col[a] - 1) for col in (primary, other))

    event, hold = pair(prev, day), pair(prev, after)
    if not event or not hold:
        return False
    p, q = event
    if p*q <= 0 or not .5 <= abs(q/p) <= 2 or any(v*p <= 0 or abs(v) < abs(p)/2 for v in hold):
        return False
    window = dates[max(0, i-61):i]
    sample = [v for a, b in zip(window, window[1:])
              if a not in exclude and b not in exclude and (v := pair(a, b))]
    if len(sample) < 20:
        return False
    left, right = zip(*sample)
    spread = sorted(abs(a-b) for a, b in sample)
    # Two 10 bp quote tolerances at most as a floor. No exceptional
    # episode can certify itself by entering its own calibration.
    # A fix can precede the main move. In that case require an
    # independently exceptional two-session move on both feeds.
    joint = [v for a, b, c in zip(window, window[1:], window[2:])
             if not exclude.intersection((a, b, c)) and pair(a, b) and pair(b, c)
             and (v := pair(a, c))]
    persistent = len(joint) >= 20 and all(_strong(x, hist) for x, hist in zip(hold, zip(*joint)))
    return (_strong(p, left) and (_strong(q, right) or persistent) and
            abs(hold[0]-hold[1]) <= max(20, spread[(len(sample)*95-1)//100]))


class Evidence:
    def __init__(self, book, *, remote=False):
        self.book = book
        self.control = getattr(book, "ecb_controls", None)
        self.remote = remote
        self.jumps = Controls(remote)
        self.official = dict(getattr(book, "cboe_controls", {}))
        self.proxies = {}
        self.excluded = {}

    def _unsafe(self, key):
        if key not in self.excluded:
            failures = self.book.breaches.get(key, {})
            days = {q["date"] for q in self.book.meta.get(key, {}).get("quarantine", ())}
            for code in ("integrity", "publisher_sample", "calendar", "secondary", "intraday_range"):
                days.update(failures.get(code, {}))
            self.excluded[key] = days
        return self.excluded[key]

    def _fx(self, key):
        if self.control is None:
            self.control = _download() if self.remote else {}
        if key not in self.proxies:
            left, right = (self.control.get(k, {}) for k in (key[:3], key[3:]))
            self.proxies[key] = {d: right[d]/left[d] for d in left.keys() & right.keys()}
        return self.proxies[key]

    def _move(self, key, day, spec):
        days = self.book.data.get(key, {}).get("d", ())
        pos = bisect_left(days, day)
        if not pos or pos >= len(days) or days[pos] != day:
            return
        edge = spec.get("primary_first") or spec.get("splice") or ""
        primary = self.book.col(key)
        excluded = self._unsafe(key)
        dates = days[pos-1:pos+1]
        if excluded.intersection(dates):
            return
        if key in RATES and self.jumps.rates(key, spec, primary, dates):
            return "EXPLAINED", "official_move"
        native_fx = (spec.get("asset_class") == "FX" and len(key) == 6
                     and spec.get("feed") in {"duka", "nyhour", "cross"}
                     and (not spec.get("prefix") or edge and dates[0] >= edge)
                     and dates[0] > (spec.get("prefix_last") or ""))
        if (native_fx and spec["feed"] != "cross"
                and matched_ny(self.book, key, spec["feed"], dates, self._unsafe)):
            return "EXPLAINED", "related_move"
        if pos >= len(days)-1 or edge and days[max(0, pos-61)] < edge <= days[pos+1]:
            return
        if (spec.get("asset_class") == "FX" and len(key) == 6 and
                "ECB" not in spec.get("source", "") and
                not ("ECB" in spec.get("prefix", "") and (not edge or day < edge))):
            if _confirms(primary, self._fx(key), days, pos, excluded):
                return "EXPLAINED", "official_move"
        if native_fx and _confirms(primary, self.jumps.h10(key), days, pos, excluded):
            return "EXPLAINED", "official_move"
        peer = RELATED.get(key)
        if peer and peer in self.book.data:
            omit = excluded | self._unsafe(peer)
            for instrument in (key, peer):
                omit.update(self.book.data[instrument].get("rolls", ()))
            if _confirms(primary, self.book.col(peer), days, pos, omit):
                return "EXPLAINED", "related_move"

    def _holiday(self, key, day, spec):
        stamp = date.fromisoformat(day)
        source = spec.get("source")
        if day in self.book.revalidated.get(key, ()):
            if source == "FRED" and spec.get("symbol") == key:
                if key == "IORB":
                    return "EXPLAINED", "seven_day_fix"
                if key in {"BAMLH0A0HYM2", "BAMLC0A0CM", "BAMLEMCBPIOAS"}:
                    if stamp.weekday() >= 5 and stamp.day == monthrange(stamp.year, stamp.month)[1]:
                        return "EXPLAINED", "month_end_accrual"
                    if stamp.weekday() < 5:
                        return "EXPLAINED", "official_holiday"
            if (source == "Japan MoF" and key.startswith("CRV_JP_GOV_")
                    and stamp.weekday() == 5 and day < "1989-02-01"):
                return "EXPLAINED", "saturday_session"
            if stamp.weekday() >= 5:
                return
            if source in {"Japan MoF", "RBA", "EIA", "BNM", "Bank Negara Malaysia · traded MGS"}:
                return "EXPLAINED", "official_holiday"
            if source == "Sveriges Riksbank" and key in {"FR5Y", "FR10Y", "UK5Y", "UK10Y"}:
                if is_session("SEK", stamp):
                    return "EXPLAINED", "foreign_holiday"
            if spec.get("asset_class") == "FX" and day <= (spec.get("prefix_last") or ""):
                if "H.10" in spec.get("prefix", "") or "ECB" in spec.get("prefix", ""):
                    return "EXPLAINED", "fixing_calendar"
            if source == "AsianBondsOnline":
                return "EXPLAINED", "foreign_holiday"
            if source in {"Bundesbank", "ECB", "Bank of Italy"} and is_session("XECB", stamp):
                return "EXPLAINED", "official_holiday"
        if spec.get("asset_class") == "FX" and is_session("FX", stamp):
            sources = self.book.fx_evidence.get(key, {})
            p, q = (sources.get(f, {}).get("c", {}).get(day) for f in ("duka", "nyhour"))
            if p and q and self.book.col(key).get(day) in (p, q) and abs(p/q-1) <= .001:
                return "EXPLAINED", "fixing_calendar"
            # A local settlement holiday need not close the NY spot market.
            # Require real, changing observations through the cut. Never
            # infer activity merely from an existing forward-filled bar.
            if spec.get("calendar") not in ("FX", None) and day >= (spec.get("primary_first") or "~"):
                tape = sources.get(spec.get("feed"), {})
                mark, prev = (tape.get(f, {}).get(day) for f in ("c", "b"))
                if mark and prev and mark != prev and self.book.col(key).get(day) == mark:
                    return "EXPLAINED", "fixing_calendar"

    def _range(self, key, day, spec):
        other = self.book.ranges.get(key, {}).get(day)
        if spec.get("asset_class") == "FX":
            if spec.get("feed") != "duka":
                return
            other = self.book.fx_evidence.get(key, {}).get("nyhour", {}).get("range", {}).get(day)
            limit = .001
        else:
            from .accuracy_bars import _comparable
            if not _comparable(spec):
                return
            limit = .0025
        if other and all(b and a and abs(a/b-1) <= limit
                         for a, b in zip((self.book.col(key, f).get(day) for f in "hl"), other, strict=True)):
            return "EXPLAINED", "checked_range"

    def _basis(self, key, day, spec):
        # BNM's actual benchmark trades and indicative MGS are separate
        # publications. Require both original observations and a persistent
        # same-sign basis in the preceding, independently re-read window.
        if spec.get("source") != "Bank Negara Malaysia · traded MGS" or not key.startswith("MY"):
            return
        peer = "CRV_MY_GOV_" + key[2:]
        if self.book.specs.get(peer, {}).get("source") != "Bank Negara Malaysia":
            return
        valid = set(self.book.revalidated.get(key, ())).intersection(self.book.revalidated.get(peer, ()))
        if day not in valid or day in self._unsafe(peer):
            return
        from .accuracy_rates import _bp
        a = _bp(self.book, key, spec["unit"])
        b = _bp(self.book, peer, self.book.specs[peer]["unit"])
        before = sorted(d for d in valid if d < day and d not in self._unsafe(key)
                        and d not in self._unsafe(peer))[-60:]
        if len(before) < 40:
            return
        band = sorted(a[d]-b[d] for d in before)
        gap = a[day]-b[day]
        if (band[len(band)//20] <= gap <= band[-1-len(band)//20]
                and median(band)*gap > 0 and (date.fromisoformat(day)-date.fromisoformat(before[-1])).days <= 7):
            return "EXPLAINED", "verified_basis"

    def _cboe(self, key, day, spec):
        # FRED republishes Cboe. This locates the discrepancy but does
        # not constitute an independent price for a repair.
        if (key not in CBOE or {spec.get("feed"), spec.get("second_feed")} != {"cboe", "yahoo"}
                or {spec.get("symbol"), spec.get("second_symbol")} != {key, "^" + key}):
            return
        if key not in self.official and self.remote:
            from .accuracy_sample import _download, _fred, FRED
            self.official[key] = {}
            try:
                series = CBOE[key]
                raw = _download(FRED + "/graph/fredgraph.csv?id=" + series, 8)
                self.official[key] = _fred(raw, series, 1)
            except Exception:
                return
        quote = self.official.get(key, {}).get(day)
        if quote is None:
            return
        primary = self.book.col(key).get(day)
        other = self.book.secondary.get(key, {}).get(day)
        if primary is None or other is None:
            return
        a, b = (abs(v-quote) < 1e-5 for v in (primary, other))
        if a != b:
            return "UNRESOLVED", "alternate_outlier" if a else "primary_outlier"

    def decide(self, key, code, day, reason):
        from .fx_verdicts import decide as fx
        spec = {**self.book.specs.get(key, {}), **self.book.meta.get(key, {})}
        if code == "coverage" and reason == "gap_count" and key in getattr(self.book, "pinned", ()):
            if key in self.book.gap_counts and not self.book.breaches[key].get("integrity"):
                return "FIXED", "gap_recount"
        if code in {"integrity", "publisher_sample"} or any(
                day in self.book.breaches[key].get(c, {}) for c in ("integrity", "publisher_sample")):
            return
        if code == "secondary" and key in CBOE:
            return self._cboe(key, day, spec)
        if code in {"secondary", "fx_triangle_close", "fx_triangle_open"}:
            return fx(self.book, key, code, day, reason)
        if code == "jumps" and reason == "unconfirmed_move":
            return self._move(key, day, spec)
        if code == "calendar":
            return self._holiday(key, day, spec)
        if code == "intraday_range":
            return self._range(key, day, spec)
        if code == "benchmark_curve":
            return self._basis(key, day, spec)
        if code == "fwd_term" and reason == "tenor_inversion":
            from .forward_review import verdict
            return verdict(self.book, key, day)
        if code in {"gaps", "curve_gap"} and key in SUSPENSIONS and spec.get("source") == "US Treasury":
            symbol, start, stop, resume = SUSPENSIONS[key]
            if spec.get("symbol") == symbol:
                if code == "curve_gap" and start <= day <= stop and day not in self.book.col(key):
                    return "EXPLAINED", "suspended_tenor"
                holes = self.book.gap_list.get(key, ())
                if code == "gaps" and day == resume and any(start <= a <= b == stop for a, b, _ in holes):
                    return "EXPLAINED", "suspended_tenor"
        if (code == "curve_gap" and spec.get("feed") in {"swap_curve", "malaysia_benchmarks"}
                and day in getattr(self.book, "thin", {}).get(key, ())
                and day not in self.book.col(key)):
            return "EXPLAINED", "sparse_tenor"
        # A sparse tape is not proof of a missing tenor. Never waive a
        # missing session, kink, spread, vol identity, forward inversion,
        # ETF or futures dislocation without independent event evidence.
