"""Rebuild Japanese secondary sales, restrictions and third-party tenders.

Use the same TDnet directory and optional PDF directory as indices_buybacks.py.
The reviewed inputs are public disclosure IDs, no return or market-history data.
"""
import argparse
from collections import Counter
import csv
from datetime import date, timedelta
from decimal import Decimal
import hashlib
from pathlib import Path
import re

if __package__:
    from .indices_japan import Filings, jp
else:
    from indices_japan import Filings, jp


VENUE = {
    **jp.REGIONAL, '6225': 'Nagoya', '9357': 'Nagoya', '3032': 'Nagoya',
    '2974': 'Fukuoka', '8228': 'Nagoya', '353A': 'Fukuoka and Sapporo',
    '5075': 'Nagoya', '4834': 'Sapporo', '1771': 'Fukuoka', '272A': 'Fukuoka',
    '7691': 'Tokyo PRO',
}
COLUMNS = jp.COLUMNS + ['offer_channel', 'pricing_or_result', 'offer_announcement',
                        'delivery', 'lock_days', 'lock_through', 'overseas_shares', 'issue_yen', 'record_date']
UNDERWRITTEN = re.compile(
    r'売出価格:?(?:\(1株[^)]*\)|1株(?:につき|当たり|当り))?金?([0-9.]+)円.{0,14}'
    r'(?:売出価格(?:の|等の)?総額|売出価額の総額):?金?([0-9]+)円')
ACCEPTED = re.compile(r'買付(?:け)?数.{0,8}?(?:株券|普通株式)([0-9]+)\(?株\)?([0-9]+)\(?株\)?')


def stamp(d):
    return f'{d.year}年{d.month}月{d.day}日'


def event(src, code, what, signal, on, fid, evidence, channel, label, note, *,
          shares='', metric='', knowledge='exact', retired='', id_suffix='', **extra):
    evidence = list(dict.fromkeys([fid] + [f for f in evidence if f]))
    known = src.day(fid)
    record = next((src.records[f] for f in evidence if src.records[f]['ticker'] == code), None)
    if code:
        assert record, (code, evidence)
        label = f"{record['company']} | {code} | {label}"
    venue = VENUE.get(code, '')
    assert on <= jp.THROUGH
    if code and on != jp.executable(on, 1):
        assert code == '9621' and on == date(2026, 7, 20) and signal == 0
    assert known <= on or knowledge == 'post'
    assert not metric or src.day(metric) <= on or knowledge == 'post'
    if venue:
        note += ' ' + venue + ' listing. No standard Tokyo ticker assigned.'
    if retired:
        assert src.day(retired) >= known
        note += f' Superseded on {src.day(retired)}.'
    return {
        'event_id': f'jp_{what}_{code or ("ierae" if channel == "ipo" else "unlisted")}_{on:%Y%m%d}{id_suffix}',
        'family': 'equity', 'asset_class': 'equity', 'ccy': 'JPY',
        'kind': what, 'sign': 0 if retired else signal,
        'date': on, 'known_date': known, 'knowledge': knowledge, 'label': label,
        'amount': shares, 'unit': 'shares' if shares else '', 'scale_basis': 'gross' if shares else 'none',
        'metric_known': src.day(metric or fid) if shares else '',
        'source': src.source(*evidence), 'known_source': src.public(*evidence),
        'filing': fid, 'offer_channel': channel,
        'note': f"TDnet {src.records[fid]['time']} JST. {note}",
        'market': code + '.T' if code and not venue else '',
        'flow_status': 'cancelled' if retired else 'scheduled',
        'revision_date': src.day(retired) if retired else '',
        'revision_source': src.source(retired) if retired else '', **extra,
    }


