# Siegenia AEROTUBE for Home Assistant

[![Validate](https://github.com/ZulusLV/ha-siegenia-aerotube/actions/workflows/validate.yaml/badge.svg)](https://github.com/ZulusLV/ha-siegenia-aerotube/actions/workflows/validate.yaml)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)

> **Unofficial.** This project is not affiliated with, endorsed by or supported by SIEGENIA.
> The protocol was worked out from the unit's own web interface. Use at your own risk.

A local Home Assistant integration for Siegenia AEROTUBE smart units (WRG smart / AZ smart).
It talks to the unit over the same secure WebSocket API that its built-in web interface uses:
`wss://<ip>:443/WebSocket`. No cloud, no app.

## Install

### HACS (recommended)

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/ZulusLV/ha-siegenia-aerotube`, type **Integration**.
2. Search for **Siegenia AEROTUBE** in HACS and download it.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration → Siegenia AEROTUBE**.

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
| `switch.<name>_auto_mode` / `_eco_mode` / `_eco_timer` | `automode`, `ecomode`, `ecotimer` | |
| `number.*` | `automode_maxairflow`, `ecomode_maxairflow`, `automode_co2sensity`, `bathcontrolfanpower` | 0–100 % sliders, under Configuration. The firmware only applies the auto/eco settings when that mode starts, so changing one while its mode is on briefly switches the mode off and on again. |
| `select.*_bath_control_direction_*` | `bathcontrolmodeactive` / `passive` | Configuration |
| `sensor.<name>_temperature` / `_humidity` | `airbase.*.indoor` | |
| `sensor.<name>_fan_power` | `fanpower` | |
| `sensor.*_filter_remaining`, `_operating_hours` | `getDeviceDetails` | Diagnostic |
| `sensor.*_warnings`, `binary_sensor.*_problem` | `warnings` | Diagnostic |
| `binary_sensor.*_paired_unit_*` | `externaldevices` | Online state of the paired AEROTUBE |
| `sensor.*_air_quality` | `airquality` | Disabled by default (reads 0 without the CO₂ option) |

The unit is polled every 15 seconds; you can change this under **Configure**. Unsolicited
`deviceParams` pushes from the unit are applied immediately too.

### Raw services (for experimenting)

- `siegenia_aerotube.set_params` sends any `setDeviceParams` payload, for example `{"fanpower": 40}`.
- `siegenia_aerotube.send_command` sends any command and returns the reply, for example
  `getDeviceParams`. Run it from **Developer tools → Actions** to see the response.

## Verified vs. assumed

The **read** side comes from your unit's actual `getDevice` / `getDeviceParams` / `getDeviceDetails` /
`getDeviceState` output (firmware 1.7.7, type 8).

The **write** payloads have not yet been confirmed on this unit. They follow the documented Siegenia
protocol and use the same field names the unit reports:

- on/off: `{"devicestate": {"deviceactive": true|false}}`
- speed: `{"fanpower": 0..100, "automode": false}`
- direction: `{"fanmode": "IN" | "OUT" | "IN_OUT"}`
- any boolean or number field: `{"<field>": value}`

Test them once with the CLI before relying on automations (see below). If one doesn't behave as
expected, run `watch` and change that setting in the web UI. The diff it prints shows the exact
field and value the unit expects.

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

- SIEGENIA AEROTUBE smart units (several units on one installation), Home Assistant 2025.x–2026.x.

Other SIEGENIA smart devices that use the same WebSocket API (AEROPAC, AEROMAT, window drives)
may partly work but are untested. Reports are welcome in the issues.

## Reporting problems

Open an issue and attach **Settings → Devices & services → Siegenia AEROTUBE → ⋮ → Download diagnostics**.
The download hides the password, username, IP address, serial number, MAC and device name.

## License

MIT, see [LICENSE](LICENSE).
