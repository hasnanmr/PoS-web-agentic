"""JwksCache.check: readiness of the login signing keys."""

from __future__ import annotations

from typing import Any

import pytest

from app.auth.tokens import JwksCache

JWKS = {
    "keys": [
        {
            "kty": "EC",
            "crv": "P-256",
            "kid": "k1",
            "x": "f83OJ3D2xF1Bg8vub9tLe1gHMzV76e8Tus9uPHvRVEU",
            "y": "x_FEzRu9m36HLN_tue659LNpXW6pCyStikYjKIWI5a0",
        }
    ]
}


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_check_fetches_and_counts_keys() -> None:
    cache = JwksCache(lambda: JWKS, clock=Clock())
    assert cache.check() == 1


def test_check_raises_when_no_key_was_ever_fetched() -> None:
    def down() -> dict[str, Any]:
        raise OSError("unreachable")

    with pytest.raises(OSError):
        JwksCache(down, clock=Clock()).check()


def test_check_keeps_working_on_cached_keys_when_refresh_fails() -> None:
    clock = Clock()
    calls = {"n": 0}

    def flaky() -> dict[str, Any]:
        calls["n"] += 1
        if calls["n"] > 1:
            raise OSError("unreachable")
        return JWKS

    cache = JwksCache(flaky, ttl_seconds=10, clock=clock)
    assert cache.check() == 1
    clock.now = 100  # stale: refresh fails, cached key still verifies tokens
    assert cache.check() == 1
    assert calls["n"] == 2


def test_check_raises_on_empty_keyset() -> None:
    with pytest.raises(Exception):  # noqa: B017 - PyJWKSetError or TokenError
        JwksCache(lambda: {"keys": []}, clock=Clock()).check()