def distribution(src, t):
    """Keep the placement notice, fixed delivery, and end of holder restrictions distinct."""
    code, opening, pricing = t['target'], t['announcement'], t['confirmation']
    channel, cancel = t['channel'], t['revision']
    intended, actual = t['original_shares'], t['shares']
    when = date.fromisoformat(t['date']) if t['date'] else None
    if opening:
        text = src.check(opening, code)
        if intended:
            assert intended + '株' in text, (code, opening, intended)
        if cancel:
            src.check(cancel, code, '中止')
    # 418A rescheduled its auction after the proposed 22 May distribution
    # was withdrawn. The new 26 May auction uses the same 14 May launch.
    if channel in ('book', 'auction') and opening and pricing != '140120260525547016':
        note = ('Base secondary announced. Excludes overallotment and any concurrent primary issuance.'
                if channel == 'book' else 'Off-auction block announced. Quantity offered, uptake can be lower.')
        # Preserve the initial public event even if a later release withdraws the offer.
        yield event(src, code, 'share_sale', -1, src.day(opening), opening, [], channel,
                    'secondary launch' if channel == 'book' else 'off-auction launch',
                    note, shares=intended, offer_announcement=opening, amount_type='shares offered')
    if not pricing:
        assert channel == 'book' and not when
        return
    terms = src.check(pricing, code, stamp(when))
    if channel == 'auction':
        assert actual + '株' in terms and '立会外分売' in terms
        assert src.day(pricing) < when
        yield event(src, code, 'share_auction', -1, when, pricing, [opening], channel,
                    'off-auction distribution', 'Scheduled fixed-price distribution. Execution and delivery can differ.',
                    shares=actual, metric=pricing, offer_announcement=opening,
                    amount_type='auction shares offered', pricing_or_result=pricing, retired=cancel)
        return
    assert '受渡期日' + stamp(when) in terms, (code, pricing, when)
    if channel == 'book':
        if code in ('268A', '543A'):
            # Global books quote their combined base explicitly. Their standalone
            # price-times-size line refers to the optional extra allocation.
            assert f'合計による当社普通株式{actual}株' in terms
        else:
            m = UNDERWRITTEN.search(terms)
            assert m and Decimal(m[1]) * int(actual) == Decimal(m[2]), (code, actual)
            assert 'オーバーアロットメントによる売出し' not in terms[:m.start()]
        note = 'Secondary delivery, excluding overallotment. Books generally close earlier.'
        foreign = t['overseas']
        if foreign:
            assert int(foreign) <= int(actual)
            if code == '3003':
                assert actual == foreign and '海外売出し' in text
            else:
                assert foreign + '株' in terms and '海外' in terms
            note += ' Offshore distribution identified. Buyer residence and FX conversion unknown.'
        yield event(src, code, 'share_settlement', -1, when, pricing, [opening], channel,
                    'secondary delivery', note, shares=actual, metric=pricing,
                    proxy_share=f'{int(foreign) / int(actual):.10g}' if foreign else '',
                    proxy_known=src.day(pricing) if foreign else '', overseas_shares=foreign,
                    offer_announcement=opening, pricing_or_result=pricing, delivery=when,
                    amount_type='base secondary shares')
    if not t['lock_days']:
        return
    days = int(t['lock_days'])
    unrestricted = when + timedelta(days=days)
    first = jp.executable(unrestricted, 1)
    if first > jp.THROUGH:
        return
    assert '受渡期日から起算して' + str(days) + '日目' in text and 'ロックアップ' in text
    assert '事前' in text
    issuer_only = code in ('1803', '255A')
    subject = 'Issuance restriction' if issuer_only else 'Holder sale restriction'
    note = (f'{subject} through day {days}, delivery counted as day one. '
            'First subsequent session. Subject to waiver and exceptions.')
    note += ' Issuer only.' if issuer_only else ' Remaining shares unknown.'
    if code in ('6143', '428A'):
        note += ' Only the 90-day group. Separate 180-day clause.'
    if code == '543A':
        note += ' Named sellers Daimler Truck and Toyota.'
    if code == '6141':
        # The offering and lockup announcement fixes delivery on the same day as pricing.
        assert src.day(opening) == src.day(pricing)
    yield event(src, code, 'lock_end', 0 if issuer_only else -1, first, pricing, [opening],
                'issuer' if issuer_only else 'holder', subject, note,
                knowledge='rule', offer_announcement=opening, pricing_or_result=pricing,
                delivery=when, lock_days=days, lock_through=unrestricted - timedelta(days=1))


