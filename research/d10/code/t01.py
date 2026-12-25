"""D10 §1. Taiwan dates, next US session, then the first separate local close."""
from datetime import datetime, timezone
from hashlib import sha256
import json

import numpy as np
import pandas as pd
import requests

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, record, report_states, states, table
from seoul import build as seoul
from sources import CODE, END, WORK, verify
from t08 import grid_state, jgbs

TOPIC = '01'
TITLE = 'Taiwan sell-offs followed by a US semiconductor rebound'
NAMES = ['TAIEX', 'KOSPI', 'Nikkei', 'USDTWD', 'USDKRW']
KEYS = ['+1', '+2', '+5']
UP, DOWN, FALLS, ALL = 'SOX up', 'SOX down', 'All ≥3% falls', 'All Taiwan dates'
BASE = ('First US close after the Taiwan session, then the first local close strictly after '
        'that US close. Simple % from this local entry to +1 / +2 / +5 subsequent local closes. '
        '+5 is background, not caused by the event. Base uses every Taiwan date with that '
        'endpoint. State ends at the last local close before the Taiwan drop. ')
TWD = 'meiqizhang502-ai/fx-hedge-simulator/c55c494fe1ceadfc2cbc3dbcfb99dd917b82b8a5/'
CBC = 'johncyl0723/taiwan-funding-stress-dashboard/c0808fdee5626efed908c4693c9576d273b0ec10/'
DOCS = {
    'meiqizhang502-ai_data_processed_fx_daily.csv': TWD+'data/processed/fx_daily.csv',
    'meiqizhang502-ai_data_sources.csv': TWD+'data/sources.csv',
    'johncyl0723_public_data_history.json': CBC+'public/data/history.json',
    'johncyl0723_README.md': CBC+'README.md',
}


def taipei():
    """Only labelled central bank USD/TWD closes. No window spans the January gap."""
    dest = WORK/'prior'
    dest.mkdir(exist_ok=True, parents=True)
    receipts = []
    for key, path in DOCS.items():
        local = dest/key
        url = 'https://raw.githubusercontent.com/' + path
        if not local.exists():
            r = requests.get(url, allow_redirects=False, timeout=60,
                             headers={'User-Agent': 'D10-public-research/1.0'})
            assert r.status_code == 200
            local.write_bytes(r.content)
        receipts.append(dict(file=key, url=url, sha256=sha256(local.read_bytes()).hexdigest(),
                             fetched_utc=datetime.fromtimestamp(local.stat().st_mtime,timezone.utc).isoformat(timespec='seconds')))
    file = CODE/'t01_sources.csv'
    if file.exists():
        saved = pd.read_csv(file)
        assert saved[['file','url','sha256']].equals(pd.DataFrame(receipts)[['file','url','sha256']])
    else:
        pd.DataFrame(receipts).to_csv(file, index=False)
    early = pd.read_csv(dest/'meiqizhang502-ai_data_processed_fx_daily.csv',
                        index_col='date', parse_dates=['date']).rate_twd_per_usd
    source = pd.read_csv(dest/'meiqizhang502-ai_data_sources.csv')
    assert source.source_url.str.startswith('https://www.cbc.gov.tw/').all()
    assert len(early) == source.sample_rows.iat[0] == source.sample_rows.iloc[1:].sum()
    assert 'USD/TWD 收盤匯率 | 日 | 央行外匯資訊' in (dest/'johncyl0723_README.md').read_text()
    current = pd.DataFrame(json.loads((dest/'johncyl0723_public_data_history.json').read_text()))
    current.index = pd.to_datetime(current.date)
    recent = current.usdTwd.loc[:END]
    assert early.index.max() == pd.Timestamp('2025-12-31')
    assert recent.index.min() == pd.Timestamp('2026-02-02') and recent.index.max() == END
    for panel in [early, recent]:
        assert panel.index.is_unique and panel.notna().all() and panel.gt(0).all()
        assert price('TAIEX').loc[panel.index[0]:panel.index[-1]].index.isin(panel.index).all()
    return [early, recent]


