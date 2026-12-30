"""D11.5 weekly initial claims. Publication-day event clocks, no longer-horizon paths."""
import json

import numpy as np
import pandas as pd

from common import price, states, record, report_states, fmt, table, chart, finish, NAVY, TEAL, BRICK, GREY
from sources import CODE, WORK, END, OUTPUT, PINS, verify
from t05_inputs import DAY, GROUPS, HOLIDAYS, claims, intraday, export

TITLE = 'Weekly US jobless claims below consensus'
ASSETS = dict(US2Y='2y bp', US10Y='10y bp', DXY='DXY %', SPX='SPX %')
CLOCKS = dict(US2Y='2y CMT, near 15:30 ET or early close.',
              US10Y='10y CMT near 15:30 ET or early close. Intraday ^TNX 08:20–09:20 or 08:30–09:30, ending 15:00 ET.',
              DXY='Vendor daily close. Intraday 08:00–09:00 or 08:30–09:30, ending 17:00 ET.',
              SPX='SPX cash close, 16:00 ET or early close. Cash is shut until 09:30 ET.')
HORIZONS = ['H','D0','Next']
WINDOW = ('29 Mar 2007–23 Dec 2026 surveyed prints. H = prior intraday quote → +30 to 60 minutes. '
          'D0 = same start → release-day close, or prior close → release-day close without bars. '
          'Next = daily D0 close → next daily close within two calendar days of release. '
          '31 Dec is an endpoint, using the last tradable close if shut. '
          '[Survey and price clocks](t05_windows.md).')


def move(a, x, y):
    return (100*(y-x) if a in ['US2Y','US10Y'] else 100*(y/x-1)).round(9)


def panels(data, bars):
    frames, targets = {}, {}
    for a in ASSETS:
        x = price(a)
        assert x.reindex(pd.date_range('2026-12-22', END)).notna().all()
        if a == 'DXY':
            assert price('SPX').loc['2007':].index.difference(x.index).empty
        if a.startswith('US'):
            assert x.index.equals(price('US2Y').index)
        else:
            gaps = pd.read_csv(OUTPUT/(a+'_blank.csv'), parse_dates=['date']).date
            assert gaps.empty or gaps[gaps.dt.year.ge(2007)].isin(price('SPX').index).sum() == 0
        s = states(a, kind='yield' if a.startswith('US') else 'price')
        targets[a] = s.loc[END]
        rows = data.copy()
        rows['asset'] = a
        pos = x.index.get_indexer(rows.event)
        assert (pos>0).all() and (pos+1<len(x)).all()
        rows['pre'] = x.index[pos-1]
        rows['prior'] = x.iloc[pos-1].to_numpy()
        rows['daily_close'] = x.iloc[pos].to_numpy()
        rows['next_close'] = x.index[pos+1]
        rows.loc[rows.next_close.gt(rows.event+2*DAY),'next_close'] = pd.NaT
        rows['following'] = x.reindex(rows.next_close).to_numpy()
        assert rows.pre.lt(rows.event).all() and (rows.event-rows.pre).dt.days.le(5).all()
        cut = bars[bars.asset.eq(a)].drop(columns=['time','asset']).rename(columns={'source':'bar_source'})
        rows = rows.merge(cut, how='left', on='event', validate='one_to_one')
        rows['anchor'] = rows.before.fillna(rows.prior)
        rows['finish'] = rows.final.fillna(rows.daily_close)
        rows['H'] = move(a,rows.before,rows['first'])
        rows['D0'] = move(a,rows.anchor,rows.finish)
        # For the incremental next-day move use the same daily series at both
        # ends, never a difference between ^TNX and the CMT level.
        rows['Next'] = move(a,rows.daily_close,rows.following)
        assert rows.D0.notna().all() and rows.Next.notna().equals(rows.next_close.notna())
        rows['boundary'] = pd.NaT
        # If a leg spans a calendar change, the immediately preceding market
        # close is the year-end mark. No within-leg year-end price can be skipped.
        for start, stop in [('pre','event'),('event','next_close')]:
            spans = rows[stop].notna() & rows[start].dt.year.lt(rows[stop].dt.year)
            for i in rows.index[spans]:
                old = rows.at[i,start]
                mark = x.loc[str(old.year)].index[-1]
                assert old == mark
                rows.at[i,'boundary'] = mark
        rows['to_turn'] = rows.D0.where(rows.event.eq(rows.boundary))
        rows['from_turn'] = rows.Next.where(rows.event.eq(rows.boundary)).combine_first(
            rows.D0.where(rows.pre.eq(rows.boundary) & rows.before.isna()))
        rows['context'] = rows.group + ' · ' + rows.surprise.map(lambda z: f'{z:+.0f}k')
        rows = rows.join(s.drop(columns=['pre']), on='pre')
        frames[a] = rows
    fields = ['event','clock_ET','asset','group','holiday','surprise','z','pre','prior','bars','start','anchor',
              'early','first','H','close','finish','D0','daily_close','next_close','following','Next',
              'boundary','to_turn','from_turn','bar_source']
    export(pd.concat(frames.values(), ignore_index=True)[fields], 'windows')
    return frames,targets


