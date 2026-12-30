"""Singapore core CPI. Run from research/d10 after shared sources, markets and C12 setup."""
import json
from zipfile import ZipFile

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import BRICK, GREY, NAVY, TEAL, finish, fmt, record, report_states, states, table
from sources import CACHE, CODE, END, WORK
from t09_inputs import BIS, ROOT, acquire, read, releases, sgs, tape

FIELDS = ['H1','D0','D1','D2']
WINDOW = ('23 Aug 2022–23 Dec 2026 core CPI releases. Cumulative spot bp from the last completed '
          'minute before 13:00 Singapore to 14:00 (H1), 17:00 New York that date (D0) '
          'and the next two NY session closes (D1, D2). All CPI dates form the base. '
          'Price state through the preceding 17:00 NY close. SGS 2y through that date. '
          'No SGD contract in the CFTC TFF files.')
USD, SGD = 'USDSGD', 'SGD basket'


def january(z):
    decisions = pd.read_csv(ROOT/'decisions.csv', parse_dates=['date']).set_index('date')
    jan = decisions[(decisions.index.month==1) & (decisions.index>=z.index[0])
                    & (decisions.index<=END)][['slope_change','off_cycle','statement_url']].copy()
    jan['event'] = [z.index[z.index<day][-1] for day in jan.index]
    jan = jan.join(z[['reference','core_yoy','kind','comparison','source','surprise_pp']],on='event')
    assert jan.event.tolist() == list(pd.to_datetime(['2024-01-23','2025-01-23','2026-01-23']))
    assert jan.slope_change.tolist() == ['none','decrease','none']
    assert jan.surprise_pp.isna().all() and jan.comparison.count()==1
    assert jan.core_yoy.iloc[-1]==jan.comparison.iloc[-1]
    schedule = read('schedule.json')['groups']['sg_cpi']
    assert schedule['time_sgt']=='13:00' and any(v['date']=='2027-01-25' and v['status']=='expected'
                                                for v in schedule['dates'])
    deadline, = [e for e in read('mas_next.json')['events'] if e['concept']=='rate_decision']
    assert deadline['date']=='2027-01-29' and 'no later' in deadline['name']
    jan.to_csv(CODE/'t09_january.csv')


def make_states(prices, rel, z):
    for year in range(2022,2027):
        with ZipFile(CACHE/f'tff{year}.zip') as arc:
            source = arc.read(arc.namelist()[0]).upper()
            assert b'SINGAPORE' not in source and b'SGD' not in source
    y = sgs()
    events = {}
    for asset in prices:
        x = prices[asset]
        state = states(asset, px=x, y2=y, local=False)
        pre = x.index.to_series().shift().loc[z.index]
        d = state.loc[pre].set_axis(z.index).join(z).join(rel[asset])
        d['event'] = z.index
        d['context'] = d.source.replace('', 'Ordinary CPI')
        for n in (1,2):
            d[f'end_{n}'] = x.index.to_series().shift(-n).loc[z.index]
        assert d.pre.lt(d.event).all() and d.ydate.le(d.pre).all()
        assert d.iloc[-1].pre==pd.Timestamp('2026-12-22')
        assert d.iloc[-1][['D1','D2']].isna().all() and d.iloc[:-1][FIELDS].notna().all().all()
        assert d.net.isna().all()
        events[asset] = d
        prior_press = z.kind.eq('Press estimate') & z.gap_pp.gt(0) & (z.index<END)
        for label, mask in [('All core CPI dates',z.core_yoy.notna()),
                            ('Identified press polls',z.kind.eq('Poll')),
                            ('Prior releases above press estimates',prior_press)]:
            record('09', asset, d[mask], state.loc[pre.loc[END]], FIELDS, WINDOW, asset+' · '+label, base=d)
    report_states('09', 'Singapore core CPI')
    return events


