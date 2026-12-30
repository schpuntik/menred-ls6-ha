"""Shared entity base classes."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ControllerCoordinator


class RoomEntity(CoordinatorEntity[ControllerCoordinator]):
    """Entity belonging to one room (loop) of a controller."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ControllerCoordinator, loop: int, key: str) -> None:
        super().__init__(coordinator)
        self.loop = loop
        room = coordinator.rooms[loop]
        self._attr_unique_id = f"{coordinator.entry_id}_{coordinator.slave}_{loop}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{coordinator.entry_id}_{coordinator.slave}_{loop}")},
            name=f"{coordinator.controller_name} {room}",
            manufacturer="Menred",
            model="LS6.2 loop",
            via_device=coordinator.controller_device_id,
        )

    @property
    def room(self) -> dict[str, int]:
        return self.coordinator.data[self.loop]
