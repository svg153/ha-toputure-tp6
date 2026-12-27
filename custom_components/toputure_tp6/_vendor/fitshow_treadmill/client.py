"""Async treadmill client using FitShow control and FTMS fallback."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable
from typing import Any

from .const import (
    DEFAULT_COMMAND_TIMEOUT_S,
    DEFAULT_POLL_INTERVAL_S,
    DEFAULT_SPEED_RANGE,
    DEFAULT_STRIDE_LENGTH_M,
    DEFAULT_WEIGHT_KG,
    FITSHOW_CMD_INFO,
    FITSHOW_CMD_STATUS,
    FITSHOW_INFO_SPEED,
    FITSHOW_VARIANTS,
    FTMS_CONTROL_POINT,
    FTMS_OP_REQUEST_CONTROL,
    FTMS_OP_SET_TARGET_SPEED,
    FTMS_OP_START_RESUME,
    FTMS_OP_STOP_PAUSE,
    FTMS_RESULT_CONTROL_NOT_PERMITTED,
    FTMS_RESULT_SUCCESS,
    FTMS_STATUS,
    HR_MEASUREMENT,
    TREADMILL_DATA,
)
from .models import (
    STEPS_SOURCE_ESTIMATED,
    STEPS_SOURCE_TREADMILL,
    TreadmillState,
    TreadmillStatus,
)
from .protocol import (
    decode_frame,
    encode_frame,
    parse_ack,
    parse_control_point_response,
    parse_ftms_status,
    parse_speed_range,
    parse_status_payload,
    parse_treadmill_data,
    pause_payload,
    speed_range_query_payload,
    start_payload,
    status_query_payload,
    stop_payload,
    target_speed_payload,
    user_profile_payload,
)
from .transport import BleakTransport, Transport

CONTROLLER_FITSHOW = "fitshow"
CONTROLLER_FTMS = "ftms"


class TreadmillError(Exception):
    """Base error for treadmill operations."""


class NotConnectedError(TreadmillError):
    """The treadmill is not connected or no controller is available."""


class NotRunningError(TreadmillError):
    """The belt is not running (FitShow ignores target speed while idle)."""


class CommandTimeoutError(TreadmillError):
    """The treadmill did not acknowledge a command in time."""


class CommandRejectedError(TreadmillError):
    """The treadmill rejected a command."""


class TreadmillClient:
    """High-level async client for FitShow/FTMS treadmills."""

    def __init__(
        self,
        target: Any = None,
        *,
        name: str | None = None,
        weight_kg: float = DEFAULT_WEIGHT_KG,
        stride_length_m: float = DEFAULT_STRIDE_LENGTH_M,
        poll_interval: float = DEFAULT_POLL_INTERVAL_S,
        command_timeout: float = DEFAULT_COMMAND_TIMEOUT_S,
        transport: Transport | None = None,
        on_state: Callable[[TreadmillState], None] | None = None,
        connect_timeout: float = 20.0,
    ) -> None:
        if transport is None and target is None:
            raise ValueError("either target or transport is required")
        self.target = target
        self.name = (
            name
            or (target if isinstance(target, str) else getattr(target, "name", None))
            or "treadmill"
        )
        self.weight_kg = weight_kg
        self.stride_length_m = stride_length_m
        self.poll_interval = poll_interval
        self.command_timeout = command_timeout
        self._transport: Transport = transport or BleakTransport(
            target, name=self.name, timeout=connect_timeout
        )
        self._state = TreadmillState(speed_range=DEFAULT_SPEED_RANGE)
        self._listeners: set[Callable[[TreadmillState], None]] = set()
        if on_state is not None:
            self._listeners.add(on_state)
        self._pending: dict[tuple[int, int], asyncio.Future[bytes]] = {}
        self._cp_pending: tuple[int, asyncio.Future[int]] | None = None
        self._write_lock = asyncio.Lock()
        self._command_lock = asyncio.Lock()
        self._connect_lock = asyncio.Lock()
        self._fs_write_uuid: str | None = None
        self._poll_task: asyncio.Task[None] | None = None
        self._ftms_has_control = False
        self._closed = False

    # --- State ---------------------------------------------------------------

    @property
    def state(self) -> TreadmillState:
        return self._state

    @property
    def connected(self) -> bool:
        return self._transport.is_connected

    @property
    def controller(self) -> str | None:
        return self._state.controller

    def add_listener(
        self, listener: Callable[[TreadmillState], None]
    ) -> Callable[[], None]:
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    def _notify(self) -> None:
        for listener in list(self._listeners):
            with contextlib.suppress(Exception):  # pragma: no cover - don't break BLE
                listener(self._state)

    # --- Connection ----------------------------------------------------------

    async def connect(self) -> None:
        async with self._connect_lock:
            if self.connected:
                return
            await self._transport.connect()
            await self._setup()
            if self._state.controller == CONTROLLER_FITSHOW:
                with contextlib.suppress(Exception):
                    await self._write_fs(user_profile_payload(self.weight_kg))
                    await self._write_fs(speed_range_query_payload())
                self._start_polling()
            self._notify()

    async def disconnect(self) -> None:
        self._closed = True
        if self._poll_task is not None:
            self._poll_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._poll_task
            self._poll_task = None
        for future in self._pending.values():
            if not future.done():
                future.set_exception(NotConnectedError("disconnected"))
        self._pending.clear()
        if self._cp_pending is not None and not self._cp_pending[1].done():
            self._cp_pending[1].set_exception(NotConnectedError("disconnected"))
        self._cp_pending = None
        with contextlib.suppress(Exception):
            await self._transport.disconnect()
        self._state.controller = None
        self._state.status = TreadmillStatus.UNKNOWN
        self._notify()

    async def _try_notify(
        self, uuid: str, handler: Callable[[str, bytes], None]
    ) -> bool:
        try:
            await self._transport.start_notify(uuid, handler)
            return True
        except Exception:
            return False

    async def _setup(self) -> None:
        self._state.controller = None
        await self._try_notify(TREADMILL_DATA, self._on_treadmill_data)
        await self._try_notify(FTMS_STATUS, self._on_ftms_status)
        ftms_control = await self._try_notify(
            FTMS_CONTROL_POINT, self._on_control_point
        )
        with contextlib.suppress(Exception):
            await self._try_notify(HR_MEASUREMENT, self._on_heart_rate)

        for _service, notify_uuid, write_uuid in FITSHOW_VARIANTS:
            if await self._try_notify(notify_uuid, self._on_fitshow):
                self._state.controller = CONTROLLER_FITSHOW
                self._fs_write_uuid = write_uuid
                return
        if ftms_control:
            self._state.controller = CONTROLLER_FTMS
            return
        raise NotConnectedError("no FitShow or FTMS control service found")

    def _start_polling(self) -> None:
        if self._poll_task is not None and not self._poll_task.done():
            return
        self._poll_task = asyncio.create_task(
            self._poll_loop(), name=f"treadmill-poll-{self.name}"
        )

    async def _poll_loop(self) -> None:
        try:
            while self.connected and self._state.controller == CONTROLLER_FITSHOW:
                with contextlib.suppress(Exception):
                    await self._write_fs(status_query_payload())
                await asyncio.sleep(self.poll_interval)
        except asyncio.CancelledError:
            raise

    async def _write_fs(self, payload: bytes) -> None:
        if self._fs_write_uuid is None:
            raise NotConnectedError("FitShow write characteristic not available")
        async with self._write_lock:
            await self._transport.write(
                self._fs_write_uuid, encode_frame(payload), response=False
            )

    # --- Notification handlers ----------------------------------------------

    def _on_fitshow(self, _uuid: str, data: bytes) -> None:
        payload = decode_frame(data)
        if payload is None or len(payload) < 2:
            return
        ack = parse_ack(payload)
        if ack is not None:
            future = self._pending.get(ack)
            if future is not None and not future.done():
                future.set_result(payload)
        cmd = payload[0]
        if cmd == FITSHOW_CMD_INFO and payload[1] == FITSHOW_INFO_SPEED:
            speed_range = parse_speed_range(payload)
            if speed_range is not None:
                self._state.speed_range = speed_range
                self._notify()
        elif cmd == FITSHOW_CMD_STATUS:
            self._apply_status(payload)

    def _apply_status(self, payload: bytes) -> None:
        try:
            parsed = parse_status_payload(payload)
        except ValueError:
            return
        state = self._state
        status = parsed["status"]
        state.status = status
        if "speed_kmh" in parsed:
            state.speed_kmh = parsed["speed_kmh"]
            state.incline_pct = parsed["incline_pct"]
            state.elapsed_s = parsed["elapsed_s"]
            state.distance_m = parsed["distance_m"]
            state.energy_kcal = parsed["energy_kcal"]
            if parsed["steps"] > 0:
                state.steps = parsed["steps"]
                state.steps_source = STEPS_SOURCE_TREADMILL
            if parsed["heart_rate"]:
                state.heart_rate = parsed["heart_rate"]
            if status == TreadmillStatus.STOPPED and state.speed_kmh == 0:
                pass
        else:
            if status in (
                TreadmillStatus.IDLE,
                TreadmillStatus.STARTING,
                TreadmillStatus.SAFETY_KEY,
                TreadmillStatus.ERROR,
            ):
                state.speed_kmh = 0.0
            if status in (TreadmillStatus.IDLE, TreadmillStatus.SAFETY_KEY):
                state.elapsed_s = 0
        if status == TreadmillStatus.RUNNING and state.target_speed_kmh is None:
            state.target_speed_kmh = state.speed_kmh
        self._update_estimated_steps()
        self._notify()

    def _apply_ftms_data(self, payload: dict[str, Any]) -> None:
        state = self._state
        if "speed_kmh" in payload:
            state.speed_kmh = payload["speed_kmh"]
        if "incline_pct" in payload:
            state.incline_pct = payload["incline_pct"]
        if "distance_m" in payload:
            state.distance_m = payload["distance_m"]
        if "energy_kcal" in payload:
            state.energy_kcal = payload["energy_kcal"]
        if "elapsed_s" in payload:
            state.elapsed_s = payload["elapsed_s"]
        if payload.get("heart_rate"):
            state.heart_rate = payload["heart_rate"]
        if payload.get("steps", 0) > 0:
            state.steps = payload["steps"]
            state.steps_source = STEPS_SOURCE_TREADMILL
        self._update_estimated_steps()
        self._notify()

    def _on_treadmill_data(self, _uuid: str, data: bytes) -> None:
        if self._state.controller == CONTROLLER_FITSHOW:
            return
        parsed = parse_treadmill_data(data)
        if parsed:
            self._apply_ftms_data(parsed)

    def _on_ftms_status(self, _uuid: str, data: bytes) -> None:
        if self._state.controller == CONTROLLER_FITSHOW:
            return
        status = parse_ftms_status(data)
        if status is not None:
            self._state.status = status
            self._notify()

    def _on_control_point(self, _uuid: str, data: bytes) -> None:
        response = parse_control_point_response(data)
        if response is None:
            return
        opcode, result = response
        if self._cp_pending is not None and self._cp_pending[0] == opcode:
            future = self._cp_pending[1]
            if not future.done():
                future.set_result(result)

    def _on_heart_rate(self, _uuid: str, data: bytes) -> None:
        if len(data) < 2:
            return
        value = int.from_bytes(data[1:3], "little") if data[0] & 0x01 else data[1]
        if value:
            self._state.heart_rate = value
            self._notify()

    def _update_estimated_steps(self) -> None:
        state = self._state
        if state.steps_source == STEPS_SOURCE_TREADMILL:
            return
        if state.distance_m is None or self.stride_length_m <= 0:
            return
        state.steps = round(state.distance_m / self.stride_length_m)
        state.steps_source = STEPS_SOURCE_ESTIMATED

    # --- Commands ------------------------------------------------------------

    def _require_connected(self) -> str:
        if not self.connected or self._state.controller is None:
            raise NotConnectedError("treadmill is not connected")
        return self._state.controller

    async def _fs_command(self, payload: bytes) -> bytes:
        key = (payload[0], payload[1] if len(payload) > 1 else 0)
        loop = asyncio.get_running_loop()
        future: asyncio.Future[bytes] = loop.create_future()
        async with self._command_lock:
            self._pending[key] = future
            try:
                await self._write_fs(payload)
                return await asyncio.wait_for(
                    asyncio.shield(future), self.command_timeout
                )
            except TimeoutError as err:
                raise CommandTimeoutError(
                    f"no acknowledgement for command {key}"
                ) from err
            finally:
                self._pending.pop(key, None)

    async def start(self) -> None:
        controller = self._require_connected()
        if controller == CONTROLLER_FITSHOW:
            await self._fs_command(start_payload())
            return
        await self._ftms_command(bytes((FTMS_OP_START_RESUME,)))

    async def stop(self) -> None:
        controller = self._require_connected()
        if controller == CONTROLLER_FITSHOW:
            await self._fs_command(stop_payload())
            return
        await self._ftms_command(bytes((FTMS_OP_STOP_PAUSE, 0x01)))

    async def pause(self) -> None:
        controller = self._require_connected()
        if controller == CONTROLLER_FITSHOW:
            await self._fs_command(pause_payload())
            return
        await self._ftms_command(bytes((FTMS_OP_STOP_PAUSE, 0x02)))

    async def set_speed(self, speed_kmh: float) -> None:
        controller = self._require_connected()
        low, high = self._state.speed_range
        clamped = round(min(high, max(low, speed_kmh)), 1)
        if controller == CONTROLLER_FITSHOW:
            if not self._state.running:
                raise NotRunningError(
                    "FitShow ignores target speed while the belt is not running"
                )
            incline_raw = int(round(self._state.incline_pct))
            await self._fs_command(target_speed_payload(clamped, incline_raw))
        else:
            value = round(clamped * 100)
            await self._ftms_command(
                bytes((FTMS_OP_SET_TARGET_SPEED, value & 0xFF, (value >> 8) & 0xFF))
            )
        self._state.target_speed_kmh = clamped
        self._notify()

    async def query_status(self) -> None:
        if self._require_connected() == CONTROLLER_FITSHOW:
            await self._write_fs(status_query_payload())

    # --- FTMS fallback -------------------------------------------------------

    async def _ftms_send(self, payload: bytes) -> int:
        loop = asyncio.get_running_loop()
        future: asyncio.Future[int] = loop.create_future()
        self._cp_pending = (payload[0], future)
        try:
            async with self._write_lock:
                await self._transport.write(FTMS_CONTROL_POINT, payload, response=True)
            return await asyncio.wait_for(asyncio.shield(future), self.command_timeout)
        except TimeoutError as err:
            raise CommandTimeoutError("no FTMS control point response") from err
        finally:
            self._cp_pending = None

    async def _ftms_request_control(self) -> bool:
        result = await self._ftms_send(bytes((FTMS_OP_REQUEST_CONTROL,)))
        self._ftms_has_control = result == FTMS_RESULT_SUCCESS
        return self._ftms_has_control

    async def _ftms_command(self, payload: bytes) -> None:
        async with self._command_lock:
            if not self._ftms_has_control:
                await self._ftms_request_control()
            result = await self._ftms_send(payload)
            if result == FTMS_RESULT_CONTROL_NOT_PERMITTED and self._ftms_has_control:
                self._ftms_has_control = False
                await self._ftms_request_control()
                result = await self._ftms_send(payload)
            if result != FTMS_RESULT_SUCCESS:
                raise CommandRejectedError(f"FTMS command rejected: 0x{result:02x}")
