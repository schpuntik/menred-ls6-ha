"""Climate entities: one per room."""
from __future__ import annotations

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import RoomEntity
from .protocol import OFF_MODE, OFF_POWER, OFF_SETPOINT

MODES = {0: "automatic", 1: "manual", 2: "temporary", 3: "locking"}
MODE_VALUES = {name: value for value, name in MODES.items()}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(
        LS6Climate(coordinator, loop)
        for coordinator in hass.data[DOMAIN][entry.entry_id]["coordinators"]
        for loop in coordinator.rooms
    )


class LS6Climate(RoomEntity, ClimateEntity):
    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]
    _attr_preset_modes = list(MODES.values())
    _attr_target_temperature_step = 0.5
    _attr_precision = 0.1
    _attr_min_temp = 5
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, coordinator, loop: int) -> None:
        super().__init__(coordinator, loop, "climate")

    @property
    def available(self) -> bool:
        return super().available and self.room["online"] == 1

    @property
    def current_temperature(self) -> float:
        return self.room["measured"] / 10

    @property
    def target_temperature(self) -> float:
        return self.room["setpoint"] / 10

    @property
    def max_temp(self) -> float:
        return self.room["max"] / 10 if self.room["max"] > 0 else 35

    @property
    def hvac_mode(self) -> HVACMode:
        return HVACMode.HEAT if self.room["power"] == 0 else HVACMode.OFF

    @property
    def hvac_action(self) -> HVACAction:
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        return HVACAction.HEATING if self.room["heat"] & 0x10 else HVACAction.IDLE

    @property
    def preset_mode(self) -> str | None:
        return MODES.get(self.room["mode"])

    async def async_set_temperature(self, **kwargs) -> None:
        if (temp := kwargs.get(ATTR_TEMPERATURE)) is not None:
            await self.coordinator.async_write(self.loop, OFF_SETPOINT, round(temp * 10))

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        await self.coordinator.async_write(
            self.loop, OFF_POWER, 0 if hvac_mode == HVACMode.HEAT else 1
        )

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        await self.coordinator.async_write(self.loop, OFF_MODE, MODE_VALUES[preset_mode])
