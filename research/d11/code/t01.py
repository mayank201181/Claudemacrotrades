"""D11.1 • US statutory approval or Federal Register issue → first Chinese action.

The two input calendars are manual readings of the dated records in t01_sources.csv.
C12 states and matching use the last close preceding the *Chinese* announcement.
No US-action returns are computed. Run from research/d11 after markets.py.
"""
import json
import numpy as np
import pandas as pd

from common import (price, states, record, report_states, fmt, table, chart,
                    finish, NAVY, TEAL, BRICK, GREY)
from sources import CODE, WORK, END, OUTPUT, verify

TITLE = 'China’s response to US technology restrictions'
FIELDS = ['D0', '+1', '+2']
ASSETS = ['SOX', 'TAIEX', 'KOSPI', 'HSCEI', 'USDCNH']
# Indicative regular closing cuts, China local time, used only to locate the
# Asian session. US closes follow all the Beijing observations on the same day.
CUTS = dict(TAIEX='13:30', KOSPI='14:30', HSCEI='16:00', SOX='24:00', USDCNH='24:00')
START = pd.Timestamp('2018-01-01')
WINDOW = ('1 Jan 2018–24 Dec 2026. Last close before the Chinese action → first '
          'affected close (D0), then one / two further own closes, cumulative %. '
          'All comparable dates use the same 1 / 2 / 3-close distances inside the calendar year.')
FORM = {'All':'All', 'Flag':'Flagged', 'Other':'Short / unclear'}


def dated():
    us = pd.read_csv(CODE/'t01_us.csv', parse_dates=['final', 'known'], keep_default_na=False)
    cn = pd.read_csv(CODE/'t01_china.csv', parse_dates=['event'], keep_default_na=False)
    receipts = pd.read_csv(CODE/'t01_sources.csv').set_index('key', verify_integrity=True)
    for frame in [us, cn]:
        for key in frame.sources:
            assert set(key.split()).issubset(receipts.index), key
    assert us.final.between(START, END).all() and cn.event.between(START, END).all()
    assert cn.event.is_unique and cn.event.is_monotonic_increasing
    us['known'] = pd.to_datetime(us.known, errors='coerce')
    us['days_public'] = (us.final - us.known).dt.days.astype('Int64')
    assert us.days_public.dropna().ge(0).all()
    us['group'] = np.where(us.days_public.fillna(0) >= 7, 'Flag', 'Other')
    us['cut'] = us.final + pd.Timedelta(days=90)
    us['completed'] = us.cut <= END
    # Exclude same-date ties. Count only *later*
    # Chinese dates, so an announcement preceding publication is never a lag.
    after = pd.merge_asof(us.sort_values('final'), cn.drop(columns='sources'),
                          left_on='final', right_on='event', direction='forward',
                          allow_exact_matches=False, tolerance=pd.Timedelta(days=90))
    after['lag'] = (after.event - after.final).dt.days.astype('Int64')
    after['status'] = np.select([after.event.notna(),after.completed],
                                ['Matched','None found ≤90d'], default='Open')
    assert after.lag.dropna().between(1, 90).all()
    after.to_csv(CODE/'t01_pairs.csv', index=False, date_format='%Y-%m-%d')
    return after, cn


def starts(asset, x):
    """One position per observed session. Never delete a missing return before shifting."""
    assert x.reindex(pd.date_range('2026-12-22', END)).notna().all()
    missing = OUTPUT/f'{asset}_blank.csv'
    if missing.exists():
        gaps = pd.read_csv(missing, parse_dates=['date'])
        assert gaps.empty or gaps.date.max() < START
    dates = x.index.to_series()
    out = pd.DataFrame(index=x.index)
    for n, field in enumerate(FIELDS, 1):
        exit_date = dates.shift(-n)
        out['end_'+field] = exit_date
        out[field] = (100*(x.shift(-n)/x-1)).where(exit_date.dt.year == dates.dt.year)
    return out