def impressions(z, r):
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.25))
    fig.subplots_adjust(left=.082,right=.976,top=.709,bottom=.239,wspace=.27)
    fig.text(.034,.968,'SGD moved little in the first hour on 23 December',
             weight='bold',va='top',fontsize=14)
    fig.text(.034,.883,'53 releases, 23 Aug 2022–23 Dec 2026  ·  Both axes in spot bp since just before 13:00 Singapore',
             color=GREY,va='top',fontsize=9.5)
    session = z.index==END
    polls = z.kind.eq('Poll')
    te = z.kind.eq('Consensus')
    est = z.kind.eq('Press estimate') & z.gap_pp.gt(0) & ~session
    other = ~(polls | te | est | session)
    assert [int(g.sum()) for g in [other,polls,te,est,session]] == [46,2,1,3,1]
    for ax,h,label in zip(axes,['H1','D0'],['By 14:00 Singapore','By 17:00 New York on release day']):
        ax.set_title(label,fontsize=10.2,loc='left',pad=9)
        ax.axhline(0,color='#a5b3c1',lw=.85,zorder=0)
        ax.axvline(0,color='#a5b3c1',lw=.85,zorder=0)
        for group, color, symbol, size, legend in [
            (other,'#beccd7','o',26,'Other dates (46)'),
            (polls,NAVY,'s',56,'Named poll (2)'),
            (te,'#9c7637','^',68,'TE consensus (1)'),
            (est,TEAL,'D',56,'Above press estimate (3 prior)'),
            (session,BRICK,'*',215,'23 Dec (1)')]:
            xv, yv = r[USD].loc[group,h], r[SGD].loc[group,h]
            ax.scatter(xv, yv, color=color, edgecolors='white', linewidths=.7,
                       s=size, marker=symbol, label=legend)
        ax.set_xlabel('USDSGD ↑ = weaker SGD',fontsize=9)
        ax.set_ylabel('SGD basket ↑ = stronger SGD',fontsize=9)
        ax.tick_params(labelsize=8.5)
        ax.margins(.1)
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='center',bbox_to_anchor=(.52,.121),ncol=5,handletextpad=.32,
               columnspacing=1.05,fontsize=8.4,frameon=False)
    finish(fig,'09','OANDA and Yahoo. BIS 2020–22 trade weights on six partners, rescaled to 100%. '
           'Two green diamonds overlap at 14:00. Both 23 Dec points overlap at the NY close.')


def ordinary(z, rel):
    above = z.kind.eq('Press estimate') & z.gap_pp.gt(0)
    rows = []
    for asset in (USD, SGD):
        for label, mask in [('Prior above press estimates',above & (z.index<END)),
                            ('Other releases',~above),('All CPI',z.core_yoy.notna())]:
            data = rel[asset].loc[mask]
            def item(h):
                x = data[h].dropna()
                return f'{int(x.gt(0).sum())}/{len(x)} · {fmt(x.median(),1)} · {fmt(x.abs().median(),1,False)}'
            rows.append([asset+' · '+label]+[item(h) for h in FIELDS])
    return table(['Up / n · median · median absolute move','H1','D0','D1','D2'],rows)


