export type SpeciesId = "edulis" | "pinophilus" | "aereus" | "reticulatus" | "niscalo" | "cardo";

export type SpeciesGroup = "boletus" | "otras_setas";

export type SpeciesGuild = "ectomycorrhizal_mixed" | "ectomycorrhizal_pine" | "grassland_eryngium";

export interface SpeciesOption {
  id: SpeciesId;
  name: string;
  shortName: string;
  shortCode: string;
  scientificName: string;
  commonName: string;
  group: SpeciesGroup;
  guild: SpeciesGuild;
  seasonLabel: string;
  validationStage: "modelo_validado" | "modelo_ecologico";
  minCapCm: number;
  legalNote?: string;
}

export type StudioThemeMode = "light" | "dark";

export interface NightFrostRiskInfo {
  level: "alto" | "moderado" | "bajo" | string;
  label: string;
  temp_min_c: number;
  valley_inversion?: boolean;
}

export interface FactorBreakdownTier {
  level: number;
  tier: string;
}

export type ScenarioId =
  | "live"
  | "climatology"
  | "climatology_2y"
  | "climatology_5y"
  | "climatology_10y"
  | "autumn_bloom"
  | "dry_spell";

export type BaseZoneId =
  | "guadarrama_lozoya"
  | "alto_guadarrama"
  | "sierra_rincon"
  | "sierra_oeste"
  | "soria_pinar_grande"
  | "soria_urbion"
  | "segovia_montes"
  | "avila_gredos"
  | "cantalojas_galve"
  | "burgos_pinares"
  | "rioja_cameros";

export type OverlayLayerId =
  | "suitability"
  | "static_habitat"
  | "soil_moisture"
  | "twi"
  | "soil_temp"
  | "solar"
  | "sun_instant"
  | "legal";

export type BasemapId = "satellite_pro" | "pnoa_clean" | "opentopo" | "hillshade";

export interface CustomZone {
  id: string;
  name: string;
  center_lon: number;
  center_lat: number;
  radius_km: number;
  base_zone_id: BaseZoneId;
  shape?: "circle" | "polygon";
  polygon?: Array<[number, number]>;
  created_at?: string;
}

export type PlanTierId = "free" | "pro" | "pro_plus" | "professional";

export interface PlanTierInfo {
  tier: PlanTierId;
  shortLabel: string;
  subtitle?: string;
  canUseRecolector: boolean;
  canDownloadOffline: boolean;
}

export function getPlanTier(planName?: string | null): PlanTierInfo {
  const raw = String(planName || "").trim().toLowerCase();
  if (!raw || raw.includes("explorer") || raw === "free" || raw.includes("gratis") || raw.includes("básico")) {
    return {
      tier: "free",
      shortLabel: "Gratis",
      canUseRecolector: false,
      canDownloadOffline: false,
    };
  }
  if (raw.includes("profesional") || raw.includes("guía") || raw.includes("guia")) {
    return {
      tier: "professional",
      shortLabel: "Profesional",
      canUseRecolector: true,
      canDownloadOffline: true,
    };
  }
  if (raw.includes("pro+") || raw.includes("avanzado")) {
    return {
      tier: "pro_plus",
      shortLabel: "Pro+",
      subtitle: "Pro (beta)",
      canUseRecolector: true,
      canDownloadOffline: true,
    };
  }
  return {
    tier: "pro",
    shortLabel: "Pro",
    canUseRecolector: true,
    canDownloadOffline: true,
  };
}

export interface PermitRecord {
  id: string;
  coto_name: string;
  municipality?: string;
  holder_name?: string;
  code: string;
  valid_from?: string;
  valid_to?: string;
  daily_quota_kg?: number | null;
  notes?: string;
  is_demo?: boolean;
  has_document?: boolean;
  document_url?: string;
  document_mime?: string;
  document_ext?: string;
  /** Cuándo se subió: cambia si se cambia el PDF */
  document_at?: string;
}

