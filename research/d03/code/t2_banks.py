"""BSP and Taiwan CBC decisions, from January 2010 through 17 December 2026.

    python t2_banks.py                      # offline, reprice, summarise and plot
    python t2_banks.py --fetch --cache DIR  # re-read public market data and rates

The CSV is also the dated observation log. Decision dates and poll counts in it
are curated evidence, with individual citations, not inferences from price moves.
--fetch retains this evidence, regenerates the market fields and checks policy
moves. Yahoo's two-year hourly history rolls forward. Keep the frozen log for
offline runs, or reuse a cache made 17 Dec 2026. Python 3, pandas, numpy and
matplotlib. The fetch option also needs requests and lxml.

BSP meeting dates use the dated text of Georgia Tech's WorldCentralBanks
minutes through 27 Jun 2024, not the file name, which can be one day early.
We used the 15 Feb 2024 announcement (board met 14 Feb). Additional off-cycle
and subsequent announcements are identified in the log. No monthly calendar
placeholders, inferred holds from flat policy rates, or unverified extra prints
(24 Jan 2014, 22 Nov 2017, 8 Jan 2018, 12 Jul 2021) enter the event sample.
A 3 Jun 2016 BSP corridor rebase is excluded. The 19 May speech is linked in
the 23 Jun row. Taiwan dates use quarterly decisions, checked against a separate
CBC-derived list of changes by announcement date and quarter-end discount rates.
The Q4 2012 hold is recorded without returns because a wire date alone does not
pin down the local release day. eq_0 is the unshifted local close where reported.
poll_n_at_median is blank when the exact headcount was not published. A quoted
poll call without a response count or explicit median is kept separate.

Taiwan rates via droppey/taiwan-taylor-rule. Credit per underlying data terms:
Central Bank of the Republic of China (Taiwan), 2026, 重要指標－重貼現率
(discount rate table), downloaded 16 December 2026. The Open Data is made
available to the public under the Open Government Data License, User can make
use of it when complying to the condition and obligation of its terms.
https://data.gov.tw/license
"""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from time import sleep

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LOG = HERE / 't2_events.csv'
TODAY = '2026-12-17'
FX_CUT = '2026-12-16'
YAHOO_START = '2024-12-19'  # first meetings fully covered by the hourly sample
RAW = 'https://raw.githubusercontent.com/'
BIS = ('https://stats.bis.org/api/v1/data/WS_CBPOL/D.PH/all'
       '?startPeriod=2009-12-01&endPeriod=2026-12-16&format=csv')
CBC = RAW + 'droppey/taiwan-taylor-rule/a329778e795f2c36990fe805d54108ffd2a9ef8b/data/'
WEILAND_YEO = (RAW + 'henryrweiland/Central-Bank-Meeting-Dates/944e8194ca42e0a3026c7fafffef737976799d22/'
               'individual_central_banks/cbrc_meeting_dates.csv')
ECB = ('https://data-api.ecb.europa.eu/service/data/EXR/D.PHP+USD.EUR.SP00.A'
       '?startPeriod=2009-12-01&endPeriod=2026-12-16&format=csvdata')
FED = 'https://www.federalreserve.gov/releases/h10/hist/dat00_ta.htm'
YAHOO = 'https://query1.finance.yahoo.com/v8/finance/chart/{}?range=2y&interval=1h'
TWSE = 'https://www.twse.com.tw/rwd/en/TAIEX/MI_5MINS_HIST?date={}01&response=json'
ASEAN = (RAW + 'DeckardShaw31/Time-Varying-Volatility-Connectedness-among-ASEAN-Equity-Markets/'
         '812c52974d7499220487f8c64fd535b03992ca22/data/raw/asean_indices_raw.csv')
PSEI_PATCH = (RAW + 'kowaalczyk/quant-invest/839091c47d32bb198d326f74d4cfb002c27ce2fd/'
              'input/indices/%5Epsei.csv')
ASSETS = {'BSP': ('USDPHP', 'PSEi'), 'CBC': ('USDTWD', 'TAIEX')}
COLUMNS = ['fx_1_pct', 'fx_5_pct', 'eq_1_pct', 'eq_5_pct']


