"""Installer (config flow): gateway -> Slave-ID + up to 6 rooms -> add more Slave-IDs?"""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
)

from .const import (
    CONF_CONTROLLERS,
    CONF_FRAMING,
    CONF_NAME,
    CONF_ROOMS,
    CONF_SCAN_INTERVAL,
    CONF_SLAVE,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from .protocol import (
    FRAMING_MODBUS_TCP,
    FRAMING_RTU_OVER_TCP,
    LOOPS,
    REG_VERSION,
    HubError,
    ModbusHub,
)


class MenredLS6ConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._conn: dict[str, Any] = {}
        self._controllers: list[dict[str, Any]] = []

    def _new_hub(self) -> ModbusHub:
        return ModbusHub(self._conn[CONF_HOST], self._conn[CONF_PORT], self._conn[CONF_FRAMING])

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_PORT] = int(user_input[CONF_PORT])
            user_input[CONF_SCAN_INTERVAL] = int(user_input[CONF_SCAN_INTERVAL])
            self._conn = user_input
            await self.async_set_unique_id(f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}")
            self._abort_if_unique_id_configured()
            hub = self._new_hub()
            try:
                await hub.connect()
            except HubError:
                errors["base"] = "cannot_connect"
            finally:
                await hub.close()
            if not errors:
                return await self.async_step_controller()

        defaults = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
                vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): NumberSelector(
                    NumberSelectorConfig(min=1, max=65535, mode=NumberSelectorMode.BOX)
                ),
                vol.Required(
                    CONF_FRAMING, default=defaults.get(CONF_FRAMING, FRAMING_MODBUS_TCP)
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=[FRAMING_MODBUS_TCP, FRAMING_RTU_OVER_TCP],
                        translation_key=CONF_FRAMING,
                    )
                ),
                vol.Required(
                    CONF_SCAN_INTERVAL, default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=10, max=3600, mode=NumberSelectorMode.BOX, unit_of_measurement="s"
                    )
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_controller(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            slave = int(user_input[CONF_SLAVE])
            rooms = {
                str(loop): user_input[f"room_{loop}"].strip()
                for loop in range(1, LOOPS + 1)
                if user_input.get(f"room_{loop}", "").strip()
            }
            if slave in {c[CONF_SLAVE] for c in self._controllers}:
                errors[CONF_SLAVE] = "duplicate_slave"
            elif not rooms:
                errors["base"] = "no_rooms"
            else:
                hub = self._new_hub()
                try:
                    await hub.read(slave, REG_VERSION, 1)
                except HubError:
                    errors["base"] = "no_response"
                finally:
                    await hub.close()
            if not errors:
                self._controllers.append(
                    {
                        CONF_SLAVE: slave,
                        CONF_NAME: user_input[CONF_NAME].strip() or f"LS6 {slave}",
                        CONF_ROOMS: rooms,
                    }
                )
                return await self.async_step_more()

        defaults = user_input or {}
        next_slave = max((c[CONF_SLAVE] for c in self._controllers), default=0) + 1
        fields: dict[Any, Any] = {
            vol.Required(CONF_SLAVE, default=defaults.get(CONF_SLAVE, next_slave)): NumberSelector(
                NumberSelectorConfig(min=1, max=247, mode=NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, f"LS6 {next_slave}")): str,
        }
        for loop in range(1, LOOPS + 1):
            key = f"room_{loop}"
            fields[vol.Optional(key, default=defaults.get(key, ""))] = str
        return self.async_show_form(
            step_id="controller",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={"count": str(len(self._controllers) + 1)},
        )

    async def async_step_more(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="more", menu_options=["controller", "finish"])

    async def async_step_finish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        host, port = self._conn[CONF_HOST], self._conn[CONF_PORT]
        return self.async_create_entry(
            title=f"Menred LS6.2 ({host}:{port})",
            data={**self._conn, CONF_CONTROLLERS: self._controllers},
        )