export interface VisionCandidate {
  species: string;
  common_name?: string;
  confidence_pct: number;
}

export interface VisionImageRecord {
  id: string;
  created_at: string;
  image_url: string;
  model_name?: string;
  model_version?: string;
  top_candidates: VisionCandidate[];
}

export interface AccountUser {
  signed_in: boolean;
  name: string;
  email: string;
  avatar_id: string;
  avatar_url?: string;
  favorite_zone: string;
  favorite_species: SpeciesId;
  plan?: string;
}

export interface PrivateModelSummary {
  model_version: string;
  calibration_status: string;
  radius_m: number;
  active_niche_days: number;
  total_pins: number;
  found_count: number;
  empty_count: number;
}

export interface AvatarCatalogItem {
  id: string;
  url: string;
  label: string;
  tagline?: string;
}

export interface AccountPayload {
  user: AccountUser;
  avatars?: AvatarCatalogItem[];
  custom_zones: CustomZone[];
  private_model: PrivateModelSummary;
  permits?: PermitRecord[];
  vision_images?: VisionImageRecord[];
}

export interface FindingRecord {
  id: string;
  species: SpeciesId;
  lon: number;
  lat: number;
  date: string;
  found: boolean;
  /** A place marked with «Guardar setal»: it does not say that mushrooms were found. */
  spot?: boolean;
  notes?: string;
  kg?: number | null;
}

export interface InspectResponse {
  in_bounds: boolean;
  lon: number;
  lat: number;
  utm_x?: number;
  utm_y?: number;
  species?: SpeciesId | string;
  species_name?: string;
  species_label?: string | null;
  date?: string;
  weather_source?: string;
  weather_source_label?: string;
  weather_mode?: string;
  zone_id?: string;
  zone_name?: string;
  nearest_zone?: string;
  nearest_zone_id?: string;
  distance_km?: number;
  /** Dentro del recuadro de la comarca, pero donde los mapas no llegan */
  edge_without_data?: boolean;
  message?: string;
  pilot_center?: [number, number];
  scores?: {
    final_suitability_pct: number;
    static_habitat_pct: number;
    dynamic_fruiting_pct: number;
    findings_boost_pct?: number;
    limiting_factor?: string;
    breakdown_pct?: Record<string, number | FactorBreakdownTier> | null;
    habitat_breakdown_pct?: Record<string, number | FactorBreakdownTier> | null;
    fruiting_breakdown_pct?: Record<string, number | FactorBreakdownTier> | null;
    /** Solo con el tiempo habitual: años recientes con condiciones óptimas por esas fechas */
    good_years?: number;
    n_years?: number;
  };
  terrain?: {
    elevation_m: number;
    slope_deg: number;
    aspect_deg: number;
    twi: number;
    solar_daily_kwh?: number;
    instant_sun_illum?: number;
    sun_elev_deg?: number;
    sun_az_deg?: number;
  };
  ecology?: {
    host_id?: number;
    host_label: string;
    open_habitat_id?: number;
    open_habitat_label?: string;
    canopy_pct?: number;
    fcc_pct?: number;
    soil_ph: number;
    soil_sand_pct?: number;
  };
  microclimate?: {
    soil_temp_c: number;
    air_temp_min_c?: number | null;
    night_frost_risk?: NightFrostRiskInfo | string | null;
    api_mm?: number | null;
    precip_25d_mm?: number | null;
    soil_moisture_m3m3: number;
    effective_wind_kmh?: number | null;
    solar_daily_kwh_m2?: number;
    sun_instant_lit?: boolean;
  };
  legal?: {
    zone_id: number; // 0 = prohibido, 1 = regulado, 2 = libre
    label: string;
    municipality?: string;
    notes?: string;
    permit_url?: string;
    /** Texto del botón que abre `permit_url`. Sin él no hay botón: no se sabe dónde se saca */
    permit_button?: string;
    /** Solo si se vende por internet y el día no ha pasado */
    permit_plan?: PermitPlan;
    permit_note?: string;
    permit_tokens?: string[];
    autumn_only?: boolean;
    /** Lunes o martes en La Rioja: ese día no se puede, otros sí */
    closed_day?: boolean;
    next_open?: string;
    species_legal_note?: string;
    private_pasture_notice?: string;
  };
  /** Incendio forestal reciente en este punto (2025–2026) */
  fire?: {
    year: number;
    severe: boolean;
    label: string;
    note: string;
  };
  /** Gente que cabe esperar: estimación aparte del porcentaje. No llega en zonas prohibidas ni quemadas */
  crowd?: { level: "baja" | "media" | "alta"; label: string; detail: string; note: string; walk_min: number };
  personal_boost?: {
    active: boolean;
    delta_pct?: number;
  };
  // Optional top-level aliases for flat inspector bindings
  night_frost_risk?: NightFrostRiskInfo | string | boolean | null;
  night_frost_label?: string | null;
  air_temp_min_c?: number | null;
  soil_temp_c?: number | null;
  soil_moisture_pct?: number | null;
  precip_25d_mm?: number | null;
  rain_25d_mm?: number | null;
  breakdown_pct?: Record<string, number | FactorBreakdownTier> | null;
  habitat_breakdown_pct?: Record<string, number | FactorBreakdownTier> | null;
  fruiting_breakdown_pct?: Record<string, number | FactorBreakdownTier> | null;
  aspect_deg?: number | null;
  slope_deg?: number | null;
  elevation_m?: number | null;
  soil_ph?: number | null;
  host_label?: string | null;
}