def fetch(cache, name, url):
    import requests

    f = cache / name
    if not f.is_file():
        r = requests.get(url, timeout=150, allow_redirects=False)
        if r.status_code != 200:
            raise RuntimeError(f'HTTP {r.status_code} {url}')
        f.write_bytes(r.content)
        if url.startswith('https://www.twse.com.tw/'):
            sleep(0.5)
    return f


def check_policy(cache, log):
    ph = pd.read_csv(fetch(cache, 'bispolend.csv', BIS), parse_dates=['TIME_PERIOD'])
    rates = ph.set_index('TIME_PERIOD').OBS_VALUE.dropna()
    steps = set(rates.index[rates.diff().fillna(0).ne(0)])
    # Mechanical switch, left out of the announcement set.
    steps.remove(pd.Timestamp('2016-06-03'))
    tw = pd.read_csv(fetch(cache, 'quarterly.csv', CBC + 'quarterly.csv')).set_index('quarter').rate
    changes = pd.read_csv(fetch(cache, 'announcements.csv', CBC + 'announcements.csv'))
    dates = set(changes.loc[changes.announce_date.ge('2010'), 'announce_date'])
    for e in log.loc[log.date.ne(TODAY)].itertuples():
        d = pd.Timestamp(e.date)
        if e.bank == 'BSP':
            # Check rate changes effective on announcement day or following day.
            pre = rates.loc[:d - pd.Timedelta(days=1)].iloc[-1]
            post = rates.loc[:d + pd.Timedelta(days=1)].iloc[-1]
            steps.difference_update([d, d + pd.Timedelta(days=1)])
        else:
            q = pd.Period(e.period, freq='Q')
            pre, post = tw[str(q - 1)], tw[str(q)]
            if e.move_bp:
                dates.remove(e.date)
        assert np.isclose(post, e.rate_pct) and np.isclose((post - pre) * 100, e.move_bp), e.date
    assert not steps and not dates
    # The academic calendar names Taiwan CBRC. It covers only a subset of
    # all quarterly meetings, so use it as a positive check on release dates.
    schedule = pd.read_csv(fetch(cache, 'stanford-cbrc_meeting_dates.csv', WEILAND_YEO))
    meetings = schedule.loc[schedule.cbrc_meeting_date_indicator.eq(1) & schedule.date.ge('2010'), 'date']
    assert meetings.isin(log.loc[log.bank.eq('CBC'), 'date']).all()


def hourly(cache, symbol, tz):
    doc = json.loads(fetch(cache, symbol + '_hr.json', YAHOO.format(quote(symbol))).read_bytes())
    data = doc['chart']['result'][0]
    assert data['meta']['symbol'] == symbol and data['meta']['dataGranularity'] == '1h'
    dates = pd.to_datetime(data['timestamp'], unit='s', utc=True).tz_convert(tz)
    return pd.Series(data['indicators']['quote'][0]['close'], index=dates).dropna()


def currency(cache, bank):
    # First two columns per mark are the level and its timestamp in the named zone.
    if bank == 'BSP':
        t = pd.read_csv(fetch(cache, 'ecbph.csv', ECB), parse_dates=['TIME_PERIOD'])
        t = t.pivot(index='TIME_PERIOD', columns='CURRENCY', values='OBS_VALUE')
        early = (t.PHP / t.USD).dropna().round(8)
        basis, time, symbol = 'ECB CET/CEST cross', '14:15', 'PHP=X'
    else:
        t = pd.read_html(fetch(cache, 'h10.html', FED), attrs={'class': 'pubtables'})[0]
        t['Date'] = pd.to_datetime(t.Date, format='%d-%b-%y')
        early = pd.to_numeric(t.set_index('Date').Rate, errors='coerce').dropna()
        basis, time, symbol = 'Fed H.10 NY', '12:00', 'TWD=X'
    historical = pd.DataFrame({'price': early, 'time': time, 'basis': basis})
    # Last quoted hourly bar ending no later than 17:00 NY. Record its actual
    # end in the ledger, including earlier quotes. No live 17 Dec NY bar.
    s = hourly(cache, symbol, 'America/New_York')
    i = s.index
    valid = ((i.weekday < 5) & (i.hour <= 16) & (i.minute == 0) & (i.second == 0)
             & ~i.strftime('%m-%d').isin(['12-25', '01-01']))
    s = s[valid].loc[:FX_CUT]
    s = s.groupby(s.index.normalize()).tail(1)
    recent = pd.DataFrame({'price': s.round(3), 'time': (s.index + pd.Timedelta(hours=1)).strftime('%H:%M'),
                           'basis': 'Yahoo 1h NY'})
    recent.index = s.index.tz_localize(None).normalize()
    expected = pd.bdate_range('2024-12-18', FX_CUT)
    expected = expected[~expected.strftime('%m-%d').isin(['12-25', '01-01'])]
    if not expected.isin(recent.index).all():
        raise RuntimeError('Hourly history no longer covers the sample. Reuse the dated cache or run offline.')
    return historical, recent


