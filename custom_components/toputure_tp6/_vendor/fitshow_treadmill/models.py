"""State models for a treadmill."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any

from .const import DEFAULT_SPEED_RANGE


class TreadmillStatus(StrEnum):
    """Normalized treadmill status."""

    IDLE = "idle"
    STARTING = "starting"
    RUNNING = "running"
    STOPPED = "stopped"
    PAUSED = "paused"
    SAFETY_KEY = "safety_key"
    ERROR = "error"
    CALIBRATING = "calibrating"
    UNKNOWN = "unknown"


STEPS_SOURCE_TREADMILL = "treadmill"
STEPS_SOURCE_ESTIMATED = "estimated"


@dataclass
class TreadmillState:
    """Latest known treadmill state."""

    status: TreadmillStatus = TreadmillStatus.UNKNOWN
    controller: str | None = None
    speed_kmh: float = 0.0
    target_speed_kmh: float | None = None
    distance_m: float | None = None
    elapsed_s: int | None = None
    incline_pct: float = 0.0
    energy_kcal: int | None = None
    heart_rate: int | None = None
    steps: int | None = None
    steps_source: str | None = None
    speed_range: tuple[float, float] = DEFAULT_SPEED_RANGE

    @property
    def running(self) -> bool:
        return self.status == TreadmillStatus.RUNNING

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = str(self.status)
        data["speed_range"] = list(self.speed_range)
        data["running"] = self.running
        return data
