"""Websocket commands used by the panel and the card."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
from .otbr_client import OtbrError


def _coordinator(hass: HomeAssistant, entry_id: str | None):
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    for entry in entries:
        if entry_id is None or entry.entry_id == entry_id:
            return entry.runtime_data
    return None


def _payload(coordinator) -> dict[str, Any]:
    err = coordinator.last_exception
    cause = err if isinstance(err, OtbrError) else getattr(err, "__cause__", None)
    known = isinstance(cause, OtbrError)
    return {
        "topology": coordinator.data,
        "last_update_success": coordinator.last_update_success,
        "error": str(err) if err else None,
        "error_code": cause.code if known else None,
        "error_params": cause.params if known else None,
        "update_interval": coordinator.update_interval.total_seconds() if coordinator.update_interval else None,
    }


@callback
def async_register_websocket_api(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_refresh)


@websocket_api.websocket_command({vol.Required("type"): "thread_map/subscribe", vol.Optional("entry_id"): str})
@callback
def ws_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Send the current map and every update after that."""
    coordinator = _coordinator(hass, msg.get("entry_id"))
    if coordinator is None:
        connection.send_error(msg["id"], "not_found", "Thread Map is not set up")
        return

    @callback
    def forward() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], _payload(coordinator)))

    connection.subscriptions[msg["id"]] = coordinator.async_add_listener(forward)
    connection.send_result(msg["id"])
    forward()


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "thread_map/refresh", vol.Optional("entry_id"): str})
@websocket_api.async_response
async def ws_refresh(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Collect the map now (asks every router and every online Matter device, takes up to about 40 s)."""
    coordinator = _coordinator(hass, msg.get("entry_id"))
    if coordinator is None:
        connection.send_error(msg["id"], "not_found", "Thread Map is not set up")
        return
    await coordinator.async_refresh_full()
    connection.send_result(msg["id"], {"success": coordinator.last_update_success})
