"""Current-run audit only. Did the first post-close snapshot and the later file agree?"""
from __future__ import annotations

import numpy as np
import pandas as pd

from kgrid import OUT, write
from panels import OLD, table


def audit(s):
    # Before 15:40 Seoul the archive explicitly omits the current flow. The first
    # public post-close file can still change before the later evening capture.
    manifest = pd.read_csv(OUT / "sources.csv", index_col="file")
    rows = []
    for date in s.index[(s.date >= "2026-12-04") & (s.date <= OLD)]:
        file = f"kr_first_{date:%Y-%m-%d}.csv"
        published = manifest.at[file, "source_utc"]
        local = pd.Timestamp(published).tz_convert("Asia/Seoul").tz_localize(None)
        assert local.normalize() == date and local >= date + pd.Timedelta(hours=15, minutes=40)
        flow = table(file).query("market == 'kospi'").foreign
        assert flow.index[-1] == date
        first = flow.at[date]
        revised = s.flow.at[date]
        rows.append(dict(date=date, first_public_utc=published, first_krw_bn=first/10,
                         later_krw_bn=revised/10, change_krw_bn=(revised-first)/10,
                         same_sign=np.sign(first) == np.sign(revised),
                         last_two_tn=-flow.iloc[-2:].sum()/1e4,
                         previous_two_tn=-flow.iloc[-4:-2].sum()/1e4))
    report = pd.DataFrame(rows)
    assert len(report) == 11 and report.first_krw_bn.lt(0).all() and report.same_sign.all()
    trigger = report.iloc[9]
    assert trigger.last_two_tn < trigger.previous_two_tn
    write(report, "publication.csv")
    today = s.iloc[-1]
    first_utc = manifest.at["krx_close_21.csv", "source_utc"]
    check_utc = manifest.at["krx_check_foreign_flow.csv", "source_utc"]
    assert pd.Timestamp(first_utc) >= pd.Timestamp("2026-12-21T06:40:00Z")
    assert pd.Timestamp(check_utc) >= pd.Timestamp("2026-12-21T06:40:00Z")
    other = table("krx_check_foreign_flow.csv").foreign_net_eok.at[today.date]
    write([dict(date=today.date, kospi=today.price, mark_utc=manifest.at["KOSPI_close_21.json", "source_utc"],
                first_public_utc=first_utc, krx_net_krw_bn=today.flow / 10, check_utc=check_utc,
                secondary_krw_bn=other / 10, age=today.age, turnover_tn=today.turnover)],
          "latest.csv")
