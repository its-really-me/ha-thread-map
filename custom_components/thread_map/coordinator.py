"""Collects the Thread topology periodically."""

from __future__ import annotations

import asyncio
import dataclasses
from datetime import timedelta
import logging
import time
from typing import Any

from homeassistant.components.thread.discovery import ThreadRouterDiscovery, ThreadRouterDiscoveryData
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_NAMES,
    CONF_QUERY_CHILDREN,
    CONF_REFRESH_MATTER,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    DEFAULT_QUERY_CHILDREN,
    DEFAULT_REFRESH_MATTER,
    DEFAULT_SCAN_INTERVAL,
    DIAG_BASE_TYPES,
    DIAG_CHILD_TIMEOUT,
    DIAG_CHILD_TYPES,
    DIAG_RICH_TYPES,
    DIAG_TIMEOUT,
    DIAG_VERSION_TYPES,
    DOMAIN,
    MATTER_ALWAYS_ON_ROLES,
    MATTER_NEIGHBOR_TABLE,
    MATTER_READ_TIMEOUT,
    MATTER_ROUTING_ROLE,
    MATTER_TOPOLOGY_SCHEMA,
    MISSING_KEEP_SECONDS,
    THREAD_VERSION_1_4,
)
from .otbr_client import OtbrError, OtbrRestClient
from .services import ServiceNames
from .topology import (
    apply_missing,
    build_topology,
    matter_neighbor_rlocs,
    norm_ext,
    norm_rloc,
    router_rlocs_in,
    service_base_name,
)

_LOGGER = logging.getLogger(__name__)

type ThreadMapConfigEntry = ConfigEntry[ThreadMapCoordinator]


def parse_names(text: str | None) -> dict[str, str]:
    """Parse "key = Name" lines. The key is an extended address or a service name (e.g. HomeKit name)."""
    names: dict[str, str] = {}
    for line in (text or "").splitlines():
        line = line.split("#", 1)[0].strip()
        if "=" not in line:
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        if not key or not value:
            continue
        names[norm_ext(key) or service_base_name(key)] = value
    return names


class ThreadMapCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls the OTBR for network diagnostics and merges mDNS and Matter data."""

    config_entry: ThreadMapConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ThreadMapConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(minutes=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
        )
        self.client = OtbrRestClient(async_get_clientsession(hass), entry.data[CONF_URL])
        self.mdns: dict[str, dict[str, Any]] = {}
        self._seen: dict[str, dict[str, Any]] = {}
        self._discovery = ThreadRouterDiscovery(hass, self._router_discovered, self._router_removed)
        self._services = ServiceNames(hass)
        self._full_refresh = False

    async def async_refresh_full(self) -> None:
        """Manual refresh: also let the Matter Server re-read every online device, sleepy ones included."""
        self._full_refresh = True
        try:
            await self.async_refresh()
        finally:
            self._full_refresh = False

    async def async_start(self) -> None:
        await self._discovery.async_start()
        await self._services.async_start()

    async def async_stop(self) -> None:
        await self._discovery.async_stop()
        await self._services.async_stop()

    @callback
    def _router_discovered(self, key: str, data: ThreadRouterDiscoveryData) -> None:
        ext = norm_ext(data.extended_address)
        if not ext:
            return
        self.mdns[ext] = {
            "name": data.instance_name,
            "vendor": data.vendor_name,
            "model": data.model_name,
            "server": data.server,
            "network_name": data.network_name,
            "thread_version": data.thread_version,
            "brand": data.brand,
        }

    @callback
    def _router_removed(self, key: str) -> None:
        if (ext := norm_ext(key)) is not None:
            self.mdns.pop(ext, None)

    async def _async_update_data(self) -> dict[str, Any]:
        started = time.monotonic()
        try:
            otbr = await self._collect_otbr()
        except OtbrError as err:
            raise UpdateFailed(f"OTBR REST API: {err}") from err
        matter, matter_error = await self._collect_matter(self._full_refresh)
        if matter_error:
            otbr["errors"].append({"source": "matter", "error": matter_error})

        # Only routers of our own network are relevant from mDNS
        network_name = otbr["node"].get("networkName")
        mdns = {ext: info for ext, info in self.mdns.items() if not network_name or info.get("network_name") in (None, network_name)}

        services = await self._services.async_by_address()
        topology = build_topology(
            otbr, mdns, matter, parse_names(self.config_entry.options.get(CONF_NAMES)), services
        )
        now = time.time()
        apply_missing(topology, self._seen, now, MISSING_KEEP_SECONDS)
        topology["collected_at"] = now
        topology["duration"] = round(time.monotonic() - started, 1)
        topology["matter_available"] = matter is not None
        return topology

    async def _collect_otbr(self) -> dict[str, Any]:
        client = self.client
        errors: list[dict[str, Any]] = []
        node = await client.get_node()
        own_rloc = norm_rloc(node.get("rloc16"))
        if not own_rloc or node.get("state") in ("disabled", "detached"):
            state = node.get("state")
            raise OtbrError(
                f"border router is not attached to a Thread network (state {state})", "not_attached", state=state
            )

        routers: dict[str, dict[str, Any]] = {}
        own = await client.diagnose(own_rloc, DIAG_BASE_TYPES + DIAG_VERSION_TYPES + DIAG_RICH_TYPES, DIAG_TIMEOUT)
        if own is None:
            raise OtbrError("border router did not answer its own diagnostic query", "no_own_answer")
        routers[own_rloc] = own
        # Thread versions of our direct neighbors (Thread 1.4 neighbor table) save a request each
        versions = {
            norm_rloc(n.get("rloc16")): n.get("threadVersion")
            for n in own.get("routerNeighbors") or []
            if isinstance(n.get("threadVersion"), int)
        }

        # Ask the other routers one after the other (keeps the radio load low)
        tried = {own_rloc}
        pending = router_rlocs_in(own) - tried
        while pending:
            rloc = min(pending)
            pending.discard(rloc)
            tried.add(rloc)
            diag = await client.diagnose(rloc, DIAG_BASE_TYPES, DIAG_TIMEOUT)
            if diag is None:
                errors.append({"source": "otbr", "rloc16": rloc, "error": "no_response"})
                continue
            version = versions.get(rloc)
            if version is None:
                answer = await client.diagnose(rloc, DIAG_VERSION_TYPES, DIAG_TIMEOUT)
                version = (answer or {}).get("threadVersion")
            if isinstance(version, int):
                diag["threadVersion"] = version
            if (version or 0) >= THREAD_VERSION_1_4:
                extra = await client.diagnose(rloc, DIAG_RICH_TYPES, DIAG_TIMEOUT)
                if extra:
                    diag.update({k: v for k, v in extra.items() if k in DIAG_RICH_TYPES})
            routers[rloc] = diag
            pending |= router_rlocs_in(diag) - tried

        # Children: identity is only known from Thread 1.4 parents ("children" TLV).
        # Otherwise ask children that are always listening for their extended address.
        children: dict[str, dict[str, Any]] = {}
        if self.config_entry.options.get(CONF_QUERY_CHILDREN, DEFAULT_QUERY_CHILDREN):
            for parent_rloc, diag in routers.items():
                known = {
                    norm_rloc(c.get("rloc16")) for c in diag.get("children") or [] if c.get("extAddress")
                }
                for entry in diag.get("childTable") or []:
                    if not isinstance(entry.get("childId"), int):
                        continue
                    rloc = f"0x{int(parent_rloc, 16) | entry['childId']:04x}"
                    if rloc in known or not (entry.get("mode") or {}).get("rxOnWhenIdle"):
                        continue
                    child = await client.diagnose(rloc, DIAG_CHILD_TYPES, DIAG_CHILD_TIMEOUT)
                    if child:
                        children[rloc] = child

        return {"node": node, "routers": routers, "children": children, "errors": errors}

    async def _read_matter_neighbor_tables(self, client: Any) -> dict[int, Any]:
        """Read the neighbor tables of always-on Matter devices, one after the other.

        The Matter Server's cache keeps tables the devices do not report again after a change (e.g. a child
        that moved to another parent). fabric_filtered=True makes the server store the answer in its cache,
        so its topology is current as well. Sleepy devices are never asked here.
        """
        fresh: dict[int, Any] = {}
        for node in client.get_nodes():
            if not node.available or node.node_data.attributes.get(MATTER_ROUTING_ROLE) not in MATTER_ALWAYS_ON_ROLES:
                continue
            try:
                async with asyncio.timeout(MATTER_READ_TIMEOUT):
                    answer = await client.send_command(
                        "read_attribute",
                        require_schema=9,
                        node_id=node.node_id,
                        attribute_path=MATTER_NEIGHBOR_TABLE,
                        fabric_filtered=True,
                    )
            except Exception as err:  # noqa: BLE001 - best effort, the cached table stays in use
                _LOGGER.debug("Reading the neighbor table of Matter node %s failed: %r", node.node_id, err)
                continue
            if isinstance(answer, dict) and isinstance(answer.get(MATTER_NEIGHBOR_TABLE), list):
                fresh[node.node_id] = answer[MATTER_NEIGHBOR_TABLE]
        return fresh

    async def _collect_matter(self, full: bool = False) -> tuple[dict[str, Any] | None, str | None]:
        """Matter topology from the Matter Server.

        Normally from its cache, after reading the neighbor tables of the always-on devices (option, a few
        short requests). full (manual refresh): the server re-reads the Thread tables of every online device,
        sleepy ones included (they answer when they next wake up, the server waits at most 30 s).
        """
        if not self.hass.config_entries.async_loaded_entries("matter"):
            return None, None
        try:
            from homeassistant.components.matter.helpers import (  # noqa: PLC0415
                get_matter,
                get_node_device_identifier,
            )

            matter = get_matter(self.hass)
            client = matter.matter_client
            info = client.server_info
            if info is None or info.schema_version < MATTER_TOPOLOGY_SCHEMA:
                return None, "matter_server_too_old"
            fresh: dict[int, Any] = {}
            if not full and self.config_entry.options.get(CONF_REFRESH_MATTER, DEFAULT_REFRESH_MATTER):
                fresh = await self._read_matter_neighbor_tables(client)
            try:
                topology = await client.get_network_topology(refresh=full)
            except Exception as err:  # noqa: BLE001 - a failed re-read must not cost the Matter data
                if not full:
                    raise
                _LOGGER.debug("Matter topology refresh failed, using the cache: %r", err)
                topology = await client.get_network_topology(refresh=False)
        except Exception as err:  # noqa: BLE001 - optional source, must never break the map
            _LOGGER.debug("Matter topology not available: %r", err)
            return None, f"matter_error: {err!r}"

        # RLOC16 of end devices from the routers' Matter neighbor tables (server cache, no radio traffic).
        # The Matter topology only carries the extended address of sleepy devices. Tables of offline
        # devices are the last ones they reported and list children that have moved on.
        try:
            rloc_by_ext = matter_neighbor_rlocs(
                [
                    fresh.get(n.node_id, n.node_data.attributes.get(MATTER_NEIGHBOR_TABLE))
                    for n in client.get_nodes()
                    if n.available
                ]
            )
        except Exception as err:  # noqa: BLE001 - optional enrichment, must never break the map
            _LOGGER.debug("Matter neighbor tables not available: %r", err)
            rloc_by_ext = {}

        dev_reg = dr.async_get(self.hass)
        area_reg = ar.async_get(self.hass)
        matter_entry_id = matter.config_entry.entry_id
        # async_get_device stops working in HA 2027.8; the replacement may be missing in older supported versions (min. 2026.9)
        by_identifier = getattr(dev_reg, "async_get_device_by_identifier", None)
        nodes = []
        for node in topology.nodes:
            data = dataclasses.asdict(node)
            if not data.get("rloc16") and (ext := norm_ext(data.get("ext_address"))) in rloc_by_ext:
                data["rloc16"] = rloc_by_ext[ext]
            if node.node_id is not None:
                identifier = get_node_device_identifier(info, node.node_id)
                if by_identifier is not None:
                    device = by_identifier(identifier, matter_entry_id)
                else:
                    device = dev_reg.async_get_device(identifiers={identifier})
                if device:
                    data["ha_device_id"] = device.id
                    data["ha_name"] = device.name_by_user or device.name
                    if device.area_id and (area := area_reg.async_get_area(device.area_id)):
                        data["ha_area"] = area.name
            nodes.append(data)
        return {"nodes": nodes, "connections": [dataclasses.asdict(c) for c in topology.connections]}, None
