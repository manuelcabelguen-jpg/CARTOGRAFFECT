#!/usr/bin/env node
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * Vérification automatisée Node.js (Micro-passe UI1) :
 *   1. Exécute le JS réel de `exports/cartograffect_bassins_86_viewer.html` dans un shim DOM.
 *   2. Vérifie 0 collision de boîte englobante (AABB) sur `#grid-svg` dans les modes
 *      bassin actif (`#21 Panique`, `#48 Affection`, `#22 Effroi`, `#18 Euphorie`,
 *      `#12 Émoi`, `#55 Puissance`, `#56 Impuissance`, 2D/3D, zoom 1.0x et 2.0x).
 *   3. Vérifie la présence du wording manuscrit v1.1.0, la licence `CC BY-NC-SA 4.0`
 *      et l'absence totale dans le texte rendu de `(Option 1A)`, `(A5)`, `RAPATRIE_Z67`,
 *      `Z6–Z7`, `Z6-Z7`, `CC-BY-4.0` et `Accommodation`.
 */

import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";

const htmlPath = path.resolve(
  process.argv[2] || "exports/cartograffect_bassins_86_viewer.html"
);
const html = fs.readFileSync(htmlPath, "utf8");

function decodeEntities(str) {
  return String(str || "")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&nbsp;/g, " ");
}

function stripTags(str) {
  return decodeEntities(String(str || "").replace(/<[^>]+>/g, " "))
    .replace(/\s+/g, " ")
    .trim();
}

function extractStaticVisibleText(fullHtml) {
  const withoutScriptsStyles = fullHtml
    .replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, " ")
    .replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, " ")
    .replace(/<head\b[^>]*>[\s\S]*?<\/head>/gi, " ");
  return stripTags(withoutScriptsStyles);
}

function parseButtonSpecs(fullHtml) {
  const specs = {
    proj: [],
    view: [],
    z: [],
    stmap: [],
    drawerTab: [],
    chip: [],
  };
  const addMatches = (re, arr, attrName) => {
    let m;
    while ((m = re.exec(fullHtml)) !== null) {
      arr.push({ [attrName]: m[1], text: stripTags(m[2]) });
    }
  };
  addMatches(/<button[^>]*data-proj="([^"]+)"[^>]*>([\s\S]*?)<\/button>/g, specs.proj, "proj");
  addMatches(/<button[^>]*data-view="([^"]+)"[^>]*>([\s\S]*?)<\/button>/g, specs.view, "view");
  addMatches(/<button[^>]*data-z="([^"]+)"[^>]*>([\s\S]*?)<\/button>/g, specs.z, "z");
  addMatches(/<button[^>]*data-stmap="([^"]+)"[^>]*>([\s\S]*?)<\/button>/g, specs.stmap, "stmap");
  addMatches(/<button[^>]*data-tab="([^"]+)"[^>]*>([\s\S]*?)<\/button>/g, specs.drawerTab, "tab");
  addMatches(/<button[^>]*data-q="([^"]+)"[^>]*>([\s\S]*?)<\/button>/g, specs.chip, "q");
  return specs;
}

function createClassList(initial = []) {
  const set = new Set(initial);
  return {
    add: (...cls) => cls.forEach((c) => set.add(c)),
    remove: (...cls) => cls.forEach((c) => set.delete(c)),
    toggle: (c, force) => {
      if (force === undefined) {
        if (set.has(c)) set.delete(c);
        else set.add(c);
      } else if (force) {
        set.add(c);
      } else {
        set.delete(c);
      }
    },
    contains: (c) => set.has(c),
  };
}

function makeEl(id, extra = {}) {
  return {
    id,
    value: extra.value ?? "",
    checked: extra.checked ?? false,
    innerHTML: "",
    textContent: extra.textContent ?? "",
    style: {},
    dataset: extra.dataset ?? {},
    classList: createClassList(extra.classes || []),
    listeners: {},
    addEventListener(evt, fn) {
      this.listeners[evt] = this.listeners[evt] || [];
      this.listeners[evt].push(fn);
    },
    setPointerCapture() {},
    setAttribute() {},
    scrollIntoView() {},
    setSelectionRange() {},
    focus() {},
    offsetWidth: extra.offsetWidth ?? 0,
    offsetHeight: extra.offsetHeight ?? 0,
    closest() {
      return null;
    },
    getBoundingClientRect() {
      return { left: 0, top: 0, width: 900, height: 700 };
    },
    querySelectorAll(sel) {
      if (id === "grid-svg" && sel === ".map-point") {
        const pts = [];
        const re = /class="map-point"[^>]*data-key="([^"]+)"/g;
        let m;
        while ((m = re.exec(this.innerHTML)) !== null) {
          pts.push(makeEl("", { dataset: { key: decodeEntities(m[1]) } }));
        }
        return pts;
      }
      if (id === "drawer-body") {
        if (sel === "[data-st]") {
          return ["ALL", "ANCRE_86", "COMPLEMENT_Z05", "RAPATRIE_Z67"].map((st) =>
            makeEl("", { dataset: { st } })
          );
        }
        if (sel === ".member-card") {
          const cards = [];
          const re = /class="member-card[^"]*"[^>]*data-term-norm="([^"]+)"/g;
          let m;
          while ((m = re.exec(this.innerHTML)) !== null) {
            cards.push(makeEl("", { dataset: { termNorm: decodeEntities(m[1]) } }));
          }
          return cards;
        }
        if (sel === ".lex-link") return [];
        if (sel === "[data-jump-anc]") return [];
      }
      if (id === "search-results" && sel === ".search-item[data-aid]") {
        const items = [];
        const re = /data-tn="([^"]+)"[^>]*data-aid="([^"]+)"/g;
        let m;
        while ((m = re.exec(this.innerHTML)) !== null) {
          items.push(makeEl("", { dataset: { tn: decodeEntities(m[1]), aid: m[2] } }));
        }
        return items;
      }
      return [];
    },
    querySelector() {
      return null;
    },
  };
}

