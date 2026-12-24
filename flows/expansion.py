"""Point-in-time UCITS observations and separate, optional full-history imports."""
import csv
from datetime import date
import json
import math
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

import pandas as pd

from .sources import ROOT, register, download, parse, Refused, Unavailable
from . import diagnostics as diag
import requests


def catalogue(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate class')
    return rows


def check_first_mufg():
    """Check one inception file only if first publication stopped before collection.

    A failed FX preflight would otherwise make runner access unknowable. The
    regular collector never runs on this path. Never bypass the policy gate.
    """
    try:
        fund = next(f for f in catalogue(ROOT/'mufg.csv') if f['id']=='253266')
        download(fund['url'])
    except Exception:
        # The original FX fault takes precedence. A response, if any, was counted.
        pass


def history(get=download, *, previous=None):
    """A refused Japanese publisher need not veto the first two-origin snapshot.

    Keep an entire publisher together. A Japanese publisher that stops
    answering (for example site maintenance) is left out of the whole history
    and listed as unavailable, so the others still publish. SSGA, bad files,
    changed schemas or a lost origin still fail closed.
    """
    with diag.stage('register'):
        baseline = register()
        optional = catalogue(ROOT/'mufg.csv')
        if len({r['url'] for r in baseline + optional}) != len(baseline) + len(optional):
            raise ValueError('Duplicate source file')
        groups = {}
        for row in baseline:
            groups.setdefault(diag.issuer(row['url']), []).append(row)

    # Probe the optional issuer through its normal single download path before
    # any required publisher can stop collection. Never retry a refused host.
    funds, frames, status = add_optional([], {}, optional, get)
    omitted = {}
    for name, rows in groups.items():
        local = {}
        for row in rows:
            try:
                raw = get(row['url'])
            except (PermissionError, Unavailable, requests.RequestException) as exc:
                code = (exc.code if isinstance(exc, (Refused, Unavailable)) else
                        'source_policy' if isinstance(exc, PermissionError) else 'source_transport')
                if name == 'ssga':
                    raise diag.Fault(code) from None
                omitted[name] = code
                break
            with diag.stage('source_parse'):
                local[row['id']] = parse(raw, row)
        else:
            frames.update(local)
            funds.extend(rows)
    if not any(f['origin']=='Japan' and f['bucket']=='us' and f['hedge']=='no' for f in funds):
        raise diag.Fault(next(iter(omitted.values()), 'source_required'))
    # Preserve the frozen summation order even though requests are grouped by host.
    active = [r for r in baseline + optional if r['id'] in frames]
    # Relay buckets stand in for the refused MUFG classes, in the same position.
    active += [f for f in funds if f.get('relay')]
    return active, frames, status, sorted(omitted)


def add_optional(funds, frames, optional, get):
    from . import mufg
    refused = False
    failed = 0
    for f in optional:
        if f['id'] in frames:
            raise ValueError('Duplicate identifier')
        if refused:
            failed += 1
            continue
        try:
            frame = mufg.parse(get(f['url']), f)
            if frame.empty:
                raise ValueError('Empty')
            frames[f['id']] = frame
            funds.append(f)
        except requests.RequestException:
            # No HTTP response is not evidence of a refusal.
            failed = len(optional) - sum(f['id'] in frames for f in optional)
            break
        except PermissionError:
            refused = True
            failed += 1
        except Exception:
            # Never echo a provider response, class, or valuation to a log.
            failed += 1
    relayed = None
    direct = [f for f in optional if f['id'] in frames]
    if refused and not direct:
        relayed = relay()
    elif optional and len(direct) == len(optional):
        # MUFG answers some runners. Use the same buckets either way: class by class,
        # a redeemed fund has no value after its last report and empties every later total.
        relayed = bucketed(direct, frames) or relay()
    if relayed:
        for f in direct:
            del frames[f['id']]
        funds[:] = [f for f in funds if f not in direct]
        for fund, frame in relayed:
            frames[fund['id']] = frame
            funds.append(fund)
        return funds, frames, {'registered':len(optional),'failed':0,'refused':False}
    return funds, frames, {'registered':len(optional),'failed':failed,'refused':refused}


def bucketed(funds, frames):
    """Directly downloaded MUFG classes in the relay's form. None if they cannot be bucketed."""
    from . import mufg_relay
    try:
        doc = mufg_relay.bundle(funds, {f['id']: frames[f['id']] for f in funds})
    except Exception:
        # Never echo a provider value or class to a log.
        return None
    return relay(lambda _: json.dumps(doc, allow_nan=False))


RELAY = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/flows-mufg/mufg.json'
RELAY_BUCKETS = {'us': ('us', 'no'), 'hedged': ('us', 'yes'), 'global': ('global', 'no')}


def relay(get=None):
    """MUFG bucket totals written by the cloud relay (flows/mufg_relay.py).

    Missing or malformed relay keeps MUFG refused, as before. Validation is strict.
    """
    try:
        if get is None:
            r = requests.get(RELAY, timeout=30, allow_redirects=False)
            if r.status_code != 200:
                return None
            raw = r.content
        else:
            raw = get(RELAY)
        doc = json.loads(raw)
        if doc.get('version') != 1 or set(doc['buckets']) != set(RELAY_BUCKETS):
            return None
        out = []
        for key, (bucket, hedge) in RELAY_BUCKETS.items():
            b = doc['buckets'][key]
            rows = b['rows']
            if not (type(b['classes']) is int and 0 < b['classes'] <= 100 and len(rows) > 250):
                return None
            q = pd.DataFrame(rows, columns=['date', 'flow', 'assets'])
            q.index = pd.to_datetime(q.pop('date'), format='%Y-%m-%d')
            q = q.astype(float)
            # Freshness comes from the frame's last row: never let null padding count as a report.
            q = q.loc[:q.flow.last_valid_index()]
            if (not q.index.is_unique or not q.index.is_monotonic_increasing
                    or (q.index.weekday > 4).any() or (q.assets.dropna() < 0).any()
                    or not q.flow.dropna().map(math.isfinite).all()):
                return None
            fund = dict(id='mufg_relay_' + key, origin='Japan', name='MUFG AM ' + key,
                        issuer='mufg', currency='JPY', hedge=hedge, bucket=bucket,
                        url=RELAY, members=b['classes'], relay=True)
            out.append((fund, q))
        return out
    except Exception:
        return None


def append(book, fund, row, today):
    """Save a dated observation once. A revised prior observation needs review."""
    key = fund['id']
    if not re.fullmatch(r'[A-Z]{2}[A-Z0-9]{9}[0-9]',key) or len(row)!=1:
        raise ValueError('Single verified class required')
    stamp = row.index[0]
    if stamp.tz is not None or stamp!=stamp.normalize() or stamp.weekday()>4 or stamp.date()>today:
        raise ValueError('Bad valuation date')
    item = dict(date=stamp.date().isoformat(),currency=fund['currency'],
                nav=float(row.nav.iloc[0]),shares=float(row.shares.iloc[0]))
    if any(not math.isfinite(item[k]) or not 0 < item[k] < 2**53 for k in ['nav','shares']):
        raise ValueError('Invalid class values')
    rows = book.get(key,[])
    if rows and (rows[-1]['currency']!=item['currency'] or rows[-1]['date']>item['date']):
        raise ValueError('Snapshot regression')
    if rows and rows[-1]['date']==item['date']:
        if rows[-1]!=item:
            raise ValueError('Revised observation')
        return False
    book.setdefault(key,[]).append(item)
    return True


def observe(funds, frames, rows, book, capture, today, get=download):
    """Reuse pilot histories, keep licensed daily-only additions separate until day two."""
    from . import ucits
    stats = {}
    blocked = set()
    for f in rows:
        key = f['id']
        if not ucits.eligible(f):
            continue
        pilot = key in frames
        host = urlsplit(f['url']).netloc
        if capture and host not in blocked:
            try:
                frame = frames[key].tail(1) if pilot else ucits.parse(get(f['url']),f)
                append(book,f,frame,today)
            except PermissionError:
                blocked.add(host)
            except (ValueError,KeyError,TypeError,RuntimeError,OSError,IndexError):
                # Retain the previous observed date. It will age as usual.
                pass
        history = book.get(key,[])
        if history:
            stats[key] = {'start':history[0]['date'],'last':history[-1]['date'],
                          'active':len(history)>1}
        if pilot or len(history)<2:
            continue
        frame = pd.DataFrame(history)
        if not frame.currency.eq(f['currency']).all():
            raise ValueError('Unverified currency')
        frame.index = pd.to_datetime(frame.pop('date'),format='%Y-%m-%d')
        if not frame.index.is_monotonic_increasing or not frame.index.is_unique:
            raise ValueError('Date order')
        frame = frame[['nav','shares']].astype(float)
        frame['assets'] = frame.nav * frame.shares
        frames[key] = frame
        funds.append(dict(f,prospective=True))
    return stats


def private_capture(funds, frames, now, previous):
    state_path = os.getenv('A68_PRIVATE_STATE')
    booked = {}
    if state_path:
        path = Path(state_path)
        state = json.loads(path.read_bytes())
        if state['version'] != 1:
            raise ValueError('Private format')
        capture = os.getenv('A68_CAPTURE')=='1'
        booked = observe(funds, frames, catalogue(ROOT/'prospective.csv'),
                         state['funds'], capture, now.date())
        if capture:
            # The workflow supplies a pre-created 0600 file outside the checkout.
            path.write_text(json.dumps(state, allow_nan=False, separators=(',',':')))
    prev = (previous or {}).get('coverage',{}).get('prospective',{})
    for key, old in prev.items():
        if (key not in booked or booked[key]['start']!=old['start'] or
                booked[key]['last'] < old['last'] or (old['active'] and not booked[key]['active'])):
            raise ValueError('Prospective history lost')
    return booked, bool(state_path)


def coverage(funds, frames, rates, stamp, optional=None, booked=None, ready=False):
    """Amounts sum dedicated mandates once, separately from weighted world funds."""
    by_origin = {'Japan':0.,'Europe':0.}
    hedged = 0.
    n = 0
    for f in funds:
        if f['bucket']!='us':
            continue
        prior = frames[f['id']].loc[:stamp]
        if prior.empty or (f.get('prospective') and len(prior)<2):
            continue
        d = prior.index[-1]
        local = float(prior.assets.iloc[-1])
        spot = 1. if f['currency']=='USD' else float(rates[f['currency']].get(d,float('nan')))
        if not (math.isfinite(spot) and spot>0 and math.isfinite(local) and local>=0):
            raise diag.Fault('coverage_fx')
        dollars = local / spot / 1e9
        by_origin[f['origin']] += dollars
        if f['hedge']=='yes':
            hedged += dollars
        n += int(f.get('members', 1))
    total = sum(by_origin.values())
    amounts = dict(**by_origin, total=total, hedged=hedged, unhedged=total-hedged,
                   pct=total/16.)
    return dict(as_of=stamp.date().isoformat(), classes=n, **{k:round(v,9) for k,v in amounts.items()},
                prospective=booked or {}, private_ready=ready,
                mufg=optional or {'registered':0,'failed':0,'refused':False})
