"""Dated issuer tender periods and settlement starts from public TDnet notices.

After indices_buybacks.py, run python indices_tenders.py /tmp/c29-jp
"""
import argparse
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
import re

if __package__:
    from .indices_japan import Filings, authorisations, jp
else:
    from indices_japan import Filings, authorisations, jp


COLUMNS = jp.COLUMNS + (
    'tender_start tender_end tender_payment tender_yen tender_yen_known '
    'tender_offer_filing tender_result_filing tender_amendment'
).split()
RESULT = re.compile('買付予定数超過予定数応募数買付数普通株式([0-9]+)株.{1,6}?([0-9]+)株([0-9]+)株')
PAYMENT = re.compile('決済の開始日' + jp.STAMP)
CASH = re.compile('(?:買付け等の価格|買付価格|買付けの価格).{0,21}?(?<![0-9])([0-9]+)円')
EARLY = {
    # Pre-archive offer resolutions disclosed in the subsequent results.
    '6333': '20251118', '8766': '20251119', '3802': '20251203', '1766': '20251212',
}
# Broad mandates common to ordinary purchases and a public offer.
MIXED = {
    '140120260423509003': '140120260423508993',  # 7259
    '140120260512524018': '140120260512524018',  # 9433
    '140120260520541943': '140120260428512714',  # 4063
    '140120260803506676': '140120260803506676',  # 8001
    '140120261105565338': '140120260804507846',  # 7203
    '140120261109570128': '140120260513528588',  # 6676
    '140120261120583974': '140120260501516626',  # 2413
}


def stamp(d):
    return f'{d.year}年{d.month}月{d.day}日'


@dataclass(frozen=True)
class Tender:
    code: str
    board: date
    first: date
    last: date
    payment: date
    target: int
    submitted: int | None
    accepted: int | None
    consideration: int
    offer: str
    result: str
    price_notice: str = ''
    confirmation: str = ''
    amended: str = ''
    cancelled: str = ''
    caveat: str = ''


def direct_results(src):
    """Only the issuer's own results table. Seller announcements are separate."""
    titles = {i: jp.compact(r['title']) for i, r in src.records.items() if '公開買' in r['title']}
    notices = [f for f, s in titles.items()
               if '自己株式' in s and '公開買付' in s]
    results = [f for f in notices if '自己株式の公開買付けの結果' in titles[f]]
    assert len(results) == 30
    for result in results:
        code = src.records[result]['ticker']
        text = src.text(result)
        table, paid, price = RESULT.search(text), PAYMENT.search(text), CASH.search(text)
        assert table and paid and price, result
        target, submitted, accepted = map(int, table.groups())
        assert 0 < accepted <= submitted and accepted < target + 100
        payment = jp.ymd(*paid.groups())
        window, = list(jp.RANGE.finditer(text[:paid.start()]))
        first = jp.ymd(*window.groups()[:3])
        last = jp.ymd(window[4] or window[1], window[5], window[6])
        assert first < last < src.day(result) < payment
        matches = []
        for f in notices:
            if src.records[f]['ticker'] != code or src.day(f) > first:
                continue
            prior = src.text(f)
            if not all(day in prior for day in [stamp(first), stamp(last), stamp(payment)]):
                continue
            if not re.search(r'決済の開始日(?:\(予定\))?' + stamp(payment), prior):
                continue
            if f'{target}株' in prior:
                matches.append(f)
        if code in EARLY:
            assert not matches
            offer = ''
            board = date.fromisoformat(EARLY[code])
        else:
            assert matches, result
            offer = min(matches, key=src.day)
            board = src.day(max(matches, key=src.day))
        assert stamp(board) in text[:600], (code, stamp(board))
        per_share = int(price[1])
        # Two issuers fixed their tender price after announcing the timetable.
        fix = {'5016': '140120260520541995', '6676': '140120261117582319'}.get(code, '')
        conf = {'7133': '140120261110570522', '6701': '140120261110572397'}.get(code, '')
        if offer:
            src.check(fix or offer, code, f'{per_share}円')
        if conf:
            src.check(conf, code, stamp(first))
        note = {
            '7133': 'Conditional calendar announced in September. Launch confirmed 17 November.',
            '6701': 'Launch conditions confirmed on 12 November.',
            '9890': 'Separate private placement on the same settlement day.',
        }.get(code, '')
        yield Tender(code, board, first, last, payment, target, submitted, accepted, per_share,
                     offer, result, fix, conf, caveat=note)


