"""Tests for topology.py with real diagnostic answers (ot-br-posix REST, Nov 2026).

Runs without Home Assistant:  python3 -m pytest tests/  or  python3 tests/test_topology.py
"""

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "topology", Path(__file__).parents[1] / "custom_components/thread_map/topology.py"
)
topology = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(topology)

OTBR, NANO, LAMP = "1a2b3c4d5e6f7081", "f0e1d2c3b4a59687", "9a8b7c6d5e4f3021"

NODE = {
    "extAddress": OTBR,
    "rloc16": "0xf800",
    "networkName": "Testnetz",
    "extPanId": "1111111111111111",
    "state": "router",
    "leaderData": {"partitionId": 1, "leaderRouterId": 33},
}


def route(*entries):
    return {"idSequence": 1, "routeData": [{"routeId": r, "linkQualityIn": i, "linkQualityOut": o, "routeCost": 1} for r, i, o in entries]}


def otbr_snapshot(with_lamp_answer=True, children_of_nano=()):
    routers = {
        "0xf800": {
            "extAddress": OTBR, "rloc16": "0xf800", "routerId": 62, "threadVersion": 5, "isBorderRouter": True,
            "vendorName": "OpenThread", "vendorModel": "BorderRouter",
            "route": route((33, 3, 3), (48, 3, 3), (62, 0, 0)),
            "childTable": [],
            "routerNeighbors": [
                {"rloc16": "0x8400", "extAddress": NANO, "averageRssi": -54, "lastRssi": -55, "linkMargin": 46, "frameErrorRate": 0, "messageErrorRate": 0},
                {"rloc16": "0xc000", "extAddress": LAMP, "averageRssi": -72, "lastRssi": -72, "linkMargin": 28, "frameErrorRate": 0, "messageErrorRate": 0},
            ],
            "children": [],
        },
        "0x8400": {
            "extAddress": NANO, "rloc16": "0x8400", "routerId": 33, "threadVersion": 4, "isBorderRouter": True,
            "vendorName": "", "vendorModel": "",
            "route": route((33, 0, 0), (48, 3, 3), (62, 3, 3)),
            "childTable": [{"childId": 107, "timeout": 12, "linkQuality": 3, "mode": {"rxOnWhenIdle": True, "fullThreadDevice": False}}] if children_of_nano else [],
        },
    }
    errors = []
    if with_lamp_answer:
        routers["0xc000"] = {
            "extAddress": LAMP, "rloc16": "0xc000", "routerId": 48, "threadVersion": 2,
            "route": route((33, 2, 2), (48, 0, 0), (62, 3, 3)), "childTable": [],
        }
    else:
        errors.append({"source": "otbr", "rloc16": "0xc000", "error": "no_response"})
    return {"node": NODE, "routers": routers, "children": dict(children_of_nano), "errors": errors}


def by_id(topo):
    return {n["id"]: n for n in topo["nodes"]}


def link_between(topo, a, b):
    for l in topo["links"]:
        if {l["source"], l["target"]} == {a, b}:
            return l
    return None