def psei(cache):
    df = pd.read_csv(fetch(cache, 'asean_indices_raw.csv', ASEAN), parse_dates=['date'])
    df = df[df.country.eq('Philippines')].set_index('date').sort_index()
    # Two repeats on exchange holidays, 30 Nov 2017 and 24 Dec 2020.
    same = df[['open', 'high', 'low', 'close']].diff().eq(0).all(axis=1)
    s = df.loc[~(same & df.volume.eq(0)), 'close'].dropna().round(2)
    # The archive skips this session inside the 18 Nov 2010 +5 window.
    extra = pd.read_csv(fetch(cache, 'psei_2010.csv', PSEI_PATCH)).set_index('Data')
    s.loc[pd.Timestamp('2010-11-24')] = extra.at['2010-11-24', 'Zamkniecie']
    intraday = hourly(cache, 'PSEI.PS', 'Asia/Manila').between_time('14:30', '14:30')
    intraday.index = intraday.index.tz_localize(None).normalize()
    late = intraday.loc['2026-06-30':TODAY].round(2)
    assert s.index.max() == pd.Timestamp('2026-06-29') and late.index.max() == pd.Timestamp(TODAY)
    return pd.concat([s.sort_index(), late])


def taiex(cache, dates):
    # Keep actual trading Saturdays, including 22 Dec 2012 and 22 Dec 2018.
    monthly = {}

    def get_month(d):
        m = d.strftime('%Y%m')
        if m not in monthly:
            obj = json.loads(fetch(cache, f'tw{m}.json', TWSE.format(m)).read_bytes())
            assert obj['stat'] == 'OK' and obj['fields'][-1] == 'Closing Index'
            monthly[m] = pd.Series({pd.Timestamp(row[0]): float(row[-1].replace(',', ''))
                                    for row in obj['data']}).sort_index()
        return monthly[m]

    for d in pd.to_datetime(dates):
        month = get_month(d)
        if d < pd.Timestamp(TODAY) and (month.index > d).sum() < 5:
            get_month(d + pd.offsets.MonthBegin(1))
    return pd.concat(monthly.values()).sort_index().loc[:TODAY]


def endpoints(s, date):
    """Strictly prior bar, then first and fifth bars strictly after the announcement date."""
    i, d = s.index, pd.Timestamp(date)
    assert i.is_unique and i.is_monotonic_increasing and i[0] < d
    start, after = i.searchsorted(d) - 1, i.searchsorted(d, 'right')
    assert (d - i[start]).days < 12
    if date == TODAY:
        return {'prior': i[start]}
    assert (i[after + 4] - d).days <= 17, d
    return {'prior': i[start], '1': i[after], '5': i[after + 4]}


def reprice(log):
    for asset in ('fx', 'eq'):
        for n in (1, 5):
            log[f'{asset}_{n}_pct'] = ((log[f'{asset}_{n}'] / log[f'{asset}_prior'] - 1) * 100).round(6)
    log['surprise_bp'] = log.move_bp - log.median_bp
    log['median_rate_pct'] = (log.rate_pct - log.surprise_bp / 100).round(4)
    return log


