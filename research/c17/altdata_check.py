"""python -m research.c17.altdata_check — check public releases, printing derived checks only."""
from datetime import date, datetime, timedelta
from statistics import mean

from altdata import build, core
from altdata.sources import eia
from scripts.deskpack import deskpack


def check_values(today):
    # Cross-check the public tab's historical official amounts independently.
    doc = deskpack.get("alt-data/alt.json")
    specs = {s["id"]: s for s in build.SERIES}
    seen = set()
    print("Public tab built", doc["built_at"], flush=True)
    for p in doc["series"]:
        name = p["id"]
        if name not in build.TRADE_VALUES:
            continue
        history = dict(zip(p["hist"]["d"], p["hist"]["v"], strict=True))
        end = date.fromisoformat(p["as_of"])
        prior, = [k for k in history if k[:7] == f"{end.year-1}-{end.month:02d}"]
        if name.startswith("kr_"):
            assert p["as_of"][-2:] == prior[-2:] == name[-2:]
        growth = round(history[p["as_of"]] / history[prior] - 1, 4)
        assert p["latest"]["yoy"] == growth
        assert f"YoY {build.pc(growth)} vs {prior}" in build.read(specs[name], p)
        print(name, p["as_of"], build.state(p["as_of"], p["max_lag"], today)[0], "YoY vs", prior, "checked")
        seen.add(name)
    assert seen == build.TRADE_VALUES


def check_weekly(today):
    for code in ("WKJUPUS2", "WGFUPUS2"):
        series = eia.fetch(code)
        dates, rows = list(series.index), series.to_dict()
        last = dates[-1]
        assert last < today
        result = core.weekly(series)["latest"]
        year, week, day = last.isocalendar()
        prior = {}
        for d in dates:
            y, w, wd = d.isocalendar()
            if day != wd or not year-10 <= y <= year:
                continue
            if w == week or (week == 53 and w == 52 and (d + timedelta(weeks=1)).isocalendar().week == 1):
                prior[y] = d
        assert result["week_comp"] == str(prior[year - 1])
        def avg(end, n):
            return mean(rows[end - timedelta(weeks=i)] for i in range(n))
        for key, n in [("wk_yoy", 1), ("yoy4", 4), ("yoy13", 13)]:
            assert result[key] == round(avg(last, n) / avg(prior[year - 1], n) - 1, 4)
        usable = {y: avg(d, 4) for y, d in prior.items() if d < core.COVID[0] or d - timedelta(days=27) > core.COVID[1]}
        assert sorted(usable) == result["seasonal_years"]
        assert result["seasonal_rank"] == 1 + sum(v > usable[year] for v in usable.values())
        print(code, last, build.state(str(last), 13, today)[0], "YoY vs", result["week_comp"],
              "checked 1/4/13w and rank over", len(usable), "seasons")


if __name__ == "__main__":
    today = datetime.now(build.SGT).date()
    check_values(today)
    check_weekly(today)
