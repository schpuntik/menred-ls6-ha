"""Data coordinator for one LS6.2 controller (one Slave-ID)."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .protocol import (
    LOOP_BLOCK,
    OFF_HEAT,
    OFF_MAX,
    OFF_MEASURED,
    OFF_MODE,
    OFF_ONLINE,
    OFF_POWER,
    OFF_SETPOINT,
    REG_DAY,
    REG_TIME,
    HubError,
    ModbusHub,
    clock_deviates,
    decode_time,
    encode_day,
    encode_time,
    loop_base,
    to_signed,
)

_LOGGER = logging.getLogger(__name__)

KEYS = {
    OFF_POWER: "power",
    OFF_MODE: "mode",
    OFF_SETPOINT: "setpoint",
    OFF_MAX: "max",
    OFF_MEASURED: "measured",
    OFF_ONLINE: "online",
    OFF_HEAT: "heat",
}


class ControllerCoordinator(DataUpdateCoordinator[dict[int, dict[str, int]]]):
    def __init__(
        self,
        hass: HomeAssistant,
        hub: ModbusHub,
        entry_id: str,
        slave: int,
        name: str,
        rooms: dict[int, str],
        scan_interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{slave}",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.hub = hub
        self.entry_id = entry_id
        self.slave = slave
        self.controller_name = name
        self.rooms = rooms  # loop -> room name
        self.clock: tuple[int, int] | None = None  # raw (time, day) registers
        self.last_clock_check = None
        self.last_clock_result: str | None = None

    @property
    def controller_device_id(self) -> tuple[str, str]:
        return (DOMAIN, f"{self.entry_id}_{self.slave}")

    async def _async_update_data(self) -> dict[int, dict[str, int]]:
        data: dict[int, dict[str, int]] = {}
        try:
            for loop in self.rooms:
                regs = await self.hub.read(self.slave, loop_base(loop), LOOP_BLOCK)
                room = {KEYS[i]: regs[i] for i in KEYS}
                room["setpoint"] = to_signed(room["setpoint"])
                room["measured"] = to_signed(room["measured"])
                data[loop] = room
        except HubError as err:
            raise UpdateFailed(f"Slave {self.slave}: {err}") from err
        try:
            self.clock = tuple(await self.hub.read(self.slave, REG_TIME, 2))
        except HubError as err:
            _LOGGER.debug("Slave %s clock read failed: %s", self.slave, err)
            self.clock = None
        return data

    async def async_write(self, loop: int, offset: int, value: int) -> None:
        try:
            await self.hub.write(self.slave, loop_base(loop) + offset, value)
        except HubError as err:
            raise UpdateFailed(f"Slave {self.slave}: {err}") from err
        await self.async_request_refresh()

    async def async_check_clock(self, force: bool = False) -> bool:
        """Compare the controller clock with HA time and rewrite it on deviation.

        Returns True when the check completed (clock was fine or has been corrected).
        """
        now = dt_util.now()
        try:
            time_word, day_word = await self.hub.read(self.slave, REG_TIME, 2)
            deviates = clock_deviates(time_word, day_word, now)
            if force or deviates:
                # Day first, time last: on LS6.2 a day write has been seen to reset the clock to 12:00.
                await self.hub.write(self.slave, REG_DAY, encode_day(now))
                await self.hub.write(self.slave, REG_TIME, encode_time(now))
                new_time, new_day = await self.hub.read(self.slave, REG_TIME, 2)
                result = (
                    f"corrected (was time=0x{time_word:04X} day=0x{day_word:04X}; "
                    f"now time=0x{new_time:04X} day=0x{new_day:04X})"
                )
            else:
                result = "ok"
            ok = True
        except Exception as err:  # noqa: BLE001 - never let the daily task die silently
            result = f"failed: {err}"
            ok = False
        level = logging.INFO if ok else logging.WARNING
        _LOGGER.log(level, "Slave %s clock check at %s: %s", self.slave, now, result)
        self.last_clock_check = now
        self.last_clock_result = result
        self.async_update_listeners()
        return ok
