"""Read reported clocks and public USDJPY hourly candles. Observations only, never features.

Record keys are (year, month, chronological purchase in that month).
All operation dates come from the official daily file. Press times mark price moves
or attributed reports. They cannot establish the time or fill of an MoF order.
Clocks and short supporting fragments were retrieved via Exa on 2026-12-17.
"""
import calendar
import csv
import datetime as dt
import lzma
import re
import struct
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo

import fetch
from market_access import dukas
from dukabase import acquire, connect, RELEASE

ROOT = Path(__file__).resolve().parent
RAW = fetch.CACHE / 'mof.csv'
BARS = struct.Struct('>5If')  # UTC seconds from month start, O/C/L/H in 0.001 yen, volume
VERIFY = dukas(2024, 5)
# Year, month, official purchase number, local HH:MM, timezone, local date offset,
# public report URL, short supporting fragment, caveat.
CLOCKS = [
    (1998, 6, 1, "07:55", "America/New_York", 0,
     "https://www.newyorkfed.org/medialibrary/media/newsevents/news/markets/1998/fxq298.pdf",
     "The operation began at 7:55 a.m., with the dollar trading at ¥142.21,",
     "US official start in the coordinated operation. Observed spot in NY Fed account, Japanese leg time unknown."),
    (2022, 9, 1, "08:55", "UTC", 0,
     "https://www.cls-group.com/insights/data-analysis/bank-of-japan-intervention-clsmarketdata-insights/",
     "First intervention 22 September 2022 Between 08:55 – 09:45 GMT",
     "CLS window starts after much of the move. See earlier Imakara estimate."),
    (2022, 10, 1, "12:35", "UTC", 0,
     "https://www.reuters.com/markets/asia/japan-intervened-buying-yen-foreign-exchange-market-late-friday-sources-2022-10-22/",
     "intervened in several stages from around 9:35 p.m. (1235 GMT)",
     "Reuters source report, timing uncertain. NRI and CLS mark later market moves."),
    (2022, 10, 2, "08:30", "Asia/Tokyo", 0,
     "https://imakara.traders.co.jp/articles/2339",
     "介入時間帯：日本時間8時半頃",
     "Tokyo Monday morning. UTC Sunday evening. CLS marks a later move."),
    (2024, 4, 1, "13:00", "Asia/Tokyo", 0,
     "https://www.nli-research.co.jp/files/topics/78400_ext_18_0.pdf",
     "午後 1 時 頃にまとまった円買い",
     "NLI inferred start, several legs."),
    (2024, 5, 1, "05:00", "Asia/Tokyo", 1,
     "https://www.nikkei.com/article/DGXZQOUA310SA0R30C24A5000000/",
     "日本時間の午前5時台に円が急騰した",
     "Nikkei reports the hour of the move on the next Tokyo date, still same US day."),
    (2024, 7, 1, "21:30", "Asia/Tokyo", 0,
     "https://www.smd-am.co.jp/market/ichikawa/2024/07/irepo240716.pdf",
     "午後9時半（日本時間、以下同じ）",
     "SMDS. Price move followed US CPI, cannot separate data and intervention."),
    (2024, 7, 2, "22:00", "Asia/Tokyo", 0,
     "https://www.smd-am.co.jp/market/ichikawa/2024/07/irepo240716.pdf",
     "同日午後10時 過ぎ",
     "SMDS. Suspected intervention followed US PPI. Morning rate-check news excluded."),
    (2026, 4, 1, "19:00", "Asia/Tokyo", 0,
     "https://www.jsmeweb.org/ja/annual/prog26f/program/abstract/M3-26f-esakataro-paper.pdf",
     "was commenced shortly after 7:00 pm",
     "Esaka and Fujii. Onset after earlier verbal warnings."),
    (2026, 5, 1, "13:00", "Asia/Tokyo", 0,
     "https://www.jsmeweb.org/ja/annual/prog26f/program/abstract/M3-26f-esakataro-paper.pdf",
     "before 1:00 pm on May 4",
     "Esaka and Fujii estimate before this time. The M15 bar ends at this bound. H1 may straddle it."),
    (2026, 5, 2, "13:30", "Asia/Tokyo", 0,
     "https://www.jsmeweb.org/ja/annual/prog26f/program/abstract/M3-26f-esakataro-paper.pdf",
     "before 1:30 pm on May 6",
     "Esaka and Fujii estimate before this time. The M15 bar ends at this bound. H1 may straddle it."),
    (2026, 7, 1, "13:30", "UTC", 0,
     "https://www.fxstreet.com/news/the-japanese-yen-gets-its-ambush-and-the-bank-of-japan-gets-overnight-to-justify-it-202607302258",
     "The collapse began at 13:30 GMT",
     "FXStreet and Japan Times, reported market move."),
    (2026, 7, 2, "22:30", "Asia/Tokyo", 0,
     "https://mxp1.monex.co.jp/pc/pdfroot/public/report/0601/2026/08/03/20260803_4.pdf",
     "日本時間同日午後10時半頃",
     "SMDS estimate for coordinated US EURJPY leg only. Japanese trades likely intermittent."),
    (2026, 8, 1, "09:20", "Asia/Tokyo", 0,
     "https://www.asahi.com/articles/ASV830FJYV83ULFA00NM.html",
     "午前9時20分すぎに急激に円高が進み",
     "Asahi reported market move."),
    (2022, 9, 1, "17:30", "Asia/Tokyo", 0,
     "https://imakara.traders.co.jp/articles/2339",
     "介入時間帯：日本時間17時半頃",
     "Alternative market time, Imakara."),
    (2022, 10, 1, "23:40", "Asia/Tokyo", 0,
     "https://www.nri.com/jp/media/column/kiuchi/20221024.html",
     "同日午後11時40分ごろ",
     "Alternative market move, Nomura Research Institute."),
    (2022, 10, 1, "15:30", "UTC", 0,
     "https://www.cls-group.com/insights/data-analysis/bank-of-japan-intervention-clsmarketdata-insights/",
     "between 15:30 and 17:00 GMT",
     "Alternative market move, CLS body dates this to the preceding Friday. Subheading inconsistent."),
    (2022, 10, 2, "00:30", "UTC", 0,
     "https://www.cls-group.com/insights/data-analysis/bank-of-japan-intervention-clsmarketdata-insights/",
     "Third intervention 24 October 2022 Between 00:30 – 00:45 GMT",
     "Alternative market move, CLS."),
    (2026, 7, 1, "22:30", "Asia/Tokyo", 0,
     "https://www.japantimes.co.jp/business/2026/07/31/markets/yen-intervention-breaking-2026/",
     "Around 10:30 p.m. Thursday",
     "Alternate report of same market move, Japan Times."),
]


