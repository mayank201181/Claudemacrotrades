"""Same-window labels for daily changes in the market-implied Fed step.

These are co-occurrences, never a decomposition into causal contributions.
"""
import json
import re
from urllib.parse import urljoin
from lxml import html
import numpy as np
import pandas as pd
from t17_rates import DIR, DAY


def payrolls():
    """Bauer-Swanson identify the most recent NFP surprise entering each FOMC.
    Match only to the most recent initial payroll vintage, never a later print.
    """
    raw = pd.read_csv(DIR / 'PAYEMS.csv', parse_dates=['date', 'realtime_start'])
    first = raw.groupby('date').realtime_start.min().loc['1993-12-01':'2006-12-01']
    assert (first.dt.to_period('M') == first.index.to_period('M') + 1).all()
    assert first.is_monotonic_increasing and first.is_unique
    surprise = pd.read_excel(DIR / 'surprise.xlsx', sheet_name='FOMC (original)',
                             usecols=['Date', 'NFP_SURP'], index_col='Date').NFP_SURP
    return first, surprise


def board():
    """Board speech titles and testimony dates. Use only dates, no time imputation."""
    speeches = pd.read_csv(DIR / 'speeches.csv.gz', parse_dates=['date'],
                           usecols=['date', 'doc_type', 'title', 'url'])
    speeches = speeches.loc[(speeches.doc_type == 'speech') & (speeches.date < '2007-01-01')]
    rows = list(speeches[['date', 'doc_type', 'title', 'url']].itertuples(name=None, index=False))
    for year in range(1996, 2007):
        doc = html.parse(str(DIR / f'{year}testimony.htm'))
        if year < 2006:
            links = doc.xpath('//a[contains(@href,"/boarddocs/testimony/")]')
        else:
            links = doc.xpath('//a[contains(@href,"/newsevents/testimony/")][em]')
        assert links
        for a in links:
            if year < 2006:
                text = a.xpath('preceding::text()[normalize-space()][1]')[-1].strip()
                date = re.search(r'[A-Z][a-z]+\s+\d{1,2},\s*\d{4}', text)
                if date is None:
                    stamp = re.search(r'[0-9]{8}', a.get('href'))[0]
                    date = pd.Timestamp(stamp)
                else:
                    date = pd.Timestamp(date[0])
            else:
                date = pd.Timestamp(str(a.xpath('preceding::time[1]/text()')[0]))
            assert date.year == year
            title = ' '.join(a.text_content().split())
            url = urljoin('https://www.federalreserve.gov/', a.get('href'))
            rows.append((date, 'testimony', title, url))
    return pd.DataFrame(rows, columns=['date', 'doc_type', 'title', 'url']).sort_values('date')


