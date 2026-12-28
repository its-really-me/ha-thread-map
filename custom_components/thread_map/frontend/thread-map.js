// Thread Map – panel (sidebar) and dashboard card for the thread_map integration.
// No external libraries: small force layout in SVG, data via websocket "thread_map/subscribe".

const TM_VERSION = "0.1.12";
const POS_KEY = "thread-map-positions";
const TAB_KEY = "thread-map-tab";
const TABS = ["map", "devices", "about"];

// Shown in the "About" tab. An empty name is left out.
const DEVELOPER = { name: "Kai Steuernagel", web: "https://www.steuernagel.net" };

const I18N = {
  en: {
    leader: "Leader", router: "Router", child: "End device", unknown: "Unknown",
    border_router: "Border router", self: "this border router",
    fed: "full end device", med: "end device (always on)", sed: "sleepy end device",
    online: "online", unreachable: "not answering", missing: "gone",
    refresh: "Refresh now", reset: "Reset layout", updated: "updated",
    routers: "routers", children: "end devices", loading: "Loading Thread map …",
    not_setup: "Thread Map is not set up.", failed: "Last update failed",
    name: "Name", role: "Role", status: "Status", thread: "Thread version", ext: "Extended address",
    rloc: "RLOC16", router_id: "Router ID", vendor: "Vendor / model", matter: "Matter",
    device: "open device", last_seen: "Last seen", links: "Links", none: "none",
    quality: "Link quality", rssi: "Signal", margin: "Link margin", errors_rate: "Frame / message errors",
    measured: "measured by receiver", reported: "reported", name_source: "Name from",
    src_manual: "own list", src_matter: "Matter", src_mdns: "mDNS", src_vendor: "diagnostics", src_homekit: "HomeKit",
    service: "Service", addresses: "IPv6 (OMR)",
    no_response: "does not answer diagnostic queries", matter_server_too_old: "Matter server too old for topology",
    hint_drag: "Drag nodes to arrange them, double-click to release. Mouse wheel zooms, dragging the background moves the view.", close: "Close",
    legend_q: "Link quality", child_link: "end device link", mdns_host: "mDNS host",
    via: "Source", timeout: "Child timeout",
    err_not_attached: "the border router is not connected to a Thread network (state {state})",
    err_no_own_answer: "the border router does not answer its own diagnostic query",
    err_unreachable: "OTBR REST API not reachable",
    err_http: "OTBR REST API answered with HTTP {status}",
    err_bad_answer: "unexpected answer from the OTBR REST API (version too old?)",
    tab_map: "Map", tab_devices: "Devices", tab_about: "About",
    col_name: "Name", col_mac: "MAC (extended address)", col_type: "Type", col_area: "Area",
    col_protocol: "Protocol", col_role: "Thread role", search: "Search …", no_devices: "No devices found.",
    about_text: "Shows the Thread mesh of your network: routers, end devices and how well they reach each other. The data comes from the OpenThread Border Router, Matter and mDNS.",
    version: "Version", developer: "Developer", email: "E-mail", web: "Web", license: "License",
    libraries: "Libraries", libraries_none: "none – only Home Assistant and the browser's built-in functions",
    sources: "Data sources", sources_text: "OpenThread Border Router (REST API), Home Assistant: Thread, Matter, Zeroconf (mDNS)",
  },
  de: {
    leader: "Leader", router: "Router", child: "Endgerät", unknown: "Unbekannt",
    border_router: "Border Router", self: "dieser Border Router",
    fed: "vollwertiges Endgerät", med: "Endgerät (immer an)", sed: "schlafendes Endgerät",
    online: "online", unreachable: "antwortet nicht", missing: "verschwunden",
    refresh: "Jetzt aktualisieren", reset: "Anordnung zurücksetzen", updated: "aktualisiert",
    routers: "Router", children: "Endgeräte", loading: "Thread-Karte wird geladen …",
    not_setup: "Thread Map ist nicht eingerichtet.", failed: "Letzte Aktualisierung fehlgeschlagen",
    name: "Name", role: "Rolle", status: "Status", thread: "Thread-Version", ext: "Erweiterte Adresse",
    rloc: "RLOC16", router_id: "Router-ID", vendor: "Hersteller / Modell", matter: "Matter",
    device: "Gerät öffnen", last_seen: "Zuletzt gesehen", links: "Verbindungen", none: "keine",
    quality: "Verbindungsqualität", rssi: "Signal", margin: "Linkreserve", errors_rate: "Frame-/Nachrichtenfehler",
    measured: "vom Empfänger gemessen", reported: "gemeldet", name_source: "Name aus",
    src_manual: "eigener Liste", src_matter: "Matter", src_mdns: "mDNS", src_vendor: "Diagnose", src_homekit: "HomeKit",
    service: "Dienst", addresses: "IPv6 (OMR)",
    no_response: "antwortet nicht auf Diagnoseabfragen", matter_server_too_old: "Matter Server zu alt für Topologie",
    hint_drag: "Knoten zum Anordnen ziehen, Doppelklick löst sie wieder. Mausrad zoomt, Ziehen auf freier Fläche verschiebt die Ansicht.", close: "Schließen",
    legend_q: "Verbindungsqualität", child_link: "Endgeräte-Verbindung", mdns_host: "mDNS-Host",
    via: "Quelle", timeout: "Kind-Timeout",
    err_not_attached: "Border Router ist mit keinem Thread-Netz verbunden (Status {state})",
    err_no_own_answer: "Border Router antwortet nicht auf seine eigene Diagnoseabfrage",
    err_unreachable: "OTBR-REST-API nicht erreichbar",
    err_http: "OTBR-REST-API antwortet mit HTTP {status}",
    err_bad_answer: "unerwartete Antwort der OTBR-REST-API (Version zu alt?)",
    tab_map: "Karte", tab_devices: "Geräte", tab_about: "Info",
    col_name: "Name", col_mac: "MAC (erw. Adresse)", col_type: "Typ", col_area: "Bereich",
    col_protocol: "Protokoll", col_role: "Thread-Rolle", search: "Suchen …", no_devices: "Keine Geräte gefunden.",
    about_text: "Zeigt das Thread-Netz: Router, Endgeräte und wie gut sie einander erreichen. Die Daten kommen vom OpenThread Border Router, von Matter und aus mDNS.",
    version: "Version", developer: "Entwickler", email: "E-Mail", web: "Web", license: "Lizenz",
    libraries: "Bibliotheken", libraries_none: "keine – nur Home Assistant und eingebaute Funktionen des Browsers",
    sources: "Datenquellen", sources_text: "OpenThread Border Router (REST-API), Home Assistant: Thread, Matter, Zeroconf (mDNS)",
  },
};

