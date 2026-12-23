"""D09 · Public challenges to central-bank autonomy. Run from research/d09."""
import json
import pickletools

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyreadr

import common as c
from news import headlines, wires
from sources import CACHE, CODE, END, fetch, verify

ID = '07'
TITLE = 'Central-bank disputes and the currency'
H = (5, 20, 60)
KEYS = [f'+{h}' for h in H]
# Each observation is one documented public step. A later outcome class never screens a return.
# Date, currency, step, disposition, dated follow-up, archive identifier prefixes.
STEPS = [
    ('2011-12-15', 'HUF', 'Governor warns of government takeover bid', 'Law',
     'Bill disputed 16 Dec 2011. Bank law amended 6 Jul 2012 ahead of IMF talks.',
     '20111215 20111216 20120706'),
    ('2018-07-09', 'TRY', 'Governor term clause removed', 'Law',
     'Term clause removed. Four-year presidential appointment by decree on 10 Jul.', '1d1a8f62b72c d2bbdbd5e7b4'),
    ('2018-10-31', 'INR', 'Government cites Section 7', 'Personnel',
     'Conflicting accounts of a reserve demand on 9 Nov. Governor quit 10 Dec 2018. Surplus transfer reported 26 Aug 2019.',
     'b9549c1abc7e 05363690b2b5 2ac6e3276f12 45b4e8862fac ae310c84475e'),
    ('2019-07-06', 'TRY', 'Governor removed and deputy installed', 'Personnel',
     'Gazette report on the day. President cited rate differences on 7 Jul.', '9335f18ccbf9 3787d402b1f1'),
    ('2020-11-07', 'TRY', 'Governor replaced as lira slid', 'Personnel',
     'Gazette report on the day.', '1ded947b83c6 240f85467aca'),
    ('2020-12-10', 'MXN', 'President backs Senate cash-purchase bill', 'Faded',
     'Ruling party shelved the bill 5 Feb 2021.', '12bbe91d5fc3 f00b6344a50c cb7ccb5ea11c'),
    ('2021-03-20', 'TRY', 'Hawkish governor dismissed', 'Personnel',
     'Dismissal reported on 20 and 21 Mar.', 'b480b04ce27b 2cd4fff58eb7'),
    ('2022-12-15', 'IDR', 'New law expands the mandate', 'Law',
     'Stability and growth added in the 15 Dec report.', '6edffdcc75af e52ff2e1fa97'),
    ('2024-11-11', 'THB', 'Government-backed critic tipped for chair', 'Faded',
     'Ex-governors warned 9 Nov. Government bid suffered a setback 27 Dec. Fade refers only to this bid.',
     '7837e4ea9915 f2caf218b854 85f8d84a7afa 5070a1d357aa'),
    ('2026-01-19', 'IDR', 'President nominates deputy governor', 'Personnel',
     'Parliament appointed the president’s nephew 27 Jan.', 'ed1d2ce2084b 55fc2f54b172'),
    ('2026-06-03', 'IDR', 'Panel backs wider mandate', 'Law',
     'Growth bill passed on 4 Jun.', '14099e4f5274 3b3f4ed45134'),
    ('2026-12-19', 'KRW', 'President rejects relocation exemption', 'Open',
     'BoK official warned 17 Dec. Executive escalation reported 19 Dec KST. Governor objected by 22 Dec.',
     '1uz502k 1w3alw0 oh2jv4 11avuck'),
]
PEERS = {'HUF': ('PLN', 'CZK'), 'TRY': ('BRL', 'ZAR'), 'MXN': ('BRL', 'ZAR'),
         **{x: ('MYR', 'PHP') for x in ('INR', 'THB', 'IDR', 'KRW')}}
# Match the pre-event controls and public clocks used by other D09 topics.
SHARED = {'TRY', 'HUF', 'MYR', 'PHP', 'IDR', 'PLN', 'CZK'}


def file_fx(ccy):
    return f'USD{ccy}' if ccy in SHARED else f'ECB_{ccy}.csv'


def acquire():
    verify()
    for r in pd.read_csv(CODE / 't07_sources.csv').itertuples():
        if r.file == 'wires.zip':
            wires()
            actual = json.loads((CACHE / 'wires.zip.meta').read_text())
        else:
            actual = fetch((r.file, r.url, r.sha256))
        assert r.url == actual['url'] and r.sha256 == actual['sha256']


