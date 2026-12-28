"""One dated report and two C21-shaped JSON lists generated from a validated input packet."""
from study import *
from reference import REFS, LABEL, STATES
from update import SIGNS, clean, timestamp, zulu

ORDER=['Dallas','es','Chicago','fr',*STATES,'de','M',*COMP[:3],'JOLTS','ea','ec','e_services',
       'ADP','S',*COMP[3:],'NFP','U3','AHE']
GRADES={'Dallas':'A','Chicago':'A','M':'D','S':'D','M_prices':'A','M_orders':'C','M_employment':'D',
        'S_prices':'D','S_orders':'C','S_employment':'D','e_services':'C'}


def fmt(v,d=2,signed=False):
    if v is None or pd.isna(v):
        return '—'
    f=round(v,d)
    if f==0:
        return '0'
    return ('+' if signed and f>0 else '')+f'{f:.{d}f}'.rstrip('0').rstrip('.')


def pc(v):
    return f'{100*v:.1f}%'


def notes(res):
    x={r['id']:r for r in res['inputs']}
    p=res['macro']
    trigger=res['factory']['Chicago_trigger']
    chi=res['factory']['Chicago']['rules'][-1]
    chidir=chi['direction']
    r={k:v for k,v in [
        ('Dallas','Printed −1.9. Gap to the 6.5 vendor forecast was −8.4. No verified poll.'),
        ('es','Base effect failed. Feed national CPI into France and the euro estimate.'),
        ('Chicago',f'Late rule {chidir} at {fmt(chi["adjusted"])}. Primary stays separate.'),
        ('fr','Spain matters to the sequence. Only seven historical calls.'),
        ('M',('Chicago now included.' if x['Chicago']['actual'] is not None else 'Chicago missing after its clock.') if not trigger else
             f'Chicago ≤{trigger["last_below"]:.1f} or ≥{trigger["first_above"]:.1f} clears the raw gate.'),
        ('S','Reprice on Dallas services, Chicago and ISM M. Weak later accuracy.'),
        ('M_orders','All three districts up. Only 12 scaled calls.'),
        ('M_employment','Two districts down. The vote lost to the poll.'),
        ('S_prices','Recheck Dallas input prices. Both rules lost.'),
        ('S_employment','Dallas breaks the NY/Philly tie. Failed history.'),
        ('S_orders','Only Philly. A second valid reporter is missing.'),
        ('JOLTS','Hiring rule lacks adjusted support. Same minute as M.'),
        ('ADP','Reprice on claims and M employment. Accuracy below threshold.'),
        ('NFP','Update on ADP, JOLTS, claims and ISM jobs. Tail risk only.'),
        ('AHE','20 days, 15th outside. 29/47 at 0.2 vs 16/30 at 0.3.'),
        ('U3','4.1 starts at +38k unemployed with an unchanged labour force.'),
        ('e_services','No verified historical services poll or national services chain.')]}
    if p['spread']['proxy_range'] is not None:
        selection=p['spread']['selected']
        r['NFP']=f"Calendar range {fmt(p['spread']['proxy_range'])}k. Errors over 75k on {selection['large']}/{selection['n']} comparable dates."
    if x['S_DAL']['actual'] is not None:
        r['S_employment']='Dallas included. Insufficient accuracy.'
    if x['S_DAL_prices']['actual'] is not None:
        r['S_prices']='Dallas included. Both price rules lost.'
    if x['M']['actual'] is not None:
        r['S']='Repriced with manufacturing. No reliable gate.'
    for v in res['europe']:
        k=v['release']
        if k in ['ea','ec','de']:
            d=v['update_detail']
            if k=='de':
                r[k]=f"State mean Δ below {fmt(d['change_low'],3,True)} or above {fmt(d['change_high'],3,True)}. Diagnostic."
            elif d and 'de_for_below_max' in d and x['de']['actual'] is None:
                r[k]=f"Germany ≤{fmt(d['de_for_below_max'])} or ≥{fmt(d['de_for_above_min'])}, pending leaders at poll."
            else:
                r[k]='Check three published national errors and all four surveys.'
    for k in STATES:
        r[k]='Use first three state changes in Germany. No reliable own survey.'
    for d in p['components']:
        if d['release']=='M_prices' and d['rule']=='commodities':
            if not d['final']:
                message='Requires month-end and an own survey.' if x['M_prices']['kind']!='survey' else 'Await the month-end closes.'
            elif d['n']<3:
                message='Fewer than three valid closing changes.'
            elif d['mechanical']=='none':
                message='Tied closing changes.'
            elif x['M_prices']['kind']!='survey':
                message='Still needs a verified component survey.'
            else:
                message=f"Estimate {fmt(d['estimate'])} against {fmt(x['M_prices']['consensus'])}."
            label=('Final' if d['final'] else 'Provisional')+f" vote {d['mechanical']}"
            if d['effect'] is not None and d['mechanical']!='none':
                label+=f" ({fmt(d['effect'],2,True)})"
            r['M_prices']=label+'. '+message
    return r