const Q_COLORS = { 3: "#43a047", 2: "#c0ca33", 1: "#fb8c00", 0: "#e53935" };
const Q_UNKNOWN = "#9e9e9e";

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

// Fill "{name}" placeholders of a translation
function fmt(text, params) {
  return text.replace(/\{(\w+)\}/g, (m, key) => (params && params[key] != null ? String(params[key]) : m));
}

// "vor 9 Tagen" instead of "vor 12.635 Minuten": pick the largest fitting unit.
function relTime(hass, epochSeconds) {
  const rtf = new Intl.RelativeTimeFormat(lang(hass), { numeric: "auto" });
  const secs = Math.round(epochSeconds - Date.now() / 1000);
  const abs = Math.abs(secs);
  if (abs < 60) return rtf.format(0, "minute");
  if (abs < 3600) return rtf.format(Math.round(secs / 60), "minute");
  if (abs < 86400) return rtf.format(Math.round(secs / 3600), "hour");
  return rtf.format(Math.round(secs / 86400), "day");
}

function lang(hass) {
  const l = (hass?.locale?.language || hass?.language || "en").slice(0, 2);
  return I18N[l] ? l : "en";
}

function loadPositions() {
  try {
    return JSON.parse(localStorage.getItem(POS_KEY) || "{}") || {};
  } catch (e) {
    return {};
  }
}

function savePositions(pos) {
  const pinned = {};
  for (const [id, p] of Object.entries(pos)) if (p.pinned) pinned[id] = { x: Math.round(p.x), y: Math.round(p.y), pinned: true };
  try {
    localStorage.setItem(POS_KEY, JSON.stringify(pinned));
  } catch (e) {
    /* private mode etc. */
  }
}

function loadTab() {
  try {
    const tab = localStorage.getItem(TAB_KEY);
    return TABS.includes(tab) ? tab : "map";
  } catch (e) {
    return "map";
  }
}

function saveTab(tab) {
  try {
    localStorage.setItem(TAB_KEY, tab);
  } catch (e) {
    /* private mode etc. */
  }
}

const ROLE_ORDER = { leader: 0, router: 1, child: 2, unknown: 3 };

// Protocols a device is known by, besides Thread itself
function protocols(node) {
  const list = [];
  if (node.matter) list.push("Matter");
  if (node.service?.kind === "homekit") list.push("HomeKit");
  return list;
}

function linkQuality(link) {
  const qs = [link.fwd?.quality, link.rev?.quality].filter((q) => q !== undefined && q !== null);
  return qs.length ? Math.min(...qs) : null;
}

function linkRssi(link) {
  const rs = [link.fwd?.rssi, link.rev?.rssi].filter((r) => typeof r === "number" && r !== 127 && r < 0);
  return rs.length ? Math.min(...rs) : null;
}

function shortId(node) {
  if (node.ext_address) return node.ext_address.slice(0, 4) + "…" + node.ext_address.slice(-4);
  return node.rloc16 || node.id;
}

