// Indeklima Lovelace card: house overview, mobile. Loaded on demand by indeklima-cards.js.
import { ICONS } from "/api/indeklima-icons";
import { IndeklimaCardBase, _tr, wsCall, subscribe, unsubscribe, INDEKLIMA_DOMAIN, esc, avgCell, fmtNum, statusColor, statusLabel, trendIcon, trendColor, trendLabel, circLabel, circColor, ventLabel, ventColor, moldLabel, moldColor, airQualityLabel, airQualityColor, dehumLabel, dehumIcon, dehumColor, moldIcon, dehumModeLabel, fmtTimeSince, baseCSS, severityRingHTML } from "./shared.js";

// ─────────────────────────────────────────────────────────────────────────────
// indeklima-hub-card (FIXED)
// ─────────────────────────────────────────────────────────────────────────────

export class IndeklimaHubCard extends IndeklimaCardBase {
  static getStubConfig() { return { title: "Indeklima Overblik" }; }

  setConfig(config) {
    this._config = config ?? {};
    this._render();
  }

  _wsMessage() {
    return { type: `${INDEKLIMA_DOMAIN}/get_climate_data` };
  }

  _render() {
    const d       = this._data;
    const title   = this._config.title ?? _tr("hub_title", "Indoor climate overview");
    const compact = this._config.compact ?? false;
    const status  = d?.status || "good";
    const color   = statusColor(status);
    const sev     = d?.severity || 0;
    const rooms   = d?.rooms   || [];
    const avgs    = d?.averages || {};
    const trends  = d?.trends  || {};
    const vent    = d?.ventilation || {};
    const vColor  = ventColor(vent.status);

    // FIXED: Single-pass room filtering instead of double filter
    const problemRooms = [];
    const okRooms = [];
    for (const room of rooms) {
      (room.status === "good" ? okRooms : problemRooms).push(room);
    }

    const makeRoomCard = (r) => {
      const rc = statusColor(r.status);
      const metrics = [
        (r?.temperature_sensors_count ?? 0) > 0 ? `<div class="rc-metric"><div class="rc-val">${fmtNum(r.temperature,"°C",1)}</div><div class="rc-lbl">Temp</div></div>` : "",
        (r?.humidity_sensors_count ?? 0) > 0 ? `<div class="rc-metric"><div class="rc-val">${fmtNum(r.humidity,"%")}</div><div class="rc-lbl">${_tr("humidity_short", "Humidity")}</div></div>` : "",
        (r?.co2_sensors_count ?? 0) > 0 ? `<div class="rc-metric"><div class="rc-val">${fmtNum(r.co2,"ppm")}</div><div class="rc-lbl">CO₂</div></div>` : "",
      ].filter(Boolean).join("");
      return `<div class="room-card" style="border-left-color:${rc};background-image:linear-gradient(90deg,${rc}0e 0%,transparent 40%);">
        <div class="rc-top">
          <div class="rc-name">${esc(r.name)}</div>
          <span class="rc-pill" style="background:${rc}22;color:${rc};${r.status!=="good"?"animation:blink 2s infinite;":""}">${statusLabel(r.status)}</span>
        </div>
        <div class="rc-bottom">
          <div class="rc-metrics">${metrics}</div>
          <span class="rc-mold" style="color:${moldColor(r.mold_risk||'low')};font-size:10px;">${moldIcon(r.mold_risk)} ${moldLabel(r.mold_risk)}</span>
        </div>
      </div>`;
    };

    const problemCards = problemRooms.map(makeRoomCard).join("");
    const okChips = okRooms.map(r =>
      `<div class="ok-chip">${ICONS.CHECK} ${esc(r.name)}</div>`
    ).join("");
    const okSection = okRooms.length > 0 ? `
      <div class="ok-rooms-wrap">
        <div class="ok-rooms-lbl">${okRooms.length} ${_tr("rooms_no_problems", "rooms without problems")}</div>
        <div class="ok-chips-row">${okChips}</div>
      </div>` : "";

    const roomCards = problemCards + okSection;

    const html = `
      <style>
        :host { display:block; ${baseCSS()} font-family:var(--paper-font-body1_-_font-family,sans-serif); }
        .card {
          background:var(--bg); border-radius:18px; padding:16px 18px;
          color:var(--text); box-shadow:var(--ha-card-box-shadow,0 2px 8px rgba(0,0,0,.15));
        }
        .card-title {
          font-size:12px; font-weight:700; text-transform:uppercase;
          letter-spacing:1px; color:var(--sub); margin-bottom:14px;
        }
        .divider { height:1px; background:var(--div); margin:12px 0; }
        .section-lbl {
          font-size:10px; font-weight:600; text-transform:uppercase;
          letter-spacing:1px; color:var(--sub); margin-bottom:8px;
        }
        .loading { color:var(--sub); font-size:13px; padding:8px 0; }

        .top-row { display:flex; align-items:center; gap:16px; }
        .ring-wrap { position:relative; flex-shrink:0; width:100%; aspect-ratio:1/1; max-width:100%; }
        .ring-svg { width:100% !important; height:100% !important; }
        .ring-center {
          position:absolute; inset:0;
          display:flex; flex-direction:column; align-items:center; justify-content:center;
        }
        .ring-val  { font-weight:700; line-height:1; }
        .ring-unit { font-size:10px; color:var(--sub); }
        .top-info { flex:1; min-width:0; }
        .status-badge {
          display:inline-flex; align-items:center; gap:5px;
          padding:4px 10px; border-radius:20px;
          font-size:11px; font-weight:700; margin-bottom:8px;
        }
        .badge-dot { width:6px; height:6px; border-radius:50%; animation:bdot 2s infinite; }
        @keyframes bdot { 0%,100%{opacity:1}50%{opacity:.4} }
        .status-title { font-size:16px; font-weight:700; margin-bottom:2px; }
        .status-sub   { font-size:12px; color:var(--sub); }

        .hub-sev-wrap { margin-top:10px; }
        .hub-sev-row {
          display:flex; justify-content:space-between; align-items:center;
          margin-bottom:5px; font-size:11px; color:var(--sub);
        }
        .hub-sev-lbl   { font-size:10px; }
        .hub-sev-score { font-size:12px; font-weight:700; }
        .hub-sev-track {
          height:6px; border-radius:3px; background:var(--div);
          overflow:visible; position:relative;
        }
        .hub-sev-fill {
          position:absolute; top:0; left:0; height:100%;
          border-radius:3px; transition:width .6s;
          box-shadow:0 0 6px var(--color, #10b981);
        }
        .hub-sev-marker {
          position:absolute; top:-3px;
          width:12px; height:12px; border-radius:50%;
          border:2px solid var(--bg);
          transition:left .6s;
          box-shadow:0 0 4px rgba(0,0,0,.4);
        }

        .avgs { display:flex; gap:8px; flex-wrap:wrap; margin-top:10px; }
        .avg-chip { background:var(--bg2); border-radius:8px; padding:7px 10px; text-align:center; flex:1; min-width:70px; }
        .avg-val { font-size:14px; font-weight:700; }
        .avg-lbl { font-size:9px; color:var(--sub); margin-top:2px; text-transform:uppercase; }

        .rooms-list { display:flex; flex-direction:column; gap:6px; flex:1; min-height:0; }
        .room-card {
          background:var(--bg2); border-radius:12px; padding:10px 12px;
          border-left:4px solid transparent;
          flex:1; min-height:0;
        }
        .rc-top  { display:flex; align-items:center; justify-content:space-between; margin-bottom:6px; }
        .rc-bottom { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:4px; }
        .rc-name  { font-size:13px; font-weight:700; flex:1; min-width:0; }
        .rc-pill  {
          font-size:9px; font-weight:700; padding:2px 7px; border-radius:20px;
          text-transform:uppercase; letter-spacing:.4px; flex-shrink:0;
        }
        .rc-mold  { font-size:10px; flex-shrink:0; }
        .rc-metrics { display:flex; gap:5px; flex-wrap:wrap; }
        .rc-metric  { text-align:center; min-width:38px; }
        .rc-val     { font-size:12px; font-weight:700; line-height:1.1; }
        .rc-lbl     { font-size:8px; color:var(--sub); margin-top:1px; text-transform:uppercase; }
        .ok-rooms-wrap { margin-top:4px; padding:8px 10px; background:var(--bg2); border-radius:10px; }
        .ok-rooms-lbl  { font-size:9px; font-weight:600; color:var(--sub); text-transform:uppercase; letter-spacing:.8px; margin-bottom:6px; }
        .ok-chips-row  { display:flex; flex-wrap:wrap; gap:5px; }
        .ok-chip       { font-size:10px; background:var(--bg); color:#10b981; padding:3px 8px; border-radius:6px; border:1px solid #10b98130; }

        .status-center {
          display:flex; align-items:stretch;
          background:var(--bg2); border-radius:14px; overflow:hidden;
        }
        .sc-cell {
          flex:1; display:flex; flex-direction:column;
          align-items:center; justify-content:center;
          padding:10px 4px; gap:3px;
          border-bottom:3px solid transparent;
        }
        .sc-divider { width:1px; background:var(--div); margin:8px 0; flex-shrink:0; }
        .sc-icon  { font-size:20px; line-height:1; }
        .sc-val   { font-size:11px; font-weight:700; text-align:center; line-height:1.2; }
        .sc-lbl   { font-size:8px; color:var(--sub); text-transform:uppercase; letter-spacing:.6px; }

        .trends-row { display:flex; gap:8px; }
        .trend-chip { flex:1; background:var(--bg2); border-radius:10px; padding:10px 8px; text-align:center; }
        .trend-header { font-size:9px; font-weight:700; color:var(--sub); text-transform:uppercase; letter-spacing:.8px; margin-bottom:6px; display:flex; align-items:center; justify-content:center; gap:4px; }
        .trend-arrow { font-size:22px; font-weight:900; line-height:1; margin-bottom:4px; }
        .trend-label { font-size:10px; font-weight:600; margin-top:2px; }
      </style>
      <ha-card>
        <div class="card">
          <div class="card-title">${esc(title)}</div>
          ${!d ? `<div class="loading">${_tr("loading", "Loading data…")}</div>` : `
            <div class="top-row">
              ${severityRingHTML(sev, color, 90)}
              <div class="top-info">
                <div class="status-badge" style="background:${color}1a;color:${color};" role="img" aria-label="${statusLabel(status)}">
                  <span class="badge-dot" style="background:${color}"></span>
                  ${statusLabel(status)}
                </div>
                <div class="status-title">${d.room_count} ${_tr("rooms_monitored", "rooms monitored")}</div>
                <div class="status-sub">${ICONS.WINDOW} ${d.open_windows_count ?? 0} ${_tr("open_windows_short", "open windows")}</div>
              </div>
            </div>
            <div class="hub-sev-wrap">
              <div class="hub-sev-row">
                <span class="hub-sev-lbl">${_tr("severity_score", "Severity score")}</span>
                <span class="hub-sev-score" style="color:${color}">${Math.round(sev)} / 100</span>
              </div>
              <div class="hub-sev-track">
                <div class="hub-sev-fill" style="width:${Math.min(100,sev)}%;background:${color}"></div>
                <div class="hub-sev-marker" style="left:calc(${Math.min(100,sev)}% - 6px);background:${color}"></div>
              </div>
            </div>

            ${!compact ? `
              <div class="divider"></div>
              <div class="section-lbl">${_tr("average", "Average")}</div>
              <div class="avgs">
                ${(avgs?.temperature ?? null) != null ? `<div class="avg-chip"><div class="avg-val">${fmtNum(avgs.temperature,"°C",1)}</div><div class="avg-lbl">Temp</div></div>` : ""}
                ${(avgs?.humidity ?? null) != null ? `<div class="avg-chip"><div class="avg-val">${fmtNum(avgs.humidity,"%")}</div><div class="avg-lbl">${_tr("humidity_short", "Humidity")}</div></div>` : ""}
                ${(avgs?.co2 ?? null) != null ? `<div class="avg-chip"><div class="avg-val">${fmtNum(avgs.co2,"ppm")}</div><div class="avg-lbl">CO₂</div></div>` : ""}
              </div>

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
            <div class="status-center">
              <div class="sc-cell" style="border-bottom-color:${moldColor(d.mold_risk||'low')}">
                <div class="sc-icon">${moldIcon(d.mold_risk)}</div>
                <div class="sc-val" style="color:${moldColor(d.mold_risk||'low')}">${d.mold_risk==="low"?_tr("low", "Low"):d.mold_risk==="moderate"?_tr("moderate", "Moderate"):d.mold_risk==="high"?_tr("high", "High"):_tr("crit", "Critical")}</div>
                <div class="sc-lbl">${_tr("mold_short", "Mold")}</div>
              </div>
              <div class="sc-divider"></div>
              <div class="sc-cell" style="border-bottom-color:${vColor}">
                <div class="sc-icon">${vent.status==="yes"?ICONS.VENT_YES:vent.status==="optional"?ICONS.THINK:ICONS.CLOCK}</div>
                <div class="sc-val" style="color:${vColor}">${ventLabel(vent.status)}</div>
                <div class="sc-lbl">${_tr("ventilation", "Ventilation")}</div>
              </div>
              <div class="sc-divider"></div>
              <div class="sc-cell" style="border-bottom-color:${circColor(d.air_circulation)}">
                <div class="sc-icon">${d.air_circulation==="good"?ICONS.WIND:d.air_circulation==="moderate"?ICONS.TORNADO:ICONS.WIND}</div>
                <div class="sc-val" style="color:${circColor(d.air_circulation)}">${d.air_circulation==="good"?_tr("good", "Good"):d.air_circulation==="moderate"?_tr("moderate", "Moderate"):_tr("poor_short", "Poor")}</div>
                <div class="sc-lbl">${_tr("circulation", "Circulation")}</div>
              </div>
              ${rooms.some(r => r.has_dehumidifier) ? `
              <div class="sc-divider"></div>
              <div class="sc-cell" style="border-bottom-color:${dehumColor(d.dehumidifier_recommendation||'no')}">
                <div class="sc-icon">${dehumIcon(d.dehumidifier_recommendation||'no') || ICONS.WATER}</div>
                <div class="sc-val" style="color:${dehumColor(d.dehumidifier_recommendation||'no')}">${d.dehumidifier_recommendation==='yes'?_tr("on_short", "On"):d.dehumidifier_recommendation==='optional'?_tr("consider_short", "Consider"):'OK'}</div>
                <div class="sc-lbl">${_tr("dehumidifier", "Dehumidifier")}</div>
              </div>` : ""}
            </div>

            <div class="divider"></div>
            <div class="section-lbl">${_tr("rooms", "Rooms")}</div>
            <div class="rooms-list">${roomCards}</div>
          `}
        </div>
      </ha-card>`;

    try {
      this.shadowRoot.innerHTML = html;
    } catch (e) {
      console.error("[indeklima-hub-card] Render failed:", e);
      this.shadowRoot.innerHTML = `
        <style>${baseCSS()}</style>
        <div style="color:#ef4444;padding:16px;border-radius:12px;background:var(--bg2);">
          <strong>${_tr("render_error", "Render error:")}</strong> ${esc(e.message)}
        </div>`;
    }
  }

  getCardSize() { return this._config.compact ? 4 : 7; }
}



