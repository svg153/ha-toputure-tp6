"""Action buttons for the Toputure TP6 treadmill."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ToputureTp6ConfigEntry
from ._vendor.fitshow_treadmill import TreadmillClient
from .entity import ToputureEntity
from .errors import as_home_assistant_error

ControlAction = Callable[[TreadmillClient], Awaitable[None]]

_ACTIONS: tuple[tuple[str, ControlAction], ...] = (
    ("start", TreadmillClient.start),
    ("pause", TreadmillClient.pause),
    ("stop", TreadmillClient.stop),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ToputureTp6ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    connection = entry.runtime_data
    entities: list[ButtonEntity] = [
        ToputureActionButton(connection, key, action) for key, action in _ACTIONS
    ]
    entities.append(ToputureReconnectButton(connection))
    async_add_entities(entities)


class ToputureActionButton(ToputureEntity, ButtonEntity):
    """Send one control command (start, pause, stop)."""

    def __init__(self, connection, key: str, action: ControlAction) -> None:
        super().__init__(connection, key)
        self._action = action

    async def async_press(self) -> None:
        try:
            await self._action(self.client)
        except Exception as err:
            raise as_home_assistant_error(err) from err


class ToputureReconnectButton(ToputureEntity, ButtonEntity):
    """Try to reconnect immediately instead of waiting for the retry timer.

    Idea inspired by mcdax/hass-walkingpad (MIT); implementation is original.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:bluetooth-connect"

    def __init__(self, connection) -> None:
        super().__init__(connection, "reconnect")

    @property
    def available(self) -> bool:
        return self.connection.enabled and not self.connection.connected

    async def async_press(self) -> None:
        await self.connection.async_reconnect()
