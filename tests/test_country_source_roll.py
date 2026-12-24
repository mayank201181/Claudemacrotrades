"""Bank Indonesia's Indonesian-language schedule and NBS releases that have left page 1 of the list (24 Dec 2026)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'countries' / 'mod'))
import asia
import markets


def schedule(*rows):
    return ('<table>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows) + '</table>').encode()


class IndonesiaSchedule(unittest.TestCase):
    BODY = schedule(('No.', 'Bulan', 'Waktu'), ('1.', 'Januari*', 'Selasa-Rabu, 19-20 Januari 2027'),
                    ('5.', 'Mei', 'Selasa-Rabu, 25-26 Mei 2027'), ('8.', 'Agustus', 'Rabu-Kamis, 18-19 Agustus 2027'),
                    ('10.', 'Oktober**', 'Selasa-Rabu, 19-20 Oktober 2027'), ('12.', 'Desember', 'Selasa-Rabu, 14-15 Desember 2027'))

    def test_next_meeting(self):
        for today, want in (('2026-12-24', '2027-01-20'), ('2027-01-21', '2027-05-26'), ('2027-05-27', '2027-08-19'),
                            ('2027-08-20', '2027-10-20'), ('2027-10-21', '2027-12-15')):
            self.assertEqual(markets.calendar_dates(self.BODY, {'code': 'ID', 'as_of': today}), [(today, want)])

    def test_english_schedule_still_reads(self):
        body = schedule(('1.', 'October', 'Tuesday-Wednesday, 20-21 October 2026'))
        self.assertEqual(markets.calendar_dates(body, {'code': 'ID', 'as_of': '2026-10-01'}), [('2026-10-01', '2026-10-21')])


class NbsList(unittest.TestCase):
    ROW = {'params': {'kind': 'nbs', 'match': 'Purchasing Managers'}, 'url': 'https://www.stats.gov.cn/english/PressRelease/'}
    HIT = b'<a href="./202612/t20261201_1.html">Purchasing Managers\xe2\x80\x99 Index for November 2026</a>'

    def setUp(self):
        asia.later_page.cache_clear()
        self.addCleanup(asia.later_page.cache_clear)

    def test_first_page_needs_no_request(self):
        with mock.patch.object(asia, 'request') as request:
            self.assertTrue(asia.discover(self.HIT, self.ROW).endswith('/202612/t20261201_1.html'))
        request.assert_not_called()

    def test_second_page(self):
        with mock.patch.object(asia, 'request', return_value=self.HIT) as request:
            self.assertEqual(asia.discover(b'', self.ROW), self.ROW['url'] + '202612/t20261201_1.html')
        request.assert_called_once_with('GET', self.ROW['url'] + 'index_1.html')

    def test_absent_everywhere(self):
        with mock.patch.object(asia, 'request', return_value=b'') as request:
            with self.assertRaisesRegex(ValueError, 'No matching release'):
                asia.discover(b'', self.ROW)
        self.assertEqual(request.call_count, 2)


if __name__ == '__main__':
    unittest.main()
