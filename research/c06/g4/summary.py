"""Summarize the pinned ledger. Verify omissions, units, dates and comparison coverage."""
from collections import Counter, defaultdict
import csv
from datetime import datetime
import json
import re
from zoneinfo import ZoneInfo

from ledger import (doc, fetch_time, rows, raw, hist, hidden, day, ROOT, OUT,
                    source_map, source_checks, notices, write)
from publishers import ALLOWED


def summarize():
    files = list(csv.DictReader((OUT/'ledger.csv').open()))
    visible = {(r['country'],r['indicator']):r for r in files if r['shown']=='1'}
    assert len(visible) == json.loads((OUT/'ui.json').read_text())['rendered']
    assert len(files) == doc['total'] and len(visible) == sum(i not in hidden for c,i in rows)
    results = dict(fetch_utc=doc['fetch_utc'],compact=len(rows),shown=len(visible),
                   raw=len(raw),not_in_compact=len(raw.keys()-rows.keys()),hidden=len(rows)-len(visible),
                   countries=len(set(c for c,i in visible)), mapped_pass=len(source_map))
    for name in ('state','session','basis','formula','source_status','comparison','notice_check'):
        results[name] = Counter(r[name] for r in visible.values() if r[name])
    results['match_basis']=Counter(r['basis'] for r in visible.values() if r['source_status']=='match')
    results['source_rows']=Counter(r['comparison'] for r in source_checks.values())
    results['evaluation_method']=Counter(r['method'] for r in source_checks.values() if r['comparison']=='match')
    results['neer_source_match']=sum(i=='neer_daily' and r['source_status']=='match' for (c,i),r in visible.items())
    # Recompute policy schedule timestamps from the checked-in primary calendar.
    calendar = defaultdict(list)
    for ev in csv.DictReader((ROOT/'countries/cb_meetings.csv').open()):
        if ev['event_type']!='policy decision' or not ev['decision_date']:
            continue
        c,d,t = ev['country'],ev['decision_date'],ev['decision_time_local']
        if c=='United States' and not t:
            t='14:00'
        if t:
            when = datetime.fromisoformat(d+'T'+t).replace(tzinfo=ZoneInfo(ev['tz']))
            if when<=fetch_time:
                continue
            sg = when.astimezone(ZoneInfo('Asia/Singapore'))
            d,t = sg.date().isoformat(),sg.strftime('%H:%M')
        if d>=day.isoformat():
            calendar[c].append((d,t))
    for (c,i),r in rows.items():
        if r['st']=='calendar':
            assert i=='next_meeting' and (r['d'],r['scheduled_time'])==min(calendar[c])
    results['calendar_vs_local_schedule']=sum(r['st']=='calendar' for r in rows.values())
    results['chart_checks']=sum(r['history']=='checked' for r in visible.values())
    results['three_month_checks']=sum(r['checks_3m']=='checked' for r in visible.values())
    results['percentile_checks']=sum(int(r['checks_pct']) for r in visible.values())
    results['history_issues']=sum(bool(r['anomalies']) for r in visible.values())
    results['unit_description_differences']=sum(r['unit_display']=='chart_label_differs' for r in visible.values())
    examples=[]
    for (c,i),r in visible.items():
        if r['unit_display']=='chart_label_differs':
            prior=hist[c,i]['u']
            if prior=='percentage balance' and ('index' in r['unit']) and 'or an index' not in r['unit']:
                examples.append(dict(country=c,indicator=i,table=r['unit'],chart=prior))
    write('unit_examples.csv', examples)
    results['specific_balance_index_labels']=len(examples)
    results['retained_at_least_14d']=sum(int(r['days_since_success'] or '0')>=14 for r in visible.values())
    results['due_flags']=sum(bool(r['calendar_due']) for r in visible.values())
    results['one_session']=sorted('/'.join(k) for k,r in visible.items() if r['lag_sessions']=='1')
    results['daily_with_older_ust']=[k[0] for k,r in visible.items() if k[1]=='spread_10y_ust'
            and r['benchmark_date'] and r['benchmark_date']<r['observation'] and r['session']=='fresh']
    results['monthly_spreads']=Counter(r['session'] for (c,i),r in visible.items()
            if i.startswith('spread_10y_') and r['frequency']=='daily' and rows[c,'yield_10y']['f'].startswith('monthly'))
    counts=Counter()
    for (c,i),r in visible.items():
        row=rows[c,i]
        if not isinstance(row['v'],(float,int)):
            continue
        counts['numeric']+=1
        if row['chg'] is not None or row['pcts'].get('10') is not None or row['pct'] is not None:
            continue
        counts['without_default']+=1
        pts=hist.get((c,i),{}).get('p',[])
        group='alternate_window' if row['pcts'] else 'prior' if len(pts)>1 else 'one' if pts else 'no_public'
        counts[group]+=1
        if c=='India':
            counts['india_'+group]+=1
        if group=='prior' and c!='India' and r['comparison']=='inspect':
            counts['prior_eligible']+=1
        if r['comparison']=='inspect' and i in ('policy_rate','yield_2y'):
            counts[i]+=1
    results['default_comparison']=counts
    blocked = defaultdict(list)
    for k,r in visible.items():
        if r['source_status']=='source_blocked':
            blocked[r['endpoint']].append(r)
    results['blocked_hosts']=len(blocked)
    results['blocked_reasons']=Counter(reason(h) for h,group in blocked.items() for r in group)
    write('blocked.csv', [dict(host=h,shown=len(group),reason=reason(h),
                notice_rows=sum(bool(r['notice_check']) for r in group),
                possible_public_crosscheck=alternative(h,group))
                for h,group in sorted(blocked.items(),key=lambda x:(-len(x[1]),x[0]))])
    (OUT/'summary.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
    print(results['default_comparison'],results['blocked_reasons'],len(examples))


def reason(host):
    if host not in ALLOWED:
        return 'outside approved direct hosts'
    statuses=sorted({r['http'] for r in source_checks.values() if r['host']==host and r['comparison']=='source_blocked'})
    return 'HTTP '+','.join(statuses) if statuses and all(statuses) else 'unreachable or missing secondary response'


def alternative(host, group):
    # Investigation leads only. Do not substitute a different concept or change vintages.
    names={
      'api.imf.org':'IMF Data and WEO tables, national central bank and fiscal releases',
      'www.imf.org':'IMF WEO release archive and national fiscal statements',
      'api.worldbank.org':'World Bank DataBank, WDI or national statistics office annual tables',
      'wits.worldbank.org':'UN Comtrade and national customs trade reports',
      'ec.europa.eu':'Eurostat Data Browser and national statistical offices',
      'economy-finance.ec.europa.eu':'European Commission economic forecasts and national budgets',
      'ticdata.treasury.gov':'US Treasury TIC release tables and historical releases',
      'fred.stlouisfed.org':'Fed H.15 for US yields, OECD Data Explorer and named national series elsewhere',
      'tablebuilder.singstat.gov.sg':'SingStat release archive or Singapore data.gov.sg',
      'storage.dosm.gov.my':'OpenDOSM and DOSM releases',
      'data.bnm.gov.my':'Bank Negara Malaysia Monthly Highlights and Statistics',
      'www150.statcan.gc.ca':'Statistics Canada The Daily and StatCan data tables',
      'www.inegi.org.mx':'INEGI Sala de Prensa and BIE tables',
      'www.fao.org':'FAOSTAT and national agriculture ministries',
      'asianbondsonline.adb.org':'National debt management office and central bank yield tables',
      'www.bi.go.id':'Bank Indonesia SEKI and monetary statements',
      'www.stats.gov.cn':'China National Bureau of Statistics monthly releases',
      'sdmx.ilo.org':'ILOSTAT explorer and national labour surveys',
      'www.bankofcanada.ca':'Bank of Canada decisions and statistical tables',
      'www.ons.gov.uk':'ONS release archive and OECD Data Explorer',
      'custom.resbank.co.za':'SARB Quarterly Bulletin and current account annex',
      'www.bps.go.id':'Bank Indonesia national CPI releases and BPS publications',
      'www.e-stat.go.jp':'MHLW Monthly Labour Survey or Cabinet Office release archive',
      'www.stats.govt.nz':'Stats NZ releases and Infoshare',
      'cdn.cboe.com':'Cboe historical indices page',
      'www.rba.gov.au':'Reserve Bank of Australia statistical tables and archives',
      'www.rbi.org.in':'RBI releases or DBIE, FBIL for reference fixings',
    }
    if host in names:
        return names[host]
    # Prefer the source-map's own fallback if it names a separate destination.
    links=set()
    for r in group:
        key=r['country']+'/'+r['indicator']
        src=source_map.get(key,{})
        fb=src.get('fallback','')
        if re.match('https?://',fb) and host not in fb:
            links.add(fb.split('/')[2].split()[0])
    if links:
        return 'Named fallback in source_map.csv for selected rows ('+', '.join(sorted(links)[:3])+')'
    return 'No verified equivalent. Review original agency release archive for '+', '.join(sorted(set(r['country'] for r in group))[:3])


if __name__ == '__main__':
    summarize()
