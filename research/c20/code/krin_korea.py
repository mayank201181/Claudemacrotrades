"""Audit Korean public releases against the two calendar mirrors."""
from __future__ import annotations

from io import BytesIO
import json
import re
import tarfile

import pandas as pd

FX = "catchymangos/-trmnl-fxstreet-calendar"
FX_NAMES = {
    "Consumer Price Index Growth (YoY)": "kr_cpi",
    "Consumer Price Index Growth (MoM)": "kr_mom",
    "Export Price Growth (YoY)": "kr_bok",
}
# Pinned release-week snapshots. The archives only supply reported actuals.
FX_COMMITS = [
    ("2026-06-06", "2026-06-05T23:09:09Z", "94ba7402349157640df0967d8011a637c0e09228"),
    ("2026-06-22", "2026-06-22T11:53:41Z", "ace37296c85dc20ddaa1747f12bda31de65b031e"),
    ("2026-07-06", "2026-07-06T10:19:53Z", "38100311b6d0dcf295873c31ac1c64b6743d10d4"),
    ("2026-07-22", "2026-07-22T11:46:32Z", "e5613e53cedd348e0639cab15e6e81a1f5b59254"),
    ("2026-08-06", "2026-08-06T08:34:33Z", "c8d3ea64c18a1cbe664da320fcde7e578a44eca8"),
    ("2026-08-22", "2026-08-21T22:23:20Z", "309350c30fd24198ed630ac05574a636be66e899"),
    ("2026-09-06", "2026-09-05T14:10:47Z", "70ef19fe8886c018f4fe3100d367f0dee450022a"),
    ("2026-09-22", "2026-09-22T11:01:09Z", "8e4d6f276491f90850d16b8707e5454e1a4f9645"),
    ("2026-10-06", "2026-10-06T02:04:22Z", "7b13309a52731011deef2854a2862d2ad7626913"),
    ("2026-10-22", "2026-10-22T11:12:40Z", "28f23cf1a8a2d7792a936d1a1678154a4705ae81"),
    ("2026-11-06", "2026-11-05T23:17:29Z", "35fc8fd7345a316c914084f9a6a70d850fc60a4b"),
    ("2026-11-22", "2026-11-21T18:26:14Z", "8cdb0e353521d77bbc88be5a358dd89f99ce48af"),
    ("2026-12-06", "2026-12-05T19:39:51Z", "32ba83f6b8e15017400b52c3076735e7539b1f96"),
    ("2026-12-22", "2026-12-22T00:05:07Z", "8d26a27c10e01de54c8e986feec257d8bb193251"),
]
ECOS = ("AsiaDecoded/Asia-vitals", "60389a4548176349e8964300da1a9eab3feba6e4",
        "data/kr/cpi/kr_cpi.csv", "ecoscpi.csv",
        "b0cc7440ed414188eea1f62300192b537363a47ba62d47e6eb17a17df4520c14")
# MOTIR monthly press releases, page 1. Headline export growth and trade surplus in USD bn.
MOTIR = "bbosisiyk-dot/korea-export-dashboard"
MOTIR_REV = "d4039811dc2ab71b8f33ca1644d10e4713514ae2"
PAGES = {
    "2026-05": (53.2, 26.95), "2026-06": (70.9, 36.15), "2026-07": (62.8, 30.32),
    "2026-08": (68.7, 34.75), "2026-09": (83.5, 49.85), "2026-10": (93.7, 42.50),
    "2026-11": (100.2, 48.60),
}


