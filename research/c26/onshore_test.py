"""Offline format, clock and calendar checks for local admissions."""
import base64
from io import BytesIO
import json
import tarfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import onshore as src


def bok_file():
    return pd.DataFrame({
        '통계표': ['3.1.1.3. series'] * 5,
        '계정항목': [*src.KRW_FIELDS, '원/달러(종가 02:00)'],
        '단위': ['원 '] * 5, '변환': ['원자료'] * 5,
        '2022.5.3': ['1,000', '1,200', '900', '1,100', '1,150'],
        '2022.5.4': [None] * 5,
    })


def archive(items):
    """Build a synthetic two-publisher news archive wholly in memory."""
    blob = BytesIO()
    with tarfile.open(fileobj=blob, mode='w:gz') as tar:
        for (outlet, date), entries in items.items():
            data = json.dumps(entries).encode()
            member = tarfile.TarInfo(f'test/news-{outlet}/{date}#{outlet}.json')
            member.size = len(data)
            tar.addfile(member, BytesIO(data))
    return blob.getvalue()


class OnshoreData(unittest.TestCase):
    def test_twd_dispatch_clock_direction_and_conflicts(self):
        closes = pd.Series([32., 31.8, 32., 32.1, 32.2], index=pd.bdate_range('2024-05-03', periods=5))
        daily = {'media': '經濟日報', 'title': '新台幣開盤升5分 為31.95元', 'time': '2024-05-06 09:03'}
        wire = {'media': '中央社', 'content': '台北外匯市場新台幣兌美元今天以31.950元開盤，升5分',
                'time': '2024-05-06 09:10:01'}
        items = {
            ('udn', '2024-05-06'): [daily, daily, dict(daily, time='2024-05-07 09:00')],
            ('yf', '2024-05-06'): [wire],
            ('udn', '2024-05-07'): [dict(daily, title='新台幣開盤貶2角 為32元', time='2024-05-07 09:05')],
            ('udn', '2024-05-08'): [dict(daily, title='新台幣開盤持平 為32元', time='2024-05-08 09:05')],
            ('udn', '2024-05-09'): [dict(daily, time='2024-05-09 10:00'),
                                    dict(daily, time='2024-05-09 09:20', media='other')],
        }
        opens, checks = src.twd_opens(archive(items), closes)
        self.assertEqual(opens.tolist(), [31.95, 32., 32.])
        self.assertEqual(checks.economic_daily.tolist(), [2, 1, 1])
        self.assertEqual(checks.central_news_agency.tolist(), [1, 0, 0])
        self.assertEqual(checks.last_taipei.iloc[0], '09:10')
        self.assertNotIn('open', checks.columns)
        with self.assertRaisesRegex(ValueError, 'prior-close'):
            src.twd_opens(archive(items), closes + 1)
        # Two outlets can both imply the same prior close yet dispute the open.
        wire['content'] = '台北外匯市場新台幣兌美元匯率今天以31.96元開盤，升4分'
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            src.twd_opens(archive(items), closes)

    def test_india_reference_only_and_inverted_labels(self):
        dates = pd.to_datetime(['2010-01-11', '2010-01-12', '2010-01-13', '2010-01-14',
                                '2010-01-15', '2010-01-16'])
        data = pd.DataFrame({
            'Interbank Open Rate': [35, 52, 51, ' -', 50, 52],
            'Interbank High Rate': [30, 50, 48, ' -', 49, 50],
            'Interbank Low Rate': [50, 54, 50, ' -', '-', 54],
            'Interbank Close Rate': [36, 51, 49, ' -', 50, 52],
            'RBI Reference Rate': [45, 52, 48, 53, 50, 51],
        }, index=dates)
        check = pd.Series([45, 52, 48, 53, 50], index=dates[:-1])
        actual = src.india_candles(data, check, 5)
        self.assertTrue(actual.index.equals(dates[:-1]))
        self.assertTrue(actual.iloc[0].isna().all())
        self.assertEqual(actual.iloc[1].tolist(), [52, 54, 50, 51])
        self.assertTrue(np.isnan(actual.iloc[2].open))
        self.assertTrue(actual.iloc[3].isna().all())  # reference cannot stand in for close
        self.assertTrue(np.isnan(actual.iloc[4].open))
        with self.assertRaises(ValueError):
            src.india_candles(data, check.shift(1), 5)

    def test_cbc_working_saturday_and_verified_cut(self):
        doc = {'meta': {'filename': 'BP01D01.px', 'sender': '中央銀行',
                        'note': '台灣當日時間16:00各通貨銀行間即期交易的即時匯率'},
               'data': {'structure': {'Table1': [{'data': k + '/USD'} for k in
                                                 ['NTD', 'IDR', 'MYR', 'PHP']]},
                        'dataSets': [['20240503', 30, 15000, 4, 50],
                                     ['20240504', 31, 15000, 4, 50],
                                     ['20240505', 40, 15000, 4, 50],
                                     ['20240507', 32, 15000, 4, 50]]}}

        def response():
            return b'string: !binary |-\n  ' + base64.b64encode(json.dumps(doc).encode()) + b'\n  recorded_at:'

        marks = src.cbc_rates(response())
        days = pd.bdate_range('2024-05-03', '2024-05-07')
        local = src.sessions_frame(marks.TWD.to_frame('close'), days)
        self.assertEqual(local.close.dropna().tolist(), [30, 31, 32])
        self.assertEqual(local.missing.tolist(), [0, 0, 1, 0])
        self.assertTrue(local.open.isna().all())
        regional = src.sessions_frame(marks.PHP.to_frame('close'), days, domestic=False)
        self.assertTrue(regional.index.equals(days))
        self.assertTrue(np.isnan(regional.close.iloc[1]))
        doc['meta']['note'] = '17:00'
        with self.assertRaises(ValueError):
            src.cbc_rates(response())

    def test_bnm_published_mid_and_no_counter_substitution(self):
        meta = {'cite': {'author': 'Bank Negara Malaysia', 'title': 'Daily Exchange Rates (0900)'},
                'methodology': 'Kuala Lumpur Interbank Foreign Exchange Market, ringgit per 1 unit of foreign currency',
                'download': {'csv': {'n_rows': 3}}}
        data = pd.DataFrame({'date': ['2024-05-06'] * 3,
                             'rate_type': ['buying', 'middle', 'selling'],
                             'USD': [4, 4.2, 4.5], 'PHP': [.07, .08, .09],
                             'TWD': [.12, .15, .13], 'IDR': [1, np.nan, 2],
                             'vintaj_hingga': [pd.NaT] * 3})
        marks = src.kl_rates(data, meta, '0900').iloc[0]
        self.assertEqual(marks.USD, 4.2)
        self.assertTrue(np.isnan(marks.IDR) and np.isnan(marks.TWD))
        for stamp in ('1130', '1700'):
            with self.assertRaises(ValueError):
                src.kl_rates(data, meta, stamp)

    def test_bnm_peg_and_same_hour_cross(self):
        dates = pd.to_datetime(['2005-07-21', '2005-07-22', '2007-03-23',
                                '2007-03-26', '2007-03-27', '2007-03-28'])
        fields = {'open': pd.DataFrame({'USD': 4.0, 'PHP': .08}, index=dates),
                  'close': pd.DataFrame({'USD': 4.2, 'PHP': .07}, index=dates)}
        fields['close'].loc[dates[4], 'USD'] = np.nan
        fields['open'].loc[dates[5], 'PHP'] = np.nan
        direct = src.kl_tape(fields, 'MYR', dates)
        self.assertTrue(direct.index.equals(dates[1:]))
        cross = src.kl_tape(fields, 'PHP', dates)
        self.assertTrue(cross.index.equals(dates[3:]))
        self.assertAlmostEqual(cross.open.iloc[0], 50.)
        self.assertAlmostEqual(cross.close.iloc[0], 60.)
        self.assertTrue(np.isnan(cross.close.iloc[1]))
        self.assertTrue(np.isnan(cross.open.iloc[2]))
        self.assertEqual(cross.usable.tolist(), [1, 0, 0])
        self.assertTrue(cross.high.isna().all() and cross.low.isna().all())

    def test_regular_domestic_close_is_separate(self):
        raw = bok_file()
        data = src.korea_candles(raw.to_csv(index=False).encode('utf-8-sig'))
        self.assertEqual(data.iloc[0].tolist(), [1000, 1200, 900, 1100])
        self.assertEqual(len(data), 1)
        raw.iloc[3, 1] = '원/달러(종가 02:00)'
        with self.assertRaises(ValueError):
            src.korea_candles(raw.to_csv(index=False).encode())

    def test_no_extension_open_or_filled_gap(self):
        dates = pd.bdate_range('2024-05-06', periods=5)
        bars = pd.DataFrame([[5, 6, 4, 5], [7, 6, 4, 5], [6, 6, 4, 4]],
                            columns=src.FIELDS, index=dates[[0, 1, 3]])
        tail = pd.DataFrame({'close': [4, 3]}, index=dates[-2:])
        data = src.local_tape(bars, tail, dates[1:], 1)
        self.assertTrue(data.index.equals(dates))
        self.assertEqual(data.missing.tolist(), [0, 0, 1, 0, 0])
        self.assertEqual(data.usable.tolist(), [1, 0, 0, 1, 0])
        self.assertTrue(np.isnan(data.close.iloc[2]))
        self.assertTrue(np.isnan(data.open.iloc[-1]))
        self.assertEqual(data.close.iloc[-1], 3)
        tail.iloc[0, 0] = 7
        with self.assertRaises(ValueError):
            src.local_tape(bars, tail, dates, 1)

    def test_verify_labeled_item(self):
        meta = [dict(series_id='731Y003', stat_code='731Y003', cycle='D',
                     unit='원', item_code1='0000003')]
        doc = dict(StatisticSearch={'row': [dict(STAT_CODE='731Y003', ITEM_CODE1='0000003',
                                                 ITEM_NAME1=src.KRW_FIELDS[-1], UNIT_NAME='원')]})
        data = dict(s='731Y003', f='D', h=[['20240506', 10]])
        self.assertEqual(src.korea_closes(data, meta, doc).close.iloc[0], 10)
        doc['StatisticSearch']['row'][0]['ITEM_NAME1'] = '원/달러(종가 02:00)'
        with self.assertRaises(ValueError):
            src.korea_closes(data, meta, doc)

    def test_change_at_source_stops(self):
        with patch.object(src, 'get', return_value=b'changed content'):
            with self.assertRaises(ValueError):
                src.pinned(src.KOREA)


if __name__ == '__main__':
    unittest.main()
