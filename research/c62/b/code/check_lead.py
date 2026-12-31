"""Independent vector checks for lag events and logistic model outputs. Run after lead.py."""
from lead import PACK, OUT, states, np, pd, THROUGH, LATER, F, expit
from data_A import G10

s = pd.read_pickle(PACK / 'work/state.pkl')
b = states.read()
events = pd.read_csv(OUT/'lag_events.csv.gz', parse_dates=['date', 'entry_date', 'end_date'])
feat = pd.read_csv(OUT/'feature_events.csv.gz', parse_dates=['date'])
fit = pd.read_csv(OUT/'features.csv')
coef = pd.read_csv(OUT/'coefficients.csv')
report = []


def check(label, a, b):
    ok = np.isclose(a, b, rtol=1e-9, atol=1e-10, equal_nan=True)
    report.append(dict(check=label, tests=ok.size, failures=(~ok).sum()))
    assert ok.all(), (label, report[-1])


def event_index(df):
    return pd.MultiIndex.from_arrays([df.market, df.date])


source = pd.MultiIndex.from_arrays([s.market, s.index])
assert source.is_unique
ix = source.get_indexer(event_index(events))
assert (ix >= 0).all()
h = events.h.to_numpy()
sg = events.turn.to_numpy()
check('turn', sg, s.turn_mom.to_numpy()[ix])
check('segment', s.segment.to_numpy()[ix], s.segment.to_numpy()[ix+h])
assert (s.index[ix+1] == events.entry_date).all() and (s.index[ix+h] == events.end_date).all()
assert ((events.date.dt.year < 2019) == (events.end_date.dt.year < 2019)).all()
c = b.close.to_numpy() * np.where(b['class'] == 'yields', 100, 1)
check('final_U', events.final_U, sg * (c[ix+h]-c[ix+1]) / s.unit.to_numpy()[ix])
for (frame, length), jj in events.groupby(['frame', 'h']).indices.items():
    at = ix[jj]
    full = (s[frame + '_trend'] * s.turn_mom < 0) & (s.unit > 0)
    full &= (s.segment == s.segment.shift(-length))
    years = s.index.to_series().dt.year
    full &= ((years < 2019) == (years.shift(-length) < 2019))
    check(f'{frame}_{length}_eligible_positions', np.sort(at), np.flatnonzero(full))
    for target in ['mom', 'trend']:
        for clock in (['sign', 'running_same_dates'] if frame == 'W_last' else ['sign']):
            source_frame = frame if clock == 'sign' else 'W_now'
            path = np.sign(s[source_frame + '_' + target].to_numpy())
            forward = path[at[:, None] + np.arange(length+1)]
            ok = forward == sg[jj, None]
            pos = ok.argmax(axis=1)
            lag = np.where(ok.any(axis=1), pos, np.nan)
            patch = f'{clock}_{target}_'
            test = f'{frame}_{length}_{patch}'
            check(test+'lag', lag, events[patch+'sessions'].to_numpy()[jj])
            move = (c[at + np.maximum(1, pos)] - c[at+1]) * sg[jj] / s.unit.to_numpy()[at]
            check(test+'move', np.where(np.isfinite(lag), move, np.nan), events[patch+'move_U'].to_numpy()[jj])

ix = source.get_indexer(event_index(feat))
assert (ix >= 0).all()
check('log_age', feat.log_age, np.log1p(s.W_last_mom_age.to_numpy()[ix]))
check('fading', feat.fading, abs(s.W_last_mom.to_numpy()[ix]) == 1)
check('vol_high', feat.vol_high, s.vol_high.to_numpy()[ix])
check('signed_vote', feat.signed_vote, s.D_vote.to_numpy()[ix] * feat.turn)
wm = np.sign(s.W_last_mom.to_numpy())
check('follow_20', feat.hit,
      (wm[ix[:, None] + np.arange(1,21)] == feat.turn.to_numpy()[:,None]).any(axis=1))

# Verify peer breadth by collecting names from prior dates, never same-day turns.
eligible = ~s['class'].isin(['energy', 'yields']) & s.market.ne('COPPER')
class_names = s.loc[eligible].groupby('class').market.agg(set).to_dict()
prior = {}
for row in s.loc[eligible & s.turn_mom.ne(0)].reset_index()[['date', 'market']].itertuples(index=False):
    prior.setdefault(row.date, set()).add(row.market)
