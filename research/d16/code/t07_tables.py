"""Statement tables with both monthly controls and post-Labor Day dates."""
from pathlib import Path
from decimal import Decimal,ROUND_HALF_UP
import pandas as pd

OUT=Path(__file__).resolve().parents[1]/'details'
KEY=['asset','split','bucket','h']
data=pd.read_csv(OUT/'t07_comparison.csv').set_index(KEY)
state=pd.read_csv(OUT/'t07_state.csv').set_index(KEY)
raw=pd.read_csv(OUT/'t07_paths.csv')
cal=pd.read_csv(OUT/'t07_calendar.csv')
nearest=pd.read_csv(OUT/'t07_nearest.csv')
NAMES={'Y10':'10y yield','Y30':'30y yield','Curve':'5s30s','Swap10':'10y swap spread','Swap30':'30y swap spread',
       'Baa':'Baa less 10y','Aaa':'Aaa less 10y','IG':'ICE IG OAS','LIB10':'10y LIBOR','LIB30':'30y LIBOR',
       'OIS10':'10y SOFR','OIS30':'30y SOFR','F15_10':'10y Fed LIBOR','F15_30':'30y Fed LIBOR',
       'Y30direct':'30y, observed','Y30fed':'30y, Fed backfill','CurveFed':'5s30s, Fed backfill',
       'evirtz_10':'10y archived LIBOR','evirtz_30':'30y archived LIBOR'}
CORE=['Y10','Y30','Curve','Swap10','Swap30','Baa','Aaa','IG']
rows=[]
say=rows.append