def study(pairs, cn):
    hits = pairs.loc[pairs.event.notna()]
    active = cn.copy()
    panels, full = {}, []
    for asset in ASSETS:
        x = price(asset)
        z = states(asset, px=x)
        windows = starts(asset, x)
        base = windows[windows.index >= START]
        snapshots = []
        for a in active.itertuples():
            # Date-only entries use a stated approximation. Weekend dates are
            # insensitive to the clock. The evidence column separates the two.
            shift = int(a.beijing >= CUTS[asset])
            i = x.index.searchsorted(a.event + pd.Timedelta(days=shift)) - 1
            pre = x.index[i]
            assert x.index[i+3] <= END and x.index[i+3].year == pre.year
            assert x.index[i+1] >= a.event and pre <= a.event
            obs = z.loc[pre].to_dict() | windows.loc[pre].to_dict()
            for group in FORM:
                match = hits.loc[hits.event==a.event]
                obs[group] = bool(len(match)) if group=='All' else group in set(match.group)
            snapshots.append(obs | dict(event=a.event,context=a.action,beijing=a.beijing,
                                         time_basis=a.time_basis,links=len(match)))
        all_actions = pd.DataFrame(snapshots)
        df = all_actions.loc[all_actions.All].copy()
        all_actions['asset'] = asset
        full.append(all_actions)
        assert df[FIELDS].notna().all().all() and df.pre.is_unique
        record('01',asset,df,z.iloc[-1],FIELDS,WINDOW+' '+(
            'New York 17:00. CFTC CNH is intermittent.' if asset=='USDCNH' else
            'Local index close. No direct financial-futures series.'
        ),base=base.join(z))
        panels[asset] = df, base
    report_states('01',TITLE)
    all_actions = pd.concat(full, ignore_index=True)
    columns = ['asset','event','context','beijing','time_basis','links','pre',
               'end_D0','end_+1','end_+2','D0','+1','+2']
    all_actions[columns].to_csv(CODE/'t01_actions.csv',index=False,date_format='%Y-%m-%d',
                                float_format='%.10g')
    return panels, all_actions


def med(v):
    v=v.dropna()
    return f'{fmt(v.median())} ({len(v):,})'


def relative(frame, key, base):
    return med(frame[key])+' / '+med(base[key])


def action_counts(frame):
    complete = frame.loc[frame.completed]
    dates = complete.event.dropna()
    return f'{len(dates)}/{len(complete)}',len(dates.unique())


def lag_label(frame):
    matched = frame.loc[frame.completed,'lag'].dropna()
    return f'{matched.median():g} (n={len(matched)})'


