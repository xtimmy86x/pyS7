# pyS7 3.2.0 release notes

## Siemens TIME_OF_DAY

Use `DataType.TOD` to read or edit a time of day stored in a PLC data block.
The addresses `DB1,TOD104` and `DB1,TIME_OF_DAY104` refer to the same field.
Writing the field leaves the CPU system clock unchanged.

```python
from datetime import time

start = client.read(["DB1,TOD104"])[0]
client.write(["DB1,TOD104"], [time(6, 30)])
```

Both clients use `datetime.time` for `TOD`. Pass a time without a timezone,
with exact millisecond precision. The range is 00:00:00.000 through
23:59:59.999. Existing `TIME` durations continue to use `datetime.timedelta`.

When a `TIME` or `TOD` value is invalid, `write_detailed()` now rejects the
operation before sending any chunked string writes in that call.

## Validation

The maintainer confirmed correct `TOD` reads and writes on a physical
Siemens S7-1200. See the [compatibility matrix](COMPATIBILITY.md#time_of_day-hardware-evidence)
for the scope of hardware and automated testing, and the
[API reference](API_REFERENCE.md#time_of_day-tod) for array examples.
