"""Build the map (nodes + links) from OTBR diagnostics, mDNS and Matter data.

Pure functions without Home Assistant imports, so they can be tested on their own.

Link directions: every link has "source" and "target" and two directions,
"fwd" (source -> target) and "rev" (target -> source). The quality of a direction is the
Thread link quality 0..3. It counts as "measured" if the receiving node reported it itself
(linkQualityIn / child link quality / neighbor RSSI), otherwise it is the sender's view as
reported back to it by the receiver.
"""

from __future__ import annotations

import ipaddress
import re
from typing import Any

THREAD_VERSIONS = {1: "1.0", 2: "1.1", 3: "1.2", 4: "1.3", 5: "1.4", 6: "1.5"}
MATTER_STRENGTH = {"strong": 3, "medium": 2, "weak": 1, "none": 0}


def norm_ext(value: Any) -> str | None:
    """Normalize an extended address to 16 lowercase hex chars."""
    if value is None:
        return None
    if isinstance(value, int):
        return f"{value:016x}"
    text = str(value).strip().lower().replace(":", "").replace("-", "")
    text = text.removeprefix("0x")
    if len(text) == 16 and all(c in "0123456789abcdef" for c in text):
        return text
    return None


# Device roles as numbers (otDeviceRole), as some ot-br-posix versions send them
_ROLES = {0: "disabled", 1: "detached", 2: "child", 3: "router", 4: "leader"}


def _camel(data: dict[str, Any]) -> dict[str, Any]:
    """Older agents name the /node fields in PascalCase ("Rloc16"), newer ones in camelCase ("rloc16")."""
    return {(k[:1].lower() + k[1:]) if isinstance(k, str) else k: v for k, v in data.items()}


def merge_live_node(api_node: dict[str, Any], legacy: Any) -> dict[str, Any]:
    """Overlay the live values of the legacy GET /node answer on the /api/node attributes."""
    if not isinstance(legacy, dict):
        return api_node
    live = _camel(legacy)
    node = dict(api_node)
    state = live.get("state")
    if isinstance(state, int):
        state = _ROLES.get(state)
    if isinstance(state, str) and state:
        node["state"] = state.lower()
    if (rloc := norm_rloc(live.get("rloc16"))) is not None:
        node["rloc16"] = rloc
    for key in ("extAddress", "networkName", "rlocAddress", "extPanId"):
        if isinstance(live.get(key), str) and live[key]:
            node[key] = live[key]
    count = live.get("routerCount", live.get("numOfRouter"))
    if isinstance(count, int):
        node["routerCount"] = count
    if isinstance(live.get("routerId"), int):
        node["routerId"] = live["routerId"]
    if isinstance(live.get("leaderData"), dict):
        node["leaderData"] = _camel(live["leaderData"])
    return node


def norm_rloc(value: Any) -> str | None:
    """Normalize an RLOC16 to "0x" + 4 lowercase hex chars."""
    if value is None:
        return None
    if isinstance(value, int):
        number = value
    else:
        try:
            number = int(str(value), 16)
        except ValueError:
            return None
    if not 0 <= number <= 0xFFFF:
        return None
    return f"0x{number:04x}"


def matter_neighbor_rlocs(tables: list[Any]) -> dict[str, str]:
    """Extended address -> RLOC16 from Matter neighbor tables (ThreadNetworkDiagnostics, attribute 0/53/7).

    Routers list their children there with both addresses. Thread 1.3 routers do not hand out the
    extended address of their sleepy children via network diagnostics, so this is often the only
    way to put a Matter device and its RLOC16 together. Entries come as raw dicts keyed by field id
    ("0" = ExtAddress, "2" = Rloc16) or with field names, depending on the client version.
    """
    result: dict[str, str] = {}
    for table in tables:
        if not isinstance(table, list):
            continue
        for entry in table:
            if not isinstance(entry, dict):
                continue
            ext_raw = next((entry[k] for k in ("0", 0, "extAddress", "ext_address") if k in entry), None)
            rloc_raw = next((entry[k] for k in ("2", 2, "rloc16") if k in entry), None)
            ext = norm_ext(ext_raw)
            rloc = norm_rloc(rloc_raw) if isinstance(rloc_raw, int) else None
            if ext and rloc and rloc != "0xfffe":
                result[ext] = rloc
    return result


def router_rloc(router_id: int) -> str:
    """RLOC16 of a router from its router id."""
    return f"0x{router_id << 10:04x}"


