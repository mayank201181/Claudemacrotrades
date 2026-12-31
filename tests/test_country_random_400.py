"""India's statistics gateway refuses valid requests at random (HTTP 400): both fetchers ask again, for that host only."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'countries'), str(ROOT / 'countries' / 'mod')]
import fetch_all
import pub35_aux
import requests

INDIA = 'https://api.mospi.gov.in/api/nas/getNASData?x=1'


def reply(code, body=b'{}', url=INDIA):
    r = requests.Response()
    r.status_code, r._content, r.url = code, body, url
    return r


class Random400(unittest.TestCase):
    def ask_aux(self, replies, url=INDIA):
        pub35_aux._recent.clear()
        with mock.patch.object(pub35_aux.requests.Session, 'request', side_effect=replies) as call, \
                mock.patch.object(pub35_aux.time, 'sleep'):
            try:
                return pub35_aux.request('GET', url), call.call_count
            except Exception as exc:
                return exc, call.call_count

    def ask_main(self, replies, url=INDIA):
        with mock.patch.object(fetch_all.requests.Session, 'request', side_effect=replies) as call, \
                mock.patch.object(fetch_all, 'sleep'):
            return fetch_all.request_body(('GET', url, '{}', 'null'))[1]['http'], call.call_count

    def test_reader_requests(self):
        self.assertEqual(self.ask_aux([reply(400)] * 9 + [reply(200, b'ok')]), (b'ok', 10))
        got, n = self.ask_aux([reply(400)] * 40)
        self.assertIsInstance(got, Exception)
        self.assertEqual(n, 16)

    def test_reader_other_errors_keep_three_tries(self):
        self.assertEqual(self.ask_aux([reply(503)] * 9)[1], 3)
        self.assertEqual(self.ask_aux([requests.ConnectionError('x')] * 9)[1], 3)
        self.assertEqual(self.ask_aux([reply(400)] * 9, 'https://other.example/a')[1], 1)

    def test_main_requests(self):
        self.assertEqual(self.ask_main([reply(400)] * 4 + [reply(200)]), (200, 5))
        self.assertEqual(self.ask_main([reply(400)] * 9), (400, 6))
        self.assertEqual(self.ask_main([reply(400)] * 9, 'https://other.example/a'), (400, 1))


if __name__ == '__main__':
    unittest.main()
