"""Bluetooth connection management for a Toputure TP6."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time

from bleak.exc import BleakError
from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant

from ._vendor.fitshow_treadmill import TreadmillClient, TreadmillError
from .const import RETRY_SECONDS
from .transport import HomeAssistantBleTransport

_LOGGER = logging.getLogger(__name__)


class TreadmillConnection:
    """Owns the HA Bluetooth callbacks and the fitshow-treadmill client."""

    def __init__(
        self,
        hass: HomeAssistant,
        address: str,
        name: str,
        stride_length: float,
        weight: float,
    ) -> None:
        self.hass = hass
        self.address = address
        self.name = name
        self.enabled = True
        self._connect_lock = asyncio.Lock()
        self._connect_task: asyncio.Task[None] | None = None
        self._last_attempt = 0.0
        self._unsub: object | None = None
        self._transport = HomeAssistantBleTransport(
            hass, name, on_disconnected=self._handle_disconnected
        )
        self.client = TreadmillClient(
            name=name,
            weight_kg=weight,
            stride_length_m=stride_length,
            transport=self._transport,
        )

    @property
    def connected(self) -> bool:
        return self.client.connected and self.client.controller is not None

    @property
    def controller(self) -> str | None:
        return self.client.controller

    def start(self) -> None:
        self._unsub = bluetooth.async_register_callback(
            self.hass,
            self._async_seen,
            bluetooth.BluetoothCallbackMatcher(address=self.address, connectable=True),
            bluetooth.BluetoothScanningMode.ACTIVE,
        )
        if device := bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        ):
            self._transport.set_ble_device(device)
            self._schedule_connect(force=True)

    async def shutdown(self) -> None:
        if self._unsub is not None:
            with contextlib.suppress(Exception):
                self._unsub()  # type: ignore[operator]
            self._unsub = None
        self.enabled = False
        if self._connect_task is not None and not self._connect_task.done():
            self._connect_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._connect_task
        self._connect_task = None
        await self.client.disconnect()

    def set_options(self, stride_length: float, weight: float) -> None:
        self.client.stride_length_m = stride_length
        self.client.weight_kg = weight

    def _async_seen(
        self,
        service_info: bluetooth.BluetoothServiceInfoBleak,
        _change: bluetooth.BluetoothChange,
    ) -> None:
        self._transport.set_ble_device(service_info.device)
        self._schedule_connect()

    def _schedule_connect(self, force: bool = False) -> None:
        if not self.enabled or self.connected:
            return
        now = time.monotonic()
        if not force and now - self._last_attempt < RETRY_SECONDS:
            return
        if self._connect_task is not None and not self._connect_task.done():
            return
        self._connect_task = self.hass.async_create_background_task(
            self._ensure_connected(), f"toputure_tp6 connect {self.address}"
        )

    async def _ensure_connected(self) -> None:
        async with self._connect_lock:
            if not self.enabled or self.connected:
                return
            self._last_attempt = time.monotonic()
            try:
                await self.client.connect()
            except (BleakError, OSError, TimeoutError, TreadmillError) as err:
                _LOGGER.debug("%s: connection failed: %s", self.name, err)
                return
            _LOGGER.info("%s: connected (controller: %s)", self.name, self.controller)

    def _handle_disconnected(self) -> None:
        self.hass.async_create_task(self._async_after_disconnect())

    async def _async_after_disconnect(self) -> None:
        with contextlib.suppress(Exception):
            await self.client.disconnect()
        if self.enabled and (
            device := bluetooth.async_ble_device_from_address(
                self.hass, self.address, connectable=True
            )
        ):
            self._transport.set_ble_device(device)

    async def async_enable(self) -> None:
        self.enabled = True
        self._schedule_connect(force=True)

    async def async_reconnect(self) -> None:
        """Drop any stale link and retry immediately (diagnostic reconnect button)."""
        if self._connect_task is not None and not self._connect_task.done():
            self._connect_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._connect_task
        self._connect_task = None
        with contextlib.suppress(Exception):
            await self.client.disconnect()
        if device := bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        ):
            self._transport.set_ble_device(device)
        self._last_attempt = 0.0
        self._schedule_connect(force=True)

    async def async_disable(self) -> None:
        self.enabled = False
        if self._connect_task is not None and not self._connect_task.done():
            self._connect_task.cancel()
        await self.client.disconnect()