# Hourly calendar before/after each release. Keep only the earlier forecast.
ICS = "obeya/economic_calendar"
ICS_VINTAGES = {
    "2025-07": ("50e8ef00bd0da045c32e7e99f98e68fcf74ed61a",
                "e1031fd66b798c177144dbc43d03c61c899ed4c4"),
    "2025-08": ("10f8b1e71aaa2aa6d9fc0fbe49bd3ca6d07dee4c",
                "fd7e6426672626de7f0bd209154942a42932b133"),
    "2025-09": ("6bb8b361334a1289f9a415c321cdc460330ef93e",
                "c6c69cd818e7887cff850e1d274a547d2585c5ec"),
    "2025-10": ("c196db62280864b51ecb00a7be11914c877a64a5",
                "12eb8c69faccacf1eeb49b7c415c50c0f1b20c3f"),
    "2025-11": ("931c978219cd5b101a44214a2ec742ef4e6e8fbb",
                "683879083bc28817ca7afbc58582723c0ad451f3"),
    "2025-12": ("0689ef6fdb8dc263591c1188a0fabb0a110b0ee9",
                "7ed131da09b1198347b7788fcd6b79f4d542cbde"),
    "2026-01": ("7a8f5046fb6abf8115b5e1ccb400ff29870d7738",
                "2e1785444f565c6e9180db75d6f4f5e91a0d007d"),
    "2026-02": ("0bec89a5b3bb51b649f883b72fbc9c0f08b09b8d",
                "1c2e3210b6395dd0cd9616c77ca62c6692d04e42"),
    "2026-03": ("315e0ef43ea973f81a180d173e0aedeb0bf025b7",
                "a06d4fa91d9aeb2eed5d2df7be8538c471e1cc58"),
    "2026-04": ("c9b85ae06e8aa55b08f45a84f4f10adb4c51170a",
                "b5dc26f8998a9b6a99e7353bf43b1157cec6f4ed"),
    "2026-05": ("4050e17c08a0bf55b0cc7460ed29134fc6d7471b",
                "6a2bc363d4d7520d6d51dd0a52b7a6bd2dfdaae9"),
}


def _trade_vintages(mirror, tables):
    rows = []
    for month, revisions in ICS_VINTAGES.items():
        period = pd.Period(month, "M")
        time = (period + 1).start_time.tz_localize("UTC")
        snapshots = []
        for change, revision in zip([-1, 360], revisions):
            file = "economic_kr.ics"
            key = (time + pd.Timedelta(minutes=change)).strftime("%Y-%m-%dT%H_%M_%SZ")
            data = mirror(ICS, revision, file, f"ob_kr_{key}.ics", None)
            text = data.decode().replace("\r\n ", "").replace("\r", "")
            event, = [e for e in text.split("BEGIN:VEVENT")
                      if f"韩国{period.month}月出口同比" in e]
            fields = dict(line.split(":", 1) for line in event.splitlines() if ":" in line)
            published = pd.Timestamp(fields["DTSTAMP"])
            due = pd.Timestamp(fields["DTSTART"], tz="Asia/Shanghai").tz_convert("UTC")
            assert due == time
            numbers = re.search(r"今值: ([-.0-9]+)%?.*预期: ([-.0-9]+)%?", event)
            actual, forecast = [float(v) if v != "--" else float("nan") for v in numbers.groups()]
            link = f"https://github.com/{ICS}/blob/{revision}/{file}"
            snapshots.append((published, fields["UID"], actual, forecast, link))
        pre, post = snapshots
        assert pre[0] < time < post[0] and pre[1] == post[1]
        assert pd.isna(pre[2]) and pd.notna(pre[3])
        rows.append([month, time, pre[0], pre[3], post[0], post[2], post[3], pre[4], post[4]])
    df = pd.DataFrame(rows, columns=[
        "period", "time_utc", "pre_utc", "pre_forecast", "post_utc", "post_yoy",
        "post_forecast_unused", "pre_url", "post_url"])
    df.to_csv(tables / "krin_export_clock.csv", index=False)
    return df.set_index("period")


def _prices(mirror):
    """Check the captured price prints against ECOS and record the trade release clock."""
    price = pd.read_csv(BytesIO(mirror(*ECOS)))
    price = price.loc[(price.area == "national") & (price.series == "all")].copy()
    price.index = price.date.str[:7]
    price["kr_cpi"] = price.yoy
    price["kr_mom"] = (100 * price["index"].pct_change()).round(1)
    prices, balances = {}, {}
    for day, snapshot, revision in FX_COMMITS:
        path = "docs/calendar.json"
        url = f"https://github.com/{FX}/blob/{revision}/{path}"
        blob = mirror(FX, revision, path, f"fx_{day}.json", None)
        for r in json.loads(blob):
            if r["country"] != "KR" or not r["actual"]:
                continue
            time = pd.Timestamp(r["date_utc"])
            p = str(time.tz_convert("Asia/Seoul").tz_localize(None).to_period("M") - 1)
            if r["name"] == "Trade Balance" and time.day == 1:
                balances[p] = time, float(r["actual"]), url
            series = FX_NAMES.get(r["name"])
            if series:
                assert time <= pd.Timestamp(snapshot) <= time + pd.Timedelta(days=12)
                value = float(r["actual"])
                if series != "kr_bok":
                    assert value == price.loc[p, series], (series, p, value)
                prices[series, p] = (time, value, url, snapshot)
    assert len(prices) == 21 and len(balances) == 7
    return prices, balances


