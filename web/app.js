const CENTER = [-3.82, 40.88];
let is3D = true;
let marker = null;
let selectedCoords = null;
let lastForecast = null;
let forecastBaseDate = null;
let appliedForecastOffset = 0;
let fcDebounceTimer = null;
let overlayRev = 0;
let forecastReqSeq = 0;
let summaryReqSeq = 0;
let inspectReqSeq = 0;
let improvingReqSeq = 0;
let selectedPointProhibited = false;
let currentPlanTier = "pro";
let currentPlanBadge = "Pro";
let currentUserAccess = { can_view_investors: false, can_view_technology: false, plan_locked: false };
let lastInspectedPoint = null;
let recDrawerChatLocked = false;

function normalizeStudioPlan(planName) {
  if (typeof window.boletariaGetPlanTier === "function") {
    const res = window.boletariaGetPlanTier(planName);
    if (res && res.tier && res.badge) return res;
  }
  const s = String(planName || "").toLowerCase().trim();
  if (!s || s.includes("explorer") || s.includes("free") || s.includes("gratis") || s.includes("básico") || s.includes("basico")) {
    return { tier: "free", badge: "Gratis" };
  }
  if (s.includes("profesional") || s.includes("guía") || s.includes("guia") || s.includes("b2b")) {
    return { tier: "professional", badge: "Profesional" };
  }
  if (s.includes("pro+") || s.includes("pro_plus") || s.includes("avanzado")) {
    return { tier: "pro_plus", badge: "Pro+" };
  }
  return { tier: "pro", badge: "Pro" };
}

function isFreePlan() {
  return currentPlanTier === "free";
}
const SPECIES_ORDER = ["edulis", "pinophilus", "aereus", "reticulatus", "niscalo", "cardo"];

const DEFAULT_SPECIES_INFO = {
  edulis: {
    scientific_name: "Boletus edulis",
    common_name: "Hongo blanco / Calabaza",
    short_label: "B. edulis",
    group: "boletus",
    guild: "ectomycorrhizal_mixed",
    validation_stage: "modelo_validado",
    min_cap_cm: 4,
    legal_note: "",
    summary: "Sombrero pardo-avellana viscoso en húmedo y pie blanco-crema con fino retículo superior. Carne blanca e inmutable.",
    season: "Otoño (sept–nov)",
    season_label: "Otoño (sept–nov)",
    habitat: "Rebollares (Q. pyrenaica), pinares de P. sylvestris y castañares (900–1.700 m)",
    image_url: "https://commons.wikimedia.org/wiki/Special:FilePath/Boletus_edulis_IT.jpg?width=320",
  },
  pinophilus: {
    scientific_name: "Boletus pinophilus",
    common_name: "Hongo rojo / Pinícola",
    short_label: "B. pinophilus",
    group: "boletus",
    guild: "ectomycorrhizal_mixed",
    validation_stage: "modelo_validado",
    min_cap_cm: 4,
    legal_note: "",
    summary: "Sombrero rojo caoba o borgoña robusto y pie grueso con tonos rojizos y retículo marcado.",
    season: "Otoño y primavera tardía",
    season_label: "Otoño y primavera tardía",
    habitat: "Pinares montanos de pino silvestre (Pinus sylvestris) con brezo y musgo (1.300–1.950 m)",
    image_url: "https://commons.wikimedia.org/wiki/Special:FilePath/Boletus_pinophilus_15.jpg?width=320",
  },
  aereus: {
    scientific_name: "Boletus aereus",
    common_name: "Hongo negro / Suro",
    short_label: "B. aereus",
    group: "boletus",
    guild: "ectomycorrhizal_mixed",
    validation_stage: "modelo_validado",
    min_cap_cm: 4,
    legal_note: "",
    summary: "Sombrero pardo muy oscuro o bronce aterciopelado y carne muy compacta. Especie termófila.",
    season: "Final de verano e inicio de otoño",
    season_label: "Final de verano e inicio de otoño",
    habitat: "Encinares, melojares bajos, castañares y jarales silíceos en solanas (550–1.200 m)",
    image_url: "https://commons.wikimedia.org/wiki/Special:FilePath/Boletus_aereus_Italy.jpg?width=320",
  },
  reticulatus: {
    scientific_name: "Boletus reticulatus",
    common_name: "Hongo de verano / Reticulado",
    short_label: "B. reticulatus",
    group: "boletus",
    guild: "ectomycorrhizal_mixed",
    validation_stage: "modelo_validado",
    min_cap_cm: 4,
    legal_note: "",
    summary: "Sombrero pardo claro seco y aterciopelado (a veces cuarteada) y pie completamente cubierto por una red blanca.",
    season: "Final de primavera, verano e inicio de otoño",
    season_label: "Final de primavera, verano e inicio de otoño",
    habitat: "Hayedos, castañares y robledales frescos de montaña (800–1.500 m)",
    image_url: "https://commons.wikimedia.org/wiki/Special:FilePath/Boletus_reticulatus_2016_G1.jpg?width=320",
  },
  niscalo: {
    scientific_name: "Lactarius deliciosus",
    common_name: "Níscalo / Mízcalo / Robellón",
    short_label: "Níscalo",
    group: "otras_setas",
    guild: "ectomycorrhizal_pine",
    validation_stage: "modelo_ecologico",
    min_cap_cm: 4,
    legal_note: "Talla mínima orientativa 4 cm (Decreto 31/2017 CyL). Prohibido remover la pinocha con rastrillos, azadas o ganchos.",
    summary: "Sombrero anaranjado con círculos concéntricos y látex zanahoria (o vinotinto en calizas, L. sanguifluus) que verdea al roce. Estrictamente ligado a pinares.",
    season: "Otoño (sept–dic)",
    season_label: "Otoño (sept–dic)",
    habitat: "Pinares jóvenes, claros y bordes de P. sylvestris, P. pinaster, P. nigra y P. pinea, ácidos o calizos (500–1.950 m)",
    image_url: "https://commons.wikimedia.org/wiki/Special:FilePath/Lactarius_deliciosus_2009_G1.jpg?width=320",
  },
  cardo: {
    scientific_name: "Pleurotus eryngii",
    common_name: "Seta de cardo",
    short_label: "Seta de cardo",
    group: "otras_setas",
    guild: "grassland_eryngium",
    validation_stage: "modelo_ecologico",
    min_cap_cm: 3,
    legal_note: "Talla mínima orientativa 3 cm (Decreto 31/2017 CyL). En pastizales, eriales y dehesas privadas o cercadas se requiere permiso del titular.",
    summary: "Sombrero pardo-grisáceo plano o deprimido y láminas blancas decurrentes sobre pie excéntrico. Crece en praderas abiertas sobre raíces del cardo corredor (Eryngium campestre).",
    season: "Otoño (oct–dic) y primavera (mar–may)",
    season_label: "Otoño (oct–dic) y primavera (mar–may)",
    habitat: "Pastizales secos, eriales, barbechos y dehesas abiertas con cardo corredor (Eryngium campestre), neutros o calizos (350–1.500 m)",
    image_url: "https://commons.wikimedia.org/wiki/Special:FilePath/Pleurotus_eryngii_2010_G1.jpg?width=320",
  },
};

let speciesCatalog = { ...DEFAULT_SPECIES_INFO };

function getSpeciesInfo(spKey) {
  const key = String(spKey || "edulis").trim();
  const base = DEFAULT_SPECIES_INFO[key] || DEFAULT_SPECIES_INFO.edulis;
  return { ...base, ...(speciesCatalog[key] || {}) };
}

function formatSpeciesName(spKey, fallbackScientific) {
  const key = String(spKey || "edulis").trim();
  if (key === "niscalo") return "Níscalo (Lactarius deliciosus)";
  if (key === "cardo") return "Seta de cardo (Pleurotus eryngii)";
  if (fallbackScientific) return fallbackScientific;
  const info = speciesCatalog[key] || DEFAULT_SPECIES_INFO[key];
  return (info && info.scientific_name) || key;
}

function formatSpeciesShort(spKey) {
  const key = String(spKey || "edulis").trim();
  const info = speciesCatalog[key] || DEFAULT_SPECIES_INFO[key];
  if (info && info.short_label) return info.short_label;
  if (key === "niscalo") return "Níscalo";
  if (key === "cardo") return "Seta de cardo";
  return (info && info.scientific_name) || key;
}

function getSpeciesGuild(spKey) {
  const info = getSpeciesInfo(spKey);
  return info.guild || (spKey === "cardo" ? "grassland_eryngium" : spKey === "niscalo" ? "ectomycorrhizal_pine" : "ectomycorrhizal_mixed");
}

function getFactorExplanation(factorName, spKey) {
  const guild = getSpeciesGuild(spKey);
  if (guild === "grassland_eryngium") {
    if (factorName === "Huésped vegetal") {
      return "Hábitat de pastizal abierto y cardo corredor (Eryngium campestre): la seta de cardo es saprótrofa ligada a raíces de cardo en praderas, eriales y dehesas abiertas, no a árboles de bosque cerrado.";
    }
    if (factorName === "Cobertura dosel (FCC)") {
      return "La seta de cardo necesita praderas y claros soleados con muy baja cobertura arbórea (FCC < 35 %); el arbolado denso impide el desarrollo del cardo corredor.";
    }
    if (factorName === "pH suelo") {
      return "La seta de cardo prefiere pastizales de pH neutro a calizo (6,0–8,2), aunque también aparece en dehesas abiertas silíceas.";
    }
  } else if (guild === "ectomycorrhizal_pine") {
    if (factorName === "Huésped vegetal") {
      return "El níscalo es estrictamente micorrícico de pinos (P. sylvestris, P. pinaster, P. nigra, P. pinea o P. radiata); no aparece en bosques sin pino.";
    }
    if (factorName === "pH suelo") {
      return "El grupo de los níscalos fructifica tanto en pinares ácidos (L. deliciosus) como en pinares calizos (L. sanguifluus).";
    }
  }
  if (factorName === "Estacionalidad") {
    return guild === "grassland_eryngium"
      ? "La seta de cardo presenta doble ventana fenológica en la península: otoño (oct–dic) y primavera (mar–may)."
      : "Ventana fenológica habitual de fructificación de la especie en el centro peninsular.";
  }
  return FACTOR_EXPLANATIONS[factorName] || "";
}

function getSimpleLimitingReason(factorName, spKey) {
  const guild = getSpeciesGuild(spKey);
  if (guild === "grassland_eryngium") {
    if (factorName === "Huésped vegetal") return "no hay pastizal abierto o hábitat de cardo corredor (Eryngium campestre) en este punto";
    if (factorName === "Cobertura dosel (FCC)") return "hay demasiada sombra o cubierta arbórea para la seta de cardo";
    if (factorName === "Estacionalidad") return "estamos fuera de las ventanas habituales de seta de cardo (primavera mar–may y otoño oct–dic)";
  } else if (guild === "ectomycorrhizal_pine") {
    if (factorName === "Huésped vegetal") return "no hay pinar compatible (Pinus) en este punto";
    if (factorName === "Estacionalidad") return "estamos fuera de la época otoñal habitual del níscalo (sept–dic)";
  }
  const baseMap = {
    "Incendio reciente": "el monte ha ardido hace poco",
    "Pendiente": "el terreno tiene demasiada pendiente",
    "Heladas recientes": "el suelo ha estado helado estos últimos días",
    "Viento seco": "el viento seco de estos días reseca el suelo",
    "Huésped vegetal": "no hay suficientes árboles compatibles (pinos, robles o castaños) en este punto",
    "Altitud": "la altitud queda fuera de la cota habitual de esta especie",
    "Cobertura dosel (FCC)": "el bosque es demasiado abierto o demasiado cerrado en este rodal",
    "pH suelo": "el tipo de suelo no es el más favorable para el micelio",
    "Humedad edáfica": "el suelo todavía está demasiado seco",
    "Temperatura suelo": "la temperatura del suelo está fuera del rango óptimo",
    "Lluvia acumulada (25 días)": "ha llovido poco durante las últimas 3 semanas",
    "Lluvia antecedente (API)": "ha llovido poco durante las últimas 3 semanas",
    "Choque térmico": "falta el contraste suave de lluvia previa y enfriamiento nocturno",
    "Estacionalidad": "la fecha queda fuera de la época habitual de fructificación",
    "Últimos tres meses": "los últimos tres meses no se parecen a los que suelen traer boletus en estas fechas",
    "Lluvia de las últimas semanas": "ha llovido poco en las últimas semanas",
    "Temperatura de las últimas semanas": "las últimas semanas han sido demasiado frías o demasiado cálidas",
  };
  return baseMap[factorName] || "las condiciones meteorológicas recientes";
}
let weatherStatusInfo = null;
const openTechSections = new Set();
const landmarkMarkers = [];
const parkingMarkers = [];
const zoneMarkers = [];
const cotoMarkers = [];
const contourMarkers = [];
let auditMode = false;
const auditPoints = [];
const auditMarkers = [];

// About the weather forecast only: «confianza alta» read as «seguro que hay setas»
function forecastTrust(label) {
  const trust = { alta: "previsión fiable", media: "previsión algo incierta", baja: "previsión incierta" };
  return trust[String(label || "").toLowerCase()] || "previsión";
}

const FACTOR_EXPLANATIONS = {
  "Incendio reciente":
    "El monte se ha quemado en los últimos años. Los boletus y el níscalo dependen de árboles vivos y el pasto tarda en recuperarse: no entres a recolectar.",
  "Pendiente":
    "En las laderas muy empinadas la hojarasca y el agua se van ladera abajo y el suelo no guarda humedad.",
  "Heladas recientes":
    "El suelo ha estado cerca de helarse en los últimos cinco días. El hielo corta la salida de setas aunque haya llovido.",
  "Viento seco":
    "Un viento fuerte y seco reseca la superficie en pocas horas y frena la salida de setas nuevas.",
  "Huésped vegetal":
    "Los boletus son hongos micorrícicos: necesitan asociarse a las raíces de árboles compatibles (pinos, robles, castaños, hayas o encinas). Sin árbol huésped compatible no puede formarse micelio.",
  "Altitud":
    "La cota del terreno queda fuera del piso bioclimático óptimo de esta especie (demasiado fría en cumbres o demasiado cálida en cotas bajas).",
  "Cobertura dosel (FCC)":
    "Porcentaje de suelo cubierto por las copas. Si el bosque es muy abierto, el suelo se seca rápido; si es demasiado cerrado, las copas interceptan la lluvia ligera.",
  "pH suelo":
    "Acidez del suelo. Los boletus prefieren sustratos silíceos ácidos (pH 4,5–6,0); suelos calizos o alcalinos limitan su micelio.",
  "Humedad edáfica":
    "Agua retenida en los primeros centímetros del mantillo. Sin humedad suficiente tras las lluvias, el micelio permanece en latencia.",
  "Temperatura suelo":
    "Temperatura superficial de la tierra. Por debajo de 5 °C el micelio se detiene por frío o helada; por encima de 24–26 °C se frena por calor.",
  "Lluvia acumulada (25 días)":
    "Precipitación acumulada ponderada de las últimas 3–4 semanas. Hacen falta lluvias previas suficientes para activar la brotación.",
  "Lluvia antecedente (API)":
    "Precipitación acumulada ponderada de las últimas 3–4 semanas. Hacen falta lluvias previas suficientes para activar la brotación.",
  "Lluvia de las últimas semanas":
    "Lluvia caída en el último mes y medio (níscalo) o en el último mes (seta de cardo). Cuanta más, mejor: estas especies no salen peor por un otoño muy lluvioso.",
  "Temperatura de las últimas semanas":
    "Temperatura media de los últimos 20 días. Estas especies salen mejor con unos 11 °C de media; el frío intenso y el calor las frenan.",
  "Últimos tres meses":
    "Compara la época del año y el tiempo de los últimos tres meses con los días en que se han encontrado boletus. Vale para toda la comarca: no dice qué ladera es mejor.",
  "Choque térmico":
    "Detonante biológico que combina un episodio de lluvia relevante hace 10–20 días con un posterior enfriamiento suave sin heladas ni viento seco.",
};

const CAMERA_PRESETS = {
  guadarrama_lozoya: { center: [-3.82, 40.88], zoom: 11.4, pitch: 56, bearing: -18 },
  alto_guadarrama: { center: [-4.03, 40.775], inspectCenter: [-4.035, 40.752], zoom: 11.8, pitch: 58, bearing: 12 },
  sierra_rincon: { center: [-3.48, 41.06], zoom: 11.6, pitch: 56, bearing: -10 },
  sierra_oeste: { center: [-4.375, 40.30], zoom: 11.5, pitch: 52, bearing: 8 },
  soria_pinar_grande: { center: [-2.88, 41.825], zoom: 11.3, pitch: 54, bearing: -12 },
  soria_urbion: { center: [-2.82, 41.98], zoom: 11.3, pitch: 58, bearing: -15 },
  segovia_montes: { center: [-4.08, 40.89], zoom: 11.4, pitch: 56, bearing: 14 },
  avila_gredos: { center: [-4.68, 40.365], inspectCenter: [-4.69642, 40.37591], zoom: 11.3, pitch: 55, bearing: 10 },
  cantalojas_galve: { center: [-3.175, 41.205], zoom: 11.4, pitch: 56, bearing: -12 },
  burgos_pinares: { center: [-3.065, 42.01], zoom: 11.2, pitch: 56, bearing: -12 },
  rioja_cameros: { center: [-2.69, 42.12], zoom: 11.0, pitch: 56, bearing: -12 },
};

const PROVINCE_CONFIG = {
  madrid: {
    label: "Madrid",
    subtitle: "Valle del Lozoya · Alto Guadarrama · Sierra del Rincón · Sierra Oeste",
    coords: "40°52′48″N · 03°49′12″W",
    drift: { pos: "32% 38%", x0: "-3.6%", y0: "-2.4%", x1: "3.4%", y1: "2.2%" },
    zones: ["guadarrama_lozoya", "alto_guadarrama", "sierra_rincon", "sierra_oeste"],
    tileBounds: [-4.54, 40.20, -3.34, 41.16],
    bounds: [[-5.10, 39.85], [-2.90, 41.55]],
  },
  soria: {
    label: "Soria",
    subtitle: "Pinar Grande · Pinares de Urbión",
    coords: "41°49′30″N · 02°52′48″W",
    drift: { pos: "64% 30%", x0: "3.8%", y0: "-2.8%", x1: "-3.2%", y1: "2.6%" },
    zones: ["soria_pinar_grande", "soria_urbion"],
    tileBounds: [-3.06, 41.71, -2.64, 42.09],
    bounds: [[-3.75, 41.28], [-1.98, 42.52]],
  },
  segovia: {
    label: "Segovia",
    subtitle: "Montes de Segovia y Valsaín",
    coords: "40°53′24″N · 04°04′48″W",
    drift: { pos: "46% 56%", x0: "-3.2%", y0: "2.8%", x1: "3.6%", y1: "-2.2%" },
    zones: ["segovia_montes"],
    tileBounds: [-4.26, 40.80, -3.91, 40.99],
    bounds: [[-4.95, 40.42], [-3.22, 41.40]],
  },
  avila: {
    label: "Ávila",
    subtitle: "Sierra de Gredos · El Tiemblo",
    coords: "40°21′54″N · 04°40′48″W",
    drift: { pos: "26% 64%", x0: "3.4%", y0: "2.6%", x1: "-3.6%", y1: "-2.4%" },
    zones: ["avila_gredos"],
    tileBounds: [-4.89, 40.25, -4.47, 40.48],
    bounds: [[-5.55, 39.85], [-3.85, 40.88]],
  },
  guadalajara: {
    label: "Guadalajara",
    subtitle: "Cantalojas · Galve de Sorbe · Condemios",
    coords: "41°12′18″N · 03°10′30″W",
    drift: { pos: "44% 46%", x0: "3.2%", y0: "-2.6%", x1: "-3.4%", y1: "2.4%" },
    zones: ["cantalojas_galve"],
    tileBounds: [-3.31, 41.13, -3.04, 41.28],
    bounds: [[-3.95, 40.75], [-2.40, 41.68]],
  },
  burgos: {
    label: "Burgos",
    subtitle: "Quintanar · Canicosa · Vilviestre · Neila",
    coords: "42°00′36″N · 03°03′54″W",
    drift: { pos: "56% 34%", x0: "-3.4%", y0: "-2.4%", x1: "3.2%", y1: "2.6%" },
    zones: ["burgos_pinares"],
    tileBounds: [-3.18, 41.89, -2.95, 42.13],
    bounds: [[-3.85, 41.50], [-2.30, 42.52]],
  },
  rioja: {
    label: "La Rioja",
    subtitle: "Villoslada · Lumbreras · Ortigosa · El Rasillo · Nieva · Viniegra",
    coords: "42°07′12″N · 02°41′24″W",
    drift: { pos: "62% 28%", x0: "3.2%", y0: "-2.4%", x1: "-3.4%", y1: "2.6%" },
    zones: ["rioja_cameros"],
    tileBounds: [-2.88, 41.98, -2.50, 42.27],
    bounds: [[-3.45, 41.60], [-1.95, 42.65]],
  },
};

const provinceGeoCache = {};
let provinceLoadSeq = 0;
let provinceTransitionSeq = 0;
let isRunningProvinceTransition = false;
let activeRasterProvinceKey = null;
let isMapStyleReady = false;

function isMapReadyForStyleOps() {
  return Boolean(
    typeof map !== "undefined" &&
    map &&
    (isMapStyleReady || (map.getStyle && map.getStyle() && map.getLayer && map.getLayer("focus-mask-fill")))
  );
}

function dismissProvinceTransition() {
  const ov = document.getElementById("provinceTransitionOverlay");
  if (!ov) return;
  ov.classList.remove("active");
  ov.setAttribute("aria-hidden", "true");
}

function getProvinceTileBounds(provKey) {
  const key = (provKey === "all" || PROVINCE_CONFIG[provKey]) ? provKey : getActiveProvinceKey();
  return (key !== "all" && PROVINCE_CONFIG[key] && PROVINCE_CONFIG[key].tileBounds)
    ? PROVINCE_CONFIG[key].tileBounds
    : STUDY_BOUNDS;
}

function buildTerrainTileUrl(provKey) {
  const key = (provKey === "all" || PROVINCE_CONFIG[provKey]) ? provKey : getActiveProvinceKey();
  const base = `${window.location.origin}/tiles/terrain/{z}/{x}/{y}.png?v=20261219`;
  if (key !== "all" && PROVINCE_CONFIG[key]) {
    return `${base}&zones=${encodeURIComponent(PROVINCE_CONFIG[key].zones.join(","))}`;
  }
  return base;
}

function scopeRasterSourcesToProvince(provKey) {
  if (!isMapReadyForStyleOps()) return;
  const key = (provKey === "all" || PROVINCE_CONFIG[provKey]) ? provKey : getActiveProvinceKey();
  if (activeRasterProvinceKey === key) return;
  activeRasterProvinceKey = key;

  const st = getState();
  const tb = getProvinceTileBounds(key);
  const beforeLayer = map.getLayer("focus-mask-fill") ? "focus-mask-fill" : undefined;
  const inReportMode = Boolean(typeof mapShellEl !== "undefined" && mapShellEl && mapShellEl.classList.contains("report-mode-active"));

  try {
    map.setTerrain(null);
  } catch (_) {}

  // Remove old raster/DEM layers & sources to immediately purge previous province GPU textures & tile cache
  ["roads-layer", "boletus-layer", "dem-hillshade", "opentopo-layer", "pnoa-layer", "sat-layer"].forEach((lid) => {
    if (map.getLayer(lid)) map.removeLayer(lid);
  });
  ["esri-roads", "boletus-overlay", "local-dem", "opentopo", "pnoa-ortho", "esri-sat"].forEach((sid) => {
    if (map.getSource(sid)) map.removeSource(sid);
  });

  // Re-add raster & DEM sources tightly bounded to ONLY the active province so zero off-province tiles are ever fetched
  map.addSource("local-dem", {
    type: "raster-dem",
    tiles: [buildTerrainTileUrl(key)],
    tileSize: 256,
    encoding: "mapbox",
    bounds: tb,
    minzoom: 6,
    maxzoom: 13,
  });
  map.addSource("esri-sat", {
    type: "raster",
    tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"],
    tileSize: 256,
    maxzoom: 17,
    bounds: tb,
    attribution: "Satélite © Esri, Maxar, Earthstar Geographics",
  });
  map.addSource("pnoa-ortho", {
    type: "raster",
    tiles: [
      "https://www.ign.es/wmts/pnoa-ma?request=GetTile&service=WMTS&VERSION=1.0.0&Layer=OI.OrthoimageCoverage&Style=default&Format=image/jpeg&TileMatrixSet=GoogleMapsCompatible&TileMatrix={z}&Row={y}&Col={x}",
    ],
    tileSize: 256,
    maxzoom: 19,
    bounds: tb,
    attribution: "Ortofoto PNOA © IGN España",
  });
  map.addSource("opentopo", {
    type: "raster",
    tiles: ["https://tile.opentopomap.org/{z}/{x}/{y}.png"],
    tileSize: 256,
    maxzoom: 15,
    bounds: tb,
    attribution: "© OpenTopoMap (CC-BY-SA)",
  });
  const nextOverlayUrl = buildLayerTileUrl(st, key);
  if (typeof lastOverlayTileUrl !== "undefined") {
    lastOverlayTileUrl = nextOverlayUrl;
  }
  map.addSource("boletus-overlay", {
    type: "raster",
    tiles: [nextOverlayUrl],
    tileSize: 256,
    bounds: tb,
    minzoom: 5,
    maxzoom: 13,
  });
  map.addSource("esri-roads", {
    type: "raster",
    tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}"],
    tileSize: 256,
    maxzoom: 17,
    bounds: tb,
    attribution: "Red viaria © Esri, HERE, Garmin, OpenStreetMap",
  });

  map.addLayer(
    {
      id: "sat-layer",
      type: "raster",
      source: "esri-sat",
      layout: { visibility: "visible" },
      paint: {
        "raster-saturation": 0.16,
        "raster-contrast": 0.12,
        "raster-brightness-min": 0.03,
        "raster-brightness-max": 0.96,
        "raster-fade-duration": 0,
      },
    },
    beforeLayer
  );
  map.addLayer(
    {
      id: "pnoa-layer",
      type: "raster",
      source: "pnoa-ortho",
      layout: { visibility: "none" },
      paint: { "raster-saturation": 0.18, "raster-contrast": 0.10, "raster-fade-duration": 0 },
    },
    beforeLayer
  );
  map.addLayer(
    {
      id: "opentopo-layer",
      type: "raster",
      source: "opentopo",
      layout: { visibility: "none" },
      paint: { "raster-fade-duration": 0 },
    },
    beforeLayer
  );
  map.addLayer(
    {
      id: "dem-hillshade",
      type: "hillshade",
      source: "local-dem",
      layout: { visibility: "none" },
      paint: {
        "hillshade-shadow-color": "#0a1614",
        "hillshade-highlight-color": "#fff7e8",
        "hillshade-accent-color": "#263630",
        "hillshade-illumination-direction": 315,
        "hillshade-illumination-anchor": "map",
        "hillshade-exaggeration": 0.65,
      },
    },
    beforeLayer
  );
  map.addLayer(
    {
      id: "boletus-layer",
      type: "raster",
      source: "boletus-overlay",
      paint: { "raster-opacity": st.opacity, "raster-resampling": "linear", "raster-fade-duration": 120 },
    },
    beforeLayer
  );
  map.addLayer(
    {
      id: "roads-layer",
      type: "raster",
      source: "esri-roads",
      layout: { visibility: st.showRoadsParkings ? "visible" : "none" },
      paint: { "raster-opacity": 0.9, "raster-fade-duration": 0 },
    },
    beforeLayer
  );

  if (is3D && !inReportMode) {
    try {
      map.setTerrain({ source: "local-dem", exaggeration: 1.45 });
    } catch (_) {}
  }
  if (map.triggerRepaint) {
    map.triggerRepaint();
  }
}

function runProvinceTransition(provKey, onSwap) {
  const ov = document.getElementById("provinceTransitionOverlay");
  const key = (provKey === "all" || PROVINCE_CONFIG[provKey]) ? provKey : "madrid";
  if (!ov) {
    if (typeof map !== "undefined" && map) {
      if (map.stop) map.stop();
      map.setMaxBounds(null);
      try { map.setTerrain(null); } catch (_) {}
    }
    loadProvinceVectorData(key).then(() => {
      if (typeof onSwap === "function") onSwap();
      scopeRasterSourcesToProvince(key);
      applyBasemapVisibility(getState());
    });
    return;
  }

  const seq = ++provinceTransitionSeq;
  isRunningProvinceTransition = true;

  const cfg = PROVINCE_CONFIG[key];
  const titleEl = document.getElementById("provLoaderTitle");
  const subEl = document.getElementById("provLoaderSub");
  const coordsEl = document.getElementById("provLoaderCoords");
  const eyebrowEl = document.getElementById("provLoaderEyebrow");
  const mapEl = document.getElementById("provLoaderMap");
  const fillEl = document.getElementById("provLoaderFill");

  if (eyebrowEl) {
    eyebrowEl.textContent = key === "all"
      ? "Cargando mapa completo · 3D"
      : "Cargando cartografía · 3D";
  }
  if (titleEl) titleEl.textContent = cfg ? cfg.label : "Todas las provincias";
  if (subEl) subEl.textContent = cfg ? cfg.subtitle : "Madrid · Soria · Segovia · Ávila · Guadalajara · Burgos · La Rioja";
  if (coordsEl) coordsEl.textContent = cfg ? cfg.coords : "40°15′–42°16′N · Sistema Central e Ibérico";

  if (mapEl) {
    const d = (cfg && cfg.drift) || { pos: "50% 48%", x0: "-3.4%", y0: "-2.4%", x1: "3.4%", y1: "2.4%" };
    mapEl.style.setProperty("--bg-pos", d.pos);
    mapEl.style.setProperty("--pan-x0", d.x0);
    mapEl.style.setProperty("--pan-y0", d.y0);
    mapEl.style.setProperty("--pan-x1", d.x1);
    mapEl.style.setProperty("--pan-y1", d.y1);
  }

  // Restart CSS animations cleanly for consecutive province switches
  ov.classList.remove("active");
  if (mapEl) {
    mapEl.style.animation = "none";
    void mapEl.offsetWidth;
    mapEl.style.animation = "";
  }
  if (fillEl) {
    fillEl.style.animation = "none";
    void fillEl.offsetWidth;
    fillEl.style.animation = "";
  }

  ov.setAttribute("aria-hidden", "false");
  ov.classList.add("active");

  // Stop any active camera animation and release maxBounds immediately so jumping to a distant province is never clamped
  if (typeof map !== "undefined" && map) {
    if (map.stop) map.stop();
    if (map.setMaxBounds) map.setMaxBounds(null);
  }

  const reducedMotion = Boolean(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const dataPromise = loadProvinceVectorData(key);
  const fadeInPromise = new Promise((res) => setTimeout(res, reducedMotion ? 20 : 210));
  const minDisplayPromise = new Promise((res) => setTimeout(res, reducedMotion ? 160 : 900));

  // Wait for BOTH fade-in AND focus-mask/vector data, then jump camera with terrain disabled BEFORE rescoping DEM/rasters
  const swapPromise = Promise.all([dataPromise, fadeInPromise]).then(() => {
    if (seq !== provinceTransitionSeq) return;
    if (typeof map !== "undefined" && map) {
      if (map.stop) map.stop();
      if (map.setMaxBounds) map.setMaxBounds(null);
      try { map.setTerrain(null); } catch (_) {}
    }
    if (typeof onSwap === "function") onSwap();
    scopeRasterSourcesToProvince(key);
    applyBasemapVisibility(getState());
    // Safety net: ensure camera actually landed inside target province bounds after terrain + maxBounds re-apply
    if (cfg && typeof map !== "undefined" && map && map.getCenter) {
      const c = map.getCenter();
      const [[minLng, minLat], [maxLng, maxLat]] = cfg.bounds;
      if (c.lng < minLng || c.lng > maxLng || c.lat < minLat || c.lat > maxLat) {
        const fallbackPreset = CAMERA_PRESETS[cfg.zones[0]];
        if (fallbackPreset) {
          map.jumpTo({
            center: fallbackPreset.center,
            zoom: fallbackPreset.zoom,
            pitch: is3D ? fallbackPreset.pitch : 0,
            bearing: is3D ? fallbackPreset.bearing : 0,
          });
        }
      }
      if (map.triggerRepaint) map.triggerRepaint();
    }
    if (typeof map !== "undefined" && map && map.once) {
      return new Promise((res) => {
        let settled = false;
        const done = () => {
          if (settled) return;
          settled = true;
          res();
        };
        map.once("idle", done);
        setTimeout(done, 1500);
      });
    }
  });

  Promise.all([minDisplayPromise, swapPromise]).finally(() => {
    if (seq !== provinceTransitionSeq) return;
    isRunningProvinceTransition = false;
    dismissProvinceTransition();
  });
}

function getProvinceForZone(zoneId) {
  let targetId = zoneId;
  if (targetId && !CAMERA_PRESETS[targetId] && typeof getCustomZoneById === "function") {
    const cz = getCustomZoneById(targetId);
    if (cz && cz.base_zone_id) targetId = cz.base_zone_id;
  }
  for (const [provKey, cfg] of Object.entries(PROVINCE_CONFIG)) {
    if (cfg.zones.includes(targetId)) return provKey;
  }
  return "madrid";
}

function getProvinceForCoords(lon, lat) {
  let bestKey = "madrid";
  let bestDist = Infinity;
  for (const [zoneId, preset] of Object.entries(CAMERA_PRESETS)) {
    const dx = lon - preset.center[0];
    const dy = lat - preset.center[1];
    const d2 = dx * dx + dy * dy;
    if (d2 < bestDist) {
      bestDist = d2;
      bestKey = getProvinceForZone(zoneId);
    }
  }
  return bestKey;
}

function getActiveProvinceKey() {
  const el = document.getElementById("provinceSelect");
  const val = el ? el.value : "madrid";
  return (val === "all" || PROVINCE_CONFIG[val]) ? val : "madrid";
}

function getActiveProvinceBounds() {
  const key = getActiveProvinceKey();
  return (key !== "all" && PROVINCE_CONFIG[key]) ? PROVINCE_CONFIG[key].bounds : STUDY_MAX_BOUNDS;
}

function getFilteredLandmarksFc(provKey) {
  const showAll = !provKey || provKey === "all" || !PROVINCE_CONFIG[provKey];
  if (showAll) return MADRID_LANDMARKS;
  const allowed = new Set(PROVINCE_CONFIG[provKey].zones);
  return {
    type: "FeatureCollection",
    features: MADRID_LANDMARKS.features.filter((f) => allowed.has((f.properties || {}).zone_id)),
  };
}

function filterZoneDropdownByProvince(provKey) {
  const showAll = !provKey || provKey === "all" || !PROVINCE_CONFIG[provKey];
  document.querySelectorAll("#zoneDropdownMenu .zone-dd-section-lbl[data-province]").forEach((el) => {
    el.hidden = !showAll && el.dataset.province !== provKey;
  });
  document.querySelectorAll("#zoneDropdownMenu .zone-dd-item[data-province]").forEach((el) => {
    el.hidden = !showAll && el.dataset.province !== provKey;
  });
}

const MADRID_LANDMARKS = {
  type: "FeatureCollection",
  features: [
    // Valle del Lozoya - Morcuera - Canencia (lon -3.94..-3.70, lat 40.81..40.95)
    { type: "Feature", properties: { name: "Miraflores de la Sierra", kind: "town", zone_id: "guadarrama_lozoya" }, geometry: { type: "Point", coordinates: [-3.768, 40.813] } },
    { type: "Feature", properties: { name: "Rascafría (1.163 m)", kind: "town", zone_id: "guadarrama_lozoya" }, geometry: { type: "Point", coordinates: [-3.880, 40.904] } },
    { type: "Feature", properties: { name: "Lozoya", kind: "town", zone_id: "guadarrama_lozoya" }, geometry: { type: "Point", coordinates: [-3.791, 40.948] } },
    { type: "Feature", properties: { name: "Pto. Morcuera (1.796 m)", kind: "pass", zone_id: "guadarrama_lozoya" }, geometry: { type: "Point", coordinates: [-3.831, 40.829] } },
    { type: "Feature", properties: { name: "Pto. Canencia (1.524 m)", kind: "pass", zone_id: "guadarrama_lozoya" }, geometry: { type: "Point", coordinates: [-3.767, 40.869] } },
    // Alto Guadarrama (lon -4.12..-3.94, lat 40.73..40.82)
    { type: "Feature", properties: { name: "Cercedilla", kind: "town", zone_id: "alto_guadarrama" }, geometry: { type: "Point", coordinates: [-4.056, 40.741] } },
    { type: "Feature", properties: { name: "Pto. Navacerrada (1.858 m)", kind: "pass", zone_id: "alto_guadarrama" }, geometry: { type: "Point", coordinates: [-4.003, 40.789] } },
    { type: "Feature", properties: { name: "Pto. Fuenfría (1.796 m)", kind: "pass", zone_id: "alto_guadarrama" }, geometry: { type: "Point", coordinates: [-4.060, 40.797] } },
    // Sierra del Rincón (lon -3.58..-3.38, lat 40.99..41.13)
    { type: "Feature", properties: { name: "Montejo de la Sierra", kind: "town", zone_id: "sierra_rincon" }, geometry: { type: "Point", coordinates: [-3.530, 41.059] } },
    { type: "Feature", properties: { name: "Puebla de la Sierra", kind: "town", zone_id: "sierra_rincon" }, geometry: { type: "Point", coordinates: [-3.445, 41.013] } },
    // Sierra Oeste (lon -4.50..-4.25, lat 40.23..40.37)
    { type: "Feature", properties: { name: "Cenicientos", kind: "town", zone_id: "sierra_oeste" }, geometry: { type: "Point", coordinates: [-4.467, 40.264] } },
    { type: "Feature", properties: { name: "Rozas de Puerto Real", kind: "town", zone_id: "sierra_oeste" }, geometry: { type: "Point", coordinates: [-4.491, 40.310] } },
    // Pinar Grande - Montes de Soria (lon -3.02..-2.74, lat 41.74..41.91)
    { type: "Feature", properties: { name: "Navaleno", kind: "town", zone_id: "soria_pinar_grande" }, geometry: { type: "Point", coordinates: [-3.005, 41.838] } },
    { type: "Feature", properties: { name: "Cabrejas del Pinar", kind: "town", zone_id: "soria_pinar_grande" }, geometry: { type: "Point", coordinates: [-2.849, 41.797] } },
    { type: "Feature", properties: { name: "Abejar", kind: "town", zone_id: "soria_pinar_grande" }, geometry: { type: "Point", coordinates: [-2.785, 41.808] } },
    // Pinares de Urbión (lon -2.96..-2.68, lat 41.90..42.06)
    { type: "Feature", properties: { name: "Vinuesa", kind: "town", zone_id: "soria_urbion" }, geometry: { type: "Point", coordinates: [-2.762, 41.912] } },
    { type: "Feature", properties: { name: "Covaleda", kind: "town", zone_id: "soria_urbion" }, geometry: { type: "Point", coordinates: [-2.882, 41.933] } },
    { type: "Feature", properties: { name: "Duruelo de la Sierra", kind: "town", zone_id: "soria_urbion" }, geometry: { type: "Point", coordinates: [-2.931, 41.956] } },
    // Montes de Segovia y Valsaín (lon -4.22..-3.945, lat 40.825..40.96)
    { type: "Feature", properties: { name: "Valsaín", kind: "town", zone_id: "segovia_montes" }, geometry: { type: "Point", coordinates: [-4.027, 40.875] } },
    { type: "Feature", properties: { name: "La Granja de San Ildefonso", kind: "town", zone_id: "segovia_montes" }, geometry: { type: "Point", coordinates: [-4.006, 40.901] } },
    { type: "Feature", properties: { name: "Revenga", kind: "town", zone_id: "segovia_montes" }, geometry: { type: "Point", coordinates: [-4.057, 40.879] } },
    // Sierra de Gredos - El Tiemblo (Ávila) (lon -4.85..-4.51, lat 40.28..40.45)
    { type: "Feature", properties: { name: "El Tiemblo", kind: "town", zone_id: "avila_gredos" }, geometry: { type: "Point", coordinates: [-4.515, 40.413] } },
    { type: "Feature", properties: { name: "Navaluenga", kind: "town", zone_id: "avila_gredos" }, geometry: { type: "Point", coordinates: [-4.706, 40.411] } },
    { type: "Feature", properties: { name: "Burgohondo", kind: "town", zone_id: "avila_gredos" }, geometry: { type: "Point", coordinates: [-4.787, 40.413] } },
    // Cantalojas - Galve de Sorbe (lon -3.30..-3.05, lat 41.14..41.27)
    { type: "Feature", properties: { name: "Cantalojas", kind: "town", zone_id: "cantalojas_galve" }, geometry: { type: "Point", coordinates: [-3.247, 41.235] } },
    { type: "Feature", properties: { name: "Galve de Sorbe", kind: "town", zone_id: "cantalojas_galve" }, geometry: { type: "Point", coordinates: [-3.183, 41.224] } },
    { type: "Feature", properties: { name: "Condemios de Arriba", kind: "town", zone_id: "cantalojas_galve" }, geometry: { type: "Point", coordinates: [-3.125, 41.216] } },
    { type: "Feature", properties: { name: "Campisábalos", kind: "town", zone_id: "cantalojas_galve" }, geometry: { type: "Point", coordinates: [-3.145, 41.267] } },
    { type: "Feature", properties: { name: "Albendiego", kind: "town", zone_id: "cantalojas_galve" }, geometry: { type: "Point", coordinates: [-3.052, 41.227] } },
    // Pinares de Burgos (lon -3.17..-2.96, lat 41.90..42.12)
    { type: "Feature", properties: { name: "Quintanar de la Sierra", kind: "town", zone_id: "burgos_pinares" }, geometry: { type: "Point", coordinates: [-3.041, 41.980] } },
    { type: "Feature", properties: { name: "Canicosa de la Sierra", kind: "town", zone_id: "burgos_pinares" }, geometry: { type: "Point", coordinates: [-3.041, 41.938] } },
    { type: "Feature", properties: { name: "Regumiel de la Sierra", kind: "town", zone_id: "burgos_pinares" }, geometry: { type: "Point", coordinates: [-2.985, 41.958] } },
    { type: "Feature", properties: { name: "Vilviestre del Pinar", kind: "town", zone_id: "burgos_pinares" }, geometry: { type: "Point", coordinates: [-3.085, 41.951] } },
    { type: "Feature", properties: { name: "Palacios de la Sierra", kind: "town", zone_id: "burgos_pinares" }, geometry: { type: "Point", coordinates: [-3.127, 41.964] } },
    { type: "Feature", properties: { name: "Neila", kind: "town", zone_id: "burgos_pinares" }, geometry: { type: "Point", coordinates: [-2.996, 42.060] } },
    { type: "Feature", properties: { name: "Huerta de Arriba", kind: "town", zone_id: "burgos_pinares" }, geometry: { type: "Point", coordinates: [-3.082, 42.117] } },
    // Sierra de Cameros (Cebollera, La Rioja)
    { type: "Feature", properties: { name: "Villoslada de Cameros", kind: "town", zone_id: "rioja_cameros" }, geometry: { type: "Point", coordinates: [-2.673, 42.114] } },
    { type: "Feature", properties: { name: "Lumbreras de Cameros", kind: "town", zone_id: "rioja_cameros" }, geometry: { type: "Point", coordinates: [-2.625, 42.104] } },
    { type: "Feature", properties: { name: "Ortigosa de Cameros", kind: "town", zone_id: "rioja_cameros" }, geometry: { type: "Point", coordinates: [-2.704, 42.175] } },
    { type: "Feature", properties: { name: "El Rasillo de Cameros", kind: "town", zone_id: "rioja_cameros" }, geometry: { type: "Point", coordinates: [-2.699, 42.194] } },
    { type: "Feature", properties: { name: "Nieva de Cameros", kind: "town", zone_id: "rioja_cameros" }, geometry: { type: "Point", coordinates: [-2.666, 42.218] } },
    { type: "Feature", properties: { name: "Viniegra de Arriba", kind: "town", zone_id: "rioja_cameros" }, geometry: { type: "Point", coordinates: [-2.833, 42.094] } },
  ],
};

let noticeTimer = null;
function showNotice(msg, isOk = false) {
  const el = document.getElementById("mapNotice");
  if (!el) return;
  el.textContent = msg;
  el.classList.toggle("ok", isOk);
  el.style.display = "block";
  if (noticeTimer) clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => {
    el.style.display = "none";
  }, isOk ? 3000 : 6000);
}

