# Siegenia AEROTUBE for Home Assistant

[![Validate](https://github.com/ZulusLV/ha-siegenia-aerotube/actions/workflows/validate.yaml/badge.svg)](https://github.com/ZulusLV/ha-siegenia-aerotube/actions/workflows/validate.yaml)
[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz/)

> **Unofficial.** This project is not affiliated with, endorsed by or supported by SIEGENIA.
> The protocol was worked out from the unit's own web interface. Use at your own risk.

A local Home Assistant integration for Siegenia AEROTUBE smart units (WRG smart / AZ smart).
It talks to the unit over the same secure WebSocket API that its built-in web interface uses:
`wss://<ip>:443/WebSocket`. No cloud, no app.

## Install

### HACS (recommended)

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ZulusLV&repository=ha-siegenia-aerotube&category=integration)

1. In HACS, search for **Siegenia AEROTUBE** and download it (or use the button above).
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration → Siegenia AEROTUBE**.

### Manual

1. Copy `custom_components/siegenia_aerotube` into your Home Assistant `config/custom_components/` folder.
   You can use the Samba, File editor or SSH add-on for this.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration → Siegenia AEROTUBE**.
4. Enter the IP (`192.168.1.50`), the username (`admin`) and the web-interface password.

Give the unit a fixed IP (a DHCP reservation) in your router so it doesn't move.

## What you get

| Entity | Device field | Notes |
|---|---|---|
| `fan.<name>` | `devicestate.deviceactive`, `fanpower`, `automode` | On/off, speed 0–100 %, presets **auto** and **manual**. Setting a speed switches auto mode off. |
| `select.<name>_air_direction` | `fanmode` | supply (`IN`), exhaust (`OUT`), heat recovery (`IN_OUT`) |
| `time.<name>_eco_timer_start` / `_eco_timer_stop` | `ecomode_start`, `ecomode_end` | Daily eco timer window, under Configuration. The unit only accepts 15-minute steps. |
| `switch.<name>_auto_mode` / `_eco_mode` / `_eco_timer` | `automode`, `ecomode`, `ecotimer` | |
| `number.<name>_auto_mode_max_airflow` / `_eco_mode_max_airflow` | `automode_maxairflow`, `ecomode_maxairflow` | 0–100 % sliders, under Configuration. The firmware only applies these when the mode starts, so changing one while its mode is on briefly switches the mode off and on again. |
| `sensor.*_co2_sensitivity`, `_bath_control_*` | `automode_co2sensity`, `bathcontrol*` | **Read-only**, diagnostic, disabled by default. See below. |
| `sensor.<name>_temperature` / `_humidity` | `airbase.*.indoor` | |
| `sensor.<name>_fan_power` | `fanpower` | |
| `sensor.*_filter_remaining`, `_operating_hours` | `getDeviceDetails` | Diagnostic |
| `sensor.*_warnings`, `binary_sensor.*_problem` | `warnings` | Diagnostic |
| `binary_sensor.*_filter_replacement` | `airfilterremainingterm` | On when the filter's remaining term is at or below the threshold set under **Configure** (default 10 %). |
| `binary_sensor.*_firmware_update` | `firmware_update` | On when the unit reports a firmware update. Install it with the SIEGENIA app; this integration never updates firmware. |
| `binary_sensor.*_paired_unit_*` | `externaldevices` | Online state of the paired AEROTUBE |
| `sensor.*_air_quality` | `airquality` | Disabled by default (reads 0 without the CO₂ option) |

The unit is polled every 15 seconds. Under **Configure** you can change this and the filter warning threshold.
If a unit gets a new IP address or password, use **⋮ → Reconfigure** on it; history and automations are kept.

Unsolicited `deviceParams` pushes from the unit are applied immediately too.

### Raw services (administrators only)

- `siegenia_aerotube.set_params` sends any `setDeviceParams` payload, for example `{"fanpower": 40}`.
- `siegenia_aerotube.send_command` sends any command and returns the reply (passwords and tokens
  masked), for example `getDeviceParams`. Run it from **Developer tools → Actions**.

Both can only be called by Home Assistant administrators. They pass whatever you give them straight
to the unit, so anything beyond the verified writes below is at your own risk.

## Verified writes

Every control this integration offers was checked on real hardware: SIEGENIA AEROTUBE smart
(device type 8, hardware 1.12, firmware 1.7.7), installed in pairs, Home Assistant 2025.x–2026.x.
Each write was made from Home Assistant and its effect checked on the unit and in its web interface.

| Control | Payload sent | Observed effect |
|---|---|---|
| Fan off / on | `{"devicestate": {"deviceactive": false\|true}}` | Unit stops / starts |
| Fan speed | `{"fanpower": 0–100, "automode": false}` | Speed changes; auto mode switches off |
| Preset auto | `{"automode": true}` | Unit returns to automatic control |
| Air direction | `{"fanmode": "IN" \| "OUT" \| "IN_OUT"}` | Supply / exhaust / heat recovery; the paired unit runs the opposite way |
| Auto mode max airflow | `{"automode_maxairflow": 0–100}`, then auto mode off/on | Speed limit in auto mode applies |
| Eco mode | `{"ecomode": true\|false}`; when switching off in auto mode, then auto mode off/on | Fan slows to the eco limit / returns. The firmware keeps the eco speed until a mode restarts, so ending eco mode restarts auto mode. While the eco timer window runs the unit switches eco mode straight back on, so switching it off there is refused with a message: switch the Eco timer off instead. |
| Eco mode max airflow | `{"ecomode_maxairflow": 0–100}`, then eco mode off/on | Eco speed limit applies |
| Eco timer | `{"ecotimer": true\|false}` | Web interface shows the same state. Switching it off while the timer window runs also ends eco mode (as above), because the unit leaves eco mode on otherwise; the fan returns to the auto speed at once. |
| Eco timer start / end | `{"ecomode_start": 0–95}`, `{"ecomode_end": 0–95}` (15-minute steps from midnight, 88 = 22:00) | The app shows the new time; at the start time eco mode switches on by itself and the fan drops to the eco limit |

**Not offered as controls:** CO₂ sensitivity (`automode_co2sensity`) and the bath-control settings
(`bathcontrolfanpower`, `bathcontrolmodeactive`, `bathcontrolmodepassive`). Their effect could not be
observed on the test units (no CO₂ option fitted, no bath-control trigger), so they are read-only
sensors. Reports from units where they can be tested are welcome.

## CLI test tool

On any computer on the same network (needs Python 3.11+ and `pip install aiohttp`):

```bash
python tools/aerotube_cli.py 192.168.1.50 -p YOURPASSWORD dump
python tools/aerotube_cli.py 192.168.1.50 -p YOURPASSWORD set '{"fanpower": 40, "automode": false}'
python tools/aerotube_cli.py 192.168.1.50 -p YOURPASSWORD set '{"fanmode": "OUT"}'
python tools/aerotube_cli.py 192.168.1.50 -p YOURPASSWORD off
python tools/aerotube_cli.py 192.168.1.50 -p YOURPASSWORD on
python tools/aerotube_cli.py 192.168.1.50 -p YOURPASSWORD watch
```

Add `-v` to log every WebSocket frame. The password is masked in the log.

## Automations

See `examples/automations.yaml` for:
- a humidity boost in exhaust mode
- speed that follows an external CO₂ sensor
- a quiet night speed
- switching off while a window is open

## Debug logging

Add this to `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.siegenia_aerotube: debug
```

## Notes

- The unit uses a self-signed certificate. The integration accepts it, so keep the unit on your
  trusted LAN or IoT VLAN.
- The paired unit (`externaldevices`) is controlled through the main unit (`fanmirror: 1`), so
  you only need to add the main one.

## Tested with

- SIEGENIA AEROTUBE smart (type 8, hardware 1.12, firmware 1.7.7), several paired units on one
  installation, Home Assistant 2025.x–2026.x. See [Verified writes](#verified-writes).

Other SIEGENIA smart devices that use the same WebSocket API (AEROPAC, AEROMAT, window drives)
may partly work but are untested. Reports are welcome in the issues.

## Reporting problems

Open an issue and attach **Settings → Devices & services → Siegenia AEROTUBE → ⋮ → Download diagnostics**.
The download hides the password, username, IP address, serial number, MAC and device name.

## Related projects

- [rikbootsman/home-assistant-siegenia-Aeroplus-WRG](https://github.com/rikbootsman/home-assistant-siegenia-Aeroplus-WRG): SIEGENIA Aeroplus WRG.
- [EvotecIT/homeassistant-siegenia](https://github.com/EvotecIT/homeassistant-siegenia): SIEGENIA window controllers (MHS family).

Both use the domain `siegenia`, so they can be installed alongside this one (`siegenia_aerotube`).

## License

MIT, see [LICENSE](LICENSE).