const scriptMatches = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)];
assert(scriptMatches.length >= 1, "Balise <script> introuvable dans le HTML");
const viewerScript = scriptMatches[scriptMatches.length - 1][1];

function parseMapModOptions(fullHtml) {
  const m = /<select[^>]*id="map-mod-filter"[^>]*>([\s\S]*?)<\/select>/.exec(fullHtml);
  if (!m) return [];
  const opts = [];
  const re = /<option[^>]*value="([^"]+)"[^>]*>([\s\S]*?)<\/option>/g;
  let om;
  while ((om = re.exec(m[1])) !== null) {
    opts.push({ value: om[1], textContent: stripTags(om[2]) });
  }
  return opts;
}

const btnSpecs = parseButtonSpecs(html);
const mapModOptions = parseMapModOptions(html);
const elements = {
  "search-input": makeEl("search-input", { value: "" }),
  "search-results": makeEl("search-results"),
  "theme-toggle": makeEl("theme-toggle", { textContent: "Mode clair" }),
  "chk-barycenter": makeEl("chk-barycenter", { checked: false }),
  "map-mod-filter": {
    ...makeEl("map-mod-filter", { value: "ALL" }),
    options: mapModOptions,
    querySelectorAll(sel) {
      return sel === "option" ? mapModOptions : [];
    },
  },
  "chk-basin-labels": makeEl("chk-basin-labels", { checked: true }),
  "chk-a5-mirrors": makeEl("chk-a5-mirrors", { checked: false }),
  "cam-zoom-in": makeEl("cam-zoom-in"),
  "cam-zoom-out": makeEl("cam-zoom-out"),
  "cam-reset": makeEl("cam-reset"),
  "cam-top": makeEl("cam-top"),
  "cam-side": makeEl("cam-side"),
  "z-spacing-wrap": makeEl("z-spacing-wrap"),
  "z-spacing-slider": makeEl("z-spacing-slider", { value: "1.7" }),
  "grid-svg": makeEl("grid-svg"),
  "svg-stage": makeEl("svg-stage"),
  "svg-tooltip": makeEl("svg-tooltip", { offsetWidth: 295, offsetHeight: 160 }),
  "placement-notice": makeEl("placement-notice"),
  "drawer-body": makeEl("drawer-body"),
  "svg-hover-label": makeEl("svg-hover-label"),
  "set4-filter": makeEl("set4-filter"),
  "set4-list": makeEl("set4-list"),
  "jump-antag-btn": makeEl("jump-antag-btn"),
  "toggle-compare-btn": makeEl("toggle-compare-btn"),
  "mod-filter-sel": makeEl("mod-filter-sel", { value: "ALL" }),
  "compare-modal-backdrop": makeEl("compare-modal-backdrop"),
  "compare-modal": makeEl("compare-modal"),
  "compare-pin-bar": makeEl("compare-pin-bar"),
  "stage-info-wrap": makeEl("stage-info-wrap"),
  "stage-info-btn": makeEl("stage-info-btn"),
  "filters-badge": makeEl("filters-badge"),
  "filters-drawer": makeEl("filters-drawer"),
  "filters-toggle-btn": makeEl("filters-toggle-btn"),
  "filters-reset-btn": makeEl("filters-reset-btn"),
  "chk-simple-nouns-only": makeEl("chk-simple-nouns-only", { checked: false }),
  "simple-nouns-count": makeEl("simple-nouns-count"),
  "chk-recalib-vectors": makeEl("chk-recalib-vectors", { checked: true }),
  "chk-edge-sat-labels": makeEl("chk-edge-sat-labels", { checked: false }),
  "legend-interm-count": makeEl("legend-interm-count"),
  "legend-reset-btn": makeEl("legend-reset-btn"),
  "active-mod-badge": makeEl("active-mod-badge"),
  "banner-stats": makeEl("banner-stats"),
  "viewer-title": makeEl("viewer-title"),
  "barycenter-label": makeEl("barycenter-label"),
  "stage-count-mini": makeEl("stage-count-mini"),
};

const projButtons = btnSpecs.proj.map((b) => makeEl("", { dataset: { proj: b.proj } }));
const viewButtons = btnSpecs.view.map((b) => makeEl("", { dataset: { view: b.view } }));
const zButtons = btnSpecs.z.map((b) => makeEl("", { dataset: { z: b.z } }));
const stmapButtons = btnSpecs.stmap.map((b) => makeEl("", { dataset: { stmap: b.stmap } }));
const drawerTabs = btnSpecs.drawerTab.map((b) => makeEl("", { dataset: { tab: b.tab } }));
const chipBtns = btnSpecs.chip.map((b) => makeEl("", { dataset: { q: b.q } }));

const documentMock = {
  body: { classList: createClassList(["theme-web"]) },
  activeElement: null,
  getElementById(id) {
    return elements[id] || null;
  },
  querySelectorAll(sel) {
    if (sel === "#proj-selector button") return projButtons;
    if (sel === "#view-selector button") return viewButtons;
    if (sel === "#z-selector button") return zButtons;
    if (sel === "#statut-map-selector button") return stmapButtons;
    if (sel === ".drawer-tab") return drawerTabs;
    if (sel === ".chip-btn") return chipBtns;
    return [];
  },
  querySelector() {
    return null;
  },
  addEventListener() {},
};

const context = vm.createContext({
  document: documentMock,
  CSS: { escape: (s) => String(s) },
  requestAnimationFrame: (fn) => fn(),
  console,
  Math,
  Number,
  String,
  Array,
  Object,
  Set,
  Map,
  Boolean,
  JSON,
});

