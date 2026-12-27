"""Switch that lets Home Assistant release or reclaim the treadmill."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ToputureTp6ConfigEntry
from .entity import ToputureEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ToputureTp6ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([BluetoothLinkSwitch(entry.runtime_data)])


class BluetoothLinkSwitch(ToputureEntity, SwitchEntity):
    """Enabled: HA connects automatically. Disabled: free the belt for the app."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, connection) -> None:
        super().__init__(connection, "connection")

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return self.connection.enabled

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "connected": self.connection.connected,
            "controller": self.connection.controller,
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.connection.async_enable()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.connection.async_disable()
