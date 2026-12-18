export type SpeciesId = "edulis" | "pinophilus" | "aereus" | "reticulatus";

export type BaseZoneId =
  | "guadarrama_lozoya"
  | "alto_guadarrama"
  | "sierra_rincon"
  | "sierra_oeste";

export interface CustomZone {
  id: string;
  name: string;
  center_lon: number;
  center_lat: number;
  radius_km: number;
  base_zone_id: BaseZoneId;
  created_at?: string;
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

export interface AccountPayload {
  user: AccountUser;
  custom_zones: CustomZone[];
  private_model: PrivateModelSummary;
}

export interface FindingRecord {
  id: string;
  species: SpeciesId;
  lon: number;
  lat: number;
  date: string;
  found: boolean;
  notes?: string;
  kg?: number | null;
}

export interface InspectResponse {
  in_bounds: boolean;
  lon: number;
  lat: number;
  zone_id?: string;
  zone_name?: string;
  nearest_zone?: string;
  nearest_zone_id?: string;
  distance_km?: number;
  pilot_center?: [number, number];
  scores?: {
    final_suitability_pct: number;
    static_habitat_pct: number;
    dynamic_fruiting_pct: number;
    limiting_factor?: string;
    breakdown_pct?: Record<string, number>;
  };
  terrain?: {
    elevation_m: number;
    slope_deg: number;
    aspect_deg: number;
    twi: number;
  };
  ecology?: {
    host_label: string;
    canopy_pct: number;
    soil_ph: number;
  };
  microclimate?: {
    soil_temp_c: number;
    soil_moisture_m3m3: number;
    precip_25d_mm: number;
  };
  legal?: {
    zone_id: number; // 0 = prohibido, 1 = regulado, 2 = libre
    label: string;
    municipality?: string;
    notes?: string;
  };
  personal_boost?: {
    active: boolean;
    delta_pct?: number;
  };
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

export const BASE_ZONES: Array<{
  id: BaseZoneId;
  name: string;
  shortName: string;
  center: [number, number];
  zoom: number;
  pitch: number;
  bearing: number;
}> = [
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
];

export const SPECIES_OPTIONS: Array<{ id: SpeciesId; name: string; shortName: string }> = [
  { id: "edulis", name: "Boletus edulis", shortName: "B. edulis" },
  { id: "pinophilus", name: "Boletus pinophilus", shortName: "B. pinophilus" },
  { id: "aereus", name: "Boletus aereus", shortName: "B. aereus" },
  { id: "reticulatus", name: "Boletus reticulatus", shortName: "B. reticulatus" },
];
