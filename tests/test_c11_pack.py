"""Offline checks for the C11 and C14 editions in the desk pack and input bundle."""
import datetime as dt
import io

import pytest

from scripts.bundle import bundle
from scripts.deskpack import deskpack as dp


BUILT = dt.datetime(2024, 1, 4, 6, 13, tzinfo=bundle.SGT)
CUT = BUILT.astimezone(dt.timezone.utc) + dt.timedelta(minutes=30)
POTENTIAL = "attention-data/potential_trades.txt"
FEEDS = [(dp.attention_section, "DESK ATTENTION", 5000),
         (dp.potential_section, "POTENTIAL TRADES", 3000)]


def edition(n):
    rows = [f"{i}. {BUILT.date()} Trend · Sample {i} FLIP · {95-i} vs own history · p99"
            for i in range(1, n + 1)]
    if rows:
        rows[-1] += " · also flagged by Technicals"
    return "\n".join([f"DESK ATTENTION | {BUILT.isoformat()} | {n} item{'s' if n != 1 else ''}", *rows])


@pytest.mark.parametrize("n", [0, 1, 20])
def test_same_edition_once_in_each_consumer(monkeypatch, capsys, tmp_path, n):
    text = edition(n) + "\n"
    tagged = text.replace("DESK ATTENTION", "POTENTIAL TRADES").replace("Sample", "Watch").replace("p99", "BoE Thu")
    reads = []

    def get(path, as_json=True, timeout=60):
        if path in ("attention-data/desk_attention.txt", POTENTIAL):
            reads.append((path, as_json, timeout))
            return tagged if path == POTENTIAL else text
        raise OSError("Other sources offline")

    monkeypatch.setattr(dp, "get", get)
    monkeypatch.setattr(dp, "open", lambda *a, **kw: io.StringIO(), raising=False)
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: dp)
    for name in ("get", "get_text"):
        monkeypatch.setattr(bundle, name, get)
    dp.main(CUT)
    pack = capsys.readouterr().out
    combined, _ = bundle.build(tmp_path, CUT.astimezone(bundle.SGT))
    assert reads == [("attention-data/desk_attention.txt", False, 12), (POTENTIAL, False, 12)] * 2
    assert combined.count("attention-data/desk_attention.txt") == 1
    assert combined.count(POTENTIAL) == 1
    inline = combined.split("### 2g DESK PACK")[1].split("## 3 CLAUDE SCANS")[0]
    for body in (pack, inline):
        assert body.count("B DESK ATTENTION") == 1
        assert body.count("B2 POTENTIAL TRADES") == 1
        b, b2 = body.split("B DESK ATTENTION")[1].split("S SEASONALITY")[0].split("B2 POTENTIAL TRADES")
        assert b2.startswith(" (extreme + catalyst) · INPUT: judge, may card as a run-up or event trade "
                             "with the catalyst named, do not reprint the list")
        for section, original in ((b, text), (b2, tagged)):
            assert f"{BUILT:%Y-%m-%d %H:%M} SGT · 0.5h old" in section
            assert section.strip().splitlines()[1:] == original.splitlines()[1:]
            assert n or "0 items" in section
        assert "END OF DESK PACK" in body


@pytest.mark.parametrize("section,label,limit", FEEDS)
def test_exact_age_limit_and_future_edition(monkeypatch, section, label, limit):
    monkeypatch.setattr(dp, "get", lambda *a, **kw: edition(1).replace("DESK ATTENTION", label))
    end = BUILT + dt.timedelta(hours=dp.ATTENTION_MAX_AGE_H)
    assert "Sample 1" in section(end)
    for cut in (end + dt.timedelta(seconds=1), BUILT - dt.timedelta(seconds=1)):
        output = section(cut)
        assert "STALE" in output and "Sample 1" not in output
    assert f"{dp.ATTENTION_MAX_AGE_H + 1}.0h old" in section(end + dt.timedelta(hours=1))


@pytest.mark.parametrize("section,label,limit", FEEDS)
@pytest.mark.parametrize("text", [
    "", "error", edition(21), edition(2).splitlines()[0],
    edition(1).replace("+08:00", ""), edition(1).replace("1. ", "2. "),
    edition(1).replace("1. 2024-01-04", "1. 2024-01-05"),
    edition(1).replace("1. 2024-01-04", "1. 2023-02-29"),
    edition(1) + "\nextra line", edition(1) + "\x00", edition(1).ljust(5001)
])
def test_refuse_malformed_editions(monkeypatch, section, label, limit, text):
    monkeypatch.setattr(dp, "get", lambda *a, **kw: text.replace("DESK ATTENTION", label))
    assert "unavailable" in section(CUT)


@pytest.mark.parametrize("section,label,limit", FEEDS)
def test_wire_and_character_bounds_and_outage(monkeypatch, section, label, limit):
    sizes = []

    class Stream(io.BytesIO):
        def read(self, size=-1):
            sizes.append(size)
            return super().read(size)

    good = edition(1).replace("DESK ATTENTION", label).ljust(limit, "𝛔")
    monkeypatch.setattr(dp.urllib.request, "urlopen", lambda *a, **kw: Stream(good.encode()))
    result = section(CUT)
    assert len(result) <= limit + (120 if limit == 5000 else 180) and result.endswith(good.splitlines()[1])
    monkeypatch.setattr(dp.urllib.request, "urlopen", lambda *a, **kw: Stream((good + "x").encode()))
    assert "unavailable" in section(CUT)
    monkeypatch.setattr(dp.urllib.request, "urlopen", lambda *a, **kw: Stream(b"x" * 40000))
    assert "unavailable" in section(CUT)
    assert sizes == [4 * limit + 1] * 3

    def fail(*a, **kw):
        raise TimeoutError("Never echo this detail")

    monkeypatch.setattr(dp.urllib.request, "urlopen", fail)
    out = section(CUT)
    assert "unavailable" in out and "detail" not in out


def test_yesterdays_edition_is_stale_next_morning(monkeypatch):
    """Codex P1 on #670: a failed morning publish must not pass yesterday's rows to the next Takeaways."""
    monkeypatch.setattr(dp, "get", lambda *a, **kw: edition(3))
    next_bundle = BUILT + dt.timedelta(days=1, minutes=33)  # 06:46 SGT the next day
    out = dp.attention_section(next_bundle)
    assert "STALE" in out and "Sample 1" not in out


def test_potential_requires_own_label_and_clock(monkeypatch):
    text = edition(1)
    monkeypatch.setattr(dp, "get", lambda *a, **kw: text)
    assert "unavailable" in dp.potential_section(CUT)
    prior = BUILT - dt.timedelta(days=1)
    old = text.replace("DESK ATTENTION", "POTENTIAL TRADES").replace(str(BUILT.date()), str(prior.date()))
    monkeypatch.setattr(dp, "get", lambda path, **kw: old if path == POTENTIAL else text)
    assert "Sample 1" in dp.attention_section(CUT)
    b2 = dp.potential_section(CUT)
    assert "STALE" in b2 and "Sample 1" not in b2 and "may card" not in b2
