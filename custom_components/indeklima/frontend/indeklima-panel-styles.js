// Indeklima panel styles. Imported by indeklima-panel.js as an ES module.
export const PANEL_CSS = `
      @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600;700&family=DM+Mono:wght@400;500&display=swap');

      :host {
        display: flex;
        flex-direction: column;
        --bg:        var(--primary-background-color,  #0f1923);
        --bg2:       var(--secondary-background-color, #1a2535);
        --bg3:       #243044;
        --text:      var(--primary-text-color,   #e2e8f0);
        --sub:       var(--secondary-text-color,  #94a3b8);
        --div:       var(--divider-color,         rgba(148,163,184,0.12));
        --green:     #10b981;
        --orange:    #f59e0b;
        --red:       #ef4444;
        --teal:      #0ea5e9;
        --teal-glow: rgba(14,165,233,0.15);
        --card-radius: 18px;
        font-family: 'DM Sans', var(--paper-font-body1_-_font-family, sans-serif);
        background: var(--bg);
        height: 100%;
        overflow: hidden;
        color: var(--text);
      }

      * { box-sizing: border-box; margin: 0; padding: 0; }

      /* - Header: logo + title + refresh - */
      .header {
        display: flex;
        align-items: center;
        gap: 16px;
        margin-bottom: 12px;
      }
      /* - Top bar: header row - never scrolls - */
      .panel-topbar {
        flex-shrink: 0;
        padding: 16px 28px 12px;
        background: var(--bg);
        border-bottom: 1px solid var(--div);
      }

      /* - Scrollable content - takes all remaining height - */
      /* min-height:0 is CRITICAL: without it flex children won't shrink */
      .panel-scroll {
        flex: 1;
        min-height: 0;
        overflow-y: auto;
        overflow-x: hidden;
        padding: 20px 28px 48px;
      }
      .panel-scroll::-webkit-scrollbar { width: 5px; }
      .panel-scroll::-webkit-scrollbar-track { background: transparent; }
      .panel-scroll::-webkit-scrollbar-thumb { background: var(--bg3); border-radius: 3px; }

      /* Skeleton/error fallback */
      .panel-wrap {
        flex: 1;
        min-height: 0;
        overflow-y: auto;
        padding: 24px 28px 48px;
      }


      /* Scrollable content - takes all remaining height */
      .header-icon {
        width: 52px; height: 52px;
        border-radius: 16px;
        background: linear-gradient(135deg, #0ea5e9 0%, #10b981 100%);
        display: flex; align-items: center; justify-content: center;
        font-size: 26px;
        box-shadow: 0 0 24px rgba(14,165,233,0.35);
        flex-shrink: 0;
        overflow: hidden;
      }
      .header-icon img {
        width: 100%; height: 100%;
        object-fit: cover;
        border-radius: 16px;
      }
      .header-text h1 {
        font-size: 22px; font-weight: 700; letter-spacing: -0.3px;
        background: linear-gradient(90deg, #e2e8f0, #94a3b8);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
      }
      .header-text .version {
        font-size: 11px; color: var(--sub); letter-spacing: 0.5px;
        font-family: 'DM Mono', monospace; margin-top: 2px;
      }
      .header-refresh {
        margin-left: auto;
        background: var(--bg2);
        border: 1px solid var(--div);
        color: var(--sub);
        padding: 8px 14px;
        border-radius: 10px;
        cursor: pointer;
        font-size: 13px;
        font-family: 'DM Sans', sans-serif;
        transition: all .2s;
      }
      .header-refresh:hover { color: var(--teal); border-color: var(--teal); }
      :host(:fullscreen),
      :host(:-webkit-full-screen) {
        background: var(--bg);
        display: block;
        width: 100vw;
        height: 100vh;
        overflow: auto;
      }

      /* - Tabs: full-width tab bar below the header row - */
      .tabs {
        display: flex;
        gap: 2px;
      }
      .tab {
        flex: 1;
        padding: 9px 12px;
        border-radius: 10px;
        border: 1px solid transparent;
        background: transparent;
        color: var(--sub);
        cursor: pointer;
        font-size: 13px;
        font-weight: 500;
        font-family: 'DM Sans', sans-serif;
        transition: all .2s;
        text-align: center;
        white-space: nowrap;
      }
      .tab.active {
        background: var(--bg2);
        border-color: var(--div);
        color: var(--text);
        box-shadow: 0 2px 8px rgba(0,0,0,0.2);
      }
      .tab:hover:not(.active) { color: var(--text); background: rgba(255,255,255,0.04); }

      /* - Score ring - */
      .score-section {
        display: flex;
        align-items: center;
        gap: 24px;
        background: var(--bg2);
        border: 1px solid var(--div);
        border-radius: var(--card-radius);
        padding: 24px;
        margin-bottom: 20px;
        position: relative;
        overflow: hidden;
      }
      .score-section::before {
        content: '';
        position: absolute; inset: 0;
        background: radial-gradient(ellipse at top left, rgba(14,165,233,0.08) 0%, transparent 60%);
        pointer-events: none;
      }
      .score-ring-wrap { position: relative; flex-shrink: 0; }
      .score-ring-svg { width: 120px; height: 120px; transform: rotate(-90deg); }
      .score-ring-bg  { fill: none; stroke: var(--div); stroke-width: 10; }
      .score-ring-fill {
        fill: none; stroke-width: 10;
        stroke-linecap: round;
        transition: stroke-dashoffset .8s cubic-bezier(.4,0,.2,1), stroke .4s;
      }
      .score-ring-center {
        position: absolute; inset: 0;
        display: flex; flex-direction: column;
        align-items: center; justify-content: center;
      }
      .score-value  { font-size: 28px; font-weight: 700; line-height: 1; }
      .score-unit   { font-size: 11px; color: var(--sub); margin-top: 2px; }
      .score-info { flex: 1; }
      .score-status-badge {
        display: inline-flex; align-items: center; gap: 6px;
        padding: 5px 12px;
        border-radius: 20px;
        font-size: 12px; font-weight: 600;
        margin-bottom: 10px;
      }
      .score-status-badge .dot {
        width: 7px; height: 7px; border-radius: 50%;
        animation: pulse-dot 2s infinite;
      }
      @keyframes pulse-dot {
        0%,100% { opacity: 1; transform: scale(1); }
        50%      { opacity: 0.5; transform: scale(1.4); }
      }
      .score-title { font-size: 20px; font-weight: 700; margin-bottom: 4px; }
      .score-sub   { font-size: 13px; color: var(--sub); }

      .score-meta-row {
        display: flex; gap: 12px; margin-top: 14px; flex-wrap: wrap;
      }
      .score-meta-chip {
        display: flex; align-items: center; gap: 6px;
        background: var(--bg3);
        border-radius: 8px;
        padding: 6px 10px;
        font-size: 12px;
      }
      .score-meta-chip span { color: var(--sub); }
      .score-meta-chip strong { font-weight: 600; }

      /* - Quick stats row - */
      .quick-stats {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 10px;
        margin-bottom: 20px;
      }
      @media (max-width: 600px) {
        .quick-stats { grid-template-columns: repeat(2, 1fr); }
      }
      .qs-card {
        background: var(--bg2);
        border: 1px solid var(--div);
        border-radius: 14px;
        padding: 14px 12px;
        text-align: center;
        position: relative;
        overflow: hidden;
        transition: transform .15s;
      }
      .qs-card:hover { transform: translateY(-2px); }
      .qs-card::after {
        content: '';
        position: absolute; bottom: 0; left: 0; right: 0;
        height: 2px;
        border-radius: 0 0 14px 14px;
      }
      .qs-icon { font-size: 20px; margin-bottom: 6px; }
      .qs-value {
        font-size: 18px; font-weight: 700;
        font-family: 'DM Mono', monospace;
        line-height: 1;
      }
      .qs-label { font-size: 10px; color: var(--sub); margin-top: 4px; text-transform: uppercase; letter-spacing: 0.5px; }
      .qs-trend { font-size: 13px; font-weight: 700; margin-left: 3px; }

      /* - Section header (legacy, kept for compatibility) - */
      .section-header {
        font-size: 11px; font-weight: 600;
        text-transform: uppercase; letter-spacing: 1.2px;
        color: var(--sub);
        margin-bottom: 10px; margin-top: 4px;
      }

      /* - Section boxes: clear boxes with distinct borders - */
      .section-box {
        background: var(--bg2);
        border: 1px solid rgba(148,163,184,0.18);
        border-radius: 14px;
        overflow: hidden;
        margin-bottom: 12px;
      }
      .section-box-header {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 10px 16px;
        border-bottom: 1px solid rgba(148,163,184,0.12);
        background: rgba(0,0,0,0.18);
      }
      .section-box-title {
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 1px;
        color: var(--sub);
        flex: 1;
      }
      .section-box-badge {
        font-size: 9px;
        font-weight: 700;
        padding: 2px 6px;
        border-radius: 4px;
        letter-spacing: 0.5px;
        text-transform: uppercase;
      }
      .section-box-body {
        padding: 14px 16px;
      }
      .section-box-body-flush {
        padding: 0;
      }

      /* - Room cards - */
      .rooms-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
        gap: 12px;
      }
      .room-card {
        background: var(--bg2);
        border-radius: var(--card-radius);
        padding: 16px;
        cursor: pointer;
        transition: transform .15s, box-shadow .15s;
        position: relative;
        overflow: hidden;
        border-left: 4px solid transparent;
      }
      .room-card:hover {
        transform: translateY(-3px);
        box-shadow: 0 8px 24px rgba(0,0,0,0.25);
      }
      .room-card.selected {
        box-shadow: 0 0 0 2px var(--teal);
      }

      .room-card-header {
        display: flex; align-items: center;
        justify-content: space-between;
        margin-bottom: 12px;
      }
      .room-name {
        font-size: 15px; font-weight: 600;
      }
      .room-status-pill {
        font-size: 10px; font-weight: 700;
        padding: 3px 9px; border-radius: 20px;
        text-transform: uppercase; letter-spacing: 0.5px;
      }

      .room-metrics {
        display: grid; grid-template-columns: repeat(3, 1fr);
        gap: 8px;
      }
      .room-metric {
        background: var(--bg3);
        border-radius: 10px;
        padding: 8px 6px;
        text-align: center;
      }
      .room-metric-icon { font-size: 14px; margin-bottom: 2px; }
      .room-metric-val  {
        font-size: 14px; font-weight: 700;
        font-family: 'DM Mono', monospace;
        line-height: 1.1;
      }
      .room-metric-lbl  { font-size: 9px; color: var(--sub); margin-top: 2px; text-transform: uppercase; }

      .room-severity-bar {
        margin-top: 10px;
        height: 4px; background: var(--bg3);
        border-radius: 2px; overflow: hidden;
      }
      .room-severity-fill {
        height: 100%; border-radius: 2px;
        transition: width .6s cubic-bezier(.4,0,.2,1);
      }
      .room-windows {
        display: flex; gap: 6px; margin-top: 8px;
        flex-wrap: wrap;
      }
      .room-window-chip {
        font-size: 10px;
        background: var(--bg3);
        padding: 3px 7px; border-radius: 6px;
        color: var(--sub);
      }
      .room-window-chip.open { color: var(--teal); }

      /* - Pulse animation for warning/critical rooms - */
      .room-card.status-critical .room-status-pill,
      .room-card.status-warning .room-status-pill {
        animation: badge-pulse 2.5s infinite;
      }
      .room-card.status-critical .room-status-pill { animation-duration: 1.5s; }
      @keyframes badge-pulse {
        0%,100% { opacity: 1; }
        50%      { opacity: 0.6; }
      }

      /* - LED alarm mirroring: soft fade instead of a hard on/off blink - */
      /* (the physical LED itself blinks; this is a calmer UI echo of that state) */
      .led-alarm-icon {
        animation: led-alarm-fade 2.4s ease-in-out infinite;
      }
      @keyframes led-alarm-fade {
        0%,100% { opacity: 1; }
        50%      { opacity: 0.45; }
      }
      .led-alarm-banner {
        animation: led-alarm-glow 2.4s ease-in-out infinite;
      }
      @keyframes led-alarm-glow {
        0%,100% { box-shadow: 0 0 0 rgba(239,68,68,0); }
        50%      { box-shadow: 0 0 14px rgba(239,68,68,0.35); }
      }

      /* - "Critical since" indicator: subtle persistent glow, not an alert flash - */
      .kritisk-siden-badge {
        animation: kritisk-siden-pulse 3s ease-in-out infinite;
      }
      @keyframes kritisk-siden-pulse {
        0%,100% { box-shadow: 0 0 0 rgba(239,68,68,0); }
        50%      { box-shadow: 0 0 8px rgba(239,68,68,0.25); }
      }

      /* - Ventilation card - */
      .vent-card {
        background: var(--bg2);
        border: 1px solid var(--div);
        border-radius: var(--card-radius);
        padding: 20px;
        margin-bottom: 16px;
        position: relative;
        overflow: hidden;
      }
      .vent-card-header {
        display: flex; align-items: center; gap: 12px;
        margin-bottom: 14px;
      }
      .vent-icon-big {
        width: 48px; height: 48px;
        border-radius: 14px;
        display: flex; align-items: center; justify-content: center;
        font-size: 24px;
        flex-shrink: 0;
      }
      .vent-title { font-size: 18px; font-weight: 700; }
      .vent-sub   { font-size: 13px; color: var(--sub); margin-top: 2px; }

      .vent-reasons {
        display: flex; flex-wrap: wrap; gap: 8px;
        margin-bottom: 14px;
      }
      .vent-reason-chip {
        background: var(--bg3);
        border-radius: 8px;
        padding: 5px 10px;
        font-size: 12px;
      }

      .vent-outdoor {
        display: flex; gap: 10px; flex-wrap: wrap;
      }
      .vent-outdoor-stat {
        background: var(--bg3); border-radius: 10px;
        padding: 10px 14px; text-align: center; flex: 1; min-width: 80px;
      }
      .vent-outdoor-stat .val { font-size: 18px; font-weight: 700; font-family: 'DM Mono', monospace; }
      .vent-outdoor-stat .lbl { font-size: 10px; color: var(--sub); margin-top: 3px; text-transform: uppercase; }

      /* - Circulation card - */
      .circ-card {
        background: var(--bg2);
        border: 1px solid var(--div);
        border-radius: var(--card-radius);
        padding: 20px;
        margin-bottom: 16px;
        display: flex; align-items: center; gap: 16px;
      }
      .circ-icon-wrap {
        width: 56px; height: 56px; border-radius: 50%;
        display: flex; align-items: center; justify-content: center;
        font-size: 28px; flex-shrink: 0;
      }
      .circ-icon-wrap.good     { background: rgba(16,185,129,0.15); }
      .circ-icon-wrap.moderate { background: rgba(245,158,11,0.15); }
      .circ-icon-wrap.poor     { background: rgba(239,68,68,0.15); }
      .circ-info { flex: 1; }
      .circ-label  { font-size: 16px; font-weight: 700; }
      .circ-detail { font-size: 13px; color: var(--sub); margin-top: 4px; }
      .circ-doors-row {
        display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px;
      }
      .circ-door-chip {
        background: var(--bg3);
        border-radius: 6px; padding: 3px 8px;
        font-size: 11px; color: var(--teal);
      }

      /* - Trends section - */
      .trends-row {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 10px;
        margin-bottom: 20px;
      }
      @media (max-width: 500px) {
        .trends-row { grid-template-columns: 1fr; }
      }
      .trend-card {
        background: var(--bg2); border: 1px solid var(--div); border-radius: 14px;
        padding: 14px; text-align: center;
      }
      .trend-icon { font-size: 26px; margin-bottom: 6px; }
      .trend-val  { font-size: 15px; font-weight: 700; }
      .trend-lbl  { font-size: 10px; color: var(--sub); margin-top: 4px; text-transform: uppercase; letter-spacing: 0.5px; }

      /* - Windows section - */
      .windows-list {
        display: flex; flex-wrap: wrap; gap: 8px;
        margin-bottom: 20px;
      }
      .window-chip {
        display: flex; align-items: center; gap: 6px;
        background: var(--bg2); border-radius: 10px;
        padding: 8px 12px; font-size: 13px;
        border-left: 3px solid var(--teal);
      }
      .window-chip-icon { font-size: 16px; }
      .no-windows {
        background: var(--bg2); border: 1px solid var(--div); border-radius: 14px;
        padding: 16px; text-align: center;
        color: var(--sub); font-size: 13px;
      }

      /* - Room detail panel - */
      .room-detail {
        background: var(--bg2); border: 1px solid var(--div); border-radius: var(--card-radius);
        margin-top: 16px; overflow: hidden;
      }
      .room-detail-header {
        padding: 18px 20px;
        border-bottom: 1px solid var(--div);
        display: flex; align-items: center; justify-content: space-between;
      }
      .room-detail-name { font-size: 18px; font-weight: 700; }
      .room-detail-close {
        background: var(--bg3); border: none; color: var(--sub);
        width: 30px; height: 30px; border-radius: 8px;
        cursor: pointer; font-size: 16px; display: flex;
        align-items: center; justify-content: center;
        font-family: monospace;
      }
      .room-detail-close:hover { color: var(--text); }
      .room-detail-body { padding: 18px 20px; }
      .room-detail-metrics {
        display: grid; grid-template-columns: repeat(2, 1fr);
        gap: 10px; margin-bottom: 14px;
      }
      .rdm-card {
        background: var(--bg3); border-radius: 12px; padding: 14px;
      }
      .rdm-icon { font-size: 20px; margin-bottom: 6px; }
      .rdm-val  { font-size: 22px; font-weight: 700; font-family: 'DM Mono', monospace; line-height: 1; }
      .rdm-lbl  { font-size: 11px; color: var(--sub); margin-top: 4px; }
      .rdm-sensors { font-size: 10px; color: var(--sub); margin-top: 2px; }

      /* - Overview status grid - */
      .ov-status-grid {
        display:flex; align-items:stretch; margin-top:14px;
        background:var(--bg3); border-radius:14px; overflow:hidden;
      }
      .ov-cell {
        flex:1; display:flex; flex-direction:column; align-items:center;
        justify-content:center; padding:12px 6px; gap:3px;
        border-bottom:3px solid transparent; transition:background .15s;
      }
      .ov-cell[style*="cursor:pointer"]:hover { background:rgba(255,255,255,0.04); }
      .ov-div  { width:1px; background:var(--div); margin:8px 0; flex-shrink:0; }
      .ov-icon { font-size:22px; line-height:1; }
      .ov-val  { font-size:13px; font-weight:700; text-align:center; line-height:1.2; }
      .ov-lbl  { font-size:9px; color:var(--sub); text-transform:uppercase; letter-spacing:.6px; text-align:center; }
      .ov-expand-ico { font-size:8px; vertical-align:middle; opacity:.6; }
      .ov-vent-detail {
        margin-top:10px; padding:10px 12px;
        background:var(--bg3); border-radius:10px;
        border-left:3px solid var(--teal);
        animation:fadeIn .2s ease;
      }
      @keyframes fadeIn { from { opacity:0; transform:translateY(-4px); } to { opacity:1; transform:none; } }

      /* - All-stable row - */
      .all-stable-row {
        display:flex; align-items:center; gap:10px; padding:12px 14px;
        border-radius:12px; background:rgba(16,185,129,0.08);
        border:1px solid rgba(16,185,129,0.2);
        font-size:13px; color:var(--green); font-weight:500;
      }
      .all-stable-dot {
        width:8px; height:8px; border-radius:50%; background:var(--green);
        animation:pulse-dot 2.5s infinite; flex-shrink:0;
      }

      /* - Filter bar - */
      .filter-bar { display:flex; gap:6px; margin-bottom:12px; }
      .filter-btn {
        flex:1; padding:7px 12px; border-radius:10px; border:1px solid var(--div);
        background:var(--bg3); color:var(--sub); cursor:pointer;
        font-size:12px; font-weight:500; font-family:'DM Sans',sans-serif;
        transition:all .15s; text-align:center;
      }
      .filter-btn.active { background:var(--bg2); color:var(--text); border-color:var(--teal); }
      .filter-btn:hover:not(.active) { color:var(--text); }

      /* - Room status center - */
      .room-status-center {
        display:flex; align-items:stretch; margin-top:8px;
        background:var(--bg3); border-radius:10px; overflow:hidden;
      }
      .rsc-cell {
        flex:1; display:flex; flex-direction:column; align-items:center;
        justify-content:center; padding:7px 4px; gap:2px;
        border-bottom:3px solid transparent;
      }
      .rsc-div { width:1px; background:var(--div); margin:6px 0; flex-shrink:0; }
      .rsc-ico { font-size:15px; line-height:1; }
      .rsc-val { font-size:10px; font-weight:700; text-align:center; line-height:1.2; }
      .rsc-lbl { font-size:7px; color:var(--sub); text-transform:uppercase; letter-spacing:.5px; }

      /* - Mold status grid - */
      .mold-status-grid {
        display:flex; align-items:stretch;
        background:var(--bg3); border-radius:12px; overflow:hidden;
      }
      .msg-cell {
        flex:1; display:flex; flex-direction:column; align-items:center;
        justify-content:center; padding:12px 6px; gap:3px;
        border-bottom:3px solid transparent;
      }
      .msg-div { width:1px; background:var(--div); margin:8px 0; flex-shrink:0; }
      .msg-icon { font-size:22px; line-height:1; }
      .msg-val  { font-size:13px; font-weight:700; text-align:center; }
      .msg-lbl  { font-size:9px; color:var(--sub); text-transform:uppercase; letter-spacing:.6px; }

      /* - Loading / error - */
      .loading-wrap {
        display: flex; flex-direction: column;
        align-items: center; justify-content: center;
        min-height: 300px; gap: 16px;
      }
      .loading-icon { font-size: 48px; animation: float 3s ease-in-out infinite; }
      @keyframes float {
        0%,100% { transform: translateY(0); }
        50%      { transform: translateY(-10px); }
      }
      .loading-text { color: var(--sub); font-size: 14px; }

      /* - Skeleton loader - */
      .skel {
        background: linear-gradient(90deg,
          var(--bg2) 25%, var(--bg3) 50%, var(--bg2) 75%);
        background-size: 200% 100%;
        animation: skel-shimmer 1.4s infinite;
        border-radius: 8px;
      }
      @keyframes skel-shimmer {
        0%   { background-position: 200% 0; }
        100% { background-position: -200% 0; }
      }
      .skel-h1   { height: 120px; margin-bottom: 20px; }
      .skel-row  { height: 80px; margin-bottom: 12px; }
      .skel-row2 { height: 60px; margin-bottom: 12px; }
      .skel-grid { display: grid; grid-template-columns: repeat(4,1fr); gap:10px; margin-bottom:20px; }
      .skel-grid-item { height: 80px; }
      .skel-stale { opacity: 0.6; pointer-events: none; }

      .error-box {
        background: rgba(239,68,68,0.1);
        border: 1px solid rgba(239,68,68,0.3);
        border-radius: 14px;
        padding: 16px; text-align: center;
        color: #fca5a5; font-size: 13px;
      }
`;
