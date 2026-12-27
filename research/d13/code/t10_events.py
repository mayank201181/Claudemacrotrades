"""Manually adjudicated from pinned, dated public reports. No source file deserialization."""
from pathlib import Path
import pandas as pd

WIRE = 'https://raw.githubusercontent.com/mike0sv/Reuters-full-data-set/f364f74ff3ac1652f16ac9127405684d000230b7/data/'
PORTAL = 'https://raw.githubusercontent.com/chanhao2016-maker/attention-flow/03bb9b2187757427963cc76caf587470b5671367/data/raw/events/'
FLASH = 'https://raw.githubusercontent.com/qweeqw231/macro-news/4a14431301aa3333d53ce1e81d0ba8ad97609578/data/archive/'


def archive(day, kind='portal'):
    if kind=='wire':
        return WIRE+day.replace('-','')+'.pkl'
    if kind=='flash':
        return FLASH+day+'.json'
    return PORTAL+day[:4]+'/'+day[5:]+'.html.gz'


def news():
    rows=[]
    def add(day, clock, kind, title, group, reason, ref, *, local=0, fx=0, alt=0, source='portal',extra=''):
        start=pd.Timestamp(day)
        rows.append(dict(id=f'M{len(rows)+1:02d}',report=day,clock=clock,kind=kind,description=title,
                         group=group,core=group in ('coalition','PM exit','election'),note=reason,
                         fx_date=start+pd.Timedelta(days=fx),kl_date=start+pd.Timedelta(days=local),
                         alternative_shift_days=alt,record=ref,source=archive(day,source),second_source=extra))
    def wire(*args,**kw):
        add(*args,source='wire',**kw)
    wire('2008-03-08','20:39 UTC','constitutional majority','BN loses two-thirds','other',
         'Simple majority retained. Separate constitutional threshold.',
         '#95 USWNA610020080308 and #106 USWNA609620080308')
    wire('2008-05-19','12:34 UTC','party exit','Mahathir quits governing party','other',
         'Former premier. After Malaysian close and near the European reference time.',
         '#2411 USKLR14546620080519',local=1,fx=1,alt=-1)
    wire('2008-06-13','14:28 UTC','planned','PM confirms intention to step down','handover',
         'No immediate transfer. After both marks.','#1291 USSP9836720080613',local=1,fx=1)
    wire('2008-09-16','10:10 UTC','claim','Anwar claims majority','other',
         'No verified transfer. Overlaps a component exit.','#3584 USSP34183320080916',local=1)
    wire('2008-09-17','11:12 UTC','break','Partner leaves ruling coalition','coalition',
         'PM also hands over key portfolio. Report after local close, before European reference. Global crisis.',
         '#3006 USSP35599620080917',local=1)
    wire('2008-09-26','04:29 UTC','planned','PM brings exit forward','handover',
         'Resignation signalled with date still open.','#2469 USTRE48P19V20080926')
    wire('2008-10-08','12:05 UTC','planned','PM succession timetable confirmed','handover',
         'After local close. European reference near the report, sensitivity one day later.',
         '#2636 USKLR39011820081008',local=1,alt=1)
    wire('2009-04-02','07:30 UTC','planned','Incoming PM reported ahead of scheduled succession','handover',
         'Transition marker. Exact outgoing resignation timestamp unavailable. Swearing-in next day.',
         '#3364 USTRE5311JO20090402, 3 Apr #2288 ftpo1235901100531',alt=1,extra=archive('2009-04-03','wire'))
    add('2016-02-29','date','party exit','Mahathir again leaves ruling party','other',
        'Former premier, no government change.','Reuters via The Age',alt=1)
    add('2018-05-09','election night','loss','BN loses governing majority','election',
        'Evening result. First post-result European reference 10 May, local cash reopens 14 May.',
        'Channel NewsAsia, next day Malaysiakini',local=1,fx=1,extra=archive('2018-05-10'))
    add('2018-05-12','weekend','opposition resignation','Najib leaves UMNO and BN leadership','other',
        'Same local reopening as election, excluded from pooled government shocks.','BBC and Malaysiakini')
    add('2019-01-06','weekend','royal resignation','King Muhammad V resigns','other',
        'Head of state, no cabinet collapse.','Belga and The Star')
    add('2020-02-24','date','resignation','Mahathir resigns as PM','PM exit',
        'Public resignation marker for coalition rupture. Surrounding pandemic news overlaps.','CNN',alt=1)
    add('2021-07-07','date, late proxy','withdrawal','UMNO withdraws support for Muhyiddin','coalition',
        'Earlier appointments precede withdrawal in archive. Next local day assumed. Same date tested separately.',
        'Straits Times and South China Morning Post',fx=1,local=1,alt=-1)
    add('2021-08-15','weekend','resignation','Muhyiddin exit reported, resigns 16 Aug','PM exit',
        'One weekend-to-Monday event. Linked to July withdrawal.','Reuters and next-day CNA',
        extra=archive('2021-08-16'))
    add('2022-11-20','weekend','hung parliament','Election leaves no majority','election',
        'Hung parliament and competing claims. No confidence vote.','CNN and Free Malaysia Today')
    add('2025-05-28','date','cabinet exits','Rafizi and Nik Nazmi announce resignations','other',
        'Two cabinet departures following party elections, no PM exit.','CNA',alt=1)
    add('2026-10-20','date','opposition collapse','Opposition PN deregistered','other',
        'Opposition organisation, no direct government withdrawal.','Reuters',alt=1)
    add('2026-12-21','by 15:33:32 MYT','withdrawal','BN withdraws support for Anwar','coalition',
        'Within both clocks. Announced departures, PM still claiming support on 25 Dec. Majority loss unverified.',
        'Jakarta Post and Wallstreetcn 3218294 kxl00f',extra=archive('2026-12-21','flash'))
    add('2026-12-23','23:04:49 MYT','cabinet letters','UMNO cabinet resignation letters reported','other',
        'Follow-through to 21 Dec. Defence minister news already out at 16:07. No independent count.',
        'Wallstreetcn 3219881 m2jkk2 and 3219600 1km67nr',fx=1,local=1,alt=-1,source='flash')
    return pd.DataFrame(rows)


def latest():
    rows=[
        ('2026-12-21','15:33:32','kxl00f','Wallstreetcn 3218294','Withdrawal public before both closing marks.'),
        ('2026-12-22','08:18:52','fjh5y3','Sina inkeyiaa2606880','Coalition reported still holding a majority.'),
        ('2026-12-22','18:25:02','9cd8xb','Wallstreetcn 3219087','Anwar defers reshuffle pending clarity on ministers.'),
        ('2026-12-23','16:07:07','1km67nr','Wallstreetcn 3219600','Defence minister announces departure.'),
        ('2026-12-23','23:04:49','m2jkk2','Wallstreetcn 3219881','UMNO secretary says ministers and deputies submitted letters.'),
        ('2026-12-24','14:11:47','19yz42b','Sina inkfffwm7056102','Royal intervention reported. Acceptance remains uncertain.'),
        ('2026-12-25','18:22:27','6k3vi7','Wallstreetcn 3220894','PM says he retains support and sees no reason for dissolution.')]
    return pd.DataFrame([dict(date=d,MYT=t,id=i,reference=r,statement=s,source=archive(d,'flash'))
                         for d,t,i,r,s in rows])
