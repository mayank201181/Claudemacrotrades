"""Same-bank historical neighbours under public pre-close information and explicit scenarios."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from fx import AS_OF, WINDOWS
from metrics import BLOCKS

SCENARIOS = {'unknown': None, 'negative': -1., 'zero': 0., 'positive': 1.}
KEYS = ['id', 'date', 'fx_pre_date', 'fx_0_date', 'fx_1_date', 'fx_5_date', 'fx_mark', 'action',
        'delivered_bp', 'priced_bp', 'price_method', 'surprise_bp', 'surprise_sign',
        'fx_5d_pct', 'fx_21d_pct', 'fx_63d_pct', 'z_5d', 'tff_pctile', 'repricing_bp',
        'fx_0_pct', 'fx_1_pct', 'fx_5_pct']


def ranked(historical, target, sign):
    """No outcome value enters distance. Require every leg to have finished by the cutoff."""
    groups = dict(BLOCKS)
    if sign is not None:
        groups['scenario'] = ('surprise_sign',)
    x = historical.loc[historical.bank == target.bank]
    x = x.loc[(x.date < target.date) & x.release_utc.lt(AS_OF)].copy()
    use = x[[f'fx_{h}_pct' for h in WINDOWS]].notna().all(axis=1)
    use &= x.fx_5_date.le(target.pre_date)
    if pd.notna(target.priced_bp):
        use &= x.priced_bp.notna()
    if sign is not None:
        use &= x.surprise_sign.notna()
    group_loss = {}
    n_present = pd.Series(0, index=x.index)
    fields = pd.Series(0, index=x.index)
    total = 0
    for name, keys in groups.items():
        parts = {}
        for key in keys:
            if target.bank == 'Fed' and key == 'dxy_5d_pct':
                continue
            at = sign if key == 'surprise_sign' else target[key]
            sd = x[key].std()
            if pd.notna(at) and np.isfinite(sd) and sd > 1e-10:
                # The historical means cancel in the difference of standardized observations.
                parts[key] = ((x[key] - at) / sd)**2
        if not parts:
            continue
        loss = pd.DataFrame(parts)
        if name not in ('pricing', 'scenario'):
            n_present += loss.notna().any(axis=1).astype(int)
        fields += loss.count(axis=1)
        total += len(parts)
        group_loss[name] = loss.fillna(1.).mean(axis=1)
    distances = pd.DataFrame(group_loss)
    x['distance'] = distances.mean(axis=1).pow(.5)
    x['matched_fields'] = fields
    x['active_fields'] = total
    x['state_blocks'] = n_present
    for name, value in group_loss.items():
        x['dist_' + name] = value.pow(.5)
    keep = use & n_present.ge(3)
    result = x[keep].sort_values(['distance', 'date', 'id'], ascending=[True, False, True]).head(10)
    return result[['distance', 'matched_fields', 'active_fields', 'state_blocks',
                   *['dist_' + name for name in group_loss], *KEYS]]


def readouts(decisions, pending):
    tables, today = [], []
    for _, r in pending.iterrows():
        caveats = ['Last pre-decision 17:00 NY close to one observed session after the first strictly later close. Hit = home FX down.',
                   'Same-bank descriptive sample. Surprise unknown. Conditional signs are scenarios only.']
        if r.bank == 'Fed':
            caveats.append('Daily DXY proxy for USD.')
        if r.bank == 'BoJ':
            caveats.append('Release time unfixed. Japan CPI shares the day-0 window.')
        if r.date > '2026-12-17':
            caveats.append('Provisional 16 Dec snapshot. Refresh at the actual pre-decision close.')
        if pd.isna(r.priced_bp):
            caveats.append('No isolated meeting price. Distance omits that block.')
        if pd.isna(r.repricing_bp):
            caveats.append('No comparable weekly repricing.')
        if pd.isna(r.y2_5_bp) or pd.isna(r.y2_21_bp):
            caveats.append('Incomplete two-year yield history at this close.')
        for key, desc in [('price_date', 'Pricing'), ('y2_date', 'Yield')]:
            if pd.notna(r[key]) and r[key] < r.pre_date:
                lag = (pd.Timestamp(r.pre_date) - pd.Timestamp(r[key])).days
                unit = 'day' if lag == 1 else 'days'
                caveats.append(f'{desc} stale by {lag} calendar {unit}.')
        if pd.notna(r.get('price_note')):
            caveats.append('Pricing limitations include ' + r.price_note.replace(' | ', ', ') + '.')
        if r.date == '2026-12-17':
            caveats.append('BoE and ECB in the same day-0 window. BoJ falls inside +1.')
        plain = None
        for scenario, sign in SCENARIOS.items():
            matches = ranked(decisions, r, sign)
            if len(matches) != 10:
                raise ValueError(f'Too few comparable events: {r.id} {scenario}')
            if sign is None:
                plain = matches
            frame = matches.rename(columns={'date': 'past_date', 'id': 'past_id'}).copy()
            frame.insert(0, 'rank', range(1, len(frame) + 1))
            frame.insert(0, 'scenario', scenario)
            frame.insert(0, 'date', r.date)
            frame.insert(0, 'event', r.bank)
            frame['pre_date'] = r.pre_date
            frame['target_priced_bp'] = r.priced_bp
            for h in WINDOWS:
                frame[f'down_{h}_of_10'] = matches[f'fx_{h}_pct'].lt(0).sum()
            tables.append(frame)
        assert plain is not None
        counts = plain.action.fillna('non-rate decision').value_counts()
        mix = [f"{n} {act}{'s' if n != 1 else ''}" for act, n in counts.items()]
        caveats.append('The unconditional ten include ' + ', '.join(mix) + '.')
        if not decisions.loc[decisions.bank.eq(r.bank), 'surprise_sign'].eq(0).any():
            caveats.append('No exact zero surprises in this bank’s history. The zero scenario preserves the baseline ranks.')
        if pd.notna(r.priced_bp):
            lo, hi = plain.priced_bp.min(), plain.priced_bp.max()
            if r.priced_bp < lo or r.priced_bp > hi:
                caveats.append(f'Target pricing is outside their [{lo:+.1f}, {hi:+.1f}] bp range.')
        if plain.matched_fields.lt(plain.active_fields).any():
            caveats.append('Some neighbours lack target fields. See matched_fields in nearest.csv.')
        # Only information known by the snapshot's last completed close belongs in pre_state.
        fields = r.drop(labels=['event', 'date', 'kind', 'id', 'action', 'roll_tie'], errors='ignore')
        assert not any(c.startswith(('surprise', 'd03_', 'c03_', 'delivered', 'fx_0_', 'fx_1_', 'fx_5_'))
                       for c in fields.index)
        state = json.loads(fields.to_json(double_precision=12))
        today.append(dict(event=r.bank, date=r.date, pre_state=state,
                          nearest_hit_rate=float(plain.fx_1_pct.lt(0).mean()), n=len(plain),
                          caveat=' '.join(caveats), as_of=AS_OF))
    return pd.concat(tables, ignore_index=True), today
