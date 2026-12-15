"""UCITS snapshots. Presence in the candidate file never grants download rights."""
import math
import re
from datetime import datetime

import pandas as pd


_PILOTS = {'IE00B6YX5C33': 'spy5-gy', 'IE000XZSV718': 'spyl-gy'}


def eligible(fund):
    ticker = _PILOTS.get(fund['id'])
    return (ticker is not None and fund['enabled'] == 'yes' and
            fund['issuer'] == 'ssga' and fund['currency'] == 'USD' and
            fund['url'] == 'https://www.ssga.com/library-content/products/'
                           f'fund-data/etfs/emea/navhist-emea-en-{ticker}.xlsx')


def capture(fund, get):
    """Only for an uncached source. Use the last row of existing histories first."""
    if not eligible(fund):
        raise PermissionError('UCITS source not approved for daily polling')
    return parse(get(fund['url']), fund)


def parse(raw, fund):
    """Offline parser. Match actual dated shares, never infer from fund assets."""
    if fund['issuer'] == 'ssga':
        from .sources import ssga
        return ssga(raw, fund).tail(1)
    if fund['issuer'] != 'ishares':
        raise ValueError('No approved paired data format')
    from lxml import html
    page = html.fromstring(raw)

    def field(key):
        values = {' '.join(node.text_content().split()) for node in
                  page.xpath('//*[@data-id=$key]', key=key)}
        if len(values) != 1:
            raise ValueError('Missing or conflicting ' + key)
        return values.pop()

    def day(key, prefix):
        value = field(key)
        if not value.startswith(prefix):
            raise ValueError('Missing effective date')
        return datetime.strptime(value[len(prefix):].replace('/Sept/', '/Sep/'), '%d/%b/%Y')

    stamp = day('fundHeader-navAmount-asOf', 'NAV as of ')
    if (field('keyFundFacts-isin-data') != fund['id'] or
            day('keyFundFacts-sharesOutstanding-asOf', 'as of ') != stamp):
        raise ValueError('Wrong ISIN or shares and NAV dates differ')
    ccy, amount = field('fundHeader-navAmount-data').split()
    units = field('keyFundFacts-sharesOutstanding-data')
    number = r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)'
    if (ccy != fund['currency'] or not re.fullmatch(number, units) or
            not re.fullmatch(number + r'(?:\.[0-9]+)?', amount)):
        raise ValueError('Invalid currency, NAV or shares')
    nav, shares = float(amount.replace(',', '')), int(units.replace(',', ''))
    if not (nav > 0 and shares > 0 and math.isfinite(nav * shares)):
        raise ValueError('Invalid class snapshot')
    return pd.DataFrame([dict(nav=nav, shares=shares, assets=nav * shares)],
                        index=pd.DatetimeIndex([stamp], name='day'))
