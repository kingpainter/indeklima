// Indeklima Lovelace card: room details. Loaded on demand by indeklima-cards.js.
import { ICONS } from "/api/indeklima-icons";
import { IndeklimaCardBase, loadErrorText, _tr, wsCall, subscribe, unsubscribe, INDEKLIMA_DOMAIN, esc, avgCell, fmtNum, statusColor, statusLabel, trendIcon, trendColor, trendLabel, circLabel, circColor, ventLabel, ventColor, ventReasonLabel, moldLabel, moldColor, airQualityLabel, airQualityColor, dehumLabel, dehumIcon, dehumColor, moldIcon, dehumModeLabel, fmtTimeSince, baseCSS, severityRingHTML } from "./shared.js";

// ─────────────────────────────────────────────────────────────────────────────
// indeklima-room-detail-card (FIXED)
// ─────────────────────────────────────────────────────────────────────────────

export class IndeklimaRoomDetailCard extends IndeklimaCardBase {

  static getStubConfig() { return { room: "Stue" }; }

  constructor() {
    super();
    this._room = null;
    this._climate = null;
    this._loadError = null;
  }

  setConfig(config) {
    if (!config.room) throw new Error("indeklima-room-detail-card: 'room' is required");
    this._config = config;
    this._render();
  }

  // The room part comes from the shared room request (see shared.js); climate is fetched here
  _batchRoomName() { return this._config?.room || null; }

  _applyLoadResult(room) {
    this._room = room;
    this._loadError = null;
    this._loadErrorCode = "";
    this._errCount = 0;
    this._refreshClimate();
  }

  _applyLoadError(e) {
    this._errCount++;
    if (!this._room) {
      this._loadError = e?.message || String(e);
      this._loadErrorCode = e?.code || "";
    }
    this._checkErrors();
    this._refreshClimate();
  }

  async _refreshClimate() {
    if (!this._hass) return;
    try {
      this._climate = await wsCall(this._hass, { type: `${INDEKLIMA_DOMAIN}/get_climate_data` });
    } catch (e) {
      console.warn("[indeklima-room-detail] Climate data failed:", e);
    }
    const json = JSON.stringify([this._room, this._climate, this._loadError]);
    if (json === this._lastJson) return;
    this._lastJson = json;
    this._render();
  }

  async _load() {
    if (!this._hass) return;
    try {
      this._room = await wsCall(this._hass, {
        type: `${INDEKLIMA_DOMAIN}/get_room_data`,
        room_name: this._config.room,
      });
      this._loadError = null;
      this._loadErrorCode = "";
      this._errCount = 0;
    } catch (e) {
      this._errCount++;
      this._checkErrors();
      if (!this._room) {
        this._loadError = e?.message || String(e);
        this._loadErrorCode = e?.code || "";
      }
    }
    try {
      this._climate = await wsCall(this._hass, { type: `${INDEKLIMA_DOMAIN}/get_climate_data` });
    } catch (e) {
      console.warn("[indeklima-room-detail] Climate data failed:", e);
    }
    const json = JSON.stringify([this._room, this._climate, this._loadError]);
    if (json === this._lastJson) return;
    this._lastJson = json;
    this._render();
  }

