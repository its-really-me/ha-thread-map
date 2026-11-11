"""Thread Map: shows the Thread mesh (routers, children, link quality) from the OpenThread Border Router."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import (
    CONF_SHOW_IN_SIDEBAR,
    DEFAULT_SHOW_IN_SIDEBAR,
    DOMAIN,
    FRONTEND_FILE,
    PANEL_URL_PATH,
    STATIC_URL,
)
from .coordinator import ThreadMapConfigEntry, ThreadMapCoordinator
from .websocket_api import async_register_websocket_api

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Static files and websocket commands are registered once per HA start."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), cache_headers=False)]
    )
    async_register_websocket_api(hass)
    return True


async def _module_url(hass: HomeAssistant) -> str:
    integration = await async_get_integration(hass, DOMAIN)
    return f"{STATIC_URL}/{FRONTEND_FILE}?v={integration.version}"


async def async_setup_entry(hass: HomeAssistant, entry: ThreadMapConfigEntry) -> bool:
    coordinator = ThreadMapCoordinator(hass, entry)
    await coordinator.async_start()
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await coordinator.async_stop()
        raise
    entry.runtime_data = coordinator
    # A coordinator only polls while it has listeners. Keep polling even when no map is open,
    # so vanished nodes are noticed ("missing").
    entry.async_on_unload(coordinator.async_add_listener(lambda: None))

    module_url = await _module_url(hass)
    # Dashboard card (custom:thread-map-card) is defined in the same module
    frontend.add_extra_js_url(hass, module_url)
    if entry.options.get(CONF_SHOW_IN_SIDEBAR, DEFAULT_SHOW_IN_SIDEBAR):
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL_URL_PATH,
            webcomponent_name="thread-map-panel",
            sidebar_title="Thread Map",
            sidebar_icon="mdi:access-point-network",
            module_url=module_url,
            require_admin=False,
            config={"entry_id": entry.entry_id},
        )

    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: ThreadMapConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ThreadMapConfigEntry) -> bool:
    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
    frontend.remove_extra_js_url(hass, await _module_url(hass))
    await entry.runtime_data.async_stop()
    return True
