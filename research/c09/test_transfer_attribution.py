"""Only the published date contributions enter the geographic breakdown."""

from xml.etree import ElementTree

from transfer_attribution import HERE, complete, draw, status, timing


def test_same_release_need_not_be_same_day():
    row = dict(same_us_date="False", us_hit="", same_turns_us="2002-03-28", within_spacing="True")
    assert timing(row) == "same_turn"
    row["same_turns_us"] = ""
    assert timing(row) == "near"
    row["within_spacing"] = "False"
    assert timing(row) == "far"


def test_unknown_is_distinct_from_filter_off():
    flag = dict(status="fresh", measured="False")
    assert status({}, flag, None, "all") == "unmeasured"
    assert status({}, None, None, "above_ma") == "no_record"
    pool = dict(status="off", releases="1", state="0")
    assert status({}, None, pool, "high_rv") == "off"


def test_supported_turn_is_distinct_from_new_date():
    result = complete()
    by_key = {(p["id"], p["group"]): p for p in result}
    assert len(result) == len(by_key) == 340
    assert by_key["Q09", "shared"]["dates"] == 22
    assert by_key["Q09", "archive"]["dates"] == 11
    assert by_key["Q03", "absent"]["observations"] == 101
    assert round(by_key["Q03", "absent"]["pooled_pp"], 2) == 10.21
    svg = draw(result)
    assert (HERE / "transfer_timing.svg").read_text() == svg
    assert ElementTree.fromstring(svg).attrib["role"] == "img"
