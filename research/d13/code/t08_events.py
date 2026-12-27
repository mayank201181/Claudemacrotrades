"""Dated Russian gas deadlines. IDs point to the public archives in detail/oil_sources.md."""
import pandas as pd

RAW = 'https://raw.githubusercontent.com/'
BBC = RAW+'HladkyiIvan/russian-ukraine-invasion-2022-news-analysis/818e953828c0e63d6ee3fd2b06c390bf00c003ef/data/BBC/dataset.csv'
POL = RAW+'joelucadooley/spain-russian-gas/7c65e5c1f1bfd65277cf6b5c45c7492edc327774/README.md'
EIA = 'https://www.eia.gov/'
POLAND = EIA+'naturalgas/weekly/archivenew_ngwu/2020/05_21/'
LNG = EIA+'todayinenergy/detail.php?id=68645'


def wire(d):
    return RAW+'mike0sv/Reuters-full-data-set/f364f74ff3ac1652f16ac9127405684d000230b7/data/'+d+'.pkl'


def daily(d):
    t = pd.Timestamp(d)
    if t.year < 2016:
        return RAW+'nixworks/wiki-raw/96090c10f91c8c1be0c91201e217f4aef78f0989/data/'+t.strftime('%Y_%B_')+str(t.day)+'.txt'
    return RAW+'chanhao2016-maker/attention-flow/03bb9b2187757427963cc76caf587470b5671367/data/raw/events/'+t.strftime('%Y/%m-%d.html.gz')


