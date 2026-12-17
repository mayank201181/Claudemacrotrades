"""G2-14. The real test compares public Treasury closes with a derived edition.

Set C07_CACHE to a directory containing seasonality/ from seasonality-data.
Set C06_CACHE to a directory containing public_treasury/ from the audit, or
run python -m research.c07.g2.test_alignment to read the official annual files
in memory. --out writes a derived test edition outside the checkout.
"""
from bisect import bisect_right
import csv
from datetime import date, timedelta, datetime
from decimal import Decimal
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pytest
from seasonality import build, core, alignment

SEED = 20261217
CUT = date.fromisoformat(str(SEED))
DAY = timedelta(days=1)


def fixture(missing=(), **meta):
    dates = [CUT - n*DAY for n in range(3000,-1,-1) if (CUT-n*DAY).weekday()<5
             and (CUT-n*DAY).strftime("%m-%d") not in ("01-01", "12-25") and CUT-n*DAY not in missing]
    m = dict(id="TEST", unit="price", asset_class="FX", calendar="FX", status="ok")
    return core.Series({**m,**meta}, dates, np.arange(len(dates)) + 100)


def test_offsets_unknown_calendar_and_missing_anchors():
    for cal in ("", None, "NO_CALENDAR"):
        assert "unavailable" in alignment.month_end(fixture(calendar=cal),[CUT],CUT)
    for cadence in ("print","archive","monthly","weekly","unknown"):
        assert "unavailable" in alignment.month_end(fixture(cadence=cadence),[CUT],CUT)
    assert "unavailable" in alignment.month_end(fixture(source="EIA"),[CUT],CUT)
    row, first = alignment.month_end(fixture(), [CUT.replace(day=25), CUT.replace(month=1, day=1)],CUT)["entries"]
    assert row["reference"] == str(CUT.replace(day=24)) and first is None
    assert row["left"] == sum(CUT.replace(day=i).weekday()<5 for i in range(26,32))
    match = row["years"][0]
    start = date.fromisoformat(match["aligned"]["start"])
    assert start.year == CUT.year-1
    assert match["aligned"]["ends"][0][1] > 0
    assert row["years"][-1]["original"] is None
    broken = alignment.month_end(fixture([start]), [CUT.replace(day=25)],CUT)
    assert broken["entries"][0]["years"][0]["aligned"] is None


def test_unobserved_intermediate_session_and_future_close_withheld():
    target = CUT.replace(month=2, day=26)
    s = fixture()
    control = alignment.month_end(s,[target],CUT)["entries"][0]
    aligned = control["years"][0]["aligned"]
    end = date.fromisoformat(aligned["ends"][0][0])
    start = date.fromisoformat(aligned["start"])
    omitted = s.d[s.at_or_before(start)+1].astype(object)
    assert start < omitted < end
    for series, latest in [(fixture([omitted]),CUT),(s,end-DAY)]:
        row = alignment.month_end(series,[target],latest)["entries"][0]
        assert row["years"][0]["aligned"]["ends"] == [None]*len(core.HORIZONS)


def test_unsupported_calendar_years_are_local_to_the_affected_window():
    assert not alignment._month("XSTO", 2023, 12)
    assert alignment._month("XSTO", 2024, 12)
    for calendar,year in [('FX+TWD',2027), ('HUF',2012), ('FX+CNY',2027), ('FX+INR',2017)]:
        assert not alignment._month(calendar, year, 1)
    study = alignment.month_end(fixture(calendar='XSTO'),[CUT],CUT)['entries'][0]
    assert 'unsupported' not in study['years'][1]
    assert study['years'][2]['unsupported']
    assert alignment.month_end(fixture(calendar='FX+TWD'), [date(2027,1,6)],CUT)['entries'][0]['unsupported']
    for year,days in alignment._BOT.items():
        for month in range(1,13):
            joint = alignment._month('FX+THB',year,month)
            assert joint == tuple(d for d in alignment._month('FX',year,month)
                                  if d.strftime('%m%d') not in days)


def test_year_rolls_follow_actual_selected_closes_with_six_day_slack():
    s = fixture()
    entries = [date(2026,12,31), date(2027,1,1), date(2027,1,6), date(2027,1,7)]
    masks = alignment.year_rolls(s, entries)
    assert set(masks) == {'1','2'} and masks['2']==0
    assert masks["1"] & 31 == 31