def conditioning(frames, targets):
    for a, d in frames.items():
        description = f'{WINDOW} {ASSETS[a]}. {CLOCKS[a]}'
        keep = ['event','clock_ET','pre','group','holiday','context','z','surprise','next_release','next_surprise',
                'level','w_start','w','m_start','m','zw','zm','ma50','mean50','ma200','mean200','ydate','y5',
                'y21','rv','report','released','net','pctile','change','dxy5','H','D0','next_close','Next','boundary']
        for group in ['Strong','Ordinary']:
            obs = d.loc[d.group.eq(group),keep]
            record('05',a,obs,targets[a],['D0','Next'],description,
                   f'{ASSETS[a]} · {group}',base=d)
            if d.H.notna().any():
                record('05',a,obs.loc[obs.H.notna()],targets[a],['H','D0'],description,
                       f'{ASSETS[a]} · {group} with intraday bars',base=d.loc[d.H.notna()])
    report_states('05', TITLE)


def subset(d,g):
    return d if g=='All' else d[d.group.eq(g)]


def count(v):
    x = v.dropna()
    return f'{x.gt(0).sum()}/{len(x):,}' if len(x) else '— (n=0)'


def cell(v, a):
    x = v.dropna()
    if x.empty:
        return '— (n=0)'
    n = 1 if a.startswith('US') else 2
    return f'{fmt(x.median(),n)} · {fmt(x.abs().median(),n,False)} · {count(x)}'


def comparison(frames, holiday=None, horizons=HORIZONS):
    rows = []
    for a,label in ASSETS.items():
        d = frames[a]
        if holiday:
            d = d[d.holiday.eq(holiday)]
        for h in horizons:
            if h=='H' and a in ['US2Y','SPX']:
                continue
            rows.append([label + ' · ' + h] + [cell(subset(d,g)[h],a) for g in GROUPS])
    return table(['Market · window', 'Strong ≤−1σ', 'Ordinary', 'All prints'], rows)


def reversal_table(data):
    lines = []
    for label in ['All weeks',*HOLIDAYS]:
        d = data if label=='All weeks' else data[data.holiday.eq(label)]
        lines.append([label]+[count(subset(d,g).next_surprise) for g in GROUPS])
    return table(['Release · next week above survey','Strong ≤−1σ','Ordinary','All prints'], lines)


