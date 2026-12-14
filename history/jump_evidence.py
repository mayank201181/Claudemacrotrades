"""Optional corroboration for unconfirmed jumps. Never supplies a stored close."""
from datetime import date, timedelta
import json
from math import isfinite

from scripts.freshness import is_session

EFFR = "https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json?startDate=2021-07-29"
INDEX = "CORRA.COMPOUNDED.INDEX"
MEAN, MODE = "CORRA_WEIGHTED_MEAN_RATE", "CORRA_MODE_RATE"
CORRA = ("https://www.bankofcanada.ca/valet/observations/"
         f"AVG.INTWO,{INDEX},{MEAN},{MODE}/json?start_date=2020-06-12")
RATES = {"CORRA": ("countries", "CA.overnight_fix", CORRA),
         "IORB": ("fred", "IORB", EFFR)}


def _rows(records, field):
    result = {}
    for record in records:
        day = date.fromisoformat(record[field]).isoformat()
        if day in result:
            raise ValueError("Duplicate event control")
        result[day] = record
    return result


def _matched(move, check, tolerance):
    return (move * check > 0 and abs(check) >= abs(move)/2
            and abs(check - move) <= tolerance + 1e-12)


def _iorb(raw):
    rows = _rows(json.loads(raw)["refRates"], "effectiveDate")
    # Two target bounds and an independently traded effective rate.
    return {day: tuple(float(row[k])*100 for k in ("targetRateFrom", "targetRateTo", "percentRate"))
            for day, row in rows.items() if row["type"] == "EFFR"}


def _corra(raw):
    rows = _rows(json.loads(raw)["observations"], "d")
    dates = sorted(rows)
    result = {}
    for day, after in zip(dates, dates[1:]):
        row = rows[day]
        if not all(k in row for k in (INDEX, MEAN, MODE, "AVG.INTWO")) or INDEX not in rows[after]:
            continue
        start = date.fromisoformat(day)
        span = (date.fromisoformat(after) - start).days
        # The index accrues the preceding fixing over actual calendar days.
        # Do not turn a multi-fixing interval into a single observation.
        if (span > 5 or not is_session("CAD", start) or not is_session("CAD", date.fromisoformat(after))
                or any(is_session("CAD", start + timedelta(days=i)) for i in range(1, span))):
            continue
        accrual = float(rows[after][INDEX]["v"])/float(row[INDEX]["v"]) - 1
        actual, mean, mode = (float(row[k]["v"])*100 for k in ("AVG.INTWO", MEAN, MODE))
        if abs(accrual * 365 * 10000 / span - actual) <= .01:
            result[day] = actual, mean, mode
    return result


class Controls:
    """Per-audit cache with separate time budgets for rates and FX."""
    def __init__(self, remote):
        self.remote = remote
        self.reads, self.series = {}, {}

    def _get(self, url, parser, group):
        if not self.remote:
            return {}
        if url not in self.series:
            self.series[url] = {}
            try:
                from .accuracy_sample import _Reads
                if group not in self.reads:
                    self.reads[group] = _Reads(40 if group == "rates" else 60, None)
                reader = self.reads[group]
                reader.load([url])
                raw, _ = reader.files[url]
                if raw:
                    self.series[url] = parser(raw)
            except Exception:
                pass  # Missing or malformed evidence must leave the jump unresolved.
        return self.series[url]

    def rates(self, key, spec, prices, dates):
        feed, symbol, url = RATES[key]
        if (spec.get("feed"), spec.get("symbol"), spec.get("unit")) != (feed, symbol, "bp"):
            return False
        rows = self._get(url, _iorb if key == "IORB" else _corra, "rates")
        if not all(d in rows and d in prices and all(map(isfinite, rows[d])) for d in dates):
            return False
        prev, day = dates
        move = prices[day] - prices[prev]
        changes = [b-a for a, b in zip(rows[prev], rows[day])]
        if key == "IORB":
            return (all(rows[d][0] <= prices[d] <= rows[d][1] for d in dates)
                    and all(abs(move - delta) < 1e-8 for delta in changes[:2])
                    and _matched(move, changes[2], 2))
        return (all(abs(prices[d] - rows[d][0]) < 1e-8 for d in dates)
                and all(_matched(move, delta, 2) for delta in changes[1:]))

    def h10(self, key):
        """Fed noon fixes, strictly as context for native NY rows."""
        if not self.remote:
            return {}
        if key not in self.series:
            from hybrid import fx_sources
            from .accuracy_sample import _fred
            codes = fx_sources.H10 | fx_sources.H10_EXTRA
            legs = {}
            for ccy in sorted({key[:3], key[3:]} - {"USD"}):
                symbol = ccy + "USD" if ccy + "USD" in codes else "USD" + ccy
                if symbol not in codes:
                    return {}
                code = codes[symbol]
                legs[symbol] = self._get(fx_sources.FRED + "id=" + code,
                                         lambda raw: _fred(raw, code, 1), "fx")
                if not legs[symbol]:
                    return {}
            if key in legs:
                self.series[key] = legs[key]
            elif len(legs) == 2:
                self.series[key] = fx_sources.cross(key, legs)[0]
        return self.series.get(key, {})


def matched_ny(book, key, feed, dates, unsafe):
    """Use two direct, opposite-venue observed NY legs, never a synthetic input."""
    from .accuracy_fx import _allowance, _positive
    other = {"nyhour": "duka", "duka": "nyhour"}[feed]
    left, right = key[:3], key[3:]
    bridge = "USD" if "USD" not in (left, right) else ("EUR" if "EUR" not in (left, right) else "JPY")
    limit = min(10, _allowance(key)[0])

    def clean(symbol):
        failures = book.breaches.get(symbol, {})
        return not any(d in unsafe(symbol) or d in failures.get("fx_triangle_close", {}) for d in dates)

    def levels(symbol, source):
        closes = book.fx_evidence.get(symbol, {}).get(source, {}).get("c", {})
        return [closes.get(day) for day in dates]

    own = levels(key, feed)
    if not clean(key) or not all(map(_positive, own)) or own != [book.col(key).get(d) for d in dates]:
        return False
    cross = [1., 1.]
    for a, b in ((left, bridge), (bridge, right)):
        symbol = next((s for s in (a+b, b+a)
                       if book.specs.get(s, {}).get("feed") in {"nyhour", "duka"}), None)
        if not symbol or not clean(symbol):
            return False
        leg = levels(symbol, other)
        if not all(map(_positive, leg)) or leg[0] == leg[1]:
            return False
        cross = [x * (y if symbol == a+b else 1/y) for x, y in zip(cross, leg)]
    moves = [10000 * (v[1]/v[0]-1) for v in (own, cross)]
    return (all(abs(10000 * (a/b-1)) <= limit for a, b in zip(own, cross))
            and _matched(*moves, 2 * limit))