// A day of the week when nobody may gather there (in La Rioja, Mondays and Tuesdays). It stays until the day or the comarca changes.
function showClosedDay(closed) {
  const el = document.getElementById("closedDayNotice");
  if (!el) return;
  el.hidden = !closed;
  if (!closed) return;
  el.querySelector("[data-closed-text]").textContent = closed.text;
  const btn = el.querySelector("button");
  btn.textContent = `Ver el ${closed.next_open_text}`;
  btn.onclick = () => {
    const dateEl = document.getElementById("targetDate");
    dateEl.value = closed.next_open;
    dateEl.dispatchEvent(new Event("change", { bubbles: true }));
  };
}

function getTodayIso() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function addDaysIso(isoStr, offsetDays) {
  const base = isoStr || getTodayIso();
  const [y, m, d] = base.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + offsetDays));
  return `${dt.getUTCFullYear()}-${String(dt.getUTCMonth() + 1).padStart(2, "0")}-${String(dt.getUTCDate()).padStart(2, "0")}`;
}

let lastKnownTodayIso = getTodayIso();
const dateInputInit = document.getElementById("targetDate");
if (dateInputInit && !dateInputInit.value) {
  dateInputInit.value = lastKnownTodayIso;
}
forecastBaseDate = (dateInputInit && dateInputInit.value) || lastKnownTodayIso;

function syncRolloverDateIfNeeded() {
  const curToday = getTodayIso();
  if (curToday === lastKnownTodayIso) return;
  const prevToday = lastKnownTodayIso;
  lastKnownTodayIso = curToday;

  const dateEl = document.getElementById("targetDate");
  const scEl = document.getElementById("scenario");
  const isLive = !scEl || scEl.value === "live";
  const wasOnPrevToday = Boolean(dateEl && dateEl.value === prevToday);
  const fellBehindLiveWindow = Boolean(isLive && dateEl && daysFromToday(dateEl.value) < 0);

  if (dateEl && (wasOnPrevToday || fellBehindLiveWindow)) {
    dateEl.value = curToday;
    forecastBaseDate = curToday;
    appliedForecastOffset = 0;
    const fcSlider = document.getElementById("fcOffset");
    const fcDayLbl = document.getElementById("fcDayLabel");
    if (fcSlider) fcSlider.value = "0";
    if (fcDayLbl) fcDayLbl.textContent = "Hoy (+0d)";
    if (typeof refreshOverlay === "function") refreshOverlay();
    if (typeof refreshSummary === "function") refreshSummary();
    if (typeof refreshImprovingSectors === "function") refreshImprovingSectors();
    if (typeof refreshForecast === "function") refreshForecast();
  }
}

document.addEventListener("visibilitychange", () => {
  if (!document.hidden) syncRolloverDateIfNeeded();
});
window.addEventListener("focus", syncRolloverDateIfNeeded);
setInterval(syncRolloverDateIfNeeded, 300000);

const initUrlParams = new URLSearchParams(window.location.search);
const initZone = initUrlParams.get("zone");
const initSpecies = initUrlParams.get("species");
const initDate = initUrlParams.get("date");
const initScenario = initUrlParams.get("scenario");
const initLive = initUrlParams.get("live");
const initLayer = initUrlParams.get("layer");
const initBasemap = initUrlParams.get("basemap");
const initClean = initUrlParams.get("clean") === "1";
const initLon = parseFloat(initUrlParams.get("lon"));
const initLat = parseFloat(initUrlParams.get("lat"));
const initZoom = parseFloat(initUrlParams.get("zoom"));
const initFocus = initUrlParams.get("focus") === "1";
const initInspect = initUrlParams.get("inspect") === "1" || initFocus;
const hasInitCoords = Number.isFinite(initLon) && Number.isFinite(initLat);

if (initClean) {
  document.body.classList.add("studio-clean-preview");
}
if (initLayer) {
  const layerElInit = document.getElementById("overlayLayer");
  if (layerElInit && Array.from(layerElInit.options).some((o) => o.value === initLayer)) {
    layerElInit.value = initLayer;
  }
}
if (initBasemap) {
  const bmElInit = document.getElementById("basemap");
  if (bmElInit && Array.from(bmElInit.options).some((o) => o.value === initBasemap)) {
    bmElInit.value = initBasemap;
  }
}

let customZonesList = [];
let initCustomZoneApplied = false;
let zoneCreatorCenter = null;
let zoneCreatorPickMode = false;

const BASE_ZONE_DROPDOWN_LABELS = {
  guadarrama_lozoya: "Lozoya–Morcuera",
  alto_guadarrama: "Alto Guadarrama",
  sierra_rincon: "Sierra del Rincón",
  sierra_oeste: "Sierra Oeste",
  soria_pinar_grande: "Pinar Grande",
  soria_urbion: "Pinares de Urbión",
  segovia_montes: "Montes de Segovia",
  avila_gredos: "Gredos – Ávila",
  cantalojas_galve: "Cantalojas – Galve",
  burgos_pinares: "Pinares de Burgos",
  rioja_cameros: "Sierra de Cameros",
};

function updateZoneDropdownUi(zoneId) {
  const cz = typeof getCustomZoneById === "function" ? getCustomZoneById(zoneId) : null;
  const lbl = document.getElementById("zoneDropdownLabel");
  if (lbl) {
    lbl.textContent = (cz && cz.name) || BASE_ZONE_DROPDOWN_LABELS[zoneId] || zoneId || "Comarca";
  }
  const btn = document.getElementById("zoneDropdownBtn");
  if (btn) {
    btn.classList.toggle("is-fav-zone", Boolean(cz));
  }
  document.querySelectorAll("#zoneDropdownMenu .zone-dd-item").forEach((item) => {
    item.classList.toggle("active", item.dataset.preset === zoneId);
  });
}

if (initZone && CAMERA_PRESETS[initZone]) {
  const zEl = document.getElementById("zoneSelect");
  if (zEl) zEl.value = initZone;
  updateZoneDropdownUi(initZone);
}
{
  let initProvKey = "madrid";
  if (initZone && CAMERA_PRESETS[initZone]) {
    initProvKey = getProvinceForZone(initZone);
  } else if (hasInitCoords) {
    const inferred = getProvinceForCoords(initLon, initLat);
    const b = PROVINCE_CONFIG[inferred]?.bounds;
    const inside = b && initLon >= b[0][0] && initLon <= b[1][0] && initLat >= b[0][1] && initLat <= b[1][1];
    initProvKey = inside ? inferred : "all";
  }
  const provEl = document.getElementById("provinceSelect");
  if (provEl) provEl.value = initProvKey;
  filterZoneDropdownByProvince(initProvKey);
}
const STUDIO_HIST_YEAR_RANGES = { 2: "2024–2025", 5: "2021–2025", 10: "2016–2025" };
let studioHistYears = 10;

function syncHistYearsVisibility() {
  const scEl = document.getElementById("scenario");
  const grp = document.getElementById("histYearsGroup");
  const rngEl = document.getElementById("histYearsRange");
  const bar = document.getElementById("histYearsBar");
  const isHist = Boolean(scEl && scEl.value === "climatology");
  if (grp) grp.style.display = isHist ? "" : "none";
  if (rngEl) rngEl.textContent = STUDIO_HIST_YEAR_RANGES[studioHistYears] || "2016–2025";
  if (bar) {
    bar.querySelectorAll("button[data-hist-years]").forEach((btn) => {
      const yr = parseInt(btn.dataset.histYears, 10);
      btn.classList.toggle("is-active", yr === studioHistYears);
    });
  }
}

if (initScenario) {
  const scEl = document.getElementById("scenario");
  const normSc = String(initScenario).toLowerCase();
  if (normSc === "climatology_2y") {
    studioHistYears = 2;
    if (scEl) scEl.value = "climatology";
  } else if (normSc === "climatology_5y") {
    studioHistYears = 5;
    if (scEl) scEl.value = "climatology";
  } else if (normSc === "climatology_10y" || normSc === "climatology") {
    studioHistYears = 10;
    if (scEl) scEl.value = "climatology";
  } else if (scEl && Array.from(scEl.options).some((opt) => opt.value === initScenario)) {
    scEl.value = initScenario;
  }
} else if (initLive === "1") {
  const scEl = document.getElementById("scenario");
  if (scEl && Array.from(scEl.options).some((opt) => opt.value === "live")) {
    scEl.value = "live";
  }
} else if (initLive === "0") {
  const scEl = document.getElementById("scenario");
  if (scEl) scEl.value = "climatology";
}
syncHistYearsVisibility();
if (initSpecies && DEFAULT_SPECIES_INFO[initSpecies]) {
  const spEl = document.getElementById("species");
  if (spEl) spEl.value = initSpecies;
}
let autoSwitchedToClimatology = false;

function daysFromToday(isoDateStr) {
  if (!isoDateStr || !/^\d{4}-\d{2}-\d{2}$/.test(isoDateStr)) return 0;
  const todayIso = getTodayIso();
  return Math.round(
    (new Date(`${isoDateStr}T12:00:00Z`) - new Date(`${todayIso}T12:00:00Z`)) / 86400000
  );
}

function isLiveTenDayWindowActive(st) {
  const state = st || getState();
  if (state.live !== "true") return false;
  const diff = daysFromToday(state.date);
  return diff >= 0 && diff <= 10;
}

function syncForecastAndImprovingVisibility(st) {
  const fcSec = document.getElementById("forecastSection");
  const fcProContent = document.getElementById("forecastProContent");
  const fcProGate = document.getElementById("forecastProGateCard");
  const impSec = document.getElementById("improvingSection");
  const freeMode = isFreePlan();

  if (freeMode) {
    if (fcSec) fcSec.style.display = "";
    if (fcProContent) fcProContent.style.display = "none";
    if (fcProGate) fcProGate.hidden = false;
    if (impSec) impSec.style.display = "none";
    if (typeof map !== "undefined" && map && map.getSource) {
      const impSrc = map.getSource("improving-spots");
      if (impSrc) impSrc.setData({ type: "FeatureCollection", features: [] });
    }
    if (typeof map !== "undefined" && map && map.getLayer && map.getLayer("improving-halo")) {
      map.setLayoutProperty("improving-halo", "visibility", "none");
      if (map.getLayer("improving-core")) map.setLayoutProperty("improving-core", "visibility", "none");
    }
    return false;
  }

  if (fcProGate) fcProGate.hidden = true;
  if (fcProContent) fcProContent.style.display = "";

  const active = isLiveTenDayWindowActive(st);
  if (fcSec) fcSec.style.display = active ? "" : "none";
  if (impSec) impSec.style.display = active ? "" : "none";
  if (!active && typeof map !== "undefined" && map && map.getSource) {
    const impSrc = map.getSource("improving-spots");
    if (impSrc) impSrc.setData({ type: "FeatureCollection", features: [] });
  }
  return active;
}

function enforceFreeDateScenario(chosenDate, opts = {}) {
  if (!isFreePlan()) return false;
  const diff = daysFromToday(chosenDate || getTodayIso());
  const scEl = document.getElementById("scenario");
  if (!scEl) return false;
  if (diff !== 0) {
    if (scEl.value === "live") {
      scEl.value = "climatology";
      autoSwitchedToClimatology = true;
      syncHistYearsVisibility();
      if (opts.notify !== false) {
        showNotice("Plan Gratis: previsión en tiempo real para hoy; el resto de días se calcula con la serie histórica climatológica.", false);
      }
      return true;
    }
    return false;
  }
  if (autoSwitchedToClimatology && scEl.value === "climatology") {
    scEl.value = "live";
    autoSwitchedToClimatology = false;
    syncHistYearsVisibility();
    return true;
  }
  return false;
}

function applyStudioPlanGating(opts = {}) {
  const freeMode = isFreePlan();
  let changed = false;

  const layerEl = document.getElementById("overlayLayer");
  if (layerEl) {
    Array.from(layerEl.options).forEach((opt) => {
      if (!opt.dataset.baseLabel) opt.dataset.baseLabel = opt.textContent;
      if (opt.value !== "suitability") {
        opt.textContent = freeMode ? `${opt.dataset.baseLabel} [Pro]` : opt.dataset.baseLabel;
      } else {
        opt.textContent = opt.dataset.baseLabel;
      }
    });
    if (freeMode && layerEl.value !== "suitability") {
      layerEl.value = "suitability";
      if (typeof syncSolarHourVisibility === "function") syncSolarHourVisibility();
      if (typeof renderActiveLayerLegend === "function") renderActiveLayerLegend("suitability");
      changed = true;
    }
  }

  const dateEl = document.getElementById("targetDate");
  const chosenDate = (dateEl && dateEl.value) || getTodayIso();
  if (enforceFreeDateScenario(chosenDate, { notify: Boolean(opts.notify) })) {
    changed = true;
  }

  const showImpEl = document.getElementById("showImproving");
  if (showImpEl) {
    showImpEl.disabled = freeMode;
  }

  const stNow = getState();
  syncForecastAndImprovingVisibility(stNow);
  if (isMapReadyForStyleOps()) {
    applyBasemapVisibility(stNow);
    if (changed && typeof refreshOverlay === "function") {
      refreshOverlay({ fromForecastSlider: false });
    } else if (!freeMode && opts.planChanged) {
      if (typeof refreshForecast === "function") refreshForecast();
      if (typeof refreshImprovingSectors === "function") refreshImprovingSectors();
    }
  }
  applyRecDrawerPlanGate();
}

function updateSharePointButton() {
  const btn = document.getElementById("sharePointBtn");
  if (!btn) return;
  btn.disabled = !lastInspectedPoint;
}

async function copyTextFallback(text) {
  if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (_) {}
  }
  try {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    document.body.removeChild(ta);
    return ok;
  } catch (_) {
    return false;
  }
}

async function shareCurrentPoint() {
  if (!lastInspectedPoint) return;
  const pt = lastInspectedPoint;
  const qs = new URLSearchParams({
    lat: Number(pt.lat).toFixed(5),
    lon: Number(pt.lon).toFixed(5),
    species: pt.species || "edulis",
    date: pt.date || getTodayIso(),
  });
  if (pt.zoneId) qs.set("zone", pt.zoneId);
  const shareUrl = `https://boletaria.es/studio?${qs.toString()}`;
  const scorePart = (!pt.isProhibited && pt.suitabilityPct != null)
    ? ` · ${pt.suitabilityPct}% potencial`
    : (pt.isProhibited ? " · Zona protegida (prohibido recolectar)" : "");
  const shareText = `Boletaria Studio · ${pt.speciesName || "Boletus"}${scorePart} (${pt.date})`;

  if (navigator.share && /Mobi|Android|iPhone|iPad/i.test(navigator.userAgent || "")) {
    try {
      await navigator.share({ title: "Boletaria Studio", text: shareText, url: shareUrl });
      showNotice("Enlace del punto copiado para compartir", true);
      return;
    } catch (err) {
      if (err && err.name === "AbortError") return;
    }
  }
  const copied = await copyTextFallback(shareUrl);
  if (copied) {
    showNotice("Enlace del punto copiado para compartir", true);
  } else {
    showNotice("No se pudo copiar el enlace del punto.", false);
  }
}

if (initDate && /^\d{4}-\d{2}-\d{2}$/.test(initDate)) {
  if (dateInputInit) dateInputInit.value = initDate;
  const todayIso = getTodayIso();
  const diffDays = daysFromToday(initDate);
  const fcSlider = document.getElementById("fcOffset");
  const fcDayLbl = document.getElementById("fcDayLabel");
  const scElInit = document.getElementById("scenario");
  if (diffDays > 10 && scElInit && scElInit.value === "live") {
    scElInit.value = "climatology";
    autoSwitchedToClimatology = true;
    syncHistYearsVisibility();
  }
  if ((!scElInit || scElInit.value === "live") && diffDays >= 0 && diffDays <= 10) {
    forecastBaseDate = todayIso;
    if (fcSlider) fcSlider.value = String(diffDays);
    appliedForecastOffset = diffDays;
    if (fcDayLbl) fcDayLbl.textContent = diffDays === 0 ? "Hoy (+0d)" : `+${diffDays}d (${initDate})`;
  } else {
    forecastBaseDate = initDate;
    if (fcSlider) fcSlider.value = "0";
    appliedForecastOffset = 0;
    if (fcDayLbl) fcDayLbl.textContent = initDate;
  }
}

function getState() {
  const scenarioVal = document.getElementById("scenario").value;
  const effectiveScenario =
    scenarioVal === "live"
      ? "climatology"
      : (scenarioVal === "climatology" ? `climatology_${studioHistYears}y` : scenarioVal);
  return {
    zone: document.getElementById("zoneSelect").value,
    species: document.getElementById("species").value,
    scenario: effectiveScenario,
    live: scenarioVal === "live" ? "true" : "false",
    date: document.getElementById("targetDate").value || getTodayIso(),
    hour: document.getElementById("hourSolar").value,
    layer: document.getElementById("overlayLayer").value,
    basemap: document.getElementById("basemap").value,
    opacity: parseFloat(document.getElementById("opacity").value),
    focusZonesOnly: document.getElementById("focusZonesOnly") ? document.getElementById("focusZonesOnly").checked : true,
    showZones: document.getElementById("showZones") ? document.getElementById("showZones").checked : true,
    showCotos: document.getElementById("showCotos") ? document.getElementById("showCotos").checked : false,
    showContours: document.getElementById("showContours") ? document.getElementById("showContours").checked : true,
    showRoadsParkings: document.getElementById("showRoadsParkings") ? document.getElementById("showRoadsParkings").checked : true,
    showLandmarks: document.getElementById("showLandmarks").checked,
    showImproving: document.getElementById("showImproving").checked,
    showFindings: document.getElementById("showFindings").checked,
    hideProhibited: document.getElementById("hideProhibited").checked ? "true" : "false",
  };
}

let personalVersion = "";

function buildLayerTileUrl(st, provKeyOverride) {
  const qs = new URLSearchParams({
    species: st.species,
    date: st.date,
    scenario: st.scenario,
    hour: st.hour,
    live: st.live,
    hide_prohibited: st.hideProhibited,
    _v: String(overlayRev),
  });
  if (forecastBaseDate) {
    qs.set("base_date", forecastBaseDate);
  }
  // Ask for the map adjusted to your own findings. Without this tag, the server draws the shared one
  if (personalVersion && (st.layer === "suitability" || st.layer === "static_habitat")) {
    qs.set("pm", personalVersion);
  }
  const provKey = provKeyOverride || getActiveProvinceKey();
  if (provKey !== "all" && PROVINCE_CONFIG[provKey]) {
    qs.set("zones", PROVINCE_CONFIG[provKey].zones.join(","));
  }
  return `${window.location.origin}/tiles/layer/${st.layer}/{z}/{x}/{y}.png?${qs.toString()}`;
}

if (typeof maplibregl === "undefined") {
  showNotice("Error: No se pudo cargar MapLibre GL JS desde CDN. Verifica tu conexión o recarga la página.");
  throw new Error("MapLibre GL JS not loaded");
}

const STUDY_BOUNDS = [-5.05, 40.10, -2.48, 42.28];
const STUDY_MAX_BOUNDS = [[-5.35, 39.90], [-2.10, 42.58]];
const INIT_PROVINCE_KEY = getActiveProvinceKey();
const INIT_TILE_BOUNDS = getProvinceTileBounds(INIT_PROVINCE_KEY);
activeRasterProvinceKey = INIT_PROVINCE_KEY;

const initMapPreset = (initZone && CAMERA_PRESETS[initZone]) ? CAMERA_PRESETS[initZone] : null;
const map = new maplibregl.Map({
  container: "map",
  center: hasInitCoords ? [initLon, initLat] : (initMapPreset ? initMapPreset.center : CENTER),
  zoom: hasInitCoords ? (Number.isFinite(initZoom) ? initZoom : 13.8) : (initMapPreset ? initMapPreset.zoom : 11.4),
  minZoom: 7.2,
  maxZoom: 18.5,
  maxBounds: getActiveProvinceBounds(),
  pitch: initMapPreset ? initMapPreset.pitch : 56,
  bearing: initMapPreset ? initMapPreset.bearing : -18,
  maxPitch: 78,
  pixelRatio: Math.min(window.devicePixelRatio || 1, 1.5),
  maxTileCacheSize: 120,
  attributionControl: false,
  style: {
    version: 8,
    sources: {
      "local-dem": {
        type: "raster-dem",
        tiles: [buildTerrainTileUrl(INIT_PROVINCE_KEY)],
        tileSize: 256,
        encoding: "mapbox",
        bounds: INIT_TILE_BOUNDS,
        minzoom: 6,
        maxzoom: 13,
      },
      "esri-sat": {
        type: "raster",
        tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"],
        tileSize: 256,
        maxzoom: 17,
        bounds: INIT_TILE_BOUNDS,
        attribution: "Satélite © Esri, Maxar, Earthstar Geographics",
      },
      "pnoa-ortho": {
        type: "raster",
        tiles: [
          "https://www.ign.es/wmts/pnoa-ma?request=GetTile&service=WMTS&VERSION=1.0.0&Layer=OI.OrthoimageCoverage&Style=default&Format=image/jpeg&TileMatrixSet=GoogleMapsCompatible&TileMatrix={z}&Row={y}&Col={x}",
        ],
        tileSize: 256,
        maxzoom: 19,
        bounds: INIT_TILE_BOUNDS,
        attribution: "Ortofoto PNOA © IGN España",
      },
      "opentopo": {
        type: "raster",
        tiles: ["https://tile.opentopomap.org/{z}/{x}/{y}.png"],
        tileSize: 256,
        maxzoom: 15,
        bounds: INIT_TILE_BOUNDS,
        attribution: "© OpenTopoMap (CC-BY-SA)",
      },
      "boletus-overlay": {
        type: "raster",
        tiles: [buildLayerTileUrl(getState(), INIT_PROVINCE_KEY)],
        tileSize: 256,
        bounds: INIT_TILE_BOUNDS,
        minzoom: 5,
        maxzoom: 13,
      },
      "esri-roads": {
        type: "raster",
        tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}"],
        tileSize: 256,
        maxzoom: 17,
        bounds: INIT_TILE_BOUNDS,
        attribution: "Red viaria © Esri, HERE, Garmin, OpenStreetMap",
      },
      "parkings-geo": {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      },
      "study-zones": {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      },
      "cotos-boundaries": {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      },
      "elevation-contours": {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      },
      "focus-mask": {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      },
      "madrid-landmarks": {
        type: "geojson",
        data: getFilteredLandmarksFc(getActiveProvinceKey()),
      },
      "improving-spots": {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      },
      "user-findings": {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      },
      "custom-zones": {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      },
      "custom-zone-preview": {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      },
    },
    layers: [
      { id: "bg-dark", type: "background", paint: { "background-color": "#0d161b" } },
      {
        id: "sat-layer",
        type: "raster",
        source: "esri-sat",
        layout: { visibility: "visible" },
        paint: {
          "raster-saturation": 0.16,
          "raster-contrast": 0.12,
          "raster-brightness-min": 0.03,
          "raster-brightness-max": 0.96,
          "raster-fade-duration": 0,
        },
      },
      { id: "pnoa-layer", type: "raster", source: "pnoa-ortho", layout: { visibility: "none" }, paint: { "raster-saturation": 0.18, "raster-contrast": 0.10, "raster-fade-duration": 0 } },
      { id: "opentopo-layer", type: "raster", source: "opentopo", layout: { visibility: "none" }, paint: { "raster-fade-duration": 0 } },
      {
        id: "dem-hillshade",
        type: "hillshade",
        source: "local-dem",
        layout: { visibility: "none" },
        paint: {
          "hillshade-shadow-color": "#0a1614",
          "hillshade-highlight-color": "#fff7e8",
          "hillshade-accent-color": "#263630",
          "hillshade-illumination-direction": 315,
          "hillshade-illumination-anchor": "map",
          "hillshade-exaggeration": 0.65,
        },
      },
      {
        id: "boletus-layer",
        type: "raster",
        source: "boletus-overlay",
        paint: { "raster-opacity": 1.0, "raster-resampling": "linear", "raster-fade-duration": 120 },
      },
      {
        id: "roads-layer",
        type: "raster",
        source: "esri-roads",
        layout: { visibility: "visible" },
        paint: { "raster-opacity": 0.9, "raster-fade-duration": 0 },
      },
      {
        id: "focus-mask-fill",
        type: "fill",
        source: "focus-mask",
        layout: { visibility: "visible" },
        paint: {
          "fill-color": "#0b1120",
          "fill-opacity": 1.0,
        },
      },
      {
        id: "zones-planned-fill",
        type: "fill",
        source: "study-zones",
        filter: ["==", ["get", "status"], "planned"],
        paint: { "fill-color": "#f59e0b", "fill-opacity": 0.08 },
      },
      {
        id: "zones-planned-line",
        type: "line",
        source: "study-zones",
        filter: ["==", ["get", "status"], "planned"],
        paint: {
          "line-color": "#fbbf24",
          "line-width": 2,
          "line-dasharray": [3, 2],
        },
      },
      {
        id: "zones-active-line",
        type: "line",
        source: "study-zones",
        filter: ["==", ["get", "status"], "active"],
        paint: {
          "line-color": "#10b981",
          "line-width": 3,
        },
      },
      {
        id: "contours-minor-casing",
        type: "line",
        source: "elevation-contours",
        filter: ["all", ["==", ["geometry-type"], "LineString"], ["!", ["get", "major"]]],
        minzoom: 10.4,
        paint: {
          "line-color": "rgba(15, 23, 42, 0.45)",
          "line-width": 2.0,
          "line-opacity": 0.72,
        },
      },
      {
        id: "contours-minor-line",
        type: "line",
        source: "elevation-contours",
        filter: ["all", ["==", ["geometry-type"], "LineString"], ["!", ["get", "major"]]],
        minzoom: 10.4,
        paint: {
          "line-color": "rgba(255, 251, 235, 0.62)",
          "line-width": 0.95,
          "line-opacity": 0.82,
        },
      },
      {
        id: "contours-major-casing",
        type: "line",
        source: "elevation-contours",
        filter: ["all", ["==", ["geometry-type"], "LineString"], ["==", ["get", "major"], true]],
        paint: {
          "line-color": "rgba(15, 23, 42, 0.75)",
          "line-width": 3.4,
          "line-opacity": 0.86,
        },
      },
      {
        id: "contours-major-line",
        type: "line",
        source: "elevation-contours",
        filter: ["all", ["==", ["geometry-type"], "LineString"], ["==", ["get", "major"], true]],
        paint: {
          "line-color": "rgba(254, 243, 199, 0.94)",
          "line-width": 1.65,
          "line-opacity": 0.95,
        },
      },
      {
        id: "cotos-burned-fill",
        type: "fill",
        source: "cotos-boundaries",
        filter: ["==", ["get", "kind"], "burned"],
        paint: {
          "fill-color": "#1c1917",
          "fill-opacity": 0.42,
        },
      },
      {
        id: "cotos-burned-line",
        type: "line",
        source: "cotos-boundaries",
        filter: ["==", ["get", "kind"], "burned"],
        paint: {
          "line-color": "#d97706",
          "line-width": 1.8,
          "line-dasharray": [3, 2],
          "line-opacity": 0.85,
        },
      },
      {
        id: "cotos-prohibited-fill",
        type: "fill",
        source: "cotos-boundaries",
        filter: ["==", ["get", "kind"], "prohibited"],
        paint: {
          "fill-color": "#0f172a",
          "fill-opacity": 0.68,
        },
      },
      {
        id: "cotos-regulated-casing",
        type: "line",
        source: "cotos-boundaries",
        filter: ["==", ["get", "kind"], "coto"],
        paint: {
          "line-color": "#0f172a",
          "line-width": 5.5,
          "line-opacity": 0.88,
        },
      },
      {
        id: "cotos-prohibited-casing",
        type: "line",
        source: "cotos-boundaries",
        filter: ["==", ["get", "kind"], "prohibited"],
        paint: {
          "line-color": "#0f172a",
          "line-width": 5.5,
          "line-opacity": 0.88,
        },
      },
      {
        id: "cotos-regulated-line",
        type: "line",
        source: "cotos-boundaries",
        filter: ["==", ["get", "kind"], "coto"],
        paint: {
          "line-color": "#fbbf24",
          "line-width": 3.0,
          "line-dasharray": [4, 2.5],
          "line-opacity": 0.98,
        },
      },
      {
        id: "cotos-prohibited-line",
        type: "line",
        source: "cotos-boundaries",
        filter: ["==", ["get", "kind"], "prohibited"],
        paint: {
          "line-color": "#ff4d4f",
          "line-width": 3.2,
          "line-dasharray": [4, 2.5],
          "line-opacity": 0.98,
        },
      },
      {
        id: "landmarks-circle",
        type: "circle",
        source: "madrid-landmarks",
        paint: {
          "circle-radius": ["match", ["get", "kind"], "city", 6, "peak", 5, 4],
          "circle-color": ["match", ["get", "kind"], "city", "#38bdf8", "peak", "#f97316", "pass", "#facc15", "#f8fafc"],
          "circle-stroke-width": 1.5,
          "circle-stroke-color": "#0f172a",
        },
      },
      {
        id: "parkings-circle",
        type: "circle",
        source: "parkings-geo",
        minzoom: 9.2,
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 9.5, 3.2, 12.5, 5.2],
          "circle-color": ["match", ["get", "kind"], "recreativa", "#0f766e", "#2563eb"],
          "circle-stroke-width": 1.4,
          "circle-stroke-color": "#f8fafc",
          "circle-opacity": 0.92,
        },
      },
      {
        id: "improving-halo",
        type: "circle",
        source: "improving-spots",
        paint: {
          "circle-radius": 17,
          "circle-color": "rgba(125, 211, 252, 0.08)",
          "circle-stroke-width": 1,
          "circle-stroke-color": "rgba(125, 211, 252, 0.42)",
        },
      },
      {
        id: "findings-halo",
        type: "circle",
        source: "user-findings",
        paint: {
          "circle-radius": ["case", ["get", "found"], 15, 10],
          "circle-color": ["case", ["get", "found"], "rgba(250, 204, 21, 0.28)", "rgba(148, 163, 184, 0.20)"],
          "circle-stroke-width": 2,
          "circle-stroke-color": ["case", ["get", "found"], "#facc15", "#94a3b8"],
        },
      },
      {
        id: "findings-pins",
        type: "circle",
        source: "user-findings",
        paint: {
          "circle-radius": ["case", ["get", "found"], 7.5, 5.5],
          "circle-color": ["case", ["get", "found"], "#facc15", "#94a3b8"],
          "circle-stroke-width": 2,
          "circle-stroke-color": "#0f172a",
        },
      },
      {
        id: "custom-zones-fill",
        type: "fill",
        source: "custom-zones",
        paint: {
          "fill-color": "#ec4899",
          "fill-opacity": 0.04,
        },
      },
      {
        id: "custom-zones-line",
        type: "line",
        source: "custom-zones",
        paint: {
          "line-color": "#ec4899",
          "line-width": 2.8,
          "line-dasharray": [4, 2],
        },
      },
      {
        id: "custom-zone-preview-fill",
        type: "fill",
        source: "custom-zone-preview",
        paint: {
          "fill-color": "#ec4899",
          "fill-opacity": 0.22,
        },
      },
      {
        id: "custom-zone-preview-line",
        type: "line",
        source: "custom-zone-preview",
        paint: {
          "line-color": "#f472b6",
          "line-width": 2.6,
          "line-dasharray": [3, 2],
        },
      },
    ],
    terrain: {
      source: "local-dem",
      exaggeration: 1.45,
    },
  },
});