def appendix(d, frames):
    dates = []
    for r in d.loc[d.holiday.ne('') & d.group.eq('Strong')].itertuples():
        obs = frames['US10Y'].loc[frames['US10Y'].event.eq(r.event)].iloc[0]
        dates.append([r.event.strftime('%Y-%m-%d'), r.holiday, f'{r.actual:.0f} / {r.survey:.0f}',
                      fmt(r.z), fmt(obs.D0,1), r.next_release.strftime('%Y-%m-%d'), fmt(r.next_surprise,0)])
    turns = []
    for a, name in ASSETS.items():
        for r in frames[a].loc[frames[a].boundary.notna()].itertuples():
            precision = 1 if a.startswith('US') else 2
            turns.append([name, f'{r.event:%Y-%m-%d}', f'{r.pre:%Y-%m-%d}', f'{r.boundary:%Y-%m-%d}',
                          fmt(r.to_turn,precision), fmt(r.from_turn,precision),
                          fmt(r.Next,precision) if r.boundary == r.pre else '—', f'{r.next_close:%Y-%m-%d}'])
    regional = '\n\n'.join('### '+name+'\n\n'+comparison(frames,name) for name in HOLIDAYS)
    cuts = []
    for a in ['US10Y','DXY']:
        x = frames[a][frames[a].H.notna()]
        for (start,end,close), g in x.groupby(['start','early','close']):
            for h, cut in [('H',end),('D0',close)]:
                cuts.append([ASSETS[a]+f' · {start} → {cut}']+[cell(subset(g,key)[h],a) for key in GROUPS])
    md = f"""# Weekly initial claims · release and holiday clocks

[Scan](../stands_out.md) · [Surprises](t05_surprises.csv) · [Prices and dates](t05_windows.csv) · [Intraday bars](t05_bars.csv) · [Sources](t05_sources.csv) · [State splits](t05_states.md)

## Actual less survey, in thousands

1,037 calendar entries from 4 Jan 2007 to 23 Dec 2026. The first 12 surveyed weeks set the initial scale. The 18 Nov 2025 entry has no survey and is unclassified. The 1,024 eligible releases run from 29 Mar 2007 to 23 Dec 2026. Divide the surprise by the sample SD of earlier surveyed surprises over the trailing three calendar years, minimum 12 observations. This leaves the pandemic extremes in the scale until they roll off. Strong means z ≤ −1, ordinary means −1 < z < +1 and all includes the 95 large positive surprises. Keep first prints. Revisions to the previous week never enter the surprise.

- **History.** The exact USD “Unemployment Claims” series in amedrycki/ForexFactoryScraper ends on 3 Dec 2026. The 10 and 17 Dec actuals and consensus come from the post-release Forex Factory records ff_147027 and ff_147028 in QuarkFX’s 14 and 21 Dec snapshots. Historical calendar rows lack independent pre-release timestamps.
- **Latest.** The 21 Dec QuarkFX file still listed Thursday. The newer Forex Factory week, TradingView before the release (GitHub commit 0f7965aa at 07:15 UTC), TradingView afterwards and Myfxbook mfb_319400 identify **Wed 23 Dec, 08:30 ET**, 181k actual versus 190k consensus. The 24 Dec placeholder has no print. The 17 Dec release was 181k versus 195k, −1.44 SD.
- **Clocks.** Calendar times are New York local dates at 08:30, except the 29 Jun 2023 archive at 08:32. For H the 5m or 15m marks bracket the release at 08:30 and 09:30. Coarser bars run 08:20 → 09:20 for ^TNX or 08:00 → 09:00 for DXY, so include 10 or 30 pre-release minutes. SPX cash opens at 09:30. No 2y intraday series was verified.
- **D0** runs from H’s start to the 15:00 ^TNX or 17:00 DXY close where those clips exist. Otherwise use the prior close to the release-day close. **Next** uses that day’s daily mark to the next daily mark on the same series, within two calendar days of the release. This avoids mixing ^TNX and CMT levels. [Daily data](market_coverage.csv) use Treasury constant maturities usually near 15:30, SPX at 16:00 or early close and the DXY vendor daily mark. A closed market adds no zero.
- **Coverage.** The [D10 event clips](https://github.com/mayank201181/Claudemacrotrades/blob/{PINS["d10"]}/research/d10/code/t02_bars.csv) begin on 27 Feb 2025 for these releases and select mornings with other data. Kubula-xu’s published market archive adds every claims date from 16 Jul 2026 for ^TNX and 30 Jul for DXY. The two series’ archived timestamps are UTC bar starts. D10 five-minute clips take precedence over coarser bars. The same-clock overlaps were checked. All daily series have 22–24 Dec observations. The intraday history is short and other news can dominate.

## Market reaction · 29 Mar 2007–23 Dec 2026

Each cell shows **median signed change · median absolute change · rises / n**. Flat outcomes count in n. Each all-prints column is the same-window base within its panel. H, D0 and Next follow the clocks above. The last eligible next-day mark is 24 Dec 2026.

{comparison(frames)}

### Intraday observations by exact New York clock

{table(['Market · start → end ET','Strong ≤−1σ','Ordinary','All prints'],cuts)}

## Holiday releases

Use the last release before Christmas from 18–24 Dec, the single print after Christmas and before New Year from 26–31 Dec, and the first after New Year from 2–8 Jan. The middle two labels select the same release in each completed December. Count it once. These are release weeks. For example the 23 Dec 2026 report covered the week ending 19 Dec, according to Myfxbook. Seasonal story unknown.

**Next week above consensus** means positive actual less that week’s own survey 6–8 calendar days after the release. A tie is not positive. A strong print reverses on this definition when the next print is above consensus. There is no observed follow-up for 23 Dec 2026, or adjacent week after 25 Sep 2025. This is a discrete survey comparison with no price path between releases.

{reversal_table(d)}

{table(['Released','Holiday','Actual / survey k','z','10y D0 bp','Next release','Next surprise k'],dates)}

{regional}

## Market paths crossing 31 December

Entries below are individual changes, in the market’s stated units. The final observed close on or before 31 Dec splits the path. When the release is in December, the second leg ends at the next close. When the first January print starts from the previous year’s last close, the first leg is empty, the second ends on release day and the final column of changes is the incremental next day. The two-day cap still applies.

{table(['Market','Released','Start','31 Dec mark','To mark','From mark','Jan D0 → Next','End'],turns)}

**Sources wanted** · A longer direct intraday history for Treasury yields and DXY. Yahoo ^TNX hourly returned HTTP 429.
"""
    (CODE/'t05_windows.md').write_text(md)


