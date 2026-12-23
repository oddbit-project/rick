import base64
import pickle
import time
from datetime import timedelta
from types import SimpleNamespace

import pytest

from rick.crypto import Fernet256
from rick.resource.redis import CryptRedisCache

KEY = "a" * 64


@pytest.fixture
def make_cache(redis_client):
    """Build caches that share the Redis client and the encryption key."""

    def build(prefix="p:", **kwargs):
        return CryptRedisCache(
            key=KEY, backend=redis_client.client(), prefix=prefix, **kwargs
        )

    return build


@pytest.fixture
def advance_clock(monkeypatch):
    """Move the clock seen by the cache forward; Redis keeps the real one."""

    def advance(seconds):
        monkeypatch.setattr(
            "rick.resource.redis.redis.time",
            SimpleNamespace(time=lambda: time.time() + seconds),
            raising=False,
        )

    return advance


def copy_raw(cache, source, target):
    raw = cache.client().get(source)
    assert raw is not None
    cache.client().set(target, raw)


def test_issue23_claim1_value_moved_to_another_key(make_cache):
    cache = make_cache(bind_context=True)
    cache.set("victim", "admin", ttl=60)
    copy_raw(cache, "p:victim", "p:own")
    assert cache.get("own") is None


def test_issue23_claim2_value_moved_to_another_prefix(make_cache):
    cache = make_cache(bind_context=True)
    cache.set("k", "v", ttl=60)
    copy_raw(cache, "p:k", "q:k")
    assert make_cache("q:", bind_context=True).get("k") is None


@pytest.mark.parametrize("ttl", [60, timedelta(seconds=60), timedelta(seconds=60.9)])
def test_issue23_claim3_value_restored_after_expiry(make_cache, advance_clock, ttl):
    cache = make_cache(bind_context=True)
    cache.set("k", "v", ttl=ttl)
    # rewriting the raw bytes drops the Redis TTL, as a restored copy would
    copy_raw(cache, "p:k", "p:k")
    advance_clock(50)
    assert cache.get("k") == "v"
    advance_clock(60.5)
    assert cache.get("k") is None


def test_issue23_claim4_unbound_entry_is_a_miss(make_cache):
    make_cache().set("k", "v", ttl=60)
    assert make_cache(bind_context=True).get("k") is None


@pytest.mark.parametrize("value", [{"a": [1, None]}, "", 0, False, b"\x00", "ção"])
def test_issue23_guard_round_trip(make_cache, value):
    cache = make_cache(bind_context=True)
    cache.set("chave-ção", value)
    assert cache.get("chave-ção") == value


def test_issue23_guard_no_ttl_does_not_expire(make_cache, advance_clock):
    cache = make_cache(bind_context=True)
    cache.set("k", "v")
    advance_clock(10**9)
    assert cache.get("k") == "v"


def test_issue23_guard_redis_ttl_is_set(make_cache):
    cache = make_cache(bind_context=True)
    cache.set("k", "v", ttl=60)
    assert 0 < cache.client().ttl("p:k") <= 60


def test_issue23_guard_rejected_entry_counts_as_miss(make_cache):
    cache = make_cache(bind_context=True)
    cache.set("a", 1)
    copy_raw(cache, "p:a", "p:b")
    cache.get("a")
    cache.get("b")
    cache.get("missing")
    assert (cache.hits, cache.misses) == (1, 2)


def test_issue23_guard_default_format_is_unchanged(make_cache):
    cache = make_cache()
    cache.set("k", "v")
    raw = cache.client().get("p:k")
    assert (
        pickle.loads(Fernet256(base64.urlsafe_b64encode(KEY.encode())).decrypt(raw))
        == "v"
    )
    assert cache.get("k") == "v"
