"""Sensors for the Toputure TP6 treadmill."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fitshow_treadmill import TreadmillState
from fitshow_treadmill.models import TreadmillStatus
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
from .entity import TreadmillEntity

STATUS_OPTIONS = [status.value for status in TreadmillStatus]


@dataclass(frozen=True, kw_only=True)
class TreadmillSensorDescription(SensorEntityDescription):
    value_fn: Callable[[TreadmillState], Any] = lambda _state: None
    attrs_fn: Callable[[TreadmillState], dict[str, Any]] | None = None


SENSORS: tuple[TreadmillSensorDescription, ...] = (
    TreadmillSensorDescription(
        key="speed",
        device_class=SensorDeviceClass.SPEED,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda state: round(state.speed_kmh, 1),
    ),
    TreadmillSensorDescription(
        key="distance",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.METERS,
        suggested_unit_of_measurement=UnitOfLength.KILOMETERS,
        suggested_display_precision=2,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda state: state.distance_m,
    ),
    TreadmillSensorDescription(
        key="elapsed_time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda state: state.elapsed_s,
    ),
    TreadmillSensorDescription(
        key="incline",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda state: round(state.incline_pct, 1),
    ),
    TreadmillSensorDescription(
        key="energy",
        native_unit_of_measurement="kcal",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda state: state.energy_kcal,
    ),
    TreadmillSensorDescription(
        key="heart_rate",
        native_unit_of_measurement="bpm",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda state: state.heart_rate or None,
    ),
    TreadmillSensorDescription(
        key="steps",
        native_unit_of_measurement="steps",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda state: state.steps,
        attrs_fn=lambda state: {"source": state.steps_source},
    ),
    TreadmillSensorDescription(
        key="status",
        device_class=SensorDeviceClass.ENUM,
        options=STATUS_OPTIONS,
        value_fn=lambda state: str(state.status),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ToputureTp6ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(TreadmillSensor(entry.runtime_data, desc) for desc in SENSORS)


class TreadmillSensor(TreadmillEntity, SensorEntity):
    """Treadmill sensor backed by the shared client state."""

    entity_description: TreadmillSensorDescription

    def __init__(
        self, connection: Any, description: TreadmillSensorDescription
    ) -> None:
        super().__init__(connection, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.state_data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.state_data)