map.on("error", (e) => {
  // Log errors cleanly without crashing UI on individual optional external tiles
  if (e && e.error && !e.tile) {
    console.error("MapLibre error:", e.error);
  }
});

map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "bottom-right");
map.addControl(new maplibregl.AttributionControl({ compact: true }), "bottom-left");
map.addControl(new maplibregl.ScaleControl({ maxWidth: 120, unit: "metric" }), "bottom-left");

const mapShellEl = document.getElementById("mapShell");
let isUserSignedIn = false;
let hashPanelTabApplied = false;

function openAuthGate() {
  const nextPath = encodeURIComponent(window.location.pathname + window.location.search);
  window.location.href = `/login?next=${nextPath}`;
}

function closeAuthGate() {
  const gate = document.getElementById("studioAuthGate");
  if (gate) gate.style.display = "none";
}

// Guest gating: intercept (capture phase) clicks on protected controls before any other handler runs.
// Header links, brand and .preset-btn are intentionally NOT listed so they keep working for guests.
const GUEST_GATED_SELECTOR = ".guest-panel-veil, #openPanelBtn, #openInspectorBtn, #accountChipBtn, #openTourBtn, #auditBanner";
document.addEventListener(
  "click",
  (ev) => {
    if (isUserSignedIn) return;
    const t = ev.target;
    if (!t || !t.closest) return;
    if (t.closest(GUEST_GATED_SELECTOR)) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      openAuthGate();
    }
  },
  true
);
document.querySelectorAll(".guest-panel-veil").forEach((veil) => {
  veil.addEventListener("keydown", (ev) => {
    if (!isUserSignedIn && (ev.key === "Enter" || ev.key === " ")) {
      ev.preventDefault();
      openAuthGate();
    }
  });
});
document.getElementById("closeAuthGateBtn")?.addEventListener("click", closeAuthGate);
document.getElementById("studioAuthGate")?.addEventListener("click", (ev) => {
  if (ev.target && ev.target.id === "studioAuthGate") closeAuthGate();
});
const hidePanelBtn = document.getElementById("hidePanelBtn");
const openPanelBtn = document.getElementById("openPanelBtn");
const hideInspectorBtn = document.getElementById("hideInspectorBtn");
const openInspectorBtn = document.getElementById("openInspectorBtn");

if (hidePanelBtn && mapShellEl) {
  hidePanelBtn.addEventListener("click", () => mapShellEl.classList.add("panel-collapsed"));
}
if (openPanelBtn && mapShellEl) {
  openPanelBtn.addEventListener("click", () => {
    mapShellEl.classList.remove("panel-collapsed");
    if (window.innerWidth <= 768) mapShellEl.classList.add("inspector-collapsed");
  });
}
if (hideInspectorBtn && mapShellEl) {
  hideInspectorBtn.addEventListener("click", () => mapShellEl.classList.add("inspector-collapsed"));
}
if (openInspectorBtn && mapShellEl) {
  openInspectorBtn.addEventListener("click", () => {
    mapShellEl.classList.remove("inspector-collapsed");
    if (window.innerWidth <= 768) mapShellEl.classList.add("panel-collapsed");
  });
}
if (mapShellEl && window.innerWidth <= 768) {
  mapShellEl.classList.add("panel-collapsed", "inspector-collapsed");
}

function getGeometryFallbackCentroid(geom) {
  if (!geom || !geom.coordinates) return null;
  let ring = null;
  if (geom.type === "Polygon" && geom.coordinates[0]) {
    ring = geom.coordinates[0];
  } else if (geom.type === "MultiPolygon" && geom.coordinates[0] && geom.coordinates[0][0]) {
    ring = geom.coordinates[0][0];
  }
  if (!ring || ring.length === 0) return null;
  let sx = 0;
  let sy = 0;
  ring.forEach((pt) => {
    sx += pt[0];
    sy += pt[1];
  });
  return [sx / ring.length, sy / ring.length];
}

function isAutumnLegalDate(dateIso) {
  const s = String(dateIso || "").slice(5, 10);
  if (s.length !== 5 || s[2] !== "-") return true;
  return s >= "09-22" && s <= "12-21";
}

function formatCompactCotoLabel(p, inAutumn) {
  const kind = p.kind || "coto";
  const raw = String(p.short_name || p.name || "").trim();
  const low = raw.toLowerCase();

  if (kind === "burned") {
    const m = raw.match(/(20\d\d)\s*[–-]\s*20(\d\d)/);
    if (m) return `Quemado ${m[1]}–${m[2]}`;
    const y = raw.match(/20\d\d/);
    return y ? `Quemado ${y[0]}` : "Zona quemada";
  }

  if (p.autumn_only && !inAutumn) {
    return "Veda fuera de otoño";
  }

  if (kind === "prohibited") {
    if (low.includes("guadarrama")) return "Prohibido · P.N. Guadarrama";
    if (low.includes("hayedo") || low.includes("montejo")) return "Prohibido · Hayedo de Montejo";
    if (low.includes("iruelas")) return "Prohibido · Valle de Iruelas";
    if (low.includes("laguna negra") || low.includes("urbión") || low.includes("urbion")) return "No recolectar · Laguna Negra";
    if (low.includes("sin permisos")) return "Prohibido · Sin permisos";
    const clean = raw
      .replace(/\s*\(\s*(?:prohibido|no recolectar|incendio\s+\d+)\s*\)\s*/ig, " ")
      .replace(/\s+/g, " ")
      .trim();
    return clean.length > 26 ? `Prohibido · ${clean.slice(0, 23)}…` : `Prohibido · ${clean || "Zona vetada"}`;
  }

  return "";
}

function syncCotosLegalDateFilters(dateIsoOverride) {
  if (typeof map === "undefined" || !map) return;
  const activeDate = dateIsoOverride || (typeof getState === "function" ? getState().date : "");
  const inAutumn = isAutumnLegalDate(activeDate);
  const prohibitedFilter = inAutumn
    ? ["==", ["get", "kind"], "prohibited"]
    : ["any", ["==", ["get", "kind"], "prohibited"], ["==", ["get", "autumn_only"], true]];
  const regulatedFilter = inAutumn
    ? ["==", ["get", "kind"], "coto"]
    : ["all", ["==", ["get", "kind"], "coto"], ["!=", ["get", "autumn_only"], true]];

  ["cotos-prohibited-fill", "cotos-prohibited-hatch", "cotos-prohibited-casing", "cotos-prohibited-line"].forEach((id) => {
    if (map.getLayer(id)) {
      map.setFilter(id, prohibitedFilter);
    }
  });
  ["cotos-regulated-casing", "cotos-regulated-line"].forEach((id) => {
    if (map.getLayer(id)) {
      map.setFilter(id, regulatedFilter);
    }
  });
  if (Array.isArray(cotoMarkers)) {
    cotoMarkers.forEach((m) => {
      const p = m && m._cotoProps;
      const el = m && typeof m.getElement === "function" ? m.getElement() : null;
      if (!p || !el) return;
      if (p.autumn_only) {
        m._activeNow = !inAutumn;
        el.className = "coto-pill prohibited";
        el.textContent = formatCompactCotoLabel(p, inAutumn);
      } else {
        m._activeNow = true;
      }
    });
    if (typeof getState === "function") {
      syncHtmlMarkersToViewport(getState());
    }
  }
}

function createHtmlLabels() {
  if (!map.hasImage("burned-hatch")) {
    const bc = document.createElement("canvas");
    bc.width = 16;
    bc.height = 16;
    const bctx = bc.getContext("2d");
    if (bctx) {
      bctx.clearRect(0, 0, 16, 16);
      bctx.strokeStyle = "rgba(217, 119, 6, 0.52)";
      bctx.lineWidth = 1.8;
      bctx.beginPath();
      bctx.moveTo(-4, 0);
      bctx.lineTo(16, 20);
      bctx.moveTo(4, -4);
      bctx.lineTo(20, 12);
      bctx.stroke();
      const bImg = bctx.getImageData(0, 0, 16, 16);
      map.addImage("burned-hatch", { width: 16, height: 16, data: bImg.data });
      if (!map.getLayer("cotos-burned-hatch") && map.getLayer("cotos-prohibited-fill")) {
        map.addLayer(
          {
            id: "cotos-burned-hatch",
            type: "fill",
            source: "cotos-boundaries",
            filter: ["==", ["get", "kind"], "burned"],
            paint: {
              "fill-pattern": "burned-hatch",
              "fill-opacity": 0.55,
            },
          },
          "cotos-prohibited-fill"
        );
      }
    }
  }
  if (!map.hasImage("prohibited-hatch")) {
    const c = document.createElement("canvas");
    c.width = 16;
    c.height = 16;
    const ctx = c.getContext("2d");
    if (ctx) {
      ctx.clearRect(0, 0, 16, 16);
      ctx.strokeStyle = "rgba(248, 113, 113, 0.55)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(-4, 16);
      ctx.lineTo(16, -4);
      ctx.moveTo(4, 20);
      ctx.lineTo(20, 4);
      ctx.stroke();
      const imgData = ctx.getImageData(0, 0, 16, 16);
      map.addImage("prohibited-hatch", { width: 16, height: 16, data: imgData.data });
      if (!map.getLayer("cotos-prohibited-hatch") && map.getLayer("cotos-regulated-casing")) {
        map.addLayer(
          {
            id: "cotos-prohibited-hatch",
            type: "fill",
            source: "cotos-boundaries",
            filter: ["==", ["get", "kind"], "prohibited"],
            paint: {
              "fill-pattern": "prohibited-hatch",
              "fill-opacity": 0.45,
            },
          },
          "cotos-regulated-casing"
        );
      }
    }
  }
  syncCotosLegalDateFilters();
  if (!map.hasImage("potential-beacon")) {
    const pc = document.createElement("canvas");
    pc.width = 64;
    pc.height = 64;
    const pctx = pc.getContext("2d");
    if (pctx) {
      pctx.clearRect(0, 0, 64, 64);
      const cx = 32;
      const cy = 32;

      // Subtle atmospheric glow behind reticle
      const grad = pctx.createRadialGradient(cx, cy, 4, cx, cy, 29);
      grad.addColorStop(0, "rgba(125, 211, 252, 0.28)");
      grad.addColorStop(0.65, "rgba(56, 189, 248, 0.08)");
      grad.addColorStop(1, "rgba(56, 189, 248, 0)");
      pctx.fillStyle = grad;
      pctx.beginPath();
      pctx.arc(cx, cy, 29, 0, Math.PI * 2);
      pctx.fill();

      // Cardinal architectural survey tick marks (dark casing + ivory hairline)
      const drawTicks = (stroke, width) => {
        pctx.strokeStyle = stroke;
        pctx.lineWidth = width;
        pctx.lineCap = "butt";
        pctx.beginPath();
        pctx.moveTo(cx, 4); pctx.lineTo(cx, 12);
        pctx.moveTo(cx, 52); pctx.lineTo(cx, 60);
        pctx.moveTo(4, cy); pctx.lineTo(12, cy);
        pctx.moveTo(52, cy); pctx.lineTo(60, cy);
        pctx.stroke();
      };
      drawTicks("rgba(18, 23, 21, 0.90)", 4);
      drawTicks("#F4F1E8", 1.8);

      // Sharp faceted obsidian diamond body with crisp ivory frame
      pctx.beginPath();
      pctx.moveTo(cx, 11);
      pctx.lineTo(53, cy);
      pctx.lineTo(cx, 53);
      pctx.lineTo(11, cy);
      pctx.closePath();
      pctx.fillStyle = "rgba(18, 23, 21, 0.94)";
      pctx.fill();
      pctx.lineWidth = 2.2;
      pctx.strokeStyle = "#F4F1E8";
      pctx.stroke();

      // Inner architectural drafting hairline diamond
      pctx.beginPath();
      pctx.moveTo(cx, 17);
      pctx.lineTo(47, cy);
      pctx.lineTo(cx, 47);
      pctx.lineTo(17, cy);
      pctx.closePath();
      pctx.lineWidth = 1.1;
      pctx.strokeStyle = "rgba(125, 211, 252, 0.58)";
      pctx.stroke();

      // Luminous azure crystal core diamond + bright specular center
      pctx.beginPath();
      pctx.moveTo(cx, 22);
      pctx.lineTo(42, cy);
      pctx.lineTo(cx, 42);
      pctx.lineTo(22, cy);
      pctx.closePath();
      pctx.fillStyle = "#38BDF8";
      pctx.fill();

      pctx.beginPath();
      pctx.moveTo(cx, 27);
      pctx.lineTo(37, cy);
      pctx.lineTo(cx, 37);
      pctx.lineTo(27, cy);
      pctx.closePath();
      pctx.fillStyle = "#E0F2FE";
      pctx.fill();

      const img = pctx.getImageData(0, 0, 64, 64);
      map.addImage("potential-beacon", { width: 64, height: 64, data: img.data }, { pixelRatio: 2 });
    }
  }
  if (!map.getLayer("improving-core") && map.getLayer("improving-halo")) {
    map.addLayer(
      {
        id: "improving-core",
        type: "symbol",
        source: "improving-spots",
        layout: {
          "icon-image": "potential-beacon",
          "icon-allow-overlap": true,
          "icon-ignore-placement": true,
          "icon-size": 1,
        },
      },
      map.getLayer("findings-halo") ? "findings-halo" : undefined
    );
  }
  loadProvinceVectorData(getActiveProvinceKey());
}

function rebuildLandmarksForProvince(provKey) {
  while (landmarkMarkers.length) landmarkMarkers.pop().remove();
  const filteredLm = getFilteredLandmarksFc(provKey);
  const lmSrc = map.getSource("madrid-landmarks");
  if (lmSrc) lmSrc.setData(filteredLm);
  (filteredLm.features || []).forEach((feat) => {
    const el = document.createElement("div");
    el.className = `lm-pill ${feat.properties.kind}`;
    el.dataset.landmarkKind = feat.properties.kind || "";
    el.textContent = feat.properties.name;
    const m = new maplibregl.Marker({ element: el, anchor: "bottom", offset: [0, -8], opacityWhenCovered: "1" })
      .setLngLat(feat.geometry.coordinates);
    m._attached = false;
    landmarkMarkers.push(m);
  });
}

function buildInvertedRectMaskGeoJSON(rects) {
  const outerMinX = -12.0;
  const outerMaxX = 6.0;
  const outerMinY = 34.0;
  const outerMaxY = 46.0;
  const xSet = new Set([outerMinX, outerMaxX]);
  const ySet = new Set([outerMinY, outerMaxY]);
  rects.forEach(([minX, minY, maxX, maxY]) => {
    xSet.add(minX);
    xSet.add(maxX);
    ySet.add(minY);
    ySet.add(maxY);
  });
  const xs = Array.from(xSet).sort((a, b) => a - b);
  const ys = Array.from(ySet).sort((a, b) => a - b);
  const polygons = [];

  for (let j = 0; j < ys.length - 1; j += 1) {
    const y0 = ys[j];
    const y1 = ys[j + 1];
    if (y1 - y0 < 1e-7) continue;
    const cy = 0.5 * (y0 + y1);
    let runStart = null;
    for (let i = 0; i < xs.length - 1; i += 1) {
      const x0 = xs[i];
      const x1 = xs[i + 1];
      if (x1 - x0 < 1e-7) continue;
      const cx = 0.5 * (x0 + x1);
      let insideAny = false;
      for (let r = 0; r < rects.length; r += 1) {
        const [rx0, ry0, rx1, ry1] = rects[r];
        if (cx >= rx0 && cx <= rx1 && cy >= ry0 && cy <= ry1) {
          insideAny = true;
          break;
        }
      }
      if (!insideAny) {
        if (runStart === null) runStart = x0;
      } else if (runStart !== null) {
        polygons.push([
          [
            [runStart, y0],
            [x0, y0],
            [x0, y1],
            [runStart, y1],
            [runStart, y0],
          ],
        ]);
        runStart = null;
      }
    }
    if (runStart !== null) {
      const xEnd = xs[xs.length - 1];
      polygons.push([
        [
          [runStart, y0],
          [xEnd, y0],
          [xEnd, y1],
          [runStart, y1],
          [runStart, y0],
        ],
      ]);
    }
  }

  return {
    type: "FeatureCollection",
    features: polygons.length
      ? [
          {
            type: "Feature",
            properties: {},
            geometry: {
              type: "MultiPolygon",
              coordinates: polygons,
            },
          },
        ]
      : [],
  };
}

function applyZonesFc(fc) {
  const zSrc = map.getSource("study-zones");
  if (zSrc) zSrc.setData(fc);
  while (zoneMarkers.length) zoneMarkers.pop().remove();
  const zoneRects = [];
  (fc.features || []).forEach((feat) => {
    const p = feat.properties;
    const el = document.createElement("div");
    el.className = `zone-pill ${p.status}`;
    el.textContent = p.status === "active" ? (p.short_name || p.name) : `Próxima: ${p.short_name || p.name}`;
    const m = new maplibregl.Marker({ element: el, anchor: "center", opacityWhenCovered: "1" })
      .setLngLat([p.center_lon, p.center_lat]);
    m._attached = false;
    zoneMarkers.push(m);
    const ring = feat.geometry && feat.geometry.coordinates && feat.geometry.coordinates[0];
    if (ring && ring.length >= 4) {
      let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      ring.forEach(([x, y]) => {
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      });
      if (Number.isFinite(minX) && maxX > minX && maxY > minY) {
        zoneRects.push([minX, minY, maxX, maxY]);
      }
    }
  });
  const maskSrc = map.getSource("focus-mask");
  if (maskSrc && zoneRects.length > 0) {
    // Disjoint horizontal strip complement avoids MapLibre earcut artifacts when zones share borders
    // (e.g. Pinares de Burgos touching Pinares de Urbión along lon -2.960).
    maskSrc.setData(buildInvertedRectMaskGeoJSON(zoneRects));
  }
}

function applyCotosFc(fc) {
  const cotoSrc = map.getSource("cotos-boundaries");
  if (cotoSrc) cotoSrc.setData(fc);
  while (cotoMarkers.length) cotoMarkers.pop().remove();

  // Only spawn floating pills for major prohibited, burned, or off-season autumn-only areas.
  // Regular open regulated cotos are already outlined in amber and detailed in the right-hand panel on click.
  const bestByKey = new Map();
  (fc.features || []).forEach((feat) => {
    const p = feat.properties || {};
    const kind = p.kind || "coto";
    const isAutumnOnly = Boolean(p.autumn_only);
    if (kind !== "prohibited" && kind !== "burned" && !isAutumnOnly) {
      return;
    }
    const areaHa = Number(p.area_ha);
    const hasArea = Number.isFinite(areaHa) && areaHa > 0;
    const minArea = kind === "prohibited" ? 180 : 250;
    if (hasArea && areaHa < minArea) {
      return;
    }
    const coords =
      p.label_lon !== undefined && p.label_lat !== undefined
        ? [p.label_lon, p.label_lat]
        : getGeometryFallbackCentroid(feat.geometry);
    if (!coords) return;

    const label = formatCompactCotoLabel(p, false);
    if (!label) return;
    const zoneKey = p.zone_id || "all";
    const dedupKey = `${zoneKey}::${isAutumnOnly ? "autumn_only" : kind}::${label}`;
    const prev = bestByKey.get(dedupKey);
    const rankArea = hasArea ? areaHa : 1;
    if (!prev || rankArea > prev.areaHa) {
      bestByKey.set(dedupKey, { props: p, coords, label, areaHa: rankArea });
    }
  });

  bestByKey.forEach(({ props: p, coords, label }) => {
    const el = document.createElement("div");
    el.className = `coto-pill ${p.autumn_only ? "prohibited" : (p.kind || "prohibited")}`;
    el.textContent = label;
    const m = new maplibregl.Marker({ element: el, anchor: "center", opacityWhenCovered: "1" })
      .setLngLat(coords);
    m._attached = false;
    m._cotoProps = p;
    m._activeNow = !p.autumn_only;
    cotoMarkers.push(m);
  });
  syncCotosLegalDateFilters();
}

function applyContoursFc(fc) {
  const contSrc = map.getSource("elevation-contours");
  if (contSrc) contSrc.setData(fc);
  while (contourMarkers.length) contourMarkers.pop().remove();
  (fc.features || []).forEach((feat) => {
    if (!feat.geometry || feat.geometry.type !== "Point") return;
    const p = feat.properties || {};
    const el = document.createElement("div");
    el.className = "contour-pill";
    el.textContent = p.label || `${p.elev_m} m`;
    const m = new maplibregl.Marker({ element: el, anchor: "center", opacityWhenCovered: "1" })
      .setLngLat(feat.geometry.coordinates);
    m._attached = false;
    contourMarkers.push(m);
  });
}

function applyParkingsFc(fc) {
  const safeFc = (fc && Array.isArray(fc.features)) ? fc : { type: "FeatureCollection", features: [] };
  const pSrc = map.getSource("parkings-geo");
  if (pSrc) pSrc.setData(safeFc);
  while (parkingMarkers.length) parkingMarkers.pop().remove();
  safeFc.features.forEach((feat) => {
    if (!feat.geometry || feat.geometry.type !== "Point") return;
    const p = feat.properties || {};
    const [lon, lat] = feat.geometry.coordinates;
    const el = document.createElement("button");
    el.type = "button";
    el.className = `parking-pill${p.kind === "recreativa" ? " is-recreativa" : ""}`;
    el.textContent = "P";
    const name = p.name || "Aparcamiento público";
    el.title = name;
    el.setAttribute("aria-label", name);
    el.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const capLine = p.capacity ? `<div>Plazas orientativas: <strong>${escapeRecHtml(String(p.capacity))}</strong></div>` : "";
      const feeLine = p.fee === "yes" ? "<div>De pago / regulado</div>" : (p.fee === "no" ? "<div>Gratuito (según OSM)</div>" : "");
      const gmaps = `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(`${lat},${lon}`)}`;
      new maplibregl.Popup({ offset: 14, maxWidth: "240px" })
        .setLngLat([lon, lat])
        .setHTML(
          `<div class="parking-popup-body">
            <strong>${escapeRecHtml(name)}</strong>
            ${capLine}${feeLine}
            <div style="font-size:11px;color:#475569;margin-top:2px">Sin datos de ocupación en tiempo real.</div>
            <a href="${gmaps}" target="_blank" rel="noopener noreferrer">Cómo llegar (Google Maps) &#8599;</a>
          </div>`
        )
        .addTo(map);
    });
    const m = new maplibregl.Marker({ element: el, anchor: "center", opacityWhenCovered: "1" })
      .setLngLat([lon, lat]);
    m._attached = false;
    m._named = name !== "Aparcamiento público";
    parkingMarkers.push(m);
  });
}

function loadProvinceVectorData(provKey) {
  const key = (provKey === "all" || PROVINCE_CONFIG[provKey]) ? provKey : "madrid";
  rebuildLandmarksForProvince(key);

  const cached = provinceGeoCache[key];
  if (cached) {
    applyZonesFc(cached.zones);
    applyCotosFc(cached.cotos);
    applyContoursFc(cached.contours);
    applyParkingsFc(cached.parkings);
    if (!isRunningProvinceTransition) {
      applyBasemapVisibility(getState());
    }
    return Promise.resolve(cached);
  }

  const reqSeq = ++provinceLoadSeq;
  const q = key === "all" ? "" : `?zones=${encodeURIComponent(PROVINCE_CONFIG[key].zones.join(","))}`;
  return Promise.all([
    fetch(`/api/zones${q}`).then((r) => r.json()),
    fetch(`/api/cotos${q}`).then((r) => r.json()),
    fetch(`/api/contours${q}`).then((r) => r.json()),
    fetch(`/api/parkings${q}`).then((r) => r.json()).catch(() => ({ type: "FeatureCollection", features: [] })),
  ])
    .then(([zonesFc, cotosFc, contoursFc, parkingsFc]) => {
      provinceGeoCache[key] = { zones: zonesFc, cotos: cotosFc, contours: contoursFc, parkings: parkingsFc };
      if (reqSeq !== provinceLoadSeq) return provinceGeoCache[key];
      applyZonesFc(zonesFc);
      applyCotosFc(cotosFc);
      applyContoursFc(contoursFc);
      applyParkingsFc(parkingsFc);
      if (!isRunningProvinceTransition) {
        applyBasemapVisibility(getState());
      }
      return provinceGeoCache[key];
    })
    .catch((err) => {
      console.warn("Could not load province vector layers:", err);
      return null;
    });
}

function buildGeodesicCircleRing(lon, lat, radiusKm, steps = 72) {
  const R = 6371.0;
  const d = Math.max(0.15, Number(radiusKm) || 1.5) / R;
  const lat1 = (Number(lat) * Math.PI) / 180;
  const lon1 = (Number(lon) * Math.PI) / 180;
  const ring = [];
  for (let i = 0; i <= steps; i += 1) {
    const brng = (i / steps) * 2 * Math.PI;
    const lat2 = Math.asin(
      Math.sin(lat1) * Math.cos(d) + Math.cos(lat1) * Math.sin(d) * Math.cos(brng)
    );
    const lon2 =
      lon1 +
      Math.atan2(
        Math.sin(brng) * Math.sin(d) * Math.cos(lat1),
        Math.cos(d) - Math.sin(lat1) * Math.sin(lat2)
      );
    ring.push([(lon2 * 180) / Math.PI, (lat2 * 180) / Math.PI]);
  }
  return ring;
}

function getCustomZoneById(zoneId) {
  try {
    return (customZonesList || []).find((z) => String(z.id) === String(zoneId)) || null;
  } catch (_) {
    return null;
  }
}

function customZoneZoomForRadius(radiusKm) {
  const r = Math.max(0.4, Number(radiusKm) || 1.5);
  return Math.max(10.6, Math.min(14.0, 12.9 - Math.log2(r)));
}

function updateCustomZonesMapLayer() {
  if (typeof map === "undefined" || !map || !map.getSource) return;
  const src = map.getSource("custom-zones");
  if (!src) return;
  const activeId = document.getElementById("zoneSelect")?.value || "";
  const activeCz = getCustomZoneById(activeId);
  const features = activeCz
    ? [
        {
          type: "Feature",
          properties: {
            id: activeCz.id,
            name: activeCz.name,
            radius_km: activeCz.radius_km,
            active: true,
          },
          geometry: {
            type: "Polygon",
            coordinates: [buildGeodesicCircleRing(activeCz.center_lon, activeCz.center_lat, activeCz.radius_km, 72)],
          },
        },
      ]
    : [];
  src.setData({ type: "FeatureCollection", features });
}

function updateZonePreviewMapLayer() {
  if (typeof map === "undefined" || !map || !map.getSource) return;
  const src = map.getSource("custom-zone-preview");
  if (!src) return;
  const box = document.getElementById("customZoneCreatorBox");
  const isOpen = Boolean(box && box.classList.contains("open"));
  if (!isOpen || !zoneCreatorCenter) {
    src.setData({ type: "FeatureCollection", features: [] });
    return;
  }
  const rad = parseFloat(document.getElementById("czRadiusSlider")?.value || "1.5") || 1.5;
  src.setData({
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        properties: { radius_km: rad },
        geometry: {
          type: "Polygon",
          coordinates: [buildGeodesicCircleRing(zoneCreatorCenter[0], zoneCreatorCenter[1], rad, 72)],
        },
      },
    ],
  });
}

function populateCustomZoneSelects(favZoneId) {
  const modalSel = document.getElementById("modalProfileZone");
  const modalGrp = document.getElementById("modalCustomZonesOptGroup");
  if (modalSel && modalGrp) {
    modalGrp.innerHTML = "";
    (customZonesList || []).forEach((cz) => {
      const opt = document.createElement("option");
      opt.value = cz.id;
      opt.textContent = cz.name || "Zona favorita";
      modalGrp.appendChild(opt);
    });
    modalGrp.hidden = !(customZonesList && customZonesList.length > 0);
    if (favZoneId && Array.from(modalSel.options).some((o) => o.value === favZoneId)) {
      modalSel.value = favZoneId;
    }
  }
}

function renderCustomZonesUi() {
  const favZoneId = (accountState && accountState.user && accountState.user.favorite_zone) || "";
  populateCustomZoneSelects(favZoneId);
  const activeId = document.getElementById("zoneSelect")?.value || "guadarrama_lozoya";
  updateZoneDropdownUi(activeId);
  updateCustomZonesMapLayer();

  const favHeader = document.getElementById("zoneDropdownFavHeader");
  const favListEl = document.getElementById("zoneDropdownFavList");
  if (favHeader) favHeader.hidden = !(customZonesList && customZonesList.length > 0);
  if (!favListEl) return;

  favListEl.innerHTML = "";
  (customZonesList || []).forEach((cz) => {
    const row = document.createElement("div");
    row.className = "zone-dd-fav-row";
    const pickBtn = document.createElement("button");
    pickBtn.type = "button";
    pickBtn.className = `zone-dd-item is-fav-zone${String(activeId) === String(cz.id) ? " active" : ""}`;
    pickBtn.dataset.preset = cz.id;
    pickBtn.textContent = cz.name || "Zona favorita";
    pickBtn.title = `Ver contorno de "${cz.name}" en el mapa`;
    pickBtn.addEventListener("click", () => {
      const menu = document.getElementById("zoneDropdownMenu");
      const trig = document.getElementById("zoneDropdownBtn");
      if (menu) menu.hidden = true;
      if (trig) trig.setAttribute("aria-expanded", "false");
      flyToPreset(cz.id);
    });

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "cz-mini-btn del";
    delBtn.title = "Eliminar zona favorita";
    delBtn.innerHTML = "&times;";
    delBtn.addEventListener("click", async (ev) => {
      ev.stopPropagation();
      try {
        const resp = await fetch(`/api/account/custom-zones/${encodeURIComponent(cz.id)}`, { method: "DELETE" });
        const data = await resp.json();
        if (resp.ok) {
          if (document.getElementById("zoneSelect")?.value === cz.id) {
            syncActiveZone(cz.base_zone_id || "guadarrama_lozoya", { refreshSummary: true, refreshImproving: true });
            refreshForecast();
          }
          applyAccountState(data);
          showNotice("Zona favorita eliminada.", true);
        }
      } catch (_) {}
    });

    row.appendChild(pickBtn);
    row.appendChild(delBtn);
    favListEl.appendChild(row);
  });
}

function setZoneCreatorPickMode(active) {
  zoneCreatorPickMode = Boolean(active);
  const pickBtn = document.getElementById("czPickMapBtn");
  if (pickBtn) {
    pickBtn.classList.toggle("active", zoneCreatorPickMode);
    pickBtn.textContent = zoneCreatorPickMode ? "Haz clic en el mapa..." : "Elegir en mapa";
  }
  if (!auditMode && typeof map !== "undefined" && map && map.getCanvas) {
    map.getCanvas().style.cursor = zoneCreatorPickMode ? "crosshair" : "";
  }
}

function setZoneCreatorCenter(lon, lat, opts = {}) {
  zoneCreatorCenter = [Number(lon), Number(lat)];
  const disp = document.getElementById("czCenterDisplay");
  if (disp) {
    disp.textContent = `${zoneCreatorCenter[1].toFixed(4)}° N, ${zoneCreatorCenter[0].toFixed(4)}° E`;
  }
  const nameInp = document.getElementById("czNameInput");
  if (nameInp && opts.suggestedName && !nameInp.value.trim()) {
    nameInp.value = String(opts.suggestedName).slice(0, 80);
  }
  setZoneCreatorPickMode(false);
  updateZonePreviewMapLayer();
}

function openCustomZoneCreator(opts = {}) {
  const box = document.getElementById("customZoneCreatorBox");
  const openBtn = document.getElementById("openZoneCreatorBtn");
  const menu = document.getElementById("zoneDropdownMenu");
  const trig = document.getElementById("zoneDropdownBtn");
  if (menu) menu.hidden = true;
  if (trig) trig.setAttribute("aria-expanded", "false");
  if (!box) return;
  box.classList.add("open");
  if (openBtn) openBtn.classList.add("open");
  if (Number.isFinite(opts.lon) && Number.isFinite(opts.lat)) {
    setZoneCreatorCenter(opts.lon, opts.lat, { suggestedName: opts.suggestedName });
  } else if (selectedCoords && selectedCoords.length === 2) {
    setZoneCreatorCenter(selectedCoords[0], selectedCoords[1], { suggestedName: opts.suggestedName });
  } else {
    zoneCreatorCenter = null;
    const disp = document.getElementById("czCenterDisplay");
    if (disp) disp.textContent = "Haz clic en el mapa para fijar centro";
    setZoneCreatorPickMode(true);
    updateZonePreviewMapLayer();
  }
  const nameInp = document.getElementById("czNameInput");
  if (nameInp) nameInp.focus();
}

function closeCustomZoneCreator() {
  const box = document.getElementById("customZoneCreatorBox");
  const openBtn = document.getElementById("openZoneCreatorBtn");
  if (box) box.classList.remove("open");
  if (openBtn) openBtn.classList.remove("open");
  zoneCreatorCenter = null;
  setZoneCreatorPickMode(false);
  updateZonePreviewMapLayer();
}

async function saveCustomZone() {
  if (!isUserSignedIn) {
    openAuthGate();
    return;
  }
  if (!zoneCreatorCenter) {
    showNotice("Marca primero el punto central de tu zona en el mapa.");
    setZoneCreatorPickMode(true);
    return;
  }
  const nameInp = document.getElementById("czNameInput");
  const name = (nameInp ? nameInp.value : "").trim();
  if (!name) {
    showNotice("Escribe un nombre para guardar tu zona favorita.");
    if (nameInp) nameInp.focus();
    return;
  }
  const radiusKm = parseFloat(document.getElementById("czRadiusSlider")?.value || "1.5") || 1.5;
  const setFav = Boolean(document.getElementById("czSetFavCheck")?.checked);
  const saveBtn = document.getElementById("saveCustomZoneBtn");
  if (saveBtn) saveBtn.disabled = true;
  try {
    const resp = await fetch("/api/account/custom-zones", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name,
        center_lon: zoneCreatorCenter[0],
        center_lat: zoneCreatorCenter[1],
        radius_km: radiusKm,
        set_favorite: setFav,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showNotice(data.error || "No se pudo guardar la zona favorita.");
      return;
    }
    if (nameInp) nameInp.value = "";
    closeCustomZoneCreator();
    applyAccountState(data);
    const created = data.custom_zone;
    if (created && created.id) {
      showNotice(`"${created.name}" guardada en Mis zonas favoritas. Selecciónala en el desplegable para ver su contorno.`, true);
    }
  } catch (_) {
    showNotice("Error de conexión al guardar la zona favorita.");
  } finally {
    if (saveBtn) saveBtn.disabled = false;
  }
}

function syncActiveZone(zoneId, opts = {}) {
  const cz = getCustomZoneById(zoneId);
  if (!zoneId || (!CAMERA_PRESETS[zoneId] && !cz)) return false;
  const zoneSel = document.getElementById("zoneSelect");
  const changed = Boolean(zoneSel && zoneSel.value !== zoneId);
  if (zoneSel && changed) {
    zoneSel.value = zoneId;
  }
  const provSel = document.getElementById("provinceSelect");
  if (provSel && provSel.value !== "all") {
    const targetProv = getProvinceForZone(zoneId);
    if (targetProv && provSel.value !== targetProv) {
      provSel.value = targetProv;
      filterZoneDropdownByProvince(targetProv);
      if (isMapReadyForStyleOps()) {
        map.setMaxBounds(null);
        loadProvinceVectorData(targetProv).then(() => {
          scopeRasterSourcesToProvince(targetProv);
          applyBasemapVisibility(getState());
        });
      }
    }
  }
  updateZoneDropdownUi(zoneId);
  updateCustomZonesMapLayer();
  if (changed && typeof syncRecolectorContextLabels === "function") {
    syncRecolectorContextLabels();
  }
  if (changed && opts.refreshSummary !== false) {
    refreshSummary();
  }
  if (changed && opts.refreshImproving !== false) {
    refreshImprovingSectors();
  }
  if (changed && opts.showToast) {
    const label = opts.zoneName || (cz ? cz.name : null) || BASE_ZONE_DROPDOWN_LABELS[zoneId] || zoneId;
    showNotice(`Zona activa cambiada a ${label}`, true);
  }
  return changed;
}

function flyToPreset(key, opts = {}) {
  const cz = getCustomZoneById(key);
  const p = cz
    ? {
        center: [cz.center_lon, cz.center_lat],
        inspectCenter: [cz.center_lon, cz.center_lat],
        zoom: customZoneZoomForRadius(cz.radius_km),
        pitch: 56,
        bearing: -14,
      }
    : CAMERA_PRESETS[key];
  if (!p) return;
  const inspectPt = p.inspectCenter || p.center;
  const changed = syncActiveZone(key, { refreshSummary: true });
  const shouldInspect = changed || Boolean(opts.inspectCenter);
  if (shouldInspect) {
    selectedPointProhibited = false;
    selectedCoords = [inspectPt[0], inspectPt[1]];
  }
  const camTarget = {
    center: p.center,
    zoom: p.zoom,
    pitch: is3D ? p.pitch : 0,
    bearing: is3D ? p.bearing : 0,
  };
  if (map && map.stop) map.stop();
  if (opts.instant) {
    map.jumpTo(camTarget);
  } else {
    map.flyTo({ ...camTarget, duration: 950 });
  }
  if (shouldInspect) {
    inspectCoords(inspectPt[0], inspectPt[1], { skipFly: true });
  }
}

