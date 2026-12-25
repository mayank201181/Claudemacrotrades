"""D10 05 — run rbi_sources.py first, then this script after the shared markets build."""
from zipfile import ZipFile
import json

import pandas as pd

from common import states, record, report_states, table, fmt, chart, finish, TEAL, NAVY
from markets import h10
from sources import CACHE, CODE, END, WORK
from t05_sources import HERE, markets, panels

HORIZONS=['D0','+1','+2','+5']
TOPIC='05'
WEEK='Deficit >₹2 lakh crore'
SHORT='Competitive shortfall'
MOST='Most tenders rejected'


def by_mark(asset,series,y2):
    fx=asset=='USDINR'
    paths=[]
    for x in series:
        assert x.index.to_series().diff().max()<=pd.Timedelta(days=6)
        state=states(asset,px=x,y2=y2,kind='price' if fx else 'yield',local=True)
        path=state.shift()
        path['event']=x.index
        for n,h in zip([0,1,2,5],HORIZONS):
            path[h]=((x.shift(-n)/x.shift()-1 if fx else x.shift(-n)-x.shift())*100).round(8)
            path[f'end_{h}']=x.index.to_series().shift(-n)
        paths.append(path)
    return pd.concat(paths,verify_integrity=True),state


def analytics(weeks,auctions):
    assets,y2=markets()
    for f in sorted(CACHE.glob('tff*.zip')):
        with ZipFile(f) as z:
            assert b'rupee' not in z.read(z.namelist()[0]).lower()
    data={}
    for asset,series in assets.items():
        p,latest=by_mark(asset,series,y2)
        # H.10 noon NY is after Indian auction results. The 13:00 IST reference can precede them.
        auction_path=by_mark(asset,[h10('IN').loc['2008':]],y2)[0] if asset=='USDINR' else p
        for group,base,flag in [(WEEK,weeks,'over_2_lakh'),(SHORT,auctions,'shortfall'),(MOST,auctions,'most')]:
            weekly=group==WEEK
            ctx='MMO publication' if weekly else 'auction result'
            unit='%' if asset=='USDINR' else 'bp'
            path=p if weekly else auction_path
            b=path.reindex(base.event).dropna(subset=['pre']).copy()
            s=base[base[flag]].set_index('event')
            d=b[b.index.isin(s.index)].copy()
            d['context']=s.step+' +'+s.calendar_days.astype(str)+'d'
            ref=weeks.event.max() if weekly else END
            target=latest.loc[latest.index<ref].iloc[-1]
            predate=target.pre.strftime('%Y-%m-%d')
            extra=' Stale bill reference.' if asset=='3m T-bill' else ''
            clock=' H.10 noon NY.' if asset=='USDINR' and not weekly else ''
            note=(f'{unit} from previous observed mark through the {ctx} date, then through marks +1, +2, +5 '
                  f'(background, not caused by the event). Base = all available {ctx} dates. '
                  f'Reference through {predate}.{extra}{clock}')
            record(TOPIC,asset,d,target,HORIZONS,note,f'{group} · {asset}',base=b)
            data[group,asset]=(d,b)
    report_states(TOPIC,'India · T-bill auctions and system deficits')
    return data



def summary(data):
    rows=[]
    for g in [WEEK,SHORT,MOST]:
        for asset in ['USDINR','3m T-bill','India 10y']:
            d,b=data[g,asset]
            digits=3 if asset=='USDINR' else 2
            def cell(h):
                return ' / '.join(fmt(x[h].median(),digits) for x in (d,b))
            def ns(x):
                a=x[HORIZONS].count().astype(str).to_list()
                return a[0] if len(set(a))==1 else '·'.join(a)
            rows.append([g+' · '+asset,ns(d)+' / '+ns(b),*(cell(h) for h in HORIZONS)])
    return table(['Group · asset','n / all','D0','+1','+2','+5¹'],rows)


