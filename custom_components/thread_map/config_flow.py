"""Config flow for Thread Map."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from .const import (
    CONF_NAMES,
    CONF_QUERY_CHILDREN,
    CONF_REFRESH_MATTER,
    CONF_SCAN_INTERVAL,
    CONF_SHOW_IN_SIDEBAR,
    CONF_URL,
    DEFAULT_QUERY_CHILDREN,
    DEFAULT_REFRESH_MATTER,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SHOW_IN_SIDEBAR,
    DEFAULT_URL,
    DOMAIN,
)
from .otbr_client import OtbrError, OtbrRestClient


class ThreadMapConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the OTBR REST URL (default: the one of the Open Thread Border Router integration)."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input[CONF_URL].strip().rstrip("/")
            await self.async_set_unique_id(url)
            self._abort_if_unique_id_configured()
            try:
                node = await OtbrRestClient(async_get_clientsession(self.hass), url).get_node()
            except OtbrError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title=node.get("networkName") or "Thread",
                    data={CONF_URL: url},
                )

        default_url = DEFAULT_URL
        for entry in self.hass.config_entries.async_entries("otbr"):
            if entry.data.get("url"):
                default_url = entry.data["url"]
                break
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_URL, default=default_url): str}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return ThreadMapOptionsFlow()


class ThreadMapOptionsFlow(OptionsFlow):
    """Polling interval, child queries, Matter tables, sidebar entry and own names."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            user_input[CONF_SCAN_INTERVAL] = int(user_input[CONF_SCAN_INTERVAL])
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL, default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
                ): NumberSelector(
                    NumberSelectorConfig(min=1, max=60, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="min")
                ),
                vol.Required(
                    CONF_QUERY_CHILDREN, default=options.get(CONF_QUERY_CHILDREN, DEFAULT_QUERY_CHILDREN)
                ): BooleanSelector(),
                vol.Required(
                    CONF_REFRESH_MATTER, default=options.get(CONF_REFRESH_MATTER, DEFAULT_REFRESH_MATTER)
                ): BooleanSelector(),
                vol.Required(
                    CONF_SHOW_IN_SIDEBAR, default=options.get(CONF_SHOW_IN_SIDEBAR, DEFAULT_SHOW_IN_SIDEBAR)
                ): BooleanSelector(),
                vol.Optional(CONF_NAMES, default=options.get(CONF_NAMES, "")): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
