import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Animated,
  Dimensions,
  Keyboard,
  LayoutAnimation,
  Linking,
  Modal,
  PanResponder,
  Platform,
  Pressable,
  ScrollView,
  Share,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  TouchableOpacity,
  UIManager,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import * as Location from "expo-location";
import * as Haptics from "expo-haptics";
import Svg, {
  Circle,
  Defs,
  Line,
  LinearGradient,
  Polygon,
  Polyline,
  Rect,
  Stop,
} from "react-native-svg";
import {
  BoletariaApi,
  addDaysIso,
  daysFromToday,
  getTodayIso,
  haversineKm,
  isLiveTenDayWindow,
} from "../api/client";
import { BottomSheetModal } from "../components/BottomSheetModal";
import { Map3DCanvas, Map3DCanvasHandle } from "../components/Map3DCanvas";
import { BoletusTabIcon } from "../components/TabIcons";
import { SERIF_FONT } from "../theme";
import { closedDay } from "../utils/closedDays";
import { hasOfflinePack } from "../utils/offlinePacks";
import { playSetalSavedSound, playZoneCreatedSound } from "../utils/sounds";
import {
  BASEMAP_OPTIONS,
  BASE_ZONES,
  BasemapId,
  CustomZone,
  FactorBreakdownTier,
  ForecastResponse,
  formatSpeciesDisplayName,
  getPlanTier,
  ImprovingSector,
  InspectResponse,
  NightFrostRiskInfo,
  OVERLAY_LAYERS,
  OverlayLayerId,
  PermitPlan,
  PermitRecord,
  SPECIES_GROUPS,
  SPECIES_OPTIONS,
  SpeciesGuild,
  SpeciesId,
  StudioThemeMode,
} from "../types";

const MONO_FONT = Platform.select({
  ios: "Menlo",
  android: "monospace",
  default: "monospace",
});

interface StudioPalette {
  mode: StudioThemeMode;
  isLight: boolean;
  bg: string;
  panel: string;
  panelGlass: string;
  panelSoft: string;
  surfaceInset: string;
  text: string;
  textSoft: string;
  muted: string;
  border: string;
  borderStrong: string;
  accent: string;
  accentBright: string;
  accentSoft: string;
  accentBorder: string;
  moss: string;
  terracotta: string;
  terracottaSoft: string;
  terracottaBorder: string;
  amber: string;
  amberSoft: string;
  amberBorder: string;
  danger: string;
  dangerSoft: string;
  dangerBorder: string;
  dangerText: string;
  info: string;
  infoSoft: string;
  infoBorder: string;
  frostHighBg: string;
  frostHighBorder: string;
  frostHighText: string;
  frostModBg: string;
  frostModBorder: string;
  frostModText: string;
  pink: string;
  pinkBright: string;
  pinkSoft: string;
  pinkBorder: string;
  shadowColor: string;
  handle: string;
  trackBg: string;
  backdrop: string;
  onAccent: string;
}

function getStudioPalette(mode: StudioThemeMode): StudioPalette {
  if (mode === "light") {
    return {
      mode: "light",
      isLight: true,
      bg: "#EAE6DC",
      panel: "#F3F0E8",
      panelGlass: "rgba(243, 240, 232, 0.96)",
      panelSoft: "#FAF8F3",
      surfaceInset: "#EAE6DC",
      text: "#191918",
      textSoft: "#44423C",
      muted: "#6E6B63",
      border: "rgba(25, 25, 24, 0.16)",
      borderStrong: "rgba(25, 25, 24, 0.34)",
      accent: "#2D5A3D",
      accentBright: "#2D5A3D",
      accentSoft: "rgba(45, 90, 61, 0.10)",
      accentBorder: "rgba(45, 90, 61, 0.42)",
      moss: "#2D5A3D",
      terracotta: "#C96442",
      terracottaSoft: "rgba(201, 100, 66, 0.12)",
      terracottaBorder: "rgba(201, 100, 66, 0.42)",
      amber: "#9A4E0B",
      amberSoft: "rgba(180, 83, 9, 0.10)",
      amberBorder: "rgba(180, 83, 9, 0.38)",
      danger: "#B91C1C",
      dangerSoft: "rgba(185, 28, 28, 0.09)",
      dangerBorder: "rgba(185, 28, 28, 0.40)",
      dangerText: "#991B1B",
      info: "#1D4ED8",
      infoSoft: "rgba(29, 78, 216, 0.08)",
      infoBorder: "rgba(29, 78, 216, 0.34)",
      frostHighBg: "rgba(30, 64, 175, 0.09)",
      frostHighBorder: "rgba(29, 78, 216, 0.42)",
      frostHighText: "#1E3A8A",
      frostModBg: "rgba(14, 116, 144, 0.08)",
      frostModBorder: "rgba(14, 116, 144, 0.36)",
      frostModText: "#155E75",
      pink: "#BE185D",
      pinkBright: "#9D174D",
      pinkSoft: "rgba(190, 24, 93, 0.09)",
      pinkBorder: "rgba(190, 24, 93, 0.38)",
      shadowColor: "rgba(25, 25, 24, 0.24)",
      handle: "rgba(25, 25, 24, 0.28)",
      trackBg: "rgba(25, 25, 24, 0.12)",
      backdrop: "rgba(25, 25, 24, 0.44)",
      onAccent: "#FAF8F3",
    };
  }
  return {
    mode: "dark",
    isLight: false,
    bg: "#0F1311",
    panel: "#141A17",
    panelGlass: "rgba(15, 19, 17, 0.95)",
    panelSoft: "#1B231F",
    surfaceInset: "rgba(10, 14, 12, 0.72)",
    text: "#F4F1E8",
    textSoft: "#CFCBC0",
    muted: "#949186",
    border: "rgba(244, 241, 232, 0.14)",
    borderStrong: "rgba(244, 241, 232, 0.30)",
    accent: "#10B981",
    accentBright: "#34D399",
    accentSoft: "rgba(16, 185, 129, 0.14)",
    accentBorder: "rgba(52, 211, 153, 0.44)",
    moss: "#1E4631",
    terracotta: "#D97757",
    terracottaSoft: "rgba(217, 119, 87, 0.14)",
    terracottaBorder: "rgba(217, 119, 87, 0.44)",
    amber: "#FBBF24",
    amberSoft: "rgba(251, 191, 36, 0.12)",
    amberBorder: "rgba(251, 191, 36, 0.38)",
    danger: "#F87171",
    dangerSoft: "rgba(248, 113, 113, 0.14)",
    dangerBorder: "rgba(248, 113, 113, 0.44)",
    dangerText: "#FECACA",
    info: "#7DD3FC",
    infoSoft: "rgba(56, 189, 248, 0.12)",
    infoBorder: "rgba(56, 189, 248, 0.38)",
    frostHighBg: "rgba(56, 189, 248, 0.14)",
    frostHighBorder: "rgba(56, 189, 248, 0.46)",
    frostHighText: "#BAE6FD",
    frostModBg: "rgba(125, 211, 252, 0.10)",
    frostModBorder: "rgba(125, 211, 252, 0.34)",
    frostModText: "#E0F2FE",
    pink: "#EC4899",
    pinkBright: "#F472B6",
    pinkSoft: "rgba(236, 72, 153, 0.14)",
    pinkBorder: "rgba(244, 114, 182, 0.42)",
    shadowColor: "rgba(0, 0, 0, 0.45)",
    handle: "rgba(244, 241, 232, 0.28)",
    trackBg: "rgba(255, 255, 255, 0.10)",
    backdrop: "rgba(7, 11, 14, 0.58)",
    onAccent: "#091510",
  };
}

const SIMPLE_LIMITING_MAP: Record<string, string> = {
  "Incendio reciente": "el monte ha ardido hace poco",
  Pendiente: "el terreno tiene demasiada pendiente",
  "Heladas recientes": "el suelo ha estado helado estos últimos días",
  "Viento seco": "el viento seco de estos días reseca el suelo",
  "Huésped vegetal": "no hay suficientes árboles compatibles (pinos, robles o castaños) en este punto",
  Altitud: "la altitud queda fuera de la cota habitual de esta especie",
  "Cobertura dosel (FCC)": "el bosque es demasiado abierto o demasiado cerrado en este rodal",
  "pH suelo": "el tipo de suelo no es el más favorable para el micelio",
  "Humedad edáfica": "el suelo todavía está demasiado seco",
  "Temperatura suelo": "la temperatura del suelo está fuera del rango óptimo",
  "Lluvia acumulada (25 días)": "ha llovido poco durante las últimas 3 semanas",
  "Lluvia antecedente (API)": "ha llovido poco durante las últimas 3 semanas",
  "Choque térmico": "falta el contraste suave de lluvia previa y enfriamiento nocturno",
  "Últimos tres meses": "los últimos tres meses no se parecen a los que suelen traer boletus en estas fechas",
  "Lluvia de las últimas semanas": "ha llovido poco en las últimas semanas",
  "Temperatura de las últimas semanas": "las últimas semanas han sido demasiado frías o demasiado cálidas",
};