def steps_table(w,a):
    blocks=['# India · liquidity operations after each event',
        '[Scan](../stands_out.md) · [Weekly ledger](t05_weeks.csv) · [All auction dates](t05_auctions.csv) · '
        '[Individual tenors](t05_issues.csv) · [Sources](t05_sources.csv)',
        'Lag runs from D0 (publication date) to the first strictly later tracked operation or notice in calendar days. '
        'Same-day activity is separate. Repo means variable-rate term or overnight allotment, including scheduled operations. '
        'From 8 Apr 2022, the longest awarded tenor represents the day. The 22–23 Dec 2026 notices confirm results only. '
        'OMO, extra LAF and USDINR buy/sell entries are announcement dates. The 18 Jul 2013 special repo had no bids. '
        'The screen excludes routine fixed-rate LAF, rate decisions and CRR changes. Pre-announced operations, clustered '
        'weeks and the evolving toolkit preclude interpreting the gap as a response time.',
        'Sources are the RBI weekly Money Market Operations (MMO) releases, LAF awards and T-bill results. '
        'The full auction ledger includes ordinary oversubscription. Amounts are competitive face value in ₹ crore. '
        'The under-half threshold compares the competitive allotment to notified face, excluding noncompetitive awards. '
        'IDs in the ledgers are RBI press releases. For instance [64226](https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=64226) '
        'reports the 18 Dec balance. The 28-day operation on 21 Dec was [announced on 18 Dec](https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=64224).',
        'Before January 2019, use repo outstanding less reverse repo, plus MSF and SLF. Through 2015, '
        'screen the operations panel then check gross candidates in the bulletins. Non-crossing amounts are left blank. '
        'Use RBI LAF tenors for 2016–18, supplemented by MMO standing facilities, then published net outstanding. '
        'A second policy-date archive agrees on threshold classification in all 102 overlapping weeks, though some reconstructed '
        'levels differ. Changes in facilities and PDF table extraction make early coverage less certain. Dates are the last reported '
        'weekday balance of each Friday-ending week, including any holiday balance.']
    for label,df in [('Week-end deficits',w[w.over_2_lakh]),('Competitive allotment under half of notified face in at least one tenor',a[a.shortfall])]:
        weekly='balance' in df
        rows=[]
        for r in df.itertuples():
            desc=f'{r.balance:%Y-%m-%d} · {r.deficit_cr:,.2f}' if weekly else r.shortfall_tenors+(' · zero' if r.zero_tenor else ' · partial')
            rows.append([f'{r.event:%Y-%m-%d}',desc,r.same_day if pd.notna(r.same_day) else '—',r.step,f'{r.next_date:%Y-%m-%d}',r.calendar_days])
        blocks.extend(['## '+label,table(['D0','Balance date · ₹ cr' if weekly else 'Tenors (days)','Same day','Next tracked step','Date','Days'],rows)])
    (CODE/'t05_steps.md').write_text('\n\n'.join(blocks)+'\n')


def graphic(w,a):
    fig,ax=chart('How quickly did the next RBI operation follow?',
        'First strictly later repo or liquidity notice within two calendar days of publication, 2010–23 Dec 2026',3.8)
    groups=[('Deficit >₹2 lakh crore',w[w.over_2_lakh]),('All weekly reports',w),
            ('Competitive shortfall',a[a.shortfall]),('All auction dates',a)]
    positions=[3.3,2.4,1.0,.1]
    for (name,x),pos,color in zip(groups,positions,[TEAL,'#a6bcc9',TEAL,'#a6bcc9']):
        n=x.calendar_days.le(2).sum()
        share=100*n/len(x)
        ax.barh(pos,share,height=.62,color=color)
        ax.text(share+1.5,pos,f'{share:.0f}%   {n}/{len(x)}',va='center',fontsize=10,color=NAVY)
    ax.set_yticks(positions,[k for k,x in groups])
    ax.set_xlim(0,103)
    ax.set_xticks([0,20,40,60,80,100],['0%','20%','40%','60%','80%','100%'])
    fig.subplots_adjust(left=.24,right=.975)
    ax.grid(False)
    ax.grid(axis='x')
    finish(fig,TOPIC,'RBI results and notices. Includes scheduled repos and OMO purchase, additional LAF or FX swap announcements. The toolkit changed over time.')