def _exports(kcs, clocks, balances, vintages):
    """Use only provisional reports. Backfill release dates from the ministry board."""
    issues = {}
    with tarfile.open(fileobj=BytesIO(kcs), mode="r:gz") as archive:
        for part in archive:
            if "/data/korea/releases/" not in part.name or not part.name.endswith(".json"):
                continue
            rec = json.load(archive.extractfile(part))
            if rec["span"] != "month_prelim":
                continue
            v = rec.get("totals", {}).get("exports_yoy", {}).get("cur")
            if v is not None:
                issues[rec["period"]] = v, rec["published"], rec["source"]
    for p in sorted(set(issues) | set(PAGES) | set(vintages.index)):
        v, pub, kcs_url = issues.get(p, (None, None, None))
        time = pd.Timestamp(clocks[p], tz="UTC") if p in clocks else None
        check, article = "", ""
        if p in vintages.index:
            initial = vintages.loc[p]
            assert initial.time_utc == time
            if v is None:
                v = initial.post_yoy
                check = initial.post_url
            assert pd.notna(v) and (pd.isna(initial.post_yoy) or v == initial.post_yoy)
        if p in PAGES:
            export, surplus = PAGES[p]
            market_time, early_surplus, check = balances[p]
            # The 11:00 KST statement reports the same provisional trade balance
            # as the 09:00 calendar release to within rounding and truncation.
            assert abs(surplus - early_surplus) <= 0.01001
            assert v is None or export == v
            assert time is None or time == market_time
            time, v = market_time, export
            article = f"https://github.com/{MOTIR}/blob/{MOTIR_REV}/pdf/{p}.pdf"
        assert time and time.day == 1 and time.hour == 0
        assert str(time.tz_localize(None).to_period("M") - 1) == p
        yield p, time, v, pub, kcs_url, article, check


def korea_firsts(calendar, mirror, kcs, clocks, tables):
    prices, balances = _prices(mirror)
    vintages = _trade_vintages(mirror, tables)
    rows = calendar.set_index(["series", "period"]).sort_index()
    audit = []

    def use(series, period, time, actual, agency, capture, source, date=None, extra=None):
        key = series, period
        old = rows.loc[key] if key in rows.index else None
        if old is not None:
            assert time == old.time_utc
        calendar_value = old.actual if old is not None else float("nan")
        forecast = old.consensus if old is not None else float("nan")
        proxy = old.source.split(" • ")[0] if old is not None else None
        if series == "kr_exports" and old is None and period in vintages.index:
            forecast = vintages.loc[period, "pre_forecast"]
            proxy = "Obeya " + ICS_VINTAGES[period][0][:7]
        label = agency + (f" • {proxy} forecast" if pd.notna(forecast) else "")
        rows.loc[key, ["time_utc", "actual", "consensus", "source"]] = [
            time, actual, forecast, label]
        audit.append([series, period, time, actual, proxy, calendar_value, actual - calendar_value,
                      pd.notna(forecast), capture, source, date, extra])

    for (series, period), (time, actual, source, stamp) in prices.items():
        name = "BOK" if series == "kr_bok" else "MODS"
        use(series, period, time, actual, f"{name} via FXStreet", stamp, source)
    for period, time, actual, date, kcs_url, article, check in _exports(kcs, clocks, balances, vintages):
        agency = "MOTIR provisional" if article else "KCS provisional • MOTIR board date"
        if not article and not kcs_url:
            agency = "MOTIR via Obeya"
        use("kr_exports", period, time, actual, agency, check, article, date, kcs_url)
    columns = ["series", "period", "time_utc", "initial", "comparison", "calendar_actual",
               "initial_minus_calendar_pp", "has_forecast", "snapshot_utc_or_trade_clock_url",
               "release_or_archive_url", "kcs_post_kst", "official_kcs_url"]
    pd.DataFrame(audit, columns=columns).sort_values(["time_utc", "series"]).to_csv(
        tables / "krin_korea_releases.csv", float_format="%.2f", index=False)
    return rows.reset_index().sort_values("time_utc")[calendar.columns]
