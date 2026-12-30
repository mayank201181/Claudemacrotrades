"""Turn the fixed response panels into compact human tables and wide CSV extracts."""
from study import *
from reference import LABEL
from brief import ORDER, fmt

BINS=['small','medium','large']
STATE=['hike','bond','dollar','stock','joint']
SYNOPSIS={
 'Dallas':'The national signal matters more than the regional reaction. The first-hour dollar did little on a Dallas beat.',
 'Chicago':'An unusually weak dollar often preceded a large miss. The outcome label arrives too late to use that observation as a forecast.',
 'M':'The headline carries more of the first-hour Treasury response than the prices series. On 5 January JOLTS shares this clock.',
 'M_prices':'A price beat had a weak first-hour rates response and the wrong sign on EURUSD. The commodity vote is better at predicting the number than the market.',
 'M_orders':'Only 24 own polls. The first 12 lack a scale. Distinguish a sharp response from a repeatable one.',
 'M_employment':'The two-year response is weaker than for the headline. The district sign itself missed more often than it hit.',
 'S':'The rates move was substantial before minute 15. By the close the average continuation lost more than a tick.',
 'S_prices':'A price surprise here came with more rates response than in manufacturing, on far fewer dates.',
 'S_orders':'Large co-moves on a short survey history. No two-reporter signal for orders.',
 'S_employment':'A comparatively large rates response on few prints. These minutes also contain the services headline.',
 'NFP':'The cleanest immediate rates and dollar response. On the last-hike conflicts, the other two numbers often won.',
 'U3':'Positive means more unemployment in the raw table. In the aligned counts, a lower rate means tighter labour conditions.',
 'AHE':'Immediate sensitivity is clear. A 15-minute continuation rule sees exactly the same prices as payrolls.',
 'ADP':'The 08:15 New York clock precedes much of the futures archive. The price table uses the separately labelled two-year CFD.',
 'JOLTS':'The first-hour dollar tracked the print. Continuation into the close has been weak. The January overlap limits attribution.',
 'es':'An early national lead does not guarantee a sustained euro response. The one-hour move was small against the noise of the close.',
 'fr':'Only national CPI with its own y/y poll. The French monthly fallback belongs only to the inherited three-country flag.',
 'de':'The national number arrives after the states. The residual euro response to the national poll error was small.',
 'ea':'The first-hour euro response was flat on average. Late EURGBP continuation is a separate result from the three-beat test.',
 'ec':'Same timestamp as headline, fewer usable own polls. The strongest recent EURGBP continuation came on exact core prints.'
}


def wide(a):
    v=a[a['size']!='all'].copy()
    i=['release','asset','span','size','side','unit']
    p=v.pivot(index=i,columns='horizon',values=['n','mean','median','positive','flat','paired','paired_mean','ordinary','difference'])
    p.columns=[f'{h}_{val}' for val,h in p.columns]
    return save('reactions',p.reset_index())


def number(v):
    return fmt(v,3 if abs(v)<.1 else 2,True) if pd.notna(v) else '—'


def value(b):
    if not len(b):
        return '—'
    a=b.iloc[0]
    return f"{number(a['mean'])} ({int(a.n)})"


def cover(m):
    rows=[]
    for (rel,asset),z in m.groupby(['release','asset']):
        r=dict(release=rel,asset=asset,unit=UNITS[asset][0],cost=UNITS[asset][2])
        for h in HORIZONS+['pre','follow_close','follow_next']:
            r[h]=z[h].count()
            r['paired_'+h]=z[[h,'c_'+h]].dropna().shape[0]
        rows.append(r)
    save('coverage',rows)