def rows(res):
    dates={r['id']:r for r in res['inputs']}
    prices=read('reference_market').query("span=='all'").set_index(['release','reference','asset'])
    sizes=read('expected_size').query("span=='all'").set_index('release')
    checks=read('A_current')
    previous=read('events').dropna(subset=['actual']).query("period<'2026-12'")
    cut=timestamp(res['as_of'])
    detail=notes(res)
    inherited={r['release']:r for r in json.loads((BASE/'c21/leans.json').read_text())}
    for k in ORDER:
        v=dates[k]
        t=timestamp(v['time_utc'])
        grade=GRADES.get(k,'C')
        info=REFS.get(k,'unavailable')
        gate=raw=p=None
        same=last_calendar=None
        rules=[]
        inputs=[]
        reject=[]
        convention='Dated first prints in release units. Missing polls and placeholders remain separate.'
        lean=mechanical='none'
        poll=v['consensus']
        verified=v['kind']=='survey'
        closed=t<=cut
        if k in JOBS:
            original=inherited[k]
            last_calendar=original['last_calendar']
            rules=[i for i in res['us']['forecasts'] if i['point']=='final' and i['release']==k]
            inputs=list(original['inputs'])
            convention='C21 signed features plus newly published levels listed separately in native units.'
            for code,target_list in res['us']['updates'].items():
                if k in target_list.split(','):
                    key={'ism_m':'M_employment','ism_s':'S_employment'}.get(code,code)
                    new=dates[key]
                    assert timestamp(new['time_utc'])<t
                    inputs.append(dict(series=key,time_utc=new['time_utc'],actual=new['actual'],
                        source=new['print_source'],consensus=new['consensus'],kind=new['kind'],clock='exact',
                        convention='new release level'))
            reject.append(original['why_rejected'])
            h=next(i for i in res['us']['forecasts'] if i['reference'] and i['point']=='final' and i['release']==k)
            grade=h['grade']
            mechanical=h['mechanical']
            p,gate,raw=h['p'],h['gate'],h['raw']
            if k=='AHE' and poll in (.2,.3):
                info=f'D1 at {poll}'
                grade='C'
                mechanical='below'
                raw=-.05
                gate=p=None
                wage=next(r for r in res['macro']['wages'] if r['span']=='all')
                same=dict(n=wage['n'],below=wage['miss'],exact=wage['exact'],
                          above=wage['n']-wage['miss']-wage['exact'])
                for side in ('below','exact','above'):
                    same['probability_'+side]=same[side]/same['n']
                rules.insert(0,dict(model='C58 same-poll calendar',grade=grade,mechanical=mechanical,
                                    raw=raw,n=wage['n'],hits=wage['miss'],test=wage['fisher_id']))
                reject=['Same-poll calendar comparison fails the pooled adjustment. One era has under five observations.']
        elif k in ['es','fr','de','ea','ec']:
            e=next(i for i in res['europe'] if i['release']==k)
            grade=e['grade']
            last_calendar=e['last_calendar']
            rules=e['rules']
            inputs=e['inputs']
            reject.append('C45 assessment was '+str(e['reason']))
            h=e['rules'][0]
            mechanical=h['mechanical']
            raw,gate=h['raw'],h['gate']
            if k in ['ea','ec'] and res['macro']['three_valid'] and verified and grade=='A':
                lean=e['lean']
                p=e['p']
        elif k in ('M','S'):
            h=res['factory']['ISM'][k]
            rules=[dict(h,model='C19 first ridge')]
            same=dict(n=h['oos_n'],above=h['oos_up'],exact=h['oos_flat'],below=h['oos_down'],
                      probability_above=h['p_up'],probability_exact=h['p_flat'],probability_below=h['p_down'])
            convention='C19 calibrated probability by band. Counts are unsmoothed. See the pinned input vector and Dallas replay.'
            for key in (['Dallas','M_DAL','Chicago'] if k=='M' else ['S_DAL','S_DAL_revenue','Chicago','M']):
                row=dates[key]
                if row['actual'] is not None and timestamp(row['time_utc'])<t:
                    inputs.append(dict(series=key,time_utc=row['time_utc'],actual=row['actual'],source=row['print_source']))
            reject.append('C19 first ridge failed out of sample.')
            mechanical=SIGNS[h['side']]
            gate,raw=h['threshold'],h['forecast']
            p=h['p_up'] if h['side']==1 else h['p_down'] if h['side']==-1 else None
        elif k=='Chicago':
            rules=res['factory']['Chicago']['rules']
            h=rules[-1]
            inputs=[dict(series='Dallas',time_utc=dates['Dallas']['time_utc'],actual=dates['Dallas']['actual'],source='Dallas Fed')]
            reject.append('The late rule is secondary. The primary does not qualify.')
            mechanical=h['direction']
            p,gate,raw=h['p'],h['gate'],h['raw']
            if mechanical=='above':
                info=info.replace('↓','↑')
        elif k in COMP:
            rules=[dict(i,model=i['rule'],raw=i['effect']) for i in res['macro']['components'] if i['release']==k]
            h=next(i for i in rules if i['rule']==info)
            inputs=[dict(model=i['rule'],series=series,change=value) for i in rules for series,value in i['legs'].items()]
            convention='Changes from the first prior district release or the prior month-end commodity close. See C_dates and update_components.'
            if grade!='A':
                reject.append('Insufficient history or error reduction across both eras and the adjusted family.')
            if not h['final']:
                reject.append('Survey month incomplete.')
            elif h['mechanical']=='none':
                reject.append('Missing reporters or tied vote.')
            mechanical=h['mechanical']
            raw=h['effect']
            if grade=='A' and verified and h['final']:
                lean=mechanical
        if closed:
            lean='none'
        a='EURUSD' if k in EU or k in STATES or k=='ADP' else 'TY'
        ref=prices.loc[(k,info,a)].to_dict() if (k,info,a) in prices.index else {}
        size=sizes.loc[k].to_dict() if k in sizes.index else {}
        market={j:ref.get(j) for j in ('right_n','right_med','wrong_n','wrong_med','tie_n','tie_med',
                   'hour_n','after_cost','paired_n','paired_after_cost','clock_after_cost')}
        market.update(asset=a,unit=UNITS[a][0],horizon='60m',polarity=1 if k in EU or k in STATES else -1,
            basis='Median signed by archived call and asset polarity. Positive follows call. Gross unless labelled net.')
        hst=previous[(previous.release==k)&(previous.period<('2026-11' if k=='JOLTS' else '2026-12'))]
        sources=checks[checks.release.eq(k)&checks['quote'].notna()]
        active=lean in ['above','below']
        reason='Publication time passed' if closed else ('No verified survey' if not verified else
               'No approved crossing' if not active else 'Verified polls and eligible rule')
        if not active:
            reject.insert(0,reason)
        actual=v['actual']
        error=round(actual-poll,7) if actual is not None and verified else None
        yield clean(dict(release=k,name=LABEL[k],period='2026-11' if k=='JOLTS' else '2026-12',
               time_utc=zulu(t),time_sgt=t.tz_convert('Asia/Singapore').isoformat(),
               unit=v['unit'],consensus=poll,source=v['poll_source'],snapshot_utc=v['poll_utc'],
               consensus_type=v['kind'],verified_consensus=poll if verified else None,actual=actual,
               actual_source=v['print_source'] if actual is not None else None,surprise=error,
               snapshot_precision=('approximate, per original calendar capture' if str(v['poll_source']).startswith('TV')
                                   else 'dated capture' if v['poll_utc'] else None),
               checks=[dict(source=i.source,stamp=i.stamp,quote=i.quote,classification=i.classification,
                            value=i.quote,snapshot_utc=i.stamp) for i in sources.itertuples()],
               last_calendar=last_calendar,mechanical_same_state=same,threshold=gate,
               why_rejected=' '.join(r.strip().rstrip('.')+'.' for r in reject if r) if not active else None,
               what_changes=detail[k],
               rules=rules,inputs=inputs,input_convention=convention,
               prior_first_archive=hst.actual.iloc[-1] if len(hst) else None,
               lean=lean,p=p if active else None,n=int(ref.get('n',0)),hits=int(ref.get('hits',0)),
               ties=int(ref.get('exact',0)),grade=grade,reference=info,information_point='fixed C58 + earlier dated updates',
               as_of=res['as_of'],scenario=res['scenario'],status='printed' if actual is not None else 'elapsed' if closed else 'pending',
               market=market,mechanical=mechanical,mechanical_p=p,raw=raw,gate=gate,
               expected_abs=size.get('median_abs'),size_n=int(size.get('n',0)),upper_quartile=size.get('q75_abs'),
               why=reason,change=detail[k]))