def router_rlocs_in(diag: dict[str, Any]) -> set[str]:
    """All router RLOC16s listed in the route TLV of a diagnostic answer."""
    route = diag.get("route") or {}
    return {router_rloc(e["routeId"]) for e in route.get("routeData") or [] if isinstance(e.get("routeId"), int)}


def thread_version(value: Any) -> str | None:
    if isinstance(value, int):
        return THREAD_VERSIONS.get(value, str(value))
    if isinstance(value, str) and value:
        return value
    return None


def service_base_name(name: str) -> str:
    """"Nanoleaf A19 3C7Q 1" -> "nanoleaf a19 3c7q" (mDNS adds " 2", " 3" ... on name conflicts)."""
    return re.sub(r"\s+\(?\d+\)?$", "", name.strip()).lower()


def _child_type(mode: dict[str, Any] | None) -> str | None:
    if not mode:
        return None
    if mode.get("fullThreadDevice"):
        return "fed"  # full end device / REED
    if mode.get("rxOnWhenIdle"):
        return "med"  # minimal end device, always listening
    return "sed"  # sleepy end device


class _Graph:
    def __init__(self) -> None:
        self.nodes: dict[str, dict[str, Any]] = {}
        self.by_rloc: dict[str, str] = {}
        self.links: dict[tuple[str, str], dict[str, Any]] = {}

    def node(self, ext: str | None, rloc: str | None) -> dict[str, Any]:
        """Find or create a node by extended address, falling back to RLOC16."""
        if ext and ext in self.nodes:
            node = self.nodes[ext]
        elif rloc and rloc in self.by_rloc:
            node = self.nodes[self.by_rloc[rloc]]
            if ext and not node.get("ext_address"):
                self._rekey(node, ext)
        else:
            node_id = ext or f"rloc-{rloc}"
            node = self.nodes.setdefault(node_id, {"id": node_id, "ext_address": ext, "sources": []})
        if rloc:
            node["rloc16"] = rloc
            self.by_rloc[rloc] = node["id"]
        return node

    def _rekey(self, node: dict[str, Any], ext: str) -> None:
        old_id = node["id"]
        del self.nodes[old_id]
        node["id"] = ext
        node["ext_address"] = ext
        self.nodes[ext] = node
        for rloc, node_id in list(self.by_rloc.items()):
            if node_id == old_id:
                self.by_rloc[rloc] = ext

    def link(self, a: str, b: str, kind: str) -> dict[str, Any]:
        key = (a, b) if a < b else (b, a)
        if key not in self.links:
            self.links[key] = {"source": a, "target": b, "kind": kind, "fwd": {}, "rev": {}, "sources": []}
        return self.links[key]

    @staticmethod
    def direction(link: dict[str, Any], frm: str, to: str, measured: bool, **values: Any) -> None:
        side = link["fwd"] if link["source"] == frm else link["rev"]
        for key, value in values.items():
            if value is None:
                continue
            if key == "quality" and side.get("quality") is not None and side.get("measured") and not measured:
                continue  # keep the receiver's own measurement
            side[key] = value
        if measured and values.get("quality") is not None:
            side["measured"] = True


def _merge_anonymous_children(
    graph: _Graph,
    matter: dict[str, Any],
    connections: list[dict[str, Any]],
    matter_ids: dict[str, str],
    child_links: list[tuple[str, str, dict[str, Any], dict[str, Any]]],
) -> None:
    """Join Matter end devices that have no RLOC16 with the anonymous child entries of their parent.

    Matter knows the parent of an end device (its connection to a router), otbr knows the parent's
    child table (RLOC16 only, if the parent is older than Thread 1.4). If a parent has exactly as many
    anonymous children as Matter end devices without RLOC16: one each -> merge (the device gets the
    RLOC16 and the measured link); several -> which is which is unknown, so the anonymous entries are
    dropped and the Matter devices stay attached to the parent via their Matter connection.
    """
    roles = {str(m.get("id")): (m.get("role") or "").lower() for m in matter.get("nodes") or []}
    orphans: dict[str, list[str]] = {}
    for conn in connections:
        source, target = str(conn.get("source")), str(conn.get("target"))
        for child, parent in ((source, target), (target, source)):
            if "end_device" not in roles.get(child, "") or "end_device" in roles.get(parent, ""):
                continue
            child_id, parent_id = matter_ids.get(child), matter_ids.get(parent)
            if not child_id or not parent_id or graph.nodes[child_id].get("rloc16"):
                continue
            parent_rloc = graph.nodes[parent_id].get("rloc16")
            if parent_rloc and child_id not in orphans.setdefault(parent_rloc, []):
                orphans[parent_rloc].append(child_id)

    for parent_rloc, devices in orphans.items():
        anonymous = [
            item
            for item in child_links
            if item[0] == parent_rloc
            and (anon := graph.nodes.get(graph.by_rloc.get(item[1], ""))) is not None
            and not anon.get("ext_address")
            and "matter" not in anon
        ]
        if len(anonymous) != len(devices):
            continue
        for item in anonymous:
            anon = graph.nodes.pop(graph.by_rloc[item[1]])
            if len(devices) == 1:
                device = graph.nodes[devices[0]]
                for key, value in anon.items():
                    if key not in ("id", "ext_address", "sources") and value is not None:
                        device.setdefault(key, value)
                device.update(role="child", parent=parent_rloc, rloc16=item[1])
                _add_source(device, "otbr")
                graph.by_rloc[item[1]] = device["id"]
            else:
                del graph.by_rloc[item[1]]
                child_links.remove(item)
        if len(devices) > 1:
            for device_id in devices:
                graph.nodes[device_id].update(role="child", parent=parent_rloc)


