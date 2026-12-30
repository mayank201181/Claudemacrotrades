"""D11.2. CFTC 043602, release-dated 3y records and subsequent own-market closes."""
import json
import re

import numpy as np
import pandas as pd

from common import BRICK, NAVY, TEAL, chart, finish, fmt, price, record, report_states, states, table
from sources import CACHE, CODE, END, OUTPUT, PINS, WORK, verify

BACKFILL = pd.Timestamp('2010-12-03')
FIRST = pd.Timestamp('2010-07-20')
H = [5, 10, 20]
LABELS = ['+5', '+10', '+20']
RULES = {'contracts':'Contracts', 'scaled':'% of OI'}
NAMES = {'ZN':'ZN %', 'US10Y':'10y bp'}
TITLE = 'Ten-year Treasury futures · leveraged-fund shorts'
WINDOW = ('3 Dec 2010–24 Dec 2026. CFTC publication-day mark to the 5th, 10th and 20th subsequent '
          'own-market closes. Pre-state at the prior session’s close. '
          '[Dates and 31 December legs](t02_weeks.md).')


def archive(name):
    columns = {
        'CFTC_Contract_Market_Code':'contract',
        'FutOnly_or_Combined':'type',
        'As_of_Date_In_Form_YYMMDD':'holdings',
        'Open_Interest_All':'oi',
        'Lev_Money_Positions_Long_All':'lf_long',
        'Lev_Money_Positions_Short_All':'lf_short',
        'Asset_Mgr_Positions_Long_All':'am_long',
        'Asset_Mgr_Positions_Short_All':'am_short',
    }
    raw = pd.read_csv(CACHE/name, encoding='latin1', dtype=str, usecols=list(columns)).rename(columns=columns)
    d = raw[raw.contract.str.strip() == '043602'].copy()
    assert d.type.str.strip().eq('FutOnly').all()
    d.holdings = pd.to_datetime(d.holdings.str.strip(), format='%y%m%d')
    d = d.drop(columns=['type','contract']).set_index('holdings').sort_index()
    v = d.apply(pd.to_numeric)
    assert v.index.is_unique and (v >= 0).all().all() and v.oi.gt(0).all()
    assert v.le(v.oi, axis=0).all().all() and (v == v.astype('int64')).all().all()
    return v.astype('int64')


def tape():
    """Backfilled TFF history is available from 3 Dec 2010. No synthetic Tuesday rows."""
    raw = pd.concat([archive(f'tff{year}.zip') for year in range(2010,2027)]).loc[:'2026-12-21']
    old = archive('back.zip')
    assert raw.index.is_unique and raw.index.min() == FIRST
    both = raw.index.intersection(old.index)
    assert old.loc[both].equals(raw.loc[both])
    shared = pd.read_csv(OUTPUT/'positions.csv', dtype={'contract':str}, parse_dates=['report','released'])
    z = shared[shared.asset.eq('US10Y')].set_index('report')
    assert z.contract.eq('043602').all() and z.index.equals(raw.index)
    assert raw[['oi','lf_long','lf_short']].equals(z[['oi','long','short']].set_axis(['oi','lf_long','lf_short'],axis=1))
    assert z.released.is_monotonic_increasing and z.released.is_unique
    for date, file in [('2026-12-16','financial_lf121626.htm'),('2026-12-21','financial_lf122126.htm')]:
        text = (CACHE/file).read_text(encoding='latin1')
        match = re.search(r'CFTC Code #043602\s+Open Interest is\s+([\d,]+)\s+Positions\s+([^\r\n]+)',text)
        counts = [int(x.replace(',','')) for x in match[2].split()]
        row = raw.loc[date]
        assert int(match[1].replace(',','')) == row.oi
        assert counts[3:5] == [row.am_long,row.am_short] and counts[6:8] == [row.lf_long,row.lf_short]
    d = pd.concat([old.loc[old.index < FIRST],raw])
    d['event'] = z.released
    d['public'] = d.event.fillna(BACKFILL)
    d['lf'] = d.lf_long - d.lf_short
    d['am'] = d.am_long - d.am_short
    d['lf_pct'] = 100*d.lf/d.oi
    d['am_pct'] = 100*d.am/d.oi
    d['turn'] = (d.event.dt.strftime('%m%d').ge('1210') | d.event.dt.strftime('%m%d').le('0115'))
    d['eligible'] = d.event.ge(BACKFILL)
    assert d.eligible.sum()==840 and d.public.max()==pd.Timestamp('2026-12-23')
    assert d.index.max() < END and d.index.is_monotonic_increasing
    return d


