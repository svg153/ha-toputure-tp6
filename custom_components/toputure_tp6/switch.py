"""Bluetooth connection switch."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ToputureTp6ConfigEntry
from .entity import TreadmillEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ToputureTp6ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([TreadmillConnectionSwitch(entry.runtime_data)])


class TreadmillConnectionSwitch(TreadmillEntity, SwitchEntity):
    """On = HA connects automatically, off = release the treadmill for another app."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, connection) -> None:
        super().__init__(connection, "connection")

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return self._connection.enabled

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "connected": self._connection.connected,
            "controller": self._connection.controller,
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._connection.async_enable()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._connection.async_disable()
