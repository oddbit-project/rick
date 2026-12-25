import base64
import pickle
import struct
import time
from datetime import timedelta

import redis

from rick.crypto import Fernet256
from rick.resource import CacheInterface


class RedisCache(CacheInterface):
    """
    Implements basic cache operations on a Redis backend

    Data is serialized using pickle. To access actual Redis-specific functions, the client is available via client()

    SECURITY WARNING (CWE-502 - Deserialization of Untrusted Data):
        By default values are serialized/deserialized with pickle, so get()
        runs pickle.loads() on whatever bytes are stored under the key. Any
        party able to write to the Redis keyspace (a shared/multi-tenant or
        unauthenticated instance, a separate injection, a compromised server)
        can therefore achieve arbitrary code execution in this process.

        Use this class only against a Redis instance that is fully trusted and
        that only trusted parties can write to. If the backing store is not
        trusted, either supply a non-executing serializer/deserializer (e.g.
        JSON, or rick's msgpack restricted to plain data types) via the
        serializer=/deserializer= parameters, or use CryptRedisCache, which
        authenticates the stored bytes with Fernet256 before unpickling (see
        its docstring for what this does not cover).
    """

    def __init__(self, **kwargs):
        """
        :param kwargs: list of optional parameters

        Available parameters:
            host='localhost'
            port=6379,
            db=0
            password=None
            socket_timeout=None,
            socket_connect_timeout=None
            socket_keepalive=None
            socket_keepalive_options=None
            connection_pool=None
            unix_socket_path=None,
            encoding='utf-8'
            encoding_errors='strict'
            charset=None
            errors=None,
            decode_responses=False
            retry_on_timeout=False
            ssl=False
            ssl_keyfile=None
            ssl_certfile=None
            ssl_cert_reqs='required'
            ssl_ca_certs=None
            max_connections=None
            single_connection_client=False
            health_check_interval=0

            backend=None
            serializer=None
            deserializer=None
            prefix=None

        Note: if backend is specified, the value is used as redis adapter - this allows the wrapping of a pre-existing
        redis client instance into a RedisCache object:
        example:
            cache = RedisCache(backend=my_existing_redis)
        Such a client stays open when the cache is discarded; close() still closes it.
        """

        # monitor stats on get()
        self.hits = 0
        self.misses = 0

        self._serialize = kwargs.pop("serializer", pickle.dumps)
        self._deserialize = kwargs.pop("deserializer", pickle.loads)
        self._prefix = kwargs.pop("prefix", "")
        backend = kwargs.pop("backend", None)
        self._owns_client = backend is None
        self._redis = backend if backend is not None else redis.Redis(**kwargs)

    def get(self, key):
        v = self._redis.get(self._prefix + key)
        if v is None:
            self.misses += 1
            return None

        self.hits += 1
        return self._deserialize(v)

    def set(self, key, value, ttl=None):
        return self._redis.set(self._prefix + key, self._serialize(value), ex=ttl)

    def has(self, key):
        return self._redis.exists(self._prefix + key) == 1

    def remove(self, key):
        return self._redis.unlink(self._prefix + key) == 1

    def purge(self):
        return self._redis.flushdb()

    def client(self) -> redis.Redis:
        return self._redis

    def close(self):
        if hasattr(self, "_redis") and self._redis is not None:
            self._redis.close()
            self._redis = None

    def set_prefix(self, prefix):
        self._prefix = prefix

    def hit_rate(self):
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0

    def __del__(self):
        # A client passed in as backend may still be in use elsewhere
        if getattr(self, "_owns_client", False):
            RedisCache.close(self)


