"""Report coverage for each requested ticker without adding any observations to the study.

Run after the main build with the same PYTHONPATH and C29_WORK. The two excluded
Yahoo daily archives were fetched for the original clock audit. The German-language
file was located during the final coverage review. Never join it to an event.
"""

from hashlib import sha256
from io import BytesIO

import pandas as pd

import market_data as md
import providers as p


DE = "https://raw.githubusercontent.com/RobertHennings/Internship_DeutscheBoerseEUREX/1750f1b4d4a0fe39e36424054d28a71fcd9c6259/ForecastingTradingVolume/Data/GermanGovBonds/Deutschland%202-Jahre%20Historische%20Daten%20der%20Anleiherenditen.csv"
DIGEST = "a90fcc84a58d7587e8b4b0e8bf0f527deb5ee6348bbc1c1c061362c3bbe1411e"
YIELDS = "US2Y US5Y US10Y US30Y DE2Y DE10Y UK10Y JP10Y AU10Y".split()
REQUESTED = p.FX + YIELDS + p.EQ + p.FUT + ["VIX"]


def diagnostic(symbol):
    if symbol == "DE2Y":
        raw = p.get(DE)
        assert sha256(raw).hexdigest() == DIGEST
        df = pd.read_csv(BytesIO(raw), decimal=",")
        df.index = pd.to_datetime(df.Datum, format="%d.%m.%Y")
        assert df.index.is_unique
        x = df[["Eröffn.", "Hoch", "Tief", "Zuletzt"]].astype(float) * 100
        x.columns = md.OHLC
        x = md.trim(x[x.index.weekday < 5])
        base = md.load(symbol)
        delta = (x.close - base.close).abs().dropna()
        corr = x.close.diff().corr(-base.move)
        note = (
            f"German benchmark vs Svensson spot. {len(delta)} shared closes, median absolute gap "
            f"{delta.median():.2f} bp, change correlation {corr:.4f}. Exact cut unknown."
        )
        return x, "23:59 Europe/Berlin reporting bound", DE, DIGEST, note

    assert symbol in {"IDR", "MYR"}
    q = p.fetch.yahoo(p.pair(symbol) + "=X")
    zone = q["meta"]["exchangeTimezoneName"]
    label = pd.to_datetime(q["timestamp"], unit="s", utc=True).tz_convert(zone).tz_localize(None)
    df = pd.DataFrame(q["indicators"]["quote"][0], index=label.normalize())
    x = md.trim(df[df.index.weekday < 5])
    x = x[x.low.gt(0)]
    receipts = pd.read_csv(p.OUT / "receipts.csv.gz")
    match = receipts[receipts.url.str.contains(f"USD{symbol}%3DX?interval=1d", regex=False)]
    assert len(match) == 1
    url, digest = match.url.item(), match.sha256.item()
    assert sha256(p.get(url)).hexdigest() == digest
    note = "No verified 17:00 New York fix. Archive labels only. Excluded from all event tests."
    return x, zone + " label only", url, digest, note


def main():
    markets = pd.read_csv(p.OUT / "markets.csv", keep_default_na=False).set_index("market")
    rows = []
    for key in REQUESTED:
        m = markets.loc[key]
        row = dict(
            market=key,
            asset_class=m.asset_class,
            first=m["first"],
            last=m["last"],
            closes=m.closes,
            primary_ohlc=m.full_ohlc,
            primary_ohlc_first=m.ohlc_first,
            primary_ohlc_last=m.ohlc_last,
            usable_z=m.n_z,
            clock=m.mark_clock,
            utc_jan=m.utc_jan,
            utc_jul=m.utc_jul,
            utc_day_offset_jan=m.utc_day_offset_jan,
            utc_day_offset_jul=m.utc_day_offset_jul,
            cost_pre2019=m.round_trip_pre2019,
            cost_2019_plus=m.round_trip_2019_plus,
            denominator_floor=m.denominator_floor,
            coverage="primary",
            other_ohlc=0,
            other_ohlc_first="",
            other_ohlc_last="",
            other_clock="",
            note="",
            source=m.source,
            other_source="",
            other_archive_sha256="",
        )
        if key + "_OHLC" in markets.index:
            v = markets.loc[key + "_OHLC"]
            row.update(
                coverage="vendor yield check",
                other_ohlc=v.full_ohlc,
                other_ohlc_first=v.ohlc_first,
                other_ohlc_last=v.ohlc_last,
                other_clock=v.mark_clock,
                other_source=v.source,
                note="Different instrument or cut possible. See yield_checks.csv. No event use.",
            )
        elif not m.full_ohlc:
            x, clock, url, digest, note = diagnostic(key)
            valid = x.index[md.candle(x) & x.high.gt(x.low)]
            row.update(
                coverage="additional yield check" if key == "DE2Y" else "unverified FX cut",
                other_ohlc=len(valid),
                other_ohlc_first=valid.min().date().isoformat(),
                other_ohlc_last=valid.max().date().isoformat(),
                other_clock=clock,
                other_source=url,
                other_archive_sha256=digest,
                note=note,
            )
        rows.append(row)
    out = pd.DataFrame(rows)
    assert len(out) == out.market.nunique() == 56
    assert (out.primary_ohlc + out.other_ohlc).gt(0).all()
    assert set(out.loc[out.coverage.eq("unverified FX cut"), "market"]) == {"IDR", "MYR"}
    out.to_csv(p.OUT / "requested_markets.csv", index=False)
    print(out.coverage.value_counts().to_string())


if __name__ == "__main__":
    main()
