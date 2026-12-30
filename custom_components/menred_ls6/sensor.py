"""Sensors: room temperature, maximum setpoint, clock."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import ControllerCoordinator
from .entity import RoomEntity
from .protocol import bcd_decode, decode_time


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinators = hass.data[DOMAIN][entry.entry_id]["coordinators"]
    async_add_entities(
        [TemperatureSensor(c, loop) for c in coordinators for loop in c.rooms]
        + [MaxSetpointSensor(c, loop) for c in coordinators for loop in c.rooms]
        + [ClockCheckSensor(c) for c in coordinators]
        + [ControllerClockSensor(c) for c in coordinators]
    )


class TemperatureSensor(RoomEntity, SensorEntity):
    """Measured room temperature, usable in automations and statistics."""

    _attr_name = "Temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator, loop: int) -> None:
        super().__init__(coordinator, loop, "temperature")

    @property
    def available(self) -> bool:
        return super().available and self.room["online"] == 1

    @property
    def native_value(self) -> float:
        return self.room["measured"] / 10


class MaxSetpointSensor(RoomEntity, SensorEntity):
    _attr_name = "Max setpoint"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, loop: int) -> None:
        super().__init__(coordinator, loop, "max")

    @property
    def native_value(self) -> float:
        return self.room["max"] / 10


class ClockCheckSensor(CoordinatorEntity[ControllerCoordinator], SensorEntity):
    """When the daily clock check last ran and what it found."""

    _attr_has_entity_name = True
    _attr_name = "Last clock check"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: ControllerCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry_id}_{coordinator.slave}_clock_check"
        self._attr_device_info = DeviceInfo(identifiers={coordinator.controller_device_id})

    @property
    def native_value(self):
        return self.coordinator.last_clock_check

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        return {"result": self.coordinator.last_clock_result}


class ControllerClockSensor(CoordinatorEntity[ControllerCoordinator], SensorEntity):
    """Time and day as currently stored in the controller (registers 2 and 3)."""

    _attr_has_entity_name = True
    _attr_name = "Controller clock"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:clock-outline"

    def __init__(self, coordinator: ControllerCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry_id}_{coordinator.slave}_clock"
        self._attr_device_info = DeviceInfo(identifiers={coordinator.controller_device_id})

    @property
    def native_value(self) -> str | None:
        if self.coordinator.clock is None:
            return None
        minutes = decode_time(self.coordinator.clock[0])
        return None if minutes is None else f"{minutes // 60:02d}:{minutes % 60:02d}"

    @property
    def extra_state_attributes(self) -> dict[str, str | int | None]:
        if self.coordinator.clock is None:
            return {}
        time_word, day_word = self.coordinator.clock
        minutes = decode_time(time_word)
        delta = None
        if minutes is not None:
            now = dt_util.now()
            diff = abs(minutes - (now.hour * 60 + now.minute))
            delta = min(diff, 1440 - diff)
        return {
            "day": bcd_decode(day_word),
            "raw_time": f"0x{time_word:04X}",
            "raw_day": f"0x{day_word:04X}",
            "deviation_minutes": delta,
        }
