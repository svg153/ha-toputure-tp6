"""Read-only sensors exposed by the Toputure TP6 integration."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfLength, UnitOfSpeed, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ToputureTp6ConfigEntry
from ._vendor.fitshow_treadmill import TreadmillState
from ._vendor.fitshow_treadmill.models import TreadmillStatus
from .entity import ToputureEntity

STATUS_OPTIONS = [item.value for item in TreadmillStatus]


def _measure(attribute: str) -> Callable[[TreadmillState], Any]:
    return lambda state: getattr(state, attribute)


def _rounded(attribute: str) -> Callable[[TreadmillState], Any]:
    return lambda state: round(getattr(state, attribute), 1)


def _heart_rate(state: TreadmillState) -> int | None:
    return state.heart_rate or None


def _status(state: TreadmillState) -> str:
    return str(state.status)


_METRICS: dict[str, Callable[[TreadmillState], Any]] = {
    "speed": _rounded("speed_kmh"),
    "distance": _measure("distance_m"),
    "elapsed_time": _measure("elapsed_s"),
    "incline": _rounded("incline_pct"),
    "energy": _measure("energy_kcal"),
    "heart_rate": _heart_rate,
    "steps": _measure("steps"),
    "status": _status,
}

_DESCRIPTIONS: dict[str, SensorEntityDescription] = {
    "speed": SensorEntityDescription(
        key="speed",
        device_class=SensorDeviceClass.SPEED,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    "distance": SensorEntityDescription(
        key="distance",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.METERS,
        suggested_unit_of_measurement=UnitOfLength.KILOMETERS,
        suggested_display_precision=2,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    "elapsed_time": SensorEntityDescription(
        key="elapsed_time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    "incline": SensorEntityDescription(
        key="incline",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    "energy": SensorEntityDescription(
        key="energy",
        native_unit_of_measurement="kcal",
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    "heart_rate": SensorEntityDescription(
        key="heart_rate",
        native_unit_of_measurement="bpm",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    "steps": SensorEntityDescription(
        key="steps",
        native_unit_of_measurement="steps",
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    "status": SensorEntityDescription(
        key="status",
        device_class=SensorDeviceClass.ENUM,
        options=STATUS_OPTIONS,
    ),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ToputureTp6ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    connection = entry.runtime_data
    async_add_entities(ToputureSensor(connection, key) for key in _DESCRIPTIONS)


class ToputureSensor(ToputureEntity, SensorEntity):
    """One read-only measurement from the treadmill state."""

    def __init__(self, connection: Any, metric_key: str) -> None:
        super().__init__(connection, metric_key)
        self._metric_key = metric_key
        self.entity_description = _DESCRIPTIONS[metric_key]

    @property
    def native_value(self) -> Any:
        return _METRICS[self._metric_key](self.state_data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self._metric_key == "steps":
            return {"source": self.state_data.steps_source}
        return None
