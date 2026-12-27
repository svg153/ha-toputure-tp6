"""Static validation of the custom component (no Home Assistant install needed)."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "toputure_tp6"


def fail(message: str) -> None:
    print(f"ERROR: {message}")
    sys.exit(1)


def main() -> None:
    manifest = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("domain") != "toputure_tp6":
        fail("manifest domain must be toputure_tp6")
    for required in (
        "name",
        "codeowners",
        "config_flow",
        "documentation",
        "iot_class",
        "version",
    ):
        if required not in manifest:
            fail(f"manifest missing {required}")
    strings = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
    en = json.loads(
        (COMPONENT / "translations" / "en.json").read_text(encoding="utf-8")
    )
    if strings != en:
        fail("strings.json and translations/en.json differ")
    source = (COMPONENT / "sensor.py").read_text(encoding="utf-8")
    keys = re.findall(r'key="([a-z_]+)"', source)
    sensor_strings = strings["entity"]["sensor"]
    for key in keys:
        if key not in sensor_strings:
            fail(f"sensor key {key} missing from strings.json")
    required_exceptions = {
        "not_connected",
        "not_running",
        "no_acknowledgement",
        "command_rejected",
        "unknown_error",
    }
    missing = required_exceptions - set(strings["exceptions"])
    if missing:
        fail(f"missing exception translations: {missing}")
    print("validation ok")


if __name__ == "__main__":
    main()
