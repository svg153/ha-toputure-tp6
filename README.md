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
- Uses Home Assistant's Bluetooth stack, so it works with a local adapter **or**
  an ESPHome Bluetooth proxy with **active connections** enabled. On Windows
  Docker Desktop, `yuzi-co/btproxy` works as an ESPHome-compatible proxy.

## Entities

| Platform | Keys |
|---|---|
| Sensor | `speed`, `distance`, `elapsed_time`, `incline`, `energy` (Calories), `heart_rate`, `steps`, `status` |
| Button | `start`, `pause`, `stop` |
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

The integration declares `fitshow-treadmill==0.1.2` in `manifest.json`. The
library is not published on PyPI yet, so Home Assistant cannot fetch it
automatically; install the wheel from the
[`fitshow-treadmill` release](https://github.com/svg153/fitshow-treadmill/releases)
into the same Python environment as Home Assistant before loading the
integration:

```bash
pip install https://github.com/svg153/fitshow-treadmill/releases/download/v0.1.2/fitshow_treadmill-0.1.2-py3-none-any.whl
```

## Options

- **Stride length** (default 0.70 m): used for estimated steps.
- **Body weight** (default 75 kg): sent to the FitShow user profile.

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
