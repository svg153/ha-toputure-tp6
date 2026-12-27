"""Control buttons for the Toputure TP6 treadmill."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from fitshow_treadmill import TreadmillClient
from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ToputureTp6ConfigEntry
from .entity import TreadmillEntity
from .errors import translate_error


@dataclass(frozen=True, kw_only=True)
class TreadmillButtonDescription(ButtonEntityDescription):
    press_fn: Callable[[TreadmillClient], Awaitable[None]]


BUTTONS = (
    TreadmillButtonDescription(key="start", press_fn=lambda client: client.start()),
    TreadmillButtonDescription(key="pause", press_fn=lambda client: client.pause()),
    TreadmillButtonDescription(key="stop", press_fn=lambda client: client.stop()),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ToputureTp6ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(TreadmillButton(entry.runtime_data, desc) for desc in BUTTONS)


class TreadmillButton(TreadmillEntity, ButtonEntity):
    """Start, pause or stop the treadmill."""

    entity_description: TreadmillButtonDescription

    def __init__(self, connection, description: TreadmillButtonDescription) -> None:
        super().__init__(connection, description.key)
        self.entity_description = description

    async def async_press(self) -> None:
        try:
            await self.entity_description.press_fn(self._client)
        except Exception as err:
            raise translate_error(err) from err
