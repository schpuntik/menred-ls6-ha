"""Menred LS6.2 register map and Modbus transport (independent of Home Assistant)."""
from __future__ import annotations

import asyncio
import inspect
from datetime import datetime

from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ModbusException
from pymodbus.framer import FramerType

FRAMING_MODBUS_TCP = "modbus_tcp"  # gateway converts Modbus TCP <-> RTU
FRAMING_RTU_OVER_TCP = "rtu_over_tcp"  # transparent serial-over-TCP bridge

LOOPS = 6  # LS6.2 supports 6 thermostats
REG_VERSION = 1
REG_TIME = 2
REG_DAY = 3

# Offsets inside a loop block (7 registers, loop 1 starts at address 4)
OFF_POWER, OFF_MODE, OFF_SETPOINT, OFF_MAX, OFF_MEASURED, OFF_ONLINE, OFF_HEAT = range(7)
LOOP_BLOCK = 7


def loop_base(loop: int) -> int:
    """Address of the 'power status' register of a loop (1-based)."""
    return 4 + LOOP_BLOCK * (loop - 1)


def to_signed(value: int) -> int:
    return value - 0x10000 if value > 0x7FFF else value


def bcd_encode(value: int) -> int:
    return int(f"{value:02d}", 16)


def bcd_decode(value: int) -> int | None:
    hi, lo = value >> 4, value & 0xF
    return hi * 10 + lo if hi <= 9 and lo <= 9 else None


def encode_time(now: datetime) -> int:
    return (bcd_encode(now.hour) << 8) | bcd_encode(now.minute)


def decode_time(word: int) -> int | None:
    """Return minutes since midnight or None if the word is not valid BCD HHMM."""
    hours, minutes = bcd_decode(word >> 8), bcd_decode(word & 0xFF)
    if hours is None or minutes is None or hours > 23 or minutes > 59:
        return None
    return hours * 60 + minutes


def encode_day(now: datetime) -> int:
    """Day register: weekday Mon=0 .. Sun=6 (confirmed on a device: Sunday reads 6, 7 shows Monday)."""
    return bcd_encode(now.weekday())


def clock_deviates(time_word: int, day_word: int, now: datetime) -> bool:
    current = decode_time(time_word)
    if current is None or day_word != encode_day(now):
        return True
    delta = abs(current - (now.hour * 60 + now.minute))
    return min(delta, 1440 - delta) > 1


class HubError(Exception):
    """Communication with the gateway or controller failed."""


class ModbusHub:
    """One TCP connection shared by all controllers (slave IDs) behind a gateway."""

    def __init__(self, host: str, port: int, framing: str) -> None:
        framer = FramerType.RTU if framing == FRAMING_RTU_OVER_TCP else FramerType.SOCKET
        self._client = AsyncModbusTcpClient(host, port=port, framer=framer, timeout=3, retries=2)
        self._lock = asyncio.Lock()
        self._host, self._port = host, port

    @staticmethod
    def _id_kwarg(func) -> str:
        return "device_id" if "device_id" in inspect.signature(func).parameters else "slave"

    async def connect(self) -> None:
        if self._client.connected:
            return
        try:
            ok = await self._client.connect()
        except (ModbusException, OSError) as err:
            raise HubError(str(err)) from err
        if not ok or not self._client.connected:
            raise HubError(f"cannot connect to {self._host}:{self._port}")

    async def close(self) -> None:
        self._client.close()

    async def read(self, slave: int, address: int, count: int) -> list[int]:
        async with self._lock:
            await self.connect()
            func = self._client.read_holding_registers
            try:
                result = await func(address, count=count, **{self._id_kwarg(func): slave})
            except (ModbusException, OSError) as err:
                raise HubError(str(err)) from err
            if result.isError():
                raise HubError(f"read slave {slave} reg {address}: {result}")
            return list(result.registers)

    async def write(self, slave: int, address: int, value: int) -> None:
        async with self._lock:
            await self.connect()
            func = self._client.write_register
            try:
                result = await func(address, value & 0xFFFF, **{self._id_kwarg(func): slave})
            except (ModbusException, OSError) as err:
                raise HubError(str(err)) from err
            if result.isError():
                raise HubError(f"write slave {slave} reg {address}: {result}")
