"""The transcriber's list of new uploads (scripts/transcribe/transcribe.py), offline. YouTube's feed lists 15 uploads, a
few hours of Bloomberg's at the 04:20 run (audit, 22 Dec 2026): a full feed is followed by the regular videos and the
Shorts apart, and one of those that is full too by the provider's list (28 Dec 2026: Al Jazeera's Shorts were lost)."""
import base64
import datetime as dt
import importlib.util
import json
import pathlib
import urllib.error

import pytest

PATH = pathlib.Path(__file__).resolve().parents[1] / "scripts/transcribe/transcribe.py"
NOW = dt.datetime.now(dt.timezone.utc)
FAR = NOW.timestamp() + 9999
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


def web(calls, listing, shorts=None):
    """Bloomberg: a Short then regular videos b0, b1, ... every quarter of an hour. World news: a Short ws0, ws1, ... every
    quarter of an hour, three regular videos. Quiet: two uploads."""
    def get(url, timeout=60, headers=None):
        calls.append(url)
        if url.endswith("channel_id=UCbloom"):
            return atom([("bshort", 0.1)] + [(f"b{i}", 0.25 + i / 4) for i in range(14)])
        if url.endswith("playlist_id=UULFbloom"):
            return atom([(f"b{i}", 0.25 + i / 4) for i in range(15)])
        if url.endswith("playlist_id=UUSHbloom"):
            return atom([("bshort", 0.1), ("bshort2", 8), ("bshort3", 70)])
        if url.endswith("channel_id=UCworld") or url.endswith("playlist_id=UUSHworld"):
            return atom([(f"ws{i}", 0.25 + i / 4) for i in range(15)])
        if url.endswith("playlist_id=UULVbloom"):
            raise urllib.error.HTTPError(url, 404, "no live streams", None, None)
        if url.endswith("playlist_id=UULVworld"):
            return atom([("wlive", 7), ("wlive2", 50)])
        if url.endswith("playlist_id=UULFworld"):
            return atom([("w0", 5), ("w1", 9), ("w2", 40)])
        if url.endswith("channel_id=UCquiet"):
            return atom([("q0", 3), ("q1", 60)])
        if "supadata.ai/v1/youtube/channel/videos" in url:
            assert headers == {"x-api-key": "test-key"}
            short = "id=UCworld&" in url
            assert url.endswith("type=short") if short else "id=UCbloom&" in url and url.endswith("type=video")
            ids = (shorts or [f"ws{i}" for i in range(15)] + ["wsold"]) if short else listing
            if isinstance(ids, Exception):
                raise ids
            return json.dumps({"videoIds": [], "shortIds": [], "liveIds": [], ("shortIds" if short else "videoIds"): ids}).encode()
        assert url.startswith("https://www.youtube.com/oembed?"), url
        return json.dumps({"title": "Daybreak &amp; Asia"}).encode()
    return get


def done(tr, vid, days_ago):
    day = tr.sgt_date(NOW - dt.timedelta(days=days_ago))
    return {f"yt:{vid}": {"date": day, "published": (NOW - dt.timedelta(hours=24 * days_ago + 1)).isoformat()}}


def test_a_busy_channel_is_followed_back_to_the_previous_run(tr, monkeypatch):
    calls = []
    # b20 was transcribed yesterday; b17 a moment ago, by a first run of today that was cut short
    monkeypatch.setattr(tr, "http_get", web(calls, [f"b{i}" for i in range(40)], [f"ws{i}" for i in range(40)]))
    state = {"done": {**done(tr, "b20", 1), **done(tr, "b17", 0), **done(tr, "ws18", 1)}}
    found, problems = tr.discover_youtube(26, state)
    got = {v["video_id"]: v for v in found}
    assert problems == []
    assert {v for v in got if v[0] == "b"} == {"bshort", "bshort2"} | {f"b{i}" for i in range(20)} - {"b17"}
    assert {v for v in got if v[0] == "w"} == {"w0", "w1", "wlive"} | {f"ws{i}" for i in range(18)}
    assert {v for v in got if v[0] == "q"} == {"q0"}
    assert sum("supadata" in u for u in calls) == 2 and sum("quiet" in u for u in calls) == 1
    # a video from the provider's list carries the feed's oldest time, marked as an upper bound, and its own title
    assert [v for v in got if got[v]["before"]] == ["b15", "b16", "b18", "b19", "ws15", "ws16", "ws17"]
    assert got["b15"]["published"] == got["b14"]["published"] and got["b15"]["title"] == "Daybreak & Asia"


