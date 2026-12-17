"""Offline C11 checks for one bounded edition in the desk pack and the input bundle."""
import datetime as dt
import io

import pytest

from scripts.bundle import bundle
from scripts.deskpack import deskpack as dp


BUILT = dt.datetime(2024, 1, 4, 6, 13, tzinfo=bundle.SGT)
CUT = BUILT.astimezone(dt.timezone.utc) + dt.timedelta(minutes=30)


def edition(n):
    rows = [f"{i}. {BUILT.date()} Trend · Sample {i} FLIP · {95-i} vs own history · p99"
            for i in range(1, n + 1)]
    if rows:
        rows[-1] += " · also flagged by Technicals"
    return "\n".join([f"DESK ATTENTION | {BUILT.isoformat()} | {n} item{'s' if n != 1 else ''}", *rows])


@pytest.mark.parametrize("n", [0, 1, 20])
def test_same_edition_once_in_each_consumer(monkeypatch, capsys, tmp_path, n):
    text = edition(n) + "\n"
    reads = []

    def get(path, as_json=True, timeout=60):
        if path == "attention-data/desk_attention.txt":
            reads.append((as_json, timeout))
            return text
        raise OSError("Other sources offline")

    monkeypatch.setattr(dp, "get", get)
    monkeypatch.setattr(dp, "open", lambda *a, **kw: io.StringIO(), raising=False)
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: dp)
    for name in ("get", "get_text"):
        monkeypatch.setattr(bundle, name, get)
    dp.main(CUT)
    pack = capsys.readouterr().out
    combined, _ = bundle.build(tmp_path, CUT.astimezone(bundle.SGT))
    assert reads == [(False, 12), (False, 12)]
    assert combined.count("attention-data/desk_attention.txt") == 1
    inline = combined.split("### 2g DESK PACK")[1].split("## 3 CLAUDE SCANS")[0]
    for body in (pack, inline):
        assert body.count("B DESK ATTENTION") == 1
        section = body.split("B DESK ATTENTION")[1].split("S SEASONALITY")[0].strip()
        assert f"{BUILT:%Y-%m-%d %H:%M} SGT · 0.5h old" in section
        assert section.splitlines()[1:] == text.splitlines()[1:]
        assert n or "0 items" in section
        assert "END OF DESK PACK" in body


def test_exact_age_limit_and_future_edition(monkeypatch):
    monkeypatch.setattr(dp, "get", lambda *a, **kw: edition(1))
    end = BUILT + dt.timedelta(hours=dp.ATTENTION_MAX_AGE_H)
    assert "Sample 1" in dp.attention_section(end)
    for cut in (end + dt.timedelta(seconds=1), BUILT - dt.timedelta(seconds=1)):
        output = dp.attention_section(cut)
        assert "STALE" in output and "Sample 1" not in output
    assert f"{dp.ATTENTION_MAX_AGE_H + 1}.0h old" in dp.attention_section(end + dt.timedelta(hours=1))


@pytest.mark.parametrize("text", [
    "", "error", edition(21), edition(2).splitlines()[0],
    edition(1).replace("+08:00", ""), edition(1).replace("1. ", "2. "),
    edition(1).replace("1. 2024-01-04", "1. 2024-01-05"),
    edition(1).replace("1. 2024-01-04", "1. 2023-02-29"),
    edition(1) + "\nextra line", edition(1) + "\x00", edition(1).ljust(5001)
])
def test_refuse_malformed_editions(monkeypatch, text):
    monkeypatch.setattr(dp, "get", lambda *a, **kw: text)
    assert "unavailable" in dp.attention_section(CUT)


def test_wire_and_character_bounds_and_outage(monkeypatch):
    sizes = []

    class Stream(io.BytesIO):
        def read(self, size=-1):
            sizes.append(size)
            return super().read(size)

    good = edition(1).ljust(5000, "𝛔")
    monkeypatch.setattr(dp.urllib.request, "urlopen", lambda *a, **kw: Stream(good.encode()))
    result = dp.attention_section(CUT)
    assert len(result) <= 5000 + 120 and result.endswith(good.splitlines()[1])
    monkeypatch.setattr(dp.urllib.request, "urlopen", lambda *a, **kw: Stream(b"x" * 40000))
    assert "unavailable" in dp.attention_section(CUT)
    assert sizes == [20001, 20001]

    def fail(*a, **kw):
        raise TimeoutError("Never echo this detail")

    monkeypatch.setattr(dp.urllib.request, "urlopen", fail)
    out = dp.attention_section(CUT)
    assert "unavailable" in out and "detail" not in out


def test_yesterdays_edition_is_stale_next_morning(monkeypatch):
    """Codex P1 on #670: a failed morning publish must not pass yesterday's rows to the next Takeaways."""
    monkeypatch.setattr(dp, "get", lambda *a, **kw: edition(3))
    next_bundle = BUILT + dt.timedelta(days=1, minutes=33)  # 06:46 SGT the next day
    out = dp.attention_section(next_bundle)
    assert "STALE" in out and "Sample 1" not in out
