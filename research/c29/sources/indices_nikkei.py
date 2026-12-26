"""Nikkei index membership, neutral adjustments and announcement dates.

The four fields transcribed from the issuer below are the index-effective day,
dated notice, deleted securities and added securities. The separate dates of
holding-company substitutions often matter. Do not join those by company name.
"""
from collections import Counter
from datetime import date, datetime
import re
import subprocess

import QuantLib as ql


BASE = 'https://indexes.nikkei.co.jp/nkave/archives/'
HISTORY = BASE + 'file/history_of_nikkei_stock_average_component_changes_en.pdf'
NEWS = BASE + 'news/'
# Effective, notice (default E_1), out, in. The default was the English release.
NK225 = """
20261001 20260904 4902,543A,7004 5016,6525,9697
20260401 20260305 6674,6952,7205 285A,543A,7532
20251105 20251027 6594 4062
20251001 20250908 7762 3697
20250704 20250620 9613 6963
20250401 20250305 9301 6532
20241001 20240904 3863,4631 4307,7453
20240401 20240304 2531,5232,5541 3092,6146,6526
20231002 20230904 5202,7003,8628 4385,6920,9843
20230403 20230303 3101,5703,5707 4661,6723,9201
20221004 20220905 1333 5831
20221003 20220905 3103,6703 6273,7741
20220929 20220905 8355 6594
20220404 20220301 8303 8591
20220105 20211203 - 9147
20211229 20211203 9062 -
20211001 20210906 3105,5901,9412 6861,6981,7974
20201202 20201118 9437 6753
20201029 20201022 8028 3659
20201001 20200901 4272 9434
20200729 20200715 8729 8697
20191001 20190904 9681 2413
20190801 20190710 6366 7832
20190327 20190312 5002 5019
20190318 20190308 6773 6645
20181226 20181211 5413 4631
20181001 20180905 5715 4751
20171002 20170905 3865,6508 6098,6178
20170801 20170710 6502 6724
20170124 20170106 6767 4578
20161003 20160906 4041 4755
20160829 20160802 8270 8028
20160801 20160712 6753 7272
20160404 20160311 - 7186
20160329 20160311 8332 -
20151001 20150904 3110,8803 1808,2432
20140402 20140311 - 1333
20140327 20140311 1334 -
20131002 20130906 3864 3289
20130926 20130906 8815 6988
20130402 20130312 - 3863
20130327 20130312 3893 -
20121002 20120907 - 5413,5703
20120926 20120907 5405,5407,5701 4043
20110928 20110804 9737 6113
20110829 20110804 8404,8606 8304,8729
20110329 20110308 6764,6991,8403 6506,7735,8750
20101001 20100906 6796 8804
20100928 20100906 3404 5214
20100402 20100309 - 5020,8630
20100329 20100309 5001,5016,8755 5407
20100122 20100119 - 9022
20100120 20100119 9205 -
20090402 20090310 - 2269
20090326 20090310 2202,2261 1334
20081001 20080908 1861,4045 5541,6305
20080728 20080714 8583 8628
20080402 20080311 - 3099,8725
20080326 20080311 2779,8238,8752 8270
20080128 20080118 - 8354
20080123 20080110 8603 -
20071001 20070907 2602,7231 3086,3436
20070403 20070315 - 9412
20070327 20070315 4795 -
20061002 20060905 2001,9605 8815,9602
20060404 20060315 - 1605
20060328 20060315 1601,8003 8015
20051004 20050905 2201 4188
20050929 20050905 - 4568
20050927 20050905 4010,8307 8795
20050921 20050905 4501,4505 4795,8303
20050902 20050812 - 3382
20050826 20050812 8264,8183 9983
20050517 20050512 - 4183
20050513 20050512 3102 -
20050328 20050315 4511,8232 4519,4689
20041001 20040907 2536,6474,7102 2282,4324,9984
20040402 20040316 - 6674
20040326 20040316 6933 -
20031001 20030909 1885 9766
20030930 20030909 - 1721
20030925 20030909 1837 1963
20030922 20030909 1947 -
20030902 20030819 - 2779
20030826 20030819 8231 -
20030402 20030314 - 2768
20030326 20030314 8063 -
20030313 20030225 - 8411
20030306 20030225 8305 -
20021203 20021119 - 8316
20021126 20021119 8318 -
20021002 20020905 1301,1805 9737,9205
20020927 20020905 - 5016,5411
20020925 20020905 6781,9201 -
20020919 20020905 5014,5403,5404 4704,7733,8238
20020911 20020905 - 8309
20020906 20020905 1806 -
20020402 20020319 - 8766
20020326 20020319 8751 -
20020306 - - 1947
20020304 - 1804 -
20020227 20020222 - 8331
20020225 20020215 8322 -
20011212 20011127 - 8308
20011207 20011206 1886 6367
20011205 20011127 8319 -
20011128 20011127J_3 6011 8830
20011001 20010911 6310,9006 1928,4511
20010925 20010911 8753 9021
20010403 20010309 - 8306,8307
20010330 20010309 - 3893
20010327 20010309 8314,8315,8320,8321,8402,8407 8233,8253,9064
20010323 20010309 3863 9201
20001002 20000908J_1 1815,8511 8305,9735
20000926 20000908J_1 9431 6770
20000922 20000908J_1 8302,8311,8317 8332,8407,8606
20000703 20000626J_1 5005 4911
20000424 20000415E_3 1331,1501,1503,2108,2601,3104,3403,4022,4064,4092,4201,4401,4403,5105,5302,5331,5351,5479,5480,5563,5632,5721,5805,5981,6461,8061,8088,8236,9065,9302 2914,4452,4505,4523,4543,6762,6767,6781,6857,6952,6954,6971,6976,6991,7211,7270,8035,8183,8264,8267,8302,8319,8321,8355,8403,8404,8753,9020,9433,9437
20000328 20000321_E 8401 8601
"""
RETURN40 = """
20270113 20261225 3086,6532,6702,7733,7832,9064,9735 1808,3407,4042,4183,5233,6770,6971
20260709 20260623 2269,2502,2768,2871,4063,4507,6981,8002,8031,8233,9147 2002,2282,3402,3659,4704,6532,6702,6841,6988,7733,7832,9021
20260401 20260305E_5 6952 -
20260114 20251225 6103,6988,8001,8252 2502,3086,3382,4689,9201
"""
SPLITS = {'6305': (3, '225 and 500'), '6465': (2, '500'), '6856': (5, '500'),
          '9104': (3, '225 and 500')}