def write_report(w,a,data):
    assert len(w)==886 and w.over_2_lakh.sum()==19 and len(a)==884 and a.most.sum()==870
    assert a.shortfall.sum()==13 and a.zero_tenor.sum()==10 and a.competitive_cr.eq(0).sum()==4
    assert w.iloc[-1].deficit_cr==304383.71 and str(w.iloc[-1].step_id)=='64235'
    cutoff=pd.read_csv(HERE/'tbill_91d.csv',parse_dates=['period'],index_col='period').loc[END]
    assert cutoff.value==6.1077 and cutoff.vintage=='2026-12-23' and '17:30 IST' in cutoff.note
    d,b=data[WEEK,'USDINR']
    def pre(mask):
        x=d.loc[mask,'+2'].dropna()
        return f'{fmt(x.median(),3)}% (n={len(x)})'
    def lag(x):
        return f'{x.calendar_days.le(2).sum()}/{len(x)}'
    wk,all_w,sh,all_a=lag(w[w.over_2_lakh]),lag(w),lag(a[a.shortfall]),lag(a)
    headline=(f'An RBI operation or notice followed {wk} weekly deficits above ₹2 lakh crore within two calendar days of publication '
              f'vs {all_w} all weeks.')
    caution='Includes scheduled repos. Facilities changed and consecutive weeks overlap.'
    report=f"""## 5. India · large deficits often preceded another repo

**{headline}** The 18 Dec deficit was ₹3.04tn, published 21 Dec. That day’s 28-day repo was already scheduled. A further 28-day auction followed on 22 Dec (+1), then 14-day and overnight auctions on 23 Dec (+2).

Most bids by competitive face value went unfilled on **870/884** auction dates through 16 Dec, usually from oversubscription. On **13** dates at least one tenor also awarded less than half its notified face competitively (10 zero for a tenor, 4 zero across all tenors). A step followed within two calendar days on {sh} vs {all_a} all auctions. [Steps and lags by date](code/t05_steps.md) include scheduled repos and liquidity notices. Timing alone cannot establish intent.

**Medians, event / all comparable dates, 2010–23 Dec 2026.** Prior mark through result or weekly publication date D0, then through the first, second and fifth subsequent marks. USDINR %, yields bp. Counts follow horizon order unless constant. ¹ +5 is background, not caused by the event.

{summary(data)}

**Pre-event split.** USDINR fell over five fixes into 18 Dec. Through +2 after deficit reports it moved {pre(d.w<0)} after falls vs {pre(d.w>0)} after rises, all weeks {fmt(b['+2'].median(),3)}% (n={b['+2'].count()}). [All pre-event splits and five nearest](code/t05_states.md) use local 2y from Dec 2020. No INR leveraged-funds series.

![RBI steps within two calendar days](charts/t05.png)

**Sources and limits.** [RBI releases and LAF](code/t05_sources.py) use the last weekday balance per Friday-ending week. Early balances are reconstructed and weeks cluster. USDINR uses Fed H.10 noon NY through 18 Dec for auctions. Weekly FX switches to FBIL 13:00 IST in Apr 2022. The pre-auction setup on 22 Dec also uses FBIL. Intraday ordering is uncertain. The 10y switches from archived benchmark closes to FBIL par in Dec 2020. No window crosses a switch. The daily 91-day proxy is FBIL 3m, 4 Apr 2022–19 Oct 2026. Its reference is stale. [Dated sources](code/t05_sources.csv).

**Sources wanted.** Longer daily 91-day marks and the 23 Dec allocation table. The 17:30 IST snapshot shows a 6.1077% 91-day auction cut-off, insufficient to classify the day.
"""
    (WORK/'t05.md').write_text(report)
    digest=dict(topic='India banking liquidity and T-bill auctions',headline=headline,n=19,base_rate=f'{all_w} weekly reports, 2010–23 Dec 2026, same two-day window',caveat=caution,
        assets=['USDINR','India 91-day bill (FBIL 3m proxy)','India 10y'],as_of='2026-12-23',
        why_rejected='Rejecting more than half the competitive value looked unusual, but that included 870 of 884 auction dates.')
    (WORK/'t05.json').write_text(json.dumps(digest,ensure_ascii=False,indent=2)+'\n')
    (WORK/'t05.bullet').write_text(f'**India** · RBI operations or notices followed {wk} deficits above ₹2 lakh crore within two calendar days of publication vs {all_w} all weeks. Scheduled repos count.\n')


if __name__=='__main__':
    weeks,auctions=panels()
    data=analytics(weeks,auctions)
    steps_table(weeks,auctions)
    graphic(weeks,auctions)
    write_report(weeks,auctions,data)
