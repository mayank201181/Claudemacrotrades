"""Post-freeze discrepancy checks for the desk counts only. No forward returns.

Keep the same position, margin, scale and threshold as the reference replay.
Change source conventions one at a time. A calendar day with a valid tied
close is a session in production. The warm-up here adds earlier London data
solely to initialise the range before 1975.
"""
from io import BytesIO
import json

import pandas as pd

from atr import components
from metals import manual, raw_quotes
from panel import ROOT, WORK, ASOF
from source_fetch import END, TICKERS, get, quote, RECEIPTS
from source_segments import LONDON, LBMA


def replay():
    totals, episodes, comparison = [], [], []
    for m, (metal, currency, _) in LONDON.items():
        tape = pd.read_csv(WORK/"bars"/(m+".csv"), parse_dates=["date"])
        raw = raw_quotes(m, tape)
        before = pd.read_csv(BytesIO(get(LBMA.format(metal))), index_col=0, parse_dates=True).sort_index()
        before = before[(before.index.weekday < 5) & (before.index < "1975")]
        prefix = pd.DataFrame(dict(close=before[currency], date=before.index, segment="LBMA"))
        ratio = pd.read_csv(WORK/"atr"/(m+".csv"), float_precision="round_trip").ratio.iat[0]
        alias = "https://query2.finance.yahoo.com/v8/finance/chart/" + quote(TICKERS[m], safe="")
        url = f"{alias}?period1=946684800&period2={END}&interval=1d"
        quote2 = json.loads(get(url))["chart"]["result"][0]
        assert quote2["meta"]["symbol"] == TICKERS[m]
        days = pd.to_datetime(quote2["timestamp"], unit="s", utc=True).tz_convert(
            "America/New_York").tz_localize(None).normalize()
        px = pd.Series(quote2["indicators"]["quote"][0]["close"], index=days).dropna().loc[:ASOF]
        sample = tape.query('segment == "Yahoo"').set_index("date").close
        assert px.index.is_unique and sample.index.isin(px.index).all()
        assert (px.loc[sample.index] - sample).abs().max() <= 1e-7
        comparison.append(dict(market=m, source="Yahoo", start=px.index[0].date(), end=px.index[-1].date(),
                               observed_nonblank=len(px), retained=len(sample), identical=len(sample),
                               removed_flat_marks=len(px)-len(sample),
                               repeat_closes=(sample.diff() == 0).sum(), **RECEIPTS[url]))
        front = raw.loc[raw.segment == "Yahoo"]
        choices = [
            ("all_marks_control", raw, False),
            ("pre_1975_warmup", pd.concat([prefix, raw], ignore_index=True), False),
            ("remove_ties", raw[raw.close.diff() != 0], False),
            ("Yahoo_only", front, True),
            ("Yahoo_only_remove_ties", front[front.close.diff() != 0], True),
        ]
        for name, data, only in choices:
            source = "Yahoo" if only else "LBMA/Yahoo"
            data = data.reset_index(drop=True)
            data["block"] = data.segment.ne(data.segment.shift()).cumsum()
            for margin in (0, .5, 1.):
                records = manual(data, components(data)[1]*ratio, margin, False)
                records = records[records.start >= "1975"].copy()
                records.insert(0, "variant", name)
                records.insert(0, "market", m)
                records["margin"] = margin
                records["proxy_only"] = bool(margin)
                episodes.append(records)
                ended = records[records.closed]
                totals.append(dict(market=m, source=source, start_year=2000 if only else 1975,
                                   variant=name, margin=margin, proxy_only=bool(margin),
                                   finished=len(ended), before40=(ended.age < 40).sum(),
                                   reached40=(ended.age >= 40).sum(), before41=(ended.age < 41).sum(),
                                   reached41=(ended.age >= 41).sum(), before45=(ended.age < 45).sum(),
                                   reached45=(ended.age >= 45).sum(), longest=ended.age.max(),
                                   latest_age=records.age.iat[-1], latest_start=records.start.iat[-1]))
    pd.DataFrame(comparison).to_csv(ROOT/"metals_source_check.csv", index=False)
    pd.DataFrame(totals).to_csv(ROOT/"metals_boundary_check.csv", index=False)
    pd.concat(episodes).to_csv(ROOT/"metals_boundary_dates.csv.gz", index=False,
                               compression=dict(method="gzip", mtime=0))


if __name__ == "__main__":
    replay()
