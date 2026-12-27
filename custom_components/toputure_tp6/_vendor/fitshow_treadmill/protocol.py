"""Wire-level helpers for FitShow and FTMS treadmill data.

Both protocols are implemented from publicly documented frame layouts and
from interoperability observations. No code from third-party projects has
been copied here.
"""

from __future__ import annotations

import struct
from typing import Any

from .const import (
    FITSHOW_CMD_CONTROL,
    FITSHOW_CMD_INFO,
    FITSHOW_CMD_STATUS,
    FITSHOW_CONTROL_PAUSE,
    FITSHOW_CONTROL_START,
    FITSHOW_CONTROL_STOP,
    FITSHOW_CONTROL_TARGET,
    FITSHOW_CONTROL_USER,
    FITSHOW_FOOTER,
    FITSHOW_HEADER,
    FITSHOW_INFO_SPEED,
    FTMS_OP_RESPONSE,
)
from .models import TreadmillStatus

FITSHOW_STATUS_MAP: dict[int, TreadmillStatus] = {
    0: TreadmillStatus.IDLE,
    1: TreadmillStatus.STOPPED,
    2: TreadmillStatus.STARTING,
    3: TreadmillStatus.RUNNING,
    4: TreadmillStatus.STOPPED,
    5: TreadmillStatus.ERROR,
    6: TreadmillStatus.SAFETY_KEY,
    7: TreadmillStatus.CALIBRATING,
    10: TreadmillStatus.PAUSED,
}


def encode_frame(payload: bytes) -> bytes:
    """Wrap a FitShow payload in ``0x02 | payload | XOR | 0x03``."""
    if not payload:
        raise ValueError("payload must not be empty")
    checksum = 0
    for byte in payload:
        checksum ^= byte
    return bytes((FITSHOW_HEADER, *payload, checksum, FITSHOW_FOOTER))


def decode_frame(data: bytes | bytearray) -> bytes | None:
    """Validate a FitShow frame and return its payload (without header/XOR/footer)."""
    if len(data) < 4 or data[0] != FITSHOW_HEADER or data[-1] != FITSHOW_FOOTER:
        return None
    payload = bytes(data[1:-2])
    checksum = 0
    for byte in payload:
        checksum ^= byte
    if checksum != data[-2]:
        return None
    return payload


# --- FitShow command payload builders ----------------------------------------


def user_profile_payload(
    weight_kg: float = 75.0, *, age: int = 30, user_id: int = 0
) -> bytes:
    """User profile sent once after connecting."""
    weight = max(30, min(200, round(weight_kg)))
    return bytes(
        (
            FITSHOW_CMD_CONTROL,
            FITSHOW_CONTROL_USER,
            user_id & 0xFF,
            (user_id >> 8) & 0xFF,
            110,
            max(10, min(120, age)) & 0xFF,
            weight,
        )
    )


def start_payload() -> bytes:
    """Start a normal-mode workout (sport ID 0)."""
    return bytes((FITSHOW_CMD_CONTROL, FITSHOW_CONTROL_START, 0, 0, 0, 0, 0, 0, 0, 0))


def stop_payload() -> bytes:
    return bytes((FITSHOW_CMD_CONTROL, FITSHOW_CONTROL_STOP))


def pause_payload() -> bytes:
    return bytes((FITSHOW_CMD_CONTROL, FITSHOW_CONTROL_PAUSE))


def target_speed_payload(speed_kmh: float, incline_raw: int = 0) -> bytes:
    """Target speed (0.1 km/h units) and incline raw value."""
    speed_tenths = max(0, min(255, round(speed_kmh * 10)))
    return bytes(
        (
            FITSHOW_CMD_CONTROL,
            FITSHOW_CONTROL_TARGET,
            speed_tenths,
            incline_raw & 0xFF,
        )
    )


def status_query_payload() -> bytes:
    return bytes((FITSHOW_CMD_STATUS,))


def speed_range_query_payload() -> bytes:
    return bytes((FITSHOW_CMD_INFO, FITSHOW_INFO_SPEED))


# --- FitShow payload parsers --------------------------------------------------


def parse_status_payload(payload: bytes) -> dict[str, Any]:
    """Parse a FitShow status reply payload (command byte included)."""
    if len(payload) < 2 or payload[0] != FITSHOW_CMD_STATUS:
        raise ValueError("not a FitShow status frame")
    code = payload[1]
    result: dict[str, Any] = {
        "code": code,
        "status": FITSHOW_STATUS_MAP.get(code, TreadmillStatus.UNKNOWN),
    }
    if code in (1, 3, 4, 10) and len(payload) >= 13:
        result.update(
            speed_kmh=payload[2] / 10,
            incline_pct=float(struct.unpack_from("<b", payload, 3)[0]),
            elapsed_s=payload[4] | payload[5] << 8,
            distance_m=float(payload[6] | payload[7] << 8),
            energy_kcal=payload[8] | payload[9] << 8,
            steps=payload[10] | payload[11] << 8,
            heart_rate=payload[12],
        )
    return result


