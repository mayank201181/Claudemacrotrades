"""Dated Japan export surveys, release-day checks and TradingView revision flags."""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

from krin import _mirror
from krin_korea import FX, FX_COMMITS

# Each entry has the pre-release and post-release Git versions and byte digests.
ICS = "obeya/economic_calendar"
PINS = {
    "2025-08-19": (
        ("e1469adfad235b8681ad7706b773e88f92f0306a",
         "50cd50c74785c076e1c6b18ccce18cdcd6512a1c0854e41f9b8b21e0a1c692b6"),
        ("10c5d073c3a71e23a1155c41d9956f0826737d4f",
         "03f8d8bbf430a946a59e2c1360e856a7797e30a76f5933cd64cfdcf0b99449d0"),
    ),
    "2025-09-16": (
        ("3883cf98fee09818a2772806f2a91531d24918dd",
         "6c1ecd064f37dc2f4b046ed268a50800dbd06e202ecda61b31b43cc6247fd27b"),
        ("0fc19a34a43cd781e281c413d9223ba6293fdb66",
         "bdbccb44073109d34651cfd62afcb253997ecf070f43b783bce5f3df1a430154"),
    ),
    "2025-10-21": (
        ("ffa34acfaf03a07f0768aa469f36114fc7eb2679",
         "9c2ce988769765b22315d4501faaeeb7c6cc0055d89467ad9507b70d0b876333"),
        ("85b673d3c8024ead8c71181f29e200a42c41b1c3",
         "f8b67c21e678dfc18e5d96dc06978974c77575b3446f3a9c0899d6dded836768"),
    ),
    "2025-11-20": (
        ("2c867e0d65fa59e14bbfcf77b9085fd6ed2e54a1",
         "aa6adebeb1a6d6ca863a3a2bbcd7b1a0a0e8c70b4d2c1852b8255a14f459e438"),
        ("f86f5c4cc4d3fec77be44a6ce5a87fe03d8446a4",
         "358a2df15c9e555af06f4405c8480654db5a83035c3069e68611c610df3292b1"),
    ),
    "2025-12-16": (
        ("b93307c484e82496e69fb1374e233bffebaf4e4c",
         "2867e92e20e7bbce3666fd43f053e6485faad7f1176afd6f6e6007ae99487859"),
        ("521d61f70384688a9dad73c1821172b5f7b2936f",
         "4fe08c3c7e6c005ea3fe9d83553908466a7aa7d862e89c9b7043b08dddbd5345"),
    ),
    "2026-01-21": (
        ("0067bbfc8940530e3a9e30e2764f2a9e19fd623d",
         "4d82460a07c07d53ea8d3f7089b40da4c6215adda2f59684e0d0e0ff01d82360"),
        ("a9ca566efab36e33d7a11dd1956624825818f596",
         "edd4b13cf461a61126da5ffd10601dfe5b194e8bbf73fc6af0b894877ef7ab9a"),
    ),
    "2026-02-17": (
        ("907ce22534878e619dbc0fe39e36453cec6a66ec",
         "bc9ed2eebf4a94b4a184f974e446e9f18754956c4aab09cc0aec6dc740a6b7db"),
        ("9ee627d95a9daf31a2d4223eeb5b179fe8e181aa",
         "cc4f34e3bfece6e52868d2a2aff9080a7f86b1ce28fd0d42490fbd9db77a1f72"),
    ),
    "2026-03-17": (
        ("2510db037fd076d151f9e264d3fbef9a6f719f11",
         "9f1fe814872b8e8e377798f140b4ef700c15b2f525dd8e464c5d7ae3d86be37b"),
        ("7d3e0bb4e9679ddf2fa5449deebcfe39cf3c51d1",
         "adba344a970055aab52fa46f63db7d044526a208732a46697a2eccf287863037"),
    ),
    "2026-03-30": (
        ("b4aad0d336bd16b5a731ed4b04db8fafa13f4cd8",
         "9d664b8d12882071fff7873b79cf86ec3405fb05163e40305af86079555a79f2"),
        ("3b35ef04652451d899d1e2a08ba69f2310663991",
         "217306aa34d2f134bc4632aa086d816ee5b40f1c67559a145a1683960540a24f"),
    ),
    "2026-04-21": (
        ("e270f5c4acf0f99dc06e3153b6cf14022b595d4a",
         "7544addc9b71dc73fb085f3a84b9c6de6d3fd1e62b04d4874efa09445cac9c3f"),
        ("27e8811ae2c23a54927efe7f19e47cba43e6e2aa",
         "22ac340c69337f21219806aa525dc7b7977df3eaf28abaaa32e15eb34bf74009"),
    ),
    "2026-04-29": (
        ("762e2345535fca91fb707ea0aa53600e6e0f13bb",
         "c78f7c458f93f8621df2f047d0d67c224231ca4bedac5c0c27e860575cdf6af8"),
        ("c1c08743915eb45512aac247459094497c4b2afa",
         "773cc0321b1f7c03a980539dcbc5446308e43011b3e5c74ad72920962f026ebf"),
    ),
    "2026-05-20": (
        ("b45c4a8402c6c042545a2b113b805a9ea032ff7e",
         "30403bfd9cf0e27b537cfb444de190dcfac8ae8fb6a191a31db86a233be191ef"),
        ("a10e8dcadd834c0428c139908b5e3eeb44538943",
         "19223e1a88b2d6ceeef180f3e34d66d866714310367f56cbd1f3db3b50d9a83a"),
    ),
    "2026-06-16": (
        ("80533bfbd41218b72d2d72018c32672f4311865f",
         "ab2a1bf2beff42cddd306bf59d5e776bcad1eff2d9187c8ea0a725edc30f6369"),
        ("4f6b09dfcca9029420c1aba7b88e894a2fa4ba98",
         "8b08c78f9cbc2a6459d145badf4ed33cc6ef320dd16b2bfa30d1d6fd533f1ebe"),
    ),
}