def release_ledger(z, rel, weights, coverage):
    panel = pd.concat([z]+[rel[a].add_prefix(a.replace(' ','_')+'_') for a in (USD,SGD)],axis=1)
    panel.to_csv(CODE/'t09_releases.csv', float_format='%.10g')
    def moves(v):
        return ' / '.join(fmt(x,1) for x in v)
    rows = []
    for dt,v in z[z.comparison.notna()].iterrows():
        rows.append([str(dt.date()), v.source, v.kind, f'{v.core_yoy:.1f} / {v.comparison:.1f}',
                     fmt(v.gap_pp,1), fmt(v.z,2), moves(rel[USD].loc[dt]), moves(rel[SGD].loc[dt])])
    rows.append(['All releases','53 / 53 / 52 / 52','Median','','','',moves(rel[USD].median()),moves(rel[SGD].median())])
    group = table(['Date','Source','Type','YoY / comparator %','Gap pp','z','USDSGD','SGD basket'],rows)
    weights_text = ', '.join(f'{n} {weights[k]*100:.2f}%' for k,n in
                             [('CN','CNH'),('US','USD'),('XM','EUR'),('JP','JPY'),('CH','CHF'),('TH','THB')])
    audit = [
        '# 09 · Singapore release comparisons',
        '[Scan](../stands_out.md) · [All 53 releases](t09_releases.csv) · [Underlying quotes](t09_marks.csv) · '
        '[January decisions](t09_january.csv) · [Receipts](t09_sources.csv) · [State splits](t09_states.md)',
        WINDOW+' Numbers below are ordered H1 / D0 / D1 / D2. A positive basket return means stronger SGD. '
        'The 23 Dec forward closes are pending.',
        group,
        '## Other releases versus all dates',
        'Same cumulative clocks and bp as above. Other releases exclude the four observations above a dated '
        'press estimate, including 23 Dec 2026. Unknown poll outcomes remain in this ordinary group. '
        'The prior group excludes 23 Dec 2026. All dates include it up to D0.',
        ordinary(z,rel),
        '## Which comparisons qualify',
        'D06 t08 at c1de7ec supplies dates and first reports through November. Only the dated comparisons '
        'above are used. Calendar forecasts and previous prints are excluded. The 13:00 clock follows the '
        'calendar and AsiaDecoded schedule. It is assumed on the August and September 2026 releases.',
        'FastBull 3834658 explicitly cites a Reuters survey. CNA on 24 Sep 2026 says the 23 Sep release matched '
        'a Bloomberg survey, which takes precedence over a conflicting unattributed headline. '
        'Matches are equal at published precision. Four further Reuters matches lack explicit survey attribution. '
        'Sina and FastBull publish separate estimates without identifying a panel. Sign-only reports supply no level.',
        'Trading Economics (TE) at 04:43 UTC on 23 Oct reported a 2.3% consensus separately from its 2.4% forecast. '
        'At 00:15 UTC on 23 Dec it showed a blank consensus and a 1.6% forecast. Only the two named surveys and '
        'October’s published consensus enter the core YoY surprise series. Divide actual minus consensus by the '
        'sample standard deviation of earlier comparable surprises. October alone has two prior errors, making '
        'its scale unstable. No current consensus z is available. Every other gap is a reported comparison only.',
        '## Price construction',
        f'The [BIS broad EER workbook]({BIS}), SG row for 2020–22, assigns {coverage:.2f}% to the six partners. '
        f'Renormalised weights are {weights_text}. Use the geometric mean of units of each partner per SGD, '
        'with offshore CNH for mainland trade. This fixed proxy excludes Malaysia, Taiwan and Korea and cannot '
        'reproduce confidential MAS weights.',
        'OANDA supplies minute and daily bars through November 2026. Use the last completed minute by 13:00 and '
        '14:00. A missing minute can leave the THB or CHF quote up to four minutes old. The marks file reports '
        'each lag. December uses Yahoo hourly bars ending 17:00 New York, with 16:59 NY one-minute bar for the '
        '23 Dec close and 12:59 / 13:59 Singapore minute bars for the reaction. No missing 22–23 Dec close. '
        'The 52 overlapping USD observations match D06’s independent minute-based H1 and D0 reconstruction.',
        '## January policy',
        'Take the last release strictly before each January announcement within the observed CPI calendar. '
        'Both 2024 and 2025 lack a verified poll. The 23 Jan 2026 release matched a Reuters '
        'forecast. No conditional frequency can be measured. One of three statements reduced the slope. '
        'AsiaDecoded expects 25 Jan 2027 for December CPI. The MAS advance calendar mirror gives 29 Jan as '
        'the latest possible statement date. These dates do not establish the final ordering.',
    ]
    (CODE/'t09_comparisons.md').write_text('\n\n'.join(audit)+'\n')