function syncHtmlMarkersToViewport(st) {
  if (!map || !map.getBounds) return;
  const bounds = map.getBounds();
  const padLon = 0.06;
  const padLat = 0.05;
  const minLon = bounds.getWest() - padLon;
  const maxLon = bounds.getEast() + padLon;
  const minLat = bounds.getSouth() - padLat;
  const maxLat = bounds.getNorth() + padLat;
  const z = map.getZoom();

  const setAttached = (m, shouldAttach) => {
    if (shouldAttach) {
      if (!m._attached) {
        m.addTo(map);
        m._attached = true;
      }
      const el = m.getElement();
      if (el && el.style.display === "none") el.style.display = "block";
    } else if (m._attached) {
      m.remove();
      m._attached = false;
    }
  };

  const inView = (m) => {
    const ll = m.getLngLat();
    return ll.lng >= minLon && ll.lng <= maxLon && ll.lat >= minLat && ll.lat <= maxLat;
  };

  const showZoneLabels = st.showZones && z < 10.6;
  zoneMarkers.forEach((m) => setAttached(m, showZoneLabels && inView(m)));

  const showLegalPills = st.showCotos || st.hideProhibited === "true";
  cotoMarkers.forEach((m) => setAttached(m, showLegalPills && m._activeNow !== false && inView(m)));

  // Hide surrounding town pills to keep the satellite canvas clean and modern; keep mountain passes.
  landmarkMarkers.forEach((m) => {
    const el = m.getElement();
    const isTown = el && el.dataset.landmarkKind === "town";
    setAttached(m, st.showLandmarks && !isTown && inView(m));
  });

  // Show crisp blue 'P' parking badges when zoomed in (capped so mountain villages stay uncluttered)
  const showParkingPills = Boolean(st.showRoadsParkings) && z >= 11.2;
  if (!showParkingPills) {
    parkingMarkers.forEach((m) => setAttached(m, false));
  } else {
    const visibleParkings = parkingMarkers.filter(inView);
    const MAX_PARKING_PILLS = z >= 13.0 ? 28 : 16;
    const namedFirst = visibleParkings.slice().sort((a, b) => Number(Boolean(b._named)) - Number(Boolean(a._named)));
    const keepPark = new Set(namedFirst.slice(0, MAX_PARKING_PILLS));
    parkingMarkers.forEach((m) => setAttached(m, keepPark.has(m)));
  }

  // Cap contour markers in viewport and only show when zoomed in so default view stays uncluttered.
  const showContourLabels = st.showContours && z >= 12.0;
  if (!showContourLabels) {
    contourMarkers.forEach((m) => setAttached(m, false));
  } else {
    const visibleCandidates = contourMarkers.filter(inView);
    const MAX_CONTOUR_PILLS = 6;
    const stride = visibleCandidates.length > MAX_CONTOUR_PILLS ? Math.ceil(visibleCandidates.length / MAX_CONTOUR_PILLS) : 1;
    const keepSet = new Set();
    for (let i = 0; i < visibleCandidates.length; i += stride) {
      keepSet.add(visibleCandidates[i]);
    }
    contourMarkers.forEach((m) => setAttached(m, keepSet.has(m)));
  }
}

function applyBasemapVisibility(st) {
  const showPnoa = st.basemap === "pnoa_clean" || st.basemap === "pnoa_hybrid";
  const showTopo = st.basemap === "opentopo" || st.basemap === "ign_base" || st.basemap === "osm";
  const isPureHillshade = st.basemap === "hillshade";
  const showSat = !showPnoa && !showTopo && !isPureHillshade;

  map.setLayoutProperty("sat-layer", "visibility", showSat ? "visible" : "none");
  map.setLayoutProperty("pnoa-layer", "visibility", showPnoa ? "visible" : "none");
  map.setLayoutProperty("opentopo-layer", "visibility", showTopo ? "visible" : "none");

  if (map.getLayer("dem-hillshade")) {
    map.setLayoutProperty("dem-hillshade", "visibility", isPureHillshade ? "visible" : "none");
  }

  if (map.getLayer("focus-mask-fill")) {
    map.setLayoutProperty("focus-mask-fill", "visibility", st.focusZonesOnly ? "visible" : "none");
  }
  map.setMaxBounds(st.focusZonesOnly ? getActiveProvinceBounds() : null);
  map.setMinZoom(st.focusZonesOnly ? 8.6 : 4.5);

  const zVis = st.showZones ? "visible" : "none";
  ["zones-planned-fill", "zones-planned-line", "zones-active-line"].forEach((id) => {
    map.setLayoutProperty(id, "visibility", zVis);
  });
  const cVis = st.showCotos ? "visible" : "none";
  ["cotos-regulated-casing", "cotos-prohibited-casing", "cotos-regulated-line", "cotos-prohibited-line"].forEach((id) => {
    if (map.getLayer(id)) {
      map.setLayoutProperty(id, "visibility", cVis);
    }
  });
  ["cotos-prohibited-fill", "cotos-prohibited-hatch", "cotos-burned-fill", "cotos-burned-hatch", "cotos-burned-line"].forEach((id) => {
    if (map.getLayer(id)) {
      map.setLayoutProperty(id, "visibility", (st.showCotos || st.hideProhibited === "true") ? "visible" : "none");
    }
  });
  syncCotosLegalDateFilters(st.date);
  const ctVis = st.showContours ? "visible" : "none";
  ["contours-minor-casing", "contours-minor-line", "contours-major-casing", "contours-major-line"].forEach((id) => {
    if (map.getLayer(id)) {
      map.setLayoutProperty(id, "visibility", ctVis);
    }
  });

  const lVis = st.showLandmarks ? "visible" : "none";
  map.setLayoutProperty("landmarks-circle", "visibility", lVis);
  const rpVis = st.showRoadsParkings ? "visible" : "none";
  if (map.getLayer("roads-layer")) {
    // OpenTopoMap already renders roads in its basemap; overlay Esri roads on Satellite, PNOA, and Hillshade
    map.setLayoutProperty("roads-layer", "visibility", (st.showRoadsParkings && !showTopo) ? "visible" : "none");
  }
  if (map.getLayer("parkings-circle")) {
    map.setLayoutProperty("parkings-circle", "visibility", rpVis);
  }
  syncHtmlMarkersToViewport(st);

  const iVis = (!isFreePlan() && st.showImproving && isLiveTenDayWindowActive(st)) ? "visible" : "none";
  if (map.getLayer("improving-halo")) {
    map.setLayoutProperty("improving-halo", "visibility", iVis);
    if (map.getLayer("improving-core")) map.setLayoutProperty("improving-core", "visibility", iVis);
  }
  const fVis = st.showFindings ? "visible" : "none";
  if (map.getLayer("findings-pins")) {
    map.setLayoutProperty("findings-halo", "visibility", fVis);
    map.setLayoutProperty("findings-pins", "visibility", fVis);
  }
}

async function loadSpeciesCatalog() {
  updateSpeciesCard();
  try {
    const resp = await fetch("/api/species");
    const remote = await resp.json();
    Object.keys(DEFAULT_SPECIES_INFO).forEach((k) => {
      speciesCatalog[k] = {
        ...DEFAULT_SPECIES_INFO[k],
        ...(remote[k] || {}),
      };
    });
    updateSpeciesCard();
  } catch (err) {
    console.warn("Could not load species catalog:", err);
  }
}

function updateSpeciesCard() {
  const img = document.getElementById("speciesImg");
  const titleEl = document.getElementById("speciesTitle");
  if (!img || !titleEl) return;
  const spKey = document.getElementById("species").value;
  const info = getSpeciesInfo(spKey);
  img.src = info.image_url;
  img.alt = info.scientific_name;
  titleEl.textContent = info.group === "otras_setas"
    ? `${info.common_name.split("/")[0].trim()} (${info.scientific_name})`
    : `${info.scientific_name} (${info.common_name})`;
  document.getElementById("speciesDesc").textContent = info.summary || "";

  const lines = [];
  if (info.validation_stage === "modelo_ecologico") {
    lines.push(`<span style="display:inline-block;font-family:var(--font-mono);font-size:10px;letter-spacing:0.05em;text-transform:uppercase;padding:2px 6px;border:1px solid var(--border-strong);background:var(--surface-inset);margin-bottom:4px">Modelo ecológico · En validación</span>`);
  }
  if (info.season_label || info.season) lines.push(`<strong>Época:</strong> ${info.season_label || info.season}`);
  if (info.habitat) lines.push(`<strong>Hábitat:</strong> ${info.habitat}`);
  if (info.elev_label) {
    lines.push(`<strong>Altitud óptima:</strong> ${info.elev_label}`);
  } else if (info.elevation_m) {
    lines.push(`<strong>Altitud óptima:</strong> ${info.elevation_m.opt_low}–${info.elevation_m.opt_high} m`);
  }
  if (info.temp_label) {
    lines.push(`<strong>Temp. suelo óptima:</strong> ${info.temp_label}`);
  } else if (info.soil_temp_c) {
    lines.push(`<strong>Temp. suelo óptima:</strong> ${info.soil_temp_c.opt_low}–${info.soil_temp_c.opt_high} °C`);
  }
  if (info.min_cap_cm) {
    lines.push(`<strong>Talla mín. orientativa:</strong> ${info.min_cap_cm} cm`);
  }
  document.getElementById("speciesMeta").innerHTML = lines.join("<br/>");
}

async function refreshFindings() {
  try {
    const resp = await fetch("/api/findings");
    const data = await resp.json();
    const items = data.items || [];
    const nextVersion = resp.ok ? String(data.personal_version || "") : personalVersion;
    if (nextVersion !== personalVersion) {
      personalVersion = nextVersion;
      refreshOverlay({ tilesOnly: true });
    }
    const cnt = document.getElementById("findingsCount");
    if (cnt) cnt.textContent = String(items.length);

    const src = map.getSource("user-findings");
    if (src && data.geojson) {
      src.setData(data.geojson);
    }

    const box = document.getElementById("findingsList");
    if (!box) return;
    if (items.length === 0) {
      box.innerHTML = "Aún no has registrado ningún hallazgo. Haz clic en el mapa o usa tu GPS para guardar un punto.";
      return;
    }
    box.innerHTML = "";
    items.forEach((item) => {
      const row = document.createElement("div");
      row.className = "finding-row";
      const kgTxt = (item.found && item.kg != null && Number(item.kg) > 0) ? ` · <strong>${Number(item.kg)} kg</strong>` : "";
      const tag = item.found
        ? `<strong style='color:#facc15'>${item.spot ? "Setal" : "Hallazgo"}</strong>`
        : "<span style='color:#94a3b8'>Sin éxito</span>";
      row.innerHTML = `
        <button class="go-pin">${tag}${kgTxt} · <em>${formatSpeciesShort(item.species)}</em><br/><span style="color:#94a3b8">${item.date} (${item.lat.toFixed(3)}, ${item.lon.toFixed(3)})</span></button>
        <button class="del-pin" title="Eliminar chincheta">×</button>
      `;
      row.querySelector(".go-pin").onclick = () => {
        map.flyTo({ center: [item.lon, item.lat], zoom: 13.5, pitch: is3D ? 60 : 0, duration: 1000 });
        inspectCoords(item.lon, item.lat);
      };
      row.querySelector(".del-pin").onclick = async () => {
        await fetch(`/api/findings/${item.id}`, { method: "DELETE" });
        await refreshFindings();
        refreshOverlay();
        refreshAccountState();
      };
      box.appendChild(row);
    });
  } catch (err) {
    console.warn("Could not load findings:", err);
  }
}

async function logFindingAt(lon, lat, found) {
  const st = getState();
  const payload = {
    species: st.species,
    zone: st.zone,
    lon,
    lat,
    date: st.date,
    found,
  };
  let loggedKg = null;
  if (found) {
    const kgInp = document.getElementById("pinWeightKg");
    const kgRaw = (kgInp ? kgInp.value : "").trim();
    if (kgRaw) {
      const parsedKg = parseFloat(kgRaw.replace(",", "."));
      if (!Number.isFinite(parsedKg) || parsedKg <= 0 || parsedKg > 50) {
        showNotice("Indica un peso válido entre 0,1 y 50 kg.");
        return;
      }
      loggedKg = Math.round(parsedKg * 100) / 100;
      payload.kg = loggedKg;
    }
  }
  try {
    const resp = await fetch("/api/findings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resp.ok) {
      if (resp.status === 404) {
        showNotice("El servidor en marcha es antiguo (falta /api/findings). Reinicia run_server.py y recarga.");
      } else {
        showNotice(`Error al guardar el registro (HTTP ${resp.status}).`);
      }
      return;
    }
    const kgInp = document.getElementById("pinWeightKg");
    if (kgInp) kgInp.value = "";
    await refreshFindings();
    refreshOverlay();
    refreshAccountState();
    const okMsg = loggedKg != null
      ? `Hallazgo guardado (${loggedKg} kg en diario) y modelo actualizado.`
      : "Hallazgo guardado y modelo actualizado.";
    showNotice(found ? okMsg : "Registro sin éxito guardado.", true);
  } catch (err) {
    showNotice("No se pudo conectar con el servidor para guardar el hallazgo.");
  }
}

// Marks a place of the user's. The server knows it by its note: it does not count as having found mushrooms
async function savePrivateSetalAt(lon, lat) {
  const st = getState();
  try {
    const resp = await fetch("/api/findings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        species: st.species,
        zone: st.zone,
        lon,
        lat,
        date: st.date,
        found: true,
        notes: "Setal guardado en Boletáculo Privado",
      }),
    });
    if (!resp.ok) {
      showNotice(`No se pudo guardar el setal (HTTP ${resp.status}).`);
      return;
    }
    await refreshFindings();
    refreshOverlay();
    refreshAccountState();
    showNotice("Setal guardado. Solo lo ves tú.", true);
  } catch (_) {
    showNotice("No se pudo conectar con el servidor para guardar el setal.");
  }
}

const LAYER_METADATA = {
  suitability: {
    title: "Idoneidad Boletus",
    gradient: "linear-gradient(90deg, #4b4844 0%, #6b5b49 12%, #d99b26 35%, #ea580c 52%, #10b981 74%, #05f5af 100%)",
    ticks: ["0% Nula", "35% Media", "70% Óptima", "100%"],
    explain: "Combina hábitat del bosque y clima reciente. Sin color indica 0% o zona prohibida; ocre/naranja es potencial bajo-medio y verde es brotación óptima.",
  },
  static_habitat: {
    title: "Hábitat Estático",
    gradient: "linear-gradient(90deg, #4b4844 0%, #6b5b49 12%, #d99b26 35%, #ea580c 52%, #10b981 74%, #05f5af 100%)",
    ticks: ["0% Nulo", "35% Medio", "70% Óptimo", "100%"],
    explain: "Calidad fija del terreno (árbol huésped, altitud, suelo, pendiente y TWI) sin contar la lluvia reciente. Verde marca los rodales estructuralmente ideales.",
  },
  soil_moisture: {
    title: "Humedad del Suelo",
    gradient: "linear-gradient(90deg, #b45309 0%, #eab308 35%, #22c55e 60%, #0ea5e9 82%, #2563eb 100%)",
    ticks: ["0,10 Seco", "0,21 Mod.", "0,29 Ópt.", "0,42+ Sat."],
    explain: "Marrón y amarillo indican suelo seco; verde marca humedad equilibrada ideal para el micelio; azul claro y azul intenso señalan suelos muy húmedos o saturados.",
  },
  twi: {
    title: "Índice Topográfico de Humedad (TWI)",
    gradient: "linear-gradient(90deg, #b45309 0%, #eab308 35%, #22c55e 60%, #0ea5e9 82%, #2563eb 100%)",
    ticks: ["4 Cresta", "7 Ladera", "9 Vaguada", "11,5+ Hoya"],
    explain: "Mide dónde acumula agua el relieve por gravedad: marrón en crestas que drenan rápido, verde en laderas frescas y azul en vaguadas y barrancos húmedos.",
  },
  soil_temp: {
    title: "Temperatura del Suelo (°C)",
    gradient: "linear-gradient(90deg, #3b82f6 0%, #10b981 35%, #f59e0b 65%, #dc2626 100%)",
    ticks: ["≤2 °C Frío", "10 °C Ópt.", "16 °C Templ.", "≥24 °C Cál."],
    explain: "Azul muestra suelo frío o helado (<5 °C detiene el micelio); verde indica rango óptimo para fructificación; ámbar y rojo señalan calentamiento excesivo.",
  },
  solar: {
    title: "Radiación Solar Diaria (kWh/m²)",
    gradient: "linear-gradient(90deg, #0f172a 0%, #475569 40%, #facc15 70%, #f97316 100%)",
    ticks: ["1,5 Umbría", "3,7 Semis.", "5,4 Sol", "7,0+ Solana"],
    explain: "Azules y grises oscuros indican umbrías que conservan mejor la humedad; amarillo y naranja señalan solanas expuestas con mayor evaporación.",
  },
  sun_instant: {
    title: "Sombras Orográficas en Vivo",
    gradient: "linear-gradient(90deg, #0f172a 0%, #1e293b 45%, #fde047 58%, #fef08a 100%)",
    ticks: ["Sombra", "Penumbra", "Sol directo"],
    explain: "Azul muy oscuro marca laderas en sombra proyectada por el relieve a la hora solar elegida; amarillo señala laderas iluminadas por sol directo.",
  },
  legal: {
    title: "Zonificación Legal",
    swatches: [
      { color: "#22c55e", label: "Verde: Sin coto conocido (si es finca privada, permiso del dueño)" },
      { color: "#f59e0b", label: "Ámbar: Coto micológico regulado (permiso requerido)" },
      { color: "#ef4444", label: "Rojo: Prohibido (Parque Nacional / Reserva)" },
    ],
    explain: "Perímetros legales del terreno: consulta Recolector+ para verificar cupos y trámites de cada coto.",
  },
};

function buildLayerLegendHtml(layerId, opts = {}) {
  const meta = LAYER_METADATA[layerId] || LAYER_METADATA.suitability;
  const showTitle = opts.showTitle !== false;
  const titleHtml = showTitle ? `<div class="layer-legend-title">Leyenda · ${meta.title}</div>` : "";
  if (meta.swatches) {
    const swHtml = meta.swatches
      .map((sw) => `<div class="layer-swatch-row"><span class="layer-swatch-dot" style="background:${sw.color}"></span><span>${sw.label}</span></div>`)
      .join("");
    return `${titleHtml}<div class="layer-legend-swatches">${swHtml}</div><div class="layer-legend-desc">${meta.explain}</div>`;
  }
  const ticksHtml = (meta.ticks || []).map((t) => `<span>${t}</span>`).join("");
  return `
    ${titleHtml}
    <div class="layer-legend-bar" style="background:${meta.gradient}"></div>
    <div class="layer-legend-ticks">${ticksHtml}</div>
    <div class="layer-legend-desc">${meta.explain}</div>
  `;
}

function renderActiveLayerLegend(layerId) {
  const activeId = layerId || (document.getElementById("overlayLayer")?.value || "suitability");
  if (!selectedCoords) {
    const body = document.getElementById("inspectorBody");
    if (body) {
      if (activeId === "suitability") {
        body.innerHTML = `Esperando selección de punto en el mapa...`;
      } else {
        body.innerHTML = `
          <div style="font-size:12px;color:var(--muted);margin-bottom:8px">Haz clic dentro del perímetro verde para consultar este valor en un punto concreto.</div>
          <div class="layer-legend-card" style="margin-top:0">${buildLayerLegendHtml(activeId, { showTitle: true })}</div>
        `;
      }
    }
  }
}

function buildThematicLayerHeroHtml(layerId, d, st, isProhibitedZone) {
  let kicker = (LAYER_METADATA[layerId] && LAYER_METADATA[layerId].title) || "Capa temática";
  let valueHtml = "--";
  let badgeHtml = "";
  let extraLine = "";

  if (layerId === "static_habitat") {
    kicker = "Hábitat Estático del punto";
    if (isProhibitedZone) {
      valueHtml = `<span class="prohibited-score-pixel"><span class="prohibited-pixel-noise" aria-hidden="true">••%</span></span>`;
      badgeHtml = `<span class="layer-metric-badge danger">Prohibido</span>`;
    } else {
      const h = Number((d.scores && d.scores.static_habitat_pct) || 0);
      valueHtml = `${h}%`;
      const cls = h >= 70 ? "" : h >= 35 ? "warn" : "danger";
      badgeHtml = `<span class="layer-metric-badge ${cls}">${h >= 70 ? "Hábitat óptimo" : h >= 35 ? "Hábitat medio" : "Hábitat bajo"}</span>`;
      extraLine = `Huésped: <strong>${d.ecology.host_label}</strong> · Altitud: <strong>${Math.round(d.terrain.elevation_m)} m</strong> · pH <strong>${d.ecology.soil_ph}</strong>`;
    }
  } else if (layerId === "soil_moisture") {
    const sm = Number(d.microclimate.soil_moisture_m3m3);
    valueHtml = `${sm.toFixed(2)} m³/m³`;
    let cls = "";
    let lbl = "Humedad óptima";
    if (sm < 0.16) { cls = "danger"; lbl = "Suelo muy seco"; }
    else if (sm < 0.23) { cls = "warn"; lbl = "Seco / moderado"; }
    else if (sm > 0.36) { cls = "cold"; lbl = "Muy húmedo / saturado"; }
    badgeHtml = `<span class="layer-metric-badge ${cls}">${lbl}</span>`;
    extraLine = `Lluvia acumulada (25d): <strong>~${d.microclimate.api_mm} mm</strong> · TWI topográfico: <strong>${d.terrain.twi}</strong>`;
  } else if (layerId === "twi") {
    const twi = Number(d.terrain.twi);
    valueHtml = `TWI ${twi.toFixed(2)}`;
    let cls = "";
    let lbl = "Vaguada húmeda";
    if (twi < 6.0) { cls = "warn"; lbl = "Cresta / drenaje rápido"; }
    else if (twi < 7.8) { cls = "warn"; lbl = "Ladera intermedia"; }
    else if (twi >= 9.8) { cls = "cold"; lbl = "Acumulación alta"; }
    badgeHtml = `<span class="layer-metric-badge ${cls}">${lbl}</span>`;
    extraLine = `Pendiente: <strong>${d.terrain.slope_deg}°</strong> · Altitud: <strong>${Math.round(d.terrain.elevation_m)} m</strong> · Orientación: <strong>${d.terrain.aspect_deg}°</strong>`;
  } else if (layerId === "soil_temp") {
    const tc = Number(d.microclimate.soil_temp_c);
    valueHtml = `${tc.toFixed(1)} °C`;
    let cls = "";
    let lbl = "Rango térmico óptimo";
    if (tc < 5.0) { cls = "cold"; lbl = "Frío / riesgo helada"; }
    else if (tc < 8.0) { cls = "cold"; lbl = "Fresco"; }
    else if (tc > 21.0) { cls = "danger"; lbl = "Calor excesivo"; }
    else if (tc > 17.5) { cls = "warn"; lbl = "Templado-cálido"; }
    badgeHtml = `<span class="layer-metric-badge ${cls}">${lbl}</span>`;
    extraLine = `Altitud: <strong>${Math.round(d.terrain.elevation_m)} m</strong> · Viento sotobosque: <strong>${d.microclimate.effective_wind_kmh} km/h</strong>`;
  } else if (layerId === "solar") {
    const sol = Number(d.terrain.solar_daily_kwh);
    valueHtml = `${sol.toFixed(2)} kWh/m²`;
    let cls = "";
    let lbl = "Semisombra fresca";
    if (sol < 2.8) { cls = "cold"; lbl = "Umbría protegida"; }
    else if (sol > 5.0) { cls = "warn"; lbl = "Solana alta"; }
    badgeHtml = `<span class="layer-metric-badge ${cls}">${lbl}</span>`;
    extraLine = `Orientación: <strong>${d.terrain.aspect_deg}°</strong> · Pendiente: <strong>${d.terrain.slope_deg}°</strong> · Cobertura copas: <strong>${d.ecology.fcc_pct}%</strong>`;
  } else if (layerId === "sun_instant") {
    const pct = Math.round((Number(d.terrain.instant_sun_illum) || 0) * 100);
    valueHtml = `${pct}% luz`;
    const inSun = pct > 45;
    badgeHtml = `<span class="layer-metric-badge ${inSun ? "warn" : "cold"}">${inSun ? "Sol directo" : "Sombra orográfica"} (${st.hour}h)</span>`;
    extraLine = `Elevación solar: <strong>${d.terrain.sun_elev_deg}°</strong> · Orientación: <strong>${d.terrain.aspect_deg}°</strong>`;
  } else if (layerId === "legal") {
    const lLbl = d.legal.closed_day ? "Ese día no se puede" : d.legal.zone_id === 0 ? "Prohibido" : d.legal.zone_id === 1 ? "Coto regulado" : "Sin coto conocido";
    const cls = d.legal.zone_id === 0 ? "danger" : d.legal.zone_id === 1 ? "warn" : "";
    valueHtml = lLbl;
    badgeHtml = `<span class="layer-metric-badge ${cls}">${d.legal.municipality || d.zone_name || "Madrid"}</span>`;
    extraLine = `Usa la tarjeta inferior o consulta Recolector+ para verificar normativa y permisos.`;
  }

  return `
    <div class="layer-metric-hero">
      <div class="layer-metric-kicker">${kicker}</div>
      <div class="layer-metric-val">${valueHtml} ${badgeHtml}</div>
      ${extraLine ? `<div style="font-size:11.5px;color:var(--text-soft);margin-top:4px;line-height:1.45">${extraLine}</div>` : ""}
    </div>
    <div class="layer-legend-card" style="margin-top:0;margin-bottom:8px">
      ${buildLayerLegendHtml(layerId, { showTitle: false })}
    </div>
  `;
}

let lastOverlayTileUrl = "";
let summaryAbortCtrl = null;
let inspectAbortCtrl = null;

function refreshOverlay(opts = {}) {
  const fromForecastSlider = Boolean(opts.fromForecastSlider);
  const tilesOnly = Boolean(opts.tilesOnly);
  if (!fromForecastSlider) {
    overlayRev += 1;
  }
  const st = getState();
  syncCotosLegalDateFilters(st.date);
  const src = map.getSource("boletus-overlay");
  if (src) {
    const nextUrl = buildLayerTileUrl(st);
    if (nextUrl !== lastOverlayTileUrl) {
      lastOverlayTileUrl = nextUrl;
      src.setTiles([nextUrl]);
    }
  }
  if (tilesOnly) {
    return;
  }
  if (!fromForecastSlider) {
    syncForecastAndImprovingVisibility(st);
    renderActiveLayerLegend(st.layer);
    updateSpeciesCard();
    map.setPaintProperty("boletus-layer", "raster-opacity", st.opacity);
    applyBasemapVisibility(st);
    refreshImprovingSectors();
  }
  refreshSummary();
  if (selectedCoords) {
    inspectCoords(selectedCoords[0], selectedCoords[1], { skipForecast: fromForecastSlider });
  } else if (!fromForecastSlider) {
    refreshForecast();
  }
}

function formatShortEsDate(isoStr) {
  if (!isoStr || isoStr.length < 10) return isoStr || "";
  const months = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  const parts = isoStr.split("-");
  const mIdx = parseInt(parts[1], 10) - 1;
  const dNum = parseInt(parts[2], 10);
  return `${dNum} ${months[mIdx] || parts[1]}`;
}

async function refreshImprovingSectors() {
  const reqId = ++improvingReqSeq;
  const st = getState();
  if (!syncForecastAndImprovingVisibility(st)) {
    return;
  }
  const anchorDate = forecastBaseDate || st.date;
  const qs = new URLSearchParams({
    zone: st.zone,
    species: st.species,
    date: anchorDate,
    scenario: st.scenario,
    live: st.live,
    days: "10",
    top_n: "5",
  });
  try {
    const resp = await fetch(`/api/improving_sectors?${qs.toString()}`);
    const data = await resp.json();
    if (reqId !== improvingReqSeq) return;
    const box = document.getElementById("improvingSectors");
    if (data.code === "fuera_de_cobertura") {
      if (box) box.textContent = data.error;
      const spots = map.getSource("improving-spots");
      if (spots) spots.setData({ type: "FeatureCollection", features: [] });
      return;
    }
    if (data.error) return;

    const titleEl = document.getElementById("impTitle");
    const subEl = document.getElementById("impSubtitle");
    const sectors = (data.sectors || []).slice(0, 5);

    const startD = new Date(`${anchorDate}T12:00:00`);
    const endD = new Date(startD.getTime() + 10 * 86400000);
    const endIso = `${endD.getFullYear()}-${String(endD.getMonth() + 1).padStart(2, "0")}-${String(endD.getDate()).padStart(2, "0")}`;
    const rangeTxt = `${formatShortEsDate(anchorDate)} – ${formatShortEsDate(endIso)}`;

    if (titleEl) {
      titleEl.textContent =
        data.mode === "improving"
          ? `Zonas que más mejoran (${rangeTxt})`
          : `Mayor potencial previsto (${rangeTxt})`;
    }
    if (subEl) {
      subEl.textContent = "Top 5 en la comarca seleccionada · balizas azules en el mapa";
    }

    // Update map GeoJSON circles
    const src = map.getSource("improving-spots");
    if (src) {
      src.setData({
        type: "FeatureCollection",
        features: sectors.map((s) => ({
          type: "Feature",
          properties: s,
          geometry: { type: "Point", coordinates: [s.lon, s.lat] },
        })),
      });
    }

    if (sectors.length === 0) {
      box.innerHTML = "<div style='font-size:11.5px;color:#94a3b8'>Sin zonas con potencial previsto en los próximos 10 días en esta comarca.</div>";
      return;
    }

    box.innerHTML = "";
    sectors.forEach((sec, idx) => {
      const btn = document.createElement("button");
      btn.className = "imp-btn";
      const peakDateTxt = formatShortEsDate(sec.peak_date);
      const badge =
        sec.delta_pct >= 1.5
          ? `+${sec.delta_pct} pts (${peakDateTxt})`
          : `Mejor: ${peakDateTxt}`;
      btn.innerHTML = `
        <span><strong>${idx + 1}. ${sec.elev_m} m</strong> <span style="color:#94a3b8">(${sec.lat.toFixed(3)}, ${sec.lon.toFixed(3)})</span><br/><span style="color:#94a3b8">Hoy ${sec.today_pct}% → Pico ${sec.future_peak_pct}%</span></span>
        <span class="imp-delta">${badge}</span>
      `;
      btn.onclick = () => {
        const curZ = document.getElementById("zoneSelect")?.value || "";
        if (sec.zone_id && !getCustomZoneById(curZ)) {
          syncActiveZone(sec.zone_id, { refreshSummary: true, refreshImproving: false });
        }
        map.flyTo({ center: [sec.lon, sec.lat], zoom: 13.0, pitch: is3D ? 60 : 0, duration: 1200 });
        inspectCoords(sec.lon, sec.lat, { skipFly: true });
      };
      box.appendChild(btn);
    });
  } catch (err) {
    console.warn("Could not fetch improving sectors:", err);
  }
}

function updateForecastDayUI(off) {
  const labelEl = document.getElementById("fcDayLabel");
  if (selectedPointProhibited || (lastForecast && lastForecast.point_prohibited)) {
    if (labelEl) labelEl.textContent = "No disponible (zona prohibida)";
    return;
  }
  const isTodayAnchor = (forecastBaseDate || getTodayIso()) === getTodayIso();
  const d = lastForecast && lastForecast.days && lastForecast.days[off];
  if (labelEl) {
    if (d) {
      const v =
        d.point_suitability_pct !== undefined
          ? d.point_suitability_pct
          : d.max_suitability_pct !== undefined
          ? d.max_suitability_pct
          : d.mean_suitability_pct;
      const confPart =
        d.confidence_label && d.uncertainty_pct > 0
          ? ` ±${d.uncertainty_pct}% · ${forecastTrust(d.confidence_label)}`
          : d.confidence_label
          ? ` · ${forecastTrust(d.confidence_label)}`
          : "";
      const frostPart = (d.closed ? " · Ese día no se puede ir" : "") + (d.frost_alert ? " · ❄ Helada" : "");
      if (off === 0 && isTodayAnchor) {
        labelEl.textContent = `Hoy (+0d · ${v}%${confPart}${frostPart})`;
      } else {
        labelEl.textContent = `${formatShortEsDate(d.date)} (+${off}d · ${v}%${confPart}${frostPart})`;
      }
    } else if (off === 0 && isTodayAnchor) {
      labelEl.textContent = "Hoy (+0d)";
    } else {
      labelEl.textContent = `${formatShortEsDate(addDaysIso(forecastBaseDate, off))} (+${off}d)`;
    }
  }
  const chartEl = document.getElementById("fcChart");
  if (chartEl) {
    chartEl.querySelectorAll(".fc-dot").forEach((dot) => {
      const idx = parseInt(dot.getAttribute("data-day-idx"), 10);
      const active = idx === off;
      const baseFill = dot.getAttribute("data-base-fill") || "#10b981";
      dot.setAttribute("r", active ? "4.8" : "3.1");
      dot.setAttribute("fill", active ? "#fbbf24" : baseFill);
      dot.setAttribute("stroke", active ? "#0f172a" : "rgba(15,23,42,0.55)");
      dot.setAttribute("stroke-width", active ? "1.4" : "0.6");
    });
    const guide = chartEl.querySelector("#fcActiveGuide");
    const activeDot = chartEl.querySelector(`.fc-dot[data-day-idx="${off}"]`);
    if (guide && activeDot) {
      const cx = activeDot.getAttribute("cx");
      guide.setAttribute("x1", cx);
      guide.setAttribute("x2", cx);
      guide.setAttribute("opacity", "0.75");
    }
  }
}

let fcTileTimer = null;
let fcCommitTimer = null;
let fcCommittedOffset = 0;
let fcPrewarmToken = 0;

function lonLatToTileXY(lon, lat, z) {
  const n = Math.pow(2, z);
  const x = Math.floor(((lon + 180) / 360) * n);
  const latRad = (lat * Math.PI) / 180;
  const y = Math.floor(((1 - Math.log(Math.tan(latRad) + 1 / Math.cos(latRad)) / Math.PI) / 2) * n);
  return [x, y];
}

function prewarmForecastTiles(days) {
  if (!days || days.length <= 1 || !map || !map.getBounds) return;
  const token = ++fcPrewarmToken;
  const stBase = getState();
  if (stBase.layer !== "suitability" || !isLiveTenDayWindowActive(stBase)) return;
  const z = Math.max(9, Math.min(13, Math.round(map.getZoom())));
  const b = map.getBounds();
  const [x0, y1] = lonLatToTileXY(b.getWest(), b.getSouth(), z);
  const [x1, y0] = lonLatToTileXY(b.getEast(), b.getNorth(), z);
  const coords = [];
  for (let x = Math.min(x0, x1); x <= Math.max(x0, x1); x++) {
    for (let y = Math.min(y0, y1); y <= Math.max(y0, y1); y++) {
      coords.push([x, y]);
    }
  }
  // Keep background prewarm light (max 12 viewport tiles per day)
  if (coords.length === 0 || coords.length > 12) return;

  days.slice(1).forEach((dayObj, idx) => {
    setTimeout(() => {
      if (token !== fcPrewarmToken) return;
      const tpl = buildLayerTileUrl({ ...stBase, date: dayObj.date });
      coords.forEach(([x, y]) => {
        const url = tpl.replace("{z}", String(z)).replace("{x}", String(x)).replace("{y}", String(y));
        fetch(url, { credentials: "same-origin", priority: "low" }).catch(() => {});
      });
    }, 180 + idx * 130);
  });
}

function applyForecastOffset(off, opts = {}) {
  const commit = opts.commit !== false;
  const baseDate = forecastBaseDate || getTodayIso();
  const d = lastForecast && lastForecast.days && lastForecast.days[off];
  const targetIso = d ? d.date : addDaysIso(baseDate, off);
  const dateInput = document.getElementById("targetDate");
  if (dateInput) {
    dateInput.value = targetIso;
  }
  const dayChanged = appliedForecastOffset !== off;
  appliedForecastOffset = off;
  updateForecastDayUI(off);

  if (!commit) {
    if (dayChanged) {
      refreshOverlay({ fromForecastSlider: true, tilesOnly: true });
    }
    return;
  }
  if (!dayChanged && fcCommittedOffset === off) {
    return;
  }
  fcCommittedOffset = off;
  refreshOverlay({ fromForecastSlider: true, tilesOnly: false });
}

