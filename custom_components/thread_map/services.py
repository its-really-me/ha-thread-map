"""Names of Thread devices from mDNS services (e.g. HomeKit over Thread) matched by IPv6 address.

Thread devices register their services via SRP at a border router, which advertises them on the LAN
(advertising proxy). The service instance name ("Nanoleaf A19 3C7Q") stays the same when a device
re-joins with new Thread addresses, unlike the extended address of some older devices.
"""

from __future__ import annotations

import logging
from typing import Any

from zeroconf import IPVersion, ServiceStateChange, Zeroconf
from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo

from homeassistant.components import zeroconf as ha_zeroconf
from homeassistant.core import HomeAssistant

from .const import NAME_SERVICE_TYPES
from .topology import norm_ip

_LOGGER = logging.getLogger(__name__)


class ServiceNames:
    """Keeps a list of known service instances and resolves them to addresses on demand."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._names: dict[str, str] = {}  # full service name -> service type
        self._browser: AsyncServiceBrowser | None = None
        self._zc: Zeroconf | None = None

    async def async_start(self) -> None:
        aiozc = await ha_zeroconf.async_get_async_instance(self._hass)
        self._zc = aiozc.zeroconf
        self._browser = AsyncServiceBrowser(self._zc, list(NAME_SERVICE_TYPES), handlers=[self._on_change])

    async def async_stop(self) -> None:
        if self._browser:
            await self._browser.async_cancel()
            self._browser = None

    def _on_change(
        self, zeroconf: Zeroconf, service_type: str, name: str, state_change: ServiceStateChange
    ) -> None:
        if state_change is ServiceStateChange.Removed:
            self._names.pop(name, None)
        else:
            self._names[name] = service_type

    async def async_by_address(self) -> dict[str, list[dict[str, Any]]]:
        """{ipv6 address: [{"name", "kind", "model"}]} for all known service instances."""
        result: dict[str, list[dict[str, Any]]] = {}
        if not self._zc:
            return result
        for name, service_type in list(self._names.items()):
            info = AsyncServiceInfo(service_type, name)
            if not info.load_from_cache(self._zc):
                try:
                    if not await info.async_request(self._zc, 1500):
                        continue
                except Exception as err:  # noqa: BLE001 - one broken record must not stop the map
                    _LOGGER.debug("Cannot resolve %s: %r", name, err)
                    continue
            props = info.properties or {}
            model = props.get(b"md")
            entry = {
                "name": name[: -len(service_type) - 1] if name.endswith("." + service_type) else name,
                "kind": NAME_SERVICE_TYPES[service_type],
                "model": model.decode(errors="replace") if isinstance(model, bytes) else None,
            }
            for address in info.parsed_addresses(IPVersion.V6Only):
                if (ip := norm_ip(address)) is not None:
                    result.setdefault(ip, []).append(entry)
        return result
