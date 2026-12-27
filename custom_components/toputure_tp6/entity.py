"""Common entity base for the Toputure TP6 integration."""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from ._vendor.fitshow_treadmill import TreadmillState
from .connection import TreadmillConnection


class ToputureEntity(Entity):
    """An entity backed by the shared treadmill connection."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, connection: TreadmillConnection, entity_key: str) -> None:
        self.connection = connection
        self.client = connection.client
        self._attr_translation_key = entity_key
        # Keep this format: existing registries depend on it.
        self._attr_unique_id = f"{connection.address}_{entity_key}"
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, connection.address)},
            name=connection.name,
            manufacturer="Toputure",
            model="TP6 (FitShow/FTMS)",
        )

    @property
    def available(self) -> bool:
        return self.connection.connected

    @property
    def state_data(self) -> TreadmillState:
        return self.client.state

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.client.add_listener(self._on_state_changed))

    @callback
    def _on_state_changed(self, _state: TreadmillState) -> None:
        self.async_write_ha_state()