async function refreshForecast() {
  const reqId = ++forecastReqSeq;
  const st = getState();
  if (!syncForecastAndImprovingVisibility(st)) {
    return;
  }
  const baseDate = forecastBaseDate || st.date;
  const qs = new URLSearchParams({
    zone: st.zone,
    species: st.species,
    date: baseDate,
    scenario: st.scenario,
    live: st.live,
    days: "10",
  });
  if (selectedCoords) {
    qs.set("lon", selectedCoords[0].toFixed(5));
    qs.set("lat", selectedCoords[1].toFixed(5));
  }
  try {
    const resp = await fetch(`/api/forecast?${qs.toString()}`);
    const data = await resp.json();
    if (reqId !== forecastReqSeq) return;
    if (data.code === "fuera_de_cobertura") {
      lastForecast = null;
      document.getElementById("fcTrend").textContent = data.error;
      document.getElementById("fcPeak").textContent = "";
      document.getElementById("fcChart").innerHTML = "";
      return;
    }
    if (data.error || !data.days || data.days.length === 0) return;
    lastForecast = data;

    const days = data.days;
    const fcSlider = document.getElementById("fcOffset");
    if (selectedPointProhibited || data.point_prohibited) {
      const titleEl = document.getElementById("fcTitle");
      if (titleEl) titleEl.textContent = "Proyección +10 días (zona prohibida)";
      const trendEl = document.getElementById("fcTrend");
      if (trendEl) trendEl.textContent = "Sin predicción disponible";
      const peakEl = document.getElementById("fcPeak");
      if (peakEl) peakEl.textContent = "Recolección prohibida en este punto";
      const confRowHide = document.getElementById("fcConfidenceRow");
      if (confRowHide) confRowHide.hidden = true;
      const bandLegHide = document.getElementById("fcBandLegend");
      if (bandLegHide) bandLegHide.hidden = true;
      const chartEl = document.getElementById("fcChart");
      if (chartEl) {
        chartEl.innerHTML = `<div class="fc-prohibited-blank"><span>Zona prohibida · Sin datos de predicción</span></div>`;
      }
      if (fcSlider) fcSlider.disabled = true;
      updateForecastDayUI(0);
      return;
    }
    if (fcSlider) {
      fcSlider.disabled = false;
      fcSlider.max = String(Math.max(0, days.length - 1));
      if (parseInt(fcSlider.value, 10) >= days.length) {
        fcSlider.value = "0";
        appliedForecastOffset = 0;
      }
    }
    const activeOff = fcSlider ? parseInt(fcSlider.value, 10) || 0 : 0;
    const hasPoint = days[0].point_suitability_pct !== undefined;
    const primaryVal = (d) =>
      hasPoint
        ? d.point_suitability_pct
        : d.max_suitability_pct !== undefined
        ? d.max_suitability_pct
        : d.mean_suitability_pct;

    const titleEl = document.getElementById("fcTitle");
    if (titleEl) {
      titleEl.textContent = hasPoint
        ? "Proyección +10 días en el lugar marcado"
        : "Proyección +10 días (mejor sector recolectable)";
    }

    const delta = primaryVal(days[days.length - 1]) - primaryVal(days[0]);
    const trendTxt =
      delta >= 2.0
        ? `En ascenso (+${delta.toFixed(1)} pts en ${days.length - 1} días)`
        : delta <= -2.0
        ? `En descenso (${delta.toFixed(1)} pts en ${days.length - 1} días)`
        : `Estable (${delta >= 0 ? "+" : ""}${delta.toFixed(1)} pts)`;
    document.getElementById("fcTrend").textContent = trendTxt;

    const peakDay = days.reduce((best, cur) => (primaryVal(cur) > primaryVal(best) ? cur : best), days[0]);
    document.getElementById("fcPeak").textContent =
      `Mejor día: +${peakDay.day_offset}d (${peakDay.date.slice(5)}) · ${primaryVal(peakDay)}%`;

    const confRow = document.getElementById("fcConfidenceRow");
    const bandLeg = document.getElementById("fcBandLegend");
    const confSummary = data.confidence_summary || {};
    const hasAiBand = Boolean(
      confSummary.has_ai_spread && days.some((d) => d.band_low_pct !== undefined && d.band_high_pct !== undefined)
    );
    if (bandLeg) bandLeg.hidden = !hasAiBand;
    if (confRow) {
      if (hasAiBand) {
        confRow.hidden = false;
        const dotEl = document.getElementById("fcConfDot");
        const lblEl = document.getElementById("fcConfLabel");
        const deltaEl = document.getElementById("fcConfDelta");
        if (dotEl) dotEl.className = `fc-conf-dot ${confSummary.level || "media"}`;
        if (lblEl) lblEl.textContent = `Previsión del tiempo a 5–10 días: fiabilidad ${(confSummary.label || "Media").toLowerCase()}`;
        if (deltaEl) {
          const avgSp = Number(confSummary.avg_uncertainty_pct || 0);
          deltaEl.textContent = avgSp > 0 ? `Margen ±${Math.round(avgSp)}%` : "Consenso alto";
        }
      } else {
        confRow.hidden = true;
      }
    }

    const W = 264;
    const H = 96;
    const padL = 26;
    const padR = 8;
    const padT = 8;
    const padB = 18;
    const innerW = W - padL - padR;
    const innerH = H - padT - padB;
    const maxSuit = 100;
    const maxRain = Math.max(15, ...days.map((d) => d.precip_mm));

    const pts = days.map((d, i) => {
      const x = padL + (i / Math.max(days.length - 1, 1)) * innerW;
      const y = padT + innerH * (1 - primaryVal(d) / maxSuit);
      return [x, y];
    });
    const poly = pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");

    // Multi-model meteorological uncertainty band (segmented by day confidence: alta/media/baja)
    let uncertaintyBandSvg = "";
    if (hasAiBand) {
      const bandColors = {
        alta: { fill: "rgba(16,185,129,0.20)", stroke: "rgba(16,185,129,0.55)" },
        media: { fill: "rgba(245,158,11,0.24)", stroke: "rgba(245,158,11,0.62)" },
        baja: { fill: "rgba(201,100,66,0.28)", stroke: "rgba(201,100,66,0.68)" },
      };
      const hiPts = days.map((d, i) => {
        const hi = d.band_high_pct !== undefined ? d.band_high_pct : primaryVal(d);
        return [pts[i][0], padT + innerH * (1 - hi / maxSuit)];
      });
      const loPts = days.map((d, i) => {
        const lo = d.band_low_pct !== undefined ? d.band_low_pct : primaryVal(d);
        return [pts[i][0], padT + innerH * (1 - lo / maxSuit)];
      });
      const segPolys = [];
      for (let i = 0; i < days.length - 1; i++) {
        const lvl = days[i + 1].confidence_level || days[i].confidence_level || "media";
        const pal = bandColors[lvl] || bandColors.media;
        const coords = [
          `${hiPts[i][0].toFixed(1)},${hiPts[i][1].toFixed(1)}`,
          `${hiPts[i + 1][0].toFixed(1)},${hiPts[i + 1][1].toFixed(1)}`,
          `${loPts[i + 1][0].toFixed(1)},${loPts[i + 1][1].toFixed(1)}`,
          `${loPts[i][0].toFixed(1)},${loPts[i][1].toFixed(1)}`,
        ].join(" ");
        segPolys.push(`<polygon points="${coords}" fill="${pal.fill}" stroke="none" />`);
      }
      const hiLine = hiPts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
      const loLine = loPts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
      uncertaintyBandSvg = `
        <g class="fc-uncertainty-band">
          ${segPolys.join("")}
          <polyline fill="none" stroke="rgba(148,163,184,0.42)" stroke-width="0.8" stroke-dasharray="2,2" points="${hiLine}" />
          <polyline fill="none" stroke="rgba(148,163,184,0.42)" stroke-width="0.8" stroke-dasharray="2,2" points="${loLine}" />
        </g>
      `;
    }

    const zonePts = days.map((d, i) => {
      const x = padL + (i / Math.max(days.length - 1, 1)) * innerW;
      const refPct = d.max_suitability_pct !== undefined ? d.max_suitability_pct : d.mean_suitability_pct;
      const y = padT + innerH * (1 - refPct / maxSuit);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(" ");

    const gridLines = [0, 50, 100]
      .map((val) => {
        const y = padT + innerH * (1 - val / maxSuit);
        return `
          <line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="rgba(148,163,184,0.16)" stroke-width="1" />
          <text x="${padL - 4}" y="${(y + 3).toFixed(1)}" text-anchor="end" fill="#64748b" font-size="8.5">${val}%</text>
        `;
      })
      .join("");

    const bars = days
      .map((d, i) => {
        const x = padL + (i / Math.max(days.length - 1, 1)) * innerW - 4;
        const bh = (d.precip_mm / maxRain) * (innerH * 0.65);
        const y = padT + innerH - bh;
        const valLbl = hasPoint ? "lugar marcado" : "mejor sector recolectable";
        return `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="8" height="${bh.toFixed(1)}" rx="2" fill="rgba(56,189,248,0.48)"><title>${d.date}: lluvia prevista ${d.precip_mm} mm | ${valLbl} ${primaryVal(d)}%</title></rect>`;
      })
      .join("");

    const dotFillByConf = { alta: "#10b981", media: "#f59e0b", baja: "#c96442" };
    const dots = pts
      .map((p, i) => {
        const d = days[i];
        const dFill = d.closed ? "#8A877D" : hasAiBand && d.confidence_level ? (dotFillByConf[d.confidence_level] || "#10b981") : "#10b981";
        const confTip =
          hasAiBand && d.confidence_label
            ? ` | ${forecastTrust(d.confidence_label)}${d.uncertainty_pct > 0 ? ` (±${d.uncertainty_pct}%)` : ""}`
            : "";
        const frostTip =
          d.frost_alert
            ? ` | Helada nocturna (~${d.temp_min_c}°C)`
            : d.frost_risk_level === "moderado"
            ? ` | Posible helada débil (~${d.temp_min_c}°C)`
            : "";
        const zoneBestPct = d.max_suitability_pct !== undefined ? d.max_suitability_pct : d.mean_suitability_pct;
        const primaryTip = hasPoint
          ? `lugar marcado ${primaryVal(d)}% | mejor sector ${zoneBestPct}%`
          : `mejor sector recolectable ${primaryVal(d)}%`;
        return `<circle class="fc-dot" data-day-idx="${i}" data-base-fill="${dFill}" cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3.1" fill="${dFill}" stroke="rgba(15,23,42,0.55)" stroke-width="0.6" style="cursor:pointer"><title>Día +${d.day_offset} (${d.date}): ${d.closed ? "ese día no se puede ir | " : ""}${primaryTip} | lluvia ${d.precip_mm} mm${confTip}${frostTip}</title></circle>`;
      })
      .join("");

    const midIdx = Math.floor((days.length - 1) / 2);
    const xLabels = [0, midIdx, days.length - 1]
      .filter((v, idx, arr) => v >= 0 && v < days.length && arr.indexOf(v) === idx)
      .map((i) => {
        const x = padL + (i / Math.max(days.length - 1, 1)) * innerW;
        const lbl = i === 0 ? "Hoy" : `+${days[i].day_offset}d`;
        return `<text x="${x.toFixed(1)}" y="${H - 3}" text-anchor="middle" fill="#94a3b8" font-size="9">${lbl}</text>`;
      })
      .join("");

    const zoneLine = hasPoint
      ? `<polyline fill="none" stroke="#94a3b8" stroke-width="1.3" stroke-dasharray="3,2" points="${zonePts}" />`
      : "";

    const activeX = pts[activeOff] ? pts[activeOff][0].toFixed(1) : padL.toFixed(1);
    document.getElementById("fcChart").innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" style="display:block">
        ${gridLines}
        ${bars}
        ${uncertaintyBandSvg}
        <line id="fcActiveGuide" x1="${activeX}" y1="${padT}" x2="${activeX}" y2="${(padT + innerH).toFixed(1)}" stroke="#fbbf24" stroke-width="1.1" stroke-dasharray="2,2" opacity="0.75" />
        ${zoneLine}
        <polyline fill="none" stroke="#10b981" stroke-width="2" points="${poly}" />
        ${dots}
        ${xLabels}
      </svg>
    `;
    document.querySelectorAll("#fcChart .fc-dot").forEach((dotEl) => {
      dotEl.addEventListener("click", () => {
        const idx = parseInt(dotEl.getAttribute("data-day-idx"), 10);
        if (!Number.isFinite(idx)) return;
        const sl = document.getElementById("fcOffset");
        if (sl) sl.value = String(idx);
        if (fcTileTimer) { clearTimeout(fcTileTimer); fcTileTimer = null; }
        if (fcCommitTimer) { clearTimeout(fcCommitTimer); fcCommitTimer = null; }
        applyForecastOffset(idx, { commit: true });
      });
    });
    updateForecastDayUI(activeOff);
    fcCommittedOffset = activeOff;
    prewarmForecastTiles(days);
  } catch (err) {
    console.warn("Forecast fetch failed:", err);
  }
}

function updateTopSectorsHeading(targetDateIso) {
  const titleEl = document.getElementById("topSectorsTitle");
  const subEl = document.getElementById("topSectorsSubtitle");
  const iso = targetDateIso || getTodayIso();
  const isToday = iso === getTodayIso();
  const dateLbl = formatShortEsDate(iso);
  if (titleEl) {
    titleEl.textContent = isToday
      ? "Mejores sectores hoy (zona seleccionada)"
      : `Mejores sectores · ${dateLbl} (zona seleccionada)`;
  }
  if (subEl) {
    subEl.textContent = isToday
      ? "Top 5 hoy en cuadrículas legales de 500 m"
      : `Top 5 previsto para el ${dateLbl} en cuadrículas legales de 500 m`;
  }
}

function setWeatherBadgeState(mode, text, color) {
  const wb = document.getElementById("weatherBadge");
  if (!wb) return;
  wb.innerHTML = "";
  const dot = document.createElement("span");
  dot.className = `weather-dot ${mode || ""}`.trim();
  dot.setAttribute("aria-hidden", "true");
  const txt = document.createElement("span");
  txt.textContent = text;
  wb.appendChild(dot);
  wb.appendChild(txt);
  wb.style.color = color || "#94a3b8";
}

function haversineKm(lon1, lat1, lon2, lat2) {
  const toRad = (v) => (v * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
  return 6371.0 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

async function refreshSummary() {
  const reqId = ++summaryReqSeq;
  const st = getState();
  updateTopSectorsHeading(st.date);
  const qs = new URLSearchParams({
    zone: st.zone,
    species: st.species,
    date: st.date,
    scenario: st.scenario,
    live: st.live,
  });
  if (forecastBaseDate) {
    qs.set("base_date", forecastBaseDate);
  }
  let data;
  try {
    if (summaryAbortCtrl) summaryAbortCtrl.abort();
    summaryAbortCtrl = new AbortController();
    const resp = await fetch(`/api/summary?${qs.toString()}`, { signal: summaryAbortCtrl.signal });
    data = await resp.json();
    if (reqId !== summaryReqSeq) return;
    if (data.code === "fuera_de_cobertura") {
      showClosedDay(null);
      ["statHa", "statMax", "statRain", "statTemp"].forEach((id) => {
        document.getElementById(id).textContent = "—";
      });
      document.getElementById("topSectors").textContent = data.error;
      showNotice(data.error);
      return;
    }
    if (!resp.ok || data.error) {
      if (st.live === "true") setWeatherBadgeState("offline", "Estado: Desconectado", "#f87171");
      return;
    }
  } catch (err) {
    if (err && err.name === "AbortError") return;
    if (reqId !== summaryReqSeq) return;
    if (st.live === "true") setWeatherBadgeState("offline", "Estado: Desconectado", "#f87171");
    return;
  }

  showClosedDay(data.closed_day);
  document.getElementById("statHa").textContent = data.closed_day ? "—" : `${data.stats.optimal_harvestable_ha} ha`;
  document.getElementById("statMax").textContent = data.closed_day ? "—" : `${data.stats.max_suitability_pct}%`;
  document.getElementById("statRain").textContent = `${data.mean_precip_25d_mm} mm`;
  document.getElementById("statTemp").textContent = `${data.stats.mean_soil_temp_c} °C`;
  const srcLabel = String(data.weather_source_label || data.weather_source || "");
  const wMode = String(data.weather_mode || "").toLowerCase();
  if (st.live === "true") {
    const isLiveAemet = wMode === "live_aemet";
    const isLiveNoAemet = wMode === "live_no_aemet";
    const isCacheAemet = wMode === "cache_aemet";
    const isCacheNoAemet = wMode === "cache_no_aemet";
    const isStorePartial = wMode === "partial_offline";
    const isStoreFull = isCacheAemet || isCacheNoAemet;
    const isLiveApi = isLiveAemet || isLiveNoAemet;
    const aemetActive = Boolean(
      isLiveAemet ||
      isCacheAemet ||
      (weatherStatusInfo && weatherStatusInfo.aemet_configured && !weatherStatusInfo.aemet_is_expired && isLiveApi)
    );
    const aemetExpired = Boolean(weatherStatusInfo && weatherStatusInfo.aemet_is_expired);
    const disconnected =
      !isLiveApi && !isStoreFull && !isStorePartial;
    if (aemetExpired) {
      setWeatherBadgeState("offline", "Estado: Clave AEMET caducada", "#f87171");
    } else if (disconnected) {
      setWeatherBadgeState("offline", "Estado: Desconectado (climatología)", "#f87171");
    } else if (isStorePartial) {
      setWeatherBadgeState("warn", "Estado: Sin red (pasado real + climatología)", "#fbbf24");
    } else if (isStoreFull) {
      setWeatherBadgeState(
        "warn",
        aemetActive ? "Estado: Caché local (AEMET)" : "Estado: Caché local (sin AEMET)",
        "#fbbf24"
      );
    } else if (!aemetActive) {
      setWeatherBadgeState("warn", "Estado: Activo (sin AEMET)", "#fbbf24");
    } else if (weatherStatusInfo && weatherStatusInfo.aemet_expiring_soon) {
      setWeatherBadgeState("active", `Estado: Activo · AEMET (${weatherStatusInfo.aemet_days_remaining} d)`, "#fbbf24");
    } else {
      setWeatherBadgeState("active", "Estado: Activo · AEMET conectada", "#6ee7b7");
    }
  } else {
    setWeatherBadgeState("", `Fuente activa: ${srcLabel}`, "#94a3b8");
  }

  const secDiv = document.getElementById("topSectors");
  const isToday = st.date === getTodayIso();
  if (!data.top_sectors || data.top_sectors.length === 0) {
    let hint = "Sin sectores óptimos bajo este escenario o época.";
    if (data.closed_day) {
      hint = `${data.closed_day.text} Puedes ir desde el ${data.closed_day.next_open_text}.`;
    } else if (st.zone === "sierra_oeste" && st.species !== "aereus") {
      hint = "Sierra Oeste es hábitat cálido de encinar/castañar: cambia a <strong>Boletus aereus</strong>, capa <em>Hábitat Estático</em> o escenario <em>Otoño óptimo</em>.";
    } else if (st.live === "true" && st.layer === "suitability") {
      hint = isToday
        ? "Bajo la meteorología real actual no hay brotación activa en esta comarca. Cambia a <em>Hábitat Estático</em> o <em>Simulación: Otoño óptimo</em> para explorar los rodales."
        : `Para el ${formatShortEsDate(st.date)} no hay brotación activa prevista en esta comarca. Prueba otra fecha o explora los rodales en modo Avanzado.`;
    }
    secDiv.innerHTML = `<div style='font-size:11.5px;color:#fbbf24;line-height:1.45'>${hint}</div>`;
    return;
  }
  secDiv.innerHTML = "";
  data.top_sectors.slice(0, 5).forEach((sec, idx) => {
    const btn = document.createElement("button");
    btn.className = "sector-btn";
    const pct = sec.point_suitability_pct !== undefined ? sec.point_suitability_pct : sec.mean_suitability_pct;
    btn.innerHTML = `<span>${idx + 1}. ${sec.elev_m} m (${sec.lat.toFixed(3)}, ${sec.lon.toFixed(3)})</span><strong>${pct}%</strong>`;
    btn.onclick = () => {
      map.flyTo({ center: [sec.lon, sec.lat], zoom: 13.5, pitch: is3D ? 62 : 0 });
      inspectCoords(sec.lon, sec.lat, { skipFly: true });
    };
    secDiv.appendChild(btn);
  });
}

async function inspectCoords(lon, lat, opts = {}) {
  const reqId = ++inspectReqSeq;
  selectedCoords = [lon, lat];

  // Place/move the architectural pin immediately so switching comarcas or clicking the map feels instant
  // instead of waiting for /api/inspect to finish behind tile requests.
  if (typeof map !== "undefined" && map) {
    const prevLL = marker ? marker.getLngLat() : null;
    const samePos = prevLL && Math.abs(prevLL.lng - lon) < 1e-6 && Math.abs(prevLL.lat - lat) < 1e-6;
    if (!marker) {
      const pinEl = createArchitecturalPinElement(true);
      marker = new maplibregl.Marker({ element: pinEl, anchor: "bottom", offset: [0, 5], opacityWhenCovered: "1" })
        .setLngLat([lon, lat])
        .addTo(map);
      marker._color = "#34d399";
    } else if (!samePos) {
      marker.setLngLat([lon, lat]);
    }
  }

  const st = getState();
  const qs = new URLSearchParams({
    lon: lon.toFixed(5),
    lat: lat.toFixed(5),
    zone: st.zone,
    species: st.species,
    date: st.date,
    scenario: st.scenario,
    hour: st.hour,
    live: st.live,
  });
  if (forecastBaseDate) {
    qs.set("base_date", forecastBaseDate);
  }

  let d;
  try {
    if (inspectAbortCtrl) inspectAbortCtrl.abort();
    inspectAbortCtrl = new AbortController();
    const resp = await fetch(`/api/inspect?${qs.toString()}`, { signal: inspectAbortCtrl.signal, priority: "high" });
    d = await resp.json();
  } catch (err) {
    if (err && err.name === "AbortError") return;
    throw err;
  }
  if (reqId !== inspectReqSeq) return;
  const body = document.getElementById("inspectorBody");

  const nextMarkerColor = d.in_bounds ? "#34d399" : "#f59e0b";
  const prevLL = marker ? marker.getLngLat() : null;
  const samePos = prevLL && Math.abs(prevLL.lng - lon) < 1e-6 && Math.abs(prevLL.lat - lat) < 1e-6;
  if (!marker || !samePos || marker._color !== nextMarkerColor) {
    if (marker) marker.remove();
    const pinEl = createArchitecturalPinElement(Boolean(d.in_bounds));
    marker = new maplibregl.Marker({ element: pinEl, anchor: "bottom", offset: [0, 5], opacityWhenCovered: "1" })
      .setLngLat([lon, lat])
      .addTo(map);
    marker._color = nextMarkerColor;
  }

  if (!d.in_bounds) {
    selectedCoords = null;
    selectedPointProhibited = false;
    lastInspectedPoint = {
      lon,
      lat,
      zoneId: st.zone || "",
      zoneName: d.nearest_zone || "",
      species: st.species || "edulis",
      speciesName: formatSpeciesName(st.species || "edulis"),
      date: st.date || getTodayIso(),
      isProhibited: false,
      suitabilityPct: null,
      inBounds: false,
    };
    updateSharePointButton();
    refreshForecast();
    body.innerHTML = `
      <div class="out-box">
        <strong style="color:#fbbf24">${d.edge_without_data ? "Aquí no hay datos" : "Ubicación fuera de zona analizada"}</strong><br/>
        Coordenadas seleccionadas: <code>${d.lat}, ${d.lon}</code><br/><br/>
        ${d.edge_without_data ? d.message : `El mapa base cubre todo el territorio para orientación, pero Boletáculo® (nuestro motor basado en IA) solo evalúa las zonas piloto activas delimitadas.<br/><br/>
        Distancia a <strong>${d.nearest_zone}</strong>: <strong>${d.distance_km} km</strong>.`}
        <button class="btn-3d" id="goPilotBtn">Centrar en zona piloto activa</button>
      </div>
    `;
    document.getElementById("goPilotBtn").onclick = () => {
      flyToPreset(d.nearest_zone_id || "guadarrama_lozoya");
      inspectCoords(d.pilot_center[0], d.pilot_center[1]);
    };
    return;
  }

  // Keep active favorite zone when inspecting inside it; otherwise switch & move camera to target comarca
  const activeCz = getCustomZoneById(st.zone);
  const insideActiveCz = Boolean(
    activeCz &&
    haversineKm(activeCz.center_lon, activeCz.center_lat, lon, lat) <= Number(activeCz.radius_km || 1.5) + 0.1
  );
  if (!insideActiveCz && d.zone_id && CAMERA_PRESETS[d.zone_id] && d.zone_id !== st.zone) {
    syncActiveZone(d.zone_id, { showToast: true, zoneName: d.zone_name });
    refreshForecast();
    if (!opts.skipFly && typeof map !== "undefined" && map && map.flyTo) {
      const p = CAMERA_PRESETS[d.zone_id];
      map.flyTo({
        center: p.center,
        zoom: p.zoom,
        pitch: is3D ? p.pitch : 0,
        bearing: is3D ? p.bearing : 0,
        duration: 950,
      });
    }
  }

  let legalClass = "badge-ok";
  if (d.legal.zone_id === 0) legalClass = "badge-ban";
  else if (d.legal.zone_id === 1) legalClass = "badge-warn";

  const cleanFactorLabel = (name) =>
    String(name || "").replace(/Lluvia antecedente \(API\)/gi, "Lluvia acumulada (25 días)").replace(/\s*\(API(?:-25)?\)/gi, "");

  const scores = d.scores || {};
  const tierBarWidth = { 5: 100, 4: 80, 3: 58, 2: 34, 1: 14 };
  const tierBarColor = { 5: "#10b981", 4: "#10b981", 3: "#f59e0b", 2: "#f59e0b", 1: "#ef4444" };
  const spInfo = getSpeciesInfo(st.species);
  const isGrasslandSp = spInfo.guild === "grassland_eryngium";
  const breakdownHtml = Object.entries(scores.breakdown_pct || {})
    .map(([k, val]) => {
      const displayK = cleanFactorLabel(k);
      const tip = (getFactorExplanation(displayK, st.species) || getFactorExplanation(k, st.species) || "").replace(/"/g, "&quot;");
      let widthPct = 0;
      let fillColor = "#ef4444";
      let valueLabel = "--";
      if (val && typeof val === "object" && typeof val.level === "number") {
        const lvl = Math.max(1, Math.min(5, Math.round(val.level)));
        widthPct = tierBarWidth[lvl] || 14;
        fillColor = tierBarColor[lvl] || "#ef4444";
        valueLabel = String(val.tier || "");
      } else {
        const num = Number(val) || 0;
        widthPct = Math.max(0, Math.min(100, num));
        fillColor = num < 35 ? "#ef4444" : num < 70 ? "#f59e0b" : "#10b981";
        valueLabel = `${Math.round(num)}%`;
      }
      return `
      <div class="factor-row">
        <div class="row">
          <span class="factor-name">${displayK}<span class="info-tip" data-tip="${tip}" aria-label="${tip}">?</span></span>
          <span>${valueLabel}</span>
        </div>
        <div class="bar-wrap"><div class="bar-fill" style="width:${widthPct}%;background:${fillColor}"></div></div>
      </div>`;
    })
    .join("");

  const limNameRaw = scores.limiting_factor || "";
  const limName = cleanFactorLabel(limNameRaw);
  const limDesc = getFactorExplanation(limName, st.species) || getFactorExplanation(limNameRaw, st.species) || "";

function normalizeTextToken(str) {
  return String(str || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
}

function findMatchingActivePermit(legalInfo, targetDateIso, zoneId) {
  if (!legalInfo || legalInfo.zone_id === 0) return null;
  const permits = (accountState && Array.isArray(accountState.permits)) ? accountState.permits : [];
  if (!permits.length) return null;
  // Official cotos list what a valid permit must mention; a neighbouring town's permit never counts
  const official = Array.isArray(legalInfo.permit_tokens) ? legalInfo.permit_tokens : null;

  const checkDate = (targetDateIso || getTodayIso()).slice(0, 10);
  const haystack = normalizeTextToken(
    [legalInfo.municipality, legalInfo.label, legalInfo.permit_note, zoneId].filter(Boolean).join(" ")
  );
  const tokens = [
    "rascafria", "lozoya", "guadarrama", "miraflores", "canencia",
    "pedriza", "rincon", "montejo", "puebla", "oeste", "cenicientos",
    "cadalso", "rozas", "micocyl", "madrid", "navafria", "espinar"
  ].filter((t) => haystack.includes(t));

  return permits.find((p) => {
    if (!p || p.is_demo) return false;
    if (p.valid_from && checkDate < String(p.valid_from).slice(0, 10)) return false;
    if (p.valid_to && checkDate > String(p.valid_to).slice(0, 10)) return false;
    if (official) {
      const own = normalizeTextToken([p.coto_name, p.municipality].filter(Boolean).join(" ")).replace("valle del lozoya", "");
      return official.some((t) => own.includes(t));
    }
    const pText = normalizeTextToken([p.coto_name, p.municipality, p.notes].filter(Boolean).join(" "));
    if (!pText) return false;
    if (tokens.some((t) => pText.includes(t))) return true;
    const muniWords = normalizeTextToken(legalInfo.municipality || "").split(/[^a-z0-9]+/).filter((w) => w.length >= 4);
    return muniWords.some((w) => pText.includes(w));
  }) || null;
}

  const matchedPermit = isUserSignedIn ? findMatchingActivePermit(d.legal, st.date, d.zone_id || st.zone) : null;
  const isProhibitedZone = d.legal.zone_id === 0;
  const isRegulatedCoto = d.legal.zone_id === 1;
  const cotoUnconfirmed = Array.isArray(d.legal.permit_tokens) && !d.legal.permit_tokens.length;
  const autumnOnlyHtml = d.legal.autumn_only ? "<div><strong>Aquí solo se permite recolectar en otoño.</strong></div>" : "";
  const cotoDisplayName = d.legal.municipality
    ? `Coto de ${d.legal.municipality}`
    : (d.legal.label || "Coto Micológico Municipal");

  // The portal's own form; for some cotos it opens on the day being looked at
  const safePermitUrl = typeof d.legal.permit_url === "string" && /^https:\/\//i.test(d.legal.permit_url) ? d.legal.permit_url : "";
  const sellsOnline = String(d.legal.permit_button || "").startsWith("Sacar");
  const buyCotoLabel = String(d.legal.municipality || d.legal.label || "Coto micológico");
  const buyHtml = d.legal.permit_button && safePermitUrl
    ? `<a class="legal-buy" href="${escapeRecHtml(safePermitUrl)}" target="_blank" rel="noopener noreferrer"${sellsOnline ? ` data-permit-assistant="1" data-bpa-coto="${escapeRecHtml(buyCotoLabel)}" data-bpa-url="${escapeRecHtml(safePermitUrl)}" data-bpa-button="${escapeRecHtml(d.legal.permit_button)}" data-bpa-date="${escapeRecHtml(st.date || "")}" data-bpa-valid-to="${escapeRecHtml(st.date || "")}" data-bpa-quota="5"` : ""}>${escapeRecHtml(d.legal.permit_button)}&nbsp;&#8599;</a>`
    : "";

  let legalSectionHtml = "";
  if (d.legal.closed_day) {
    legalSectionHtml = `
      <div class="badge ${legalClass}">${d.legal.label}</div>
      <div class="prohibited-report-card">${d.legal.permit_note}</div>
    `;
  } else if (isProhibitedZone) {
    const contactParams = new URLSearchParams({
      motivo: "coto_prohibido",
      zona: String(d.zone_name || st.zone || ""),
      zona_id: String(d.zone_id || st.zone || ""),
      coto: String(d.legal.municipality || d.legal.label || "Zona protegida"),
      lat: String(d.lat),
      lon: String(d.lon),
      especie: String(d.species_name || st.species || ""),
      fecha: String(st.date || ""),
      legal: String(d.legal.label || ""),
    });
    legalSectionHtml = `
      <div class="badge ${legalClass}">${d.legal.label}</div>
      <div class="prohibited-report-card">
        <strong>Zona marcada como prohibida</strong>
        <div style="margin-top:3px">El porcentaje y la gráfica de previsión permanecen ocultos porque la recolección está prohibida aquí. ¿Crees que este límite o coto está mal catalogado?</div>
        <a class="prohibited-report-link" href="/contacto?${contactParams.toString()}" target="_blank" rel="noopener">Notificar error / Contáctanos &rarr;</a>
      </div>
    `;
  } else if (isRegulatedCoto) {
    const attachQs = new URLSearchParams({
      adjuntar: "1",
      coto: String(d.legal.municipality || d.legal.label || "Coto micológico"),
      municipio: String(d.legal.municipality || ""),
    });
    if (matchedPermit) {
      const quotaTxt = matchedPermit.daily_quota_kg ? `${matchedPermit.daily_quota_kg} kg/día` : "5 kg/día";
      const validTxt = (matchedPermit.valid_from || matchedPermit.valid_to)
        ? `${matchedPermit.valid_from || "—"} a ${matchedPermit.valid_to || "—"}`
        : "Vigente";
      const docLinkHtml = matchedPermit.has_document && matchedPermit.document_url
        ? ` · <a class="legal-sub-link" href="${matchedPermit.document_url}" target="_blank" rel="noopener">Ver PDF adjunto &#8599;</a>`
        : "";
      legalSectionHtml = `
        <div class="legal-unified-card verified">
          <div class="legal-unified-title">Regulado — ${cotoDisplayName} · Permiso activo verificado</div>
          <div><strong>${matchedPermit.coto_name}</strong> · Cód. <code>${matchedPermit.code}</code> · ${validTxt} · Cupo ${quotaTxt}</div>
          ${autumnOnlyHtml}
          <button type="button" class="legal-rec-cta" id="btnAskCotoRecolector">Consultar dudas del coto en Recolector+</button>
          <div><a class="legal-sub-link" href="/cuenta#permisos">Ver permiso y código QR en mi cuenta</a>${docLinkHtml}</div>
        </div>
      `;
    } else {
      legalSectionHtml = `
        <div class="legal-unified-card">
          <div class="legal-unified-title">${cotoUnconfirmed ? d.legal.label : `Regulado — ${cotoDisplayName}`}</div>
          <div>${cotoUnconfirmed ? d.legal.permit_note : sellsOnline
            ? "Aquí hace falta permiso. Lo eliges y lo pagas en su web oficial. Precio y kilos, en Recolector+."
            : "Aquí hace falta permiso. No nos consta que se venda por internet. Dónde se saca y cuánto cuesta, en Recolector+."}</div>
          ${autumnOnlyHtml}
          ${buyHtml}
          <button type="button" class="legal-rec-cta" id="btnAskCotoRecolector">Consultar información del coto en Recolector+</button>
          <div><a class="legal-sub-link" href="/cuenta?${attachQs.toString()}#permisos">Ya tengo licencia · Adjuntar documento</a></div>
        </div>
      `;
    }
  } else {
    legalSectionHtml = `<div class="badge ${legalClass}">${d.legal.label}</div>`;
  }

  const speciesLegalNote = d.legal.species_legal_note || spInfo.legal_note || "";
  const privatePastureNotice = d.legal.private_pasture_notice || "";
  const speciesLegalExtraHtml = (!isProhibitedZone && (privatePastureNotice || speciesLegalNote))
    ? `<div class="limit-box" style="margin-top:6px;border-left:3px solid var(--accent-bright)">
        ${privatePastureNotice ? `<div><strong>Terreno abierto / Pastizal:</strong> ${privatePastureNotice}</div>` : ""}
        ${speciesLegalNote ? `<div style="margin-top:${privatePastureNotice ? "4px" : "0"}"><strong>Norma de especie:</strong> ${speciesLegalNote}</div>` : ""}
      </div>`
    : "";

  const habTip = isGrasslandSp
    ? "Calidad estructural del pastizal abierto (cobertura de pradera/erial para cardo corredor, altitud, suelo, pendiente, TWI y baja cobertura arbórea). Es fija y no cambia con la meteorología diaria."
    : "Calidad estructural del bosque (árbol huésped, altitud, suelo, pendiente, TWI y cobertura). Es fija y no cambia con la meteorología diaria.";
  const fruTip = "Activación meteorológica reciente en este punto (temperatura y humedad del suelo hoy, lluvia de los últimos 25 días y choque térmico).";

  const boostVal = scores.findings_boost_pct || 0;
  const boostHtml =
    Math.abs(boostVal) >= 0.2
      ? `<div class="boost-pill">Ajuste por tus setales privados: ${boostVal > 0 ? "+" : ""}${boostVal} puntos</div>`
      : "";

  const scoreSubtitle =
    appliedForecastOffset > 0
      ? `potencial previsto (+${appliedForecastOffset}d · ${formatShortEsDate(st.date)})`
      : st.date === getTodayIso()
      ? "potencial de brotación hoy"
      : `potencial de brotación (${formatShortEsDate(st.date)})`;

  const simpleLimReason = getSimpleLimitingReason(limName, st.species);
  const pctVal = Number(scores.final_suitability_pct) || 0;
  let simpleCardClass = "simple-guide-card studio-simple-only";
  let simpleHeadline = "";
  let simpleAdvice = "";
  if (d.legal.closed_day) {
    simpleCardClass += " level-ban";
    simpleHeadline = "Ese día no se puede ir";
    simpleAdvice = d.legal.permit_note;
  } else if (d.legal.zone_id === 0) {
    simpleCardClass += " level-ban";
    simpleHeadline = "Recolección prohibida en este punto";
    simpleAdvice = "Este enclave pertenece a una zona protegida. Elige uno de los mejores sectores legales del panel izquierdo.";
  } else if (d.fire) {
    simpleCardClass += " level-ban";
    simpleHeadline = d.fire.label;
    simpleAdvice = d.fire.note;
  } else if (pctVal >= 70) {
    simpleHeadline = "Muy buenas condiciones para salir";
    simpleAdvice = isGrasslandSp
      ? "El pastizal abierto y la humedad reciente acompañan la brotación. Verifica si es finca privada o coto antes de acercarte."
      : "El bosque y la humedad reciente acompañan la brotación. Comprueba el permiso de coto antes de acercarte.";
  } else if (pctVal >= 35) {
    simpleCardClass += " level-mid";
    simpleHeadline = "Condiciones moderadas";
    simpleAdvice = `Puede haber ejemplares aislados en zonas más favorables. Lo que más frena ahora es que ${simpleLimReason}.`;
  } else {
    simpleCardClass += " level-low";
    simpleHeadline = "Probabilidad baja en esta fecha";
    simpleAdvice = `Poco probable encontrar brotación aquí ahora mismo porque ${simpleLimReason}. Prueba otra fecha o los mejores sectores del panel.`;
  }
  const habitatMetaLabel = isGrasslandSp ? "Pastizal" : "Bosque";
  const habitatDisplayVal = (isGrasslandSp && d.ecology.open_habitat_label) ? d.ecology.open_habitat_label : d.ecology.host_label;
  const simpleRecHtml = `
    <div class="${simpleCardClass}">
      <strong>${simpleHeadline}</strong>
      <div style="margin-top:4px">${simpleAdvice}</div>
      <div class="simple-guide-meta">${habitatMetaLabel}: <strong>${habitatDisplayVal}</strong> · Altitud: <strong>${Math.round(d.terrain.elevation_m)} m</strong></div>
    </div>
  `;

  selectedPointProhibited = isProhibitedZone && !d.legal.closed_day;  // the curve says which days are open
  lastInspectedPoint = {
    lon,
    lat,
    zoneId: d.zone_id || st.zone || "",
    zoneName: d.zone_name || "",
    species: st.species || "edulis",
    speciesName: formatSpeciesName(st.species || "edulis", d.species_name),
    date: st.date || getTodayIso(),
    isProhibited: isProhibitedZone,
    suitabilityPct: isProhibitedZone ? null : (scores.final_suitability_pct ?? null),
    inBounds: true,
  };
  updateSharePointButton();
  const activeLayer = st.layer || "suitability";
  const isSuitabilityLayer = activeLayer === "suitability";

  // A future date has no single answer: say in how many recent years it was good
  const typicalHtml = !isProhibitedZone && scores.n_years
    ? `<div style="font-size:12.5px;margin:0 0 6px">Por esas fechas hubo condiciones óptimas en <strong>${scores.good_years} de los últimos ${scores.n_years} años</strong>.</div>`
    : "";

  const scoreColor = pctVal >= 70 ? "#10b981" : (pctVal >= 20 ? "#f59e0b" : "#94a3b8");
  const mainScoreHtml = isProhibitedZone
    ? `<div class="prohibited-score-dim prohibited-score-wrap" aria-label="Porcentaje oculto en zona prohibida"><span class="prohibited-score-pixel" title="Oculto en zona prohibida"><span class="prohibited-pixel-noise" aria-hidden="true">••%</span></span> <span style="font-size:12px;font-weight:600;color:#fca5a5">${d.legal.closed_day ? "ese día no se puede ir" : "prohibido recolectar"}</span></div>`
    : `<div style="font-size:28px;font-weight:800;color:${scoreColor};margin:4px 0 2px">${scores.final_suitability_pct}% <span style="font-size:12px;font-weight:500;color:#94a3b8">${scoreSubtitle}</span></div>`;

  const staticHabScoreTxt = isProhibitedZone
    ? `<span class="prohibited-inline-pixel" aria-label="Oculto">••%</span>`
    : `<strong>${scores.static_habitat_pct}%</strong>`;
  const dynamicFruScoreTxt = isProhibitedZone
    ? `<span class="prohibited-inline-pixel" aria-label="Oculto">••%</span>`
    : `<strong>${scores.dynamic_fruiting_pct}%</strong>`;

  const privateSetalHtml = isProhibitedZone
    ? ""
    : `
      <div class="private-setal-box">
        <button type="button" class="private-setal-btn" id="btnSavePrivateSetal">Guardar setal en Boletáculo&reg; Privado</button>
        <div class="private-setal-note">Marca un sitio tuyo: sube solo en tu mapa y nadie más lo ve. Si has encontrado setas, apúntalo en la pestaña <strong>Informe</strong> o en tu diario. <a href="/ayuda/boletaculo-privado" target="_blank" rel="noopener">Cómo funciona</a></div>
      </div>
    `;

  const primaryBlockHtml = isSuitabilityLayer
    ? `
      ${mainScoreHtml}
      ${typicalHtml}
      ${isProhibitedZone ? "" : boostHtml}
      ${simpleRecHtml}
      <div class="legend-bar studio-advanced-only" title="Escala de color del mapa de potencial de brotación"></div>
      <div class="legend-labels studio-advanced-only" style="margin-bottom:8px">
        <span>0% Nula</span>
        <span>35% Media</span>
        <span>70% Óptima</span>
        <span>100%</span>
      </div>
      ${privateSetalHtml}
      ${legalSectionHtml}
      ${speciesLegalExtraHtml}
      <div class="factor-row studio-advanced-only" style="margin-top:6px;font-size:12px;line-height:1.6">
        <span class="factor-name">Hábitat estático<span class="info-tip" data-tip="${habTip}" aria-label="${habTip}">?</span>: ${staticHabScoreTxt}</span>
        <br/>
        <span class="factor-name">Fructificación dinámica<span class="info-tip" data-tip="${fruTip}" aria-label="${fruTip}">?</span>: ${dynamicFruScoreTxt}</span>
      </div>
      ${d.fire ? `
      <div class="limit-box studio-advanced-only">
        <strong>${d.fire.label}</strong>
        <span>${d.fire.note}</span>
      </div>` : isProhibitedZone || !limName ? "" : `
      <div class="limit-box studio-advanced-only">
        <strong>Factor limitante principal: ${limName}</strong>
        <span>${limDesc}</span>
      </div>`}
    `
    : `
      ${buildThematicLayerHeroHtml(activeLayer, d, st, isProhibitedZone)}
      ${privateSetalHtml}
      ${legalSectionHtml}
      ${speciesLegalExtraHtml}
    `;

  const frostObj = d.microclimate && d.microclimate.night_frost_risk ? d.microclimate.night_frost_risk : null;
  const frostAlertHtml =
    frostObj && (frostObj.level === "alto" || frostObj.level === "moderado")
      ? `
      <div class="frost-alert-box ${frostObj.level === "alto" ? "is-high" : "is-mod"}">
        <strong>❄ ${frostObj.label} (~${frostObj.temp_min_c} °C)</strong>
        <span>${
          frostObj.valley_inversion
            ? "Fondo de vaguada abrigada: posible inversión térmica nocturna por acumulación de aire frío."
            : frostObj.level === "alto"
            ? "Las heladas nocturnas frenan el crecimiento de primordios y pueden dañar ejemplares emergentes."
            : "Mínima nocturna cercana a 0 °C; conviene vigilar vaguadas y umbrías altas."
        }</span>
      </div>`
      : "";

  const validationBadgeHtml = spInfo.validation_stage === "modelo_ecologico"
    ? `<div style="margin:4px 0 6px"><span style="display:inline-block;font-family:var(--font-mono);font-size:10px;letter-spacing:0.05em;text-transform:uppercase;padding:2px 6px;border:1px solid var(--border-strong);background:var(--surface-inset);color:var(--text-soft)">Modelo ecológico · En validación</span></div>`
    : "";

  body.innerHTML = `
    <div style="font-size:12px;color:#94a3b8">${formatSpeciesName(st.species, d.species_name)} · ${d.lat}, ${d.lon}</div>
    ${validationBadgeHtml}
    ${primaryBlockHtml}
    ${frostAlertHtml}
    ${d.crowd && !isProhibitedZone ? `
    <div class="limit-box crowd-box" data-level="${escapeRecHtml(d.crowd.level || "")}">
      <strong>${escapeRecHtml(d.crowd.label || "Afluencia")} de gente (estimación)</strong>
    </div>` : ""}

    <details class="tech-details studio-advanced-only" data-tech="terrain" ${openTechSections.has("terrain") ? "open" : ""}>
      <summary>Relieve y Sol 3D</summary>
      <div class="tech-body">
        Altitud: <strong>${d.terrain.elevation_m} m</strong> · Pendiente: <strong>${d.terrain.slope_deg}°</strong> · Orientación: <strong>${d.terrain.aspect_deg}°</strong><br/>
        TWI (humedad topográfica): <strong>${d.terrain.twi}</strong> · Sol diario: <strong>${d.terrain.solar_daily_kwh} kWh/m²</strong><br/>
        Iluminación a las ${st.hour}h: <strong>${Math.round(d.terrain.instant_sun_illum * 100)}%</strong> (Sol elev. ${d.terrain.sun_elev_deg}°)
      </div>
    </details>

    <details class="tech-details studio-advanced-only" data-tech="ecology" ${openTechSections.has("ecology") ? "open" : ""}>
      <summary>Ecología y Suelo</summary>
      <div class="tech-body">
        Vegetación: <strong>${d.ecology.host_label}</strong><br/>
        Cobertura copas (FCC): <strong>${d.ecology.fcc_pct}%</strong> · pH: <strong>${d.ecology.soil_ph}</strong> · Arena: <strong>${d.ecology.soil_sand_pct}%</strong>
      </div>
    </details>

    <details class="tech-details studio-advanced-only" data-tech="microclimate" ${openTechSections.has("microclimate") ? "open" : ""}>
      <summary>Microclima local (${d.weather_source_label || d.weather_source || "Boletáculo®"})</summary>
      <div class="tech-body">
        Temp. suelo: <strong>${d.microclimate.soil_temp_c} °C</strong> · Mín. nocturna: <strong>~${d.microclimate.air_temp_min_c ?? "--"} °C</strong><br/>
        Humedad suelo: <strong>${Number(d.microclimate.soil_moisture_m3m3).toFixed(2)} m³/m³</strong> · Lluvia (25d): <strong>~${d.microclimate.api_mm} mm</strong><br/>
        Viento sotobosque: <strong>${d.microclimate.effective_wind_kmh} km/h</strong>
      </div>
    </details>

    ${(isProhibitedZone || !isSuitabilityLayer || !breakdownHtml) ? "" : `
    <div class="section studio-advanced-only">
      <strong>Desglose de Factores</strong>
      <div class="factor-legend">
        Estado de cada factor frente al óptimo de la especie:<br/>
        <span class="dot" style="background:#10b981"></span>Óptimo / Alto ·
        <span class="dot" style="background:#f59e0b"></span>Medio / Límite ·
        <span class="dot" style="background:#ef4444"></span>Desfavorable
      </div>
      ${breakdownHtml}
    </div>
    `}

    <div class="human-disclaimer">
      <strong>Factor humano:</strong> este índice estima condiciones favorables de brotación según Boletáculo® (nuestro motor basado en IA), pero no garantiza hallazgo: el porcentaje no descuenta a quienes hayan pasado antes. La afluencia se estima aparte. <a href="/qa#preguntas-frecuentes" target="_blank" rel="noopener">Más en Q&amp;A</a>
    </div>
  `;
  body.querySelectorAll("details.tech-details").forEach((det) => {
    det.addEventListener("toggle", () => {
      const key = det.dataset.tech;
      if (det.open) openTechSections.add(key);
      else openTechSections.delete(key);
    });
  });
  const btnSavePrivate = document.getElementById("btnSavePrivateSetal");
  if (btnSavePrivate) btnSavePrivate.onclick = () => savePrivateSetalAt(lon, lat);
  const btnAskCoto = document.getElementById("btnAskCotoRecolector");
  if (btnAskCoto) {
    btnAskCoto.onclick = () => {
      const muniName = String(d.legal.municipality || "").trim();
      const zoneLbl = String(d.zone_name || st.zone || "").trim();
      const targetLbl = muniName ? `el coto regulado de ${muniName}` : `el coto regulado de ${zoneLbl}`;
      const promptMsg = `Necesito información sobre ${targetLbl}: cómo conseguir el permiso, tarifas, cupos vigentes y normativa aplicable.`;
      sendRecolectorChat(promptMsg, "permits_rules");
    };
  }
  if (!opts.skipForecast) {
    refreshForecast();
  }
}

map.on("load", () => {
  isMapStyleReady = true;
  setTimeout(() => {
    document.querySelectorAll(".maplibregl-ctrl-attrib.maplibregl-compact-show").forEach((el) => {
      el.classList.remove("maplibregl-compact-show");
      el.removeAttribute("open");
    });
  }, 50);
  loadSpeciesCatalog();
  updateSpeciesCard();
  if (mapShellEl && mapShellEl.classList.contains("report-mode-active")) {
    try {
      map.setTerrain(null);
      map.jumpTo({ pitch: 0, bearing: 0 });
    } catch (_) {}
  }
  fetch("/api/weather_status")
    .then((r) => r.json())
    .then((ws) => {
      weatherStatusInfo = ws;
      refreshSummary();
    })
    .catch(() => {});
  createHtmlLabels();
  applyBasemapVisibility(getState());
  refreshFindings();

  if (hasInitCoords) {
    selectedCoords = [initLon, initLat];
    if (mapShellEl) {
      mapShellEl.classList.remove("inspector-collapsed");
      if (window.innerWidth <= 768) mapShellEl.classList.add("panel-collapsed");
    }
    map.flyTo({
      center: [initLon, initLat],
      zoom: Number.isFinite(initZoom) ? initZoom : 13.5,
      pitch: is3D ? 56 : 0,
      duration: 900,
    });
    refreshSummary();
    refreshImprovingSectors();
    inspectCoords(initLon, initLat, { skipFly: true });
    if (initFocus) {
      showNotice(`Ubicación recomendada por Recolector+ cargada (${initLat.toFixed(4)}° N, ${initLon.toFixed(4)}° E).`, true);
    } else if (initInspect) {
      showNotice(`Punto cargado en Studio (${initLat.toFixed(4)}° N, ${initLon.toFixed(4)}° E).`, true);
    }
  } else if (initZone && CAMERA_PRESETS[initZone]) {
    const c = CAMERA_PRESETS[initZone].inspectCenter || CAMERA_PRESETS[initZone].center;
    selectedCoords = [c[0], c[1]];
    refreshSummary();
    refreshImprovingSectors();
    inspectCoords(c[0], c[1]);
  } else {
    selectedCoords = [CENTER[0], CENTER[1]];
    refreshSummary();
    refreshImprovingSectors();
    inspectCoords(CENTER[0], CENTER[1]);
  }
});

map.on("click", (e) => {
  if (!isUserSignedIn) {
    openAuthGate();
    return;
  }
  const inReportTab = Boolean(mapShellEl && mapShellEl.classList.contains("report-mode-active"));
  if (auditMode) {
    const check = validateAuditFields({ focusFirst: true });
    if (!check.ok) {
      return;
    }
    addAuditPoint(e.lngLat.lng, e.lngLat.lat);
    return;
  }
  if (inReportTab) {
    return;
  }
  if (zoneCreatorPickMode) {
    setZoneCreatorCenter(e.lngLat.lng, e.lngLat.lat);
    if (mapShellEl && mapShellEl.classList.contains("inspector-collapsed")) {
      mapShellEl.classList.remove("inspector-collapsed");
    }
    inspectCoords(e.lngLat.lng, e.lngLat.lat);
    return;
  }
  if (mapShellEl && mapShellEl.classList.contains("inspector-collapsed")) {
    mapShellEl.classList.remove("inspector-collapsed");
  }
  inspectCoords(e.lngLat.lng, e.lngLat.lat);
});

map.on("moveend", () => {
  syncHtmlMarkersToViewport(getState());
});

const zoneDropdownBtnEl = document.getElementById("zoneDropdownBtn");
const zoneDropdownMenuEl = document.getElementById("zoneDropdownMenu");
if (zoneDropdownBtnEl && zoneDropdownMenuEl) {
  zoneDropdownBtnEl.addEventListener("click", (ev) => {
    ev.stopPropagation();
    const opening = zoneDropdownMenuEl.hidden;
    zoneDropdownMenuEl.hidden = !opening;
    zoneDropdownBtnEl.setAttribute("aria-expanded", opening ? "true" : "false");
    if (opening) closeCustomZoneCreator();
  });
  document.addEventListener("click", (ev) => {
    const wrap = document.getElementById("zoneDropdownWrap");
    if (zoneDropdownMenuEl && !zoneDropdownMenuEl.hidden && wrap && !wrap.contains(ev.target)) {
      zoneDropdownMenuEl.hidden = true;
      zoneDropdownBtnEl.setAttribute("aria-expanded", "false");
    }
  });
}

document.querySelectorAll("#zoneDropdownMenu .zone-dd-item[data-preset]").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (zoneDropdownMenuEl) zoneDropdownMenuEl.hidden = true;
    if (zoneDropdownBtnEl) zoneDropdownBtnEl.setAttribute("aria-expanded", "false");
    flyToPreset(btn.dataset.preset);
  });
});

