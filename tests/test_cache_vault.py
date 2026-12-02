"""Only authenticated ciphertext may enter the Actions history cache."""
import base64
from pathlib import Path

import pytest
from cryptography.exceptions import InvalidTag

from hybrid.cache_vault import seal, unseal, key


def test_encrypted_history_round_trip_rejects_alteration(tmp_path, monkeypatch):
    secret = base64.b64encode(bytes(range(32))).decode()
    monkeypatch.setenv("HYBRID_CACHE_KEY", secret)
    private = tmp_path / "history"
    private.mkdir()
    payload = b"private test observation"
    (private / "fixture").write_bytes(payload)
    archive = tmp_path / "vault" / "history.aes"
    seal(private, archive)
    encrypted = archive.read_bytes()
    assert payload not in encrypted
    restored = tmp_path / "restored"
    unseal(restored, archive)
    assert (restored / "fixture").read_bytes() == payload
    monkeypatch.setenv("HYBRID_CACHE_KEY", base64.b64encode(bytes(reversed(range(32)))).decode())
    with pytest.raises(InvalidTag):
        unseal(tmp_path / "wrong", archive)
    monkeypatch.setenv("HYBRID_CACHE_KEY", secret)
    archive.write_bytes(encrypted[:-1] + bytes([encrypted[-1] ^ 1]))
    with pytest.raises(InvalidTag):
        unseal(tmp_path / "altered", archive)
    assert not (tmp_path / "altered").exists()


def test_wrong_key_length_is_rejected(monkeypatch):
    monkeypatch.setenv("HYBRID_CACHE_KEY", "aGVsbG8=")
    with pytest.raises(ValueError, match="32 random bytes"):
        key()