def fmt(x):
    if pd.isna(x):return '—'
    q=Decimal(str(x)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
    return f'{q:+.2f}' if q else '0'


def hit(x,comp,med=True):
    n=x[comp+'_n']
    if n==0:return '—'
    return f'{x[comp+"_up"]}/{n}'+(' · '+fmt(x[comp+'_median_bp']) if med else '')


def entry(a,k,sign,h,table=data):
    if (a,k,sign,h) not in table.index:return 'n/a'
    x=table.loc[a,k,sign,h]
    return hit(x,'jan',False)+' vs '+hit(x,'all',False)


def show(headers,body):
    say('')
    say('| '+' | '.join(headers)+' |')
    say('|'+'---|'+'---:|'*(len(headers)-1))
    for r in body:
        assert len(r)==len(headers)
        say('| '+' | '.join(str(y) for y in r)+' |')
    say('')


def build():
    say('# 7 · US investment-grade issuance calendar')
    say('')
    say('[Interpretation and sources](t07.md) · [Dates and jobs flags](t07_calendar.csv) · [Daily series audit](t07_audit.csv) · [Every outcome](t07_paths.csv)')
    say('')
    say('**Window for each table.** Final US bond close of the prior month to the fifth or tenth bond close of the new month, 1998–2026. For the Labor Day column start on the last close before the first Monday of September and count forward from the next session. January 2027 is open. All indicates every usable month start, including January, without adding the separate Labor Day rows. A rising 5s30s means steeper. A rising spread means wider. Flats stay in n. Calendar background only, not caused by the event.')
    say('')
    say('## Direction and size')
    say('')
    say('Cells show up / n and signed median bp. The mixed swap rows take LIBOR through 2021 and SOFR from January 2022. The benchmark rows below them each use their own full history. The period 2019–23 appears in both standalone histories.')
    body=[]
    for a,label in NAMES.items():
        for h in (5,10):
            z=data.loc[a,'none','all',h]
            body.append([label,'S'+str(h)]+[hit(z,k) for k in ('jan','other','labor','all')])
    show(['Market','Horizon','January','Other months','After Labor Day','All'],body)
    say('## Payrolls and starting trend')
    say('')
    say('Up / n for January vs all month openings within each group. S5 jobs means at least one payroll release by session five. Full week means the first Monday through Friday with all five sessions open. Mean refers to 10y less its trailing 50-close average at the December or other starting close. [Medians, non-January and September figures by group](t07_comparison.csv).')
    splits=[('distance_10y_MA50_bp','above','Above 50'),('distance_10y_MA50_bp','below','Below 50'),
            ('jobs_5','yes','S5 jobs'),('jobs_5','no','No S5 jobs'),
            ('jobs_week','yes','Full week jobs'),('jobs_week','no','No full week jobs'),
            ('jobs5_and_10y','yes_above','S5 jobs, above'),('jobs5_and_10y','yes_below','S5 jobs, below'),
            ('jobs5_and_10y','no_above','No S5 jobs, above'),('jobs5_and_10y','no_below','No S5 jobs, below')]
    for h in (5,10):
        say('### To session '+str(h))
        show(['Group']+[NAMES[k] for k in CORE],[[label]+[entry(a,k,b,h) for a in CORE] for k,b,label in splits])
    say('## Starting state')
    say('')
    say('At the anchor close, using the native series of each market. January up / n vs all in the same state, to S5. [S5 and S10 with medians, unchanged observations and unknowns](t07_state.csv). Position is the Treasury futures proxy for the indicated leg. No direct ICE IG, Aaa or Baa position. THIN for the short subsamples.')
    cuts=[]
    for k,t,label in [('w5',0,'5-session change'),('w21',0,'21-session change'),('ma50',0,'50-day gap'),
                      ('ma200',0,'200-day gap'),('y5',0,'2y 5-session'),('y21',0,'2y 21-session'),
                      ('rv',1,'Vol ratio'),('pos',0,'Fund net'),('pctile',50,'Fund rank')]:
        for sign in ('>','<'):
            cuts.append([label+' '+sign+str(t)]+[entry(a,k,sign+str(t),5,state) for a in CORE])
    show(['Prior']+[NAMES[k] for k in CORE],cuts)
    say('## Nearest five')
    say('')
    say('Provisional references based on the 29 Dec 2026 10y state. Signed bp from final December close to S5 / S10. [Same-market yield and curve matches](t07_nearest.csv) and [most recent complete entry by market](t07_last_complete_peers.csv) use C12 distances. Missing marks remain blank.')
    y=nearest[nearest.match_market=='Y10'].set_index(['rank','asset'])
    peer=[]
    for rank in range(1,6):
        r=y.loc[rank,'Y10']
        peer.append([rank,r.start,r.S5,r.S10]+[fmt(y.loc[rank,k].bp5)+' / '+fmt(y.loc[rank,k].bp10) for k in CORE])
    show(['Rank','Start','S5','S10']+[NAMES[k] for k in CORE],peer)
    say('## The eleven conditional starts')
    say('')
    say('10y above its trailing mean and a payroll release by S5. Mixed 10y spread changes in bp. [Parallel benchmark and 30y paths](t07_paths.csv).')
    x=raw[(raw.kind=='Jan')&(raw.asset=='Swap10')&raw.jobs_5&raw.distance_10y_MA50_bp.gt(0)&raw.bp5.notna()]
    show(['Last December','Benchmark','10y gap bp','S5','Δ bp','S10','Δ bp'],
         [[r.start,r.series,fmt(r.distance_10y_MA50_bp),r.S5,fmt(r.bp5),r.S10,fmt(r.bp10)] for r in x.itertuples()])
    say('## January by year')
    say('')
    say('Signed bp to the indicated close from the final December mark. An asterisk marks 30y Treasury estimates in 2003–06 and therefore also affected 5s30s and 30y swap spreads. [Year-turn ledger](t07_turn.csv) shows the first leg as zero sessions. A dash is missing or pending.')
    j=raw[raw.kind=='Jan'].set_index(['month','asset'])
    for h in (5,10):
        body=[]
        for m in sorted(j.index.get_level_values(0).unique()):
            q=j.loc[m,'Y10']
            star='∗' if j.loc[m,'Y30'].proxy_30 else ''
            body.append([m[:4]+star,q.start,q['S'+str(h)]]+[fmt(j.loc[m,k]['bp'+str(h)]) for k in CORE])
        say('### January S'+str(h))
        show(['Year','Start','End']+[NAMES[k] for k in CORE],body)
    (OUT/'t07_tables.md').write_text('\n'.join(rows).rstrip()+'\n')


if __name__=='__main__':
    build()