vm.runInContext(
  viewerScript +
    "\n;globalThis.__UI1_EXPORTS__ = { state, renderAll, renderGridSVG, renderDrawer, selectAnchor, selectTerm, updateSearchDropdown, BASSINS_86, STRUCTURE, ANCHOR_LIST, SAT_CALIB_BY_NORM, MESH_K1_TERMS, MESH_K1_PAIRS, MESH_K1_TERM_BY_KEY, D4_BY_ANCHOR, D4_PAIRS, D4_TERM_BY_KEY, ISO_SAT_PAIRS, TERM_BY_KEY, D4_OPERATORS_JS, getEffectiveInvOp, computeTermPosition, getVisibleTerms, getActiveBasinList, togglePromoteSatellite, resetSatelliteCalibration, resetAllSatelliteCalibrations, setSatelliteCalibration, togglePinTermForCompare, renderCompareModal };",
  context
);

const api = context.__UI1_EXPORTS__;
assert(api && api.state && api.renderGridSVG, "Échec de l'export du runtime viewer");

function estimateBox(x, y, text, fontSize, anchor) {
  const w = String(text).length * fontSize * 0.62 + 8;
  const h = fontSize * 1.25 + 3;
  let x1 = x;
  if (anchor === "end") x1 = x - w;
  else if (anchor === "middle") x1 = x - w / 2;
  const y1 = y - fontSize * 0.95 - 1.5;
  return { x1, y1, x2: x1 + w, y2: y1 + h };
}

function parseAttr(attrs, name, fallback = null) {
  const re = new RegExp(`${name}="([^"]+)"`);
  const m = re.exec(attrs);
  return m ? decodeEntities(m[1]) : fallback;
}

function extractSvgLabels(svgHtml) {
  const labels = [];
  const re = /<text\b([^>]*)>([\s\S]*?)<\/text>/g;
  let m;
  while ((m = re.exec(svgHtml)) !== null) {
    const attrs = m[1];
    const body = m[2];
    const x = Number(parseAttr(attrs, "x", "0"));
    const baseY = Number(parseAttr(attrs, "y", "0"));
    const anchor = parseAttr(attrs, "text-anchor", "start");
    const fontSize = Number(parseAttr(attrs, "font-size", "10"));
    const cls = parseAttr(attrs, "class", "");

    const tspans = [...body.matchAll(/<tspan\b([^>]*)>([\s\S]*?)<\/tspan>/g)];
    let box = null;
    let fullText = "";
    if (tspans.length > 0) {
      let curY = baseY;
      for (const ts of tspans) {
        const tAttrs = ts[1];
        const tX = Number(parseAttr(tAttrs, "x", String(x)));
        const dy = Number(parseAttr(tAttrs, "dy", "0"));
        curY += dy;
        const txt = decodeEntities(ts[2].replace(/<[^>]+>/g, ""));
        fullText += txt;
        const b = estimateBox(tX, curY, txt, fontSize, anchor);
        box = box
          ? {
              x1: Math.min(box.x1, b.x1),
              y1: Math.min(box.y1, b.y1),
              x2: Math.max(box.x2, b.x2),
              y2: Math.max(box.y2, b.y2),
            }
          : b;
      }
    } else {
      fullText = decodeEntities(body.replace(/<[^>]+>/g, ""));
      box = estimateBox(x, baseY, fullText, fontSize, anchor);
    }
    labels.push({ text: fullText.trim(), cls, box, fontSize, x, y: baseY });
  }
  return labels;
}

function checkCollisions(labels, W = 900, H = 700) {
  const overlaps = [];
  const outOfBounds = [];
  for (let i = 0; i < labels.length; i++) {
    const a = labels[i];
    if (a.box.x1 < 5.9 || a.box.x2 > W - 5.9 || a.box.y1 < 5.9 || a.box.y2 > H - 5.9) {
      outOfBounds.push(a);
    }
    for (let j = i + 1; j < labels.length; j++) {
      const b = labels[j];
      if (
        a.box.x1 < b.box.x2 &&
        a.box.x2 > b.box.x1 &&
        a.box.y1 < b.box.y2 &&
        a.box.y2 > b.box.y1
      ) {
        overlaps.push([a.text, b.text]);
      }
    }
  }
  return { overlaps, outOfBounds };
}

function runScenario(label, cfg) {
  api.state.projection = cfg.projection || "crown2d";
  api.state.viewMode = cfg.viewMode || "standard";
  api.state.zFilter = cfg.zFilter || "all";
  api.state.mapStatutFilter = "ALL";
  api.state.mapModFilter = "ALL";
  api.state.showBasinLabels = cfg.showBasinLabels !== undefined ? cfg.showBasinLabels : true;
  api.state.showA5Mirrors = Boolean(cfg.showA5Mirrors);
  api.state.showBarycenter = Boolean(cfg.showBarycenter);
  api.state.selectedAnchorId = cfg.anchorId;
  api.state.highlightedTermNorm = cfg.highlightedTermNorm || null;
  api.state.cam.zoom = cfg.zoom || 1.0;
  api.state.cam.panX = 0;
  api.state.cam.panY = 0;
  api.renderAll();

  const svgHtml = elements["grid-svg"].innerHTML;
  const labels = extractSvgLabels(svgHtml);
  const { overlaps, outOfBounds } = checkCollisions(labels);
  assert.equal(
    overlaps.length,
    0,
    `Collisions détectées dans scénario "${label}" : ${JSON.stringify(overlaps)}`
  );
  assert.equal(
    outOfBounds.length,
    0,
    `Libellés hors cadre dans scénario "${label}" : ${JSON.stringify(outOfBounds.map((x) => x.text))}`
  );
  return {
    scenario: label,
    labelCount: labels.length,
    collisions: overlaps.length,
    leaderLines: (svgHtml.match(/class="leader-line"/g) || []).length,
    texts: labels.map((l) => l.text),
    svgHtml,
  };
}