def evidence():
    """Validate each report against the public archive. Never deserialize pickle data."""
    ledger = []
    w = headlines(r'(?i)central bank|cenbank|RBI|Bank Indonesia', start='2018-01-01')
    for day, ccy, step, status, resolution, ids in STEPS:
        for i, ref in enumerate(ids.split()):
            if ccy == 'HUF':
                file = f't07_{ref}.pkl'
                pos, snippet = {'20111215': (703194, 'takeover'), '20111216': (465037, 'cbank bill'),
                                '20120706': (493979, 'central bank law change')}[ref]
                strings = {p: arg for op, arg, p in pickletools.genops((CACHE / file).read_bytes())
                           if isinstance(arg, str)}
                assert snippet in strings[pos]
                date = pd.to_datetime(ref).strftime('%Y-%m-%d')
                provider, locator, evidence = 'Reuters', f'byte {pos}', 'Title metadata'
            elif ccy == 'KRW':
                d = {'oh2jv4': 17, '11avuck': 22}.get(ref, 18)
                file = f't07_2026-12-{d}.json'
                r, = [x for x in json.loads((CACHE / file).read_text())['items'] if x['id'] == ref]
                stamp = pd.Timestamp(r['time']).tz_convert('Asia/Seoul')
                date = stamp.strftime('%Y-%m-%d')
                assert '韩国' in r['title'] and ('搬迁' in r['title'] or '迁' in r['title'])
                provider = {'新浪财经': 'Sina', '华尔街见闻': 'Wallstreetcn'}[r['source']]
                locator, evidence = ref, stamp.isoformat()
            else:
                r, = w[w.article_id.str.startswith(ref)].itertuples()
                date, provider = str(r.publication_day), r.provider
                file, locator, evidence = 'wires.zip', r.article_id, r.headline_semantics
            if i == 0:
                assert date == day, (date, day)
            ledger.append(dict(event=day, ccy=ccy, step=step, disposition=status, outcome=resolution,
                               role='anchor' if i == 0 else 'context', report=date, provider=provider,
                               file=file, locator=locator, evidence=evidence))
    # The closest apparent parallel fails the public-action rule.
    excluded, = w[w.article_id.str.startswith('07923836b2b3')].itertuples()
    assert str(excluded.publication_day) == '2019-07-26' and 'Istanbul' in excluded.headline
    ledger.append(dict(event='', ccy='TRY', step='Possible relocation of some units to Istanbul',
                       disposition='Excluded', outcome='Unnamed sources only', role='excluded',
                       report=str(excluded.publication_day), provider=excluded.provider, file='wires.zip',
                       locator=excluded.article_id, evidence=excluded.headline_semantics))
    pd.DataFrame(ledger).to_csv(CODE / 't07_reports.csv', index=False)


def yields():
    """Daily local yield observations in percent. No gap filling."""
    em = pd.read_csv(CACHE / 't07_EM.csv', index_col='date', parse_dates=True)
    meta = pd.read_csv(CACHE / 't07_EM_coverage.csv', index_col='series')
    assert '6-12y' in meta.loc['Y10_TR', 'description'] and '7-10y' in meta.loc['Y10_MX', 'description']
    hu = pyreadr.read_r(str(CACHE / 't07_bonds_10y.rds'))[None]
    hu = hu[hu.Name.eq('Hungary_10Yr')].set_index('date').Bond_10Yr
    hu.index = pd.to_datetime(hu.index)
    th = pd.read_csv(CACHE / 't07_th10.csv', index_col=0).iloc[:, 0]
    th.index = pd.to_datetime(th.index, format='%m/%d/%Y')
    ktb = json.loads((CACHE / 't07_KTB.json').read_text())['series']['KTB10Y']
    assert ktb['kind'] == 'live' and 'KR10YT=RR' in ktb['source']
    kr = pd.Series(dict(ktb['data']), dtype=float)
    kr.index = pd.to_datetime(kr.index)
    out = {'HUF': hu, 'TRY': em.Y10_TR, 'MXN': em.Y10_MX, 'KRW': kr,
           'INR': pd.read_csv(CACHE / 't07_IN.csv', index_col='Date', parse_dates=True).Close,
           'IDR': pd.read_csv(CACHE / 't07_ID.csv', index_col='date', parse_dates=True).y10,
           'THB': th}
    return {k: v.sort_index().dropna().loc[:END] for k, v in out.items()}