def bilateral(src, t):
    code, fid, shares = t['target'], t['announcement'], t['shares']
    day = date.fromisoformat(t['date'])
    text = src.check(fid, code, '受渡期日' + stamp(day))
    if code == '4258':
        assert '1195000株' in text and '562000株' in text
        assert 1_195_000 + 562_000 == int(shares)
    else:
        assert shares + '株' in text, (code, shares)
    note = 'Negotiated secondary transfer. No broad market distribution inferred.'
    if code == '3765':
        note += ' SON Financial to Sony Music Entertainment. Scheduled, subject to conditions.'
    if code == '184A':
        note += ' Separate from the tender on the same date.'
    knowledge = 'post' if src.day(fid) > day else 'exact'
    support = ['140120260413502359'] if code == '9418' else []
    if support:
        src.check(support[0], code, '上場取引所東コード番号9418')
    if src.day(fid) < day:
        yield event(src, code, 'share_sale', 0, src.day(fid), fid, support, 'block',
                    'bilateral notice', note, shares=shares, metric=fid,
                    amount_type='negotiated shares', offer_announcement=fid, delivery=day)
    yield event(src, code, 'share_settlement', 0, day, fid, support, 'block',
                'bilateral delivery', note, shares=shares, metric=fid,
                knowledge=knowledge, amount_type='negotiated shares', offer_announcement=fid, delivery=day)


def listing(src, t):
    fid, shares = t['announcement'], t['shares']
    delivery = date.fromisoformat(t['date'])
    src.check(fid, '9449', shares + '株', '1190000株', '600000株', '受渡期日' + stamp(delivery))
    note = ('IPO secondary including 1,190,000 sold by the parent. Excludes 600,000 primary shares '
            'and optional overallotment. Subsidiary code unverified.')
    for kind, day in [('share_sale', src.day(fid)), ('share_settlement', delivery)]:
        yield event(src, '', kind, 0, day, fid, [], 'ipo', 'GMO Cybersecurity by Ierae | IPO secondary',
                    note, shares=shares, metric=fid, amount_type='scheduled IPO secondary shares',
                    offer_announcement=fid, delivery=delivery)


def tender(src, t):
    """Third-party tender, distinct from issuer buybacks and legal merger completion."""
    code, offer, result = t['target'], t['announcement'], t['confirmation']
    retirement, support = t['revision'], t['support']
    first, payment = offer or result, date.fromisoformat(t['date'])
    shares, status = t['shares'], t['channel']
    assert src.day(first) < payment
    notice = src.text(first)
    if code == '9163':
        # Image-only. AP97 offer page 7 has the planned count and start of settlement.
        pdf = src.docs / (first + '.pdf')
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == (
            'd21f504d794db5f0215002f2003da31d69aa7b04c1a4881d40911201b08b917a')
        assert shares == '5865217' and payment == date(2027, 2, 9)
    else:
        assert stamp(payment) in notice, (code, payment, first)
        assert re.search(r'決済(?:の)?開始(?:予定)?日', notice)
    if retirement:
        changed = src.check(retirement, code, stamp(payment))
        assert src.day(retirement) < payment and '決済' in changed
    note = 'Third-party tender settlement begins. No exchange order or FX trade implied.'
    if status == 'taken':
        assert result and src.day(result) < payment
        table = src.text(result)
        assert stamp(payment) in table
        assert any(m[2] == shares and int(m[1]) >= int(m[2]) for m in ACCEPTED.finditer(table)), (result, shares)
        metric, basis = result, 'ordinary shares accepted'
        if not offer:
            note += ' Settlement documented by the results notice. Initial timetable unavailable.'
    else:
        assert not result
        metric, basis = support if code in ('2371', '6989') and support else offer, 'planned tender shares'
        if code != '9163' and shares:
            assert re.search(r'(?<![0-9])' + shares + r'\(?株', src.text(metric)), (code, shares)
        note += ' Bid conditional. Acceptance unknown.'
        if code == '2371':
            note += ' Kamgras original target only. Repeated extensions and a competing proposal.'
        if code == '2612':
            assert not shares
            note += ' The minimum acceptance threshold is excluded.'
        if code == '4712':
            note += ' Ordinary shares only. Separate warrants excluded.'
        if code == '9110':
            note += ' Jan 25 alternative only if target requests an extension.'
        if code == '9163':
            note += ' AP97 page 7.'
    yield event(src, code, 'share_tender_settlement', 0, payment, first, [offer, result, support],
                status, 'third-party tender', note, shares=shares, metric=metric,
                knowledge='exact' if offer else 'by', retired=retirement,
                amount_type=basis if shares else '', offer_announcement=offer,
                pricing_or_result=result, delivery=payment)


