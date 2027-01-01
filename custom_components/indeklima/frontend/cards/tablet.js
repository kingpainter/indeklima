// Indeklima Lovelace card: house overview, tablet. Loaded on demand by indeklima-cards.js.
import { ICONS } from "/api/indeklima-icons";
import { IndeklimaCardBase, _tr, wsCall, subscribe, unsubscribe, INDEKLIMA_DOMAIN, esc, avgCell, fmtNum, statusColor, statusLabel, trendIcon, trendColor, trendLabel, circLabel, circColor, ventLabel, ventColor, moldLabel, moldColor, airQualityLabel, airQualityColor, dehumLabel, dehumIcon, dehumColor, moldIcon, dehumModeLabel, fmtTimeSince, baseCSS, severityRingHTML } from "./shared.js";

// ─────────────────────────────────────────────────────────────────────────────
// indeklima-tablet-card (FIXED)
// ─────────────────────────────────────────────────────────────────────────────

export class IndeklimaTabletCard extends IndeklimaCardBase {
  static getStubConfig() { return { title: "Indeklima Overblik" }; }

  setConfig(config) {
    this._config = config ?? {};
    this._render();
  }

  _wsMessage() {
    return { type: `${INDEKLIMA_DOMAIN}/get_climate_data` };
  }

  _render() {
    const d      = this._data;
    const title  = this._config.title ?? _tr("hub_title", "Indoor climate overview");
    const status = d?.status || "good";
    const color  = statusColor(status);
    const sev    = d?.severity || 0;
    const rooms  = d?.rooms   || [];
    const avgs   = d?.averages || {};
    const trends = d?.trends  || {};
    const vent   = d?.ventilation || {};
    const vColor = ventColor(vent.status);

    const col1 = !d ? `<div class="loading">${_tr("loading_short", "Loading…")}</div>` : `
      <div class="score-block">
        ${severityRingHTML(sev, color, 190)}
        <div class="score-meta">
          <div class="score-badge" style="background:${color}1a;color:${color};">
            <span class="bdot" style="background:${color}"></span>${statusLabel(status)}
          </div>
          <div class="score-subs">${d.room_count} ${_tr("rooms_short", "rooms")} · ${ICONS.WINDOW} ${d.open_windows_count ?? 0} ${_tr("open_short", "open")}</div>
        </div>
      </div>

      <div class="sec-lbl mt10">${_tr("trends_15", "Trends (15 min)")}</div>
      <div class="trends-col">
        ${[[ICONS.WATER,_tr("humidity", "Humidity"),trends.humidity],[ICONS.FOG,"CO₂",trends.co2],[ICONS.CHART,"Score",trends.severity]]
          .map(([ico, lbl, tr]) => `
            <div class="trend-row">
              <div class="trend-row-left">
                <span class="trend-ico">${ico}</span>
                <span class="trend-row-lbl">${lbl}</span>
              </div>
              <div class="trend-row-right">
                <span class="trend-row-arrow" style="color:${trendColor(tr)}">${trendIcon(tr)}</span>
                <span class="trend-row-txt" style="color:${trendColor(tr)}">${trendLabel(tr)}</span>
              </div>
            </div>`).join("")}
      </div>

      <div class="divider"></div>
      <div class="sec-lbl">${_tr("windows_doors", "Windows / doors")}</div>
      ${(d?.open_windows && d.open_windows.length)
        ? `<div class="win-list">${d.open_windows.map(w=>`<div class="win-chip">${ICONS.WINDOW} ${esc(w)}</div>`).join("")}</div>`
        : `<div class="no-win">${_tr("no_open_windows", "No open windows")}</div>`}
    `;

    const roomRows = rooms.map(r => {
      const rc = statusColor(r.status);
      const sp = Math.min(100, r.severity || 0);
      return `
        <div class="room-row" style="border-left-color:${rc};background-image:linear-gradient(90deg,${rc}0d 0%,transparent 40%);">
          <div class="rr-left">
            <div class="rr-name">${esc(r.name)}</div>
            <span class="rr-pill" style="background:${rc}22;color:${rc};${r.status!=="good"?"animation:blink 2s infinite;":""}">${statusLabel(r.status)}</span>
            <span class="rr-mold" style="font-size:11px;margin-left:4px;color:${moldColor(r.mold_risk||'low')}">${moldIcon(r.mold_risk)} ${moldLabel(r.mold_risk)}</span>
            <span style="font-size:11px;margin-left:4px;color:${airQualityColor(r.air_quality||'good')}">${r.air_quality==="good"?ICONS.LEAF:r.air_quality==="moderate"?ICONS.WIND:r.air_quality==="poor"?ICONS.BLOCK:ICONS.SKULL} ${airQualityLabel(r.air_quality||'good')}</span>
          </div>
          <div class="rr-metrics">
            ${(r?.temperature_sensors_count ?? 0) > 0 ? `<div class="rrm"><div class="rrm-v">${fmtNum(r.temperature,"°C",1)}</div><div class="rrm-l">Temp</div></div>` : ""}
            ${(r?.humidity_sensors_count ?? 0) > 0 ? `<div class="rrm"><div class="rrm-v">${fmtNum(r.humidity,"%")}</div><div class="rrm-l">${_tr("humidity_short", "Humidity")}</div></div>` : ""}
            ${(r?.co2_sensors_count ?? 0) > 0 ? `<div class="rrm"><div class="rrm-v">${fmtNum(r.co2,"ppm")}</div><div class="rrm-l">CO2</div></div>` : ""}
            ${(r?.pm2_5_sensors_count ?? 0) > 0 ? `<div class="rrm"><div class="rrm-v">${fmtNum(r.pm2_5,"µg/m³")}</div><div class="rrm-l">PM2.5</div></div>` : ""}
            ${(r?.pm10_0_sensors_count ?? 0) > 0 ? `<div class="rrm"><div class="rrm-v">${fmtNum(r.pm10_0,"µg/m³")}</div><div class="rrm-l">PM10</div></div>` : ""}
          </div>
          <div class="rr-sev">
            <div class="rr-sev-val" style="color:${rc}">${Math.round(sp)}</div>
            <div class="rr-bar-bg"><div class="rr-bar" style="width:${sp}%;background:${rc}"></div></div>
          </div>
        </div>`;
    }).join("");

    const col2 = `
      <div class="sec-lbl">${rooms.length} ${_tr("rooms_short", "rooms")}</div>
      <div class="rooms-list">${roomRows || `<div class="loading">${_tr("no_rooms", "No rooms configured")}</div>`}</div>
    `;

    const col3 = !d ? "" : `
      <div class="sec-lbl">${_tr("average", "Average")}</div>
      <div class="avg-grid">
        ${avgCell(avgs?.temperature, ICONS.THERMO, fmtNum(avgs.temperature,"°C",1), "Temp", statusColor(d.status))}
        ${avgCell(avgs?.humidity, ICONS.WATER, fmtNum(avgs.humidity,"%"), _tr("humidity_short", "Humidity"), statusColor(d.status))}
        ${avgCell(avgs?.co2, ICONS.FOG, fmtNum(avgs.co2,"ppm"), "CO2", statusColor(d.status))}
        ${avgCell(avgs?.pressure, ICONS.CHART, fmtNum(avgs.pressure,"hPa"), _tr("pressure", "Pressure"), statusColor(d.status))}
        ${avgCell(avgs?.pm2_5, ICONS.WIND, fmtNum(avgs.pm2_5,"µg/m³"), "PM2.5", statusColor(d.status))}
        ${avgCell(avgs?.pm10_0, ICONS.TORNADO, fmtNum(avgs.pm10_0,"µg/m³"), "PM10", statusColor(d.status))}
        ${avgCell(avgs?.voc, ICONS.VOC, fmtNum(avgs.voc,"mg/m³",1), "VOC", "#8b5cf6")}
        ${avgCell(avgs?.formaldehyde, ICONS.FORMALDEHYDE, fmtNum(avgs.formaldehyde,"mg/m³",2), "Formaldehyd", "#f43f5e")}
      </div>

      <div class="divider"></div>
      <div class="sec-lbl">${_tr("status", "Status")}</div>
      <div class="stat-grid">
        <div class="stat-cell" style="border-bottom-color:${vColor}">
          <div class="stat-ico">${vent.status==="yes"?ICONS.VENT_YES:vent.status==="optional"?ICONS.THINK:ICONS.CLOCK}</div>
          <div class="stat-val" style="color:${vColor}">${ventLabel(vent.status)}</div>
          <div class="stat-lbl">${_tr("ventilation", "Ventilation")}</div>
        </div>
        <div class="stat-cell" style="border-bottom-color:${moldColor(d.mold_risk||'low')}">
          <div class="stat-ico">${moldIcon(d.mold_risk)}</div>
          <div class="stat-val" style="color:${moldColor(d.mold_risk||'low')}">${d.mold_risk==="low"?_tr("low", "Low"):d.mold_risk==="moderate"?_tr("moderate", "Moderate"):d.mold_risk==="high"?_tr("high", "High"):_tr("crit", "Critical")}</div>
          <div class="stat-lbl">${_tr("mold_short", "Mold")}</div>
        </div>
        <div class="stat-cell" style="border-bottom-color:${circColor(d.air_circulation)}">
          <div class="stat-ico">${d.air_circulation==="good"?ICONS.WIND:d.air_circulation==="moderate"?ICONS.TORNADO:ICONS.WIND}</div>
          <div class="stat-val" style="color:${circColor(d.air_circulation)}">${d.air_circulation==="good"?_tr("good", "Good"):d.air_circulation==="moderate"?_tr("moderate", "Moderate"):_tr("poor_short", "Poor")}</div>
          <div class="stat-lbl">${_tr("circulation", "Circulation")}</div>
        </div>
        ${rooms.some(r => r.has_dehumidifier) ? `
        <div class="stat-cell" style="border-bottom-color:${dehumColor(d.dehumidifier_recommendation||'no')}">
          <div class="stat-ico">${dehumIcon(d.dehumidifier_recommendation||'no') || ICONS.WATER}</div>
          <div class="stat-val" style="color:${dehumColor(d.dehumidifier_recommendation||'no')}">${d.dehumidifier_recommendation==='yes'?_tr("on_short", "On"):d.dehumidifier_recommendation==='optional'?_tr("consider_short", "Consider"):'OK'}</div>
          <div class="stat-lbl">${_tr("dehumidifier", "Dehumidifier")}</div>
        </div>` : ""}
        <div class="stat-cell" style="border-bottom-color:${airQualityColor(d.air_quality||'good')}">
          <div class="stat-ico">${d.air_quality==="good"?ICONS.LEAF:d.air_quality==="moderate"?ICONS.WIND:d.air_quality==="poor"?ICONS.BLOCK:ICONS.SKULL}</div>
          <div class="stat-val" style="color:${airQualityColor(d.air_quality||'good')}">${airQualityLabel(d.air_quality||'good')}</div>
          <div class="stat-lbl">${_tr("air_quality", "Air quality")}</div>
        </div>
      </div>
    `;

    const html = `
      <style>
        :host { display:block; height:100%; ${baseCSS()} font-family:var(--paper-font-body1_-_font-family,sans-serif); }
        ha-card {
          width:100%; height:100%; min-height:0;
          max-height:100vh;
          display:flex; flex-direction:column; overflow:hidden;
          background:var(--bg); border-radius:18px;
          box-shadow:var(--ha-card-box-shadow,0 2px 8px rgba(0,0,0,.15));
        }
        .card {
          flex:1; min-height:0;
          display:flex; flex-direction:column; overflow:hidden;
          padding:14px 16px;
          color:var(--text);
        }
        .card-title {
          flex-shrink:0;
          font-size:11px; font-weight:700; text-transform:uppercase;
          letter-spacing:1px; color:var(--sub); margin-bottom:12px;
        }
        .divider { height:1px; background:var(--div); margin:14px 0; }
        .sec-lbl {
          font-size:11px; font-weight:600; text-transform:uppercase;
          letter-spacing:1px; color:var(--sub); margin-bottom:8px;
        }
        .mt10 { margin-top:14px; }
        .loading { color:var(--sub); font-size:12px; }

        .cols { flex:1; min-height:0; display:grid; grid-template-columns:1fr 3fr 1fr; gap:0 14px; align-items:stretch; overflow:hidden; }
        .col { min-width:0; min-height:0; overflow:auto; }
        .col-mid { border-left:1px solid var(--div); border-right:1px solid var(--div); padding:0 14px; display:flex; flex-direction:column; flex:1; min-height:0; }

        .score-block { display:flex; flex-direction:column; align-items:center; gap:12px; margin-bottom:8px; }
        .ring-wrap { position:relative; flex-shrink:0; width:100%; aspect-ratio:1/1; max-width:100%; }
        .ring-svg { width:100% !important; height:100% !important; }
        .ring-center {
          position:absolute; inset:0;
          display:flex; flex-direction:column; align-items:center; justify-content:center;
        }
        .ring-val  { font-weight:700; line-height:1; }
        .ring-unit { font-size:10px; color:var(--sub); }
        .score-badge {
          display:inline-flex; align-items:center; gap:4px;
          padding:5px 14px; border-radius:20px;
          font-size:12px; font-weight:700;
        }
        .bdot { width:5px; height:5px; border-radius:50%; animation:bdot 2s infinite; }
        @keyframes bdot { 0%,100%{opacity:1}50%{opacity:.4} }
        .score-meta {
          display:flex; flex-direction:column; align-items:center; gap:8px;
          padding:6px 0; margin-top:4px;
        }
        .score-subs {
          font-size:10px; color:var(--sub); line-height:1.5;
          letter-spacing:0.2px;
        }

        .avg-grid { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
        .avg-cell { background:var(--bg2); border-radius:8px; padding:10px 6px; text-align:center; border-bottom:3px solid transparent; }
        .avg-ico { font-size:18px; line-height:1.1; }
        .av { font-size:14px; font-weight:700; }
        .al { font-size:9px; color:var(--sub); margin-top:2px; text-transform:uppercase; }

        .stat-grid {
          display:grid; grid-template-columns:1fr 1fr; gap:10px;
        }
        .stat-cell {
          background:var(--bg2); border-radius:10px;
          padding:14px 8px; text-align:center;
          border-bottom:3px solid transparent;
        }
        .stat-ico { font-size:22px; line-height:1.1; }
        .stat-val { font-size:12px; font-weight:700; line-height:1.2; margin-top:4px; }
        .stat-lbl { font-size:9px; color:var(--sub); text-transform:uppercase; letter-spacing:.4px; margin-top:2px; }

        .rooms-list { display:flex; flex-direction:column; gap:7px; flex:1; min-height:0; }
        .room-row {
          display:flex; align-items:center; gap:8px;
          background:var(--bg2); border-radius:12px;
          padding:10px 10px; border-left:4px solid transparent;
          flex:1; min-height:0;
        }
        .rr-left { flex-shrink:0; min-width:120px; }
        .rr-name { font-size:13px; font-weight:700; margin-bottom:3px; }
        .rr-pill {
          font-size:9px; font-weight:700; padding:2px 7px; border-radius:20px;
          text-transform:uppercase; letter-spacing:.4px; display:inline-block;
        }
        .rr-mold { display:inline-block; margin-top:3px; }
        @keyframes blink { 0%,100%{opacity:1}50%{opacity:.55} }

        .rr-metrics { display:flex; gap:5px; flex:1; }
        .rrm { background:var(--bg); border-radius:8px; padding:6px 8px; text-align:center; flex:1; }
        .rrm-v { font-size:13px; font-weight:700; line-height:1.1; }
        .rrm-l { font-size:8px; color:var(--sub); margin-top:1px; text-transform:uppercase; }

        .rr-sev { flex-shrink:0; text-align:center; min-width:36px; }
        .rr-sev-val { font-size:13px; font-weight:700; line-height:1; }
        .rr-bar-bg { height:3px; background:var(--div); border-radius:2px; overflow:hidden; margin-top:4px; }
        .rr-bar    { height:100%; border-radius:2px; transition:width .6s; }

        .trends-col { display:flex; flex-direction:column; gap:5px; }
        .trend-row {
          display:flex; align-items:center; justify-content:space-between;
          background:var(--bg2); border-radius:10px; padding:8px 10px;
        }
        .trend-row-left  { display:flex; align-items:center; gap:6px; }
        .trend-row-right { display:flex; align-items:center; gap:5px; }
        .trend-ico       { font-size:14px; flex-shrink:0; }
        .trend-row-lbl   { font-size:10px; font-weight:600; color:var(--sub); text-transform:uppercase; letter-spacing:.5px; }
        .trend-row-arrow { font-size:18px; font-weight:900; line-height:1; }
        .trend-row-txt   { font-size:10px; font-weight:700; }

        .win-list { display:flex; flex-direction:column; gap:4px; }
        .win-chip {
          font-size:11px; background:var(--bg2);
          border-left:2px solid #0ea5e9;
          padding:5px 8px; border-radius:7px;
        }
        .no-win {
          font-size:11px; color:var(--sub);
          background:var(--bg2); border-radius:8px;
          padding:8px 10px; text-align:center;
        }
      </style>
      <ha-card>
        <div class="card">
          <div class="card-title">${esc(title)}</div>
          <div class="cols">
            <div class="col">${col1}</div>
            <div class="col col-mid">${col2}</div>
            <div class="col">${col3}</div>
          </div>
        </div>
      </ha-card>`;

    try {
      this.shadowRoot.innerHTML = html;
    } catch (e) {
      console.error("[indeklima-tablet-card] Render failed:", e);
      this.shadowRoot.innerHTML = `
        <style>${baseCSS()}</style>
        <div style="color:#ef4444;padding:16px;border-radius:12px;background:var(--bg2);">
          <strong>${_tr("render_error", "Render error:")}</strong> ${esc(e.message)}
        </div>`;
    }
  }

  getCardSize() { return 4; }
}



