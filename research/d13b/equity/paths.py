"""Paths in event time. No simultaneity claim for local closes across time zones."""
import numpy as np
import pandas as pd

from panel import export


def ranges(z):
    """Entry-day prices scale high-low ranges in each market."""
    price = z.close.iloc[20]
    daily = z.iloc[1:21]
    hl = (daily.high - daily.low) / price * 100
    out = z.iloc[21:]
    high = 100 * (out.high / price - 1)
    low = 100 * (out.low / price - 1)
    close = 100 * (z.close / price - 1)
    return hl.to_numpy(), low.to_numpy(), high.to_numpy(), close.to_numpy()


def episode(prices, members, span):
    histories, rows = [], []
    assert len(members) and members.year.nunique() == 1
    label = dict(test=members.test.iloc[0], year=int(members.year.iloc[0]))
    for member in members.itertuples():
        x = prices[member.asset]
        i = x.index.get_loc(member.last_dec)
        z = x.iloc[i-20:i+21]
        assert len(z) == 41 and z.index[-1] == member.end20
        # A positive move is favourable for the reversal condition.
        sign = 1 if member.side == 'worst' else -1
        hl, low, high, close = ranges(z)
        signed = sign * close
        adr = np.mean(hl)
        point = z.close.iloc[20] / 100
        mae, mfe = min(signed[20:]), max(signed[20:])
        lo = np.min(low) if sign > 0 else -np.max(high)
        hi = np.max(high) if sign > 0 else -np.min(low)
        rows.append(dict(**label, asset=member.asset, side=member.side, start=member.start,
                         formation_pct=member.formation, last_dec=member.last_dec, end20=member.end20,
                         ret20=member.ret20, close_adverse_pct=mae, close_favourable_pct=mfe,
                         range20_pct=adr, close_adverse_x=mae/adr, close_favourable_x=mfe/adr,
                         range20_points=point*adr, close_adverse_points=point*mae, close_favourable_points=point*mfe,
                         intraday_adverse_points=point*np.minimum(lo,0),
                         intraday_favourable_points=point*np.maximum(hi,0),
                         intraday_adverse_pct=np.minimum(lo,0), intraday_favourable_pct=np.maximum(hi,0),
                         intraday_adverse_x=np.minimum(lo,0)/adr, intraday_favourable_x=np.maximum(hi,0)/adr))
        histories.append((sign, hl, signed, z.index))
    # Equal weight on each side. An H-L envelope is a scale, not an attainable
    # synthetic range. Also export the prior 20 absolute close changes of the
    # true spread, a distinct fallback when any H-L or currency leg is missing.
    k = len(members)//2
    assert (members.side == 'best').sum() == (members.side == 'worst').sum() == k
    v = np.sum([p for _, _, p, _ in histories], axis=0)/k
    envelope = np.sum([h for _, h, _, _ in histories], axis=0)/k
    assert np.isclose(v[-1], -span, atol=1e-6)
    path = v[20:]
    mae, mfe = path.min(), path.max()
    adr = np.mean(envelope)
    cc = np.mean(np.abs(np.diff(v[:21])))
    adverse, favourable = int(path.argmin()), int(path.argmax())
    extremes = dict(**label, adverse_pp=mae, adverse_session=adverse, favourable_pp=mfe,
                    favourable_session=favourable, range20_pp=adr, adverse_x=mae/adr,
                    favourable_x=mfe/adr, abs_close20_pp=cc, adverse_close_x=mae/cc,
                    favourable_close_x=mfe/cc, spread20_pp=-path[-1])
    trajectory = []
    for n, move in enumerate(path):
        dates = [t[20+n] for _,_,_,t in histories]
        trajectory.append(dict(**label, session=n, first_date=min(dates), last_date=max(dates),
                               winners_less_losers_pp=-move))
    return extremes, trajectory, rows


def run(universes, events):
    extremes, paths, legs = [], [], []
    for label, (tape, names) in universes.items():
        # Keep controls too. The Fed-broad check reuses D13 local prices.
        valid = events.loc[(events.test==label) & events.spread.notna()]
        for row in valid.itertuples():
            members = names.loc[(names.year==row.year) & names.side.isin(['best','worst'])].copy()
            members['test'] = label
            risk, line, detail = episode(tape, members, row.spread)
            extremes.append(dict(**risk, condition_gap=row.condition_gap))
            paths.extend(line)
            legs.extend(detail)
    export(pd.DataFrame(extremes), 'excursions')
    export(pd.DataFrame(paths), 'paths')
    export(pd.DataFrame(legs), 'leg_excursions')
