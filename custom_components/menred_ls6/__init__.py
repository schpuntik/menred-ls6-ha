"""Menred LS6.2 thermostat controller integration."""
from __future__ import annotations

import asyncio

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.event import async_track_time_change

from .const import (
    CLOCK_CHECK_HOUR,
    CLOCK_RETRIES,
    CLOCK_RETRY_DELAY,
    CONF_CONTROLLERS,
    CONF_FRAMING,
    CONF_NAME,
    CONF_ROOMS,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    CONF_SLAVE,
    DOMAIN,
)
from .coordinator import ControllerCoordinator
from .protocol import ModbusHub

PLATFORMS = ["climate", "sensor", "binary_sensor", "button"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hub = ModbusHub(entry.data["host"], entry.data["port"], entry.data[CONF_FRAMING])
    registry = dr.async_get(hass)
    coordinators: list[ControllerCoordinator] = []

    for ctrl in entry.data[CONF_CONTROLLERS]:
        rooms = {int(loop): name for loop, name in ctrl[CONF_ROOMS].items()}
        coordinator = ControllerCoordinator(
            hass, hub, entry.entry_id, ctrl[CONF_SLAVE], ctrl[CONF_NAME], rooms,
            entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )
        registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={coordinator.controller_device_id},
            name=ctrl[CONF_NAME],
            manufacturer="Menred",
            model="LS6.2",
            serial_number=f"Slave {ctrl[CONF_SLAVE]}",
        )
        await coordinator.async_config_entry_first_refresh()
        coordinators.append(coordinator)

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {"hub": hub, "coordinators": coordinators}

    async def _check_with_retry(coordinator: ControllerCoordinator) -> None:
        for attempt in range(CLOCK_RETRIES + 1):
            if await coordinator.async_check_clock():
                return
            if attempt < CLOCK_RETRIES:
                await asyncio.sleep(CLOCK_RETRY_DELAY)

    @callback
    def _daily_clock_check(_now) -> None:
        for coordinator in coordinators:
            entry.async_create_background_task(
                hass, _check_with_retry(coordinator), f"{DOMAIN}_clock_{coordinator.slave}"
            )

    entry.async_on_unload(
        async_track_time_change(hass, _daily_clock_check, hour=CLOCK_CHECK_HOUR, minute=0, second=0)
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await hass.data[DOMAIN].pop(entry.entry_id)["hub"].close()
    return unloaded