def exceptions(src):
    # Kawasaki Heavy's issue-only restriction uses the stated reference date,
    # not the deposit date or delivery day.
    fid = '140120260702586607'
    src.check(fid, '7012', '2026年7月31日(当日を含みます。)から起算して180日目')
    lapse = date(2026, 7, 31) + timedelta(days=180)
    yield event(src, '7012', 'lock_end', 0, jp.executable(lapse, 1), fid, [], 'issuer',
                'issuance restriction', 'First session after day 180 from July 31 inclusive. '
                'Issuer covenant, exceptions and underwriter consent apply. No holder block.',
                knowledge='rule', lock_days=180, lock_through=lapse - timedelta(days=1))

    # Accel Mark's six-month holder agreement was released early by consent.
    origin, deposit, waiver = '140120260529554447', '140120260701586465', '140120261022554302'
    src.check(origin, '3624', '払込期日2026年7月2日', '45000000株', '払込期日から起算して6か月間')
    src.check(deposit, '3624', '払込期日2026年7月2日', '45000000株')
    src.check(waiver, '3624', '45000000株', '全部を合意により解除')
    end = date(2027, 1, 2)  # Six calendar months from the subscription payment.
    yield event(src, '3624', 'lock_end', -1, jp.executable(end, 1), origin, [], 'holder',
                'holder restriction', 'Original six-month restriction. Withdrawn by written consent.',
                shares=45_000_000, amount_type='restricted shares', retired=waiver,
                knowledge='rule', lock_through=end - timedelta(days=1))
    yield event(src, '3624', 'lock_end', -1, src.day(waiver), waiver, [origin, deposit], 'holder',
                'holder waiver', 'Full early waiver signed on the disclosure date. No sale required.',
                shares=45_000_000, amount_type='released shares')



