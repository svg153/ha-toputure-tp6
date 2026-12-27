"""Target speed number entity."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfSpeed
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ToputureTp6ConfigEntry
from .entity import TreadmillEntity
from .errors import translate_error


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ToputureTp6ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([TreadmillTargetSpeed(entry.runtime_data)])


class TreadmillTargetSpeed(TreadmillEntity, NumberEntity):
    """Target belt speed; the range comes from the treadmill."""

    _attr_device_class = NumberDeviceClass.SPEED
    _attr_native_unit_of_measurement = UnitOfSpeed.KILOMETERS_PER_HOUR
    _attr_native_step = 0.1
    _attr_mode = NumberMode.BOX

    def __init__(self, connection) -> None:
        super().__init__(connection, "target_speed")

    @property
    def native_min_value(self) -> float:
        return self.state_data.speed_range[0]

    @property
    def native_max_value(self) -> float:
        return self.state_data.speed_range[1]

    @property
    def native_value(self) -> float | None:
        if self.state_data.running:
            return round(self.state_data.speed_kmh, 1)
        return self.state_data.target_speed_kmh

    async def async_set_native_value(self, value: float) -> None:
        try:
            await self._client.set_speed(value)
        except Exception as err:
            raise translate_error(err) from err