@pytest.mark.parametrize("listing, why", [
    (OSError("HTTP Error 429"), "429"),
    ([f"x{i}" for i in range(40)], "does not reach the public feed"),
    ([f"b{i}" for i in range(40)], "no earlier day's transcript"),
])
def test_a_failed_list_keeps_the_feeds_and_is_reported(tr, monkeypatch, listing, why):
    monkeypatch.setattr(tr, "http_get", web([], listing))
    found, problems = tr.discover_youtube(26, {"done": done(tr, "wsold", 1)})
    assert {v["video_id"] for v in found if v["show"] == "Bloomberg"} == {"bshort", "bshort2"} | {f"b{i}" for i in range(15)}
    assert len(problems) == 1 and problems[0].startswith("Bloomberg: older videos not listed") and why in problems[0]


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
    (tmp_path / "state.json").write_text(json.dumps({"done": {**done(tr, "b20", 1), **done(tr, "wsold", 1)}}))
    assert tr.main(["run"]) == 0
    state = json.loads((tmp_path / "state.json").read_text())["done"]
    assert {g for g, v in state.items() if v.get("before")} == {f"yt:b{i}" for i in range(15, 20)}
    assert len(asked) == len(set(asked)) == len(state) - 2 == 41
    index = (tmp_path / "transcripts" / f"transcripts_index_{tr.sgt_date()}.md").read_text(encoding="utf-8")
    assert index.count("\tbefore ") == 5 and index.count("\nyoutube\t") == 41
    assert tr.main(["run"]) == 0 and len(asked) == 41
    assert "not transcribed" not in capsys.readouterr().out


# ---- the open search (29 Dec 2026): videos of channels nobody follows

def hit(vid, name="Small channel", ago="5 hours ago", secs=1500, title=None, views=100):
    return {"id": vid, "title": title or f"{vid} on rates", "duration": secs, "viewCount": views, "uploadDate": ago,
            "description": "about", "channel": {"id": "UCx", "name": name}}


def open_web(calls, hits, left=20000, feed=()):
    def get(url, timeout=60, headers=None):
        calls.append(url)
        if url.endswith("/v1/me"):
            return json.dumps({"maxCredits": 30000, "usedCredits": 30000 - left}).encode()
        if "youtube/search" in url:
            if isinstance(hits, Exception):
                raise hits
            return json.dumps({"results": hits}).encode()
        assert url.endswith("playlist_id=UULFwatch"), url
        return atom(feed)
    return get


def scorer(points):
    """A model that gives each line the score of its title's first word, 0 when it has none."""
    def chat(system, user, key):
        if system.startswith("Below"):
            return "strike on somewhere markets\nchip bill"
        return "\n".join(f"{ln.split('.')[0]}\t{points.get(ln.split('. ')[1].split()[0], 0)}" for ln in user.splitlines())
    return chat


@pytest.fixture
def op(tr, tmp_path):
    (tmp_path / "youtube_searches.tsv").write_text("# note\nMKT|bond yields|long\n")
    (tmp_path / "youtube_watch.tsv").write_text("# note\nUUwatch|Busy news\n")
    return tr


def test_the_open_search_keeps_the_best_and_drops_the_rest(op, monkeypatch):
    calls = []
    hits = [hit("low"), hit("good", views=5), hit("seen", views=9), hit("short", secs=100), hit("old", ago="4 days ago"),
            hit("soon", ago=None), hit("foreign", title="Ничего о ставках"), hit("live", ago="Streamed 2 hours ago")]
    monkeypatch.setattr(op, "http_get", open_web(calls, hits, feed=[("w1", 3), ("w2", 60)]))
    monkeypatch.setattr(op, "chat", scorer({"good": 7, "seen": 7, "live": 8, "w1": 6, "low": 4, "short": 9, "old": 9, "soon": 9}))
    cands, problems = op.search_youtube(26, ["a headline"], "k", "k", FAR)
    assert problems == [] and [v["video_id"] for v in cands] == ["live", "seen", "good", "w1"]
    # the listed search and the two event searches, each by views and by relevance
    assert sum("youtube/search" in u for u in calls) == 6
    picks = op.take_picks(cands, {"done": {"yt:seen": {"date": "2026-12-01", "show": "x"}}}, {"yt:w1"})
    assert [(v["guid"], v["tier"], v["show"]) for v in picks] == [("yt:live", "S", "Small channel"), ("yt:good", "S", "Small channel")]


def test_a_day_has_one_limit_and_no_channel_fills_it(op, monkeypatch):
    monkeypatch.setattr(op, "MAX_PICKS", 6)
    cands = [{"video_id": f"n{i}", "show": "News" if i < 6 else f"c{i}"} for i in range(12)]
    assert [v["video_id"] for v in op.take_picks(cands, {"done": {}}, set())] == ["n0", "n1", "n2", "n3", "n6", "n7"]
    today = {f"yt:d{i}": {"date": op.sgt_date(), "show": "News", "tier": "S"} for i in range(4)}
    assert [v["video_id"] for v in op.take_picks(cands, {"done": today}, set())] == ["n6", "n7"]