const results = [];
// Scénario 1 : #21 Panique à 1.0x et 2.0x
const panique1x = runScenario("panique_zall_1x", { anchorId: 21, zFilter: "all", zoom: 1.0 });
assert(panique1x.leaderLines >= 4, "Leader lines attendues pour #21 Panique (1x)");
for (const sat of ["Affolement", "agitation", "Fébrilité", "hystérie"]) {
  assert(panique1x.texts.includes(sat), `Satellite manquant dans #21 Panique SVG : ${sat}`);
}
for (const moved of ["Sidération", "stupeur", "excitabilité"]) {
  assert(!panique1x.texts.includes(moved), `Terme déplacé encore présent sur #21 Panique SVG : ${moved}`);
}
results.push(panique1x);
results.push(runScenario("panique_z3_2x", { anchorId: 21, zFilter: "3", zoom: 2.0 }));

// Scénario 2 : #48 Affection (bassin le plus dense, 38 membres) à 1.0x et 2.0x
const affection1x = runScenario("affection_zall_1x", { anchorId: 48, zFilter: "all", zoom: 1.0 });
assert(affection1x.texts.includes("Affection"), "Ancre Affection absente à 1x");
results.push(affection1x);
const affection2x = runScenario("affection_z4_2x", { anchorId: 48, zFilter: "4", zoom: 2.0 });
assert(affection2x.leaderLines >= 10, "Leader lines attendues pour #48 Affection à zoom 2x");
results.push(affection2x);
results.push(runScenario("affection_zall_2x", { anchorId: 48, zFilter: "all", zoom: 2.0 }));

// Scénario 3 : #22 Effroi (contient désormais Sidération, stupeur, Pétrification)
const effroi = runScenario("effroi_z3_1x", { anchorId: 22, zFilter: "3", zoom: 1.0 });
for (const sat of ["Effroi", "Sidération", "stupeur", "Pétrification"]) {
  assert(effroi.texts.includes(sat), `Terme manquant dans #22 Effroi SVG : ${sat}`);
}
results.push(effroi);

// Scénario 4 : #18 Euphorie (contient désormais excitabilité)
const euphorie = runScenario("euphorie_z3_1x", { anchorId: 18, zFilter: "3", zoom: 1.0 });
assert(euphorie.texts.includes("excitabilité"), "excitabilité manquant dans #18 Euphorie SVG");
results.push(euphorie);

// Scénario 5 : #12 Émoi (centre Z3 avec satellites Z1 réinjectés), #55 Puissance, #56 Impuissance, 3D
results.push(runScenario("emoi_z3_1x", { anchorId: 12, zFilter: "3", zoom: 1.0 }));
results.push(runScenario("emoi_z3_2x", { anchorId: 12, zFilter: "3", zoom: 2.0 }));
results.push(runScenario("puissance_zall_1x", { anchorId: 55, zFilter: "all", zoom: 1.0 }));
results.push(runScenario("impuissance_zall_1x", { anchorId: 56, zFilter: "all", zoom: 1.0 }));
results.push(runScenario("panique_3d_1x", { anchorId: 21, zFilter: "all", zoom: 1.0, projection: "crown3d" }));

// Vérification du texte rendu complet (HTML statique + SVG + Notice + Tiroirs + Recherche)
const renderedFragments = [extractStaticVisibleText(html)];
for (const r of results) {
  renderedFragments.push(r.texts.join(" "));
}
renderedFragments.push(stripTags(elements["placement-notice"].innerHTML));

for (const aid of [21, 22, 18, 48, 1, 2, 8]) {
  api.state.drawerTab = "bassin";
  api.state.selectedAnchorId = aid;
  api.state.compareAntagonist = true;
  api.renderDrawer();
  renderedFragments.push(stripTags(elements["drawer-body"].innerHTML));
}
api.state.drawerTab = "structure";
api.renderDrawer();
renderedFragments.push(stripTags(elements["drawer-body"].innerHTML));
api.state.drawerTab = "set4";
api.renderDrawer();
renderedFragments.push(stripTags(elements["drawer-body"].innerHTML));

for (const q of ["affolement", "sidération", "excitabilité"]) {
  elements["search-input"].value = q;
  api.updateSearchDropdown();
  renderedFragments.push(stripTags(elements["search-results"].innerHTML));
}

const fullRenderedText = renderedFragments.join("\n");

const forbiddenVisible = [
  "(Option 1A)",
  "Option 1A",
  "(A5)",
  "RAPATRIE_Z67",
  "Z6–Z7",
  "Z6-Z7",
  "CC-BY-4.0",
  "Accommodation",
];
for (const tok of forbiddenVisible) {
  assert(
    !fullRenderedText.includes(tok),
    `Chaîne interdite détectée dans le texte rendu : ${JSON.stringify(tok)}`
  );
}

const requiredVisible = [
  "X− Attente : modèle non révisable (Charge)",
  "X+ Attente : modèle révisable (Décharge)",
  "Y+ Contrôle : monde contrôlable (Mobilisation)",
  "Y− Contrôle : monde non contrôlable (Suspension)",
  "Z0 (1 · veille)",
  "Z1 (1 · surprise)",
  "Z2 (9 · prototypes)",
  "Ancres sans satellite (8)",
  "Extension clinique",
  "Extensions cliniques",
  "Lexique clinique Z3–Z5",
  "CC BY-NC-SA 4.0",
  "(usage recherche & clinique non commercial)",
];
for (const tok of requiredVisible) {
  assert(
    fullRenderedText.includes(tok),
    `Libellé requis absent du texte rendu : ${JSON.stringify(tok)}`
  );
}

