"""Check both displays against saved discovery ranks, target signs and boundaries."""

from xml.etree import ElementTree

from audit_release import selection_composition
from selection_chart import HERE, draw_mix, draw_ranks, histogram, mix, trials


def test_exact_selection_tails():
    a, b = trials()
    assert [p[2] for p in a] == [885, 713, 845, 871]
    assert [p[2] for p in b] == [350, 135, 609, 311]
    for block in (a, b):
        for _, dist, count, p in block:
            assert count == round(1001 * p - 1)
            assert len(dist) == 1000
    assert a[-1][0] < a[-1][1][499] and b[-1][0] > b[-1][1][500]


def test_boundary_bin_and_displays():
    assert histogram([0, 0.5, 1], 0, 1, 2) == [1, 2]
    for name, draw in (("selection_ranks", draw_ranks), ("selection_mix", draw_mix)):
        content = draw()
        page = ElementTree.fromstring(content)
        assert page.attrib["role"] == "img" and page.find("{*}desc").text
        assert content == (HERE / (name + ".svg")).read_text()


def test_target_rollup():
    selection_composition()
    s = mix()
    assert sum(m["shifted_slots"] for m in s.values()) == 3000
    assert sum(m["shifted_slots"] for (f, d), m in s.items() if d == -1) == 2497
    assert sum(m["shifted_slots"] for (f, d), m in s.items() if d == 1) == 263
    assert s["event", 0]["observed_slots"] == 3
    assert [s["equity", k]["shifted_first"] for k in (-1, 1)] == [451, 0]
    assert [s["currency", k]["shifted_slots"] for k in (-1, 1)] == [130, 125]