def timeline():
    """A Taiwan Friday or Saturday can map to a later US day. Do not shift another US session."""
    tw, sox = price('TAIEX'), price('SOX')
    for s in [tw, sox]:
        assert s.tail(3).index.equals(pd.bdate_range('2026-12-21',END))
    assert sox.loc['1999':].index.equals(price('SPX').loc['1999':].index)
    frame = pd.DataFrame({'taiex_pre':tw.shift(), 'taiex_close':tw,
                          'taiex_pct':100*(tw/tw.shift()-1)}).loc['1999':].copy()
    frame['event'] = frame.index
    # A US daytime equity close on calendar date t follows the Asian close on t.
    i = sox.index.searchsorted(frame.index, side='left')
    frame['us_day'] = sox.index[i]
    frame['sox_pre'] = sox.iloc[i-1].values
    frame['sox_close'] = sox.iloc[i].values
    frame['sox_pct'] = 100*(frame.sox_close/frame.sox_pre-1)
    frame['fall'] = frame.taiex_pct.le(-3)
    assert (frame.index <= frame.us_day).all() and (sox.index[i-1] < frame.index).all()
    selected = frame[frame.fall]
    assert len(selected) == 168 and selected.sox_pct.ne(0).all()
    assert selected.us_day.duplicated().sum() == 2
    assert selected.index[-1] == END and selected.sox_pct.iat[-1] > 0
    return frame


def panels(cal, name, blocks, rate):
    """Explicit local grids preserve holidays, unfinished endpoints and missing marks."""
    out = []
    for x in blocks:
        if name == 'Nikkei':
            # Use the same Tokyo trading calendar and missing-observation rules as §8.
            x = x.reindex(rate.index)
            z = grid_state(name, x, rate, 'price')
        else:
            z = states(name, px=x, y2=rate, local=True)
        assert x.index.is_unique and x.index.is_monotonic_increasing
        d = cal.loc[x.index.min():x.index.max()].copy()
        pos = x.index.searchsorted(d.index, side='left') - 1
        pre = z.reindex(d.index-pd.Timedelta(days=1), method='ffill').set_axis(d.index)
        assert (pre.pre.isna() | (pre.pre < d.index)).all()
        assert (pre.pre.dropna().values == x.index[pos[pre.pre.notna()]].values).all()
        d = d.join(pre)
        # Local sessions resume *after* that US close. Ignore the gap to entry.
        i = x.index.searchsorted(d.us_day, side='right')
        assert (x.index[i-1] <= d.us_day).all()
        entries = x.index.to_series().reindex(d.us_day+pd.Timedelta(days=1), method='bfill')
        d['entry'] = entries.values
        assert (d.entry.isna() | (d.entry > d.us_day)).all()
        assert (d.entry.dropna().values == x.index[i[i < len(x)]].values).all()
        d['entry_mark'] = x.reindex(entries).values
        for h in (1, 2, 5):
            d[f'end_{h}'] = x.index.to_series().shift(-h).reindex(entries).values
            d[f'mark_{h}'] = x.shift(-h).reindex(entries).values
            d[f'+{h}'] = (100*(d[f'mark_{h}']/d.entry_mark-1)).round(10)
            ok = d[f'+{h}'].notna()
            assert (d.loc[ok,f'end_{h}'] > d.loc[ok,'entry']).all()
            assert (x.index.get_indexer(d.loc[ok,f'end_{h}']) == i[ok]+h).all()
        d['context'] = d.us_day.dt.strftime('US %d %b %Y') + d.entry.dt.strftime(' · local %d %b %Y')
        out.append(d)
    df = pd.concat(out, verify_integrity=True)
    target = df.loc[END]
    assert target.pre == END-pd.Timedelta(days=1) and pd.isna(target.entry) and target[KEYS].isna().all()
    if name == 'USDTWD':
        assert pd.isna(target.rv)
    history = df.loc[df.index < END]
    assert history.loc[history.fall,KEYS].notna().all().all()
    return history, target


def cuts(z):
    yield UP, z.loc[z.fall & z.sox_pct.gt(0)]
    yield DOWN, z.loc[z.fall & z.sox_pct.lt(0)]
    yield FALLS, z.loc[z.fall]
    yield ALL, z