def events():
    rows = []

    def add(date, name, group, notice, note, source, check=''):
        rows.append(dict(effective=pd.Timestamp(date), name=name, group=group, report=notice,
                         evidence=note, source=source, crosscheck=check))

    add('2006-01-01','Ukraine supply','context','2006-01-01',
        'BBC day report. No advance timestamp. M1 missing on 29 and 30 Dec.',daily('2006-01-01'))
    add('2007-08-03','Belarus deferral','control','2007-08-01',
        'Nearly half threatened. Reuters #1069 reports a one-week delay.', daily('2007-08-01'),wire('20070803'))
    add('2008-03-03','Ukraine partial','context','2008-02-28',
        'Reuters #1568 deadline warning, timing unclear. #2342 cut at least a quarter.',wire('20080228'),wire('20080303'))
    add('2009-01-01','Ukraine supply','advance','2008-12-31',
        'Reuters #174 at 16:32 EST announced cutoff, #232 on 1 Jan distinguishes transit.',wire('20081231'),wire('20090101'))
    add('2009-01-05','Ukraine transit order','context','2009-01-05',
        'Reuters #1367 ordered reductions through Ukraine, #1980 on 6 Jan reported lower exports.',wire('20090105'),wire('20090106'))
    add('2009-01-07','Ukraine full transit halt','context','2009-01-07',
        'Reuters #759 halt through Ukraine. No advance date verified.',wire('20090107'),daily('2009-01-06'))
    add('2010-06-21','Belarus reduction','advance','2010-06-18',
        'Reuters #710 Monday deadline, #776 confirms cuts. Transit suspension reported next day, #2635.',wire('20100618'),wire('20100621'))
    add('2010-06-22','Belarus transit report','context','2010-06-22',
        'Reuters #2635 reported suspension, disputed net impact on Europe.',wire('20100622'))
    add('2011-12-13','Nord Stream pause','context','2011-12-13',
        'Reuters #3461 two-day halt. Same-day report only.',wire('20111213'))
    add('2014-06-16','Ukraine prepayment','advance','2014-06-11',
        'Reuters #3008 June 16 payment deadline, #1974 domestic supply cut with EU flows at risk.',wire('20140611'),wire('20140616'))
    add('2015-07-01','Ukraine purchases','context','2015-07-01',
        'Reuters #857 says purchases stopped from 1 July. Same-day file.',wire('20150701'),daily('2015-07-01'))
    add('2015-11-25','Ukraine prepayment','context','2015-11-25',
        'Reuters #3042 and day file report halt. No earlier date verified.',wire('20151125'),daily('2015-11-25'))
    add('2016-08-09','Nord Stream work','advance','2016-08-02',
        'Reuters #1190 annual work scheduled Aug 9–17. Implementation unverified.',wire('20160802'))
    add('2020-01-01','Ukraine renewal','control','2019-12-21',
        'AP reported five-year renewal in advance. No physical cutoff assumed.',daily('2019-12-21'))
    add('2020-05-17','Yamal transit expiry','control','2020-05-21',
        'EIA reports agreement expiry on May 17. No proof of a supply stop.',POLAND)
    add('2021-10-01','Yamal flow drop','context','2021-10-01',
        'Reuters and RFE/RL report almost 77% drop, no advance date.',daily('2021-10-01'),EIA+'todayinenergy/detail.php?id=53379')
    add('2022-04-27','Poland + Bulgaria','advance','2022-04-26',
        'Poland via Yamal plus Bulgaria ruble dispute. Suspension confirmed on 27 April.',daily('2022-04-26'),daily('2022-04-27'))
    add('2022-05-11','Sokhranivka','advance','2022-05-10',
        'GTSOU Wednesday stop at one Ukraine entry point. Coincides with Russian countersanctions.',daily('2022-05-10'),BBC)
    add('2022-05-13','Yamal sanctions report','context','2022-05-13',
        'BBC Russian line 4940 says Poland route already unused for weeks. Date of report only.',BBC)
    add('2022-05-21','Finland','advance','2022-05-20',
        'Gasum supply scheduled to cease Saturday 04:00 GMT. Saturday confirmation.',daily('2022-05-20'),daily('2022-05-21'))
    add('2022-05-31','GasTerra','advance','2022-05-30',
        'BBC Russian lines 5859 and 5881. Prior notice, first report of implementation 31 May.',BBC)
    add('2022-06-01','Ørsted + Shell','advance','2022-05-31',
        'BBC Russian lines 5920 and 5941. Danish and German contracts. Consecutive events overlap.',BBC)
    add('2022-06-14','NS1 first cap','context','2022-06-14',
        'BBC Russian line 6543 describes 100 million cubic metres/day cap after earlier declines.',BBC)
    add('2022-06-16','NS1 to 40%','advance','2022-06-15',
        'BBC Russian line 6610 cut overnight to 67 million cubic metres/day. Reuters reports 40%.',BBC,daily('2022-06-16'))
    add('2022-07-11','NS1 annual work','scheduled','2022-07-11',
        'Reuters calls this scheduled annual maintenance for ten days. No earlier release located.',daily('2022-07-11'))
    add('2022-07-27','NS1 to 20%','scheduled','2022-07-27',
        'AP report on the effective day. EIA confirms July level. Prior notice unverified.',daily('2022-07-27'),EIA+'todayinenergy/detail.php?id=53379')
    add('2022-07-30','Latvia','context','2022-07-30',
        'Gazprom suspension. Same-day report.',daily('2022-07-30'))
    add('2022-08-31','NS1 three-day stop','advance','2022-08-19',
        'Aug 31 to Sep 2 maintenance announced, confirmed. Indefinite extension surprises on Sep 2.',daily('2022-08-19'),daily('2022-08-31'))
    add('2022-09-02','NS1 extension','context','2022-09-02',
        'Report of no restart the next day. No incremental flow loss. Subsequent sabotage excluded.',daily('2022-09-02'),daily('2022-09-05'))
    add('2022-12-31','Polish contract expiry','control','2020-05-21',
        'EIA long-term supply expiry. PGNiG already cut in April.',POLAND,daily('2022-04-27'))
    add('2024-11-16','OMV weekend','advance','2024-11-15',
        'OMV weekend stop, Saturday as bucket. No conclusion on Austrian aggregate supply.',daily('2024-11-15'))
    add('2025-01-01','Ukraine + Moldova','advance','2024-12-13',
        'Nonrenewal reported 13 Dec. Moldova warned 28 Dec. Both confirmed 1 Jan, one event.',daily('2024-12-13'),daily('2025-01-01'))
    add('2026-04-25','EU short LNG','policy','2026-01-26',
        'Secondary timeline cites EU 2026/261 adoption date. Short-term LNG. Text unverified.',POL)
    add('2026-06-17','EU short pipeline','policy','2026-01-26',
        'Secondary timeline cites adoption date. Short-term pipeline contracts. Text unverified.',POL)
    add('2027-01-01','EU remaining LNG','pending','2026-12-21',
        'Official EIA covers imports. Contract details unresolved. Autumn 2027 pipeline phase secondary.',LNG,POL)
    out = pd.DataFrame(rows)
    assert out.effective.is_monotonic_increasing and out.effective.is_unique
    return out
