import logging
from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACMode
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

_LOGGER = logging.getLogger(__name__)

async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    if discovery_info is None:
        return
    async_add_entities([Fht8vClimate(hass, discovery_info)])


class Fht8vClimate(ClimateEntity):
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE
    _attr_target_temp_step = 0.5

    def __init__(self, hass: HomeAssistant, cfg: dict) -> None:
        self.hass = hass
        self._attr_name = cfg["name"]
        self._temp_entity = cfg["temp_sensor"]
        self._valve_entity = cfg["valve_number"]
        self._attr_hvac_mode = HVACMode.HEAT
        self._attr_target_temperature = 21.0
        self._attr_current_temperature = None
        self._integral = 0.0
        self._last_valve = 0.0

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        self._attr_hvac_mode = hvac_mode
        if hvac_mode == HVACMode.OFF:
            self._integral = 0.0
            await self._set_valve(0.0)
        self.async_write_ha_state()

    async def async_set_temperature(self, **kwargs) -> None:
        if ATTR_TEMPERATURE in kwargs and kwargs[ATTR_TEMPERATURE] is not None:
            self._attr_target_temperature = float(kwargs[ATTR_TEMPERATURE])
        self.async_write_ha_state()

    async def _set_valve(self, pos: float) -> None:
        self._last_valve = pos
        await self.hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": self._valve_entity, "value": pos},
            blocking=False,
        )

//-------------

from datetime import timedelta
from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.components.climate.const import (
    PRESET_AWAY,
    PRESET_BOOST,
    PRESET_COMFORT,
    PRESET_ECO,
    PRESET_NONE,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_call_later

from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACMode
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType


class Fht8vClimate(ClimateEntity):
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = 5.0
    _attr_max_temp = 30.0
    _attr_target_temp_step = 0.5

    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_preset_modes = [
        PRESET_NONE,
        PRESET_COMFORT,
        PRESET_ECO,
        PRESET_AWAY,
        PRESET_BOOST,
    ]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
    )

    def __init__(self, hass: HomeAssistant, cfg: dict[str, Any]) -> None:
        self.hass = hass
        self._attr_name = cfg["name"]
        self._valve_entity = cfg["valve_number"]
        self._max_valve = float(cfg.get("max_valve", 80.0))

        self._attr_hvac_mode = HVACMode.HEAT
        self._attr_preset_mode = PRESET_NONE
        self._attr_current_temperature: float | None = None
        self._attr_target_temperature = float(cfg.get("target_temp", 21.0))

        # Merkwerte für Presets (können später auch konfigurierbar gemacht werden)
        self._preset_temps: dict[str, float] = {
            PRESET_COMFORT: 21.5,
            PRESET_ECO: 18.5,
            PRESET_AWAY: 16.0,
        }
        self._manual_target_temp = self._attr_target_temperature
        self._integral = 0.0
        self._cancel_boost_timer = None

    def _clamp_temp(self, temp: float) -> float:
        return max(self._attr_min_temp, min(self._attr_max_temp, temp))

    def _cancel_boost(self) -> None:
        if self._cancel_boost_timer is not None:
            self._cancel_boost_timer()
            self._cancel_boost_timer = None

    async def _set_valve_position(self, value: float) -> None:
        clamped = max(0.0, min(self._max_valve, value))
        await self.hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": self._valve_entity, "value": round(clamped, 1)},
            blocking=False,
        )

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode not in self._attr_hvac_modes:
            return

        self._attr_hvac_mode = hvac_mode

        if hvac_mode == HVACMode.OFF:
            self._cancel_boost()
            self._integral = 0.0
            await self._set_valve_position(0.0)
        elif hvac_mode == HVACMode.HEAT:
            # Falls gerade Boost aktiv war, beim Wiederanschalten sauber starten
            if self._attr_preset_mode == PRESET_BOOST:
                await self.async_set_preset_mode(PRESET_NONE)
            else:
                await self._recalculate_and_apply()

        self.async_write_ha_state()

    async def async_set_temperature(self, **kwargs: Any) -> None:
        # Optionaler Moduswechsel, falls im Service-Call mitgegeben
        if "hvac_mode" in kwargs and kwargs["hvac_mode"] is not None:
            await self.async_set_hvac_mode(HVACMode(kwargs["hvac_mode"]))

        if ATTR_TEMPERATURE in kwargs and kwargs[ATTR_TEMPERATURE] is not None:
            new_temp = self._clamp_temp(float(kwargs[ATTR_TEMPERATURE]))
            self._attr_target_temperature = new_temp

            # Wenn manuell verstellt wird, von BOOST/festen Presets ggf. auf NONE wechseln
            if self._attr_preset_mode == PRESET_BOOST:
                self._cancel_boost()
            if self._attr_preset_mode in (PRESET_BOOST, PRESET_COMFORT, PRESET_ECO, PRESET_AWAY):
                self._attr_preset_mode = PRESET_NONE
            self._manual_target_temp = new_temp

            if self._attr_hvac_mode == HVACMode.HEAT:
                await self._recalculate_and_apply()

        self.async_write_ha_state()

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if preset_mode not in self._attr_preset_modes:
            return

        self._attr_preset_mode = preset_mode

        if preset_mode == PRESET_BOOST:
            # Direkte Ventilöffnung (gedeckelt auf max_valve) für z. B. 15 Minuten
            self._cancel_boost()
            if self._attr_hvac_mode == HVACMode.HEAT:
                await self._set_valve_position(self._max_valve)
            self._cancel_boost_timer = async_call_later(
                self.hass,
                timedelta(minutes=15),
                self._async_end_boost,
            )
        else:
            self._cancel_boost()
            if preset_mode in self._preset_temps:
                self._attr_target_temperature = self._clamp_temp(
                    self._preset_temps[preset_mode]
                )
            elif preset_mode == PRESET_NONE:
                self._attr_target_temperature = self._clamp_temp(
                    self._manual_target_temp
                )

            if self._attr_hvac_mode == HVACMode.HEAT:
                await self._recalculate_and_apply()

        self.async_write_ha_state()

    async def _async_end_boost(self, _now: Any) -> None:
        self._cancel_boost_timer = None
        if self._attr_preset_mode == PRESET_BOOST:
            await self.async_set_preset_mode(PRESET_NONE)

    async def _recalculate_and_apply(self) -> None:
        # Hier greift dein PI-Regler (aus _attr_current_temperature und _attr_target_temperature)
        # und ruft bei Bedarf _set_valve_position(...) auf.
        pass