def test_three_routers_names_and_roles():
    mdns = {NANO: {"name": "Shapes 12AB", "vendor": "Nanoleaf", "model": "NL42", "thread_version": "1.3.0"},
            OTBR: {"name": "OpenThread BorderRouter #7081", "vendor": "OpenThread", "model": "BorderRouter"}}
    topo = topology.build_topology(otbr_snapshot(), mdns, None, {LAMP: "Essentials-Lampe"})
    nodes = by_id(topo)
    assert set(nodes) == {OTBR, NANO, LAMP}
    assert nodes[NANO]["role"] == "leader" and nodes[NANO]["is_border_router"]
    assert nodes[NANO]["name"] == "Shapes 12AB" and nodes[NANO]["name_source"] == "mdns"
    assert nodes[LAMP]["name"] == "Essentials-Lampe" and nodes[LAMP]["name_source"] == "manual"
    assert nodes[LAMP]["thread_version"] == "1.1" and not nodes[LAMP]["is_border_router"]
    assert nodes[OTBR]["is_self"] and nodes[OTBR]["thread_version"] == "1.4"
    assert len(topo["links"]) == 3
    # RSSI measured at otbr for frames from the lamp
    l = link_between(topo, OTBR, LAMP)
    side = l["fwd"] if l["source"] == LAMP else l["rev"]
    assert side["rssi"] == -72 and side["measured"]
    # Lamp <-> Shapes: each direction uses the receiver's own measurement (linkQualityIn)
    assert topology.norm_rloc("8400") == "0x8400"
    l2 = link_between(topo, NANO, LAMP)
    to_nano = l2["fwd"] if l2["source"] == LAMP else l2["rev"]
    to_lamp = l2["rev"] if l2["source"] == LAMP else l2["fwd"]
    assert to_nano["quality"] == 3 and to_nano["measured"]  # Shapes hears the lamp with LQ 3
    assert to_lamp["quality"] == 2 and to_lamp["measured"]  # the lamp hears the Shapes with LQ 2


def test_router_not_answering_keeps_address_from_neighbor_table():
    topo = topology.build_topology(otbr_snapshot(with_lamp_answer=False), {}, None, {})
    nodes = by_id(topo)
    assert nodes[LAMP]["reachable"] is False
    assert topo["errors"][0]["node"] == LAMP
    topology.apply_missing(topo, {}, 1000.0, 3600)
    assert by_id(topo)[LAMP]["status"] == "unreachable"


def test_anonymous_child_gets_name_from_matter_by_rloc():
    snap = otbr_snapshot(children_of_nano=[])
    snap["routers"]["0x8400"]["childTable"] = [{"childId": 1, "timeout": 240, "linkQuality": 2, "mode": {"rxOnWhenIdle": False}}]
    matter = {
        "nodes": [{"id": "n5", "kind": "matter", "network_type": "thread", "node_id": 5, "rloc16": 0x8401,
                   "ext_address": "AABBCCDDEEFF0011", "ha_device_id": "dev1", "ha_name": "Fensterkontakt",
                   "ha_area": "Büro"}],
        "connections": [],
    }
    topo = topology.build_topology(snap, {}, matter, {})
    nodes = by_id(topo)
    child = nodes["aabbccddeeff0011"]
    assert child["role"] == "child" and child["child_type"] == "sed"
    assert child["name"] == "Fensterkontakt" and child["matter"]["ha_device_id"] == "dev1"
    assert child["area"] == "Büro"
    l = link_between(topo, NANO, "aabbccddeeff0011")
    assert l["kind"] == "child"
    side = l["fwd"] if l["source"] == "aabbccddeeff0011" else l["rev"]
    assert side["quality"] == 2


BUTTON, SENSOR = "1112131415161718", "2122232425262728"


def matter_children_snapshot(n_children):
    """Nano (0x8400, Thread 1.3) has sleepy children; Matter knows them only by extended address."""
    snap = otbr_snapshot()
    snap["routers"]["0x8400"]["childTable"] = [
        {"childId": i + 1, "timeout": 12, "linkQuality": 3, "mode": {"rxOnWhenIdle": False}} for i in range(n_children)
    ]
    devices = [(BUTTON, "Taster"), (SENSOR, "Bewegungsmelder")][:n_children]
    matter = {
        "nodes": [{"id": "1", "kind": "matter", "node_id": 1, "role": "router", "ext_address": NANO.upper(),
                   "ha_name": "Shapes"}]
        + [{"id": str(i + 2), "kind": "matter", "node_id": i + 2, "role": "sleepy_end_device",
            "ext_address": ext.upper(), "ha_name": name} for i, (ext, name) in enumerate(devices)],
        "connections": [{"source": "1", "target": str(i + 2), "network": "thread", "strength": "strong",
                         "target_to_source": {"strength": "strong", "lqi": 3, "rssi": -9}, "path_cost": 0}
                        for i in range(n_children)],
    }
    return snap, matter


