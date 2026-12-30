"""Read-only offline validation. Run with python -B research/d15/code/verify.py."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from PIL import Image
import numpy as np
import pandas as pd

D = Path(__file__).resolve().parents[1]
TASK = D.parents[1] / "astra_tasks/D15_daily_2026-12-29.md"
SHA = "c2e1c8c4e0fd895175de45fc13c9cdafaf8ee662086d574dedf2ad6fd8ae56b9"
AS_OF = "2026-12-28"


def verify_priority():
    paths = pd.read_csv(D / "t01_paths.csv")
    assert not paths.duplicated(["asset", "date"]).any() and len(paths) == 239 * 5
    assert (paths.pre < paths.date).all()
    for a, b, total in [("h1", "to_c", "total0"), ("c1", "day2", "c2")]:
        p = paths[[a, b, total]].dropna()
        np.testing.assert_allclose((1+p[a]/10000) * (1+p[b]/10000), 1+p[total]/10000, atol=1e-9)
    first = paths[(paths.asset == "USDJPY") & (paths.h1 < 0)]
    for category, expected in [("miss", (43, 26, 24, 24, 9, 13, 14)),
                               ("ordinary", (48, 17, 28, 27, 9, 12, 19)),
                               ("all", (107, 49, 59, 58, 21, 29, 38))]:
        g = first if category == "all" else first.loc[first.group == category]
        counts = (len(g), *g[["to_c", "c1", "c2"]].gt(0).sum(),
                  *g[["total0", "total1", "total2"]].ge(0).sum())
        assert counts == expected, (category, counts)
    gold = pd.read_csv(D / "t01_gold_check.csv")
    s = gold.loc[gold.spot_only].dropna(subset=["c2","gc_daily_c2"])
    assert len(s)==184 and (s.c2*s.gc_daily_c2>0).sum()==182
    m = s[s.group.eq("miss")]
    assert len(m)==44 and (m.c2*m.gc_daily_c2>0).all()
    for key,h,n in [("miss",37,50),("ordinary",49,103),("all",122,216)]:
        sub = gold if key=="all" else gold[gold.group==key]
        assert (sub.c2.gt(0).sum(),sub.c2.count())==(h,n)
    alt = pd.read_csv(D / "t01_gold_sensitivity.csv").query("group == 'miss'")
    assert alt.c2.count()==48 and alt.c2.gt(0).sum()==35
    clocks = pd.read_csv(D / "t01_gold_clock.csv")
    at = clocks.query("offset_min == 0")
    assert (len(at),at.n_gc.sum(),at.intervals.sum()) == (239,3818,267788)
    assert clocks.groupby("offset_min").gc_abs_bp.median().idxmin()==0
    assert clocks.groupby("offset_min").eur_corr.median().idxmax()==0
    turns = pd.read_csv(D / "t02_calendar.csv").query("family == 'Turn'")
    assert turns.start.str[:4].astype(int).tolist() == list(range(1990, 2027))
    mof = pd.read_csv(D / "t02_interventions.csv")
    assert not mof.date.duplicated().any() and (len(mof), mof.near.sum(), mof.holiday.sum()) == (45, 14, 3)
    t = pd.read_csv(D / "t02_cases.csv").query("family == 'Turn'").dropna(subset=["shut"])
    assert len(t) == 24 and (t.shut_low < -4).sum() == 2
    np.testing.assert_allclose((1+t.dec/100) * (1+t.jan/100), 1+t.shut/100, atol=2e-7)
    z = pd.read_csv(D / "t03_summary.csv").query("era == '1990-2026' and h == 5 and asset == 'Size'")
    for screen, hits, n in [("Both1", 11, 20), ("Both5", 29, 45), ("Low", 93, 138), ("Prior1", 22, 29)]:
        r = z.loc[z.screen == screen].iloc[0]
        assert (r.hits, r.n) == (hits, n)
    links = pd.read_csv(D / "t03_links.csv")
    legs = pd.read_csv(D / "t03_link_dates.csv")
    assert len(legs)==556 and links.shape[0]==96
    expected = np.where(legs.asset.isin(["NKY","KOSPI"]), -legs.asset_change, legs.asset_change)
    assert (legs.VIX*legs.MOVE<0).all()
    assert np.array_equal(expected*legs.MOVE>0,legs.closer_to.eq("MOVE"))
    for r in links.itertuples():
        g=legs.loc[legs.h.eq(r.h)&legs.screen.eq(r.screen)&legs.asset.eq(r.asset)&legs.date.ge(r.era[:4])]
        assert (len(g),g.closer_to.eq("MOVE").sum())==(r.n,r.MOVE)
        assert r.n==r.MOVE+r.VIX and r.base_n==r.base_MOVE+r.base_VIX
    annual = pd.read_csv(D / "t03_season.csv").query("era == '1990-2026' and asset == 'VIX'")
    assert annual.set_index("length").hits.to_dict() == {3: 29, 2: 16, 7: 14}
    m = pd.read_csv(D / "t03_nearest.csv")
    assert m.groupby(["screen", "asset"]).size().eq(5).all() and (m.pre_mark < m.date).all()



def pre_event_legs():
    legs = pd.read_csv(D / "pre_turns.csv")
    assert len(legs) == 4280 and legs.complete.sum() == 4218
    keys = ["series","anchor","state_as_of","field"]
    assert not legs.duplicated(["topic",*keys]).any()
    assert (legs.start<=legs.dec_close).all() and (legs.dec_close<legs.end).all()
    assert (legs.end<=legs.state_as_of).all() and (legs.state_as_of<=legs.anchor).all()
    assert (legs.dec_close.str[:4]==legs.start.str[:4]).all()
    assert (legs.end.str[:4].astype(int)==legs.start.str[:4].astype(int)+1).all()
    assert (legs.first_sessions+legs.second_sessions==legs.field.str[1:].astype(int)).all()
    assert legs.loc[legs.complete,["to_dec","from_dec"]].notna().all().all()
    total=legs.to_dec+legs.from_dec
    total+=np.where(legs.unit.eq("%"),legs.to_dec*legs.from_dec/100,0)
    legs["actual"]=total.where(legs.complete)
    matches=0
    for n,suffix,asset,anchor,stop in [
        (1,"paths","asset","date","pre"), (4,"paths","asset","date","pre"),
        (6,"cases","code","date","pre"), (7,"months","code","date","date"),
        (10,"states","asset","date","pre_date"), (11,"january","asset","signal","prior"),
        (11,"january","asset","signal","before_last"), (12,"reactions","symbol","date","start")]:
        b=pd.read_csv(D/f"t{n:02d}_{suffix}.csv")
        z=pd.DataFrame(dict(series=b[asset],anchor=b[anchor],state_as_of=b[stop]))
        for field in ("w5","w21","y5","y21"):
            z[field]=b[("day_before_" if stop=="before_last" else "")+field]
        calc=z.melt(id_vars=keys[:-1],var_name="field",value_name="expected")
        check=legs.loc[legs.topic.eq(n)].merge(calc,on=keys).drop_duplicates()
        np.testing.assert_allclose(check.expected,check.actual,atol=.0002,equal_nan=True)
        matches+=len(check)
    assert matches==3171
    print("4,280 pre-event turn rows checked,",matches,"field comparisons")


def check_files():
    rows = 0
    files = [p for p in D.rglob("*") if p.is_file() and ".cache" not in p.parts
             and "__pycache__" not in p.parts]
    for path in files:
        assert path.stat().st_size > 0, path
        if path.suffix == ".csv":
            with path.open(newline="", encoding="utf-8-sig") as f:
                reader = csv.reader(f)
                fields = next(reader)
                for i, row in enumerate(reader, start=2):
                    assert len(row) == len(fields), (path.name, i, len(fields), len(row))
                    assert not any(x.lower() in ("inf", "-inf", "+inf") for x in row), path.name
                    rows += 1
        if path.suffix == ".py":
            assert path.is_relative_to(D / "code")
            compile(path.read_text(), str(path), "exec")
        if path.suffix == ".md":
            width = None
            for line in path.read_text().splitlines():
                if line.startswith("|"):
                    ncol = len(re.findall(r"(?<!\\)\|",line))
                    assert width is None or width==ncol, (path.name,line)
                    width = ncol
                else:
                    width = None
            for target in re.findall(r"\]\(([^)\n]+)\)", path.read_text()):
                if target.startswith(("https://", "http://", "#")):
                    continue
                addr = (path.parent / target.split("#")[0]).resolve()
                assert addr.exists(), (path.name, target)
                assert ".cache" not in addr.parts, (path.name, target)
        if path.suffix == ".png":
            assert path.parent == D / "charts"
            with Image.open(path) as im:
                assert im.width >= 640 and im.height >= 240
                im.verify()
        if path.suffix == ".svg":
            assert path.parent == D / "charts"
            assert ET.parse(path).getroot().tag.endswith("svg")
    print(len(files), "files read,", rows, "CSV records consistent")


def editorial():
    report = (D / "stands_out.md").read_text()
    digest = json.loads((D / "codex_research.json").read_text())
    n = len(digest)
    assert n in (3, 7, 12)
    keys = set("topic headline n base_rate caveat assets as_of why_rejected".split())
    assert [r["topic"] for r in digest] == list(range(1, n+1))
    for r in digest:
        assert set(r) == keys and isinstance(r["n"], int) and r["n"] >= 0
        assert isinstance(r["assets"], list) and len(r["assets"])
        assert isinstance(r["why_rejected"], str)
        assert all(r[k] for k in ("headline", "base_rate", "caveat", "as_of"))
        assert pd.Timestamp(r["as_of"]) <= pd.Timestamp(AS_OF)
    chunks = re.split(r"^## (\d+)\. ", report, flags=re.M)
    assert list(map(int, chunks[1::2])) == list(range(1, n+1))
    assert 1 <= len(re.findall(r"^- ", chunks[0], re.M)) <= 8
    for i, text in enumerate(chunks[2::2], 1):
        assert len(re.findall(r"!\[.*?\]\(charts/", text)) == 1, i
        assert sum(line.startswith("|") for line in text.splitlines()) >= 3, i
    confirm = (D / "confirm_candidates.md").read_text()
    assert 0 <= len(re.findall(r"^## ", confirm, flags=re.M)) <= 3
    coverage = (D / "completeness.md").read_text()
    counts = Counter()
    for i in range(1, n+1):
        entries = [s for s in coverage.splitlines() if re.match(rf"^\|\s*0?{i}\s*\|", s)]
        assert len(entries) >= 6, (i, len(entries))
        for row in entries:
            status = row.split("|")[3].strip()
            assert status in ("done", "partial", "not done"), row
            counts[status] += 1
    for status in ("done", "partial", "not done"):
        assert f"{counts[status]} {status}" in coverage.splitlines()[2]
    assert f"{sum(counts.values())} topic checks" in coverage.splitlines()[2]
    print(n, "topics,", dict(counts), "per-topic coverage rows")


if __name__ == "__main__":
    assert sha256(TASK.read_bytes()).hexdigest() == SHA
    check_files()
    verify_priority()
    pre_event_legs()
    editorial()
