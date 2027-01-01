import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Modal,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import Svg, { Circle, Line, Path, Polyline, Rect, Text as SvgText } from "react-native-svg";
import {
  ApiHttpError,
  CalendarDay,
  createPermit,
  deletePermit,
  ForecastDriftTarget,
  getMonthlyCalendar,
  HistoricalWindowBand,
  HistWindowKey,
  MonthlyCalendarResponse,
} from "../api/calendar";
import { getTodayIso } from "../api/client";
import { askForPermitNotices, refreshPermitNotices } from "../permits/notices";
import { permitStatus } from "../permits/reminders";
import { BottomSheetModal } from "../components/BottomSheetModal";
import { LIGHT_THEME, SERIF_FONT } from "../theme";
import { syncCalendarWatchToggle } from "../utils/notifications";
import {
  BASE_ZONES,
  CustomZone,
  getPlanTier,
  PermitRecord,
  ScenarioId,
  SPECIES_GROUPS,
  SPECIES_OPTIONS,
  SpeciesId,
} from "../types";

export interface CalendarPermitsScreenProps {
  apiBaseUrl: string;
  userPlan?: string;
  customZones: CustomZone[];
  favoriteZoneId: string;
  favoriteSpecies: SpeciesId;
  permits: PermitRecord[];
  onRefreshAccount: () => Promise<void>;
  onOpenDayOnMap: (params: {
    date: string;
    zoneId: string;
    species: SpeciesId;
    lon?: number;
    lat?: number;
    scenario?: ScenarioId;
    live?: boolean;
  }) => void;
  onOpenPlans?: () => void;
}

type SegmentTab = "calendario" | "permisos";
type CategoryKey = "comarcas" | "favoritos";
type PickerKind = "category" | "zone" | "species" | null;

const HIST_WINDOW_OPTIONS: Array<{ id: HistWindowKey; label: string; short: string }> = [
  { id: "2y", label: "2 años", short: "2a" },
  { id: "5y", label: "5 años", short: "5a" },
  { id: "10y", label: "10 años", short: "10a" },
];

const CONFIDENCE_COLORS: Record<string, string> = {
  alta: "#10B981",
  media: "#F59E0B",
  baja: LIGHT_THEME.terracotta,
};

const SERVICE_503_MSG =
  "Servicio de cuentas temporalmente no disponible (HTTP 503). Inténtalo de nuevo en unos minutos.";

function isService503(err: unknown): boolean {
  if (err instanceof ApiHttpError && err.status === 503) return true;
  const anyErr = err as { status?: number; message?: string } | null;
  if (Number(anyErr?.status) === 503) return true;
  return /\b503\b|service unavailable|temporalmente no disponible/i.test(
    String(anyErr?.message || "")
  );
}

function getHistWindowLabel(win: HistWindowKey): string {
  return HIST_WINDOW_OPTIONS.find((w) => w.id === win)?.label || "2 años";
}

function getHistWindowScenario(win: HistWindowKey): ScenarioId {
  if (win === "2y") return "climatology_2y";
  if (win === "5y") return "climatology_5y";
  return "climatology_10y";
}

interface HistAwareDayInfo {
  displayPct: number;
  histPct: number;
  band: HistoricalWindowBand | null;
  isToday: boolean;
  isForecast: boolean;
  isHistorical: boolean;
  scenario: ScenarioId;
  live: boolean;
}

function getHistAwareDay(
  day: CalendarDay,
  histWindow: HistWindowKey,
  isFreePlan: boolean
): HistAwareDayInfo {
  const isToday = Boolean(day.is_today);
  const isForecast = !isFreePlan && Boolean(day.is_forecast && !isToday);
  const isHistorical = isFreePlan ? !isToday : Boolean(day.is_historical);
  const band = day.historical_by_window?.[histWindow] ?? null;
  const rawHist =
    band && Number.isFinite(Number(band.pct))
      ? Number(band.pct)
      : day.historical_pct != null && Number.isFinite(Number(day.historical_pct))
      ? Number(day.historical_pct)
      : Number(day.suitability_pct);
  const rawSuit = Number(day.suitability_pct);
  const displayPct = isHistorical ? rawHist : rawSuit;
  return {
    displayPct: Number.isFinite(displayPct) ? displayPct : 0,
    histPct: Number.isFinite(rawHist) ? rawHist : 0,
    band,
    isToday,
    isForecast,
    isHistorical,
    scenario: isHistorical ? getHistWindowScenario(histWindow) : "climatology",
    live: !isHistorical,
  };
}

function formatShortDayEs(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ""));
  if (!m) return String(iso || "");
  const monShort = (MONTHS_ES[Number(m[2]) - 1] || "").slice(0, 3);
  return `${Number(m[3])} ${monShort}`;
}

const DOW_ES = ["L", "M", "X", "J", "V", "S", "D"];
const MONTHS_ES = [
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

// Exact 10-step Boletaria gradient (0-100% in steps of 10, optimal >= 70%)
const STEP_PALETTE: Array<{ bg: string; text: string; border: string; darkText: boolean }> = [
  { bg: "#F7F5EE", text: "#5C5A52", border: "#DDD6C7", darkText: true }, // 0-9%
  { bg: "#F4EFE0", text: "#545045", border: "#D7CEB7", darkText: true }, // 10-19%
  { bg: "#EFE6CC", text: "#4D4532", border: "#D1BF97", darkText: true }, // 20-29%
  { bg: "#E9DDB6", text: "#443A22", border: "#C9B47C", darkText: true }, // 30-39%
  { bg: "#DCE3BE", text: "#2B371F", border: "#B4C18B", darkText: true }, // 40-49%
  { bg: "#C4D8AE", text: "#1E341E", border: "#95B37C", darkText: true }, // 50-59%
  { bg: "#9BC191", text: "#132B18", border: "#72A269", darkText: true }, // 60-69%
  { bg: "#679A6D", text: "#FAF9F5", border: "#4E7F54", darkText: false }, // 70-79%
  { bg: "#41764C", text: "#FAF9F5", border: "#2F5B38", darkText: false }, // 80-89%
  { bg: "#235233", text: "#FAF9F5", border: "#173B23", darkText: false }, // 90-100%
];

function getStepColor(pct: number) {
  const clamped = Number.isFinite(pct) ? Math.max(0, Math.min(100, pct)) : 0;
  const idx = clamped >= 90 ? 9 : Math.floor(clamped / 10);
  return STEP_PALETTE[idx] || STEP_PALETTE[0];
}

function stripRadiusSuffix(label: string): string {
  return String(label || "").replace(/\s*\(radio\s+[^)]+\)\s*$/i, "").trim();
}

function formatDateEs(iso?: string): string {
  if (!iso) return "—";
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso));
  return m ? `${m[3]}/${m[2]}/${m[1]}` : String(iso);
}

const getPermitStatus = (permit: PermitRecord) => permitStatus(permit, new Date());

function buildDeterministicQrPath(text: string): { size: number; pathData: string } {
  const N = 21;
  const str = String(text ?? "");
  let h = 2166136261 >>> 0;
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }
  let state = (h || 0x9e3779b9) >>> 0;
  const rnd = () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };

  const grid: boolean[][] = Array.from({ length: N }, () => new Array(N).fill(false));
  const reserved: boolean[][] = Array.from({ length: N }, () => new Array(N).fill(false));

  const placeFinder = (r0: number, c0: number) => {
    for (let dr = -1; dr <= 7; dr++) {
      for (let dc = -1; dc <= 7; dc++) {
        const r = r0 + dr;
        const c = c0 + dc;
        if (r < 0 || c < 0 || r >= N || c >= N) continue;
        reserved[r][c] = true;
        const inside = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
        const ring = dr === 0 || dr === 6 || dc === 0 || dc === 6;
        const core = dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4;
        grid[r][c] = inside && (ring || core);
      }
    }
  };

  placeFinder(0, 0);
  placeFinder(0, N - 7);
  placeFinder(N - 7, 0);

  for (let i = 8; i < N - 8; i++) {
    grid[6][i] = i % 2 === 0;
    reserved[6][i] = true;
    grid[i][6] = i % 2 === 0;
    reserved[i][6] = true;
  }

  for (let r = 0; r < N; r++) {
    for (let c = 0; c < N; c++) {
      if (!reserved[r][c]) {
        grid[r][c] = rnd() < 0.5;
      }
    }
  }

  const quiet = 2;
  const size = N + quiet * 2;
  let pathData = "";
  for (let r = 0; r < N; r++) {
    for (let c = 0; c < N; c++) {
      if (grid[r][c]) {
        pathData += `M${c + quiet} ${r + quiet}h1v1h-1z`;
      }
    }
  }
  return { size, pathData };
}

function DeterministicQrSvg({
  value,
  pixelSize,
}: {
  value: string;
  pixelSize: number;
}) {
  const { size, pathData } = useMemo(() => buildDeterministicQrPath(value), [value]);
  return (
    <Svg width={pixelSize} height={pixelSize} viewBox={`0 0 ${size} ${size}`}>
      <Rect x={0} y={0} width={size} height={size} fill="#FFFFFF" />
      <Path d={pathData} fill="#111111" />
    </Svg>
  );
}