def placements(src):
    """Fixed ordinary placements in the forward window. No warrant exercise assumed."""
    # Filing, issuer, day, shares, source context, cash proceeds if stated and notes.
    terms = [
        ('140120261224502959', '7803', '2026-12-28', 4_900_000, 'cross', '',
         'ToSTNeT-1 transfer to SBI. A separate potential 4.5m market purchase has no date.'),
        ('140120261224502959', '7803', '2027-01-12', 4_438_500, 'treasury', 2_343_528_000,
         'Treasury sale to SBI. Separate from the December transfer.'),
        ('140120261224502188', '4967', '2026-12-28', 8_820_702, 'cross', '',
         'NSSK negotiated purchase from holders.'),
        ('140120261102563190', '8628', '2026-12-28', 51_489_700, 'cross', '',
         'Negotiated transfer to Japan Post Bank.'),
        ('140120261211595544', '218A', '2026-12-28', 1_450_000, 'subscription', 1_177_400_000,
         'CVI Investments, Cayman. Immediate common stock only. Warrants excluded.'),
        ('140120261223501508', '4593', '2027-01-12', 25_709_100, 'subscription', 5_090_401_800,
         'Twelve allottees. Eleven overseas registered. Common stock only. Warrants excluded.'),
        ('140120261209594105', '3750', '2026-12-28', 300_000, 'subscription', '',
         'Debt for equity. Receivable contributed in kind.'),
        ('140120261211595332', '4176', '2027-01-08', 392_118, 'treasury', 99_990_090,
         'Private treasury disposal alongside an acquisition.'),
        ('140120261130588591', '3415', '2027-02-01', 1_341_000, 'treasury', '',
         'Shares delivered for an in-kind contribution.'),
        ('140120261109570004', '7231', '2027-02-05', 56_655, 'benefit', '',
         'Employee ownership plan. Maximum, subject to participation.'),
        ('140120261222500887', '3697', '2027-01-22', 158_350, 'benefit', '',
         'Restricted stock unit awards to eight directors.'),
    ]
    for fid, code, scheduled, count, channel, cash, note in terms:
        on = date.fromisoformat(scheduled)
        text = src.check(fid, code, stamp(on), f'{count}株')
        if cash:
            assert f'{cash}円' in text
        evidence = []
        offshore = None
        if code == '8628':
            other = '140120261102563189'
            src.check(other, code, '市場外の相対取引', '51489700株')
            evidence.append(other)
        if code == '4593':
            assert 'アキュメン株式会社8569700株' in text and 'MavenInvestmentPartnersLtd2448500株' in text
            assert all(term in text for term in ('ケイマン諸島', '米国デラウェア州', 'ニューヨーク州法', 'London'))
            offshore = count - 8_569_700
        if code == '218A':
            assert 'CVIInvestments' in text and 'ケイマン諸島法' in text
            offshore = count
        if offshore:
            note += ' Registered allottee locations only. FX funding unknown.'
        kind = 'share_subscription' if channel == 'subscription' else 'share_settlement'
        label = {'cross': 'negotiated transfer', 'subscription': 'private issue',
                 'treasury': 'treasury sale', 'benefit': 'employee or director plan'}[channel]
        # A multi-leg resolution can announce two separate dates, e.g. Bushiroad.
        yield event(src, code, 'share_sale', 0, src.day(fid), fid, evidence, channel, label + ' notice',
                    note, shares=count, amount_type='planned ordinary shares',
                    offer_announcement=fid, delivery=on, issue_yen=cash, id_suffix='_' + channel)
        yield event(src, code, kind, 0, on, fid, evidence, channel, label,
                    note + ' No broad distribution inferred.', shares=count, amount_type='planned ordinary shares',
                    offer_announcement=fid, delivery=on, issue_yen=cash,
                    overseas_shares=offshore or '', proxy_known=src.day(fid) if offshore else '',
                    proxy_share=f'{offshore / count:.10g}' if offshore else '')
    # Sapporo's trustee delivery was revised. Cancel the first event at the
    # disclosure, not as of the original announcement.
    offer, update = '140120261111573436', '140120261216597505'
    src.check(offer, '2501', '492750株', '2026年12月17日')
    src.check(update, '2501', '2026年12月17日', '2027年1月21日')
    for fid, delivery, retired in [(offer, date(2026, 12, 17), update), (update, date(2027, 1, 21), '')]:
        yield event(src, '2501', 'share_settlement', 0, delivery, fid, [offer], 'benefit',
                    'benefit trust delivery', 'Treasury placement into the benefit trust.',
                    shares=492_750, metric=offer, amount_type='planned ordinary shares',
                    offer_announcement=offer, delivery=delivery, retired=retired)