def records(d):
    """At t, compare with observations in (t minus three calendar years, t).

    Use the latest available observation per holdings week. In the only
    double week the Wednesday observation can replace Monday only on Friday.
    """
    weeks = d.index.to_period('W-SUN').asi8
    assert set(np.diff(weeks)) == {0,1}
    assert d.index[np.flatnonzero(np.diff(weeks)==0)].tolist()==[pd.Timestamp('2026-12-14')]
    j = d.index.searchsorted(d.index-pd.DateOffset(years=3), side='right')
    # A new low must be absent in the 12 preceding distinct weeks. Back observations
    # used to judge those weeks enter only when their own vintage has become public.
    week_start = weeks.searchsorted(weeks-12)
    refs = np.flatnonzero(d.eligible)
    first_test = week_start[refs[0]]
    d['prior_n'] = pd.Series(pd.NA, index=d.index, dtype='Int64')
    counts = np.zeros(len(d), dtype=int)
    for tag, lf, am in [('contracts','lf','am'),('scaled','lf_pct','am_pct')]:
        low = np.full(len(d), np.nan)
        high = low.copy()
        x,y = d[lf].to_numpy(),d[am].to_numpy()
        for i in range(first_test,len(d)):
            old = np.arange(j[i],i)
            old = old[weeks[old] < weeks[i]]
            old = old[np.r_[np.diff(weeks[old])>0, True]]
            assert 155 <= len(old) <= 157 and (np.diff(weeks[old])==1).all()
            assert d.public.iloc[old].max() <= max(BACKFILL,d.event.iat[i])
            counts[i] = len(old)
            low[i],high[i] = x[old].min(),y[old].max()
        short = (x<0) & (x<low)
        match = (y>0) & (y>high)
        first = np.array([short[i] and not short[week_start[i]:i].any() for i in range(len(d))])
        d[tag+'_prior_low'] = np.where(d.eligible, low, np.nan)
        d[tag+'_prior_high'] = np.where(d.eligible, high, np.nan)
        for name,values in [('record',short),('am_match',match),('first',first)]:
            d[tag+'_'+name] = pd.Series(values,index=d.index).astype('boolean').where(d.eligible)
    d.loc[d.eligible, 'prior_n'] = counts[d.eligible]
    out = d[d.eligible].copy()
    assert out.contracts_first.sum()==10 and out.scaled_first.sum()==8
    assert (out.contracts_first & out.scaled_first).sum()==5
    assert not out.iloc[-1].contracts_record and not out.iloc[-1].scaled_record
    assert out.loc['2026-12-08','contracts_record'] and not out.loc['2026-12-08','contracts_first']
    assert out.loc['2026-11-24','contracts_first'] and not out.loc['2026-11-24','scaled_record']
    d.to_csv(CODE/'t02_positions.csv',float_format='%.12g')
    return out.reset_index().set_index('event', drop=False)


def delta(asset, start, end):
    return (100*(end/start-1) if asset=='ZN' else 100*(end-start)).round(10)