def plot(d):
    fig, ax = chart('The 10y yield rose on four of five strong prints between holidays',
                    '29 Mar 2007–23 Dec 2026   •   Prior close or pre-release mark → same-day close   •   Rises / n',4.7)
    fig.subplots_adjust(left=.235,right=.99,bottom=.225,top=.735)
    groups = [d, *(d[d.holiday.eq(k)] for k in HOLIDAYS)]
    headings = ['Strong ≤−1σ','Ordinary','All releases']
    for j,(key,color) in enumerate(zip(GROUPS,[TEAL,'#829fb0',NAVY])):
        left = 165*j
        ax.text(left,3.60,headings[j],va='bottom',weight='bold',fontsize=10)
        for i, group in enumerate(groups):
            x = subset(group,key).D0.dropna()
            ax.barh(3-i,100,left=left,height=.40,color='#edf2f4')
            if len(x):
                ax.barh(3-i,100*x.gt(0).mean(),left=left,height=.40,color=color)
            ax.text(left+105,3-i,count(x) if len(x) else 'n=0',va='center',fontsize=9)
    ax.set_yticks([3,2,1,0],['All dates','Last before Christmas','26–31 December','First after New Year'])
    ax.set_xticks([])
    ax.set_xlim(-1,496)
    ax.set_ylim(-.50,3.53)
    ax.grid(False)
    ax.spines.bottom.set_visible(False)
    finish(fig,'05','Each bar spans 0–100%. Strong means claims at least one prior SD below survey. Ordinary is within one SD. '
           'All releases are the base in each row. Sources · Forex Factory, TradingView, US Treasury and archived ^TNX bars.')