// Contrôle statique : 0 variable CSS var(--...) non définie
const defCssVars = new Set([...html.matchAll(/(--[a-zA-Z0-9_-]+)\s*:/g)].map((m) => m[1]));
const usedCssVars = new Set([...html.matchAll(/var\((--[a-zA-Z0-9_-]+)\)/g)].map((m) => m[1]));
const missingCssVars = [...usedCssVars].filter((v) => !defCssVars.has(v));
assert.equal(missingCssVars.length, 0, `Variables CSS non définies : ${JSON.stringify(missingCssVars)}`);

// Vérification multi-calques (0 vraie collision > 0.5 px et 0 hors cadre)
function checkRealCollisions(labels, tol = 0.5, W = 900, H = 700) {
  const overlaps = [];
  const outOfBounds = [];
  for (let i = 0; i < labels.length; i++) {
    const a = labels[i];
    if (a.box.x1 < 5.5 || a.box.x2 > W - 5.5 || a.box.y1 < 5.5 || a.box.y2 > H - 5.5) {
      outOfBounds.push(a.text);
    }
    for (let j = i + 1; j < labels.length; j++) {
      const b = labels[j];
      const ox = Math.min(a.box.x2, b.box.x2) - Math.max(a.box.x1, b.box.x1);
      const oy = Math.min(a.box.y2, b.box.y2) - Math.max(a.box.y1, b.box.y1);
      if (ox > tol && oy > tol) {
        overlaps.push([a.text, b.text]);
      }
    }
  }
  return { overlaps, outOfBounds };
}

for (const [vmName, aid, zf, proj] of [
  ["d4_balanced", 21, "all", "crown2d"],
  ["d4_balanced", 48, "4", "crown2d"],
  ["d4_balanced", 12, "all", "crown3d"],
  ["involutive_closure", 21, "all", "crown2d"],
  ["probabilistic_llm", 48, "all", "crown2d"],
  ["normothymic_k1", 55, "all", "crown2d"],
  ["symmetries", 21, "all", "crown2d"],
  ["empty_a5", 22, "all", "crown2d"],
]) {
  api.state.viewMode = vmName;
  api.state.projection = proj;
  api.state.zFilter = zf;
  api.state.selectedAnchorId = aid;
  api.state.highlightedTermNorm = null;
  api.state.mapStatutFilter = "ALL";
  api.state.mapModFilter = "ALL";
  api.state.legendShapes.clear();
  api.state.legendQuadrants.clear();
  api.state.showBasinLabels = true;
  api.state.showBarycenter = false;
  api.state.cam.zoom = 1.0;
  api.state.cam.panX = 0;
  api.state.cam.panY = 0;
  api.renderAll();
  const ls = extractSvgLabels(elements["grid-svg"].innerHTML);
  const { overlaps, outOfBounds } = checkRealCollisions(ls);
  assert.equal(overlaps.length, 0, `Collisions dans ${vmName}/${proj}/Z${zf} : ${JSON.stringify(overlaps)}`);
  assert.equal(outOfBounds.length, 0, `Hors cadre dans ${vmName}/${proj}/Z${zf} : ${JSON.stringify(outOfBounds)}`);
}

// Non-régression P0 : promotion D4 d'un satellite non déplacé -> 0 déplacement parasite sur l'orbite
api.resetAllSatelliteCalibrations();
const promAlac = api.togglePromoteSatellite("alacrité", { propagateTi: true, propagateD4: true });
assert(promAlac.length >= 4, "Promotion D4 attendue pour alacrité");
for (const tn of promAlac) {
  assert.equal(
    api.SAT_CALIB_BY_NORM[tn].calibration_delta.l1_shift,
    0,
    `Déplacement parasite détecté lors de la promotion D4 de alacrité sur ${tn}`
  );
}
api.resetAllSatelliteCalibrations();
assert.equal(api.SAT_CALIB_BY_NORM["alacrité"].role, "satellite", "resetAllSatelliteCalibrations doit réinitialiser role");

// Non-régression P0 : filtre légende "centre" & comptage Structure en D4
api.state.viewMode = "d4_balanced";
api.state.zFilter = "all";
api.state.legendQuadrants.clear();
api.state.legendQuadrants.add("centre");
const centreTermsD4 = api.getVisibleTerms();
assert.equal(centreTermsD4.length, 54, `54 termes centraux attendus en D4 (obtenu ${centreTermsD4.length})`);
api.state.legendQuadrants.clear();
api.state.drawerTab = "structure";
api.renderDrawer();
const structTxtD4 = stripTags(elements["drawer-body"].innerHTML);
assert(structTxtD4.includes("POS : 598") && structTxtD4.includes("Centre : 54") && structTxtD4.includes("NEG : 598"),
  `Comptage POS/Centre/NEG inattendu en Structure D4 : ${structTxtD4.slice(0, 400)}`);