pool = {}
for day in feat.date.unique():
    day = pd.Timestamp(day)
    earlier = pd.date_range(day.to_period('W-FRI').start_time, day-pd.Timedelta(days=1))
    pool[day] = set().union(*(prior.get(d, set()) for d in earlier))
values = []
for day, cls, name in zip(feat.date, feat['class'], feat.market):
    peers = class_names.get(cls, set()) - {name}
    values.append(len(pool[day] & peers) / len(peers) if peers else 0.)
check('peers_strictly_earlier', feat.peers, values)

# Recompute the dollar series directly from clocks and prices. Map each turn to
# later dates up to the same Friday, omitting its own date.
fx = b.loc[b.market.isin(G10)]
ny = fx.close.where(fx.clock.str.startswith('17:00')).groupby([fx.index, fx.market]).last().unstack()
chg = np.log(ny[G10]).diff()
chg.loc[:, [m for m in G10 if m.endswith('USD')]] *= -1
idx = chg[chg.count(axis=1) >= 6].mean(axis=1).cumsum()
usd = pd.Series(states.desk(pd.DataFrame(dict(high=idx, low=idx, close=idx)), .5), index=idx.index, dtype=float)
usd.iloc[:34] = np.nan
flagged = set()
for d in idx.index[states.turn(usd) != 0]:
    flagged.update(pd.date_range(d + pd.Timedelta(days=1), d.to_period('W-FRI').end_time))
check('dollar_strictly_earlier', feat.dollar_turn, feat.date.isin(flagged))

# Independently locate the most recent completed week with publication by t.
rank = np.full(len(feat), np.nan)
for seg, e in feat.groupby('segment').indices.items():
    m = s.segment == seg
    weekly = b.loc[m, 'close'].groupby(s.index[m].to_period('W-FRI')).last()
    units = s.loc[m, 'unit'].groupby(s.index[m].to_period('W-FRI')).last()
    stretch = (weekly-weekly.rolling(20).mean())/units
    loc = weekly.index.end_time.normalize().searchsorted(feat.date.to_numpy()[e], side='right')-1
    samples = stretch.to_numpy()[loc[:, None] - np.arange(52)]
    assert np.isfinite(samples).all()
    lt = (samples < samples[:, [0]]).sum(axis=1)
    eq = (samples == samples[:, [0]]).sum(axis=1)
    rank[e] = (lt + (eq+1)/2 - 26.5)/51
check('weekly_stretch', feat.stretch, rank*feat.turn)

train = feat.period == THROUGH
wt = feat.event_weight.to_numpy()
check('unit_week_mass', feat.groupby(['period', 'week']).event_weight.sum(), 1)
base = feat.loc[train].groupby('week').hit.mean().mean()
check('prior_base_rate', feat.p_base, base)
for model, terms in coef.groupby('model'):
    z = np.ones((len(feat), len(terms)))
    for j, t in enumerate(terms.itertuples(index=False)):
        if t.term != 'intercept':
            z[:, j] = (feat[t.term].to_numpy() - t.train_mean) / t.train_sd
    p = expit(z @ terms.coefficient.to_numpy())
    check(model+'_prediction', p, feat['p_' + model])
    gradient = z[train].T @ ((p[train]-feat.hit.to_numpy()[train])*wt[train])
    gradient[1:] += terms.coefficient.to_numpy()[1:]
    check(model+'_training_score_near_zero', np.round(gradient, 6), 0)
best = fit[(fit.period == THROUGH) & (fit.model.isin(F))].sort_values('brier').model.iat[0]
check('best_selected_from_train', feat.p_best_single, feat['p_' + best])
for r in fit.itertuples(index=False):
    d = feat[feat.period == r.period]
    score = d['p_' + r.model]
    err = ((score - d.hit)**2).groupby(d.week).mean().mean()
    check(f'{r.model}_{r.period}_brier', err, r.brier)

pd.DataFrame(report).to_csv(OUT/'lead_checks.csv', index=False)
print(pd.DataFrame(report)[['tests','failures']].sum())