def test_the_open_search_says_what_failed(op, monkeypatch):
    monkeypatch.setattr(op.time, "sleep", lambda s: None)
    monkeypatch.setattr(op, "chat", scorer({"w1": 6}))
    monkeypatch.setattr(op, "http_get", open_web([], OSError("HTTP Error 429"), feed=[("w1", 3)]))
    cands, problems = op.search_youtube(26, [], "k", "k", FAR)
    assert [v["video_id"] for v in cands] == ["w1"] and len(problems) == 1 and "2 of 2 searches failed (HTTP Error 429)" in problems[0]
    calls = []
    monkeypatch.setattr(op, "http_get", open_web(calls, [], left=100, feed=[("w1", 3)]))
    cands, problems = op.search_youtube(26, ["a headline"], "k", "k", FAR)
    assert [v["video_id"] for v in cands] == ["w1"] and "only 100 Supadata credits" in problems[0]
    assert not any("youtube/search" in u for u in calls)

    def dead(*a):
        raise OSError("down")
    monkeypatch.setattr(op, "chat", dead)
    cands, problems = op.search_youtube(26, [], "k", "k", FAR)
    assert cands == [] and "1 of 1 candidates not scored" in problems[-1]


def test_a_found_video_is_read_last_and_marked(op, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("deepinfra_api_key", "test-key")
    (tmp_path / "youtube_channels.tsv").write_text("A|UUquiet|Quiet|MKT\n")
    monkeypatch.setattr(op, "discover_podcasts", lambda hours, state, cache: ([], []))
    feeds, opened = web([], []), open_web([], [hit("good")], feed=[("w1", 3)])
    monkeypatch.setattr(op, "http_get", lambda url, **k: (feeds if "UCquiet" in url else opened)(url, **k))
    monkeypatch.setattr(op, "chat", scorer({"good": 7}))
    monkeypatch.setattr(op, "supadata_transcript", lambda vid, key: ("word " * 200, "en"))
    assert op.main(["run"]) == 0
    index = (tmp_path / "transcripts" / f"transcripts_index_{op.sgt_date()}.md").read_text(encoding="utf-8")
    rows = [ln.split("\t") for ln in index.splitlines() if ln.startswith("youtube\t")]
    assert [(r[1], r[3], r[4]) for r in rows] == [("q0", "Quiet", "A"), ("good", "Small channel", "S")]
    # a search that breaks altogether costs the followed channels nothing
    (tmp_path / "state.json").unlink()
    monkeypatch.setattr(op, "http_get", lambda url, **k: feeds(url, **k) if "UCquiet" in url else 1 / 0)
    assert op.main(["run"]) == 0
    assert "open search failed (division by zero)" in (tmp_path / "transcripts" / f"transcripts_index_{op.sgt_date()}.md").read_text()


def test_a_podcast_left_over_is_taken_by_a_later_run(tr, tmp_path, monkeypatch):
    (tmp_path / "shows.tsv").write_text("1\tA show\n")
    monkeypatch.setattr(tr, "feed_url", lambda i, cache: "feed")
    monkeypatch.setattr(tr, "http_get", lambda url, timeout=60: b"")
    eps = [{"guid": g, "published": NOW - dt.timedelta(hours=h), "type": "full", "duration_s": 1800} for g, h in
           (("new", 3), ("left", 50), ("read", 51), ("older", 90))]
    monkeypatch.setattr(tr, "parse_rss", lambda b: [dict(e) for e in eps])
    found, problems = tr.discover_podcasts(26, {"done": {"read": {}}}, {})
    assert [e["guid"] for e in found] == ["new", "left"] and problems == []


def test_a_slow_search_costs_the_followed_channels_nothing(op, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("deepinfra_api_key", "test-key")
    (tmp_path / "youtube_channels.tsv").write_text("A|UUquiet|Quiet|MKT\n")
    monkeypatch.setattr(op, "discover_podcasts", lambda hours, state, cache: ([], []))
    clock, order = [1000.0], []
    monkeypatch.setattr(op.time, "time", lambda: clock[0])
    feeds, opened = web([], []), open_web([], [hit("good")])

    def get(url, **k):
        if "youtube/search" in url:
            order.append("search")
            clock[0] += 421
        return (feeds if "UCquiet" in url else opened)(url, **k)
    monkeypatch.setattr(op, "http_get", get)
    monkeypatch.setattr(op, "chat", scorer({"good": 7}))
    monkeypatch.setattr(op, "supadata_transcript", lambda vid, key: (order.append(vid), ("word " * 200, "en"))[1])
    assert op.main(["run", "--cap-minutes", "7"]) == 0
    assert order[0] == "q0" and "good" not in order
    assert set(json.loads((tmp_path / "state.json").read_text())["done"]) == {"yt:q0"}
    # past the cap nothing more is started, and the note is the one the feeder reruns on
    (tmp_path / "state.json").unlink()
    capsys.readouterr()
    monkeypatch.setattr(op, "discover_podcasts", lambda hours, state, cache: (clock.__setitem__(0, clock[0] + 500), ([], []))[1])
    order.clear()
    assert op.main(["run", "--cap-minutes", "7"]) == 0
    out = capsys.readouterr().out
    assert order == [] and "note: time cap reached, 1 videos left" in out and "note: time cap reached, open search left" in out


def test_a_missing_channel_name_is_looked_up_while_there_is_time(op, tmp_path, monkeypatch):
    monkeypatch.setenv("deepinfra_api_key", "test-key")
    (tmp_path / "youtube_channels.tsv").write_text("")
    monkeypatch.setattr(op, "discover_podcasts", lambda hours, state, cache: ([], []))
    clock, asked = [1000.0], []
    monkeypatch.setattr(op.time, "time", lambda: clock[0])
    opened = open_web([], [{**hit(f"v{i}"), "channel": None} for i in range(25)])

    def get(url, timeout=60, headers=None):
        if "oembed" not in url:
            return opened(url, timeout=timeout, headers=headers)
        asked.append(timeout)
        if len(asked) > 5:
            clock[0] += timeout
            raise OSError("timed out")
        return json.dumps({"author_name": "Joint show"}).encode()
    monkeypatch.setattr(op, "http_get", get)
    monkeypatch.setattr(op, "chat", scorer({f"v{i}": 7 for i in range(25)}))
    monkeypatch.setattr(op, "supadata_transcript", lambda vid, key: ("word " * 200, "en"))
    assert op.main(["run", "--cap-minutes", "7"]) == 0
    shows = [v["show"] for v in json.loads((tmp_path / "state.json").read_text())["done"].values()]
    assert len(shows) == 25 and shows.count("Joint show") == 5 and shows.count(op.UNNAMED) == 20
    assert set(asked) == {10} and clock[0] <= 1000 + op.SEARCH_SECONDS + 16 * 10


# ------------------------------------------------------------------------ feeds down, the provider's lists instead (30 Dec 2026)

def outage(calls, lists, times=None, left=15000):
    """Every feed gives error 503. lists: {(channel, kind): ids}; times: {video: hours ago}."""
    def get(url, timeout=60, headers=None):
        calls.append(url)
        if "feeds/videos.xml" in url:
            raise urllib.error.HTTPError(url, 503, "Service Unavailable", None, None)
        if url.endswith("/v1/me"):
            return json.dumps({"maxCredits": 30000, "usedCredits": 30000 - left}).encode()
        if "channel/videos" in url:
            q = dict(p.split("=") for p in url.split("?")[1].split("&"))
            out = {"videoIds": [], "shortIds": [], "liveIds": []}
            out[q["type"] + "Ids"] = lists.get((q["id"][2:], q["type"]), [])
            return json.dumps(out).encode()
        if "/v1/youtube/video?" in url:
            vid = url.split("id=")[1]
            when = (times or {})[vid]
            if when is None or isinstance(when, str):
                return json.dumps({"title": vid, "uploadDate": when}).encode()
            when = NOW - dt.timedelta(hours=when)
            return json.dumps({"title": vid + " exact", "uploadDate": when.strftime("%Y-%m-%dT%H:%M:%SZ")}).encode()
        return json.dumps({"title": "By name"}).encode()
    return get


@pytest.fixture
def down(tr, tmp_path, monkeypatch):
    monkeypatch.setattr(tr, "HERE", str(tmp_path / "program"))

    def run(state, calls, *a, **k):
        monkeypatch.setattr(tr, "http_get", outage(calls, *a, **k))
        return tr.discover_youtube(26, {"done": state})
    return run


def yesterday(tr, vid, show):
    e = done(tr, vid, 1)
    e[f"yt:{vid}"]["show"] = show
    return e


def credits(calls):
    return sum("/v1/youtube/" in u for u in calls)


BASE = {("bloom", "video"): ["b0", "b1", "b2", "b3"], ("world", "video"): ["w0", "w1", "wold"], ("world", "short"): ["s0", "s1"],
        ("world", "live"): ["l0"], ("quiet", "video"): ["q0", "q1"]}
TIMES = {"b0": 1, "b1": 2, "q0": 3, "q1": 200, "l0": 90, "w0": 4, "s0": 5}


def base_state(tr):
    return {**yesterday(tr, "b2", "Bloomberg"), **yesterday(tr, "wold", "World news"), **yesterday(tr, "s1", "World news"),
            **done(tr, "w1", 0)}


def test_feeds_down_the_lists_give_what_is_new(tr, down):
    calls = []
    found, problems = down(base_state(tr), calls, BASE, TIMES)
    # w1 was transcribed today; q1 and l0 are too old; b2, wold and s1 are yesterday's
    assert {v["video_id"] for v in found} == {"b0", "b1", "w0", "s0", "q0"}
    # so few that each has its exact time
    assert all(not v["before"] and v["title"].endswith("exact") for v in found)
    assert "3 YouTube feeds failed: 3 channels read from the provider's lists" in problems[0]
    assert credits(calls) == 5 + 7


def test_many_new_videos_come_without_exact_times(tr, down, monkeypatch):
    monkeypatch.setattr(tr, "EXACT_TIMES", 2)
    calls = []
    found, _ = down(base_state(tr), calls, BASE, TIMES)
    b0 = next(v for v in found if v["video_id"] == "b0")
    assert b0["before"] and b0["title"] == "By name"
    assert len(found) == 5


def test_the_day_shares_one_ceiling_and_a_tier_goes_first(tr, down, monkeypatch):
    monkeypatch.setattr(tr, "FALLBACK_CREDITS", 3)
    calls = []
    found, problems = down(base_state(tr), calls, BASE, TIMES)
    assert credits(calls) == 3
    assert any("ceiling of 3 reached" in p and "World news" in p for p in problems)
    calls.clear()
    down(base_state(tr), calls, BASE, TIMES)
    assert credits(calls) == 0


def test_a_second_run_reuses_the_lists(tr, down):
    calls = []
    first, _ = down(base_state(tr), calls, BASE, TIMES)
    calls.clear()
    second, _ = down(base_state(tr), calls, BASE, TIMES)
    assert {v["video_id"] for v in second} == {v["video_id"] for v in first}
    assert credits(calls) == 0


def test_a_low_account_or_a_broken_count_stops_the_fallback(tr, down, tmp_path):
    calls = []
    found, problems = down(base_state(tr), calls, BASE, TIMES, left=3999)
    assert not found and credits(calls) == 0 and "fallback skipped" in problems[0]
    work = tmp_path / "program" / "work"
    work.mkdir(parents=True)
    (work / f"feed_fallback_{tr.sgt_date(dt.datetime.now(dt.timezone.utc))}.json").write_text("{broken")
    found, problems = down(base_state(tr), calls, BASE, TIMES)
    assert not found and credits(calls) == 0 and "the fallback too" in problems[0]


def test_an_outage_is_noticed_early_and_one_dead_feed_is_not_one(tr):
    gate = tr.FeedGate()
    asked = []
    tr.uploads = lambda n: asked.append(n) or (_ for _ in ()).throw(OSError("503"))
    for n in range(60):
        with pytest.raises((OSError, RuntimeError)):
            gate.uploads(n)
    assert len(asked) == tr.FEEDS_DOWN
    gate, asked[:] = tr.FeedGate(), []
    gate.answered = 1
    for n in range(60):
        with pytest.raises(OSError):
            gate.uploads(n)
    assert len(asked) == 60


def test_no_seconds_left_costs_the_exact_times_only(tr, down, monkeypatch):
    monkeypatch.setattr(tr, "FALLBACK_SECONDS", -1)
    calls = []
    found, problems = down(base_state(tr), calls, BASE, TIMES)
    # the quiet channel has no transcribed video to stop at, so nothing of it can be called new
    assert {v["video_id"] for v in found} == {"b0", "b1", "w0", "s0", "l0"} - {"l0"}
    assert all(v["before"] for v in found)
    assert any("perhaps new videos missed" in p and "Quiet" in p for p in problems)


def test_a_known_time_is_not_paid_for_on_the_next_day(tr, down, tmp_path):
    calls = []
    down(base_state(tr), calls, BASE, TIMES)
    for f in (tmp_path / "program" / "work").glob("feed_fallback_2*.json"):
        f.unlink()
    calls.clear()
    found, _ = down(base_state(tr), calls, BASE, TIMES)
    assert len(found) == 5 and credits(calls) == 5


def test_a_day_without_a_time_or_no_date_at_all_does_not_make_a_new_video_old(tr, down):
    # 30 Dec 2026: the provider gave midnight for 42 Macro's video of 21:00 UTC, and no date for others
    day = (NOW - dt.timedelta(hours=3)).strftime("%Y-%m-%dT00:00:00.000Z")
    old = (NOW - dt.timedelta(days=5)).strftime("%Y-%m-%dT00:00:00.000Z")
    lists = {**BASE, ("quiet", "video"): ["q0", "q1", "q2", "q3"]}
    found, _ = down(base_state(tr), [], lists, {**TIMES, "q0": None, "q1": day, "q2": old, "q3": 3})
    quiet = {v["video_id"]: v for v in found if v["show"] == "Quiet"}
    assert set(quiet) == {"q0", "q1"} and all(v["before"] for v in quiet.values())
    assert all(v["published"] <= dt.datetime.now(dt.timezone.utc) for v in quiet.values())


# ------------------------------------------------------------ late captions and the Gemini app's texts (30 Dec 2026)

@pytest.fixture
def late(tr, tmp_path, monkeypatch):
    monkeypatch.setenv("deepinfra_api_key", "test-key")
    (tmp_path / "youtube_channels.tsv").write_text("A|UUquiet|Quiet|MKT\n")
    monkeypatch.setattr(tr, "discover_podcasts", lambda hours, state, cache: ([], []))
    for name in ("waiting", "listened", "captions"):
        (tmp_path / name).mkdir()
        monkeypatch.setattr(tr, name.upper(), str(tmp_path / name))
    tr.new, tr.texts, tr.asked = [], {}, []
    monkeypatch.setattr(tr, "discover_youtube", lambda hours, state: (
        [dict(v) for v in tr.new if v["guid"] not in state["done"]], []))

    tr.lengths, tr.measured, tr.scores = {}, [], {}
    monkeypatch.setattr(tr, "score_videos", lambda vids, key, until, n=40: tr.scores)

    def get(url, timeout=60, headers=None):
        if "/youtube/video?" in url:
            tr.measured.append(url.split("id=")[1])
            return json.dumps({"duration": tr.lengths.get(tr.measured[-1], 0)}).encode()
        vid = url.split("videoId=")[1].split("&")[0]
        tr.asked.append(vid)
        if isinstance(tr.texts.get(vid), Exception):
            raise tr.texts[vid]
        return json.dumps({"content": tr.texts.get(vid, ""), "lang": "en"}).encode()
    monkeypatch.setattr(tr, "http_get", get)
    return tr


def video(vid, show="Quiet", **more):
    link = f"https://www.youtube.com/watch?v={vid}"
    return {"guid": f"yt:{vid}", "video_id": vid, "title": f"{vid} title", "published": NOW - dt.timedelta(hours=5),
            "before": False, "show": show, "url": link, "source": "youtube", "link": link, **more}


def age(tmp_path, vid, asked=None, first=None):
    path = tmp_path / "waiting" / f"{vid}.json"
    e = json.loads(path.read_text())
    e["asked"] -= (asked or 0) * 3600
    e["first"] -= (first or 0) * 3600
    path.write_text(json.dumps(e))


def run(tr, tmp_path, *args):
    tr.asked.clear()
    assert tr.main(["run", *args]) == 0
    return json.loads((tmp_path / "state.json").read_text())["done"] if (tmp_path / "state.json").exists() else {}


V1, V2, V3 = "aaaaaaaaaa1", "aaaaaaaaaa2", "aaaaaaaaaa3"


def test_a_video_without_captions_is_asked_for_again_once_a_night(late, tmp_path):
    late.new = [video(V1), video(V2, tier="S")]
    late.texts = {V2: urllib.error.URLError("live")}
    assert run(late, tmp_path) == {} and sorted(late.asked) == [V1, V2]
    late.new = []
    run(late, tmp_path)
    assert late.asked == []                                 # another run of the same night
    late.texts = {V1: "word " * 200, V2: "word " * 200}
    age(tmp_path, V1, asked=24), age(tmp_path, V2, asked=24)
    done = run(late, tmp_path)
    assert sorted(late.asked) == [V1, V2] and set(done) == {f"yt:{V1}", f"yt:{V2}"}
    assert done[f"yt:{V2}"]["tier"] == "S" and done[f"yt:{V2}"]["waited"]
    assert done[f"yt:{V1}"]["published"] == video(V1)["published"].isoformat()
    assert late.take_picks([video("new", show="Quiet")] * 1, {"done": done}, set())     # they use none of today's places
    # the private copy of 00:20 has its own state: the main run takes the same text from the cache, unpaid
    (tmp_path / "state.json").unlink()
    assert set(run(late, tmp_path)) == set(done) and late.asked == []
    run(late, tmp_path)
    assert late.asked == []


def test_a_new_video_is_asked_once_in_a_run_and_a_wait_ends(late, tmp_path):
    late.new = [video(V1)]
    run(late, tmp_path)
    age(tmp_path, V1, asked=24)
    run(late, tmp_path)
    assert late.asked == [V1]
    late.new = []
    age(tmp_path, V1, asked=24, first=late.WAIT_HOURS + 1)
    run(late, tmp_path)
    assert late.asked == [] and not list((tmp_path / "waiting").iterdir())


def test_what_gemini_heard_joins_the_day(late, tmp_path):
    late.new = [video(V1), video(V2), video(V3)]
    run(late, tmp_path)
    late.new = []
    (tmp_path / "listened" / "a.txt").write_text(
        f"Preface\n##### VIDEO {V1}\nSPEECH\nRates will fall. " + "word " * 200 + f"\n##### END {V1}\n\n"
        f"##### VIDEO {V2}\nNO SPEECH\n##### END {V2}\n##### VIDEO {V3}\nSPEECH\ncut off here")
    done = run(late, tmp_path)
    assert set(done) == {f"yt:{V1}"} and done[f"yt:{V1}"]["heard"] and late.asked == []
    text = (tmp_path / done[f"yt:{V1}"]["file"]).read_text(encoding="utf-8")
    assert "the Gemini app listened" in text and "through Supadata" not in text and "Rates will fall." in text
    title, path = late.waiting_list({"done": done}, late.sgt_date())
    rows = [ln for ln in pathlib.Path(path).read_text(encoding="utf-8").splitlines() if not ln.startswith("#")]
    assert title == "youtube_waiting_latest" and [r.split(" | ")[0] for r in rows] == [V3]     # the cut-off one stays
    for v in (V2, V3):
        age(tmp_path, v, asked=24)
    run(late, tmp_path)
    assert late.asked == [V3]                               # nothing to ask for in a silent clip


def test_the_list_for_gemini_is_uploaded_before_the_index(late, tmp_path, capsys):
    late.new, late.texts = [video(V1), video(V2)], {V1: "word " * 200}
    run(late, tmp_path, "--upload-dir", str(tmp_path / "up"))
    titles = [ln.split(" = ")[1] for ln in capsys.readouterr().out.splitlines() if ln.startswith("title = ")]
    assert titles[-2:] == ["youtube_waiting_latest", "transcripts_index_latest"]
    assert V2 in (tmp_path / "up" / "youtube_waiting_latest.md").read_text()


def test_the_list_starts_with_shows_and_ends_with_what_is_too_long(late, tmp_path):
    ids = {n: f"aaaaaaaaaa{n}" for n in range(5)}
    late.new = [video(v) for v in ids.values()]
    late.lengths = {ids[0]: 10700, ids[1]: 30, ids[2]: 3334, ids[4]: 4980}
    run(late, tmp_path)
    def rows():
        path = late.waiting_list({"done": {}}, late.sgt_date())[1]
        return [ln.split(" | ") for ln in pathlib.Path(path).read_text(encoding="utf-8").splitlines() if not ln.startswith("#")]
    got = rows()
    assert {r[0] for r in got[:2]} == {ids[2], ids[4]} and [r[0] for r in got[2:]] == [ids[1], ids[0], ids[3]]
    assert {r[0]: r[2] for r in got}[ids[2]] == "55:34" and got[-1][2] == "length unknown"
    late.measured.clear()
    late.keep_waiting(video(ids[2]), "again")
    assert len(rows()) == 5 and late.measured == [ids[3]]            # a known length is not paid for twice


def test_among_the_shows_the_title_decides_and_without_scores_nothing_breaks(late, tmp_path, monkeypatch):
    ids = [f"aaaaaaaaaa{n}" for n in range(4)]
    late.new, late.lengths = [video(v) for v in ids], {ids[0]: 3600, ids[1]: 3600, ids[2]: 30, ids[3]: 3600}
    late.scores = {ids[0]: 2.0, ids[1]: 7.0, ids[2]: 9.0}
    run(late, tmp_path)
    def order():
        text = pathlib.Path(late.waiting_list({"done": {}}, late.sgt_date())[1]).read_text(encoding="utf-8")
        return [ln.split(" | ")[0] for ln in text.splitlines() if not ln.startswith("#")]
    assert order() == [ids[1], ids[0], ids[3], ids[2]]          # clips stay behind the shows, no score counts as 0
    late.keep_waiting({**video(ids[1]), "show": "CNBC International Live"}, "again")
    assert order() == [ids[0], ids[3], ids[2], ids[1]]          # Gemini cannot open it, so it must not stand first
    def broken(*args):
        raise OSError("scorer down")
    monkeypatch.setattr(late, "score_videos", broken)
    assert set(order()) == set(ids) and order()[-2:] == [ids[2], ids[1]]


def test_a_checkout_without_the_folders_notes_nothing(late, tmp_path, monkeypatch):
    monkeypatch.setattr(late, "WAITING", str(tmp_path / "none"))
    late.new = [video(V1)]
    run(late, tmp_path)
    assert not (tmp_path / "none").exists() and late.waiting_list({"done": {}}, "2026-12-30") is None


def test_take_keeps_a_drive_answer_and_refuses_another_file(late, tmp_path, capsys):
    text = f"##### VIDEO {V1}\nSPEECH\nGold at 4,300.\n##### END {V1}\n"
    got = tmp_path / "answer.json"
    got.write_text(json.dumps({"content": base64.b64encode(text.encode()).decode(), "title": "x"}))
    assert late.main(["take", str(got)]) == 0 and "1 of them new" in capsys.readouterr().out
    assert late.read_listened() == {V1: "Gold at 4,300."}
    got.write_bytes(b"\xef\xbb\xbf" + text.replace(V1, V2).replace("\n", "\r\n").encode())        # a Google Doc's export
    assert late.main(["take", str(got)]) == 0 and set(late.read_listened()) == {V1, V2}
    # some documents come out with blank lines round every mark; six videos of 30 Dec were left out for that
    (tmp_path / "listened" / "blank_lines.txt").write_text(
        f"##### VIDEO {V3}\r\n\r\n\r\nSPEECH\r\n\r\n\r\n[00:00] Oil is up.\r\n\r\n\r\n##### END {V3}\r\n", newline="")
    assert late.read_listened()[V3] == "[00:00] Oil is up."
    (tmp_path / "listened" / "blank_lines.txt").unlink()
    # and when Docs turns the marks into headings, their signs are gone from the export (all five of 31 Dec)
    got.write_bytes(b"\xef\xbb\xbf" + (f"VIDEO {V3}\r\nSPEECH\r\nVIDEO CAST 7. Oil is up.\r\n##### END {V3}\r\n"
                                       f"VIDEO {V1[:-1]}x\r\nSPEECH\r\ncut off").encode())
    assert late.main(["take", str(got)]) == 0 and "1 of them new" in capsys.readouterr().out
    assert late.read_listened() == {V1: "Gold at 4,300.", V2: "Gold at 4,300.", V3: "VIDEO CAST 7. Oil is up."}
    got.write_text("nothing here")
    assert late.main(["take", str(got)]) == 1 and len(list((tmp_path / "listened").iterdir())) == 3


def days_of_texts(tr, tmp_path, **days):
    for d, n in days.items():
        folder = tmp_path / "transcripts" / d.replace("_", "-")[1:]
        folder.mkdir(parents=True)
        for i in range(n):
            (folder / f"show__{i}.md").write_text(f"text {i} é")
    tr.PACK_WAIT = 0


def test_old_days_are_packed_and_recent_ones_stay(tr, tmp_path):
    days_of_texts(tr, tmp_path, d2026_12_28=3, d2026_12_29=2, d2027_01_02=2)
    top = tmp_path / "transcripts"
    (top / "podcast_transcripts_2026-12-28.md").write_text("big file")
    assert tr.pack_old("2027-01-02", FAR) == "2026-12-28 3 of 3"
    assert sorted(p.name for p in top.iterdir()) == ["2026-12-28.zip", "2026-12-29", "2027-01-02", "podcast_transcripts_2026-12-28.md"]
    with tr.zipfile.ZipFile(top / "2026-12-28.zip") as z:
        assert z.read("2026-12-28/show__1.md").decode() == "text 1 é"
    with pytest.raises(RuntimeError):
        tr.bundle("2026-12-28", [], [], "")
    assert tr.pack_old("2027-01-02", FAR) == "nothing to do"


def test_a_text_that_differs_from_the_archive_stays(tr, tmp_path):
    days_of_texts(tr, tmp_path, d2026_12_20=3)
    top = tmp_path / "transcripts"
    with tr.zipfile.ZipFile(top / "2026-12-20.zip", "w") as z:
        z.writestr("2026-12-20/show__0.md", "text 0 é")
        z.writestr("2026-12-20/show__1.md", "cut off")
    assert tr.pack_old("2027-01-02", FAR) == "2026-12-20 1 of 3"
    assert sorted(p.name for p in (top / "2026-12-20").iterdir()) == ["show__1.md", "show__2.md"]


def test_no_packing_when_the_time_is_up(tr, tmp_path):
    days_of_texts(tr, tmp_path, d2026_12_20=3)
    assert tr.pack_old("2027-01-02", 0) == "nothing to do"
    assert len(list((tmp_path / "transcripts" / "2026-12-20").iterdir())) == 3