def unlisted_classes(src):
    """Use cash in yen for securities without a verified trading line."""
    def fixed(fid, issuer, suffix, day, amount, kind, label, note, *, correction='', record='', proxy=''):
        rec = src.records[fid]
        assert rec['ticker'] == issuer
        on = date.fromisoformat(day)
        r = event(src, '', kind, 0, on, fid, [correction], 'class',
                  f'{label} | {issuer}' if issuer != '6183' else label, note, id_suffix='_' + issuer + suffix,
                  offer_announcement=fid, delivery=on, record_date=record,
                  proxy_share=proxy, proxy_known=src.day(fid) if proxy else '')
        if amount:
            r.update(amount=amount, amount_type='declared gross yen', unit='JPY', scale_basis='gross',
                     metric_known=src.day(correction or fid))
        return r

    # Three classes, each separately authorised. Do not pool fungibility.
    fid = '140120261110572083'
    for series, cap, shares in [('2', 6_000_000_000, 1_500_000), ('6', 6_091_005_900, 301_000),
                                ('7', 244_918_055, 483)]:
        src.check(fid, '8337', '2027年1月12日', f'{cap}円', f'{shares}株')
        yield fixed(fid, '8337', '_' + series, '2027-01-12', cap, 'preferred_redemption',
                    src.records[fid]['company'] + ' preferred class ' + series,
                    f'Negotiated repurchase ceiling for {shares:,} preferred shares. No common-stock order.')

    fid, correction = '140120261113580331', '140120261214595768'
    src.check(fid, '7522', '2027年1月6日', '120株')
    src.check(correction, '7522', '12387999213.00円')
    yield fixed(fid, '7522', '', '2027-01-06', 12_387_999_213, 'preferred_redemption',
                'Watami class A', '120 shares. Conditional on the common tender. Corrected Dec 14.',
                correction=correction)

    fid = '140120261130588384'
    src.check(fid, '141A', '2027年2月8日', '100000株', '36800000000円',
              'CrimsonWhiteInvestmentPte.Ltd.', 'Singapore')
    yield fixed(fid, '141A', '', '2027-02-08', 36_800_000_000, 'preferred_subscription',
                src.records[fid]['company'] + ' class A',
                '100,000 shares to GIC affiliate Crimson White in Singapore. Subject to vote and conditions. '
                'Registered allottee only. No financing currency inferred.', proxy=1)

    fid = '140120261125585884'
    src.check(fid, '6183', '2027年2月1日', '2027年2月2日', '19442420株', '6700百万円')
    yield fixed(fid, '6183', '', '2027-02-01', 6_700_000_000, 'share_subscription',
                'Fuji Soft Service Bureau | class A',
                '19,442,420 class A shares. Conditional control transaction. 6183 is the subscriber.')
    yield fixed(fid, '6183', '', '2027-02-02', '', 'buyback_payment',
                'Fuji Soft Service Bureau | ordinary',
                'Conditional repurchase from Fuji Soft. Subscriber 6183 would own all votes. No listed line.')

    fid = '140120261209594054'
    src.check(fid, '7640', '2026年10月31日', '3024千円', '2027年1月29日')
    yield fixed(fid, '7640', '', '2027-01-29', 3_024_000, 'preferred_distribution',
                'Top Culture class B', 'Gross declared dividend, effective day. Oct 31 record.',
                record='2026-10-31')
    fid = '140120260608565157'
    t = src.check(fid, '3350', '2026年12月31日', '289222500円', '867667500円')
    # pdftotext emits the year headings on their own row above effective dates.
    assert '7月15日10月15日1月15日' in t
    for record, day in [('2026-06-30', '2026-07-15'), ('2026-09-30', '2026-10-15'),
                        ('2026-12-31', '2027-01-15')]:
        yield fixed(fid, '3350', '', day, 289_222_500, 'preferred_distribution',
                    'Metaplanet class B', f'Gross declared dividend, effective day. {record} record.',
                    record=record)
        yield fixed(fid, '3350', '', record, '', 'preferred_record',
                    'Metaplanet class B', f'Record date only. Distribution effective {day}.', record=record)