def macro():
    columns = ['event', 'release_utc', 'release_local_date', 'timing', 'surprise', 'surprise_unit']
    x = pd.read_csv(DIR / 'c03.csv', usecols=columns, parse_dates=['release_local_date'])
    x = x.loc[x.event.isin(['US_NFP', 'US_CPI', 'US_CORE_CPI', 'US_CORE_PCE', 'US_ISM', 'US_RETAIL'])].copy()
    assert x.surprise.notna().all()
    x['time'] = pd.to_datetime(x.release_utc, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
    assert x.time.dt.normalize().eq(x.release_local_date).all()
    return x.sort_values(['time', 'event'])


def speeches_ff():
    raw = pd.read_csv(DIR / 'gb_events.csv', header=None,
                      names=['utc', 'ccy', 'impact', 'title', 'actual', 'forecast', 'previous'])
    raw = raw.loc[raw.ccy.eq('USD')].copy()
    raw['time'] = pd.to_datetime(raw.utc, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
    extra = pd.DataFrame(json.loads((DIR / 'ff20261212.json').read_text())['events'])
    extra = extra[extra.country.eq('USD')].copy()
    extra['time'] = pd.to_datetime(extra.datetime, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
    assert extra.time.min() < raw.time.max() and extra.time.max() > pd.Timestamp('2026-12-09')
    raw = pd.concat([raw, extra.loc[extra.time > raw.time.max(), ['time', 'title']]], ignore_index=True)
    pattern = r'^(?:FOMC Member |Fed Chair).* (?:Speaks|Testifies)$'
    raw['speaker'] = raw.title.str.match(pattern)
    raw['minutes'] = raw.title.eq('FOMC Meeting Minutes')
    return raw.loc[raw.speaker | raw.minutes].sort_values('time'), raw.time.max()


def labels(prices, high):
    """Retain all increments so that price changes reconcile, even unlabelled dates."""
    first, payroll = payrolls()
    early = board()
    data = macro()
    ff, ff_end = speeches_ff()
    rows, corroboration = [], []
    for t, entry in high.iterrows():
        z = prices.loc[(prices.event == t) & (prices.quote >= entry.quote)].copy()
        assert z.source.nunique() == 1 and z.available.equals(z.quote)
        assert z.quote.iat[-1] == entry.last_quote and z.quote.iat[0] == entry.quote
        z['start'] = z.quote.shift()
        z['total_bp'] = z.priced_bp.diff()
        z['switch'] = z.method != z.method.shift()
        z['both_vol'] = (z.positive_vol.eq(1) & z.positive_vol.shift().eq(1)).astype(int)
        if t.year < 2007:
            # No payroll surprise assigned by guessing its month.
            payroll_date = first[first <= t].iloc[-1]
            amount = payroll.at[t]
            assert t - payroll_date < 42 * DAY and np.isfinite(amount)
        close_hour = pd.Timedelta(hours=17 if entry.source == 'FedWatch' else 15)
        for r in z.iloc[1:].itertuples():
            lo, hi = r.start + close_hour, r.quote + close_hour
            minutes, flat, story, nfp = False, False, '', np.nan
            if t.year < 2007:
                scope = 'Payrolls and Board' if t.year >= 1996 else 'Payrolls only'
                events = early.loc[(early.date > r.start) & (early.date <= r.quote)]
                speakers = list(events.doc_type)
                for e in events.itertuples():
                    corroboration.append((t, e.date, e.doc_type, e.url))
                if r.start < payroll_date <= r.quote:
                    nfp, story = amount, f'NFP {amount:+g}k'
            else:
                scope = 'US releases and Fed'
                m = data.loc[(data.time > lo) & (data.time <= hi)]
                surprises = m.loc[m.surprise.ne(0)]
                story = ' / '.join(f"{a.event[3:]} {a.surprise:+g} {a.surprise_unit} ({a.timing})"
                                   for a in surprises.itertuples())
                flat = len(m) > 0 and not story
                if 'US_NFP' in m.event.values:
                    nfp = m.loc[m.event == 'US_NFP', 'surprise'].item()
                events = ff.loc[(ff.time > lo) & (ff.time <= hi)]
                speakers = list(events.loc[events.speaker, 'title'])
                minutes = events.minutes.any()
                assert hi <= ff_end
            if r.switch:
                kind = 'Method changed'
            elif minutes:
                kind = 'Minutes, incl. overlaps'
            elif speakers and story:
                kind = 'Both'
            elif story:
                kind = 'Surprise'
            elif speakers:
                kind = 'Speaker'
            elif flat:
                kind = 'In line'
            else:
                kind = 'Other'
            calendar = ' / '.join(d.replace('FOMC Member ', '') for d in speakers)
            rows.append(dict(event=t, start=r.start, end=r.quote, method=r.method, scope=scope, kind=kind,
                             total_bp=r.total_bp, market_bp=r.market_delta_bp, news=story, nfp_k=nfp,
                             speaker=calendar, minutes=int(minutes), both_vol=r.both_vol))
    y = pd.DataFrame(rows)
    links = pd.DataFrame(corroboration, columns=['event', 'date', 'type', 'url'])
    assert np.allclose(y.groupby('event').total_bp.sum(), high.reprice_bp)
    assert y.market_bp.isna().equals(y.kind.eq('Method changed'))
    return y, links


def summary(moves):
    x = moves.copy()
    x['abs_bp'] = x.market_bp.abs()
    x['raw_abs_bp'] = x.total_bp.abs()
    g = x.groupby(['scope', 'kind'])
    y = g.agg(n=('market_bp', 'count'), intervals=('end', 'size'), meetings=('event', 'nunique'),
              mean_abs_bp=('abs_bp', 'mean'), median_abs_bp=('abs_bp', 'median'),
              sum_abs_bp=('abs_bp', 'sum'), mean_bp=('market_bp', 'mean'),
              raw_abs_bp=('raw_abs_bp', 'mean'))
    y['share_pct'] = 100 * y.sum_abs_bp / y.groupby(level=0).sum_abs_bp.transform('sum')
    y.loc[y.n == 0, ['sum_abs_bp', 'share_pct']] = np.nan
    return y
