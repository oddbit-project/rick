# Redis Cache

Rick provides Redis-based caching implementations with support for custom serialization, encryption, and full Redis
client access. The module offers two cache classes: `RedisCache` for standard caching and `CryptRedisCache` for
encrypted caching of sensitive data.

**Location:** `rick.resource.redis`

!!! danger "`RedisCache` unpickles whatever is stored in Redis"
    By default `RedisCache` serializes values with `pickle`, so `get()` runs
    `pickle.loads()` on the bytes read from Redis. Any party able to write to the
    Redis keyspace can achieve **arbitrary code execution** in your process
    (CWE-502). Only use the default `RedisCache` against a Redis instance that is
    fully trusted and only writable by trusted parties. Otherwise use a
    non-executing serializer or `CryptRedisCache` — see
    [Security Considerations](#security-considerations).

## Overview

Redis caching in Rick provides:

- **Standardized Interface** - Implements `CacheInterface` for consistency
- **Flexible Serialization** - Support for pickle, JSON, MessagePack, or custom serializers
- **Encryption Support** - Built-in encrypted caching with Fernet256
- **Key Prefixing** - Namespace isolation for multiple applications or environments
- **TTL Support** - Automatic expiration of cached data
- **Full Client Access** - Direct access to underlying Redis client for advanced operations
- **Backend Wrapping** - Wrap existing Redis clients with cache interface

## RedisCache

Basic Redis cache implementation with pickle serialization by default.

**Location:** `rick.resource.redis.RedisCache`

### Constructor Parameters

```python
RedisCache(**kwargs)
```

**Redis Connection Parameters:**

| Parameter                  | Type           | Default     | Description                      |
|----------------------------|----------------|-------------|----------------------------------|
| `host`                     | str            | 'localhost' | Redis server hostname            |
| `port`                     | int            | 6379        | Redis server port                |
| `db`                       | int            | 0           | Redis database number            |
| `password`                 | str            | None        | Redis password                   |
| `socket_timeout`           | float          | None        | Socket timeout in seconds        |
| `socket_connect_timeout`   | float          | None        | Connection timeout in seconds    |
| `socket_keepalive`         | bool           | None        | Enable TCP keepalive             |
| `socket_keepalive_options` | dict           | None        | TCP keepalive options            |
| `connection_pool`          | ConnectionPool | None        | Custom connection pool           |
| `unix_socket_path`         | str            | None        | Unix socket path                 |
| `encoding`                 | str            | 'utf-8'     | String encoding                  |
| `encoding_errors`          | str            | 'strict'    | Encoding error handling          |
| `decode_responses`         | bool           | False       | Decode responses to strings      |
| `retry_on_timeout`         | bool           | False       | Retry on timeout                 |
| `ssl`                      | bool           | False       | Enable SSL                       |
| `ssl_keyfile`              | str            | None        | SSL key file path                |
| `ssl_certfile`             | str            | None        | SSL certificate file path        |
| `ssl_cert_reqs`            | str            | 'required'  | SSL certificate requirements     |
| `ssl_ca_certs`             | str            | None        | SSL CA certificates path         |
| `max_connections`          | int            | None        | Maximum connections in pool      |
| `single_connection_client` | bool           | False       | Use single connection            |
| `health_check_interval`    | int            | 0           | Health check interval in seconds |

**Cache-Specific Parameters:**

| Parameter      | Type        | Default      | Description                    |
|----------------|-------------|--------------|--------------------------------|
| `backend`      | redis.Redis | None         | Wrap existing Redis client     |
| `serializer`   | callable    | pickle.dumps | Function to serialize values   |
| `deserializer` | callable    | pickle.loads | Function to deserialize values |
| `prefix`       | str         | ""           | Key prefix for namespacing     |

### Methods

#### get(key)

Retrieve a value from the cache.

```python
value = cache.get('user:123')
```

**Parameters:**

- `key` (str) - Cache key

**Returns:** Cached value or `None` if not found

#### set(key, value, ttl=None)

Store a value in the cache.

```python
cache.set('user:123', user_data, ttl=3600)
```

**Parameters:**

- `key` (str) - Cache key
- `value` (any) - Value to cache (must be serializable)
- `ttl` (int, optional) - Time-to-live in seconds

**Returns:** True if successful

#### has(key)

Check if a key exists in the cache.

```python
if cache.has('user:123'):
    print("Key exists")
```

**Parameters:**

- `key` (str) - Cache key

**Returns:** `True` if key exists, `False` otherwise

#### remove(key)

Remove a key from the cache.

```python
cache.remove('user:123')
```

**Parameters:**

- `key` (str) - Cache key

**Returns:** `True` if key was removed, `False` if key didn't exist

#### purge()

Clear all keys from the current database.

```python
cache.purge()
```

**Warning:** This flushes the entire Redis database. Use with caution.

**Returns:** True if successful

#### client()

Get the underlying Redis client for advanced operations.

```python
redis_client = cache.client()
redis_client.pipeline()
```

**Returns:** `redis.Redis` instance

#### close()

Close the Redis connection. This also closes a client that was passed in as `backend`.

```python
cache.close()
```

#### set_prefix(prefix)

Change the key prefix.

```python
cache.set_prefix('myapp:prod:')
```

**Parameters:**

- `prefix` (str) - New key prefix

#### hit_rate()

Calculate the cache hit rate based on internal hit/miss counters. Every call to `get()` increments either the
`hits` or `misses` counter. `hit_rate()` returns the ratio of hits to total requests.

```python
cache.get('key1')  # miss
cache.set('key1', 'value')
cache.get('key1')  # hit
cache.get('key1')  # hit

print(cache.hit_rate())  # 0.6666... (2 hits / 3 total)
print(cache.hits)        # 2
print(cache.misses)      # 1
```

**Returns:** `float` between 0 and 1 (0 if no requests have been made)

## CryptRedisCache

Encrypted Redis cache implementation that extends `RedisCache` with automatic encryption/decryption using Fernet256.

**Location:** `rick.resource.redis.CryptRedisCache`

### Constructor Parameters

```python
CryptRedisCache(key, bind_context=False, **kwargs)
```

**Required Parameter:**

| Parameter | Type | Description                                          |
|-----------|------|------------------------------------------------------|
| `key`     | str  | Encryption key that must be exactly 64 bytes when UTF-8 encoded (will be base64 encoded) |

**Optional Parameter:**

| Parameter      | Type | Default | Description                                                                      |
|----------------|------|---------|----------------------------------------------------------------------------------|
| `bind_context` | bool | False   | Reject values that were moved to another key or restored after expiring          |

**Additional Parameters:** All parameters from `RedisCache` are supported.

**Important:** The encryption key must be exactly 64 bytes long when encoded as UTF-8. The key is base64-encoded
internally to create a Fernet256 key. For ASCII keys, 64 characters equals 64 bytes; for multi-byte characters, ensure
the byte length is correct.

### Generating Encryption Keys

```python
import secrets

# Generate a secure 64-character key
encryption_key = secrets.token_hex(32)  # Generates 64 hex characters
print(f"Key: {encryption_key}")
```

### Methods

`CryptRedisCache` inherits all methods from `RedisCache`. Values are automatically encrypted on `set()` and decrypted on
`get()`.

**Important:** by default, only the value is authenticated, not the key or the TTL. If Redis is not trusted, see
[Binding values to their key and expiry](#binding-values-to-their-key-and-expiry-cwe-345).

## Basic Usage Examples

### Simple Caching

```python
from rick.resource.redis import RedisCache

# Create cache instance
cache = RedisCache(host='localhost', port=6379, db=0)

# Store value
cache.set('greeting', 'Hello, World!')

# Retrieve value
message = cache.get('greeting')
print(message)  # Output: Hello, World!

# Check existence
if cache.has('greeting'):
    print("Key exists")

# Remove key
cache.remove('greeting')

# Close connection
cache.close()
```

### Caching with TTL

```python
from rick.resource.redis import RedisCache
from time import sleep

cache = RedisCache(host='localhost')

# Cache with 60-second expiration
cache.set('temp_data', {'status': 'processing'}, ttl=60)

# Data is available
print(cache.has('temp_data'))  # True

# Wait for expiration
sleep(61)

# Data is gone
print(cache.has('temp_data'))  # False
```

### Caching Complex Objects

```python
from rick.resource.redis import RedisCache
from datetime import datetime
from decimal import Decimal

cache = RedisCache(host='localhost')

# Cache complex data structures
user_data = {
    'id': 123,
    'name': 'John Doe',
    'balance': Decimal('1234.56'),
    'created_at': datetime.now(),
    'preferences': {
        'theme': 'dark',
        'notifications': True
    }
}

cache.set('user:123', user_data)
retrieved = cache.get('user:123')

# All types are preserved with pickle
assert isinstance(retrieved['balance'], Decimal)
assert isinstance(retrieved['created_at'], datetime)
```

### Using Key Prefixes

```python
from rick.resource.redis import RedisCache

# Create caches with different prefixes
dev_cache = RedisCache(host='localhost', prefix='dev:')
prod_cache = RedisCache(host='localhost', prefix='prod:')

# Same key, different namespaces
dev_cache.set('config', {'debug': True})
prod_cache.set('config', {'debug': False})

# Keys don't conflict
print(dev_cache.get('config'))  # {'debug': True}
print(prod_cache.get('config'))  # {'debug': False}
```

## Encrypted Caching

### Basic Encrypted Cache

```python
import os
from rick.resource.redis import CryptRedisCache

# Create encrypted cache (key must be 64 characters)
cache = CryptRedisCache(
    key=os.environ['CACHE_KEY'],  # 64 characters, generated once with secrets.token_hex(32)
    host='localhost',
    port=6379
)

# Store sensitive data (automatically encrypted)
cache.set('api_token', {'token': 'secret123', 'expires': '2025-12-31'})

# Retrieve (automatically decrypted)
token = cache.get('api_token')
print(token)  # {'token': 'secret123', 'expires': '2025-12-31'}

cache.close()
```

### Encrypted Session Storage

```python
from rick.resource.redis import CryptRedisCache
from datetime import datetime
import secrets

# Generate encryption key
ENCRYPTION_KEY = secrets.token_hex(32)

# Create encrypted cache for sessions
session_cache = CryptRedisCache(
    key=ENCRYPTION_KEY,
    host='localhost',
    prefix='session:',
    bind_context=True  # reject swapped or expired sessions
)

# Store session data securely
session_id = secrets.token_urlsafe(32)
session_data = {
    'user_id': 123,
    'username': 'jdoe',
    'roles': ['user', 'admin'],
    'created_at': datetime.now(),
    'csrf_token': secrets.token_hex(32)
}

# Store with 1-hour expiration
session_cache.set(session_id, session_data, ttl=3600)

# Retrieve session
session = session_cache.get(session_id)

# Data is decrypted automatically
print(session['username'])  # 'jdoe'
```

### Encrypted API Key Storage

```python
import os
from rick.resource.redis import CryptRedisCache

# Cache for encrypted API keys
api_cache = CryptRedisCache(
    key=os.environ['CACHE_KEY'],  # 64 characters, generated once with secrets.token_hex(32)
    host='localhost',
    db=1,
    prefix='api:keys:',
    bind_context=True
)

# Store API key securely
api_cache.set('service:github', {
    'api_key': 'ghp_xxxxxxxxxxxx',
    'api_secret': 'secret_value',
    'rate_limit': 5000
})

# Retrieve when needed
github_creds = api_cache.get('service:github')
```

## Custom Serialization

### Using MessagePack

```python
from rick.resource.redis import RedisCache
from rick.serializer.msgpack import msgpack
from datetime import datetime
from decimal import Decimal

# Create cache with MessagePack serialization
cache = RedisCache(
    host='localhost',
    serializer=msgpack.packb,
    deserializer=msgpack.unpackb
)

# MessagePack efficiently handles complex types
data = {
    'timestamp': datetime.now(),
    'amount': Decimal('999.99'),
    'status': 'active'
}

cache.set('transaction:001', data)
retrieved = cache.get('transaction:001')

# Types are preserved
assert isinstance(retrieved['timestamp'], datetime)
assert isinstance(retrieved['amount'], Decimal)
```

### Using JSON

```python
from rick.resource.redis import RedisCache
from rick.serializer.json import ExtendedJsonEncoder
import json
from datetime import datetime


# JSON serializer for interoperability
def json_serializer(obj):
    return json.dumps(obj, cls=ExtendedJsonEncoder).encode('utf-8')


def json_deserializer(data):
    # Note: JSON deserialization doesn't restore types
    return json.loads(data.decode('utf-8'))


cache = RedisCache(
    host='localhost',
    serializer=json_serializer,
    deserializer=json_deserializer
)

# Store data (types will be converted to JSON-compatible formats)
cache.set('data', {
    'timestamp': datetime.now(),  # Becomes ISO string
    'count': 42
})

retrieved = cache.get('data')
# Note: timestamp is now a string, not datetime
```

### Custom Serializer

```python
from rick.resource.redis import RedisCache
import json


class CustomSerializer:
    @staticmethod
    def serialize(obj):
        # Add metadata
        wrapped = {
            '_type': type(obj).__name__,
            '_data': obj
        }
        return json.dumps(wrapped).encode('utf-8')

    @staticmethod
    def deserialize(data):
        wrapped = json.loads(data.decode('utf-8'))
        return wrapped['_data']


cache = RedisCache(
    host='localhost',
    serializer=CustomSerializer.serialize,
    deserializer=CustomSerializer.deserialize
)

cache.set('custom', {'value': 42})
```

## Wrapping Existing Redis Client

### Basic Wrapping

```python
import redis
from rick.resource.redis import RedisCache

# Create your own Redis client with custom configuration
my_redis = redis.Redis(
    host='localhost',
    port=6379,
    db=0,
    max_connections=50,
    socket_keepalive=True
)

# Wrap with RedisCache interface
cache = RedisCache(backend=my_redis)

# Use cache interface
cache.set('key', 'value')

# Still have access to raw client
cache.client().info()
```

The client stays open when the cache is discarded, so it can be shared. Calling `cache.close()` closes it for every
user of the client.

### With Connection Pool

```python
import redis
from rick.resource.redis import RedisCache

# Create custom connection pool
pool = redis.ConnectionPool(
    host='localhost',
    port=6379,
    max_connections=100,
    socket_keepalive=True,
    socket_connect_timeout=5
)

# Create Redis client with pool
redis_client = redis.Redis(connection_pool=pool)

# Wrap with cache interface
cache = RedisCache(backend=redis_client)
```

### Sentinel Configuration

```python
import redis
from redis.sentinel import Sentinel
from rick.resource.redis import RedisCache

# Setup Redis Sentinel
sentinel = Sentinel([
    ('sentinel1', 26379),
    ('sentinel2', 26379),
    ('sentinel3', 26379)
], socket_timeout=0.5)

# Get master client
master = sentinel.master_for('mymaster', socket_timeout=0.5)

# Wrap with RedisCache
cache = RedisCache(backend=master)
```

## Advanced Usage

### Pipeline Operations

```python
from rick.resource.redis import RedisCache

cache = RedisCache(host='localhost')

# Use pipeline for bulk operations
client = cache.client()
pipe = client.pipeline()

# Queue multiple operations
for i in range(100):
    pipe.set(f'key:{i}', f'value:{i}')

# Execute all at once
pipe.execute()
```

### Pub/Sub with Cache

```python
from rick.resource.redis import RedisCache

cache = RedisCache(host='localhost')
pubsub = cache.client().pubsub()

# Subscribe to channel
pubsub.subscribe('notifications')

# Publish message
cache.client().publish('notifications', 'New update available')

# Listen for messages
for message in pubsub.listen():
    if message['type'] == 'message':
        print(f"Received: {message['data']}")
```

### Cache Statistics

```python
from rick.resource.redis import RedisCache

cache = RedisCache(host='localhost', prefix='myapp:')

# Get Redis info
info = cache.client().info()
print(f"Used memory: {info['used_memory_human']}")
print(f"Connected clients: {info['connected_clients']}")

# Get key count for namespace
keys = cache.client().keys('myapp:*')
print(f"Keys in namespace: {len(keys)}")
```

### Cache-Aside Pattern

```python
from rick.resource.redis import RedisCache

cache = RedisCache(host='localhost')


def get_user(user_id):
    """Cache-aside pattern implementation"""
    cache_key = f'user:{user_id}'

    # Try cache first
    user = cache.get(cache_key)

    if user is None:
        # Cache miss - load from database
        user = database.load_user(user_id)

        if user is not None:
            # Store in cache for 1 hour
            cache.set(cache_key, user, ttl=3600)

    return user


def update_user(user_id, user_data):
    """Update user and invalidate cache"""
    # Update database
    database.update_user(user_id, user_data)

    # Invalidate cache
    cache.remove(f'user:{user_id}')
```

### Write-Through Cache

```python
from rick.resource.redis import RedisCache

cache = RedisCache(host='localhost')


def save_user(user):
    """Write-through cache pattern"""
    # Write to database
    database.save_user(user)

    # Write to cache
    cache.set(f"user:{user['id']}", user, ttl=3600)


def get_user(user_id):
    """Always try cache first"""
    return cache.get(f'user:{user_id}')
```

### Rate Limiting

```python
from rick.resource.redis import RedisCache
from time import time

cache = RedisCache(host='localhost')


def rate_limit(user_id, max_requests=100, window=60):
    """Simple rate limiting with Redis"""
    key = f'rate_limit:{user_id}:{int(time() // window)}'

    # Get current count
    current = cache.get(key)

    if current is None:
        # First request in window
        cache.set(key, 1, ttl=window)
        return True

    if current >= max_requests:
        # Rate limit exceeded
        return False

    # Increment counter
    cache.client().incr(key)
    return True


# Usage
if rate_limit('user:123', max_requests=10, window=60):
    process_request()
else:
    raise RateLimitExceeded()
```

## Error Handling

### Connection Errors

```python
from rick.resource.redis import RedisCache
import redis

cache = RedisCache(host='localhost', port=6379)

try:
    cache.set('key', 'value')
except redis.ConnectionError as e:
    print(f"Cannot connect to Redis: {e}")
    # Fallback to alternative storage or raise
except redis.TimeoutError as e:
    print(f"Redis operation timed out: {e}")
    # Retry or use fallback
```

### Serialization Errors

```python
from rick.resource.redis import RedisCache
import pickle

cache = RedisCache(host='localhost')


class UnserializableObject:
    def __init__(self):
        self.file_handle = open('/tmp/test', 'w')  # Cannot pickle file handles


try:
    cache.set('bad_data', UnserializableObject())
except (pickle.PicklingError, TypeError) as e:
    print(f"Cannot serialize object: {e}")
```

### Graceful Degradation

```python
from rick.resource.redis import RedisCache
from rick.resource import CacheNull
import redis


def create_cache():
    """Create cache with fallback"""
    try:
        cache = RedisCache(host='localhost', port=6379, socket_connect_timeout=2)
        # Test connection
        cache.client().ping()
        return cache
    except (redis.ConnectionError, redis.TimeoutError):
        # Fallback to null cache (no-op)
        print("Warning: Redis unavailable, using null cache")
        return CacheNull()


# Use cache (works even if Redis is down)
cache = create_cache()
cache.set('key', 'value')  # No-op if Redis unavailable
```

## Troubleshooting

### Connection Issues

```python
# Test Redis connection
import redis

try:
    client = redis.Redis(host='localhost', port=6379, socket_connect_timeout=5)
    client.ping()
    print("Connection successful")
except redis.ConnectionError:
    print("Cannot connect to Redis")
```

### Memory Issues

```python
# Check memory usage
cache = RedisCache(host='localhost')
info = cache.client().info('memory')
print(f"Used memory: {info['used_memory_human']}")
print(f"Peak memory: {info['used_memory_peak_human']}")

# Set maxmemory policy in redis.conf:
# maxmemory 256mb
# maxmemory-policy allkeys-lru
```

### Key Expiration Issues

```python
# Check TTL
cache = RedisCache(host='localhost')
ttl = cache.client().ttl('mykey')

if ttl == -1:
    print("Key exists but has no expiration")
elif ttl == -2:
    print("Key does not exist")
else:
    print(f"Key expires in {ttl} seconds")
```

## Security Considerations

### Pickle deserialization (CWE-502)

`RedisCache` defaults to `pickle.dumps`/`pickle.loads`. `get()` therefore calls
`pickle.loads()` on the raw bytes stored under the key, and **unpickling untrusted
data allows arbitrary code execution**. The risk is realised whenever an attacker can
influence what is stored in Redis, for example:

- a shared, multi-tenant, or internet-exposed Redis instance;
- an instance with no authentication / no network isolation;
- a separate vulnerability that lets an attacker write arbitrary keys;
- a compromised or rogue Redis server.

This is not specific to Rick — it is inherent to using `pickle` as a cache codec — but
it applies to `RedisCache` out of the box.

**Mitigations (in order of preference):**

1. **Use `CryptRedisCache` for any data crossing a trust boundary.** It encrypts and
   authenticates values with `Fernet256` before they reach Redis, so tampered or
   forged bytes are rejected before they are ever unpickled (provided the key stays
   secret). This is the recommended option for sensitive or shared deployments,
   with [`bind_context=True`](#binding-values-to-their-key-and-expiry-cwe-345).
2. **Supply a non-executing serializer** when you only store plain data:

    ```python
    import json
    from rick.resource.redis import RedisCache

    cache = RedisCache(
        host='localhost',
        serializer=lambda o: json.dumps(o).encode('utf-8'),
        deserializer=lambda b: json.loads(b.decode('utf-8')),
    )
    ```

    Note that JSON does not preserve Python types (datetimes become strings, etc.).
    Rick's [MessagePack serializer](../serializers/msgpack.md) preserves more types but
    has its **own** deserialization caveat — `unpackb` reconstructs arbitrary
    objects/dataclasses, so it is only safe here if your payloads stay limited to plain
    data types. Do not treat `msgpack.unpackb` as a safe replacement for `pickle` on
    untrusted Redis.
3. **Restrict and authenticate Redis.** Require a password, bind to a private
   interface / Unix socket, enable TLS (`ssl=True`), and never share the database with
   untrusted workloads.

### Binding values to their key and expiry (CWE-345)

By default, `CryptRedisCache` authenticates the value, but not the key it is stored under or its
TTL. An attacker who can write to Redis cannot read or forge values, but can reuse genuine ones:

- **Swap:** copy the bytes of `session:<admin>` over `session:<attacker>`, and `get()` returns the
  admin's session for the attacker's key. This also works between prefixes that share an encryption
  key.
- **Replay:** save the bytes of an entry and write them back after it expired, was removed or was
  overwritten, and `get()` returns it again.

This does not matter when only trusted parties can write to Redis. Otherwise, enable
`bind_context`, especially for sessions, permissions or per-user data:

```python
from rick.resource.redis import CryptRedisCache

cache = CryptRedisCache(
    key=encryption_key,
    host='localhost',
    prefix='session:',
    bind_context=True
)
```

The full key (prefix included) and the expiry are then stored inside the encrypted value, and `get()`
returns `None` for an entry that was moved to another key or has expired.

Before enabling it:

- Entries written without `bind_context` are treated as misses, so an existing cache starts cold.
- Every process that shares the entries must use the same setting. Without `bind_context`, reading an
  entry written with it raises an exception; use a new prefix if both have to run side by side.
- The expiry is checked against the local clock, so keep the clocks of all servers in sync.
- The expiry is fixed by `set()`. Changing the TTL through `client()` can shorten the life of an entry
  but not extend it.
- `has()` only checks that the key exists, so it can return `True` for an entry that `get()` rejects.

**Remaining limits:**

- An entry that was removed or overwritten can still be restored until its original expiry, or forever
  if it had no TTL. Always set a TTL, and keep revocations, such as logouts, outside Redis if that
  matters.
- The Redis database and server are not part of the check. Use a different encryption key or prefix for
  each database and environment, otherwise an entry can be copied to the same key in another one.

### Encryption key handling (`CryptRedisCache`)

The encryption key is used as raw `Fernet256` key material, so its strength is exactly
the entropy of the 64 bytes you provide. Generate it from a CSPRNG (e.g.
`secrets.token_hex(32)` → 64 hex characters) and never use a guessable passphrase or a
key shared across environments. Treat the key as a secret: store it outside source
control and rotate it if exposed.

## Related Topics

- [Serializers](../serializers/index.md) - Efficient data serialization options
- [Crypto](../crypto/index.md) - Encryption utilities used by CryptRedisCache
- [Configuration](config.md) - Loading Redis configuration from files
