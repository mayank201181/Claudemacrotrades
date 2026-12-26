"""Japanese Ministry of Finance special-account bank borrowing, separate from JGBs."""
from __future__ import annotations

from datetime import date
import re

if __package__:
    from . import official as of
else:
    import official as of


def yen(text):
    """Combine terms in Japanese 10^12, 10^8 and 10^4 units without rounding."""
    parts = re.fullmatch(r'(?:(\d+)兆)?(?:(\d+)億)?(?:(\d+)万)?円', text.replace(',', ''))
    assert parts, text
    return sum(int(v or 0) * (10 ** i) for v, i in zip(parts.groups(), (12, 8, 4)))


def notice(src, key):
    body = re.sub(r'\s+', '', of.txt(src.read(key)))
    dates = [date(int(y) + 2018, int(m), int(d)) for y, m, d in
             re.findall(r'令和(\d+)年(\d+)月(\d+)日', body)]
    offer = 'offer' in key
    fields = '借入予定額' if offer else '募入決定額'
    amounts = re.findall(fields + r'([0-9,兆億万]+円)', body)
    assert dates and amounts, key
    # Offers sometimes repeat as hidden markup. Results separate normal and noncompetitive.
    value = yen(amounts[0]) if offer else sum(map(yen, amounts))
    return dates, value, '一括償還' in body


def loans(src):
    titles = {'kari': 'Local allocation tax', 'energy': 'Energy', 'rinya': 'National forest debt'}
    for year in range(2023, 2028):
        for month in range(1, 13):
            if date(year, month, 1) > of.END:
                return
            cal = f'jpn{year % 100:02}{month:02}'
            body = src.read(cal).decode()
            meta = of.DAY(re.search(r'<meta name="date" content="([0-9-]+)"', body)[1])
            table = body.split('借入予定日')[-1].split('</table>')[0]
            account = None
            for tr in re.findall(r'<tr\b[^>]*>(.+?)</tr>', table, re.S):
                words = of.txt(tr.encode())
                if '交付税' in words:
                    account = 'kari'
                elif 'エネルギー' in words:
                    account = 'energy'
                elif '国有林野' in words:
                    account = 'rinya'
                assert account
                day, settlement = [date(year + (int(m) < month), int(m), int(d))
                                   for m, d in re.findall(r'(\d+)月\s*(\d+)日', words)]
                pages = ['kar_' + token for token in re.findall('kariire/([^"]+?)[.]htm', tr)]
                title = titles[account] + ' special account'
                stages = []
                if day > of.ASOF:
                    assert not pages and meta <= of.ASOF
                    public, status, evidence = meta, 'by', cal
                    stages = [('auction', day, None, None), ('settlement', settlement, None, None)]
                else:
                    assert len(pages) == 2, (cal, day)
                    a, b = pages
                    proposal, offer, _ = notice(src, a)
                    result, allotted, bullet = notice(src, b)
                    assert day in proposal and day in result, (cal, day, proposal, result)
                    assert settlement in proposal and settlement in result
                    assert a.startswith('kar_' + account) and b.startswith('kar_' + account)
                    public, status, evidence = proposal[0], 'exact', a
                    assert public < day < settlement
                    stages = [('auction', day, offer, public), ('settlement', settlement, allotted, day)]
                    mat = result[result.index(settlement) + 1]
                    if bullet and settlement < mat <= of.END and mat in proposal:
                        stages.append(('redemption', mat, allotted, day))
                    title += f' loan due {mat}'
                for stage, d, face, when in stages:
                    if d > of.END:
                        continue
                    key = f'jp_loan_{account}_{day}_{stage}'
                    label = ('Tentative. Size pending.' if not face else
                             'Planned principal.' if stage == 'auction' else 'Awarded principal.')
                    row = of.event(key, 'loan_' + stage, 'JPY', 0, d, public, status,
                                   title, of.links(src, [cal] + pages),
                                   'MOF bank loan. ' + label, face, 'JPY', when=src.url(evidence))
                    row.update(family='bonds', kind='loan_' + stage, asset_class='government_loans',
                               market='JPLOAN', amount_known=when.isoformat() if when else '')
                    yield row