def _ics_row(raw, title):
    text = re.sub(r"\r?\n[ \t]", "", raw.decode())
    event, = [e for e in text.split("BEGIN:VEVENT") if title in e]
    fields = dict(line.split(":", 1) for line in event.splitlines() if ":" in line)
    release = pd.Timestamp(fields["DTSTART"], tz="Asia/Shanghai").tz_convert("UTC")
    stamp = pd.Timestamp(fields["DTSTAMP"])
    values = re.search(r"今值: ([-.0-9]+)%?.*预期: ([-.0-9]+)%?", event)
    actual, survey = [float(v) if v != "--" else np.nan for v in values.groups()]
    return release, stamp, fields["UID"], actual, survey


def _paired_snapshots(ff, wanted, fetch):
    """Pair the already-published forecast with the same-event first actual."""
    events = {
        "Trade Balance": [("jp_exports", "出口同比")],
        "Prelim Industrial Production m/m": [("jp_ip", "工业产出环比初值"),
                                              ("jp_retail", "零售销售同比")],
    }
    rows = []
    jp = ff.loc[(ff.Currency == "JPY") & ff.Event.isin(events)].copy()
    wall = pd.to_datetime(jp.DateTime.str[:19])
    jp["time_utc"] = wall.dt.tz_localize("Europe/Helsinki").dt.tz_convert("UTC")
    for r in jp.itertuples():
        when = r.time_utc
        day = when.strftime("%Y-%m-%d")
        if day not in PINS or events[r.Event][0][0] not in wanted:
            continue
        tokyo = when.tz_convert("Asia/Tokyo")
        if tokyo.strftime("%H:%M") != "08:50":
            raise ValueError("Unexpected Japanese release time")
        month = tokyo.tz_localize(None).to_period("M") - 1
        captures = []
        for delay, (revision, digest) in zip([-1, 360], PINS[day]):
            key = (when + pd.Timedelta(minutes=delay)).strftime("%Y-%m-%dT%H_%M_%SZ")
            url = f"https://raw.githubusercontent.com/{ICS}/{revision}/economic_jp.ics"
            captures.append((fetch(f"ob_jp_{key}.ics", url, digest), url))
        for series, label in events[r.Event]:
            title = f"日本{month.month}月{label}"
            pre, post = [_ics_row(raw, title) for raw, _ in captures]
            if not (pre[0] == when == post[0] and pre[1] < when < post[1]
                    and post[1] < when + pd.Timedelta(hours=6) and pre[2] == post[2]
                    and pd.isna(pre[3]) and pd.notna(post[3])):
                raise ValueError(f"Unverified Japanese snapshot on {day}")
            rows.append([series, when, str(month), post[3], pre[4], f"Obeya • {label}",
                         pre[1], post[1], captures[0][1], captures[1][1]])
    return pd.DataFrame(rows, columns=["series", "time_utc", "period", "actual", "consensus",
                                       "source", "pre_utc", "post_utc", "pre_url", "post_url"])


