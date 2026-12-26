"""Explicit Japanese buyback restrictions, from the public TDnet archive.

After indices_buybacks.py, run python indices_blackouts.py /tmp/c29-jp
"""
import argparse
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

if __package__:
    from .indices_japan import Filings, authorisations, jp
else:
    from indices_japan import Filings, authorisations, jp


COLUMNS = jp.COLUMNS + (
    'programme_filing programme_known rule_known restriction_start restriction_end '
    'first_eligible reopen_known'
).split()
DAY = timedelta(days=1)


def before(day, n):
    for _ in range(n):
        day = jp.executable(day - DAY, -1)
    return day


def build(src):
    windows = authorisations()
    out = []

    def interval(programme, rule, first, last, explanation, *, anchor='', release='',
                 zero=False, terminal=False, evidence=(), rule_based=False):
        first = date.fromisoformat(first)
        last = date.fromisoformat(last) if last else None
        first_barred = jp.executable(first, 1)
        reopening = jp.executable(last + DAY, 1) if last and not terminal else None
        mandate = windows[programme]
        issuer = mandate['code']
        required = [rule, programme, anchor, *evidence]
        assert all(src.records[f]['ticker'] == issuer for f in required if f)
        assert mandate['known_date'] == str(src.day(programme))
        assert mandate['first_session'] <= str(first_barred) <= mandate['last_session']
        if reopening:
            assert str(reopening) <= mandate['last_session']
        if last:
            assert first_barred <= last
        known = src.latest(*required)
        resumption = src.latest(known, release) if reopening else None
        # Preserve a pre-announced schedule cancelled before a subsequent quarter.
        revised = mandate['revision_date'] if not terminal else ''
        retired = bool(revised and revised < str(first_barred))
        for side, session, knowledge_id in (
                ('start', first_barred, known), ('end', reopening, resumption)):
            if not session or session > jp.THROUGH:
                continue
            known_day = src.day(knowledge_id)
            known_time = src.records[knowledge_id]['time']
            post = known_day > session or (known_day == session and known_time >= '15:30')
            available = required + ([release] if side == 'end' and release else [])
            # The date of the results release can be unavailable at the start.
            # Do not backfill a later restart date into a prospective halt record.
            show_restart = not release or side == 'end' or src.day(release) <= known_day
            note = [
                f'TDnet {known_time} JST.', explanation,
                'First barred Tokyo session.' if side == 'start' else 'First eligible Tokyo session.',
            ]
            if zero:
                note.append('Other buy-side demand can coincide. Net direction unknown.')
            if post:
                note.append('First verified restriction evidence arrived after this session.')
            if retired:
                note.append(f'Cancelled. Programme closed on disclosure of {revised}.')
            out.append({
                'event_id': f'jp_blackout_{side}_{issuer}_{first:%Y%m%d}',
                'family': 'equity', 'asset_class': 'equity', 'kind': 'blackout_' + side,
                'ccy': 'JPY', 'market': mandate['market'], 'date': session,
                'sign': 0 if zero or retired else -1 if side == 'start' else 1,
                'known_date': known_day, 'knowledge': 'post' if post else 'rule' if rule_based else 'exact',
                'label': f"{mandate['company']} | {issuer}", 'scale_basis': 'none',
                'source': src.source(*available) + '|' + jp.CALENDAR_SOURCE,
                'known_source': src.public(knowledge_id, *available), 'note': ' '.join(note),
                'programme_start': mandate['programme_start'], 'programme_end': mandate['programme_end'],
                'board_day': mandate['board_day'], 'filing': rule,
                'flow_status': 'cancelled' if retired else 'scheduled',
                'revision_date': revised if retired else '',
                'revision_source': mandate['revision_source'] if retired else '',
                'programme_filing': programme, 'programme_known': src.day(programme),
                'rule_known': src.day(rule), 'restriction_start': first,
                'restriction_end': last if show_restart else '',
                'first_eligible': reopening if show_restart else '',
                'reopen_known': src.day(resumption) if show_restart and resumption else '',
            })

    # Directly dated suspensions. Ordinary trading resumes on the first session
    # following the inclusive exclusion unless the board terminated the mandate.
    f = '140120260227572188'
    src.check(f, '2734', '2026年3月6日(金)以降、2026年4月10日(金)までの期間については、取得を行わない')
    interval(f, f, '20260306', '20260410',
             'The resolution excludes 6 March through 10 April from acquisitions.')
    f = '140120261110570820'
    src.check(f, '5741', '2026年12月1日から2026年12月8日までの間', '株式取得は実施いたしません')
    interval(f, f, '20261201', '20261208',
             'Issuer purchases halted during procedures for an employee trust share transfer.')
    f = '140120260325588480'
    src.check(f, '2193', '2026年3月31日まで四半期末直近であることを理由に自己株式の取得を差し控える',
              '自己株式取得期間の末日を2026年3月26日に変更')
    interval('140120251224525652', f, '20260327', '20260331',
             'Quarter-end. The board ended the mandate on 26 March and did not authorise a restart.',
             terminal=True)

    # Private financing and year/quarter-end exclusions first documented in arrears.
    f = '140120260302573155'
    src.check(f, '8783', '2月10日決議~2月26日効力発生日まで', '自己株式の買付は中止')
    interval('140120260106529265', f, '20260210', '20260226',
             'Issuer halted purchases from its financing resolution through effectiveness.')
    for f, start, end in [('140120251205515669', '20251224', '20251230'),
                          ('140120260331595099', '20260325', '20260331')]:
        a, b = date.fromisoformat(start), date.fromisoformat(end)
        assert a == before(b, 4)
        src.check(f, '6298', f'{a.month}月{a.day}日から{b.month}月{b.day}日の5営業日',
                  '自己株式の取得を行ないません')
        interval('140120251205515669', f, start, end,
                 'Five named sessions inclusive. No assumption for other quarters.')

    # The JPX resolution counts from five business days BEFORE quarter-end through
    # quarter-end itself. The September window lapsed when the programme ended.
    f, fiscal = '140120260427511509', '140120260427511482'
    src.check(f, '8697', '決算期(四半期決算期を含む)末日の5営業日前から当該決算期末日までの間を除く')
    src.check(fiscal, '8697', '2026年3月期決算短信')
    for q in [date(2026, 6, 30), date(2026, 9, 30)]:
        interval(f, f, str(before(q, 5)), str(q),
                 'Quarter-end minus five business days through quarter-end inclusive.',
                 anchor=fiscal, rule_based=True)

    # Okamoto repeats a standing restriction starting the day after each quarter.
    # The first public date used for the restart is the actual 16:00 JST release.
    standing = ('140120260202545166', '140120260501516072', '140120260803506895')
    for f in standing:
        src.check(f, '5122', '四半期末の翌日から決算発表まで', '当該期間は自己株式の市場買付を自粛')
    q3 = '140120260121536730'
    for start, earnings, period in [('20260101', q3, '2026年3月期第3四半期'),
                                    ('20260401', '140120260512526076', '2026年3月期決算短信'),
                                    ('20260701', '140120260701585378', '2027年3月期第1四半期')]:
        src.check(earnings, '5122', period)
        assert src.records[earnings]['time'] == '16:00'
        interval('140120260105528532', standing[0], start, str(src.day(earnings)),
                 'Policy from the day after quarter-end through earnings. Reopening depends on publication.',
                 anchor=q3 if earnings != q3 else '', release=earnings, rule_based=True)
    fiscal = '140120261110570578'
    src.check(fiscal, '5122', '2027年3月期第2四半期')
    interval('140120261112576391', standing[0], '20270101', None,
             'Assumes the repeatedly disclosed quarter-end policy continues under the new mandate. '
             'Until earnings. No dated restart verified.',
             anchor=fiscal, evidence=standing[1:], rule_based=True)

    # Explicit pauses alongside other possible demand. No net flow sign.
    f = '140120260610567570'
    src.check(f, '6875', '2026年6月11日の買付けを停止し、2026年6月12日より買付けを再開', 'ToSTNeT-3')
    interval('140120260206549949', f, '20260611', '20260611',
             'Ordinary purchases paused during a separate ToSTNeT-3 buyback.', zero=True)
    f, result = '140120261028558455', '140120261030561767'
    src.check(f, '9882', '翌取引日(2026年11月2日)', 'ToSTNeT-3)の実施に伴い、一時停止')
    src.check(result, '9882', '2026年11月4日より東京証券取引所における市場買付を再開')
    interval('140120260507517433', f, '20261102', '20261102',
             'Ordinary purchases paused for a ToSTNeT-3 buyback. Next day is a holiday.',
             release=result, zero=True)
    f = '140120260518539676'
    src.check(f, '8358', '本日から2026年6月19日までの間は、上記の自己株式の取得を実施いたしません')
    trusts = ('140120260513530127', '140120260513530093')
    for t in trusts:
        src.check(t, '8358', '2026年5月22日(予定)~2026年6月19日(予定)', '株式の取得方法株式市場より取得')
    interval('140120260424509995', f, str(src.day(f)), '20260619',
             'Issuer pause. Two compensation trusts separately planned market purchases 22 May to 19 June.',
             evidence=trusts, zero=True)

    assert len(out) == len({r['event_id'] for r in out})
    return sorted(out, key=lambda r: (r['date'], r['event_id']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('--documents', type=Path)
    args = parser.parse_args()
    records = build(Filings(args.cache, args.documents))
    jp.write(jp.OUT / 'indices_blackouts.csv', records, COLUMNS)
    print(len(records), 'blackout boundaries', Counter((r['kind'], r['sign']) for r in records))


if __name__ == '__main__':
    main()
