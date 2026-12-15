"""Check the dated D01 deliverables. No network calls or new data."""
import json
import re
from pathlib import Path

import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def csv(name):
    return pd.read_csv(ROOT / "tables" / (name + ".csv"))


def dated_rows(name):
    text = (ROOT / "tables" / (name + ".md")).read_text(encoding="utf8")
    return [line.split("|")[1:-1] for line in text.splitlines()
            if re.match(r"^\| \d{4}-\d\d-\d\d", line)]


def documents():
    doc = (ROOT / "stands_out.md").read_text(encoding="utf8")
    cards = json.loads((ROOT / "codex_research.json").read_bytes())
    sections = re.split(r"(?m)^## \d+\. ", doc)
    assert len(sections) == 10 and len(cards) == 9
    bullets = re.findall(r"(?m)^\d+\. .+$", sections[0])
    assert 1 <= len(bullets) <= 8 and all("n=" in b for b in bullets)
    assert len({c["topic"] for c in cards}) == 9
    for i, (section, card) in enumerate(zip(sections[1:], cards, strict=True), 1):
        assert "\n|---" in section or "\n|:--" in section
        assert len(re.findall(r"!\[.*?\]\(charts/t" + str(i) + r"_.*?\.png\)", section)) == 1
        assert set(card) == {"topic", "headline", "n", "caveat", "assets", "as_of"}
        assert isinstance(card["assets"], list) and all(card.values())
        assert isinstance(card["n"], int) and card["n"] > 0
        assert card["as_of"] == ("2026-12-08" if i in (4, 6) else "2026-12-14")
    for page in ROOT.rglob("*.md"):
        text = page.read_text(encoding="utf8")
        for link in re.findall(r"\]\(([^)]+)\)", text):
            if link.startswith("https://"):
                continue
            path, _, fragment = link.partition("#")
            target = (page.parent / path).resolve() if path else page
            assert target.is_relative_to(ROOT) and target.is_file(), (page, link)
            if fragment:
                headings = re.findall(r"(?m)^#+ (.+)$", target.read_text(encoding="utf8"))
                assert fragment in [s.lower().replace(" ", "-") for s in headings], link
        width = None
        for line in text.splitlines():
            if not line.startswith("|"):
                width = None
                continue
            width = width or line.count("|")
            assert width == line.count("|"), (page, line)
    images = list((ROOT / "charts").glob("*.png"))
    assert len(images) == 9
    for path in images:
        with Image.open(path) as image:
            assert image.width > 1200 and image.height > 600
            image.verify()
    return cards


def figures():
    paths = csv("t1_boj_paths")
    assert paths.groupby("decision").size().eq(21).all()
    assert paths.groupby("decision").fixes_after_decision.nunique().eq(21).all()
    final = paths[paths.fixes_after_decision == 20]
    assert len(dated_rows("t1_yen")) == 54 + 9 + 6
    assert round(final.change_from_decision_pct.median(), 2) == -.13
    rows = dated_rows("t2_hikes")
    assert len(rows) == 18
    pairs = [tuple(float(x.replace("−", "-")) for x in row[3].split("/")[:2])
             for row in rows if "†" not in row[0] and "+" in row[3].split("/")[0]]
    assert sum((1+d/100) * (1+w/100) <= 1 for d, w in pairs) == 8
    flows, trade = csv("t3_streaks"), csv("t3_exports")
    assert len(flows) == 75 and flows.ongoing.sum() == 1
    assert round(flows.usdkrw_2w_pct.median(), 2) == -.27
    assert (trade.full_yoy_pct * trade.days_1_20_yoy_pct > 0).sum() == 103
    assert trade.full_yoy_pct.count() == 119 and trade.flash_full_minus_20d_pp.count() == 5
    assert round(trade.full_minus_calendar_map_pp.abs().median(), 1) == 2.8
    fx = csv("t4_cftc").query("asset != 'DXY'")
    assert len(fx) == 252 and fx.date.nunique() == 180
    assert (fx.flow == fx.dlong - fx.dshort).all() and (fx.flow >= fx.p90).all() and (fx.week_pct < 0).all()
    aud = fx.query("asset == 'AUD' and dlong < 0").w1_pct.dropna()
    assert (aud < 0).all() and round(aud.median(), 2) == -.65
    cross = csv("t5_crossasset")
    assert cross.frequency.value_counts().to_dict() == {"day": 763, "week": 166}
    assert (cross.dxy_pct > 0).all() and (cross.us10_bp <= -1).all() and (cross.gold_pct < 0).all()
    gold = cross.loc[cross.after_hit_week.eq(True), "gold_pct_1w"].dropna()
    assert (gold > 0).sum() == 12 and round(gold.median(), 2) == 1.72
    oil = csv("t6_crude").query("basis == 'spot' and status == 'complete'")
    assert (oil.rally_pct >= oil.best_from_start_pct).all() and (oil.best_from_start_pct >= oil.return_pct).all()
    short = oil.query("asset == 'WTI' and weeks == 8 and short_low_52")
    assert short.return_pct.round(1).tolist() == [-38.5, -5.9]
    curve = csv("t7_curve").query("episode_start")
    assert curve.spx_dd_pct.lt(-5).all() and curve.ff_day_bp.notna().all()
    assert curve.d_ust2_3m_bp.gt(0).sum() == 8 and curve.d_slope_3m_bp.lt(0).sum() == 7
    lag = csv("t8_divergence").query("crossing == 'lag'").paired_2w_pp.dropna()
    assert (lag > 0).sum() == 54
    au = csv("t9_australia")
    assert len(au) == 143 and ((au.actual-au.carry).round(1) == au.surprise_pp).all()
    higher = au.query("forecast_equals_carry and surprise_pp > 0")
    misses = higher.jobs_actual_minus_forecast_k < 0
    assert misses.sum() == 13 and higher.groupby(misses).acgb3y_bp.median().tolist() == [2.5, -7.8]
    return [len(final), len(pairs), flows.usdkrw_2w_pct.count(), len(aud), len(gold),
            len(short), len(curve), len(lag), len(higher)]


if __name__ == "__main__":
    digest = documents()
    assert [card["n"] for card in digest] == figures()
    print("D01 checked nine sections, charts, source links, event counts and digest entries.")
