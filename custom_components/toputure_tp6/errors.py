"""Map library exceptions to Home Assistant errors."""

from __future__ import annotations

from fitshow_treadmill import (
    CommandRejectedError,
    CommandTimeoutError,
    NotConnectedError,
    NotRunningError,
)
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN


def translate_error(err: Exception) -> HomeAssistantError:
    """Translate a fitshow-treadmill exception into a Home Assistant error."""
    if isinstance(err, NotConnectedError):
        key = "not_connected"
    elif isinstance(err, NotRunningError):
        key = "not_running"
    elif isinstance(err, CommandTimeoutError):
        key = "no_acknowledgement"
    elif isinstance(err, CommandRejectedError):
        key = "command_rejected"
    else:
        key = "unknown_error"
    return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)