def test_build_adds_only_derived_fields_and_compact_pairs(tmp_path):
    s=fixture()
    meta=build.build({"asof":str(CUT)},[(s.meta,s.d,s.c)],tmp_path)
    assert meta["coverage"]["built"] == 1
    blob=(tmp_path/"deep/test.json").read_bytes()
    assert hashlib.sha256(blob).hexdigest()==meta["sha256"]["deep/test.json"]
    detail=json.loads(blob)["month_end"]
    assert detail["calendar"]=="FX"
    assert len(detail["entries"]) == core.OFFSETS
    assert detail["entries"][0]["years"][0]["original"].keys()=={"start","ends"}
    published=json.loads((tmp_path/"upcoming.json").read_bytes())["TEST"]
    assert published==core.per_year(s,core.weekdays_after(CUT,core.OFFSETS))
    assert meta["series"][0]["month_end_5d"]==alignment.digest5(detail)
    assert all(x["n"]==5 for x in alignment.digest5(detail))


def treasury(cut, cache):
    base = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates"
    data={}
    for year in range(cut.year-21, cut.year+1):
        url=f"{base}.csv/{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"
        raw = (cache/f"{year}.csv").read_bytes() if cache else urlopen(url,timeout=40).read()
        for r in csv.DictReader(StringIO(raw.decode("utf-8-sig"))):
            d=datetime.strptime(r["Date"],"%m/%d/%Y").date()
            if d<=cut and r.get("10 Yr") not in (None,"","N/A"):
                data[d]=int(Decimal(r["10 Yr"])*1000)
    return data


def verify(root, cache, output=None):
    meta=json.loads((root/"meta.json").read_bytes())
    cut=date.fromisoformat(meta["asof"])
    raw=(root/"upcoming.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest()==meta["sha256"]["upcoming.json"]
    key="CRV_US_GOV_10Y"
    published=json.loads(raw)[key]
    by_day=treasury(cut,cache)
    dates=sorted(by_day)
    settings=dict(id=key,asset_class="Rates",calendar="XSIF",unit="bp",status="ok")
    s=core.Series(settings,dates,[by_day[d]/10 for d in dates])
    entries=list(map(date.fromisoformat,meta["entries"]))
    control=alignment.month_end(s,entries,cut)["entries"]
    assert core.per_year(s,entries)==published
    count=shifted=0
    for i,item in enumerate(control):
        if not item:
            continue
        for j,pair in enumerate(item["years"]):
            a,b=pair["original"],pair["aligned"]
            if not a or not b:
                continue
            t=date.fromisoformat(pair["target"])
            standard=dates[bisect_right(dates,t)-1]
            assert a["start"]==str(standard)
            candidate=date.fromisoformat(b["start"])
            assert candidate.month==standard.month and candidate.year==standard.year
            # Count actual Treasury publication days through that month's end,
            # independently of the calendar helper used to choose the dates.
            month=[d for d in dates if (d.year,d.month)==(t.year,t.month)]
            assert len(month)-1-month.index(standard)==pair["left"]
            assert month[-item["left"]-1]==candidate
            for k,h in enumerate(meta["horizons"]):
                if not a["ends"][k] or not b["ends"][k]:
                    continue
                for side in (a,b):
                    d=date.fromisoformat(side["start"])
                    end=dates[dates.index(d)+h]
                    assert side["ends"][k]==[str(end),by_day[end]-by_day[d]]
                assert a["ends"][k][1]==published[i][k][j]
                count+=1
                shifted+=a["start"]!=b["start"]
    assert count>0 and shifted>0
    print(cut,key,count,"paired windows,",shifted,"different entry dates")
    if output:
        assert not output.resolve().is_relative_to(Path.cwd().resolve())
        build.build({"asof":str(cut)},[(settings,s.d,s.c)],output)


@pytest.mark.skipif(not os.getenv("C07_CACHE") or not os.getenv("C06_CACHE"), reason="optional external snapshots")
def test_treasury_public_edition():
    verify(Path(os.environ["C07_CACHE"])/"seasonality",Path(os.environ["C06_CACHE"])/"public_treasury")


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--treasury",type=Path)
    args=parser.parse_args()
    verify(Path(os.environ["C07_CACHE"])/"seasonality",args.treasury,args.out)