def earlier_placements(src, t):
    """Historical corporate placements with both a count and a dated subscription."""
    fid, code = t['announcement'], t['target']
    when, channel = date.fromisoformat(t['date']), t['channel']
    original, confirmed = t['original_shares'], t['shares']
    change, retired = t['confirmation'], t['revision']
    notice = src.check(fid, code, stamp(when))
    if code == '9250' and when == date(2026, 11, 26):
        assert all(f'発行新株式数普通株式{n}株' in notice for n in (99_400, 551_800))
        assert int(original) == 99_400 + 551_800
    else:
        assert confirmed + '株' in src.check(change or fid, code, stamp(when))
        if original:
            assert original + '株' in notice
    if change:
        assert src.day(fid) <= src.day(change) < when
    if retired:
        assert src.records[retired]['ticker'] == code and src.day(retired) <= when
        assert re.search('中止|失権|変更|訂正|2026年2月18日', src.text(retired))
    kind, title = ('share_subscription', 'private issue') if channel == 'subscription' else (
        'share_settlement', 'treasury sale')
    note = ('Common shares only. Announced amount. A private placement or staff allocation '
            'can be partly unfilled and creates no automatic exchange order.')
    if code == '9621':
        note += ' Statutory payment date is a Tokyo holiday.'
    if code == '9250' and when == date(2026, 11, 26):
        note += ' Two simultaneous common subscriptions.'
    if original:
        yield event(src, code, 'share_sale', 0, src.day(fid), fid, [], channel, title + ' notice',
                    note, shares=original, amount_type='planned ordinary shares',
                    offer_announcement=fid, delivery=when, id_suffix='_' + channel)
    yield event(src, code, kind, 0, when, fid, [change, t['support']], channel, title, note,
                shares=confirmed, metric=change or fid, amount_type='planned ordinary shares',
                offer_announcement=fid, pricing_or_result=change, delivery=when,
                id_suffix='_' + channel, retired=retired)


def taiwan_placement(src):
    """A Japanese subscriber buying an offshore issuer. Do not use the parent ticker."""
    fid = '140120260325588489'
    src.check(fid, '285A', 'NanyaTechnologyCorporation', '2026年4月8日', '70000000株',
              '15673000000台湾ドル')
    day = date(2026, 4, 8)
    master = 'https://www.twse.com.tw/rwd/zh/fund/MI_QFIIS?date=20260324&selectType=ALLBUT0999&response=json'
    for kind, on in [('share_sale', src.day(fid)), ('share_subscription', day)]:
        record = event(src, '', kind, 0, on, fid, [], 'subscription', 'Nanya Technology | 2408',
                       'Kioxia pledged TWD 15,673,000,000 for the disclosed subscription. '
                       'Supply agreement concurrent. Buyer registered in Japan. No FX ticket observed.',
                       shares=70_000_000, amount_type='planned ordinary shares', offer_announcement=fid,
                       delivery=day, proxy_share=1, proxy_known=src.day(fid), overseas_shares=70_000_000,
                       id_suffix='_nanya')
        record.update(market='2408.TW', ccy='TWD', source=record['source'] + '|' + master)
        yield record


def generate(src):
    with (jp.OUT / 'indices_offers_terms.csv').open(encoding='utf-8') as fp:
        for t in csv.DictReader(fp):
            channel = t['channel']
            if channel in ('book', 'lock', 'auction'):
                yield from distribution(src, t)
            elif channel in ('bid', 'taken'):
                yield from tender(src, t)
            elif channel in ('subscription', 'treasury'):
                yield from earlier_placements(src, t)
            elif channel == 'block':
                yield from bilateral(src, t)
            else:
                assert channel == 'ipo'
                yield from listing(src, t)
    yield from exceptions(src)
    yield from placements(src)
    yield from unlisted_classes(src)
    yield from taiwan_placement(src)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('--documents', type=Path)
    args = parser.parse_args()
    src = Filings(args.cache, args.documents)
    records = sorted(generate(src), key=lambda r: (r['date'], r['event_id']))
    duplicates = [x for x, n in Counter(r['event_id'] for r in records).items() if n > 1]
    assert not duplicates, duplicates
    jp.write(jp.OUT / 'indices_offers.csv', records, COLUMNS)
    print('Scheduled and retired', Counter((r['kind'], r['flow_status']) for r in records))
    print('Upcoming', Counter(r['kind'] for r in records if r['date'] >= jp.FROM and r['flow_status'] != 'cancelled'))


if __name__ == '__main__':
    main()