def operations():
    if not RAW.exists():
        fetch.fetch(RAW.name, fetch.MOF + 'foreign_exchange_intervention_operations.csv')
    months = defaultdict(set)
    with RAW.open(encoding='cp932', newline='') as fp:
        for row in csv.reader(fp):
            if len(row) < 9 or not row[5].isdigit():
                continue
            if row[3].isdigit():
                year = int(row[3])
            if row[4]:
                month = list(calendar.month_abbr).index(row[4][:3])
            if 'Japanese yen (bought)' in row[8]:
                months[year, month].add(dt.date(year, month, int(row[5])))
    return {(y, m, i): day for (y, m), days in months.items()
            for i, day in enumerate(sorted(days), 1)}


def stamp(row, keys):
    y, m, n, hhmm, zone, offset, url, quote, note = row
    day = keys[y, m, n]
    local = dt.datetime.combine(day + dt.timedelta(days=offset), dt.time.fromisoformat(hhmm),
                                tzinfo=ZoneInfo(zone))
    utc = local.astimezone(dt.timezone.utc)
    # An upper bound at a whole hour belongs to the preceding hour.
    ref = utc - dt.timedelta(minutes=1) if quote.startswith('before ') else utc
    return (day, local, utc, ref, url, quote, note)


def save(name, records):
    with (ROOT / name).open('w', encoding='utf-8', newline='') as out:
        writer = csv.DictWriter(out, fieldnames=records[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)


def compare_archive(archive):
    """Same-clock check against the direct monthly file downloaded by market_access.py."""
    name = 'USDJPY_202405_BID.bi5'
    data = fetch.fetch(name, VERIFY, retries=1)
    if not data:
        return 0, 'Dukascopy H1 unavailable on this run. Pinned archive used.'
    start = dt.datetime(2024, 5, 1, tzinfo=dt.timezone.utc)
    bars = {start + dt.timedelta(seconds=s): tuple(x / 1000 for x in (o, c, l, h))
            for s, o, c, l, h, v in BARS.iter_unpack(lzma.decompress(data)) if v > 0}
    assert len(bars) > 0
    assert all(archive.get(t) == b for t, b in bars.items())
    return len(bars), f'All {len(bars)} positive-volume May hours matched the archive at UTC on all four prices. SHA256 {sha256(data).hexdigest()}'


def load_bars(db, frame):
    """Naive timestamps in the archive are UTC. Cross-checked against the direct feed."""
    assert frame in ('m15', 'h1')
    bars = {}
    sql = (f'SELECT Datetime,Open,Close,Low,High FROM ohlc_{frame} '
           "WHERE Symbol='USDJPY' AND lower(provider)='dukascopy' AND Volume>0")
    for stamp_text, op, cl, lo, hi in db.execute(sql):
        t = dt.datetime.fromisoformat(stamp_text)
        if not t.tzinfo:
            t = t.replace(tzinfo=dt.timezone.utc)
        t = t.astimezone(dt.timezone.utc)
        assert t not in bars and lo <= min(op, cl) <= max(op, cl) <= hi
        bars[t] = (op, cl, lo, hi)
    return bars


def main():
    keys = operations()
    path, url, sig = acquire()
    db = connect(path)
    try:
        hours = load_bars(db, 'h1')
        quarters = load_bars(db, 'm15')
    finally:
        db.close()
    checked, validation = compare_archive(hours)
    out, covered = [], defaultdict(list)
    seen = set()
    for row in CLOCKS:
        day, local, utc, ref, source, snippet, note = stamp(row, keys)
        hour = ref.replace(minute=0)
        step = dt.timedelta(minutes=15)
        quarter = ref.replace(minute=(ref.minute // 15) * 15)
        hb, prior = hours.get(hour), hours.get(hour - dt.timedelta(hours=1))
        qbar, priorq = quarters.get(quarter), quarters.get(quarter - step)
        reported = re.search(r'¥(\d+(?:\.\d+)?)', snippet)
        assert (hb and qbar) or reported
        if hb:
            pieces = [quarters[hour + offset * step] for offset in range(4)]
            recombined = (pieces[0][0], pieces[-1][1], min(q[2] for q in pieces), max(q[3] for q in pieces))
            assert recombined == hb, (day, hb, recombined)
        out.append(dict(
            mof_date=day, report='alternative' if day in seen else 'first listed',
            local_anchor=local.isoformat(), utc_anchor=utc.isoformat(),
            anchor_kind='official US time' if reported else 'upper bound' if snippet.startswith('before ') else 'approximate',
            utc_hour_start=hour.isoformat() if hb else None,
            prior_hour_close=prior[1] if prior else None, hour_open=hb[0] if hb else None,
            hour_low=hb[2] if hb else None, hour_high=hb[3] if hb else None, hour_close=hb[1] if hb else None,
            utc_m15_start=quarter.isoformat() if qbar else None,
            prior_m15_close=priorq[1] if priorq else None, m15_open=qbar[0] if qbar else None,
            m15_low=qbar[2] if qbar else None, m15_high=qbar[3] if qbar else None,
            ny_fed_reported_spot=reported[1] if reported else None,
            caveat=note, public_report=source, source_fragment=snippet,
            price_source='Dukascopy bid via dalakrue/fx-data' if hb else 'New York Fed report',
            hourly_url=url if hb else None,
            inference='descriptive only, inferential unit is the episode, never the report'))
        covered[source].append(day)
        seen.add(day)
    assert {d for d in keys.values() if d.year >= 2022 and d <= fetch.LAST}.issubset(seen)
    coverage = []
    for u, dates in sorted(covered.items()):
        coverage.append(dict(source='Reported clock', url=u, start=min(dates), end=max(dates),
                             rows=len(dates), notes='MoF dates covered. Exa indexed text, Reuters via search. Market times are approximate.'))
    for label, bars in [('H1', hours), ('M15', quarters)]:
        coverage.append(dict(source='Dukascopy USDJPY bid '+label+' via dalakrue/fx-data',
                             url=url, start=min(bars).date(), end=max(bars).date(), rows=len(bars),
                             notes='Positive-volume UTC candles. Descriptive timing check. ZIP SHA256 '+sig))
    coverage.append(dict(source='Dukascopy archive metadata', url=RELEASE, start='', end='',
                         rows='', notes='Archive SHA256 pinned against the release.'))
    coverage.append(dict(source='Dukascopy USDJPY H1 bid', url=VERIFY, start='2024-05-01',
                         end='2024-05-31', rows=checked, notes=validation))
    save('intraday.csv', out)
    save('intraday_coverage.csv', coverage)
    print('Reports, distinct dates, distinct hourly dates, archive checks',
          len(out), len(seen), len({r['mof_date'] for r in out if r['hour_open'] is not None}), checked)


if __name__ == '__main__':
    main()
