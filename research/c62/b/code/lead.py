"""Secondary follow-through and fixed logistic model. Run in pack/ after the state cache.

Lag is measured from the signal. Confirmation can be earlier than an entry.
All unconditional and conditional estimates assign equal weight to active signal
weeks within their own sample. No cross-market observation dated t enters t's
features. Read local state.pkl only after rebuilding from the fixed panel.
"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.special import expit

PACK = Path.cwd()
OUT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACK / 'a_out/code'))
import states
from data_A import dollar, dollar_residual, costs, PERIODS
from calendar_shifts import NW, BASE
from stats_A import hac

F = ['log_age', 'stretch', 'fading', 'signed_vote', 'vol_high', 'peers', 'dollar_turn']
HS = (20, 40, 60)
THROUGH, LATER = PERIODS[1:]
GZIP = dict(method='gzip', compresslevel=3, mtime=0)


def save(table, name, detail=False):
    table.to_csv(OUT / (name + ('.csv.gz' if detail else '.csv')), index=False,
                 float_format='%.12g', compression=GZIP if detail else None)
    print(name, len(table), flush=True)


def weekly_weights(w):
    return 1. / np.bincount(w, minlength=NW)[w]


def mean_score(x, w, weight=None):
    """Mean, week contributions to its linearization, and number of active weeks."""
    if weight is None:
        weight = weekly_weights(w)
    weight = weight / weight.sum()
    m = np.dot(x, weight)
    score = np.bincount(w, weights=weight * (x - m), minlength=NW)
    n = np.count_nonzero(np.bincount(w, weights=weight, minlength=NW))
    return m, score, n


def quantile(x, weight, q):
    """Inverse of the weighted empirical distribution (left continuous)."""
    j = np.argsort(x, kind='stable')
    cum = np.cumsum(weight[j])
    return x[j[np.searchsorted(cum, np.asarray(q) * cum[-1])]]


def earlier_week_sum(counts):
    """Strictly earlier observations in the current W-FRI week."""
    return counts.groupby(counts.index.to_period('W-FRI')).cumsum() - counts


def cross_features(s, factor_returns):
    # Fixed classes from the panel roster. Exclude slow publications as peers.
    eligible = ~s['class'].isin(['energy', 'yields']) & s.market.ne('COPPER')
    roster = s.loc[eligible].groupby('class').market.nunique()
    names = s.market
    all_turns = s.turn_mom.ne(0).astype(int)
    own = s.assign(hit=all_turns).pivot(columns='market', values='hit').sort_index().fillna(0)
    own = earlier_week_sum(own).gt(0).astype(int)
    member = s[['market', 'class']].loc[eligible].drop_duplicates().set_index('market')['class']
    group_counts = own[member.index].T.groupby(member).sum().T
    loc = own.index.get_indexer(s.index)
    prior = own.to_numpy()[loc, own.columns.get_indexer(names)] * eligible.to_numpy()
    total = np.zeros(len(s))
    for cls in roster.index:
        m = s['class'].eq(cls).to_numpy()
        total[m] = group_counts[cls].to_numpy()[loc[m]]
    denom = s['class'].map(roster).fillna(0).to_numpy() - eligible.to_numpy().astype(int)
    peers = np.divide(total - prior, denom, out=np.zeros(len(s)), where=denom > 0)
    assert np.logical_and(peers >= 0, peers <= 1).all()

    # A missing factor mark cannot trigger a turn. Cumulation skips invalid dates.
    idx = factor_returns.mean(axis=1).where(factor_returns.count(axis=1) >= 6).dropna().cumsum()
    d = pd.DataFrame(dict(high=idx, low=idx, close=idx))
    mom = pd.Series(states.desk(d, .5), index=idx.index, dtype=float)
    mom.iloc[:34] = np.nan
    accepted = pd.Series(states.turn(mom) != 0, index=idx.index).astype(int)
    tape = accepted.reindex(own.index, fill_value=0)
    usd = earlier_week_sum(tape).gt(0).astype(int).to_numpy()[loc]
    return peers, usd


def weekly_inputs(s, b, scale):
    """Build completed-week stretch and strict event tapes from the available history."""
    k = pd.factorize(s.index.to_period('W-FRI'))[0]
    end = np.r_[np.flatnonzero(np.diff(k)), len(s) - 1]
    last = k - (s.index.day_of_week != 4).astype(int)
    w = b.groupby(k).agg(dict(high='max', low='min', close='last'))
    assert len(w) == len(end)
    unit = s.unit.to_numpy()[end]
    stretch = ((w.close - w.close.rolling(20).mean()) * scale /
               np.where(unit > 0, unit, np.nan))
    r = (stretch.rolling(52).rank(method='average') - 26.5) / 51
    rank = np.where(last >= 0, r.to_numpy()[last], np.nan)
    band = .5 if b['class'].iat[0] in states.FX else .25
    weekly = {'mom': pd.Series(np.sign(states.desk(w, band)), dtype=float),
              'trend': np.sign((w.close.rolling(5).mean() -
                                w.close.rolling(35).mean()).round(11))}
    strict = {}
    for field, v in weekly.items():
        v.iloc[:34] = np.nan
        prev = v.replace(0, np.nan).ffill().shift().to_numpy()
        for frame, j in [('W_last', last), ('W_now', k)]:
            cur = np.sign(s[frame + '_' + field].to_numpy())
            valid = (j >= 37) & (prev[j] * cur < 0)
            for n in (1, 2, 3):
                valid &= (v.to_numpy()[j-n] != cur)
            if frame == 'W_last':
                valid &= np.r_[True, np.diff(j) != 0]
                np.testing.assert_array_equal(cur[j >= 0], v.to_numpy()[j[j >= 0]])
            mask = np.zeros(len(s), dtype=np.int8)
            previous = -5
            for i in np.flatnonzero(valid):
                if i - previous >= 5:
                    mask[i] = cur[i]
                    previous = i
            strict[frame, field] = mask
    return rank, strict


def first_lag(tape, index, side):
    """First signed observation at or after index, sentinel where unavailable."""
    z = np.full(len(index), len(tape) + 1)
    for sign in [-1, 1]:
        matches = np.flatnonzero(tape == sign)
        rows = side == sign
        pos = np.searchsorted(matches, index[rows])
        z[rows] = np.r_[matches, len(tape) * 2][pos] - index[rows]
    return z


def segment_table(s, b, factor_returns):
    m, cls = b.market.iat[0], b['class'].iat[0]
    scale = 100 if cls == 'yields' else 1
    c = b.close.to_numpy() * scale
    fee, _ = costs(m, cls, c)
    u = s.unit.to_numpy()
    tr = s.turn_mom.to_numpy()
    dates = s.index.to_numpy(dtype='datetime64[D]')
    years = s.index.year.to_numpy()
    week = ((s.index - pd.Timestamp(BASE)).days // 7).to_numpy()
    rank, strict = weekly_inputs(s, b, scale)
    is_fx = cls in states.FX
    if is_fx:
        factor, beta = (x.to_numpy() for x in dollar_residual(b, m, factor_returns))

    for frame in ['W_last', 'W_now']:
        trend = s[frame + '_trend'].to_numpy()
        mom = s[frame + '_mom'].to_numpy()
        candidates = (tr * trend < 0) & (u > 0)
        for h in HS:
            i = np.flatnonzero(candidates[:-h] & ((years[:-h] < 2019) == (years[h:] < 2019)))
            if not len(i):
                continue
            sign, entry, exit_ = tr[i], i + 1, i + h

            def move(to):
                return sign * (c[to] - c[entry]) / u[i]

            def residual(to):
                if not is_fx:
                    return np.full(len(i), np.nan)
                return move(to) - sign * c[entry] * beta[i] * (factor[to] - factor[entry]) / u[i]

            rec = dict(market=m, **{'class': cls}, segment=s.segment.iat[0], frame=frame, h=h,
                       date=dates[i], week=week[i], period=np.where(years[i] < 2019, THROUGH, LATER),
                       entry_date=dates[entry], end_date=dates[exit_], unit=u[i], turn=sign,
                       weekly_trend=trend[i], weekly_mom=mom[i], cost=fee[i] / u[i],
                       final_U=move(exit_), fx_final_U=residual(exit_))
            # Event clocks. Held-fixed W_last cohort may already have W_now agreement.
            clocks = ['sign', 'strict'] + (['running_same_dates'] if frame == 'W_last' else [])
            for clock in clocks:
                for field in ['mom', 'trend']:
                    screen = 'W_now' if clock == 'running_same_dates' else frame
                    if clock == 'strict':
                        tape = strict[screen, field]
                    else:
                        tape = np.sign(s[screen + '_' + field].to_numpy())
                    lag = first_lag(tape, i, sign)
                    hit = lag <= h
                    j = i + np.minimum(lag, h)
                    if clock == 'strict':
                        hit &= mom[i] * sign < 0
                    assert (tape[j[hit]] == sign[hit]).all()
                    price_index = np.maximum(j, entry)
                    prefix = clock + '_' + field + '_'
                    rec[prefix + 'date'] = np.where(hit, dates[j], np.datetime64('NaT', 'D'))
                    rec[prefix + 'sessions'] = np.where(hit, lag, np.nan)
                    rec[prefix + 'days'] = np.where(hit, (dates[j] - dates[i]).astype(int), np.nan)
                    rec[prefix + 'move_U'] = np.where(hit, move(price_index), np.nan)
                    rec[prefix + 'fx_U'] = np.where(hit, residual(price_index), np.nan)
            data = pd.DataFrame(rec)
            yield 'lags', data
            if frame == 'W_last' and h == 20:
                data = data[['market', 'class', 'segment', 'date', 'week', 'period', 'end_date',
                             'unit', 'turn', 'weekly_trend', 'weekly_mom', 'sign_mom_date',
                             'sign_mom_sessions']].copy()
                data['hit'] = data.sign_mom_sessions.notna().astype(int)
                data['log_age'] = np.log1p(s.W_last_mom_age.to_numpy()[i])
                data['stretch'] = sign * rank[i]
                data['fading'] = (abs(mom[i]) == 1).astype(int)
                data['signed_vote'] = sign * s.D_vote.to_numpy()[i]
                for col in ['vol_high', 'peers', 'dollar_turn']:
                    data[col] = s[col].to_numpy()[i]
                yield 'features', data.loc[mom[i] * sign < 0].copy()


def lag_row(arr, take, clock, target):
    key = clock + '_' + target + '_'
    lag = arr[key+'sessions'][take]
    w = arr['week'][take]
    ok = np.isfinite(lag)
    hit, score, weeks = mean_score(ok.astype(float), w)
    se = hac(score)
    row = dict(events=len(take), weeks=weeks, follows=ok.sum(), never_n=(~ok).sum(),
               follows_rate=hit, never_rate=1-hit, follows_se=se,
               follows_lo95=hit-1.96*se, follows_hi95=hit+1.96*se,
               lag_zero_rate=np.average(lag == 0, weights=weekly_weights(w)))
    if not ok.any():
        return row
    jj = take[ok]
    wt = weekly_weights(w[ok])
    row['confirmed_weeks'] = np.unique(w[ok]).size
    for field in ['sessions', 'days']:
        z = arr[key + field][jj]
        q = quantile(z, wt, [.25, .5, .75])
        row.update({field + '_q' + str(n): v for n, v in zip([25, 50, 75], q)})
        row[field + '_mean'] = np.average(z, weights=wt)

    def moves(prefix, partial, full):
        valid = np.isfinite(partial) & np.isfinite(full)
        ix = jj[valid]
        ww = arr['week'][ix]
        if not len(ww):
            return
        ew = weekly_weights(ww)
        fee = np.average(arr['cost'][ix], weights=ew)
        to_conf = np.average(partial[valid], weights=ew)
        to_end = np.average(full[valid], weights=ew)
        winners = full[valid] > 0
        row.update({prefix + k: v for k, v in dict(
            move_n=len(ix), move_weeks=np.unique(ww).size,
            confirm_U=to_conf, final_U=to_end, cost_U=fee,
            confirm_net_U=to_conf-fee, final_net_U=to_end-fee,
            positive_final_n=winners.sum(), positive_final_weeks=np.unique(ww[winners]).size,
            positive_final_rate=np.average(winners, weights=ew)).items()})
        if winners.any():
            ratio = (partial[valid][winners] / full[valid][winners])
            med = quantile(ratio, weekly_weights(ww[winners]), .5)
            row[prefix + 'covered_median'] = med

    moves('', arr[key+'move_U'][jj], arr['final_U'][jj])
    moves('fx_', arr[key+'fx_U'][jj], arr['fx_final_U'][jj])
    return row


def lag_summary(data):
    rows = []
    for (frame, h), block in data.groupby(['frame', 'h']):
        arr = {name: col.to_numpy() for name, col in block.items()}
        side = arr['weekly_mom'] * arr['turn']
        groups = [('all', np.arange(len(block))), *block.groupby('class').indices.items()]
        for cls, ii in groups:
            for period in PERIODS:
                z = ii if period == 'all' else ii[arr['period'][ii] == period]
                for label, choose in [('all_against', z), ('both_opposed', z[side[z] < 0]),
                                      ('mom_already', z[side[z] > 0])]:
                    if not len(choose):
                        continue
                    clocks = ['sign']
                    if label == 'both_opposed':
                        clocks.append('strict')
                    if frame == 'W_last':
                        clocks.append('running_same_dates')
                    for clock in clocks:
                        for target in ['mom', 'trend']:
                            row = lag_row(arr, choose, clock, target)
                            rows.append(dict(frame=frame, clock=clock, target=target,
                                             cohort=label, period=period, **{'class': cls}, h=h, **row))
    return pd.DataFrame(rows)


def fit(x, y, weights):
    """Penalized logistic regression. Newton iteration with an unpenalized offset."""
    theta = np.zeros(x.shape[1])
    penalty = np.r_[0., np.ones(len(theta)-1)]
    for _ in range(60):
        p = expit(x @ theta)
        grad = x.T @ (weights * (p-y)) + penalty * theta
        if np.max(np.abs(grad)) < 1e-9:
            return theta
        hessian = x.T @ ((weights * p * (1-p))[:, None] * x) + np.diag(penalty)
        theta -= np.linalg.solve(hessian, grad)
    raise RuntimeError('Logit did not converge')


def fifth(score, wt, upper):
    """Fractionally apportion all observations tied at the boundary."""
    order_score = -score if upper else score
    cutoff = quantile(order_score, wt, .2)
    fraction = (order_score < cutoff).astype(float)
    tied = order_score == cutoff
    fraction[tied] = np.clip((.2 * wt.sum() - fraction @ wt) / wt[tied].sum(), 0, 1)
    assert np.isclose(fraction @ wt, wt.sum() / 5)
    return fraction


def model_report(w, y, p, base):
    wt = weekly_weights(w)
    actual, _, weeks = mean_score(y, w, wt)
    predicted, _, _ = mean_score(p, w, wt)
    ref, ref_score, _ = mean_score((y-base)**2, w, wt)
    brier, b_score, _ = mean_score((y-p)**2, w, wt)
    gain = ref - brier
    se = hac(ref_score - b_score)
    row = dict(events=len(w), weeks=weeks, hits=int(y.sum()), incidence=actual,
               training_base=base, mean_score=predicted, brier=brier, base_brier=ref,
               brier_gain=gain, gain_se=se, gain_lo95=gain-1.96*se, gain_hi95=gain+1.96*se)
    results = []
    for label, upper in [('bottom', False), ('top', True)]:
        frac = fifth(p, wt, upper)
        sel = wt * frac
        rate, score, nweek = mean_score(y, w, sel)
        results.append((rate, score))
        row.update({label + '_' + k: v for k, v in dict(
            hit=rate, predicted=np.average(p, weights=sel), weeks=nweek,
            fractional_events=frac.sum(), week_mass=sel.sum()).items()})
    spread = results[1][0] - results[0][0]
    se = hac(results[1][1] - results[0][1])
    row.update(top_minus_bottom=spread, spread_se=se, spread_lo95=spread-1.96*se,
               spread_hi95=spread+1.96*se)
    return row


def model_tables(data):
    a = data.dropna(subset=F).copy()
    train = a.period.eq(THROUGH).to_numpy()
    assert a.loc[train, 'end_date'].dt.year.max() < 2019
    assert a.loc[~train, 'date'].dt.year.min() >= 2019
    w = a.week.to_numpy()
    wt = weekly_weights(w[train])
    y = a.hit.to_numpy(dtype=float)
    x = a[F].to_numpy(dtype=float)
    mu = np.average(x[train], weights=wt, axis=0)
    sd = np.sqrt(np.average((x[train]-mu)**2, weights=wt, axis=0))
    assert np.all(sd > 0)
    z = (x-mu)/sd
    base = np.average(y[train], weights=wt)
    a['p_base'] = base
    a['event_weight'] = np.nan
    for valid in [train, ~train]:
        a.loc[valid, 'event_weight'] = weekly_weights(w[valid])
    terms = []
    train_loss = {}
    for model, indices in [('full', list(range(len(F)))), *[(k, [i]) for i, k in enumerate(F)]]:
        design = np.column_stack((np.ones(len(a)), z[:, indices]))
        theta = fit(design[train], y[train], wt)
        score = expit(design @ theta)
        train_loss[model] = np.average((y[train] - score[train])**2, weights=wt)
        a['p_' + model] = score
        for j, i in enumerate([None] + indices):
            terms.append(dict(model=model, term=F[i] if i is not None else 'intercept',
                              train_mean=mu[i] if i is not None else 0.,
                              train_sd=sd[i] if i is not None else 1., coefficient=theta[j]))
    best = min(F, key=lambda name: train_loss[name])
    a['p_best_single'] = a['p_' + best]
    scores = []
    for period, keep in [(THROUGH, train), (LATER, ~train)]:
        eligible = int((data.period == period).sum())
        for model in ['base', 'full', 'best_single', *F]:
            p = a['p_' + model].to_numpy()[keep]
            result = model_report(w[keep], y[keep], p, base)
            scores.append(dict(period=period, model=model, selected_single=best,
                               eligible=eligible, excluded_incomplete=eligible-keep.sum(), **result))
    return pd.DataFrame(scores), pd.DataFrame(terms), a


def main():
    b = states.read()
    s = pd.read_pickle(PACK / 'work/state.pkl')
    assert s.index.equals(b.index) and s.segment.equals(b.segment) and s.market.equals(b.market)
    f, _ = dollar(b)
    s['peers'], s['dollar_turn'] = cross_features(s, f)
    out = {'lags': [], 'features': []}
    for segment, ii in s.groupby('segment', sort=False).indices.items():
        for name, table in segment_table(s.iloc[ii], b.iloc[ii], f):
            out[name].append(table)
    raw = pd.concat(out['lags'], ignore_index=True)
    save(lag_summary(raw), 'lag')
    data = pd.concat(out['features'], ignore_index=True)
    scores, terms, events = model_tables(data)
    save(scores, 'features')
    save(terms, 'coefficients')
    save(events, 'feature_events', True)
    save(raw, 'lag_events', True)


if __name__ == '__main__':
    main()