def follow(p, asset):
    """Attach own-session changes to public dates, without skipping a missing mark."""
    px = price(asset)
    s = states(asset,kind='price' if asset=='ZN' else 'yield')
    if asset=='ZN':
        blanks = pd.read_csv(OUTPUT/'ZN_blank.csv',parse_dates=['date'])
        missing = pd.DatetimeIndex(blanks.date).intersection(price('SPX').index).difference(px.index)
        missing = missing[missing>=pd.Timestamp('2010-01-01')]
        assert missing.equals(pd.to_datetime(['2014-03-18','2016-12-21']))
        px = px.reindex(px.index.union(missing))
    assert px.reindex(pd.date_range('2026-12-22',END)).notna().all()
    day = px.index.to_series()
    m = pd.DataFrame({'entry':px})
    final = day.groupby(day.dt.year).transform('max')
    for h,key in zip(H,LABELS):
        end = day.shift(-h)
        observed = px.notna().rolling(h+1).sum().shift(-h).eq(h+1)
        end_level = px.shift(-h).where(observed)
        m[f'end_{h}'] = end
        m[f'level_{h}'] = end_level
        m[key] = delta(asset, px, end_level)
        dec = final.where(observed & end.dt.year.gt(day.dt.year))
        dec_level = px.reindex(dec).set_axis(px.index)
        m[f'turn_{h}'] = dec
        m[f'to_Dec31_{h}'] = delta(asset, px, dec_level)
        m[f'from_Dec31_{h}'] = delta(asset, dec_level, end_level)
        a,b = m[f'to_Dec31_{h}'],m[f'from_Dec31_{h}']
        compound = a+b+(a*b/100 if asset=='ZN' else 0)
        np.testing.assert_allclose(compound.dropna(),m.loc[dec.notna(),key],atol=1e-8)
    # The price controls stop at the last session strictly before the
    # publication date, even when the reference mark precedes CFTC's release.
    z = p.join(m).join(s.reindex(px.index).shift(1))
    signals = z.contracts_first | z.scaled_first
    assert z.loc[signals,'pre'].lt(z.loc[signals,'event']).all()
    assert z.loc[signals,['entry','+5','+10']].notna().all().all()
    assert z.loc[signals & z['+20'].isna(),'event'].tolist()==[pd.Timestamp('2026-11-30')]
    target = z.iloc[-1].copy()
    assert target.pre==pd.Timestamp('2026-12-22')
    for tag,name in RULES.items():
        v = z[z[tag+'_first']].copy()
        v['context'] = np.where(v[tag+'_am_match'],'AM record','No AM record')
        label = name+' · '+NAMES[asset]
        window = f'{NAMES[asset]}, cumulative. {WINDOW} Reference uses the close preceding the 23 Dec 2026 report.'
        nearest = record('02',asset,v,target,LABELS,window,label=label,base=z)
        assert len(nearest)==5
    return z


def save_paths(results):
    keys = ['event','holdings','contracts_first','scaled_first','contracts_am_match',
            'scaled_am_match','turn','entry']
    for h in H:
        keys.extend([f'end_{h}',f'level_{h}',f'+{h}',f'turn_{h}',f'to_Dec31_{h}',f'from_Dec31_{h}'])
    paths = pd.concat([z[keys].assign(asset=a) for a,z in results.items()], ignore_index=True)
    paths[['asset',*keys]].to_csv(CODE/'t02_paths.csv',index=False,float_format='%.12g')


def share(x, down=True):
    v=x.dropna()
    return f'{int((v<0).sum() if down else (v>0).sum()):,}/{len(v):,}'


def triplet(z,a):
    cells = [z[h].dropna() for h in LABELS]
    values = [fmt(v.median(),2 if a=='ZN' else 1) for v in cells]
    ns = [len(v) for v in cells]
    if len(set(ns)) == 1:
        return ' / '.join(values)+f' ({ns[0]})'
    return ' / '.join(f'{v} ({n})' for v,n in zip(values,ns))


def summary(p, results, controls=False):
    groups = [('All releases', p.eligible)]
    for tag,name in RULES.items():
        episode = p[tag+'_first']
        matched = p[tag+'_am_match']
        groups.append((f'**{name}**',episode))
        for suffix,subset in [('AM high',matched),('no AM high',~matched)]:
            if controls:
                groups.append(('All · '+name+' · '+suffix,subset))
            groups.append((name+' · '+suffix,episode & subset))
    groups.extend([('All 10 Dec–15 Jan',p.turn),
                   ('Contracts · turn', p.turn & p.contracts_first),
                   ('% of OI · turn', p.turn & p.scaled_first)])
    rows=[]
    for label,mask in groups:
        f,r = (results[a][mask] for a in NAMES)
        rows.append([label,triplet(f,'ZN'),triplet(r,'US10Y'),share(f['+10']),share(r['+10'],False)])
    return table(['Publications','ZN %','10y bp','ZN ↓ +10','10y ↑ +10'],rows)