def market_windows(cache, log):
    check_policy(cache, log)
    parts = []
    for bank, group in log.groupby('bank'):
        old, new = currency(cache, bank)
        index = psei(cache) if bank == 'BSP' else taiex(cache, group.date.dropna())
        for e in group.itertuples():
            if pd.isna(e.date):
                parts.append({'bank': bank, 'date': np.nan, 'fx': ASSETS[bank][0], 'index': ASSETS[bank][1]})
                continue
            fx = old if e.date < YAHOO_START else new
            record = {'bank': bank, 'date': e.date, 'fx': ASSETS[bank][0], 'index': ASSETS[bank][1],
                      'fx_basis': fx.basis.iloc[0], 'index_basis': 'TWSE' if bank == 'CBC' else
                      ('ASEAN' if e.date < '2026-06-29' else 'Yahoo 1h Manila')}
            for k, d in endpoints(fx, e.date).items():
                record[f'fx_{k}_at'] = f'{d.date()} {fx.at[d, "time"]}'
                record[f'fx_{k}'] = fx.at[d, 'price']
            for k, d in endpoints(index, e.date).items():
                record[f'eq_{k}_date'] = str(d.date())
                record[f'eq_{k}'] = index.at[d]
            # Local cash close on the release date can precede the announcement.
            record['eq_0'] = index.get(pd.Timestamp(e.date), np.nan)
            parts.append(record)
    prices = pd.DataFrame(parts)
    curated = log.loc[:, :'surprise_bp']
    extra = log.loc[:, 'poll_evidence':]
    out = pd.concat([curated, prices.drop(columns=['bank', 'date']), extra], axis=1)
    assert prices[['bank', 'date']].equals(curated[['bank', 'date']])
    out = reprice(out)
    return out[[*curated, 'median_rate_pct', *COLUMNS, *prices.columns[2:], *extra]]


def validate(log):
    assert not log.duplicated(['bank', 'date', 'period']).any()
    assert set(log.bank) == set(ASSETS)
    assert all(block.date.dropna().max() == TODAY for _, block in log.groupby('bank'))
    assert log.loc[log.date.isna(), 'move_bp'].eq(0).all()
    assert log.loc[log.date.isna(), ['fx_prior', 'eq_prior']].isna().all().all()
    assert log[['decision_source', 'rate_source']].apply(lambda s: s.str.startswith('https://')).all().all()
    for bank, part in log.groupby('bank'):
        assert part.date.dropna().is_monotonic_increasing and part.date.iloc[0].startswith('2010')
        delta = part.rate_pct.diff() * 100
        if bank == 'BSP':
            delta.loc[part.date.eq('2016-06-23')] += 100
        assert np.allclose(delta.iloc[1:], part.move_bp.iloc[1:])
    past = log.date.notna() & log.date.lt(TODAY)
    assert log.loc[past, COLUMNS].notna().all().all()
    assert log.loc[~past, COLUMNS].isna().all().all()
    for a, suffix in [('fx', 'at'), ('eq', 'date')]:
        times = [log[f'{a}_{stamp}_{suffix}'].str[:10] for stamp in ('prior', '1', '5')]
        dated = log.date.notna()
        assert (times[0][dated] < log.date[dated]).all()
        assert (log.date[past] < times[1][past]).all() and (times[1][past] < times[2][past]).all()
        assert times[2][past].max() <= (FX_CUT if a == 'fx' else TODAY)
    tagged = log.median_bp.notna()
    assert log.loc[tagged, 'poll'].isin(['Reuters', 'Bloomberg']).all()
    assert log.loc[tagged, 'method'].isin(['derived', 'published']).all()
    assert log.loc[tagged, 'poll_source'].notna().all()
    assert log.loc[tagged, 'poll_n'].notna().all() and log.loc[tagged, 'poll_n'].gt(0).all()
    # With a strict majority at one value the median is known even if the
    # report omits the size or direction of the other votes. Two exceptions
    # have enough information to verify both middle order statistics directly.
    regular = tagged & ~((log.bank == 'CBC') & log.date.isin(['2020-03-19', '2020-06-18']))
    at_median = log.loc[regular, 'poll_n_at_median']
    assert at_median.notna().all()
    assert at_median.gt(log.loc[regular, 'poll_n'] / 2).all()
    assert at_median.le(log.loc[regular, 'poll_n']).all()
    taiwan = log[log.bank.eq('CBC')].set_index('date')
    march = taiwan.loc['2020-03-19']
    # Bloomberg, reported 18 Mar. A majority of the 21 cutters chose -12.5,
    # so at most 10 called a deeper cut and only 9 forecasts were above it.
    cutters = 21
    assert cutters // 2 < march.poll_n // 2 < march.poll_n // 2 + 1 <= cutters
    assert march.median_bp == -12.5
    june = taiwan.loc['2020-06-18']
    assert june.poll_n == 34 and june.poll_n_at_median == 11
    # Zero is the lower bound for the 15 non-cuts.
    assert june.median_bp == np.median([-25] * 8 + [-12.5] * 11 + [0] * 15)
    assert log.loc[log.date.isna(), 'decision_note'].notna().all()
    expected = reprice(log.copy())
    for c in COLUMNS + ['surprise_bp', 'median_rate_pct']:
        assert np.allclose(expected[c], log[c], equal_nan=True, atol=1e-6, rtol=0)
    return expected.loc[past].copy()


