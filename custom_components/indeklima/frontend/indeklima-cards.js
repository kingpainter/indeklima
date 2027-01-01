// Indeklima Lovelace cards: loader. Version 4.1.0.
// Registers the four cards as small elements. The card code is loaded from
// cards/*.js the first time a card is shown, so a dashboard only downloads the
// cards it uses. The version comes from this file's own URL (?v=...), so the
// card files are cache-busted together with it.

const VERSION = new URL(import.meta.url).searchParams.get("v") || "";
const CARDS_BASE = `/api/indeklima-frontend/${VERSION}/cards/`;

const CARD_MODULES = {
  "indeklima-room-card": {
    file: "room.js", exportName: "IndeklimaRoomCard", size: 3, needsRoom: true,
    stub: { room: "Stue" },
  },
  "indeklima-hub-card": {
    file: "hub.js", exportName: "IndeklimaHubCard", size: 7, needsRoom: false,
    stub: { title: "Indeklima Overblik" },
  },
  "indeklima-tablet-card": {
    file: "tablet.js", exportName: "IndeklimaTabletCard", size: 4, needsRoom: false,
    stub: { title: "Indeklima Overblik" },
  },
  "indeklima-room-detail-card": {
    file: "detail.js", exportName: "IndeklimaRoomDetailCard", size: 8, needsRoom: true,
    stub: { room: "Stue" },
  },
};

function makeLazyCard(tag, spec) {
  return class extends HTMLElement {
    static getStubConfig() {
      return { ...spec.stub };
    }

    constructor() {
      super();
      this._config = null;
      this._hass = null;
      this._impl = null;
      this._loading = null;
    }

    setConfig(config) {
      if (spec.needsRoom && !config?.room) {
        throw new Error(`${tag}: 'room' is required`);
      }
      this._config = config;
      if (this._impl) this._impl.setConfig(config);
    }

    set hass(hass) {
      this._hass = hass;
      if (this._impl) this._impl.hass = hass;
    }

    connectedCallback() {
      this._ensureImpl();
    }

    getCardSize() {
      return this._impl ? this._impl.getCardSize() : spec.size;
    }

    _ensureImpl() {
      if (this._impl || this._loading) return;
      this._loading = import(`${CARDS_BASE}${spec.file}`)
        .then((mod) => {
          const implTag = `${tag}-impl`;
          if (!customElements.get(implTag)) {
            customElements.define(implTag, mod[spec.exportName]);
          }
          const impl = document.createElement(implTag);
          if (this._config) impl.setConfig(this._config);
          if (this._hass) impl.hass = this._hass;
          this._impl = impl;
          this.appendChild(impl);
        })
        .catch((err) => {
          console.error(`[${tag}] could not load ${spec.file}`, err);
          this._loading = null;
        });
    }
  };
}

for (const [tag, spec] of Object.entries(CARD_MODULES)) {
  if (!customElements.get(tag)) {
    customElements.define(tag, makeLazyCard(tag, spec));
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// Card Registration
// ─────────────────────────────────────────────────────────────────────────────

window.customCards = window.customCards || [];

if (!window.customCards.find(c => c.type === "indeklima-room-card")) {
  window.customCards.push({
    type:        "indeklima-room-card",
    name:        "Indeklima - Room",
    description: "Live indeklimavisning for et rum - temperatur, fugt, CO2 og alvorlighed",
    preview:     true,
    documentationURL: "https://github.com/kingpainter/indeklima",
  });
}

if (!window.customCards.find(c => c.type === "indeklima-hub-card")) {
  window.customCards.push({
    type:        "indeklima-hub-card",
    name:        "Indeklima - Home overview (mobile)",
    description: "Komplet hus-overblik optimeret til mobil og portrait",
    preview:     true,
    documentationURL: "https://github.com/kingpainter/indeklima",
  });
}

if (!window.customCards.find(c => c.type === "indeklima-tablet-card")) {
  window.customCards.push({
    type:        "indeklima-tablet-card",
    name:        "Indeklima - Home overview (tablet/landscape)",
    description: "3-kolonne landscape-layout til tablet og desktop",
    preview:     true,
    documentationURL: "https://github.com/kingpainter/indeklima",
  });
}

if (!window.customCards.find(c => c.type === "indeklima-room-detail-card")) {
  window.customCards.push({
    type:        "indeklima-room-detail-card",
    name:        "Indeklima - Room details",
    description: "Detail card for one room: score, measurements, trends, ventilation, mould risk and windows",
    preview:     true,
    documentationURL: "https://github.com/kingpainter/indeklima",
  });
}