def turn_legs(results):
    rows=[]
    for a,z in results.items():
        for h in H:
            cross=z[z['turn_'+str(h)].notna()]
            d=cross[cross.contracts_first|cross.scaled_first]
            assert d.index.tolist()==[pd.Timestamp('2023-12-29')]
            case=d.iloc[0]
            def both(frame):
                return ' / '.join(fmt(frame[f'{leg}_{h}'].median(),2 if a=='ZN' else 1)
                                  for leg in ('to_Dec31','from_Dec31'))+f' ({len(frame)})'
            rows.append([NAMES[a], f'+{h}',case[f'turn_{h}'].date(),case[f'end_{h}'].date(),
                         both(d),both(cross)])
    return table(['Series','Horizon','31 Dec mark','End','29 Dec 2023','All crossing dates'],rows)


def signed_count(n):
    return f'{int(n):,}'.replace('-', '−')


def detail(p,results):
    rows=[]
    episodes=p[p.contracts_first|p.scaled_first]
    for d,r in episodes.iterrows():
        def label(tag):
            return ('AM high' if r[tag+'_am_match'] else 'Yes') if r[tag+'_first'] else '—'
        moves = [' / '.join(fmt(z.at[d,k], 2 if a=='ZN' else 1) for k in LABELS)
                 for a,z in results.items()]
        rows.append([d.date(),r.holdings.date(),label('contracts'),label('scaled'),signed_count(r.lf),
                     fmt(r.lf_pct),f'{r.am:,}',fmt(r.am_pct),*moves])
    history=table(['Published','Held','Contracts','% of OI','LF net','LF %','AM net','AM %','ZN %','10y bp'],rows)
    z=results['ZN']
    assert p.loc[p.contracts_first,'scaled_record'].sum()==7
    assert p.scaled_record.sum()==45 and p.contracts_record.sum()==47
    assert not p.loc[p.turn & p.contracts_first,'contracts_am_match'].any()
    assert not p.loc[p.turn & p.scaled_first,'scaled_am_match'].any()
    url='https://github.com/mayank201181/Claudemacrotrades/blob/'+PINS['c12']+'/research/c12/code/'
    data=price('ZN')
    text=f"""# 10-year Treasury futures · CFTC release dates

[Scan](../stands_out.md) · [All reports and thresholds](t02_positions.csv) · [All publication marks and both year-end legs](t02_paths.csv) · [State splits and nearest five](t02_states.md) · [Source files and hashes](market_sources.csv)

## When a three-year short first appeared

{WINDOW.split(' [Dates')[0]} LF and AM are leveraged funds and asset managers. Both nets are outright longs less shorts, shown in contracts and as a percentage of the same report’s open interest. Each outcome cell lists **+5 / +10 / +20**, cumulative. ZN is a percentage price change. The US 10-year constant-maturity yield is a bp change.

**Yes** marks a first short in a 13-week window. **AM high** adds a matching three-year positive net long record on that exact report using the same units. No second spacing filter is imposed on AMs. A dash in the signal columns means no qualifying first short. In the return columns it means the horizon has yet to close.

{history}

Seven of the ten contract starts also set a scaled short record, against 45/840 scaled records across all eligible releases. Only five were simultaneous episode starts, against 8/840 scaled starts overall. The scaled records published on 7 Aug 2015 and 5 Jan 2024 were repeats. During 10 Dec–15 Jan there were three contract starts, one scaled start and no matching AM highs on those four dates. The +20 endpoints of the 30 Nov 2026 episode were pending on 24 Dec.

## Same-horizon medians (n) and +10 direction

{summary(p,results,controls=True)}

Counts in parentheses apply to all three horizons unless printed individually. Each AM split also shows the comparison across all publications in the same AM state. The two right columns count a strictly lower ZN or higher yield from release-day mark to +10. All-release rows include the selected episodes. The turn sample uses publication dates from 10 December to 15 January inclusive. Story unknown.

## Paths crossing 31 December

The only qualifying start crossing year-end was 29 Dec 2023, the last trading day of that year. Each cell gives release-day mark → final December mark / final December mark → horizon in the indicated units (n). All crossing dates use the same horizon and each year’s final observed December close. Every comparison path has its own endpoints in [the ledger](t02_paths.csv).

{turn_legs(results)}

## Construction and limits

- [CFTC TFF futures only](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm), CBOT 043602, all maturities. Annual ZIPs start with positions on 20 Jul 2010. The 19 publications from 23 Jul through 29 Nov lack a public three-year history. The [C12 source notes]({url}tff_sources.md) date the June 2006 backfill to 3 Dec 2010. It first enters then, including when checking the preceding 12 weeks. The [C12 publication calendar]({url}tff_calendar.csv) preserves delayed reports. We use the corrected 26 Mar 2019 position on 3 Apr. Revisions can differ from first prints.
- For each report, compare a strictly negative LF net with the previous minimum on holdings dates after the date three calendar years earlier, excluding the current week. For AMs, use the previous maximum. The contract and open-interest screens run independently. Keep a record if no such LF low occurred in the prior 12 distinct holdings weeks. Every comparison uses only reports public by the decision date. The 14 and 16 Dec 2026 snapshots were separately published on 16 and 18 Dec. After the Friday release, the later snapshot supplies that week’s value. Neither made a new low.
- Publication day sets the horizon. The ZN settlement and the US 10y yield mark can precede the usual 15:30 New York release. These are state comparisons. The prior session’s close anchors the price controls. Only the previous public report can enter the pre-state. The comparison reference is 22 Dec, before publication on 23 Dec. The 21 Dec positions appear in the [23 Dec report](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf122126.htm).
- Unadjusted nearby ZN can jump at contract switches. Of 840 eligible releases, {int(z.entry.isna().sum())} lack a ZN mark on the publication date and {int(results['US10Y'].entry.isna().sum())} lack a yield mark. No shift to another start. The two unresolved ZN observations on 18 Mar 2014 and 21 Dec 2016 invalidate any crossing window or affected lookback. The Yahoo settlement calendar has no ZN close on Good Friday 2021, 2023 or 2026 despite a Treasury yield quote. [22–24 Dec checks](market_coverage.csv) give the closing levels. The 24 Dec marks were {data.loc[END]:.6f} for ZN and {price('US10Y').loc[END]:.2f}% for the 10y.
"""
    (CODE/'t02_weeks.md').write_text(text)