def summary(d, frames, targets):
    turn = d[d.holiday.eq(HOLIDAYS[1])]
    y = frames['US10Y']
    holiday = y[y.holiday.eq(HOLIDAYS[1])]
    assert [count(subset(d,g).next_surprise) for g in GROUPS] == ['44/104','354/823','449/1,022']
    assert [count(subset(turn,g).next_surprise) for g in GROUPS] == ['1/5','7/14','8/19']
    assert [count(subset(holiday,g).D0) for g in GROUPS] == ['4/5','3/14','7/19']
    assert [subset(holiday,g).D0.median() for g in GROUPS] == [4,-2.5,-1]
    assert targets['US10Y'].w > 0
    assert [count(subset(y[y.w>0],g).D0) for g in GROUPS] == ['22/47','184/394','224/481']
    assert [count(subset(y[y.w<0],g).D0) for g in GROUPS] == ['30/53','167/397','213/500']
    assert round(d.z.iat[-1],2) == -.92
    note = f"""## 5. Weekly claims · only one of five holiday undershoots reversed

**26–31 Dec releases, 2007–25.** From the previous close to release-day close, 10y yields rose on 4/5 strong prints (median +4 bp), 3/14 ordinary (−2.5 bp) and 7/19 overall (−1 bp). The next release exceeded its own survey in 1/5, 7/14 and 8/19, respectively. Seasonal story unknown.

**23 Dec 2026, 08:30 ET.** 181k vs 190k, −0.92 SD, ordinary. The earlier calendar’s 24 Dec date moved forward. Strong means actual less consensus ≤−1 prior three-year SD. Ordinary is within one SD. ForexFactoryScraper from 4 Jan 2007, then December calendar updates.

**29 Mar 2007–23 Dec 2026 · median change · median absolute move · rises/n.** H runs from the pre-release mark to +30–60 minutes. Coarse bars include up to 30 minutes before the print. D0 runs from the same start or the prior close to release close. Next runs from that daily close to the next within two calendar days. SPX cash was shut at release. No 2y intraday tape.

{comparison(frames)}

**Following survey, 6–8 days later.** Above consensus in 44/104 after strong prints vs 354/823 ordinary and 449/1,022 overall. [Christmas and New Year tables, split paths and clocks](code/t05_windows.md) · [Surprises](code/t05_surprises.csv)

**Prior five sessions.** The 10y yield rose into 24 Dec. After such rises, the D0 yield rose on 22/47 strong prints vs 184/394 ordinary and 224/481 overall. After declines, 30/53 vs 167/397 and 213/500. [State splits and five closest setups](code/t05_states.md)

![US 10y yield rises on claims release days by holiday timing](charts/t05.png)

**Sources wanted** · Longer direct intraday histories for 2y, 10y and DXY. Yahoo ^TNX hourly returned HTTP 429. Earlier clips disproportionately cover simultaneous releases.
"""
    (WORK/'t05.md').write_text(note)
    item = dict(topic=TITLE, headline='On 26–31 December releases in 2007–25, 10y yields rose from the prior close to release close on 4/5 strong claims prints, median +4 bp. Only 1/5 next-week prints exceeded consensus.',
                n=5,base_rate='Same dates and window, 3/14 rises on ordinary prints (−2.5 bp) and 7/19 overall (−1 bp). Next-week overshoots were 7/14 and 8/19.',
                caveat='Five strong observations between holidays. The 23 Dec 2026 release was ordinary at −0.92 SD. Concurrent announcements complicate attribution.',
                assets=list(ASSETS),as_of=str(END.date()),
                why_rejected='The next print might reverse a seasonal undershoot. Only 1/5 did so between holidays vs 8/19 overall. Across all weeks, 44/104 were above survey 6–8 days later vs 354/823 ordinary and 449/1,022 overall.')
    (WORK/'t05.json').write_text(json.dumps(item,ensure_ascii=False,indent=2)+'\n')
    (WORK/'t05.bullet').write_text('**Claims between holidays.** On 26–31 Dec prints in 2007–25, 10y rose from prior to release close in 4/5 strong cases vs 3/14 ordinary and 7/19 overall. Only 1/5 reversed above survey next week vs 7/14 and 8/19.\n')


if __name__ == '__main__':
    verify()
    events = claims()
    prices, snapshots = panels(events,intraday(events))
    conditioning(prices,snapshots)
    appendix(events,prices)
    plot(prices['US10Y'])
    summary(events,prices,snapshots)
