// Indeklima Lovelace cards: shared runtime.
// Translations, helpers, one polling timer for every card on the page, and the
// base class all cards extend. Loaded by the cards and by indeklima-cards.js.
import { ICONS } from "/api/indeklima-icons";

// Translated UI text: Home Assistant serves the integration's "frontend" strings.
// English is used until they are loaded.
let _loc = null;
let _trRequested = false;
// Cards waiting for translations. They are rendered again when the texts arrive,
// because a card only re-renders when its data changes.
const _trListeners = new Set();

export function _tr(key, fallback) {
  return _loc ? (_loc(`component.indeklima.frontend.${key}`) || fallback) : fallback;
}

// English fallback for ventilation reason codes (calculations.py); the texts come from `frontend.vent_reason_*`.
const VENT_REASON_FALLBACK = {
  windows_open: "Windows already open",
  high_humidity: "High humidity",
  high_co2: "High CO2",
  high_voc: "High VOC",
  ok: "Indoor climate is OK",
  cold_outside: "Too cold outside",
  humid_outside: "Too humid outside",
};

export function ventReasonLabel(code) {
  return _tr(`vent_reason_${code}`, VENT_REASON_FALLBACK[code] || code);
}

export function _ensureTr(hass, card) {
  if (card) _trListeners.add(card);
  if (_trRequested || !hass || !hass.loadBackendTranslation) return;
  _trRequested = true;
  hass.loadBackendTranslation("frontend", "indeklima").then((loc) => {
    _loc = loc;
    for (const c of _trListeners) c._render();
  }).catch(() => {});
}

// ─────────────────────────────────────────────────────────────────────────────
// Shared helpers
// ─────────────────────────────────────────────────────────────────────────────

export const INDEKLIMA_DOMAIN = "indeklima";

export function esc(s) {
  return String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}

// One cell in the Gennemsnit grid. Renders nothing when there is no value.
export function avgCell(value, icon, text, label, accent) {
  if (value == null) return "";
  return `<div class="avg-cell" style="border-bottom-color:${accent}"><div class="avg-ico">${icon}</div><div class="av">${text}</div><div class="al">${label}</div></div>`;
}

export function fmtNum(val, unit, decimals = 0) {
  if (val == null) return "–";
  const n = parseFloat(val);
  if (isNaN(n)) return "–";
  return n.toFixed(decimals) + " " + unit;
}

/**
 * FIXED: Whitelist-based color selection to prevent CSS injection.
 * All color values are now explicitly validated.
 */
export function statusColor(status) {
  const colorMap = {
    "critical": "#ef4444",
    "warning":  "#f59e0b",
    "good":     "#10b981"
  };
  return colorMap[status] ?? "#64748b"; // Fallback to neutral
}

export function statusLabel(status) {
  if (status === "critical") return _tr("crit", "Critical");
  if (status === "warning")  return _tr("warn", "Warning");
  return _tr("good", "Good");
}

export function trendIcon(trend) {
  if (trend === "rising")  return ICONS.TREND_UP;
  if (trend === "falling") return ICONS.TREND_DOWN;
  return ICONS.TREND_FLAT;
}

export function trendColor(trend) {
  const colorMap = {
    "rising":  "#ef4444",
    "falling": "#10b981",
    "stable":  "#94a3b8"
  };
  return colorMap[trend] ?? "#94a3b8";
}

export function trendLabel(trend) {
  if (trend === "rising")  return _tr("trend_rising", "Rising");
  if (trend === "falling") return _tr("trend_falling", "Falling");
  return _tr("trend_stable", "Stable");
}

export function circLabel(c) {
  if (c === "good")     return _tr("air_good", "Good air circulation");
  if (c === "moderate") return _tr("moderate", "Moderate");
  return _tr("air_poor", "Poor circulation");
}

export function circColor(c) {
  const colorMap = {
    "good":     "#10b981",
    "moderate": "#f59e0b",
    "poor":     "#ef4444"
  };
  return colorMap[c] ?? "#64748b";
}