document.getElementById("fcOffset").addEventListener("input", (e) => {
  const off = parseInt(e.target.value, 10) || 0;
  updateForecastDayUI(off);
  if (fcTileTimer) clearTimeout(fcTileTimer);
  fcTileTimer = setTimeout(() => {
    fcTileTimer = null;
    applyForecastOffset(off, { commit: false });
  }, 115);
  if (fcCommitTimer) clearTimeout(fcCommitTimer);
  fcCommitTimer = setTimeout(() => {
    fcCommitTimer = null;
    applyForecastOffset(off, { commit: true });
  }, 320);
});
document.getElementById("fcOffset").addEventListener("change", (e) => {
  const off = parseInt(e.target.value, 10) || 0;
  if (fcTileTimer) {
    clearTimeout(fcTileTimer);
    fcTileTimer = null;
  }
  if (fcCommitTimer) {
    clearTimeout(fcCommitTimer);
    fcCommitTimer = null;
  }
  applyForecastOffset(off, { commit: true });
});

document.getElementById("openZoneCreatorBtn")?.addEventListener("click", () => {
  const box = document.getElementById("customZoneCreatorBox");
  if (box && box.classList.contains("open")) {
    closeCustomZoneCreator();
  } else {
    openCustomZoneCreator({});
  }
});
document.getElementById("cancelCustomZoneBtn")?.addEventListener("click", closeCustomZoneCreator);
document.getElementById("czPickMapBtn")?.addEventListener("click", () => {
  setZoneCreatorPickMode(!zoneCreatorPickMode);
});
document.getElementById("czRadiusSlider")?.addEventListener("input", (e) => {
  const val = parseFloat(e.target.value) || 1.5;
  const lbl = document.getElementById("czRadiusVal");
  if (lbl) lbl.textContent = `${val.toFixed(2).replace(/\.00$/, "")} km`;
  updateZonePreviewMapLayer();
});
document.getElementById("saveCustomZoneBtn")?.addEventListener("click", saveCustomZone);

document.getElementById("provinceTransitionOverlay")?.addEventListener("click", () => {
  isRunningProvinceTransition = false;
  dismissProvinceTransition();
});

document.getElementById("provinceSelect")?.addEventListener("change", (e) => {
  const provKey = e.target.value || "madrid";
  filterZoneDropdownByProvince(provKey);
  runProvinceTransition(provKey, () => {
    if (provKey !== "all" && PROVINCE_CONFIG[provKey]) {
      const allowed = PROVINCE_CONFIG[provKey].zones;
      const curZone = document.getElementById("zoneSelect")?.value || "";
      const cz = getCustomZoneById(curZone);
      const baseCur = (cz && cz.base_zone_id) ? cz.base_zone_id : curZone;
      const targetZone = allowed.includes(baseCur) ? curZone : allowed[0];
      flyToPreset(targetZone, { instant: true, inspectCenter: true });
      showNotice(`Provincia activa: ${PROVINCE_CONFIG[provKey].label} (solo capas y teselas de esta provincia cargadas).`, true);
    } else {
      showNotice("Todas las provincias cargadas.", true);
    }
  });
});

document.getElementById("zoneSelect")?.addEventListener("change", (e) => {
  flyToPreset(e.target.value);
});

const targetDateEl = document.getElementById("targetDate");
if (targetDateEl) {
  targetDateEl.addEventListener("change", () => {
    const chosenDate = targetDateEl.value || getTodayIso();
    const todayIso = getTodayIso();
    const diffDays = daysFromToday(chosenDate);
    const scEl = document.getElementById("scenario");
    const fcSlider = document.getElementById("fcOffset");
    const fcDayLbl = document.getElementById("fcDayLabel");

    if (isFreePlan()) {
      enforceFreeDateScenario(chosenDate, { notify: true });
      forecastBaseDate = chosenDate;
      if (fcSlider) fcSlider.value = "0";
      appliedForecastOffset = 0;
      if (fcDayLbl) fcDayLbl.textContent = chosenDate;
    } else if (diffDays > 10) {
      if (scEl && scEl.value === "live") {
        scEl.value = "climatology";
        autoSwitchedToClimatology = true;
        showNotice("Fecha posterior a +10 días: todavía no hay previsión. Se muestra lo habitual en esas fechas (años reales 2016–2025).", true);
      }
      forecastBaseDate = chosenDate;
      if (fcSlider) fcSlider.value = "0";
      appliedForecastOffset = 0;
      if (fcDayLbl) fcDayLbl.textContent = chosenDate;
    } else if (diffDays >= 0 && diffDays <= 10) {
      if (autoSwitchedToClimatology && scEl && scEl.value === "climatology") {
        scEl.value = "live";
        autoSwitchedToClimatology = false;
      }
      if (!scEl || scEl.value === "live") {
        forecastBaseDate = todayIso;
        if (fcSlider) fcSlider.value = String(diffDays);
        appliedForecastOffset = diffDays;
        if (fcDayLbl) fcDayLbl.textContent = diffDays === 0 ? "Hoy (+0d)" : `+${diffDays}d (${chosenDate})`;
      } else {
        forecastBaseDate = chosenDate;
        if (fcSlider) fcSlider.value = "0";
        appliedForecastOffset = 0;
      }
    } else {
      forecastBaseDate = chosenDate;
      if (fcSlider) fcSlider.value = "0";
      appliedForecastOffset = 0;
      if (fcDayLbl) fcDayLbl.textContent = chosenDate;
    }

    syncHistYearsVisibility();
    syncForecastAndImprovingVisibility(getState());
    refreshOverlay({ fromForecastSlider: false });
  });
}

document.getElementById("histYearsBar")?.querySelectorAll("button[data-hist-years]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const yr = parseInt(btn.dataset.histYears, 10);
    if (!yr || yr === studioHistYears) return;
    studioHistYears = yr;
    syncHistYearsVisibility();
    refreshOverlay({ fromForecastSlider: false });
  });
});

function syncSolarHourVisibility() {
  const grp = document.getElementById("hourSolarGroup");
  const layerEl = document.getElementById("overlayLayer");
  if (!grp || !layerEl) return;
  grp.style.display = layerEl.value === "sun_instant" ? "" : "none";
}

["species", "scenario", "overlayLayer", "hideProhibited"].forEach((id) => {
  const el = document.getElementById(id);
  if (el) {
    el.addEventListener("change", () => {
      if (id === "scenario") {
        autoSwitchedToClimatology = false;
        syncHistYearsVisibility();
        const stNow = getState();
        const diffNow = daysFromToday(stNow.date);
        if (isFreePlan() && el.value === "live" && diffNow !== 0) {
          el.value = "climatology";
          autoSwitchedToClimatology = true;
          showNotice("Plan Gratis: previsión en tiempo real para hoy; el resto de días se calcula con la serie histórica climatológica.", false);
          syncForecastAndImprovingVisibility(getState());
          return;
        }
        if (el.value === "live" && diffNow >= 0 && diffNow <= 10) {
          forecastBaseDate = getTodayIso();
          const fcSlider = document.getElementById("fcOffset");
          if (fcSlider) fcSlider.value = String(diffNow);
          appliedForecastOffset = diffNow;
        }
        syncForecastAndImprovingVisibility(getState());
      }
      if (id === "overlayLayer") {
        if (isFreePlan() && el.value !== "suitability") {
          el.value = "suitability";
          syncSolarHourVisibility();
          renderActiveLayerLegend("suitability");
          showNotice("Las capas microclimáticas están disponibles desde el plan Pro Recolector.", false);
          return;
        }
        syncSolarHourVisibility();
        renderActiveLayerLegend(el.value);
      }
      refreshOverlay({ fromForecastSlider: false });
    });
  }
});
syncSolarHourVisibility();
renderActiveLayerLegend();
syncForecastAndImprovingVisibility(getState());

["basemap", "showZones", "showCotos", "showContours", "showRoadsParkings", "showLandmarks", "showImproving", "showFindings", "focusZonesOnly"].forEach((id) => {
  const el = document.getElementById(id);
  if (el) el.addEventListener("change", () => applyBasemapVisibility(getState()));
});

const gpsBtnEl = document.getElementById("useGpsBtn");
if (gpsBtnEl) {
  gpsBtnEl.addEventListener("click", () => {
    if (!navigator.geolocation) {
      showNotice("Tu navegador no soporta geolocalización GPS.");
      return;
    }
    gpsBtnEl.classList.add("locating");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        gpsBtnEl.classList.remove("locating");
        const lon = pos.coords.longitude;
        const lat = pos.coords.latitude;
        map.flyTo({ center: [lon, lat], zoom: 13.5, pitch: is3D ? 58 : 0, duration: 1200 });
        inspectCoords(lon, lat);
      },
      (err) => {
        gpsBtnEl.classList.remove("locating");
        showNotice(`No se pudo obtener el GPS: ${err.message}`);
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  });
}

document.getElementById("opacity").addEventListener("input", (e) => {
  document.getElementById("opVal").textContent = `${Math.round(parseFloat(e.target.value) * 100)}%`;
  map.setPaintProperty("boletus-layer", "raster-opacity", parseFloat(e.target.value));
});

document.getElementById("hourSolar").addEventListener("input", (e) => {
  const hr = parseFloat(e.target.value);
  const hh = Math.floor(hr);
  const mm = hr % 1 === 0 ? "00" : "30";
  document.getElementById("hourVal").textContent = `${hh}:${mm}`;
});
document.getElementById("hourSolar").addEventListener("change", () => {
  if (getState().layer === "sun_instant") {
    refreshOverlay();
  }
  if (marker) {
    const ll = marker.getLngLat();
    inspectCoords(ll.lng, ll.lat);
  }
});

function sync3dViewButtons() {
  const btn3d = document.getElementById("toggle3d");
  const btnCen = document.getElementById("toggleCenital");
  if (btn3d) {
    btn3d.classList.toggle("active", Boolean(is3D));
    btn3d.setAttribute("aria-pressed", is3D ? "true" : "false");
  }
  if (btnCen) {
    btnCen.classList.toggle("active", !is3D);
    btnCen.setAttribute("aria-pressed", !is3D ? "true" : "false");
  }
}

function set3dViewMode(enable3d, opts = {}) {
  is3D = Boolean(enable3d);
  sync3dViewButtons();
  try {
    if (typeof map !== "undefined" && map && map.getSource && map.getSource("local-dem")) {
      if (is3D) {
        map.setTerrain({ source: "local-dem", exaggeration: 1.45 });
        map.easeTo({
          pitch: typeof opts.pitch === "number" ? opts.pitch : 58,
          bearing: typeof opts.bearing === "number" ? opts.bearing : -18,
          duration: typeof opts.duration === "number" ? opts.duration : 550,
        });
      } else {
        map.setTerrain(null);
        map.easeTo({
          pitch: 0,
          bearing: 0,
          duration: typeof opts.duration === "number" ? opts.duration : 550,
        });
      }
    }
  } catch (err) {
    console.warn("Terrain toggle fallback:", err);
  }
}

const toggle3dEl = document.getElementById("toggle3d");
if (toggle3dEl) {
  toggle3dEl.addEventListener("click", () => set3dViewMode(true));
}
const toggleCenitalEl = document.getElementById("toggleCenital");
if (toggleCenitalEl) {
  toggleCenitalEl.addEventListener("click", () => set3dViewMode(false));
}
sync3dViewButtons();

const TOUR_STORAGE_PREFIX = "boletaria_tour_dont_show_v4:";

function getTourStorageKey() {
  const user = accountState && accountState.user ? accountState.user : null;
  const uid = (user && (user.email || user.id || user.name))
    ? String(user.email || user.id || user.name).trim().toLowerCase()
    : "guest";
  return `${TOUR_STORAGE_PREFIX}${uid}`;
}

const AUDIT_MONTH_LABELS = [
  "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
  "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
];
const AUDIT_SLOT_CONFIG = {
  manana: { label: "Mañana (~09:30)", hour: 9.5 },
  mediodia: { label: "Mediodía (~13:30)", hour: 13.5 },
  tarde: { label: "Tarde (~17:30)", hour: 17.5 },
  noche: { label: "Noche (~21:30)", hour: 21.5 },
};

function openTourPopup() {
  const pop = document.getElementById("tourPopup");
  const chk = document.getElementById("tourDontShowCheck");
  if (chk) {
    try {
      chk.checked = localStorage.getItem(getTourStorageKey()) === "1";
    } catch (_) {
      chk.checked = false;
    }
  }
  if (pop) pop.style.display = "flex";
}

function closeTourPopup() {
  const pop = document.getElementById("tourPopup");
  if (pop) pop.style.display = "none";
  const chk = document.getElementById("tourDontShowCheck");
  const key = getTourStorageKey();
  try {
    if (chk && chk.checked) {
      localStorage.setItem(key, "1");
    } else {
      localStorage.removeItem(key);
    }
  } catch (_) {}
}

function maybeAutoOpenTour() {
  try {
    if (localStorage.getItem(getTourStorageKey()) !== "1") {
      openTourPopup();
    }
  } catch (_) {
    openTourPopup();
  }
}

document.getElementById("openTourBtn")?.addEventListener("click", openTourPopup);
document.getElementById("closeTourBtn")?.addEventListener("click", () => closeTourPopup());
document.getElementById("dismissTourBtn")?.addEventListener("click", () => closeTourPopup());
document.getElementById("tourPopup")?.addEventListener("click", (ev) => {
  if (ev.target && ev.target.id === "tourPopup") {
    closeTourPopup();
  }
});
document.addEventListener("keydown", (ev) => {
  if (ev.key === "Escape") {
    const authGate = document.getElementById("studioAuthGate");
    if (!isUserSignedIn && authGate && authGate.style.display === "flex") closeAuthGate();
    const pop = document.getElementById("tourPopup");
    if (pop && pop.style.display !== "none") closeTourPopup();
    const accModal = document.getElementById("accountModal");
    if (accModal && accModal.style.display !== "none") closeAccountModal();
    if (typeof closeRecolectorDrawer === "function") closeRecolectorDrawer();
  }
});

function setActivePanelTab(tabName) {
  setPanelTab(tabName);
}

let reportPrevViewState = null;

function clearAuditValidationUI() {
  ["auditSpecies", "auditMonth", "auditTimeSlot"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.classList.remove("audit-field-invalid");
    const lbl = document.querySelector(`label[for="${id}"]`);
    if (lbl) lbl.classList.remove("audit-field-label-invalid");
  });
  const errEl = document.getElementById("auditValidationError");
  if (errEl) {
    errEl.style.display = "none";
    errEl.textContent = "";
  }
}

function validateAuditFields(opts = {}) {
  const fields = [
    { id: "auditSpecies", label: "Especie auditada" },
    { id: "auditMonth", label: "Mes estimado" },
    { id: "auditTimeSlot", label: "Franja horaria" },
  ];
  const missing = [];
  let firstInvalidEl = null;

  fields.forEach((f) => {
    const el = document.getElementById(f.id);
    const lbl = document.querySelector(`label[for="${f.id}"]`);
    const val = el ? String(el.value || "").trim() : "";
    const isValid =
      f.id === "auditMonth"
        ? (val !== "" && Number.isInteger(Number(val)) && Number(val) >= 1 && Number(val) <= 12)
        : f.id === "auditTimeSlot"
        ? Boolean(val && AUDIT_SLOT_CONFIG[val])
        : val !== "";
    if (!isValid) {
      missing.push(f.label);
      if (el) {
        el.classList.add("audit-field-invalid");
        if (!firstInvalidEl) firstInvalidEl = el;
      }
      if (lbl) lbl.classList.add("audit-field-label-invalid");
    } else {
      if (el) el.classList.remove("audit-field-invalid");
      if (lbl) lbl.classList.remove("audit-field-label-invalid");
    }
  });

  const errEl = document.getElementById("auditValidationError");
  if (missing.length > 0) {
    const msg = `Faltan campos obligatorios por rellenar: ${missing.join(", ")}.`;
    if (errEl) {
      errEl.textContent = msg;
      errEl.style.display = "block";
    }
    if (opts.silent !== true) {
      showNotice(`No se puede colocar la chincheta: faltan campos obligatorios (${missing.join(", ")}).`);
    }
    if (opts.focusFirst && firstInvalidEl) {
      try {
        firstInvalidEl.focus({ preventScroll: false });
        firstInvalidEl.scrollIntoView({ behavior: "smooth", block: "center" });
      } catch (_) {}
    }
    return { ok: false, missing };
  }

  if (errEl) {
    errEl.style.display = "none";
    errEl.textContent = "";
  }
  return { ok: true, missing: [] };
}

function setPanelTab(tabName) {
  const isReport = tabName === "report";
  document.querySelectorAll("#panelTabs .panel-tab").forEach((btn) => {
    const active = btn.dataset.tab === tabName;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", active ? "true" : "false");
  });
  const expPane = document.getElementById("exploreTabPane");
  const repPane = document.getElementById("reportTabPane");
  if (expPane) expPane.style.display = isReport ? "none" : "block";
  if (repPane) repPane.style.display = isReport ? "block" : "none";
  if (mapShellEl) {
    mapShellEl.classList.toggle("report-mode-active", isReport);
  }

  const basemapEl = document.getElementById("basemap");
  const contoursEl = document.getElementById("showContours");
  const hasMapLayers = typeof map !== "undefined" && map && map.getLayer && map.getLayer("sat-layer");
  if (isReport) {
    if (!reportPrevViewState) {
      reportPrevViewState = {
        basemap: basemapEl ? basemapEl.value : "satellite_pro",
        showContours: contoursEl ? contoursEl.checked : true,
        was3D: is3D,
        pitch: typeof map !== "undefined" && map ? map.getPitch() : 56,
        bearing: typeof map !== "undefined" && map ? map.getBearing() : -18,
      };
    }
    if (basemapEl) {
      basemapEl.value = "satellite_pro";
    }
    if (contoursEl) {
      contoursEl.checked = false;
    }
    if (hasMapLayers) {
      applyBasemapVisibility(getState());
    }
    set3dViewMode(false, { duration: 550 });
    clearAuditValidationUI();
  } else if (reportPrevViewState) {
    const prev = reportPrevViewState;
    reportPrevViewState = null;
    if (basemapEl && prev.basemap) {
      basemapEl.value = prev.basemap;
    }
    if (contoursEl && typeof prev.showContours === "boolean") {
      contoursEl.checked = prev.showContours;
    }
    if (hasMapLayers) {
      applyBasemapVisibility(getState());
    }
    set3dViewMode(Boolean(prev.was3D), {
      pitch: prev.pitch || 56,
      bearing: prev.bearing || 0,
      duration: 550,
    });
  }
  setAuditMode(isReport);
}

document.querySelectorAll("#panelTabs .panel-tab").forEach((btn) => {
  btn.addEventListener("click", () => setPanelTab(btn.dataset.tab));
});

const STUDIO_MODE_STORAGE_KEY = "boletaria_studio_mode_v1";
let currentStudioMode = "advanced";
let advancedMapPrefs = { basemap: "satellite_pro", showContours: true };

function applyStudioMode(mode, opts = {}) {
  const normalized = mode === "simple" ? "simple" : "advanced";
  const basemapEl = document.getElementById("basemap");
  const contoursEl = document.getElementById("showContours");
  const layerEl = document.getElementById("overlayLayer");
  const prevLayer = layerEl ? layerEl.value : "suitability";

  if (normalized === "simple") {
    if (currentStudioMode !== "simple" && opts.fromUser !== false) {
      if (basemapEl) advancedMapPrefs.basemap = basemapEl.value;
      if (contoursEl) advancedMapPrefs.showContours = contoursEl.checked;
    }
    if (basemapEl) basemapEl.value = "satellite_pro";
    if (contoursEl) contoursEl.checked = false;
    if (layerEl) {
      layerEl.value = "suitability";
      syncSolarHourVisibility();
      renderActiveLayerLegend("suitability");
    }
  } else if (currentStudioMode === "simple" || opts.fromUser) {
    if (basemapEl) basemapEl.value = advancedMapPrefs.basemap || "satellite_pro";
    if (contoursEl) contoursEl.checked = advancedMapPrefs.showContours !== false;
  }

  currentStudioMode = normalized;
  if (mapShellEl) {
    mapShellEl.classList.toggle("studio-mode-simple", normalized === "simple");
  }
  document.querySelectorAll("#studioModeToggle .studio-mode-btn").forEach((btn) => {
    const active = btn.dataset.studioMode === normalized;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", active ? "true" : "false");
  });
  if (normalized === "simple") {
    const repPane = document.getElementById("reportTabPane");
    if (repPane && repPane.style.display !== "none") {
      setPanelTab("explore");
    }
  }
  if (typeof map !== "undefined" && map && map.getLayer && map.getLayer("sat-layer")) {
    const stNow = getState();
    applyBasemapVisibility(stNow);
    if (layerEl && layerEl.value !== prevLayer && typeof refreshOverlay === "function") {
      refreshOverlay({ fromForecastSlider: false });
    }
  }
  if (opts.persist !== false) {
    try {
      localStorage.setItem(STUDIO_MODE_STORAGE_KEY, normalized);
    } catch (_) {}
  }
}

document.querySelectorAll("#studioModeToggle .studio-mode-btn").forEach((btn) => {
  btn.addEventListener("click", () => applyStudioMode(btn.dataset.studioMode, { persist: true, fromUser: true }));
});

try {
  const savedStudioMode = localStorage.getItem(STUDIO_MODE_STORAGE_KEY);
  applyStudioMode(savedStudioMode === "simple" ? "simple" : "advanced", { persist: false, fromUser: false });
} catch (_) {
  applyStudioMode("advanced", { persist: false, fromUser: false });
}

function getAuditDefaults() {
  const spEl = document.getElementById("auditSpecies");
  const moEl = document.getElementById("auditMonth");
  const slEl = document.getElementById("auditTimeSlot");
  const species = spEl ? String(spEl.value || "").trim() : "";
  const monthRaw = moEl ? String(moEl.value || "").trim() : "";
  const month = monthRaw ? parseInt(monthRaw, 10) : null;
  const timeSlotRaw = slEl ? String(slEl.value || "").trim() : "";
  const timeSlot = timeSlotRaw && AUDIT_SLOT_CONFIG[timeSlotRaw] ? timeSlotRaw : "";
  const dateStr = month ? `2026-${String(month).padStart(2, "0")}-15` : "";
  return {
    species,
    date: dateStr,
    month,
    time_slot: timeSlot,
    hour: timeSlot ? AUDIT_SLOT_CONFIG[timeSlot].hour : null,
  };
}

