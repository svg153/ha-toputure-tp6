"""Convert library exceptions into translated Home Assistant errors."""

from __future__ import annotations

from homeassistant.exceptions import HomeAssistantError

from ._vendor.fitshow_treadmill import (
    CommandRejectedError,
    CommandTimeoutError,
    NotConnectedError,
    NotRunningError,
)
from .const import DOMAIN

_ERROR_KEYS: tuple[tuple[type[Exception], str], ...] = (
    (NotConnectedError, "not_connected"),
    (NotRunningError, "not_running"),
    (CommandTimeoutError, "no_acknowledgement"),
    (CommandRejectedError, "command_rejected"),
)


def as_home_assistant_error(err: Exception) -> HomeAssistantError:
    """Return the translated error matching a library exception."""
    for exc_type, translation_key in _ERROR_KEYS:
        if isinstance(err, exc_type):
            return HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=translation_key,
            )
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="unknown_error",
    )