def findings(r,res):
    de={z['release']:z for z in r}
    a=res['macro']
    b=next(z for z in a['unemployment'] if z['span']=='all' and z['condition']=='initial_down')
    chi=res['factory']['Chicago']['rules'][-1]
    def one(topic,headline,n,base,caveat,assets,grade,why):
        return dict(topic=topic,headline=headline,n=n,base_rate=base,caveat=caveat,assets=assets,
                    as_of=res['as_of'],scenario=res['scenario'],grade=grade,why_rejected=why)
    yield one('Manufacturing input prices',de['M_prices']['change'],169,
          '109/169 right. 66/98 early, 43/71 late. Pooled MAE gain 0.14 index points.',
          'TY signed one-hour mean after cost −0.20 ticks on 168 windows. On the 45 disagreements, 17 positive and −1.73 ticks on average. Joint release.',
          ['M_prices','TY','TU'],'A',de['M_prices']['why'])
    yield one('Dallas divergence','Headline missed in 14 of 20 completed divergences.',20,
          'Orders fell in 12/20. Production rose in 6/12 observed cases.',
          'First district interiors only from 2016 with a subsequent gap. Six and a half was a vendor forecast.',
          ['M','M_orders','M_production'],'C','Incomplete coverage and no pooled adjusted pass.')
    yield one('Chicago after Dallas',de['Chicago']['change'],de['Chicago']['n'],
          f"Late branch {chi['side_hits']}/{chi['side_n']} on the indicated side." if chi['side_n'] else 'Inside late gate.',
          'C20 primary stays separate from this secondary diagnostic. December downside calls were right 1/3 across all available input counts.',
          ['Chicago','M'],'C','Secondary signal only. No promoted primary call.')
    yield one('Which early quote','Later quote closer 47 times, earlier 21, one tie.',69,
          '40 of 68 last-week changes carried past the last quote.',
          'No paired vintages before 2025 releases. Last observed may predate the final survey.',
          ['NFP','AHE','ADP','JOLTS','M'],'C','No adjusted pass. Never treat a cross-vendor gap as a revision.')
    yield one('Wages and the calendar',de['AHE']['change'],88,
          'Same-poll ordinary dates missed in 16/46 and 16/56 respectively.',
          'Only four later short-calendar observations at 0.2. Cents are still rounded.',
          ['AHE','TU'],'C','Neither same-poll comparison clears the family cut.')
    yield one('Unemployment rate distribution',
          f"Falling initial claims imply {pc(b['p_below'])} below {fmt(b['poll'])} on first-to-first resampling.",
          b['n'],'75/110 better three-way scores. Both claims below forecast gave weaker scores.',
          'Distributional diagnostic. State processing interruptions could affect both claims series.',
          ['U3','TU'],'A','Distribution grade only. No independent direction rule.')
    yield one('Payroll tails','A 62.7k three-month pace puts 10/21 historical absolute errors above 75k.',21,
          '2/21 negative against 14/203 overall. 74/203 unconditional tail.',
          'Only cross-calendar spread recovered. No current panel dispersion.',
          ['NFP','TY'],'C','The larger-error flag has no stable trend-only score gain.')
    yield one('First national core prints','Two right in five nonzero votes.',5,
          'One euro core print exact, two wrong. One other vote flat.',
          'Only Spanish same-day core changes covered. No services poll chain.',
          ['ec','e_services'],'C','Insufficient independent history.')
    yield one('Euro after three beats','EURUSD fell 12/15 in the first hour. Eleven cleared a pip.',15,
          'Only seven still below the starting level at the same close.',
          'Small selected sample. German futures do not confirm.',
          ['EURUSD','EURGBP','FGBL','FGBS'],'C','No family pass versus ordinary euro releases.')
    yield one('After the euro flash','EURGBP followed the first 15 minutes into the close in 68/96 after one pip since 2019.',
          96,'49/108 early, 45/96 on later ordinary clocks. Direct cross checks 65/96.',
          'Headline and core share the same tape. The late split is selected from many tests.',
          ['EURGBP'],'C','Paired comparison misses the cut and early performance reverses.')
    for item in r:
        if item['release'] in ('ea','ec') or item['lean']!='none':
            yield one(item['name']+' update',item['lean']+'. '+item['change'],item['n'],
                      f"{item['hits']}/{item['n']} archived reference calls right.",
                      'Reference direction and response are separate quantities.',[item['release'],item['market']['asset']],
                      item['grade'],item['why'])


