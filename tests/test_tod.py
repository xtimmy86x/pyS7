"""Siemens TIME_OF_DAY (TOD) addressing, wire format and client behavior."""

import struct
from datetime import time, timedelta, timezone

import pytest

from pyS7 import (
    DataType,
    MemoryArea,
    S7AddressError,
    S7ProtocolError,
    S7Tag,
    map_address_to_tag,
)
from pyS7.constants import READ_RES_OVERHEAD
from pyS7.requests import ReadRequest, WriteRequest, prepare_write_requests_and_values
from pyS7.responses import parse_optimized_read_response, parse_read_response

from .memory_plc import call
from .memory_plc import connection as connection

TOD = S7Tag(MemoryArea.DB, 1, DataType.TOD, 100, 0, 1)
PAIR = S7Tag(MemoryArea.DB, 1, DataType.TOD, 104, 0, 2)


def test_tod_addresses_and_wire_transport() -> None:
    assert (
        map_address_to_tag("DB1,TOD100")
        == map_address_to_tag("db1,time_of_day100")
        == TOD
    )
    assert TOD.size() == 4 and PAIR.size() == 8
    # Native read uses two DWORDs, write addresses eight bytes.
    assert (
        bytes.fromhex("12 0a 10 06 0002 0001 84 000340")
        in ReadRequest([PAIR]).serialize()
    )
    packet = WriteRequest([PAIR], [(time(), time(12))]).serialize()
    assert bytes.fromhex("12 0a 10 02 0008 0001 84 000340") in packet
    assert packet[-12:] == bytes.fromhex("00 04 0040 00000000 02932e00")


@pytest.mark.parametrize(
    "address",
    [
        "DB1,TOD",
        "DB1,TOD-1",
        "DB1,TOD0.1",
        "DB1,TOD0junk",
        "DB1,TIMEOFDAY0",
        "DB1,TIME_OF_DAY0.0",
        "DB1,LTOD0",
        "MTOD0",
        "ITOD0",
        "QTOD0",
        "MTIME_OF_DAY0",
    ],
)
def test_bad_tod_address(address: str) -> None:
    with pytest.raises(S7AddressError):
        map_address_to_tag(address)


@pytest.mark.parametrize(
    "value, ms",
    [
        (time(), 0),
        (time(microsecond=1000), 1),
        (time(6, 30), 23_400_000),
        (time(10, 20, 30, 400000), 37_230_400),
        (time(23, 59, 59, 999000), 86_399_999),
    ],
)
def test_tod_encoding(value: time, ms: int) -> None:
    raw = struct.pack(">I", ms)
    assert WriteRequest([TOD], [value]).serialize()[-4:] == raw
    assert parse_read_response(
        bytes(READ_RES_OVERHEAD) + b"\xff\x04\x00\x20" + raw, [TOD]
    ) == [value]


@pytest.mark.parametrize(
    "tag, value, error",
    [
        (TOD, 0, TypeError),
        (TOD, "00:00:00", TypeError),
        (TOD, timedelta(0), TypeError),
        (TOD, time(tzinfo=timezone.utc), ValueError),
        (TOD, time(microsecond=1), ValueError),
        (PAIR, time(), ValueError),
        (PAIR, (time(), 0), TypeError),
        (PAIR, (time(), time(microsecond=999999)), ValueError),
    ],
)
def test_reject_invalid_tod(tag, value, error) -> None:
    with pytest.raises(error, match="TOD"):
        prepare_write_requests_and_values([tag], [value], 240)
    with pytest.raises(error, match="TOD"):
        WriteRequest([tag], [value])


@pytest.mark.parametrize(
    "raw", [b"\x00" * 3, struct.pack(">I", 86_400_000), b"\xff" * 4]
)
def test_invalid_tod_response(raw: bytes) -> None:
    response = bytes(READ_RES_OVERHEAD) + b"\xff\x04\x00\x20" + raw
    with pytest.raises(S7ProtocolError):
        parse_read_response(response, [TOD])
    with pytest.raises(S7ProtocolError):
        parse_optimized_read_response([response], [{TOD: [(0, TOD)]}])


def test_tod_cannot_consume_bytes_from_another_item() -> None:
    response = bytes(READ_RES_OVERHEAD) + bytes.fromhex(
        "ff 04 0010 0000 ff 04 0010 0001"
    )
    with pytest.raises(S7ProtocolError, match="TOD"):
        parse_read_response(response, [TOD])
    with pytest.raises(S7ProtocolError, match="TOD"):
        parse_optimized_read_response([response], [{TOD: [(0, TOD)]}])


@pytest.mark.asyncio
@pytest.mark.parametrize("optimize", [False, True])
@pytest.mark.parametrize("detailed", [False, True])
async def test_mixed_round_trip(connection, optimize: bool, detailed: bool) -> None:
    client, plc = connection
    tags = ["DB1,TIME112", "DB1,TIME_OF_DAY100", PAIR, "DB1,W116"]
    values = [
        timedelta(milliseconds=-1),
        time(6, 30),
        (time(), time(23, 59, 59, 999000)),
        42,
    ]
    if detailed:
        results = await call(client.write_detailed, tags, values)
        assert len(results) == len(tags) and all(r.success for r in results)
    else:
        await call(client.write, tags, values)
    assert plc.memory[100:118] == struct.pack(
        ">IIIiH", 23_400_000, 0, 86_399_999, -1, 42
    )
    if detailed:
        results = await call(client.read_detailed, tags, optimize=optimize)
        assert all(r.success for r in results)
        assert [r.value for r in results] == values
    else:
        assert await call(client.read, tags, optimize=optimize) == values


@pytest.mark.asyncio
@pytest.mark.parametrize("optimize", [False, True])
async def test_bad_tod_isolated_in_detailed_reads(connection, optimize: bool) -> None:
    client, plc = connection
    plc.memory[100:112] = struct.pack(">III", 1, 0, 86_400_000)
    good, bad = await call(client.read_detailed, [TOD, PAIR], optimize=optimize)
    assert good.success and good.value == time(microsecond=1000)
    assert not bad.success and "TOD" in bad.error


@pytest.mark.asyncio
@pytest.mark.parametrize("detailed", [False, True])
async def test_invalid_tod_prevents_earlier_chunked_write(
    connection, detailed: bool
) -> None:
    client, plc = connection
    write = client.write_detailed if detailed else client.write
    with pytest.raises(ValueError, match="millisecond"):
        await call(write, ["DB1,S300.254", TOD], ["valid", time(microsecond=1)])
    assert plc.requests == []


@pytest.mark.asyncio
async def test_tod_batch_snapshot_and_rollback(connection) -> None:
    client, plc = connection
    plc.memory[100:104] = struct.pack(">I", 86_399_999)
    batch = client.batch_write(auto_commit=False)
    batch.add("DB1,TOD100", time(12))
    await call(batch.commit)
    assert await call(client.read, [TOD]) == [time(12)]
    await call(batch.rollback)
    assert await call(client.read, [TOD]) == [time(23, 59, 59, 999000)]
