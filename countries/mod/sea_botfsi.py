"""Quarterly Bank of Thailand financial soundness indicators for domestically incorporated banks."""
import re
from pub35_aux import request
from sea_botfull import submission
from sea35 import bsp_table, eom

def observations(body, label, inverse):
    rows = bsp_table(body)
    header = next(r for r in rows if sum(bool(re.match(r'Q[1-4]/20\d\d', v)) for v in r) >= 6)
    line = next(r for r in rows if len(r) > 2 and r[1] == label)
    result = {}
    for period, text in zip(header, line):
        match = re.match(r'Q([1-4])/(20\d\d)', period)
        if match and re.fullmatch(r'\d+(?:\.\d+)?', text):
            value = float(text)
            if not inverse or value:
                result[eom(int(match[2]), int(match[1]) * 3)] = 10000 / value if inverse else value
    if not result:
        raise ValueError('No dated Thai financial soundness observations')
    return sorted(result.items())

def parse(body, row):
    url, fields = submission(body, row['url'])
    report = request('POST', url, data=fields, form=lambda page: submission(page, row['url']))
    return observations(report, row['params']['label'], row['params']['inverse'])
