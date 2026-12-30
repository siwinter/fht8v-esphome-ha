# Changelog:
# 21.12.26 : Loggings eingefügt, 
#            self._last_preset_mode eingefügt, um nach boost in vorherigen preset zu wechseln 
#
#
import logging
from datetime import datetime, timedelta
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
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import (
    EventStateChangedData,
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.util import dt as dt_util

_LOGGER = logging.getLogger(__name__)

async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Erstellt eine Fht8vClimate-Entität aus der Raumkonfiguration."""
    if discovery_info is None:
        return
    async_add_entities([Fht8vClimate(hass, discovery_info)])


class Fht8vClimate(ClimateEntity):
    """PI-gesteuerte Climate-Entität für FHT8V-Ventile über eine number-Entität."""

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
        """Initialisiert Reglerparameter, Zustände und interne Puffer."""
        self.hass = hass
        self._attr_name: str = cfg["name"]
        self._temp_entity: str = cfg["temp_sensor"]
        self._valve_entity: str = cfg["valve_number"]

        # PI- und Ventilparameter
        self._kp: float = float(cfg.get("kp", 25.0))
        self._ki: float = float(cfg.get("ki", 0.25))
        self._min_valve: float = 0.0
        self._max_valve: float = float(cfg.get("max_valve", 80.0))
        self._deadband: float = float(cfg.get("deadband", 0.15))
        self._min_valve_step: float = float(cfg.get("min_valve_step", 2.0))
        self._fallback_valve: float = float(cfg.get("fallback_valve", 0.0))

        # Zeitsteuerung & Sensorüberwachung
        self._control_interval = timedelta(seconds=float(cfg.get("interval_s", 118.0)))
        self._sensor_timeout = timedelta(
            minutes=float(cfg.get("sensor_timeout_minutes", 20.0))
        )
        self._boost_duration = timedelta(
            minutes=float(cfg.get("boost_minutes", 15.0))
        )

        # Climate-Zustände
        self._attr_hvac_mode = HVACMode.HEAT
        self._attr_preset_mode = PRESET_NONE
        self._attr_current_temperature: float | None = None
        self._attr_target_temperature = self._clamp_temp(
            float(cfg.get("target_temp", 21.0))
        )

        # Preset-Zieltemperaturen & manueller Merkwert
        self._preset_temps: dict[str, float] = {
            PRESET_COMFORT: self._clamp_temp(float(cfg.get("comfort_temp", 21.5))),
            PRESET_ECO: self._clamp_temp(float(cfg.get("eco_temp", 18.5))),
            PRESET_AWAY: self._clamp_temp(float(cfg.get("away_temp", 16.0))),
        }
        self._manual_target_temp = self._attr_target_temperature

        # Regler- und Sensorzustand
        self._integral: float = 0.0
        self._last_error: float = 0.0
        self._last_valve_position: float = 0.0
        self._last_sent_valve: float | None = None
        self._last_calc_time: datetime | None = None

        self._sensor_available: bool = False
        self._last_valid_temp_time: datetime | None = None

        self._last_preset_mode = PRESET_NONE

        # Listener- und Timer-Handles
        self._unsub_state: CALLBACK_TYPE | None = None
        self._unsub_timer: CALLBACK_TYPE | None = None
        self._cancel_boost_timer: CALLBACK_TYPE | None = None

    def _clamp_temp(self, temp: float) -> float:
        return max(self._attr_min_temp, min(self._attr_max_temp, temp))

    def _clamp_valve(self, value: float) -> float:
        return max(self._min_valve, min(self._max_valve, value))

    def _cancel_boost(self) -> None:
        if self._cancel_boost_timer is not None:
            self._cancel_boost_timer()
            self._cancel_boost_timer = None

    def _is_sensor_stale(self) -> bool:
        """True, wenn kein frischer Sensorwert vorliegt und das Timeout abgelaufen ist."""
        if self._sensor_available and self._attr_current_temperature is not None:
            return False
        if self._last_valid_temp_time is None:
            return True
        return (dt_util.utcnow() - self._last_valid_temp_time) > self._sensor_timeout

    def _current_control_state(self) -> str:
        """Liefert den aktuellen Reglerstatus für Diagnose und Automatisierungen."""
        if self._attr_hvac_mode == HVACMode.OFF:
            return "off"
        if self._attr_preset_mode == PRESET_BOOST:
            return "boost"
        if not self._sensor_available or self._attr_current_temperature is None:
            return "sensor_fallback" if self._is_sensor_stale() else "sensor_waiting"
        return "active"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Stellt Diagnosewerte der Regelung als Zustandsattribute bereit."""
        return {
            "control_state": self._current_control_state(),
            "sensor_available": self._sensor_available,
            "error": round(self._last_error, 2),
            "integral": round(self._integral, 2),
            "valve_position": round(self._last_valve_position, 1),
        }

    async def async_added_to_hass(self) -> None:
        """Startet Sensor-Beobachtung und Regeltakt beim Aktivieren der Entität."""
        await super().async_added_to_hass()

        initial_state = self.hass.states.get(self._temp_entity)
        self._update_temp_from_state(initial_state.state if initial_state else None)

        self._unsub_state = async_track_state_change_event(
            self.hass,
            [self._temp_entity],
            self._async_temp_changed,
        )
        self._unsub_timer = async_track_time_interval(
            self.hass,
            self._async_control_tick,
            self._control_interval,
        )

        self.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        """Räumt Listener und aktive Boost-Timer beim Entfernen sauber ab."""
        self._cancel_boost()
        if self._unsub_state is not None:
            self._unsub_state()
            self._unsub_state = None
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None
        await super().async_will_remove_from_hass()

    def _update_temp_from_state(self, raw_state: str | None) -> bool:
        """Prüft und übernimmt einen neuen Sensorwert."""
        if raw_state is None or raw_state in ("unknown", "unavailable"):
            self._sensor_available = False
            return False
        try:
            self._attr_current_temperature = float(raw_state)
            self._sensor_available = True
            self._last_valid_temp_time = dt_util.utcnow()
            return True
        except ValueError:
            self._sensor_available = False
            return False

    @callback
    async def _async_temp_changed(self, event: Event[EventStateChangedData]) -> None:
        """Reagiert auf Zustandsänderungen des Raum-Temperatursensors."""
        new_state = event.data.get("new_state")
        if new_state is None:
            self._sensor_available = False
            self.async_write_ha_state()
            return

        self._update_temp_from_state(new_state.state)
        self.async_write_ha_state()

    async def _async_control_tick(self, now: datetime) -> None:
        """Führt im festen Intervall den Regelschritt aus."""
        if self._last_calc_time is None:
            dt_minutes = self._control_interval.total_seconds() / 60.0
        else:
            dt_minutes = max(
                (now - self._last_calc_time).total_seconds() / 60.0,
                0.01,
            )
        self._last_calc_time = now

        if self._attr_hvac_mode == HVACMode.HEAT:
            await self._recalculate_and_apply(dt_minutes)

    async def _set_valve_position(
        self,
        value: float,
        *,
        force: bool = False,
    ) -> bool:
        """Sendet die Ventilposition an number.set_value bei spürbarer Änderung."""
        target = round(self._clamp_valve(value), 1)

        should_send = (
            force
            or self._last_sent_valve is None
            or (target == self._min_valve and self._last_sent_valve != self._min_valve)
            or abs(target - self._last_sent_valve) >= self._min_valve_step
        )

        if not should_send:
            return False

        self._last_sent_valve = target
        self._last_valve_position = target

        _LOGGER.info("[%s] set Valve position %.1f", self._attr_name, target)
        await self.hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": self._valve_entity, "value": target},
            blocking=False,
        )
        return True

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Wechselt zwischen Heizbetrieb (HEAT) und Aus (OFF)."""
        if hvac_mode not in self._attr_hvac_modes:
            return

        self._attr_hvac_mode = hvac_mode

        if hvac_mode == HVACMode.OFF:
            self._cancel_boost()
            self._integral = 0.0
            self._last_error = 0.0
            await self._set_valve_position(self._min_valve, force=True)
        elif hvac_mode == HVACMode.HEAT:
            if self._attr_preset_mode == PRESET_BOOST:
                await self.async_set_preset_mode(PRESET_NONE)
            else:
                await self._recalculate_and_apply()

        self.async_write_ha_state()

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Setzt die Zieltemperatur und passt den Preset-Modus ggf. an."""
        if "hvac_mode" in kwargs and kwargs["hvac_mode"] is not None:
            await self.async_set_hvac_mode(HVACMode(kwargs["hvac_mode"]))

        if ATTR_TEMPERATURE in kwargs and kwargs[ATTR_TEMPERATURE] is not None:
            new_temp = self._clamp_temp(float(kwargs[ATTR_TEMPERATURE]))
            self._attr_target_temperature = new_temp

            if self._attr_preset_mode == PRESET_BOOST:
                self._cancel_boost()
            if self._attr_preset_mode in (
                PRESET_BOOST,
                PRESET_COMFORT,
                PRESET_ECO,
                PRESET_AWAY,
            ):
                self._attr_preset_mode = PRESET_NONE

            self._manual_target_temp = new_temp

            if self._attr_hvac_mode == HVACMode.HEAT:
                await self._recalculate_and_apply()

        self.async_write_ha_state()

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Aktiviert ein Preset (comfort, eco, away, boost oder none)."""
        if preset_mode not in self._attr_preset_modes:
            return

        self._last_preset_mode = self._attr_preset_mode
        self._attr_preset_mode = preset_mode

        if preset_mode == PRESET_BOOST:
            self._cancel_boost()
            if self._attr_hvac_mode == HVACMode.HEAT:
                await self._set_valve_position(self._max_valve, force=True)
            self._cancel_boost_timer = async_call_later(
                self.hass,
                self._boost_duration,
                self._async_end_boost,
            )
        else:
            self._cancel_boost()
            if preset_mode in self._preset_temps:
                self._attr_target_temperature = self._preset_temps[preset_mode]
            elif preset_mode == PRESET_NONE:
                self._attr_target_temperature = self._manual_target_temp

            if self._attr_hvac_mode == HVACMode.HEAT:
                await self._recalculate_and_apply()

        self.async_write_ha_state()

    async def _async_end_boost(self, _now: Any) -> None:
        """Beendet den Boost-Modus nach Ablauf der Boost-Dauer."""
        self._cancel_boost_timer = None
        if self._attr_preset_mode == PRESET_BOOST:
            await self.async_set_preset_mode(self._last_preset_mode)
            self._last_preset_mode = PRESET_NONE

    async def _recalculate_and_apply(self, dt_minutes: float = 2.0) -> None:
        """Führt den PI-Regelschritt mit Totband, Begrenzung und Anti-Windup aus."""
        if self._attr_hvac_mode != HVACMode.HEAT:
            return
        if self._attr_preset_mode == PRESET_BOOST:
            return

        # Sensorausfall behandeln: kurzzeitig halten, nach Timeout auf Fallback gehen
        if not self._sensor_available or self._attr_current_temperature is None:
            if self._is_sensor_stale():
                await self._set_valve_position(self._fallback_valve)
            self.async_write_ha_state()
            return

        error = self._attr_target_temperature - self._attr_current_temperature
        if abs(error) < self._deadband:
            error = 0.0

        self._last_error = error

        candidate_integral = self._integral + (self._ki * error * dt_minutes)
        raw_output = (self._kp * error) + candidate_integral

        hits_max = raw_output > self._max_valve and candidate_integral > self._integral
        hits_min = raw_output < self._min_valve and candidate_integral < self._integral

        if not (hits_max or hits_min):
            self._integral = candidate_integral

        final_output = self._clamp_valve((self._kp * error) + self._integral)
        await self._set_valve_position(final_output)
        self.async_write_ha_state()