def render(res,baseline=True):
    data=list(rows(res))
    out=list(findings(data,res))
    m=res['macro']
    u={z['condition']:z for z in m['unemployment'] if z['span']=='all'}
    quote=u['base']['poll']
    active=[i['name']+' '+i['lean'] for i in data if i['lean']!='none']
    title=' · '.join(active) if active else 'No active above/below call'
    d={z['release']:z for z in data}
    post=res['factory']['ISM']['M']
    direction=d['M_prices']['mechanical']
    overlap={'below':'Districts point up. On the 45 disagreements, commodities were right 22 times and TY cleared costs just 17 times (mean −1.73 ticks).',
             'above':'Districts also point up. On 60 agreements the vote was right 45 times. TY averaged +0.97 ticks net, −0.48 without the best two.',
             'none':'The district vote alone was right 77/130 times.'}[direction]
    val=fmt(d['M_prices']['raw'],2,True)
    flag='pending' if m['three_beats'] is None else 'yes' if m['three_beats'] else 'no'
    def closed_summary(keys):
        parts=[]
        for k in keys:
            z=d[k]
            label=z['name']
            if z['actual'] is None:
                parts.append(label+' unavailable')
            else:
                error=' (no verified survey)' if z['surprise'] is None else ' (error '+fmt(z['surprise'],3,True)+')'
                parts.append(label+' '+fmt(z['actual'],3)+error)
        return ', '.join(parts)+'.'
    if d['M_prices']['status']!='pending':
        price_text=closed_summary(['M_prices','M_orders','M_employment'])
    elif direction=='none':
        price_text='Manufacturing prices paid has no commodity call. '+d['M_prices']['change']+' '+overlap
    else:
        price_text=(f"Manufacturing prices paid is the one component worth tracking. The commodity vote is **{direction}** ({val} points), "
            "109/169 right. Even that gave **−0.20 TY ticks** on average after one tick over the first hour. "+
            overlap+" "+d['M_prices']['why']+'.')
    factory_text=(f"At {fmt(post['consensus'])}, C19 gives {pc(post['p_up'])} above and {pc(post['p_down'])} below. "
            "Dallas internals rose against falling activity. The national headline missed 14/20 times in that pattern.")
    if d['M']['status']!='pending':
        factory_text=closed_summary(['M'])
    jobs_text=(f"At a {quote:.1f}% unemployment reference, the share below is {pc(u['base']['p_below'])} unconditionally, "
            f"{pc(u['initial_down']['p_below'])} with falling initial claims and {pc(u['both_below']['p_below'])} with both series below poll. "
            "The 0–100k trend bucket had 10/21 payroll errors larger than 75k either way, 2/21 negative first prints and a 74k median absolute error.")
    if d['NFP']['status']!='pending':
        jobs_text=closed_summary(['NFP','U3','AHE'])
    euro_text=(f"Three national beats on the entered references · {flag}. The 12/15 EURUSD fall loses support at the close (7/15). "
            "EURGBP continuation after 15 minutes was 68/96 after costs since 2019, only 49/108 earlier.")
    if d['ea']['status']!='pending':
        euro_text=closed_summary(['ea','ec'])
    lines=['# C58 | '+('Scenario · ' if res['scenario'] else '')+title,'',
       f"**{timestamp(res['as_of']).tz_convert('Asia/Singapore'):%d %b %Y, %H:%M} Singapore.** "+price_text,'',
       '- **ISM M** · '+factory_text,
       '- **Jobs** · '+jobs_text,
       '- **Euro** · '+euro_text,
       '- **Sources** · TV26 and FF28 are dated calendar indications. All five disputed Myfxbook values match a separate vendor forecast field with a blank consensus. '
       'Only a row labelled survey can support an active call. A repeated number alone cannot verify a poll.','',
       '| Singapore | Indicator (Dec except Nov JOLTS) | Survey or indication | Lean · reference hits | Typical error | 1h right / wrong | What changes the read |',
       '|---|---|---|---|---:|---|---|']
    grouped_states=(len({d[k]['time_utc'] for k in STATES})==1 and
                    all(d[k]['actual'] is None and d[k]['consensus'] is None for k in STATES))
    for z in sorted(data,key=lambda item:item['time_utc']):
        k=z['release']
        if grouped_states and k in STATES[1:]:
            continue
        asset=z['market']
        def show(side):
            n=asset[side+'_n']
            return f"{fmt(asset[side+'_med'],2,True)} ({int(n)})" if n else '—'
        label='German states ×7' if grouped_states and k in STATES else z['name']
        date=timestamp(z['time_utc']).tz_convert('Asia/Singapore').strftime('%d %b %H:%M')
        unit={'index':'','m':'m','k':'k','percent':'%','percent m/m':'%','% y/y':'%'}.get(z['unit'],'')
        src=(f"{fmt(z['consensus'],3)}{unit} {z['source']}"+(' · survey' if z['consensus_type']=='survey' else '')
              if z['consensus'] is not None else '—')
        src=' '.join(src.replace('|','/').splitlines())
        size=fmt(z['expected_abs'],3)+(unit if unit!='%' else 'pp') if z['size_n'] else '—'
        ref=f"{z['hits']}/{z['n']}" if z['n'] else '0 calls'
        status=z['lean'] if z['status']=='pending' else z['status']
        if z['actual'] is not None:
            status+=' '+fmt(z['actual'],3)
        prices=f"{'€' if asset['asset']=='EURUSD' else 'TY'} {show('right')} / {show('wrong')}" if z['n'] else '—'
        note=z['change']
        if z['status']=='elapsed':
            note='No first observation entered. This clock is closed.'
        elif z['status']=='printed' and k!='Dallas':
            note=('No verified own poll. First print recorded.' if z['surprise'] is None else
                  f"First error {fmt(z['surprise'],3,True)} against the dated survey.")
        lines.append(f"| {date} | {label} | {src} | {status} · {ref} | {size} | {prices} | {note} |")
    links='' if baseline else '../'
    lines+=['','**How to read the rows**','',
        '- Hits include exact releases in the denominator. They describe earlier mechanical calls even where today’s lean is none. '
        'Chicago and Dallas use C20’s secondary downside history at the original cut. Wages use the entered poll and this calendar where available. '
        'The other headlines use the inherited references. Components use district votes except manufacturing prices, which uses commodities.',
        '- Typical error is median absolute first surprise since 2010. Use it as the scale of uncertainty. '
        'The 1h columns give gross medians signed by the historical call, with window counts in parentheses. Positive means the market followed the call. '
        'TY is 1/64 of a Treasury futures point. € means EURUSD pips, USD-oriented for ADP. The joint packet prevents attribution.',
        '- State times are provisional. The seven state rows remain separate in JSON. Printed rows are closed. '
        'The update uses the original period and price history. No market quote after the information cut enters the historical comparisons.','',
        ' · '.join('['+label+']('+links+url+')' for label,url in [('Decision and evidence','verdict.md'),('Market response','reaction.md'),
        ('Timing audit','tables/calendar.csv'),('Reference calls','tables/reference_market.csv'),('Size history','tables/expected_size.csv'),
        ('Coverage','completeness.md'),('Updating','code/README.md')]),'']
    return data,out,'\n'.join(lines)
