import voluptuous as vol

from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.discovery import async_load_platform
from homeassistant.helpers.typing import ConfigType

DOMAIN = "fht8v_climate"

CONF_TEMP_SENSOR = "temp_sensor"
CONF_VALVE_NUMBER = "valve_number"
CONF_TARGET_TEMP = "target_temp"
CONF_KP = "kp"
CONF_KI = "ki"
CONF_MAX_VALVE = "max_valve"
CONF_DEADBAND = "deadband"
CONF_MIN_VALVE_STEP = "min_valve_step"
CONF_FALLBACK_VALVE = "fallback_valve"
CONF_INTERVAL_S = "interval_s"
CONF_SENSOR_TIMEOUT_MINUTES = "sensor_timeout_minutes"
CONF_BOOST_MINUTES = "boost_minutes"
CONF_COMFORT_TEMP = "comfort_temp"
CONF_ECO_TEMP = "eco_temp"
CONF_AWAY_TEMP = "away_temp"

ROOM_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): cv.string,
        vol.Required(CONF_TEMP_SENSOR): cv.entity_id,
        vol.Required(CONF_VALVE_NUMBER): cv.entity_id,
        vol.Optional(CONF_TARGET_TEMP, default=21.0): vol.Coerce(float),
        vol.Optional(CONF_KP, default=25.0): vol.Coerce(float),
        vol.Optional(CONF_KI, default=0.25): vol.Coerce(float),
        vol.Optional(CONF_MAX_VALVE, default=80.0): vol.Coerce(float),
        vol.Optional(CONF_DEADBAND, default=0.15): vol.Coerce(float),
        vol.Optional(CONF_MIN_VALVE_STEP, default=2.0): vol.Coerce(float),
        vol.Optional(CONF_FALLBACK_VALVE, default=0.0): vol.Coerce(float),
        vol.Optional(CONF_INTERVAL_S, default=118.0): vol.Coerce(float),
        vol.Optional(CONF_SENSOR_TIMEOUT_MINUTES, default=20.0): vol.Coerce(float),
        vol.Optional(CONF_BOOST_MINUTES, default=15.0): vol.Coerce(float),
        vol.Optional(CONF_COMFORT_TEMP, default=21.5): vol.Coerce(float),
        vol.Optional(CONF_ECO_TEMP, default=18.5): vol.Coerce(float),
        vol.Optional(CONF_AWAY_TEMP, default=16.0): vol.Coerce(float),
    }
)

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.All(cv.ensure_list, [ROOM_SCHEMA]),
    },
    extra=vol.ALLOW_EXTRA,
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Lädt die Climate-Plattform für jeden konfigurierten Raum."""
    if DOMAIN not in config:
        return True

    for room_cfg in config[DOMAIN]:
        hass.async_create_task(
            async_load_platform(hass, CLIMATE_DOMAIN, DOMAIN, room_cfg, config)
        )

    return True