  _render() {
    const r       = this._room;
    const cl      = this._climate;
    const title   = this._config.title ?? (this._config.room ? esc(this._config.room) : _tr("rooms", "Rooms"));
    const compact = this._config.compact ?? false;

    const status  = r?.status || "good";
    const color   = statusColor(status);
    const sev     = r?.severity || 0;

    const trends  = cl?.trends  || {};
    const vent    = cl?.ventilation || {};
    const vColor  = ventColor(vent.status);

    const mold      = r?.mold_risk || "low";
    const mColor    = moldColor(mold);

    const metricCell = (icon, val, lbl, highlight) => `
      <div class="metric-cell" style="${highlight ? `border-bottom: 2px solid ${highlight};` : ""}">
        <div class="mc-icon">${icon}</div>
        <div class="mc-val">${val}</div>
        <div class="mc-lbl">${lbl}</div>
      </div>`;

    const metrics = r ? [
      (r?.temperature_sensors_count ?? 0) > 0
        ? metricCell(ICONS.THERMO, fmtNum(r.temperature, "°C", 1), _tr("temperature", "Temperature"), "#0ea5e9") : "",
      (r?.humidity_sensors_count ?? 0) > 0
        ? metricCell(ICONS.WATER, fmtNum(r.humidity, "%"), _tr("humidity", "Humidity"), color) : "",
      (r?.co2_sensors_count ?? 0) > 0
        ? metricCell(ICONS.FOG, fmtNum(r.co2, "ppm"), "CO₂", color) : "",
      (r?.pressure_sensors_count ?? 0) > 0
        ? metricCell(ICONS.COMPASS, fmtNum(r.pressure, "hPa"), _tr("pressure", "Pressure"), "#8b5cf6") : "",
    ].filter(Boolean).join("") : "";

    const sevPct = Math.min(100, sev);

    const winCount  = r?.outdoor_windows_open || 0;
    const doorCount = r?.internal_doors_open  || 0;
    const bonusActive = r?.air_circulation_bonus ?? false;

    const statusChips = [
      winCount  > 0 ? `<span class="chip chip-blue">${ICONS.WINDOW} ${winCount} ${winCount > 1 ? _tr("windows_pl","windows") : _tr("window","window")} ${_tr("window_open_word","open")}</span>` : "",
      doorCount > 0 ? `<span class="chip chip-blue">${ICONS.DOOR} ${doorCount} ${doorCount > 1 ? _tr("doors_pl","doors") : _tr("door","door")} ${_tr("door_open_word","open")}</span>` : "",
      bonusActive    ? `<span class="chip chip-green">${ICONS.WIND} ${_tr("circ_bonus", "Circulation bonus active")}</span>` : "",
      winCount === 0 && doorCount === 0
        ? `<span class="chip chip-sub">${_tr("no_open_windows_doors", "No open windows or doors")}</span>` : "",
    ].filter(Boolean).join("");

    const moldDesc =
      mold === "critical" ? _tr("mold_msg_critical", "Humidity is critical — mould is growing actively. Ventilate immediately and check cold surfaces.")
      : mold === "high"   ? _tr("mold_msg_high", "High risk of mould growth. Reduce humidity as quickly as possible.")
      : mold === "moderate" ? _tr("mold_msg_moderate", "Moderate risk. Keep an eye on humidity and make sure there is ventilation.")
      : _tr("mold_msg_low", "Humidity is at a safe level.");

    const html = `
      <style>
        :host { display:block; ${baseCSS()} font-family:var(--paper-font-body1_-_font-family,sans-serif); }

        .card {
          background:var(--bg); border-radius:18px; padding:16px 18px;
          color:var(--text); box-shadow:var(--ha-card-box-shadow,0 2px 8px rgba(0,0,0,.15));
          border-top: 3px solid ${color};
          background-image: linear-gradient(180deg, ${color}0d 0%, transparent 60px);
        }

        .header { display:flex; align-items:center; gap:14px; margin-bottom:14px; }
        .ring-wrap { position:relative; flex-shrink:0; width:100%; aspect-ratio:1/1; max-width:100%; }
        .ring-svg { width:100% !important; height:100% !important; }
        .ring-center {
          position:absolute; inset:0;
          display:flex; flex-direction:column; align-items:center; justify-content:center;
        }
        .ring-val  { font-weight:700; line-height:1; }
        .ring-unit { font-size:10px; color:var(--sub); }

        .header-info { flex:1; min-width:0; }
        .room-title { font-size:20px; font-weight:800; margin-bottom:5px; line-height:1.1; }
        .status-badge {
          display:inline-flex; align-items:center; gap:5px;
          padding:4px 12px; border-radius:20px;
          font-size:12px; font-weight:700;
          background:${color}1a; color:${color};
          ${status !== "good" ? "animation:bdot-pulse 2s infinite;" : ""}
        }
        .bdot { width:7px; height:7px; border-radius:50%; background:${color}; animation:bdot 2s infinite; }
        @keyframes bdot { 0%,100%{opacity:1}50%{opacity:.4} }
        @keyframes bdot-pulse { 0%,100%{box-shadow:0 0 0 0 ${color}40}50%{box-shadow:0 0 0 6px ${color}00} }
        .crit-since-row {
          font-size:11px; color:#ef4444; font-weight:600; margin:-4px 0 12px;
          display:inline-flex; align-items:center; gap:5px;
          background:#ef444414; border-radius:8px; padding:4px 10px;
          animation: crit-glow 3s ease-in-out infinite;
        }
        @keyframes blink { 0%,100%{opacity:1}50%{opacity:.55} }
        @keyframes led-fade { 0%,100%{opacity:1} 50%{opacity:.45} }
        @keyframes crit-glow { 0%,100%{opacity:1} 50%{opacity:.6} }
        .alarm-banner {
          display:flex; align-items:center; gap:8px;
          background:#ef444422; color:#ef4444; border-radius:10px;
          padding:8px 12px; font-size:12px; font-weight:700;
          margin-bottom:12px; animation: led-fade 2.4s ease-in-out infinite;
        }

        .sev-wrap { margin-bottom:14px; }
        .sev-label-row {
          display:flex; justify-content:space-between; align-items:center;
          margin-bottom:5px; font-size:11px; color:var(--sub);
        }
        .sev-score { font-size:13px; font-weight:700; color:${color}; }
        .sev-track {
          height:6px; border-radius:3px; background:var(--div);
          overflow:visible; position:relative;
        }
        .sev-fill {
          position:absolute; top:0; left:0; height:100%;
          width:${sevPct}%; background:${color};
          border-radius:3px; transition:width .6s;
          box-shadow:0 0 6px ${color}80;
        }
        .sev-marker {
          position:absolute; top:-3px;
          width:12px; height:12px; border-radius:50%;
          background:${color}; border:2px solid var(--bg);
          left:calc(${sevPct}% - 6px);
          transition:left .6s;
          box-shadow:0 0 4px ${color};
        }

        .divider { height:1px; background:var(--div); margin:12px 0; }
        .section-lbl {
          font-size:10px; font-weight:600; text-transform:uppercase;
          letter-spacing:1px; color:var(--sub); margin-bottom:8px;
        }

        .metrics-grid {
          display:grid;
          grid-template-columns:repeat(4, 1fr);
          gap:8px;
        }
        .metric-cell {
          background:var(--bg2); border-radius:12px;
          padding:10px 6px; text-align:center;
          transition:transform .15s;
        }
        .metric-cell:hover { transform:translateY(-2px); }
        .mc-icon { font-size:18px; margin-bottom:4px; }
        .mc-val  { font-size:15px; font-weight:800; line-height:1.1; }
        .mc-lbl  { font-size:8px; color:var(--sub); margin-top:3px; text-transform:uppercase; letter-spacing:.5px; }

        .trends-row { display:flex; gap:8px; }
        .trend-chip {
          flex:1; background:var(--bg2); border-radius:10px;
          padding:10px 8px; text-align:center;
        }
        .trend-header { font-size:9px; font-weight:700; color:var(--sub); text-transform:uppercase; letter-spacing:.8px; margin-bottom:6px; display:flex; align-items:center; justify-content:center; gap:4px; }
        .trend-arrow  { font-size:24px; font-weight:900; line-height:1; margin-bottom:4px; }
        .trend-label  { font-size:10px; font-weight:700; margin-top:2px; }

        .detail-status-grid {
          display:grid; grid-template-columns:1fr 1fr; gap:8px;
        }
        .ds-cell {
          background:var(--bg2); border-radius:12px;
          padding:12px; border-left:3px solid transparent;
        }
        .ds-full { grid-column:1 / -1; }
        .ds-header { display:flex; align-items:center; gap:8px; margin-bottom:4px; }
        .ds-icon   { font-size:20px; flex-shrink:0; }
        .ds-title  { font-size:14px; font-weight:700; line-height:1.2; }
        .ds-sub    { font-size:9px; font-weight:600; color:var(--sub); text-transform:uppercase; letter-spacing:.8px; margin-bottom:5px; }
        .ds-detail { font-size:11px; color:var(--sub); line-height:1.5; }
        .ds-reading{ font-size:10px; color:var(--sub); margin-top:4px; opacity:.7; }

        .chips-row { display:flex; flex-wrap:wrap; gap:6px; }
        .chip {
          font-size:11px; font-weight:500;
          padding:5px 10px; border-radius:20px;
          display:inline-flex; align-items:center; gap:5px;
        }
        .chip-blue  { background:#0ea5e91a; color:#0ea5e9; }
        .chip-green { background:#10b9811a; color:#10b981; }
        .chip-sub   { background:var(--bg2); color:var(--sub); }

        .loading { color:var(--sub); font-size:13px; padding:16px 0; text-align:center; }
        .load-error { padding:16px 0; text-align:center; }
        .err-icon  { font-size:28px; margin-bottom:8px; }
        .err-title { font-size:14px; font-weight:700; color:#ef4444; margin-bottom:4px; }
        .err-sub   { font-size:12px; color:var(--sub); margin-bottom:6px; line-height:1.5; }
        .err-sub code { background:var(--bg2); padding:2px 6px; border-radius:4px; color:var(--text); font-size:11px; }
        .err-detail { font-size:10px; color:var(--sub); opacity:.6; }
      </style>
      <ha-card>
        <div class="card">

          ${this._loadError && !r ? `
            <div class="load-error">
              <div class="err-icon">${ICONS.WARN}</div>
              <div class="err-title">${_tr("load_room_error", "Could not load room data")}</div>
              <div class="err-sub">${_tr("check_room_name","Check that the room name matches exactly:")}<br><code>${esc(this._config.room || _tr("unknown_room", "unknown"))}</code></div>
              <div class="err-detail">${esc(loadErrorText(this._loadErrorCode, this._loadError))}</div>
            </div>
          ` : !r ? `<div class="loading">${_tr("loading", "Loading data…")}</div>` : `

            <div class="header">
              ${severityRingHTML(sev, color, 88)}
              <div class="header-info">
                <div class="room-title">${esc(title)}</div>
                <div class="status-badge">
                  <span class="bdot"></span>
                  ${statusLabel(status)}
                </div>
              </div>
            </div>

            ${r.led_alarm_active ? `<div class="alarm-banner">${ICONS.RED} ${_tr("led_alarm_room", "LED alarm active in this room")}</div>` : ""}
            ${status === "critical" && r.critical_since ? `<div class="crit-since-row">${ICONS.WARN} ${_tr("critical_since","Critical since")} ${fmtTimeSince(r.critical_since)}</div>` : ""}

            <div class="sev-wrap">
              <div class="sev-label-row">
                <span>${_tr("severity_score", "Severity score")}</span>
                <span class="sev-score">${Math.round(sev)} / 100</span>
              </div>
              <div class="sev-track">
                <div class="sev-fill"></div>
                <div class="sev-marker"></div>
              </div>
            </div>

            <div class="section-lbl">${_tr("measurements", "Measurements")}</div>
            <div class="metrics-grid">${metrics || `<span style="color:var(--sub);font-size:12px;">${_tr("no_sensors", "No sensors configured")}</span>`}</div>

            ${!compact ? `
              <div class="divider"></div>
              <div class="section-lbl">${_tr("trends_15", "Trends (15 min)")}</div>
              <div class="trends-row">
                <div class="trend-chip">
                  <div class="trend-header">${ICONS.WATER} ${_tr("humidity", "Humidity")}</div>
                  <div class="trend-arrow" style="color:${trendColor(trends.humidity)}">${trendIcon(trends.humidity)}</div>
                  <div class="trend-label" style="color:${trendColor(trends.humidity)}">${trendLabel(trends.humidity)}</div>
                </div>
                <div class="trend-chip">
                  <div class="trend-header">${ICONS.FOG} CO₂</div>
                  <div class="trend-arrow" style="color:${trendColor(trends.co2)}">${trendIcon(trends.co2)}</div>
                  <div class="trend-label" style="color:${trendColor(trends.co2)}">${trendLabel(trends.co2)}</div>
                </div>
                <div class="trend-chip">
                  <div class="trend-header">${ICONS.CHART} Score</div>
                  <div class="trend-arrow" style="color:${trendColor(trends.severity)}">${trendIcon(trends.severity)}</div>
                  <div class="trend-label" style="color:${trendColor(trends.severity)}">${trendLabel(trends.severity)}</div>
                </div>
              </div>` : ""}

            <div class="divider"></div>
            <div class="section-lbl">${_tr("status_title", "Indoor climate status")}</div>
            <div class="detail-status-grid">

              <div class="ds-cell" style="border-left-color:${vColor}">
                <div class="ds-header">
                  <span class="ds-icon">${vent.status === "yes" ? ICONS.VENT_YES : vent.status === "optional" ? ICONS.THINK : ICONS.CLOCK}</span>
                  <span class="ds-title" style="color:${vColor}">${ventLabel(vent.status)}</span>
                </div>
                <div class="ds-sub">${_tr("ventilation", "Ventilation")}</div>
                <div class="ds-detail">${(vent.reason || []).map(ventReasonLabel).join(", ") || _tr("all_ok", "Indoor climate is OK")}</div>
              </div>

              <div class="ds-cell" style="border-left-color:${mColor}">
                <div class="ds-header">
                  <span class="ds-icon">${moldIcon(mold)}</span>
                  <span class="ds-title" style="color:${mColor}">${mold==="low"?_tr("low", "Low"):mold==="moderate"?_tr("moderate", "Moderate"):mold==="high"?_tr("high", "High"):_tr("crit", "Critical")}</span>
                </div>
                <div class="ds-sub">${_tr("mold_risk_title", "Mold risk")}</div>
                <div class="ds-detail">${moldDesc}</div>
                ${r.mold_humidity != null ? `<div class="ds-reading">${_tr("humidity_sensor","Humidity sensor:")} ${r.mold_humidity.toFixed(1)} %</div>` : ""}
              </div>

              ${r.has_dehumidifier ? `
              <div class="ds-cell ds-full" style="border-left-color:${dehumColor(r.dehumidifier_recommendation||'no')}">
                <div class="ds-header">
                  <span class="ds-icon">${dehumIcon(r.dehumidifier_recommendation||'no') || ICONS.WATER}</span>
                  <span class="ds-title" style="color:${dehumColor(r.dehumidifier_recommendation||'no')}">${dehumLabel(r.dehumidifier_recommendation||'no')}</span>
                </div>
                <div class="ds-sub">${_tr("dehumidifier", "Dehumidifier")}${r.dehumidifier_mode && r.dehumidifier_mode !== 'off' ? ` · ${dehumModeLabel(r.dehumidifier_mode)}` : ''}</div>
                <div class="ds-detail">${r.dehumidifier_recommendation === 'yes' ? _tr("dehum_msg_high", "Humidity or mould risk is raised — a dehumidifier is recommended.") : r.dehumidifier_recommendation === 'optional' ? _tr("dehum_msg_moderate", "Humidity is slightly raised — consider turning on the dehumidifier.") : _tr("dehum_msg_ok", "Humidity is at a safe level.")}</div>
              </div>` : ""}

            </div>

            ${!compact ? `
              <div class="divider"></div>
              <div class="section-lbl">${_tr("windows_and_doors", "Windows and doors")}</div>
              <div class="chips-row">${statusChips}</div>` : ""}

          `}
        </div>
      </ha-card>`;

    try {
      this.shadowRoot.innerHTML = html;
    } catch (e) {
      console.error("[indeklima-room-detail-card] Render failed:", e);
      this.shadowRoot.innerHTML = `
        <style>${baseCSS()}</style>
        <div style="color:#ef4444;padding:16px;border-radius:12px;background:var(--bg2);">
          <strong>${_tr("render_error", "Render error:")}</strong> ${esc(e.message)}
        </div>`;
    }
  }

  getCardSize() { return this._config.compact ? 4 : 8; }
}