def test_matter_neighbor_table_gives_rloc_of_sleepy_child():
    # raw attribute 0/53/7 as the Matter server stores it: "0" = ExtAddress (int), "2" = Rloc16, "13" = IsChild
    table = [{"0": int(BUTTON, 16), "1": 6, "2": 0x8401, "5": 3, "6": -55, "13": True},
             {"0": int(OTBR, 16), "2": 0xF800, "13": False}]
    rlocs = topology.matter_neighbor_rlocs([table, None, "kaputt"])
    assert rlocs == {BUTTON: "0x8401", OTBR: "0xf800"}
    snap, matter = matter_children_snapshot(1)
    matter["nodes"][1]["rloc16"] = rlocs[BUTTON]
    nodes = by_id(topology.build_topology(snap, {}, matter, {}))
    assert "rloc-0x8401" not in nodes
    assert nodes[BUTTON]["rloc16"] == "0x8401" and nodes[BUTTON]["name"] == "Taster"


def test_single_anonymous_child_merged_with_matter_device_of_same_parent():
    snap, matter = matter_children_snapshot(1)
    topo = topology.build_topology(snap, {}, matter, {})
    nodes = by_id(topo)
    assert "rloc-0x8401" not in nodes  # no duplicate
    button = nodes[BUTTON]
    assert button["rloc16"] == "0x8401" and button["parent"] == "0x8400" and button["child_type"] == "sed"
    l = link_between(topo, NANO, BUTTON)
    side = l["fwd"] if l["source"] == BUTTON else l["rev"]
    assert l["kind"] == "child" and side["quality"] == 3 and side["measured"]


def test_several_anonymous_children_dropped_when_matter_devices_cover_them():
    snap, matter = matter_children_snapshot(2)
    topo = topology.build_topology(snap, {}, matter, {})
    nodes = by_id(topo)
    assert not [n for n in nodes if n.startswith("rloc-")]  # which RLOC16 is which is unknown: no guessing
    for ext in (BUTTON, SENSOR):
        assert nodes[ext]["parent"] == "0x8400" and not nodes[ext].get("rloc16")
        assert link_between(topo, NANO, ext)["kind"] == "child"
    # more anonymous children than Matter devices: keep everything as it is
    snap, matter = matter_children_snapshot(2)
    matter["nodes"].pop()
    matter["connections"].pop()
    nodes = by_id(topology.build_topology(snap, {}, matter, {}))
    assert "rloc-0x8401" in nodes and "rloc-0x8402" in nodes and BUTTON in nodes


def test_offline_matter_router_keeps_no_stale_links_or_rlocs():
    """A Matter lamp switched off at the wall: the Matter server still reports its last neighbor table."""
    snap = otbr_snapshot()
    # The button moved from the (now off) lamp to otbr, which lists it in its complete children TLV
    snap["routers"]["0xf800"]["childTable"] = [{"childId": 7, "timeout": 240, "linkQuality": 3, "mode": {"rxOnWhenIdle": False}}]
    snap["routers"]["0xf800"]["children"] = [{"rloc16": "0xf807", "extAddress": BUTTON}]
    off_lamp = "3132333435363738"
    matter = {
        "nodes": [
            {"id": "1", "kind": "matter", "node_id": 1, "role": "router", "ext_address": off_lamp.upper(),
             "ha_name": "Stehlampe", "available": False},
            {"id": "2", "kind": "matter", "node_id": 2, "role": "sleepy_end_device", "ext_address": BUTTON.upper(),
             "rloc16": "0x6401", "ha_name": "Taster", "available": True},  # stale RLOC16 under the lamp (router 25)
            {"id": "3", "kind": "matter", "node_id": 3, "role": "sleepy_end_device", "ext_address": SENSOR.upper(),
             "ha_name": "Bewegungsmelder", "available": True},
            {"id": "br", "kind": "border_router", "role": "router", "ext_address": OTBR.upper()},
        ],
        "connections": [
            {"source": "1", "target": "2", "network": "thread", "strength": "strong"},
            {"source": "1", "target": "br", "network": "thread", "strength": "strong"},
            {"source": "2", "target": "br", "network": "thread", "strength": "strong"},
            # cached: the sensor was a child of otbr once, otbr's complete child list says it is not any more
            {"source": "3", "target": "br", "network": "thread", "strength": "medium"},
        ],
    }
    topo = topology.build_topology(snap, {}, matter, {})
    nodes = by_id(topo)
    assert nodes[BUTTON]["rloc16"] == "0xf807" and nodes[BUTTON]["parent"] == "0xf800"
    assert "rloc-0x6401" not in nodes
    button_links = [l for l in topo["links"] if BUTTON in (l["source"], l["target"])]
    assert len(button_links) == 1 and link_between(topo, OTBR, BUTTON)["kind"] == "child"
    assert not [l for l in topo["links"] if off_lamp in (l["source"], l["target"])]
    assert nodes[off_lamp]["reachable"] is False and nodes[off_lamp]["name"] == "Stehlampe"
    assert link_between(topo, OTBR, SENSOR) is None
    topology.apply_missing(topo, {}, 1000.0, 3600)
    assert by_id(topo)[off_lamp]["status"] == "unreachable"