function renderAuditUI() {
  const cntEl = document.getElementById("auditCount");
  const bannerCntEl = document.getElementById("auditBannerCount");
  const listEl = document.getElementById("auditPointsList");
  const genBtn = document.getElementById("generateAuditPdfBtn");
  const saveFindBtn = document.getElementById("saveAuditFindingsBtn");
  const bannerGenBtn = document.getElementById("bannerGenPdfBtn");

  if (cntEl) cntEl.textContent = String(auditPoints.length);
  if (bannerCntEl) bannerCntEl.textContent = String(auditPoints.length);
  if (genBtn) genBtn.disabled = auditPoints.length === 0;
  if (saveFindBtn) saveFindBtn.disabled = auditPoints.length === 0;
  if (bannerGenBtn) bannerGenBtn.disabled = auditPoints.length === 0;

  while (auditMarkers.length) {
    auditMarkers.pop().remove();
  }
  auditPoints.forEach((pt, idx) => {
    const el = document.createElement("div");
    el.className = "audit-pin";
    el.textContent = `P${idx + 1}`;
    const moName = AUDIT_MONTH_LABELS[(pt.month || 10) - 1] || "Octubre";
    const slName = (AUDIT_SLOT_CONFIG[pt.time_slot] || AUDIT_SLOT_CONFIG.mediodia).label;
    const kgTitle = pt.kg ? ` · ${pt.kg} kg` : "";
    el.title = `${pt.label} · ${moName} · ${slName}${kgTitle} (${pt.lat.toFixed(4)}, ${pt.lon.toFixed(4)})`;
    el.addEventListener("click", (ev) => {
      ev.stopPropagation();
      map.flyTo({ center: [pt.lon, pt.lat], zoom: Math.max(map.getZoom(), 13.0), pitch: 0, bearing: 0, duration: 700 });
    });
    const m = new maplibregl.Marker({ element: el, anchor: "center", opacityWhenCovered: "1" })
      .setLngLat([pt.lon, pt.lat])
      .addTo(map);
    auditMarkers.push(m);
  });

  if (!listEl) return;
  if (auditPoints.length === 0) {
    listEl.innerHTML = "Sin puntos seleccionados aún.";
    return;
  }
  listEl.innerHTML = "";
  auditPoints.forEach((pt, idx) => {
    const row = document.createElement("div");
    row.className = "audit-point-card";
    const monthOpts = AUDIT_MONTH_LABELS.map(
      (name, mIdx) => `<option value="${mIdx + 1}" ${pt.month === mIdx + 1 ? "selected" : ""}>${name}</option>`
    ).join("");
    const slotOpts = Object.entries(AUDIT_SLOT_CONFIG)
      .map(([k, cfg]) => `<option value="${k}" ${pt.time_slot === k ? "selected" : ""}>${cfg.label}</option>`)
      .join("");
    const kgValAttr = pt.kg != null && pt.kg !== "" ? String(pt.kg) : "";
    row.innerHTML = `
      <div class="audit-point-head">
        <button class="go-pin" type="button"><strong style="color:#fb923c">P${idx + 1}</strong> · ${pt.lat.toFixed(4)}, ${pt.lon.toFixed(4)}</button>
        <button class="del-pin" type="button" title="Quitar punto">×</button>
      </div>
      <div class="audit-point-meta">
        <select class="audit-row-month" aria-label="Mes del punto P${idx + 1}">${monthOpts}</select>
        <select class="audit-row-slot" aria-label="Franja horaria del punto P${idx + 1}">${slotOpts}</select>
        <input type="number" class="audit-kg-input" min="0.1" max="50" step="0.1" placeholder="kg" value="${kgValAttr}" aria-label="Peso recogido en kg para P${idx + 1}" title="Peso recogido opcional (kg)" />
      </div>
    `;
    row.querySelector(".go-pin").onclick = () => {
      map.flyTo({ center: [pt.lon, pt.lat], zoom: 13.0, pitch: 0, bearing: 0, duration: 900 });
    };
    row.querySelector(".del-pin").onclick = () => {
      auditPoints.splice(idx, 1);
      renderAuditUI();
    };
    row.querySelector(".audit-row-month").addEventListener("change", (ev) => {
      pt.month = parseInt(ev.target.value, 10) || 10;
      renderAuditUI();
    });
    row.querySelector(".audit-row-slot").addEventListener("change", (ev) => {
      pt.time_slot = AUDIT_SLOT_CONFIG[ev.target.value] ? ev.target.value : "mediodia";
      renderAuditUI();
    });
    row.querySelector(".audit-kg-input").addEventListener("change", (ev) => {
      const raw = String(ev.target.value || "").trim().replace(",", ".");
      const parsed = parseFloat(raw);
      pt.kg = (raw && Number.isFinite(parsed) && parsed > 0 && parsed <= 50) ? Math.round(parsed * 100) / 100 : null;
    });
    listEl.appendChild(row);
  });
}

function setAuditMode(active) {
  auditMode = Boolean(active);
  const toggleBtn = document.getElementById("toggleAuditBtn");
  const banner = document.getElementById("auditBanner");
  if (toggleBtn) {
    toggleBtn.textContent = auditMode ? "Finalizar selección (Listo)" : "Seleccionar setales pasados";
    toggleBtn.classList.toggle("audit-btn-active", auditMode);
  }
  if (banner) {
    banner.style.display = auditMode ? "flex" : "none";
  }
  map.getCanvas().style.cursor = auditMode ? "crosshair" : "";
}

function addAuditPoint(lon, lat, label = null, month = null, timeSlot = null, kg = null) {
  if (auditPoints.length >= 25) {
    showNotice("Máximo 25 setales por informe PDF.");
    return;
  }
  const defs = getAuditDefaults();
  const useMonth = month !== null ? month : defs.month;
  const useSlot = timeSlot && AUDIT_SLOT_CONFIG[timeSlot] ? timeSlot : defs.time_slot;
  if (!defs.species || !useMonth || !useSlot) {
    validateAuditFields({ focusFirst: true });
    return;
  }
  let useKg = kg;
  if (useKg === null || useKg === undefined) {
    const defKgRaw = String(document.getElementById("auditWeightKg")?.value || "").trim().replace(",", ".");
    const parsedDefKg = parseFloat(defKgRaw);
    if (defKgRaw && Number.isFinite(parsedDefKg) && parsedDefKg > 0 && parsedDefKg <= 50) {
      useKg = Math.round(parsedDefKg * 100) / 100;
    } else {
      useKg = null;
    }
  }
  const idx = auditPoints.length + 1;
  auditPoints.push({
    lon: parseFloat(lon.toFixed(5)),
    lat: parseFloat(lat.toFixed(5)),
    label: label || `Setal P${idx}`,
    month: useMonth,
    time_slot: useSlot,
    kg: useKg,
  });
  renderAuditUI();
}

// The report only asks for the month: its 15th, the last time that month came
function lastDayFor(month) {
  const today = getTodayIso();
  const mm = String(month).padStart(2, "0");
  const day = `${today.slice(0, 4)}-${mm}-15`;
  if (day <= today) return day;
  return mm === today.slice(5, 7) ? today : `${Number(today.slice(0, 4)) - 1}-${mm}-15`;
}

async function saveAuditFindings() {
  const check = validateAuditFields({ focusFirst: true });
  if (!check.ok) return;
  if (auditPoints.length === 0) {
    showNotice("Selecciona al menos 1 setal en el mapa antes de registrar hallazgos.");
    return;
  }
  const saveBtn = document.getElementById("saveAuditFindingsBtn");
  const prevTxt = saveBtn ? saveBtn.textContent : "";
  if (saveBtn) {
    saveBtn.disabled = true;
    saveBtn.textContent = "Guardando...";
  }
  const defs = getAuditDefaults();
  const st = getState();
  let savedCount = 0;
  try {
    for (const pt of auditPoints) {
      const payload = {
        species: defs.species || st.species,
        zone: st.zone,
        lon: pt.lon,
        lat: pt.lat,
        date: lastDayFor(pt.month || defs.month || 10),
        found: true,
        notes: pt.label || "Registrado desde Informe",
      };
      if (pt.kg != null && Number.isFinite(Number(pt.kg)) && Number(pt.kg) > 0) {
        payload.kg = Number(pt.kg);
      }
      const resp = await fetch("/api/findings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (resp.ok) savedCount += 1;
    }
    await refreshFindings();
    refreshOverlay();
    refreshAccountState();
    showNotice(`Guardados ${savedCount} hallazgo(s) en tu diario y Boletáculo® Privado.`, true);
  } catch (_) {
    showNotice("No se pudieron guardar todos los hallazgos.");
  } finally {
    if (saveBtn) {
      saveBtn.textContent = prevTxt || "Registrar hallazgos";
      saveBtn.disabled = auditPoints.length === 0;
    }
  }
}

async function generateAuditPdf() {
  const check = validateAuditFields({ focusFirst: true });
  if (!check.ok) {
    return;
  }
  if (auditPoints.length === 0) {
    showNotice("Selecciona al menos 1 setal en el mapa antes de generar el informe.");
    return;
  }
  const genBtn = document.getElementById("generateAuditPdfBtn");
  const bannerBtn = document.getElementById("bannerGenPdfBtn");
  const prevTxt = genBtn ? genBtn.textContent : "";
  if (genBtn) {
    genBtn.disabled = true;
    genBtn.textContent = "Generando PDF...";
  }
  if (bannerBtn) bannerBtn.disabled = true;

  const defs = getAuditDefaults();
  try {
    const resp = await fetch("/api/audit-report", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        species: defs.species,
        date: defs.date,
        month: defs.month,
        time_slot: defs.time_slot,
        hour: defs.hour,
        points: auditPoints.map((pt) => ({
          lon: pt.lon,
          lat: pt.lat,
          label: pt.label,
          month: pt.month,
          time_slot: pt.time_slot,
        })),
      }),
    });
    if (!resp.ok) {
      let msg = `Error al generar PDF (HTTP ${resp.status}).`;
      try {
        const err = await resp.json();
        if (err && err.error) msg = err.error;
      } catch (_) {}
      showNotice(msg);
      return;
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `Boletaria_Auditoria_${defs.species}_${auditPoints.length}pts.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
    setAuditMode(false);
    showNotice(`Informe PDF generado (${auditPoints.length} setales auditados).`, true);
  } catch (err) {
    showNotice("No se pudo conectar con el servidor para generar el informe PDF.");
  } finally {
    if (genBtn) {
      genBtn.textContent = prevTxt || "Generar informe PDF";
      genBtn.disabled = auditPoints.length === 0;
    }
    if (bannerBtn) bannerBtn.disabled = auditPoints.length === 0;
  }
}

["auditSpecies", "auditMonth", "auditTimeSlot"].forEach((id) => {
  document.getElementById(id)?.addEventListener("change", () => {
    const el = document.getElementById(id);
    const lbl = document.querySelector(`label[for="${id}"]`);
    if (el && String(el.value || "").trim() !== "") {
      el.classList.remove("audit-field-invalid");
      if (lbl) lbl.classList.remove("audit-field-label-invalid");
    }
    const errEl = document.getElementById("auditValidationError");
    if (errEl && errEl.style.display === "block") {
      validateAuditFields({ silent: true, focusFirst: false });
    }
  });
});

document.getElementById("toggleAuditBtn")?.addEventListener("click", () => {
  if (!auditMode) {
    const check = validateAuditFields({ focusFirst: true });
    if (!check.ok) return;
  }
  setAuditMode(!auditMode);
});
document.getElementById("bannerStopAuditBtn")?.addEventListener("click", () => setAuditMode(false));
document.getElementById("generateAuditPdfBtn")?.addEventListener("click", generateAuditPdf);
document.getElementById("saveAuditFindingsBtn")?.addEventListener("click", saveAuditFindings);
document.getElementById("bannerGenPdfBtn")?.addEventListener("click", generateAuditPdf);
document.getElementById("clearAuditBtn")?.addEventListener("click", () => {
  auditPoints.length = 0;
  renderAuditUI();
});
document.getElementById("importFindingsAuditBtn")?.addEventListener("click", async () => {
  const check = validateAuditFields({ focusFirst: true });
  if (!check.ok) return;
  try {
    const resp = await fetch("/api/findings");
    const data = await resp.json();
    const foundItems = (data.items || []).filter((it) => it.found);
    if (foundItems.length === 0) {
      showNotice("No tienes chinchetas positivas guardadas; haz clic en el mapa para seleccionar setales.");
      return;
    }
    const defs = getAuditDefaults();
    foundItems.forEach((it) => {
      if (auditPoints.length < 25) {
        let mo = defs.month;
        if (it.date && it.date.length >= 7) {
          const parsedMo = parseInt(it.date.slice(5, 7), 10);
          if (parsedMo >= 1 && parsedMo <= 12) mo = parsedMo;
        }
        addAuditPoint(it.lon, it.lat, `Chincheta #${it.id} (${it.date})`, mo, defs.time_slot);
      }
    });
    showNotice(`Importadas ${Math.min(foundItems.length, 25)} chinchetas a la auditoría.`, true);
  } catch (_) {
    showNotice("No se pudieron cargar las chinchetas guardadas.");
  }
});

/* ===== Boletaria Studio User Account Gate & Espacio Personal ===== */
const ACCOUNT_LS_KEY = "boletaria_studio_account_v1";
const DEFAULT_AVATARS = [
  { id: "avatar_01_explorador", url: "/static/images/avatars/avatar_01_explorador.png", label: "Explorador de Sierra" },
  { id: "avatar_02_micologo", url: "/static/images/avatars/avatar_02_micologo.png", label: "Micólogo de Campo" },
  { id: "avatar_03_montanero", url: "/static/images/avatars/avatar_03_montanero.png", label: "Montañero Invernal" },
  { id: "avatar_04_fotografo", url: "/static/images/avatars/avatar_04_fotografo.png", label: "Fotógrafo Naturalista" },
  { id: "avatar_05_chef", url: "/static/images/avatars/avatar_05_chef.png", label: "Chef Micológico" },
  { id: "avatar_06_botanico", url: "/static/images/avatars/avatar_06_botanico.png", label: "Botánico del Bosque" },
  { id: "avatar_07_guardabosques", url: "/static/images/avatars/avatar_07_guardabosques.png", label: "Guardabosques" },
  { id: "avatar_08_meteorologo", url: "/static/images/avatars/avatar_08_meteorologo.png", label: "Meteorólogo de Montaña" },
  { id: "avatar_09_cartografo", url: "/static/images/avatars/avatar_09_cartografo.png", label: "Cartógrafo 3D" },
  { id: "avatar_10_artesano", url: "/static/images/avatars/avatar_10_artesano.png", label: "Cestero Tradicional" },
];

let accountState = null;
let gateAuthMode = "login";
let gateSelectedAvatarId = "avatar_01_explorador";
let tourPromptedAfterSignIn = false;

function getAvatarCatalog() {
  return (accountState && Array.isArray(accountState.avatars) && accountState.avatars.length > 0)
    ? accountState.avatars
    : DEFAULT_AVATARS;
}

function getAvatarById(id) {
  const list = getAvatarCatalog();
  return list.find((a) => a.id === id) || list[0];
}

function setGateAuthMode(mode) {
  gateAuthMode = mode === "register" ? "register" : "login";
  const tabLogin = document.getElementById("gateTabLogin");
  const tabReg = document.getElementById("gateTabRegister");
  if (tabLogin) {
    tabLogin.classList.toggle("active", gateAuthMode === "login");
    tabLogin.setAttribute("aria-selected", gateAuthMode === "login" ? "true" : "false");
  }
  if (tabReg) {
    tabReg.classList.toggle("active", gateAuthMode === "register");
    tabReg.setAttribute("aria-selected", gateAuthMode === "register" ? "true" : "false");
  }
  const showReg = gateAuthMode === "register";
  const nameWrap = document.getElementById("gateNameWrap");
  const zoneWrap = document.getElementById("gateZoneWrap");
  const spWrap = document.getElementById("gateSpeciesWrap");
  const submitBtn = document.getElementById("gateSubmitBtn");
  if (nameWrap) nameWrap.style.display = showReg ? "flex" : "none";
  if (zoneWrap) zoneWrap.style.display = showReg ? "flex" : "none";
  if (spWrap) spWrap.style.display = showReg ? "flex" : "none";
  if (submitBtn) {
    submitBtn.textContent = showReg ? "Crear cuenta Beta y acceder" : "Acceder a Boletaria Studio";
  }
}

function setGateError(msg) {
  const el = document.getElementById("gateError");
  if (!el) return;
  if (!msg) {
    el.style.display = "none";
    el.textContent = "";
  } else {
    el.textContent = msg;
    el.style.display = "block";
  }
}

function updateGateAvatarSelection(avatarId) {
  const av = getAvatarById(avatarId);
  gateSelectedAvatarId = av.id;
  const img = document.getElementById("gateSelectedAvatarImg");
  const lbl = document.getElementById("gateSelectedAvatarLabel");
  if (img) {
    img.src = av.url;
    img.alt = av.label;
  }
  if (lbl) lbl.textContent = av.label;
  document.querySelectorAll("#gateAvatarPicker .avatar-pick-btn").forEach((btn) => {
    btn.classList.toggle("selected", btn.dataset.avatarId === av.id);
  });
}

function renderGateAvatarPicker() {
  const picker = document.getElementById("gateAvatarPicker");
  if (!picker) return;
  const avatars = getAvatarCatalog();
  picker.innerHTML = "";
  avatars.forEach((av) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "avatar-pick-btn" + (av.id === gateSelectedAvatarId ? " selected" : "");
    btn.dataset.avatarId = av.id;
    const shortLbl = av.label.split(" ")[0];
    btn.title = av.label;
    btn.innerHTML = `<img src="${av.url}" alt="${av.label}" /><span>${shortLbl}</span>`;
    btn.addEventListener("click", () => updateGateAvatarSelection(av.id));
    picker.appendChild(btn);
  });
  updateGateAvatarSelection(gateSelectedAvatarId);
}

function renderModalAvatarGrid(currentAvatarId) {
  const grid = document.getElementById("modalAvatarGrid");
  if (!grid) return;
  const avatars = getAvatarCatalog();
  grid.innerHTML = "";
  avatars.forEach((av) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "avatar-pick-btn" + (av.id === currentAvatarId ? " selected" : "");
    btn.dataset.avatarId = av.id;
    const shortLbl = av.label.split(" ")[0];
    btn.title = av.label;
    btn.innerHTML = `<img src="${av.url}" alt="${av.label}" /><span>${shortLbl}</span>`;
    btn.addEventListener("click", async () => {
      await updateUserAvatarLive(av.id);
    });
    grid.appendChild(btn);
  });
}

async function updateUserAvatarLive(avatarId) {
  const av = getAvatarById(avatarId);
  const headerImg = document.getElementById("headerAvatarImg");
  const modalImg = document.getElementById("modalAvatarPreview");
  const modalLbl = document.getElementById("modalAvatarLabel");
  if (headerImg) headerImg.src = av.url;
  if (modalImg) modalImg.src = av.url;
  if (modalLbl) modalLbl.textContent = av.label;
  document.querySelectorAll("#modalAvatarGrid .avatar-pick-btn").forEach((btn) => {
    btn.classList.toggle("selected", btn.dataset.avatarId === av.id);
  });
  try {
    const resp = await fetch("/api/account/profile", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ avatar_id: av.id }),
    });
    const data = await resp.json();
    if (resp.ok) {
      applyAccountState(data, { triggerTourIfReady: false });
      const stEl = document.getElementById("modalSaveStatus");
      if (stEl) stEl.textContent = `Avatar actualizado a ${av.label}.`;
    }
  } catch (err) {
    console.warn("Could not save avatar:", err);
  }
}

function openAccountModal() {
  if (!accountState || !accountState.user || !accountState.user.signed_in) {
    openAuthGate();
    return;
  }
  const modal = document.getElementById("accountModal");
  if (modal) modal.style.display = "flex";
  refreshAccountState({ triggerTourIfReady: false });
}

function closeAccountModal() {
  const modal = document.getElementById("accountModal");
  if (modal) modal.style.display = "none";
}