// Non-régression P1 : cohérence complète du calque normothymic_k1
api.state.viewMode = "normothymic_k1";
api.state.zFilter = "all";
elements["search-input"].value = "fadeur";
api.updateSearchDropdown();
assert(!elements["search-results"].innerHTML.includes("Aucun terme actif"), "Recherche 'fadeur' doit trouver un résultat en K1");
assert.equal(api.getActiveBasinList(api.BASSINS_86["48"]).length, 2, "Bassin #48 en K1 doit contenir 2 termes");
api.state.mapStatutFilter = "COMPLEMENT_Z05";
const k1CompCnt = api.getVisibleTerms().length;
api.state.mapStatutFilter = "RAPATRIE_Z67";
const k1ExtCnt = api.getVisibleTerms().length;
api.state.mapStatutFilter = "ALL";
assert(k1CompCnt > 0 && k1CompCnt < 158 && k1ExtCnt > 0 && k1ExtCnt < 158, `Filtres K1 inopérants: comp=${k1CompCnt}, ext=${k1ExtCnt}`);
api.state.simpleNounsOnly = true;
const k1SimpleNorms = new Set(api.getVisibleTerms().map((t) => t.terme_fr_norm));
assert(k1SimpleNorms.has("constance") && k1SimpleNorms.has("cuirasse"), "constance et cuirasse doivent rester visibles sous simpleNounsOnly en K1");
api.state.simpleNounsOnly = false;

// Non-régression P1 : probabilistic_llm sans liens Base 582 périmés + découplage showDynamicTiProjection
api.state.viewMode = "probabilistic_llm";
api.selectTerm("gaieté", 18);
const probGaieteSvg = elements["grid-svg"].innerHTML;
assert(!/<line[^>]*mirror-color/.test(probGaieteSvg) && !probGaieteSvg.includes("(miroir)"), "Ligne miroir A5 Base 582 détectée en probabilistic_llm");
assert(!probGaieteSvg.includes("#e879f9"), "Ligne divergente Base 582 détectée en probabilistic_llm");
assert.equal(elements["chk-a5-mirrors"].disabled, true, "chk-a5-mirrors doit rester désactivé en probabilistic_llm");

// Non-régression P1 : resetSatelliteCalibration propagé + snapshots dynamiques de comparaison
api.state.viewMode = "d4_balanced";
const alacSat = api.SAT_CALIB_BY_NORM["alacrité"];
const alacPartner = api.SAT_CALIB_BY_NORM[alacSat.involutive_partner_norm];
api.setSatelliteCalibration("alacrité", alacSat.coords_topo.x + 0.5, alacSat.coords_topo.y - 0.5, { propagateTi: true, propagateD4: false });
assert(alacPartner.calibration_delta.l1_shift > 0, "Le partenaire Ti doit être recalibré");
api.resetSatelliteCalibration("alacrité", { propagateTi: true, propagateD4: false });
assert.equal(alacPartner.calibration_delta.l1_shift, 0, "Le partenaire Ti doit être réinitialisé par resetSatelliteCalibration");

api.state.pinnedTerms = [];
api.togglePinTermForCompare(13, "alacrité");
api.togglePinTermForCompare(48, "affection");
api.setSatelliteCalibration("alacrité", alacSat.coords_topo.x + 0.75, alacSat.coords_topo.y - 0.25, { propagateTi: false, propagateD4: false });
api.renderCompareModal();
const cmpHtml = elements["compare-modal"].innerHTML;
assert(cmpHtml.includes((alacSat.coords_topo.x + 0.75).toFixed(2)), "La modale de comparaison doit refléter les coordonnées recalibrées");
api.state.compareModalOpen = false;
api.state.pinnedTerms = [];
api.resetAllSatelliteCalibrations();

// Non-régression micro-lot 1 : Prototype Z2 canonique Base 86 sur toutes les ancres Z2–Z5 (y compris diagonales #8–#11)
api.state.viewMode = "d4_balanced";
api.state.drawerTab = "bassin";
const z2ByCoord = {};
for (const anc of api.ANCHOR_LIST) {
  if (anc.coord.z === 2) {
    z2ByCoord[`${anc.coord.x},${anc.coord.y}`] = anc;
  }
}
const expectedProtoZ2 = (anc) => {
  const x = anc.coord.x;
  const y = anc.coord.y;
  if (x === 0 && y === 0) return z2ByCoord["0,0"];
  if (Math.abs(y) > Math.abs(x)) return z2ByCoord[`0,${y > 0 ? 2 : -2}`];
  if (Math.abs(x) > Math.abs(y)) return z2ByCoord[`${x > 0 ? 2 : -2},0`];
  return z2ByCoord[`${x > 0 ? 1 : -1},${y > 0 ? 1 : -1}`];
};
let checkedZ2ToZ5 = 0;
for (const anc of api.ANCHOR_LIST) {
  if (anc.coord.z < 2) continue;
  const exp = expectedProtoZ2(anc);
  assert(exp, `Prototype Z2 introuvable pour ancre #${anc.ancre_86_id}`);
  if (anc.coord.z === 2) {
    assert.equal(exp.ancre_86_id, anc.ancre_86_id, `Ancre Z2 #${anc.ancre_86_id} doit être son propre prototype`);
  }
  const d4List = api.D4_BY_ANCHOR[anc.ancre_86_id] || [];
  assert(d4List.length > 0, `D4_BY_ANCHOR vide pour #${anc.ancre_86_id}`);
  for (const term of d4List) {
    assert.equal(term.prototype_z2_id, exp.ancre_86_id, `prototype_z2_id incohérent sur #${anc.ancre_86_id} ${term.terme_fr}`);
    assert.equal(term.prototype_z2_label, exp.label_fr, `prototype_z2_label incohérent sur #${anc.ancre_86_id} ${term.terme_fr}`);
  }
  api.state.selectedAnchorId = anc.ancre_86_id;
  api.renderDrawer();
  const drHtml = elements["drawer-body"].innerHTML;
  const protoMatch = /Prototype Z2 : <button[^>]*data-jump-anc="(\d+)"[^>]*>#(\d+)\s+([^<]+)<\/button>/.exec(drHtml);
  assert(protoMatch, `Puce Prototype Z2 absente dans le tiroir pour #${anc.ancre_86_id} ${anc.label_fr}`);
  assert.equal(Number(protoMatch[1]), exp.ancre_86_id, `data-jump-anc erroné pour #${anc.ancre_86_id}`);
  assert.equal(Number(protoMatch[2]), exp.ancre_86_id, `ID affiché Prototype Z2 erroné pour #${anc.ancre_86_id}`);
  assert.equal(decodeEntities(protoMatch[3]).trim(), exp.label_fr, `Libellé Prototype Z2 erroné pour #${anc.ancre_86_id}`);
  checkedZ2ToZ5++;
}
assert.equal(checkedZ2ToZ5, 84, `84 ancres Z2–Z5 attendues (obtenu ${checkedZ2ToZ5})`);

