"""C17 public replay. Run python -m research.c17.countries_replay [--hist countries-data/hist] [--auctions].

Read only public macro histories (or local copies). Optional US and Japan
schedule checks use the public catalogues. Output dates and counts only.
"""
import argparse
from datetime import UTC, date, datetime
import json
from math import isclose
from pathlib import Path
from statistics import mean

from countries import fetch_all as feeds
from countries.mod import fd_auction
from scripts.deskpack import deskpack


def growth(points):
    key = ('Singapore', 'monthly_fiscal')
    result = feeds.derive.derive({key: points}, ['Singapore'], {})['Singapore', feeds.derive.SG_REVENUE_YOY]
    levels = {d[:7]: v for d, v in points}
    expected = [(d, round(100 * (v / levels[prior] - 1), 4)) for d, v in points
                if (prior := str(int(d[:4]) - 1) + d[4:7]) in levels]
    assert result == expected and result[-1][0] == points[-1][0]
    print(points[-1][0], 'Singapore', len(points), 'levels,', len(result), 'matched y/y comparisons')


def quincenas(name, points):
    row = dict(country='Mexico', indicator=name, frequency='semimonthly')
    earlier = {}
    matches = 0
    for i, (stamp, value) in enumerate(points, 1):
        d = date.fromisoformat(stamp)
        slot = (12 * d.year + d.month) * 2 + (d.day > 15)
        reference = earlier.get(slot - 6)
        metric = feeds.metrics(points[:i], row)
        assert metric['comparison_date'] == (reference[0] if reference else None)
        if reference:
            assert isclose(metric['three_month_change'], value - reference[1])
            matches += 1
        earlier[slot] = (stamp, value)
    assert matches
    print(stamp, name, len(points), 'observations,', matches, 'matching half-months')


def seasonal(country, points):
    adjusted = dict(feeds.derive._sa_mom(points))
    # Independent calendar lookup, including gaps and the lower boundary.
    prior = {}
    for stamp, value in points:
        day = date.fromisoformat(stamp)
        period = day.year * 12 + day.month
        window = [prior[period-i] for i in range(1, 61) if period-i in prior]
        same = [prior[period-i] for i in range(12, 61, 12) if period-i in prior]
        if len(window) >= 48 and len(same) >= 4:
            assert isclose(adjusted[day], value - mean(same) + mean(window), abs_tol=1e-10)
        else:
            assert day not in adjusted
        prior[period] = value
    assert adjusted
    print(stamp, country, len(adjusted), 'NSA core CPI seasonal windows')


def auctions():
    for r in feeds.read_map():
        if r['indicator'] != 'auction_calendar' or r['country'] not in ('United States', 'Japan'):
            continue
        def request(url=None):
            body, receipt = feeds.request_body(feeds.spec(r, url))
            assert receipt['http'] == 200, (r['country'], receipt['http'])
            return body
        body = request()
        if r['discover']:
            body = request(fd_auction.discover(body, r))
        if r['discover_second']:
            body = request(fd_auction.discover_second(body, r))
        today = fd_auction.issuer_day(r['params']['mode'], datetime.now(UTC)).isoformat()
        [(checked, event)] = fd_auction.parse(body, r)
        assert event >= today
        print(checked, r['country'], 'upcoming auction present')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hist', type=Path)
    parser.add_argument('--auctions', action='store_true')
    args = parser.parse_args()
    for country in ('Singapore', 'Mexico'):
        name = country.lower() + '.json'
        history = (json.loads((args.hist / name).read_bytes()) if args.hist else
                   deskpack.get('countries-data/hist/' + name))
        if country == 'Singapore':
            growth(history['monthly_fiscal']['p'])
        else:
            for indicator in ('biweekly_cpi_yoy', 'biweekly_core_cpi_yoy'):
                quincenas(indicator, history[indicator]['p'])
        seasonal(country, history['core_cpi_mom']['p'])
    if args.auctions:
        auctions()
