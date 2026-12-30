"""Button: set the controller clock from Home Assistant time."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import ControllerCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(
        SyncClockButton(coordinator) for coordinator in hass.data[DOMAIN][entry.entry_id]["coordinators"]
    )


class SyncClockButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_name = "Sync clock"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: ControllerCoordinator) -> None:
        self._coordinator = coordinator
        self._attr_unique_id = f"{coordinator.entry_id}_{coordinator.slave}_sync_clock"
        self._attr_device_info = DeviceInfo(identifiers={coordinator.controller_device_id})

    async def async_press(self) -> None:
        await self._coordinator.async_check_clock(force=True)