def _current_connections(
    matter: dict[str, Any],
    graph: _Graph,
    matter_ids: dict[str, str],
    routers: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Thread connections from the Matter topology without stale ones.

    The Matter server keeps the last neighbor table of a device that went offline (e.g. a lamp
    switched off at the wall) and keeps reporting its connections. Those are dropped, and so are
    connections of an end device to a Thread 1.4 parent whose complete child list (children TLV)
    does not contain that device any more: otbr's answer is live, the Matter cache is not.
    """
    offline = {
        str(m.get("id")) for m in matter.get("nodes") or [] if m.get("node_id") is not None and m.get("available") is False
    }
    roles = {str(m.get("id")): (m.get("role") or "").lower() for m in matter.get("nodes") or []}
    children_of: dict[str, set[str]] = {}
    for rloc, diag in routers.items():
        listed = {norm_ext(c.get("extAddress")) for c in diag.get("children") or []} - {None}
        if "children" in diag and len(listed) == len(diag.get("childTable") or []) and rloc in graph.by_rloc:
            children_of[graph.by_rloc[rloc]] = listed
    result = []
    for conn in matter.get("connections") or []:
        if conn.get("network") not in (None, "thread"):
            continue
        source, target = str(conn.get("source")), str(conn.get("target"))
        if source in offline or target in offline:
            continue
        stale = False
        for child, parent in ((source, target), (target, source)):
            parent_id, child_id = matter_ids.get(parent), matter_ids.get(child)
            if "end_device" in roles.get(child, "") and parent_id in children_of and child_id:
                stale = stale or graph.nodes[child_id].get("ext_address") not in children_of[parent_id]
        if not stale:
            result.append(conn)
    return result


def _add_source(item: dict[str, Any], source: str) -> None:
    if source not in item["sources"]:
        item["sources"].append(source)


def build_topology(
    otbr: dict[str, Any],
    mdns: dict[str, dict[str, Any]],
    matter: dict[str, Any] | None,
    manual_names: dict[str, str],
    services: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Combine all sources into {"network", "nodes", "links", "errors"}.

    manual_names: keys are extended addresses or (lowercase) service names like "nanoleaf a19 3c7q".
    services: mDNS services (e.g. HomeKit) by lowercase IPv6 address.
    """
    services = services or {}
    graph = _Graph()
    own = otbr.get("node") or {}
    own_ext = norm_ext(own.get("extAddress"))
    leader_id = (own.get("leaderData") or {}).get("leaderRouterId")
    routers: dict[str, dict[str, Any]] = otbr.get("routers") or {}
    child_diags: dict[str, dict[str, Any]] = otbr.get("children") or {}
    errors: list[dict[str, Any]] = list(otbr.get("errors") or [])

    # Extended addresses of neighbors as seen by Thread 1.4 routers (helps for routers that do not answer).
    neighbor_ext: dict[str, str] = {}
    for diag in routers.values():
        for neighbor in diag.get("routerNeighbors") or []:
            rloc, ext = norm_rloc(neighbor.get("rloc16")), norm_ext(neighbor.get("extAddress"))
            if rloc and ext:
                neighbor_ext[rloc] = ext

    # 1. Routers that answered
    for rloc, diag in routers.items():
        ext = norm_ext(diag.get("extAddress"))
        node = graph.node(ext, rloc)
        router_id = diag.get("routerId", int(rloc, 16) >> 10)
        node.update(
            router_id=router_id,
            role="leader" if router_id == leader_id else "router",
            thread_version=thread_version(diag.get("threadVersion")),
            mode=diag.get("mode"),
            reachable=True,
        )
        if diag.get("ipv6Addresses"):
            node["ipv6"] = diag["ipv6Addresses"]
        if diag.get("isBorderRouter") or (ext and ext == own_ext):
            node["is_border_router"] = True
        if ext and ext == own_ext:
            node["is_self"] = True
        vendor, model = diag.get("vendorName") or None, diag.get("vendorModel") or None
        if vendor:
            node["vendor"] = vendor
        if model:
            node["model"] = model
        _add_source(node, "otbr")

    # 2. Routers known from route tables only (did not answer)
    known = set(routers)
    for diag in routers.values():
        for rloc in router_rlocs_in(diag) - known:
            known.add(rloc)
            router_id = int(rloc, 16) >> 10
            node = graph.node(neighbor_ext.get(rloc), rloc)
            node.update(router_id=router_id, role="leader" if router_id == leader_id else "router", reachable=False)
            _add_source(node, "otbr")

    # 3. Children from the child tables of the routers
    child_links: list[tuple[str, str, dict[str, Any], dict[str, Any]]] = []
    for parent_rloc, diag in routers.items():
        details = {norm_rloc(c.get("rloc16")): c for c in diag.get("children") or []}
        for entry in diag.get("childTable") or []:
            child_id = entry.get("childId")
            if not isinstance(child_id, int):
                continue
            rloc = f"0x{int(parent_rloc, 16) | child_id:04x}"
            info = details.get(rloc) or {}
            cdiag = child_diags.get(rloc) or {}
            ext = norm_ext(info.get("extAddress") or cdiag.get("extAddress"))
            node = graph.node(ext, rloc)
            mode = entry.get("mode") or info.get("mode") or cdiag.get("mode")
            node.update(
                role="child",
                child_type=_child_type(mode),
                mode=mode,
                parent=parent_rloc,
                thread_version=thread_version(info.get("threadVersion") or cdiag.get("threadVersion"))
                or node.get("thread_version"),
                reachable=True,
            )
            if cdiag.get("ipv6Addresses"):
                node["ipv6"] = cdiag["ipv6Addresses"]
            _add_source(node, "otbr")
            child_links.append((parent_rloc, rloc, entry, info))

    # 4. Matter: names and devices, also nodes otbr does not see
    matter_ids: dict[str, str] = {}
    otbr_children = {rloc for _, rloc, _, _ in child_links}

    def plausible(rloc: str | None) -> str | None:
        """A Matter RLOC16 (often from a cached neighbor table) only if otbr's live view allows it."""
        if rloc is None or rloc in known or rloc in otbr_children:
            return rloc
        number = int(rloc, 16)
        parent = f"0x{number & 0xFC00:04x}"
        if not number & 0x3FF or parent in routers:
            return None  # unknown router, or a child the (answering) parent does not have
        return rloc if parent in known else None

    if matter:
        for mnode in matter.get("nodes") or []:
            ext = norm_ext(mnode.get("ext_address"))
            rloc = plausible(norm_rloc(mnode.get("rloc16")))
            if ext and ext in graph.nodes and graph.nodes[ext].get("rloc16"):
                rloc = None  # otbr already placed this device, its RLOC16 is current
            if not ext and not rloc:
                continue  # Wi-Fi / Ethernet node, or nothing usable
            existed = (ext and ext in graph.nodes) or (rloc and rloc in graph.by_rloc)
            node = graph.node(ext, rloc)
            if not existed:
                role = (mnode.get("role") or "").lower()
                if "leader" in role:
                    node["role"] = "leader"
                elif "router" in role:
                    node["role"] = "router"
                elif mnode.get("kind") == "border_router":
                    node["role"] = "router"
                else:
                    node["role"] = "child"
            if mnode.get("kind") == "border_router":
                node["is_border_router"] = True
            if mnode.get("node_id") is not None:
                node["matter"] = {
                    "node_id": mnode.get("node_id"),
                    "ha_device_id": mnode.get("ha_device_id"),
                    "available": mnode.get("available"),
                    "is_bridge": mnode.get("is_bridge"),
                }
                if mnode.get("ha_name"):
                    node["matter_name"] = mnode["ha_name"]
                if mnode.get("ha_area"):
                    node["area"] = mnode["ha_area"]
            if mnode.get("vendor_name") and not node.get("vendor"):
                node["vendor"] = mnode["vendor_name"]
            if mnode.get("model_name") and not node.get("model"):
                node["model"] = mnode["model_name"]
            if mnode.get("available") is False and "otbr" not in node["sources"]:
                node["reachable"] = False  # Matter knows it, but it is offline and otbr does not see it
            _add_source(node, "matter")
            if mnode.get("id") is not None:
                matter_ids[str(mnode["id"])] = node["id"]
        # 4b. Sleepy Matter devices without RLOC16 and anonymous children of the same parent are the same
        # devices: merge them, otherwise each would show up twice
        connections = _current_connections(matter, graph, matter_ids, routers)
        _merge_anonymous_children(graph, matter, connections, matter_ids, child_links)

    # 5. Router links from the route TLVs (+ RSSI from Thread 1.4 neighbor tables)
    for a_rloc, diag in routers.items():
        a_id = graph.by_rloc[a_rloc]
        neighbors = {norm_rloc(n.get("rloc16")): n for n in diag.get("routerNeighbors") or []}
        for entry in (diag.get("route") or {}).get("routeData") or []:
            b_rloc = router_rloc(entry.get("routeId", -1)) if isinstance(entry.get("routeId"), int) else None
            if not b_rloc or b_rloc == a_rloc:
                continue
            q_in, q_out = entry.get("linkQualityIn") or 0, entry.get("linkQualityOut") or 0
            if not q_in and not q_out:
                continue  # not a direct neighbor
            b_id = graph.by_rloc.get(b_rloc)
            if not b_id:
                continue
            link = graph.link(a_id, b_id, "router")
            nb = neighbors.get(b_rloc) or {}
            graph.direction(
                link,
                b_id,
                a_id,
                True,
                quality=q_in,
                rssi=nb.get("averageRssi"),
                last_rssi=nb.get("lastRssi"),
                link_margin=nb.get("linkMargin"),
                frame_error_rate=nb.get("frameErrorRate"),
                message_error_rate=nb.get("messageErrorRate"),
            )
            graph.direction(link, a_id, b_id, False, quality=q_out)
            _add_source(link, "otbr")

    # 6. Child links (measured at the parent: child -> parent)
    for parent_rloc, rloc, entry, info in child_links:
        parent_id, child_id = graph.by_rloc[parent_rloc], graph.by_rloc[rloc]
        link = graph.link(parent_id, child_id, "child")
        graph.direction(
            link,
            child_id,
            parent_id,
            True,
            quality=entry.get("linkQuality"),
            rssi=info.get("averageRssi"),
            last_rssi=info.get("lastRssi"),
            link_margin=info.get("linkMargin"),
            frame_error_rate=info.get("frameErrorRate"),
            message_error_rate=info.get("messageErrorRate"),
        )
        if isinstance(entry.get("timeout"), int):
            link["child_timeout"] = entry["timeout"]
        _add_source(link, "otbr")

    # 7. Matter connections (fill in what otbr does not see)
    if matter:
        for conn in connections:
            a, b = matter_ids.get(str(conn.get("source"))), matter_ids.get(str(conn.get("target")))
            if not a or not b or a == b:
                continue
            kind = "child" if "child" in (graph.nodes[a].get("role"), graph.nodes[b].get("role")) else "router"
            link = graph.link(a, b, kind)
            for frm, to, key in ((a, b, "source_to_target"), (b, a, "target_to_source")):
                info = conn.get(key) or {}
                quality = MATTER_STRENGTH.get(info.get("strength") or "")
                graph.direction(link, frm, to, False, quality=quality, rssi=info.get("rssi"), lqi=info.get("lqi"))
            if not conn.get("source_to_target") and not conn.get("target_to_source"):
                quality = MATTER_STRENGTH.get(conn.get("strength") or "")
                graph.direction(link, a, b, False, quality=quality)
            _add_source(link, "matter")

    # 8. mDNS (border routers announce themselves on the LAN, devices their services) and names
    mesh_local = _mesh_local_net(own.get("rlocAddress"))
    for node in graph.nodes.values():
        ext = node.get("ext_address")
        info = mdns.get(ext) if ext else None
        addresses = [a for a in (norm_ip(x) for x in node.pop("ipv6", None) or []) if a]
        node["addresses"] = [
            a
            for a in addresses
            if not ipaddress.IPv6Address(a).is_link_local and not (mesh_local and ipaddress.IPv6Address(a) in mesh_local)
        ]
        service = next((svc for a in addresses for svc in services.get(a, [])), None)
        if service:
            node["service"] = service
            if service.get("model") and not node.get("model"):
                node["model"] = service["model"]
        manual = manual_names.get(ext) if ext else None
        if not manual:
            for candidate in (service and service.get("name"), info and info.get("name")):
                if candidate:
                    manual = manual_names.get(candidate.lower()) or manual_names.get(service_base_name(candidate))
                    if manual:
                        break
        if info:
            node["is_border_router"] = True
            node["mdns"] = info
            if info.get("vendor") and not node.get("vendor"):
                node["vendor"] = info["vendor"]
            if info.get("model") and not node.get("model"):
                node["model"] = info["model"]
            if not node.get("thread_version") and info.get("thread_version"):
                node["thread_version"] = info["thread_version"].removesuffix(".0")
        if manual:
            node["name"], node["name_source"] = manual, "manual"
        elif node.get("matter_name"):
            node["name"], node["name_source"] = node["matter_name"], "matter"
        elif info and info.get("name"):
            node["name"], node["name_source"] = info["name"], "mdns"
        elif service and service.get("name"):
            node["name"], node["name_source"] = service["name"], service.get("kind") or "service"
        elif node.get("vendor") or node.get("model"):
            node["name"] = " ".join(x for x in (node.get("vendor"), node.get("model")) if x)
            node["name_source"] = "vendor"
        node.setdefault("role", "unknown")
        node.setdefault("is_border_router", False)

    for error in errors:
        rloc = norm_rloc(error.get("rloc16"))
        if rloc and rloc in graph.by_rloc:
            error["node"] = graph.by_rloc[rloc]

    order = {"leader": 0, "router": 1, "child": 2, "unknown": 3}
    nodes = sorted(graph.nodes.values(), key=lambda n: (order.get(n["role"], 9), n["id"]))
    leaf = (own.get("leaderData") or {})
    return {
        "network": {
            "name": own.get("networkName"),
            "ext_pan_id": own.get("extPanId"),
            "partition_id": leaf.get("partitionId"),
            "leader_router_id": leader_id,
            "self": own_ext,
        },
        "nodes": nodes,
        "links": list(graph.links.values()),
        "errors": errors,
    }


def norm_ip(value: Any) -> str | None:
    """Compressed lowercase IPv6 address, or None."""
    try:
        return ipaddress.IPv6Address(str(value).split("%")[0]).compressed
    except ValueError:
        return None


def _mesh_local_net(rloc_address: str | None) -> ipaddress.IPv6Network | None:
    """The mesh-local /64 from the border router's RLOC address."""
    try:
        return ipaddress.IPv6Network(f"{rloc_address}/64", strict=False) if rloc_address else None
    except ValueError:
        return None


def _identity_names(node: dict[str, Any]) -> set[str]:
    """Names that identify a device across a re-join (own/Matter/mDNS name and service name)."""
    names = set()
    if node.get("name") and node.get("name_source") not in (None, "vendor"):
        names.add(service_base_name(node["name"]))
    if (node.get("service") or {}).get("name"):
        names.add(service_base_name(node["service"]["name"]))
    return names


def apply_missing(
    topology: dict[str, Any], seen: dict[str, dict[str, Any]], now: float, keep_seconds: float
) -> None:
    """Mark nodes as online/unreachable and keep vanished nodes (with stable address) as "missing"."""
    present = set()
    present_names = set().union(*(_identity_names(n) for n in topology["nodes"]))
    for node in topology["nodes"]:
        present.add(node["id"])
        node["status"] = "online" if node.get("reachable", True) else "unreachable"
        if node.get("ext_address"):
            node["last_seen"] = now
            seen[node["id"]] = {k: v for k, v in node.items() if k != "status"}
    for node_id, old in list(seen.items()):
        if node_id in present:
            continue
        if now - old.get("last_seen", 0) > keep_seconds:
            del seen[node_id]
            continue
        if _identity_names(old) & present_names:
            # Same device came back with new Thread addresses (full re-join): forget the old entry
            del seen[node_id]
            continue
        topology["nodes"].append({**old, "status": "missing", "reachable": False})