def calculate():
    cal = timeline()
    krw, ktb = seoul()
    jp = jgbs()['2Y']
    observations = {'TAIEX':[price('TAIEX')], 'KOSPI':[price('KOSPI')],
                    'Nikkei':[price('Nikkei')], 'USDTWD':taipei(), 'USDKRW':[krw]}
    labels = {
        'TAIEX':'TWSE closes, 1999–23 Dec 2026. US 2y.',
        'KOSPI':'KRX closes, 1999–23 Dec 2026. KTB 2y from Mar 2021.',
        'Nikkei':'Tokyo marks on the MoF grid, 1999–23 Dec 2026. JGB 2y and Nikkei futures.',
        'USDTWD':'CBC closes, 4 Jan 2016–31 Dec 2025 and 2 Feb–23 Dec 2026, separate blocks. US 2y.',
        'USDKRW':'BoK Seoul closes, 4 Jan 2010–23 Dec 2026. KTB 2y from Mar 2021.',
    }
    rows, refs, ranked = [], {}, {}
    for name in NAMES:
        rate = ktb if name in ('KOSPI','USDKRW') else jp if name=='Nikkei' else None
        hist, ref = panels(cal, name, observations[name], rate)
        refs[name] = ref
        window = BASE + labels[name]
        for label, sample in cuts(hist):
            if label in (UP, DOWN):
                ranked[name,label] = record(TOPIC, name, sample, ref, KEYS, window,
                                             f'{name} · {label}', base=hist)
            groups = [('All',sample)]
            if name == 'TAIEX':
                groups += [('Rose',sample.loc[sample.w.gt(0)]), ('Fell',sample.loc[sample.w.lt(0)])]
            for prior, group in groups:
                for h in KEYS:
                    v = group[h].dropna()
                    rows.append(dict(asset=name, prior_5=prior, group=label, horizon=h,
                                     n=len(v), up=int(v.gt(0).sum()), down=int(v.lt(0).sum()),
                                     flat=int(v.eq(0).sum()), median=v.median(), window=window))
    report_states(TOPIC, TITLE)
    summary = pd.DataFrame(rows)
    summary.to_csv(CODE/'t01_windows.csv', index=False, float_format='%.10g')
    return summary.set_index(['asset','prior_5','group','horizon']).sort_index(), refs, ranked


def compare(data):
    names = ['All prior weeks', 'Prior 5 sessions up', 'Prior 5 sessions down']
    fig, ax = chart('After a SOX rebound, TAIEX rose about as often as usual',
                    'TAIEX gains from the first Taipei close after the US close to +2 Taipei closes  ·  1999–23 Dec 2026',
                    height=4.15)
    fig.subplots_adjust(left=.075, right=.984, bottom=.21, top=.715)
    pos = np.arange(3)
    for shift, label, colour in [(-1, UP, TEAL), (0, DOWN, BRICK), (1, ALL, NAVY)]:
        obs = [data.loc[('TAIEX',p,label,'+2')] for p in ['All','Rose','Fell']]
        heights = [v.up / v.n for v in obs]
        bars = ax.bar(pos + shift*.264, heights, color=colour, width=.235, label=label)
        for bar, v in zip(bars, obs):
            ax.text(bar.get_x()+bar.get_width()/2, bar.get_height()+.02,
                    f'{int(v.up):,}/{int(v.n):,}', fontsize=8.3, color=colour, ha='center', weight='bold')
    ax.set_ylim(0,.76)
    ax.set_xlim(-.49,2.49)
    ax.set_xticks(pos, names, fontsize=10)
    ax.set_yticks([0,.2,.4,.6],['0%','20%','40%','60%'])
    ax.legend(handles=ax.containers, labels=['TAIEX down ≥3%, then SOX up',
              'TAIEX down ≥3%, then SOX down', 'All Taiwan dates'], loc='lower center',
              bbox_to_anchor=(.5,.99), ncol=3, fontsize=9, columnspacing=2.5)
    finish(fig, TOPIC, 'Five sessions end at the last close before the Taiwan fall. Each bar gives up / observed. '
           'One flat week enters the full base only. Ten of the 14 prior-up SOX rebound cases predate 2010. Sources include TWSE and Yahoo SOX.')