def quotes():
    codes = {'USD', *PEERS, *(p for pair in PEERS.values() for p in pair)}
    def series(ccy):
        frame = pd.read_csv(CACHE / file_fx(ccy), index_col='TIME_PERIOD', parse_dates=True)
        assert frame.CURRENCY.eq(ccy).all() and frame.CURRENCY_DENOM.eq('EUR').all()
        return frame.OBS_VALUE.sort_index().loc[:END]
    eur = pd.DataFrame({x: series(x) for x in sorted(codes)})
    fx = eur.div(eur.USD, axis=0)
    assert fx.iloc[-1].notna().all() and fx.index[-1] == END
    return fx


def panels(fx, rates, is_yield):
    rows, bases, spans = [], [], []
    for ccy, peers in PEERS.items():
        if is_yield:
            p = rates[ccy]
            y = pd.DataFrame({f'+{h}': p.diff(h).shift(-h).mul(100).round(8) for h in H})
            st = c.states(ccy + '10Y', px=p, kind='yield', local=True)
        else:
            legs = fx[[ccy, *peers]].dropna()
            p = legs[ccy]
            st = c.states('USD' + ccy, px=p, local=True)
            y = pd.DataFrame(index=p.index)
            for h in H:
                r = (legs.shift(-h) / legs - 1) * 100
                y[f'+{h}'] = r[ccy] - r[list(peers)].mean(axis=1)
        for h in H:
            y[f'end_{h}'] = p.index.to_series().shift(-h)
        panel = st.join(y)
        # All distinct completed country-date windows in countries with measured cases.
        if ccy != 'KRW' and not (is_yield and ccy == 'THB'):
            dates = y.loc['2000-01-01':, KEYS]
            bases.append(dates)
            spans.append(dict(market='10y' if is_yield else 'FX', currency=ccy,
                              first=dates.index[0].date(), last=dates.index[-1].date(),
                              **{k: dates[k].count() for k in KEYS}))
        for day, name, step, status, *_ in STEPS:
            if name != ccy:
                continue
            date = pd.Timestamp(day)
            row = panel.loc[panel.index < date].iloc[-1].copy()
            if is_yield and ccy == 'THB':
                # Oct 29 is too stale for the preceding Friday, Nov 8.
                assert row.pre == pd.Timestamp('2024-10-29')
                continue
            assert 0 < (date - row.pre).days <= 5
            row['event'], row['context'], row['ccy'] = date, f'{ccy} · {step}', ccy
            row['disposition'] = status
            if ccy == 'KRW':
                assert row.pre == pd.Timestamp('2026-12-18') and row[KEYS].isna().all()
                target = row
            else:
                for h in H:
                    assert date <= row[f'end_{h}'] <= END and np.isfinite(row[f'+{h}'])
                rows.append(row)
    sample = pd.DataFrame(rows).sort_values('event').reset_index(drop=True)
    base = pd.concat(bases, ignore_index=True)
    if not is_yield:
        assert target.ma50 == 1 and target.ma200 == 0
    group = 'Local 10y' if is_yield else 'USD crosses'
    units = ('Local yield bp, positive for higher yields. State on the same yield.' if is_yield else
             'USD/local return minus equal-weight peer returns in pp. Positive means local FX lagged. '
             'State on the outright USD/local quote. MXN alone has a matched leveraged-funds series.')
    window = (f'{units} Last observation before the dated step through the 5th, 20th and 60th subsequent '
              'observations inclusive of the release day if quoted. ECB reference fixes for FX, local daily '
              'marks for bonds. Base pools all completed country-date windows from 2000 or first coverage in '
              'markets with outcomes. Reference is Korea before the 19 Dec 2026 presidential report. '
              'Its horizons are open. [Events and market sources](t07_ledger.md).')
    c.record(ID, group, sample, target, KEYS, window, label=group, base=base)
    return sample, base, spans


def marked(x):
    return f'{c.fmt(x.median())} ({x.count():,})'


