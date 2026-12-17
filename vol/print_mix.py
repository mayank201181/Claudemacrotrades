"""Bounded, derived-only DTCC diagnostics. Keep the private print tape out of public JSON."""
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache
from statistics import median

from . import dtcc
from .engine import MAX_IV_DAYS, num

WEEK = timedelta(days=7)


def weekdays_back(day, n):
    while n:
        if day.weekday() < 5:
            yield day.isoformat()
            n -= 1
        day -= timedelta(days=1)


def summary(row, dates, mad):
    return dict(date=row['date'], n=int(row['n']), dte=float(row['dte_median']),
                expiry_min=row['expiry_min'], expiry_max=row['expiry_max'], dates=sorted(set(dates)),
                forward_share=num(int(row['n_forward']) / int(row['n'])), mad=num(mad))


def comparable(now, prior):
    """Weighted median change in annual IV points, seven calendar days apart.

    Match the same underlying, DTE, NDO status, forward treatment, side and
    5-point absolute unadjusted forward-delta band. No pooled or legacy days.
    Each stratum gets weight equal to the smaller of its two print counts.
    """
    groups = defaultdict(lambda: ([], []))
    for i, prints in enumerate((now, prior)):
        for trade in prints:
            if len(trade) != 5 or not .35 <= abs(trade[4]) <= .65:
                return None, None
            iv, days, ndo, forward, delta = trade
            # Keep the original ATM cut. Stabilise only the five-point
            # strata against inversion noise at e.g. exactly 50 delta.
            band = min(12, int(round(abs(delta), 6)*20))
            key = days, ndo, forward, delta > 0, band
            groups[key][i].append(iv)
    changes = []
    for a, b in groups.values():
        if a and b:
            changes.extend([median(a) - median(b)] * min(len(a), len(b)))
    return len(changes), num(median(changes)) if len(changes) >= 3 else None


class PrintMix:
    def __init__(self, private, fx, as_of, known_on, routes):
        self.root = private / 'dtcc'
        self.routes = routes
        self.partial = set(dtcc.read_state(self.root / 'state.json').get('partial', []))
        self.day = lru_cache(maxsize=24)(self._day)
        # Same publication clock as the IV book. Compare the same report for all tenors.
        end = min(date.fromisoformat(as_of), date.fromisoformat(known_on)-timedelta(days=1))
        self.due = next(weekdays_back(end, 1))
        self.report = next((d for d in weekdays_back(end, 6)
                            if (end-date.fromisoformat(d)).days <= MAX_IV_DAYS and
                            d not in self.partial and self.day(d)[0] is not None), None)
        self.prior = (date.fromisoformat(self.report)-WEEK).isoformat() if self.report else None
        self.quotes = {(r['symbol'], int(r['tenor']), r['date']): r for r in fx
                       if r['date'] <= self.due and r['available_date'] <= known_on}

    def _day(self, stamp):
        if stamp:
            path = self.root / 'days' / (stamp+'.json.gz')
            if path.is_file():
                doc = dtcc.read_json(path)
                if doc['version'] == dtcc.VERSION and doc['date'] == stamp and doc['raw'] > 0:
                    return doc['atm'], doc.get('spot_gaps')
        return None, None

    def _trades(self, symbol, tenor, stamp):
        tape, gaps = self.day(stamp)
        if tape is None:
            return [], False
        verified = stamp not in self.partial and gaps is not None and f'{symbol}/{tenor}' not in gaps
        return [v for v in tape.get(symbol, []) if dtcc.BY_DTE[v[1]] == tenor], verified

    def _sample(self, symbol, tenor, stamp, info=None, mark=None):
        row = self.quotes.get((symbol, tenor, stamp))
        if not row:
            return None
        # Replay the exact NDO fallback with its actual contributing days. A
        # corrected, missing or differently pooled receipt must not decorate a mark.
        key = symbol, tenor
        history = {d: {key: self._trades(symbol, tenor, d)[0]}
                   for d in weekdays_back(date.fromisoformat(stamp), int(row['pool_sessions']))}
        if not history.get(stamp, {}).get(key):
            return None
        samples = {}
        quote = next(dtcc.quote_rows(stamp, history, samples=samples), None)
        if not quote or any(str(quote[k]) != str(row[k]) for k in dtcc.FIELDS):
            return None
        if info is not None and (info.get('provider') != dtcc.SOURCE or
                     any(info.get(k) != quote[k] for k in ('n', 'n_forward', 'n_ndo', 'pool_sessions')) or
                     mark is not None and num(quote['iv']) != num(mark)):
            return None
        mad = median(abs(v[0]-quote['iv']) for _, v in samples[key])
        return summary(quote, (d for d, _ in samples[key]), mad)

    def cell(self, symbol, tenor, info, current, stale):
        if not dtcc.routable(symbol, self.routes):
            return dict(state='unsupported')
        now, known = self._trades(symbol, tenor, self.report)
        prior, verified = self._trades(symbol, tenor, self.prior)
        stamp = info.get('date')
        old = bool(stamp and info['status'] != 'current')
        mix = self._sample(symbol, tenor, stamp, info, current.get('iv'))
        ref = self._sample(symbol, tenor, (date.fromisoformat(stamp)-WEEK).isoformat()) if mix else None
        state = 'unverified'
        if known and not (stamp and (stamp > self.report or stamp == self.report and not mix)):
            if not now:
                state = 'none'
            elif len(now) < 3:
                state = 'pooled' if mix and stamp == self.report else 'thin'
            elif mix and stamp == self.report:
                state = 'observed'
        matched = move = None
        if (state == 'observed' and verified and ref and len(prior) >= 3 and not old and not stale and
                current.get('iv') is not None and current.get('iv_date') == self.report):
            matched, move = comparable(now, prior)
        return dict(state=state, stale=old, n=len(now) if known else None,
                    prior_n=len(prior) if verified else None, sample=mix, reference=ref,
                    matched=matched, move=move)

    def brief(self, universe):
        return dict(due_date=self.due, report_date=self.report, prior_date=self.prior,
                    **coverage_counts(universe))


def coverage_counts(universe):
    fx = [a['dtcc_samples'] for a in universe if 'dtcc_samples' in a]
    cells = [v for tenors in fx for v in tenors.values()]
    return dict(pairs=len(fx), unsupported=sum(all(x['state']=='unsupported' for x in t.values()) for t in fx),
                checked=sum(x.get('n') is not None for x in cells),
                prior_checked=sum(x.get('prior_n') is not None for x in cells),
                observed=sum((x.get('n') or 0) >= 3 for x in cells),
                prior_observed=sum((x.get('prior_n') or 0) >= 3 for x in cells),
                matched=sum(x.get('move') is not None for x in cells),
                unverified=sum(x['state'] == 'unverified' for x in cells))
