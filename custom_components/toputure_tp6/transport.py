"""Home Assistant Bluetooth transport for fitshow-treadmill."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any

from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.core import HomeAssistant

from ._vendor.fitshow_treadmill.transport import NotifyCallback


class HomeAssistantBleTransport:
    """Proxy-aware BLE transport using HA's Bluetooth stack."""

    def __init__(
        self,
        hass: HomeAssistant,
        name: str,
        on_disconnected: Callable[[], None] | None = None,
    ) -> None:
        self._hass = hass
        self._name = name
        self._on_disconnected = on_disconnected
        self._ble_device: Any = None
        self._client: Any = None

    def set_ble_device(self, device: Any) -> None:
        self._ble_device = device

    @property
    def is_connected(self) -> bool:
        return bool(self._client is not None and self._client.is_connected)

    async def connect(self) -> None:
        if self._ble_device is None:
            raise BleakError("Bluetooth device is not available")

        def _disconnected(_client: Any) -> None:
            self._client = None
            if self._on_disconnected is not None:
                self._on_disconnected()

        self._client = await establish_connection(
            BleakClientWithServiceCache,
            self._ble_device,
            self._name,
            disconnected_callback=_disconnected,
            ble_device_callback=lambda: self._ble_device,
        )

    async def disconnect(self) -> None:
        client = self._client
        self._client = None
        if client is not None:
            with contextlib.suppress(Exception):
                await client.disconnect()

    async def start_notify(self, uuid: str, callback: NotifyCallback) -> None:
        if self._client is None:
            raise BleakError("not connected")

        def _handler(characteristic: Any, data: bytearray) -> None:
            callback(str(characteristic.uuid).lower(), bytes(data))

        await self._client.start_notify(uuid, _handler)

    async def write(self, uuid: str, data: bytes, *, response: bool = False) -> None:
        if self._client is None:
            raise BleakError("not connected")
        await self._client.write_gatt_char(uuid, data, response=response)