def ledger(f, y, spans):
    def path(z, day):
        row = z.set_index('event').reindex([pd.Timestamp(day)]).iloc[0]
        return ' / '.join(c.fmt(row[k]) for k in KEYS) if pd.notna(row.ccy) else '—'
    rows = [[d, cc, move, status, path(f, d), path(y, d), note]
            for d, cc, move, status, note, _ in STEPS]
    columns = ['Date', 'FX', 'Dated step', 'Result', 'FX pp', '10y bp', 'Resolution evidence']
    details = c.table(columns, rows)
    coverage = c.table(['Panel', 'Currency', 'First', 'Last', '+5 n', '+20 n', '+60 n'],
                       [list(x.values()) for x in spans])
    peers = ' · '.join(f"{cc} vs {' + '.join(pp)}" for cc, pp in PEERS.items())
    text = f"""# 07 · Independence disputes

[Scan](../stands_out.md) · [Pre-event splits](t07_states.md) · [Event and outcome references](t07_reports.csv) · [Dated source receipts](t07_sources.csv)

## Case ledger

One observation per dated public step. Last mark strictly before the report to the **5th / 20th / 60th** marks thereafter, counted separately for each market. The report date counts as one if quoted. An earlier leak or a report after market hours can contaminate that date. Positive FX means local weakness versus peers. Positive bp means higher local yields. A dash marks an unavailable or unfinished window.

{details}

**Selection.** Targeted search from 2000 through 22 Dec 2026 for public government, governing-party or legislative moves over reserves, headquarters, mandates and appointments. Exclude ordinary calls for rate changes. The first documented episode here is in 2011. The archive is uneven and can miss earlier events. The first cited record anchors each measured date. Follow-ups classify what happened later without entering the matching variables. Law includes decrees and subsequent amendments, even a concession to outside pressure. Personnel means a change of office. Faded refers to the specific proposal losing momentum.

**Korea.** The president’s objection to exempting the BoK from relocation was reported at 05:00 KST on 19 Dec. The archive groups that item in the 18 Dec file. The last prior ECB fixing and KTB close are both 18 Dec. The site dispute was already public on 17 Dec. No completed horizon exists by the cutoff. The 26 Jul 2019 report of Turkish central-bank units moving to Istanbul cited unnamed sources. It does not establish a public government challenge to the bank’s headquarters and is excluded.

**Evidence.** Public Reuters title archive for Hungary, archived Reuters and Bloomberg metadata elsewhere and dated Sina and Wallstreetcn summaries for Korea. The [report index](t07_reports.csv) gives provider, report day, file, identifier and archive flags, including records classed as quarantined metadata. These are secondary references. Neither original publication times nor full legal texts are available for all events. A reported measure can predate its headline.

## Price and yield conventions

FX is the percent change in units of local currency per USD less the equal-weight mean of the same changes in two peers, in percentage points. All legs share ECB EUR reference fixes on common dates. The outright USD quote determines pre-state. Asia and Hungary use regional controls. Turkey and Mexico use two liquid high-carry EM currencies. Fixed baskets reduce common dollar exposure but leave carry and commodity differences.

{peers}

Yields are daily local government benchmarks or the nearest available proxy. Hungary uses an academic weekday panel that may retain holidays. Turkey uses the closest traded fixed-coupon bond in a 6–12y band. Mexico uses an on-the-run 7–10y issue. Both can change constituents. The Turkish archive starts 2 Jul 2018, leaving insufficient history for the first event’s trend, momentum and RV. India uses an archived 10y close, Indonesia the DJPPR 10y benchmark and Korea the Naver KR10YT=RR history. Thai data stop on 29 Oct 2024 before resuming 11 Nov. With no 8 Nov pre-close, the event contributes FX only.

## Comparable observations

All completed windows beginning from 2000 or the first available observation in each market with measured outcomes. Each distinct market-date counts once, including event windows. Country weights differ from the event sample. Rows below give the first and last available marks and eligible start counts, with no forward fills. Korea is a reference only.

{coverage}
"""
    (CODE / 't07_ledger.md').write_text(text)


