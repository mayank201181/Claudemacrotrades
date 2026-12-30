"""D16 topic 2 human-readable tables and checks against the frozen mark ledger."""
import json
import math
import pandas as pd
from t02_inputs import HOME, DETAIL

ASSETS=['TU','TY','DXY','DX','USDJPY','ES','Gold']
LABELS={'m30':'10:30 NY','m60':'11:00 NY','close':'Same close','next':'Next close',
        'after30':'10:30 to close','daily0':'D−1 to D0','daily1':'D−1 to D+1','overnight':'D0 to D+1'}


def forward():
    out=[]
    for src,stamp in [('tv','2026-12-29T18:00:19Z'),('fxs','2026-12-29T14:36:23Z'),
                      ('fflive','2026-12-28T01:53:50Z'),('mfb','2026-12-28T01:54:18Z')]:
        d=json.loads((HOME/'.cache/t01'/f'{src}.json').read_text())
        for r in d if isinstance(d,list) else d['events']:
            name=r.get('title',r.get('name',''))
            when=r.get('date_utc',r.get('datetime',r.get('date')))
            if 'ISM Manufacturing' in name and 'New Orders' not in name and when>='2026-12-30':
                out.append(dict(source=src,snapshot_utc=stamp,release_utc=when,title=name,
                                forecast=r.get('forecast',r.get('consensus')),previous=r.get('previous')))
    f=pd.DataFrame(out)
    assert f[f.release_utc.str.startswith('2027-01-05')].source.nunique()==4
    assert set(f[f.source.eq('tv')].forecast.dropna().astype(float))=={55.1,69.3}
    f.to_csv(DETAIL/'t02_future.csv',index=False)