// Non-régression micro-lot 2A & 2B : compteurs MODULATEUR CLINIQUE & cohérence coordonnées normothymic_k1
api.state.viewMode = "normothymic_k1";
api.state.zFilter = "all";
api.state.mapStatutFilter = "ALL";
api.state.mapModFilter = "ALL";
api.renderAll();
const expectedK1Mods = {};
for (const t of api.MESH_K1_TERMS) {
  if (t.modulateur_clinique) {
    expectedK1Mods[t.modulateur_clinique] = (expectedK1Mods[t.modulateur_clinique] || 0) + 1;
  }
}
const k1ModSum = Object.values(expectedK1Mods).reduce((s, v) => s + v, 0);
assert.equal(k1ModSum, 21, `21 modulateurs attendus sur les 158 termes K1 (obtenu ${k1ModSum})`);
for (const opt of elements["map-mod-filter"].options) {
  if (opt.value === "ALL") continue;
  const expCount = expectedK1Mods[opt.value] || 0;
  assert(opt.textContent.endsWith(`(${expCount})`), `Compteur K1 incorrect pour ${opt.value} : ${opt.textContent} (attendu ${expCount})`);
}

api.state.viewMode = "standard";
api.renderAll();
const stdModsSum = elements["map-mod-filter"].options
  .filter((o) => o.value !== "ALL")
  .reduce((s, o) => s + Number((/\((\d+)\)$/.exec(o.textContent) || [])[1] || 0), 0);
assert.equal(stdModsSum, 120, `120 modulateurs attendus en Base 582 (obtenu ${stdModsSum})`);

api.state.viewMode = "normothymic_k1";
api.state.drawerTab = "bassin";
api.resetAllSatelliteCalibrations();
api.selectTerm("détestation", 53);
const detestTerm = api.MESH_K1_TERMS.find((t) => t.ancre_86_id === 53 && t.terme_fr_norm === "détestation");
assert(detestTerm, "Terme détestation introuvable sur #53 en K1");
const detestPosBefore = api.computeTermPosition(detestTerm);
assert.equal(detestPosBefore.px, -2.6875, "Position K1 attendue pour détestation X=-2.6875");
assert.equal(detestPosBefore.py, -3.3125, "Position K1 attendue pour détestation Y=-3.3125");
const detestDrawer = stripTags(elements["drawer-body"].innerHTML);
assert(detestDrawer.includes("Position maillage k = 1 : (-2.6875, -3.3125, Z4)"), "Encart K1 doit libeller Position maillage k = 1");
assert(detestDrawer.includes("Maillage k=1 (-2.6875, -3.3125)"), "Puce Maillage k=1 absente du panneau calibration");
assert(detestDrawer.includes("Topo D4 (-2.57, -3.43)"), "Puce Topo D4 absente du panneau calibration");
assert(detestDrawer.includes("Repères distincts :"), "Mention explicative Repères distincts absente en K1");

api.setSatelliteCalibration("détestation", -2.40, -3.60, { propagateTi: false, propagateD4: false });
api.renderAll();
const detestPosCalib = api.computeTermPosition(detestTerm);
assert.equal(detestPosCalib.px, -2.40, "Position calibrée X=-2.40 attendue sur détestation");
assert.equal(detestPosCalib.py, -3.60, "Position calibrée Y=-3.60 attendue sur détestation");
assert(stripTags(elements["drawer-body"].innerHTML).includes("Calibré : (-2.40, -3.60)"), "L'encart K1 doit refléter la position calibrée (-2.40, -3.60)");
api.resetAllSatelliteCalibrations();

// Garde d'ancre getSatelliteCalib : témérité sur #58 (K1 Z5) ne doit pas ouvrir le panneau D4 de #30 (Z4)
api.selectTerm("témérité", 58);
assert(!elements["drawer-body"].innerHTML.includes('id="sat-calibration-panel"'), "témérité sur #58 en K1 ne doit pas attacher le panneau D4 de #30");

// Non-régression micro-lot 3 : mode Symétries involutives -> zéro Calque actif (0.00, 0.00) & cohérence Ti/(X,Y) sur vénération/détestation et toutes paires
api.resetAllSatelliteCalibrations();
api.state.viewMode = "symmetries";
api.state.projection = "crown2d";
api.state.zFilter = "all";
api.state.drawerTab = "bassin";
api.state.showDynamicTiProjection = true;
for (const anc of api.ANCHOR_LIST) {
  const list = api.getActiveBasinList(anc);
  for (const item of list) {
    assert.equal(item.ancre_86_id, anc.ancre_86_id, `ancre_86_id manquant/incohérent dans getActiveBasinList(#${anc.ancre_86_id}) pour ${item.terme_fr}`);
    if (anc.coord.z >= 3 && !item.isAnchor && item.statut_bassin !== "ANCRE_86") {
      const p = api.computeTermPosition(item);
      assert(Math.hypot(p.px, p.py) > 1e-6, `Position (0,0) inattendue pour ${item.terme_fr} (#${anc.ancre_86_id}) en mode symmetries`);
    }
  }
}

