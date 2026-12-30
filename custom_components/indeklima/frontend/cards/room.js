// Indeklima Lovelace card: room card. Loaded on demand by indeklima-cards.js.
import { ICONS } from "/api/indeklima-icons";
import { IndeklimaCardBase, loadErrorText, _tr, wsCall, subscribe, unsubscribe, INDEKLIMA_DOMAIN, esc, avgCell, fmtNum, statusColor, statusLabel, trendIcon, trendColor, trendLabel, circLabel, circColor, ventLabel, ventColor, moldLabel, moldColor, airQualityLabel, airQualityColor, dehumLabel, dehumIcon, dehumColor, moldIcon, dehumModeLabel, fmtTimeSince, baseCSS, severityRingHTML } from "./shared.js";

// ─────────────────────────────────────────────────────────────────────────────
// indeklima-room-card (FIXED)
// ─────────────────────────────────────────────────────────────────────────────

export class IndeklimaRoomCard extends IndeklimaCardBase {
  static getStubConfig() { return { room: "Stue" }; }

  setConfig(config) {
    if (!config.room) throw new Error("indeklima-room-card: 'room' is required");
    this._config = config;
    this._render();
  }

  _batchRoomName() { return this._config?.room || null; }

  _wsMessage() {
    return {
      type: `${INDEKLIMA_DOMAIN}/get_room_data`,
      room_name: this._config.room,
    };
  }

  _errorHTML() {
    return `
      <div class="err">
        <div class="err-icon">${ICONS.WARN}</div>
        <div class="err-title">${_tr("load_room_error", "Could not load room data")}</div>
        <div class="err-sub">${_tr("check_room_name", "Check that the room name matches exactly:")}<br><code>${esc(this._config.room)}</code></div>
        <div class="err-detail">${esc(loadErrorText(this._loadErrorCode, this._loadError))}</div>
      </div>`;
  }

