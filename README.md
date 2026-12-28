# Thread Map for Home Assistant

A map of your Thread mesh: routers, border routers, end devices and the link quality between them.
It is similar to [Zigbee Map](https://codeberg.org/dan-danache/ha-zigbee-map), but for Thread.

Status: **early test version (0.1.12)**.

## What it shows

- **All Thread nodes** the border router can reach, not just Matter devices: Apple/Google/Nanoleaf border routers,
  HomeKit-over-Thread devices, Matter devices.
- **Roles**: leader, router, border router and end device. End devices are shown as full, always-on or sleepy.
- **Link quality per direction** (Thread LQ 0–3). Signal strength (dBm), link margin and error rates are shown
  where a Thread 1.4 router measures them (e.g. a current OpenThread Border Router).
- **Names** from these sources, in this order:
  1. Your own list (options)
  2. The Home Assistant device name of Matter devices
  3. The mDNS name of border routers (e.g. "Shapes 12AB")
  4. The HomeKit name of HomeKit-over-Thread devices (e.g. "Nanoleaf A19 3C7Q"). It stays the same when a
     device re-joins with a new address, so the device is recognised again.
  5. Manufacturer and model from the diagnostics
- **Problems**: routers that stop answering are marked. Nodes that disappeared stay on the map as "gone" for 24 h.
  If an update fails, the reason is shown above the map.

## Tabs

- **Map**: the mesh. Click a node or a link for details; nodes can be dragged, their positions are remembered per
  browser. Double-click releases a node. Mouse wheel zooms, dragging the background moves the view.
- **Devices**: all nodes as a table with name, MAC (extended address), type (manufacturer and model), area,
  protocol (Matter, HomeKit) and Thread role. Click a column header to sort, use the search field to filter.
  Clicking a row opens the device on the map. The area is the Home Assistant area of Matter devices; devices
  that are not in Home Assistant (e.g. paired only with Apple Home) have none.
- **About**: version, developer, license, libraries and data sources.

The interface is in German and English and follows the language of your Home Assistant profile (other languages
fall back to English).

The map is available in the sidebar ("Thread Map") and as a dashboard card:

```yaml
type: custom:thread-map-card
title: Thread       # optional
height: 420         # optional, px
```

## Requirements

- Home Assistant 2026.9 or newer
- An **OpenThread Border Router with the REST API under `/api/`** (`/api/node`, `/api/actions`,
  `/api/diagnostics`). This is ot-br-posix from 2025 on, e.g. the Docker image `openthread/border-router` or a
  current OTBR add-on. Home Assistant reaches it through the URL of the "Open Thread Border Router" integration.

  The border router's own state (role, RLOC16, network name, leader) is read from the older `/node` endpoint.
  Some ot-br-posix versions serve `/api/node` as a snapshot from the agent's start that is never refreshed:
  after a restart it keeps reporting `"state": "disabled"` although the border router is a router again.
  If the agent has no `/node` endpoint, `/api/node` is used.
- Optional: the Matter integration with an OHF Matter Server that provides the network topology (schema 13+,
  e.g. matter.js server 1.5). It is used for names; without it the map works the same.

## How it works and radio load

Every update (default every 5 min) the border router asks each router once for its diagnostics. These are the
same queries the OTBR web UI topology page sends. Routers answer within milliseconds.

The Thread 1.4 values (signal strength per neighbour, child details) are only requested from Thread 1.4 routers,
because older routers simply let the request time out.

End devices are only asked for their address if their parent is not a Thread 1.4 router. This applies only to
end devices that are always listening; sleepy devices are never woken up.

The Matter topology comes from the Matter Server's cache. That cache can be outdated (a device does not report its
neighbour table again after every change), so each update first reads the neighbour tables of the always-on Matter
devices, one short request each (option, on by default). Sleepy devices are not asked. **Refresh now** also lets
the Matter Server re-read the Thread tables of every online device, sleepy ones included: they answer when they next
wake up, the server waits at most 30 s.

Sleepy Matter devices below a parent older than Thread 1.4: the border router only learns their short address
(RLOC16), the Matter Server only their extended address. Thread Map joins the two through the routers' Matter
neighbour tables (also from the cache). If those are not up to date yet and a parent has as many anonymous
children as Matter end devices, a single pair is merged; with several, the anonymous entries are hidden and the
Matter devices are shown at their parent without short address, rather than guessing which is which.

The Matter cache can be out of date: a device that goes offline (for example a lamp switched off at the wall)
keeps its last neighbour table there. Thread Map ignores the tables and connections of offline Matter devices,
uses a short address from Matter only if the border router's live view allows it, and drops a Matter connection
of an end device to a Thread 1.4 parent whose complete child list no longer contains that device. An offline
Matter device that the border router does not see either is shown as unreachable.

## Installation

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=its-really-me&repository=ha-thread-map&category=integration)

Home Assistant 2026.11 or newer: open the link above, or go to *Settings → Marketplace*, add
`https://github.com/its-really-me/ha-thread-map` as a custom repository of type *Integration* and install
"Thread Map". Then add it under *Settings → Devices & services → Add integration → Thread Map*.

Home Assistant 2026.9 and 2026.10 with HACS: add the same URL in HACS as a custom repository of type
*Integration*, install "Thread Map" and restart Home Assistant.

<!-- ha-marketplace:exclude-start -->
Manual: copy `custom_components/thread_map` to `/config/custom_components/` and restart.
For Home Assistant on Kubernetes, `scripts/deploy-k8s.sh <ssh-host> [namespace] [deployment] [container]` copies it
into the pod; restart Home Assistant afterwards (`kubectl rollout restart`).
<!-- ha-marketplace:exclude-end -->

## Options

| Option | Meaning |
|---|---|
| Update interval | Minutes between updates (1–60, default 5) |
| Ask end devices for their address | See above; off = end devices of older parents stay anonymous |
| Read the neighbour tables of Matter routers | See above; off = only the Matter Server's cache (no extra radio traffic) |
| Show in sidebar | Off = only the dashboard card |
| Own names | One line per device: `extended-address = Name` or `HomeKit name = Name`; `#` starts a comment |

## Development

`python3 tests/test_topology.py` tests the merging of the sources without Home Assistant.

The card (`custom_components/thread_map/frontend/thread-map.js`) is a single file without external libraries or a
build step. Its URL carries the integration version, so raise `version` in `manifest.json` together with
`TM_VERSION` to make browsers load a changed card.

## Contact

Kai Steuernagel · [www.steuernagel.net](https://www.steuernagel.net)

## License

MIT
