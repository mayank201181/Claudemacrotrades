"""An ASP.NET error-page redirect is asked again; it is never read as the publisher's report."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'countries' / 'mod'))
import pub35_aux
import rootseries

URL = 'https://publisher.example/report.aspx?reportID=1'


class Reply:
    status_code = 200
    url = URL

    def __init__(self, content=b'', location=None):
        self.content = content
        self.is_redirect = bool(location)
        self.headers = {'Location': location} if location else {}
        if location:
            self.status_code = 302

    def raise_for_status(self):
        pass


ERROR = '/Error.aspx?aspxerrorpath=/report.aspx'


class ErrorPage(unittest.TestCase):
    def ask(self, replies, data, **more):
        pub35_aux._recent.clear()
        with mock.patch.object(pub35_aux.requests.Session, 'request', side_effect=replies) as call, \
                mock.patch.object(pub35_aux.time, 'sleep'):
            return pub35_aux.request('POST', URL, data=data, **more), call

    def test_the_form_is_posted_again(self):
        body, call = self.ask([Reply(location=ERROR), Reply(b'report')], {'a': '1'})
        self.assertEqual(body, b'report')
        self.assertEqual([c.args[:2] for c in call.call_args_list], [('POST', URL)] * 2)
        self.assertEqual(call.call_args.kwargs['data'], {'a': '1'})

    def test_the_form_is_read_again_on_the_same_connection(self):
        page = Reply(b'<form>')
        with mock.patch.object(pub35_aux.requests.Session, 'get', return_value=page) as get:
            body, call = self.ask([Reply(location=ERROR), Reply(b'report')], {'a': '3'},
                                  form=lambda b: (URL + '&again=1', {'state': b.decode()}))
        self.assertEqual(body, b'report')
        self.assertEqual(get.call_args.args, (URL,))
        self.assertEqual(call.call_args.args[:2], ('POST', URL + '&again=1'))
        self.assertEqual(call.call_args.kwargs['data'], {'state': '<form>'})

    def test_a_lasting_error_is_a_failure(self):
        with self.assertRaisesRegex(ValueError, 'error page'):
            self.ask([Reply(location=ERROR)] * 8, {'a': '2'})

    def test_a_silent_host_is_given_up_after_two_lines(self):
        self.addCleanup(pub35_aux._silent.clear)
        slow = [pub35_aux.requests.Timeout('read timed out')] * 3
        for form in ({'b': '1'}, {'b': '2'}):
            with self.assertRaises(pub35_aux.requests.Timeout):
                self.ask(slow, form)
        with self.assertRaisesRegex(pub35_aux.requests.Timeout, 'earlier in this run'):
            self.ask([Reply(b'report')], {'b': '3'})


class ImfScale(unittest.TestCase):
    CSV = b'COUNTRY,INDICATOR,TIME_PERIOD,OBS_VALUE\nPHL,X,2025-M10,2e12\nPHL,X,2026-M10,3e12\n'

    def read(self, **params):
        return rootseries.parse(self.CSV, {'params': {'kind': 'imf', 'iso': 'PHL', 'code': 'X', **params}})

    def test_stock_is_scaled_and_growth_is_not(self):
        self.assertAlmostEqual(self.read(emit_scale=1e-9)[-1][1], 3000)
        self.assertAlmostEqual(self.read(emit_scale=1e-9, yoy=True)[-1][1], 50)
        self.assertEqual(self.read()[-1], ('2026-10-31', 3e12))


if __name__ == '__main__':
    unittest.main()
