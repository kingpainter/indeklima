// Indeklima – Central icon definitions (frontend)
//
// Single source of truth for every icon used by the Indeklima panel and Lovelace cards.
// Change an icon here and it changes everywhere.
//
// Icons are Material Design Icons (MDI) rendered with <ha-icon>, the same icon set Home
// Assistant uses. Each value is HTML, so it can be placed directly in a template.
// Plain text symbols (trend arrows, triangles, close sign) are kept as text.
//
// Several names intentionally share an icon (e.g. WIND for PM2.5, circulation and air
// quality) so each concept can be restyled on its own later.
//
// Loaded as an ES module by both files via: import { ICONS } from "/api/indeklima-icons";

const mdi = (name, color = "") =>
  `<ha-icon icon="${name}" style="--mdc-icon-size:1em;vertical-align:-0.15em;${color ? "color:" + color : ""}"></ha-icon>`;

export const ICONS = {
  // Sensors & metrics
  THERMO: mdi("mdi:thermometer"),
  WATER: mdi("mdi:water-percent"),
  FOG: mdi("mdi:molecule-co2"),
  BUBBLES: mdi("mdi:bubble"),
  COMPASS: mdi("mdi:gauge"),
  CHART: mdi("mdi:chart-bar"),
  WIND: mdi("mdi:weather-windy"),
  TORNADO: mdi("mdi:weather-tornado"),
  SUN_CLOUD: mdi("mdi:weather-partly-cloudy"),
  MOLD: mdi("mdi:mushroom-outline"),
  VOC: mdi("mdi:flask-outline"),
  FORMALDEHYDE: mdi("mdi:flask"),

  // Ventilation & air quality
  VENT_YES: mdi("mdi:air-filter"),
  THINK: mdi("mdi:help-circle-outline"),
  CLOCK: mdi("mdi:clock-outline"),
  LEAF: mdi("mdi:leaf"),
  BLOCK: mdi("mdi:cancel"),
  SKULL: mdi("mdi:skull-outline"),

  // Windows, doors, dehumidifier
  WINDOW: mdi("mdi:window-open-variant"),
  DOOR: mdi("mdi:door-open"),
  BLUE: mdi("mdi:circle", "#3b82f6"),

  // Status & feedback
  CHECK: mdi("mdi:check-circle"),
  WARN: mdi("mdi:alert"),
  WARN_PLAIN: "\u26A0",
  RED: mdi("mdi:circle", "#ef4444"),
  HOURGLASS: mdi("mdi:timer-sand"),
  REFRESH: mdi("mdi:refresh"),
  HOME: mdi("mdi:home"),
  CLOSE: "\u2715",
  TRIANGLE_UP: "\u25B2",
  TRIANGLE_DOWN: "\u25BC",

  // Trend arrows (text)
  TREND_UP: "\u2197",
  TREND_DOWN: "\u2198",
  TREND_FLAT: "\u2192",
};
