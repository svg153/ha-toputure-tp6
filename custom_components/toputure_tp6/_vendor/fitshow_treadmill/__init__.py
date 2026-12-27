"""Async Python library for FitShow / FTMS treadmills."""

from .client import (
    CommandRejectedError,
    CommandTimeoutError,
    NotConnectedError,
    NotRunningError,
    TreadmillClient,
    TreadmillError,
)
from .models import TreadmillState, TreadmillStatus
from .protocol import decode_frame, encode_frame

__all__ = [
    "CommandRejectedError",
    "CommandTimeoutError",
    "NotConnectedError",
    "NotRunningError",
    "TreadmillClient",
    "TreadmillError",
    "TreadmillState",
    "TreadmillStatus",
    "decode_frame",
    "encode_frame",
]

__version__ = "0.1.2"