def ledger(pairs, cn, panels, all_actions):
    all_count, _ = action_counts(pairs)
    sections = ['# When did China act?', '[Scan](../stands_out.md) · [US issue dates](t01_us.csv) · '
                '[Chinese actions and clocks](t01_china.csv) · [Source receipts](t01_sources.csv) · '
                '[Matched records](t01_pairs.csv) · [Splits and five nearest](t01_states.md)',
                '## Counting rules',
                'A US restriction enters on statutory approval or the printed Federal Register issue date, '
                'including binding interim final rules. Same-package documents on one issue date count once. '
                'The 19 and 25 October 2023 issues are separate. Public inspection, a proposal, a prior vote or a report '
                'can start the notice period only. **Flagged** means public evidence of the specific action ≥7 '
                'calendar days before finality. Shorter notice or no identified advance report goes in the '
                'other group. The flag measures documented lead time. It cannot establish what was priced.',
                'Use the first later Beijing announcement date through calendar day 90. An open case has '
                'less than 90 days of observation at 24 Dec. No match means none found in this screen. '
                'The tally covers final controls on access to computing, chips, software, equipment and '
                'connected technology, including named end users, procurement and investment. It omits '
                'licence anecdotes, threats, proposals, non-binding votes, standalone tariff changes, '
                'technical corrections, pure easing and unrelated sanctions. [D07](https://github.com/mayank201181/Claudemacrotrades/blob/f580dbf56997dcdec98ad019a99623f5df4f688e/research/d07/code/t02_calendar.csv) and [D08](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/code/t04_calendar.csv) supplied the starting '
                'inventory. A manual public-archive search cannot establish complete coverage. The 2019 Huawei '
                'additions enter despite a simultaneous licence extension. FR 2020-10614 extended '
                'a licence, while the separate 2020-10856 tightened the foreign direct product rule.',
                'BIS Unverified List (UVL) additions enter because they suspend licence exceptions for '
                'controlled exports, including technology. Count a Chinese addition once per rule, even '
                'if the rule also removes names. A listing can target diversion to a third country. '
                'A separate Entity List or tax rule on the same day remains a different restriction. '
                'For instance, on 23 Oct 2024, the §48D semiconductor capacity clawback and an electronics '
                'listing share a later Chinese date. The surveillance-technology securities rule uses its '
                '16 Feb 2022 publication, with the June 2021 executive order as advance notice.',
                'The **9 Oct 2025** US listing and Chinese rare-earth measures share a date. '
                'Their order is uncertain, so the latter does not count against that listing. '
                'The enacted [FY26 NDAA, §8521](https://github.com/wordstodata/words-to-data/blob/40c023978a1be7a773e382c297896ff2a05d548e/tests/test_data/congress_client_cache/bill/119/s/1071/public_law.xml) '
                'gives 18 Dec 2025 as the approval date. Its legislative history dates House passage of the '
                'amended text to 10 Dec. The 19 Dec Reuters report came later.',
                'The FY24 NDAA enters for its §805 ban on procurement of technology from listed Chinese '
                'military companies. The FY21 NDAA passed over a veto, outside the signature rule. '
                'FY22 §851 delayed the printed circuit board ban. The source ledger retains both acts.',
                'The Chinese screen includes implemented list rules, actual listings with a US trade or technology '
                'link, strategic technology or material controls, US chip-related investigations, enforcement and '
                'a formal chip dispute. It excludes rhetoric, unrelated Taiwan arms and human-rights disputes, '
                'and trade measures confined to unrelated goods. Some measures directly answered tariffs or had '
                'no identifiable US trigger. Pairing by date alone cannot establish what prompted them.',
                'Chinese cross-checks include [China-TIES and wire identifiers](t01_sources.csv). The '
                '16 Jan 2025 chip subsidy headline describes industry complaints, with case opening '
                'still conditional in the Chinese account. The 13 Sep anti-dumping filing qualifies. '
                'The public list compilation includes defence names. A response reported solely '
                'as a Taiwan arms dispute falls outside the screen. The remaining names may also '
                'reflect defence policy.',
                '## Two clocks that change the reading',
                'The graphite announcement on **20 Oct 2023** followed the 19 Oct Biren listing, yet preceded '
                'the printed advanced-chip rules on 25 Oct. The **3 Dec 2024** Chinese ban on mineral exports to the US followed '
                'the 2 Dec HBM announcement but preceded its 5 Dec publication. The first later action for '
                'that issue is the Nvidia investigation. These timing coincidences do not reassign motive.',
                'FinancialJuice records a House vote on 21 Dec ET (9903689), conditional language from Beijing '
                'on 22 Dec Beijing time (9904168), possible rare-earth measures on 23 Dec (9905829), '
                'and a truce extension on 24 Dec (9907048). The NBC report at 12:42 ET on 24 Dec (9907605) '
                'says the president intends to sign. No confirmed signature or new restriction from these '
                'reports enters the calendar. The 22 Dec Entity List issue is a separate final rule.',
                '## Calendar days from finality to first subsequent action',
                'Only complete 90-day windows enter the proportions. Each action counts once in the '
                'market table even if several restrictions map to it. One action can occur in both notice groups. '
                'The median lag counts calendar days from US finality to the first later Chinese announcement, '
                'among matches within 90 days only. Unmatched cases have no observed lag.']
    rates=[]
    for key,name in FORM.items():
        sub=pairs if key=='All' else pairs[pairs.group==key]
        count,n=action_counts(sub)
        rates.append([name,count,all_count,lag_label(sub),lag_label(pairs),n,len(sub[~sub.completed])])
    sections.append(table(['Notice','Matched ≤90d','All complete','Median days','All matched',
                           'Unique dates in matches','Open windows'], rates))
    for group in ('Flag','Other'):
        sections.append('### '+FORM[group])
        rows=[]
        for r in pairs[pairs.group==group].itertuples():
            result=r.status if pd.isna(r.event) else f'{r.event.date()} · {r.action}'
            info=(str(r.lag) if pd.notna(r.lag) else
                  ('through '+str(r.cut.date()) if not r.completed else '—'))
            rows.append([r.final.date(),r.documents,r.name,
                         str(r.days_public) if pd.notna(r.days_public) else '—',result,info])
        sections.append(table(['Final','US record','Measure','Notice days','First Chinese date / status','Lag days or cutoff'],rows))
    sections += ['## Returns on distinct Chinese announcement dates', WINDOW,
                 'Cells show the median % (n) for affected dates / all eligible dates. All-date samples include '
                 'the events. The grouped rows deduplicate within each group. Omit year-crossing starts at each '
                 'benchmark horizon since no matched window spans year-end.']
    rows=[]
    for asset,(df,base) in panels.items():
        for group in FORM:
            s=df.loc[df[group]]
            rows.append([asset,FORM[group],*[relative(s,k,base) for k in FIELDS]])
    sections.append(table(['Asset','US notice','D0','+1','+2'],rows))
    sections += ['## Last pre-announcement close and subsequent moves',
                 'Beijing dates. Each asset cell gives **pre close date → D0 / +1 / +2** in cumulative %. '
                 'The [machine-readable ledger](t01_actions.csv) prints every exit. The Links column counts US actions '
                 'for which this was the first measure within 90 days. Zero-link dates are included only '
                 'for completeness. Some individual paths share the same session. An archived time is '
                 'when coverage was visible in a dated public snapshot. It can lag the actual '
                 'announcement, particularly across local closes. A day-only weekday uses a noon Beijing '
                 'proxy. The Asian cut is 13:30 Taipei, 14:30 Beijing for Seoul, 16:00 Hong Kong. '
                 'The US cash and 17:00 New York FX marks follow those headlines.']
    rows=[]
    for r in cn.itertuples():
        data=[]
        for asset,(df,_) in panels.items():
            obs=all_actions.loc[(all_actions.event==r.event)&(all_actions.asset==asset)].iloc[0]
            data.append(f'{obs.pre.date()} → '+' / '.join(fmt(obs[h]) for h in FIELDS))
        rows.append([r.event.date(),r.action+' · '+r.time_basis,obs.links,*data])
    sections.append(table(['Date','China measure · clock','Links',*ASSETS],rows))
    (CODE/'t01_ledger.md').write_text('\n\n'.join(sections)+'\n')