export interface ForecastDay {
  date: string;
  day_offset: number;
  max_suitability_pct: number;
  mean_suitability_pct: number;
  point_suitability_pct?: number;
  precip_mm?: number;
  closed?: boolean;
}

export interface ForecastResponse {
  zone_id?: string;
  zone_name?: string;
  point_prohibited?: boolean;
  days: ForecastDay[];
}

export interface ImprovingSector {
  lon: number;
  lat: number;
  elev_m: number;
  zone_id?: string;
  today_pct: number;
  future_peak_pct: number;
  delta_pct: number;
  peak_date?: string;
}

export interface ImprovingSectorsResponse {
  zone_id?: string;
  zone_name?: string;
  sectors: ImprovingSector[];
}

export interface SummaryResponse {
  zone_id?: string;
  zone_name?: string;
  pilot_name?: string;
  weather_source?: string;
  mean_precip_25d_mm: number;
  stats: {
    max_suitability_pct: number;
    mean_suitability_pct: number;
    optimal_harvestable_ha: number;
    mean_soil_temp_c: number;
    mean_soil_moisture: number;
  };
  top_sectors: Array<{
    lon: number;
    lat: number;
    elev_m: number;
    point_suitability_pct?: number;
    mean_suitability_pct: number;
  }>;
}

export interface ZoneMeta {
  id: BaseZoneId;
  name: string;
  shortName: string;
  center: [number, number];
  inspectCenter?: [number, number];
  zoom: number;
  pitch: number;
  bearing: number;
}

