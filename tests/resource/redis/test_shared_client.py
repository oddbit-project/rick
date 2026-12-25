import gc

import pytest
import redis

from rick.resource.redis import CryptRedisCache, RedisCache


@pytest.fixture
def client(redis_container):
    client = redis.Redis(
        host=redis_container.get_container_host_ip(),
        port=redis_container.get_exposed_port(6379),
    )
    yield client
    client.close()


def _make(cls, **kwargs):
    if issubclass(cls, CryptRedisCache):
        kwargs["key"] = "a" * 64
    return cls(**kwargs)


@pytest.mark.parametrize("cls", [RedisCache, CryptRedisCache])
class TestSharedClient:
    def test_discarded_cache_leaves_a_pending_reply_alone(self, client, cls):
        connection = client.connection_pool.get_connection()
        try:
            connection.send_command("BLPOP", "empty", 1)
            cache = _make(cls, backend=client)
            assert cache.has("missing") is False
            del cache
            gc.collect()
            assert connection.read_response() is None
        finally:
            client.connection_pool.release(connection)

    def test_discarded_cache_closes_its_own_client(self, redis_container, cls):
        cache = _make(
            cls,
            host=redis_container.get_container_host_ip(),
            port=redis_container.get_exposed_port(6379),
        )
        pool = cache.client().connection_pool
        connection = pool.get_connection()
        pool.release(connection)
        assert connection.is_connected
        del cache
        gc.collect()
        assert not connection.is_connected

    def test_discarding_does_not_call_an_overridden_close(self, redis_container, cls):
        calls = []

        class Sub(cls):
            def close(self):
                calls.append(1)
                super().close()

        cache = _make(
            Sub,
            host=redis_container.get_container_host_ip(),
            port=redis_container.get_exposed_port(6379),
        )
        del cache
        gc.collect()
        assert calls == []

    def test_close_still_closes_a_shared_client(self, client, cls):
        connection = client.connection_pool.get_connection()
        client.connection_pool.release(connection)
        cache = _make(cls, backend=client)
        cache.close()
        assert not connection.is_connected
        assert cache.client() is None
