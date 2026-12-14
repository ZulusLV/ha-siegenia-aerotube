"""Constants for the Siegenia AEROTUBE integration."""
from homeassistant.const import Platform

DOMAIN = "siegenia_aerotube"
MANUFACTURER = "SIEGENIA"

CONF_SCAN_INTERVAL = "scan_interval"
DEFAULT_SCAN_INTERVAL = 15  # seconds
DEFAULT_USERNAME = "admin"
CONF_FILTER_THRESHOLD = "filter_threshold"
DEFAULT_FILTER_THRESHOLD = 10  # % remaining

PLATFORMS = [
    Platform.FAN,
    Platform.SELECT,
    Platform.SWITCH,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.TIME,
]

# "type" field from getDevice
DEVICE_TYPES = {
    8: "AEROTUBE",
}

# fanmode values. IN_OUT = alternating supply/exhaust with heat recovery (WRG).
FAN_MODES = {
    "IN": "supply",
    "OUT": "exhaust",
    "IN_OUT": "heat_recovery",
}

SERVICE_SET_PARAMS = "set_params"
SERVICE_SEND_COMMAND = "send_command"
