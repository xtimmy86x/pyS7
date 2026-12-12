"""Internal conversion helpers for Siemens TIME durations and TOD clock values."""

import struct
from datetime import time, timedelta

from .errors import S7ProtocolError


def timedelta_to_milliseconds(value: object) -> int:
    """Convert an exactly millisecond-aligned timedelta to signed int32."""
    if not isinstance(value, timedelta):
        raise TypeError(f"TIME data must be timedelta, got {type(value).__name__}")
    total_microseconds = (
        value.days * 86_400 + value.seconds
    ) * 1_000_000 + value.microseconds
    if total_microseconds % 1_000:
        raise ValueError("TIME data must have exact millisecond precision")
    milliseconds = total_microseconds // 1_000
    if not -(2**31) <= milliseconds <= 2**31 - 1:
        raise ValueError("TIME data is outside the signed 32-bit millisecond range")
    return milliseconds


def tod_to_milliseconds(value: object) -> int:
    """Encode a time of day without rounding or timezone conversion."""
    if not isinstance(value, time):
        raise TypeError(f"TOD data must be datetime.time, got {type(value).__name__}")
    if value.tzinfo is not None:
        raise ValueError("TOD data must have no timezone")
    if value.microsecond % 1_000:
        raise ValueError("TOD data must have exact millisecond precision")
    seconds = (value.hour * 60 + value.minute) * 60 + value.second
    return seconds * 1_000 + value.microsecond // 1_000


def _milliseconds_to_tod(value: int) -> time:
    if not 0 <= value < 86_400_000:
        raise S7ProtocolError(f"Invalid TOD value: {value} ms since midnight")
    seconds, milliseconds = divmod(value, 1_000)
    minutes, second = divmod(seconds, 60)
    hour, minute = divmod(minutes, 60)
    return time(hour, minute, second, milliseconds * 1_000)


def decode_tod(
    data: bytes | memoryview, offset: int, length: int
) -> time | tuple[time, ...]:
    """Decode a scalar or array of big-endian unsigned TOD values."""
    values = struct.unpack_from(f">{length}I", data, offset)
    if length == 1:
        return _milliseconds_to_tod(values[0])
    return tuple(_milliseconds_to_tod(value) for value in values)