def other_notices(src):
    """Two September results fall in an archive gap. Use only dated confirmation."""
    for code, offer, result, start, close, paid, target, quantity, gross in [
        ('8001', '140120260803506676', '140120260930543526',
         '20260804', '20260901', '20260928', 82_735_700, 82_735_750, 149_999_914_750),
        ('7476', '140120260806513237', '140120261028557812',
         '20260810', '20260907', '20261006', 2_750_000, 2_500_004, 5_377_508_604),
    ]:
        first, last, payment = map(date.fromisoformat, [start, close, paid])
        price, rem = divmod(gross, quantity)
        assert not rem
        src.check(offer, code, stamp(first), stamp(last), stamp(payment), f'{target}株', f'{price}円')
        src.check(result, code, stamp(payment), f'{quantity}株', f'{gross}円')
        assert src.day(result) > payment
        yield Tender(code, src.day(offer), first, last, payment, target, None, quantity, price,
                     offer, result, caveat='Uptake verified after settlement. Use announced offer quantity.')

    # M3 extended the acceptance period and settlement on 18 December. Keep
    # the superseded boundaries, including their original public day.
    offer, update = '140120261120583974', '140120261218599374'
    initial = Tender('2413', src.day(offer), date(2026, 11, 24), date(2026, 12, 21),
                     date(2027, 1, 15), 30_883_161, None, None, 1619, offer, '', cancelled=update)
    src.check(offer, '2413', stamp(initial.first), stamp(initial.last), stamp(initial.payment),
              f'{initial.target}株', f'{initial.consideration}円')
    revised = replace(initial, last=date(2027, 1, 7), payment=date(2027, 2, 1),
                      amended=update, cancelled='', caveat='Revised deadline and settlement. Uptake pending.')
    src.check(update, '2413', stamp(initial.last), stamp(initial.payment), stamp(revised.last),
              stamp(revised.payment), f'{initial.target * initial.consideration}円')
    yield initial
    yield revised


def stages(src, tender, mandates):
    t = tender
    initial = t.offer or t.result
    announcement = t.amended or initial
    authorisation = MIXED.get(t.offer)
    mandate = mandates.get(authorisation)
    contacts = src.records[initial]
    assert t.first < t.last < t.payment
    assert src.day(announcement) <= t.payment
    for key, event in [('tender_start', t.first), ('tender_end', t.last), ('payment', t.payment)]:
        if key == 'tender_start' and t.amended:
            continue
        if event > jp.THROUGH:
            continue
        assert jp.executable(event, 1) == event
        known = src.day(announcement)
        knowledge = 'exact' if t.offer else 'by' if known <= event else 'post'
        retired = t.cancelled if key != 'tender_start' else ''
        uptake = bool(key == 'payment' and t.result and src.day(t.result) < event)
        size_filing = t.result if uptake else initial
        amount = t.accepted if uptake else t.target
        assert amount and 0 < amount
        cash_notice = size_filing if uptake else t.price_notice or initial
        if t.offer:
            assert src.day(cash_notice) <= event
        note = [f"TDnet {src.records[announcement]['time']} JST.",
                'Issuer tender. No new exchange order inferred.']
        if key == 'payment':
            note.append('Settlement begins. Net receipts and actual payment days can differ.')
        if not t.offer:
            note.append('Original offer missing. First evidence here is the results notice.')
        if t.caveat:
            note.append(t.caveat)
        if mandate:
            note.append('Included in the broader authorisation. Do not add the two.')
        if retired:
            note.append(f'Superseded on {src.day(retired)}.')
        yield {
            'event_id': f'jp_buyback_{key}_{t.code}_{event:%Y%m%d}',
            'family': 'equity', 'kind': 'buyback_' + key, 'ccy': 'JPY', 'sign': 0,
            'date': event, 'known_date': known, 'knowledge': knowledge,
            'label': f"{contacts['company']} | {t.code} | tender",
            'amount': amount, 'unit': 'shares', 'scale_basis': 'gross',
            'source': src.source(announcement, initial, cash_notice, size_filing, authorisation),
            'known_source': src.public(announcement, initial, size_filing, cash_notice),
            'note': ' '.join(note), 'asset_class': 'equity', 'market': t.code + '.T',
            'metric_known': src.day(size_filing), 'programme_start': mandate['programme_start'] if mandate else t.first,
            'programme_end': mandate['programme_end'] if mandate else t.last,
            'board_day': t.board, 'filing': announcement, 'flow_status': 'cancelled' if retired else 'scheduled',
            'amount_type': 'shares accepted' if uptake else 'planned tender shares',
            'revision_date': src.day(retired) if retired else '',
            'revision_source': src.source(retired) if retired else '',
            'tender_start': t.first, 'tender_end': t.last, 'tender_payment': t.payment,
            'tender_yen': amount * t.consideration, 'tender_yen_known': src.day(cash_notice),
            'tender_offer_filing': t.offer, 'tender_result_filing': t.result if uptake or not t.offer else '',
            'tender_amendment': t.amended,
        }


