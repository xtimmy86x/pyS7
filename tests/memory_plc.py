"""In-memory PLC for round-trip tests through both public client APIs."""

import asyncio
import inspect
import struct
from unittest.mock import AsyncMock, Mock

import pytest

from pyS7 import AsyncS7Client, S7Client
from pyS7.constants import (
    READ_RES_OVERHEAD,
    WRITE_REQ_OVERHEAD,
    WRITE_REQ_PARAM_SIZE_TAG,
    WRITE_RES_OVERHEAD,
    ConnectionState,
)
from pyS7.requests import ReadRequest, WriteRequest


class MemoryPLC:
    """Exchange raw read/write payloads, leaving all codecs under test."""

    def __init__(self) -> None:
        self.memory = bytearray(b"\xa5" * 1024)
        self.requests: list[ReadRequest | WriteRequest] = []

    def send(self, request: ReadRequest | WriteRequest) -> bytes:
        self.requests.append(request)
        if isinstance(request, ReadRequest):
            response = bytearray(READ_RES_OVERHEAD)
            for index, tag in enumerate(request.tags):
                payload = self.memory[tag.start : tag.start + tag.size()]
                response.extend(b"\xff\x04" + struct.pack(">H", len(payload) * 8))
                response.extend(payload)
                if index < len(request.tags) - 1 and len(payload) % 2:
                    response.append(0)
            return bytes(response)

        packet = request.serialize()
        offset = WRITE_REQ_OVERHEAD + WRITE_REQ_PARAM_SIZE_TAG * len(request.tags)
        for index, tag in enumerate(request.tags):
            length_bits = struct.unpack_from(">H", packet, offset + 2)[0]
            assert length_bits == tag.size() * 8
            offset += 4
            payload = packet[offset : offset + tag.size()]
            assert len(payload) == tag.size()
            self.memory[tag.start : tag.start + tag.size()] = payload
            offset += tag.size()
            if index < len(request.tags) - 1 and tag.size() % 2:
                offset += 1
        assert offset == len(packet)
        return bytes(WRITE_RES_OVERHEAD) + b"\xff" * len(request.tags)


@pytest.fixture(params=[S7Client, AsyncS7Client], ids=["sync", "async"])
def connection(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch):
    client = request.param("127.0.0.1", max_pdu=240)
    client._connection_state = ConnectionState.CONNECTED
    plc = MemoryPLC()
    if isinstance(client, AsyncS7Client):
        monkeypatch.setattr(client, "_send_unlocked", AsyncMock(side_effect=plc.send))
    else:
        monkeypatch.setattr(client, "_S7Client__send", Mock(side_effect=plc.send))
    return client, plc


async def call(method, *args, **kwargs):
    result = method(*args, **kwargs)
    return await asyncio.wait_for(result, 1) if inspect.isawaitable(result) else result
