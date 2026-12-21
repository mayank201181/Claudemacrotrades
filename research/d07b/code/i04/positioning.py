"""Latest KOSPI 200 tape and tick check only. No connection to the historical event test."""
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

import openpyxl
import pandas as pd
import requests


def current_tape(cache, out, *, offline=False):
    for row in pd.read_csv(out / "derivative_sources.csv").itertuples():
        location = urlsplit(row.url)
        assert location.scheme == "https" and location.hostname == "raw.githubusercontent.com"
        assert Path(row.file).name == row.file
        target = cache / row.file
        if not target.exists() and not offline:
            r = requests.get(row.url, timeout=60, allow_redirects=False)
            if r.status_code != 200:
                raise RuntimeError(f"{row.file} HTTP {r.status_code}. Restore the dated cache.")
            target.write_bytes(r.content)
        assert sha256(target.read_bytes()).hexdigest() == row.sha256
    assert 'OPTIONS_PRODUCT = "코스피200 옵션"' in (cache / "contracts.txt").read_text()
    assert all(s in (cache / "calculations.txt").read_text() for s in (
        'options["session"] == REGULAR', 'put_call_ratio(k200, "volume")', 'put_call_ratio(k200, "open_interest")'))
    quotes = pd.read_csv(cache / "futures_options.csv").tail(253)
    sessions = pd.to_datetime(quotes.date.astype(str), format="%Y%m%d")
    calendar = pd.read_csv(cache.parents[1] / "prices/KOSPI.csv", parse_dates=["date"])
    assert pd.DatetimeIndex(sessions).equals(pd.DatetimeIndex(calendar.date.tail(253)))
    assert sessions.iloc[-1] == pd.Timestamp("2026-12-18")
    last, past = quotes.iloc[-1], quotes.iloc[:-1]
    report = (cache / "report_20261218.md").read_text()
    assert all(s in report for s in ("코스피200 F 202703", "풋 19,960 / 콜 48,271", "790.88", "782.55"))
    assert abs(last.pcr_volume - 19960 / 48271) < 1e-12
    book = openpyxl.load_workbook(cache / "contract_ticks.xlsx", read_only=True)
    tick = book["Index derivatives"]["D8"].value
    assert tick == .05 and "Tick 0.05 point" in book["Sources"]["C21"].value
    book.close()
    stats = dict(date=sessions.iloc[-1].date(), prior_first=sessions.iloc[0].date(),
                 prior_last=sessions.iloc[-2].date(), prior_n=len(past),
                 spot=last.futures_close-last.basis, march_future=last.futures_close, basis=last.basis,
                 tick=tick, tick_bp=tick / last.futures_close * 10000, ticks_for_2bp=.0002 * last.futures_close / tick)
    for col in ["pcr_volume", "pcr_open_interest"]:
        assert past[col].notna().all()
        stats.update({col: last[col], col + "_prior_median": past[col].median(),
                      col + "_prior_lower": (past[col] < last[col]).sum()})
    data = pd.DataFrame([stats]).to_csv(index=False, float_format="%.12g", lineterminator="\n")
    if offline:
        assert (out / "derivatives.csv").read_text() == data
    else:
        (out / "derivatives.csv").write_text(data)
