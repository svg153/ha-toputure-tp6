# Toputure TP6 Treadmill — Home Assistant

Home Assistant custom integration for FitShow/FTMS treadmills, built on the
[`fitshow-treadmill`](https://github.com/svg153/fitshow-treadmill) library.
Tested with a **Toputure TP6** (`FITSHOW FS-BT-C1`, firmware `V2.6.3`).

> **Safety:** start the belt only with the red safety key inserted and a person
> next to the treadmill. Do not automate start from voice, schedules or agents.
> The integration exposes `start` because it mirrors the hardware, but any
> dashboard/automation using it should require explicit human confirmation.

## Features

- Bluetooth discovery of devices advertising FTMS (`0x1826`) or FitShow
  (`0xFFF0` / `0xFFE0`), plus manual selection from all named BLE devices.
- Reads FitShow workout frames and FTMS notifications: speed, distance (metres
  from FitShow), elapsed time, incline, calories, heart rate and status.
- **Distance** is taken from the FitShow status frame because the TP6 keeps
  FTMS Total Distance at `0`. **Steps** are reported by the treadmill when it
  provides a real count; otherwise they are estimated from `distance / stride`
  (`source: estimated`) because the TP6 reports no step count.
- Controls: `start`, `pause`, `stop` buttons and target speed number (the range
  is reported by the treadmill: 1.0–12.0 km/h on the TP6; FitShow only applies
  target speed while the belt is running).
- Status enum includes `safety_key` (belt will not start without the key).
- Bluetooth connection switch to release the belt for the vendor app.
- Diagnostic `connected` binary sensor and manual `reconnect` button (pattern
  inspired by mcdax/hass-walkingpad and FloF317/ha-merach-treadmill).
- Uses Home Assistant's Bluetooth stack, so it works with a local adapter **or**
  an ESPHome Bluetooth proxy with **active connections** enabled. On Windows
  Docker Desktop, `yuzi-co/btproxy` works as an ESPHome-compatible proxy.

## Entities

| Platform | Keys |
|---|---|
| Sensor | `speed`, `distance`, `elapsed_time`, `incline`, `energy` (Calories), `heart_rate`, `steps`, `status` |
| Binary sensor | `connected` (diagnostic connectivity) |
| Button | `start`, `pause`, `stop`, `reconnect` (diagnostic) |
| Number | `target_speed` |
| Switch | `connection` (Bluetooth connection, on/off) |

Entity IDs follow the device name, e.g. `sensor.<name>_speed`,
`number.<name>_target_speed`, `button.<name>_start`.

## Install (HACS custom repository)

1. HACS → ⋮ → *Custom repositories* → add
   `https://github.com/svg153/ha-toputure-tp6` as type **Integration**.
2. Download **Toputure TP6 Treadmill** and restart Home Assistant.
3. Make sure the treadmill is on, not connected to a phone app, and visible to
   an active Bluetooth adapter/proxy.
4. Home Assistant discovers it automatically, or add it from
   *Settings → Devices & services → Add integration*.

The integration bundles a copy of the MIT-licensed `fitshow-treadmill`
runtime (v0.1.2) under `custom_components/toputure_tp6/_vendor/`, so
`manifest.json` declares no external requirements and Home Assistant never
fetches a package from PyPI. The standalone library, simulator and CLI remain
in [`fitshow-treadmill`](https://github.com/svg153/fitshow-treadmill).

## Options

- **Stride length** (default 0.70 m): used for estimated steps.
- **Body weight** (default 75 kg): sent to the FitShow user profile.

## Prior art, differences and credits

Independent MIT implementation for Toputure TP6 / FitShow `FS-BT-C1`; no code
is copied from projects without a permissive license.

- [mutonby/walkpad](https://github.com/mutonby/walkpad) (MIT): inspiration for
  the companion dashboard's gamification. It talks BLE directly and targets
  KingSmith/FTMS, not FitShow; it cannot share the treadmill with Home Assistant.
- [mcdax/hass-walkingpad](https://github.com/mcdax/hass-walkingpad) (MIT):
  Home Assistant integration for WalkingPad (FTMS, WiLink, Sperax). We adopted
  its diagnostic pattern (connectivity binary sensor + manual Reconnect
  button); its protocol set does not cover FitShow or the TP6.
- [FloF317/ha-merach-treadmill](https://github.com/FloF317/ha-merach-treadmill)
  (MIT): independent FitShow integration for Merach. We adopted the
  connectivity sensor idea; our TP6 integration reads real distance from
  FitShow frames instead of integrating counters and uses FitShow `0x53` control.
- [dwyschka/treadmill_hacs](https://github.com/dwyschka/treadmill_hacs):
  no license file, so it cannot be reused or redistributed. Only early public
  FitShow observations were used as background; no code comes from it.
- [dudanov/hassio-ftms](https://github.com/dudanov/hassio-ftms) (Apache-2.0):
  generic FTMS integration, reference for standard FTMS behavior. On the TP6
  FTMS Total Distance and step extension stay at 0, hence the FitShow parsing.
- [cagnulein/qdomyos-zwift](https://github.com/cagnulein/qdomyos-zwift)
  (GPL-3.0): reference for community FitShow knowledge (status codes including
  safety key `6`); no GPL code is included.
- [ph4r05/ph4-walkingpad](https://github.com/ph4r05/ph4-walkingpad) (MIT):
  related KingSmith WiLink controller; protocol not compatible with FitShow.

## Development

```bash
python -m pip install ruff
ruff check .
python scripts/validate.py
python -m compileall custom_components
```

Live testing requires Home Assistant with Bluetooth access and a treadmill.
The protocol/library logic is tested in the
[`fitshow-treadmill`](https://github.com/svg153/fitshow-treadmill) repository.

## License

MIT — see [LICENSE](LICENSE). Protocol semantics are based on the public FTMS
specification and on observations of the FitShow protocol; no code was copied
from unlicensed or GPL third-party integrations.

[![CI](https://github.com/svg153/ha-toputure-tp6/actions/workflows/ci.yml/badge.svg)](https://github.com/svg153/ha-toputure-tp6/actions/workflows/ci.yml)

## Architecture

```mermaid
flowchart LR
  T[TP6 treadmill] -->|FitShow + FTMS| I[ha-toputure-tp6 integration]
  I --> S[Home Assistant sensors/controls]
```
