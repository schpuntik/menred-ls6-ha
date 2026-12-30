"""Binary sensors: online, heating, relay."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import RoomEntity

# key, name, device class, category, predicate on the raw register value
DESCRIPTIONS = (
    ("online", "Online", BinarySensorDeviceClass.CONNECTIVITY, EntityCategory.DIAGNOSTIC, lambda v: v & 1, "online"),
    ("heating", "Heating", BinarySensorDeviceClass.HEAT, None, lambda v: v & 0x10, "heat"),
    ("relay", "Relay", None, EntityCategory.DIAGNOSTIC, lambda v: v & 0x01, "heat"),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(
        LS6BinarySensor(coordinator, loop, *desc)
        for coordinator in hass.data[DOMAIN][entry.entry_id]["coordinators"]
        for loop in coordinator.rooms
        for desc in DESCRIPTIONS
    )


class LS6BinarySensor(RoomEntity, BinarySensorEntity):
    def __init__(self, coordinator, loop, key, name, device_class, category, predicate, source) -> None:
        super().__init__(coordinator, loop, key)
        self._attr_name = name
        self._attr_device_class = device_class
        self._attr_entity_category = category
        self._predicate = predicate
        self._source = source

    @property
    def is_on(self) -> bool:
        return bool(self._predicate(self.room[self._source]))
