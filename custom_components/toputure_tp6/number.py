"""Target speed control for a Toputure TP6."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfSpeed
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ToputureTp6ConfigEntry
from .entity import ToputureEntity
from .errors import as_home_assistant_error


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ToputureTp6ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([BeltTargetSpeed(entry.runtime_data)])


class BeltTargetSpeed(ToputureEntity, NumberEntity):
    """Requested belt speed in km/h, bounded by the device speed range."""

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
        state = self.state_data
        if state.running:
            return round(state.speed_kmh, 1)
        return state.target_speed_kmh

    async def async_set_native_value(self, value: float) -> None:
        try:
            await self.client.set_speed(value)
        except Exception as err:
            raise as_home_assistant_error(err) from err
