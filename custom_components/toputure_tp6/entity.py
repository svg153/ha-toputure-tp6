"""Base entity for the Toputure TP6 treadmill."""

from __future__ import annotations

from fitshow_treadmill import TreadmillState
from homeassistant.core import callback
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from .connection import TreadmillConnection


class TreadmillEntity(Entity):
    """Entity updated on every treadmill state change."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, connection: TreadmillConnection, key: str) -> None:
        self._connection = connection
        self._client = connection.client
        self._attr_translation_key = key
        self._attr_unique_id = f"{connection.address}_{key}"
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, connection.address)},
            name=connection.name,
            manufacturer="Toputure",
            model="TP6 (FitShow/FTMS)",
        )

    @property
    def available(self) -> bool:
        return self._connection.connected

    @property
    def state_data(self) -> TreadmillState:
        return self._client.state

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._client.add_listener(self._handle_state))

    @callback
    def _handle_state(self, _state: TreadmillState) -> None:
        self.async_write_ha_state()
