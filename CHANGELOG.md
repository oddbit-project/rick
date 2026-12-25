# Changelog

All notable changes to the [Rick](https://github.com/oddbit-project/rick) project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Changed
- EnvironmentConfig: a boolean environment variable with an unrecognised or empty value now raises `ValueError` instead of being read as `False`, which could silently turn off a setting that defaults to `True`. `yes`, `y` and `on` now mean `True`. Accepted values, in any case: `1/true/t/yes/y/on` and `0/false/f/no/n/off`. **Before upgrading, check your boolean variables:** an application with any other value, or with an empty one such as `DEBUG=`, no longer starts. Values such as `yes`, `y`, `on`, `tRUE` or ` true ` were read as `False` and now turn the setting on. Unset the variable to use the default (#40)
- EnvironmentConfig: errors when converting a value to `int`, `bool` or `dict` now name the environment variable (#40)

### Fixed
- RedisCache, CryptRedisCache: discarding a cache made with `backend=` no longer closes the Redis client that was passed in. Other users of that client could get errors such as `'NoneType' object has no attribute 'readline'`, or have a command executed twice. An explicit `close()` still closes the client (#42)

## [0.8.7] - 2026-12-23

### Fixed
- RequestRecord: after a successful `is_valid()`, nested `record` and `recordset` values are now the filtered output of the nested class. Previously the parent's `get()`, `get_data()`, `bind()` and `bindx()` returned the raw input, so nested filters were lost and undeclared client-supplied keys passed through (CWE-915). Undeclared nested keys are now dropped, and declared nested fields that were not sent appear as `None`: declare any nested key your code reads. Changes that a `validator_<field>` method makes to the raw nested `data` no longer reach the parent: use `self.set()` in the nested field's own validator method (#22)
- RequestRecord: `is_valid()` now returns `False` with a validation error when a nested record, recordset or recordset item has the wrong type, instead of raising `AttributeError` or `TypeError`. An explicit `None` for an optional record or recordset is treated as absent (#28)
- Validator `alpha`, `alphanum`, `slug`, `md5`, `sha1`, `sha256`, `sha512`, `uuid` and `mac`: a valid value followed by a newline is now rejected. The patterns ended in `$`, which also matches just before a final newline (#24)

### Security
- Release workflows: actions are pinned to commit SHAs and kept up to date by Dependabot; Syft and Grype are installed at fixed versions and checked against committed checksums instead of piping install scripts from `main`; scanning, the Dependency-Track upload, and signing run in separate jobs with only the permissions and secrets each needs. `publish.yml` no longer passes a PyPI password, as releases use Trusted Publishing (#25, #26, #27)
- Release SBOMs now ship with their signing certificates (`.pem`), so the signatures can be verified; `sbom/README.md` describes how. `cyclonedx-bom` is installed at a fixed version
- CryptRedisCache: new `bind_context=True` option that stores the key and expiry inside the encrypted value, so a party able to write to Redis can no longer move a genuine value to another key or restore an expired one (CWE-345). It is off by default and nothing changes unless you enable it; when you do, existing entries are treated as misses. The docs describe the default's limits and what the option does not cover (#23)

### Changed
- Dependencies updated: `cryptography>=51.0.1`, `bcrypt>=5.1.0`, `redis>=8.1.0`, `msgpack>=1.2.4`, `setuptools>=84.2.1`, `wheel==0.48.0`. `Deprecated` is no longer pinned to 1.3.1 and accepts up to 3.x, which needs Python 3.12 or later
- Documentation: corrected examples that failed when run (configuration values are read with `config['name']`, `InvalidToken` is imported from `rick.crypto.fernet256`, `CryptRedisCache` keys have exactly 64 characters), and the statements that `BcryptHasher.is_valid()` never raises and that msgpack restores `memoryview` objects

## [0.8.6] - 2026-08-04

### Fixed
- Validator `id` and `idlist`: both rules guarded their `int()` conversion with `str.isnumeric()`, which is true for the whole Unicode numeric family while `int()` accepts only decimal digits. Vulgar fractions and superscripts (`'½'`, `'⅓'`, `'²'`, `'Ⅷ'`) passed the guard and made `int()` raise `ValueError` from inside `Validator.is_valid()`, where a caller has no opportunity to turn it into a validation failure — in a request pipeline that surfaces as an unhandled error rather than a rejected field. Non-ASCII decimal digits (`'٣'`, `'๓'`) did not raise, but were silently accepted as ids. Both rules now accept ASCII digits only, which is the intended set for a database key

## [0.8.5] - 2026-06-30

### Fixed
- MapLoader: `get()` no longer double-constructs an object when the same name is resolved concurrently from multiple threads during a cold start; the loaded-cache check, build, and store now run together under a reentrant lock with a double-checked `_loaded` cache, so each name is built exactly once (previously `build()` ran outside the lock, allowing duplicate instances). The unsynchronized `functools.lru_cache` on `get()` was removed in favour of the existing `_loaded` memoization, mirroring the 0.8.4 `Di` fix

## [0.8.4] - 2026-06-30

### Fixed
- EventManager: the `dispatch()` re-entrancy stack is now thread-local, eliminating false-positive "circular event dependency" errors when the same event is dispatched concurrently from multiple threads (real same-thread cycle detection is preserved)
- EventManager: `dispatch()` now snapshots the run queue under `_handler_lock` and releases it before invoking handlers, so handler execution is no longer globally serialized across threads
- MapLoader: the `get()` circular-dependency stack is now thread-local, eliminating false-positive "circular dependency" errors when the same name is resolved concurrently from multiple threads
- Di: `get()`/`add()` are now guarded by a reentrant lock and memoize the resolved object in the registry, replacing the unsynchronized `functools.lru_cache`; concurrent resolution of a factory dependency now builds exactly once instead of handing out duplicate instances

### Changed
- CI/tooling: tox now provisions interpreters through `tox-uv` (uv-backed), enabling the full py3.10-3.14 test matrix on hosts without every interpreter pre-installed; pinned `tox-uv>=1.13` in the dev dependencies

## [0.8.3] - 2026-06-01

### Security
- msgpack `unpackb()`/`unpack()`: documented that reconstructing dataclass/object extension types imports arbitrary modules and instantiates arbitrary classes from the payload, making deserialization unsafe on untrusted input (CWE-502); added warnings to the module/function docstrings and serializer documentation
- RedisCache: documented that the default `pickle` serializer runs `pickle.loads()` on stored values, allowing arbitrary code execution if the Redis keyspace is writable by untrusted parties (CWE-502); recommend `CryptRedisCache` or a non-executing serializer for untrusted backends

### Fixed
- msgpack: the deserialization depth limit is now enforced for nested dataclass/object extension types (previously bypassed by the nested decode path) and is thread-safe (per-thread depth instead of a shared global); `unpack()` (stream) is now also depth-limited
- BcryptHasher: `hash()` now raises `ValueError` for passwords longer than 72 bytes instead of relying on bcrypt's version-dependent truncation (bcrypt < 5) or error (bcrypt >= 5); `is_valid()` returns `False` for such passwords, giving consistent behaviour across bcrypt versions

### Changed
- Dependencies updated to latest: `cryptography>=48.0.0` (fixes CVE-2026-39892 and CVE-2026-34073), `bcrypt>=5.0.0`, `redis>=8.0.0`, `setuptools>=82.0.1`, `wheel==0.47.0`; aligned `deprecated` to `~=1.3.1` and added `msgpack` to the Pipfile `[packages]`
- CI: adopted a unified `ci.yml` workflow (test matrix py3.10-3.14, Redis integration, lint, build, pip-audit + bandit, success gate) replacing `run-tests.yml`; SBOM workflow now runs on release with Dependency-Track upload, grype scanning, and cosign signing; bumped workflow actions to `checkout@v6`/`setup-python@v6`. Annotated the reviewed bcrypt SHA-1 helper and `CryptRedisCache` pickle call with `# nosec` for the bandit gate

## [0.8.2]

### Fixed
- RequestRecord: field value assignment now occurs before custom validator execution, ensuring validators have access to the field value
- RequestRecord: record-level errors now take precedence over validator errors when merging
- CryptRedisCache: key validation now checks byte length instead of string length for correct multi-byte handling
- EventManager: dispatch() now uses try/finally to prevent stack leak on handler exceptions
- EventManager: wakeup() now uses deepcopy to prevent unintended state mutation
- Di: cache_clear() is now performed inside a lock to prevent race conditions with concurrent access
- MapLoader: cache_clear() moved inside lock block; get() now uses try/finally to prevent stack leak on import errors
- BcryptHasher: removed unnecessary SHA-256 pre-hashing; passwords are now hashed directly with bcrypt
- sha1_hash(): now emits DeprecationWarning; SHA-1 is cryptographically broken
- hash_buffer(): restricted to approved algorithms (sha256, sha384, sha512, blake2b, blake2s); raises ValueError for unapproved algorithms
- MultiPartReader: added bounds clamping to prevent reading past stream end
- Between validator: now properly calls parse_options() for default handling
- ListLen validator: added null check for missing options
- Decimal validator: now rejects Infinity and NaN values
- Email validator: added RFC 5321 length limits (64-char user, 255-char domain) and empty user check
- IntRule validator: now rejects Python booleans
- FQDN validator: removed localhost from whitelist
- is_object(): replaced fragile type detection with explicit isinstance checks
- msgpack unpackb(): added depth-limited deserialization (max depth 32) to prevent stack overflow from crafted payloads
- iso8601_now(): now uses explicit datetime.timezone.utc instead of deprecated utcnow()
- Form Control/FieldSet: fixed shared mutable default attributes and NameError in duplicate field check

## [0.8.1]

### Added
- Event manager documentation and examples (basic events, class handlers, priority handlers, state serialization)
- Test coverage for crypto, event, and file documentation modules

### Fixed
- Misc bugfixes across multiple modules (container, DI, maploader, event manager, filter, request record, environment config, file config, redis, multipart reader, cast utilities, validator)
- Documentation link fixes
- Test badge fix

## [0.8.0] - 2025-11-06

### Added
- MessagePack serializer with bidirectional encoding/decoding
- RedisCache improvements: custom serializer/deserializer support, key prefix support, `get()` hit ratio statistics
- Fernet256 additional tests
- Experimental SBOM (Software Bill of Materials) support
- Crypto examples and documentation
- Validator examples
- Form documentation updates

### Changed
- Dropped Python 3.8 support; added Python 3.13 and 3.14 support
- Migrated repository from git.oddbit.org to GitHub
- Documentation switched to dark theme
- Updated setup/tox configuration

### Fixed
- RedisCache prefix bugfix
- Security: updated requirements.txt to reduce vulnerabilities

## [0.7.1] - 2025-07-30

### Added
- Optional `backend` parameter in `RedisCache` constructor to wrap existing Redis client instances
- Unit test and documentation updates

## [0.7.0] - 2024-08-13

### Fixed
- Bugfix release
- GitHub Actions updates
- Pinned `requests` to avoid compatibility issues with tox-docker
- tox-docker Redis adjustments

## [0.6.9] - 2024-08-13

### Added
- `int` and `idlist` validators with unit tests
- `seek()` support for `MultiPartReader`

### Changed
- Redis dependency update; tox-docker updates

### Fixed
- README.md formatting fix

## [0.6.7] - 2024-01-08

### Changed
- **BREAKING**: `RedisCache.has()` now returns `bool` instead of integer

### Added
- Redis unit tests

## [0.6.6] - 2023-12-20

### Added
- Support for `bytes` and `memoryview` types in `ExtendedJsonEncoder`

### Fixed
- Test fix

## [0.6.5] - 2023-12-14

### Fixed
- `MapLoader.register()` bugfix

## [0.6.4] - 2023-12-14

### Added
- `MapLoader.register()` method

## [0.6.3] - 2023-11-15

### Added
- BytesIO BLAKE2 hash helper
- Package include improvements

### Fixed
- Boolean values were not parsed correctly from environment variables in `EnvironmentConfig`
- Updated GitHub Action

## [0.6.2] - 2023-10-03

### Added
- `CamelCaseJsonSerializer` for automatic camelCase JSON encoding

## [0.6.1] - 2023-05-31

Version bump release.

## [0.6.0] - 2023-05-31

### Added
- GitHub Actions CI setup
- `FileReader` implementation with custom attribute support
- `bytesioslice` utility (renamed from `byteslice`)
- Optional exception raising in `load_class()`
- `ClassRegistry` implementation
- `MultiPartReader` for multipart/form-data stream processing
- `list_duplicates()` utility function
- MapLoader cached item cleaning

### Changed
- **BREAKING**: Removed `optional()` function
- `EventManager`: non-existing events are now silently ignored; `dispatch()` returns `bool` indicating if dispatch occurred
- Dependency version updates
- Code formatting improvements
- Documentation URL updates

### Fixed
- `FileReader`: removal of problematic attributes
- Unit test fixes

## [0.4.6] - 2022-11-25

### Added
- `ClassRegistry` implementation

## [0.4.5] - 2022-11-17

### Added
- `RequestRecord` for form-like request validation
- `ConsoleWriter` and `AnsiColor` for terminal output
- `EnvironmentConfig` with docker-style secrets file support
- `Container`-based environment configuration
- DateTime helper utilities
- JSON serializer (`ExtendedJsonEncoder`)
- Form filters and custom validation
- Form builder with controls, fieldsets, and readonly support
- `Runnable` mixin
- String-case utility functions

### Changed
- **BREAKING**: `RequestRecord.get_object()` renamed to `RequestRecord.bind()`; `bind()` only binds non-None attribute values
- **BREAKING**: `field.messages` renamed to `field.error_message`; custom error message is now a string per field instead of a dict
- **BREAKING**: `form.fieldrecord` renamed to `form.requestrecord`
- Removed Injectable/DI from Event Manager

### Fixed
- JSON exception trapping for reliability
- Redis serializer fix
- Various unit test fixes

## [0.4.0] - Initial releases

### Added
- Core dependency injection container (`Di`) with singleton and factory patterns
- Base containers (`Container`, `MutableContainer`, `ShallowContainer`)
- `Registry` class for dynamic class registration
- `MapLoader` for configuration loading
- Redis cache support (`RedisCache`)
- Fernet256 encryption
- BCrypt password hashing (`BcryptHasher`)
- Buffer hashing (SHA1, SHA256, SHA512, BLAKE2)
- Event manager with priority-based dispatch
- Translation mixin
- Injectable mixin
- Validator framework with string, numeric, network, hash, and misc validators

[Unreleased]: https://github.com/oddbit-project/rick/compare/v0.8.7...HEAD
[0.8.7]: https://github.com/oddbit-project/rick/compare/v0.8.6...v0.8.7
[0.8.6]: https://github.com/oddbit-project/rick/compare/v0.8.5...v0.8.6
[0.8.5]: https://github.com/oddbit-project/rick/compare/v0.8.4...v0.8.5
[0.8.4]: https://github.com/oddbit-project/rick/compare/v0.8.3...v0.8.4
[0.8.3]: https://github.com/oddbit-project/rick/compare/v0.8.2...v0.8.3
[0.8.2]: https://github.com/oddbit-project/rick/compare/v0.8.1...v0.8.2
[0.8.1]: https://github.com/oddbit-project/rick/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/oddbit-project/rick/compare/0.7.1...v0.8.0
[0.7.1]: https://github.com/oddbit-project/rick/compare/0.7.0...0.7.1
[0.7.0]: https://github.com/oddbit-project/rick/compare/0.6.9...0.7.0
[0.6.9]: https://github.com/oddbit-project/rick/compare/0.6.7...0.6.9
[0.6.7]: https://github.com/oddbit-project/rick/compare/0.6.6...0.6.7
[0.6.6]: https://github.com/oddbit-project/rick/compare/0.6.5...0.6.6
[0.6.5]: https://github.com/oddbit-project/rick/compare/0.6.4...0.6.5
[0.6.4]: https://github.com/oddbit-project/rick/compare/0.6.3...0.6.4
[0.6.3]: https://github.com/oddbit-project/rick/compare/0.6.2...0.6.3
[0.6.2]: https://github.com/oddbit-project/rick/compare/0.6.1...0.6.2
[0.6.1]: https://github.com/oddbit-project/rick/compare/0.6.0...0.6.1
[0.6.0]: https://github.com/oddbit-project/rick/compare/0.4.6...0.6.0
[0.4.6]: https://github.com/oddbit-project/rick/compare/0.4.5...0.4.6
[0.4.5]: https://github.com/oddbit-project/rick/releases/tag/0.4.5
