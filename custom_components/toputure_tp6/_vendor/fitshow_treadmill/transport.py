"""Transport abstraction over Bleak so the client is testable with a simulator."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any, Protocol

NotifyCallback = Callable[[str, bytes], None]


class Transport(Protocol):
    """Minimal BLE transport interface used by :class:`TreadmillClient`."""

    @property
    def is_connected(self) -> bool: ...

    async def connect(self) -> None: ...

    async def disconnect(self) -> None: ...

    async def start_notify(self, uuid: str, callback: NotifyCallback) -> None: ...

    async def write(
        self, uuid: str, data: bytes, *, response: bool = False
    ) -> None: ...


class BleakTransport:
    """BLE transport backed by ``bleak.BleakClient``."""

    def __init__(
        self,
        target: Any,
        *,
        name: str | None = None,
        timeout: float = 20.0,
    ) -> None:
        self._target = target
        self._name = name
        self._timeout = timeout
        self._client: Any = None

    @property
    def is_connected(self) -> bool:
        return bool(self._client is not None and self._client.is_connected)

    async def connect(self) -> None:
        from bleak import BleakClient

        client = BleakClient(self._target, timeout=self._timeout)
        await client.connect()
        self._client = client

    async def disconnect(self) -> None:
        client = self._client
        self._client = None
        if client is not None:
            with contextlib.suppress(
                Exception
            ):  # pragma: no cover - best effort cleanup
                await client.disconnect()

    async def start_notify(self, uuid: str, callback: NotifyCallback) -> None:
        if self._client is None:
            raise RuntimeError("transport is not connected")

        def _handler(characteristic: Any, data: bytearray) -> None:
            callback(str(characteristic.uuid).lower(), bytes(data))

        await self._client.start_notify(uuid, _handler)

    async def write(self, uuid: str, data: bytes, *, response: bool = False) -> None:
        if self._client is None:
            raise RuntimeError("transport is not connected")
        await self._client.write_gatt_char(uuid, data, response=response)