def test_matter_rloc_of_unknown_router_is_ignored():
    snap, matter = matter_children_snapshot(1)
    matter["nodes"][1]["rloc16"] = "0x2801"  # router 10 is not in the network
    nodes = by_id(topology.build_topology(snap, {}, matter, {}))
    assert "rloc-0x2801" not in nodes
    # merged with the anonymous child of its Matter parent instead
    assert nodes[BUTTON]["rloc16"] == "0x8401" and "rloc-0x8401" not in nodes


def test_missing_node_stays_visible():
    seen = {}
    topo1 = topology.build_topology(otbr_snapshot(), {}, None, {})
    topology.apply_missing(topo1, seen, 1000.0, 3600)
    snap = otbr_snapshot()
    del snap["routers"]["0xc000"]
    for r in snap["routers"].values():
        r["route"]["routeData"] = [e for e in r["route"]["routeData"] if e["routeId"] != 48]
        r["routerNeighbors"] = [n for n in r.get("routerNeighbors", []) if n["extAddress"] != LAMP]
    topo2 = topology.build_topology(snap, {}, None, {})
    topology.apply_missing(topo2, seen, 2000.0, 3600)
    assert by_id(topo2)[LAMP]["status"] == "missing"
    topo3 = topology.build_topology(snap, {}, None, {})
    topology.apply_missing(topo3, seen, 1000.0 + 3601, 3600)
    assert LAMP not in by_id(topo3)