for (const sp of api.ISO_SAT_PAIRS) {
  for (const key of [sp.keyA, sp.keyB]) {
    const t = api.TERM_BY_KEY[key];
    const p = api.computeTermPosition(t);
    api.selectTerm(t.terme_fr_norm, t.ancre_86_id);
    const drHtml = elements["drawer-body"].innerHTML;
    const drTxt = stripTags(drHtml);
    assert(!drTxt.includes("Calque actif (0.00, 0.00)"), `Calque actif (0.00, 0.00) détecté sur ${t.terme_fr} (#${t.ancre_86_id})`);
    const pillM = /id="sat-active-layer-pill"[^>]*>Calque actif \(([^)]+)\)</.exec(drHtml);
    if (pillM) {
      assert.equal(pillM[1], `${p.px.toFixed(2)}, ${p.py.toFixed(2)}`, `Puce Calque actif désalignée sur ${t.terme_fr}`);
    }
  }
}

// Vérification ciblée vénération (#52 Estime, Z4) <-> détestation (#53 Rejet, Z4) en symmetries & d4_balanced
api.state.viewMode = "symmetries";
api.state.zFilter = "4";
api.selectTerm("vénération", 52);
const venSymPos = api.computeTermPosition(api.TERM_BY_KEY["52::vénération"]);
const detSymPos = api.computeTermPosition(api.TERM_BY_KEY["53::détestation"]);
assert(venSymPos.px > venSymPos.py && venSymPos.py > 0, `vénération en symmetries doit être côté Estime↔Fierté (X>Y>0), obtenu (${venSymPos.px}, ${venSymPos.py})`);
const venSymTxt = stripTags(elements["drawer-body"].innerHTML);
assert(venSymTxt.includes(`Calque actif (${venSymPos.px.toFixed(2)}, ${venSymPos.py.toFixed(2)})`), `Puce Calque actif attendue pour vénération : ${venSymTxt.slice(0, 600)}`);
assert(venSymTxt.includes(`Projection Ti (−Y, −X) en temps réel : (${detSymPos.px.toFixed(2)}, ${detSymPos.py.toFixed(2)}, Z4)`), `Projection Ti panneau désalignée en symmetries : ${venSymTxt.slice(0, 900)}`);
const venSymSvg = elements["grid-svg"].innerHTML;
assert(venSymSvg.includes(`data-ti-x="${detSymPos.px.toFixed(2)}"`) && venSymSvg.includes(`data-ti-y="${detSymPos.py.toFixed(2)}"`), "Marqueur SVG ti-ghost-marker désaligné en symmetries");
const estCx = Number((/<circle[^>]*data-key="52::estime"[^>]*cx="([^"]+)"/.exec(venSymSvg) || [])[1]);
const venLblX = Number((/<text[^>]*x="([^"]+)"[^>]*>vénération<\/text>/.exec(venSymSvg) || [])[1]);
assert(Number.isFinite(estCx) && Number.isFinite(venLblX) && venLblX > estCx, `Libellé vénération doit rester côté Estime↔Fierté (x=${venLblX} > cx=${estCx})`);

api.state.viewMode = "d4_balanced";
api.selectTerm("vénération", 52);
const venD4Pos = api.computeTermPosition(api.D4_TERM_BY_KEY["52::vénération"]);
const detD4Pos = api.computeTermPosition(api.D4_TERM_BY_KEY["53::détestation"]);
assert.equal(venD4Pos.px, 3.43);
assert.equal(venD4Pos.py, 2.57);
assert.equal(detD4Pos.px, -2.57);
assert.equal(detD4Pos.py, -3.43);
const venD4Txt = stripTags(elements["drawer-body"].innerHTML);
assert(venD4Txt.includes("Topo D4 (3.43, 2.57)"), "Topo D4 attendu (3.43, 2.57) sur vénération");
assert(venD4Txt.includes("Projection Ti (−Y, −X) en temps réel : (-2.57, -3.43, Z4)"), "Projection Ti panneau attendue (-2.57, -3.43, Z4) sur vénération en D4");

// Invariance opérateur effectif sur l'ensemble des paires involutives (Base 582, D4, K1)
for (const [vmName, pairs, mapByKey] of [
  ["symmetries", api.ISO_SAT_PAIRS, api.TERM_BY_KEY],
  ["d4_balanced", api.D4_PAIRS, api.D4_TERM_BY_KEY],
  ["normothymic_k1", api.MESH_K1_PAIRS, api.MESH_K1_TERM_BY_KEY],
]) {
  api.state.viewMode = vmName;
  for (const sp of pairs) {
    const tA = mapByKey[sp.keyA];
    const tB = mapByKey[sp.keyB];
    const pA = api.computeTermPosition(tA);
    const pB = api.computeTermPosition(tB);
    const satA = api.SAT_CALIB_BY_NORM[tA.terme_fr_norm];
    const op = api.getEffectiveInvOp(satA, pA, false);
    const [ix, iy] = api.D4_OPERATORS_JS[op](pA.px, pA.py);
    assert(Math.hypot(ix - pB.px, iy - pB.py) < 1e-4, `Incohérence ${vmName} ${op} sur ${tA.terme_fr} (${pA.px},${pA.py}) -> [${ix},${iy}] vs ${tB.terme_fr} (${pB.px},${pB.py})`);
  }
}
api.state.showDynamicTiProjection = false;
api.resetAllSatelliteCalibrations();

console.log(
  JSON.stringify(
    {
      status: "PASS",
      htmlPath: path.relative(process.cwd(), htmlPath).replace(/\\/g, "/"),
      scenarios: results.map((r) => ({
        scenario: r.scenario,
        labels: r.labelCount,
        collisions: r.collisions,
        leaderLines: r.leaderLines,
      })),
    },
    null,
    2
  )
);
