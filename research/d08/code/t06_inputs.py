"""D08 §6. Frozen public research snapshots, without venue access or external code execution."""
import calendar
from datetime import date, timedelta
from hashlib import file_digest
from pathlib import Path
import re

import numpy as np
import pandas as pd
import requests

from sources import CACHE, CODE, NY, WORK, verify
from t05_inputs import panel

ROOT = WORK / "t06"
PIN = "ccaa2211657fa37e917887ba79306e8b7816bbf4"
URL = "https://raw.githubusercontent.com/Romain-Alm/230gb-pm-fx/" + PIN + "/"
START = pd.Timestamp("2024-01-01")
LAST = pd.Timestamp("2026-09-23")  # The following day is partial on both venues.
REGION = (r"\b(?:israel\w*|iran\w*|leban\w*|syria\w*|gaz[ae]\w*|hamas|palestin\w*|west bank|"
          r"hezboll\w*|houth\w*|yemen\w*|iraq\w*|tehran|strait of hormuz|netanyahu|tel aviv|idf|"
          r"qatar\w*|kuwait\w*|uae|oman|bahrain|dubai|saudi\w*|middle east|persian gulf|red sea|"
          r"beirut|jordan|damascus|dimona|natanz|isfahan|fordo\w*)\b")
CEASE = r"\b(?:cease[ -]?fire|truce)\b"
STRIKE = r"\b(?:(?:air[ -]?)?strikes?|attacks?)\b"
EX_CEASE = (r"\b(?:call for|cancelled|broken|break|end|ends|over|not|no|before oil|board|peace|"
            r"first|endorse|next|phase|trump|russia|or|ukraine|warsh|visits|agreement/ceasefire)\b")
EX_STRIKE = (r"\b(?:odds|peace|survive|agree|end|board|no|nor|first|next|not|arch|claim|fact|"
             r"nothing|time|times|(?:1|one) country|countries|fed|response|refuels|responsibility|"
             r"leaked|accuse|oslo|state that|with the attacks)\b")
MONTHS = {s.lower(): k for names in (calendar.month_name, calendar.month_abbr)
          for k, s in enumerate(names) if s}
DEADLINE = re.compile(r"\b(by|through|before|in) (?:\w+day )?(?:(20\d{2})|("
                      + "|".join(MONTHS) + r")(?: (\d{1,2}))?(?:,? (20\d{2}))?)\?*$")


def inputs():
    verify()
    ROOT.mkdir(parents=True, exist_ok=True)
    paths = {}
    for r in pd.read_csv(CODE / "t06_sources.csv").itertuples():
        assert r.url.startswith(URL) and Path(r.file).name == r.file
        path = CACHE / r.file if (CACHE / r.file).is_file() else ROOT / r.file
        if not path.exists():
            res = requests.get(r.url, timeout=120, allow_redirects=False,
                               headers={"User-Agent": "D08-public-research/1.0"})
            assert res.status_code == 200, (r.file, res.status_code)
            path.write_bytes(res.content)
        with path.open("rb") as stream:
            assert file_digest(stream, "sha256").hexdigest() == r.sha256, r.file
        paths[r.file] = path
    # Only inspect the authors' definitions. No external code is run.
    assert "16:00 London" in paths["research-pm.md"].read_text()
    assert "strictly after" in paths["panel.txt"].read_text()
    assert "prefilter" in paths["universe.txt"].read_text()
    assert "Yes probability" in paths["schema.md"].read_text()
    return paths


def deadline(title, created):
    """Date encoded in the question, not the eventual resolution or event-family metadata."""
    match = DEADLINE.search(title)
    if not match:
        return None
    mode, year_only, month, day, year = match.groups()
    if year_only:
        if mode in ("before", "in"):
            return date(int(year_only) - int(mode == "before"), 12, 31)
        return None
    if mode in ("by", "through") and not day:
        return None
    origin = created.tz_convert(NY).date()

    def fixed(y):
        a = MONTHS[month]
        b = int(day) if day else 1 if mode == "before" else calendar.monthrange(y, a)[1]
        return date(y, a, b) - timedelta(days=int(mode == "before"))

    result = fixed(int(year) if year else origin.year)
    if result < origin and not year:
        result = fixed(origin.year + 1)
    if result < origin:
        return None
    return result