def test_homekit_name_survives_rejoin():
    seen = {}
    snap = otbr_snapshot()
    snap["routers"]["0xc000"]["ipv6Addresses"] = ["fd00:aaaa:bbbb::ff:fe00:c000", "fd11:2222:3333:1:9803:3081:2fae:c654", "fe80::1"]
    snap["node"] = {**NODE, "rlocAddress": "fd00:aaaa:bbbb::ff:fe00:f800"}
    services = {"fd11:2222:3333:1:9803:3081:2fae:c654": [{"name": "Nanoleaf A19 3C7Q", "kind": "homekit", "model": "NL45"}]}
    topo1 = topology.build_topology(snap, {}, None, {}, services)
    lamp = by_id(topo1)[LAMP]
    assert lamp["name"] == "Nanoleaf A19 3C7Q" and lamp["name_source"] == "homekit" and lamp["model"] == "NL45"
    assert lamp["addresses"] == ["fd11:2222:3333:1:9803:3081:2fae:c654"]  # mesh-local and link-local filtered
    topology.apply_missing(topo1, seen, 1000.0, 3600)

    # Lamp re-joins: new extended address, new router id, new address, mDNS name gets a " 1"
    new_ext = "8f7e6d5c4b3a2910"
    snap2 = otbr_snapshot()
    del snap2["routers"]["0xc000"]
    snap2["node"] = snap["node"]
    for r in snap2["routers"].values():
        r["route"]["routeData"] = [e for e in r["route"]["routeData"] if e["routeId"] != 48] + [{"routeId": 27, "linkQualityIn": 3, "linkQualityOut": 2, "routeCost": 1}]
        r["routerNeighbors"] = [n for n in r.get("routerNeighbors", []) if n["extAddress"] != LAMP]
    snap2["routers"]["0x6c00"] = {"extAddress": new_ext, "rloc16": "0x6c00", "routerId": 27, "route": route((33, 3, 3), (62, 2, 3)),
                                  "childTable": [], "ipv6Addresses": ["fd11:2222:3333:1:60b2:76dd:2ded:5830"]}
    services2 = {"fd11:2222:3333:1:60b2:76dd:2ded:5830": [{"name": "Nanoleaf A19 3C7Q 1", "kind": "homekit", "model": "NL45"}]}
    manual = {topology.service_base_name("Nanoleaf A19 3C7Q"): "Flurlampe"}
    topo2 = topology.build_topology(snap2, {}, None, manual, services2)
    topology.apply_missing(topo2, seen, 2000.0, 3600)
    nodes = by_id(topo2)
    assert nodes[new_ext]["name"] == "Flurlampe" and nodes[new_ext]["name_source"] == "manual"
    assert LAMP not in nodes  # same HomeKit base name -> recognised as the re-joined lamp

    # With the manual name on both, the old entry is recognised as the same device and dropped
    seen = {}
    topo1 = topology.build_topology(snap, {}, None, manual, services)
    topology.apply_missing(topo1, seen, 1000.0, 3600)
    topo2 = topology.build_topology(snap2, {}, None, manual, services2)
    topology.apply_missing(topo2, seen, 2000.0, 3600)
    assert LAMP not in by_id(topo2)


def test_merge_live_node_replaces_stale_api_node():
    # /api/node as ot-br-posix served it: snapshot from the agent's start, never refreshed
    stale = {"extAddress": OTBR, "state": "disabled", "rloc16": "0x0000", "networkName": "", "rlocAddress": "::",
             "routerCount": 0, "extPanId": "1111111111111111",
             "leaderData": {"partitionId": 65556, "leaderRouterId": 0}}
    # GET /node from the same agent, live (camelCase, as ot-br-posix sent it in Nov 2026)
    legacy = {"baId": "0a1b2c3d", "baState": "", "state": "router", "routerCount": 5,
              "rlocAddress": "fd11:2222:3333:4444:0:ff:fe00:f800", "extAddress": OTBR, "networkName": "Testnetz",
              "rloc16": "0xf800", "routerId": 62,
              "leaderData": {"partitionId": 1, "weighting": 65, "dataVersion": 100, "stableDataVersion": 164,
                             "leaderRouterId": 33},
              "extPanId": "1111111111111111"}
    node = topology.merge_live_node(stale, legacy)
    assert node["state"] == "router" and node["rloc16"] == "0xf800" and node["networkName"] == "Testnetz"
    assert node["leaderData"]["leaderRouterId"] == 33 and node["routerCount"] == 5 and node["routerId"] == 62
    assert node["rlocAddress"].endswith("fe00:f800")
    # older agents: PascalCase, role and RLOC16 as numbers
    old = topology.merge_live_node(stale, {"State": 3, "Rloc16": 0xF800, "NumOfRouter": 3,
                                           "LeaderData": {"PartitionId": 1, "LeaderRouterId": 33}})
    assert old["state"] == "router" and old["rloc16"] == "0xf800" and old["routerCount"] == 3
    assert old["leaderData"] == {"partitionId": 1, "leaderRouterId": 33}
    # older agents send the role as a number
    assert topology.merge_live_node(stale, {"State": 4})["state"] == "leader"
    # unusable legacy answers leave /api/node as it is
    assert topology.merge_live_node(stale, None) == stale
    assert topology.merge_live_node(stale, {"State": ""})["state"] == "disabled"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
