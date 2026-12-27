"""Toputure TP6 treadmill integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant

from .connection import TreadmillConnection
from .const import (
    CONF_STRIDE_LENGTH,
    CONF_WEIGHT,
    DEFAULT_STRIDE_LENGTH,
    DEFAULT_WEIGHT,
)

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
]

type ToputureTp6ConfigEntry = ConfigEntry[TreadmillConnection]


async def async_setup_entry(hass: HomeAssistant, entry: ToputureTp6ConfigEntry) -> bool:
    """Set up the treadmill entry without blocking on Bluetooth."""
    connection = TreadmillConnection(
        hass,
        entry.data[CONF_ADDRESS],
        entry.title,
        stride_length=entry.options.get(CONF_STRIDE_LENGTH, DEFAULT_STRIDE_LENGTH),
        weight=entry.options.get(CONF_WEIGHT, DEFAULT_WEIGHT),
    )
    entry.runtime_data = connection
    connection.start()
    entry.async_on_unload(entry.add_update_listener(_async_update_options))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_update_options(
    hass: HomeAssistant, entry: ToputureTp6ConfigEntry
) -> None:
    entry.runtime_data.set_options(
        entry.options.get(CONF_STRIDE_LENGTH, DEFAULT_STRIDE_LENGTH),
        entry.options.get(CONF_WEIGHT, DEFAULT_WEIGHT),
    )


async def async_unload_entry(
    hass: HomeAssistant, entry: ToputureTp6ConfigEntry
) -> bool:
    """Unload the entry and release the Bluetooth connection."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.shutdown()
    return unloaded