export function CalendarPermitsScreen({
  apiBaseUrl,
  userPlan,
  customZones,
  favoriteZoneId,
  favoriteSpecies,
  permits,
  onRefreshAccount,
  onOpenDayOnMap,
  onOpenPlans,
}: CalendarPermitsScreenProps) {
  const isFreePlan = useMemo(() => getPlanTier(userPlan).tier === "free", [userPlan]);
  const [segment, setSegment] = useState<SegmentTab>("calendario");

  // Initial category & zone based on favoriteZoneId
  const initialIsCustom = useMemo(
    () => customZones.some((z) => z.id === favoriteZoneId),
    [customZones, favoriteZoneId]
  );

  const [category, setCategory] = useState<CategoryKey>(
    initialIsCustom ? "favoritos" : "comarcas"
  );
  const [selectedZoneId, setSelectedZoneId] = useState<string>(() => {
    if (customZones.some((z) => z.id === favoriteZoneId)) return favoriteZoneId;
    if (BASE_ZONES.some((b) => b.id === favoriteZoneId)) return favoriteZoneId;
    return BASE_ZONES[0].id;
  });
  const [selectedSpecies, setSelectedSpecies] = useState<SpeciesId>(
    favoriteSpecies || "edulis"
  );
  const [histWindow, setHistWindow] = useState<HistWindowKey>("10y");
  const [selectedDayDate, setSelectedDayDate] = useState<string | null>(null);
  const [showOffSeasonSparkline, setShowOffSeasonSparkline] = useState<boolean>(false);
  const [permit503Error, setPermit503Error] = useState<string | null>(null);

  const now = useMemo(() => new Date(), []);
  const [calYear, setCalYear] = useState<number>(now.getFullYear());
  const [calMonth, setCalMonth] = useState<number>(now.getMonth() + 1);

  const [calData, setCalData] = useState<MonthlyCalendarResponse | null>(null);
  const [calLoading, setCalLoading] = useState<boolean>(false);
  const [calError, setCalError] = useState<string | null>(null);
  const [updateNotice, setUpdateNotice] = useState<string | null>(null);

  const [pickerOpen, setPickerOpen] = useState<PickerKind>(null);
  const [activeQrPermit, setActiveQrPermit] = useState<PermitRecord | null>(null);
  const [addPermitOpen, setAddPermitOpen] = useState<boolean>(false);
  const [permitScrollAtTop, setPermitScrollAtTop] = useState<boolean>(true);
  const [deletingPermitId, setDeletingPermitId] = useState<string | null>(null);

  // Add permit form state
  const todayIso = useMemo(() => getTodayIso(), []);
  const endOfYearIso = useMemo(() => `${new Date().getFullYear()}-12-31`, []);
  const [draftCoto, setDraftCoto] = useState("");
  const [draftMunicipality, setDraftMunicipality] = useState("");
  const [draftHolder, setDraftHolder] = useState("");
  const [draftCode, setDraftCode] = useState("");
  const [draftFrom, setDraftFrom] = useState(todayIso);
  const [draftTo, setDraftTo] = useState(endOfYearIso);
  const [draftQuota, setDraftQuota] = useState("5");
  const [savingPermit, setSavingPermit] = useState(false);

  const reqIdRef = useRef<number>(0);
  const lastRenderedZoneRef = useRef<string>("");
  const pendingAnnounceRef = useRef<boolean>(false);
  const noticeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const showUpdateNotice = useCallback((text: string) => {
    if (noticeTimerRef.current) {
      clearTimeout(noticeTimerRef.current);
      noticeTimerRef.current = null;
    }
    setUpdateNotice(text);
    noticeTimerRef.current = setTimeout(() => {
      setUpdateNotice(null);
    }, 6500);
  }, []);

  const [watchedDays, setWatchedDays] = useState<Record<string, boolean>>({});
  const [dayWatchTarget, setDayWatchTarget] = useState<CalendarDay | null>(null);
  const selectedZoneLabelRef = useRef<string>("");
  const WATCHED_STORAGE_KEY = "boletaria_watched_calendar_days_v1";

  useEffect(() => {
    AsyncStorage.getItem(WATCHED_STORAGE_KEY)
      .then((raw) => {
        if (!raw) return;
        const parsed = JSON.parse(raw) as Record<string, boolean>;
        if (parsed && typeof parsed === "object") setWatchedDays(parsed);
      })
      .catch(() => {});
  }, []);

  const dayWatchKey = useCallback(
    (dateIso: string) => `${selectedZoneId}|${selectedSpecies}|${dateIso}`,
    [selectedZoneId, selectedSpecies]
  );

  const handleLongPressDay = useCallback((day: CalendarDay) => {
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium).catch(() => {});
    setDayWatchTarget(day);
  }, []);

  const handleToggleDayWatch = useCallback(
    (day: CalendarDay) => {
      const k = dayWatchKey(day.date);
      const nextVal = !watchedDays[k];
      setWatchedDays((prev) => {
        const next = { ...prev };
        if (nextVal) {
          next[k] = true;
        } else {
          delete next[k];
        }
        AsyncStorage.setItem(WATCHED_STORAGE_KEY, JSON.stringify(next)).catch(() => {});
        return next;
      });
      Haptics.notificationAsync(
        nextVal
          ? Haptics.NotificationFeedbackType.Success
          : Haptics.NotificationFeedbackType.Warning
      ).catch(() => {});
      showUpdateNotice(
        nextVal
          ? `Aviso diario activado para el ${formatDateEs(day.date)}.`
          : `Aviso diario desactivado para el ${formatDateEs(day.date)}.`
      );
      if (selectedZoneId) {
        syncCalendarWatchToggle({
          apiBaseUrl,
          date: day.date,
          zoneId: selectedZoneId,
          species: selectedSpecies,
          label: selectedZoneLabelRef.current || selectedZoneId,
          enabled: nextVal,
        }).catch(() => {});
      }
      setDayWatchTarget(null);
    },
    [apiBaseUrl, dayWatchKey, selectedSpecies, selectedZoneId, showUpdateNotice, watchedDays]
  );

  useEffect(() => {
    return () => {
      if (noticeTimerRef.current) clearTimeout(noticeTimerRef.current);
    };
  }, []);

  // Keep selected zone valid if customZones list changes while in favoritos
  useEffect(() => {
    if (category === "favoritos") {
      if (customZones.length === 0) {
        if (selectedZoneId !== "") setSelectedZoneId("");
      } else if (!customZones.some((z) => z.id === selectedZoneId)) {
        const preferred = customZones.some((z) => z.id === favoriteZoneId)
          ? favoriteZoneId
          : customZones[0].id;
        setSelectedZoneId(preferred);
      }
    } else if (!BASE_ZONES.some((b) => b.id === selectedZoneId)) {
      setSelectedZoneId(BASE_ZONES[0].id);
    }
  }, [category, customZones, favoriteZoneId, selectedZoneId]);

  const zoneOptions = useMemo(() => {
    if (category === "favoritos") {
      return customZones.map((z) => ({
        id: z.id,
        label: stripRadiusSuffix(z.name) || "Zona guardada",
      }));
    }
    return BASE_ZONES.map((b) => ({
      id: b.id,
      label: b.name,
    }));
  }, [category, customZones]);

  const selectedZoneLabel = useMemo(() => {
    if (category === "favoritos" && customZones.length === 0) {
      return "Sin zonas guardadas";
    }
    const found = zoneOptions.find((z) => z.id === selectedZoneId);
    return found ? found.label : zoneOptions[0]?.label || "Seleccionar zona";
  }, [category, customZones.length, selectedZoneId, zoneOptions]);
  selectedZoneLabelRef.current = selectedZoneLabel;

  const selectedSpeciesLabel = useMemo(() => {
    return SPECIES_OPTIONS.find((s) => s.id === selectedSpecies)?.name || "Boletus edulis";
  }, [selectedSpecies]);

  const loadCalendar = useCallback(async () => {
    if (!selectedZoneId) {
      setCalData(null);
      setCalError(null);
      setCalLoading(false);
      return;
    }
    const reqId = ++reqIdRef.current;
    setCalLoading(true);
    setCalError(null);
    try {
      const data = await getMonthlyCalendar(apiBaseUrl, {
        zone: selectedZoneId,
        species: selectedSpecies,
        year: calYear,
        month: calMonth,
        live: true,
      });
      if (reqId !== reqIdRef.current) return;
      setCalData(data);
      const zoneChanged = Boolean(
        lastRenderedZoneRef.current && lastRenderedZoneRef.current !== selectedZoneId
      );
      lastRenderedZoneRef.current = selectedZoneId;
      if (pendingAnnounceRef.current || zoneChanged) {
        pendingAnnounceRef.current = false;
        const cleanLabel = stripRadiusSuffix(
          (data.custom_zone && data.custom_zone.name) || data.zone_name || selectedZoneLabelRef.current
        );
        showUpdateNotice(`Porcentajes del calendario actualizados para «${cleanLabel}».`);
      }
    } catch (err: any) {
      if (reqId !== reqIdRef.current) return;
      setCalError(
        isService503(err)
          ? SERVICE_503_MSG
          : err?.message || "No se pudo cargar el calendario desde el servidor."
      );
    } finally {
      if (reqId === reqIdRef.current) {
        setCalLoading(false);
      }
    }
  }, [apiBaseUrl, calMonth, calYear, selectedSpecies, selectedZoneId, showUpdateNotice]);

  useEffect(() => {
    if (segment === "calendario") {
      loadCalendar();
    }
  }, [segment, loadCalendar]);

  useEffect(() => {
    setShowOffSeasonSparkline(false);
    if (!calData || !selectedDayDate) return;
    const stillExists = (calData.days || []).some((d) => d.date === selectedDayDate);
    if (!stillExists) setSelectedDayDate(null);
  }, [calData, selectedDayDate]);

  const handleSelectCategory = (nextCat: CategoryKey) => {
    setPickerOpen(null);
    if (nextCat === category) return;
    pendingAnnounceRef.current = true;
    setCategory(nextCat);
    if (nextCat === "favoritos") {
      if (customZones.length > 0) {
        const nextZone = customZones.some((z) => z.id === favoriteZoneId)
          ? favoriteZoneId
          : customZones[0].id;
        setSelectedZoneId(nextZone);
      } else {
        setSelectedZoneId("");
        pendingAnnounceRef.current = false;
      }
    } else {
      const nextZone = BASE_ZONES.some((b) => b.id === favoriteZoneId)
        ? favoriteZoneId
        : BASE_ZONES[0].id;
      setSelectedZoneId(nextZone);
    }
    Haptics.selectionAsync().catch(() => {});
  };

  const handleSelectZone = (zoneId: string) => {
    setPickerOpen(null);
    if (zoneId === selectedZoneId) return;
    pendingAnnounceRef.current = true;
    setSelectedZoneId(zoneId);
    Haptics.selectionAsync().catch(() => {});
  };

  const handleSelectSpecies = (sp: SpeciesId) => {
    setPickerOpen(null);
    if (sp === selectedSpecies) return;
    setSelectedSpecies(sp);
    Haptics.selectionAsync().catch(() => {});
  };

  const shiftMonth = (delta: number) => {
    let nextM = calMonth + delta;
    let nextY = calYear;
    if (nextM < 1) {
      nextM = 12;
      nextY -= 1;
    } else if (nextM > 12) {
      nextM = 1;
      nextY += 1;
    }
    setCalMonth(nextM);
    setCalYear(nextY);
    Haptics.selectionAsync().catch(() => {});
  };

  const handleOpenDayInStudio = useCallback(
    (day: CalendarDay) => {
      const lon = day.target_lon ?? day.best_lon;
      const lat = day.target_lat ?? day.best_lat;
      const info = getHistAwareDay(day, histWindow, isFreePlan);
      Haptics.selectionAsync().catch(() => {});
      onOpenDayOnMap({
        date: day.date,
        zoneId: calData?.zone_id || selectedZoneId,
        species: selectedSpecies,
        lon,
        lat,
        scenario: info.scenario,
        live: info.live,
      });
    },
    [calData?.zone_id, histWindow, isFreePlan, onOpenDayOnMap, selectedSpecies, selectedZoneId]
  );

  const handleSelectGridDay = useCallback((day: CalendarDay) => {
    Haptics.selectionAsync().catch(() => {});
    setSelectedDayDate((prev) => (prev === day.date ? null : day.date));
  }, []);

  const selectedDay = useMemo(() => {
    if (!calData || !selectedDayDate) return null;
    return (calData.days || []).find((d) => d.date === selectedDayDate) || null;
  }, [calData, selectedDayDate]);

  const selectedDayDriftTarget: ForecastDriftTarget | null = useMemo(() => {
    if (!selectedDay || !calData?.forecast_drift?.targets) return null;
    return (
      calData.forecast_drift.targets.find((t) => t.target_date === selectedDay.date) || null
    );
  }, [calData, selectedDay]);

  const calendarCells = useMemo(() => {
    const year = calData?.year ?? calYear;
    const month = calData?.month ?? calMonth;
    const offset = (new Date(year, month - 1, 1).getDay() + 6) % 7;
    const cells: Array<CalendarDay | null> = [];
    for (let i = 0; i < offset; i++) cells.push(null);
    for (const d of calData?.days || []) cells.push(d);
    while (cells.length % 7 !== 0) cells.push(null);
    return cells;
  }, [calData, calMonth, calYear]);

  const calendarWeeks = useMemo(() => {
    const rows: Array<Array<CalendarDay | null>> = [];
    for (let i = 0; i < calendarCells.length; i += 7) {
      rows.push(calendarCells.slice(i, i + 7));
    }
    return rows;
  }, [calendarCells]);

  const bestDaysDetailed = useMemo(() => {
    if (!calData) return [];
    const byDate = new Map<string, CalendarDay>();
    for (const d of calData.days || []) byDate.set(d.date, d);
    return (calData.best_days || [])
      .map((iso) => byDate.get(iso))
      .filter((d): d is CalendarDay => Boolean(d));
  }, [calData]);

  const monthTitle = useMemo(() => {
    const mName = calData?.month_name_es || MONTHS_ES[calMonth - 1] || "";
    const cap = mName ? mName.charAt(0).toUpperCase() + mName.slice(1) : "";
    return `${cap} ${calData?.year ?? calYear}`;
  }, [calData, calMonth, calYear]);

  // Permit handlers
  const resetPermitForm = () => {
    setDraftCoto("");
    setDraftMunicipality("");
    setDraftHolder("");
    setDraftCode("");
    setDraftFrom(todayIso);
    setDraftTo(endOfYearIso);
    setDraftQuota("5");
  };

  const handleSavePermit = async () => {
    if (!draftCoto.trim() || !draftCode.trim()) {
      Alert.alert(
        "Campos obligatorios",
        "Indica al menos el nombre del coto y el código del permiso."
      );
      return;
    }
    const parsedQuota = parseFloat(draftQuota.replace(",", "."));
    setSavingPermit(true);
    setPermit503Error(null);
    try {
      await createPermit(apiBaseUrl, {
        coto_name: draftCoto.trim(),
        municipality: draftMunicipality.trim(),
        holder_name: draftHolder.trim(),
        code: draftCode.trim(),
        valid_from: draftFrom.trim(),
        valid_to: draftTo.trim(),
        daily_quota_kg: Number.isFinite(parsedQuota) && parsedQuota >= 0 ? parsedQuota : 5,
      });
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      await onRefreshAccount();
      setAddPermitOpen(false);
      resetPermitForm();
      if (await askForPermitNotices()) await refreshPermitNotices();
    } catch (err: any) {
      if (isService503(err)) {
        setPermit503Error(SERVICE_503_MSG);
        Alert.alert("Servicio no disponible", SERVICE_503_MSG);
      } else {
        Alert.alert("Error", err?.message || "No se pudo guardar el permiso.");
      }
    } finally {
      setSavingPermit(false);
    }
  };

  const handleDeletePermit = (permit: PermitRecord) => {
    Alert.alert(
      "Eliminar permiso",
      `¿Quieres eliminar "${permit.coto_name}" de tu cartera de permisos?`,
      [
        { text: "Cancelar", style: "cancel" },
        {
          text: "Eliminar",
          style: "destructive",
          onPress: async () => {
            setDeletingPermitId(permit.id);
            setPermit503Error(null);
            try {
              await deletePermit(apiBaseUrl, permit.id);
              if (activeQrPermit?.id === permit.id) setActiveQrPermit(null);
              await onRefreshAccount();
            } catch (err: any) {
              if (isService503(err)) {
                setPermit503Error(SERVICE_503_MSG);
                Alert.alert("Servicio no disponible", SERVICE_503_MSG);
              } else {
                Alert.alert("Error", err?.message || "No se pudo eliminar el permiso.");
              }
            } finally {
              setDeletingPermitId(null);
            }
          },
        },
      ]
    );
  };

  return (
    <View style={styles.root}>
      {/* Top Header + Segmented Toggle */}
      <View style={styles.topHeader}>
        <View style={styles.segmentWrap}>
          <TouchableOpacity
            style={[styles.segmentBtn, segment === "calendario" && styles.segmentBtnActive]}
            onPress={() => {
              setSegment("calendario");
              Haptics.selectionAsync().catch(() => {});
            }}
            activeOpacity={0.8}
          >
            <Ionicons
              name="calendar-outline"
              size={15}
              color={segment === "calendario" ? LIGHT_THEME.onAccent : LIGHT_THEME.muted}
            />
            <Text
              style={[
                styles.segmentText,
                segment === "calendario" && styles.segmentTextActive,
              ]}
            >
              Calendario
            </Text>
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.segmentBtn, segment === "permisos" && styles.segmentBtnActive]}
            onPress={() => {
              setSegment("permisos");
              Haptics.selectionAsync().catch(() => {});
            }}
            activeOpacity={0.8}
          >
            <Ionicons
              name="qr-code-outline"
              size={15}
              color={segment === "permisos" ? LIGHT_THEME.onAccent : LIGHT_THEME.muted}
            />
            <Text
              style={[
                styles.segmentText,
                segment === "permisos" && styles.segmentTextActive,
              ]}
            >
              Permisos y QR
            </Text>
            <View
              style={[
                styles.countPill,
                segment === "permisos" && styles.countPillActive,
              ]}
            >
              <Text
                style={[
                  styles.countPillText,
                  segment === "permisos" && styles.countPillTextActive,
                ]}
              >
                {permits.length}
              </Text>
            </View>
          </TouchableOpacity>
        </View>
      </View>

      {segment === "calendario" ? (
        <ScrollView
          style={styles.scroll}
          contentContainerStyle={styles.content}
          showsVerticalScrollIndicator={false}
        >
          {/* Exact 3 Selectors: Categoría, Zona, Especie */}
          <View style={styles.selectorCard}>
            <View style={styles.selectorRowTwo}>
              <View style={styles.selectorCol}>
                <Text style={styles.selectorLabel}>Categoría</Text>
                <TouchableOpacity
                  style={styles.selectBox}
                  onPress={() => setPickerOpen("category")}
                  activeOpacity={0.8}
                >
                  <Text style={styles.selectValue} numberOfLines={1}>
                    {category === "comarcas" ? "Comarcas" : "Mis zonas favoritas"}
                  </Text>
                  <Ionicons name="chevron-down" size={15} color={LIGHT_THEME.muted} />
                </TouchableOpacity>
              </View>

              <View style={styles.selectorCol}>
                <Text style={styles.selectorLabel}>Especie</Text>
                <TouchableOpacity
                  style={styles.selectBox}
                  onPress={() => setPickerOpen("species")}
                  activeOpacity={0.8}
                >
                  <Text style={[styles.selectValue, styles.italicText]} numberOfLines={1}>
                    {selectedSpeciesLabel}
                  </Text>
                  <Ionicons name="chevron-down" size={15} color={LIGHT_THEME.muted} />
                </TouchableOpacity>
              </View>
            </View>

            <View style={styles.selectorFull}>
              <Text style={styles.selectorLabel}>Zona</Text>
              <TouchableOpacity
                style={[
                  styles.selectBox,
                  category === "favoritos" && customZones.length > 0 && styles.selectBoxFav,
                ]}
                onPress={() => {
                  if (category === "favoritos" && customZones.length === 0) return;
                  setPickerOpen("zone");
                }}
                activeOpacity={0.8}
              >
                <Text
                  style={[
                    styles.selectValue,
                    category === "favoritos" &&
                      customZones.length > 0 && { color: LIGHT_THEME.pinkBright },
                  ]}
                  numberOfLines={1}
                >
                  {selectedZoneLabel}
                </Text>
                <Ionicons name="chevron-down" size={15} color={LIGHT_THEME.muted} />
              </TouchableOpacity>
            </View>
          </View>

          {/* Status notice banner whenever zone or category changes */}
          {updateNotice ? (
            <View style={styles.noticeBanner}>
              <Ionicons name="checkmark-circle-outline" size={16} color={LIGHT_THEME.moss} />
              <Text style={styles.noticeText}>{updateNotice}</Text>
            </View>
          ) : null}

          {/* Month Navigation + 7-Column Calendar Grid + Legend BELOW Grid */}
          <View style={styles.calendarCard}>
            <View style={styles.monthBar}>
              <TouchableOpacity
                style={styles.monthNavBtn}
                onPress={() => shiftMonth(-1)}
                activeOpacity={0.8}
              >
                <Text style={styles.monthNavText}>‹ Anterior</Text>
              </TouchableOpacity>

              <Text style={styles.monthTitle}>{monthTitle}</Text>

              <TouchableOpacity
                style={styles.monthNavBtn}
                onPress={() => shiftMonth(1)}
                activeOpacity={0.8}
              >
                <Text style={styles.monthNavText}>Siguiente ›</Text>
              </TouchableOpacity>
            </View>

            {/* Historical series window selector (2y / 5y / 10y) + Month forecast confidence summary */}
            <View style={styles.histWindowBar}>
              <Text style={styles.histWindowLabel}>Serie histórica</Text>
              <View style={styles.histWindowPills}>
                {HIST_WINDOW_OPTIONS.map((opt) => {
                  const active = histWindow === opt.id;
                  return (
                    <TouchableOpacity
                      key={opt.id}
                      style={[
                        styles.histWindowPill,
                        active && styles.histWindowPillActive,
                      ]}
                      onPress={() => {
                        setHistWindow(opt.id);
                        Haptics.selectionAsync().catch(() => {});
                      }}
                      activeOpacity={0.8}
                    >
                      <Text
                        style={[
                          styles.histWindowPillText,
                          active && styles.histWindowPillTextActive,
                        ]}
                      >
                        {opt.label}
                      </Text>
                    </TouchableOpacity>
                  );
                })}
              </View>
            </View>

            {!isFreePlan && calData?.forecast_confidence_summary?.label
              ? (() => {
                  const summary = calData.forecast_confidence_summary;
                  const lvl = String(summary.level || "media");
                  const lblLower = String(summary.label || "Media").toLowerCase();
                  const avgSp =
                    summary.avg_uncertainty_pct != null &&
                    Number(summary.avg_uncertainty_pct) > 0
                      ? Math.round(Number(summary.avg_uncertainty_pct))
                      : 0;
                  const detailTxt =
                    summary.detail ||
                    (avgSp > 0 ? `Margen medio ±${avgSp}%` : "Consenso alto");
                  return (
                    <View style={styles.monthConfBar}>
                      <View
                        style={[
                          styles.confDot,
                          {
                            backgroundColor: CONFIDENCE_COLORS[lvl] || LIGHT_THEME.moss,
                          },
                        ]}
                      />
                      <Text style={styles.monthConfText} numberOfLines={2}>
                        <Text style={styles.monthConfStrong}>
                          Previsión del tiempo (+1 a +10 d): fiabilidad {lblLower}
                        </Text>
                        {detailTxt ? ` · ${detailTxt}` : ""}
                      </Text>
                    </View>
                  );
                })()
              : null}

            {category === "favoritos" && customZones.length === 0 ? (
              <View style={styles.calStateBox}>
                <Ionicons name="heart-outline" size={24} color={LIGHT_THEME.muted} />
                <Text style={styles.calStateTitle}>Sin zonas guardadas</Text>
                <Text style={styles.calStateText}>
                  Aún no has guardado ninguna zona en Mis zonas favoritas. Créala en el mapa 3D
                  para consultar su calendario aquí.
                </Text>
              </View>
            ) : calLoading && !calData ? (
              <View style={styles.calStateBox}>
                <ActivityIndicator size="small" color={LIGHT_THEME.moss} />
                <Text style={styles.calStateText}>Calculando idoneidad mensual…</Text>
              </View>
            ) : calError ? (
              <View style={styles.calStateBox}>
                <Ionicons name="alert-circle-outline" size={22} color={LIGHT_THEME.danger} />
                <Text style={[styles.calStateText, { color: LIGHT_THEME.danger }]}>{calError}</Text>
                <TouchableOpacity style={styles.retryBtn} onPress={loadCalendar}>
                  <Text style={styles.retryBtnText}>Reintentar</Text>
                </TouchableOpacity>
              </View>
            ) : (
              <>
                {calLoading ? (
                  <View style={styles.inlineLoadingRow}>
                    <ActivityIndicator size="small" color={LIGHT_THEME.moss} />
                    <Text style={styles.inlineLoadingText}>Actualizando mes…</Text>
                  </View>
                ) : null}

                {/* Day-of-week Header */}
                <View style={styles.dowRow}>
                  {DOW_ES.map((d) => (
                    <Text key={d} style={styles.dowLabel}>
                      {d}
                    </Text>
                  ))}
                </View>

                {/* 7-Column Grid */}
                <View style={styles.gridWrap}>
                  {calendarWeeks.map((week, wIdx) => (
                    <View key={wIdx} style={styles.weekRow}>
                      {week.map((day, dIdx) => {
                        if (!day) {
                          return <View key={`empty-${wIdx}-${dIdx}`} style={styles.emptyCell} />;
                        }
                        const info = getHistAwareDay(day, histWindow, isFreePlan);
                        const pct = info.displayPct;
                        const step = getStepColor(pct);
                        const isOptimal = Number.isFinite(pct) && pct >= 70;
                        const { isToday, isForecast, isHistorical } = info;
                        const hasFind = Boolean(day.has_find || (day.harvests_kg || 0) > 0);
                        const isSelected = selectedDayDate === day.date;

                        let borderColor = step.border;
                        let borderWidth = 1.5;
                        let borderStyle: "solid" | "dashed" = "solid";

                        if (isToday) {
                          borderColor = LIGHT_THEME.terracotta;
                          borderWidth = 2.5;
                          borderStyle = "solid";
                        } else if (isForecast) {
                          borderColor = isOptimal ? "#F59E0B" : LIGHT_THEME.terracotta;
                          borderWidth = 2;
                          borderStyle = "dashed";
                        } else if (isHistorical) {
                          borderColor = isOptimal ? "#93B7CC" : LIGHT_THEME.historicalSlate;
                          borderWidth = 2.2;
                          borderStyle = "solid";
                        }

                        const innerHistBorderColor = isOptimal
                          ? "rgba(147, 183, 204, 0.55)"
                          : "rgba(60, 110, 143, 0.38)";

                        const confDotColor =
                          isForecast && day.confidence_level
                            ? CONFIDENCE_COLORS[day.confidence_level] || "#F59E0B"
                            : null;
                        const bandHiVal =
                          day.band_high_pct != null ? Number(day.band_high_pct) : pct;
                        const isDormant = Boolean(day.off_season || (pct < 2 && bandHiVal < 5));
                        const uncVal =
                          isForecast &&
                          !isDormant &&
                          day.uncertainty_pct != null &&
                          Number(day.uncertainty_pct) > 0
                            ? Math.round(Number(day.uncertainty_pct))
                            : null;

                        const isWatched = Boolean(watchedDays[dayWatchKey(day.date)]);

                        return (
                          <TouchableOpacity
                            key={day.date}
                            style={[
                              styles.dayCell,
                              {
                                backgroundColor: step.bg,
                                borderColor: isSelected ? LIGHT_THEME.mossDark : borderColor,
                                borderWidth: isSelected ? 2.6 : borderWidth,
                                borderStyle: isSelected ? "solid" : borderStyle,
                              },
                              isSelected && styles.dayCellSelected,
                            ]}
                            onPress={() => handleSelectGridDay(day)}
                            onLongPress={() => handleLongPressDay(day)}
                            delayLongPress={360}
                            activeOpacity={0.78}
                          >
                            {isHistorical ? (
                              <View
                                pointerEvents="none"
                                style={[
                                  styles.historicalInnerRing,
                                  { borderColor: innerHistBorderColor },
                                ]}
                              />
                            ) : null}

                            <View style={styles.cellTopRow}>
                              <Text style={[styles.cellDayNum, { color: step.text }]}>
                                {day.day}
                              </Text>
                              <View style={styles.cellBadgeRow}>
                                {confDotColor ? (
                                  <View
                                    style={[
                                      styles.cellConfDot,
                                      { backgroundColor: confDotColor },
                                    ]}
                                  />
                                ) : null}
                                {isWatched ? (
                                  <Ionicons
                                    name="notifications"
                                    size={10}
                                    color={isOptimal ? "#FAF9F5" : LIGHT_THEME.moss}
                                  />
                                ) : isToday ? (
                                  <View style={styles.todayDot} />
                                ) : hasFind ? (
                                  <Ionicons
                                    name="bookmark"
                                    size={9}
                                    color={isOptimal ? "#FAF9F5" : "#5C3A21"}
                                  />
                                ) : null}
                              </View>
                            </View>

                            <View style={styles.cellBottomBlock}>
                              <Text style={[styles.cellPctText, { color: step.text }]}>
                                {day.closed ? "No" : Number.isFinite(pct) ? `${Math.round(pct)}%` : "—"}
                              </Text>
                              {uncVal != null && !day.closed ? (
                                <Text
                                  style={[
                                    styles.cellUncText,
                                    {
                                      color: isOptimal
                                        ? "rgba(250, 249, 245, 0.84)"
                                        : LIGHT_THEME.muted,
                                    },
                                  ]}
                                >
                                  ±{uncVal}
                                </Text>
                              ) : null}
                            </View>
                          </TouchableOpacity>
                        );
                      })}
                    </View>
                  ))}
                </View>

                {/* Inline Collapsible Per-Day Detail & Clean Chronological Forecast Evolution */}
                {selectedDay
                  ? (() => {
                      const info = getHistAwareDay(selectedDay, histWindow, isFreePlan);
                      const histLbl = getHistWindowLabel(histWindow);
                      const todayRef =
                        calData?.forecast_drift?.issued_today || calData?.today || todayIso;
                      const isPastConsolidated = Boolean(
                        todayRef && selectedDay.date < todayRef
                      );
                      const targetMs = Date.parse(`${selectedDay.date}T00:00:00Z`);
                      const byIssued: Record<
                        string,
                        {
                          issued_date: string;
                          lead: number;
                          pct: number;
                          unc: number;
                          conf: string;
                          is_observed_anchor: boolean;
                        }
                      > = {};
                      const rawPts = Array.isArray(selectedDayDriftTarget?.points)
                        ? [...selectedDayDriftTarget.points]
                        : [];
                      const motorPct =
                        selectedDayDriftTarget?.motor_pct ??
                        selectedDay.motor_pct ??
                        (info.isForecast || info.isToday ? selectedDay.suitability_pct : null);
                      if (
                        !isPastConsolidated &&
                        !info.isHistorical &&
                        motorPct != null &&
                        todayRef &&
                        !rawPts.some((p) => p.issued_date === todayRef)
                      ) {
                        rawPts.push({
                          issued_date: todayRef,
                          suitability_pct: Number(motorPct),
                          uncertainty_pct:
                            selectedDayDriftTarget?.uncertainty_pct ??
                            selectedDay.uncertainty_pct ??
                            0,
                          confidence_level:
                            selectedDayDriftTarget?.confidence_level ??
                            selectedDay.confidence_level ??
                            "media",
                          is_observed_anchor: selectedDay.date === todayRef,
                        });
                      }
                      for (const p of rawPts) {
                        if (!p || !p.issued_date) continue;
                        const issIso = String(p.issued_date).slice(0, 10);
                        if (todayRef && issIso > todayRef) continue;
                        const issMs = Date.parse(`${issIso}T00:00:00Z`);
                        if (Number.isNaN(issMs)) continue;
                        const lead =
                          p.lead_days != null
                            ? Number(p.lead_days)
                            : !Number.isNaN(targetMs)
                            ? Math.round((targetMs - issMs) / 86400000)
                            : 0;
                        if (lead >= 0 && lead <= 14) {
                          byIssued[issIso] = {
                            issued_date: issIso,
                            lead,
                            pct: Number(p.suitability_pct),
                            unc:
                              p.uncertainty_pct != null ? Number(p.uncertainty_pct) : 0,
                            conf: String(p.confidence_level || "media"),
                            is_observed_anchor: Boolean(
                              p.is_observed_anchor || issIso === selectedDay.date
                            ),
                          };
                        }
                      }
                      const recorded = Object.keys(byIssued)
                        .sort()
                        .map((k) => byIssued[k]);
                      const watched = Boolean(watchedDays[dayWatchKey(selectedDay.date)]);
                      const isOffSeason = Boolean(
                        selectedDay.off_season || selectedDayDriftTarget?.off_season
                      );

                      const sourceTag = selectedDay.closed
                        ? "Ese día no se puede ir"
                        : isOffSeason
                        ? "Fuera de temporada"
                        : info.isToday
                        ? "Hoy · Tiempo real"
                        : info.isForecast
                        ? `Previsión ${
                            selectedDay.day_offset != null && selectedDay.day_offset > 0
                              ? `+${selectedDay.day_offset}d`
                              : "+10d"
                          }`
                        : info.isHistorical
                        ? `Serie histórica · ${histLbl}`
                        : "Observado";

                      const obsPctNum =
                        selectedDayDriftTarget?.motor_pct ??
                        selectedDay.motor_pct ??
                        selectedDay.suitability_pct;
                      const obsTxt =
                        obsPctNum != null && Number.isFinite(Number(obsPctNum))
                          ? `${Math.round(Number(obsPctNum))}%`
                          : "Sin dato";

                      // Plain-Spanish evolution summary for >= 2 recorded snapshots
                      let driftHeadline = "";
                      if (recorded.length >= 2) {
                        const firstRec = recorded[0];
                        const lastRec = recorded[recorded.length - 1];
                        const firstPct = Math.round(firstRec.pct);
                        const lastPct = Math.round(lastRec.pct);
                        const dTotal = lastPct - firstPct;
                        const absD = Math.abs(dTotal);
                        const spanDays = Math.max(
                          1,
                          Math.round(
                            (Date.parse(`${lastRec.issued_date}T00:00:00Z`) -
                              Date.parse(`${firstRec.issued_date}T00:00:00Z`)) /
                              86400000
                          )
                        );
                        const agoStr = spanDays === 1 ? "Ayer" : `Hace ${spanDays} días`;
                        if (absD < 3) {
                          const vals = recorded.map((r) => Math.round(r.pct));
                          driftHeadline = `Previsión estable: lleva ${recorded.length} días entre ${Math.min(...vals)} % y ${Math.max(...vals)} %.`;
                        } else {
                          const sign = dTotal > 0 ? "+" : "−";
                          driftHeadline = `${agoStr} apuntaba a ${firstPct} % y hoy marca ${lastPct} % (${sign}${absD} pts).`;
                        }
                      }

                      // Chronological SVG geometry (ONLY real recorded dates up to today)
                      const svgW = 340;
                      const svgH = 156;
                      const padL = 30;
                      const padR = 16;
                      const padT = 22;
                      const padB = 30;
                      const plotW = svgW - padL - padR;
                      const plotH = svgH - padT - padB;
                      const stepX =
                        recorded.length > 1 ? plotW / (recorded.length - 1) : 0;
                      const xAt = (idx: number) =>
                        recorded.length <= 1 ? padL + plotW / 2 : padL + stepX * idx;
                      const yAt = (v: number) =>
                        padT + plotH * (1 - Math.max(0, Math.min(100, v)) / 100);
                      const histY = yAt(info.histPct);
                      const polyPoints = recorded
                        .map(
                          (rec, idx) =>
                            `${xAt(idx).toFixed(1)},${yAt(rec.pct).toFixed(1)}`
                        )
                        .join(" ");

                      return (
                        <View style={styles.dayDrawerCard}>
                          <View style={styles.dayDrawerHead}>
                            <View style={{ flex: 1, gap: 3 }}>
                              <Text style={styles.dayDrawerTitle}>
                                {selectedDay.weekday ? `${selectedDay.weekday} ` : ""}
                                {formatShortDayEs(selectedDay.date)}
                              </Text>
                              <View style={styles.dayDrawerTagRow}>
                                <View
                                  style={[
                                    styles.daySourcePill,
                                    info.isToday && styles.daySourcePillToday,
                                    info.isHistorical && styles.daySourcePillHist,
                                  ]}
                                >
                                  <Text
                                    style={[
                                      styles.daySourcePillText,
                                      info.isToday && { color: LIGHT_THEME.terracotta },
                                      info.isHistorical && {
                                        color: LIGHT_THEME.historicalSlate,
                                      },
                                    ]}
                                  >
                                    {sourceTag}
                                  </Text>
                                </View>
                                {!isOffSeason &&
                                info.isForecast &&
                                selectedDay.confidence_level ? (
                                  <View style={styles.dayConfPill}>
                                    <View
                                      style={[
                                        styles.confDot,
                                        {
                                          backgroundColor:
                                            CONFIDENCE_COLORS[selectedDay.confidence_level] ||
                                            "#F59E0B",
                                        },
                                      ]}
                                    />
                                    <Text style={styles.dayConfPillText}>
                                      Previsión del tiempo: fiabilidad{" "}
                                      {String(
                                        selectedDay.confidence_label ||
                                          selectedDay.confidence_level
                                      ).toLowerCase()}
                                    </Text>
                                  </View>
                                ) : null}
                              </View>
                            </View>

                            <View style={styles.dayDrawerRightHead}>
                              <View style={styles.dayDrawerPctBox}>
                                <Text style={styles.dayDrawerPctVal}>
                                  {Math.round(info.displayPct)}%
                                </Text>
                              </View>
                              <TouchableOpacity
                                style={styles.dayDrawerCloseBtn}
                                onPress={() => setSelectedDayDate(null)}
                                hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}
                              >
                                <Ionicons name="close" size={16} color={LIGHT_THEME.muted} />
                              </TouchableOpacity>
                            </View>
                          </View>

                          {/* Bands, Precip & Harvest summary */}
                          <View style={styles.dayMetaBox}>
                            {isOffSeason ? (
                              <Text style={styles.dayMetaLine}>
                                Con buen tiempo puede salir algún ejemplar aislado, pero es poco
                                habitual en estas fechas.
                              </Text>
                            ) : null}

                            {!isOffSeason &&
                            calData?.forecast_unavailable &&
                            !info.isHistorical &&
                            selectedDay.date >= calData.today ? (
                              <Text style={styles.dayMetaLine}>
                                Ahora mismo no hay previsión: se muestra lo habitual en estas
                                fechas.
                              </Text>
                            ) : null}

                            {!isOffSeason &&
                            info.isForecast &&
                            selectedDay.band_low_pct != null &&
                            selectedDay.band_high_pct != null ? (
                              <Text style={styles.dayMetaLine}>
                                <Text style={styles.dayMetaStrong}>Banda previsión: </Text>
                                {Math.round(Number(selectedDay.band_low_pct))}–
                                {Math.round(Number(selectedDay.band_high_pct))}%
                                {selectedDay.uncertainty_pct != null &&
                                Number(selectedDay.uncertainty_pct) > 0
                                  ? ` (±${Math.round(Number(selectedDay.uncertainty_pct))}%)`
                                  : ""}
                              </Text>
                            ) : null}

                            {info.band ? (
                              <Text style={styles.dayMetaLine}>
                                <Text style={styles.dayMetaStrong}>
                                  Banda Serie histórica ({histLbl}):{" "}
                                </Text>
                                {Math.round(Number(info.band.low ?? info.histPct))}–
                                {Math.round(Number(info.band.high ?? info.histPct))}%
                                {info.band.spread != null
                                  ? ` (±${Math.round(Number(info.band.spread))}%)`
                                  : ""}
                              </Text>
                            ) : (
                              <Text style={styles.dayMetaLine}>
                                <Text style={styles.dayMetaStrong}>
                                  Serie histórica ({histLbl}):{" "}
                                </Text>
                                {Math.round(info.histPct)}%
                              </Text>
                            )}

                            <Text style={styles.dayMetaLine}>
                              <Text style={styles.dayMetaStrong}>Precipitación: </Text>
                              {Number(selectedDay.precip_mm || 0).toFixed(1)} mm
                              {selectedDay.harvests_kg && selectedDay.harvests_kg > 0
                                ? ` · Recolección registrada: ${selectedDay.harvests_kg.toFixed(2)} kg`
                                : ""}
                            </Text>
                          </View>

                          {/* Forecast Evolution / Drift Trajectory Section */}
                          <View style={styles.driftBox}>
                            <Text style={styles.driftTitle}>
                              Cómo ha cambiado la previsión de este día
                            </Text>

                            {isFreePlan ? (
                              <Text style={styles.driftEmptyText}>
                                La evolución diaria de la previsión está disponible en Pro
                                Recolector. Hoy muestra meteorología actual y el resto serie
                                histórica ({histLbl}).
                              </Text>
                            ) : isOffSeason && recorded.length < 2 ? (
                              <View style={styles.driftPastBox}>
                                <Text style={styles.driftPastText}>
                                  Fuera de temporada habitual para esta especie (
                                  {Math.round(info.displayPct)} %).
                                </Text>
                              </View>
                            ) : isPastConsolidated && recorded.length < 2 ? (
                              <View style={styles.driftPastBox}>
                                <Text style={styles.driftPastText}>
                                  Día consolidado · Observado {obsTxt} frente a serie histórica (
                                  {histLbl}) {Math.round(info.histPct)} %.
                                </Text>
                              </View>
                            ) : info.isHistorical && recorded.length === 0 ? (
                              <Text style={styles.driftEmptyText}>
                                Fuera de la ventana de previsión +10 días · Referencia de serie
                                histórica ({histLbl}: {Math.round(info.histPct)} %).
                              </Text>
                            ) : recorded.length === 1 ? (
                              <View style={styles.driftPastBox}>
                                <Text style={styles.driftPastText}>
                                  Primera previsión guardada hoy (
                                  {Math.round(recorded[0].pct)} %). Mañana verás aquí cómo
                                  evoluciona frente a la serie histórica ({histLbl}:{" "}
                                  {Math.round(info.histPct)} %).
                                </Text>
                              </View>
                            ) : recorded.length >= 2 ? (
                              <>
                                <Text style={styles.driftHeadlineText}>{driftHeadline}</Text>
                                <View style={styles.driftSvgWrap}>
                                  <Svg width="100%" height={svgH} viewBox={`0 0 ${svgW} ${svgH}`}>
                                    {[0, 25, 50, 75, 100].map((val) => {
                                      const y = yAt(val);
                                      return (
                                        <React.Fragment key={val}>
                                          <Line
                                            x1={padL}
                                            y1={y}
                                            x2={svgW - padR}
                                            y2={y}
                                            stroke={val === 0 ? "#CFC8B7" : "#ECE7DA"}
                                            strokeWidth={1}
                                            strokeDasharray={val > 0 ? "3 3" : undefined}
                                          />
                                          <SvgText
                                            x={padL - 5}
                                            y={y + 3}
                                            textAnchor="end"
                                            fontSize={8.5}
                                            fill="#7D786E"
                                          >
                                            {val}%
                                          </SvgText>
                                        </React.Fragment>
                                      );
                                    })}

                                    {/* Historical dashed reference line */}
                                    <Line
                                      x1={padL}
                                      y1={histY}
                                      x2={svgW - padR}
                                      y2={histY}
                                      stroke={LIGHT_THEME.historicalSlate}
                                      strokeWidth={1.5}
                                      strokeDasharray="4 3"
                                    />
                                    <SvgText
                                      x={svgW - padR - 2}
                                      y={histY < padT + 12 ? histY + 10 : histY - 4}
                                      textAnchor="end"
                                      fontSize={8.5}
                                      fontWeight="700"
                                      fill={LIGHT_THEME.historicalSlate}
                                    >
                                      Hist. {histLbl}: {Math.round(info.histPct)}%
                                    </SvgText>

                                    {/* Trajectory polyline */}
                                    <Polyline
                                      fill="none"
                                      stroke={LIGHT_THEME.moss}
                                      strokeWidth={2.3}
                                      strokeLinecap="round"
                                      strokeLinejoin="round"
                                      points={polyPoints}
                                    />

                                    {/* Real recorded chronological points with % labels */}
                                    {recorded.map((rec, idx) => {
                                      const cx = xAt(idx);
                                      const cy = yAt(rec.pct);
                                      const isLast = idx === recorded.length - 1;
                                      const col = rec.is_observed_anchor
                                        ? LIGHT_THEME.terracotta
                                        : isLast
                                        ? LIGHT_THEME.moss
                                        : CONFIDENCE_COLORS[rec.conf] || LIGHT_THEME.moss;
                                      const showDateTick =
                                        recorded.length <= 5 ||
                                        idx === 0 ||
                                        isLast ||
                                        idx % 2 === 0;
                                      const lblY = cy < padT + 14 ? cy + 14 : cy - 8;
                                      return (
                                        <React.Fragment key={rec.issued_date}>
                                          <Line
                                            x1={cx}
                                            y1={padT}
                                            x2={cx}
                                            y2={padT + plotH}
                                            stroke="#F1EDE2"
                                            strokeWidth={1}
                                          />
                                          {!isOffSeason && rec.unc > 0 ? (
                                            <Line
                                              x1={cx}
                                              y1={yAt(Math.min(100, rec.pct + rec.unc))}
                                              x2={cx}
                                              y2={yAt(Math.max(0, rec.pct - rec.unc))}
                                              stroke={col}
                                              strokeOpacity={0.42}
                                              strokeWidth={2.5}
                                              strokeLinecap="round"
                                            />
                                          ) : null}
                                          <Circle
                                            cx={cx}
                                            cy={cy}
                                            r={isLast ? 4.8 : 4.0}
                                            fill={col}
                                            stroke="#FFFFFF"
                                            strokeWidth={1.5}
                                          />
                                          <SvgText
                                            x={cx}
                                            y={lblY}
                                            textAnchor="middle"
                                            fontSize={8.5}
                                            fontWeight="700"
                                            fill={col}
                                          >
                                            {Math.round(rec.pct)}%
                                          </SvgText>
                                          {showDateTick ? (
                                            <SvgText
                                              x={cx}
                                              y={padT + plotH + 16}
                                              textAnchor="middle"
                                              fontSize={8.2}
                                              fontWeight={isLast ? "700" : "500"}
                                              fill={isLast ? LIGHT_THEME.text : "#7D786E"}
                                            >
                                              {isLast && rec.issued_date === todayRef
                                                ? "Hoy"
                                                : formatShortDayEs(rec.issued_date)}
                                            </SvgText>
                                          ) : null}
                                        </React.Fragment>
                                      );
                                    })}
                                  </Svg>
                                </View>
                                <Text style={styles.driftCaption}>
                                  Línea discontinua: serie histórica ({histLbl}).
                                </Text>
                              </>
                            ) : null}
                          </View>

                          {/* Drawer Action CTAs */}
                          <View style={styles.dayDrawerActions}>
                            <TouchableOpacity
                              style={styles.dayDrawerPrimaryBtn}
                              onPress={() => handleOpenDayInStudio(selectedDay)}
                              activeOpacity={0.84}
                            >
                              <Ionicons name="map-outline" size={15} color={LIGHT_THEME.onAccent} />
                              <Text style={styles.dayDrawerPrimaryText}>Abrir en Studio 3D</Text>
                            </TouchableOpacity>

                            <TouchableOpacity
                              style={[
                                styles.dayDrawerWatchBtn,
                                watched && styles.dayDrawerWatchBtnActive,
                              ]}
                              onPress={() => handleToggleDayWatch(selectedDay)}
                              activeOpacity={0.82}
                            >
                              <Ionicons
                                name={watched ? "notifications" : "notifications-outline"}
                                size={15}
                                color={watched ? LIGHT_THEME.mossDark : LIGHT_THEME.textSoft}
                              />
                              <Text
                                style={[
                                  styles.dayDrawerWatchText,
                                  watched && { color: LIGHT_THEME.mossDark },
                                ]}
                              >
                                {watched ? "Vigilando" : "Vigilar día"}
                              </Text>
                            </TouchableOpacity>
                          </View>
                        </View>
                      );
                    })()
                  : null}

                {/* Compact Border Legend placed BELOW the calendar grid */}
                <View style={styles.legendBox}>
                  <View style={styles.legendItemsRow}>
                    <View style={styles.legendItem}>
                      <View style={styles.swatchToday}>
                        <View style={styles.swatchTodayDot} />
                      </View>
                      <Text style={styles.legendText}>Hoy</Text>
                    </View>
                    {!isFreePlan ? (
                      <>
                        <View style={styles.legendItem}>
                          <View style={styles.swatchSolid} />
                          <Text style={styles.legendText}>Observado</Text>
                        </View>
                        <View style={styles.legendItem}>
                          <View style={styles.swatchForecast} />
                          <Text style={styles.legendText}>Previsión</Text>
                        </View>
                      </>
                    ) : null}
                    <View style={styles.legendItem}>
                      <View style={styles.swatchHistorical}>
                        <View style={styles.swatchHistoricalInner} />
                      </View>
                      <Text style={styles.legendText}>Serie histórica</Text>
                    </View>
                  </View>

                  <View style={styles.gradientStripWrap}>
                    <View style={styles.gradientStrip}>
                      {STEP_PALETTE.map((st, idx) => (
                        <View
                          key={idx}
                          style={[styles.gradientStep, { backgroundColor: st.bg }]}
                        />
                      ))}
                    </View>
                    <View style={styles.gradientLabels}>
                      <Text style={styles.gradientLabel}>0%</Text>
                      <Text style={styles.gradientLabel}>50%</Text>
                      <Text style={[styles.gradientLabel, { color: LIGHT_THEME.moss, fontWeight: "700" }]}>
                        70% óptima
                      </Text>
                      <Text style={styles.gradientLabel}>100%</Text>
                    </View>
                  </View>
                </View>
              </>
            )}
          </View>

          {/* Compact 14-Day Motor vs. Historical Sparkline Card */}
          {calData && (calData.days || []).length > 0 && !(category === "favoritos" && customZones.length === 0)
            ? (() => {
                const days = calData.days || [];
                const todayRef = calData.today || todayIso;
                const todayIdx = days.findIndex((d) => d.is_today || d.date === todayRef);
                const winSize = 14;
                const maxStart = Math.max(0, days.length - winSize);
                const startIdx =
                  todayIdx >= 0
                    ? Math.max(0, Math.min(maxStart, todayIdx - 3))
                    : 0;
                const slice = days.slice(startIdx, startIdx + winSize);
                const histLbl = getHistWindowLabel(histWindow);
                const fcInSlice = slice.filter((d) => !isFreePlan && d.is_forecast && !d.is_today);
                const allFcOffSeason =
                  fcInSlice.length > 0 && fcInSlice.every((d) => Boolean(d.off_season));

                const svgW = 340;
                const svgH = 128;
                const padL = 28;
                const padR = 12;
                const padT = 14;
                const padB = 24;
                const plotW = svgW - padL - padR;
                const plotH = svgH - padT - padB;
                const n = slice.length;
                const xAt = (i: number) =>
                  n <= 1 ? padL + plotW / 2 : padL + (plotW * i) / (n - 1);
                const yAt = (v: number) =>
                  padT + plotH * (1 - Math.max(0, Math.min(100, v)) / 100);

                const pointsData = slice.map((d) => {
                  const info = getHistAwareDay(d, histWindow, isFreePlan);
                  const isConsol = Boolean(todayRef && d.date <= todayRef);
                  const motorVal =
                    d.motor_pct != null
                      ? Number(d.motor_pct)
                      : !info.isHistorical
                      ? info.displayPct
                      : null;
                  return {
                    day: d,
                    histPct: info.histPct,
                    motorPct: isFreePlan && !isConsol ? null : motorVal,
                    isToday: info.isToday,
                    isConsol,
                  };
                });

                const histPoly = pointsData
                  .map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.histPct).toFixed(1)}`)
                  .join(" ");

                return (
                  <View style={styles.sparkCard}>
                    <View style={styles.sparkHead}>
                      <Text style={styles.sparkTitle}>Evolución diaria (14 días)</Text>
                      <Text style={styles.sparkSub}>
                        Motor Boletaria vs. serie histórica ({histLbl})
                      </Text>
                    </View>

                    {allFcOffSeason ? (
                      <View style={styles.sparkOffSeasonBox}>
                        <Text style={styles.sparkOffSeasonText}>
                          Fuera de temporada habitual para esta especie en estas fechas; los
                          valores se mantienen bajos.
                        </Text>
                        <TouchableOpacity
                          style={styles.sparkOffSeasonBtn}
                          onPress={() => setShowOffSeasonSparkline((v) => !v)}
                          activeOpacity={0.8}
                        >
                          <Text style={styles.sparkOffSeasonBtnText}>
                            {showOffSeasonSparkline ? "Ocultar gráfica" : "Ver gráfica igualmente"}
                          </Text>
                        </TouchableOpacity>
                      </View>
                    ) : null}

                    {!allFcOffSeason || showOffSeasonSparkline ? (
                      <>
                        <View style={styles.driftSvgWrap}>
                          <Svg width="100%" height={svgH} viewBox={`0 0 ${svgW} ${svgH}`}>
                            {[0, 50, 100].map((v) => {
                              const y = yAt(v);
                              return (
                                <React.Fragment key={v}>
                                  <Line
                                    x1={padL}
                                    y1={y}
                                    x2={svgW - padR}
                                    y2={y}
                                    stroke={v === 0 ? "#CFC8B7" : "#ECE7DA"}
                                    strokeWidth={1}
                                    strokeDasharray={v > 0 ? "3 3" : undefined}
                                  />
                                  <SvgText
                                    x={padL - 5}
                                    y={y + 3}
                                    textAnchor="end"
                                    fontSize={8}
                                    fill="#7D786E"
                                  >
                                    {v}%
                                  </SvgText>
                                </React.Fragment>
                              );
                            })}

                            {/* Historical dotted reference */}
                            <Polyline
                              fill="none"
                              stroke="#8A928C"
                              strokeWidth={1.6}
                              strokeDasharray="2.5 3"
                              points={histPoly}
                            />

                            {/* Motor Boletaria segments: solid <= today, dashed > today */}
                            {pointsData.map((p, i) => {
                              if (i === n - 1) return null;
                              const next = pointsData[i + 1];
                              if (p.motorPct == null || next.motorPct == null) return null;
                              const solid = p.isConsol && next.isConsol;
                              return (
                                <Line
                                  key={`seg-${p.day.date}`}
                                  x1={xAt(i)}
                                  y1={yAt(p.motorPct)}
                                  x2={xAt(i + 1)}
                                  y2={yAt(next.motorPct)}
                                  stroke={LIGHT_THEME.moss}
                                  strokeWidth={solid ? 2.3 : 1.9}
                                  strokeDasharray={solid ? undefined : "5 3.5"}
                                  strokeLinecap="round"
                                />
                              );
                            })}

                            {/* Clean points & sparse date ticks */}
                            {pointsData.map((p, i) => {
                              const cx = xAt(i);
                              const showTick =
                                p.isToday || i === 0 || i === n - 1 || i % 3 === 0;
                              return (
                                <React.Fragment key={p.day.date}>
                                  {p.isToday ? (
                                    <Line
                                      x1={cx}
                                      y1={padT}
                                      x2={cx}
                                      y2={padT + plotH}
                                      stroke={LIGHT_THEME.terracotta}
                                      strokeWidth={1.1}
                                      strokeDasharray="3 3"
                                      strokeOpacity={0.7}
                                    />
                                  ) : null}
                                  {p.motorPct != null ? (
                                    <Circle
                                      cx={cx}
                                      cy={yAt(p.motorPct)}
                                      r={p.isToday ? 4.2 : 3.2}
                                      fill={p.isToday ? LIGHT_THEME.terracotta : LIGHT_THEME.moss}
                                      stroke="#FAF8F2"
                                      strokeWidth={1.2}
                                    />
                                  ) : null}
                                  {showTick ? (
                                    <SvgText
                                      x={cx}
                                      y={padT + plotH + 15}
                                      textAnchor="middle"
                                      fontSize={8}
                                      fontWeight={p.isToday ? "700" : "500"}
                                      fill={p.isToday ? LIGHT_THEME.terracotta : "#7D786E"}
                                    >
                                      {p.isToday ? "Hoy" : String(p.day.day)}
                                    </SvgText>
                                  ) : null}
                                </React.Fragment>
                              );
                            })}
                          </Svg>
                        </View>
                        <Text style={styles.driftCaption}>
                          Toca cualquier día del calendario arriba para ver cómo ha cambiado su
                          previsión.
                        </Text>
                      </>
                    ) : null}
                  </View>
                );
              })()
            : null}

          {/* Gratis plan historical-series notice shown BEFORE Mejores días recomendados */}
          {isFreePlan ? (
            <View style={styles.freeHistCard}>
              <View style={styles.freeHistHead}>
                <View style={styles.freeHistIcon}>
                  <Ionicons name="time-outline" size={16} color={LIGHT_THEME.historicalSlate} />
                </View>
                <View style={{ flex: 1 }}>
                  <Text style={styles.freeHistTitle}>
                    Plan Gratis: permisos, cierres y hoy en tiempo real
                  </Text>
                  <Text style={styles.freeHistSub}>
                    Los permisos, zonas prohibidas y cierres son siempre gratuitos. Hoy usa
                    meteorología actual y el resto la serie histórica (2, 5 o 10 años). Con Pro
                    Recolector desbloqueas datos observados y previsión real a +10 días (los
                    límites comerciales se activan en otoño de 2027).
                  </Text>
                </View>
              </View>
              {onOpenPlans ? (
                <TouchableOpacity
                  style={styles.freeHistBtn}
                  onPress={() => {
                    Haptics.selectionAsync().catch(() => {});
                    onOpenPlans();
                  }}
                  activeOpacity={0.84}
                >
                  <Text style={styles.freeHistBtnText}>Ver planes y tarifa Fundadores</Text>
                  <Ionicons name="arrow-forward" size={14} color={LIGHT_THEME.onAccent} />
                </TouchableOpacity>
              ) : null}
            </View>
          ) : null}

          {/* Best Recommended Days Section */}
          {calData && !(category === "favoritos" && customZones.length === 0) ? (
            <View style={styles.bestCard}>
              <Text style={styles.bestTitle}>Mejores días recomendados</Text>
              <Text style={styles.bestRecText}>
                {calData.recommendation || "Sin recomendación disponible para este mes."}
              </Text>

              {bestDaysDetailed.length === 0 ? (
                <Text style={styles.bestEmptyText}>
                  No hay días destacados este mes para los parámetros elegidos.
                </Text>
              ) : (
                <View style={styles.bestList}>
                  {bestDaysDetailed.map((day) => {
                    const info = getHistAwareDay(day, histWindow, isFreePlan);
                    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(day.date);
                    const dateLabel = m
                      ? `${day.weekday || ""} ${Number(m[3])} ${(
                          MONTHS_ES[Number(m[2]) - 1] || ""
                        ).slice(0, 3)}`.trim()
                      : day.date;
                    const srcNote = info.isToday
                      ? "hoy"
                      : info.isForecast
                      ? "previsión +10d"
                      : info.isHistorical
                      ? `serie histórica (${getHistWindowLabel(histWindow)})`
                      : "observado";
                    const confDot =
                      info.isForecast && day.confidence_level
                        ? CONFIDENCE_COLORS[day.confidence_level] || "#F59E0B"
                        : null;
                    const uncLabel =
                      info.isForecast &&
                      day.uncertainty_pct != null &&
                      Number(day.uncertainty_pct) > 0
                        ? ` · ±${Math.round(Number(day.uncertainty_pct))}%`
                        : "";
                    return (
                      <TouchableOpacity
                        key={day.date}
                        style={styles.bestRow}
                        onPress={() => handleOpenDayInStudio(day)}
                        activeOpacity={0.8}
                      >
                        <View style={styles.bestRowLeft}>
                          <View style={styles.bestDateRow}>
                            {confDot ? (
                              <View style={[styles.confDot, { backgroundColor: confDot }]} />
                            ) : null}
                            <Text style={styles.bestRowDate}>{dateLabel}</Text>
                          </View>
                          <Text style={styles.bestRowMeta}>
                            {srcNote}
                            {uncLabel} · {Number(day.precip_mm ?? 0).toFixed(1)} mm
                          </Text>
                        </View>
                        <View style={styles.bestRowRight}>
                          <Text style={styles.bestRowPct}>
                            {Math.round(info.displayPct)}%
                          </Text>
                          <Ionicons
                            name="arrow-forward"
                            size={14}
                            color={LIGHT_THEME.moss}
                          />
                        </View>
                      </TouchableOpacity>
                    );
                  })}
                </View>
              )}
            </View>
          ) : null}
        </ScrollView>
      ) : (
        /* Permisos y QR View */
        <ScrollView
          style={styles.scroll}
          contentContainerStyle={styles.content}
          showsVerticalScrollIndicator={false}
        >
          <View style={styles.permitsHeaderRow}>
            <View style={{ flex: 1 }}>
              <Text style={styles.permitsTitle}>Cartera de permisos</Text>
              <Text style={styles.permitsSubtitle}>
                Toca cualquier licencia para abrir el código QR a pantalla completa en el monte.
              </Text>
            </View>
            <TouchableOpacity
              style={styles.addPermitBtn}
              onPress={() => setAddPermitOpen(true)}
              activeOpacity={0.85}
            >
              <Ionicons name="add" size={16} color={LIGHT_THEME.onAccent} />
              <Text style={styles.addPermitBtnText}>Añadir permiso</Text>
            </TouchableOpacity>
          </View>

          {permit503Error ? (
            <View style={styles.service503Banner}>
              <Ionicons name="cloud-offline-outline" size={16} color={LIGHT_THEME.danger} />
              <Text style={styles.service503Text}>{permit503Error}</Text>
              <TouchableOpacity onPress={() => setPermit503Error(null)}>
                <Ionicons name="close" size={15} color={LIGHT_THEME.danger} />
              </TouchableOpacity>
            </View>
          ) : null}

          {permits.length === 0 ? (
            <View style={styles.emptyPermitsCard}>
              <Ionicons name="qr-code-outline" size={30} color={LIGHT_THEME.muted} />
              <Text style={styles.emptyPermitsTitle}>Tu cartera está vacía</Text>
              <Text style={styles.emptyPermitsText}>
                Guarda los permisos y certificados de tus cotos micológicos para mostrarlos
                rápidamente en el campo.
              </Text>
              <TouchableOpacity
                style={styles.emptyAddBtn}
                onPress={() => setAddPermitOpen(true)}
              >
                <Text style={styles.emptyAddBtnText}>+ Añadir permiso</Text>
              </TouchableOpacity>
            </View>
          ) : (
            permits.map((p) => {
              const st = getPermitStatus(p);
              const qrPayload = [
                p.code,
                p.coto_name,
                p.holder_name || "",
                p.valid_from || "",
                p.valid_to || "",
              ].join("|");
              const quotaLabel =
                p.daily_quota_kg != null ? `${p.daily_quota_kg} kg/día` : "—";
              const busy = deletingPermitId === p.id;

              return (
                <TouchableOpacity
                  key={p.id}
                  style={styles.permitCard}
                  onPress={() => {
                    Haptics.selectionAsync().catch(() => {});
                    setActiveQrPermit(p);
                  }}
                  activeOpacity={0.86}
                >
                  <View style={styles.permitTopRow}>
                    <View style={styles.permitLeft}>
                      <View
                        style={[
                          styles.statusPill,
                          st.tone === "valid" && styles.statusPillValid,
                          st.tone === "soon" && styles.statusPillSoon,
                          st.tone === "expired" && styles.statusPillExpired,
                          st.tone === "demo" && styles.statusPillDemo,
                        ]}
                      >
                        <Text
                          style={[
                            styles.statusPillText,
                            st.tone === "valid" && styles.statusPillTextValid,
                            st.tone === "soon" && styles.statusPillTextSoon,
                            st.tone === "expired" && styles.statusPillTextExpired,
                            st.tone === "demo" && styles.statusPillTextDemo,
                          ]}
                        >
                          {st.label}
                        </Text>
                      </View>

                      <Text style={styles.permitCotoName}>{p.coto_name}</Text>

                      <View style={styles.permitMetaBlock}>
                        <Text style={styles.permitMetaLine}>
                          <Text style={styles.permitMetaKey}>Municipio: </Text>
                          {p.municipality || "—"}
                        </Text>
                        <Text style={styles.permitMetaLine}>
                          <Text style={styles.permitMetaKey}>Titular: </Text>
                          {p.holder_name || "—"}
                        </Text>
                        <Text style={styles.permitMetaLine}>
                          <Text style={styles.permitMetaKey}>Vigencia: </Text>
                          {formatDateEs(p.valid_from)} – {formatDateEs(p.valid_to)}
                        </Text>
                        <Text style={styles.permitMetaLine}>
                          <Text style={styles.permitMetaKey}>Cupo diario: </Text>
                          {quotaLabel}
                        </Text>
                      </View>

                      <Text style={styles.permitCodeText}>{p.code}</Text>
                    </View>

                    <View style={styles.permitQrThumb}>
                      <DeterministicQrSvg value={qrPayload} pixelSize={84} />
                    </View>
                  </View>

                  {p.is_demo ? (
                    <View style={styles.demoPermitWarnBox}>
                      <Ionicons name="warning-outline" size={14} color={LIGHT_THEME.amber} />
                      <Text style={styles.demoPermitWarnText}>
                        Permiso de muestra: no es válido en el monte ni autoriza la recolección.
                      </Text>
                    </View>
                  ) : null}

                  <View style={styles.permitActionsRow}>
                    <View style={styles.qrInspectHint}>
                      <Ionicons name="expand-outline" size={14} color={LIGHT_THEME.moss} />
                      <Text style={styles.qrInspectHintText}>
                        Tocar para QR de inspección
                      </Text>
                    </View>

                    <TouchableOpacity
                      style={styles.permitDelBtn}
                      onPress={() => handleDeletePermit(p)}
                      disabled={busy}
                      hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}
                    >
                      {busy ? (
                        <ActivityIndicator size="small" color={LIGHT_THEME.danger} />
                      ) : (
                        <Ionicons name="trash-outline" size={15} color={LIGHT_THEME.danger} />
                      )}
                    </TouchableOpacity>
                  </View>
                </TouchableOpacity>
              );
            })
          )}

          <Text style={styles.permitDisclaimer}>
            Los códigos visuales son identificadores deterministas generados a partir de los datos
            de tu permiso; no sustituyen al documento oficial del coto.
          </Text>
        </ScrollView>
      )}

      {/* Selector Picker Modal */}
      <BottomSheetModal
        visible={pickerOpen !== null}
        onClose={() => setPickerOpen(null)}
        sheetStyle={styles.pickerSheet}
        header={
          <View style={styles.pickerHeader}>
            <Text style={styles.pickerTitle}>
              {pickerOpen === "category"
                ? "Categoría"
                : pickerOpen === "zone"
                ? "Zona"
                : "Especie"}
            </Text>
            <TouchableOpacity onPress={() => setPickerOpen(null)}>
              <Ionicons name="close" size={20} color={LIGHT_THEME.textSoft} />
            </TouchableOpacity>
          </View>
        }
      >

        {pickerOpen === "category" ? (
          <View style={styles.pickerList}>
            {(
              [
                { id: "comarcas" as CategoryKey, label: "Comarcas" },
                { id: "favoritos" as CategoryKey, label: "Mis zonas favoritas" },
              ] as const
            ).map((item) => {
              const active = category === item.id;
              return (
                <TouchableOpacity
                  key={item.id}
                  style={[styles.pickerOption, active && styles.pickerOptionActive]}
                  onPress={() => handleSelectCategory(item.id)}
                >
                  <Text
                    style={[
                      styles.pickerOptionText,
                      active && styles.pickerOptionTextActive,
                    ]}
                  >
                    {item.label}
                  </Text>
                  {active ? (
                    <Ionicons name="checkmark" size={18} color={LIGHT_THEME.moss} />
                  ) : null}
                </TouchableOpacity>
              );
            })}
          </View>
        ) : null}

        {pickerOpen === "zone" ? (
          <ScrollView style={styles.pickerScroll}>
            {zoneOptions.map((item) => {
              const active = selectedZoneId === item.id;
              return (
                <TouchableOpacity
                  key={item.id}
                  style={[styles.pickerOption, active && styles.pickerOptionActive]}
                  onPress={() => handleSelectZone(item.id)}
                >
                  <Text
                    style={[
                      styles.pickerOptionText,
                      active && styles.pickerOptionTextActive,
                    ]}
                  >
                    {item.label}
                  </Text>
                  {active ? (
                    <Ionicons name="checkmark" size={18} color={LIGHT_THEME.moss} />
                  ) : null}
                </TouchableOpacity>
              );
            })}
          </ScrollView>
        ) : null}

        {pickerOpen === "species" ? (
          <View style={styles.pickerList}>
            {SPECIES_GROUPS.map((grp) => (
              <View key={grp.key} style={{ gap: 4 }}>
                <Text
                  style={{
                    color: LIGHT_THEME.muted,
                    fontSize: 10,
                    fontWeight: "700",
                    letterSpacing: 0.8,
                    marginTop: grp.key === "otras_setas" ? 8 : 0,
                    paddingHorizontal: 4,
                  }}
                >
                  {grp.title}
                </Text>
                {grp.items.map((sp) => {
                  const active = selectedSpecies === sp.id;
                  return (
                    <TouchableOpacity
                      key={sp.id}
                      style={[styles.pickerOption, active && styles.pickerOptionActive]}
                      onPress={() => handleSelectSpecies(sp.id)}
                    >
                      <View style={{ flex: 1 }}>
                        <Text
                          style={[
                            styles.pickerOptionText,
                            sp.group === "boletus" && styles.italicText,
                            active && styles.pickerOptionTextActive,
                          ]}
                        >
                          {sp.name}
                        </Text>
                        {sp.validationStage === "modelo_ecologico" ? (
                          <Text style={{ color: LIGHT_THEME.muted, fontSize: 10.5, marginTop: 1 }}>
                            {sp.seasonLabel} · Modelo ecológico
                          </Text>
                        ) : null}
                      </View>
                      {active ? (
                        <Ionicons name="checkmark" size={18} color={LIGHT_THEME.moss} />
                      ) : null}
                    </TouchableOpacity>
                  );
                })}
              </View>
            ))}
          </View>
        ) : null}
      </BottomSheetModal>

      {/* Full-Screen High-Contrast QR Inspection Modal */}
      <Modal
        visible={activeQrPermit !== null}
        animationType="slide"
        presentationStyle="fullScreen"
        onRequestClose={() => setActiveQrPermit(null)}
      >
        {activeQrPermit ? (
          <View style={styles.qrModalRoot}>
            <View style={styles.qrModalTopBar}>
              <Text style={styles.qrModalBrand}>BOLETARIA · LICENCIA MICOLÓGICA</Text>
              <TouchableOpacity
                style={styles.qrModalCloseIcon}
                onPress={() => setActiveQrPermit(null)}
              >
                <Ionicons name="close" size={22} color="#111111" />
              </TouchableOpacity>
            </View>

            <ScrollView
              contentContainerStyle={styles.qrModalBody}
              showsVerticalScrollIndicator={false}
            >
              {(() => {
                const st = getPermitStatus(activeQrPermit);
                const qrPayload = [
                  activeQrPermit.code,
                  activeQrPermit.coto_name,
                  activeQrPermit.holder_name || "",
                  activeQrPermit.valid_from || "",
                  activeQrPermit.valid_to || "",
                ].join("|");
                return (
                  <>
                    <View
                      style={[
                        styles.qrStatusChip,
                        (st.tone === "valid" || st.tone === "soon") && styles.qrStatusChipValid,
                        st.tone === "expired" && styles.qrStatusChipExpired,
                        st.tone === "demo" && styles.qrStatusChipDemo,
                      ]}
                    >
                      <Text
                        style={[
                          styles.qrStatusChipText,
                          (st.tone === "valid" || st.tone === "soon") && { color: "#1B5E36" },
                          st.tone === "expired" && { color: "#B91C1C" },
                          st.tone === "demo" && { color: "#92400E" },
                        ]}
                      >
                        {st.label.toUpperCase()}
                      </Text>
                    </View>

                    <Text style={styles.qrModalCoto}>{activeQrPermit.coto_name}</Text>

                    {activeQrPermit.is_demo ? (
                      <View style={styles.qrDemoWarnBanner}>
                        <Ionicons name="warning" size={18} color="#92400E" />
                        <Text style={styles.qrDemoWarnText}>
                          Permiso de muestra: no es válido en el monte ni autoriza la recolección.
                        </Text>
                      </View>
                    ) : null}

                    <View style={styles.qrFrame}>
                      <DeterministicQrSvg value={qrPayload} pixelSize={236} />
                    </View>

                    <View style={styles.qrCodeBox}>
                      <Text style={styles.qrCodeCaption}>CÓDIGO DE PERMISO</Text>
                      <Text style={styles.qrCodeLarge} selectable>
                        {activeQrPermit.code}
                      </Text>
                    </View>

                    <View style={styles.qrDetailsTable}>
                      <View style={styles.qrDetailRow}>
                        <Text style={styles.qrDetailKey}>Titular</Text>
                        <Text style={styles.qrDetailVal}>
                          {activeQrPermit.holder_name || "No indicado"}
                        </Text>
                      </View>
                      <View style={styles.qrDetailRow}>
                        <Text style={styles.qrDetailKey}>Municipio</Text>
                        <Text style={styles.qrDetailVal}>
                          {activeQrPermit.municipality || "No indicado"}
                        </Text>
                      </View>
                      <View style={styles.qrDetailRow}>
                        <Text style={styles.qrDetailKey}>Vigencia</Text>
                        <Text style={styles.qrDetailVal}>
                          {formatDateEs(activeQrPermit.valid_from)} –{" "}
                          {formatDateEs(activeQrPermit.valid_to)}
                        </Text>
                      </View>
                      <View style={[styles.qrDetailRow, { borderBottomWidth: 0 }]}>
                        <Text style={styles.qrDetailKey}>Cupo diario</Text>
                        <Text style={styles.qrDetailVal}>
                          {activeQrPermit.daily_quota_kg != null
                            ? `${activeQrPermit.daily_quota_kg} kg / día`
                            : "—"}
                        </Text>
                      </View>
                    </View>

                    <TouchableOpacity
                      style={styles.qrModalCloseBtn}
                      onPress={() => setActiveQrPermit(null)}
                      activeOpacity={0.85}
                    >
                      <Text style={styles.qrModalCloseBtnText}>Cerrar vista de inspección</Text>
                    </TouchableOpacity>
                  </>
                );
              })()}
            </ScrollView>
          </View>
        ) : null}
      </Modal>

      {/* Add Permit Modal (static dim backdrop + fluid swipe-down with haptic feedback) */}
      <BottomSheetModal
        visible={addPermitOpen}
        onClose={() => setAddPermitOpen(false)}
        sheetStyle={styles.formSheet}
        avoidKeyboard
        scrollAtTop={permitScrollAtTop}
        header={
          <View style={styles.pickerHeader}>
            <Text style={styles.pickerTitle}>Añadir permiso</Text>
            <TouchableOpacity
              onPress={() => {
                Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {});
                setAddPermitOpen(false);
              }}
            >
              <Ionicons name="close" size={20} color={LIGHT_THEME.textSoft} />
            </TouchableOpacity>
          </View>
        }
      >
        <ScrollView
          style={styles.formScroll}
          contentContainerStyle={{ gap: 11, paddingBottom: 12 }}
          keyboardShouldPersistTaps="handled"
          scrollEventThrottle={16}
          onScroll={(e) => setPermitScrollAtTop(e.nativeEvent.contentOffset.y <= 2)}
        >
          <View style={styles.fieldGroup}>
            <Text style={styles.fieldLabel}>Coto o certificado *</Text>
            <TextInput
              value={draftCoto}
              onChangeText={setDraftCoto}
              placeholder="Ej. Coto Micológico de Rascafría"
              placeholderTextColor={LIGHT_THEME.muted}
              style={styles.input}
            />
          </View>

          <View style={styles.fieldRow}>
            <View style={[styles.fieldGroup, { flex: 1 }]}>
              <Text style={styles.fieldLabel}>Municipio</Text>
              <TextInput
                value={draftMunicipality}
                onChangeText={setDraftMunicipality}
                placeholder="Rascafría (Madrid)"
                placeholderTextColor={LIGHT_THEME.muted}
                style={styles.input}
              />
            </View>
            <View style={[styles.fieldGroup, { flex: 1 }]}>
              <Text style={styles.fieldLabel}>Titular</Text>
              <TextInput
                value={draftHolder}
                onChangeText={setDraftHolder}
                placeholder="Nombre completo"
                placeholderTextColor={LIGHT_THEME.muted}
                style={styles.input}
              />
            </View>
          </View>

          <View style={styles.fieldRow}>
            <View style={[styles.fieldGroup, { flex: 1.4 }]}>
              <Text style={styles.fieldLabel}>Código del permiso *</Text>
              <TextInput
                value={draftCode}
                onChangeText={setDraftCode}
                placeholder="CM-RAS-2026-0123"
                placeholderTextColor={LIGHT_THEME.muted}
                autoCapitalize="characters"
                style={[styles.input, styles.monoInput]}
              />
            </View>
            <View style={[styles.fieldGroup, { flex: 0.7 }]}>
              <Text style={styles.fieldLabel}>Cupo (kg)</Text>
              <TextInput
                value={draftQuota}
                onChangeText={setDraftQuota}
                placeholder="5"
                placeholderTextColor={LIGHT_THEME.muted}
                keyboardType="decimal-pad"
                style={styles.input}
              />
            </View>
          </View>

          <View style={styles.fieldRow}>
            <View style={[styles.fieldGroup, { flex: 1 }]}>
              <Text style={styles.fieldLabel}>Válido desde</Text>
              <TextInput
                value={draftFrom}
                onChangeText={setDraftFrom}
                placeholder="YYYY-MM-DD"
                placeholderTextColor={LIGHT_THEME.muted}
                style={[styles.input, styles.monoInput]}
              />
            </View>
            <View style={[styles.fieldGroup, { flex: 1 }]}>
              <Text style={styles.fieldLabel}>Válido hasta</Text>
              <TextInput
                value={draftTo}
                onChangeText={setDraftTo}
                placeholder="YYYY-MM-DD"
                placeholderTextColor={LIGHT_THEME.muted}
                style={[styles.input, styles.monoInput]}
              />
            </View>
          </View>

          <View style={styles.formBtnRow}>
            <TouchableOpacity
              style={styles.formCancelBtn}
              onPress={() => setAddPermitOpen(false)}
              disabled={savingPermit}
            >
              <Text style={styles.formCancelText}>Cancelar</Text>
            </TouchableOpacity>
            <TouchableOpacity
              style={[styles.formSaveBtn, savingPermit && { opacity: 0.65 }]}
              onPress={handleSavePermit}
              disabled={savingPermit}
            >
              {savingPermit ? (
                <ActivityIndicator size="small" color={LIGHT_THEME.onAccent} />
              ) : (
                <Text style={styles.formSaveText}>Guardar permiso</Text>
              )}
            </TouchableOpacity>
          </View>
        </ScrollView>
      </BottomSheetModal>

      {/* Long-Press Daily Evolution Notification Modal */}
      <BottomSheetModal
        visible={dayWatchTarget !== null}
        onClose={() => setDayWatchTarget(null)}
        sheetStyle={styles.pickerSheet}
        header={
          <View style={styles.pickerHeader}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
              <Ionicons name="notifications-outline" size={18} color={LIGHT_THEME.moss} />
              <Text style={styles.pickerTitle}>Seguimiento diario del día</Text>
            </View>
            <TouchableOpacity onPress={() => setDayWatchTarget(null)}>
              <Ionicons name="close" size={20} color={LIGHT_THEME.textSoft} />
            </TouchableOpacity>
          </View>
        }
      >
        {dayWatchTarget ? (() => {
          const alreadyWatched = Boolean(watchedDays[dayWatchKey(dayWatchTarget.date)]);
          const watchInfo = getHistAwareDay(dayWatchTarget, histWindow, isFreePlan);
          return (
            <View style={styles.watchSheetBody}>
              <View style={styles.watchSummaryBox}>
                <View style={{ flex: 1 }}>
                  <Text style={styles.watchDateTitle}>{formatDateEs(dayWatchTarget.date)}</Text>
                  <Text style={styles.watchZoneMeta}>
                    {selectedZoneLabel} ·{" "}
                    {SPECIES_OPTIONS.find((s) => s.id === selectedSpecies)?.name || selectedSpecies}
                  </Text>
                </View>
                <View style={styles.watchPctBadge}>
                  <Text style={styles.watchPctText}>
                    {Math.round(watchInfo.displayPct)}%
                  </Text>
                </View>
              </View>

              <Text style={styles.watchDesc}>
                Recibe una notificación diaria con la evolución de la idoneidad estimada para este
                día conforme se actualice la meteorología.
              </Text>

              <TouchableOpacity
                style={[styles.watchActionBtn, alreadyWatched && styles.watchActionBtnOff]}
                onPress={() => handleToggleDayWatch(dayWatchTarget)}
                activeOpacity={0.85}
              >
                <Ionicons
                  name={alreadyWatched ? "notifications-off-outline" : "notifications-outline"}
                  size={17}
                  color={alreadyWatched ? LIGHT_THEME.danger : LIGHT_THEME.onAccent}
                />
                <Text
                  style={[
                    styles.watchActionText,
                    alreadyWatched && { color: LIGHT_THEME.danger },
                  ]}
                >
                  {alreadyWatched
                    ? "Desactivar notificación diaria"
                    : "Recibir evolución diaria de este día"}
                </Text>
              </TouchableOpacity>

              <TouchableOpacity
                style={styles.watchMapBtn}
                onPress={() => {
                  const target = dayWatchTarget;
                  setDayWatchTarget(null);
                  handleOpenDayInStudio(target);
                }}
                activeOpacity={0.82}
              >
                <Ionicons name="map-outline" size={15} color={LIGHT_THEME.mossDark} />
                <Text style={styles.watchMapText}>Ver este día en Studio 3D</Text>
              </TouchableOpacity>
            </View>
          );
        })() : null}
      </BottomSheetModal>
    </View>
  );
}

const cardShadow = Platform.select({
  ios: {
    shadowColor: "#1A241E",
    shadowOpacity: 0.06,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 3 },
  },
  android: {
    elevation: 2,
  },
  default: {},
});

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: LIGHT_THEME.bg },
  topHeader: {
    paddingHorizontal: 16,
    paddingTop: 12,
    paddingBottom: 10,
    borderBottomWidth: 1,
    borderBottomColor: LIGHT_THEME.border,
    backgroundColor: LIGHT_THEME.panelHeader,
  },
  segmentWrap: {
    flexDirection: "row",
    backgroundColor: LIGHT_THEME.panelSoft,
    borderRadius: 12,
    padding: 4,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    gap: 4,
  },
  segmentBtn: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    paddingVertical: 9,
    borderRadius: 9,
  },
  segmentBtnActive: {
    backgroundColor: LIGHT_THEME.moss,
  },
  segmentText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 13.5,
    fontWeight: "700",
  },
  segmentTextActive: {
    color: LIGHT_THEME.onAccent,
  },
  countPill: {
    minWidth: 20,
    height: 18,
    paddingHorizontal: 6,
    borderRadius: 999,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    alignItems: "center",
    justifyContent: "center",
  },
  countPillActive: {
    backgroundColor: "rgba(250, 249, 245, 0.22)",
    borderColor: "transparent",
  },
  countPillText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 11,
    fontWeight: "700",
  },
  countPillTextActive: {
    color: LIGHT_THEME.onAccent,
  },
  scroll: { flex: 1 },
  content: { padding: 16, gap: 14, paddingBottom: 32 },

  // Selectors
  selectorCard: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 16,
    padding: 13,
    gap: 10,
    ...cardShadow,
  },
  selectorRowTwo: { flexDirection: "row", gap: 10 },
  selectorCol: { flex: 1, gap: 5 },
  selectorFull: { gap: 5 },
  selectorLabel: {
    color: LIGHT_THEME.muted,
    fontSize: 11,
    fontWeight: "700",
    textTransform: "uppercase",
    letterSpacing: 0.6,
  },
  selectBox: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    borderRadius: 10,
    paddingHorizontal: 11,
    paddingVertical: 10,
  },
  selectBoxFav: {
    borderColor: LIGHT_THEME.pinkBorder,
    backgroundColor: LIGHT_THEME.pinkSoft,
  },
  selectValue: {
    color: LIGHT_THEME.text,
    fontSize: 13.5,
    fontWeight: "600",
    flex: 1,
  },
  italicText: { fontStyle: "italic" },

  // Notice banner
  noticeBanner: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 11,
    paddingHorizontal: 12,
    paddingVertical: 9,
  },
  noticeText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 12.5,
    fontWeight: "600",
    flex: 1,
  },

  // Calendar card
  calendarCard: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 16,
    padding: 13,
    gap: 12,
    ...cardShadow,
  },
  monthBar: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  monthNavBtn: {
    paddingHorizontal: 10,
    paddingVertical: 7,
    borderRadius: 9,
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
  },
  monthNavText: {
    color: LIGHT_THEME.text,
    fontSize: 12.5,
    fontWeight: "600",
  },
  monthTitle: {
    color: LIGHT_THEME.text,
    fontSize: 18,
    fontWeight: "700",
    fontFamily: SERIF_FONT,
    letterSpacing: -0.3,
    textAlign: "center",
    flex: 1,
  },
  histWindowBar: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
    paddingTop: 2,
  },
  histWindowLabel: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
    fontWeight: "700",
  },
  histWindowPills: {
    flexDirection: "row",
    backgroundColor: LIGHT_THEME.panelSoft,
    borderRadius: 9,
    padding: 3,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    gap: 3,
  },
  histWindowPill: {
    paddingHorizontal: 9,
    paddingVertical: 5,
    borderRadius: 7,
  },
  histWindowPillActive: {
    backgroundColor: LIGHT_THEME.historicalSlate,
  },
  histWindowPillText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 11.5,
    fontWeight: "700",
  },
  histWindowPillTextActive: {
    color: LIGHT_THEME.onAccent,
  },
  monthConfBar: {
    flexDirection: "row",
    alignItems: "center",
    gap: 7,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 10,
    paddingHorizontal: 10,
    paddingVertical: 7,
  },
  confDot: {
    width: 7,
    height: 7,
    borderRadius: 3.5,
  },
  monthConfText: {
    flex: 1,
    color: LIGHT_THEME.textSoft,
    fontSize: 11.5,
    lineHeight: 15.5,
  },
  monthConfStrong: {
    color: LIGHT_THEME.text,
    fontWeight: "700",
  },
  inlineLoadingRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
  },
  inlineLoadingText: {
    color: LIGHT_THEME.muted,
    fontSize: 12,
  },
  calStateBox: {
    paddingVertical: 26,
    paddingHorizontal: 12,
    alignItems: "center",
    gap: 8,
  },
  calStateTitle: {
    color: LIGHT_THEME.text,
    fontSize: 15,
    fontWeight: "700",
  },
  calStateText: {
    color: LIGHT_THEME.muted,
    fontSize: 13,
    textAlign: "center",
    lineHeight: 18,
  },
  retryBtn: {
    marginTop: 4,
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 9,
    backgroundColor: LIGHT_THEME.moss,
  },
  retryBtnText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 12.5,
    fontWeight: "700",
  },
  dowRow: {
    flexDirection: "row",
    gap: 5,
  },
  dowLabel: {
    flex: 1,
    textAlign: "center",
    color: LIGHT_THEME.muted,
    fontSize: 11,
    fontWeight: "700",
    letterSpacing: 0.5,
  },
  gridWrap: {
    gap: 5,
  },
  weekRow: {
    flexDirection: "row",
    gap: 5,
  },
  emptyCell: {
    flex: 1,
    minHeight: 54,
  },
  dayCell: {
    flex: 1,
    minHeight: 56,
    borderRadius: 9,
    paddingHorizontal: 4,
    paddingVertical: 4,
    justifyContent: "space-between",
    position: "relative",
    overflow: "hidden",
  },
  dayCellSelected: {
    transform: [{ scale: 1.03 }],
  },
  historicalInnerRing: {
    position: "absolute",
    top: 2,
    right: 2,
    bottom: 2,
    left: 2,
    borderRadius: 6,
    borderWidth: 1,
  },
  cellTopRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  cellBadgeRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 2,
  },
  cellConfDot: {
    width: 5,
    height: 5,
    borderRadius: 2.5,
  },
  cellDayNum: {
    fontSize: 11.5,
    fontWeight: "700",
  },
  todayDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: LIGHT_THEME.terracotta,
  },
  cellBottomBlock: {
    alignItems: "flex-start",
  },
  cellPctText: {
    fontSize: 11,
    fontWeight: "700",
  },
  cellUncText: {
    fontSize: 8.5,
    fontWeight: "600",
    lineHeight: 10,
  },

  // Inline Per-Day Detail & Forecast Drift Drawer
  dayDrawerCard: {
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    borderRadius: 13,
    padding: 12,
    gap: 10,
    marginTop: 4,
  },
  dayDrawerHead: {
    flexDirection: "row",
    alignItems: "flex-start",
    justifyContent: "space-between",
    gap: 10,
  },
  dayDrawerTitle: {
    color: LIGHT_THEME.text,
    fontSize: 16.5,
    fontWeight: "700",
    fontFamily: SERIF_FONT,
    textTransform: "capitalize",
  },
  dayDrawerTagRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    gap: 6,
  },
  daySourcePill: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 999,
    paddingHorizontal: 8,
    paddingVertical: 2,
  },
  daySourcePillToday: {
    backgroundColor: "rgba(201, 100, 66, 0.12)",
    borderColor: "rgba(201, 100, 66, 0.35)",
  },
  daySourcePillHist: {
    backgroundColor: "rgba(60, 110, 143, 0.12)",
    borderColor: "rgba(60, 110, 143, 0.35)",
  },
  daySourcePillText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 10.5,
    fontWeight: "700",
  },
  dayConfPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 999,
    paddingHorizontal: 8,
    paddingVertical: 2,
  },
  dayConfPillText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 10.5,
    fontWeight: "600",
  },
  dayDrawerRightHead: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  dayDrawerPctBox: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 9,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  dayDrawerPctVal: {
    color: LIGHT_THEME.mossDark,
    fontSize: 15,
    fontWeight: "800",
  },
  dayDrawerCloseBtn: {
    width: 26,
    height: 26,
    borderRadius: 13,
    backgroundColor: LIGHT_THEME.panelSoft,
    alignItems: "center",
    justifyContent: "center",
  },
  dayMetaBox: {
    gap: 4,
    paddingTop: 4,
    borderTopWidth: 1,
    borderTopColor: LIGHT_THEME.border,
  },
  dayMetaLine: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12,
    lineHeight: 16.5,
  },
  dayMetaStrong: {
    color: LIGHT_THEME.text,
    fontWeight: "700",
  },
  driftBox: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 11,
    padding: 10,
    gap: 6,
  },
  driftTitle: {
    color: LIGHT_THEME.text,
    fontSize: 12,
    fontWeight: "700",
  },
  driftHeadlineText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12,
    lineHeight: 16.5,
    fontWeight: "600",
  },
  sparkCard: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 12,
    padding: 12,
    gap: 8,
  },
  sparkHead: {
    gap: 2,
  },
  sparkTitle: {
    color: LIGHT_THEME.text,
    fontSize: 14,
    fontWeight: "700",
    fontFamily: SERIF_FONT,
  },
  sparkSub: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
  },
  sparkOffSeasonBox: {
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderLeftWidth: 3,
    borderLeftColor: LIGHT_THEME.historicalSlate,
    paddingHorizontal: 10,
    paddingVertical: 8,
    gap: 6,
  },
  sparkOffSeasonText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 11.5,
    lineHeight: 16,
  },
  sparkOffSeasonBtn: {
    alignSelf: "flex-start",
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    backgroundColor: LIGHT_THEME.panel,
  },
  sparkOffSeasonBtnText: {
    color: LIGHT_THEME.text,
    fontSize: 11,
    fontWeight: "700",
  },
  driftSvgWrap: {
    width: "100%",
    overflow: "hidden",
  },
  driftCaption: {
    color: LIGHT_THEME.muted,
    fontSize: 10.5,
    lineHeight: 14,
  },
  driftEmptyText: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
    lineHeight: 16.5,
  },
  driftPastBox: {
    backgroundColor: LIGHT_THEME.panelSoft,
    borderRadius: 8,
    paddingHorizontal: 10,
    paddingVertical: 8,
  },
  driftPastText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 11.5,
    lineHeight: 16.5,
    fontWeight: "600",
  },
  dayDrawerActions: {
    flexDirection: "row",
    gap: 8,
    paddingTop: 2,
  },
  dayDrawerPrimaryBtn: {
    flex: 1.3,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    backgroundColor: LIGHT_THEME.moss,
    borderRadius: 10,
    paddingVertical: 10,
  },
  dayDrawerPrimaryText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 12.5,
    fontWeight: "700",
  },
  dayDrawerWatchBtn: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 5,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    borderRadius: 10,
    paddingVertical: 10,
  },
  dayDrawerWatchBtnActive: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderColor: LIGHT_THEME.accentBorder,
  },
  dayDrawerWatchText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12.5,
    fontWeight: "700",
  },

  // Compact legend below grid
  legendBox: {
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 12,
    padding: 11,
    gap: 9,
    marginTop: 2,
  },
  legendItemsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    columnGap: 14,
    rowGap: 7,
  },
  legendItem: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  legendText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12,
    fontWeight: "600",
  },
  swatchToday: {
    width: 15,
    height: 15,
    borderRadius: 4,
    backgroundColor: "#F7F5EE",
    borderWidth: 2.5,
    borderColor: LIGHT_THEME.terracotta,
    alignItems: "center",
    justifyContent: "center",
  },
  swatchTodayDot: {
    width: 4,
    height: 4,
    borderRadius: 2,
    backgroundColor: LIGHT_THEME.terracotta,
  },
  swatchSolid: {
    width: 15,
    height: 15,
    borderRadius: 4,
    backgroundColor: "#F7F5EE",
    borderWidth: 1.5,
    borderColor: "#9A9386",
  },
  swatchForecast: {
    width: 15,
    height: 15,
    borderRadius: 4,
    backgroundColor: "#FFF7F4",
    borderWidth: 2,
    borderStyle: "dashed",
    borderColor: LIGHT_THEME.terracotta,
  },
  swatchHistorical: {
    width: 15,
    height: 15,
    borderRadius: 4,
    backgroundColor: "rgba(60, 110, 143, 0.10)",
    borderWidth: 2.2,
    borderColor: LIGHT_THEME.historicalSlate,
    alignItems: "center",
    justifyContent: "center",
  },
  swatchHistoricalInner: {
    width: 7,
    height: 7,
    borderRadius: 1.5,
    borderWidth: 1,
    borderColor: "rgba(60, 110, 143, 0.50)",
  },
  gradientStripWrap: {
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: LIGHT_THEME.border,
    gap: 5,
  },
  gradientStrip: {
    flexDirection: "row",
    height: 8,
    borderRadius: 4,
    overflow: "hidden",
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
  },
  gradientStep: {
    flex: 1,
  },
  gradientLabels: {
    flexDirection: "row",
    justifyContent: "space-between",
  },
  gradientLabel: {
    color: LIGHT_THEME.muted,
    fontSize: 10.5,
    fontWeight: "600",
  },

  // Best days section
  bestCard: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 16,
    padding: 15,
    gap: 10,
    ...cardShadow,
  },
  bestTitle: {
    color: LIGHT_THEME.text,
    fontSize: 17.5,
    fontWeight: "700",
    fontFamily: SERIF_FONT,
    letterSpacing: -0.2,
  },
  bestDateRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  bestRecText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 13,
    lineHeight: 19,
  },
  bestEmptyText: {
    color: LIGHT_THEME.muted,
    fontSize: 12.5,
  },
  bestList: { gap: 8, marginTop: 2 },
  bestRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 11,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  bestRowLeft: { gap: 2, flex: 1 },
  bestRowDate: {
    color: LIGHT_THEME.text,
    fontSize: 13.5,
    fontWeight: "700",
    textTransform: "capitalize",
  },
  bestRowMeta: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
  },
  bestRowRight: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  bestRowPct: {
    color: LIGHT_THEME.moss,
    fontSize: 15,
    fontWeight: "800",
  },

  // Permits view
  permitsHeaderRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    justifyContent: "space-between",
    gap: 10,
  },
  permitsTitle: {
    color: LIGHT_THEME.text,
    fontSize: 23,
    fontWeight: "700",
    fontFamily: SERIF_FONT,
    letterSpacing: -0.3,
  },
  service503Banner: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.dangerBorder,
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  service503Text: {
    flex: 1,
    color: LIGHT_THEME.danger,
    fontSize: 12.5,
    fontWeight: "600",
    lineHeight: 17,
  },
  demoPermitWarnBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 7,
    backgroundColor: LIGHT_THEME.amberSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.amberBorder,
    borderRadius: 10,
    paddingHorizontal: 10,
    paddingVertical: 8,
  },
  demoPermitWarnText: {
    flex: 1,
    color: LIGHT_THEME.amber,
    fontSize: 11.5,
    fontWeight: "700",
    lineHeight: 16,
  },
  qrDemoWarnBanner: {
    width: "100%",
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    backgroundColor: "#FFFBEB",
    borderWidth: 1.5,
    borderColor: "#F59E0B",
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  qrDemoWarnText: {
    flex: 1,
    color: "#92400E",
    fontSize: 12.5,
    fontWeight: "700",
    lineHeight: 17,
  },
  permitsSubtitle: {
    color: LIGHT_THEME.muted,
    fontSize: 12.5,
    marginTop: 4,
    lineHeight: 17,
  },
  addPermitBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    backgroundColor: LIGHT_THEME.moss,
    borderWidth: 1,
    borderColor: LIGHT_THEME.mossDark,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 9,
  },
  addPermitBtnText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 12.5,
    fontWeight: "700",
  },
  emptyPermitsCard: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 16,
    padding: 24,
    alignItems: "center",
    gap: 9,
    ...cardShadow,
  },
  emptyPermitsTitle: {
    color: LIGHT_THEME.text,
    fontSize: 16,
    fontWeight: "700",
  },
  emptyPermitsText: {
    color: LIGHT_THEME.muted,
    fontSize: 13,
    textAlign: "center",
    lineHeight: 18,
  },
  emptyAddBtn: {
    marginTop: 6,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 10,
    paddingHorizontal: 14,
    paddingVertical: 9,
  },
  emptyAddBtnText: {
    color: LIGHT_THEME.moss,
    fontSize: 13,
    fontWeight: "700",
  },
  permitCard: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 16,
    padding: 14,
    gap: 12,
    ...cardShadow,
  },
  permitTopRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 12,
  },
  permitLeft: { flex: 1, gap: 5 },
  statusPill: {
    alignSelf: "flex-start",
    borderRadius: 999,
    borderWidth: 1,
    paddingHorizontal: 9,
    paddingVertical: 3,
  },
  statusPillValid: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderColor: LIGHT_THEME.accentBorder,
  },
  statusPillSoon: { backgroundColor: LIGHT_THEME.amberSoft, borderColor: LIGHT_THEME.amberBorder },
  statusPillExpired: {
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderColor: LIGHT_THEME.dangerBorder,
  },
  statusPillDemo: {
    backgroundColor: LIGHT_THEME.amberSoft,
    borderColor: LIGHT_THEME.amberBorder,
  },
  statusPillText: { fontSize: 10.5, fontWeight: "700", letterSpacing: 0.4 },
  statusPillTextValid: { color: LIGHT_THEME.moss },
  statusPillTextSoon: { color: LIGHT_THEME.amber },
  statusPillTextExpired: { color: LIGHT_THEME.danger },
  statusPillTextDemo: { color: LIGHT_THEME.amber },
  permitCotoName: {
    color: LIGHT_THEME.text,
    fontSize: 16,
    fontWeight: "700",
    letterSpacing: -0.2,
    marginTop: 2,
  },
  permitMetaBlock: { gap: 2, marginTop: 2 },
  permitMetaLine: { color: LIGHT_THEME.textSoft, fontSize: 12.5, lineHeight: 17 },
  permitMetaKey: { color: LIGHT_THEME.muted, fontWeight: "600" },
  permitCodeText: {
    color: LIGHT_THEME.moss,
    fontSize: 12,
    fontWeight: "700",
    fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace",
    marginTop: 4,
  },
  permitQrThumb: {
    backgroundColor: "#FFFFFF",
    padding: 6,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
  },
  permitActionsRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingTop: 10,
    borderTopWidth: 1,
    borderTopColor: LIGHT_THEME.border,
  },
  qrInspectHint: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  qrInspectHintText: {
    color: LIGHT_THEME.moss,
    fontSize: 12.5,
    fontWeight: "600",
  },
  permitDelBtn: {
    width: 34,
    height: 34,
    borderRadius: 9,
    borderWidth: 1,
    borderColor: LIGHT_THEME.dangerBorder,
    backgroundColor: LIGHT_THEME.dangerSoft,
    alignItems: "center",
    justifyContent: "center",
  },
  permitDisclaimer: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
    lineHeight: 16,
    textAlign: "center",
    paddingHorizontal: 8,
  },

  // Picker modal
  modalBackdrop: {
    flex: 1,
    backgroundColor: "rgba(26, 36, 30, 0.48)",
    justifyContent: "flex-end",
  },
  pickerSheet: {
    backgroundColor: LIGHT_THEME.panel,
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    borderTopWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    padding: 18,
    paddingBottom: 28,
    maxHeight: "70%",
  },
  pickerHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    marginBottom: 14,
  },
  pickerTitle: {
    color: LIGHT_THEME.text,
    fontSize: 17,
    fontWeight: "700",
  },
  pickerList: { gap: 8 },
  pickerScroll: { maxHeight: 320 },
  pickerOption: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingVertical: 12,
    paddingHorizontal: 13,
    borderRadius: 11,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    marginBottom: 8,
  },
  pickerOptionActive: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderColor: LIGHT_THEME.accentBorder,
  },
  pickerOptionText: {
    color: LIGHT_THEME.text,
    fontSize: 14,
    fontWeight: "600",
    flex: 1,
  },
  pickerOptionTextActive: {
    color: LIGHT_THEME.mossDark,
    fontWeight: "700",
  },

  // Full-Screen High-Contrast QR Inspection Modal (Pure white for outdoor legibility)
  qrModalRoot: {
    flex: 1,
    backgroundColor: "#FFFFFF",
    paddingTop: Platform.OS === "ios" ? 54 : 28,
  },
  qrModalTopBar: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 20,
    paddingBottom: 14,
    borderBottomWidth: 1,
    borderBottomColor: "#E5E7EB",
  },
  qrModalBrand: {
    color: "#2C4635",
    fontSize: 12,
    fontWeight: "800",
    letterSpacing: 1.1,
  },
  qrModalCloseIcon: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: "#F3F4F6",
    alignItems: "center",
    justifyContent: "center",
  },
  qrModalBody: {
    padding: 24,
    alignItems: "center",
    gap: 16,
    paddingBottom: 40,
  },
  qrStatusChip: {
    paddingHorizontal: 14,
    paddingVertical: 5,
    borderRadius: 999,
    borderWidth: 1.5,
  },
  qrStatusChipValid: {
    backgroundColor: "#ECFDF5",
    borderColor: "#10B981",
  },
  qrStatusChipExpired: {
    backgroundColor: "#FEF2F2",
    borderColor: "#EF4444",
  },
  qrStatusChipDemo: {
    backgroundColor: "#FFFBEB",
    borderColor: "#F59E0B",
  },
  qrStatusChipText: {
    fontSize: 12,
    fontWeight: "800",
    letterSpacing: 0.8,
  },
  qrModalCoto: {
    color: "#111111",
    fontSize: 22,
    fontWeight: "700",
    letterSpacing: -0.3,
    textAlign: "center",
  },
  qrFrame: {
    backgroundColor: "#FFFFFF",
    padding: 14,
    borderRadius: 16,
    borderWidth: 2,
    borderColor: "#111111",
  },
  qrCodeBox: {
    width: "100%",
    backgroundColor: "#F9FAFB",
    borderWidth: 1.5,
    borderColor: "#D1D5DB",
    borderRadius: 12,
    paddingVertical: 12,
    paddingHorizontal: 16,
    alignItems: "center",
    gap: 4,
  },
  qrCodeCaption: {
    color: "#6B7280",
    fontSize: 10.5,
    fontWeight: "700",
    letterSpacing: 1,
  },
  qrCodeLarge: {
    color: "#111111",
    fontSize: 20,
    fontWeight: "800",
    fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace",
    letterSpacing: 0.8,
    textAlign: "center",
  },
  qrDetailsTable: {
    width: "100%",
    backgroundColor: "#FFFFFF",
    borderWidth: 1,
    borderColor: "#E5E7EB",
    borderRadius: 12,
    paddingHorizontal: 14,
  },
  qrDetailRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingVertical: 11,
    borderBottomWidth: 1,
    borderBottomColor: "#F3F4F6",
    gap: 12,
  },
  qrDetailKey: {
    color: "#6B7280",
    fontSize: 13,
    fontWeight: "600",
  },
  qrDetailVal: {
    color: "#111111",
    fontSize: 14,
    fontWeight: "700",
    textAlign: "right",
    flex: 1,
  },
  qrModalCloseBtn: {
    width: "100%",
    backgroundColor: "#2C4635",
    borderRadius: 12,
    paddingVertical: 14,
    alignItems: "center",
    marginTop: 6,
  },
  qrModalCloseBtnText: {
    color: "#FFFFFF",
    fontSize: 14.5,
    fontWeight: "700",
  },

  // Add Permit Modal Form
  formSheet: {
    backgroundColor: LIGHT_THEME.panel,
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    borderTopWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    padding: 18,
    paddingBottom: 26,
    maxHeight: "88%",
  },
  formScroll: { maxHeight: 460 },
  fieldGroup: { gap: 5 },
  fieldRow: { flexDirection: "row", gap: 10 },
  fieldLabel: {
    color: LIGHT_THEME.textSoft,
    fontSize: 11.5,
    fontWeight: "600",
  },
  input: {
    backgroundColor: LIGHT_THEME.panelHeader,
    color: LIGHT_THEME.text,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    borderRadius: 10,
    paddingHorizontal: 11,
    paddingVertical: 9,
    fontSize: 13.5,
  },
  monoInput: {
    fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace",
  },
  formBtnRow: {
    flexDirection: "row",
    gap: 10,
    marginTop: 6,
  },
  formCancelBtn: {
    flex: 1,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    backgroundColor: LIGHT_THEME.panelSoft,
    borderRadius: 11,
    paddingVertical: 12,
    alignItems: "center",
  },
  formCancelText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 13.5,
    fontWeight: "600",
  },
  formSaveBtn: {
    flex: 1.4,
    backgroundColor: LIGHT_THEME.moss,
    borderRadius: 11,
    paddingVertical: 12,
    alignItems: "center",
  },
  formSaveText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 13.5,
    fontWeight: "700",
  },
  watchSheetBody: {
    gap: 12,
    paddingBottom: 10,
  },
  watchSummaryBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 12,
    padding: 12,
  },
  watchDateTitle: {
    color: LIGHT_THEME.text,
    fontSize: 16,
    fontWeight: "700",
  },
  watchZoneMeta: {
    color: LIGHT_THEME.muted,
    fontSize: 12.5,
    marginTop: 2,
  },
  watchPctBadge: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 10,
    paddingHorizontal: 11,
    paddingVertical: 6,
  },
  watchPctText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 16,
    fontWeight: "800",
  },
  watchDesc: {
    color: LIGHT_THEME.textSoft,
    fontSize: 13,
    lineHeight: 19,
  },
  watchActionBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: LIGHT_THEME.moss,
    borderRadius: 12,
    paddingVertical: 13,
  },
  watchActionBtnOff: {
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.dangerBorder,
  },
  watchActionText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 13.5,
    fontWeight: "700",
  },
  watchMapBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 7,
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    borderRadius: 12,
    paddingVertical: 11,
  },
  watchMapText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 13,
    fontWeight: "600",
  },
  freeHistCard: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: "rgba(60, 110, 143, 0.30)",
    borderRadius: 15,
    padding: 13,
    gap: 10,
    ...cardShadow,
  },
  freeHistHead: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 10,
  },
  freeHistIcon: {
    width: 32,
    height: 32,
    borderRadius: 10,
    backgroundColor: "rgba(60, 110, 143, 0.12)",
    alignItems: "center",
    justifyContent: "center",
  },
  freeHistTitle: {
    color: LIGHT_THEME.text,
    fontSize: 13.5,
    fontWeight: "700",
  },
  freeHistSub: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12,
    lineHeight: 17.5,
    marginTop: 2,
  },
  freeHistBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 7,
    backgroundColor: LIGHT_THEME.moss,
    borderRadius: 10,
    paddingVertical: 10,
  },
  freeHistBtnText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 12.5,
    fontWeight: "700",
  },
});