def universe(paths):
    keep = ["platform", "platform_id", "event_key", "title", "market_type", "outcome_names",
            "created_at", "opened_at", "end_date", "resolution_resolved_at"]
    m = pd.read_parquet(paths["pub_pm_markets.parquet"], columns=keep)
    assert len(m) == 124626 and set(m.platform) == {"polymarket", "kalshi"}
    t = m.title.str.lower().str.strip().str.replace(r"\s+", " ", regex=True).fillna("")
    choose = m.market_type.eq("BINARY") & t.str.contains(REGION)
    yes_no = m.loc[choose, "outcome_names"].map(lambda a: np.array_equal(a, ["Yes", "No"]))
    eligible = m.loc[yes_no[yes_no].index].copy()
    x = t.loc[eligible.index]
    a = x.str.contains(CEASE) & ~x.str.contains(EX_CEASE)
    b = x.str.contains(STRIKE) & ~x.str.contains(EX_STRIKE)
    assert not (a & b).any()
    u = eligible[a | b].copy()
    u["theme"] = np.where(a.loc[u.index], "Ceasefire", "Strike")
    u["deadline"] = pd.to_datetime([deadline(t[i], v) for i, v in u.created_at.items()])
    u = u.dropna(subset=["deadline"])
    u["attack"] = t.loc[u.index].str.contains("attack")
    u["extension"] = t.loc[u.index].str.contains("contin|exten")
    u["iran"] = t.loc[u.index].str.contains(r"\b(?:iran\w*|tehran|fordow)\b")
    assert u.platform.eq("polymarket").all() and u.platform_id.is_unique
    assert u[~u.attack].theme.value_counts().to_dict() == {"Ceasefire": 157, "Strike": 413}
    assert u.event_key.notna().all()
    return u.drop(columns=["outcome_names", "market_type"])


def oil_series():
    """Same one-barrel return convention as T05. Use each observed oil close once."""
    curve = panel()[0]
    d = curve.index.to_series()
    frame = pd.DataFrame(index=curve.index)
    frame["prev2"], frame["pre"], frame["end1"] = d.shift(2), d.shift(), d.shift(-1)
    # Deduct the incoming leg's entry price if the contract switched at the prior mark.
    before = curve.CO1.where(~curve.switch, curve.CO2).shift()
    pnl = (curve.CO1 - before).round(2)
    assert np.allclose(pnl.dropna(), (curve.CO1 + curve.credit1).diff().dropna())
    frame["D0"] = 100 * pnl / curve.CO1.shift()
    frame["prev"], frame["next"] = frame.D0.shift(), frame.D0.shift(-1)
    frame["roll"] = curve.switch | curve.switch.shift(fill_value=False) | curve.switch.shift(2, fill_value=False)
    frame["calendar"] = (frame.end1 - frame.prev2).dt.days.eq(3)
    frame["gap"] = (d - frame.pre).dt.days
    return curve.CO1, frame


def matches(paths, u, oil):
    fields = ["platform", "platform_id", "snap_date", "last_ts", "px_last", "px_vwap_1h",
              "volume_usd", "n_trades"]
    raw = pd.read_parquet(paths["pub_pm_daily.parquet"], columns=fields)
    assert len(raw) == 1873553
    for _, block in raw.groupby("platform"):
        last = block.last_ts.max().tz_convert("Europe/London").tz_localize(None)
        assert last.normalize() == LAST + pd.Timedelta(days=1) and last.hour < 16
    d = raw.merge(u, on=["platform", "platform_id"], validate="many_to_one")
    d["event"] = pd.to_datetime(d.pop("snap_date"))
    d = d[d.event.between(START, LAST) & d.event.isin(oil.index)].copy()
    assert not d.duplicated(["event", "platform_id"]).any()
    snap = (d.event + pd.Timedelta(hours=16)).dt.tz_localize("Europe/London")
    d["age"] = (snap - d.last_ts).dt.total_seconds() / 3600
    assert (d.age.gt(0) & d.age.le(25)).all()
    assert d.px_last.between(0, 1).all()
    d["pp"] = d.px_last * 100
    d["vwap"] = d.px_vwap_1h * 100
    d["active"] = d.resolution_resolved_at.isna() | d.resolution_resolved_at.gt(snap)
    d["live"] = d.active & d.pp.between(1, 99)
    d["liquid"] = (d.volume_usd >= 1000) & (d.n_trades >= 5)
    d["lead"] = (d.deadline - d.event).dt.days
    d = d.join(oil[["pre", "roll", "calendar", "gap"]], on="event")
    past = ["event", "last_ts", "age", "pp", "vwap", "live", "liquid", "volume_usd"]
    lag = d[["platform_id", *past]].rename(columns={f: "old_" + f for f in past})
    x = d.merge(lag, left_on=["platform_id", "pre"], right_on=["platform_id", "old_event"],
                validate="one_to_one")
    assert x.old_last_ts.lt(x.last_ts).all()
    x["change"] = (x.pp - x.old_pp).round(2)
    x["vwap_change"] = (x.vwap - x.old_vwap).round(2)
    x["open"] = x.live & x.old_live & x.lead.ge(2)
    x["fresh"] = (x.old_age < 6) & (x.age < 6)
    x["eligible"] = x.open & x.fresh & x.liquid & x.old_liquid
    x["base"] = x.eligible & ~x.attack
    assert x.loc[x.base, "created_at"].le(x.loc[x.base, "old_last_ts"]).all()
    return x.sort_values(["theme", "event", "platform_id"])