function applyAccountState(data, opts = {}) {
  accountState = data;
  const user = (data && data.user) || {};
  const pm = (data && data.private_model) || {};
  const signedIn = Boolean(user.signed_in);
  const av = getAvatarById(user.avatar_id || "avatar_01_explorador");
  gateSelectedAvatarId = av.id;
  isUserSignedIn = signedIn;

  const prevTier = currentPlanTier;
  const planInfo = normalizeStudioPlan(user.plan);
  currentPlanTier = signedIn ? planInfo.tier : "free";
  currentPlanBadge = signedIn ? planInfo.badge : "Gratis";
  currentUserAccess = {
    can_view_investors: Boolean(data && data.access && data.access.can_view_investors),
    can_view_technology: Boolean(data && data.access && data.access.can_view_technology),
    plan_locked: Boolean(data && data.access && data.access.plan_locked),
  };
  document.body.classList.toggle("can-view-investors", currentUserAccess.can_view_investors);
  document.body.classList.toggle("can-view-technology", currentUserAccess.can_view_technology);
  if (typeof window.refreshBoletariaHeaderAuth === "function") {
    try { window.refreshBoletariaHeaderAuth(data); } catch (_) {}
  }

  try {
    localStorage.setItem(
      ACCOUNT_LS_KEY,
      JSON.stringify({
        signed_in: signedIn,
        email: user.email || "",
        name: user.name || "",
        avatar_id: av.id,
      })
    );
  } catch (_) {}

  // Update Studio header circular avatar chip & login link
  const headerImg = document.getElementById("headerAvatarImg");
  const headerName = document.getElementById("headerUserName");
  const headerVer = document.getElementById("headerVersionTag");
  const chipBtn = document.getElementById("accountChipBtn");
  const spmName = document.getElementById("spmUserName");
  const spmMeta = document.getElementById("spmUserMeta");
  if (spmName) spmName.textContent = (user && user.name) || "Explorador";
  if (spmMeta) {
    const emailPart = user && user.email ? ` · ${user.email}` : "";
    spmMeta.textContent = `Plan ${currentPlanBadge}${emailPart}`;
  }
  const loginLink = document.getElementById("studioLoginLink");
  if (chipBtn) chipBtn.classList.toggle("signed-in", signedIn);
  if (loginLink) {
    loginLink.hidden = signedIn;
    loginLink.href = `/login?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;
  }
  customZonesList = Array.isArray(data && data.custom_zones) ? data.custom_zones : [];
  renderCustomZonesUi();
  if (!hasInitCoords && !initCustomZoneApplied && initZone && getCustomZoneById(initZone)) {
    initCustomZoneApplied = true;
    flyToPreset(initZone);
  }
  if (mapShellEl) mapShellEl.classList.toggle("studio-guest-locked", !signedIn);
  if (headerImg) {
    headerImg.src = av.url;
    headerImg.alt = av.label;
  }
  if (headerName) {
    headerName.textContent = signedIn ? (user.name || "Explorador Boletaria") : "Iniciar sesión";
  }
  if (headerVer) {
    headerVer.textContent = signedIn ? currentPlanBadge : "Gratis";
  }
  applyStudioPlanGating({ notify: false, planChanged: prevTier !== currentPlanTier });

  // Render pickers
  renderGateAvatarPicker();
  renderModalAvatarGrid(av.id);

  // Access gate visibility
  const gate = document.getElementById("studioAuthGate");
  if (gate && signedIn) {
    gate.style.display = "none";
  }
  if (!signedIn) {
    hashPanelTabApplied = false;
    closeAccountModal();
    const tourPop = document.getElementById("tourPopup");
    if (tourPop) tourPop.style.display = "none";
    const emailInp = document.getElementById("gateEmail");
    const nameInp = document.getElementById("gateName");
    if (emailInp && !emailInp.value && user.email) emailInp.value = user.email;
    if (nameInp && !nameInp.value && user.name) nameInp.value = user.name;
  }

  // Quick-link badge counts (permits / reports / images)
  const countOf = (v) => (Array.isArray(v) ? v.length : Number(v) || 0);
  const scPermits = document.getElementById("scPermitsCount");
  const scReports = document.getElementById("scReportsCount");
  const scImages = document.getElementById("scImagesCount");
  if (scPermits) scPermits.textContent = String(countOf(data && data.permits));
  if (scReports) scReports.textContent = String(countOf(data && data.reports));
  if (scImages) scImages.textContent = String(countOf(data && data.vision_images));

  if (signedIn && !hashPanelTabApplied) {
    hashPanelTabApplied = true;
    if (window.location.hash === "#informe") setActivePanelTab("report");
  }

  // Update Espacio Personal modal
  const modalImg = document.getElementById("modalAvatarPreview");
  const modalTitle = document.getElementById("accountModalTitle");
  const modalEmail = document.getElementById("modalUserEmail");
  const modalPlan = document.getElementById("modalUserPlan");
  const modalAvLbl = document.getElementById("modalAvatarLabel");
  if (modalImg) {
    modalImg.src = av.url;
    modalImg.alt = av.label;
  }
  if (modalTitle) modalTitle.textContent = user.name || "Explorador Beta";
  if (modalEmail) modalEmail.textContent = user.email || "";
  if (modalPlan) modalPlan.textContent = user.plan || "Beta · Recolector+";
  if (modalAvLbl) modalAvLbl.textContent = av.label;

  const pName = document.getElementById("modalProfileName");
  const pZone = document.getElementById("modalProfileZone");
  const pSp = document.getElementById("modalProfileSpecies");
  if (pName) pName.value = user.name || "";
  if (pZone && user.favorite_zone) pZone.value = user.favorite_zone;
  if (pSp && user.favorite_species) pSp.value = user.favorite_species;

  // Private Boletáculo® model section
  const elModelVer = document.getElementById("modalModelVersion");
  const elCalStatus = document.getElementById("modalCalibrationStatus");
  const elPriv = document.getElementById("modalPrivacyMode");
  const elTot = document.getElementById("modalTotalPins");
  const elFound = document.getElementById("modalFoundCount");
  const elEmpty = document.getElementById("modalEmptyCount");
  const elRad = document.getElementById("modalRadiusM");
  const elDays = document.getElementById("modalNicheDays");
  const elSpBreak = document.getElementById("modalSpeciesBreakdown");
  const elPins = document.getElementById("modalPinsList");

  if (elModelVer) elModelVer.textContent = pm.model_version || "Boletáculo® v0.4 + capa privada (0 chinchetas)";
  if (elCalStatus) elCalStatus.textContent = pm.calibration_status || "Base (sin chinchetas privadas)";
  if (elPriv) elPriv.textContent = pm.privacy_mode || "Solo en tu cuenta";
  if (elTot) elTot.textContent = String(pm.total_pins || 0);
  if (elFound) elFound.textContent = String(pm.found_count || 0);
  if (elEmpty) elEmpty.textContent = String(pm.empty_count || 0);
  if (elRad) elRad.textContent = `${pm.radius_m || 180} m`;
  if (elDays) elDays.textContent = `${pm.active_niche_days || 12} días`;

  if (elSpBreak) {
    const spc = pm.species_counts || {};
    elSpBreak.innerHTML = SPECIES_ORDER
      .map((sp) => `<em>${formatSpeciesShort(sp)}</em>: <strong>${spc[sp] || 0}</strong>`)
      .join(" &middot; ");
  }

  if (elPins) {
    const pins = pm.recent_pins || [];
    if (pins.length === 0) {
      elPins.innerHTML = "Aún no tienes chinchetas privadas registradas. Haz clic en el mapa para añadir tu primer hallazgo.";
    } else {
      elPins.innerHTML = "";
      pins.forEach((pin) => {
        const row = document.createElement("div");
        row.className = "finding-row";
        const kgTxt = (pin.found && pin.kg != null && Number(pin.kg) > 0) ? ` · <strong>${Number(pin.kg)} kg</strong>` : "";
        const tag = pin.found
          ? "<strong style='color:#facc15'>Hallazgo</strong>"
          : "<span style='color:#94a3b8'>Sin éxito</span>";
        row.innerHTML = `
          <button type="button" class="go-pin">${tag}${kgTxt} · <em>${formatSpeciesShort(pin.species)}</em><br/><span style="color:#94a3b8">${pin.date} (${Number(pin.lat).toFixed(3)}, ${Number(pin.lon).toFixed(3)})</span></button>
          <button type="button" class="del-pin" title="Eliminar chincheta">×</button>
        `;
        row.querySelector(".go-pin").addEventListener("click", () => {
          closeAccountModal();
          if (mapShellEl && mapShellEl.classList.contains("inspector-collapsed")) {
            mapShellEl.classList.remove("inspector-collapsed");
          }
          map.flyTo({ center: [pin.lon, pin.lat], zoom: 13.5, pitch: is3D ? 60 : 0, duration: 950 });
          inspectCoords(pin.lon, pin.lat, { skipFly: true });
        });
        row.querySelector(".del-pin").addEventListener("click", async () => {
          await fetch(`/api/findings/${pin.id}`, { method: "DELETE" });
          await refreshFindings();
          refreshOverlay();
          await refreshAccountState({ triggerTourIfReady: false });
          showNotice("Chincheta eliminada y Boletáculo® privado recalculado.", true);
        });
        elPins.appendChild(row);
      });
    }
  }

  // Delay auto-opening tutorial modal until AFTER user is signed in
  if (signedIn && opts.triggerTourIfReady !== false && !tourPromptedAfterSignIn) {
    tourPromptedAfterSignIn = true;
    maybeAutoOpenTour();
  }
  if (signedIn && selectedCoords) {
    inspectCoords(selectedCoords[0], selectedCoords[1], { skipForecast: true });
  }
}

async function refreshAccountState(opts = {}) {
  try {
    const resp = await fetch("/api/account");
    if (!resp.ok) return;
    const data = await resp.json();
    applyAccountState(data, opts);
  } catch (err) {
    console.warn("Could not load /api/account:", err);
  }
}

function closeStudioProfileMenu() {
  const menu = document.getElementById("studioProfileMenu");
  const btn = document.getElementById("accountChipBtn");
  if (menu) menu.hidden = true;
  if (btn) btn.setAttribute("aria-expanded", "false");
}

document.getElementById("accountChipBtn")?.addEventListener("click", (ev) => {
  if (!isUserSignedIn) {
    openAuthGate();
    return;
  }
  ev.stopPropagation();
  const menu = document.getElementById("studioProfileMenu");
  const btn = document.getElementById("accountChipBtn");
  if (!menu) {
    openAccountModal();
    return;
  }
  const opening = menu.hidden;
  menu.hidden = !opening;
  if (btn) btn.setAttribute("aria-expanded", opening ? "true" : "false");
});
document.getElementById("spmQuickModalBtn")?.addEventListener("click", () => {
  closeStudioProfileMenu();
  openAccountModal();
});
document.getElementById("spmLogoutBtn")?.addEventListener("click", () => {
  closeStudioProfileMenu();
  document.getElementById("modalLogoutBtn")?.click();
});
document.addEventListener("click", (ev) => {
  const wrap = document.getElementById("studioProfileWrap");
  if (wrap && !wrap.contains(ev.target)) {
    closeStudioProfileMenu();
  }
});
document.addEventListener("keydown", (ev) => {
  if (ev.key === "Escape") closeStudioProfileMenu();
});
document.getElementById("closeAccountModalBtn")?.addEventListener("click", closeAccountModal);
document.getElementById("accountModal")?.addEventListener("click", (ev) => {
  if (ev.target && ev.target.id === "accountModal") closeAccountModal();
});
document.getElementById("gateTabLogin")?.addEventListener("click", () => setGateAuthMode("login"));
document.getElementById("gateTabRegister")?.addEventListener("click", () => setGateAuthMode("register"));

document.getElementById("studioAuthForm")?.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  setGateError("");
  const email = (document.getElementById("gateEmail")?.value || "").trim();
  const name = (document.getElementById("gateName")?.value || "").trim();
  const favorite_zone = document.getElementById("gateZone")?.value || "guadarrama_lozoya";
  const favorite_species = document.getElementById("gateSpecies")?.value || "edulis";
  const endpoint = gateAuthMode === "register" ? "/api/account/register" : "/api/account/login";
  const payload = gateAuthMode === "register"
    ? { name, email, avatar_id: gateSelectedAvatarId, favorite_zone, favorite_species }
    : { email, name: name || undefined, avatar_id: gateSelectedAvatarId };

  try {
    const resp = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) {
      setGateError(data.error || "No se pudo iniciar sesión. Revisa tus datos.");
      return;
    }
    if (gateAuthMode === "register") {
      tourPromptedAfterSignIn = false;
    }
    applyAccountState(data, { triggerTourIfReady: true });
    refreshFindings();
    showNotice(`Bienvenido a Boletaria Studio Beta v0, ${data.user.name}.`, true);
  } catch (_) {
    setGateError("No se pudo conectar con el servidor de Boletaria Studio.");
  }
});

document.getElementById("gateDemoBtn")?.addEventListener("click", async () => {
  setGateError("");
  try {
    const resp = await fetch("/api/account/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: "explorador.beta@gmail.com",
        name: "Explorador Beta",
        avatar_id: gateSelectedAvatarId,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      setGateError(data.error || "No se pudo activar la cuenta Beta demo.");
      return;
    }
    if (gateAuthMode === "register") {
      tourPromptedAfterSignIn = false;
    }
    applyAccountState(data, { triggerTourIfReady: true });
    refreshFindings();
    showNotice("Acceso activado con cuenta Beta demo.", true);
  } catch (_) {
    setGateError("No se pudo conectar con el servidor.");
  }
});

document.getElementById("modalProfileForm")?.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const stEl = document.getElementById("modalSaveStatus");
  if (stEl) stEl.textContent = "Guardando...";
  try {
    const resp = await fetch("/api/account/profile", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: (document.getElementById("modalProfileName")?.value || "").trim(),
        favorite_zone: document.getElementById("modalProfileZone")?.value,
        favorite_species: document.getElementById("modalProfileSpecies")?.value,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      if (stEl) stEl.textContent = data.error || "Error al guardar.";
      return;
    }
    applyAccountState(data, { triggerTourIfReady: false });
    if (stEl) stEl.textContent = "Preferencias guardadas en tu Espacio Personal.";
  } catch (_) {
    if (stEl) stEl.textContent = "Error de conexión al guardar.";
  }
});

document.getElementById("modalLogoutBtn")?.addEventListener("click", async () => {
  try {
    await fetch("/api/account/logout", { method: "POST" });
  } catch (_) {}
  try { localStorage.removeItem("boletaria_access_token"); } catch (_) {}
  try { localStorage.removeItem(ACCOUNT_LS_KEY); } catch (_) {}
  try { localStorage.removeItem(REC_THREAD_STORAGE_KEY); } catch (_) {}
  try { localStorage.removeItem("boletaria_recolector_sessions_v1"); } catch (_) {}
  try { localStorage.removeItem("boletaria_recolector_active_session_v1"); } catch (_) {}
  if (window.boletariaAuth && typeof window.boletariaAuth.clearToken === "function") {
    try { window.boletariaAuth.clearToken(); } catch (_) {}
  }
  window.location.href = "/login";
});

document.getElementById("sharePointBtn")?.addEventListener("click", shareCurrentPoint);

// Initialize gate, splash & header state immediately on load
let splashDismissed = false;
function dismissBrandSplash() {
  if (splashDismissed) return;
  splashDismissed = true;
  const sp = document.getElementById("studioBrandSplash");
  if (sp) sp.classList.add("done");
}

function runBrandSplash() {
  const sp = document.getElementById("studioBrandSplash");
  const wm = document.getElementById("splashWordmark");
  const tail = document.getElementById("splashTail");
  const target = document.getElementById("splashDotTarget");
  const hand = document.getElementById("splashSketchHand");
  if (!sp || !wm || !tail || !target) {
    setTimeout(dismissBrandSplash, 1750);
    return;
  }
  sp.addEventListener("click", dismissBrandSplash);
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    wm.classList.add("expanded");
    setTimeout(dismissBrandSplash, 1100);
    return;
  }

  const fontsReady = (document.fonts && document.fonts.ready)
    ? Promise.race([document.fonts.ready, new Promise((r) => setTimeout(r, 220))])
    : Promise.resolve();

  fontsReady.then(() => {
    if (splashDismissed) return;
    const tailRect = tail.getBoundingClientRect();
    const startShiftX = Math.round(tailRect.width * 0.5);

    wm.style.transition = "none";
    tail.style.transition = "none";
    wm.style.transform = `translateX(${startShiftX}px)`;
    tail.style.clipPath = "inset(-0.45em 100% -0.35em 0)";
    target.classList.remove("wiggle");
    target.style.opacity = "0";
    if (hand) hand.classList.remove("picking");

    requestAnimationFrame(() => {
      setTimeout(() => {
        if (splashDismissed) return;
        const ease = "0.82s cubic-bezier(0.22, 1, 0.36, 1)";
        wm.style.transition = `transform ${ease}`;
        tail.style.transition = `clip-path ${ease}`;
        wm.style.transform = "translateX(0px)";
        tail.style.clipPath = "inset(-0.45em 0% -0.35em 0)";

        setTimeout(() => {
          wm.classList.add("expanded");
        }, 360);
        setTimeout(() => {
          if (splashDismissed) return;
          target.classList.add("wiggle");
          if (hand) hand.classList.add("picking");
          setTimeout(dismissBrandSplash, 1420 + 1050);
        }, 820);
      }, 260);
    });
  });

  setTimeout(dismissBrandSplash, 4600);
}

runBrandSplash();

function createArchitecturalPinElement(inBounds) {
  const accent = inBounds ? "#34D399" : "#F59E0B";
  const accentSoft = inBounds ? "rgba(52, 211, 153, 0.36)" : "rgba(245, 158, 11, 0.38)";
  const wrap = document.createElement("div");
  wrap.className = `arch-pin ${inBounds ? "arch-pin-in" : "arch-pin-out"}`;
  wrap.innerHTML = `
    <div class="arch-pin-inner">
      <svg viewBox="0 0 36 48" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <!-- Pulsing survey ring & fine crosshair at exact ground point (18, 43) -->
        <circle class="arch-pin-pulse" cx="18" cy="43" r="4.5" stroke="${accent}" stroke-width="1.25" fill="${accentSoft}" />
        <line x1="11.5" y1="43" x2="15.2" y2="43" stroke="#F4F1E8" stroke-width="1.2" />
        <line x1="20.8" y1="43" x2="24.5" y2="43" stroke="#F4F1E8" stroke-width="1.2" />
        <circle cx="18" cy="43" r="2.2" fill="${accent}" stroke="#121715" stroke-width="1" />
        <!-- Architectural plumb-bob / surveyor drafting needle stem -->
        <line x1="18" y1="27" x2="18" y2="41" stroke="#F4F1E8" stroke-width="2.4" />
        <line x1="18" y1="27" x2="18" y2="41" stroke="#121715" stroke-width="1.15" />
        <!-- Sharp faceted architectural diamond head -->
        <polygon points="18,2 30,14 18,27 6,14" fill="#121715" stroke="#F4F1E8" stroke-width="1.5" stroke-linejoin="miter" />
        <polygon points="18,6 26,14 18,23 10,14" fill="none" stroke="rgba(244,241,232,0.28)" stroke-width="0.85" />
        <!-- Glowing surveyor core diamond -->
        <polygon points="18,9.5 22.5,14 18,18.5 13.5,14" fill="${accent}" />
      </svg>
    </div>
  `;
  return wrap;
}

// High-contrast floating tooltip for inspector '?' badges (never clipped by scroll)
(function initStudioFloatingTooltip() {
  const tipEl = document.getElementById("studioFloatingTip");
  if (!tipEl) return;
  let activeTrigger = null;

  function positionTip(trigger) {
    if (!trigger) return;
    const text = trigger.getAttribute("data-tip") || "";
    if (!text.trim()) {
      hideTip();
      return;
    }
    tipEl.textContent = text;
    tipEl.classList.add("visible");
    tipEl.setAttribute("aria-hidden", "false");

    const rect = trigger.getBoundingClientRect();
    const tipRect = tipEl.getBoundingClientRect();
    const margin = 10;
    const gap = 8;

    let left = rect.left + rect.width / 2 - tipRect.width / 2;
    left = Math.max(margin, Math.min(window.innerWidth - tipRect.width - margin, left));

    let top = rect.top - tipRect.height - gap;
    if (top < 62) {
      top = rect.bottom + gap;
    }
    top = Math.max(margin, Math.min(window.innerHeight - tipRect.height - margin, top));

    tipEl.style.left = `${Math.round(left)}px`;
    tipEl.style.top = `${Math.round(top)}px`;
  }

  function hideTip() {
    activeTrigger = null;
    tipEl.classList.remove("visible");
    tipEl.setAttribute("aria-hidden", "true");
  }

  document.addEventListener("mouseover", (ev) => {
    const t = ev.target && ev.target.closest ? ev.target.closest(".info-tip[data-tip]") : null;
    if (t) {
      activeTrigger = t;
      positionTip(t);
    } else if (activeTrigger) {
      hideTip();
    }
  });
  document.addEventListener("mouseout", (ev) => {
    if (!activeTrigger) return;
    const rel = ev.relatedTarget;
    if (!rel || !rel.closest || !rel.closest(".info-tip[data-tip]")) {
      hideTip();
    }
  });
  document.addEventListener("focusin", (ev) => {
    const t = ev.target && ev.target.closest ? ev.target.closest(".info-tip[data-tip]") : null;
    if (t) {
      activeTrigger = t;
      positionTip(t);
    }
  });
  document.addEventListener("focusout", () => {
    if (activeTrigger) hideTip();
  });
  document.getElementById("inspectorPanel")?.addEventListener("scroll", hideTip, { passive: true });
  window.addEventListener("resize", hideTip, { passive: true });
})();

// Touch/click support for hover-collapsible bottom dock bars (Vista / Relieve)
(function initCollapsibleDockBars() {
  const bars = document.querySelectorAll(".studio-mode-bar.is-collapsible");
  if (!bars.length) return;
  bars.forEach((bar) => {
    bar.addEventListener("click", (ev) => {
      const btn = ev.target && ev.target.closest ? ev.target.closest(".studio-mode-btn") : null;
      if (btn && !btn.classList.contains("active")) {
        bar.classList.remove("is-open");
        return;
      }
      const isLabel = ev.target && ev.target.closest && ev.target.closest(".studio-mode-label");
      if (isLabel || (btn && btn.classList.contains("active"))) {
        bars.forEach((other) => {
          if (other !== bar) other.classList.remove("is-open");
        });
        bar.classList.toggle("is-open");
      }
    });
  });
  document.addEventListener("click", (ev) => {
    if (!ev.target || !ev.target.closest || !ev.target.closest(".studio-mode-bar.is-collapsible")) {
      bars.forEach((b) => b.classList.remove("is-open"));
    }
  });
})();

renderGateAvatarPicker();
refreshAccountState({ triggerTourIfReady: true });

document.addEventListener("click", (ev) => {
  if (ev.defaultPrevented || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
  const link = ev.target && ev.target.closest ? ev.target.closest("a[data-permit-assistant]") : null;
  if (!link || !window.BoletariaPermitAssistant) return;
  const ok = window.BoletariaPermitAssistant.open({
    coto: link.dataset.bpaCoto || "",
    url: link.dataset.bpaUrl || link.getAttribute("href") || "",
    button: link.dataset.bpaButton || link.textContent.trim(),
    date: link.dataset.bpaDate || "",
    valid_to: link.dataset.bpaValidTo || link.dataset.bpaDate || "",
    quota_kg: Number(link.dataset.bpaQuota) || 5,
  });
  if (ok) ev.preventDefault();
});

/* ===== Recolector+ Pilot Drawer, Calendar Brief & Boletáculo Vision ===== */
const REC_ZONE_LABELS = {
  guadarrama_lozoya: "Lozoya – Morcuera",
  alto_guadarrama: "Alto Guadarrama",
  sierra_rincon: "Sierra del Rincón",
  sierra_oeste: "Sierra Oeste",
  soria_pinar_grande: "Pinar Grande – Montes de Soria",
  soria_urbion: "Pinares de Urbión",
  segovia_montes: "Montes de Segovia y Valsaín",
  avila_gredos: "Sierra de Gredos – El Tiemblo (Ávila)",
  cantalojas_galve: "Cantalojas – Galve de Sorbe (Guadalajara)",
  burgos_pinares: "Pinares de Burgos (Quintanar – Neila)",
  rioja_cameros: "Sierra de Cameros (Cebollera, La Rioja)",
};
let recolectorStatus = null;
let recolectorBusy = false;

function escapeRecHtml(str) {
  return String(str == null ? "" : str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatRecSimpleMd(text) {
  const safe = escapeRecHtml(text || "");
  return safe
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/https?:\/\/[^\s<]*[^\s<.,;:)]/g, (u) => `<a href="${u}" target="_blank" rel="noopener noreferrer" style="color:inherit;text-decoration:underline;overflow-wrap:anywhere">${u.replace(/^https?:\/\/(www\.)?/, "").split("/")[0]} &#8599;</a>`)
    .replace(/\n/g, "<br/>");
}

function getRecolectorTargetContext() {
  const st = getState();
  const useFav = Boolean(document.getElementById("recUseFavoriteZone")?.checked);
  const favZone = (accountState && accountState.user && accountState.user.favorite_zone)
    || (recolectorStatus && recolectorStatus.favorite_zone)
    || st.zone;
  const zone = useFav ? favZone : st.zone;
  const species = st.species;
  const date = st.date || getTodayIso();
  const scenario = st.scenario;
  const live = st.live === "true";
  const cz = typeof getCustomZoneById === "function" ? getCustomZoneById(zone) : null;
  return {
    zone,
    zoneLabel: (cz && cz.name) || REC_ZONE_LABELS[zone] || zone,
    species,
    speciesName: formatSpeciesName(species),
    date,
    scenario,
    live,
    lon: selectedCoords ? selectedCoords[0] : null,
    lat: selectedCoords ? selectedCoords[1] : null,
    useFav,
  };
}

function syncRecolectorContextLabels() {
  const ctx = getRecolectorTargetContext();
  const calMeta = document.getElementById("recCalendarBriefMeta");
  if (calMeta) {
    calMeta.textContent = `${ctx.date} · ${ctx.zoneLabel} · ${ctx.speciesName}`;
  }
  const drawerMeta = document.getElementById("recContextMeta");
  if (drawerMeta) {
    const tag = ctx.useFav ? "Favorita" : "Activa";
    drawerMeta.textContent = `${tag}: ${ctx.zoneLabel} · ${ctx.date}`;
  }
}

function applyRecDrawerPlanGate() {
  const locked = Boolean(recDrawerChatLocked || isFreePlan());
  const gateEl = document.getElementById("recDrawerFreeGate");
  const formRow = document.getElementById("recComposerFormRow");
  if (gateEl) gateEl.hidden = !locked;
  if (formRow) formRow.style.display = locked ? "none" : "flex";
}

function renderRecolectorQuota(quota) {
  if (!quota) return;
  const planEl = document.getElementById("recPlanLabel");
  const badgeEl = document.getElementById("recQuotaBadge");
  const fillEl = document.getElementById("recQuotaBarFill");
  const chatDisabled = quota.chat_enabled === false || isFreePlan();
  recDrawerChatLocked = chatDisabled;
  if (planEl) planEl.textContent = quota.plan_label || currentPlanBadge || "Recolector+";

  if (chatDisabled) {
    if (badgeEl) badgeEl.textContent = "Chat Pro · Vision activo";
    if (fillEl) {
      fillEl.style.width = "0%";
      fillEl.style.background = "#94a3b8";
    }
    applyRecDrawerPlanGate();
    return;
  }

  const dailyUsed = Number(quota.daily_used != null ? quota.daily_used : 0);
  const dailyLimit = quota.daily_limit != null ? Number(quota.daily_limit) : null;
  const used = Number(quota.used != null ? quota.used : 0);
  const limit = quota.limit != null ? Number(quota.limit) : null;
  const isUnlimited = Boolean(quota.unlimited) && limit == null && dailyLimit == null;

  if (isUnlimited) {
    if (badgeEl) badgeEl.textContent = quota.gemini_daily_cap_reached ? "Modo motor local" : "Cuota activa";
    if (fillEl) {
      fillEl.style.width = "100%";
      fillEl.style.background = "linear-gradient(90deg, #10b981, #34d399)";
    }
    applyRecDrawerPlanGate();
    return;
  }
  const effLimit = Math.max(1, Number(limit || dailyLimit || 1));
  const remaining = Math.max(0, Number(quota.remaining != null ? quota.remaining : (effLimit - used)));
  const pct = Math.max(0, Math.min(100, Math.round((remaining / effLimit) * 100)));
  if (badgeEl) {
    const baseTxt = (dailyLimit != null && dailyLimit > 0)
      ? `Hoy: ${dailyUsed}/${dailyLimit} · Mes: ${used}/${effLimit}`
      : `${remaining} / ${effLimit} consultas`;
    badgeEl.textContent = quota.gemini_daily_cap_reached ? `${baseTxt} · Modo motor local` : baseTxt;
  }
  if (fillEl) {
    fillEl.style.width = `${pct}%`;
    fillEl.style.background = remaining === 0
      ? "#ef4444"
      : pct <= 25
        ? "#f59e0b"
        : "linear-gradient(90deg, #10b981, #34d399)";
  }
  applyRecDrawerPlanGate();
}

async function refreshRecolectorStatus() {
  syncRecolectorContextLabels();
  try {
    const resp = await fetch("/api/recolector/status");
    if (!resp.ok) return;
    recolectorStatus = await resp.json();
    if (recolectorStatus && recolectorStatus.quota) {
      renderRecolectorQuota(recolectorStatus.quota);
    }
    syncRecolectorContextLabels();
  } catch (err) {
    console.warn("Could not load /api/recolector/status:", err);
  }
}

function openRecolectorDrawer() {
  const drawer = document.getElementById("recolectorDrawer");
  const backdrop = document.getElementById("recolectorBackdrop");
  if (drawer) drawer.classList.add("open");
  if (backdrop) backdrop.classList.add("open");
  refreshRecolectorStatus();
}

function closeRecolectorDrawer() {
  const drawer = document.getElementById("recolectorDrawer");
  const backdrop = document.getElementById("recolectorBackdrop");
  if (drawer) drawer.classList.remove("open");
  if (backdrop) backdrop.classList.remove("open");
}

const REC_THREAD_STORAGE_KEY = "boletaria_recolector_thread_v1";

function loadSharedRecThread() {
  try {
    const raw = localStorage.getItem(REC_THREAD_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch (_) {
    return [];
  }
}

function saveSharedRecThread(items) {
  try {
    localStorage.setItem(REC_THREAD_STORAGE_KEY, JSON.stringify(items.slice(-40)));
  } catch (_) {}
}

// What the chat remembers (place, day) travels with each answer of the conversation: a new one starts blank
function lastRecMemory() {
  const items = loadSharedRecThread();
  for (let i = items.length - 1; i >= 0; i -= 1) if (items[i].memory) return items[i].memory;
  return null;
}

function pushSharedRecMessage(role, html, memory = null) {
  const items = loadSharedRecThread();
  items.push({ role, html, ts: Date.now(), ...(memory ? { memory } : {}) });
  saveSharedRecThread(items);
}

function clearDrawerWelcomeHero() {
  const hero = document.getElementById("recDrawerWelcome");
  if (hero) hero.remove();
  const drawer = document.getElementById("recolectorDrawer");
  if (drawer) drawer.classList.remove("is-empty");
}

function hydrateStudioRecThread() {
  const box = document.getElementById("recMessages");
  if (!box) return;
  const items = loadSharedRecThread();
  const gEl = document.getElementById("recDrawerGreeting");
  if (gEl && typeof accountState !== "undefined" && accountState && accountState.user && accountState.user.name) {
    const first = String(accountState.user.name).trim().split(/\s+/)[0];
    if (first) gEl.textContent = `Hola, ${first}`;
  }
  if (items.length === 0) return;
  clearDrawerWelcomeHero();
  box.innerHTML = "";
  for (const it of items) {
    const div = document.createElement("div");
    div.className = `rec-msg ${it.role === "user" ? "user" : "assistant"}`;
    div.innerHTML = it.html || "";
    bindRecSectorButtons(div);
    box.appendChild(div);
  }
  box.scrollTop = box.scrollHeight;
}

function appendRecMessage(role, html, persist = true) {
  const box = document.getElementById("recMessages");
  if (!box) return null;
  clearDrawerWelcomeHero();
  const div = document.createElement("div");
  div.className = `rec-msg ${role}`;
  div.innerHTML = html;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
  if (persist) pushSharedRecMessage(role, html);
  return div;
}

function bindRecSectorButtons(container) {
  if (!container) return;
  container.querySelectorAll(".rec-sector-go, .rec-spot-cta, .rec-alt-link").forEach((el) => {
    el.addEventListener("click", (ev) => {
      let lon = parseFloat(el.dataset.lon);
      let lat = parseFloat(el.dataset.lat);
      let targetZone = el.dataset.zone || "";
      if ((!Number.isFinite(lon) || !Number.isFinite(lat)) && el.getAttribute("href")) {
        try {
          const u = new URL(el.getAttribute("href"), window.location.origin);
          lon = parseFloat(u.searchParams.get("lon"));
          lat = parseFloat(u.searchParams.get("lat"));
          targetZone = targetZone || (u.searchParams.get("zone") || "");
        } catch (_) {}
      }
      // The answer may be about another day («en julio»): open the map on that day, not on the one selected
      const linkDate = (/[?&]date=(\d{4}-\d{2}-\d{2})/.exec(el.getAttribute("href") || "") || [])[1];
      const dateEl = document.getElementById("targetDate");
      if (!Number.isFinite(lon) || !Number.isFinite(lat)) return;
      ev.preventDefault();
      if (linkDate && dateEl && dateEl.value !== linkDate) {
        dateEl.value = linkDate;
        dateEl.dispatchEvent(new Event("change", { bubbles: true }));
      }
      if (targetZone && (CAMERA_PRESETS[targetZone] || getCustomZoneById(targetZone))) {
        syncActiveZone(targetZone, { refreshSummary: true, refreshImproving: true });
      }
      if (mapShellEl && mapShellEl.classList.contains("inspector-collapsed")) {
        mapShellEl.classList.remove("inspector-collapsed");
      }
      if (window.innerWidth <= 768) {
        closeRecolectorDrawer();
        if (mapShellEl) mapShellEl.classList.add("panel-collapsed");
      }
      map.flyTo({ center: [lon, lat], zoom: 14.2, pitch: is3D ? 58 : 0, duration: 950 });
      if (isUserSignedIn) inspectCoords(lon, lat, { skipFly: true });
      showNotice(`Volando al punto recomendado (${lat.toFixed(4)}° N, ${lon.toFixed(4)}° E).`, true);
    });
  });
}

function renderSectorButtonsHtml(sectors, recommendedSpot = null, mapActions = null) {
  const actions = Array.isArray(mapActions) && mapActions.length > 0 ? mapActions : null;
  const primary = recommendedSpot || (actions ? actions[0] : null);
  if (primary && primary.studio_url) {
    const alts = (actions || []).slice(1, 3).map((a) => (
      `<a class="rec-alt-link" href="${escapeRecHtml(a.studio_url)}" data-zone="${escapeRecHtml(a.zone_id || "")}" data-lon="${a.lon}" data-lat="${a.lat}" target="boletaria_studio">` +
      `Opción #${a.rank}: ${escapeRecHtml(a.zone_name || "")} (${a.elev_m} m · ${Number(a.suitability_pct || 0).toFixed(0)}%) &#8599;</a>`
    )).join("");
    const hostTxt = primary.host_label ? ` · ${escapeRecHtml(primary.host_label)}` : "";
    const pa = primary.permit_access;
    const permitPill = pa && pa.label_es
      ? `<span class="rec-permit-pill ${escapeRecHtml(pa.status || "")}" title="${escapeRecHtml(pa.detail_es || "")}">${escapeRecHtml(pa.label_es)}</span>`
      : "";
    return `
      <div class="rec-spot-card">
        <span class="rec-spot-kicker">Punto recomendado en Studio 3D</span>
        <span class="rec-spot-title">${escapeRecHtml(primary.zone_name || "")} · ${primary.elev_m} m (${Number(primary.suitability_pct || 0).toFixed(0)}%)</span>
        <span class="rec-spot-meta">${Number(primary.lat).toFixed(4)}° N, ${Number(primary.lon).toFixed(4)}° E${hostTxt}</span>
        ${permitPill}
        <a class="rec-spot-cta" href="${escapeRecHtml(primary.studio_url)}" data-zone="${escapeRecHtml(primary.zone_id || "")}" data-lon="${primary.lon}" data-lat="${primary.lat}" target="boletaria_studio">Abrir punto en Studio 3D &#8599;</a>
      </div>
      ${alts ? `<div class="rec-alt-links">${alts}</div>` : ""}
    `;
  }
  if (!Array.isArray(sectors) || sectors.length === 0) return "";
  const btns = sectors.slice(0, 3).map((s, idx) => (
    `<button type="button" class="rec-sector-go" data-zone="${escapeRecHtml(s.zone_id || "")}" data-lon="${s.lon}" data-lat="${s.lat}">` +
    `Ir a Sector ${idx + 1} (${Math.round(Number(s.elev_m) || 0)} m · ${Number(s.point_suitability_pct || s.mean_suitability_pct || 0).toFixed(0)}%)` +
    `</button>`
  )).join("");
  return `<div class="rec-sector-btns">${btns}</div>`;
}

async function requestRecolectorDailyBrief(opts = {}) {
  if (recolectorBusy) return;
  openRecolectorDrawer();
  if (recDrawerChatLocked || isFreePlan()) {
    applyRecDrawerPlanGate();
    showNotice("El chat de Recolector+ forma parte de Pro Recolector.", false);
    return;
  }
  const ctx = getRecolectorTargetContext();
  if (opts.forceCurrentMapZone) {
    const st = getState();
    ctx.zone = st.zone;
    ctx.zoneLabel = REC_ZONE_LABELS[st.zone] || st.zone;
  }
  appendRecMessage("user", `Informe diario Recolector+ · ${escapeRecHtml(ctx.zoneLabel)} (${escapeRecHtml(ctx.date)})`, true);
  const loader = appendRecMessage("assistant", "Calculando informe diario con datos reales de <strong>Boletáculo&reg;</strong>...", false);
  recolectorBusy = true;
  try {
    const resp = await fetch("/api/recolector/daily-brief", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        zone: ctx.zone,
        date: ctx.date,
        species: ctx.species,
        scenario: ctx.scenario,
        live: ctx.live,
        lon: ctx.lon,
        lat: ctx.lat,
      }),
    });
    const data = await resp.json();
    if (data && data.quota) renderRecolectorQuota(data.quota);
    if (!resp.ok) {
      if (loader) {
        loader.innerHTML = `<div class="rec-safety-box danger">${escapeRecHtml(data.error || "No se pudo generar el informe diario.")}</div>`;
      }
      return;
    }
    const m = data.metrics || {};
    const sec = data.sections || {};
    const cacheTag = data.cached ? "Caché · 0 cuota consumida" : "Recién generado · 1 consulta";
    const cardHtml = `
      <div class="rec-brief-head">
        <div class="rec-brief-title">${escapeRecHtml(data.title || "Informe Diario Recolector+")}</div>
        <span class="rec-verdict-pill ${escapeRecHtml(data.verdict || "moderado")}">${escapeRecHtml(data.verdict_label || "")}</span>
      </div>
      <div class="rec-kpi-strip">
        <div class="rec-kpi"><strong>${Number(m.max_suitability_pct || 0).toFixed(0)}%</strong><span>Máx. legal</span></div>
        <div class="rec-kpi"><strong>${Number(m.optimal_harvestable_ha || 0).toFixed(0)} ha</strong><span>Óptimas</span></div>
        <div class="rec-kpi"><strong>${Number(m.rain_25d_mm || 0).toFixed(0)} mm</strong><span>Lluvia 25d</span></div>
        <div class="rec-kpi"><strong>${Number(m.soil_temp_c || 0).toFixed(1)}°C</strong><span>Tª suelo</span></div>
      </div>
      <div class="rec-sec-block"><strong>Cómo está:</strong> ${escapeRecHtml(sec.estado_brotacion || "")}</div>
      <div class="rec-sec-block"><strong>Lluvia y suelo:</strong> ${escapeRecHtml(sec.meteo_y_suelo || "")}</div>
      <div class="rec-sec-block"><strong>Próximos días:</strong> ${escapeRecHtml(sec.ventana_dias || "")}</div>
      <div class="rec-sec-block"><strong>Normativa:</strong> ${escapeRecHtml(sec.normativa_cotos || "")}</div>
      <div class="rec-sec-block"><strong>Estrategia:</strong> ${escapeRecHtml(sec.estrategia_campo || "")}</div>
      ${renderSectorButtonsHtml(data.top_sectors, data.recommended_spot, data.map_actions)}
      <div class="rec-meta-tags">
        <span class="rec-meta-tag">${escapeRecHtml(cacheTag)}</span>
        <span class="rec-meta-tag">${escapeRecHtml(data.species_name || "")}</span>
      </div>
    `;
    if (loader) {
      loader.innerHTML = cardHtml;
      bindRecSectorButtons(loader);
      pushSharedRecMessage("assistant", cardHtml);
    }
  } catch (_) {
    if (loader) {
      loader.innerHTML = `<div class="rec-safety-box danger">Error de conexión con Recolector+.</div>`;
    }
  } finally {
    recolectorBusy = false;
    const box = document.getElementById("recMessages");
    if (box) box.scrollTop = box.scrollHeight;
  }
}

async function sendRecolectorChat(message, presetId = null) {
  if (recolectorBusy) return;
  const cleanMsg = String(message || "").trim();
  if (!cleanMsg && !presetId) return;
  openRecolectorDrawer();
  if (recDrawerChatLocked || isFreePlan()) {
    applyRecDrawerPlanGate();
    showNotice("El chat de Recolector+ forma parte de Pro Recolector.", false);
    return;
  }
  const ctx = getRecolectorTargetContext();
  appendRecMessage("user", escapeRecHtml(cleanMsg || presetId), true);
  const loader = appendRecMessage("assistant", "Consultando contexto real de <strong>Boletáculo&reg;</strong>...", false);
  recolectorBusy = true;
  const sendBtn = document.getElementById("recSendBtn");
  if (sendBtn) sendBtn.disabled = true;
  try {
    const resp = await fetch("/api/recolector/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: cleanMsg,
        preset: presetId,
        zone: ctx.zone,
        date: ctx.date,
        species: ctx.species,
        scenario: ctx.scenario,
        live: ctx.live,
        lon: ctx.lon,
        lat: ctx.lat,
        memory: lastRecMemory(),
      }),
    });
    const data = await resp.json();
    if (data && data.quota) renderRecolectorQuota(data.quota);
    if (!resp.ok) {
      if (loader) {
        loader.innerHTML = `<div class="rec-safety-box danger">${escapeRecHtml(data.error || "No se pudo completar la consulta.")}</div>`;
      }
      return;
    }
    const isGreeting = data.intent === "greeting";
    const attachAction = data.permit_upload_action;
    const plansHtml = (data.permit_plans || []).map((p) => {
      const save = new URLSearchParams({ adjuntar: "1", coto: p.coto, municipio: p.coto, desde: p.date, hasta: p.valid_to, kg: p.quota_kg });
      return `<div class="rec-spot-card" style="margin-top:8px">
          <span class="rec-spot-kicker">Permiso de ${escapeRecHtml(p.coto)}</span>
          <span class="rec-spot-meta">Lo rellenas y lo pagas tú, en su web oficial.</span>
          <a class="rec-spot-cta" href="${escapeRecHtml(p.url)}" target="_blank" rel="noopener noreferrer" data-permit-assistant="1" data-bpa-coto="${escapeRecHtml(p.coto)}" data-bpa-url="${escapeRecHtml(p.url)}" data-bpa-button="${escapeRecHtml(p.button)}" data-bpa-date="${escapeRecHtml(p.date || "")}" data-bpa-valid-to="${escapeRecHtml(p.valid_to || p.date || "")}" data-bpa-quota="${escapeRecHtml(p.quota_kg || 5)}">${escapeRecHtml(p.button)}&nbsp;&#8599;</a>
          <a class="legal-sub-link" href="/cuenta?${escapeRecHtml(save.toString())}#permisos" target="_blank" rel="noopener">Ya lo tengo: guardarlo</a>
        </div>`;
    }).join("");
    const attachHtml = plansHtml || (attachAction && attachAction.url
      ? `<div class="rec-spot-card" style="margin-top:8px">
          <span class="rec-spot-kicker">Cartera digital · Preparado para OCR</span>
          <span class="rec-spot-meta">${escapeRecHtml(attachAction.note || "")}</span>
          <a class="rec-spot-cta" href="${escapeRecHtml(attachAction.url)}" target="_blank" rel="noopener">${escapeRecHtml(attachAction.label || "Adjuntar documento")} &#8599;</a>
        </div>`
      : "");
    const html = `
      <div>${formatRecSimpleMd(data.reply || "")}</div>
      ${isGreeting ? "" : renderSectorButtonsHtml(data.top_sectors, data.recommended_spot, data.map_actions)}
      ${attachHtml}
    `;
    if (loader) {
      loader.innerHTML = html;
      bindRecSectorButtons(loader);
      pushSharedRecMessage("assistant", html, data.memory);
    }
  } catch (_) {
    if (loader) {
      loader.innerHTML = `<div class="rec-safety-box danger">No se pudo conectar con el servidor de Recolector+.</div>`;
    }
  } finally {
    recolectorBusy = false;
    if (sendBtn) sendBtn.disabled = false;
    // Long answers start with whether you can go: show the beginning, not the end
    const box = document.getElementById("recMessages");
    if (box && loader) box.scrollTop += loader.getBoundingClientRect().top - box.getBoundingClientRect().top - 12;
  }
}

function startVisionProgressWidget(container) {
  const estMs = Math.max(2500, Math.min(14000, Number(localStorage.getItem("boletaria_vision_avg_ms")) || 5500));
  const startedAt = performance.now();
  if (container) {
    container.innerHTML = `
      <div class="vision-progress-card">
        <div class="vision-progress-head">
          <span>Analizando con <strong>Boletáculo Vision</strong></span>
          <strong class="vp-pct">4%</strong>
        </div>
        <div class="vision-progress-track"><div class="vision-progress-fill" style="width:4%"></div></div>
        <div class="vision-progress-meta">
          <span class="vp-stage">Preparando imagen...</span>
          <span class="vp-eta">~${Math.max(1, Math.ceil(estMs / 1000))} s restantes</span>
        </div>
      </div>
    `;
  }
  const timer = setInterval(() => {
    if (!container) return;
    const elapsed = performance.now() - startedAt;
    const ratio = elapsed / estMs;
    const pct = ratio < 0.85 ? Math.round(4 + ratio * 88) : Math.min(95, Math.round(79 + (1 - Math.exp(-(ratio - 0.85) * 1.4)) * 16));
    const remSec = Math.max(0, Math.ceil((estMs - elapsed) / 1000));
    let stage = "Preparando y normalizando imagen...";
    if (pct >= 80) stage = "Calculando Top-3 y nivel de fiabilidad...";
    else if (pct >= 50) stage = "Evaluando especies ibéricas y posibles tóxicas...";
    else if (pct >= 22) stage = "Extrayendo rasgos morfológicos (sombrero, poros y pie)...";
    const fillEl = container.querySelector(".vision-progress-fill");
    const pctEl = container.querySelector(".vp-pct");
    const stEl = container.querySelector(".vp-stage");
    const etaEl = container.querySelector(".vp-eta");
    if (fillEl) fillEl.style.width = `${pct}%`;
    if (pctEl) pctEl.textContent = `${pct}%`;
    if (stEl) stEl.textContent = stage;
    if (etaEl) etaEl.textContent = remSec > 0 ? `~${remSec} s restantes` : "Finalizando predicción...";
  }, 120);
  return {
    finish() {
      clearInterval(timer);
      const dur = Math.max(1200, Math.min(20000, performance.now() - startedAt));
      const prev = Number(localStorage.getItem("boletaria_vision_avg_ms")) || estMs;
      try { localStorage.setItem("boletaria_vision_avg_ms", String(Math.round(prev * 0.6 + dur * 0.4))); } catch (_) {}
      if (container) {
        const fillEl = container.querySelector(".vision-progress-fill");
        const pctEl = container.querySelector(".vp-pct");
        if (fillEl) fillEl.style.width = "100%";
        if (pctEl) pctEl.textContent = "100%";
      }
    },
    abort() {
      clearInterval(timer);
    },
  };
}

async function uploadRecolectorPhoto(file) {
  if (!file || recolectorBusy) return;
  openRecolectorDrawer();
  const ctx = getRecolectorTargetContext();
  const previewUrl = URL.createObjectURL(file);
  appendRecMessage("user", "Foto enviada a Boletáculo Vision", true);
  const loader = appendRecMessage("assistant", "", false);
  const progress = startVisionProgressWidget(loader);
  recolectorBusy = true;
  try {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("zone", ctx.zone);
    fd.append("species", ctx.species);
    fd.append("date", ctx.date);
    const resp = await fetch("/api/recolector/vision", {
      method: "POST",
      body: fd,
    });
    const data = await resp.json();
    if (data && data.quota) renderRecolectorQuota(data.quota);
    if (!resp.ok) {
      progress.abort();
      if (loader) {
        loader.innerHTML = `<div class="rec-safety-box danger">${escapeRecHtml(data.error || "No se pudo analizar la foto.")}</div>`;
      }
      return;
    }
    progress.finish();
    const rows = (data.top_candidates || []).map((c) => {
      const pct = Math.max(0, Math.min(100, Number(c.confidence_pct) || 0));
      const barCls = c.is_dangerous ? "danger" : (c.category === "bluing_caution" ? "warn" : "");
      const warnIcon = c.is_dangerous ? "Precaución · " : "";
      return `
        <div class="rec-vision-row">
          <div class="rec-vision-label">
            <span><strong>${warnIcon}<em>${escapeRecHtml(c.scientific_name)}</em></strong> · ${escapeRecHtml(c.common_name)}</span>
            <strong>${pct.toFixed(1)}%</strong>
          </div>
          <div class="rec-vision-bar"><div class="rec-vision-bar-fill ${barCls}" style="width:${pct}%"></div></div>
        </div>
      `;
    }).join("");
    const backendLabel = `${data.model_name || "Boletáculo Vision"} ${data.model_version || ""}`.trim();
    const accessLabel = data.vision_access === "unlimited_paid"
      ? "Visión ilimitada · 0 cuota chat"
      : "Fiabilidad abierta · 0 cuota chat";
    if (loader) {
      const visionHtml = `
        <div class="rec-safety-box danger">${escapeRecHtml(data.warning || data.safety_notice || "")}</div>
        <div style="font-weight:700;font-size:12.5px;color:#f8fafc">${data.abstained ? "Ninguna especie destaca lo suficiente" : "Las tres especies más parecidas"}</div>
        ${rows}
        <div class="rec-sec-block">${escapeRecHtml(data.expert_summary || "")}</div>
        <div class="rec-meta-tags">
          <span class="rec-meta-tag">${escapeRecHtml(backendLabel)}</span>
          <span class="rec-meta-tag">${escapeRecHtml(accessLabel)}</span>
        </div>
      `;
      loader.innerHTML = `<img class="rec-vision-thumb" src="${previewUrl}" alt="Foto analizada por Boletáculo Vision" />` + visionHtml;
      pushSharedRecMessage("assistant", visionHtml);
    }
  } catch (_) {
    progress.abort();
    if (loader) {
      loader.innerHTML = `<div class="rec-safety-box danger">Error al enviar la imagen a Boletáculo Vision.</div>`;
    }
  } finally {
    recolectorBusy = false;
    setTimeout(() => URL.revokeObjectURL(previewUrl), 15000);
    const box = document.getElementById("recMessages");
    if (box) box.scrollTop = box.scrollHeight;
  }
}

document.getElementById("openRecolectorBtn")?.addEventListener("click", () => {
  hydrateStudioRecThread();
  openRecolectorDrawer();
});
document.getElementById("openRecolectorTabBtn")?.addEventListener("click", () => {
  const ctx = getRecolectorTargetContext();
  const useFav = document.getElementById("recUseFavoriteZone")?.checked ? "1" : "0";
  const qs = new URLSearchParams({
    zone: ctx.zone,
    date: ctx.date,
    species: ctx.species,
    scenario: ctx.scenario,
    favorite: useFav,
  });
  window.open(`/recolector?${qs.toString()}`, "boletaria_recolector_tab");
});
window.addEventListener("storage", (ev) => {
  if (ev.key === REC_THREAD_STORAGE_KEY) hydrateStudioRecThread();
});
document.getElementById("closeRecolectorBtn")?.addEventListener("click", closeRecolectorDrawer);
document.getElementById("recolectorBackdrop")?.addEventListener("click", closeRecolectorDrawer);
document.getElementById("btnGenerateCalendarBrief")?.addEventListener("click", () => {
  requestRecolectorDailyBrief({ forceCurrentMapZone: !document.getElementById("recUseFavoriteZone")?.checked });
});
document.getElementById("recUseFavoriteZone")?.addEventListener("change", syncRecolectorContextLabels);
["targetDate", "zoneSelect", "species", "fcOffset"].forEach((id) => {
  document.getElementById(id)?.addEventListener("change", syncRecolectorContextLabels);
});
document.querySelectorAll(".preset-btn").forEach((btn) => {
  btn.addEventListener("click", () => setTimeout(syncRecolectorContextLabels, 30));
});
document.querySelectorAll("#recQuickChips .rec-chip, #recDrawerWelcome [data-rec-action]").forEach((chip) => {
  chip.addEventListener("click", () => {
    const act = chip.dataset.recAction;
    if (act === "identify_photo") {
      document.getElementById("recPhotoInput")?.click();
      return;
    }
    if (recDrawerChatLocked || isFreePlan()) {
      showNotice("El chat de Recolector+ forma parte de Pro Recolector.", false);
      return;
    }
    if (act === "daily_brief") {
      requestRecolectorDailyBrief();
    } else if (act) {
      sendRecolectorChat(chip.dataset.recPrompt || chip.textContent.trim(), act);
    }
  });
});
document.getElementById("recDrawerGateVisionBtn")?.addEventListener("click", () => {
  document.getElementById("recPhotoInput")?.click();
});
const _recChatInput = document.getElementById("recChatInput");
function autoSizeRecDrawerInput() {
  if (!_recChatInput) return;
  _recChatInput.style.height = "auto";
  _recChatInput.style.height = Math.max(58, Math.min(_recChatInput.scrollHeight, 160)) + "px";
}
_recChatInput?.addEventListener("input", autoSizeRecDrawerInput);
_recChatInput?.addEventListener("keydown", (ev) => {
  if (ev.key === "Enter" && !ev.shiftKey) {
    ev.preventDefault();
    document.getElementById("recChatForm")?.requestSubmit();
  }
});
document.getElementById("recChatForm")?.addEventListener("submit", (ev) => {
  ev.preventDefault();
  const inp = document.getElementById("recChatInput");
  if (!inp) return;
  const txt = inp.value.trim();
  if (!txt) return;
  inp.value = "";
  autoSizeRecDrawerInput();
  sendRecolectorChat(txt, null);
});
document.getElementById("recPhotoBtn")?.addEventListener("click", () => {
  document.getElementById("recPhotoInput")?.click();
});
document.getElementById("recPhotoInput")?.addEventListener("change", (ev) => {
  const file = ev.target && ev.target.files && ev.target.files[0];
  if (file) {
    uploadRecolectorPhoto(file);
    ev.target.value = "";
  }
});
syncRecolectorContextLabels();

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}