export const BASE_ZONES: ZoneMeta[] = [
  {
    id: "guadarrama_lozoya",
    name: "Valle del Lozoya – Morcuera",
    shortName: "Lozoya–Morcuera",
    center: [-3.82, 40.88],
    zoom: 11.4,
    pitch: 56,
    bearing: -18,
  },
  {
    id: "alto_guadarrama",
    name: "Alto Guadarrama (Navacerrada)",
    shortName: "Alto Guadarrama",
    center: [-4.03, 40.79],
    inspectCenter: [-4.035, 40.752],
    zoom: 11.5,
    pitch: 56,
    bearing: -15,
  },
  {
    id: "sierra_rincon",
    name: "Sierra del Rincón (Montejo)",
    shortName: "Sierra del Rincón",
    center: [-3.49, 41.05],
    zoom: 11.5,
    pitch: 55,
    bearing: -12,
  },
  {
    id: "sierra_oeste",
    name: "Sierra Oeste (Cenicientos)",
    shortName: "Sierra Oeste",
    center: [-4.45, 40.29],
    zoom: 11.5,
    pitch: 54,
    bearing: -10,
  },
  {
    id: "soria_pinar_grande",
    name: "Pinar Grande y Navaleno (Soria)",
    shortName: "Pinar Grande (Soria)",
    center: [-2.97, 41.84],
    zoom: 11.2,
    pitch: 55,
    bearing: -14,
  },
  {
    id: "soria_urbion",
    name: "Pinares de Urbión (Soria)",
    shortName: "Pinares de Urbión",
    center: [-2.82, 41.98],
    zoom: 11.3,
    pitch: 58,
    bearing: -15,
  },
  {
    id: "segovia_montes",
    name: "Montes de Segovia y Valsaín",
    shortName: "Montes de Segovia",
    center: [-4.08, 40.89],
    zoom: 11.4,
    pitch: 56,
    bearing: 14,
  },
  {
    id: "avila_gredos",
    name: "Sierra de Gredos – El Tiemblo (Ávila)",
    shortName: "Gredos – El Tiemblo",
    center: [-4.68, 40.365],
    inspectCenter: [-4.69642, 40.37591],
    zoom: 11.3,
    pitch: 55,
    bearing: 10,
  },
  {
    id: "cantalojas_galve",
    name: "Cantalojas – Galve de Sorbe (Guadalajara) · nueva",
    shortName: "Cantalojas – Galve",
    center: [-3.175, 41.205],
    zoom: 11.4,
    pitch: 56,
    bearing: -12,
  },
  {
    id: "burgos_pinares",
    name: "Pinares de Burgos (Quintanar – Neila) · nueva",
    shortName: "Pinares de Burgos",
    center: [-3.065, 42.01],
    zoom: 11.2,
    pitch: 56,
    bearing: -12,
  },
  {
    id: "rioja_cameros",
    name: "Sierra de Cameros (Cebollera, La Rioja) · nueva",
    shortName: "Cameros",
    center: [-2.69, 42.12],
    zoom: 11.0,
    pitch: 56,
    bearing: -12,
  },
];

export const SPECIES_OPTIONS: SpeciesOption[] = [
  {
    id: "edulis",
    name: "Boletus edulis",
    shortName: "B. edulis",
    shortCode: "Edu",
    scientificName: "Boletus edulis",
    commonName: "Hongo blanco / Calabaza",
    group: "boletus",
    guild: "ectomycorrhizal_mixed",
    seasonLabel: "Otoño (sept–nov)",
    validationStage: "modelo_validado",
    minCapCm: 4,
  },
  {
    id: "pinophilus",
    name: "Boletus pinophilus",
    shortName: "B. pinophilus",
    shortCode: "Pin",
    scientificName: "Boletus pinophilus",
    commonName: "Hongo rojo / Pinícola",
    group: "boletus",
    guild: "ectomycorrhizal_mixed",
    seasonLabel: "Otoño y primavera tardía",
    validationStage: "modelo_validado",
    minCapCm: 4,
  },
  {
    id: "aereus",
    name: "Boletus aereus",
    shortName: "B. aereus",
    shortCode: "Aer",
    scientificName: "Boletus aereus",
    commonName: "Hongo negro / Suro",
    group: "boletus",
    guild: "ectomycorrhizal_mixed",
    seasonLabel: "Final de verano e inicio de otoño",
    validationStage: "modelo_validado",
    minCapCm: 4,
  },
  {
    id: "reticulatus",
    name: "Boletus reticulatus",
    shortName: "B. reticulatus",
    shortCode: "Ret",
    scientificName: "Boletus reticulatus",
    commonName: "Hongo de verano / Reticulado",
    group: "boletus",
    guild: "ectomycorrhizal_mixed",
    seasonLabel: "Primavera tardía, verano y otoño",
    validationStage: "modelo_validado",
    minCapCm: 4,
  },
  {
    id: "niscalo",
    name: "Níscalo (Lactarius deliciosus)",
    shortName: "Níscalo",
    shortCode: "Nís",
    scientificName: "Lactarius deliciosus",
    commonName: "Níscalo / Mízcalo / Robellón",
    group: "otras_setas",
    guild: "ectomycorrhizal_pine",
    seasonLabel: "Otoño (sept–dic)",
    validationStage: "modelo_ecologico",
    minCapCm: 4,
    legalNote:
      "Talla mínima orientativa 4 cm (Decreto 31/2017 CyL). Prohibido remover la pinocha con rastrillos, azadas o ganchos.",
  },
  {
    id: "cardo",
    name: "Seta de cardo (Pleurotus eryngii)",
    shortName: "Seta de cardo",
    shortCode: "Car",
    scientificName: "Pleurotus eryngii",
    commonName: "Seta de cardo",
    group: "otras_setas",
    guild: "grassland_eryngium",
    seasonLabel: "Otoño (oct–dic) y primavera (mar–may)",
    validationStage: "modelo_ecologico",
    minCapCm: 3,
    legalNote:
      "Talla mínima orientativa 3 cm (Decreto 31/2017 CyL). En pastizales, eriales y dehesas privadas o cercadas se requiere permiso del titular.",
  },
];