function normalizeTextToken(str?: string | null): string {
  return String(str || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
}

function findMatchingActivePermit(
  legalInfo: InspectResponse["legal"],
  targetDateIso: string,
  zoneId: string,
  permits: PermitRecord[]
): PermitRecord | null {
  if (!legalInfo || legalInfo.zone_id === 0) return null;
  if (!Array.isArray(permits) || permits.length === 0) return null;
  const official = Array.isArray(legalInfo.permit_tokens) ? legalInfo.permit_tokens : null;
  const checkDate = (targetDateIso || getTodayIso()).slice(0, 10);
  const haystack = normalizeTextToken(
    [legalInfo.municipality, legalInfo.label, legalInfo.permit_note, zoneId].filter(Boolean).join(" ")
  );
  const tokens = [
    "rascafria",
    "lozoya",
    "guadarrama",
    "miraflores",
    "canencia",
    "pedriza",
    "rincon",
    "montejo",
    "puebla",
    "oeste",
    "cenicientos",
    "cadalso",
    "rozas",
    "micocyl",
    "madrid",
    "navafria",
    "espinar",
  ].filter((t) => haystack.includes(t));

  return (
    permits.find((perm) => {
      if (!perm || perm.is_demo) return false;
      if (perm.valid_from && checkDate < String(perm.valid_from).slice(0, 10)) return false;
      if (perm.valid_to && checkDate > String(perm.valid_to).slice(0, 10)) return false;
      if (official) {
        const own = normalizeTextToken([perm.coto_name, perm.municipality].filter(Boolean).join(" ")).replace(
          "valle del lozoya",
          ""
        );
        return official.some((t) => own.includes(normalizeTextToken(t)));
      }
      const pText = normalizeTextToken([perm.coto_name, perm.municipality, perm.notes].filter(Boolean).join(" "));
      if (!pText) return false;
      if (tokens.some((t) => pText.includes(t))) return true;
      const muniWords = normalizeTextToken(legalInfo.municipality || "")
        .split(/[^a-z0-9]+/)
        .filter((w) => w.length >= 4);
      return muniWords.some((w) => pText.includes(w));
    }) || null
  );
}

export interface FocusRequest {
  id: number;
  lon: number;
  lat: number;
  zoom?: number;
  zoneId?: string;
  inspect?: boolean;
}

interface Props {
  api: BoletariaApi;
  apiBaseUrl: string;
  authToken?: string | null;
  isActive?: boolean;
  userPlan?: string;
  onOpenPlans?: () => void;
  species: SpeciesId;
  onChangeSpecies: (sp: SpeciesId) => void;
  date: string;
  onChangeDate?: (dateIso: string) => void;
  scenario: string;
  live: boolean;
  onChangeScenario: (sc: string, isLive: boolean) => void;
  activeZoneId: string;
  onChangeZoneId: (zoneId: string) => void;
  customZones: CustomZone[];
  permits?: PermitRecord[];
  onOpenPermits?: () => void;
  /** Abre el asistente del permiso */
  onGetPermit?: (plan: PermitPlan) => void;
  studioTheme?: StudioThemeMode;
  onChangeStudioTheme?: (mode: StudioThemeMode) => void;
  signedIn: boolean;
  connected?: boolean;
  onAccountUpdated: () => Promise<void>;
  onFindingsUpdated: () => Promise<void>;
  findingsVersion?: number;
  focusRequest: FocusRequest | null;
  openCreatorTrigger: number;
  onAskCotoInRecolector?: (
    prompt: string,
    pin?: { lon: number; lat: number; zoneId?: string; label?: string }
  ) => void;
}

const SCENARIO_OPTIONS: Array<{
  id: string;
  label: string;
  subtitle: string;
  scenario: string;
  live: boolean;
}> = [
  {
    id: "live",
    label: "Tiempo real (AEMET + previsión)",
    subtitle: "Observación en estaciones + previsión a +10 días",
    scenario: "climatology",
    live: true,
  },
  {
    id: "climatology",
    label: "Lo habitual (10 años · 2016–2025)",
    subtitle: "Años reales recientes (ERA5, Copernicus)",
    scenario: "climatology",
    live: false,
  },
  {
    id: "climatology_5y",
    label: "Lo habitual (5 años · 2021–2025)",
    subtitle: "Últimos cinco años reales (ERA5)",
    scenario: "climatology_5y",
    live: false,
  },
  {
    id: "climatology_2y",
    label: "Lo habitual (2 años · 2024–2025)",
    subtitle: "Últimas dos temporadas reales (ERA5)",
    scenario: "climatology_2y",
    live: false,
  },
];

const QUICK_DATE_OFFSETS = [
  { label: "Hoy", offset: 0 },
  { label: "+2d", offset: 2 },
  { label: "+5d", offset: 5 },
  { label: "+10d", offset: 10 },
  { label: "+14d", offset: 14 },
];

const FACTOR_EXPLANATIONS: Record<string, string> = {
  "Incendio reciente":
    "El monte se ha quemado en los últimos años. Los boletus y el níscalo dependen de árboles vivos y el pasto tarda en recuperarse: no entres a recolectar.",
  Pendiente:
    "En las laderas muy empinadas la hojarasca y el agua se van ladera abajo y el suelo no guarda humedad.",
  "Heladas recientes":
    "El suelo ha estado cerca de helarse en los últimos cinco días. El hielo corta la salida de setas aunque haya llovido.",
  "Viento seco":
    "Un viento fuerte y seco reseca la superficie en pocas horas y frena la salida de setas nuevas.",
  "Huésped vegetal":
    "Los boletus necesitan asociarse a raíces de árboles compatibles (pinos, robles, castaños, hayas o encinas).",
  Altitud:
    "La cota del terreno queda fuera del piso bioclimático óptimo para esta especie.",
  "Cobertura dosel (FCC)":
    "Un bosque demasiado abierto seca rápido el mantillo; uno muy cerrado intercepta la lluvia ligera.",
  "pH suelo":
    "Los boletus prefieren sustratos silíceos ácidos (pH 4,5–6,0); suelos alcalinos limitan el micelio.",
  "Humedad edáfica":
    "Agua retenida en los primeros centímetros del mantillo. Sin humedad suficiente el micelio queda latente.",
  "Temperatura suelo":
    "Por debajo de 5 °C el micelio se detiene por frío; por encima de 24–26 °C se frena por calor.",
  "Lluvia acumulada (25 días)":
    "Precipitación acumulada ponderada de las últimas 3–4 semanas necesaria para activar la brotación.",
  "Lluvia antecedente (API)":
    "Precipitación acumulada ponderada de las últimas 3–4 semanas necesaria para activar la brotación.",
  "Choque térmico":
    "Combina un episodio de lluvia relevante hace 10–20 días con un enfriamiento suave posterior.",
  "Últimos tres meses":
    "Compara la época del año y el tiempo de los últimos tres meses con los días en que se han encontrado boletus. Vale para toda la comarca.",
  "Lluvia de las últimas semanas":
    "Lluvia del último mes y medio (níscalo) o del último mes (seta de cardo). Cuanta más, mejor.",
  "Temperatura de las últimas semanas":
    "Media de los últimos 20 días. Estas especies salen mejor con unos 11 °C; el frío intenso y el calor las frenan.",
  Estacionalidad:
    "Ventana fenológica habitual de fructificación de la especie en el centro peninsular.",
};

function getGuildFactorExplanation(factorName: string, guild: SpeciesGuild): string {
  if (guild === "grassland_eryngium") {
    if (factorName === "Huésped vegetal") {
      return "Hábitat de pastizal abierto y cardo corredor (Eryngium campestre): la seta de cardo crece en praderas, eriales y dehesas abiertas, no bajo bosque cerrado.";
    }
    if (factorName === "Cobertura dosel (FCC)") {
      return "La seta de cardo necesita praderas abiertas con cobertura arbórea muy baja (FCC < 35 %).";
    }
    if (factorName === "pH suelo") {
      return "La seta de cardo prefiere pastizales de pH neutro a calizo (6,0–8,2), aunque también aparece en dehesas silíceas.";
    }
    if (factorName === "Estacionalidad") {
      return "La seta de cardo presenta doble ventana fenológica: primavera (mar–may) y otoño (oct–dic).";
    }
  } else if (guild === "ectomycorrhizal_pine") {
    if (factorName === "Huésped vegetal") {
      return "El níscalo es estrictamente micorrícico de pinos (Pinus sylvestris, pinaster, nigra, pinea o radiata).";
    }
    if (factorName === "pH suelo") {
      return "El grupo de los níscalos fructifica tanto en pinares ácidos (L. deliciosus) como en calizos (L. sanguifluus).";
    }
  }
  return (
    FACTOR_EXPLANATIONS[factorName] ||
    "Factor principal que condiciona la brotación en este enclave."
  );
}

function getGuildSimpleLimitingReason(factorName: string, guild: SpeciesGuild): string {
  if (guild === "grassland_eryngium") {
    if (factorName === "Huésped vegetal") {
      return "no hay pastizal abierto ni hábitat de cardo corredor (Eryngium campestre) en este punto";
    }
    if (factorName === "Cobertura dosel (FCC)") {
      return "hay demasiada cubierta arbórea para la seta de cardo";
    }
    if (factorName === "Estacionalidad") {
      return "estamos fuera de las ventanas de seta de cardo (primavera mar–may y otoño oct–dic)";
    }
  } else if (guild === "ectomycorrhizal_pine") {
    if (factorName === "Huésped vegetal") {
      return "no hay pinar compatible (Pinus) en este punto";
    }
    if (factorName === "Estacionalidad") {
      return "estamos fuera de la campaña otoñal habitual del níscalo (sept–dic)";
    }
  }
  return SIMPLE_LIMITING_MAP[factorName] || "las condiciones meteorológicas recientes";
}

interface LayerLegendSpec {
  title: string;
  stops?: Array<{ offset: string; color: string }>;
  ticks?: string[];
  swatches?: Array<{ color: string; label: string }>;
  explain: string;
}

const LAYER_LEGENDS: Record<OverlayLayerId, LayerLegendSpec> = {
  suitability: {
    title: "Idoneidad Boletus",
    stops: [
      { offset: "0%", color: "#4B5563" },
      { offset: "22%", color: "#D99B26" },
      { offset: "48%", color: "#EA580C" },
      { offset: "74%", color: "#10B981" },
      { offset: "100%", color: "#05F5AF" },
    ],
    ticks: ["0% Nula", "35% Media", "70% Óptima", "100%"],
    explain:
      "Combina hábitat del bosque y clima reciente. Ocre/naranja es potencial medio y verde indica brotación óptima.",
  },
  static_habitat: {
    title: "Hábitat Estático",
    stops: [
      { offset: "0%", color: "#8C723A" },
      { offset: "22%", color: "#D99B26" },
      { offset: "48%", color: "#EA580C" },
      { offset: "74%", color: "#10B981" },
      { offset: "100%", color: "#05F5AF" },
    ],
    ticks: ["0% Nulo", "35% Medio", "70% Óptimo", "100%"],
    explain:
      "Calidad estructural del terreno (árbol huésped, altitud, suelo, pendiente y TWI) sin lluvia reciente.",
  },
  soil_moisture: {
    title: "Humedad del Suelo",
    stops: [
      { offset: "0%", color: "#B45309" },
      { offset: "35%", color: "#EAB308" },
      { offset: "60%", color: "#22C55E" },
      { offset: "82%", color: "#0EA5E9" },
      { offset: "100%", color: "#2563EB" },
    ],
    ticks: ["0,10 Seco", "0,21 Mod.", "0,29 Ópt.", "0,42+ Sat."],
    explain:
      "Marrón y amarillo indican suelo seco; verde marca humedad equilibrada; azul señala suelos muy húmedos.",
  },
  twi: {
    title: "Índice Topográfico (TWI)",
    stops: [
      { offset: "0%", color: "#B45309" },
      { offset: "35%", color: "#EAB308" },
      { offset: "60%", color: "#22C55E" },
      { offset: "82%", color: "#0EA5E9" },
      { offset: "100%", color: "#2563EB" },
    ],
    ticks: ["4 Cresta", "7 Ladera", "9 Vaguada", "11,5+ Hoya"],
    explain:
      "Mide dónde acumula agua el relieve: marrón en crestas secas, verde en laderas frescas y azul en vaguadas.",
  },
  soil_temp: {
    title: "Temperatura del Suelo",
    stops: [
      { offset: "0%", color: "#3B82F6" },
      { offset: "35%", color: "#10B981" },
      { offset: "65%", color: "#F59E0B" },
      { offset: "100%", color: "#DC2626" },
    ],
    ticks: ["<=2 °C Frío", "10 °C Ópt.", "16 °C Templ.", ">=24 °C Cál."],
    explain:
      "Azul indica suelo frío (<5 °C detiene el micelio); verde es rango óptimo; ámbar y rojo señalan calor excesivo.",
  },
  solar: {
    title: "Radiación Solar Diaria",
    stops: [
      { offset: "0%", color: "#0F172A" },
      { offset: "40%", color: "#475569" },
      { offset: "70%", color: "#FACC15" },
      { offset: "100%", color: "#F97316" },
    ],
    ticks: ["1,5 Umbría", "3,7 Semis.", "5,4 Sol", "7,0+ Solana"],
    explain:
      "Tonos oscuros marcan umbrías que conservan humedad; amarillo y naranja señalan solanas expuestas.",
  },
  sun_instant: {
    title: "Sombras Orográficas",
    stops: [
      { offset: "0%", color: "#0F172A" },
      { offset: "45%", color: "#1E293B" },
      { offset: "60%", color: "#FDE047" },
      { offset: "100%", color: "#FEF08A" },
    ],
    ticks: ["Sombra", "Penumbra", "Sol directo"],
    explain:
      "Azul oscuro indica laderas en sombra proyectada por el relieve a la hora solar seleccionada.",
  },
  legal: {
    title: "Zonificación Legal",
    swatches: [
      { color: "#22C55E", label: "Sin coto conocido (si es finca privada, permiso del dueño)" },
      { color: "#F59E0B", label: "Coto regulado (permiso municipal requerido)" },
      { color: "#EF4444", label: "Prohibido (Parque Nacional / Reserva)" },
    ],
    explain:
      "Perímetros legales del terreno. Consulta Recolector+ para verificar cupos y permisos vigentes.",
  },
};

function zoomForRadius(rKm: number): number {
  const r = Math.max(0.05, rKm || 1.5);
  return Math.max(10.6, Math.min(15.6, 12.9 - Math.log2(r)));
}

function formatZoneRadius(rKm: number): string {
  if (rKm < 1) {
    return `${Math.round(rKm * 1000)} m`;
  }
  return `${rKm.toFixed(2).replace(/\.?0+$/, "")} km`;
}

function formatShortEsDate(isoStr?: string): string {
  if (!isoStr || isoStr.length < 10) return isoStr || "";
  const months = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  const parts = isoStr.slice(0, 10).split("-");
  const mIdx = parseInt(parts[1], 10) - 1;
  const dNum = parseInt(parts[2], 10);
  return `${dNum} ${months[mIdx] || parts[1]}`;
}

function formatFullEsDate(isoStr: string): string {
  if (!isoStr || isoStr.length < 10) return isoStr;
  const parts = isoStr.slice(0, 10).split("-");
  return `${formatShortEsDate(isoStr)} ${parts[0]}`;
}

function formatSolarHour(hour: number): string {
  const h = Math.floor(hour);
  const mins = Math.round((hour - h) * 60);
  return `${String(h).padStart(2, "0")}:${String(mins).padStart(2, "0")}`;
}

function cleanFactorLabel(name?: string): string {
  return String(name || "")
    .replace(/Lluvia antecedente \(API\)/gi, "Lluvia acumulada (25 días)")
    .replace(/\s*\(API(?:-25)?\)/gi, "");
}

function GradientBar({
  id,
  stops,
  height = 8,
  borderColor = "rgba(25, 25, 24, 0.22)",
}: {
  id: string;
  stops: Array<{ offset: string; color: string }>;
  height?: number;
  borderColor?: string;
}) {
  return (
    <View
      style={{
        width: "100%",
        height,
        borderRadius: 0,
        overflow: "hidden",
        borderWidth: 1,
        borderColor,
      }}
    >
      <Svg width="100%" height={height} preserveAspectRatio="none" viewBox={`0 0 100 ${height}`}>
        <Defs>
          <LinearGradient id={id} x1="0%" y1="0%" x2="100%" y2="0%">
            {stops.map((s, idx) => (
              <Stop key={`${id}-${idx}`} offset={s.offset} stopColor={s.color} />
            ))}
          </LinearGradient>
        </Defs>
        <Rect x="0" y="0" width="100" height={height} rx={0} fill={`url(#${id})`} />
      </Svg>
    </View>
  );
}

if (Platform.OS === "android" && UIManager.setLayoutAnimationEnabledExperimental) {
  UIManager.setLayoutAnimationEnabledExperimental(true);
}

function animateFluid() {
  LayoutAnimation.configureNext({
    duration: 240,
    update: { type: LayoutAnimation.Types.easeInEaseOut },
    create: {
      type: LayoutAnimation.Types.easeInEaseOut,
      property: LayoutAnimation.Properties.opacity,
    },
    delete: {
      type: LayoutAnimation.Types.easeInEaseOut,
      property: LayoutAnimation.Properties.opacity,
    },
  });
}

const MONTHS_ES_SHORT = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"];
const MONTHS_ES_FULL = [
  "enero",
  "febrero",
  "marzo",
  "abril",
  "mayo",
  "junio",
  "julio",
  "agosto",
  "septiembre",
  "octubre",
  "noviembre",
  "diciembre",
];
const DOW_MINI = ["L", "M", "X", "J", "V", "S", "D"];
const SPECIES_SHORT_CODE: Record<SpeciesId, string> = {
  edulis: "Edu",
  pinophilus: "Pin",
  aereus: "Aer",
  reticulatus: "Ret",
  niscalo: "Nís",
  cardo: "Car",
};

function buildMiniMonthWeeks(year: number, monthIdx: number): Array<Array<{ iso: string; day: number } | null>> {
  const first = new Date(year, monthIdx, 1);
  const daysInMonth = new Date(year, monthIdx + 1, 0).getDate();
  const lead = (first.getDay() + 6) % 7;
  const cells: Array<{ iso: string; day: number } | null> = [];
  for (let i = 0; i < lead; i++) cells.push(null);
  for (let d = 1; d <= daysInMonth; d++) {
    const mm = String(monthIdx + 1).padStart(2, "0");
    const dd = String(d).padStart(2, "0");
    cells.push({ iso: `${year}-${mm}-${dd}`, day: d });
  }
  while (cells.length % 7 !== 0) cells.push(null);
  const weeks: Array<Array<{ iso: string; day: number } | null>> = [];
  for (let i = 0; i < cells.length; i += 7) {
    weeks.push(cells.slice(i, i + 7));
  }
  return weeks;
}

export function MapScreen({
  api,
  apiBaseUrl,
  authToken,
  isActive = true,
  userPlan,
  onOpenPlans,
  species,
  onChangeSpecies,
  date,
  onChangeDate,
  scenario,
  live,
  onChangeScenario,
  activeZoneId,
  onChangeZoneId,
  customZones,
  permits = [],
  onOpenPermits,
  onGetPermit,
  studioTheme: studioThemeProp,
  onChangeStudioTheme,
  signedIn,
  connected,
  onAccountUpdated,
  onFindingsUpdated,
  findingsVersion = 0,
  focusRequest,
  openCreatorTrigger,
  onAskCotoInRecolector,
}: Props) {
  const mapRef = useRef<Map3DCanvasHandle>(null);
  const [internalStudioTheme, setInternalStudioTheme] = useState<StudioThemeMode>("light");
  const activeStudioTheme: StudioThemeMode = studioThemeProp ?? internalStudioTheme;
  const toggleStudioTheme = useCallback(() => {
    const next: StudioThemeMode = activeStudioTheme === "light" ? "dark" : "light";
    Haptics.selectionAsync().catch(() => {});
    setInternalStudioTheme(next);
    onChangeStudioTheme?.(next);
  }, [activeStudioTheme, onChangeStudioTheme]);

  const p = useMemo(() => getStudioPalette(activeStudioTheme), [activeStudioTheme]);
  const styles = useMemo(() => createStyles(p), [p]);

  // Simple vs Avanzado inspector mode & collapsible technical sections
  const [studioMode, setStudioMode] = useState<"simple" | "advanced">("simple");
  const [openTechSections, setOpenTechSections] = useState<{
    terrain: boolean;
    microclimate: boolean;
    factors: boolean;
  }>({
    terrain: false,
    microclimate: false,
    factors: false,
  });

  const handleSelectStudioMode = useCallback((nextMode: "simple" | "advanced") => {
    Haptics.selectionAsync().catch(() => {});
    animateFluid();
    setStudioMode(nextMode);
    setOpenTechSections({
      terrain: nextMode === "advanced",
      microclimate: nextMode === "advanced",
      factors: nextMode === "advanced",
    });
  }, []);

  const toggleTechSection = useCallback((section: "terrain" | "microclimate" | "factors") => {
    Haptics.selectionAsync().catch(() => {});
    animateFluid();
    setOpenTechSections((prev) => ({ ...prev, [section]: !prev[section] }));
  }, []);

  const planTier = useMemo(() => getPlanTier(userPlan), [userPlan]);
  const isFreePlan = planTier.tier === "free";
  const [filterScrollAtTop, setFilterScrollAtTop] = useState<boolean>(true);

  // Sync localDate with prop so date controls always work even if parent omits onChangeDate
  const [localDate, setLocalDate] = useState<string>(date);
  useEffect(() => {
    setLocalDate(date);
  }, [date]);

  const effectiveDate = localDate;
  const autoSwitchedToClimatologyRef = useRef<boolean>(false);

  // Studio map display state
  const [is3D, setIs3D] = useState<boolean>(true);
  const [mapBearing, setMapBearing] = useState<number>(-18);
  const [viewModeMenuOpen, setViewModeMenuOpen] = useState<boolean>(false);
  const [layer, setLayer] = useState<OverlayLayerId>("suitability");
  const [basemap, setBasemap] = useState<BasemapId>("satellite_pro");
  const [hourSolar, setHourSolar] = useState<number>(13);
  const [showCotos, setShowCotos] = useState<boolean>(false);

  // Modals & bottom projection sheet
  const [zoneMenuOpen, setZoneMenuOpen] = useState<boolean>(false);
  const [filterOpen, setFilterOpen] = useState<boolean>(false);
  const [datePickerOpen, setDatePickerOpen] = useState<boolean>(false);
  const [speciesPickerOpen, setSpeciesPickerOpen] = useState<boolean>(false);
  const [miniCalYear, setMiniCalYear] = useState<number>(() => Number(date.slice(0, 4)) || new Date().getFullYear());
  const [miniCalMonth, setMiniCalMonth] = useState<number>(() => Math.max(0, (Number(date.slice(5, 7)) || 1) - 1));
  const [forecastSheetOpen, setForecastSheetOpen] = useState<boolean>(false);
  const [forecastExpanded, setForecastExpanded] = useState<boolean>(false);
  const [sliderWidth, setSliderWidth] = useState<number>(280);
  const [scrubbing, setScrubbing] = useState<boolean>(false);
  const sliderWidthRef = useRef<number>(280);
  sliderWidthRef.current = sliderWidth;
  const forecastExpandedRef = useRef<boolean>(false);
  forecastExpandedRef.current = forecastExpanded;
  const inspectorDragY = useRef(new Animated.Value(0)).current;
  const forecastDragY = useRef(new Animated.Value(0)).current;

  // 10-day forecast & improving sectors
  const [forecastLoading, setForecastLoading] = useState<boolean>(false);
  const [forecastData, setForecastData] = useState<ForecastResponse | null>(null);
  const [improvingSectors, setImprovingSectors] = useState<ImprovingSector[]>([]);
  const [improvingMode, setImprovingMode] = useState<string>("improving");
  const forecastSeqRef = useRef<number>(0);
  const improvingSeqRef = useRef<number>(0);

  // Favorite zone finger-draw state
  const [creatorOpen, setCreatorOpen] = useState<boolean>(false);
  const [drawStep, setDrawStep] = useState<"idle" | "drawing" | "confirm" | "naming">("idle");
  const [drawnPoints, setDrawnPoints] = useState<Array<{ x: number; y: number }>>([]);
  const drawnPointsRef = useRef<Array<{ x: number; y: number }>>([]);
  const [pickMode, setPickMode] = useState<boolean>(false);
  const [creatorCenter, setCreatorCenter] = useState<{ lon: number; lat: number } | null>(null);
  const [creatorShape, setCreatorShape] = useState<"circle" | "polygon">("circle");
  const [creatorPolygon, setCreatorPolygon] = useState<Array<[number, number]>>([]);
  const [creatorName, setCreatorName] = useState<string>("");
  const [creatorRadius, setCreatorRadius] = useState<number>(1.5);
  const [creatorSetFav, setCreatorSetFav] = useState<boolean>(true);
  const [savingZone, setSavingZone] = useState<boolean>(false);

  // Inspector state
  const [inspecting, setInspecting] = useState<boolean>(false);
  const [inspectData, setInspectData] = useState<InspectResponse | null>(null);
  const [inspectError, setInspectError] = useState<string | null>(null);
  const [inspectorExpanded, setInspectorExpanded] = useState<boolean>(false);
  const [selectedCoords, setSelectedCoords] = useState<{ lon: number; lat: number } | null>(null);
  const [savingPin, setSavingPin] = useState<boolean>(false);
  const [locatingGps, setLocatingGps] = useState<boolean>(false);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [offlinePackAvailable, setOfflinePackAvailable] = useState<boolean>(false);
  const inspectSeqRef = useRef<number>(0);
  const inspectAbortRef = useRef<AbortController | null>(null);
  const offlineToastShownRef = useRef<string | null>(null);

  useEffect(() => {
    return () => {
      inspectAbortRef.current?.abort();
      inspectAbortRef.current = null;
    };
  }, []);

  const COMPACT_SHEET_PAD = 276;
  const EXPANDED_SHEET_MAX_H = Math.min(470, Math.round(Dimensions.get("window").height * 0.56));
  const EXPANDED_SHEET_PAD = EXPANDED_SHEET_MAX_H + 56;
  const selectedCoordsRef = useRef<{ lon: number; lat: number } | null>(null);
  selectedCoordsRef.current = selectedCoords;

  const closeInspector = useCallback(() => {
    animateFluid();
    inspectSeqRef.current += 1;
    inspectAbortRef.current?.abort();
    inspectAbortRef.current = null;
    inspectorDragY.setValue(0);
    setInspecting(false);
    setInspectError(null);
    setInspectData(null);
    setSelectedCoords(null);
    setInspectorExpanded(false);
    mapRef.current?.setSelectedMarker(null, null);
    mapRef.current?.setMapPadding(0);
  }, [inspectorDragY]);

  const inspectorExpandedRef = useRef<boolean>(false);
  inspectorExpandedRef.current = inspectorExpanded;
  const canExpandInspector = Boolean(inspectData && inspectData.in_bounds);
  const canExpandInspectorRef = useRef<boolean>(false);
  canExpandInspectorRef.current = canExpandInspector;

  // Keep map yellow setal markers synchronized whenever findings are added, edited or deleted
  useEffect(() => {
    if (findingsVersion > 0) {
      mapRef.current?.refreshFindings();
    }
  }, [findingsVersion]);

  const toggleInspectorExpanded = useCallback(
    (next?: boolean) => {
      const target = typeof next === "boolean" ? next : !inspectorExpandedRef.current;
      if (target && !canExpandInspectorRef.current) {
        return;
      }
      animateFluid();
      Animated.spring(inspectorDragY, {
        toValue: 0,
        damping: 24,
        stiffness: 260,
        useNativeDriver: true,
      }).start();
      setInspectorExpanded(target);
      Haptics.selectionAsync().catch(() => {});
      const pad = target ? EXPANDED_SHEET_PAD : COMPACT_SHEET_PAD;
      const coords = selectedCoordsRef.current;
      if (coords) {
        mapRef.current?.focusPointWithPadding(coords.lon, coords.lat, pad);
      } else {
        mapRef.current?.setMapPadding(pad);
      }
    },
    [EXPANDED_SHEET_PAD, inspectorDragY]
  );

  const sheetPanResponder = useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_evt, gesture) =>
          Math.abs(gesture.dy) > 8 && Math.abs(gesture.dy) > Math.abs(gesture.dx),
        onPanResponderMove: (_evt, gesture) => {
          const minDy = canExpandInspectorRef.current ? -70 : 0;
          const clamped = Math.max(minDy, Math.min(180, gesture.dy));
          inspectorDragY.setValue(clamped * 0.6);
        },
        onPanResponderRelease: (_evt, gesture) => {
          Animated.spring(inspectorDragY, {
            toValue: 0,
            damping: 24,
            stiffness: 260,
            useNativeDriver: true,
          }).start();
          if (gesture.dy < -24 || gesture.vy < -0.55) {
            if (canExpandInspectorRef.current) {
              toggleInspectorExpanded(true);
            }
          } else if (gesture.dy > 24 || gesture.vy > 0.55) {
            if (inspectorExpandedRef.current) {
              toggleInspectorExpanded(false);
            } else {
              Haptics.selectionAsync().catch(() => {});
              closeInspector();
            }
          }
        },
      }),
    [toggleInspectorExpanded, closeInspector, inspectorDragY]
  );

  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => setToastMsg(null), 3400);
  }, []);

  useEffect(() => {
    return () => {
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    };
  }, []);

  const tenDayWindowActive = useMemo(
    () => isLiveTenDayWindow(effectiveDate, live),
    [effectiveDate, live]
  );

  const activeCustomZone = useMemo(
    () => customZones.find((z) => z.id === activeZoneId) || null,
    [customZones, activeZoneId]
  );

  const activeZoneLabel = useMemo(() => {
    if (activeCustomZone) return activeCustomZone.name;
    const base = BASE_ZONES.find((z) => z.id === activeZoneId);
    return base ? base.shortName : "Lozoya–Morcuera";
  }, [activeCustomZone, activeZoneId]);

  const activeSpeciesObj = useMemo(
    () => SPECIES_OPTIONS.find((s) => s.id === species) || SPECIES_OPTIONS[0],
    [species]
  );

  const activeLayerObj = useMemo(
    () => OVERLAY_LAYERS.find((l) => l.id === layer) || OVERLAY_LAYERS[0],
    [layer]
  );

  const previewCircle = useMemo(() => {
    if (!creatorOpen || !creatorCenter) return null;
    return {
      lon: creatorCenter.lon,
      lat: creatorCenter.lat,
      radiusKm: creatorRadius,
      shape: creatorShape,
      polygon: creatorShape === "polygon" ? creatorPolygon : undefined,
    };
  }, [creatorOpen, creatorCenter, creatorRadius, creatorShape, creatorPolygon]);

  const hasCustomFilterActive =
    layer !== "suitability" ||
    basemap !== "satellite_pro" ||
    showCotos ||
    !live ||
    effectiveDate !== getTodayIso();

  // Apply date change enforcing exact Boletaria Studio web rule
  const applyDateChange = useCallback(
    (nextIso: string) => {
      const diff = daysFromToday(nextIso);
      setLocalDate(nextIso);
      onChangeDate?.(nextIso);

      if (diff > 10) {
        if (live) {
          onChangeScenario("climatology", false);
          autoSwitchedToClimatologyRef.current = true;
          showToast(
            "Fecha posterior a +10 días: escenario cambiado a Climatología histórica."
          );
        }
      } else if (diff >= 0 && diff <= 10) {
        if (autoSwitchedToClimatologyRef.current && !live && scenario === "climatology") {
          onChangeScenario("climatology", true);
          autoSwitchedToClimatologyRef.current = false;
          showToast("Escenario restaurado a Tiempo Real (ventana +10 días).");
        }
      }
    },
    [live, scenario, onChangeDate, onChangeScenario, showToast]
  );

  const handleSelectScenario = useCallback(
    (nextScenario: string, nextLive: boolean) => {
      autoSwitchedToClimatologyRef.current = false;
      onChangeScenario(nextScenario, nextLive);
      if (nextLive && daysFromToday(effectiveDate) > 10) {
        const today = getTodayIso();
        setLocalDate(today);
        onChangeDate?.(today);
        showToast("Tiempo Real activo: fecha ajustada a hoy.");
      }
    },
    [effectiveDate, onChangeDate, onChangeScenario, showToast]
  );

  const handleInspect = useCallback(
    async (
      lon: number,
      lat: number,
      skipAutoFly = false,
      silent = false,
      targetZoom?: number
    ) => {
      const reqId = ++inspectSeqRef.current;
      inspectAbortRef.current?.abort();
      inspectAbortRef.current = null;

      if (!silent) {
        setSelectedCoords({ lon, lat });
        setInspectError(null);
        setInspecting(true);
        if (!skipAutoFly) {
          setInspectorExpanded(false);
        }
        mapRef.current?.setSelectedMarker(lon, lat, true);
        // Shift camera downward (via MapLibre bottom padding) so the tapped pin stays visible above the sheet
        mapRef.current?.focusPointWithPadding(
          lon,
          lat,
          skipAutoFly && inspectorExpandedRef.current ? EXPANDED_SHEET_PAD : COMPACT_SHEET_PAD,
          targetZoom
        );
      }
      try {
        const d: InspectResponse = await api.inspectPoint({
          lon,
          lat,
          zone: activeZoneId,
          species,
          date: effectiveDate,
          scenario,
          live,
          hour: layer === "sun_instant" && hourSolar !== 13 ? hourSolar : undefined,
        });
        if (reqId !== inspectSeqRef.current) return;

        setInspectError(null);
        setInspectData(d);
        if (!d.in_bounds) {
          setInspectorExpanded(false);
          mapRef.current?.setSelectedMarker(lon, lat, false);
        }

        if (!d.in_bounds && !silent) {
          showToast(d.edge_without_data ? "Aquí no hay datos: es el borde de la comarca." : "Este punto está fuera de las zonas activas.");
        }

        if (d.in_bounds && d.zone_id) {
          const insideActiveFav = Boolean(
            activeCustomZone &&
              haversineKm(activeCustomZone.center_lon, activeCustomZone.center_lat, lon, lat) <=
                Number(activeCustomZone.radius_km || 1.5) + 0.1
          );
          if (!insideActiveFav && d.zone_id !== activeZoneId) {
            const targetBase = BASE_ZONES.find((b) => b.id === d.zone_id);
            if (targetBase) {
              onChangeZoneId(targetBase.id);
              showToast(`Zona activa: ${targetBase.shortName}`);
              if (!skipAutoFly) {
                mapRef.current?.flyTo({
                  center: targetBase.center,
                  zoom: targetBase.zoom,
                  pitch: targetBase.pitch,
                  bearing: targetBase.bearing,
                });
              }
            }
          }
        }
      } catch (err: any) {
        if (reqId !== inspectSeqRef.current) return;
        const rawMsg = String(err?.message || "").trim();
        const isAbort = err?.name === "AbortError" || /aborted|timeout/i.test(rawMsg);
        const isNetwork = /failed to fetch|network request failed|networkerror|load failed/i.test(rawMsg);
        const friendlyMsg = isAbort
          ? "El servidor tardó demasiado en responder. Pulsa Reintentar."
          : isNetwork
          ? "No se pudo conectar con el servidor. Comprueba tu conexión o pulsa Reintentar."
          : rawMsg || "No se pudo consultar el microclima en este punto.";
        if (!silent) {
          setInspectData(null);
          setInspectError(friendlyMsg);
        }
        showToast(friendlyMsg);
      } finally {
        // Always clear loading spinner for the latest request, even if a silent re-inspect superseded a non-silent one
        if (reqId === inspectSeqRef.current) {
          setInspecting(false);
        }
      }
    },
    [
      api,
      activeZoneId,
      activeCustomZone,
      species,
      effectiveDate,
      scenario,
      live,
      layer,
      hourSolar,
      authToken,
      onChangeZoneId,
      showToast,
    ]
  );

  // Re-inspect active point SILENTLY in place when filters or 10-day scrub date change while inspector is open
  const prevFilterSigRef = useRef<string>("");
  useEffect(() => {
    const sig = `${species}|${effectiveDate}|${scenario}|${live}|${layer === "sun_instant" ? hourSolar : 13}`;
    if (prevFilterSigRef.current && prevFilterSigRef.current !== sig && selectedCoords && (inspectData || inspecting)) {
      handleInspect(selectedCoords.lon, selectedCoords.lat, true, true);
    }
    prevFilterSigRef.current = sig;
  }, [species, effectiveDate, scenario, live, layer, hourSolar, selectedCoords, inspectData, inspecting, handleInspect]);

  // Sync +10d forecast & Top 5 improving sectors ONLY inside live 10-day window AND non-Free plans
  useEffect(() => {
    if (!tenDayWindowActive || isFreePlan) {
      forecastSeqRef.current += 1;
      improvingSeqRef.current += 1;
      setImprovingSectors([]);
      setForecastData(null);
      if (!tenDayWindowActive && !isFreePlan) {
        setForecastSheetOpen(false);
      }
      return;
    }

    const impSeq = ++improvingSeqRef.current;
    // Immediately clear stale blue dots from the previous comarca while the new zone loads
    setImprovingSectors([]);
    const anchorDate = getTodayIso();
    api
      .getImprovingSectors({
        zone: activeZoneId,
        species,
        date: anchorDate,
        scenario,
        live: true,
        topN: 5,
      })
      .then((res: any) => {
        if (impSeq !== improvingSeqRef.current) return;
        setImprovingSectors((res?.sectors || []).slice(0, 5));
        setImprovingMode(res?.mode || "improving");
      })
      .catch(() => {
        if (impSeq !== improvingSeqRef.current) return;
        setImprovingSectors([]);
      });
  }, [api, tenDayWindowActive, isFreePlan, activeZoneId, species, scenario]);

  const selectedInBounds = Boolean(inspectData?.in_bounds);
  const selectedLonKey = selectedInBounds && selectedCoords ? selectedCoords.lon : null;
  const selectedLatKey = selectedInBounds && selectedCoords ? selectedCoords.lat : null;

  useEffect(() => {
    if (!tenDayWindowActive || isFreePlan) return;
    const fcSeq = ++forecastSeqRef.current;
    setForecastLoading(true);
    const anchorDate = getTodayIso();

    api
      .getForecast({
        zone: activeZoneId,
        species,
        date: anchorDate,
        scenario,
        live: true,
        lon: selectedLonKey,
        lat: selectedLatKey,
        days: 10,
      })
      .then((res) => {
        if (fcSeq !== forecastSeqRef.current) return;
        setForecastData(res);
      })
      .catch(() => {
        if (fcSeq !== forecastSeqRef.current) return;
        setForecastData(null);
      })
      .finally(() => {
        if (fcSeq === forecastSeqRef.current) setForecastLoading(false);
      });
  }, [api, tenDayWindowActive, isFreePlan, activeZoneId, species, scenario, selectedLonKey, selectedLatKey]);

  const handleInspectRef = useRef(handleInspect);
  handleInspectRef.current = handleInspect;

  // Handle external navigation requests (from Mis zonas / Setales / Calendario / Recolector+ / Shared link)
  // Always flies directly to the pin (even if outside active zones) with fresh handleInspect ref.
  useEffect(() => {
    if (!focusRequest) return;
    if (focusRequest.zoneId) {
      onChangeZoneId(focusRequest.zoneId);
    }
    const targetZoom = focusRequest.zoom || 13.6;
    const timer = setTimeout(() => {
      mapRef.current?.refreshFindings();
      if (focusRequest.inspect) {
        mapRef.current?.setSelectedMarker(focusRequest.lon, focusRequest.lat, true);
        handleInspectRef.current(focusRequest.lon, focusRequest.lat, true, false, targetZoom);
      } else {
        mapRef.current?.flyTo({
          center: [focusRequest.lon, focusRequest.lat],
          zoom: targetZoom,
        });
      }
    }, 80);
    return () => clearTimeout(timer);
  }, [focusRequest]);

  // External trigger from Mis zonas "+ Nueva zona en mapa"
  useEffect(() => {
    if (openCreatorTrigger > 0) {
      openCreator();
    }
  }, [openCreatorTrigger]);

  const flyToZone = (zoneId: string) => {
    setZoneMenuOpen(false);
    onChangeZoneId(zoneId);
    const cz = customZones.find((z) => z.id === zoneId);
    if (cz) {
      mapRef.current?.flyTo({
        center: [cz.center_lon, cz.center_lat],
        zoom: zoomForRadius(cz.radius_km),
        pitch: 56,
        bearing: -14,
      });
      return;
    }
    const base = BASE_ZONES.find((z) => z.id === zoneId);
    if (base) {
      mapRef.current?.flyTo({
        center: base.center,
        zoom: base.zoom,
        pitch: base.pitch,
        bearing: base.bearing,
      });
      if (inspectData) {
        const inspectPt =
          (base as { inspectCenter?: [number, number] }).inspectCenter ?? base.center;
        handleInspect(inspectPt[0], inspectPt[1], true);
      }
    }
  };

  const openCreator = () => {
    setZoneMenuOpen(false);
    setFilterOpen(false);
    setForecastSheetOpen(false);
    setForecastExpanded(false);
    setViewModeMenuOpen(false);
    closeInspector();
    setCreatorOpen(true);
    setDrawStep("drawing");
    setDrawnPoints([]);
    drawnPointsRef.current = [];
    setPickMode(false);
    setCreatorCenter(null);
    setCreatorShape("circle");
    setCreatorPolygon([]);
    setCreatorName("");
    setCreatorRadius(1.5);
    setCreatorSetFav(true);
  };

  const closeCreator = useCallback(() => {
    Keyboard.dismiss();
    setCreatorOpen(false);
    setDrawStep("idle");
    setDrawnPoints([]);
    drawnPointsRef.current = [];
    setPickMode(false);
    setCreatorCenter(null);
    setCreatorPolygon([]);
    setCreatorShape("circle");
  }, []);

  // When switching away from Studio to another tab, dismiss keyboard & transient overlays
  // so only the map pin remains cleanly when the user returns.
  const prevActiveRef = useRef<boolean>(isActive);
  useEffect(() => {
    if (prevActiveRef.current && !isActive) {
      Keyboard.dismiss();
      closeCreator();
      setFilterOpen(false);
      setZoneMenuOpen(false);
      setDatePickerOpen(false);
      setSpeciesPickerOpen(false);
      setForecastSheetOpen(false);
      setForecastExpanded(false);
      setViewModeMenuOpen(false);
      inspectSeqRef.current += 1;
      inspectAbortRef.current?.abort();
      inspectAbortRef.current = null;
      setInspectData(null);
      setInspectError(null);
      setInspecting(false);
      setInspectorExpanded(false);
      mapRef.current?.setMapPadding(0);
    }
    prevActiveRef.current = isActive;
  }, [isActive, closeCreator]);

  const handleDrawnCircleFitted = useCallback(
    (fitted: {
      lon: number;
      lat: number;
      radiusKm: number;
      suggestedShape: "circle" | "polygon";
      polygon: Array<[number, number]>;
    }) => {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setCreatorCenter({ lon: fitted.lon, lat: fitted.lat });
      setCreatorRadius(fitted.radiusKm);
      setCreatorPolygon(fitted.polygon || []);
      setCreatorShape(
        fitted.suggestedShape === "polygon" && (fitted.polygon?.length || 0) >= 4
          ? "polygon"
          : "circle"
      );
      setDrawnPoints([]);
      drawnPointsRef.current = [];
      setDrawStep("confirm");
    },
    []
  );

  const drawPanResponder = useMemo(
    () =>
      PanResponder.create({
        onStartShouldSetPanResponder: () => true,
        onMoveShouldSetPanResponder: () => true,
        onPanResponderGrant: (evt) => {
          const { locationX, locationY } = evt.nativeEvent;
          const pt = { x: locationX, y: locationY };
          drawnPointsRef.current = [pt];
          setDrawnPoints([pt]);
        },
        onPanResponderMove: (evt) => {
          const { locationX, locationY } = evt.nativeEvent;
          const prev = drawnPointsRef.current[drawnPointsRef.current.length - 1];
          if (!prev || Math.hypot(locationX - prev.x, locationY - prev.y) >= 4) {
            const next = [...drawnPointsRef.current, { x: locationX, y: locationY }];
            drawnPointsRef.current = next;
            setDrawnPoints(next);
          }
        },
        onPanResponderRelease: () => {
          const pts = drawnPointsRef.current;
          if (pts.length < 5) {
            setDrawnPoints([]);
            drawnPointsRef.current = [];
            showToast("Traza un círculo con el dedo sobre la zona que quieres guardar.");
            return;
          }
          let minX = Infinity,
            maxX = -Infinity,
            minY = Infinity,
            maxY = -Infinity;
          for (let i = 0; i < pts.length; i++) {
            if (pts[i].x < minX) minX = pts[i].x;
            if (pts[i].x > maxX) maxX = pts[i].x;
            if (pts[i].y < minY) minY = pts[i].y;
            if (pts[i].y > maxY) maxY = pts[i].y;
          }
          if (Math.max(maxX - minX, maxY - minY) < 26) {
            setDrawnPoints([]);
            drawnPointsRef.current = [];
            showToast("Traza un círculo un poco más grande con el dedo.");
            return;
          }
          // Sample up to 48 points along the stroke and project on MapLibre
          const maxSamples = 48;
          const step = Math.max(1, Math.floor(pts.length / maxSamples));
          const sampled: Array<{ x: number; y: number }> = [];
          for (let i = 0; i < pts.length; i += step) {
            sampled.push(pts[i]);
          }
          if (sampled[sampled.length - 1] !== pts[pts.length - 1]) {
            sampled.push(pts[pts.length - 1]);
          }
          mapRef.current?.projectDrawnPoints(sampled);
        },
      }),
    [showToast]
  );

  const handlePickCenter = (lon: number, lat: number) => {
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {});
    setCreatorCenter({ lon, lat });
    setPickMode(false);
  };

  const handleSaveCustomZone = async () => {
    if (!creatorCenter) {
      setPickMode(true);
      showToast("Marca primero el punto central en el mapa.");
      return;
    }
    const trimmed = creatorName.trim();
    if (!trimmed) {
      showToast("Escribe un nombre para tu zona favorita.");
      return;
    }
    setSavingZone(true);
    try {
      if (!signedIn) {
        await api.demoLogin();
      }
      const res = await api.createCustomZone({
        name: trimmed,
        center_lon: creatorCenter.lon,
        center_lat: creatorCenter.lat,
        radius_km: creatorRadius,
        set_favorite: creatorSetFav,
        shape: creatorShape,
        polygon: creatorShape === "polygon" && creatorPolygon.length >= 4 ? creatorPolygon : undefined,
      });
      await onAccountUpdated();
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      playZoneCreatedSound();
      closeCreator();
      showToast(`"${res.custom_zone.name}" guardada en Mis zonas favoritas.`);
    } catch (err: any) {
      Alert.alert("No se pudo guardar", err?.message || "Revisa la conexión con el servidor.");
    } finally {
      setSavingZone(false);
    }
  };

  const handleSavePrivateSetal = async () => {
    if (!inspectData || !inspectData.in_bounds) return;
    setSavingPin(true);
    try {
      await api.addFinding({
        lon: inspectData.lon,
        lat: inspectData.lat,
        species,
        date: effectiveDate,
        found: true,
      });
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      playSetalSavedSound();
      mapRef.current?.refreshFindings();
      mapRef.current?.reloadOverlay();
      await Promise.all([onFindingsUpdated(), onAccountUpdated()]);
      showToast("Setal guardado en tu mapa personal.");
    } catch (err: any) {
      Alert.alert("Error", err?.message || "No se pudo guardar el setal.");
    } finally {
      setSavingPin(false);
    }
  };

  const handleUseGps = async () => {
    setLocatingGps(true);
    try {
      const { status } = await Location.requestForegroundPermissionsAsync();
      if (status !== "granted") {
        Alert.alert(
          "Permiso GPS requerido",
          "Activa la ubicación para Boletaria en los ajustes del teléfono."
        );
        return;
      }
      const pos = await Location.getCurrentPositionAsync({
        accuracy: Location.Accuracy.Balanced,
      });
      const { longitude, latitude } = pos.coords;
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium).catch(() => {});
      mapRef.current?.setGpsPosition(longitude, latitude);
      mapRef.current?.flyTo({ center: [longitude, latitude], zoom: 13.6, pitch: is3D ? 56 : 0 });
      handleInspect(longitude, latitude, true);
    } catch {
      showToast("No se pudo obtener tu ubicación GPS.");
    } finally {
      setLocatingGps(false);
    }
  };

  const handleAskCoto = () => {
    if (!inspectData?.legal) return;
    const muni = (inspectData.legal.municipality || "").trim();
    const zoneLbl = (inspectData.zone_name || activeZoneLabel).trim();
    const target = muni ? `el coto regulado de ${muni}` : `el coto regulado de ${zoneLbl}`;
    const prompt = `Necesito información sobre ${target}: cómo conseguir el permiso, tarifas, cupos vigentes y normativa aplicable.`;
    if (onAskCotoInRecolector) {
      onAskCotoInRecolector(prompt, {
        lon: inspectData.lon,
        lat: inspectData.lat,
        zoneId: inspectData.zone_id || activeZoneId,
        label: muni || zoneLbl,
      });
    } else {
      showToast("Abre la pestaña Recolector+ para consultar permisos de este coto.");
    }
  };

  const handleSharePoint = async () => {
    const lon = inspectData?.lon ?? selectedCoords?.lon;
    const lat = inspectData?.lat ?? selectedCoords?.lat;
    if (lon === undefined || lat === undefined) return;
    Haptics.selectionAsync().catch(() => {});

    const qs = new URLSearchParams({
      lat: lat.toFixed(5),
      lon: lon.toFixed(5),
      species,
      date: effectiveDate,
    });
    const shareZoneId = inspectData?.zone_id || activeZoneId;
    if (shareZoneId) qs.set("zone", shareZoneId);

    const universalLink = `https://boletaria.es/studio?${qs.toString()}`;
    const spLabel = formatSpeciesDisplayName(species);
    const placeTitle = inspectData?.zone_name
      ? `Punto en ${inspectData.zone_name}`
      : "Ubicación en Boletaria Studio";
    const legalProhibited = Boolean(inspectData?.legal && inspectData.legal.zone_id === 0);
    const summaryLine = legalProhibited
      ? `${spLabel} · Zona prohibida (${lat.toFixed(4)}° N, ${lon.toFixed(4)}° E)`
      : inspectData?.in_bounds && inspectData.scores?.final_suitability_pct != null
      ? `${spLabel} · ${inspectData.scores.final_suitability_pct}% (${effectiveDate})`
      : `${spLabel} · ${lat.toFixed(4)}° N, ${lon.toFixed(4)}° E`;

    const message = `${placeTitle}\n${summaryLine}\nAbrir en Boletaria:\n${universalLink}`;
    try {
      await Share.share({
        title: "Compartir punto en Boletaria",
        message,
      });
    } catch {
      showToast("No se pudo abrir el menú para compartir.");
    }
  };

  const handleTapImprovingSector = (sec: ImprovingSector) => {
    setForecastSheetOpen(false);
    if (sec.zone_id && !activeCustomZone && sec.zone_id !== activeZoneId) {
      onChangeZoneId(sec.zone_id);
    }
    mapRef.current?.flyTo({
      center: [sec.lon, sec.lat],
      zoom: 13.2,
      pitch: is3D ? 58 : 0,
    });
    handleInspect(sec.lon, sec.lat, true);
  };

  const isProhibited = Boolean(inspectData?.legal && inspectData.legal.zone_id === 0);
  // Un lunes o martes en La Rioja: el sitio es bueno otros días, así que no se trata como una reserva
  const isClosedDay = Boolean(inspectData?.legal?.closed_day);
  const closedToday = closedDay(activeCustomZone?.base_zone_id || activeZoneId, effectiveDate);
  const isRegulatedCoto = Boolean(inspectData?.legal && inspectData.legal.zone_id === 1);
  const cotoUnconfirmed = Boolean(
    Array.isArray(inspectData?.legal?.permit_tokens) && inspectData!.legal!.permit_tokens!.length === 0
  );
  const isAutumnOnly = Boolean(inspectData?.legal?.autumn_only);
  const isConnected = connected !== false;

  // Detect cached offline pack for the active comarca when operating without connection
  useEffect(() => {
    let active = true;
    const candidateZoneId = activeCustomZone?.base_zone_id || activeZoneId;
    if (isConnected) {
      setOfflinePackAvailable(false);
      offlineToastShownRef.current = null;
      return () => {
        active = false;
      };
    }
    hasOfflinePack(candidateZoneId)
      .then((exists) => {
        if (!active) return;
        setOfflinePackAvailable(exists);
        if (exists && offlineToastShownRef.current !== candidateZoneId) {
          offlineToastShownRef.current = candidateZoneId;
          showToast(`Sin conexión: usando paquete offline de ${activeZoneLabel}.`);
        }
      })
      .catch(() => {
        if (active) setOfflinePackAvailable(false);
      });
    return () => {
      active = false;
    };
  }, [isConnected, activeZoneId, activeCustomZone?.base_zone_id, activeZoneLabel, showToast]);

  // Safely read fields that may come from backend keys or mobile type aliases
  const terrainAny = (inspectData?.terrain || {}) as Record<string, any>;
  const ecologyAny = (inspectData?.ecology || {}) as Record<string, any>;
  const microAny = (inspectData?.microclimate || {}) as Record<string, any>;
  const scoresAny = (inspectData?.scores || {}) as Record<string, any>;

  const rain25d = microAny.api_mm ?? microAny.precip_25d_mm ?? inspectData?.precip_25d_mm ?? inspectData?.rain_25d_mm;
  const canopyPct = ecologyAny.fcc_pct ?? ecologyAny.canopy_pct;
  const solarDailyKwh = terrainAny.solar_daily_kwh ?? microAny.solar_daily_kwh_m2;
  const airTempMinC =
    microAny.air_temp_min_c ??
    inspectData?.air_temp_min_c ??
    (typeof microAny.night_frost_risk === "object" && microAny.night_frost_risk
      ? microAny.night_frost_risk.temp_min_c
      : null);
  const nightFrostInfo = useMemo<NightFrostRiskInfo | null>(() => {
    const raw = microAny.night_frost_risk ?? inspectData?.night_frost_risk;
    if (!raw) return null;
    if (typeof raw === "object") {
      const obj = raw as NightFrostRiskInfo;
      if (obj.level === "alto" || obj.level === "moderado") {
        return obj;
      }
      return null;
    }
    if (typeof raw === "string" && (raw === "alto" || raw === "moderado")) {
      return {
        level: raw,
        label:
          inspectData?.night_frost_label ||
          (raw === "alto" ? "Riesgo alto de helada nocturna" : "Riesgo moderado de helada"),
        temp_min_c: Number(airTempMinC ?? 0),
      };
    }
    return null;
  }, [microAny.night_frost_risk, inspectData?.night_frost_risk, inspectData?.night_frost_label, airTempMinC]);

  const instantSunPct =
    terrainAny.instant_sun_illum !== undefined
      ? Math.round(Number(terrainAny.instant_sun_illum) * 100)
      : microAny.sun_instant_lit !== undefined
      ? microAny.sun_instant_lit
        ? 100
        : 0
      : 0;
  const boostPct = Number(
    scoresAny.findings_boost_pct ?? inspectData?.personal_boost?.delta_pct ?? 0
  );

  const limName = cleanFactorLabel(inspectData?.scores?.limiting_factor);
  const limDesc = getGuildFactorExplanation(
    limName || inspectData?.scores?.limiting_factor || "",
    activeSpeciesObj.guild
  );

  const breakdownEntries = useMemo(() => {
    const raw = inspectData?.scores?.breakdown_pct ?? inspectData?.breakdown_pct;
    if (!raw) return [];
    const tierBarWidth: Record<number, number> = { 5: 100, 4: 80, 3: 58, 2: 34, 1: 14 };
    return Object.entries(raw).map(([k, val]) => {
      const label = cleanFactorLabel(k);
      if (val && typeof val === "object" && typeof (val as FactorBreakdownTier).level === "number") {
        const tierObj = val as FactorBreakdownTier;
        const lvl = Math.max(1, Math.min(5, Math.round(tierObj.level)));
        const widthPct = tierBarWidth[lvl] ?? 14;
        const tone: "ok" | "warn" | "danger" = lvl >= 4 ? "ok" : lvl >= 2 ? "warn" : "danger";
        return {
          key: k,
          label,
          widthPct,
          valueLabel: String(tierObj.tier || `${widthPct}%`),
          tone,
        };
      }
      const num = Math.max(0, Math.min(100, Number(val) || 0));
      const tone: "ok" | "warn" | "danger" = num >= 70 ? "ok" : num >= 35 ? "warn" : "danger";
      return {
        key: k,
        label,
        widthPct: num,
        valueLabel: `${Math.round(num)}%`,
        tone,
      };
    });
  }, [inspectData]);

  const matchedPermit = useMemo(() => {
    if (!signedIn || !inspectData?.legal) return null;
    return findMatchingActivePermit(
      inspectData.legal,
      effectiveDate,
      inspectData.zone_id || activeZoneId,
      permits
    );
  }, [signedIn, inspectData?.legal, inspectData?.zone_id, effectiveDate, activeZoneId, permits]);

  const simpleRecommendation = useMemo(() => {
    if (!inspectData || !inspectData.in_bounds) return null;
    const pctVal = Number(inspectData.scores?.final_suitability_pct ?? 0);
    const simpleLimReason = getGuildSimpleLimitingReason(
      limName || inspectData.scores?.limiting_factor || "",
      activeSpeciesObj.guild
    );
    const isGrassland = activeSpeciesObj.guild === "grassland_eryngium";

    if (isClosedDay) {
      return {
        tone: "ban" as const,
        badge: "ESE DÍA, NO",
        headline: "Ese día no se puede ir",
        advice: inspectData.legal?.permit_note || "",
      };
    }
    if (isProhibited) {
      return {
        tone: "ban" as const,
        badge: "PROHIBIDO",
        headline: "Recolección prohibida en este punto",
        advice:
          "Este enclave pertenece a una zona protegida. Elige otro sector legal en el mapa.",
      };
    }
    if (inspectData.fire) {
      return {
        tone: "ban" as const,
        badge: "ZONA QUEMADA",
        headline: inspectData.fire.label,
        advice: inspectData.fire.note,
      };
    }
    if (pctVal >= 70) {
      return {
        tone: "ok" as const,
        badge: "ÓPTIMO",
        headline: "Muy buenas condiciones para salir",
        advice: isGrassland
          ? "El pastizal abierto y la humedad reciente acompañan la brotación. Comprueba si es finca privada o coto antes de entrar."
          : "El bosque y la humedad reciente acompañan la brotación. Comprueba el permiso de coto antes de acercarte.",
      };
    }
    if (pctVal >= 35) {
      return {
        tone: "mid" as const,
        badge: "MODERADO",
        headline: "Condiciones moderadas",
        advice: `Puede haber ejemplares aislados en zonas más favorables. Lo que más frena ahora es que ${simpleLimReason}.`,
      };
    }
    return {
      tone: "low" as const,
      badge: "BAJO",
      headline: "Probabilidad baja en esta fecha",
      advice: `Poco probable encontrar brotación aquí ahora mismo porque ${simpleLimReason}. Prueba otra fecha o los mejores sectores.`,
    };
  }, [inspectData, isProhibited, isClosedDay, limName, activeSpeciesObj.guild]);

  // Thematic layer hero calculation
  const thematicHero = useMemo(() => {
    if (!inspectData || !inspectData.in_bounds || layer === "suitability") return null;

    let kicker = LAYER_LEGENDS[layer]?.title || "Capa temática";
    let value = "--";
    let badge = "";
    let badgeTone: "ok" | "warn" | "danger" | "cold" = "ok";
    let detail = "";

    if (layer === "static_habitat") {
      kicker = "Hábitat Estático del punto";
      if (isProhibited) {
        value = "••%";
        badge = "Prohibido";
        badgeTone = "danger";
      } else {
        const h = Number(inspectData.scores?.static_habitat_pct ?? 0);
        value = `${h}%`;
        badge = h >= 70 ? "Hábitat óptimo" : h >= 35 ? "Hábitat medio" : "Hábitat bajo";
        badgeTone = h >= 70 ? "ok" : h >= 35 ? "warn" : "danger";
        detail = `Bosque: ${inspectData.ecology?.host_label || "—"} · Cota ${Math.round(
          inspectData.terrain?.elevation_m || 0
        )} m · pH ${inspectData.ecology?.soil_ph ?? "—"}`;
      }
    } else if (layer === "soil_moisture") {
      const sm = Number(inspectData.microclimate?.soil_moisture_m3m3 ?? 0);
      value = `${sm.toFixed(3)} m³/m³`;
      if (sm < 0.16) {
        badge = "Suelo muy seco";
        badgeTone = "danger";
      } else if (sm < 0.23) {
        badge = "Seco / moderado";
        badgeTone = "warn";
      } else if (sm > 0.36) {
        badge = "Muy húmedo / saturado";
        badgeTone = "cold";
      } else {
        badge = "Humedad óptima";
        badgeTone = "ok";
      }
      detail = `Lluvia 25d: ${rain25d ?? "—"} mm · TWI: ${inspectData.terrain?.twi ?? "—"}`;
    } else if (layer === "twi") {
      const twi = Number(inspectData.terrain?.twi ?? 0);
      value = `TWI ${twi.toFixed(2)}`;
      if (twi < 6.0) {
        badge = "Cresta / drenaje rápido";
        badgeTone = "warn";
      } else if (twi < 7.8) {
        badge = "Ladera intermedia";
        badgeTone = "warn";
      } else if (twi >= 9.8) {
        badge = "Acumulación alta";
        badgeTone = "cold";
      } else {
        badge = "Vaguada húmeda";
        badgeTone = "ok";
      }
      detail = `Pendiente: ${inspectData.terrain?.slope_deg ?? "—"}° · Cota: ${Math.round(
        inspectData.terrain?.elevation_m || 0
      )} m · Orient.: ${inspectData.terrain?.aspect_deg ?? "—"}°`;
    } else if (layer === "soil_temp") {
      const tc = Number(inspectData.microclimate?.soil_temp_c ?? 0);
      value = `${tc.toFixed(1)} °C`;
      if (tc < 5.0) {
        badge = "Frío / riesgo helada";
        badgeTone = "cold";
      } else if (tc < 8.0) {
        badge = "Fresco";
        badgeTone = "cold";
      } else if (tc > 21.0) {
        badge = "Calor excesivo";
        badgeTone = "danger";
      } else if (tc > 17.5) {
        badge = "Templado-cálido";
        badgeTone = "warn";
      } else {
        badge = "Rango térmico óptimo";
        badgeTone = "ok";
      }
      detail = `Cota: ${Math.round(inspectData.terrain?.elevation_m || 0)} m${
        microAny.effective_wind_kmh !== undefined
          ? ` · Viento sotobosque: ${microAny.effective_wind_kmh} km/h`
          : ""
      }`;
    } else if (layer === "solar") {
      const sol = Number(solarDailyKwh ?? 0);
      value = `${sol.toFixed(2)} kWh/m²`;
      if (sol < 2.8) {
        badge = "Umbría protegida";
        badgeTone = "cold";
      } else if (sol > 5.0) {
        badge = "Solana alta";
        badgeTone = "warn";
      } else {
        badge = "Semisombra fresca";
        badgeTone = "ok";
      }
      detail = `Orientación: ${inspectData.terrain?.aspect_deg ?? "—"}° · Pendiente: ${
        inspectData.terrain?.slope_deg ?? "—"
      }°${canopyPct !== undefined ? ` · Dosel: ${canopyPct}%` : ""}`;
    } else if (layer === "sun_instant") {
      value = `${instantSunPct}% luz`;
      const inSun = instantSunPct > 45;
      badge = `${inSun ? "Sol directo" : "Sombra orográfica"} (${formatSolarHour(hourSolar)})`;
      badgeTone = inSun ? "warn" : "cold";
      detail = `Orientación: ${inspectData.terrain?.aspect_deg ?? "—"}°${
        terrainAny.sun_elev_deg !== undefined
          ? ` · Elevación solar: ${terrainAny.sun_elev_deg}°`
          : ""
      }`;
    } else if (layer === "legal") {
      const zid = inspectData.legal?.zone_id ?? 2;
      value = zid === 0 ? "Prohibido" : zid === 1 ? "Coto regulado" : "Sin coto conocido";
      badge = inspectData.legal?.municipality || inspectData.zone_name || "Madrid";
      badgeTone = zid === 0 ? "danger" : zid === 1 ? "warn" : "ok";
      detail =
        zid === 0
          ? "Recolección prohibida por normativa de espacio protegido."
          : zid === 1
          ? "Requiere pase o licencia municipal en vigor."
          : "Sujeto a normativa general de montes de la Comunidad de Madrid.";
    }

    return { kicker, value, badge, badgeTone, detail };
  }, [inspectData, layer, isProhibited, rain25d, microAny, solarDailyKwh, canopyPct, instantSunPct, hourSolar, terrainAny]);

  // Forecast chart metrics
  const forecastSummary = useMemo(() => {
    const days = forecastData?.days || [];
    if (!days.length) return null;
    const hasPoint = days[0].point_suitability_pct !== undefined;
    const valOf = (d: ForecastResponse["days"][number]) =>
      hasPoint
        ? Number(d.point_suitability_pct ?? 0)
        : Number(d.max_suitability_pct ?? d.mean_suitability_pct ?? 0);

    const first = valOf(days[0]);
    const last = valOf(days[days.length - 1]);
    const delta = last - first;
    const trendLabel =
      delta >= 2
        ? `En ascenso (+${delta.toFixed(1)} pts)`
        : delta <= -2
        ? `En descenso (${delta.toFixed(1)} pts)`
        : `Estable (${delta >= 0 ? "+" : ""}${delta.toFixed(1)} pts)`;

    const openDays = days.some((d) => !d.closed) ? days.filter((d) => !d.closed) : days;
    const peakDay = openDays.reduce((best, cur) => (valOf(cur) > valOf(best) ? cur : best), openDays[0]);
    const activeIdx = Math.max(
      0,
      days.findIndex((d) => d.date === effectiveDate)
    );
    return {
      days,
      hasPoint,
      valOf,
      trendLabel,
      peakDay,
      peakVal: valOf(peakDay),
      activeIdx,
    };
  }, [forecastData, effectiveDate]);

  // 10-day timeline scrub slider helpers (works even before forecastData resolves)
  const scrubDays = useMemo(() => {
    if (forecastSummary && forecastSummary.days.length > 0) {
      return forecastSummary.days.map((d, idx) => ({
        idx,
        offset: d.day_offset,
        date: d.date,
        pct: Math.round(forecastSummary.valOf(d)),
      }));
    }
    const today = getTodayIso();
    return Array.from({ length: 10 }, (_, idx) => ({
      idx,
      offset: idx,
      date: addDaysIso(today, idx),
      pct: null as number | null,
    }));
  }, [forecastSummary]);

  const activeScrubIdx = useMemo(() => {
    const found = scrubDays.findIndex((d) => d.date === effectiveDate);
    if (found >= 0) return found;
    const diff = daysFromToday(effectiveDate);
    return Math.max(0, Math.min(scrubDays.length - 1, diff));
  }, [scrubDays, effectiveDate]);

  const scrubDaysRef = useRef(scrubDays);
  scrubDaysRef.current = scrubDays;
  const lastScrubIdxRef = useRef<number>(activeScrubIdx);
  lastScrubIdxRef.current = activeScrubIdx;
  const applyDateChangeRef = useRef(applyDateChange);
  applyDateChangeRef.current = applyDateChange;

  const updateScrubFromX = useCallback((xPos: number) => {
    const w = Math.max(40, sliderWidthRef.current);
    const days = scrubDaysRef.current;
    if (!days.length) return;
    const ratio = Math.max(0, Math.min(1, xPos / w));
    const idx = Math.round(ratio * (days.length - 1));
    if (idx !== lastScrubIdxRef.current) {
      lastScrubIdxRef.current = idx;
      Haptics.selectionAsync().catch(() => {});
      applyDateChangeRef.current(days[idx].date);
    }
  }, []);

  const scrubPanResponder = useMemo(
    () =>
      PanResponder.create({
        onStartShouldSetPanResponder: () => true,
        onMoveShouldSetPanResponder: () => true,
        onPanResponderTerminationRequest: () => false,
        onPanResponderGrant: (evt) => {
          setScrubbing(true);
          updateScrubFromX(evt.nativeEvent.locationX);
        },
        onPanResponderMove: (evt) => {
          updateScrubFromX(evt.nativeEvent.locationX);
        },
        onPanResponderRelease: () => {
          setScrubbing(false);
        },
        onPanResponderTerminate: () => {
          setScrubbing(false);
        },
      }),
    [updateScrubFromX]
  );

  const forecastPanResponder = useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_evt, g) =>
          Math.abs(g.dy) > 8 && Math.abs(g.dy) > Math.abs(g.dx),
        onPanResponderMove: (_evt, g) => {
          const clamped = Math.max(-70, Math.min(180, g.dy));
          forecastDragY.setValue(clamped * 0.6);
        },
        onPanResponderRelease: (_evt, g) => {
          Animated.spring(forecastDragY, {
            toValue: 0,
            damping: 24,
            stiffness: 260,
            useNativeDriver: true,
          }).start();
          if (g.dy < -24 || g.vy < -0.55) {
            Haptics.selectionAsync().catch(() => {});
            animateFluid();
            setForecastExpanded(true);
          } else if (g.dy > 24 || g.vy > 0.55) {
            Haptics.selectionAsync().catch(() => {});
            animateFluid();
            if (forecastExpandedRef.current) {
              setForecastExpanded(false);
            } else {
              setForecastSheetOpen(false);
            }
          }
        },
      }),
    [forecastDragY]
  );

  const inspectorMaxHeight = inspectorExpanded ? EXPANDED_SHEET_MAX_H : 258;
  const diffToday = daysFromToday(effectiveDate);
  const dateSubtitle =
    diffToday === 0
      ? "idoneidad hoy"
      : diffToday > 0 && diffToday <= 10 && live
      ? `previsto (+${diffToday}d · ${formatShortEsDate(effectiveDate)})`
      : `idoneidad (${formatShortEsDate(effectiveDate)})`;

  const saveSetalButton = !isProhibited || isClosedDay ? (
    <TouchableOpacity
      style={[styles.saveSetalBtn, savingPin && { opacity: 0.6 }]}
      onPress={handleSavePrivateSetal}
      disabled={savingPin}
      activeOpacity={0.82}
    >
      {savingPin ? (
        <ActivityIndicator size="small" color={p.accentBright} />
      ) : (
        <>
          <Ionicons name="bookmark-outline" size={15} color={p.accentBright} />
          <Text style={styles.saveSetalText}>Guardar setal en mi mapa personal</Text>
        </>
      )}
    </TouchableOpacity>
  ) : null;

  const cotoDisplayName = inspectData?.legal?.municipality
    ? `Coto de ${inspectData.legal.municipality}`
    : inspectData?.legal?.label || "Coto micológico";

  const buyPermitUrl = inspectData?.legal?.permit_button ? inspectData.legal.permit_url || "" : "";
  const sellsOnline = !!inspectData?.legal?.permit_button?.startsWith("Sacar");

  const regulatedCotoCard = isRegulatedCoto ? (
    matchedPermit ? (
      <View style={styles.cotoCardVerified}>
        <View style={styles.cotoVerifiedPillRow}>
          <View style={styles.cotoVerifiedBadge}>
            <Ionicons name="checkmark-circle" size={13} color={p.onAccent} />
            <Text style={styles.cotoVerifiedBadgeText}>PERMISO ACTIVO VERIFICADO</Text>
          </View>
        </View>
        <Text style={styles.cotoVerifiedTitle} numberOfLines={2}>
          Regulado — {cotoDisplayName}
        </Text>
        <Text style={styles.cotoVerifiedMeta}>
          {matchedPermit.coto_name} · Cód. {matchedPermit.code}
          {matchedPermit.valid_to ? ` · Hasta ${formatShortEsDate(matchedPermit.valid_to)}` : ""}
          {matchedPermit.daily_quota_kg ? ` · Cupo ${matchedPermit.daily_quota_kg} kg/día` : ""}
        </Text>
        {isAutumnOnly ? (
          <Text style={[styles.cotoCardDesc, { fontWeight: "700", marginTop: 2 }]}>
            Aquí solo se permite recolectar en otoño.
          </Text>
        ) : null}
        <View style={styles.cotoActionRow}>
          <TouchableOpacity
            style={[styles.cotoAskBtn, { flex: 1 }]}
            onPress={handleAskCoto}
            activeOpacity={0.82}
          >
            <Ionicons name="chatbubble-ellipses-outline" size={14} color={p.onAccent} />
            <Text style={styles.cotoAskBtnText}>Dudas en Recolector+</Text>
          </TouchableOpacity>
          {onOpenPermits ? (
            <TouchableOpacity
              style={styles.cotoSecondaryBtn}
              onPress={onOpenPermits}
              activeOpacity={0.82}
            >
              <Ionicons name="document-text-outline" size={14} color={p.accentBright} />
              <Text style={styles.cotoSecondaryBtnText}>Ver permiso</Text>
            </TouchableOpacity>
          ) : null}
        </View>
      </View>
    ) : (
      <View style={styles.cotoCard}>
        <View style={styles.cotoCardHead}>
          <Ionicons name="shield-checkmark-outline" size={15} color={p.amber} />
          <Text style={styles.cotoCardTitle} numberOfLines={2}>
            {cotoUnconfirmed
              ? inspectData?.legal?.label || "Monte público · Consulta permiso"
              : `Coto regulado — ${cotoDisplayName}`}
          </Text>
        </View>
        <Text style={styles.cotoCardDesc}>
          {cotoUnconfirmed && inspectData?.legal?.permit_note
            ? inspectData.legal.permit_note
            : sellsOnline
            ? "Aquí hace falta permiso. Lo eliges y lo pagas en su web oficial. Precio y kilos, en Recolector+."
            : "Aquí hace falta permiso. No nos consta que se venda por internet. Dónde se saca y cuánto cuesta, en Recolector+."}
        </Text>
        {isAutumnOnly ? (
          <Text style={[styles.cotoCardDesc, { fontWeight: "700", marginTop: 2 }]}>
            Aquí solo se permite recolectar en otoño.
          </Text>
        ) : null}
        {buyPermitUrl ? (
          <TouchableOpacity
            style={styles.cotoBuyBtn}
            onPress={() => {
              const plan = inspectData?.legal?.permit_plan;
              if (plan && onGetPermit) onGetPermit(plan);
              else Linking.openURL(buyPermitUrl).catch(() => {});
            }}
            activeOpacity={0.82}
            accessibilityRole="link"
          >
            <Text style={styles.cotoBuyBtnText}>{inspectData?.legal?.permit_button}</Text>
            <Ionicons name="open-outline" size={16} color={p.onAccent} />
          </TouchableOpacity>
        ) : null}
        <View style={styles.cotoActionRow}>
          <TouchableOpacity
            style={[buyPermitUrl ? styles.cotoSecondaryBtn : styles.cotoAskBtn, { flex: 1 }]}
            onPress={handleAskCoto}
            activeOpacity={0.82}
          >
            <Ionicons name="chatbubble-ellipses-outline" size={14} color={buyPermitUrl ? p.accentBright : p.onAccent} />
            <Text style={buyPermitUrl ? styles.cotoSecondaryBtnText : styles.cotoAskBtnText}>
              {buyPermitUrl ? "Precio y dudas" : "Consultar coto en Recolector+"}
            </Text>
          </TouchableOpacity>
          {onOpenPermits ? (
            <TouchableOpacity
              style={styles.cotoSecondaryBtn}
              onPress={onOpenPermits}
              activeOpacity={0.82}
            >
              <Ionicons name="document-attach-outline" size={14} color={p.text} />
              <Text style={[styles.cotoSecondaryBtnText, { color: p.text }]}>Permisos</Text>
            </TouchableOpacity>
          ) : null}
        </View>
      </View>
    )
  ) : null;

  const frostAlertCard = nightFrostInfo ? (
    <View
      style={[
        styles.frostAlertCard,
        nightFrostInfo.level === "alto" ? styles.frostAlertHigh : styles.frostAlertMod,
      ]}
    >
      <View style={styles.frostAlertHead}>
        <Ionicons
          name="snow-outline"
          size={15}
          color={nightFrostInfo.level === "alto" ? p.frostHighText : p.frostModText}
        />
        <Text
          style={[
            styles.frostAlertTitle,
            { color: nightFrostInfo.level === "alto" ? p.frostHighText : p.frostModText },
          ]}
        >
          {nightFrostInfo.label} (~{nightFrostInfo.temp_min_c} °C)
        </Text>
      </View>
      <Text style={styles.frostAlertDesc}>
        {nightFrostInfo.valley_inversion
          ? "Fondo de vaguada abrigada: posible inversión térmica nocturna por acumulación de aire frío."
          : nightFrostInfo.level === "alto"
          ? "Las heladas nocturnas frenan el crecimiento de primordios y pueden dañar ejemplares emergentes."
          : "Mínima nocturna cercana a 0 °C; conviene vigilar vaguadas y umbrías altas."}
      </Text>
    </View>
  ) : null;

  const renderScrubBar = (compact = false) => {
    const curDay = scrubDays[activeScrubIdx] || scrubDays[0];
    const ratio = scrubDays.length > 1 ? activeScrubIdx / (scrubDays.length - 1) : 0;
    const thumbLeft = Math.max(0, Math.min(sliderWidth - 22, ratio * (sliderWidth - 22)));
    return (
      <View style={[styles.scrubWrap, compact && { marginTop: 4, marginBottom: 4 }]}>
        <View style={styles.scrubHeaderRow}>
          <Text style={styles.scrubDayLabel}>
            {curDay.offset === 0 ? "Hoy" : `+${curDay.offset} días`} ·{" "}
            {formatShortEsDate(curDay.date)}
          </Text>
          {curDay.pct !== null && !forecastData?.point_prohibited ? (
            <View style={styles.scrubPctPill}>
              <Text style={styles.scrubPctText}>{curDay.pct}%</Text>
            </View>
          ) : null}
        </View>

        <View
          style={styles.scrubTrackTouch}
          onLayout={(e) => setSliderWidth(Math.max(120, e.nativeEvent.layout.width))}
          {...scrubPanResponder.panHandlers}
        >
          <View style={styles.scrubTrackBg}>
            <View style={[styles.scrubTrackFill, { width: `${Math.round(ratio * 100)}%` }]} />
          </View>
          <View style={styles.scrubTicksRow} pointerEvents="none">
            {scrubDays.map((d) => (
              <View
                key={d.date}
                style={[
                  styles.scrubTickDot,
                  d.idx <= activeScrubIdx && styles.scrubTickDotActive,
                ]}
              />
            ))}
          </View>
          <View style={[styles.scrubThumb, { left: thumbLeft }]} pointerEvents="none" />
        </View>

        <View style={styles.scrubAxisRow}>
          <Text style={styles.fcAxisLabel}>Hoy</Text>
          <Text style={styles.fcAxisLabel}>+5d</Text>
          <Text style={styles.fcAxisLabel}>+10d</Text>
        </View>
      </View>
    );
  };

  const pointForecastCard =
    (!isProhibited || isClosedDay) && (tenDayWindowActive || isFreePlan) ? (
      <View style={styles.fcCard}>
        <View style={styles.rowBetween}>
          <Text style={styles.fcSectionTitle}>
            {forecastSummary?.hasPoint
              ? "Proyección +10 días en este punto"
              : "Proyección +10 días (mejor sector recolectable)"}
          </Text>
          {!isFreePlan && forecastSummary && !forecastData?.point_prohibited ? (
            <Text style={styles.fcTrendText}>{forecastSummary.trendLabel}</Text>
          ) : (
            <View style={[styles.darkPlanPill, isFreePlan && styles.darkPlanPillFree]}>
              <Text
                style={[styles.darkPlanPillText, isFreePlan && styles.darkPlanPillTextFree]}
              >
                {planTier.shortLabel}
              </Text>
            </View>
          )}
        </View>

        {isFreePlan ? (
          <TouchableOpacity
            style={[styles.proUnlockBanner, { marginBottom: 0 }]}
            onPress={() => {
              Haptics.selectionAsync().catch(() => {});
              onOpenPlans?.();
            }}
            activeOpacity={0.85}
          >
            <Ionicons name="lock-closed-outline" size={16} color={p.amber} />
            <View style={{ flex: 1 }}>
              <Text style={styles.proUnlockTitle}>
                Desbloquea la proyección +10 días con Pro
              </Text>
              <Text style={styles.proUnlockSub}>
                Explora día a día la gráfica de evolución y lluvia en este punto exacto.
              </Text>
            </View>
            <Ionicons name="chevron-forward" size={16} color={p.amber} />
          </TouchableOpacity>
        ) : forecastLoading ? (
          <View style={styles.fcEmptyBox}>
            <ActivityIndicator color={p.accentBright} />
            <Text style={styles.fcEmptyText}>Calculando proyección +10 días...</Text>
          </View>
        ) : forecastSummary ? (
          <>
            {renderScrubBar(true)}

            <View style={styles.fcPeakRow}>
              <Text style={styles.fcPeakText}>
                Mejor día: +{forecastSummary.peakDay.day_offset}d (
                {formatShortEsDate(forecastSummary.peakDay.date)}) ·{" "}
                {Math.round(forecastSummary.peakVal)}%
              </Text>
              <TouchableOpacity
                style={styles.fcJumpDayBtn}
                onPress={() => applyDateChange(forecastSummary.peakDay.date)}
              >
                <Text style={styles.fcJumpDayText}>Ir a ese día</Text>
              </TouchableOpacity>
            </View>

            {(() => {
              const days = forecastSummary.days;
              const W = 310;
              const H = 104;
              const padL = 24;
              const padR = 10;
              const padT = 10;
              const padB = 18;
              const innerW = W - padL - padR;
              const innerH = H - padT - padB;
              const maxRain = Math.max(15, ...days.map((d) => Number(d.precip_mm || 0)));

              const pts = days.map((d, idx) => {
                const x = padL + (idx / Math.max(days.length - 1, 1)) * innerW;
                const v = forecastSummary.valOf(d);
                const y = padT + innerH * (1 - Math.max(0, Math.min(100, v)) / 100);
                return { x, y, d, v };
              });

              const polyPoints = pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
              const zonePoly = forecastSummary.hasPoint
                ? days
                    .map((d, idx) => {
                      const x = padL + (idx / Math.max(days.length - 1, 1)) * innerW;
                      const refPct = Number(d.max_suitability_pct ?? d.mean_suitability_pct ?? 0);
                      const y =
                        padT +
                        innerH * (1 - Math.max(0, Math.min(100, refPct)) / 100);
                      return `${x.toFixed(1)},${y.toFixed(1)}`;
                    })
                    .join(" ")
                : null;
              const activePt = pts[forecastSummary.activeIdx] || pts[0];

              return (
                <View style={styles.fcChartWrap}>
                  <Svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`}>
                    {[0, 50, 100].map((val) => {
                      const y = padT + innerH * (1 - val / 100);
                      return (
                        <Line
                          key={val}
                          x1={padL}
                          y1={y}
                          x2={W - padR}
                          y2={y}
                          stroke={p.border}
                          strokeWidth={1}
                        />
                      );
                    })}

                    {pts.map((pt, idx) => {
                      const rain = Number(pt.d.precip_mm || 0);
                      const bh = (rain / maxRain) * (innerH * 0.65);
                      return (
                        <Rect
                          key={`pt-rain-${idx}`}
                          x={pt.x - 5}
                          y={padT + innerH - bh}
                          width={10}
                          height={bh}
                          rx={0}
                          fill={p.isLight ? "rgba(29, 78, 216, 0.28)" : "rgba(56, 189, 248, 0.42)"}
                        />
                      );
                    })}

                    {activePt ? (
                      <Line
                        x1={activePt.x}
                        y1={padT}
                        x2={activePt.x}
                        y2={padT + innerH}
                        stroke={p.terracotta}
                        strokeWidth={1.2}
                        strokeDasharray="3,2"
                      />
                    ) : null}

                    {zonePoly ? (
                      <Polyline
                        fill="none"
                        stroke={p.muted}
                        strokeWidth={1.3}
                        strokeDasharray="3,2"
                        points={zonePoly}
                      />
                    ) : null}

                    <Polyline
                      fill="none"
                      stroke={p.accent}
                      strokeWidth={2.2}
                      points={polyPoints}
                    />

                    {pts.map((pt, idx) => {
                      const isAct = idx === forecastSummary.activeIdx;
                      return (
                        <Circle
                          key={`pt-dot-${idx}`}
                          cx={pt.x}
                          cy={pt.y}
                          r={isAct ? 4.8 : 3.0}
                          fill={isAct ? p.terracotta : p.accent}
                          stroke={isAct ? p.panel : "none"}
                          strokeWidth={isAct ? 1.4 : 0}
                        />
                      );
                    })}
                  </Svg>
                  <View style={styles.fcAxisRow}>
                    <Text style={styles.fcAxisLabel}>Hoy</Text>
                    <Text style={styles.fcAxisLabel}>+5d</Text>
                    <Text style={styles.fcAxisLabel}>+10d</Text>
                  </View>
                  <View style={styles.fcLegendRow}>
                    <View style={styles.fcLegItem}>
                      <View style={[styles.fcLegLine, { backgroundColor: p.accent }]} />
                      <Text style={styles.fcLegText}>
                        {forecastSummary.hasPoint
                          ? "Idoneidad punto (%)"
                          : "Mejor sector recolectable (%)"}
                      </Text>
                    </View>
                    <View style={styles.fcLegItem}>
                      <View
                        style={[
                          styles.fcLegBar,
                          {
                            backgroundColor: p.isLight
                              ? "rgba(29, 78, 216, 0.42)"
                              : "rgba(56, 189, 248, 0.55)",
                          },
                        ]}
                      />
                      <Text style={styles.fcLegText}>Lluvia (mm)</Text>
                    </View>
                  </View>
                </View>
              );
            })()}
          </>
        ) : null}
      </View>
    ) : null;

  const currentLegend = LAYER_LEGENDS[layer];
  const inspectorOpen = Boolean(inspecting || inspectData || inspectError);

  return (
    <View style={styles.root}>
      <Map3DCanvas
        ref={mapRef}
        apiBaseUrl={apiBaseUrl}
        authToken={authToken}
        studioTheme={activeStudioTheme}
        species={species}
        date={effectiveDate}
        scenario={scenario}
        live={live}
        layer={layer}
        basemap={basemap}
        hourSolar={hourSolar}
        showCotos={showCotos}
        improvingSectors={tenDayWindowActive && !isFreePlan ? improvingSectors : []}
        is3D={is3D}
        activeCustomZone={activeCustomZone}
        previewCircle={previewCircle}
        pickMode={pickMode}
        onMapTap={(lon, lat) => {
          setViewModeMenuOpen(false);
          setForecastSheetOpen(false);
          setForecastExpanded(false);
          handleInspect(lon, lat);
        }}
        onPickCenter={handlePickCenter}
        onDrawnCircleFitted={handleDrawnCircleFitted}
        onBearingChange={setMapBearing}
        onPitchModeChange={setIs3D}
      />

      {/* Finger-drawing transparent touch canvas (only active while sketching a new zone) */}
      {creatorOpen && drawStep === "drawing" ? (
        <View style={styles.drawOverlay} {...drawPanResponder.panHandlers}>
          {drawnPoints.length > 1 ? (
            <Svg style={StyleSheet.absoluteFill} pointerEvents="none">
              {drawnPoints.length > 2 ? (
                <Polygon
                  points={drawnPoints.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ")}
                  fill="rgba(236, 72, 153, 0.20)"
                  stroke="none"
                />
              ) : null}
              <Polyline
                points={drawnPoints.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ")}
                fill="none"
                stroke="#F472B6"
                strokeWidth={4}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </Svg>
          ) : null}
        </View>
      ) : null}

      {/* Sleek Architectural Top Bar: Comarca + Especie + Fecha/Escenario + +Zona */}
      <View style={styles.topBar}>
        <TouchableOpacity
          style={[styles.topBarBtn, activeCustomZone ? styles.topBarBtnFavActive : styles.topBarBtnZone]}
          onPress={() => setZoneMenuOpen(true)}
          activeOpacity={0.82}
        >
          <View style={styles.zonePillInner}>
            <Ionicons
              name={activeCustomZone ? "heart" : "compass-outline"}
              size={14}
              color={activeCustomZone ? p.pinkBright : p.accentBright}
            />
            <Text
              style={[
                styles.topBarZoneText,
                { color: activeCustomZone ? p.pinkBright : p.text },
              ]}
              numberOfLines={1}
            >
              {activeZoneLabel}
            </Text>
          </View>
          <Ionicons
            name="chevron-down"
            size={13}
            color={activeCustomZone ? p.pinkBright : p.muted}
          />
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.topBarBtn, styles.topBarChip, species !== "edulis" && styles.topBarChipActive]}
          onPress={() => {
            Haptics.selectionAsync().catch(() => {});
            setSpeciesPickerOpen(true);
          }}
          activeOpacity={0.82}
          accessibilityLabel="Elegir especie de Boletus"
        >
          <BoletusTabIcon size={14} color={p.accentBright} filled />
          <Text style={styles.topBarMonoText}>{SPECIES_SHORT_CODE[species]}</Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.topBarBtn, styles.topBarChip, diffToday !== 0 && styles.topBarChipAmber]}
          onPress={() => {
            Haptics.selectionAsync().catch(() => {});
            const y = Number(effectiveDate.slice(0, 4)) || new Date().getFullYear();
            const m = Math.max(0, (Number(effectiveDate.slice(5, 7)) || 1) - 1);
            setMiniCalYear(y);
            setMiniCalMonth(m);
            setDatePickerOpen(true);
          }}
          activeOpacity={0.82}
          accessibilityLabel="Elegir fecha"
        >
          <View
            style={[
              styles.liveDot,
              { backgroundColor: live ? p.accent : p.amber },
            ]}
          />
          <Text
            style={[
              styles.topBarMonoText,
              diffToday !== 0 && { color: p.amber },
            ]}
          >
            {Number(effectiveDate.slice(8, 10)) || 1}{" "}
            {MONTHS_ES_SHORT[Math.max(0, (Number(effectiveDate.slice(5, 7)) || 1) - 1)]}
          </Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.topBarBtn, styles.topBarBtnPink]}
          onPress={() => (creatorOpen ? closeCreator() : openCreator())}
          activeOpacity={0.82}
          accessibilityLabel="Dibujar nueva zona"
        >
          <Ionicons name="add" size={15} color={p.pinkBright} />
        </TouchableOpacity>
      </View>

      {/* Compact thematic layer chip and offline pack badge */}
      {!creatorOpen && (layer !== "suitability" || (!isConnected && offlinePackAvailable)) ? (
        <View style={styles.subBar} pointerEvents="box-none">
          <View style={styles.subBarLeft}>
            {layer !== "suitability" ? (
              <TouchableOpacity
                style={styles.contextChip}
                onPress={() => setFilterOpen(true)}
                activeOpacity={0.82}
              >
                <Text style={styles.contextChipText} numberOfLines={1}>
                  {activeLayerObj.label}
                  {layer === "sun_instant" ? ` · ${formatSolarHour(hourSolar)}` : ""}
                </Text>
              </TouchableOpacity>
            ) : null}
            {!isConnected && offlinePackAvailable ? (
              <View style={styles.offlinePackPill}>
                <Ionicons name="cloud-offline-outline" size={12} color={p.accentBright} />
                <Text style={styles.offlinePackPillText} numberOfLines={1}>
                  Paquete offline activo
                </Text>
              </View>
            ) : null}
          </View>
        </View>
      ) : null}

      {/* Toast (sits well below drawBanner when drawing so they never overlap even on narrow screens) */}
      {toastMsg ? (
        <View
          style={[
            styles.toast,
            creatorOpen && drawStep === "drawing" && { top: 166 },
          ]}
        >
          <Text style={styles.toastText}>{toastMsg}</Text>
        </View>
      ) : null}

      {/* Día de la semana prohibido: se queda hasta cambiar de día o de comarca */}
      {closedToday && !creatorOpen && !inspectData ? (
        <View style={styles.closedDayBanner} accessibilityRole="alert">
          <Text style={styles.closedDayText}>{closedToday.text}</Text>
          <TouchableOpacity
            style={styles.closedDayBtn}
            onPress={() => applyDateChange(closedToday.nextOpen)}
            activeOpacity={0.85}
          >
            <Text style={styles.closedDayBtnText}>{`Ver el ${closedToday.nextOpenText}`}</Text>
          </TouchableOpacity>
        </View>
      ) : null}

      {/* Architectural Compass (top-left, rotates live with map bearing; tap to align North) */}
      {!creatorOpen ? (
        <TouchableOpacity
          style={[
            styles.compassBtn,
            (layer !== "suitability" || (!isConnected && offlinePackAvailable)) && { top: 98 },
          ]}
          onPress={() => {
            Haptics.selectionAsync().catch(() => {});
            mapRef.current?.resetNorth();
          }}
          activeOpacity={0.82}
          accessibilityLabel="Orientar mapa al Norte"
        >
          <View style={{ transform: [{ rotate: `${-mapBearing}deg` }] }}>
            <Svg width={24} height={24} viewBox="0 0 26 26">
              {/* North red pointer */}
              <Polygon points="13,2 16.2,13 13,11.2 9.8,13" fill={p.danger} />
              {/* South pointer */}
              <Polygon
                points="13,24 16.2,13 13,14.8 9.8,13"
                fill={p.isLight ? "rgba(25, 25, 24, 0.42)" : "rgba(244, 241, 232, 0.72)"}
              />
              <Circle cx={13} cy={13} r={2} fill={p.text} />
            </Svg>
          </View>
          <Text style={styles.compassNorthTag}>N</Text>
        </TouchableOpacity>
      ) : null}

      {/* Finger-Draw Favorite Zone Flow: Step 1 (Draw) -> Step 2 (Confirm) -> Step 3 (Name) */}
      {creatorOpen && drawStep === "drawing" ? (
        <View style={styles.drawBanner}>
          <View style={{ flex: 1 }}>
            <Text style={styles.drawBannerTitle}>Dibuja tu zona con el dedo</Text>
            <Text style={styles.drawBannerSub}>
              Traza un círculo o cualquier forma libre sobre el mapa; cerraremos el contorno
              automáticamente.
            </Text>
          </View>
          <TouchableOpacity style={styles.drawCancelBtn} onPress={closeCreator} activeOpacity={0.8}>
            <Text style={styles.drawCancelText}>Cancelar</Text>
          </TouchableOpacity>
        </View>
      ) : null}

      {creatorOpen && drawStep === "confirm" ? (
        <View style={styles.drawBottomSheet}>
          <View style={styles.rowBetween}>
            <View style={{ flex: 1 }}>
              <Text style={styles.creatorTitle}>
                {creatorShape === "polygon" ? "Forma libre estimada" : "Zona circular estimada"}
              </Text>
              <Text style={styles.drawBannerSub}>
                {creatorShape === "polygon"
                  ? "Contorno adaptado a tu trazo · Puedes cambiar a círculo si prefieres"
                  : `Radio aprox. ${formatZoneRadius(creatorRadius)} · Comprueba el perímetro rosa`}
              </Text>
            </View>
            {creatorShape === "circle" ? (
              <View style={styles.stepperRow}>
                <TouchableOpacity
                  style={styles.stepBtn}
                  onPress={() =>
                    setCreatorRadius((r) => {
                      const step = r <= 0.5 ? 0.05 : r <= 1.0 ? 0.1 : 0.25;
                      return Math.max(0.05, Number((r - step).toFixed(2)));
                    })
                  }
                >
                  <Ionicons name="remove" size={16} color={p.text} />
                </TouchableOpacity>
                <TouchableOpacity
                  style={styles.stepBtn}
                  onPress={() =>
                    setCreatorRadius((r) => {
                      const step = r < 0.5 ? 0.05 : r < 1.0 ? 0.1 : 0.25;
                      return Math.min(8.0, Number((r + step).toFixed(2)));
                    })
                  }
                >
                  <Ionicons name="add" size={16} color={p.text} />
                </TouchableOpacity>
              </View>
            ) : null}
          </View>

          {creatorPolygon.length >= 4 ? (
            <View style={styles.shapeSwitchRow}>
              <TouchableOpacity
                style={[
                  styles.shapeModeChip,
                  creatorShape === "polygon" && styles.shapeModeChipActive,
                ]}
                onPress={() => {
                  Haptics.selectionAsync().catch(() => {});
                  setCreatorShape("polygon");
                }}
              >
                <Text
                  style={[
                    styles.shapeModeText,
                    creatorShape === "polygon" && styles.shapeModeTextActive,
                  ]}
                >
                  Forma dibujada
                </Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={[
                  styles.shapeModeChip,
                  creatorShape === "circle" && styles.shapeModeChipActive,
                ]}
                onPress={() => {
                  Haptics.selectionAsync().catch(() => {});
                  setCreatorShape("circle");
                }}
              >
                <Text
                  style={[
                    styles.shapeModeText,
                    creatorShape === "circle" && styles.shapeModeTextActive,
                  ]}
                >
                  Círculo ({formatZoneRadius(creatorRadius)})
                </Text>
              </TouchableOpacity>
            </View>
          ) : null}

          <View style={styles.drawActionRow}>
            <TouchableOpacity
              style={styles.drawSecondaryBtn}
              onPress={() => {
                setCreatorCenter(null);
                setDrawnPoints([]);
                drawnPointsRef.current = [];
                setDrawStep("drawing");
              }}
              activeOpacity={0.82}
            >
              <Ionicons name="refresh-outline" size={15} color={p.text} />
              <Text style={styles.drawSecondaryText}>Redibujar</Text>
            </TouchableOpacity>

            <TouchableOpacity
              style={[styles.savePinkBtn, { flex: 1.3 }]}
              onPress={() => setDrawStep("naming")}
              activeOpacity={0.85}
            >
              <Text style={styles.savePinkBtnText}>Confirmar zona</Text>
            </TouchableOpacity>
          </View>
        </View>
      ) : null}

      {/* Step 3: Name favorite zone inside keyboard-avoiding BottomSheetModal so keyboard never covers input */}
      <BottomSheetModal
        visible={creatorOpen && drawStep === "naming"}
        onClose={closeCreator}
        avoidKeyboard
        sheetStyle={styles.namingSheetModal}
        backdropColor={p.backdrop}
        handleColor={p.handle}
        header={
          <View style={styles.modalHeaderRow}>
            <Text style={styles.creatorTitle}>Nombre de tu zona</Text>
            <TouchableOpacity onPress={closeCreator} hitSlop={8}>
              <Ionicons name="close" size={19} color={p.textSoft} />
            </TouchableOpacity>
          </View>
        }
      >
        <View style={{ gap: 12, paddingBottom: 10 }}>
          <TextInput
            value={creatorName}
            onChangeText={setCreatorName}
            placeholder="Ej. Pinar de Canencia"
            placeholderTextColor={p.muted}
            style={styles.input}
            maxLength={60}
            autoFocus
            returnKeyType="done"
            onSubmitEditing={handleSaveCustomZone}
          />

          <View style={styles.rowBetween}>
            <Text style={styles.smallLabel}>Usar como favorita en calendario</Text>
            <Switch
              value={creatorSetFav}
              onValueChange={setCreatorSetFav}
              trackColor={{ false: p.borderStrong, true: p.pink }}
              thumbColor="#ffffff"
            />
          </View>

          <View style={styles.drawActionRow}>
            <TouchableOpacity
              style={styles.drawSecondaryBtn}
              onPress={() => {
                Keyboard.dismiss();
                setDrawStep("confirm");
              }}
              disabled={savingZone}
            >
              <Text style={styles.drawSecondaryText}>Atrás</Text>
            </TouchableOpacity>
            <TouchableOpacity
              style={[styles.savePinkBtn, { flex: 1.4 }, savingZone && { opacity: 0.6 }]}
              onPress={handleSaveCustomZone}
              disabled={savingZone}
            >
              {savingZone ? (
                <ActivityIndicator size="small" color="#fff" />
              ) : (
                <Text style={styles.savePinkBtnText}>Guardar zona</Text>
              )}
            </TouchableOpacity>
          </View>
        </View>
      </BottomSheetModal>

      {/* Unified Architectural Bottom Dock (matches Web Studio dock — keeps 3D canvas wide open) */}
      {!creatorOpen && !inspectorOpen && !forecastSheetOpen ? (
        <View style={styles.studioDock}>
          <TouchableOpacity
            style={[styles.dockItem, hasCustomFilterActive && styles.dockItemActive]}
            onPress={() => {
              Haptics.selectionAsync().catch(() => {});
              setFilterOpen(true);
            }}
            activeOpacity={0.8}
          >
            <Ionicons
              name="layers-outline"
              size={15}
              color={hasCustomFilterActive ? p.accentBright : p.text}
            />
            <Text
              style={[
                styles.dockLabel,
                hasCustomFilterActive && { color: p.accentBright },
              ]}
            >
              Capas
            </Text>
          </TouchableOpacity>

          <View style={styles.dockDivider} />

          <TouchableOpacity
            style={[styles.dockItem, is3D && styles.dockItemActive]}
            onPress={() => {
              Haptics.selectionAsync().catch(() => {});
              animateFluid();
              const next = !is3D;
              setIs3D(next);
              mapRef.current?.set3D(next);
            }}
            activeOpacity={0.8}
          >
            <Ionicons
              name={is3D ? "cube-outline" : "grid-outline"}
              size={15}
              color={is3D ? p.accentBright : p.text}
            />
            <Text style={[styles.dockLabel, is3D && { color: p.accentBright }]}>
              {is3D ? "3D" : "2D"}
            </Text>
          </TouchableOpacity>

          <View style={styles.dockDivider} />

          <TouchableOpacity
            style={[styles.dockItem, showCotos && styles.dockItemAmberActive]}
            onPress={() => {
              Haptics.selectionAsync().catch(() => {});
              setShowCotos((v) => !v);
            }}
            activeOpacity={0.8}
          >
            <Ionicons
              name={showCotos ? "shield" : "shield-outline"}
              size={15}
              color={showCotos ? p.amber : p.text}
            />
            <Text style={[styles.dockLabel, showCotos && { color: p.amber }]}>
              Cotos
            </Text>
          </TouchableOpacity>

          <View style={styles.dockDivider} />

          <TouchableOpacity
            style={styles.dockItem}
            onPress={toggleStudioTheme}
            activeOpacity={0.8}
            accessibilityLabel="Cambiar tema claro u oscuro de Studio"
          >
            <Ionicons
              name={activeStudioTheme === "light" ? "moon-outline" : "sunny-outline"}
              size={15}
              color={p.text}
            />
            <Text style={styles.dockLabel}>
              {activeStudioTheme === "light" ? "Oscuro" : "Claro"}
            </Text>
          </TouchableOpacity>

          {tenDayWindowActive || isFreePlan ? (
            <>
              <View style={styles.dockDivider} />
              <TouchableOpacity
                style={[styles.dockItem, improvingSectors.length > 0 && styles.dockItemInfo]}
                onPress={() => {
                  Haptics.selectionAsync().catch(() => {});
                  animateFluid();
                  setForecastExpanded(false);
                  setForecastSheetOpen(true);
                }}
                activeOpacity={0.8}
              >
                <View style={{ flexDirection: "row", alignItems: "center", gap: 3 }}>
                  <Ionicons name="trending-up-outline" size={15} color={p.info} />
                  {improvingSectors.length > 0 ? <View style={styles.tenDayDot} /> : null}
                </View>
                <Text style={[styles.dockLabel, { color: p.info }]}>+10d</Text>
              </TouchableOpacity>
            </>
          ) : null}

          <View style={styles.dockDivider} />

          <TouchableOpacity
            style={styles.dockItem}
            onPress={handleUseGps}
            disabled={locatingGps}
            activeOpacity={0.8}
            accessibilityLabel="Centrar en mi ubicación GPS"
          >
            {locatingGps ? (
              <ActivityIndicator size="small" color={p.accentBright} />
            ) : (
              <Ionicons name="locate-outline" size={16} color={p.text} />
            )}
            <Text style={styles.dockLabel}>GPS</Text>
          </TouchableOpacity>
        </View>
      ) : null}

      {/* Minimal top-right quick pair (Tema + GPS) while a bottom sheet is open so controls never collide */}
      {!creatorOpen && (inspectorOpen || forecastSheetOpen) ? (
        <View
          style={[
            styles.sheetQuickStrip,
            (layer !== "suitability" || (!isConnected && offlinePackAvailable)) && { top: 98 },
          ]}
        >
          <TouchableOpacity
            style={styles.sheetQuickBtn}
            onPress={toggleStudioTheme}
            activeOpacity={0.82}
            accessibilityLabel="Cambiar tema de Studio"
          >
            <Ionicons
              name={activeStudioTheme === "light" ? "moon-outline" : "sunny-outline"}
              size={15}
              color={p.text}
            />
          </TouchableOpacity>
          <View style={styles.sheetQuickDivider} />
          <TouchableOpacity
            style={styles.sheetQuickBtn}
            onPress={handleUseGps}
            disabled={locatingGps}
            activeOpacity={0.82}
            accessibilityLabel="Mi ubicación"
          >
            {locatingGps ? (
              <ActivityIndicator size="small" color={p.accentBright} />
            ) : (
              <Ionicons name="locate-outline" size={16} color={p.text} />
            )}
          </TouchableOpacity>
        </View>
      ) : null}

      {/* Collapsible Microclimatic Inspector Bottom Sheet (Compact Peek <-> Expanded) */}
      {inspectorOpen ? (
        <Animated.View
          style={[
            styles.inspectorSheet,
            {
              maxHeight: inspectorMaxHeight,
              transform: [{ translateY: inspectorDragY }],
            },
          ]}
        >
          <View {...sheetPanResponder.panHandlers}>
            <TouchableOpacity
              style={styles.handleTouchArea}
              onPress={() => {
                if (canExpandInspector) toggleInspectorExpanded();
              }}
              activeOpacity={canExpandInspector ? 0.75 : 1}
              disabled={!canExpandInspector}
            >
              <View style={styles.sheetHandle} />
            </TouchableOpacity>

            <View style={styles.rowBetween}>
              <TouchableOpacity
                style={{ flex: 1 }}
                onPress={() => {
                  if (canExpandInspector) toggleInspectorExpanded();
                }}
                activeOpacity={canExpandInspector ? 0.8 : 1}
                disabled={!canExpandInspector}
              >
                <Text style={styles.inspectorTitle} numberOfLines={1}>
                  {inspectData?.zone_name || "Inspector Microclimático"}
                </Text>
                {inspectData ? (
                  <Text style={styles.inspectorCoords} numberOfLines={1}>
                    {activeSpeciesObj.name} ·{" "}
                    {Number(inspectData.lat ?? selectedCoords?.lat ?? 0).toFixed(4)}° N,{" "}
                    {Number(inspectData.lon ?? selectedCoords?.lon ?? 0).toFixed(4)}° E
                  </Text>
                ) : selectedCoords ? (
                  <Text style={styles.inspectorCoords} numberOfLines={1}>
                    {activeSpeciesObj.name} · {selectedCoords.lat.toFixed(4)}° N,{" "}
                    {selectedCoords.lon.toFixed(4)}° E
                  </Text>
                ) : null}
              </TouchableOpacity>

              <View style={styles.inspectorHeadActions}>
                <TouchableOpacity
                  style={styles.shareIconBtn}
                  onPress={handleSharePoint}
                  hitSlop={8}
                  accessibilityLabel="Compartir punto"
                >
                  <Ionicons name="share-outline" size={15} color={p.text} />
                </TouchableOpacity>
                {canExpandInspector ? (
                  <TouchableOpacity
                    style={styles.expandIconBtn}
                    onPress={() => toggleInspectorExpanded()}
                    hitSlop={8}
                  >
                    <Ionicons
                      name={inspectorExpanded ? "chevron-down" : "chevron-up"}
                      size={16}
                      color={p.accentBright}
                    />
                  </TouchableOpacity>
                ) : null}
                <TouchableOpacity
                  style={styles.closeIconBtn}
                  onPress={closeInspector}
                  hitSlop={8}
                >
                  <Ionicons name="close" size={16} color={p.textSoft} />
                </TouchableOpacity>
              </View>
            </View>

            {/* Web Studio Simple / Avanzado segmented mode toggle */}
            {canExpandInspector ? (
              <View style={styles.studioModeBar}>
                <Text style={styles.studioModeLabel}>MODO</Text>
                <View style={styles.studioModeSwitch}>
                  <TouchableOpacity
                    style={[
                      styles.studioModeBtn,
                      studioMode === "simple" && styles.studioModeBtnActive,
                    ]}
                    onPress={() => handleSelectStudioMode("simple")}
                    activeOpacity={0.8}
                  >
                    <Text
                      style={[
                        styles.studioModeBtnText,
                        studioMode === "simple" && styles.studioModeBtnTextActive,
                      ]}
                    >
                      Simple
                    </Text>
                  </TouchableOpacity>
                  <TouchableOpacity
                    style={[
                      styles.studioModeBtn,
                      studioMode === "advanced" && styles.studioModeBtnActive,
                    ]}
                    onPress={() => {
                      handleSelectStudioMode("advanced");
                      if (!inspectorExpanded) {
                        toggleInspectorExpanded(true);
                      }
                    }}
                    activeOpacity={0.8}
                  >
                    <Text
                      style={[
                        styles.studioModeBtnText,
                        studioMode === "advanced" && styles.studioModeBtnTextActive,
                      ]}
                    >
                      Avanzado
                    </Text>
                  </TouchableOpacity>
                </View>
              </View>
            ) : null}
          </View>

          {inspecting ? (
            <View style={styles.inspectLoadingBox}>
              <ActivityIndicator color={p.accentBright} />
              <Text style={styles.inspectLoadingText}>Analizando microclima del enclave...</Text>
            </View>
          ) : inspectError && !inspectData ? (
            <View style={styles.inspectErrorCard}>
              <View style={styles.inspectErrorHead}>
                <Ionicons name="cloud-offline-outline" size={16} color={p.danger} />
                <Text style={styles.inspectErrorTitle}>No se pudo consultar el enclave</Text>
              </View>
              <Text style={styles.outText}>{inspectError}</Text>
              {selectedCoords ? (
                <TouchableOpacity
                  style={styles.outBtn}
                  onPress={() => handleInspect(selectedCoords.lon, selectedCoords.lat, true, false)}
                >
                  <Ionicons name="refresh-outline" size={15} color={p.accentBright} />
                  <Text style={styles.outBtnText}>Reintentar</Text>
                </TouchableOpacity>
              ) : null}
            </View>
          ) : inspectData && !inspectData.in_bounds ? (
            <View style={styles.outCard}>
              <Text style={styles.outTitle}>
                {inspectData.edge_without_data ? "Aquí no hay datos" : "Ubicación fuera de zona analizada"}
              </Text>
              <Text style={styles.outText}>
                {inspectData.edge_without_data && inspectData.message
                  ? inspectData.message
                  : `Este punto está a ${inspectData.distance_km ?? "—"} km de ${inspectData.nearest_zone || "la comarca más cercana"}.`}
              </Text>
              {inspectData.nearest_zone_id ? (
                <TouchableOpacity
                  style={styles.outBtn}
                  onPress={() => {
                    flyToZone(inspectData.nearest_zone_id!);
                    const nearBase = BASE_ZONES.find((z) => z.id === inspectData.nearest_zone_id);
                    const targetPt =
                      (nearBase as { inspectCenter?: [number, number] } | undefined)?.inspectCenter ??
                      inspectData.pilot_center;
                    if (targetPt) {
                      handleInspect(targetPt[0], targetPt[1], true);
                    }
                  }}
                >
                  <Ionicons name="compass-outline" size={15} color={p.accentBright} />
                  <Text style={styles.outBtnText}>Centrar en comarca activa</Text>
                </TouchableOpacity>
              ) : null}
            </View>
          ) : inspectData && !inspectorExpanded ? (
            /* COMPACT PEEK VIEW: concise high-signal architectural summary */
            <View style={styles.compactBody}>
              {layer === "suitability" ? (
                <>
                  <View style={styles.scoreRow}>
                    {isProhibited ? (
                      <View style={styles.prohibitedPill}>
                        <Ionicons name="ban-outline" size={14} color={p.danger} />
                        <Text style={styles.prohibitedText}>
                          {isClosedDay ? "Ese día no se puede ir" : "••% · Prohibido recolectar"}
                        </Text>
                      </View>
                    ) : (
                      <View style={styles.scoreLine}>
                        <Text style={styles.scoreBigCompact}>
                          {inspectData.scores?.final_suitability_pct ?? 0}%
                        </Text>
                        <Text style={styles.scoreSub}>{dateSubtitle}</Text>
                      </View>
                    )}

                    {inspectData.legal ? (
                      <View
                        style={[
                          styles.legalChip,
                          inspectData.legal.zone_id === 0
                            ? styles.legalBan
                            : matchedPermit
                            ? styles.legalOk
                            : inspectData.legal.zone_id === 1
                            ? styles.legalWarn
                            : styles.legalOk,
                        ]}
                      >
                        <Text style={styles.legalChipText} numberOfLines={1}>
                          {isClosedDay
                            ? "Ese día no se puede ir"
                            : matchedPermit
                            ? "Permiso verificado"
                            : inspectData.legal.municipality || inspectData.legal.label}
                        </Text>
                      </View>
                    ) : null}
                  </View>

                  <GradientBar
                    id="suitabilityGradCompact"
                    stops={LAYER_LEGENDS.suitability.stops!}
                    height={6}
                    borderColor={p.borderStrong}
                  />

                  <View style={styles.compactFactsRow}>
                    <Text style={styles.compactFactText} numberOfLines={1}>
                      {inspectData.fire
                        ? `${inspectData.fire.label} · Sin potencial`
                        : `${Math.round(inspectData.terrain?.elevation_m || 0)} m · ${
                            inspectData.ecology?.host_label || "Bosque"
                          } · ${inspectData.microclimate?.soil_temp_c ?? "—"} °C${
                            nightFrostInfo ? ` · ❄ ${nightFrostInfo.temp_min_c} °C` : ""
                          }${!isProhibited && limName ? ` · Lim.: ${limName}` : ""}`}
                    </Text>
                  </View>
                </>
              ) : (
                <>
                  {thematicHero ? (
                    <View style={styles.thematicValRow}>
                      <Text style={styles.thematicValCompact}>{thematicHero.value}</Text>
                      {thematicHero.badge ? (
                        <View
                          style={[
                            styles.thematicBadge,
                            thematicHero.badgeTone === "danger"
                              ? styles.badgeDanger
                              : thematicHero.badgeTone === "warn"
                              ? styles.badgeWarn
                              : thematicHero.badgeTone === "cold"
                              ? styles.badgeCold
                              : styles.badgeOk,
                          ]}
                        >
                          <Text style={styles.thematicBadgeText}>{thematicHero.badge}</Text>
                        </View>
                      ) : null}
                    </View>
                  ) : null}
                  {currentLegend.stops ? (
                    <GradientBar
                      id={`legend-compact-${layer}`}
                      stops={currentLegend.stops}
                      height={6}
                      borderColor={p.borderStrong}
                    />
                  ) : null}
                  {thematicHero?.detail ? (
                    <Text style={styles.compactFactText} numberOfLines={1}>
                      {thematicHero.detail}
                    </Text>
                  ) : null}
                </>
              )}

              <TouchableOpacity
                style={styles.expandFooterBtn}
                onPress={() => toggleInspectorExpanded(true)}
                activeOpacity={0.8}
              >
                <Text style={styles.expandFooterText}>Desplegar detalles completos</Text>
                <Ionicons name="chevron-up" size={14} color={p.accentBright} />
              </TouchableOpacity>
            </View>
          ) : inspectData ? (
            <ScrollView
              style={styles.inspectorScroll}
              contentContainerStyle={styles.inspectorScrollContent}
              showsVerticalScrollIndicator={false}
              scrollEnabled={!scrubbing}
            >
              {layer === "suitability" ? (
                <>
                  {/* Main Suitability Score / Prohibited Pill + Legal Badge */}
                  <View style={styles.scoreRow}>
                    {isProhibited ? (
                      <View style={styles.prohibitedPill}>
                        <Ionicons name="ban-outline" size={14} color={p.danger} />
                        <Text style={styles.prohibitedText}>
                          {isClosedDay ? "Ese día no se puede ir" : "••% · Prohibido recolectar"}
                        </Text>
                      </View>
                    ) : (
                      <View style={styles.scoreLine}>
                        <Text style={styles.scoreBig}>
                          {inspectData.scores?.final_suitability_pct ?? 0}%
                        </Text>
                        <Text style={styles.scoreSub}>{dateSubtitle}</Text>
                      </View>
                    )}

                    {inspectData.legal ? (
                      <View
                        style={[
                          styles.legalChip,
                          inspectData.legal.zone_id === 0
                            ? styles.legalBan
                            : matchedPermit
                            ? styles.legalOk
                            : inspectData.legal.zone_id === 1
                            ? styles.legalWarn
                            : styles.legalOk,
                        ]}
                      >
                        <Text style={styles.legalChipText} numberOfLines={1}>
                          {isClosedDay
                            ? "Ese día no se puede ir"
                            : matchedPermit
                            ? "Permiso verificado"
                            : inspectData.legal.municipality || inspectData.legal.label}
                        </Text>
                      </View>
                    ) : null}
                  </View>

                  {!isProhibited && inspectData.scores?.n_years ? (
                    <Text style={styles.typicalYearsNote}>
                      Por esas fechas hubo condiciones óptimas en{" "}
                      <Text style={{ fontWeight: "700", color: p.text }}>
                        {inspectData.scores.good_years} de los últimos {inspectData.scores.n_years} años
                      </Text>
                      .
                    </Text>
                  ) : null}

                  {!isProhibited && Math.abs(boostPct) >= 0.2 ? (
                    <View style={styles.boostPill}>
                      <Ionicons name="sparkles-outline" size={12} color={p.accentBright} />
                      <Text style={styles.boostPillText}>
                        Ajuste por tus setales privados: {boostPct > 0 ? "+" : ""}
                        {boostPct} puntos
                      </Text>
                    </View>
                  ) : null}

                  {/* Traffic-light recommendation banner (Web Studio simple-guide-card parity) */}
                  {simpleRecommendation ? (
                    <View
                      style={[
                        styles.simpleGuideCard,
                        simpleRecommendation.tone === "ban"
                          ? styles.simpleGuideBan
                          : simpleRecommendation.tone === "mid"
                          ? styles.simpleGuideMid
                          : simpleRecommendation.tone === "low"
                          ? styles.simpleGuideLow
                          : styles.simpleGuideOk,
                      ]}
                    >
                      <View style={styles.simpleGuideHead}>
                        <View
                          style={[
                            styles.simpleGuideBadge,
                            simpleRecommendation.tone === "ban"
                              ? styles.simpleGuideBadgeBan
                              : simpleRecommendation.tone === "mid"
                              ? styles.simpleGuideBadgeMid
                              : simpleRecommendation.tone === "low"
                              ? styles.simpleGuideBadgeLow
                              : styles.simpleGuideBadgeOk,
                          ]}
                        >
                          <Text style={styles.simpleGuideBadgeText}>
                            {simpleRecommendation.badge}
                          </Text>
                        </View>
                        <Text style={styles.simpleGuideTitle} numberOfLines={2}>
                          {simpleRecommendation.headline}
                        </Text>
                      </View>
                      <Text style={styles.simpleGuideAdvice}>{simpleRecommendation.advice}</Text>
                      <Text style={styles.simpleGuideMeta}>
                        {activeSpeciesObj.guild === "grassland_eryngium" ? "Pastizal" : "Bosque"}:{" "}
                        {(activeSpeciesObj.guild === "grassland_eryngium" &&
                          inspectData.ecology?.open_habitat_label) ||
                          inspectData.ecology?.host_label ||
                          "—"}{" "}
                        · Altitud: {Math.round(inspectData.terrain?.elevation_m || 0)} m
                      </Text>
                    </View>
                  ) : null}

                  {activeSpeciesObj.validationStage === "modelo_ecologico" ? (
                    <View style={styles.boostPill}>
                      <Ionicons name="flask-outline" size={12} color={p.accentBright} />
                      <Text style={styles.boostPillText}>
                        MODELO ECOLÓGICO · EN VALIDACIÓN · {activeSpeciesObj.seasonLabel.toUpperCase()}
                      </Text>
                    </View>
                  ) : null}

                  {/* Nocturnal frost-risk alert card */}
                  {frostAlertCard}

                  {/* Suitability Color Gradient Bar */}
                  <View style={styles.legendSection}>
                    <GradientBar
                      id="suitabilityGrad"
                      stops={LAYER_LEGENDS.suitability.stops!}
                      height={7}
                      borderColor={p.borderStrong}
                    />
                    <View style={styles.legendTicksRow}>
                      {LAYER_LEGENDS.suitability.ticks!.map((t) => (
                        <Text key={t} style={styles.legendTickText}>
                          {t}
                        </Text>
                      ))}
                    </View>
                  </View>

                  {/* Guardar setal, Verified/Regulated Legal Card & Point +10d Chart */}
                  {saveSetalButton}
                  {regulatedCotoCard}
                  {!isProhibited &&
                  (inspectData.legal?.private_pasture_notice ||
                    inspectData.legal?.species_legal_note ||
                    activeSpeciesObj.legalNote) ? (
                    <View style={styles.limitBox}>
                      <View style={styles.limitHead}>
                        <Ionicons name="document-text-outline" size={14} color={p.info} />
                        <Text style={styles.limitTitle}>Normativa de especie y terreno</Text>
                      </View>
                      {inspectData.legal?.private_pasture_notice ? (
                        <Text style={[styles.limitDesc, { fontWeight: "600" }]}>
                          {inspectData.legal.private_pasture_notice}
                        </Text>
                      ) : null}
                      {inspectData.legal?.species_legal_note || activeSpeciesObj.legalNote ? (
                        <Text style={styles.limitDesc}>
                          {inspectData.legal?.species_legal_note || activeSpeciesObj.legalNote}
                        </Text>
                      ) : null}
                    </View>
                  ) : null}
                  {pointForecastCard}

                  {/* 2×2 Architectural Hairline Stat Ledger (Web Studio .stat-grid parity) */}
                  <View style={styles.statLedger}>
                    <View style={styles.statLedgerRow}>
                      <View style={[styles.statLedgerCell, styles.statLedgerCellRight]}>
                        <Text style={styles.statLedgerLabel}>ALTITUD / ORIENT.</Text>
                        <Text style={styles.statLedgerVal} numberOfLines={1}>
                          {Math.round(inspectData.terrain?.elevation_m || 0)} m ·{" "}
                          {inspectData.terrain?.aspect_deg !== undefined
                            ? `${Math.round(inspectData.terrain.aspect_deg)}°`
                            : "—"}
                        </Text>
                      </View>
                      <View style={styles.statLedgerCell}>
                        <Text style={styles.statLedgerLabel}>TEMP. SUELO</Text>
                        <Text style={styles.statLedgerVal} numberOfLines={1}>
                          {inspectData.microclimate?.soil_temp_c ?? "—"} °C
                          {airTempMinC !== null && airTempMinC !== undefined
                            ? ` (mín ${airTempMinC}°)`
                            : ""}
                        </Text>
                      </View>
                    </View>
                    <View style={[styles.statLedgerRow, styles.statLedgerRowBottom]}>
                      <View style={[styles.statLedgerCell, styles.statLedgerCellRight]}>
                        <Text style={styles.statLedgerLabel}>LLUVIA 25D / HUM.</Text>
                        <Text style={styles.statLedgerVal} numberOfLines={1}>
                          ~{rain25d ?? "—"} mm ·{" "}
                          {inspectData.microclimate?.soil_moisture_m3m3 !== undefined
                            ? `${Number(inspectData.microclimate.soil_moisture_m3m3).toFixed(2)}`
                            : "—"}
                        </Text>
                      </View>
                      <View style={styles.statLedgerCell}>
                        <Text style={styles.statLedgerLabel}>
                          {activeSpeciesObj.guild === "grassland_eryngium"
                            ? "PASTIZAL / pH"
                            : "BOSQUE / pH"}
                        </Text>
                        <Text style={styles.statLedgerVal} numberOfLines={1}>
                          {(activeSpeciesObj.guild === "grassland_eryngium" &&
                            inspectData.ecology?.open_habitat_label) ||
                            inspectData.ecology?.host_label ||
                            "—"}{" "}
                          · pH {inspectData.ecology?.soil_ph ?? "—"}
                        </Text>
                      </View>
                    </View>
                  </View>

                  {/* Burned area / Limiting factor highlight */}
                  {inspectData.fire ? (
                    <View style={[styles.limitBox, { borderColor: p.dangerBorder, backgroundColor: p.dangerSoft }]}>
                      <View style={styles.limitHead}>
                        <Ionicons name="flame-outline" size={15} color={p.danger} />
                        <Text style={[styles.limitTitle, { color: p.danger }]}>
                          {inspectData.fire.label}
                        </Text>
                      </View>
                      <Text style={styles.limitDesc}>{inspectData.fire.note}</Text>
                    </View>
                  ) : studioMode === "advanced" && !isProhibited && limName ? (
                    <View style={styles.limitBox}>
                      <View style={styles.limitHead}>
                        <Ionicons name="information-circle-outline" size={15} color={p.info} />
                        <Text style={styles.limitTitle}>
                          Factor limitante principal: {limName}
                        </Text>
                      </View>
                      <Text style={styles.limitDesc}>{limDesc}</Text>
                    </View>
                  ) : null}

                  {/* Crowd estimate card */}
                  {!isProhibited && !inspectData.fire && inspectData.crowd ? (
                    <View style={styles.limitBox}>
                      <View style={styles.limitHead}>
                        <Ionicons name="people-outline" size={15} color={p.info} />
                        <Text style={styles.limitTitle}>
                          {inspectData.crowd.label} de gente (estimación)
                        </Text>
                      </View>
                      <Text style={styles.limitDesc}>{inspectData.crowd.detail}</Text>
                      {inspectData.crowd.note ? (
                        <Text style={[styles.limitDesc, { opacity: 0.78, marginTop: 2 }]}>
                          {inspectData.crowd.note}
                        </Text>
                      ) : null}
                    </View>
                  ) : null}

                  {/* Collapsible Technical Accordion 1: Relieve y Sol 3D */}
                  <View style={styles.techAccordion}>
                    <TouchableOpacity
                      style={styles.techAccordionHeader}
                      onPress={() => toggleTechSection("terrain")}
                      activeOpacity={0.78}
                    >
                      <Text style={styles.techAccordionTitle}>Relieve y Sol 3D</Text>
                      <Ionicons
                        name={openTechSections.terrain ? "chevron-down" : "chevron-forward"}
                        size={15}
                        color={p.muted}
                      />
                    </TouchableOpacity>
                    {openTechSections.terrain ? (
                      <View style={styles.techAccordionBody}>
                        <Text style={styles.techLine}>
                          Altitud:{" "}
                          <Text style={styles.techMono}>
                            {Math.round(inspectData.terrain?.elevation_m || 0)} m
                          </Text>{" "}
                          · Pendiente:{" "}
                          <Text style={styles.techMono}>
                            {inspectData.terrain?.slope_deg ?? "—"}°
                          </Text>{" "}
                          · Orientación:{" "}
                          <Text style={styles.techMono}>
                            {inspectData.terrain?.aspect_deg ?? "—"}°
                          </Text>
                        </Text>
                        <Text style={styles.techLine}>
                          TWI (humedad topográfica):{" "}
                          <Text style={styles.techMono}>
                            {inspectData.terrain?.twi ?? "—"}
                          </Text>{" "}
                          · Sol diario:{" "}
                          <Text style={styles.techMono}>
                            {solarDailyKwh ?? "—"} kWh/m²
                          </Text>
                        </Text>
                        <Text style={styles.techLine}>
                          Iluminación ({formatSolarHour(hourSolar)}):{" "}
                          <Text style={styles.techMono}>{instantSunPct}%</Text> · Copas FCC:{" "}
                          <Text style={styles.techMono}>{canopyPct ?? "—"}%</Text> · Arena:{" "}
                          <Text style={styles.techMono}>
                            {inspectData.ecology?.soil_sand_pct ?? "—"}%
                          </Text>
                        </Text>
                      </View>
                    ) : null}
                  </View>

                  {/* Collapsible Technical Accordion 2: Microclima y Suelo */}
                  <View style={styles.techAccordion}>
                    <TouchableOpacity
                      style={styles.techAccordionHeader}
                      onPress={() => toggleTechSection("microclimate")}
                      activeOpacity={0.78}
                    >
                      <Text style={styles.techAccordionTitle}>
                        Microclima y Suelo (
                        {inspectData.weather_source_label || inspectData.weather_source || "Boletáculo®"})
                      </Text>
                      <Ionicons
                        name={openTechSections.microclimate ? "chevron-down" : "chevron-forward"}
                        size={15}
                        color={p.muted}
                      />
                    </TouchableOpacity>
                    {openTechSections.microclimate ? (
                      <View style={styles.techAccordionBody}>
                        <Text style={styles.techLine}>
                          Temp. suelo:{" "}
                          <Text style={styles.techMono}>
                            {inspectData.microclimate?.soil_temp_c ?? "—"} °C
                          </Text>{" "}
                          · Mín. nocturna:{" "}
                          <Text style={styles.techMono}>
                            {airTempMinC !== null && airTempMinC !== undefined
                              ? `~${airTempMinC} °C`
                              : "—"}
                          </Text>
                        </Text>
                        <Text style={styles.techLine}>
                          Humedad suelo:{" "}
                          <Text style={styles.techMono}>
                            {inspectData.microclimate?.soil_moisture_m3m3 !== undefined
                              ? `${Number(inspectData.microclimate.soil_moisture_m3m3).toFixed(2)} m³/m³`
                              : "—"}
                          </Text>{" "}
                          · Lluvia (25d):{" "}
                          <Text style={styles.techMono}>~{rain25d ?? "—"} mm</Text>
                        </Text>
                        <Text style={styles.techLine}>
                          Viento sotobosque:{" "}
                          <Text style={styles.techMono}>
                            {inspectData.microclimate?.effective_wind_kmh ?? "—"} km/h
                          </Text>{" "}
                          · Hábitat:{" "}
                          <Text style={styles.techMono}>
                            {isProhibited
                              ? "••%"
                              : `${inspectData.scores?.static_habitat_pct ?? 0}%`}
                          </Text>{" "}
                          · Fructif.:{" "}
                          <Text style={styles.techMono}>
                            {isProhibited
                              ? "••%"
                              : `${inspectData.scores?.dynamic_fruiting_pct ?? 0}%`}
                          </Text>
                        </Text>
                      </View>
                    ) : null}
                  </View>

                  {/* Collapsible Technical Accordion 3: Desglose de Factores */}
                  {!isProhibited && breakdownEntries.length > 0 ? (
                    <View style={styles.techAccordion}>
                      <TouchableOpacity
                        style={styles.techAccordionHeader}
                        onPress={() => toggleTechSection("factors")}
                        activeOpacity={0.78}
                      >
                        <Text style={styles.techAccordionTitle}>Desglose de Factores</Text>
                        <Ionicons
                          name={openTechSections.factors ? "chevron-down" : "chevron-forward"}
                          size={15}
                          color={p.muted}
                        />
                      </TouchableOpacity>
                      {openTechSections.factors ? (
                        <View style={styles.techAccordionBody}>
                          <View style={styles.breakdownList}>
                            {breakdownEntries.map((item) => {
                              const barColor =
                                item.tone === "danger"
                                  ? p.danger
                                  : item.tone === "warn"
                                  ? p.amber
                                  : p.accent;
                              return (
                                <View key={item.key} style={styles.factorRow}>
                                  <View style={styles.rowBetween}>
                                    <Text style={styles.factorName} numberOfLines={1}>
                                      {item.label}
                                    </Text>
                                    <Text style={[styles.factorVal, { color: barColor }]}>
                                      {item.valueLabel}
                                    </Text>
                                  </View>
                                  <View style={styles.factorBarTrack}>
                                    <View
                                      style={[
                                        styles.factorBarFill,
                                        {
                                          width: `${Math.max(4, Math.min(100, item.widthPct))}%`,
                                          backgroundColor: barColor,
                                        },
                                      ]}
                                    />
                                  </View>
                                </View>
                              );
                            })}
                          </View>
                        </View>
                      ) : null}
                    </View>
                  ) : null}

                  {/* Human-factor disclaimer (matches Web Studio) */}
                  <View style={styles.humanDisclaimer}>
                    <Text style={styles.humanDisclaimerText}>
                      <Text style={{ fontWeight: "700", color: p.text }}>Factor humano: </Text>
                      este índice estima condiciones favorables de brotación según Boletáculo®,
                      pero no garantiza hallazgo: el porcentaje no descuenta a quienes hayan pasado
                      antes.
                    </Text>
                  </View>

                  {/* Prohibited explanation */}
                  {isProhibited ? (
                    <View style={styles.prohibitedNote}>
                      <Text style={styles.prohibitedNoteTitle}>
                        {isClosedDay ? inspectData.legal?.label : "Zona marcada como prohibida"}
                      </Text>
                      <Text style={styles.prohibitedNoteText}>
                        {isClosedDay
                          ? inspectData.legal?.permit_note
                          : "El porcentaje y la previsión permanecen ocultos porque la recolección está prohibida en este enclave."}
                      </Text>
                    </View>
                  ) : null}
                </>
              ) : (
                <>
                  {/* Non-suitability Thematic Layer Hero + Legend + Guardar setal below */}
                  {thematicHero ? (
                    <View style={styles.thematicHeroCard}>
                      <Text style={styles.thematicKicker}>{thematicHero.kicker}</Text>
                      <View style={styles.thematicValRow}>
                        <Text style={styles.thematicVal}>{thematicHero.value}</Text>
                        {thematicHero.badge ? (
                          <View
                            style={[
                              styles.thematicBadge,
                              thematicHero.badgeTone === "danger"
                                ? styles.badgeDanger
                                : thematicHero.badgeTone === "warn"
                                ? styles.badgeWarn
                                : thematicHero.badgeTone === "cold"
                                ? styles.badgeCold
                                : styles.badgeOk,
                            ]}
                          >
                            <Text style={styles.thematicBadgeText}>{thematicHero.badge}</Text>
                          </View>
                        ) : null}
                      </View>
                      {thematicHero.detail ? (
                        <Text style={styles.thematicDetail}>{thematicHero.detail}</Text>
                      ) : null}
                    </View>
                  ) : null}

                  {/* Thematic Legend */}
                  <View style={styles.thematicLegendCard}>
                    {currentLegend.stops ? (
                      <>
                        <GradientBar
                          id={`legend-${layer}`}
                          stops={currentLegend.stops}
                          height={8}
                          borderColor={p.borderStrong}
                        />
                        {currentLegend.ticks ? (
                          <View style={styles.legendTicksRow}>
                            {currentLegend.ticks.map((t) => (
                              <Text key={t} style={styles.legendTickText}>
                                {t}
                              </Text>
                            ))}
                          </View>
                        ) : null}
                      </>
                    ) : currentLegend.swatches ? (
                      <View style={{ gap: 6 }}>
                        {currentLegend.swatches.map((sw) => (
                          <View key={sw.label} style={styles.swatchRow}>
                            <View style={[styles.swatchDot, { backgroundColor: sw.color }]} />
                            <Text style={styles.swatchLabel}>{sw.label}</Text>
                          </View>
                        ))}
                      </View>
                    ) : null}
                    <Text style={styles.thematicExplain}>{currentLegend.explain}</Text>
                  </View>

                  {saveSetalButton}
                  {regulatedCotoCard}
                  {pointForecastCard}
                </>
              )}
            </ScrollView>
          ) : null}
        </Animated.View>
      ) : null}

      {/* Zone Selector Modal */}
      <Modal
        visible={zoneMenuOpen}
        transparent
        animationType="fade"
        onRequestClose={() => setZoneMenuOpen(false)}
      >
        <Pressable style={styles.modalBackdrop} onPress={() => setZoneMenuOpen(false)}>
          <Pressable style={styles.modalCard} onPress={() => {}}>
            <View style={styles.modalHeaderRow}>
              <Text style={styles.modalTitle}>Seleccionar zona</Text>
              <TouchableOpacity onPress={() => setZoneMenuOpen(false)} hitSlop={8}>
                <Ionicons name="close" size={20} color={p.textSoft} />
              </TouchableOpacity>
            </View>
            <ScrollView style={{ maxHeight: 380 }} showsVerticalScrollIndicator={false}>
              <Text style={styles.modalEyebrow}>COMARCAS ACTIVAS</Text>
              {BASE_ZONES.map((z) => {
                const active = activeZoneId === z.id;
                return (
                  <TouchableOpacity
                    key={z.id}
                    style={[styles.modalRow, active && styles.modalRowActive]}
                    onPress={() => flyToZone(z.id)}
                  >
                    <Text
                      style={[
                        styles.modalRowText,
                        active && { color: p.accentBright, fontWeight: "700" },
                      ]}
                    >
                      {z.name}
                    </Text>
                    {active ? (
                      <Ionicons name="checkmark" size={16} color={p.accentBright} />
                    ) : null}
                  </TouchableOpacity>
                );
              })}

              {customZones.length > 0 ? (
                <>
                  <Text style={[styles.modalEyebrow, { marginTop: 14 }]}>
                    MIS ZONAS FAVORITAS
                  </Text>
                  {customZones.map((cz) => {
                    const active = activeZoneId === cz.id;
                    return (
                      <TouchableOpacity
                        key={cz.id}
                        style={[styles.modalRow, active && styles.modalRowPinkActive]}
                        onPress={() => flyToZone(cz.id)}
                      >
                        <Text
                          style={[
                            styles.modalRowText,
                            active && { color: p.pinkBright, fontWeight: "700" },
                          ]}
                        >
                          {cz.name}
                        </Text>
                        {active ? (
                          <Ionicons name="checkmark" size={16} color={p.pinkBright} />
                        ) : null}
                      </TouchableOpacity>
                    );
                  })}
                </>
              ) : null}
            </ScrollView>
          </Pressable>
        </Pressable>
      </Modal>

      {/* Capas y filtros BottomSheetModal (static backdrop + fluid swipe-down with haptic feedback) */}
      <BottomSheetModal
        visible={filterOpen}
        onClose={() => setFilterOpen(false)}
        sheetStyle={styles.filterSheetCard}
        backdropColor={p.backdrop}
        handleColor={p.handle}
        scrollAtTop={filterScrollAtTop}
        header={
          <View style={styles.modalHeaderRow}>
            <View style={styles.sheetTitleWithPlan}>
              <Text style={styles.modalTitle}>Capas y filtros</Text>
              <TouchableOpacity
                style={[styles.darkPlanPill, isFreePlan && styles.darkPlanPillFree]}
                onPress={() => {
                  setFilterOpen(false);
                  onOpenPlans?.();
                }}
                activeOpacity={0.8}
              >
                <Text
                  style={[styles.darkPlanPillText, isFreePlan && styles.darkPlanPillTextFree]}
                >
                  {planTier.shortLabel}
                </Text>
              </TouchableOpacity>
            </View>
            <TouchableOpacity
              onPress={() => {
                Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {});
                setFilterOpen(false);
              }}
              hitSlop={8}
            >
              <Ionicons name="close" size={20} color={p.textSoft} />
            </TouchableOpacity>
          </View>
        }
      >
        <ScrollView
          style={styles.filterScroll}
          contentContainerStyle={styles.filterScrollContent}
          showsVerticalScrollIndicator={false}
          scrollEventThrottle={16}
          onScroll={(e) => setFilterScrollAtTop(e.nativeEvent.contentOffset.y <= 2)}
        >
          {/* 1. Especie objetivo (grouped: Boletus + Otras grandes setas) */}
          {SPECIES_GROUPS.map((grp) => (
            <View key={grp.key} style={{ marginTop: grp.key === "otras_setas" ? 12 : 0 }}>
              <Text style={styles.modalEyebrow}>{grp.title}</Text>
              <View style={styles.chipGrid}>
                {grp.items.map((sp) => {
                  const active = species === sp.id;
                  return (
                    <TouchableOpacity
                      key={sp.id}
                      style={[styles.gridChip, active && styles.gridChipActive]}
                      onPress={() => onChangeSpecies(sp.id)}
                    >
                      <Text
                        style={[
                          styles.gridChipText,
                          active && styles.gridChipTextActive,
                        ]}
                        numberOfLines={1}
                      >
                        {sp.shortName}
                      </Text>
                    </TouchableOpacity>
                  );
                })}
              </View>
            </View>
          ))}

          {/* 2. Vista del Terreno */}
          <Text style={[styles.modalEyebrow, { marginTop: 16 }]}>VISTA DEL TERRENO</Text>
          <View style={styles.rowChipsWrap}>
            {BASEMAP_OPTIONS.map((bm) => {
              const active = basemap === bm.id;
              return (
                <TouchableOpacity
                  key={bm.id}
                  style={[styles.segChip, active && styles.segChipActive]}
                  onPress={() => setBasemap(bm.id)}
                >
                  <Text
                    style={[styles.segChipText, active && styles.segChipTextActive]}
                    numberOfLines={1}
                  >
                    {bm.label}
                  </Text>
                </TouchableOpacity>
              );
            })}
          </View>

          {/* 3. Capa */}
          <Text style={[styles.modalEyebrow, { marginTop: 16 }]}>CAPA</Text>
          {isFreePlan ? (
            <TouchableOpacity
              style={styles.proUnlockBanner}
              onPress={() => {
                Haptics.selectionAsync().catch(() => {});
                setFilterOpen(false);
                onOpenPlans?.();
              }}
              activeOpacity={0.85}
            >
              <Ionicons name="lock-closed-outline" size={16} color={p.amber} />
              <View style={{ flex: 1 }}>
                <Text style={styles.proUnlockTitle}>Capas avanzadas en Pro Recolector</Text>
                <Text style={styles.proUnlockSub}>
                  Desbloquea humedad del suelo, temperatura, radiación solar y cotos con el plan
                  Pro.
                </Text>
              </View>
              <Ionicons name="chevron-forward" size={16} color={p.amber} />
            </TouchableOpacity>
          ) : null}
          <View style={styles.listGroup}>
            {OVERLAY_LAYERS.map((ov) => {
              const locked = isFreePlan && ov.id !== "suitability";
              const active = layer === ov.id && !locked;
              return (
                <TouchableOpacity
                  key={ov.id}
                  style={[
                    styles.modalRow,
                    active && styles.modalRowActive,
                    locked && styles.modalRowLocked,
                  ]}
                  onPress={() => {
                    if (locked) {
                      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Warning).catch(
                        () => {}
                      );
                      setFilterOpen(false);
                      onOpenPlans?.();
                      return;
                    }
                    setLayer(ov.id);
                  }}
                >
                  <Text
                    style={[
                      styles.modalRowText,
                      active && { color: p.accentBright, fontWeight: "700" },
                      locked && { color: p.muted },
                    ]}
                  >
                    {ov.label}
                  </Text>
                  {locked ? (
                    <View style={styles.rowProLockTag}>
                      <Ionicons name="lock-closed-outline" size={11} color={p.amber} />
                      <Text style={styles.rowProLockText}>Pro</Text>
                    </View>
                  ) : active ? (
                    <Ionicons name="checkmark" size={16} color={p.accentBright} />
                  ) : null}
                </TouchableOpacity>
              );
            })}
          </View>

          {/* Hora solar stepper shown right below Capa when sun_instant is chosen */}
          {layer === "sun_instant" && !isFreePlan ? (
            <View style={styles.solarStepperBox}>
              <View style={styles.rowBetween}>
                <View>
                  <Text style={styles.solarLabel}>Hora solar</Text>
                  <Text style={styles.solarSub}>
                    Ajusta las sombras proyectadas por el relieve (07:00–19:00)
                  </Text>
                </View>
                <Text style={styles.solarValue}>{formatSolarHour(hourSolar)}</Text>
              </View>
              <View style={styles.solarControlsRow}>
                <TouchableOpacity
                  style={styles.stepBtn}
                  onPress={() => setHourSolar((h) => Math.max(7, Number((h - 0.5).toFixed(1))))}
                >
                  <Ionicons name="remove" size={16} color={p.text} />
                </TouchableOpacity>
                {[9, 13, 17].map((preset) => (
                  <TouchableOpacity
                    key={preset}
                    style={[
                      styles.solarPresetBtn,
                      Math.abs(hourSolar - preset) < 0.01 && styles.solarPresetBtnActive,
                    ]}
                    onPress={() => setHourSolar(preset)}
                  >
                    <Text
                      style={[
                        styles.solarPresetText,
                        Math.abs(hourSolar - preset) < 0.01 && styles.solarPresetTextActive,
                      ]}
                    >
                      {formatSolarHour(preset)}
                    </Text>
                  </TouchableOpacity>
                ))}
                <TouchableOpacity
                  style={styles.stepBtn}
                  onPress={() => setHourSolar((h) => Math.min(19, Number((h + 0.5).toFixed(1))))}
                >
                  <Ionicons name="add" size={16} color={p.text} />
                </TouchableOpacity>
              </View>
            </View>
          ) : null}

          {/* 4. Escenario Meteorológico */}
          <Text style={[styles.modalEyebrow, { marginTop: 16 }]}>
            ESCENARIO METEOROLÓGICO
          </Text>
          <View style={styles.listGroup}>
            {SCENARIO_OPTIONS.map((opt) => {
              const locked = isFreePlan && !opt.live;
              const normalizedSc = scenario === "climatology_10y" ? "climatology" : scenario;
              const active =
                !locked &&
                ((opt.live && live) || (!opt.live && !live && normalizedSc === opt.scenario));
              return (
                <TouchableOpacity
                  key={opt.id}
                  style={[
                    styles.modalRow,
                    active && styles.modalRowActive,
                    locked && styles.modalRowLocked,
                  ]}
                  onPress={() => {
                    if (locked) {
                      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Warning).catch(
                        () => {}
                      );
                      setFilterOpen(false);
                      onOpenPlans?.();
                      return;
                    }
                    handleSelectScenario(opt.scenario, opt.live);
                  }}
                >
                  <View style={{ flex: 1 }}>
                    <Text
                      style={[
                        styles.modalRowText,
                        active && { color: p.accentBright, fontWeight: "700" },
                        locked && { color: p.muted },
                      ]}
                    >
                      {opt.label}
                    </Text>
                    <Text style={styles.modalRowSub}>{opt.subtitle}</Text>
                  </View>
                  {locked ? (
                    <View style={styles.rowProLockTag}>
                      <Ionicons name="lock-closed-outline" size={11} color={p.amber} />
                      <Text style={styles.rowProLockText}>Pro</Text>
                    </View>
                  ) : active ? (
                    <Ionicons name="checkmark" size={16} color={p.accentBright} />
                  ) : null}
                </TouchableOpacity>
              );
            })}
          </View>

          {/* 5. Mostrar delimitación de cotos */}
          <View style={[styles.switchRowCard, { marginTop: 14 }]}>
            <View style={{ flex: 1 }}>
              <Text style={styles.switchTitle}>Mostrar delimitación de cotos</Text>
              <Text style={styles.switchSub}>
                Perímetros discontinuos de cotos regulados y reservas
              </Text>
            </View>
            <Switch
              value={showCotos}
              onValueChange={setShowCotos}
              trackColor={{ false: p.borderStrong, true: p.accent }}
              thumbColor="#ffffff"
            />
          </View>
        </ScrollView>

        <TouchableOpacity
          style={styles.applyFiltersBtn}
          onPress={() => {
            Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {});
            setFilterOpen(false);
          }}
          activeOpacity={0.84}
        >
          <Text style={styles.applyFiltersBtnText}>Aplicar al mapa 3D</Text>
        </TouchableOpacity>
      </BottomSheetModal>

      {/* Quick Species Picker Modal (Grouped: Boletus + Otras grandes setas) */}
      <BottomSheetModal
        visible={speciesPickerOpen}
        onClose={() => setSpeciesPickerOpen(false)}
        sheetStyle={styles.filterSheetCard}
        backdropColor={p.backdrop}
        handleColor={p.handle}
        header={
          <View style={styles.modalHeaderRow}>
            <Text style={styles.modalTitle}>Especie objetivo</Text>
            <TouchableOpacity onPress={() => setSpeciesPickerOpen(false)} hitSlop={8}>
              <Ionicons name="close" size={20} color={p.textSoft} />
            </TouchableOpacity>
          </View>
        }
      >
        <View style={{ gap: 10, paddingBottom: 14 }}>
          {SPECIES_GROUPS.map((grp) => (
            <View key={grp.key}>
              <Text style={styles.modalEyebrow}>{grp.title}</Text>
              <View style={styles.listGroup}>
                {grp.items.map((sp) => {
                  const active = species === sp.id;
                  return (
                    <TouchableOpacity
                      key={sp.id}
                      style={[styles.modalRow, active && styles.modalRowActive]}
                      onPress={() => {
                        Haptics.selectionAsync().catch(() => {});
                        onChangeSpecies(sp.id);
                        setSpeciesPickerOpen(false);
                      }}
                    >
                      <View style={{ flexDirection: "row", alignItems: "center", gap: 10, flex: 1 }}>
                        <BoletusTabIcon
                          size={18}
                          color={active ? p.accentBright : p.muted}
                          filled={active}
                        />
                        <View style={{ flex: 1 }}>
                          <Text
                            style={[
                              styles.modalRowText,
                              sp.group === "boletus" && { fontStyle: "italic" },
                              active && { color: p.accentBright, fontWeight: "700" },
                            ]}
                          >
                            {sp.name}
                          </Text>
                          {sp.validationStage === "modelo_ecologico" ? (
                            <Text style={styles.modalRowSub}>
                              {sp.seasonLabel} · Modelo ecológico
                            </Text>
                          ) : null}
                        </View>
                      </View>
                      {active ? (
                        <Ionicons name="checkmark" size={17} color={p.accentBright} />
                      ) : null}
                    </TouchableOpacity>
                  );
                })}
              </View>
            </View>
          ))}
        </View>
      </BottomSheetModal>

      {/* Quick Date Calendar Picker Modal */}
      <BottomSheetModal
        visible={datePickerOpen}
        onClose={() => setDatePickerOpen(false)}
        sheetStyle={styles.filterSheetCard}
        backdropColor={p.backdrop}
        handleColor={p.handle}
        header={
          <View style={styles.modalHeaderRow}>
            <View style={styles.sheetTitleWithPlan}>
              <Text style={styles.modalTitle}>Elegir fecha</Text>
              <TouchableOpacity
                style={[styles.darkPlanPill, isFreePlan && styles.darkPlanPillFree]}
                onPress={() => {
                  setDatePickerOpen(false);
                  onOpenPlans?.();
                }}
                activeOpacity={0.8}
              >
                <Text
                  style={[styles.darkPlanPillText, isFreePlan && styles.darkPlanPillTextFree]}
                >
                  {planTier.shortLabel}
                </Text>
              </TouchableOpacity>
            </View>
            <TouchableOpacity onPress={() => setDatePickerOpen(false)} hitSlop={8}>
              <Ionicons name="close" size={20} color={p.textSoft} />
            </TouchableOpacity>
          </View>
        }
      >
        <View style={{ gap: 12, paddingBottom: 12 }}>
          <View style={styles.quickDateRow}>
            {QUICK_DATE_OFFSETS.map((q) => {
              const targetIso = addDaysIso(getTodayIso(), q.offset);
              const active = effectiveDate === targetIso;
              return (
                <TouchableOpacity
                  key={q.label}
                  style={[styles.quickDateChip, active && styles.quickDateChipActive]}
                  onPress={() => {
                    Haptics.selectionAsync().catch(() => {});
                    if (isFreePlan) {
                      const isTodayPick = targetIso === getTodayIso();
                      setLocalDate(targetIso);
                      onChangeDate?.(targetIso);
                      onChangeScenario("climatology", isTodayPick);
                    } else {
                      applyDateChange(targetIso);
                    }
                    setDatePickerOpen(false);
                  }}
                >
                  <Text style={[styles.quickDateText, active && styles.quickDateTextActive]}>
                    {q.label}
                  </Text>
                </TouchableOpacity>
              );
            })}
          </View>

          <View style={styles.miniCalHeader}>
            <TouchableOpacity
              style={styles.miniCalNavBtn}
              onPress={() => {
                if (miniCalMonth === 0) {
                  setMiniCalYear((y) => y - 1);
                  setMiniCalMonth(11);
                } else {
                  setMiniCalMonth((m) => m - 1);
                }
              }}
            >
              <Ionicons name="chevron-back" size={16} color={p.text} />
            </TouchableOpacity>
            <Text style={styles.miniCalTitle}>
              {MONTHS_ES_FULL[miniCalMonth].charAt(0).toUpperCase() +
                MONTHS_ES_FULL[miniCalMonth].slice(1)}{" "}
              {miniCalYear}
            </Text>
            <TouchableOpacity
              style={styles.miniCalNavBtn}
              onPress={() => {
                if (miniCalMonth === 11) {
                  setMiniCalYear((y) => y + 1);
                  setMiniCalMonth(0);
                } else {
                  setMiniCalMonth((m) => m + 1);
                }
              }}
            >
              <Ionicons name="chevron-forward" size={16} color={p.text} />
            </TouchableOpacity>
          </View>

          <View style={styles.miniDowRow}>
            {DOW_MINI.map((d) => (
              <Text key={d} style={styles.miniDowText}>
                {d}
              </Text>
            ))}
          </View>

          <View style={{ gap: 5 }}>
            {buildMiniMonthWeeks(miniCalYear, miniCalMonth).map((week, wIdx) => (
              <View key={`wk-${wIdx}`} style={styles.miniWeekRow}>
                {week.map((cell, cIdx) => {
                  if (!cell) {
                    return <View key={`e-${wIdx}-${cIdx}`} style={styles.miniDayEmpty} />;
                  }
                  const isSel = cell.iso === effectiveDate;
                  const isToday = cell.iso === getTodayIso();
                  const dDiff = daysFromToday(cell.iso);
                  const isLiveWin = !isFreePlan && dDiff >= 0 && dDiff <= 10;
                  return (
                    <TouchableOpacity
                      key={cell.iso}
                      style={[
                        styles.miniDayCell,
                        isFreePlan && styles.miniDayHistFree,
                        isLiveWin && styles.miniDayLiveWin,
                        isToday && styles.miniDayToday,
                        isSel && styles.miniDaySelected,
                      ]}
                      onPress={() => {
                        Haptics.selectionAsync().catch(() => {});
                        if (isFreePlan) {
                          const isTodayPick = cell.iso === getTodayIso();
                          setLocalDate(cell.iso);
                          onChangeDate?.(cell.iso);
                          onChangeScenario("climatology", isTodayPick);
                        } else {
                          applyDateChange(cell.iso);
                        }
                        setDatePickerOpen(false);
                      }}
                    >
                      <Text
                        style={[
                          styles.miniDayNum,
                          isSel && styles.miniDayNumSelected,
                        ]}
                      >
                        {cell.day}
                      </Text>
                    </TouchableOpacity>
                  );
                })}
              </View>
            ))}
          </View>

          {isFreePlan ? (
            <TouchableOpacity
              style={[styles.proUnlockBanner, { marginBottom: 0 }]}
              onPress={() => {
                Haptics.selectionAsync().catch(() => {});
                setDatePickerOpen(false);
                onOpenPlans?.();
              }}
              activeOpacity={0.85}
            >
              <Ionicons name="time-outline" size={16} color={p.amber} />
              <View style={{ flex: 1 }}>
                <Text style={styles.proUnlockTitle}>
                  Plan Gratis: hoy en tiempo real, resto histórica
                </Text>
                <Text style={styles.proUnlockSub}>
                  Hoy usa meteorología actual; el resto de días usan serie histórica. Activa Pro
                  para previsión real a +10 días.
                </Text>
              </View>
              <Ionicons name="chevron-forward" size={16} color={p.amber} />
            </TouchableOpacity>
          ) : (
            <Text style={styles.miniCalHint}>
              Hoy a +10d usa previsión en tiempo real; fechas posteriores pasan a climatología
              histórica.
            </Text>
          )}
        </View>
      </BottomSheetModal>

      {/* Collapsible Bottom +10d Projection Sheet (Locked on Gratis; Compact Scrub <-> Expanded Chart on Pro) */}
      {forecastSheetOpen && (tenDayWindowActive || isFreePlan) && !inspectorOpen && !creatorOpen ? (
        <Animated.View
          style={[
            styles.forecastDockSheet,
            isFreePlan
              ? { maxHeight: 240 }
              : {
                  maxHeight: forecastExpanded
                    ? Math.min(520, Math.round(Dimensions.get("window").height * 0.66))
                    : 196,
                },
            { transform: [{ translateY: forecastDragY }] },
          ]}
        >
          <View {...forecastPanResponder.panHandlers}>
            <TouchableOpacity
              style={styles.handleTouchArea}
              onPress={() => {
                if (isFreePlan) {
                  setForecastSheetOpen(false);
                  return;
                }
                Haptics.selectionAsync().catch(() => {});
                animateFluid();
                setForecastExpanded((v) => !v);
              }}
              activeOpacity={0.75}
            >
              <View style={styles.sheetHandle} />
            </TouchableOpacity>

            <View style={styles.rowBetween}>
              <TouchableOpacity
                style={{ flex: 1 }}
                onPress={() => {
                  if (isFreePlan) return;
                  Haptics.selectionAsync().catch(() => {});
                  animateFluid();
                  setForecastExpanded((v) => !v);
                }}
                activeOpacity={0.8}
              >
                <View style={styles.sheetTitleWithPlan}>
                  <Text style={styles.inspectorTitle} numberOfLines={1}>
                    Proyección +10 días
                  </Text>
                  <TouchableOpacity
                    style={[styles.darkPlanPill, isFreePlan && styles.darkPlanPillFree]}
                    onPress={() => {
                      setForecastSheetOpen(false);
                      setForecastExpanded(false);
                      onOpenPlans?.();
                    }}
                    activeOpacity={0.8}
                  >
                    <Text
                      style={[styles.darkPlanPillText, isFreePlan && styles.darkPlanPillTextFree]}
                    >
                      {planTier.shortLabel}
                    </Text>
                  </TouchableOpacity>
                </View>
                <Text style={styles.inspectorCoords} numberOfLines={1}>
                  {activeZoneLabel} · {activeSpeciesObj.shortName}
                </Text>
              </TouchableOpacity>

              <View style={styles.inspectorHeadActions}>
                {!isFreePlan ? (
                  <TouchableOpacity
                    style={styles.expandIconBtn}
                    onPress={() => {
                      Haptics.selectionAsync().catch(() => {});
                      animateFluid();
                      setForecastExpanded((v) => !v);
                    }}
                    hitSlop={8}
                  >
                    <Ionicons
                      name={forecastExpanded ? "chevron-down" : "chevron-up"}
                      size={17}
                      color={p.accentBright}
                    />
                  </TouchableOpacity>
                ) : null}
                <TouchableOpacity
                  style={styles.closeIconBtn}
                  onPress={() => {
                    animateFluid();
                    setForecastExpanded(false);
                    setForecastSheetOpen(false);
                  }}
                  hitSlop={8}
                >
                  <Ionicons name="close" size={17} color={p.textSoft} />
                </TouchableOpacity>
              </View>
            </View>
          </View>

          {isFreePlan ? (
            <View style={styles.freeForecastBox}>
              <View style={styles.freeForecastRow}>
                <View style={styles.freeForecastLockIcon}>
                  <Ionicons name="lock-closed-outline" size={18} color={p.amber} />
                </View>
                <View style={{ flex: 1 }}>
                  <Text style={styles.proUnlockTitle}>
                    Proyección +10 días exclusiva de Pro
                  </Text>
                  <Text style={styles.proUnlockSub}>
                    Desbloquea el deslizador diario en directo, la gráfica +10 días y las 5 zonas
                    que más mejoran con Pro Recolector.
                  </Text>
                </View>
              </View>
              <TouchableOpacity
                style={styles.freeForecastCta}
                onPress={() => {
                  Haptics.selectionAsync().catch(() => {});
                  setForecastExpanded(false);
                  setForecastSheetOpen(false);
                  onOpenPlans?.();
                }}
                activeOpacity={0.85}
              >
                <Text style={styles.freeForecastCtaText}>Desbloquear con Pro Recolector</Text>
                <Ionicons name="arrow-forward" size={15} color={p.onAccent} />
              </TouchableOpacity>
            </View>
          ) : (
            <>
              {/* Interactive 10-day Scrub Slider Bar (Pro / Pro+ / Profesional) */}
              {renderScrubBar()}

              {!forecastExpanded ? (
                <TouchableOpacity
                  style={styles.expandFooterBtn}
                  onPress={() => {
                    Haptics.selectionAsync().catch(() => {});
                    animateFluid();
                    setForecastExpanded(true);
                  }}
                  activeOpacity={0.8}
                >
                  <Text style={styles.expandFooterText}>Ver 5 zonas que más mejoran</Text>
                  <Ionicons name="chevron-up" size={14} color={p.accentBright} />
                </TouchableOpacity>
              ) : (
            <ScrollView
              style={styles.forecastScroll}
              contentContainerStyle={{ gap: 12, paddingBottom: 8 }}
              showsVerticalScrollIndicator={false}
            >
              {/* Top 5 Improving Sectors */}
              <View style={styles.impCard}>
                <View style={styles.rowBetween}>
                  <Text style={styles.fcSectionTitle}>
                    {improvingMode === "improving"
                      ? "5 zonas que más mejoran"
                      : "5 zonas de mayor potencial"}
                  </Text>
                  <View style={styles.haloLegendPill}>
                    <View style={styles.haloLegendDot} />
                    <Text style={styles.haloLegendText}>Halos azules</Text>
                  </View>
                </View>

                {improvingSectors.length === 0 ? (
                  <Text style={styles.fcEmptyText}>
                    Sin sectores destacados en los próximos 10 días para esta comarca.
                  </Text>
                ) : (
                  <View style={{ gap: 8, marginTop: 4 }}>
                    {improvingSectors.map((sec, idx) => {
                      const peakTxt = formatShortEsDate(sec.peak_date);
                      const badgeTxt =
                        sec.delta_pct >= 1.5
                          ? `+${sec.delta_pct} pts · ${peakTxt}`
                          : `Mejor: ${peakTxt}`;
                      return (
                        <TouchableOpacity
                          key={`${sec.lon}-${sec.lat}-${idx}`}
                          style={styles.impRowBtn}
                          onPress={() => handleTapImprovingSector(sec)}
                          activeOpacity={0.8}
                        >
                          <View style={{ flex: 1 }}>
                            <Text style={styles.impRowTitle}>
                              {idx + 1}. {Math.round(sec.elev_m)} m{" "}
                              <Text style={styles.impRowCoords}>
                                ({sec.lat.toFixed(3)}, {sec.lon.toFixed(3)})
                              </Text>
                            </Text>
                            <Text style={styles.impRowSub}>
                              Hoy {sec.today_pct}% → Pico {sec.future_peak_pct}%
                            </Text>
                          </View>
                          <View style={styles.impDeltaBadge}>
                            <Text style={styles.impDeltaText}>{badgeTxt}</Text>
                          </View>
                          <Ionicons name="chevron-forward" size={15} color={p.muted} />
                        </TouchableOpacity>
                      );
                    })}
                  </View>
                )}
              </View>
            </ScrollView>
          )}
            </>
          )}
        </Animated.View>
      ) : null}
    </View>
  );
}

const createStyles = (p: StudioPalette) => {
  const archShadow = {
    shadowColor: p.shadowColor,
    shadowOffset: { width: 3, height: 3 },
    shadowOpacity: 1,
    shadowRadius: 0,
    elevation: 4,
  };
  const monoMetric = {
    fontFamily: MONO_FONT,
    fontVariant: ["tabular-nums" as const],
  };

  return StyleSheet.create({
    root: { flex: 1, backgroundColor: p.bg },

    // Sleek Architectural Top Bar (Comarca + Especie + Fecha + +Zona)
    topBar: {
      position: "absolute",
      top: 10,
      left: 10,
      right: 10,
      flexDirection: "row",
      alignItems: "center",
      gap: 5,
      zIndex: 10,
    },
    topBarBtn: {
      flexDirection: "row",
      alignItems: "center",
      gap: 5,
      paddingHorizontal: 9,
      paddingVertical: 8,
      borderRadius: 0,
      borderWidth: 1,
      backgroundColor: p.panelGlass,
      borderColor: p.borderStrong,
      ...archShadow,
    },
    topBarBtnZone: {
      flex: 1,
      justifyContent: "space-between",
      borderColor: p.borderStrong,
    },
    topBarBtnFavActive: {
      flex: 1,
      justifyContent: "space-between",
      borderColor: p.pinkBorder,
      backgroundColor: p.panel,
    },
    topBarZoneText: {
      color: p.text,
      fontFamily: SERIF_FONT,
      fontSize: 13.5,
      fontWeight: "600",
      flexShrink: 1,
    },
    topBarChip: {
      paddingHorizontal: 8,
    },
    topBarChipActive: {
      borderColor: p.accentBorder,
      backgroundColor: p.panel,
    },
    topBarChipAmber: {
      borderColor: p.amberBorder,
      backgroundColor: p.panel,
    },
    topBarMonoText: {
      ...monoMetric,
      color: p.text,
      fontSize: 11,
      fontWeight: "700",
      letterSpacing: 0.2,
    },
    topBarBtnPink: {
      paddingHorizontal: 9,
      borderColor: p.pinkBorder,
      backgroundColor: p.panel,
    },
    zonePillInner: {
      flexDirection: "row",
      alignItems: "center",
      gap: 6,
      flex: 1,
      minWidth: 0,
    },
    liveDot: {
      width: 6,
      height: 6,
      borderRadius: 0,
      flexShrink: 0,
    },

    // Unified Architectural Bottom Dock (matches Web Studio dock)
    studioDock: {
      position: "absolute",
      left: 10,
      right: 10,
      bottom: 14,
      zIndex: 11,
      flexDirection: "row",
      alignItems: "stretch",
      backgroundColor: p.panelGlass,
      borderWidth: 1,
      borderColor: p.borderStrong,
      borderRadius: 0,
      ...archShadow,
    },
    dockItem: {
      flex: 1,
      alignItems: "center",
      justifyContent: "center",
      paddingVertical: 8,
      paddingHorizontal: 4,
      gap: 3,
      backgroundColor: "transparent",
    },
    dockItemActive: {
      backgroundColor: p.accentSoft,
    },
    dockItemAmberActive: {
      backgroundColor: p.amberSoft,
    },
    dockItemInfo: {
      backgroundColor: p.infoSoft,
    },
    dockDivider: {
      width: 1,
      backgroundColor: p.border,
    },
    dockLabel: {
      ...monoMetric,
      color: p.text,
      fontSize: 9.5,
      fontWeight: "700",
      textTransform: "uppercase",
      letterSpacing: 0.4,
    },

    // Minimal top-right strip when a bottom sheet is open
    sheetQuickStrip: {
      position: "absolute",
      top: 56,
      right: 10,
      zIndex: 10,
      flexDirection: "row",
      alignItems: "center",
      backgroundColor: p.panelGlass,
      borderWidth: 1,
      borderColor: p.borderStrong,
      borderRadius: 0,
      ...archShadow,
    },
    sheetQuickBtn: {
      width: 36,
      height: 36,
      alignItems: "center",
      justifyContent: "center",
    },
    sheetQuickDivider: {
      width: 1,
      height: 22,
      backgroundColor: p.border,
    },

    subBar: {
      position: "absolute",
      top: 54,
      left: 10,
      right: 10,
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      zIndex: 9,
    },
    subBarLeft: {
      flexDirection: "row",
      alignItems: "center",
      gap: 6,
      flexShrink: 1,
    },
    tenDayDot: {
      width: 6,
      height: 6,
      borderRadius: 0,
      backgroundColor: p.info,
    },
    contextChip: {
      backgroundColor: p.panelGlass,
      borderColor: p.borderStrong,
      borderWidth: 1,
      borderRadius: 0,
      paddingHorizontal: 9,
      paddingVertical: 5,
      flexShrink: 1,
      ...archShadow,
    },
    contextChipText: {
      ...monoMetric,
      color: p.text,
      fontSize: 10.5,
      fontWeight: "700",
    },
    offlinePackPill: {
      flexDirection: "row",
      alignItems: "center",
      gap: 5,
      backgroundColor: p.panelGlass,
      borderColor: p.accentBorder,
      borderWidth: 1,
      borderRadius: 0,
      paddingHorizontal: 9,
      paddingVertical: 5,
    },
    offlinePackPillText: {
      ...monoMetric,
      color: p.accentBright,
      fontSize: 10.5,
      fontWeight: "700",
    },

    toast: {
      position: "absolute",
      top: 96,
      left: 14,
      right: 14,
      zIndex: 30,
      backgroundColor: p.panel,
      borderColor: p.borderStrong,
      borderWidth: 1,
      borderRadius: 0,
      paddingHorizontal: 14,
      paddingVertical: 9,
      ...archShadow,
    },
    toastText: { color: p.text, fontSize: 12, textAlign: "center", fontWeight: "600" },

    creatorTitle: {
      color: p.pinkBright,
      fontFamily: SERIF_FONT,
      fontSize: 16,
      fontWeight: "600",
    },
    rowBetween: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      gap: 10,
    },
    input: {
      backgroundColor: p.panelSoft,
      color: p.text,
      borderWidth: 1,
      borderColor: p.borderStrong,
      borderRadius: 0,
      paddingHorizontal: 12,
      paddingVertical: 9,
      fontSize: 13.5,
    },
    smallLabel: { color: p.textSoft, fontSize: 12.5 },
    stepperRow: { flexDirection: "row", gap: 6 },
    stepBtn: {
      width: 34,
      height: 30,
      borderRadius: 0,
      borderWidth: 1,
      borderColor: p.borderStrong,
      backgroundColor: p.panelSoft,
      alignItems: "center",
      justifyContent: "center",
    },
    savePinkBtn: {
      backgroundColor: p.pink,
      borderRadius: 0,
      paddingVertical: 11,
      alignItems: "center",
    },
    savePinkBtnText: { color: "#FFFFFF", fontWeight: "700", fontSize: 13 },

    // Architectural Compass (top-left square)
    compassBtn: {
      position: "absolute",
      top: 56,
      left: 10,
      zIndex: 9,
      width: 38,
      height: 38,
      borderRadius: 0,
      backgroundColor: p.panelGlass,
      borderWidth: 1,
      borderColor: p.borderStrong,
      alignItems: "center",
      justifyContent: "center",
      ...archShadow,
    },
    compassNorthTag: {
      ...monoMetric,
      position: "absolute",
      top: 1,
      fontSize: 7,
      fontWeight: "800",
      color: p.danger,
    },

    // Microclimatic Inspector Sheet (Sharp Architectural Cartography)
    inspectorSheet: {
      position: "absolute",
      left: 10,
      right: 10,
      bottom: 14,
      zIndex: 15,
      backgroundColor: p.panel,
      borderWidth: 1,
      borderColor: p.borderStrong,
      borderRadius: 0,
      paddingHorizontal: 13,
      paddingTop: 7,
      paddingBottom: 12,
      ...archShadow,
    },
    sheetHandle: {
      alignSelf: "center",
      width: 36,
      height: 3,
      borderRadius: 0,
      backgroundColor: p.handle,
    },
    handleTouchArea: {
      paddingTop: 2,
      paddingBottom: 7,
      alignItems: "center",
    },
    inspectorHeadActions: {
      flexDirection: "row",
      alignItems: "center",
      gap: 5,
    },
    shareIconBtn: {
      width: 28,
      height: 28,
      borderRadius: 0,
      backgroundColor: p.panelSoft,
      borderWidth: 1,
      borderColor: p.borderStrong,
      alignItems: "center",
      justifyContent: "center",
    },
    expandIconBtn: {
      width: 28,
      height: 28,
      borderRadius: 0,
      backgroundColor: p.accentSoft,
      borderWidth: 1,
      borderColor: p.accentBorder,
      alignItems: "center",
      justifyContent: "center",
    },
    closeIconBtn: {
      width: 28,
      height: 28,
      borderRadius: 0,
      backgroundColor: p.panelSoft,
      borderWidth: 1,
      borderColor: p.border,
      alignItems: "center",
      justifyContent: "center",
    },

    // Simple / Avanzado segmented mode switch inside inspector header
    studioModeBar: {
      marginTop: 8,
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      borderTopWidth: 1,
      borderBottomWidth: 1,
      borderColor: p.border,
      paddingVertical: 5,
    },
    studioModeLabel: {
      ...monoMetric,
      color: p.muted,
      fontSize: 9.5,
      fontWeight: "700",
      letterSpacing: 1.0,
    },
    studioModeSwitch: {
      flexDirection: "row",
      borderWidth: 1,
      borderColor: p.borderStrong,
      backgroundColor: p.surfaceInset,
    },
    studioModeBtn: {
      paddingHorizontal: 11,
      paddingVertical: 4,
      borderRadius: 0,
    },
    studioModeBtnActive: {
      backgroundColor: p.accent,
    },
    studioModeBtnText: {
      ...monoMetric,
      color: p.textSoft,
      fontSize: 10.5,
      fontWeight: "700",
    },
    studioModeBtnTextActive: {
      color: p.onAccent,
    },

    compactBody: {
      marginTop: 8,
      gap: 7,
    },
    scoreBigCompact: {
      color: p.accentBright,
      fontFamily: SERIF_FONT,
      fontSize: 28,
      fontWeight: "700",
      lineHeight: 30,
      fontVariant: ["tabular-nums"],
    },
    thematicValCompact: {
      color: p.text,
      fontFamily: SERIF_FONT,
      fontSize: 22,
      fontWeight: "700",
      fontVariant: ["tabular-nums"],
    },
    compactFactsRow: {
      flexDirection: "row",
      alignItems: "center",
    },
    compactFactText: {
      ...monoMetric,
      color: p.textSoft,
      fontSize: 11,
      fontWeight: "600",
    },
    expandFooterBtn: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
      gap: 5,
      paddingVertical: 6,
      borderRadius: 0,
      backgroundColor: p.accentSoft,
      borderWidth: 1,
      borderColor: p.accentBorder,
    },
    expandFooterText: {
      ...monoMetric,
      color: p.accentBright,
      fontSize: 11,
      fontWeight: "700",
      textTransform: "uppercase",
      letterSpacing: 0.4,
    },
    inspectorTitle: {
      color: p.text,
      fontFamily: SERIF_FONT,
      fontSize: 16,
      fontWeight: "600",
    },
    inspectorCoords: {
      ...monoMetric,
      color: p.muted,
      fontSize: 10.5,
      marginTop: 1,
    },
    inspectorScroll: { marginTop: 8 },
    inspectorScrollContent: { gap: 9, paddingBottom: 4 },
    inspectLoadingBox: {
      paddingVertical: 20,
      alignItems: "center",
      gap: 8,
    },
    inspectLoadingText: {
      ...monoMetric,
      color: p.muted,
      fontSize: 11.5,
    },

    inspectErrorCard: {
      marginTop: 10,
      backgroundColor: p.dangerSoft,
      borderColor: p.dangerBorder,
      borderWidth: 1,
      borderRadius: 0,
      padding: 12,
      gap: 6,
    },
    inspectErrorHead: {
      flexDirection: "row",
      alignItems: "center",
      gap: 6,
    },
    inspectErrorTitle: { color: p.dangerText, fontSize: 13, fontWeight: "700" },

    outCard: {
      marginTop: 10,
      backgroundColor: p.amberSoft,
      borderColor: p.amberBorder,
      borderWidth: 1,
      borderRadius: 0,
      padding: 12,
      gap: 6,
    },
    outTitle: { color: p.amber, fontFamily: SERIF_FONT, fontSize: 14, fontWeight: "700" },
    outText: { color: p.textSoft, fontSize: 12, lineHeight: 17.5 },
    outBtn: {
      marginTop: 4,
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
      gap: 6,
      backgroundColor: p.accentSoft,
      borderColor: p.accentBorder,
      borderWidth: 1,
      borderRadius: 0,
      paddingVertical: 8,
    },
    outBtnText: { color: p.accentBright, fontSize: 12, fontWeight: "700" },

    scoreRow: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      gap: 8,
    },
    scoreLine: { flexDirection: "row", alignItems: "baseline", gap: 7, flexShrink: 1 },
    scoreBig: {
      color: p.accentBright,
      fontFamily: SERIF_FONT,
      fontSize: 34,
      fontWeight: "700",
      lineHeight: 36,
      fontVariant: ["tabular-nums"],
    },
    scoreSub: { ...monoMetric, color: p.muted, fontSize: 11, flexShrink: 1 },
    typicalYearsNote: {
      color: p.textSoft,
      fontSize: 12,
      lineHeight: 17,
    },
    prohibitedPill: {
      flexDirection: "row",
      alignItems: "center",
      gap: 6,
      backgroundColor: p.dangerSoft,
      borderColor: p.dangerBorder,
      borderWidth: 1,
      borderRadius: 0,
      paddingHorizontal: 9,
      paddingVertical: 5,
    },
    prohibitedText: { color: p.dangerText, fontWeight: "700", fontSize: 12 },
    legalChip: {
      borderRadius: 0,
      paddingHorizontal: 8,
      paddingVertical: 4,
      maxWidth: "48%",
    },
    legalOk: { backgroundColor: p.accentSoft, borderWidth: 1, borderColor: p.accentBorder },
    legalWarn: { backgroundColor: p.amberSoft, borderWidth: 1, borderColor: p.amberBorder },
    legalBan: { backgroundColor: p.dangerSoft, borderWidth: 1, borderColor: p.dangerBorder },
    legalChipText: {
      ...monoMetric,
      color: p.text,
      fontSize: 10,
      fontWeight: "700",
    },

    // Traffic-light recommendation banner (Web Studio simple-guide-card)
    simpleGuideCard: {
      borderWidth: 1,
      borderLeftWidth: 3,
      borderRadius: 0,
      padding: 10,
      gap: 5,
    },
    simpleGuideOk: {
      backgroundColor: p.accentSoft,
      borderColor: p.accentBorder,
      borderLeftColor: p.accent,
    },
    simpleGuideMid: {
      backgroundColor: p.amberSoft,
      borderColor: p.amberBorder,
      borderLeftColor: p.amber,
    },
    simpleGuideLow: {
      backgroundColor: p.terracottaSoft,
      borderColor: p.terracottaBorder,
      borderLeftColor: p.terracotta,
    },
    simpleGuideBan: {
      backgroundColor: p.dangerSoft,
      borderColor: p.dangerBorder,
      borderLeftColor: p.danger,
    },
    simpleGuideHead: {
      flexDirection: "row",
      alignItems: "center",
      flexWrap: "wrap",
      gap: 7,
    },
    simpleGuideBadge: {
      paddingHorizontal: 6,
      paddingVertical: 2,
      borderRadius: 0,
    },
    simpleGuideBadgeOk: { backgroundColor: p.accent },
    simpleGuideBadgeMid: { backgroundColor: p.amber },
    simpleGuideBadgeLow: { backgroundColor: p.terracotta },
    simpleGuideBadgeBan: { backgroundColor: p.danger },
    simpleGuideBadgeText: {
      ...monoMetric,
      color: "#FFFFFF",
      fontSize: 9,
      fontWeight: "800",
      letterSpacing: 0.6,
    },
    simpleGuideTitle: {
      color: p.text,
      fontFamily: SERIF_FONT,
      fontSize: 14.5,
      fontWeight: "700",
      flexShrink: 1,
    },
    simpleGuideAdvice: {
      color: p.textSoft,
      fontSize: 12,
      lineHeight: 17,
    },
    simpleGuideMeta: {
      ...monoMetric,
      color: p.muted,
      fontSize: 10.5,
      marginTop: 1,
    },

    // Nocturnal frost-risk alert card
    frostAlertCard: {
      borderWidth: 1,
      borderLeftWidth: 3,
      borderRadius: 0,
      padding: 10,
      gap: 4,
    },
    frostAlertHigh: {
      backgroundColor: p.frostHighBg,
      borderColor: p.frostHighBorder,
      borderLeftColor: p.frostHighText,
    },
    frostAlertMod: {
      backgroundColor: p.frostModBg,
      borderColor: p.frostModBorder,
      borderLeftColor: p.frostModText,
    },
    frostAlertHead: {
      flexDirection: "row",
      alignItems: "center",
      gap: 6,
    },
    frostAlertTitle: {
      ...monoMetric,
      fontSize: 11.5,
      fontWeight: "800",
      flex: 1,
    },
    frostAlertDesc: {
      color: p.textSoft,
      fontSize: 11.5,
      lineHeight: 16,
    },

    // 2×2 Architectural Hairline Stat Ledger (Web Studio .stat-grid)
    statLedger: {
      borderWidth: 1,
      borderColor: p.borderStrong,
      backgroundColor: p.surfaceInset,
      borderRadius: 0,
    },
    statLedgerRow: {
      flexDirection: "row",
    },
    statLedgerRowBottom: {
      borderTopWidth: 1,
      borderTopColor: p.border,
    },
    statLedgerCell: {
      flex: 1,
      paddingHorizontal: 10,
      paddingVertical: 8,
      gap: 2,
    },
    statLedgerCellRight: {
      borderRightWidth: 1,
      borderRightColor: p.border,
    },
    statLedgerLabel: {
      ...monoMetric,
      color: p.muted,
      fontSize: 9,
      fontWeight: "700",
      letterSpacing: 0.7,
    },
    statLedgerVal: {
      ...monoMetric,
      color: p.text,
      fontSize: 12,
      fontWeight: "700",
    },

    // Collapsible Technical Accordions
    techAccordion: {
      borderWidth: 1,
      borderColor: p.borderStrong,
      backgroundColor: p.panelSoft,
      borderRadius: 0,
    },
    techAccordionHeader: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      paddingHorizontal: 10,
      paddingVertical: 8,
    },
    techAccordionTitle: {
      ...monoMetric,
      color: p.text,
      fontSize: 11,
      fontWeight: "700",
      textTransform: "uppercase",
      letterSpacing: 0.4,
      flex: 1,
    },
    techAccordionBody: {
      borderTopWidth: 1,
      borderTopColor: p.border,
      paddingHorizontal: 10,
      paddingVertical: 8,
      gap: 5,
    },
    techLine: {
      color: p.textSoft,
      fontSize: 11.5,
      lineHeight: 17,
    },
    techMono: {
      ...monoMetric,
      color: p.text,
      fontWeight: "700",
    },

    humanDisclaimer: {
      borderTopWidth: 1,
      borderColor: p.border,
      paddingTop: 7,
    },
    humanDisclaimerText: {
      color: p.muted,
      fontSize: 10.5,
      lineHeight: 15,
    },

    boostPill: {
      flexDirection: "row",
      alignItems: "center",
      gap: 5,
      alignSelf: "flex-start",
      backgroundColor: p.accentSoft,
      borderColor: p.accentBorder,
      borderWidth: 1,
      borderRadius: 0,
      paddingHorizontal: 8,
      paddingVertical: 3,
    },
    boostPillText: { ...monoMetric, color: p.accentBright, fontSize: 10.5, fontWeight: "700" },

    legendSection: { gap: 4 },
    legendTicksRow: {
      flexDirection: "row",
      justifyContent: "space-between",
    },
    legendTickText: { ...monoMetric, color: p.muted, fontSize: 9.5, fontWeight: "600" },

    saveSetalBtn: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
      gap: 7,
      backgroundColor: p.accentSoft,
      borderColor: p.accentBorder,
      borderWidth: 1,
      borderRadius: 0,
      paddingVertical: 9,
    },
    saveSetalText: { color: p.accentBright, fontWeight: "700", fontSize: 12.5 },

    limitBox: {
      backgroundColor: p.infoSoft,
      borderColor: p.infoBorder,
      borderWidth: 1,
      borderRadius: 0,
      padding: 10,
      gap: 4,
    },
    limitHead: { flexDirection: "row", alignItems: "center", gap: 6 },
    limitTitle: { color: p.info, fontSize: 12, fontWeight: "700", flex: 1 },
    limitDesc: { color: p.textSoft, fontSize: 11.5, lineHeight: 16.5 },

    breakdownList: { gap: 7 },
    factorRow: { gap: 3 },
    factorName: { color: p.textSoft, fontSize: 11.5, flex: 1 },
    factorVal: { ...monoMetric, fontSize: 11, fontWeight: "700" },
    factorBarTrack: {
      height: 5,
      borderRadius: 0,
      backgroundColor: p.trackBg,
      overflow: "hidden",
    },
    factorBarFill: { height: "100%", borderRadius: 0 },

    prohibitedNote: {
      backgroundColor: p.dangerSoft,
      borderColor: p.dangerBorder,
      borderWidth: 1,
      borderRadius: 0,
      padding: 10,
      gap: 3,
    },
    prohibitedNoteTitle: { color: p.dangerText, fontSize: 12, fontWeight: "700" },
    prohibitedNoteText: { color: p.textSoft, fontSize: 11.5, lineHeight: 16 },

    // Legal cards (Regulated & Wallet-Verified)
    cotoCard: {
      backgroundColor: p.amberSoft,
      borderColor: p.amberBorder,
      borderWidth: 1,
      borderLeftWidth: 3,
      borderLeftColor: p.amber,
      borderRadius: 0,
      padding: 10,
      gap: 7,
    },
    cotoCardVerified: {
      backgroundColor: p.accentSoft,
      borderColor: p.accentBorder,
      borderWidth: 1,
      borderLeftWidth: 3,
      borderLeftColor: p.accent,
      borderRadius: 0,
      padding: 10,
      gap: 6,
    },
    cotoVerifiedPillRow: {
      flexDirection: "row",
      alignItems: "center",
    },
    cotoVerifiedBadge: {
      flexDirection: "row",
      alignItems: "center",
      gap: 5,
      backgroundColor: p.accent,
      paddingHorizontal: 7,
      paddingVertical: 2.5,
      borderRadius: 0,
    },
    cotoVerifiedBadgeText: {
      ...monoMetric,
      color: p.onAccent,
      fontSize: 9.5,
      fontWeight: "800",
      letterSpacing: 0.5,
    },
    cotoVerifiedTitle: {
      color: p.text,
      fontFamily: SERIF_FONT,
      fontSize: 14,
      fontWeight: "700",
    },
    cotoVerifiedMeta: {
      ...monoMetric,
      color: p.textSoft,
      fontSize: 11,
      lineHeight: 16,
    },
    cotoCardHead: { flexDirection: "row", alignItems: "center", gap: 6 },
    cotoCardTitle: { color: p.amber, fontSize: 12.5, fontWeight: "700", flex: 1 },
    cotoCardDesc: { color: p.textSoft, fontSize: 11.5, lineHeight: 16.5 },
    cotoActionRow: {
      flexDirection: "row",
      alignItems: "center",
      gap: 6,
      marginTop: 2,
    },
    cotoAskBtn: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
      gap: 6,
      backgroundColor: p.moss,
      borderColor: p.accentBorder,
      borderWidth: 1,
      borderRadius: 0,
      paddingVertical: 8,
      paddingHorizontal: 8,
    },
    cotoAskBtnText: { color: p.onAccent, fontSize: 11.5, fontWeight: "700" },
    cotoBuyBtn: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
      gap: 8,
      backgroundColor: p.moss,
      borderColor: p.accentBorder,
      borderWidth: 1,
      borderRadius: 0,
      minHeight: 44,
      paddingVertical: 10,
      paddingHorizontal: 10,
      marginTop: 4,
    },
    cotoBuyBtnText: { color: p.onAccent, fontSize: 14, fontWeight: "700", textAlign: "center", flexShrink: 1 },
    cotoSecondaryBtn: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
      gap: 5,
      backgroundColor: p.panelSoft,
      borderColor: p.borderStrong,
      borderWidth: 1,
      borderRadius: 0,
      paddingVertical: 8,
      paddingHorizontal: 10,
    },
    cotoSecondaryBtnText: { color: p.accentBright, fontSize: 11.5, fontWeight: "700" },

    // Thematic layer hero
    thematicHeroCard: {
      backgroundColor: p.panelSoft,
      borderColor: p.borderStrong,
      borderWidth: 1,
      borderRadius: 0,
      padding: 11,
      gap: 5,
    },
    thematicKicker: {
      ...monoMetric,
      color: p.muted,
      fontSize: 10,
      fontWeight: "700",
      textTransform: "uppercase",
      letterSpacing: 0.7,
    },
    thematicValRow: {
      flexDirection: "row",
      alignItems: "center",
      flexWrap: "wrap",
      gap: 8,
    },
    thematicVal: {
      color: p.text,
      fontFamily: SERIF_FONT,
      fontSize: 24,
      fontWeight: "700",
      fontVariant: ["tabular-nums"],
    },
    thematicBadge: {
      borderRadius: 0,
      paddingHorizontal: 8,
      paddingVertical: 3,
      borderWidth: 1,
    },
    badgeOk: { backgroundColor: p.accentSoft, borderColor: p.accentBorder },
    badgeWarn: { backgroundColor: p.amberSoft, borderColor: p.amberBorder },
    badgeDanger: { backgroundColor: p.dangerSoft, borderColor: p.dangerBorder },
    badgeCold: { backgroundColor: p.infoSoft, borderColor: p.infoBorder },
    thematicBadgeText: { ...monoMetric, color: p.text, fontSize: 10.5, fontWeight: "700" },
    thematicDetail: { color: p.textSoft, fontSize: 11.5, lineHeight: 16.5 },

    thematicLegendCard: {
      backgroundColor: p.surfaceInset,
      borderColor: p.border,
      borderWidth: 1,
      borderRadius: 0,
      padding: 10,
      gap: 6,
    },
    thematicExplain: { color: p.muted, fontSize: 11, lineHeight: 15.5 },
    swatchRow: { flexDirection: "row", alignItems: "center", gap: 8 },
    swatchDot: { width: 10, height: 10, borderRadius: 0 },
    swatchLabel: { color: p.textSoft, fontSize: 11.5, flex: 1 },

    // Shared modals (sharp architectural cards)
    modalBackdrop: {
      flex: 1,
      backgroundColor: p.backdrop,
      justifyContent: "center",
      padding: 18,
    },
    modalCard: {
      backgroundColor: p.panel,
      borderRadius: 0,
      borderWidth: 1,
      borderColor: p.borderStrong,
      padding: 16,
      ...archShadow,
    },
    filterSheetCard: {
      backgroundColor: p.panel,
      borderTopLeftRadius: 0,
      borderTopRightRadius: 0,
      borderTopWidth: 1,
      borderLeftWidth: 1,
      borderRightWidth: 1,
      borderColor: p.borderStrong,
      paddingHorizontal: 16,
      paddingTop: 10,
      paddingBottom: 20,
      maxHeight: "86%",
    },
    modalHeaderRow: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      marginBottom: 12,
    },
    modalTitle: {
      color: p.text,
      fontFamily: SERIF_FONT,
      fontSize: 18,
      fontWeight: "600",
    },
    modalEyebrow: {
      ...monoMetric,
      color: p.muted,
      fontSize: 10,
      fontWeight: "700",
      letterSpacing: 0.9,
      marginBottom: 8,
    },
    modalRow: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      paddingVertical: 10,
      paddingHorizontal: 10,
      borderRadius: 0,
    },
    modalRowActive: { backgroundColor: p.accentSoft },
    modalRowPinkActive: { backgroundColor: p.pinkSoft },
    modalRowText: { color: p.text, fontSize: 13.5 },
    modalRowSub: { color: p.muted, fontSize: 11, marginTop: 1 },

    // Filter modal internals
    filterScroll: { flexGrow: 0 },
    filterScrollContent: { paddingBottom: 14 },
    chipGrid: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
    gridChip: {
      width: "48.8%",
      backgroundColor: p.panelSoft,
      borderColor: p.borderStrong,
      borderWidth: 1,
      borderRadius: 0,
      paddingVertical: 9,
      paddingHorizontal: 10,
      alignItems: "center",
    },
    gridChipActive: {
      backgroundColor: p.accentSoft,
      borderColor: p.accentBorder,
    },
    gridChipText: { color: p.textSoft, fontSize: 12.5, fontWeight: "600" },
    gridChipTextActive: { color: p.accentBright, fontWeight: "700" },

    rowChipsWrap: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
    segChip: {
      backgroundColor: p.panelSoft,
      borderColor: p.borderStrong,
      borderWidth: 1,
      borderRadius: 0,
      paddingHorizontal: 11,
      paddingVertical: 8,
    },
    segChipActive: {
      backgroundColor: p.accentSoft,
      borderColor: p.accentBorder,
    },
    segChipText: { color: p.textSoft, fontSize: 12, fontWeight: "600" },
    segChipTextActive: { color: p.accentBright, fontWeight: "700" },

    listGroup: {
      backgroundColor: p.panelSoft,
      borderColor: p.borderStrong,
      borderWidth: 1,
      borderRadius: 0,
      padding: 3,
    },

    solarStepperBox: {
      marginTop: 10,
      backgroundColor: p.amberSoft,
      borderColor: p.amberBorder,
      borderWidth: 1,
      borderRadius: 0,
      padding: 11,
      gap: 10,
    },
    solarLabel: { color: p.amber, fontSize: 12.5, fontWeight: "700" },
    solarSub: { color: p.muted, fontSize: 11, marginTop: 1 },
    solarValue: { ...monoMetric, color: p.text, fontSize: 17, fontWeight: "800" },
    solarControlsRow: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      gap: 6,
    },
    solarPresetBtn: {
      flex: 1,
      alignItems: "center",
      paddingVertical: 6,
      borderRadius: 0,
      backgroundColor: p.panelSoft,
      borderWidth: 1,
      borderColor: p.borderStrong,
    },
    solarPresetBtnActive: {
      backgroundColor: p.amberSoft,
      borderColor: p.amberBorder,
    },
    solarPresetText: { ...monoMetric, color: p.textSoft, fontSize: 11.5, fontWeight: "600" },
    solarPresetTextActive: { color: p.amber, fontWeight: "700" },

    quickDateRow: { flexDirection: "row", gap: 5 },
    quickDateChip: {
      flex: 1,
      alignItems: "center",
      paddingVertical: 7,
      borderRadius: 0,
      backgroundColor: p.panelSoft,
      borderWidth: 1,
      borderColor: p.borderStrong,
    },
    quickDateChipActive: {
      backgroundColor: p.accentSoft,
      borderColor: p.accentBorder,
    },
    quickDateText: { ...monoMetric, color: p.textSoft, fontSize: 11.5, fontWeight: "600" },
    quickDateTextActive: { color: p.accentBright, fontWeight: "700" },

    switchRowCard: {
      marginTop: 14,
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      gap: 12,
      backgroundColor: p.panelSoft,
      borderColor: p.borderStrong,
      borderWidth: 1,
      borderRadius: 0,
      paddingHorizontal: 12,
      paddingVertical: 10,
    },
    switchTitle: { color: p.text, fontSize: 13, fontWeight: "600" },
    switchSub: { color: p.muted, fontSize: 11, marginTop: 2 },

    applyFiltersBtn: {
      marginTop: 10,
      backgroundColor: p.moss,
      borderColor: p.accentBorder,
      borderWidth: 1,
      borderRadius: 0,
      paddingVertical: 12,
      alignItems: "center",
    },
    applyFiltersBtnText: { color: p.onAccent, fontSize: 13.5, fontWeight: "700" },

    // Forecast & Top 5 sheet
    fcCard: {
      backgroundColor: p.panelSoft,
      borderColor: p.borderStrong,
      borderWidth: 1,
      borderRadius: 0,
      padding: 11,
      gap: 8,
    },
    fcSectionTitle: {
      color: p.text,
      fontFamily: SERIF_FONT,
      fontSize: 14,
      fontWeight: "600",
    },
    fcTrendText: { ...monoMetric, color: p.accentBright, fontSize: 11, fontWeight: "700" },
    fcPeakRow: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      gap: 8,
    },
    fcPeakText: { ...monoMetric, color: p.textSoft, fontSize: 11, flex: 1 },
    fcJumpDayBtn: {
      backgroundColor: p.accentSoft,
      borderColor: p.accentBorder,
      borderWidth: 1,
      borderRadius: 0,
      paddingHorizontal: 9,
      paddingVertical: 4,
    },
    fcJumpDayText: { ...monoMetric, color: p.accentBright, fontSize: 10.5, fontWeight: "700" },
    fcChartWrap: {
      backgroundColor: p.surfaceInset,
      borderRadius: 0,
      paddingHorizontal: 6,
      paddingTop: 4,
      paddingBottom: 8,
      borderWidth: 1,
      borderColor: p.border,
    },
    fcAxisRow: {
      flexDirection: "row",
      justifyContent: "space-between",
      paddingHorizontal: 22,
      marginTop: -2,
    },
    fcAxisLabel: { ...monoMetric, color: p.muted, fontSize: 9.5 },
    fcLegendRow: {
      flexDirection: "row",
      alignItems: "center",
      gap: 14,
      marginTop: 6,
      paddingHorizontal: 10,
    },
    fcLegItem: { flexDirection: "row", alignItems: "center", gap: 5 },
    fcLegLine: { width: 12, height: 2.5, borderRadius: 0 },
    fcLegBar: { width: 8, height: 8, borderRadius: 0 },
    fcLegText: { color: p.muted, fontSize: 10.5 },
    fcEmptyBox: {
      paddingVertical: 16,
      alignItems: "center",
      gap: 6,
    },
    fcEmptyText: { color: p.muted, fontSize: 12, textAlign: "center" },

    impCard: {
      backgroundColor: p.panelSoft,
      borderColor: p.borderStrong,
      borderWidth: 1,
      borderRadius: 0,
      padding: 11,
      gap: 8,
    },
    haloLegendPill: {
      flexDirection: "row",
      alignItems: "center",
      gap: 5,
      backgroundColor: p.infoSoft,
      borderColor: p.infoBorder,
      borderWidth: 1,
      borderRadius: 0,
      paddingHorizontal: 7,
      paddingVertical: 3,
    },
    haloLegendDot: { width: 6, height: 6, borderRadius: 0, backgroundColor: p.info },
    haloLegendText: { ...monoMetric, color: p.info, fontSize: 10, fontWeight: "700" },
    impRowBtn: {
      flexDirection: "row",
      alignItems: "center",
      gap: 8,
      backgroundColor: p.surfaceInset,
      borderColor: p.border,
      borderWidth: 1,
      borderRadius: 0,
      paddingHorizontal: 10,
      paddingVertical: 9,
    },
    impRowTitle: { ...monoMetric, color: p.text, fontSize: 12, fontWeight: "700" },
    impRowCoords: { color: p.muted, fontWeight: "400", fontSize: 10.5 },
    impRowSub: { ...monoMetric, color: p.textSoft, fontSize: 11, marginTop: 2 },
    impDeltaBadge: {
      backgroundColor: p.infoSoft,
      borderColor: p.infoBorder,
      borderWidth: 1,
      borderRadius: 0,
      paddingHorizontal: 7,
      paddingVertical: 4,
    },
    impDeltaText: { ...monoMetric, color: p.info, fontSize: 10.5, fontWeight: "700" },

    // Finger-draw favorite zone flow
    drawOverlay: {
      position: "absolute",
      top: 0,
      right: 0,
      bottom: 0,
      left: 0,
      zIndex: 12,
      backgroundColor: "rgba(236, 72, 153, 0.04)",
    },
    closedDayBanner: {
      position: "absolute",
      top: 58,
      left: 62,
      right: 62,
      zIndex: 24,
      gap: 10,
      backgroundColor: p.panel,
      borderColor: p.danger,
      borderWidth: 1,
      borderLeftWidth: 4,
      padding: 12,
      ...archShadow,
    },
    closedDayText: { color: p.text, fontSize: 15, lineHeight: 21 },
    closedDayBtn: {
      alignSelf: "flex-start",
      minHeight: 44,
      justifyContent: "center",
      paddingHorizontal: 14,
      backgroundColor: p.text,
    },
    closedDayBtnText: { color: p.panel, fontSize: 15, fontWeight: "700" },
    drawBanner: {
      position: "absolute",
      top: 58,
      left: 10,
      right: 10,
      zIndex: 25,
      flexDirection: "row",
      alignItems: "center",
      gap: 10,
      backgroundColor: p.panel,
      borderColor: p.pinkBorder,
      borderWidth: 1,
      borderRadius: 0,
      paddingHorizontal: 12,
      paddingVertical: 10,
      ...archShadow,
    },
    drawBannerTitle: { color: p.pinkBright, fontFamily: SERIF_FONT, fontSize: 14.5, fontWeight: "700" },
    drawBannerSub: { color: p.textSoft, fontSize: 11.5, marginTop: 2, lineHeight: 16 },
    drawCancelBtn: {
      paddingHorizontal: 10,
      paddingVertical: 6,
      borderRadius: 0,
      backgroundColor: p.panelSoft,
      borderWidth: 1,
      borderColor: p.borderStrong,
    },
    drawCancelText: { color: p.text, fontSize: 12, fontWeight: "600" },
    drawBottomSheet: {
      position: "absolute",
      left: 10,
      right: 10,
      bottom: 14,
      zIndex: 25,
      backgroundColor: p.panel,
      borderColor: p.pinkBorder,
      borderWidth: 1,
      borderRadius: 0,
      padding: 14,
      gap: 11,
      ...archShadow,
    },
    drawActionRow: {
      flexDirection: "row",
      alignItems: "center",
      gap: 8,
    },
    drawSecondaryBtn: {
      flex: 1,
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
      gap: 6,
      paddingVertical: 11,
      borderRadius: 0,
      backgroundColor: p.panelSoft,
      borderWidth: 1,
      borderColor: p.borderStrong,
    },
    drawSecondaryText: { color: p.text, fontSize: 13, fontWeight: "600" },

    // Collapsible bottom +10d projection dock sheet + interactive 10-day scrub bar
    forecastDockSheet: {
      position: "absolute",
      left: 10,
      right: 10,
      bottom: 14,
      zIndex: 16,
      backgroundColor: p.panel,
      borderWidth: 1,
      borderColor: p.borderStrong,
      borderRadius: 0,
      paddingHorizontal: 13,
      paddingTop: 7,
      paddingBottom: 12,
      ...archShadow,
    },
    scrubWrap: {
      marginTop: 8,
      marginBottom: 8,
      gap: 6,
    },
    scrubHeaderRow: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
    },
    scrubDayLabel: {
      ...monoMetric,
      color: p.text,
      fontSize: 12,
      fontWeight: "700",
    },
    scrubPctPill: {
      backgroundColor: p.accentSoft,
      borderWidth: 1,
      borderColor: p.accentBorder,
      borderRadius: 0,
      paddingHorizontal: 8,
      paddingVertical: 2,
    },
    scrubPctText: {
      ...monoMetric,
      color: p.accentBright,
      fontSize: 11.5,
      fontWeight: "800",
    },
    scrubTrackTouch: {
      height: 30,
      justifyContent: "center",
      position: "relative",
    },
    scrubTrackBg: {
      height: 6,
      borderRadius: 0,
      backgroundColor: p.trackBg,
      overflow: "hidden",
    },
    scrubTrackFill: {
      height: "100%",
      borderRadius: 0,
      backgroundColor: p.info,
    },
    scrubTicksRow: {
      position: "absolute",
      left: 6,
      right: 6,
      flexDirection: "row",
      justifyContent: "space-between",
      alignItems: "center",
    },
    scrubTickDot: {
      width: 3,
      height: 3,
      borderRadius: 0,
      backgroundColor: p.muted,
    },
    scrubTickDotActive: {
      backgroundColor: p.onAccent,
    },
    scrubThumb: {
      position: "absolute",
      width: 18,
      height: 18,
      borderRadius: 0,
      backgroundColor: p.terracotta,
      borderWidth: 2,
      borderColor: p.panel,
      top: 6,
      elevation: 4,
    },
    scrubAxisRow: {
      flexDirection: "row",
      justifyContent: "space-between",
    },
    forecastScroll: {
      marginTop: 6,
    },
    namingSheetModal: {
      backgroundColor: p.panel,
      borderTopLeftRadius: 0,
      borderTopRightRadius: 0,
      borderTopWidth: 1,
      borderColor: p.pinkBorder,
      paddingHorizontal: 16,
      paddingBottom: 22,
    },
    miniCalHeader: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
    },
    miniCalNavBtn: {
      width: 34,
      height: 32,
      borderRadius: 0,
      backgroundColor: p.panelSoft,
      borderWidth: 1,
      borderColor: p.borderStrong,
      alignItems: "center",
      justifyContent: "center",
    },
    miniCalTitle: {
      color: p.text,
      fontFamily: SERIF_FONT,
      fontSize: 16,
      fontWeight: "600",
    },
    miniDowRow: {
      flexDirection: "row",
      gap: 4,
    },
    miniDowText: {
      ...monoMetric,
      flex: 1,
      textAlign: "center",
      color: p.muted,
      fontSize: 10.5,
      fontWeight: "700",
    },
    miniWeekRow: {
      flexDirection: "row",
      gap: 4,
    },
    miniDayEmpty: {
      flex: 1,
      height: 36,
    },
    miniDayCell: {
      flex: 1,
      height: 36,
      borderRadius: 0,
      alignItems: "center",
      justifyContent: "center",
      backgroundColor: p.panelSoft,
      borderWidth: 1,
      borderColor: p.border,
    },
    miniDayLiveWin: {
      borderColor: p.infoBorder,
    },
    miniDayToday: {
      borderColor: p.accentBright,
      borderWidth: 1.5,
    },
    miniDaySelected: {
      backgroundColor: p.accent,
      borderColor: p.accentBright,
    },
    miniDayNum: {
      ...monoMetric,
      color: p.text,
      fontSize: 12.5,
      fontWeight: "600",
    },
    miniDayNumSelected: {
      color: p.onAccent,
      fontWeight: "800",
    },
    miniCalHint: {
      color: p.muted,
      fontSize: 11.5,
      lineHeight: 16,
      textAlign: "center",
    },
    shapeSwitchRow: {
      flexDirection: "row",
      gap: 6,
    },
    shapeModeChip: {
      flex: 1,
      alignItems: "center",
      paddingVertical: 7,
      borderRadius: 0,
      backgroundColor: p.panelSoft,
      borderWidth: 1,
      borderColor: p.borderStrong,
    },
    shapeModeChipActive: {
      backgroundColor: p.pinkSoft,
      borderColor: p.pinkBorder,
    },
    shapeModeText: {
      color: p.textSoft,
      fontSize: 12,
      fontWeight: "600",
    },
    shapeModeTextActive: {
      color: p.pinkBright,
      fontWeight: "700",
    },
    sheetTitleWithPlan: {
      flexDirection: "row",
      alignItems: "center",
      gap: 8,
    },
    darkPlanPill: {
      paddingHorizontal: 7,
      paddingVertical: 2,
      borderRadius: 0,
      backgroundColor: p.accentSoft,
      borderWidth: 1,
      borderColor: p.accentBorder,
    },
    darkPlanPillFree: {
      backgroundColor: p.surfaceInset,
      borderColor: p.borderStrong,
    },
    darkPlanPillText: {
      ...monoMetric,
      color: p.accentBright,
      fontSize: 10,
      fontWeight: "700",
    },
    darkPlanPillTextFree: {
      color: p.textSoft,
    },
    proUnlockBanner: {
      flexDirection: "row",
      alignItems: "center",
      gap: 10,
      backgroundColor: p.amberSoft,
      borderWidth: 1,
      borderColor: p.amberBorder,
      borderRadius: 0,
      paddingHorizontal: 11,
      paddingVertical: 9,
      marginBottom: 8,
    },
    proUnlockTitle: {
      color: p.amber,
      fontSize: 12.5,
      fontWeight: "700",
    },
    proUnlockSub: {
      color: p.textSoft,
      fontSize: 11,
      lineHeight: 15,
      marginTop: 1,
    },
    modalRowLocked: {
      opacity: 0.72,
    },
    rowProLockTag: {
      flexDirection: "row",
      alignItems: "center",
      gap: 4,
      paddingHorizontal: 6,
      paddingVertical: 2,
      borderRadius: 0,
      backgroundColor: p.amberSoft,
      borderWidth: 1,
      borderColor: p.amberBorder,
    },
    rowProLockText: {
      ...monoMetric,
      color: p.amber,
      fontSize: 10,
      fontWeight: "700",
    },
    miniDayHistFree: {
      borderColor: p.infoBorder,
    },
    freeForecastBox: {
      marginTop: 10,
      gap: 10,
      paddingBottom: 2,
    },
    freeForecastRow: {
      flexDirection: "row",
      alignItems: "flex-start",
      gap: 10,
      backgroundColor: p.amberSoft,
      borderWidth: 1,
      borderColor: p.amberBorder,
      borderRadius: 0,
      padding: 10,
    },
    freeForecastLockIcon: {
      width: 32,
      height: 32,
      borderRadius: 0,
      backgroundColor: p.panelSoft,
      borderWidth: 1,
      borderColor: p.amberBorder,
      alignItems: "center",
      justifyContent: "center",
    },
    freeForecastCta: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
      gap: 7,
      backgroundColor: p.accent,
      borderRadius: 0,
      paddingVertical: 11,
    },
    freeForecastCtaText: {
      color: p.onAccent,
      fontSize: 12.5,
      fontWeight: "800",
    },
  });
};
