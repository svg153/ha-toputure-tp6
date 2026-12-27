"""Constants for the Toputure TP6 integration."""

from __future__ import annotations

DOMAIN = "toputure_tp6"

CONF_STRIDE_LENGTH = "stride_length"
CONF_WEIGHT = "weight"
DEFAULT_STRIDE_LENGTH = 0.70
DEFAULT_WEIGHT = 75

RECONNECT_INTERVAL = 15  # seconds between connection attempts while unavailable

FITSHOW_NAME_PREFIXES = ("TF", "SP-TM")