def parse_speed_range(payload: bytes) -> tuple[float, float] | None:
    """Parse a FitShow info/speed reply → (min, max) km/h."""
    if (
        len(payload) >= 4
        and payload[0] == FITSHOW_CMD_INFO
        and payload[1] == FITSHOW_INFO_SPEED
    ):
        maximum = payload[2] / 10
        minimum = payload[3] / 10
        if maximum > 0 and minimum > 0 and minimum <= maximum:
            return (minimum, maximum)
    return None


def parse_ack(frame_payload: bytes) -> tuple[int, int] | None:
    """Return ``(command, parameter)`` for a FitShow acknowledgement frame."""
    if len(frame_payload) < 2:
        return None
    return (frame_payload[0], frame_payload[1])


# --- FTMS ---------------------------------------------------------------------


def parse_ftms_status(data: bytes) -> TreadmillStatus | None:
    """Parse a Fitness Machine Status (0x2ADA) notification."""
    if not data:
        return None
    code = data[0]
    if code == 0x01:
        return TreadmillStatus.IDLE
    if code == 0x04:
        return TreadmillStatus.RUNNING
    if code == 0x03:
        return TreadmillStatus.STOPPED
    if code == 0x02 and len(data) > 1:
        return TreadmillStatus.PAUSED if data[1] == 0x02 else TreadmillStatus.STOPPED
    return None


def parse_control_point_response(data: bytes) -> tuple[int, int] | None:
    """Parse an FTMS Control Point indication → ``(opcode, result)``."""
    if len(data) < 3 or data[0] != FTMS_OP_RESPONSE:
        return None
    return (data[1], data[2])


def parse_treadmill_data(data: bytes) -> dict[str, Any]:
    """Parse an FTMS Treadmill Data (0x2ACD) notification.

    Includes the optional 24-bit step count at flag bit 13 used by some
    walking pads.
    """
    if len(data) < 2:
        return {}
    flags = struct.unpack_from("<H", data, 0)[0]
    index = 2
    result: dict[str, Any] = {}

    def has(bit: int) -> bool:
        return bool(flags & (1 << bit))

    def take(size: int) -> None:
        nonlocal index
        index += size

    def read(fmt: str) -> int:
        nonlocal index
        value = struct.unpack_from(fmt, data, index)[0]
        index += struct.calcsize(fmt)
        return value

    try:
        if not has(0):
            result["speed_kmh"] = read("<H") / 100
        if has(1):
            result["average_speed_kmh"] = read("<H") / 100
        if has(2):
            if len(data) < index + 3:
                raise IndexError("truncated distance field")
            result["distance_m"] = float(
                data[index] | data[index + 1] << 8 | data[index + 2] << 16
            )
            index += 3
        if has(3):
            result["incline_pct"] = read("<h") / 10
            take(2)  # ramp angle
        if has(4):
            take(4)  # positive/negative elevation gain
        if has(5):
            take(1)
        if has(6):
            take(1)
        if has(7):
            result["energy_kcal"] = read("<H")
            take(3)  # kcal/h + kcal/min
        if has(8):
            result["heart_rate"] = read("<B")
        if has(9):
            take(1)
        if has(10):
            result["elapsed_s"] = read("<H")
        if has(11):
            take(2)
        if has(12):
            take(4)  # force on belt + power output
        if has(13) and len(data) >= index + 3:
            result["steps"] = int.from_bytes(data[index : index + 3], "little")
            index += 3
    except (struct.error, IndexError):
        pass
    return result


def ftms_feature_supports_step_count(data: bytes) -> bool:
    """Check bit 6 of the FTMS Fitness Machine Feature field."""
    if len(data) < 4:
        return False
    features = struct.unpack_from("<I", data, 0)[0]
    return bool(features & (1 << 6))


__all__ = [
    "FITSHOW_STATUS_MAP",
    "decode_frame",
    "encode_frame",
    "ftms_feature_supports_step_count",
    "parse_ack",
    "parse_control_point_response",
    "parse_ftms_status",
    "parse_speed_range",
    "parse_status_payload",
    "parse_treadmill_data",
    "pause_payload",
    "speed_range_query_payload",
    "start_payload",
    "status_query_payload",
    "stop_payload",
    "target_speed_payload",
    "user_profile_payload",
]