def extract(path):
    return subprocess.check_output(['pdftotext', '-layout', str(path), '-']).decode()


def verify_history(cache, get):
    """Compare all effective days and code counts against the successive pages."""
    file = cache / 'history.pdf'
    get(HISTORY, file)
    s = extract(file)
    dates, codes = [], []
    for line in s.splitlines():
        if '©' in line or 'Update:' in line:
            continue
        found = re.match(r'^\s*([A-Z][a-z]{2}/\d{1,2}/\d{4})\s*', line)
        if found:
            stamp = datetime.strptime(found[1], '%b/%d/%Y').strftime('%Y%m%d')
            dates.append(stamp)
            line = line[found.end():]
        codes += re.findall(r'(?<!\S)([1-9]\d{2}[\dA])(?=\s|$)', line)
        if dates and dates[-1] == '20000328':
            break
    assert dates == [row.split()[0] for row in NK225.strip().splitlines()]
    assert Counter(codes) == Counter(re.findall(r'\b[1-9]\d{2}[\dA]\b', NK225))


def nikkei(cache, index_row, get):
    cache = cache / 'nik'
    verify_history(cache, get)
    events, shares = [], []
    japan = ql.Japan()
    for name, label, rows in [
            ('nk225', 'Nikkei 225', NK225),
            ('nkshr', 'Nikkei 225 Shareholder Return Stock 40', RETURN40)]:
        for line in rows.strip().splitlines():
            eff, notice, deletions, additions = line.split()
            effective = date.fromisoformat(eff)
            auction = date.fromisoformat(japan.advance(ql.Date.from_date(effective), -1, ql.Days).ISO())
            reason = ''
            if notice == '-':
                known, knowledge, url = date(2026, 10, 1), 'post', HISTORY
                reason = ' No contemporaneous notice verified.'
            else:
                known, knowledge = date.fromisoformat(notice[:8]), 'exact'
                # Nikkei's 2017 PDF name differs from its dateline.
                ident = '21070905E_1' if notice == '20170905' else notice + ('E_1' if len(notice) == 8 else '')
                url = NEWS + ident + '.pdf'
                file = cache / (ident + '.pdf')
                get(url, file)
                body = extract(file)
                if notice == '20000415E_3':
                    url += '|' + NEWS + '20000415E_1.pdf'
                if eff in ('20020225', '20080123'):
                    reason = ' Conditional delisting notice.'
                if eff == '20260401' and name == 'nk225':
                    reason = ' 7205 last traded 27 March. 543A first listed 1 April.'
                if len(body.strip()) > 200 and 'J_' not in ident:
                    for code in re.findall(r'\b[1-9]\d{2}[\dA]\b', deletions + ' ' + additions):
                        assert code in body, (code, ident)
            event = index_row(name + '_' + eff, 'JPY', 0, auction, known, label,
                              HISTORY if name == 'nk225' else url,
                              f'Effective {effective}. Prior Tokyo exchange session. '
                              'Stock substitutions imply no stated net JPY amount.' + reason,
                              knowledge, url)
            events.append(event)
            for sign, codes in [(1, additions), (-1, deletions)]:
                if codes == '-':
                    continue
                for code in codes.split(','):
                    shares.append(dict(event_id=event['event_id'] + '_' + code,
                                       review_id=event['event_id'], label=label, date=auction,
                                       known_date=known, knowledge=knowledge, ticker=code + '.T',
                                       sign=sign, effective_open=effective, source=event['source'],
                                       known_source=url, note=('Addition' if sign > 0 else 'Deletion')
                                       + '.' + reason))
    urls = []
    for n in (1, 2):
        ident = f'20261215E_{n}.pdf'
        urls.append(NEWS + ident)
        get(urls[-1], cache / ident)
        body = extract(cache / ident)
        for code, (factor, membership) in SPLITS.items():
            if n == 2 or '225' in membership:
                assert re.search(code + rf'[^\n]*1 to {factor} stock split', body)
    url = '|'.join(urls)
    ex = date(2026, 12, 29)
    label = 'Nikkei 225 and 500 price adjustment factors'
    split = index_row('nk_split_20261229', 'JPY', 0, ex, date(2026, 12, 15), label, url,
                      'Ex-day. 6305 and 9104 split 3 for 1, 6465 2 for 1 and 6856 5 for 1. '
                      'Neutral factor changes only.')
    events.append(split)
    for code, (factor, membership) in SPLITS.items():
        shares.append(dict(event_id=split['event_id'] + '_' + code, review_id=split['event_id'],
                           label=label, date=ex, known_date=split['known_date'], knowledge='exact',
                           ticker=code + '.T', sign=0, effective_open=ex, source=url, known_source=url,
                           note=f'Nikkei {membership}. Neutral {factor} for 1 adjustment on ex-day.'))
    assert len({r['event_id'] for r in shares}) == len(shares)
    return events, sorted(shares, key=lambda r: (r['date'], r['event_id']))
