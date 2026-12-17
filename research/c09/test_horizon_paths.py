"""Check identical conditions, different horizons and endpoint censoring."""
from datetime import date
from xml.etree import ElementTree

from audit_release import horizon_overlap
from horizon_paths import H, HERE, build, encode, endpoint, rows
from odds_chart import horizon_chart


def test_missing_and_unchanged_closes():
    d = date(2020, 1, 31)
    for side in (-1, 1):
        assert endpoint((None, -9), side) == (None, None, None)
        assert endpoint((d, 0), side) == (d, 0, 0)
        assert endpoint((d, side), side) == (d, side, 1)
        assert endpoint((d, -side), side) == (d, -side, 0)


def test_rebuild_all_cells_and_censored_endpoints():
    dates, summary = build()
    assert (HERE/"horizon_paths.csv").read_bytes() == encode(dates)
    assert (HERE/"horizon_counts.csv").read_bytes() == encode(summary)
    assert [sum(row[f"end_{h}"] is not None for row in dates) for h in H] == [488, 486, 485]
    by_id = {item["id"]: item for item in summary}
    assert by_id["Q09"]["hit_selected_only"] == 8
    assert by_id["Q12"]["miss_to_hit_21_126"] == 9
    assert by_id["Q18"]["hits_126"] == "24" and by_id["Q18"]["hits_21"] == "23"
    horizon_overlap()


def test_figure_uses_map_order_and_correct_counts():
    order = list(rows("odds_map.csv"))
    counts = {r["id"]: r for r in rows("horizon_counts.csv")}
    svg = (HERE/"horizon_chart.svg").read_text()
    assert horizon_chart(order, counts) == svg
    text = [t.text for t in ElementTree.fromstring(svg).iter("{http://www.w3.org/2000/svg}text")]
    assert [t for t in text if t in counts] == [r["id"] for r in order]
    assert "216 of 380 selected hits held at all three closes" in text