def residual(src, t, mandates):
    """Buffalo explicitly dates a residual open-market leg after block and tender."""
    assert t.code == '6676' and t.accepted
    mandate = mandates[MIXED[t.offer]]
    first = date(2027, 1, 14)
    src.check(t.offer, t.code, '2027年1月14日から2027年4月30日まで',
              '4000000株から本自己株式立会外買付取引及び本公開買付けにより',
              '14000000000円から本自己株式立会外買付取引及び本公開買付けにより')
    auction = '140120261201589368'
    src.check(auction, t.code, '900000株', '2862000000円', '140億円', '4百万株')
    assert mandate['latest_shares'] == '4000000' and mandate['latest_yen'] == '14000000000'
    remaining = int(mandate['latest_shares']) - 900_000 - t.accepted
    budget = int(mandate['latest_yen']) - 2_862_000_000 - t.accepted * t.consideration
    assert remaining > 0 and budget > 0
    return {
        'event_id': 'jp_buyback_start_6676_residual', 'family': 'equity', 'kind': 'buyback_start',
        'ccy': 'JPY', 'sign': 1, 'date': first, 'known_date': src.day(t.offer), 'knowledge': 'exact',
        'label': f"{mandate['company']} | 6676 | residual", 'asset_class': 'equity', 'market': '6676.T',
        'amount': remaining, 'unit': 'shares', 'gross_limit': budget,
        'amount_type': 'residual shares authorised', 'scale_basis': 'gross',
        'source': src.source(t.offer, auction, t.result), 'known_source': src.public(t.offer, auction, t.result),
        'note': 'Conditional exchange leg. Four million authorised less 900k in the block and 2.7m accepted. '
                'The residual cap assumes tender settlement. Purchases discretionary.',
        'metric_known': src.day(src.latest(auction, t.result)), 'programme_start': mandate['programme_start'],
        'programme_end': mandate['programme_end'], 'board_day': t.board, 'filing': t.offer,
        'flow_status': 'scheduled', 'tender_start': t.first, 'tender_end': t.last, 'tender_payment': t.payment,
        'tender_offer_filing': t.offer, 'tender_result_filing': t.result,
    }


def audit(src, t):
    """Retrospective evidence. Do not read to size trades or select events."""
    return {
        'market': t.code + '.T', 'board_day': t.board, 'offer': t.offer,
        'known_date': src.day(t.amended or t.offer or t.result),
        'tender_start': t.first, 'tender_end': t.last, 'payment': t.payment,
        'target': t.target, 'submitted': t.submitted, 'accepted': t.accepted,
        'accepted_yen': t.accepted * t.consideration if t.accepted else '',
        'result': t.result, 'accepted_verified_by': src.day(t.result) if t.result else '',
        'amendment': t.amended, 'superseded_by': t.cancelled,
        'programme_filing': MIXED.get(t.offer, ''),
        'source': src.source(t.offer, t.confirmation, t.price_notice, t.result, t.amended, t.cancelled),
        'known_source': src.public(t.offer, t.confirmation, t.price_notice, t.result, t.amended, t.cancelled),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('--documents', type=Path)
    args = parser.parse_args()
    src = Filings(args.cache, args.documents)
    mandates = authorisations()
    tenders = sorted([*direct_results(src), *other_notices(src)], key=lambda t: (t.payment, t.code))
    records = [r for t in tenders for r in stages(src, t, mandates)]
    records.append(residual(src, next(t for t in tenders if t.code == '6676'), mandates))
    assert len(records) == len({r['event_id'] for r in records})
    records.sort(key=lambda r: (r['date'], r['event_id']))
    ledger = [audit(src, t) for t in tenders]
    jp.write(jp.OUT / 'indices_tenders.csv', records, COLUMNS)
    jp.write(jp.OUT / 'indices_tenders_terms.csv', ledger, list(ledger[0]))
    print('TDnet tender versions', len(ledger))
    print('Scheduled and retired', Counter((r['kind'], r['flow_status']) for r in records))
    print('Upcoming', Counter(r['kind'] for r in records if r['date'] >= jp.FROM and r['flow_status'] != 'cancelled'))


if __name__ == '__main__':
    main()