export const SPECIES_GROUPS: Array<{
  key: SpeciesGroup;
  title: string;
  items: SpeciesOption[];
}> = [
  {
    key: "boletus",
    title: "BOLETUS (4)",
    items: SPECIES_OPTIONS.filter((s) => s.group === "boletus"),
  },
  {
    key: "otras_setas",
    title: "OTRAS GRANDES SETAS (2)",
    items: SPECIES_OPTIONS.filter((s) => s.group === "otras_setas"),
  },
];

export function getSpeciesOption(sp?: string | null): SpeciesOption {
  return SPECIES_OPTIONS.find((s) => s.id === sp) || SPECIES_OPTIONS[0];
}

export function formatSpeciesDisplayName(sp?: string | null): string {
  const hit = SPECIES_OPTIONS.find((s) => s.id === sp);
  return hit ? hit.name : String(sp || "Boletus edulis");
}

export function formatSpeciesShortName(sp?: string | null): string {
  const hit = SPECIES_OPTIONS.find((s) => s.id === sp);
  return hit ? hit.shortName : String(sp || "B. edulis");
}

export const OVERLAY_LAYERS: Array<{ id: OverlayLayerId; label: string }> = [
  { id: "suitability", label: "Idoneidad de brotación" },
  { id: "static_habitat", label: "Hábitat Estático" },
  { id: "soil_moisture", label: "Humedad del Suelo" },
  { id: "twi", label: "Índice Topográfico (TWI)" },
  { id: "soil_temp", label: "Temperatura del Suelo" },
  { id: "solar", label: "Radiación Solar Diaria" },
  { id: "sun_instant", label: "Sombras Orográficas (Hora Solar)" },
  { id: "legal", label: "Zonificación Legal" },
];

export const BASEMAP_OPTIONS: Array<{ id: BasemapId; label: string }> = [
  { id: "satellite_pro", label: "Satélite" },
  { id: "pnoa_clean", label: "Ortofoto IGN (alta resolución)" },
  { id: "opentopo", label: "Topográfico de montaña" },
  { id: "hillshade", label: "Relieve 3D puro" },
];

/** Lo que dice el servidor para ayudar a sacar un permiso. Nunca lleva datos personales */
export interface PermitPlan {
  coto: string;
  url: string;
  button: string;
  note: string;
  date: string;
  /** «sábado 2 de octubre» */
  day_text: string;
  valid_to: string;
  /** null si no nos consta: no se inventa */
  quota_kg: number | null;
}
