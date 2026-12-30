"""CFTC cutoff, holiday, publication and net-change checks. Run after tff.py."""
import csv
from datetime import date, timedelta
from io import TextIOWrapper
from zipfile import ZipFile

import tff


def check():
    panel = tff.archives(offline=True)
    clocks = tff.publication_dates(panel, offline=True, audit_weekly=False)
    hist = tff.history(panel, clocks)
    assert len(clocks) == 857
    assert len({d.isocalendar()[:2] for d in clocks}) == len(clocks)
    assert tff.percentile([2] * 51) is None
    assert tff.percentile([2] * 52) == 50
    assert tff.percentile([1] * 54 + [2] * 6) == 95
    assert not tff.state("BoE", date(2010, 7, 22), hist).get("tff_date")
    assert not tff.state("BoE", date(2010, 7, 23), hist).get("tff_change_from")
    assert tff.state("BoE", date(2010, 12, 2), hist)["tff_pctile"] is None
    assert tff.state("BoE", date(2010, 12, 3), hist)["tff_n"] == 157
    assert tff.state("BoE", date(2026, 12, 16), hist)["tff_change_from"] == date(2026, 12, 8)
    assert "tff_net" not in tff.state("CN", tff.CUT, hist)
    for bank, stamp, published in [
        ("BoE", "2010-07-20", "2010-07-23"), ("RBA", "2012-11-27", "2012-12-05"),
        ("BoJ", "2013-10-01", "2013-10-25"), ("ECB", "2014-12-23", "2014-12-30"),
        ("Fed", "2017-03-28", "2017-04-04"), ("RBA", "2017-03-28", "2017-03-31"),
        ("BoC", "2018-12-24", "2019-02-01"), ("RBNZ", "2023-01-31", "2023-02-24"),
        ("BoE", "2025-09-30", "2025-11-19"), ("BoE", "2025-12-23", "2025-12-31"),
        ("BoE", "2026-11-24", "2026-11-30"), ("BoE", "2026-12-14", "2026-12-16"),
    ]:
        pos, release = date.fromisoformat(stamp), date.fromisoformat(published)
        before = tff.state(bank, release - timedelta(days=1), hist)
        now = tff.state(bank, release, hist)
        assert before.get("tff_date", date.min) < pos
        assert now["tff_date"] == pos and now["tff_release"] == release
    # Independent field check. Each adjacent net change through the cutoff
    # must also equal the CFTC change in outright longs less that in shorts.
    counts = 0
    for y in range(tff.FIRST.year, tff.LAST.year + 1):
        with ZipFile(tff.CACHE / f"tff{y}.zip") as z:
            with TextIOWrapper(z.open(z.namelist()[0]), encoding="latin-1") as f:
                for row in csv.DictReader(f):
                    code = row["CFTC_Contract_Market_Code"].strip()
                    d = date.fromisoformat(next(v.strip() for k, v in row.items() if k.startswith("Report_Date")))
                    if code not in tff.MARKETS.values() or not tff.FIRST < d <= tff.LAST:
                        continue
                    prev = hist[0][code][hist[0][code].index(d) - 1]
                    delta = int(row["Change_in_Lev_Money_Long_All"]) - int(row["Change_in_Lev_Money_Short_All"])
                    assert hist[1][code, d] - hist[1][code, prev] == delta
                    counts += 1
    assert counts == (len(clocks) - 1) * len(tff.MARKETS)
    print(f"CFTC clocks and {counts} published weekly net changes verified")


if __name__ == "__main__":
    check()
