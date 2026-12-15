"""Transport tests use a local synthetic ledger. No account or remote call."""
import gzip
import json
from pathlib import Path

import pytest

from scripts import flows_private as store


def prior():
    return {"version": 1, "funds": {"XX0000000001": [
        {"date": "2026-01-05", "currency": "USD", "shares": 5, "nav": 1}]}}


def configure(tmp_path, monkeypatch, transfer):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("GITHUB_ENV", str(tmp_path / "env"))
    monkeypatch.setattr(store, "transfer", transfer)
    assert store.main("restore") == 0
    fields = dict(s.split("=", 1) for s in (tmp_path / "env").read_text().splitlines())
    for name, value in fields.items():
        monkeypatch.setenv(name, value)
    return fields


def test_private_append_and_unaudited_states_do_not_escape(tmp_path, monkeypatch, capsys):
    captured = []

    def transfer(method, raw=None, claim=None):
        if method == "POST":
            return prior(), "b"*64
        assert method == "PUT" and claim == "b"*64
        captured.append(json.loads(gzip.decompress(raw)))

    fields = configure(tmp_path, monkeypatch, transfer)
    path = Path(fields["A68_PRIVATE_STATE"])
    assert fields["A68_CAPTURE"] == "1" and path.stat().st_mode & 0o077 == 0
    assert store.main("persist") == 0 and not captured
    state = prior()
    rows = state["funds"]["XX0000000001"]
    rows.append(dict(rows[0], date="2026-01-06", shares=8))
    path.write_text(json.dumps(state))
    assert store.main("persist") == 0 and captured == [state]
    for bad in [dict(state, other=True), dict(state, funds={}),
                dict(state, funds={"XX0000000001": rows[::-1]}),
                dict(state, funds={"XX0000000001": [dict(rows[0], nav=2)]})]:
        path.write_text(json.dumps(bad))
        assert store.main("persist") == 1 and len(captured) == 1
    assert "XX0000000001" not in capsys.readouterr().out


def test_unavailable_is_distinct_from_first_use(tmp_path, monkeypatch, capsys):
    def failure(*args):
        raise RuntimeError("private data")

    fields = configure(tmp_path, monkeypatch, failure)
    assert fields == {"A68_CAPTURE": "0"}
    report = capsys.readouterr().out
    assert "::warning::" in report and "private data" not in report


def test_unclaimed_file_must_be_unchanged(tmp_path, monkeypatch):
    fields = configure(tmp_path, monkeypatch, lambda method: ({"version": 1, "funds": {}}, ""))
    assert fields["A68_CAPTURE"] == "0" and store.main("persist") == 0
    path = Path(fields["A68_PRIVATE_STATE"])
    path.write_text(json.dumps(prior()))
    assert store.main("persist") == 1
    path.unlink()
    path.symlink_to(path.parent / "receipt")
    assert store.main("persist") == 1


def test_archive_uses_private_storage_and_oidc_only(monkeypatch):
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://example.invalid/?request=dummy")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "dummy")

    def fake(url, *, headers, allow_redirects, timeout):
        assert not allow_redirects and "audience=macro-desk%3Aa68-flows%3Aprivate" in url
        assert headers == {"Authorization": "Bearer dummy"}
        return type("Fixture", (), {"status_code": 200, "json": lambda self: {"value": "id"}})()

    monkeypatch.setattr(store.requests, "get", fake)
    assert store.token() == "id"
    wf = (Path(__file__).resolve().parents[1] / ".github/workflows/flows.yml").read_text()
    assert "id-token: write" in wf and wf.count("secrets.") == 1
    assert (wf.index("flows_private restore") < wf.index("flows.build --out") <
            wf.index("scripts.flows_release ") < wf.index("flows_private persist") <
            wf.index("Remove private working files") < wf.index("HEAD:refs/heads/flows-data"))
    assert "git add ." not in wf and "upload-artifact" not in wf


def test_duplicate_keys_and_untrusted_values_fail_closed():
    with pytest.raises(ValueError):
        store.validate(b'{"version":1,"version":2,"funds":{}}')
    for key, val in [("shares", float("nan")), ("nav", 0), ("date", "2026-01-03"), ("currency", "US")]:
        state = prior()
        state["funds"]["XX0000000001"][0][key] = val
        with pytest.raises(ValueError):
            store.validate(json.dumps(state).encode())


def test_wire_body_verified_with_redirects_disabled(monkeypatch):
    import hashlib
    import io
    from contextlib import nullcontext
    from types import SimpleNamespace

    monkeypatch.setattr(store, "token", lambda: "oidc")
    raw = gzip.compress(json.dumps(prior()).encode())
    reply = SimpleNamespace(status_code=200, raw=io.BytesIO(raw), headers={
        "X-A68-SHA256": hashlib.sha256(raw).hexdigest(), "Content-Type": "application/gzip",
        "X-A68-Claim": "c"*64})

    def send(method, url, **kwargs):
        assert url == store.ENDPOINT and not kwargs["allow_redirects"] and kwargs["stream"]
        hdr = kwargs["headers"]
        assert hdr["Authorization"] == "Bearer oidc"
        if method == "PUT":
            assert hdr["X-A68-Claim"] == "c"*64
            assert hdr["X-A68-SHA256"] == hashlib.sha256(kwargs["data"]).hexdigest()
        return nullcontext(reply)

    monkeypatch.setattr(store.requests, "request", send)
    assert store.transfer("POST") == (prior(), "c"*64)
    reply.raw = io.BytesIO(raw + b"X")
    with pytest.raises(ValueError):
        store.transfer("POST")
    for status in (302, 401, 404, 503):
        reply.status_code = status
        with pytest.raises(ValueError):
            store.transfer("POST")
    reply.status_code = 204
    assert store.transfer("PUT", raw, "c"*64) is None