export function ventLabel(v) {
  if (v === "yes")      return _tr("ventilate_now", "Ventilate now!");
  if (v === "optional") return _tr("vent_optional", "Optional");
  return _tr("vent_no", "Vent");
}

export function ventColor(v) {
  const colorMap = {
    "yes":      "#10b981",
    "optional": "#f59e0b",
    "no":       "#64748b"
  };
  return colorMap[v] ?? "#64748b";
}

export function moldLabel(m) {
  if (m === "critical") return _tr("mold_critical", "Critical mold risk");
  if (m === "high")     return _tr("mold_high", "High mold risk");
  if (m === "moderate") return _tr("mold_moderate", "Moderate mold risk");
  return _tr("mold_low", "Low mold risk");
}

export function moldColor(m) {
  const colorMap = {
    "critical": "#ef4444",
    "high":     "#f97316",
    "moderate": "#f59e0b",
    "low":      "#10b981"
  };
  return colorMap[m] ?? "#10b981";
}

export function airQualityLabel(aq) {
  const labels = {
    "good": _tr("aq_good", "Good"),
    "moderate":   _tr("moderate", "Moderate"),
    "poor":       _tr("poor", "Poor"),
    "unhealthy": _tr("aq_unhealthy", "Unhealthy")
  };
  return labels[aq] ?? _tr("aq_unknown", "Unknown");
}

export function airQualityColor(aq) {
  const colorMap = {
    "unhealthy": "#ef4444",
    "poor":      "#f97316",
    "moderate":  "#f59e0b",
    "good":      "#10b981"
  };
  return colorMap[aq] ?? "#10b981";
}

export function dehumLabel(v) {
  if (v === "yes")      return _tr("dehum_on", "Turn on dehumidifier");
  if (v === "optional") return _tr("dehum_consider", "Consider dehumidifier");
  return _tr("dehum_not_needed", "Dehumidifier not needed");
}

export function dehumIcon(v) {
  if (v === "yes")      return ICONS.WATER;
  if (v === "optional") return ICONS.BLUE;
  return null;
}

export function dehumColor(v) {
  const colorMap = {
    "yes":      "#f97316",
    "optional": "#60a5fa",
    "no":       "#64748b"
  };
  return colorMap[v] ?? "#64748b";
}

export function moldIcon(m) {
  if (m === "critical" || m === "high" || m === "moderate") return ICONS.MOLD;
  return ICONS.CHECK;
}

export function dehumModeLabel(m) {
  if (m === "manual") return _tr("dehum_mode_manual", "Manual");
  if (m === "auto")   return _tr("dehum_mode_auto", "Automatic");
  return _tr("dehum_mode_off", "Off");
}