def draw(panels):
    fig, ax = chart('The yuan usually strengthened after China acted',
                    'Last pre-announcement close → D0 and one / two further closes   ·   Median cumulative %',
                    height=5.1)
    fig.subplots_adjust(top=.735, bottom=.232, left=.08)
    x = np.arange(len(ASSETS))
    for i, (key, color) in enumerate(zip(FIELDS,(NAVY,TEAL,BRICK))):
        vals=[s[key].median() for s,_ in panels.values()]
        base=[b[key].median() for _,b in panels.values()]
        loc=x+(i-1)*.24
        ax.bar(loc,vals,width=.21,color=color,label=key,zorder=2)
        ax.scatter(loc,base,s=77,marker='_',linewidths=5,c='white',zorder=3)
        ax.scatter(loc,base,s=77,marker='_',linewidths=2,c='#162230',zorder=4,
                   label='All eligible dates' if i==2 else None)
    ax.axhline(0,color=GREY,lw=.8)
    ax.set_ylabel('Median return (%)')
    ax.set_xticks(x,[a+'\n'+ ' / '.join(f'{b[k].count():,}' for k in FIELDS)
                     for a,(_,b) in panels.items()],fontsize=8.2)
    ax.tick_params(axis='x',pad=9)
    ax.legend(ncol=4,loc='lower center',bbox_to_anchor=(.5,1.01),borderaxespad=0)
    n=len(panels['SOX'][0])
    finish(fig,'01',f'2018–24 Dec 2026. Bars use {n} distinct dates, ticks all same-year starts (n below each market, D0 / +1 / +2). '
           'A higher USDCNH means a weaker yuan. Announcement clocks include proxies. Shared dates do not identify causation.')