class ThreadMapView extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._pos = loadPositions();
    this._payload = null;
    this._selected = null; // {type: "node"|"link", id}
    this._error = null;
    this._busy = false;
    this._drag = null;
    this._built = false;
    this._tab = loadTab();
    this._sort = { key: "role", dir: 1 };
    this._filter = "";
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first && this.isConnected) this._subscribe();
  }

  set entryId(id) {
    this._entryId = id;
  }

  connectedCallback() {
    if (!this._built) this._build();
    else this._resize?.observe(this.shadowRoot.querySelector(".canvas"));
    if (this._hass && !this._unsubP) this._subscribe();
    this._timer = setInterval(() => this._renderToolbar(), 30000);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    this._resize?.disconnect();
    if (this._unsubP) {
      this._unsubP.then((unsub) => unsub && unsub()).catch(() => {});
      this._unsubP = null;
    }
  }

  get t() {
    return I18N[lang(this._hass)];
  }

  _subscribe() {
    const msg = { type: "thread_map/subscribe" };
    if (this._entryId) msg.entry_id = this._entryId;
    this._unsubP = this._hass.connection
      .subscribeMessage((payload) => {
        this._payload = payload;
        this._error = null;
        this._layout();
        this._render();
      }, msg)
      .catch((err) => {
        this._error = err?.code === "not_found" ? this.t.not_setup : err?.message || String(err);
        this._unsubP = null;
        this._render();
      });
  }

  async _refresh() {
    if (this._busy) return;
    this._busy = true;
    this._renderToolbar();
    try {
      await this._hass.callWS({ type: "thread_map/refresh", ...(this._entryId ? { entry_id: this._entryId } : {}) });
    } catch (err) {
      this._error = err?.message || String(err);
    }
    this._busy = false;
    this._renderToolbar();
  }

  _build() {
    this._built = true;
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; height: 100%; color: var(--primary-text-color); font-family: var(--paper-font-body1_-_font-family, inherit); }
        .wrap { display: flex; flex-direction: column; height: 100%; min-height: 240px; }
        .toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; padding: 8px 12px; font-size: 14px; border-bottom: 1px solid var(--divider-color); }
        .toolbar .title { font-weight: 500; }
        .toolbar .muted { color: var(--secondary-text-color); }
        .toolbar .warn { color: var(--warning-color, #fb8c00); cursor: help; }
        .toolbar .warn.error { flex-basis: 100%; order: 1; overflow-wrap: anywhere; cursor: text; user-select: text; }
        .toolbar .spacer { flex: 1; }
        button { font: inherit; color: var(--primary-color); background: none; border: 1px solid var(--divider-color); border-radius: 6px; padding: 4px 10px; cursor: pointer; }
        button:disabled { opacity: .5; cursor: default; }
        .main { position: relative; flex: 1; display: flex; min-height: 0; overflow: hidden; }
        .canvas { position: relative; flex: 1; min-width: 0; min-height: 0; }
        svg { position: absolute; inset: 0; width: 100%; height: 100%; display: block; touch-action: none; user-select: none; cursor: move; }
        .details { width: 300px; max-width: 45%; overflow: auto; border-left: 1px solid var(--divider-color); padding: 8px 12px; font-size: 13px; background: var(--card-background-color, var(--primary-background-color)); }
        .details h3 { margin: 4px 0 8px; font-size: 15px; font-weight: 500; display: flex; justify-content: space-between; gap: 8px; }
        .details table { border-collapse: collapse; width: 100%; }
        .details td { padding: 2px 4px; vertical-align: top; }
        .details td:first-child { color: var(--secondary-text-color); white-space: nowrap; }
        .details .link { padding: 4px 0; border-top: 1px solid var(--divider-color); }
        .details a { color: var(--primary-color); }
        .close { border: none; padding: 0 4px; font-size: 18px; line-height: 1; color: var(--secondary-text-color); }
        .msg { padding: 24px; color: var(--secondary-text-color); }
        .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; padding: 6px 12px; font-size: 12px; color: var(--secondary-text-color); border-top: 1px solid var(--divider-color); }
        .legend i { display: inline-block; width: 18px; height: 3px; vertical-align: middle; margin-right: 4px; }
        .node { cursor: grab; }
        .node text { font-size: 11px; fill: var(--primary-text-color); text-anchor: middle; pointer-events: none; }
        .node text.sub { font-size: 9px; fill: var(--secondary-text-color); }
        .node.sel .shape { stroke: var(--accent-color, #ff9800); stroke-width: 3; }
        .lnk { cursor: pointer; }
        .lnk text { font-size: 9px; fill: var(--secondary-text-color); text-anchor: middle; }
        /* halo in background colour: lines stay visible under the labels, text stays readable */
        .node text, .lnk text { paint-order: stroke; stroke: var(--ha-card-background, var(--card-background-color, #fff)); stroke-width: 4px; stroke-linejoin: round; }
        .lnk.sel line.vis { stroke-width: 5; }
        [hidden] { display: none !important; }
        .tabs { display: flex; padding: 0 8px; border-bottom: 1px solid var(--divider-color); overflow-x: auto; }
        .tabs button { border: none; border-bottom: 2px solid transparent; border-radius: 0; padding: 10px 14px; color: var(--secondary-text-color); font-weight: 500; }
        .tabs button.active { color: var(--primary-color); border-bottom-color: var(--primary-color); }
        .list { flex: 1; min-height: 0; display: flex; flex-direction: column; font-size: 14px; }
        .list .filter { padding: 8px 12px; }
        .list input { font: inherit; width: 100%; max-width: 320px; box-sizing: border-box; padding: 6px 10px; border: 1px solid var(--divider-color); border-radius: 6px; background: transparent; color: inherit; }
        /* contain: the wide nowrap table must not widen the panel (button pushed off-screen); it scrolls instead */
        .list .rows { flex: 1; min-height: 0; overflow: auto; contain: inline-size; }
        .list table { border-collapse: collapse; width: 100%; }
        .list th, .list td { text-align: left; padding: 6px 12px; border-bottom: 1px solid var(--divider-color); white-space: nowrap; }
        .list th { position: sticky; top: 0; z-index: 1; background: var(--ha-card-background, var(--card-background-color, var(--primary-background-color))); color: var(--secondary-text-color); font-weight: 500; cursor: pointer; user-select: none; }
        .list th .dir { display: inline-block; width: 1em; }
        .list tbody tr { cursor: pointer; }
        .list tbody tr:hover { background: var(--secondary-background-color, rgba(127, 127, 127, .08)); }
        .list tr.missing td, .list tr.unreachable td { color: var(--secondary-text-color); }
        .list .state { font-size: 12px; color: var(--secondary-text-color); margin-left: 6px; }
        .list code { font-size: 12px; }
        .list .empty { padding: 24px 12px; color: var(--secondary-text-color); }
        .about { flex: 1; min-height: 0; overflow: auto; padding: 16px; font-size: 14px; line-height: 1.5; }
        .about h2 { margin: 0 0 4px; font-size: 18px; font-weight: 500; }
        .about p { margin: 0 0 16px; color: var(--secondary-text-color); max-width: 60ch; }
        .about table { border-collapse: collapse; }
        .about td { padding: 4px 16px 4px 0; vertical-align: top; }
        .about td:first-child { color: var(--secondary-text-color); white-space: nowrap; }
        .about a { color: var(--primary-color); }
        @media (max-width: 600px) { .main { flex-direction: column; } .details { width: auto; max-width: none; max-height: 40%; border-left: none; border-top: 1px solid var(--divider-color); } }
      </style>
      <div class="wrap">
        <div class="tabs" role="tablist"></div>
        <div class="toolbar"></div>
        <div class="main"><div class="canvas"><svg xmlns="http://www.w3.org/2000/svg"></svg></div></div>
        <div class="list" hidden><div class="filter"><input type="search"></div><div class="rows"></div></div>
        <div class="about" hidden></div>
        <div class="legend"></div>
      </div>`;
    this._svg = this.shadowRoot.querySelector("svg");
    this._svg.addEventListener("pointerdown", (e) => this._onDown(e));
    this._svg.addEventListener("pointermove", (e) => this._onMove(e));
    this._svg.addEventListener("pointerup", (e) => this._onUp(e));
    this._svg.addEventListener("pointercancel", (e) => this._onUp(e));
    this._svg.addEventListener("dblclick", (e) => this._onDbl(e));
    this._svg.addEventListener("wheel", (e) => this._onWheel(e), { passive: false });
    this._resize = new ResizeObserver(() => this._applyView());
    this._resize.observe(this.shadowRoot.querySelector(".canvas"));
    this.shadowRoot.querySelector(".tabs").addEventListener("click", (e) => {
      const tab = e.target.closest?.("button")?.dataset?.tab;
      if (tab && tab !== this._tab) this._showTab(tab);
    });
    const list = this.shadowRoot.querySelector(".list");
    list.querySelector("input").addEventListener("input", (e) => {
      this._filter = e.target.value;
      this._renderList();
    });
    list.querySelector(".rows").addEventListener("click", (e) => {
      const th = e.target.closest?.("th");
      if (th) {
        const key = th.dataset.key;
        this._sort = { key, dir: this._sort.key === key ? -this._sort.dir : 1 };
        this._renderList();
        return;
      }
      const row = e.target.closest?.("tr[data-node]");
      if (row) {
        // Open the device on the map with its details
        this._selected = { type: "node", id: row.dataset.node };
        this._showTab("map");
      }
    });
    this.shadowRoot.querySelector(".toolbar").addEventListener("click", (e) => {
      const action = e.target?.dataset?.action;
      if (action === "refresh") this._refresh();
      if (action === "reset") {
        this._view = null;
        this._pos = {};
        savePositions(this._pos);
        this._layout(true);
        this._render();
      }
    });
  }

  // ---------- layout ----------

  _layout(full = false) {
    const topo = this._payload?.topology;
    if (!topo) return;
    const nodes = topo.nodes;
    const ids = new Set(nodes.map((n) => n.id));
    for (const id of Object.keys(this._pos)) if (!ids.has(id) && !this._pos[id].pinned) delete this._pos[id];

    const byRloc = {};
    for (const n of nodes) if (n.rloc16) byRloc[n.rloc16] = n.id;
    let fresh = 0;
    nodes.forEach((n, i) => {
      if (this._pos[n.id] && !full) return;
      if (this._pos[n.id]?.pinned) return;
      fresh++;
      const parent = n.parent && this._pos[byRloc[n.parent]];
      const angle = (2 * Math.PI * i) / Math.max(nodes.length, 1);
      this._pos[n.id] = parent
        ? { x: parent.x + 50 * Math.cos(angle * 7), y: parent.y + 50 * Math.sin(angle * 7) }
        : { x: 160 * Math.cos(angle), y: 160 * Math.sin(angle) };
    });
    if (!fresh && !full) return;

    const links = topo.links.filter((l) => this._pos[l.source] && this._pos[l.target]);
    const P = nodes.map((n) => this._pos[n.id]);
    for (let it = 0, temp = 30; it < 400; it++, temp *= 0.985) {
      const disp = P.map(() => ({ x: 0, y: 0 }));
      for (let a = 0; a < P.length; a++) {
        for (let b = a + 1; b < P.length; b++) {
          let dx = P[a].x - P[b].x, dy = P[a].y - P[b].y;
          let d2 = dx * dx + dy * dy;
          if (d2 < 1) { dx = Math.random() - 0.5; dy = Math.random() - 0.5; d2 = 1; }
          const f = 9000 / d2, d = Math.sqrt(d2);
          disp[a].x += (dx / d) * f; disp[a].y += (dy / d) * f;
          disp[b].x -= (dx / d) * f; disp[b].y -= (dy / d) * f;
        }
      }
      const index = new Map(nodes.map((n, i) => [n.id, i]));
      for (const l of links) {
        const a = index.get(l.source), b = index.get(l.target);
        const dx = P[a].x - P[b].x, dy = P[a].y - P[b].y;
        const d = Math.max(Math.sqrt(dx * dx + dy * dy), 0.01);
        const target = l.kind === "child" ? 70 : 150;
        const f = (d - target) * 0.08;
        disp[a].x -= (dx / d) * f; disp[a].y -= (dy / d) * f;
        disp[b].x += (dx / d) * f; disp[b].y += (dy / d) * f;
      }
      for (let i = 0; i < P.length; i++) {
        if (P[i].pinned) continue;
        disp[i].x -= P[i].x * 0.02; disp[i].y -= P[i].y * 0.02;
        const len = Math.sqrt(disp[i].x ** 2 + disp[i].y ** 2) || 1;
        const step = Math.min(len, temp);
        P[i].x += (disp[i].x / len) * step;
        P[i].y += (disp[i].y / len) * step;
      }
    }
  }

  // ---------- rendering ----------

  _showTab(tab) {
    this._tab = tab;
    saveTab(tab);
    this._render();
  }

  _render() {
    if (!this._built) this._build();
    const root = this.shadowRoot;
    this._renderTabs();
    this._renderToolbar();
    const tab = this._tab;
    root.querySelector(".main").hidden = tab !== "map";
    root.querySelector(".legend").hidden = tab !== "map";
    root.querySelector(".list").hidden = tab !== "devices";
    root.querySelector(".about").hidden = tab !== "about";
    root.querySelector(".toolbar").hidden = tab === "about";
    if (tab === "devices") return this._renderList();
    if (tab === "about") return this._renderAbout();
    this._renderLegend();
    const main = this.shadowRoot.querySelector(".main");
    main.querySelector(".msg")?.remove();
    const topo = this._payload?.topology;
    if (!topo) {
      this._svg.innerHTML = "";
      const div = document.createElement("div");
      div.className = "msg";
      div.textContent = this._error || this._errorText() || this.t.loading;
      main.prepend(div);
      this._renderDetails();
      return;
    }
    this._renderGraph();
    this._renderDetails();
  }

  // Translated reason of the last failed update; the English original stays in the tooltip
  _errorText() {
    const p = this._payload;
    if (!p?.error) return "";
    const tpl = p.error_code && this.t["err_" + p.error_code];
    return tpl ? fmt(tpl, p.error_params) : p.error;
  }

  _nodeName(node) {
    return node?.name || shortId(node || {});
  }

  _roleText(node) {
    const t = this.t;
    let text = t[node.role] || node.role;
    if (node.is_border_router) text += " · " + t.border_router;
    return text;
  }

  _renderTabs() {
    const t = this.t;
    this.shadowRoot.querySelector(".tabs").innerHTML = TABS.map(
      (tab) => `<button role="tab" data-tab="${tab}" aria-selected="${tab === this._tab}" class="${tab === this._tab ? "active" : ""}">${esc(t["tab_" + tab])}</button>`
    ).join("");
  }

  _renderList() {
    const t = this.t;
    const list = this.shadowRoot.querySelector(".list");
    const input = list.querySelector("input");
    input.placeholder = t.search;
    const box = list.querySelector(".rows");
    const topo = this._payload?.topology;
    if (!topo) {
      box.innerHTML = `<div class="empty">${esc(this._error || this._errorText() || t.loading)}</div>`;
      return;
    }
    // End devices by their kind ("schlafendes Endgerät"), which already says it is an end device
    const roleText = (n) => (n.role === "child" && n.child_type && t[n.child_type]) || this._roleText(n);
    const type = (n) => [n.vendor, n.model].filter(Boolean).join(" ");
    const cols = [
      ["name", t.col_name, (n) => this._nodeName(n)],
      ["mac", t.col_mac, (n) => n.ext_address || ""],
      ["type", t.col_type, type],
      ["area", t.col_area, (n) => n.area || ""],
      ["protocol", t.col_protocol, (n) => protocols(n).join(", ")],
      ["role", t.col_role, roleText],
    ];
    const needle = this._filter.trim().toLowerCase();
    const rows = topo.nodes.filter(
      (n) => !needle || cols.some(([, , get]) => get(n).toLowerCase().includes(needle)) || (n.rloc16 || "").includes(needle)
    );
    const { key, dir } = this._sort;
    const get = cols.find(([k]) => k === key)?.[2] || cols[0][2];
    const locale = this._hass?.locale?.language;
    rows.sort((a, b) => {
      // Roles in mesh order (leader, router, end device), otherwise alphabetical; empty cells last
      let c = key === "role" ? (ROLE_ORDER[a.role] ?? 9) - (ROLE_ORDER[b.role] ?? 9) : 0;
      if (!c) {
        const x = get(a), y = get(b);
        c = !x !== !y ? (x ? -1 : 1) * dir : x.localeCompare(y, locale, { numeric: true });
      }
      return c * dir || this._nodeName(a).localeCompare(this._nodeName(b), locale);
    });
    if (!rows.length) {
      box.innerHTML = `<div class="empty">${esc(t.no_devices)}</div>`;
      return;
    }
    const head = cols
      .map(([k, label]) => `<th data-key="${k}" aria-sort="${k === key ? (dir > 0 ? "ascending" : "descending") : "none"}">${esc(label)}<span class="dir">${k === key ? (dir > 0 ? "▲" : "▼") : ""}</span></th>`)
      .join("");
    const body = rows
      .map((n) => {
        const state = n.status === "missing" || n.status === "unreachable" ? `<span class="state">${esc(t[n.status])}</span>` : "";
        return `<tr data-node="${esc(n.id)}" class="${esc(n.status || "")}">
          <td>${esc(this._nodeName(n))}${state}</td>
          <td>${n.ext_address ? `<code>${esc(n.ext_address)}</code>` : "–"}</td>
          <td>${esc(type(n) || "–")}</td>
          <td>${esc(n.area || "–")}</td>
          <td>${esc(protocols(n).join(", ") || "–")}</td>
          <td>${esc(roleText(n))}</td></tr>`;
      })
      .join("");
    box.innerHTML = `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
  }

  _renderAbout() {
    const t = this.t;
    const rows = [
      [t.version, esc(TM_VERSION)],
      [t.developer, DEVELOPER.name ? esc(DEVELOPER.name) : null],
      [t.email, `<a href="mailto:${esc(DEVELOPER.email)}">${esc(DEVELOPER.email)}</a>`],
      [t.web, `<a href="${esc(DEVELOPER.web)}" target="_blank" rel="noopener">${esc(DEVELOPER.web.replace(/^https?:\/\//, ""))}</a>`],
      [t.license, "MIT"],
      [t.libraries, esc(t.libraries_none)],
      [t.sources, esc(t.sources_text)],
    ].filter(([, v]) => v);
    this.shadowRoot.querySelector(".about").innerHTML = `<h2>Thread Map</h2><p>${esc(t.about_text)}</p>
      <table>${rows.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v}</td></tr>`).join("")}</table>`;
  }

  _renderToolbar() {
    const bar = this.shadowRoot.querySelector(".toolbar");
    if (!bar) return;
    const t = this.t;
    const topo = this._payload?.topology;
    const parts = [];
    if (topo) {
      const present = topo.nodes.filter((n) => n.status !== "missing");
      const routers = present.filter((n) => n.role === "router" || n.role === "leader").length;
      const children = present.filter((n) => n.role === "child").length;
      parts.push(`<span class="title">${esc(topo.network?.name || "Thread")}</span>`);
      parts.push(`<span class="muted">${routers} ${esc(t.routers)} · ${children} ${esc(t.children)}</span>`);
      if (topo.collected_at) {
        const when = new Date(topo.collected_at * 1000).toLocaleString(this._hass?.locale?.language);
        parts.push(`<span class="muted" title="${esc(when)}">${esc(t.updated)} ${esc(relTime(this._hass, topo.collected_at))}</span>`);
      }
      const errs = (topo.errors || []).map((e) => {
        const node = topo.nodes.find((n) => n.id === e.node);
        const who = node ? this._nodeName(node) : e.rloc16 || e.source || "";
        const what = t[e.error] || (e.error || "").replace(/^matter_error: /, "Matter: ");
        return `${who}: ${what}`;
      });
      if (errs.length) parts.push(`<span class="warn" title="${esc(errs.join("\n"))}">⚠ ${errs.length}</span>`);
    }
    if (this._payload && !this._payload.last_update_success) {
      // Show the reason itself, a tooltip alone is invisible on touch screens
      const text = this._errorText();
      const reason = text ? `: ${text}` : "";
      parts.push(`<span class="warn error" title="${esc(this._payload.error || "")}">⚠ ${esc(t.failed + reason)}</span>`);
    }
    parts.push(`<span class="spacer"></span>`);
    if (topo && this._tab === "map") parts.push(`<button data-action="reset" title="${esc(t.hint_drag)}">${esc(t.reset)}</button>`);
    if (this._hass?.user?.is_admin) {
      parts.push(`<button data-action="refresh" ${this._busy ? "disabled" : ""}>${this._busy ? "…" : esc(t.refresh)}</button>`);
    }
    bar.innerHTML = parts.join("");
  }

  _renderLegend() {
    const t = this.t;
    const el = this.shadowRoot.querySelector(".legend");
    const q = [3, 2, 1, 0].map((n) => `<span><i style="background:${Q_COLORS[n]}"></i>${n}</span>`).join("");
    el.innerHTML = `<span>${esc(t.legend_q)}:</span>${q}<span><i style="background:${Q_UNKNOWN}"></i>?</span>
      <span>◆ ${esc(t.border_router)}</span><span>● ${esc(t.router)}</span><span>• ${esc(t.child)}</span>
      <span>◎ ${esc(t.leader)}</span><span>M = Matter</span>`;
  }

  _renderGraph() {
    const topo = this._payload.topology;
    const pos = this._pos;

    const sel = this._selected;
    const lines = topo.links
      .map((l, i) => {
        const a = pos[l.source], b = pos[l.target];
        if (!a || !b) return "";
        const q = linkQuality(l);
        const color = q === null ? Q_UNKNOWN : Q_COLORS[q];
        const rssi = linkRssi(l);
        const label = rssi !== null ? `${rssi} dBm` : q !== null ? `LQ ${q}` : "";
        const dash = l.kind === "child" ? 'stroke-dasharray="5 4"' : "";
        const width = l.kind === "child" ? 1.5 : 2.5;
        const isSel = sel?.type === "link" && sel.id === i;
        return `<g class="lnk${isSel ? " sel" : ""}" data-link="${i}">
          <line class="hit" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="transparent" stroke-width="14"/>
          <line class="vis" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="${color}" stroke-width="${width}" ${dash}/>
          <text x="${(a.x + b.x) / 2}" y="${(a.y + b.y) / 2 - 4}">${esc(label)}</text></g>`;
      })
      .join("");

    const nodes = topo.nodes
      .map((n) => {
        const p = pos[n.id];
        if (!p) return "";
        const missing = n.status === "missing";
        const fill = missing ? "none" : n.status === "unreachable" ? Q_UNKNOWN : n.matter ? "var(--primary-color)" : "var(--state-icon-color, #44739e)";
        const stroke = missing ? `stroke="${Q_UNKNOWN}" stroke-dasharray="4 3" stroke-width="2"` : `stroke="var(--card-background-color, #fff)" stroke-width="2"`;
        const big = n.role === "router" || n.role === "leader" || n.is_border_router;
        const r = big ? 15 : 9;
        const shape = n.is_border_router
          ? `<rect class="shape" x="${-r}" y="${-r}" width="${2 * r}" height="${2 * r}" rx="5" transform="rotate(45)" fill="${fill}" ${stroke}/>`
          : `<circle class="shape" r="${r}" fill="${fill}" ${stroke}/>`;
        const leader = n.role === "leader" ? `<circle r="${r + 6}" fill="none" stroke="#fbc02d" stroke-width="2.5"/>` : "";
        const self = n.is_self ? `<circle r="4" fill="var(--card-background-color, #fff)"/>` : "";
        const matter = n.matter ? `<text y="4" style="fill:#fff;font-weight:bold;font-size:10px">M</text>` : "";
        const isSel = sel?.type === "node" && sel.id === n.id;
        const sub = missing ? this.t.missing : n.status === "unreachable" ? this.t.unreachable : "";
        return `<g class="node${isSel ? " sel" : ""}" data-node="${esc(n.id)}" transform="translate(${p.x},${p.y})">
          ${leader}${shape}${self}${matter}
          <text y="${r + (n.role === "leader" ? 20 : 14)}">${esc(this._nodeName(n))}</text>
          ${sub ? `<text class="sub" y="${r + (n.role === "leader" ? 31 : 25)}">${esc(sub)}</text>` : ""}</g>`;
      })
      .join("");

    this._svg.innerHTML = `<g class="links">${lines}</g><g class="nodes">${nodes}</g>`;
    this._applyView();
  }

  // Graph units are pixels. Without user zoom the graph is centered and only shrunk if it does not fit.
  _fitView() {
    const topo = this._payload?.topology;
    const w = this._svg.clientWidth || 600, h = this._svg.clientHeight || 400;
    const pts = (topo?.nodes || []).map((n) => this._pos[n.id]).filter(Boolean);
    if (!pts.length) return { cx: 0, cy: 0, scale: 1 };
    const pad = 70;
    const minX = Math.min(...pts.map((p) => p.x)) - pad, maxX = Math.max(...pts.map((p) => p.x)) + pad;
    const minY = Math.min(...pts.map((p) => p.y)) - pad, maxY = Math.max(...pts.map((p) => p.y)) + pad + 20;
    const scale = Math.min(1, w / (maxX - minX), h / (maxY - minY));
    return { cx: (minX + maxX) / 2, cy: (minY + maxY) / 2, scale };
  }

  _applyView() {
    if (!this._svg) return;
    const w = this._svg.clientWidth, h = this._svg.clientHeight;
    if (!w || !h) return;
    const v = this._view || this._fitView();
    this._scale = v.scale;
    this._svg.setAttribute("viewBox", `${v.cx - w / 2 / v.scale} ${v.cy - h / 2 / v.scale} ${w / v.scale} ${h / v.scale}`);
  }

  _onWheel(e) {
    if (!this._payload?.topology) return;
    e.preventDefault();
    const v = this._view || this._fitView();
    const rect = this._svg.getBoundingClientRect();
    const sx = e.clientX - rect.left - rect.width / 2, sy = e.clientY - rect.top - rect.height / 2;
    const wx = v.cx + sx / v.scale, wy = v.cy + sy / v.scale; // point under the cursor stays put
    const scale = Math.min(4, Math.max(0.15, v.scale * Math.exp(-e.deltaY * 0.0015)));
    this._view = { cx: wx - sx / scale, cy: wy - sy / scale, scale };
    this._applyView();
  }

  _updatePositions() {
    const topo = this._payload?.topology;
    if (!topo) return;
    for (const g of this._svg.querySelectorAll(".node")) {
      const p = this._pos[g.dataset.node];
      if (p) g.setAttribute("transform", `translate(${p.x},${p.y})`);
    }
    for (const g of this._svg.querySelectorAll(".lnk")) {
      const l = topo.links[Number(g.dataset.link)];
      const a = this._pos[l.source], b = this._pos[l.target];
      for (const line of g.querySelectorAll("line")) {
        line.setAttribute("x1", a.x); line.setAttribute("y1", a.y); line.setAttribute("x2", b.x); line.setAttribute("y2", b.y);
      }
      const text = g.querySelector("text");
      text.setAttribute("x", (a.x + b.x) / 2); text.setAttribute("y", (a.y + b.y) / 2 - 4);
    }
  }

  _renderDetails() {
    const main = this.shadowRoot.querySelector(".main");
    main.querySelector(".details")?.remove();
    const topo = this._payload?.topology;
    const sel = this._selected;
    if (!topo || !sel) return;
    const t = this.t;
    const byId = Object.fromEntries(topo.nodes.map((n) => [n.id, n]));
    const div = document.createElement("div");
    div.className = "details";
    const rows = (pairs) =>
      `<table>${pairs.filter(([, v]) => v !== undefined && v !== null && v !== "").map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v}</td></tr>`).join("")}</table>`;
    const dirText = (d) => {
      if (!d || (d.quality == null && d.rssi == null)) return null;
      const bits = [];
      if (d.quality != null) bits.push(`LQ ${esc(d.quality)}`);
      if (typeof d.rssi === "number" && d.rssi < 0) bits.push(`${esc(d.rssi)} dBm`);
      if (d.link_margin != null) bits.push(`${esc(t.margin)} ${esc(d.link_margin)} dB`);
      if (d.frame_error_rate != null || d.message_error_rate != null) bits.push(`${esc(t.errors_rate)} ${esc(d.frame_error_rate ?? "–")}/${esc(d.message_error_rate ?? "–")}`);
      bits.push(`<span style="color:var(--secondary-text-color)">(${esc(d.measured ? t.measured : t.reported)})</span>`);
      return bits.join(" · ");
    };
    const linkBlock = (l) => {
      const a = byId[l.source], b = byId[l.target];
      return `<div class="link">${rows([
        [`${this._nodeName(b)} → ${this._nodeName(a)}`, dirText(l.rev)],
        [`${this._nodeName(a)} → ${this._nodeName(b)}`, dirText(l.fwd)],
        [t.timeout, l.child_timeout != null ? `${esc(l.child_timeout)} s` : null],
        [t.via, esc((l.sources || []).join(", "))],
      ])}</div>`;
    };

    if (sel.type === "node") {
      const n = byId[sel.id];
      if (!n) { this._selected = null; return; }
      const time = n.last_seen ? new Date(n.last_seen * 1000).toLocaleString(this._hass?.locale?.language) : null;
      const deviceLink = n.matter?.ha_device_id ? ` · <a href="/config/devices/device/${esc(n.matter.ha_device_id)}" target="_top">${esc(t.device)}</a>` : "";
      const role = esc(this._roleText(n)) + (n.child_type ? ` (${esc(t[n.child_type] || n.child_type)})` : "") + (n.is_self ? ` – ${esc(t.self)}` : "");
      const links = topo.links.filter((l) => l.source === n.id || l.target === n.id);
      div.innerHTML = `<h3><span>${esc(this._nodeName(n))}</span><button class="close" title="${esc(t.close)}">×</button></h3>
        ${rows([
          [t.role, role],
          [t.status, esc(t[n.status] || n.status)],
          [t.name_source, n.name_source ? esc(t["src_" + n.name_source] || n.name_source) : null],
          [t.thread, esc(n.thread_version)],
          [t.ext, n.ext_address ? `<code>${esc(n.ext_address)}</code>` : null],
          [t.rloc, n.rloc16 ? `<code>${esc(n.rloc16)}</code>` : null],
          [t.router_id, n.router_id != null ? esc(n.router_id) : null],
          [t.vendor, esc([n.vendor, n.model].filter(Boolean).join(" / "))],
          [t.mdns_host, n.mdns?.server ? esc(n.mdns.server) : null],
          [t.service, n.service ? `${esc(n.service.name)} (${esc(t["src_" + n.service.kind] || n.service.kind)})` : null],
          [t.addresses, (n.addresses || []).length ? n.addresses.map((a) => `<code>${esc(a)}</code>`).join("<br>") : null],
          [t.matter, n.matter ? `Node ${esc(n.matter.node_id)}${deviceLink}` : null],
          [t.last_seen, n.status === "missing" ? esc(time) : null],
        ])}
        <h3 style="margin-top:12px">${esc(t.links)}</h3>
        ${links.length ? links.map(linkBlock).join("") : esc(t.none)}`;
    } else {
      const l = topo.links[sel.id];
      if (!l) { this._selected = null; return; }
      div.innerHTML = `<h3><span>${esc(this._nodeName(byId[l.source]))} ↔ ${esc(this._nodeName(byId[l.target]))}</span><button class="close" title="${esc(t.close)}">×</button></h3>${linkBlock(l)}`;
    }
    div.querySelector(".close").addEventListener("click", () => {
      this._selected = null;
      this._renderGraph();
      this._renderDetails();
    });
    main.appendChild(div);
  }

  // ---------- interaction ----------

  _svgPoint(e) {
    const pt = this._svg.createSVGPoint();
    pt.x = e.clientX; pt.y = e.clientY;
    return pt.matrixTransform(this._svg.getScreenCTM().inverse());
  }

  _onDown(e) {
    const nodeEl = e.target.closest?.(".node");
    const linkEl = e.target.closest?.(".lnk");
    if (nodeEl) {
      const id = nodeEl.dataset.node;
      const p = this._svgPoint(e);
      this._fitCache = this._view || this._fitView();
      this._drag = { id, dx: this._pos[id].x - p.x, dy: this._pos[id].y - p.y, moved: false, x0: e.clientX, y0: e.clientY };
      this._svg.setPointerCapture(e.pointerId);
    } else if (linkEl) {
      this._selected = { type: "link", id: Number(linkEl.dataset.link) };
      this._renderGraph();
      this._renderDetails();
    } else if (this._payload?.topology) {
      const v = this._view || this._fitView();
      this._pan = { x0: e.clientX, y0: e.clientY, cx: v.cx, cy: v.cy, scale: v.scale };
      this._svg.setPointerCapture(e.pointerId);
    }
  }

  _onMove(e) {
    const pan = this._pan;
    if (pan) {
      this._view = { cx: pan.cx - (e.clientX - pan.x0) / pan.scale, cy: pan.cy - (e.clientY - pan.y0) / pan.scale, scale: pan.scale };
      this._applyView();
      return;
    }
    const d = this._drag;
    if (!d) return;
    if (!d.moved && Math.hypot(e.clientX - d.x0, e.clientY - d.y0) < 4) return;
    d.moved = true;
    const p = this._svgPoint(e);
    this._pos[d.id] = { x: p.x + d.dx, y: p.y + d.dy, pinned: true };
    this._updatePositions();
  }

  _onUp(e) {
    if (this._pan) {
      this._pan = null;
      try { this._svg.releasePointerCapture(e.pointerId); } catch (err) { /* ignore */ }
      return;
    }
    const d = this._drag;
    if (!d) return;
    this._drag = null;
    try { this._svg.releasePointerCapture(e.pointerId); } catch (err) { /* ignore */ }
    if (d.moved) {
      savePositions(this._pos);
      this._view = this._view || { cx: this._fitCache?.cx ?? 0, cy: this._fitCache?.cy ?? 0, scale: this._scale || 1 };
      this._renderGraph();
    } else {
      this._selected = { type: "node", id: d.id };
      this._renderGraph();
      this._renderDetails();
    }
  }

  _onDbl(e) {
    const nodeEl = e.target.closest?.(".node");
    if (!nodeEl) return;
    const p = this._pos[nodeEl.dataset.node];
    if (p) {
      p.pinned = false;
      savePositions(this._pos);
    }
  }
}

class ThreadMapPanel extends HTMLElement {
  set hass(hass) {
    this._hass = hass;
    this._ensure();
    this._view.hass = hass;
    if (this._menu) this._menu.hass = hass;
  }
  set narrow(narrow) {
    this._narrow = narrow;
    if (this._menu) this._menu.narrow = narrow;
  }
  set panel(panel) {
    this._panel = panel;
    this._ensure();
    this._view.entryId = panel?.config?.entry_id;
  }
  _ensure() {
    if (this._view) return;
    this.style.display = "flex";
    this.style.flexDirection = "column";
    this.style.height = "100vh";
    this.style.boxSizing = "border-box";
    this.style.background = "var(--primary-background-color)";
    const header = document.createElement("div");
    header.style.cssText = "display:flex;align-items:center;height:56px;padding:0 4px;background:var(--app-header-background-color,var(--primary-color));color:var(--app-header-text-color,#fff);font-size:20px;";
    this._menu = document.createElement("ha-menu-button");
    this._menu.hass = this._hass;
    this._menu.narrow = this._narrow;
    const title = document.createElement("div");
    title.textContent = "Thread Map";
    title.style.marginLeft = "12px";
    header.append(this._menu, title);
    const body = document.createElement("div");
    body.style.cssText = "flex:1;min-height:0;padding:8px;";
    const card = document.createElement("ha-card");
    card.style.cssText = "height:100%;overflow:hidden;";
    this._view = document.createElement("thread-map-view");
    card.appendChild(this._view);
    body.appendChild(card);
    this.append(header, body);
  }
}

class ThreadMapCard extends HTMLElement {
  setConfig(config) {
    this._config = { height: 420, ...config };
    if (this._view) this._apply();
  }
  set hass(hass) {
    this._hass = hass;
    if (!this._view) {
      this._card = document.createElement("ha-card");
      this._view = document.createElement("thread-map-view");
      this._card.appendChild(this._view);
      this.appendChild(this._card);
      this._apply();
    }
    this._view.hass = hass;
  }
  _apply() {
    if (this._config.title) this._card.setAttribute("header", this._config.title);
    else this._card.removeAttribute("header");
    this._view.style.height = `${Number(this._config.height) || 420}px`;
    if (this._config.entry_id) this._view.entryId = this._config.entry_id;
  }
  getCardSize() {
    return Math.ceil((Number(this._config?.height) || 420) / 50);
  }
  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: Math.ceil((Number(this._config?.height) || 420) / 56) };
  }
  static getStubConfig() {
    return { height: 420 };
  }
}

if (!customElements.get("thread-map-view")) customElements.define("thread-map-view", ThreadMapView);
if (!customElements.get("thread-map-panel")) customElements.define("thread-map-panel", ThreadMapPanel);
if (!customElements.get("thread-map-card")) {
  customElements.define("thread-map-card", ThreadMapCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "thread-map-card",
    name: "Thread Map",
    description: "Thread mesh with routers, end devices and link quality (thread_map integration).",
  });
  console.info(`%c THREAD-MAP %c ${TM_VERSION} `, "background:#43a047;color:#fff", "");
}