def batches(past):
    s = past[past.move_bp.gt(0)]
    earlier = s[(s.bank == 'BSP') & (s.date < '2026-01-01')]
    this_year = s[(s.bank == 'BSP') & (s.date >= '2026-01-01')]
    return earlier, this_year, s[s.bank == 'CBC']


def paired(t):
    return int((t.fx_5_pct.gt(0) & t.eq_5_pct.lt(0)).sum())


def summarise(past, log):
    by = past.groupby(['bank', np.sign(past.move_bp).rename('direction')])
    result = by[COLUMNS].median()
    result.insert(0, 'n', by.size())
    print('Prior close to 1st or 5th subsequent observed session, median returns (%)')
    print(result.round(2).to_string())
    for e in log.loc[log.date.eq(TODAY)].itertuples():
        comparable = past[past.bank.eq(e.bank) & past.move_bp.eq(e.move_bp)]
        print(e.bank, 'same size as 17 Dec', e.move_bp, 'bp, n', len(comparable),
              comparable[COLUMNS].median().round(2).to_dict())
    for group in batches(past):
        print(group.bank.iloc[0], group.date.min(), group.date.max(), 'paired declines at +5',
              paired(group), '/', len(group), 'medians', group[COLUMNS].median().round(2).to_dict())
    m = past[past.median_bp.notna()]
    print('Undated holds by period', log.loc[log.date.isna(), 'period'].tolist())
    print('Named historical polls', m.groupby('bank').size().to_dict())
    fields = ['bank', 'date', 'poll', 'poll_n', 'median_bp', 'move_bp', 'surprise_bp']
    print(m.loc[m.surprise_bp.ne(0), [*fields, *COLUMNS]].round(2).to_string(index=False))
    print(log.loc[log.date.eq(TODAY), [*fields, 'rate_pct', 'fx_prior', 'eq_prior', 'eq_0']].to_string(index=False))
    for bank, g in past.groupby('bank'):
        h = g[g.fx_basis.eq('Yahoo 1h NY')]
        marks = pd.concat([h[f'fx_{k}_at'] for k in ('prior', '1', '5')])
        print(bank, 'pre-hourly reference windows', len(g) - len(h),
              'earlier hourly marks', int((marks.str[-5:] < '17:00').sum()), '/', len(marks))