def publish(data, refs, ranked):
    def obs(group, prior='All'):
        return data.loc[('TAIEX',prior,group,'+2')]

    def gains(v):
        return f'{int(v.up):,}/{int(v.n):,}'

    def median(v):
        return fmt(v['median'])+'%'

    def cell(asset, group):
        values = data.loc[(asset,'All',group)].reindex(KEYS)
        ns = list(map(int,values.n))
        counts = ' / '.join(f'{x:,}' for x in ns) if len(set(ns))>1 else f'{ns[0]:,}'
        moves = ' / '.join(fmt(x,3 if asset.startswith('USD') else 2) for x in values['median'])
        return f'{moves}<br>({counts})'

    def description(v):
        return f'{gains(v)} (median {median(v)})'

    hit, miss, all_dates = obs(UP), obs(DOWN), obs(ALL)
    rose, fell = obs(UP, 'Rose'), obs(UP, 'Fell')
    rose_base, fell_base = obs(ALL,'Rose'), obs(ALL,'Fell')
    target = refs['TAIEX']
    panel = table(['Median % (n)', 'Drop → SOX up', 'Drop → SOX down', 'All ≥3% drops', 'All Taiwan dates'],
                  [[a,*[cell(a,g) for g in [UP, DOWN, FALLS, ALL]]] for a in NAMES])
    past = pd.read_csv(CODE/'t01_events.csv')
    group = past.loc[past['sample'].eq('TAIEX · SOX up') & past.w.gt(0)]
    assert len(group) == 14 and group.event.lt('2010').sum() == 10
    assert obs(ALL).n - rose_base.n - fell_base.n == 1
    assert ranked['TAIEX',UP].event.dt.year.max() == 2011
    assert all(len(d)==5 for d in ranked.values())
    nearby = ', '.join(f"{r.event:%Y-%m-%d} {fmt(r['+2'])}%" for _,r in ranked['TAIEX',UP].iterrows())
    start = 'from the first Taipei close after the US close to the second subsequent Taipei close'
    headline = (f'After a ≥3% TAIEX fall and a SOX rise, TAIEX gained in {gains(hit)} cases '
                f'{start}, median {median(hit)}.')
    base = (f'{description(all_dates)} across all Taiwan dates, {description(miss)} after a ≥3% '
            'drop and lower SOX, 1999–23 Dec 2026.')
    caveat = (f'After an up week through the pre-drop close, gains were {description(rose)} '
              f'vs {description(rose_base)} for all prior-up starts. Ten of 14 predate 2010. '
              'The 23 Dec setup still awaits its entry close.')
    rejection = (f'The higher SOX appeared supportive, but Taiwan’s +2 median was '
                 f'{median(hit)} vs {median(miss)} after a lower SOX and {median(all_dates)} on all dates.')
    payload = {'topic':TITLE, 'headline':headline, 'n':int(hit.n), 'base_rate':base,
               'caveat':caveat, 'assets':NAMES, 'as_of':'2026-12-23', 'why_rejected':rejection}
    bullet = (f'**Taiwan** · After a ≥3% TAIEX fall and a higher SOX, TAIEX rose {description(rose)} '
              f'from the first subsequent Taipei close to +2 closes when the prior week was up, '
              f'vs {description(rose_base)} on all prior-up starts. Ten of 14 predate 2010.')
    section = [
        '## 1. Taiwan · sharp falls followed by a higher SOX',
        f'**TAIEX {fmt(target.taiex_pct)}%, then SOX {fmt(target.sox_pct)}% on 23 Dec.** '
        f'The first subsequent Asian close was still ahead at the cutoff. From that entry to +2 Taipei closes, '
        f'TAIEX gained in {gains(hit)} prior cases vs {gains(miss)} after a lower SOX and {gains(all_dates)} on all starts.',
        '1999–23 Dec 2026. Pair each TAIEX fall ≥3% with the next US session, usually the same calendar date. '
        'Measure from the first local close after that US close to **+1 / +2 / +5** further local closes. '
        'The initial overnight move is excluded. One n covers all three horizons unless shown separately. '
        '+5 is background, not caused by the event.',
        panel,
        f'**Before the drop.** TAIEX rose {fmt(target.w,2,False)}% in five sessions to 22 Dec. '
        f'In the SOX-up group, +2 gains after up weeks were {description(rose)} vs {description(rose_base)} '
        f'for all up weeks. After down weeks they were {description(fell)} vs {description(fell_base)}. '
        'Ten of the 14 prior-up cases predate 2010.',
        f'**Five closest TAIEX drops with a higher SOX**, entry to +2 Taipei closes in rank order — {nearby}. '
        '[All pre-event splits and nearest five](code/t01_states.md) include Nikkei leveraged funds where reported.',
        '![TAIEX gains over two closes after local entry, by the prior week](charts/t01.png)',
        '[Counts and windows](code/t01_windows.csv) · [Index marks](code/README.md) · [Taipei FX](code/t01_sources.csv) '
        '· [Seoul FX and 2y](code/seoul_sources.csv) · [Tokyo 2y](code/t08_sources.csv). '
        'Dates can overlap. Two pairs of drops shared a US close. Local FX starts in 2016 for TWD and 2010 for KRW. '
        'The January 2026 TWD gap breaks the series and leaves current relative volatility unknown. '
        'Taiwan uses US 2y. Tokyo uses MoF sessions. **Sources wanted** — earlier local FX closes, January 2026 TWD and Taiwan 2y history.',
    ]
    for ext, body in [('md','\n\n'.join(section)),('bullet',bullet),
                      ('json',json.dumps(payload,ensure_ascii=False,indent=2,allow_nan=False))]:
        (WORK/f't01.{ext}').write_text(body+'\n')


if __name__=='__main__':
    verify()
    data, refs, ranked = calculate()
    compare(data)
    publish(data, refs, ranked)