def readout():
    a=read('F1_F5')
    wide(a)
    a=a[a.span.eq('all')]
    d=read('F2').query('span=="all" and size=="all" and horizon=="m60"')
    b=read('F3').query('span=="all"')
    m=read('market_events')
    cover(m)
    x=read('events')
    sections=[]
    for k in ORDER:
        if k not in SYNOPSIS:
            continue
        ea=k in EU
        focus='EURUSD' if ea else 'US2CFD' if k=='ADP' else 'TU'
        unit='pips' if ea else '1/128 point'
        w=a[(a.release==k)&(a.asset==focus)]
        count=x[(x.release==k)&x.year.between(2010,2026)&x.market_ok&x.surprise.notna()]
        pieces=['',f'## {LABEL[k]}','',SYNOPSIS[k],'',
                f'**{focus} · {unit}**. Raw means with window counts. {len(count)} dated packets with own polls, '
                f'{count["size"].eq("unscaled").sum()} without scale and {count["size"].eq("exact").sum()} exact.','',
                '| Error | +5 | +15 | +30 | +60 | Close | Next |','|---|---:|---:|---:|---:|---:|---:|']
        cells=[(size,side) for size in BINS for side in ['miss','beat']]
        cells+=[('exact','flat'),('unscaled','miss'),('unscaled','beat')]
        for size,side in cells:
            cell=w[(w['size']==size)&(w.side==side)]
            if size not in BINS and cell.empty:
                continue
            nums=' | '.join(value(cell[cell.horizon.eq(h)]) for h in HORIZONS)
            label='Exact' if size=='exact' else f'{size.title()} {side}'
            pieces.append(f'| {label} | {nums} |')
        first=a[(a.release==k)&a['size'].eq('all')&a.horizon.eq('m60')]
        assets=['FGBS','FGBL','BundCFD','EURUSD','EURGBP'] if ea else ['TU','TY','EURUSD','USDJPY','DX','DXY','ES','SPX','SPCFD']
        if k=='ADP':
            assets+=['US2CFD','US10CFD','DollarCFD']
        pieces.extend(['','- Aligned hour · '+', '.join(s+' '+value(first[first.asset.eq(s)]) for s in assets)+'.'])
        second=d[(d.release==k)&d.asset.eq(focus)]
        parts=[value(second[second.state.eq(t)]) for t in STATE]
        pieces.append('- Miss less beat, absolute hour · '+' / '.join(parts)+' in state order.')
        follow=b[b.release.eq(k)&b.asset.eq(focus)]
        parts=[]
        for size in [*BINS,'all']:
            g=follow[follow['size'].eq(size)]
            if g.empty:
                continue
            pair=[]
            for h in ['close','next']:
                sub=g[g.horizon.eq(h)]
                if sub.empty:
                    pair.append('—')
                else:
                    f=sub[sub.rule.eq('follow')].iloc[0]
                    fade=sub[sub.rule.eq('fade')].iloc[0]
                    pair.append(f"{number(f['mean'])}/{number(fade['mean'])} ({int(f.n)})")
            parts.append(size+' '+' → '.join(pair))
        pieces.append('- Net follow/fade, close → next · '+', '.join(parts)+'.')
        whole=follow[follow['size'].eq('all')&follow.horizon.eq('close')&follow.rule.eq('follow')]
        if len(whole):
            q=whole.iloc[0]
            pieces.append(f"- Follow positive {int(q.positive)}/{int(q.n)} by the close. On {int(q.paired)} matched dates the mean was "
                          f"{number(q.paired_mean)} against {number(q.ordinary)} at the ordinary clock.")
        pre=w[w['size'].eq('all')&w.horizon.eq('pre')]
        if len(pre):
            q=pre.iloc[0]
            pieces.append(f"- Prior two sessions · {int(q.positive)}/{int(q.n)} aligned, {int(q.flat)} flat. "
                          f"Mean {number(q['mean'])}. Matched {number(q.paired_mean)} against {number(q.ordinary)} on {int(q.paired)} dates.")
        else:
            pieces.append('- Prior two sessions · no aligned window on this tape.')
        sections.extend(pieces)
    # Services has no own forecast. Report the shared clock once per date
    # without assigning the joint move to an individual component.
    sections+=['','## Euro services','',
        'Zero credible own survey pairs. These are raw changes at the shared euro flash clock, one observation per date and asset. '
        'The rows use the headline calendar. They cannot distinguish a services beat from a miss. '
        'FX in pips, German futures and CFD in 0.01 points.','',
        '| Shared clock | +5 | +15 | +30 | +60 | Close | Next |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for asset in ['EURUSD','EURGBP','FGBS','FGBL','BundCFD']:
        d=m[m.release.eq('ea')&m.asset.eq(asset)]
        assert d.day.is_unique
        vals=[f'{number(d[h].mean())} ({d[h].count()})' if d[h].count() else '—' for h in HORIZONS]
        sections.append('| '+asset+' | '+' | '.join(vals)+' |')
    return '\n'.join(sections)


def run():
    text=(ROOT/'code'/'reaction_intro.md').read_text().rstrip()+'\n'+readout()+'\n'
    (ROOT/'reaction.md').write_text(text)


if __name__=='__main__':
    run()