def draw(past, save):
    """Show the entire joint distribution including the large negative PSEi outlier."""
    navy, teal, amber = '#132F49', '#077F80', '#D78112'
    grey, grid = '#456277', '#DBE6EA'
    early, recent, taiwan = batches(past)
    fig, axes = plt.subplots(1, 2, figsize=(12, 6.4), dpi=125, facecolor='white')
    fig.subplots_adjust(left=.066, right=.966, top=.718, bottom=.227, wspace=.18)
    fig.text(.048, .923, 'The peso and PSEi fell together after each BSP hike in April–October 2026',
             fontsize=17, weight='bold', color=navy)
    fig.text(.048, .866, 'Each dot is a rate hike since 2010. Returns run from the prior close or FX reference '
             'to the fifth observation after the decision.', fontsize=10.2, color=grey)
    for ax, bank, name in zip(axes, ASSETS, ['Philippines', 'Taiwan']):
        fx, index = ASSETS[bank]
        g = past[(past.bank == bank) & past.move_bp.gt(0)]
        ax.set_xlim(-2.15, 2.32)
        ax.set_ylim(-10.5, 6.5)
        ax.set_xticks([-2, -1, 0, 1, 2])
        ax.set_yticks([-10, -6, -2, 0, 2, 6])
        ax.fill_between([0, 2.32], -10.5, 0, color='#FCF3E4', zorder=0)
        ax.set_axisbelow(True)
        ax.grid(color=grid, linewidth=.65)
        ax.axhline(0, color='#7F98A7', linewidth=1)
        ax.axvline(0, color='#7F98A7', linewidth=1)
        ax.tick_params(colors=grey, labelsize=9, length=0, pad=5)
        ax.spines[:].set_visible(False)
        ax.set_title(f'{name}    /    {index} return (%)    ·    n = {len(g)}', loc='left',
                     color=navy, weight='bold', fontsize=11.8, pad=13)
        ax.set_xlabel(f'{fx} return (%)     →   weaker local currency', color=navy, fontsize=10.2, labelpad=8)
        for e in g.itertuples():
            current = e.date >= '2026-01-01'
            ax.scatter(e.fx_5_pct, e.eq_5_pct, s=75 if current else 55,
                       color=amber if current else teal, edgecolor='white', linewidth=.8, zorder=4)
            if e.surprise_bp > 0:
                ax.scatter(e.fx_5_pct, e.eq_5_pct, s=145, facecolors='none',
                           edgecolor=navy, linewidth=1.35, zorder=5)
        if bank == 'BSP':
            ax.text(.949, .19, f'Both fell in {paired(recent)}/{len(recent)} this year\n'
                    f'and {paired(early)}/{len(early)} previously', ha='right', va='center',
                    transform=ax.transAxes, color=navy, fontsize=9.5, weight='bold')
            labels = [('2026-04-23', 'Apr', (1.92, -4.65)), ('2026-06-18', 'Jun & Aug', (1.86, 2.82)),
                      ('2026-10-22', 'Oct', (.43, -4.2))]
        else:
            ax.text(.949, .09, f'Both fell in {paired(taiwan)}/{len(taiwan)}',
                    ha='right', va='center', transform=ax.transAxes, color=navy, fontsize=9.5, weight='bold')
            labels = [('2024-03-21', 'Mar 2024', (1.31, 3.76))]
        for date, title, point in labels:
            row = g[g.date.eq(date)].iloc[0]
            ax.annotate(title, xy=(row.fx_5_pct, row.eq_5_pct), xytext=point, ha='center', va='center',
                        fontsize=9, color=navy, weight='bold',
                        arrowprops=dict(arrowstyle='-', lw=.8, color=grey, shrinkB=6), zorder=6)
    handles = [plt.Line2D([], [], marker='o', lw=0, markersize=7, color=c,
                         markerfacecolor=fill, label=label)
               for c, fill, label in [(teal, teal, '2010–25'), (amber, amber, '2026'),
                                       (navy, 'none', 'Hike above a verified poll median')]]
    fig.legend(handles=handles, loc='lower left', bbox_to_anchor=(.041, .795), ncol=3, frameon=False,
               labelcolor=navy, handletextpad=.35, borderaxespad=0, fontsize=9.8)
    fig.text(.048, .072, 'FX uses ECB PHP crosses or Fed H.10 TWD through the 2024 hikes, then the latest Yahoo hourly bar '
             'by 17:00 New York.', color=grey, fontsize=9.2)
    fig.text(.048, .031, 'Equities use local PSEi and TWSE closes. Most meetings lack poll medians. '
             'The 17 Dec 2026 decisions have no forward prices yet.', color=grey, fontsize=9.2)
    fig.savefig(save, facecolor='white', dpi=125)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='refresh and verify from public sources')
    parser.add_argument('--cache', type=Path, help='directory outside the checkout for public responses')
    args = parser.parse_args()
    log = pd.read_csv(LOG, dtype={'poll_n': 'Int64', 'poll_n_at_median': 'Int64'})
    if args.fetch:
        with TemporaryDirectory() as temp:
            cache = args.cache or Path(temp)
            cache.mkdir(exist_ok=True, parents=True)
            log = market_windows(cache, log)
    past = validate(log)
    if args.fetch:
        log.to_csv(LOG, index=False)
    summarise(past, log)
    draw(past, HERE.parent / 'charts' / 't2_banks.png')


if __name__ == '__main__':
    main()
