"""Connectivity diagnostics for the Toputure TP6 treadmill."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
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
    async_add_entities([ToputureConnectedSensor(entry.runtime_data)])


class ToputureConnectedSensor(ToputureEntity, BinarySensorEntity):
    """Diagnostic connectivity indicator for the BLE link.

    Idea inspired by mcdax/hass-walkingpad (MIT) and
    FloF317/ha-merach-treadmill (MIT); implementation is original.
    """

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, connection) -> None:
        super().__init__(connection, "connected")

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return self.connection.connected
