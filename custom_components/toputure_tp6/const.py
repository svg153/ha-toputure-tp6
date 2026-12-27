"""Constants for the Toputure TP6 integration."""

from __future__ import annotations

DOMAIN = "toputure_tp6"

CONF_STRIDE_LENGTH = "stride_length"
CONF_WEIGHT = "weight"

DEFAULT_STRIDE_LENGTH = 0.70
DEFAULT_WEIGHT = 75
RETRY_SECONDS = 15.0

# BLE names seen on FitShow modules; service UUID matching is the primary path.
FITSHOW_NAME_PREFIXES = ("Toputure", "TP6")
