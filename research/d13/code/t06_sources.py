"""Source receipts for December FX outlooks. Public archives only, no archive code executed.

Rebuild with python code/t06.py. Full December Reuters issue search uses the
headlines in the public archive. Only the dated rows selected for review are
read below. Near-horizon forecasts are kept out of the year-end panel.
"""
from hashlib import sha256
import io
import json
import re
import zipfile
from urllib.parse import quote

import pandas as pd

from common import ROOT, get

SCRATCH = ROOT/'.cache/t06'
RAW = 'https://raw.githubusercontent.com/'
WIRE = RAW + 'mike0sv/Reuters-full-data-set/f364f74ff3ac1652f16ac9127405684d000230b7/data/'
TABLE = RAW + 'thatisarrty/outlook-driven-portfolio-optimization/53494e403ac5677907701f3a3eb294ef5a63b9fd/research/'
CURRENT = RAW + 'qweeqw231/macro-news/4a14431301aa3333d53ce1e81d0ba8ad97609578/data/archive/'
RADAR2 = RAW + 'bobkingdom/TrendRadar/ed3c8133de131b2058ee51525450508cc1b77afd/output/'
RADAR = RAW + 'Jzoooooon/TrendRadar/a607be04f345943450a348a1ea4ea50d1e570de0/output/'
ABC = RAW + 'Juhyeong-Pang/MultimodalTradingAgent/6ae8f6b2ac73bb5d54f998d10bc4f4f11fd395a0/data/abcnews-date-text.csv'
ET = RAW + 'Abiggj/Craftrade/60ea4d90cdbbe9a802b6de64e9384e7ec9bc304c/news/'
ET24 = RAW + 'Omjadhav321/ET-NEWS-INTELLIGENCE/4d1833050e873eba252a611c77f77f6e27da05a1/data/articles_raw.csv'
INDIA = RAW + 'penguinwang96825/Forex-Predictor/2f827ec4e9b4e59e24eed139352548c6c51cccd7/news/indian_news_large.csv'


def fetch(url, name):
    src = SCRATCH/name
    return src.read_bytes() if src.exists() else get(url, 't06_' + name, timeout=120)


def wire(day):
    """Bound extraction to protocol-0 string lines. No pickle deserialization."""
    cache = ROOT/'.cache/oil_sources/reuters.zip'
    if cache.exists():
        with zipfile.ZipFile(cache) as z:
            member = next(i for i in z.infolist() if i.filename.endswith('/data/' + day + '.pkl'))
            assert member.file_size < 5_000_000
            raw = z.read(member)
    else:
        raw = fetch(WIRE+day+'.pkl', day+'.raw')
    return raw