def publish(pairs, panels):
    x, b = panels['USDCNH']
    k = '+2'
    n = len(x)
    hits = f'{int(x[k].gt(0).sum())}/{n}'
    control = f'{int(b[k].gt(0).sum()):,}/{b[k].count():,}'
    rates = [action_counts(pairs if key=='All' else pairs[pairs.group==key])[0] for key in FORM]
    opens = pairs.loc[~pairs.completed]
    assert opens.status.eq('Open').all()
    assert not x.net.notna().any()
    timing = (f'China announced a measure within 90 calendar days of **{rates[0]}** completed windows '
              f'from US signing or publication. With ≥7 days of documented notice, the count was '
              f'{rates[1]} vs {rates[2]} with shorter or unclear notice. Median days to the first action '
              f'among matches were {lag_label(pairs[pairs.group=="Flag"])} vs '
              f'{lag_label(pairs[pairs.group=="Other"])} and {lag_label(pairs)} overall. '
              f'{len(opens)} windows remain open. Several restrictions share a response date. '
              'Some measures answered tariffs.')
    rows = [[a, *[relative(d,h,base) for h in FIELDS]] for a,(d,base) in panels.items()]
    sox, full = panels['SOX']
    now = states('SOX').ma200
    assert now.iloc[-1] == 0
    def block(above):
        a = sox.loc[sox.ma200==above,k]
        c = full.loc[now.reindex(full.index).eq(above),k]
        return f'{fmt(a.median())}% (n={len(a)}) vs {fmt(c.median())}% (n={c.count():,})'
    prior = ('**SOX through +2.** From a pre-announcement close at or below the 200-session mean, '
             f'as on 24 Dec, {block(0)} on all such starts. Above it, {block(1)}. '
             'No matched date had a fresh direct CFTC leveraged-funds observation. '
             '[All splits and nearest five](code/t01_states.md) · [Dates, clocks and individual paths](code/t01_ledger.md)')
    headline = (f'USDCNH rose only {hits} times from the last 17:00 New York close before '
                'a Chinese measure to two closes after D0, the first affected close.')
    comparison = (f'{control} positive across all comparable three-close windows within each '
                  'calendar year from 1 Jan 2018 through 24 Dec 2026.')
    caveat = (f'{rates[0]} completed US windows matched within 90 days, with {n} distinct Chinese dates. '
              'Tariff actions overlap. Archive times can lag publication. The chip bill signature remains unverified.')
    digest = dict(topic=TITLE, headline=headline, n=n, base_rate=comparison, caveat=caveat,
                  assets=ASSETS, as_of=str(END.date()),
                  why_rejected=(f'A weaker yuan looks plausible on retaliation, but USDCNH '
                                f'rose in {hits} cases through +2 against {control} all dates.'))
    bullet = (f'**USDCNH after China acted** rose in {hits} cases vs {control} from the prior '
              '17:00 New York close through the second close after D0. Some moves answered tariffs.')
    body = ['## 1. '+TITLE,
            '**No verified signature on the S.6088 chip bill as of 24 Dec.** At 12:42 ET, NBC via FinancialJuice '
            'reported intent to sign. The 22–23 Dec warnings and rare-earth discussions remain outside '
            'the count. China’s 3 Dec 2024 minerals ban followed the US announcement '
            'on 2 Dec but preceded publication on 5 Dec.',
            timing,
            f'**USDCNH rose in {hits} through +2 vs {control}.** Median cumulative % (n), '
            'distinct first Chinese actions / all comparable starts. Last pre-announcement close → '
            'first affected close (D0), then one / two additional closes, 1 Jan 2018–24 Dec 2026. '
            'Asian clocks use dated archive snapshots or day-only proxies. FX closes at 17:00 New York.',
            table(['Market','D0','+1','+2'],rows),prior,
            '![Chinese measures and the next three closes versus same-year base rates](charts/t01.png)',
            '**Sources wanted** Full Congress, Federal Register, MOFCOM, CAC and SAMR archives with '
            'original timestamps and verified attribution. Direct hosts are outside the allowlist. '
            'Full coverage of final measures remains unverified. '
            'China-TIES April 2025 case 202504710002a and some Weibo snapshots returned HTTP 503. So did the October 2025 Benzinga archive.']
    for ext,data in [('json',json.dumps(digest, ensure_ascii=False, allow_nan=False, indent=2)),
                     ('md','\n\n'.join(body)),('bullet',bullet)]:
        (WORK/f't01.{ext}').write_text(data+'\n')


if __name__=='__main__':
    verify()
    pairs,cn=dated()
    panels,all_actions=study(pairs,cn)
    ledger(pairs,cn,panels,all_actions)
    draw(panels)
    publish(pairs,panels)
    for a,(d,b) in panels.items():
        print(a,len(d), d[FIELDS].median().round(3).tolist(), b[FIELDS].median().round(3).tolist(),
              'positive at +2', (d['+2']>0).sum(),(b['+2']>0).sum(),b['+2'].count())
    print(pairs.groupby(['group','status']).size())
