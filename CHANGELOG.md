# Changelog

All notable changes to pyS7 will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).


## [Unreleased] (3.2.0)

### Added
- Support Siemens `TIME_OF_DAY` as `DataType.TOD` with `datetime.time` values
  and millisecond precision. Both clients accept DB addresses such as
  `DB1,TOD104` and `DB1,TIME_OF_DAY104`, plus arrays via `S7Tag`.
  The maintainer verified correct reads and writes on a physical S7-1200.

### Fixed
- Validate `TIME` and `TOD` before `write_detailed()` sends a chunked string
  in the same operation.

## [3.1.2] - 2026-10-22

### Fixed
- Decode and encode `STRING` and `CHAR` consistently as Latin-1, preserving
  extended characters such as `°`, `ü`, and `é` in normal, optimized, detailed,
  and chunked transfers for both synchronous and asynchronous clients.
  Resolves the decoding failure reported in
  [ha-s7plc#205](https://github.com/xtimmy86x/ha-s7plc/issues/205).
- Reject unrepresentable STRING/CHAR writes with `S7AddressError` instead of
  silently replacing characters in chunked STRING writes. Strict `write()`
  checks encoding for all values before sending any request.
- Return decoded CHAR arrays from detailed reads instead of an empty tuple.
- Avoid reacquiring the async I/O lock during chunked `read_detailed()` calls.

### Changed
- Non-optimized CHAR reads use Latin-1 instead of implicit UTF-8, matching the
  other single-byte text paths. ASCII values and WSTRING encoding are unchanged.

## [3.1.1] - 2026-08-23

### Fixed
- Fixed `WSTRING` chunk handling for data ending exactly at the PDU boundary.

## [3.1.0] - 2026-08-20

### Added
- Added Siemens `TIME` support as `DataType.TIME`, represented publicly by
  `datetime.timedelta` with exact, signed 32-bit millisecond semantics.
- Added DB-only string addresses such as `DB1,TIME100`, programmatic arrays,
  sync and async operations, optimized and non-optimized reads, detailed APIs,
  and batch compatibility.
- Hardware validated `TIME` reads and writes on a Siemens S7-1200, including
  negative values, both optimization modes, and adjacent-variable integrity.
  Native `TIME` reads use a DINT-compatible S7ANY representation for S7-1200
  compatibility while retaining `timedelta` semantics.


## [3.0.0] - 2026-08-18

### Added
- Added a practical pyS7 2.x to 3.0 migration guide, an evidence-based PLC and
  Python compatibility matrix, and 3.0 release notes.

### Changed
- Batch commits now return an ordered `list[WriteResult]` only when every write
  succeeds and raise `BatchWriteError` for any failed item, including with
  `rollback_on_error=False`. Optional rollback is best effort, not PLC-atomic,
  and a successful PLC response does not imply read-back verification.
- `S7ReadResponseError` and `S7WriteResponseError` now carry structured `tag`,
  raw `error_code`, and `operation` metadata while retaining their string form.
- Optimized BIT reads are now always byte-based: every `BIT` tag in an
  `optimize=True` read is transparently read as the containing `BYTE` and the
  requested bit is extracted client-side. This applies to isolated BITs as well
  as groups sharing the same byte, eliminating native BIT PDUs entirely in
  optimized mode.
- Extracted shared protocol helpers (PDU validation, TSAP utilities, response
  parsing) into a new internal module `pyS7/_protocol.py` to reduce duplication
  between `S7Client` and `AsyncS7Client`.
- Added `pyS7/results.py` as the single source of `ReadResult` and `WriteResult`
  dataclasses, shared by both sync and async clients.
- Raised minimum Python version requirement from 3.8 to 3.11. Classifiers and CI
  updated accordingly.
- Documented strict batch failure handling, BIT transport behavior, WSTRING
  UTF-16 capacity, structured errors, PLC prerequisites, and sync/async parity.

### Fixed
- Corrected WSTRING storage sizing for non-BMP Unicode by enforcing capacity in
  UTF-16 code units while retaining `4 + max_length * 2` bytes of storage.
- Preserved multi-item alignment when a WSTRING is followed by another value.
- Made large/chunked WSTRING reads and writes preserve surrogate pairs that
  cross chunk boundaries.


## [2.8.2]

### Fixed
- Encode STRING and WSTRING read requests with BYTE transport while preserving their
  full byte length, preventing PLC `OUT_OF_RANGE` errors when strings are located
  near the end of a data block.

## [2.8.1] - 2026-04-18

### Fixed
- Resolve an `asyncio.Lock` deadlock when `AsyncS7Client.write()` chunks large
  STRING or WSTRING values.

## [2.8.0] - 2026-04-10

### Changed
- Rewrite detailed-read response parsing and add an optimized mapper for grouped
  reads.
- Synchronize connection-state checks and socket I/O to eliminate TOCTOU races
  between public operations and disconnects.

### Fixed
- Validate `max_pdu` during `S7Client` initialization.
- Reject corrupted WSTRING headers whose current length exceeds the declared
  maximum length.

## [2.7.0] - 2026-03-26

### Added
- **AsyncS7Client** – Full asyncio-based S7 PLC client for non-blocking I/O
  - Drop-in async replacement for `S7Client` with identical API
  - Async context manager (`async with AsyncS7Client(...) as client`)
  - `await client.read()` / `await client.write()` – async tag read/write
  - `await client.read_detailed()` / `await client.write_detailed()` – async per-tag error handling
  - `await client.get_cpu_status()` / `await client.get_cpu_info()` – async CPU diagnostics
  - Internal `asyncio.Lock` serialises concurrent coroutines sharing a single client
  - Automatic large STRING/WSTRING chunking (same as sync client)
  - Full metrics integration (`enable_metrics` parameter)
  - Connection state management with `ConnectionState` enum
- **AsyncBatchWriteTransaction** – Async batch write with automatic rollback
  - `async with client.batch_write() as batch` context manager
  - `batch.add(tag, value)` with method chaining
  - `await batch.commit()` / `await batch.rollback()`
  - Automatic rollback on error (configurable)
- New example: `examples/async_client_demo.py`
- Test suite for async client: 331 lines covering all async operations

### Changed
- `__init__.py` now exports `AsyncS7Client` and `AsyncBatchWriteTransaction`

### Migration Guide

**Using AsyncS7Client:**
```python
import asyncio
from pyS7 import AsyncS7Client

async def main():
    async with AsyncS7Client('192.168.0.1', 0, 1) as client:
        values = await client.read(['DB1,I0', 'DB1,R4'])
        print(values)

asyncio.run(main())
```

**No Breaking Changes** – Existing synchronous code continues to work without modification.

## [2.6.0] - 2026-03-03

### Added
- **Metrics and Telemetry System** – Built-in performance monitoring and diagnostics
  - `ClientMetrics` class with 15 computed properties
  - Connection metrics: uptime, connection/disconnection counts
  - Operation metrics: read/write counts, success/failure tracking
  - Performance metrics: average durations, operations per minute, throughput
  - Data transfer metrics: bytes read/written, average sizes
  - Quality metrics: error rate, success rate
  - Thread-safe implementation with `threading.Lock`
  - Property-based API for easy access
  - Export to dictionary for logging and monitoring systems
  - Zero external dependencies
  - Enabled by default via `enable_metrics` parameter
  - Minimal performance overhead (< 0.1%)
- Data type support for SINT and USINT:
  - `SINT`: Signed 8-bit integer (-128 to 127)
  - `USINT`: Unsigned 8-bit integer (0 to 255)
  - Address format: `DB1,SINT20` or `DB1,USINT21`
  - Alias support: `SI` for SINT, `USI` for USINT
- Comprehensive documentation:
  - `METRICS.md`: Complete metrics guide with integration examples
  - Updated `API_REFERENCE.md` with ClientMetrics documentation
  - Updated `README.md` with metrics quick start
- New example files:
  - `examples/metrics_demo.py`: 7 comprehensive usage examples
  - `examples/homeassistant_metrics_integration.py`: Home Assistant integration patterns
- Test coverage:
  - 26 new metrics tests (100% coverage on metrics module)
  - All 281 tests passing
  - Overall coverage maintained at 85%

### Changed
- `S7Client.__init__()` now accepts `enable_metrics: bool = True` parameter
- `S7Client` now has `metrics: Optional[ClientMetrics]` attribute
- Automatic metrics tracking in `connect()`, `disconnect()`, `read()`, `write()`
- Updated documentation for SINT/USINT in README, API_REFERENCE, and examples

### Integration Support
- **Home Assistant**: Direct property access for sensor creation
- **Prometheus**: Gauge/Counter mapping examples
- **Grafana**: Time-series export patterns
- **General logging**: JSON export via `as_dict()`

### Use Cases
- Real-time performance monitoring
- Health checks and alerting
- Diagnostics and troubleshooting
- Production system observability
- Home automation integration
- Performance benchmarking

### Migration Guide

**Enable/Disable Metrics:**
```python
# Metrics enabled by default (recommended)
client = S7Client("192.168.1.10", 0, 1)
print(client.metrics.success_rate)

# Disable for absolute maximum performance
client = S7Client("192.168.1.10", 0, 1, enable_metrics=False)
# client.metrics will be None
```

**Access Metrics:**
```python
# Property access
uptime = client.metrics.connection_uptime
success_rate = client.metrics.success_rate

# Export to dict
metrics_dict = client.metrics.as_dict()

# Reset metrics
client.metrics.reset()
```

**No Breaking Changes** – Existing code continues to work without modification.

## [2.5.0] - 2026-01-23

### Added
- Comprehensive edge case test suite (33 new tests covering boundary conditions)
- Performance benchmark suite with cProfile integration
- Extensive documentation:
  - `PERFORMANCE_ANALYSIS.md`: Detailed profiling and bottleneck analysis
  - `OPTIMIZATION_RESULTS.md`: Before/after optimization comparison
  - `BEST_PRACTICES.md`: Development guidelines
  - `TROUBLESHOOTING_BIT_READ.md`: BIT read workarounds
  - `CPU_STATUS_READING.md`: CPU status documentation

### Changed
- **BREAKING**: Removed all `logger.info()` calls, replaced with `logger.debug()` for cleaner production logs
- Optimized import structure: moved 5 local imports to module level
- Replaced 9 assert statements with explicit validation and proper error messages
- Improved type hints: eliminated all `# type: ignore` comments
- Enhanced error handling with specific exception types:
  - `S7TimeoutError`: For connection/read/write timeouts
  - `S7ProtocolError`: For protocol-level errors
  - `S7PDUError`: For PDU size violations

### Performance
- **+90% average performance improvement** across critical operations
- Tag size calculation: **+155% faster** (0.022s → 0.009s)
- Multiple requests preparation: **+100% faster** (0.103s → 0.051s)
- Single request preparation: **+128% faster** (0.003s → 0.001s)
- Write requests preparation: **+55% faster** (0.037s → 0.024s)
- Function calls reduced by 33-62% in hot paths

### Performance Optimizations
- Pre-computed size lookup table (`_SIZE_CALCULATOR`) eliminates if/elif chain
- Cached `tag.size()` results for immutable tags
- Reduced duplicate `size()` calls in request preparation (from 100k to 50k for 50 tags)
- Removed enum hashing overhead (60% fewer function calls in size calculation)

### Improved
- Extracted 24 magic numbers into named constants in `constants.py`
- Reduced code duplication:
  - 3 new packing helper functions (`_pack_int16`, `_pack_uint16`, `_pack_int32`)
  - Eliminated ~70 lines of duplicate code
- Split large functions into smaller, focused helpers:
  - 6 new helper functions in `client.py`
  - Simplified ~200 lines of complex logic
- Added comprehensive docstrings to all helper functions
- Enhanced logging with structured context (tag details, operation context)
- Test coverage increased from 85% to 86%

### Fixed
- Improved validation error messages with clear context
- Better error handling for edge cases
- More robust boundary condition handling

### Technical Debt Reduction
- Improved code organization and readability
- Better separation of concerns
- Enhanced maintainability through helper functions
- Reduced cyclomatic complexity in large functions

### Developer Experience
- All 187 tests passing (154 existing + 33 new edge cases)
- Mypy strict mode compliance maintained
- Zero breaking changes to public API
- Backward compatible with existing code

## [2.4.0] - Previous Release

### Features
- (Previous features documented here)

---

## Migration Guide 2.4.0 → 2.5.0

### Logging Changes

If you were relying on INFO-level logs, you'll need to adjust your logging configuration:

**Before:**
```python
logging.basicConfig(level=logging.INFO)
# Would see connection and operation logs
```

**After:**
```python
logging.basicConfig(level=logging.DEBUG)
# Now use DEBUG level for operational logs
```

**Rationale:** Production applications typically want minimal logging. Use DEBUG for development/troubleshooting.

### No Other Breaking Changes

All other changes are internal optimizations and improvements. Your existing code will work without modifications.

### Performance Benefits

Your application will automatically benefit from:
- 2x faster request preparation for multi-tag operations
- 50% reduction in latency for prepare_requests operations
- Reduced CPU usage due to optimized hot paths

No code changes needed to gain these benefits!

---

## Contributing

See development documentation in `docs/` for best practices and guidelines.