def figure(z):
    obs = z[z.scaled_first].sort_index(ascending=False)
    y = np.arange(len(obs))
    fig,ax = chart('Seven of eight scaled short episodes saw ZN fall over ten settlements',
                   f'3 Dec 2010–24 Dec 2026  •  ZN change from the CFTC publication-day mark to +10, %  •  All dates lower {share(z["+10"])}',5.0)
    fig.subplots_adjust(left=.164, right=.943, top=.79, bottom=.185)
    ax.grid(False)
    ax.grid(axis='x',zorder=-2)
    ax.set_yticks(y,obs.index.strftime('%d %b %Y'))
    for mask,color,name in [(obs.scaled_am_match,TEAL,'AM long record'),
                            (~obs.scaled_am_match,BRICK,'No AM record')]:
        idx = mask.to_numpy(dtype=bool)
        ax.barh(y[idx],obs['+10'][idx],height=.52,color=color,label=f'{name} (n={idx.sum()})',zorder=2)
    ax.axvline(0,color=NAVY,lw=1.2)
    ax.legend(loc='lower center',bbox_to_anchor=(.5,1.005),ncol=2,borderaxespad=0.,fontsize=8.5)
    for j,v in enumerate(obs['+10']):
        ax.text(v+(-.023 if v<0 else .023),j,fmt(v),ha='right' if v<0 else 'left',va='center',
                color=NAVY,fontsize=9)
    ax.set_xlim(-1.5,.75)
    ax.set_ylim(-.6,len(obs)-.4)
    ax.set_xticks(np.arange(-1.5,.76,.25))
    footer=(f'Median {fmt(obs["+10"].median())}% (n={len(obs)}) vs {fmt(z["+10"].median())}% across all eligible releases (n={z["+10"].count()}). '
            'Records use net positions / open interest over three years. AM marks a simultaneous asset-manager high. CFTC 043602 and nearby ZN, including rolls.')
    finish(fig,'02',footer)