def check_early_firsts(firsts, ff, fetch, tables):
    compare = _paired_snapshots(ff, {"jp_ip", "jp_retail"}, fetch)
    pairs = firsts.merge(compare, on=["series", "time_utc", "period"], validate="one_to_one")
    if len(pairs) != 4 or not pairs.actual_x.eq(pairs.actual_y).all():
        raise ValueError("Inconsistent first prints for Japan")
    pairs["obeya_minus_ff_forecast_pp"] = (pairs.consensus_y - pairs.consensus_x).round(3)
    pairs[["series", "time_utc", "period", "pre_utc", "post_utc",
           "obeya_minus_ff_forecast_pp", "pre_url", "post_url"]].to_csv(
               tables / "asia_early_checks.csv", index=False)


def export_firsts(staged, ff, fetch, tables):
    """Extend exports between calendars. Correct revised TV values without changing TV surveys."""
    early = _paired_snapshots(ff, {"jp_exports"}, fetch)
    if len(early) != 11 or early.consensus.isna().sum() != 1:
        raise ValueError("Incomplete export snapshots")
    rows = []
    for date, stamp, rev in FX_COMMITS:
        if not date.endswith("-22"):
            continue
        file = "docs/calendar.json"
        raw = _mirror(FX, rev, file, f"fx_{date}.json", None)
        for item in json.loads(raw):
            if item["country"] != "JP" or item["name"] != "Exports (YoY)" or not item["actual"]:
                continue
            release = pd.Timestamp(item["date_utc"])
            if not release < pd.Timestamp(stamp) < release + pd.Timedelta(days=8):
                raise ValueError("Stale FXStreet snapshot")
            rows.append([release, float(item["actual"]), float(item["consensus"]), rev[:7],
                         pd.Timestamp(stamp), f"https://github.com/{FX}/blob/{rev}/{file}"])
    fx = pd.DataFrame(rows, columns=["time_utc", "first", "forecast", "pin", "post_utc", "post_url"])
    overlap = staged.merge(fx, on="time_utc", validate="one_to_one")
    if len(overlap) != len(staged) or not overlap.consensus.eq(overlap.forecast).all():
        raise ValueError("TradingView and FXStreet export calendars differ")
    common = early.merge(fx, on="time_utc", validate="one_to_one")
    if len(common) != 1 or not common.actual.eq(common["first"]).all():
        raise ValueError("Obeya and FXStreet first prints disagree")
    early["survey_used"] = np.where(early.time_utc.isin(fx.time_utc), "TV",
                                     np.where(early.consensus.isna(), "missing", "Obeya"))
    overlap["source"] = "FXStreet " + overlap.pin + " • TV survey"
    overlap["survey_used"] = "TV"
    overlap["first_minus_staged_pp"] = (overlap["first"] - overlap.actual).round(3)
    overlap["actual"] = overlap["first"]
    combined = pd.concat([early, overlap], ignore_index=True)
    combined[["period", "time_utc", "source", "survey_used", "pre_utc", "post_utc",
              "first_minus_staged_pp", "pre_url", "post_url"]].to_csv(
                  tables / "asia_exports.csv", index=False)
    return combined.drop_duplicates("period", keep="last")
