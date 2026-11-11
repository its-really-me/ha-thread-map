# Thread Map for Home Assistant

A map of your Thread mesh: routers, border routers, end devices and the link quality between them.
It is similar to [Zigbee Map](https://codeberg.org/dan-danache/ha-zigbee-map), but for Thread.

Status: **early test version (0.1)**.

## What it shows

- **All Thread nodes** the border router can reach, not just Matter devices: Apple/Google/Nanoleaf border routers,
  HomeKit-over-Thread devices, Matter devices.
- **Roles**: leader, router, border router and end device. End devices are shown as full, always-on or sleepy.
- **Link quality per direction** (Thread LQ 0–3). Signal strength (dBm), link margin and error rates are shown
  where a Thread 1.4 router measures them (e.g. a current OpenThread Border Router).
- **Names** from three sources, in this order:
  1. Your own list (options)
  2. The Home Assistant device name of Matter devices
  3. The mDNS name of border routers (e.g. "Shapes 12AB")
- **Problems**: routers that stop answering are marked. Nodes that disappeared stay on the map as "gone" for 24 h.

The map is available in the sidebar ("Thread Map") and as a dashboard card:

```yaml
type: custom:thread-map-card
title: Thread       # optional
height: 420         # optional, px
```

Nodes can be dragged; their positions are remembered per browser. Double-click releases a node.

## Requirements

- Home Assistant 2026.9 or newer
- An **OpenThread Border Router with the REST API under `/api/`** (`/api/node`, `/api/actions`,
  `/api/diagnostics`). This is ot-br-posix from 2025 on, e.g. the Docker image `openthread/border-router` or a
  current OTBR add-on. Home Assistant reaches it through the URL of the "Open Thread Border Router" integration.
- Optional: the Matter integration with an OHF Matter Server that provides the network topology (schema 13+,
  e.g. matter.js server 1.5). It is used for names; without it the map works the same.

## How it works and radio load

Every update (default every 5 min) the border router asks each router once for its diagnostics. These are the
same queries the OTBR web UI topology page sends. Routers answer within milliseconds.

The Thread 1.4 values (signal strength per neighbour, child details) are only requested from Thread 1.4 routers,
because older routers simply let the request time out.

End devices are only asked for their address if their parent is not a Thread 1.4 router. This applies only to
end devices that are always listening; sleepy devices are never woken up.

The Matter topology is read from the Matter Server's cache and causes no extra radio traffic.

## Installation

HACS (custom repository): add this repository as type *Integration*, install "Thread Map" and restart Home
Assistant. Then go to *Settings → Devices & services → Add integration → Thread Map*.

Manual: copy `custom_components/thread_map` to `/config/custom_components/` and restart.
`scripts/deploy-k8s.sh` does this for Home Assistant running on Kubernetes.

## Options

| Option | Meaning |
|---|---|
| Update interval | Minutes between updates (1–60, default 5) |
| Ask end devices for their address | See above; off = end devices of older parents stay anonymous |
| Show in sidebar | Off = only the dashboard card |
| Own names | One line per device: `extended-address = Name` |

## Development

`python3 tests/test_topology.py` tests the merging of the sources without Home Assistant.

## License

MIT