export function fmtTimeSince(iso) {
  if (!iso) return "";
  try {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return "";
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch (e) { return ""; }
}

export function baseCSS() {
  return `
    --bg:   var(--card-background-color, #1a2535);
    --bg2:  var(--secondary-background-color, #243044);
    --text: var(--primary-text-color, #e2e8f0);
    --sub:  var(--secondary-text-color, #94a3b8);
    --div:  var(--divider-color, rgba(148,163,184,0.12));
  `;
}

export function severityRingHTML(severity, color, size) {
  const s  = size || 90;
  const r  = Math.round(s * 0.4);
  const cx = Math.round(s / 2);
  const circ = 2 * Math.PI * r;
  const fill = (Math.min(100, severity) / 100) * circ;
  const gap  = circ - fill;
  const valSize = s >= 90 ? 22 : 18;
  return `
    <div class="ring-wrap">
      <svg class="ring-svg" viewBox="0 0 ${s} ${s}" style="width:${s}px;height:${s}px;display:block;" aria-hidden="true">
        <circle cx="${cx}" cy="${cx}" r="${r}" fill="none" stroke="var(--div)" stroke-width="8"/>
        <circle cx="${cx}" cy="${cx}" r="${r}" fill="none"
          stroke="${color}" stroke-width="8" stroke-linecap="round"
          stroke-dasharray="${fill} ${gap}" stroke-dashoffset="0"
          transform="rotate(-90 ${cx} ${cx})"/>
      </svg>
      <div class="ring-center">
        <div class="ring-val" style="color:${color};font-size:${valSize}px">${Math.round(severity)}</div>
        <div class="ring-unit">/ 100</div>
      </div>
    </div>`;
}



// ─────────────────────────────────────────────────────────────────────────────
// Polling: one timer for every card on the page. Identical requests started in
// the same tick share one WebSocket call.
// ─────────────────────────────────────────────────────────────────────────────

const POLL_MS = 30000;
const _subscribers = new Set();
const _inflight = new Map();
let _timer = null;

export function wsCall(hass, message) {
  const key = JSON.stringify(message);
  let pending = _inflight.get(key);
  if (!pending) {
    pending = hass.callWS(message).finally(() => _inflight.delete(key));
    _inflight.set(key, pending);
  }
  return pending;
}

export function subscribe(card) {
  _subscribers.add(card);
  if (_timer === null) {
    _timer = setInterval(_pollAll, POLL_MS);
  }
}

export function unsubscribe(card) {
  _subscribers.delete(card);
  if (_subscribers.size === 0 && _timer !== null) {
    clearInterval(_timer);
    _timer = null;
  }
}

function _pollAll() {
  if (document.visibilityState !== "visible") return;
  const rooms = [];
  for (const card of [..._subscribers]) {
    if (card._batchRoomName()) rooms.push(card);
    else card._tick();
  }
  if (rooms.length) _pollRooms(rooms);
}

// Room cards share one request per poll: get_rooms_data answers for every room at once
async function _pollRooms(cards) {
  const withHass = cards.filter((c) => c._hass);
  if (!withHass.length) return;
  const names = [...new Set(withHass.map((c) => c._batchRoomName()))];
  let reply;
  try {
    reply = await wsCall(withHass[0]._hass, { type: `${INDEKLIMA_DOMAIN}/get_rooms_data`, room_names: names });
  } catch (e) {
    for (const c of withHass) c._applyLoadError(e);
    return;
  }
  for (const c of withHass) {
    const entry = reply?.rooms?.[c._batchRoomName()];
    if (entry?.ok) c._applyLoadResult(entry.data);
    else c._applyLoadError({ message: entry?.message || "No data", code: entry?.code || "" });
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// Base class: lifecycle, loading and change detection for all cards
// ─────────────────────────────────────────────────────────────────────────────

export class IndeklimaCardBase extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._data = null;
    this._config = {};
    this._errCount = 0;
    this._lastJson = null;
  }

  set hass(h) {
    _ensureTr(h, this);
    const first = !this._hass;
    this._hass = h;
    if (first) this._load();
  }

  connectedCallback() {
    this._errCount = 0;
    subscribe(this);
  }

  disconnectedCallback() {
    unsubscribe(this);
  }

  _wsMessage() {
    throw new Error("_wsMessage() must be implemented by the card");
  }

  _tick() {
    this._load();
  }

  _checkErrors() {
    if (this._errCount > 5) unsubscribe(this);
  }

  async _load() {
    if (!this._hass) return;
    let data;
    try {
      data = await wsCall(this._hass, this._wsMessage());
    } catch (e) {
      this._applyLoadError(e);
      return;
    }
    this._applyLoadResult(data);
  }

  // Room name for cards that are answered by the shared room request; null otherwise
  _batchRoomName() { return null; }

  _applyLoadError(e) {
    this._errCount++;
    this._loadError = e?.message || String(e);
    this._loadErrorCode = e?.code || "";
    if (!this._data) this._render();
    this._checkErrors();
  }

  _applyLoadResult(data) {
    this._errCount = 0;
    this._loadError = null;
    this._loadErrorCode = "";
    const json = JSON.stringify(data);
    if (json === this._lastJson) return;
    this._lastJson = json;
    this._data = data;
    this._render();
  }
}

// Translated text for a load error. Known server codes get a translation;
// anything else is shown as the server sent it.
export function loadErrorText(code, message) {
  return code === "room_not_found"
    ? _tr("room_not_found", "Room not found in Home Assistant")
    : message;
}