def publish(p,results):
    z=results['ZN']
    a=z[z.scaled_first]
    last=p.iloc[-1]
    old=p[p.holdings>last.holdings-pd.DateOffset(years=3)]
    record_day=old.lf.idxmin()
    share_day=old.lf_pct.idxmin()
    assert (record_day, share_day)==(pd.Timestamp('2026-12-11'),pd.Timestamp('2025-09-05'))
    assert z.pre.iloc[-1]==pd.Timestamp('2026-12-22') and z.w.iloc[-1]<0
    hit=share(a['+10'])
    base=share(z['+10'])
    def by_week(up):
        moves=z.w.gt(0) if up else z.w.lt(0)
        return f'{share(z.loc[moves & z.scaled_first,"+10"])} vs {share(z.loc[moves,"+10"])}'
    title=('The December record in contracts did not survive scaling. '
           f'ZN fell from the publication-day mark to +10 settlements in {hit} episodes that set a three-year short record as a share of open interest.')
    desc=(f'From each CFTC publication-day mark to +10 settlements, ZN fell on {base} eligible dates from 3 Dec 2010 through 24 Dec 2026. '
          f'Median {fmt(a["+10"].median())}% (n={len(a)}) vs {fmt(z["+10"].median())}% (n={z["+10"].count()}).')
    caveat=(f'When ZN had fallen over the preceding five settlements, it fell again in {by_week(False)} at +10. '
            'The 23 Dec release set neither record. Nearby ZN includes rolls and matching AM longs cannot identify a basis position.')
    rejection=(f'The 11 Dec 2026 contract record was {abs(p.loc[record_day,"lf_pct"]):.2f}% of OI, '
               f'below the three-year short peak of {abs(p.loc[share_day,"lf_pct"]):.2f}%.')
    item=dict(topic=TITLE,headline=title,n=len(a),base_rate=desc,caveat=caveat,
              assets=list(NAMES),as_of='2026-12-24',why_rejected=rejection)
    note=f"""## 2. Ten-year Treasury futures · the short record disappears after scaling

**The 23 Dec release set neither record.** Leveraged funds held {signed_count(last.lf)} contracts net on 21 Dec, {fmt(last.lf_pct)}% of open interest. The 11 Dec release set a contract low of {signed_count(p.loc[record_day,'lf'])}, extending the 30 Nov episode. Its {fmt(p.loc[record_day,'lf_pct'])}% stayed above the three-year low of {fmt(p.loc[share_day,'lf_pct'])}% published 5 Sep 2025.

**3 Dec 2010–24 Dec 2026 · publication-day mark → +5 / +10 / +20 own closes.** Cumulative medians (n), with one n for equal counts. Count the first three-year low after 12 report weeks without one. AM high means asset managers simultaneously set a three-year net long record in the same units. The reference mark can precede publication. The filings cannot identify a basis hedge.

{summary(p,results)}

**Prior five ZN closes.** At +10 after scaled records, ZN fell in {by_week(True)} after a weekly gain and {by_week(False)} after a loss. ZN fell over the week to 22 Dec. The only year-crossing episode began on 29 Dec 2023, already the final December mark. The full change came in January. Turn story unknown.

[Publication dates, 31 Dec legs and clock caveats](code/t02_weeks.md) · [All prior states and five nearest](code/t02_states.md). Nearby ZN includes roll changes.

![ZN change ten settlements after the eight scaled short records](charts/t02.png)

**Sources wanted** Official matching ZN settlements for 18 Mar 2014 and 21 Dec 2016 and unrevised, time-stamped first releases for corrected weeks.
"""
    (WORK/'t02.md').write_text(note)
    (WORK/'t02.json').write_text(json.dumps(item,ensure_ascii=False,indent=2)+'\n')
    (WORK/'t02.bullet').write_text(f'**ZN** fell in {hit} scaled short episodes vs {base} eligible CFTC publication marks to +10 settlements. '
                                  f'After a down week, {by_week(False)}. The 23 Dec report cleared neither three-year threshold.\n')


def main():
    verify()
    p=records(tape())
    results={a:follow(p,a) for a in NAMES}
    save_paths(results)
    report_states('02',TITLE)
    detail(p,results)
    figure(results['ZN'])
    publish(p,results)
    print('T02 · 840 eligible releases, 10 contract starts and 8 scaled starts, 5 in common.')


if __name__=='__main__':
    main()
