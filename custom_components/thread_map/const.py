"""Constants for Thread Map."""

DOMAIN = "thread_map"

CONF_URL = "url"
CONF_SCAN_INTERVAL = "scan_interval"  # minutes
CONF_QUERY_CHILDREN = "query_children"
CONF_SHOW_IN_SIDEBAR = "show_in_sidebar"
CONF_NAMES = "names"  # one "extaddr = Name" per line
CONF_REFRESH_MATTER = "refresh_matter_routers"

DEFAULT_URL = "http://127.0.0.1:8081"
DEFAULT_SCAN_INTERVAL = 5
DEFAULT_QUERY_CHILDREN = True
DEFAULT_SHOW_IN_SIDEBAR = True
DEFAULT_REFRESH_MATTER = True

PANEL_URL_PATH = "thread-map"
STATIC_URL = "/thread_map_static"
FRONTEND_FILE = "thread-map.js"

# Network Diagnostic TLVs requested from every router. Answered quickly by Thread 1.1+ routers.
# Not "threadVersion": a Thread 1.1 router leaves it out of the answer, and the OTBR then waits for the
# timeout (8 s instead of 0.16 s). The version comes from the neighbor table or a separate request.
DIAG_BASE_TYPES = ["extAddress", "rloc16", "route", "childTable", "leaderData", "mode", "ipv6Addresses"]
DIAG_VERSION_TYPES = ["threadVersion"]
# Thread 1.4 TLVs (signal strength per neighbor, child details). Older routers do not answer them,
# and the request then only ends with the timeout, so they are only asked from Thread 1.4 routers.
DIAG_RICH_TYPES = ["routerNeighbors", "children"]
DIAG_CHILD_TYPES = ["extAddress", "rloc16", "mode", "ipv6Addresses"]
THREAD_VERSION_1_4 = 5

DIAG_TIMEOUT = 8  # seconds, per router
DIAG_CHILD_TIMEOUT = 5

# Nodes that disappear stay on the map as "missing" for this long.
MISSING_KEEP_SECONDS = 24 * 3600

# Matter server schema that provides the network topology (OHF Matter Server).
MATTER_TOPOLOGY_SCHEMA = 13
# ThreadNetworkDiagnostics NeighborTable on endpoint 0: routers list their children with ext address + RLOC16
MATTER_NEIGHBOR_TABLE = "0/53/7"
# ThreadNetworkDiagnostics RoutingRole: 2 = sleepy end device; 3 end device, 4 REED, 5 router, 6 leader are always on.
# The cached role can be outdated (a REED may have become a router), so every always-on device is read.
MATTER_ROUTING_ROLE = "0/53/1"
MATTER_ALWAYS_ON_ROLES = (3, 4, 5, 6)
MATTER_READ_TIMEOUT = 10  # seconds per device

# mDNS services that Thread devices register via SRP and the border routers advertise on the LAN.
# Matched to nodes by IPv6 address; gives names that survive a re-join with new Thread addresses.
NAME_SERVICE_TYPES = {"_hap._udp.local.": "homekit"}