def receipts():
    rows = []

    def save(key, pair, dated, name, period, usage, note, url, raw, locator,
             low=None, high=None, direction=None, reference='', timestamp=''):
        rows.append(dict(id=key, pair=pair, issue=dated, source=name, horizon=period,
                         use=usage, min_target=low, max_target=high if high is not None else low,
                         quoted_sign=direction, note=note, timestamp=timestamp, locator=locator,
                         archive_url=url, archive_sha256=sha256(raw).hexdigest(),
                         cited_reference_not_fetched=reference))

    # Day and one-based headline position in the public archive, not the URL slug.
    def headline(key, day, pos, check, pair, period, usage, note, direction=None, low=None):
        raw = wire(day)
        part = raw.split(b'sa(dp')[pos-1]
        fields = [s.decode('ascii', errors='replace').replace("\\'", "'")
                  for s in re.findall(rb'^S[\x27"](.*)[\x27"]$', part, re.M)]
        assert check.lower() in fields[-1].lower() and fields[-2].startswith(day)
        name = 'Reuters poll' if 'poll' in fields[-1].lower() else 'Reuters headline'
        if 'Top FX' in fields[-1]:
            name = 'Single forecaster via Reuters'
        save(key, pair, pd.Timestamp(day).date().isoformat(), name, period, usage, note,
             WIRE + day + '.pkl', raw, f'row {pos}', low=low, direction=direction,
             reference=fields[0], timestamp=fields[-2])

    headline('R08C', '20081216', 292, '6.80 end-2009', 'USDCNY', 'YE', 'numeric',
             'Quoted poll central call. Statistic and roster unstated. Described as steady.', low=6.8)
    headline('R10E', '20101202', 3488, 'struggle vs dollar', 'EURUSD', 'unspecified', 'exclude',
             'Horizon absent.')
    headline('R12E', '20121205', 1987, 'fall next year', 'EURUSD', 'next year', 'poll text',
             'Direction inferred vs USD. No explicit year-end mark.', -1)
    headline('R12J', '20121205', 1998, 'leadership change', 'USDJPY', 'unspecified', 'exclude',
             'Political catalyst only. No dated horizon.')
    headline('R13J', '20131204', 1533, 'keep yen weak', 'USDJPY', 'over next year', 'exclude',
             'Remaining weak need not mean weakening further.')
    for pair, suffix, sign in [('EURUSD','E',-1), ('USDJPY','J',1)]:
        headline('F13'+suffix, '20131204', 1545, 'euro and yen weaker next year', pair,
                 'next year', 'individual text', 'Same November top forecaster. USD assumed.', sign)
    headline('R13I', '20131223', 2294, 'stable rupee in 2014', 'USDINR', 'next year', 'exclude',
             'ANZ stability language lacks a sign or band.')
    headline('R13M', '20131227', 1250, 'stabilize in 2014', 'USDINR', 'next year', 'exclude',
             'Macquarie stability language lacks a sign or band.')
    for pair, suffix, sign in [('USDINR','I',1), ('USDCNY','C',-1)]:
        headline('R14'+suffix, '20141206', 2135, 'rupee over next year', pair, 'over next year',
                 'poll text', 'Asia poll. Dollar rally and INR weakness, CNY strength. No numeric end mark.', sign)
    for pair, suffix in [('USDINR','I'), ('USDCNY','C')]:
        headline('R15'+suffix, '20151205', 2155, 'rupee to ease', pair, 'unspecified', 'exclude',
                 'Policy catalyst only. No explicit year-ahead horizon.')
    headline('R15J', '20151208', 413, '13-year lows', 'USDJPY', 'in-year low', 'exclude',
             'Corporate poll on an extreme during 2016. Not a closing target.')

    raw = fetch(INDIA, 'india.csv')
    assert b'62.5 to 63 to the US dollar next year.' in raw
    h = pd.read_csv(io.BytesIO(raw), usecols=['news_date','news_article'])
    assert ((h.news_date.str.startswith('14 Dec 2014', na=False)) &
            h.news_article.str.contains('62.5 to 63 to the US dollar next year', regex=False, na=False)).sum()==1
    save('H14I', 'USDINR', '2014-12-14', 'HSBC via Indian news archive', 'in 2015', 'context',
         'Next-year range. No end date. Separate from Reuters.', INDIA, raw,
         '2014-12-14 business, HSBC sees rupee', 62.5, 63.)

    url = TABLE+'forecasts.psv'
    raw = fetch(url, 'annual.psv')
    reg = pd.read_csv(io.BytesIO(fetch(TABLE+'source_register.csv', 'annual.csv'))).set_index('id')
    q = pd.read_csv(io.BytesIO(raw), sep='|')
    fy = q[(q.variable=='fx') & (q.horizon=='2026 YE')]
    for name, symbol in [('CreditAgricole','CA'), ('DB','DB'), ('DBS','DS'), ('WellsFargo','WF')]:
        item = reg.loc[name]
        row = fy[(fy.id==name) & (fy.instrument=='EUR/USD')].iloc[0]
        assert item.publication_date.startswith('2025-12')
        a,b = (row.low,row.high) if pd.isna(row.value) else (row.value,row.value)
        save(symbol+'25E', 'EURUSD', item.publication_date, item.institution, 'YE', 'house subset',
             item.availability_evidence, url, raw, f'{name}, page {row.page}', a, b, reference=item.url)
        if name=='DB':
            cross = fy[(fy.id==name) & (fy.instrument=='EUR/GBP')].iloc[0]
            assert cross.page==row.page
            save('DB25G', 'GBPUSD', item.publication_date, item.institution, 'YE', 'implied cross',
                 'Implied from 1.15 EURUSD and 0.85 EURGBP. No direct GBP forecast.',
                 url, raw, f'DB, page {row.page}', a/cross.value, reference=item.url)

    def story(key, day, id_, checks, pair, name, horizon, usage, note, low=None, direction=None):
        filename = '2026-12-'+day+'.json'
        raw = fetch(CURRENT+filename, 'q_'+filename)
        article, = [x for x in json.loads(raw)['items'] if x['id']==id_]
        assert all(token in article['content'] for token in checks)
        save(key, pair, article['time'][:10], name+' via Wallstreetcn', horizon, usage, note,
             CURRENT+filename, raw, id_, low=low, direction=direction,
             timestamp=article['time'], reference=article['url'])

    story('C26E','03','udbve8',['花旗','1.07','上半年'], 'EURUSD','Citi','H1','context',
          'H1 level, already crossed at the December reference rate.', low=1.07)
    story('G26E','15','ponjtv',['高盛','欧元明年将反弹'], 'EURUSD','Goldman Sachs','next year',
          'individual text','Rebound during 2027. Short-term caveat. No YE level.',direction=1)
    story('I26E','15','1tmp4e3',['ING','第一季度','1.09'], 'EURUSD','ING','Q1','context',
          'Q1 trading level revised from 1.13. No YE mark.', low=1.09)
    story('B26J','23','158xhi6',['彭博','中值','153','145到165','40多份','明年年底'], 'USDJPY',
          'Bloomberg','YE','numeric','Median of >40 forecasts collected since mid-November, range 145–165. '
          'Number of houses agreeing unknown.', low=153.)
    story('A26J','23','158xhi6',['美国银行','147'], 'USDJPY','BofA','2027','context',
          'Single named level. Potential overlap with survey.',low=147.)
    story('F26J','23','158xhi6',['福冈','12个月内跌至170'], 'USDJPY','Fukuoka FG','within 12 months',
          'context','Different horizon from calendar close. Do not expand the poll range.',low=170.)
    # Archived public text snapshots. Timestamp is the archive observation, not the bank publication.
    def radar(key, pair, filename, line_no, tests, source, horizon, usage, note, value, second=False):
        url = (RADAR2 if second else RADAR)+quote(filename)
        archive = SCRATCH/('bob.zip' if second else 'TrendRadar.zip')
        if archive.exists():
            with zipfile.ZipFile(archive) as z:
                file, = [n for n in z.namelist() if n.endswith('/output/'+filename)]
                raw = z.read(file)
        else:
            raw = fetch(url, key+'.txt')
        line = raw.decode('utf8').splitlines()[line_no-1]
        assert all(t in line for t in tests)
        ref = line.split('[URL:')[-1].rstrip(']')
        day = pd.Timestamp(filename[:10].replace('年','-').replace('月','-')).date().isoformat()
        save(key, pair, day, source, horizon, usage, note, url, raw, f'line {line_no}',
             low=value, reference=ref, timestamp=filename)
    radar('A25C','USDCNY','2025年12月16日/txt/14时45分.txt',690,['美国银行','明年将升至6.8'],
          'BofA via FastBull','next year','context',
          'During 2026, no explicit terminal date. CNY per USD inferred.',6.8)
    radar('N25J','USDJPY','2025年12月19日/txt/12时43分.txt',713,['澳新银行','2026年底美元兑日元为153'],
          'ANZ via Jin10','YE','numeric','Single house. Distinct from the Dec 2026 Bloomberg snapshot.',153.)
    radar('K26K','USDKRW','2026年12月07日/txt/15时42分.txt',636,['巴克莱','美元兑韩元','明年底降至1230'],
          'Barclays via FastBull','YE','numeric','Single house. Exporter conversion thesis.',1230.)

    radar('N25C','USDCNY','2025年12月01日/txt/13时10分.txt',236,['澳新银行','人民币明年末有望升至6.95'],
          'ANZ via Wallstreetcn','YE','numeric','CNY per USD inferred. Onshore vs offshore not specified.',6.95,True)
    radar('R25I','USDINR','2025年12月04日/txt/10时36分.txt',367,['路透调查','印度卢比','11月底至89.65'],
          'Reuters via Jin10','November 2026','context','End-November only. Not a December target.',89.65,True)
    radar('C26J','USDJPY','2026年12月22日/txt/00时32分.txt',281,['花旗','美元兑日元明年底或降至145'],
          'Citi via Wallstreetcn','YE','context','House possibly in the December Bloomberg sample.',145.,True)

    raw = fetch(ABC, 'australia.csv')
    assert b'20131231,australian dollar forecast to fall to 80 us cents during 2014' in raw
    save('A13A', 'AUDUSD', '2013-12-31', 'ABC Australia headline', 'during 2014', 'context',
         'Analyst identity unavailable. In-year threshold, not closing target. Same-day headlines deduplicated.',
         ABC, raw, '20131231 80 US cents during 2014', low=.8)
    # Adjacent date / headline lines. Check that the date embedded before
    # the headline, filename and inferred vintage agree before using a target.
    def et(key, date, check, author, horizon, usage, note, lo=None, hi=None, direction=None):
        dt = pd.Timestamp(date)
        name = f'12-{dt.year}.txt'
        local = SCRATCH/'Craftrade.zip'
        if local.exists():
            with zipfile.ZipFile(local) as z:
                fname, = [n for n in z.namelist() if n.endswith('/news/'+name)]
                raw = z.read(fname)
        else:
            raw = fetch(ET+name,'et_'+name)
        lines = raw.decode().splitlines()
        loc = 2*dt.day-1
        assert lines[loc-1].strip()==f'{dt.day}-12-{dt.year}' and check in lines[loc]
        save(key, 'USDINR', date, author+' via Economic Times', horizon, usage, note,
             ET+name, raw, f'lines {loc} and {loc+1}', lo, hi, direction)
    et('E15I','2015-12-05','68-70 vs dollar in the year 2016: ICICI Securities',
       'ICICI Securities','in 2016','context','Trading band within the year.',68.,70.)
    et('D15I','2015-12-10','69 level likely by end-2016: Arvind Narayanan, DBS Bank',
       'DBS Bank','YE','numeric','By end-2016. Analyst Arvind Narayanan.',69.)
    et('P15I','2015-12-10','breach the 70 level against US dollar in 2016: ETMarkets poll',
       'ETMarkets poll','in 2016','context','Possible threshold breach, not terminal.',70.)
    et('M15I','2015-12-29','68-69 range by December 2016: Akhil Mittal',
       'Akhil Mittal','by December 2016','context','By December, no explicit end-of-year label.',68.,69.)
    et('H15I','2015-12-31','65-68.90 range during 2016: Bhaskar Panda, HDFC Bank',
       'HDFC Bank','in 2016','context','Trading band within the year.',65.,68.9)
    et('N16I','2016-12-29','70 against dollar in end 2017: Irene Cheung, ANZ',
       'ANZ','YE','numeric','Analyst Irene Cheung.',70.)
    et('F18I','2018-12-06','Fitch sees rupee weakening to 75 against dollar by end-2019',
       'Fitch','YE','numeric','Rating agency outlook. By end-2019.',75.)
    et('P19I','2019-12-30','Rupee fall, rising yields the two big Street signs for 2020: Poll',
       'Poll','in 2020','poll text','Rupee weakness. USD assumed, no stated terminal value.',direction=1)
    raw = fetch(ET24, 'ET.csv')
    r = pd.read_csv(io.BytesIO(raw))
    article = r.loc[r.Title.str.startswith('Indian rupee on gentle one-way path',na=False)].iloc[0]
    assert article.Publication_Date.startswith('05 Dec, 2024') and '85.12' in article.Synopsis
    save('R24I','USDINR','2024-12-05','Reuters via Economic Times','six months','context',
         'Six months after the report date used for context only. No calendar-end target.',ET24,raw,'Indian rupee on gentle one-way path',
         low=85.12,reference=article.Article_URL,timestamp=article.Publication_Date)
    from t06_surveys import boe
    for y in range(2022,2027):
        gbp=boe(y)
        save(f'B{y%100}G','GBPUSD',gbp['issue'],gbp['source'],gbp['horizon'],
             'numeric' if y==2022 else 'context',
             f"Published median. {gbp['respondents']} responses. IQR {gbp['p25']}–{gbp['p75']}.",
             gbp['url'], fetch(gbp['url'],f'boe_d{y%100}.html'),gbp['question'],low=gbp['median'])
    result = pd.DataFrame(rows)
    assert result.id.is_unique
    return result
