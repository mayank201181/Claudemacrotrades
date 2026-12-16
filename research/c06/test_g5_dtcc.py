"""The Vol instrument is chosen before interpreting any option or forward fields."""
from datetime import datetime, timedelta, timezone
from itertools import product
from math import log, sqrt
from random import Random
from statistics import NormalDist

import pytest

from vol import dtcc, sources


@pytest.mark.parametrize("symbol", "GBPCNH KRWJPY NZDNOK SGDHKD SGDINR SGDKRW THBJPY TWDJPY EURJPY".split())
@pytest.mark.parametrize(("dte", "tenor", "forward"), [(30, 21, True), (365, 252, False)])
def test_vol_pair_uses_display_currency_basis(monkeypatch, symbol, dte, tenor, forward):
    # Synthetic simultaneous USD legs, with both USD/CCY and CCY/USD conventions.
    seed = 20261216
    rng = Random(seed)
    clock = datetime.strptime(str(seed), "%Y%m%d").replace(hour=7, tzinfo=timezone.utc)
    day = clock.date().isoformat()
    expiry = (clock + timedelta(days=dte)).date().isoformat()
    monkeypatch.setattr(dtcc.tape, "INDEX_PAIR", dtcc.tape.INDEX_PAIR.copy())
    routes = dtcc.configure()
    base, quote = symbol[:3], symbol[3:]
    inverse = quote + base
    assert symbol in sources.fx_universe() and inverse not in sources.fx_universe()
    shared_before = dtcc.tape.INDEX_PAIR.copy()
    usd = {base: rng.uniform(1.5, 2.), quote: rng.uniform(.5, .75), "USD": 1.}
    if not forward:
        usd[base], usd[quote] = usd[quote], usd[base]
    bars = {s: {int(clock.timestamp()): usd[s[:3]]/usd[s[3:]]} for s in routes
            if "USD" in s and {s[:3], s[3:]} <= usd.keys()}
    lookup = dtcc.spot_lookup(bars)
    spot = usd[base]/usd[quote]
    f = spot * (1.001 if forward else 1.)
    k = f*1.003
    sigma = rng.uniform(.08, .16)
    scale = sigma*sqrt(dte/365)
    d1 = log(f/k)/scale + scale/2
    n = rng.randrange(1000, 5000)
    rows = []

    def report(rank, **values):
        r = dict.fromkeys(dtcc.tape.FIELDS, "")
        r.update(id=str(len(rows)), action="NEWT", event="TRAD", expiry=expiry,
                 exec=(clock+timedelta(minutes=rank)).isoformat(), **values)
        rows.append(r)
        return r

    # Later prints must not tilt the forward, even when they occur first in file order.
    for i in range(6):
        earlier = i >= 3 and forward
        rate = f if earlier else f*1.03
        r = report(10 if earlier else 45, product="FX Forward",
                   ccy1=quote, n1=str(n*rate), ccy2=base, n2=str(n),
                   basis=inverse if i%2 else symbol, ex_rate=str(1/rate if i%2 else rate))
        typ, sym, _, _, points = dtcc.parse_row(r, day, lookup)
        assert typ == "Forward" and sym == symbol and points == pytest.approx(rate-spot)

    for sign, rev, premium_ccy in product((1, -1), (False, True), (base, quote)):
        call, put = (base, quote) if sign == 1 else (quote, base)
        delta = sign*NormalDist().cdf(sign*d1)
        assert .35 <= abs(delta) <= .65
        price = f*delta-sign*k*NormalDist().cdf(sign*(d1-scale))
        r = report(30, product="FX Option Vanilla", style="EURO", call_currency=call, put_currency=put,
                   ccy1=quote, n1=str(n*k), ccy2=base, n2="" if rev else str(n),
                   strike_pair=inverse if rev else symbol, strike=str(1/k if rev else k),
                   premium_ccy=premium_ccy, premium=str(price*n/(spot if premium_ccy == base else 1.)))
        _, sym, _, _, (strike, mid, side, premium, days) = dtcc.parse_row(r, day, lookup)
        assert (sym, side, days) == (symbol, "CALL" if sign == 1 else "PUT", dte)
        assert (strike, mid, premium) == pytest.approx((k, spot, price))
        iv, signed_delta = dtcc.tape._invert(f, strike, days, premium, side)
        assert (iv, signed_delta) == pytest.approx((sigma, delta), abs=1.e-6)
    monkeypatch.setattr(dtcc.tape, "report_rows", lambda path: iter(rows))
    marks = dtcc.extract_day(None, day, lookup)["atm"]
    assert set(marks) == {symbol} and len(marks[symbol]) == 8
    [q] = dtcc.quote_rows(day, {day: {(symbol, tenor): marks[symbol]}})
    assert q["iv"] == pytest.approx(sigma*100, abs=1.e-5)
    assert (q["n_forward"], q["n"], q["dte_median"]) == (8*forward, 8, dte)
    assert (q["expiry_min"], q["expiry_max"], dtcc.BY_DTE[dte]) == (expiry, expiry, tenor)
    assert dtcc.tape.INDEX_PAIR == shared_before