def graph(f, y, bf, by):
    fig, axes = plt.subplots(1, 2, figsize=(9.7, 5.1), sharey=True)
    fig.subplots_adjust(left=.19, right=.972, bottom=.18, top=.76, wspace=.13)
    fig.text(.028, .965, 'Turkish governor changes saw opposite reactions in 2020 and 2021', va='top',
             fontsize=14, weight='bold')
    fig.text(.028, .891, 'Last mark before each dated step to the 20th subsequent observation, including the report day if quoted.',
             color=c.GREY, fontsize=9)
    labels = [f'{r.ccy}   {r.event:%d %b %Y}' for r in f.itertuples()]
    idx = np.arange(len(labels))
    for ax, sample, base, label, unit in zip(axes, (f, y), (bf, by),
            ('FX underperformance', 'Local 10y change'), ('pp', 'bp')):
        x = sample.set_index('event')['+20'].reindex(f.event).to_numpy()
        lo, hi = np.nanmin(x), np.nanmax(x)
        pad = .22 * (hi - lo)
        ax.set_xlim(lo - pad, hi + pad)
        ax.axvline(0, color=c.GREY, lw=.9)
        ax.set_title(f'{label} · {unit}    n={np.isfinite(x).sum()}', fontsize=10, pad=10)
        ax.grid(axis='y', color='#e9edf0')
        ax.set_yticks(idx, labels, fontsize=8.7)
        for i, val in enumerate(x):
            if np.isnan(val):
                ax.text(0, i, '   no pre-close', va='center', color=c.GREY, fontsize=8)
                continue
            color = c.BRICK if val > 0 else c.TEAL
            ax.plot([0, val], [i, i], lw=2, color=color)
            ax.scatter([val], [i], s=23, color=color, zorder=3)
            ax.annotate(c.fmt(val, 2 if unit == 'pp' else 1), xy=(val, i),
                        xytext=(5 if val >= 0 else -5, 0), textcoords='offset points',
                        ha='left' if val >= 0 else 'right', va='center', fontsize=8, color=color)
        ax.set_xlabel(f"Median {marked(sample['+20'])}   /   all {marked(base['+20'])}", fontsize=8.6)
    axes[0].invert_yaxis()
    c.finish(fig, ID, 'One case per row. Positive means USD/local rose more than peers or yields rose. '
             'All includes every completed country-date window from 2000 or first coverage. '
             'ECB fixes and daily local bond marks. Korea remains open on 22 Dec 2026.')


def build():
    acquire()
    evidence()
    f, bf, sf = panels(quotes(), None, False)
    y, by, sy = panels(None, yields(), True)
    ledger(f, y, sf + sy)
    graph(f, y, bf, by)
    table = c.table(['Median (n) · event / all', *KEYS],
                    [[label, *(f'{marked(obs[k])} / {marked(base[k])}' for k in KEYS)]
                     for label, obs, base in [('FX vs peers, pp', f, bf), ('Local 10y, bp', y, by)]])
    def lagged(series):
        return f'{int(series.gt(0).sum()):,}/{series.count():,}'
    short, month = lagged(f['+5']), lagged(f['+20'])
    short_all, month_all = lagged(bf['+5']), lagged(bf['+20'])
    above = f.loc[f.ma50 == 1, '+20']
    below = f.loc[f.ma50 == 0, '+20']
    body = f"""On 19 Dec Korea’s president argued the BoK should comply with a proposed headquarters move. The dispute was public by 17 Dec. At the 18 Dec ECB fixing, USDKRW was above its 50-fix mean and below its 200-fix mean. No Korean horizon has closed, and no prior case here concerns relocation.

Last mark before each dated report to the 5th, 20th and 60th observations thereafter, counting the report day if quoted. Positive FX means USD/local rose more than the two-peer average. All covers each available country-date from 2000 or first coverage.

{table}

Local FX lagged peers in {short} at +5 vs {short_all} normally, then {month} at +20 vs {month_all}. At +20, median USD/local minus peers was {marked(above)} pp with USD/local above its 50-fix mean and {marked(below)} pp otherwise vs {marked(bf['+20'])} pp overall. Turkey and Indonesia account for seven dates. The [dated cases and outcomes](code/t07_ledger.md) distinguish law changes, personnel moves and failed bids. Turkey and Mexico use maturity proxies. Thailand lacks a timely pre-event bond mark."""
    headline = (f'From the prior ECB fixing, local FX lagged peers in {short} after five fixes '
                f'but only {month} after 20, counting the report date if quoted.')
    caveat = ('Four Turkish and three Indonesian events. The Korean relocation dispute remains open '
              'and has no direct precedent in this list. Report dates can lag the news.')
    base_rate = (f'All completed country-date windows since 2000 or first coverage, '
                 f'{short_all} lagged after five ECB fixes and {month_all} after 20.')
    why = (f'Initial FX weakness appeared in {short} by the fifth fixing vs {short_all} normally. '
           f'Only {month} lagged by the twentieth vs {month_all} normally.')
    c.publish(ID, TITLE, body, headline, len(f), caveat,
              ['USD' + x for x in PEERS] + ['Local government 10y'],
              wanted=['Thai government 10y daily fixes covering the 8 Nov 2024 pre-close.',
                      'Original announcement times, legal texts and a complete pre-2011 dispute archive.'],
              base_rate=base_rate, why_rejected=why)


if __name__ == '__main__':
    build()