class CryptRedisCache(RedisCache):
    """
    RedisCache that encrypts and authenticates values with Fernet256

    SECURITY WARNING (CWE-345 - Insufficient Verification of Data Authenticity):
        By default only the value is authenticated, not the key it is stored under nor its
        expiry. A party able to write to the Redis keyspace cannot read or forge
        values, but can make get() return a genuine value:
            - under another key, or under another prefix that uses the same
              encryption key, by copying the stored bytes;
            - after it expired, was removed or was overwritten, by writing back
              a saved copy.

        If the backing store is not trusted, use bind_context=True. The full key
        (prefix included) and the expiry are then stored inside the encrypted
        value, and get() treats an entry as a miss when they do not match, when it
        expired, or when it was written without bind_context. It does not stop an
        entry from being restored after it was removed or overwritten, until its
        original expiry (forever if it had no ttl), nor from being copied to the
        same key in another Redis database or server that uses the same encryption
        key.
    """

    # marks values that carry their expiry and key. A pickle never starts with it, and its first byte
    # makes pickle.loads() fail at once if a cache without bind_context reads such a value
    _BOUND_MARKER = b"rick-bound-1:"
    # expiry (0 if none), key length
    _BOUND_HEADER = struct.Struct(">dI")

    def __init__(self, key: str = None, bind_context: bool = False, **kwargs):
        """
        :param key_list: base64-encode key (256 bit)
        :param bind_context: if True, reject values moved to another key or restored after expiring
        :param kwargs: list of optional parameters

        Available parameters:
            host='localhost'
            port=6379,
            db=0
            password=None
            socket_timeout=None,
            socket_connect_timeout=None
            socket_keepalive=None
            socket_keepalive_options=None
            connection_pool=None
            unix_socket_path=None,
            encoding='utf-8'
            encoding_errors='strict'
            charset=None
            errors=None,
            decode_responses=False
            retry_on_timeout=False
            ssl=False
            ssl_keyfile=None
            ssl_certfile=None
            ssl_cert_reqs='required'
            ssl_ca_certs=None
            max_connections=None
            single_connection_client=False
            health_check_interval=0
            backend=None
        """
        if key is None:
            raise ValueError("Empty fernet encryption key")

        key_bytes = key.encode("utf-8")
        if len(key_bytes) != 64:
            raise ValueError("CryptRedis: key must be a 64 byte string")
        key = base64.urlsafe_b64encode(key_bytes)

        super().__init__(**kwargs)
        self._crypt = Fernet256(key)
        self._bind_context = bind_context
        self._serialize = self._serializer
        self._deserialize = self._deserializer

    def get(self, key):
        if not self._bind_context:
            return super().get(key)

        full_key = self._prefix + key
        v = self._redis.get(full_key)
        payload = None if v is None else self._unbind(full_key, self._crypt.decrypt(v))
        if payload is None:
            self.misses += 1
            return None

        self.hits += 1
        # authenticated by decrypt(), see _deserializer()
        return pickle.loads(payload)  # nosec B301

    def set(self, key, value, ttl=None):
        if not self._bind_context or value is None:
            return super().set(key, value, ttl)

        full_key = self._prefix + key
        data = self._crypt.encrypt(self._bind(full_key, pickle.dumps(value), ttl))
        return self._redis.set(full_key, data, ex=ttl)

    def _bind(self, full_key: str, payload: bytes, ttl) -> bytes:
        expires = 0
        if ttl is not None:
            if isinstance(ttl, timedelta):
                ttl = ttl.total_seconds()
            # whole seconds, as Redis applies them
            expires = time.time() + int(ttl)
        key_bytes = full_key.encode("utf-8")
        header = self._BOUND_HEADER.pack(expires, len(key_bytes))
        return self._BOUND_MARKER + header + key_bytes + payload

    def _unbind(self, full_key: str, data: bytes):
        """
        Return the pickled value, or None if data does not belong to full_key or has expired
        """
        if not data.startswith(self._BOUND_MARKER):
            return None
        offset = len(self._BOUND_MARKER)
        expires, key_len = self._BOUND_HEADER.unpack_from(data, offset)
        offset += self._BOUND_HEADER.size
        if data[offset : offset + key_len] != full_key.encode("utf-8"):
            return None
        if expires and time.time() >= expires:
            return None
        return data[offset + key_len :]

    def _serializer(self, data):
        if data is not None:
            return self._crypt.encrypt(pickle.dumps(data))
        return data

    def _deserializer(self, data):
        if data is not None:
            # data is Fernet256-authenticated by decrypt() before unpickling, so
            # only bytes this process encrypted can ever reach pickle.loads()
            return pickle.loads(self._crypt.decrypt(data))  # nosec B301
        return data