  _render() {
    const r     = this._data;
    const title = this._config.title ?? this._config.room;
    const status = r?.status || "good";
    const color  = statusColor(status);
    const sev    = Math.round(r?.severity || 0);
    const showP  = this._config.show_pressure ?? false;

    const metric = (icon, val, lbl) =>
      `<div class="metric"><div class="m-icon">${icon}</div><div class="m-val">${val}</div><div class="m-lbl">${lbl}</div></div>`;

    const metrics = r ? [
      (r?.temperature_sensors_count ?? 0) > 0 ? metric("&#127777;&#65039;", fmtNum(r.temperature,"°C",1), "Temp") : "",
      (r?.humidity_sensors_count ?? 0) > 0 ? metric("&#128167;", fmtNum(r.humidity,"%"), _tr("humidity_short", "Humidity")) : "",
      (r?.co2_sensors_count ?? 0) > 0 ? metric("&#127787;&#65039;", fmtNum(r.co2,"ppm"), "CO₂") : "",
      (showP && (r?.pressure_sensors_count ?? 0) > 0) ? metric("&#129517;", fmtNum(r.pressure,"hPa"), _tr("pressure", "Pressure")) : "",
    ].filter(Boolean).join("") : "";

    // FIXED: Error boundary for innerHTML
    const html = `
      <style>
        :host { display: block; ${baseCSS()} font-family: var(--paper-font-body1_-_font-family, sans-serif); }
        .card {
          background: var(--bg); border-radius: 18px; padding: 14px 16px;
          color: var(--text); box-shadow: var(--ha-card-box-shadow, 0 2px 8px rgba(0,0,0,.15));
          border-left: 5px solid ${color};
          background-image: linear-gradient(135deg, ${color}12 0%, transparent 50%);
        }
        .header { display:flex; align-items:center; justify-content:space-between; margin-bottom:12px; }
        .room-name { font-size:16px; font-weight:700; }
        .status-pill {
          font-size:10px; font-weight:700; padding:3px 9px; border-radius:20px;
          background:${color}22; color:${color}; text-transform:uppercase; letter-spacing:.5px;
          ${status !== "good" ? "animation:blink 2s infinite;" : ""}
        }
        @keyframes blink { 0%,100%{opacity:1}50%{opacity:.55} }
        @keyframes led-fade { 0%,100%{opacity:1} 50%{opacity:.45} }
        @keyframes crit-glow { 0%,100%{opacity:1} 50%{opacity:.6} }
        .crit-since {
          font-size:10px; color:#ef4444; margin:-6px 0 10px; font-weight:600;
          display:inline-block; background:#ef444414; border-radius:8px; padding:2px 8px;
          animation: crit-glow 3s ease-in-out infinite;
        }
        .chip.alarm { color:#ef4444; background:#ef444422; animation: led-fade 2.4s ease-in-out infinite; }
        .metrics { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin-bottom:10px; }
        .metric { background:var(--bg2); border-radius:10px; padding:9px 6px; text-align:center; }
        .m-icon { font-size:16px; margin-bottom:3px; }
        .m-val  { font-size:14px; font-weight:700; line-height:1.1; }
        .m-lbl  { font-size:9px; color:var(--sub); margin-top:2px; text-transform:uppercase; }
        .sev-row { display:flex; align-items:center; gap:8px; font-size:11px; color:var(--sub); }
        .sev-bar { flex:1; height:4px; background:var(--div); border-radius:2px; overflow:hidden; }
        .sev-fill { height:100%; background:${color}; border-radius:2px; width:${sev}%; transition:width .6s; }
        .sev-val { font-weight:700; color:${color}; font-size:12px; min-width:36px; text-align:right; }
        .footer { display:flex; gap:6px; margin-top:6px; flex-wrap:wrap; }
        .chip { font-size:10px; background:var(--bg2); padding:3px 7px; border-radius:6px; color:var(--sub); }
        .chip.open { color:#0ea5e9; }
        .rc-status {
          display:flex; align-items:stretch; margin-top:8px;
          background:var(--bg2); border-radius:12px; overflow:hidden;
        }
        .rc-sc-cell {
          flex:1; display:flex; flex-direction:column;
          align-items:center; justify-content:center;
          padding:8px 4px; gap:2px;
          border-bottom:3px solid transparent;
        }
        .rc-sc-div { width:1px; background:var(--div); margin:6px 0; flex-shrink:0; }
        .rc-sc-ico { font-size:16px; line-height:1; }
        .rc-sc-val { font-size:10px; font-weight:700; text-align:center; line-height:1.2; }
        .rc-sc-lbl { font-size:7px; color:var(--sub); text-transform:uppercase; letter-spacing:.5px; }
        .loading { color:var(--sub); font-size:12px; padding:8px 0; }
        .err { text-align:center; padding:12px 0; }
        .err-icon  { font-size:24px; margin-bottom:6px; }
        .err-title { font-size:13px; font-weight:700; color:#ef4444; margin-bottom:4px; }
        .err-sub   { font-size:11px; color:var(--sub); margin-bottom:4px; line-height:1.5; }
        .err-sub code { background:var(--bg2); padding:2px 6px; border-radius:4px; color:var(--text); font-size:11px; }
        .err-detail { font-size:10px; color:var(--sub); opacity:.6; }
      </style>
      <ha-card>
        <div class="card">
          <div class="header">
            <div class="room-name">${esc(title)}</div>
            <div class="status-pill">${r ? statusLabel(status) : "..."}</div>
          </div>
          ${r && status === "critical" && r.critical_since ? `<div class="crit-since">${ICONS.WARN} ${_tr("critical_since","Critical since")} ${fmtTimeSince(r.critical_since)}</div>` : ""}
          ${!r ? (this._loadError ? this._errorHTML() : `<div class="loading">${_tr("loading", "Loading data…")}</div>`) : `
            <div class="metrics">${metrics}</div>
            <div class="sev-row">
              <span>${_tr("severity_label", "Severity")}</span>
              <div class="sev-bar"><div class="sev-fill"></div></div>
              <span class="sev-val">${sev}/100</span>
            </div>
            ${(r.outdoor_windows_open > 0 || r.internal_doors_open > 0 || r.air_circulation_bonus || r.led_alarm_active) ? `
            <div class="footer">
              ${r.led_alarm_active ? `<span class="chip alarm">${ICONS.RED} ${_tr("led_alarm", "LED alarm active")}</span>` : ""}
              ${r.outdoor_windows_open > 0 ? `<span class="chip open">${ICONS.WINDOW} ${r.outdoor_windows_open} ${r.outdoor_windows_open>1 ? _tr("windows_pl", "windows") : _tr("window", "window")}</span>` : ""}
              ${r.internal_doors_open  > 0 ? `<span class="chip open">${ICONS.DOOR} ${r.internal_doors_open} ${r.internal_doors_open>1 ? _tr("doors_pl","doors") : _tr("door","door")}</span>` : ""}
              ${r.air_circulation_bonus    ? `<span class="chip open">${ICONS.WIND} ${_tr("circ_bonus", "Circulation bonus active")}</span>` : ""}
            </div>` : ""}
            <div class="rc-status">
              <div class="rc-sc-cell" style="border-bottom-color:${moldColor(r.mold_risk||'low')}">
                <div class="rc-sc-ico">${moldIcon(r.mold_risk)}</div>
                <div class="rc-sc-val" style="color:${moldColor(r.mold_risk||'low')}">${r.mold_risk==="low"?_tr("low", "Low"):r.mold_risk==="moderate"?_tr("moderate", "Moderate"):r.mold_risk==="high"?_tr("high", "High"):_tr("crit", "Critical")}</div>
                <div class="rc-sc-lbl">${_tr("mold_short", "Mold")}</div>
              </div>
              ${r.has_dehumidifier ? `
              <div class="rc-sc-div"></div>
              <div class="rc-sc-cell" style="border-bottom-color:${dehumColor(r.dehumidifier_recommendation||'no')}">
                <div class="rc-sc-ico">${dehumIcon(r.dehumidifier_recommendation||'no') || ICONS.WATER}</div>
                <div class="rc-sc-val" style="color:${dehumColor(r.dehumidifier_recommendation||'no')}">${r.dehumidifier_recommendation==='yes'?_tr("on_short", "On"):r.dehumidifier_recommendation==='optional'?_tr("consider_short", "Consider"):'OK'}</div>
                <div class="rc-sc-lbl">${_tr("dehumidifier", "Dehumidifier")}${r.dehumidifier_mode && r.dehumidifier_mode !== 'off' ? ` · ${dehumModeLabel(r.dehumidifier_mode)}` : ''}</div>
              </div>` : ""}
            </div>
          `}
        </div>
      </ha-card>`;

    try {
      this.shadowRoot.innerHTML = html;
    } catch (e) {
      console.error("[indeklima-room-card] Render failed:", e);
      this.shadowRoot.innerHTML = `
        <style>${baseCSS()}</style>
        <div style="color:#ef4444;padding:16px;border-radius:12px;background:var(--bg2);">
          <strong>${_tr("render_error", "Render error:")}</strong> ${esc(e.message)}
        </div>`;
    }
  }

  getCardSize() { return 3; }
}



