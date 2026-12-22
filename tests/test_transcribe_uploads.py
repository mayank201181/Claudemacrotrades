"""The transcriber's list of new uploads (scripts/transcribe/transcribe.py), offline. YouTube's feed lists 15 uploads, a
few hours of Bloomberg's at the 04:20 run (audit, 22 Dec 2026): a full feed is followed by the regular videos and, for a
market channel, by the provider's list."""
import datetime as dt
import importlib.util
import json
import pathlib

import pytest

PATH = pathlib.Path(__file__).resolve().parents[1] / "scripts/transcribe/transcribe.py"
NOW = dt.datetime.now(dt.timezone.utc)
SINCE = NOW - dt.timedelta(hours=26)


@pytest.fixture
def tr(tmp_path, monkeypatch):
    monkeypatch.setenv("TRANSCRIBE_ROOT", str(tmp_path))
    spec = importlib.util.spec_from_file_location("transcribe_under_test", PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    (tmp_path / "youtube_channels.tsv").write_text("F|UUbloom|Bloomberg|MKT\nF|UUworld|World news|GEO\nA|UUquiet|Quiet|MKT\n")
    monkeypatch.setenv("SUPADATA_API_KEY", "test-key")
    return mod


def atom(rows):
    return ('<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015">' + "".join(
        f"<entry><yt:videoId>{v}</yt:videoId><title>{v} title</title><published>{(NOW - dt.timedelta(hours=h)).isoformat()}"
        "</published></entry>" for v, h in rows) + "</feed>").encode()


def web(calls, listing):
    """Bloomberg: a Short then regular videos b0, b1, ... every quarter of an hour. World news: as busy. Quiet: two uploads."""
    def get(url, timeout=60, headers=None):
        calls.append(url)
        for name, letter in (("bloom", "b"), ("world", "w")):
            if url.endswith("channel_id=UC" + name):
                return atom([(letter + "short", 0.1)] + [(f"{letter}{i}", 0.25 + i / 4) for i in range(14)])
            if url.endswith("playlist_id=UULF" + name):
                return atom([(f"{letter}{i}", 0.25 + i / 4) for i in range(15)])
        if url.endswith("channel_id=UCquiet"):
            return atom([("q0", 3), ("q1", 60)])
        if "supadata.ai/v1/youtube/channel/videos" in url:
            assert "id=UCbloom&" in url and headers == {"x-api-key": "test-key"}
            if isinstance(listing, Exception):
                raise listing
            return json.dumps({"videoIds": listing, "shortIds": [], "liveIds": []}).encode()
        assert url.startswith("https://www.youtube.com/oembed?"), url
        return json.dumps({"title": "Daybreak &amp; Asia"}).encode()
    return get


def done(tr, vid, days_ago):
    day = tr.sgt_date(NOW - dt.timedelta(days=days_ago))
    return {f"yt:{vid}": {"date": day, "published": (NOW - dt.timedelta(hours=24 * days_ago + 1)).isoformat()}}


def test_a_market_channel_is_followed_back_to_the_previous_run(tr, monkeypatch):
    calls = []
    # b20 was transcribed yesterday; b17 a moment ago, by a first run of today that was cut short
    monkeypatch.setattr(tr, "http_get", web(calls, [f"b{i}" for i in range(40)]))
    state = {"done": {**done(tr, "b20", 1), **done(tr, "b17", 0)}}
    found, problems = tr.discover_youtube(26, state)
    got = {v["video_id"]: v for v in found}
    assert problems == []
    assert {v for v in got if v[0] == "b"} == {"bshort"} | {f"b{i}" for i in range(20)} - {"b17"}
    assert {v for v in got if v[0] == "w"} == {"wshort"} | {f"w{i}" for i in range(15)}        # regular feed only
    assert {v for v in got if v[0] == "q"} == {"q0"}
    assert sum("supadata" in u for u in calls) == 1 and sum("quiet" in u for u in calls) == 1
    # a video from the provider's list carries the feed's oldest time, marked as an upper bound, and its own title
    assert [v for v in got if got[v]["before"]] == ["b15", "b16", "b18", "b19"]
    assert got["b15"]["published"] == got["b14"]["published"] and got["b15"]["title"] == "Daybreak & Asia"


@pytest.mark.parametrize("listing, why", [
    (OSError("HTTP Error 429"), "429"),
    ([f"x{i}" for i in range(40)], "does not reach the public feed"),
    ([f"b{i}" for i in range(40)], "no earlier day's transcript"),
])
def test_a_failed_list_keeps_the_feeds_and_is_reported(tr, monkeypatch, listing, why):
    monkeypatch.setattr(tr, "http_get", web([], listing))
    found, problems = tr.discover_youtube(26, {"done": {}})
    assert {v["video_id"] for v in found if v["show"] == "Bloomberg"} == {"bshort"} | {f"b{i}" for i in range(15)}
    assert len(problems) == 1 and problems[0].startswith("Bloomberg: older uploads not listed") and why in problems[0]


def test_an_unknown_time_reads_as_before_in_the_file_and_the_index(tr, tmp_path, monkeypatch):
    when = dt.datetime(2026, 12, 21, 15, 11, tzinfo=dt.timezone.utc)
    ep = {"guid": "yt:abc", "title": "Daybreak Asia", "show": "Bloomberg", "published": when, "before": True, "source": "youtube",
          "url": "u", "link": "u"}
    path, words = tr.write_episode(ep, "word " * 200, 0, 0, 1, "2026-12-22")
    assert "- Published: before 2026-12-21 23:11 SGT" in open(path, encoding="utf-8").read()
    state = {"done": {"yt:abc": {"file": str(pathlib.Path(path).relative_to(tmp_path)), "date": "2026-12-22", "title": ep["title"],
                                 "show": "Bloomberg", "minutes": 0, "words": words, "published": when.isoformat(), "before": True}}}
    title, index = tr.bundle("2026-12-22", tr.day_items(state, "2026-12-22"), [], "")[-1]
    row = [ln for ln in open(index, encoding="utf-8").read().splitlines() if ln.startswith("youtube\t")][0].split("\t")
    assert title == "transcripts_index_latest"
    assert row == ["youtube", "abc", "youtube_transcripts_latest_p01", "Bloomberg", "F", "before 2026-12-21 23:11", "0", "200", "Daybreak Asia"]


def test_a_run_keeps_the_mark_and_does_nothing_twice(tr, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("deepinfra_api_key", "test-key")
    monkeypatch.setattr(tr, "discover_podcasts", lambda hours, state, cache: ([], []))
    monkeypatch.setattr(tr, "http_get", web([], [f"b{i}" for i in range(40)]))
    asked = []
    monkeypatch.setattr(tr, "supadata_transcript", lambda vid, key: (asked.append(vid), ("word " * 200, "en"))[1])
    (tmp_path / "state.json").write_text(json.dumps({"done": done(tr, "b20", 1)}))
    assert tr.main(["run"]) == 0
    state = json.loads((tmp_path / "state.json").read_text())["done"]
    assert {g for g, v in state.items() if v.get("before")} == {f"yt:b{i}" for i in range(15, 20)}
    assert len(asked) == len(set(asked)) == len(state) - 1 == 38
    index = (tmp_path / "transcripts" / f"transcripts_index_{tr.sgt_date()}.md").read_text(encoding="utf-8")
    assert index.count("\tbefore ") == 5 and index.count("\nyoutube\t") == 38
    assert tr.main(["run"]) == 0 and len(asked) == 38
    assert "not transcribed" not in capsys.readouterr().out