def render():
    x=pd.read_csv(DETAIL/'t02_reactions.csv')
    m=pd.read_csv(DETAIL/'t02_moves.csv').query('regime=="all"').set_index(['asset','cell','window'])
    left=pd.read_csv(DETAIL/'t02_remaining.csv').query('regime=="all"').set_index(['asset','cell'])
    v=pd.read_csv(DETAIL/'t02_bond_votes.csv').query('cell=="discord" & split=="none"')
    out=[]
    def put(z=''): out.append(z)
    def pair(r,prefix=''):
        return f"{int(r[prefix+'up'])}/{int(r[prefix+'n'])} · {r[prefix+'median_bp']:+.1f}" if r[prefix+'n'] else '—'
    put("""# 2. US manufacturing ISM when the headline and prices disagree

## Which number did futures follow?

January 2007 through December 2026 by **release date**. A positive surprise implies lower Treasury futures for this count, a negative one implies higher futures. Flats count for neither number. Zero surprises have no directional vote. The 87 disagreements contain 39 headline misses with a prices beat and 48 of the reverse. Ordinary means all other comparable ISM days, including when one series ties.

From the bar ending at 10:00 New York immediately before publication to each indicated end. Same and next US session closes are 15:00 NY for TU and TY, except 14:00 on 3 July 2007. Raising years are 2017–18, 2022–23 and 2026 as specified, irrespective of the most recent meeting. Each entry counts matches / n.

| Future | Years | End | Headline | Prices | Headline, ordinary | Headline, all | Prices, ordinary | Prices, all |
|---|---|---|---:|---:|---:|---:|---:|---:|""")
    for row in v[v.window.isin(['m30','m60','close','next'])].to_dict('records'):
        fmt=lambda k: f"{row[k+'_follow']}/{row[k+'_n']}"
        cells=[fmt(k) for k in ['headline','prices','ordinary_headline','all_headline','ordinary_prices','all_prices']]
        put('| '+' | '.join([row['asset'],row['regime'],LABELS[row['window']],*cells])+' |')
    put("""
**Size and third vote.** At 15:00, TY followed the headline 27/39 times when its absolute standardised shock was larger and 25/43 when prices had the larger shock, against 82/148 ordinary and 137/235 all nonzero headlines. Another five conflicts lack a reliable size ranking. Employment had a directional poll surprise for 46 conflicts. It matched the TY sign in 25/46 vs 27/64 ordinary and 52/110 overall. [Full count table](t02_bond_votes.csv) includes both tenors, both directions and missing employment as a separate group.

## Direction and size by market

All four main windows start from the **last print before 10:00 NY**. The 30- and 60-minute endpoints are 10:30 and 11:00 NY. Same and next close mean that session or the following session at 15:00 for TU, TY and DX futures, 17:00 for DXY and USDJPY, 16:00 for ES and 13:30 for gold. Short sessions use 14:00 for notes on 3 July 2007 and 13:00 for ES on 3 July 2018 and 3 July 2023. After 30 minutes shows the incremental change from 10:30 to the same close in bp of the pre-release price.

Cells are **up / n · median price bp**. The first two columns are ordered headline, prices. Ordinary and all always use the same asset and observation window. [Full moves](t02_moves.csv) also show down counts, median absolute moves, ordinary releases sharing the headline sign and all releases sharing that sign, with separate raising-year rows. [Dates, exact clocks and paths](t02_reactions.csv) keep blanks for missing endpoints. Do not read the sparser samples as a continuous panel.""")
    for title,windows in [('Release anchors',['m30','m60','close','next','after30']),
                          ('Daily anchors',['daily0','daily1','overnight'])]:
        put('\n### '+title+'\n')
        if title=='Daily anchors':
            put('D−1, D0 and D+1 are the prior, release and immediately following settlement or close. Daily changes are shown independently for every available release, including those without intraday history. No combined return switches anchors. Gold here is GC throughout. [Year-turn legs](t02_turn.csv) use the final December session where 31 December is closed.\n')
        put('| Asset | Window | Miss / beat | Beat / miss | Ordinary | All |')
        put('|---|---|---:|---:|---:|---:|')
        for a in ASSETS:
            for w in windows:
                if (a,'miss_beat',w) not in m.index:
                    continue
                u=m.loc[(a,'miss_beat',w)]
                b=m.loc[(a,'beat_miss',w)]
                put(f"| {a} | {LABELS[w]} | {pair(u)} | {pair(b)} | {pair(u,'ordinary_')} | {pair(u,'all_')} |")
    put("""
### How much remained after 10:30?

From the 10:00− anchor to the same close as above, the fraction left is the sum of 10:30-to-close moves signed by the full move, divided by the sum of absolute full moves. This weights by the terminal move and avoids dividing by tiny individual returns. A reversal can take it above 100%. It uses the final direction, which was unknown at 10:30. [Paired means and continuation counts](t02_remaining.csv) are an alternative measure.

| Asset | Miss / beat | Beat / miss | Both conflicts | Ordinary | All |
|---|---:|---:|---:|---:|---:|""")
    for a in ASSETS:
        def item(key,p=''):
            r=left.loc[a,key]
            return f"{r[p+'net_pct_left']:.1f}% ({int(r[p+'n'])})"
        put('| '+' | '.join([a,item('miss_beat'),item('beat_miss'),item('discord'),
                             item('discord','ordinary_'),item('discord','all_')])+' |')
    put("""
## Thin cases

The chance figures are descriptive one-sided binomial tails using the indicated historical proportion as a fixed probability. They assume independent observations. Changing the comparison group matters.

| THIN case, start → end NY | Cases | Ordinary | All | Chance using all | Dates in the cell, including failures |
|---|---:|---:|---:|---:|---|""")
    for asset,label,horizon in [('DXY','DXY up, beat / miss','m30'),('ES','ES up, beat / miss','m30'),
                                ('Gold','Gold down, beat / miss','m30'),('TY','TY follows headline against both parts','close')]:
        b=x[x.asset.eq(asset)&x[horizon].notna()].copy()
        if asset=='TY':
            b=b[b.headline.ne(0)]
            mask=b.discord & (b.employment*b.prices>0)
            hit=(b.headline*b.close<0)
        else:
            mask=b.cell.eq('beat_miss')
            hit=(b.m30<0) if asset=='Gold' else (b.m30>0)
        ordinary=~b.discord
        n,k,p=int(mask.sum()),int(hit[mask].sum()),float(hit.mean())
        tail=sum(math.comb(n,j)*p**j*(1-p)**(n-j) for j in range(k,n+1))
        days=', '.join(b.loc[mask,'date'])
        end='10:30' if horizon=='m30' else '15:00'
        put(f'| {label}, 10:00− → {end} | {k}/{n} | {hit[ordinary].sum()}/{ordinary.sum()} | {hit.sum()}/{len(hit)} | {tail:.1%} | {days} |')
    put("""
On the more demanding comparison, the chance of at least 20 gold declines in 24 first half-hours is **9.7%** at the 36/52 base among all headline beats, compared with about 0.2% at the 60/113 unconditional base. Other headline beats produced 16/28 declines. By the next 13:30 NY close from the same pre-print anchor, 11/24 were lower vs 30/64 ordinary and 57/115 all. The first half-hour difference did not persist.

## Prior state and closest dates

[State splits](t02_state.csv) give n, up, down and signed and absolute median price bp against ordinary and all observations in the same bucket. Prices and realisations end at the previous session close. The two-year par yield ends at its last available US mark. C12 uses 5/21-session moves, deviations from 50/200-session means, annualised 20-session realised vol divided by its preceding 252-session median, 5/21-session two-year yield changes, and the net leveraged-fund position plus three-year percentile at its publication date. Buckets show positive, negative, tied and missing separately, with cutoffs 1 for relative vol and 50 for percentile. Yield changes are bp, prior price moves and distances from means are percent. [Year splits](t02_turn.csv) give both legs of cross-turn week/month moves and daily anchors. CFTC futures-only codes are 042601, 043602, 098662, 097741 and 13874A for TU, TY, dollar, JPY and ES. JPY positioning is native yen. No TFF leveraged-fund series for gold.

[29 Dec state](t02_state_now.csv) is provisional. C12 gives equal weight to momentum, trend, yields, positions and volatility, with standardised distances and a minimum of three shared blocks. [Five closest per direction and across conflicts](t02_nearest.csv) include the observed outcomes without any outcome criterion. The TY examples use the last bar before 10:00 to the indicated session end in price bp.

| Release date | Headline / prices | 10:30 | 11:00 | Same 15:00 | Next 15:00 |
|---|---|---:|---:|---:|---:|""")
    near=pd.read_csv(DETAIL/'t02_nearest.csv')
    for r in near.query('asset=="TY" and pool=="discord"').itertuples():
        mark=lambda a: f'{a:+.1f}' if pd.notna(a) else '—'
        put('| '+' | '.join([r.date,r.cell.replace('_',' / '),*[mark(a) for a in [r.m30,r.m60,r.close,r.next]]])+' |')
    put("""
## Calendar and sources

- The [roster](t02_events.csv) was frozen before reading reactions. The [year audit](t02_calendar.csv) checks each release month against Jan 2007–Dec 2026. A literal USD search for manufacturing ISM in [ForexFactoryScraper](https://github.com/amedrycki/ForexFactoryScraper/blob/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv) returns exactly one PMI and one prices record per month. Both end on 1 Dec 2026. The [C19 release audit](https://github.com/mayank201181/Claudemacrotrades/blob/eba8be1011363e3f2a1e04b293cc72281d870445/research/c19/evidence.md) gives Reuters' initial 53.2 on 2 Jun 2014 versus the corrected 55.4, and conflicting early clocks on 3 Aug 2015. Both dates stay on the roster but are excluded from market comparisons. Construction spending and other releases in the same hour are recorded, so attribution remains uncertain.
- The [C58 ledger](https://github.com/mayank201181/Claudemacrotrades/blob/c3ae427be5ee379b78ad69f7af66540829126ee5/research/c58/tables/events.csv) supplies 153 employment actuals, 113 with forecasts from 2 Dec 2013 to 1 Dec 2026. Investing archives provide 110 forecasts and TradingView three. The preceding 83 months have no employment forecast, and the later history is intermittent. No inference from previous levels. Surprise is first available actual minus that release's forecast, divided by the sample SD of its own strictly earlier gaps after 12 observations. Early unscaled gaps retain their raw sign. Employment first scales in May 2015. The calendar forecasts cannot be verified as survey medians. [26 Dec TradingView](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys/us_calendar_tradingview_20261226.csv) differs from FF on several overlapping forecast values. [Four later dated snapshots](t02_future.csv) use [topic 1 receipts](t01_sources.csv). The Myfxbook employment forecast equals its prior level. It is excluded.
- [Source receipts](t02_sources.csv) identify timestamps, hashes and paths. TU/TY use the nl2992 Chicago 5m closing stamp plus one hour, DX its New York stamp, all through 10 Apr 2026. The latter is a separate proxy with DXY state. Yahoo ZT/ZN hourly and 5m complete the notes from May through the final Dec release. [C19 overlap checks](t02_reconcile.csv) agree to less than 0.01 price bp. DXY uses [C58 event marks](https://github.com/mayank201181/Claudemacrotrades/blob/c3ae427be5ee379b78ad69f7af66540829126ee5/research/c58/tables/windows.csv.gz), Apr 2024 to Dec 2026, and a verified same-source anchor from krishanggupta for 2 Dec 2024. The index's closing mark here is 17:00 and differs from the daily vendor mark.
- USDJPY uses OANDA minute closes through 11 Dec 2026. C58's complete 5m paths fill nine dates with incomplete minute paths after matching the pre-print anchor. OANDA daily session opens at 17:00 NY are dated the next calendar day. From Oct 2026, Yahoo 16:00 NY hourly bars end at 17:00 on that date. No daily Yahoo FX labels are used.
- [Carver](https://github.com/robcarver17/pysystemtrade/blob/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/SP500.csv) supplies hourly ES from Jan 2018 through Feb 2024. From 11 Dec 2020, the first regular half-hour label identifies the 09:30 NY opening bar. Prior timestamps are hourly UTC bar starts. [Checks](t02_es_clock.csv) use non-manufacturing-ISM 10:00–11:00 NY SPX moves from C58, with each year's correlation above 0.99. DexWilder M5 extends from Mar 2024 to 11 Mar 2026, then Yahoo hourly and 5m. Futures roll differences may affect daily comparisons.
- Gold uses Exness XAUUSD from 28 Apr 2017 to 18 Aug 2026 then GC. Friday terminals and nightly breaks put server stamps one hour late in the opening week through 5 May 2017 and on 2 Feb 2018. These were shifted back one hour. No 1 Feb 2018 print. [Non-ISM monthly checks](t02_xau_clock.csv) compare 5m changes with TY at offsets in minutes. Correlation is not stable across months. [Hourly validation](t02_clock_check.csv) compares non-ISM moves against Yahoo GC, ZT, ZN and ES. Gold and DX use GC and DXY daily state respectively. No return crosses between spot and futures.
- All daily state series and US two-year par end on 29 Dec 2026. The [22–29 Dec check](t02_audit.csv) shows no blank expected settlement or FX close. Christmas and the weekend were closed. The last futures positioning report used was dated 21 Dec and available 23 Dec. Yahoo daily grids include scheduled US equity settlement dates plus additional observed prints. Any missing scheduled close remains unknown, including TY on 30 Jun 2008 and USDJPY on 2 Jan 2017. The separate intraday panels do not depend on those daily anchors.

## Sources wanted

Verified contributor-level medians, continuous employment polls and true pre-release index, ES and gold minute history. D15’s four pinned XAU minute archives returned HTTP 404. Dukascopy XAU minute probes returned HTTP 503 and additional GitHub repository searches for earlier ES minutes returned HTTP 403. The hourly-only parts of 2026 cannot supply a half-hour observation.
""")
    (DETAIL/'t02.md').write_text('\n'.join(out).strip()+'\n')


if __name__=='__main__':
    forward()
    render()