def report(z, r, events):
    prior = z.kind.eq('Press estimate') & z.gap_pp.gt(0) & (z.index<END)
    assert prior.sum()==3
    def both(u,s):
        return ' / '.join(fmt(x,1) for x in (u,s))
    rows = []
    for date, label in [('2025-12-23','Reuters poll · 23 Dec 25 · −0.1 pp'),
                        ('2026-09-23','Bloomberg poll · 23 Sep 26 · flat'),
                        ('2026-10-23','TE consensus · 23 Oct 26 · −0.3 pp'),
                        ('2026-12-23','**FastBull · 23 Dec 26 · +0.2 pp**')]:
        rows.append([label]+[both(r[USD].loc[date,h],r[SGD].loc[date,h]) for h in FIELDS])
    for label,mask in [('Above press estimate · prior 3',prior),('All CPI · 53, then 52',z.core_yoy.notna())]:
        med = [r[a].loc[mask].median() for a in (USD,SGD)]
        rows.append([label+' · median']+[both(med[0][h],med[1][h]) for h in FIELDS])
        counts = [r[a].loc[mask].gt(0).sum() for a in (USD,SGD)]
        rows.append([label+' · up count']+[f'{counts[0][h]} / {counts[1][h]}' for h in FIELDS])
        size = [r[a].loc[mask].abs().median() for a in (USD,SGD)]
        rows.append([label+' · median absolute move']+[both(size[0][h],size[1][h]).replace('+','') for h in FIELDS])
    tbl = table(['USDSGD / SGD basket · bp','First hour','D0','+1','+2'],rows)
    d = events[USD]
    u,l = d[d.w>0],d[d.w<0]
    name = 'Singapore core CPI and SGD'
    intro = ('**SGD gained just 0.9 bp against the basket in the first hour and 8.7 bp by the NY close.** '
             'On 23 Dec FastBull reported November core CPI at 1.9% YoY against a 1.7% estimate. '
             'Headline CPI also beat. Neither identified survey showed a beat. Trading Economics (TE) '
             'had no 23 Dec consensus, so the current surprise cannot be standardised.')
    window = ('From just before 13:00 SGT to 14:00, 17:00 NY that date and the next two NY closes, cumulative. '
              '23 Aug 2022–23 Dec 2026. Higher USDSGD means weaker SGD, higher basket means stronger SGD. '
              'The last two horizons exclude 23 Dec.')
    note = (f'**Pre-event.** After a five-session USDSGD rise / fall through the prior NY close, median D0 was '
            f'{fmt(u.D0.median(),1)} ({len(u)}) / {fmt(l.D0.median(),1)} ({len(l)}) bp vs {fmt(d.D0.median(),1)} '
            f'({len(d)}) overall. [All pre-event splits and nearest five](code/t09_states.md). No SGD TFF series.')
    jan = ('**January MAS.** No verified last-print beat to test. The slope changed in 1/3 statements during coverage '
           '(cut in 2025). No verified January 2024 or 2025 poll. January 2026 matched a Reuters forecast. '
           'Another CPI is expected 25 Jan 2027, with MAS due by 29 Jan. The 23 Dec print may be superseded.')
    sources = ('[Poll ledger, ordinary dates and clocks](code/t09_comparisons.md) · [Sources](code/t09_sources.csv). '
               'Six partners cover 50.0% of BIS 2020–22 trade weights, omitting MYR, TWD and KRW. '
               '**Sources wanted** include a dated MAS or press poll history, especially January and 23 Dec, '
               'and synchronised quotes for omitted partners.')
    (WORK/'t09.md').write_text('\n\n'.join(['## 9. '+name,intro,window,tbl,note,jan,
                                        '![SGD on Singapore core CPI days](charts/t09.png)',sources])+'\n')
    item = dict(topic=name,headline=('On 23 Dec, core CPI was 1.9% vs a 1.7% FastBull estimate. '
                    'The SGD basket rose 0.9 bp in the hour from 13:00 SGT and 8.7 bp by 17:00 NY.'),
                n=1,base_rate=('Median −0.2 bp in the first hour and −1.6 bp by 17:00 NY '
                               'over all 53 releases since August 2022.'),
                caveat=('No named poll for 23 Dec. Six currencies cover half the BIS weight. '
                        'The January slope changed once in three decisions, with no verified preceding poll beat.'),
                assets=['USDSGD','SGD basket'],as_of=str(END.date()),why_rejected=(
                    'The basket was higher at the second subsequent NY close after all three prior beats against press estimates, '
                    'vs 32/52 releases. Neither named poll showed a beat. No January decision had a verified '
                    'final-print beat in this sample.'))
    (WORK/'t09.json').write_text(json.dumps(item,ensure_ascii=False,indent=2)+'\n')


if __name__ == '__main__':
    acquire()
    releases_df, original = releases()
    january(releases_df)
    px, reactions, w, share = tape(releases_df,original)
    frames = make_states(px,reactions,releases_df)
    release_ledger(releases_df,reactions,w,share)
    impressions(releases_df,reactions)
    report(releases_df,reactions,frames)
