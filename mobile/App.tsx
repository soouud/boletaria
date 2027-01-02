import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Image, Linking, StatusBar as RNStatusBar, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider, useSafeAreaInsets } from "react-native-safe-area-context";
import { Ionicons } from "@expo/vector-icons";
import {
  ApiHttpError,
  AuthAccountResponse,
  BoletariaApi,
  clearAuthSession,
  DEFAULT_SERVER_URL,
  expireAuthSession,
  getAuthToken,
  getTodayIso,
  isLiveTenDayWindow,
  isServiceUnavailableError,
  loadAuthSession,
  loadSavedServerUrl,
  normalizeBaseUrl,
  saveAuthSession,
  saveServerUrl,
  SERVICE_UNAVAILABLE_MSG,
  setAuthToken,
  StoredAuthSession,
} from "./src/api/client";
import { BoletariaWordmark } from "./src/components/BoletariaWordmark";
import { BoletusTabIcon } from "./src/components/TabIcons";
import { VoxelSplash, VoxelSplashMode } from "./src/components/VoxelSplash";
import { onPermitNoticeTap, refreshPermitNotices } from "./src/permits/notices";
import { keepPapers } from "./src/permits/papers";
import { PermitAssistant } from "./src/permits/PermitAssistant";
import { CalendarPermitsScreen, SegmentTab } from "./src/screens/CalendarPermitsScreen";
import { FindingsScreen } from "./src/screens/FindingsScreen";
import { FocusRequest, MapScreen } from "./src/screens/MapScreen";
import { RecolectorScreen } from "./src/screens/RecolectorScreen";
import { SettingsScreen } from "./src/screens/SettingsScreen";
import { ZonesScreen } from "./src/screens/ZonesScreen";
import { LIGHT_THEME } from "./src/theme";
import { initHapticsPreference } from "./src/utils/haptics";
import {
  AccountPayload,
  BASE_ZONES,
  CustomZone,
  FindingRecord,
  getPlanTier,
  PermitPlan,
  ScenarioId,
  SpeciesId,
} from "./src/types";

type TabKey = "map" | "recolector" | "calendar" | "zones" | "account";
type ZonesSubTab = "zones" | "findings";

const VALID_SPECIES_SET = new Set<SpeciesId>([
  "edulis",
  "pinophilus",
  "aereus",
  "reticulatus",
  "niscalo",
  "cardo",
]);

function parseBoletariaShareUrl(rawUrl: string): {
  lat: number;
  lon: number;
  zoneId?: string;
  species?: SpeciesId;
  date?: string;
} | null {
  try {
    const qIdx = rawUrl.indexOf("?");
    if (qIdx === -1) return null;
    const qs = new URLSearchParams(rawUrl.slice(qIdx + 1));
    const lat = Number(qs.get("lat"));
    const lon = Number(qs.get("lon"));
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null;
    const zoneId = qs.get("zone") || undefined;
    const rawSpecies = (qs.get("species") || "").trim() as SpeciesId;
    const species = VALID_SPECIES_SET.has(rawSpecies) ? rawSpecies : undefined;
    const rawDate = (qs.get("date") || "").trim();
    const date = /^\d{4}-\d{2}-\d{2}$/.test(rawDate) ? rawDate : undefined;
    return { lat, lon, zoneId, species, date };
  } catch {
    return null;
  }
}

function BoletariaMobileApp() {
  const insets = useSafeAreaInsets();
  const [tab, setTab] = useState<TabKey>("map");
  const [zonesSubTab, setZonesSubTab] = useState<ZonesSubTab>("zones");
  const [calendarStart, setCalendarStart] = useState<SegmentTab>("calendario");

  const [serverUrl, setServerUrl] = useState<string>(DEFAULT_SERVER_URL);
  const [bootLoaded, setBootLoaded] = useState<boolean>(false);
  const [authToken, setAuthTokenState] = useState<string | null>(null);
  const [connected, setConnected] = useState<boolean>(false);
  const [avatarLoadError, setAvatarLoadError] = useState<boolean>(false);

  const [species, setSpecies] = useState<SpeciesId>("edulis");
  const [date, setDate] = useState<string>(getTodayIso());
  const [scenario, setScenario] = useState<string>("climatology");
  const [live, setLive] = useState<boolean>(true);
  const [activeZoneId, setActiveZoneId] = useState<string>("guadarrama_lozoya");
  const [studioTheme, setStudioTheme] = useState<"light" | "dark">("light");

  const [account, setAccount] = useState<AccountPayload | null>(null);
  const [findings, setFindings] = useState<FindingRecord[]>([]);
  const [findingsVersion, setFindingsVersion] = useState<number>(0);
  const [sessionEpoch, setSessionEpoch] = useState<number>(0);
  const [focusRequest, setFocusRequest] = useState<FocusRequest | null>(null);
  const [openCreatorTrigger, setOpenCreatorTrigger] = useState<number>(0);
  const [pendingPrompt, setPendingPrompt] = useState<{
    id: number;
    text: string;
    pin?: { lon: number; lat: number; zoneId?: string; label?: string };
  } | null>(null);

  // Spinning 3D Voxel Splash & persistent Auth session state
  const [authMode, setAuthMode] = useState<VoxelSplashMode | "authenticated">("checking");
  const [inviteRequired, setInviteRequired] = useState<boolean>(false);
  const [googleLogin, setGoogleLogin] = useState<boolean>(false);
  const [splashVisible, setSplashVisible] = useState<boolean>(true);
  const [splashStatus, setSplashStatus] = useState<string>("Preparando Boletaria Studio 3D...");
  const [minSplashElapsed, setMinSplashElapsed] = useState<boolean>(false);
  const [initialSyncDone, setInitialSyncDone] = useState<boolean>(false);
  const rememberedSessionRef = useRef<StoredAuthSession | null>(null);
  const splashLoadingDurationRef = useRef<number>(3150);
  const initialBootRef = useRef<boolean>(false);

  const api = useMemo(() => new BoletariaApi(serverUrl), [serverUrl]);

  const [permitPlan, setPermitPlan] = useState<PermitPlan | null>(null);

  /** `gone`: la cuenta ya no existe y se borra todo. Si solo ha caducado la sesión, los permisos y sus avisos se quedan */
  const resetSessionToLogin = useCallback(async (gone: boolean) => {
    const hadSessionState = Boolean(
      rememberedSessionRef.current || getAuthToken()
    );
    rememberedSessionRef.current = null;
    if (gone) {
      await clearAuthSession();
      await refreshPermitNotices([]);
    } else {
      await expireAuthSession();
    }
    setAuthTokenState(null);
    setPermitPlan(null);
    setAccount(null);
    setFindings([]);
    setFocusRequest(null);
    setPendingPrompt(null);
    if (hadSessionState) {
      setSessionEpoch((n) => n + 1);
    }
    setTab("map");
    setAuthMode("login");
    setSplashVisible(true);
  }, []);

  const syncAccount = useCallback(async () => {
    try {
      const data = await api.getAccount();
      // If local device remembers a signed-in user but server session expired / signed out,
      // return cleanly to login instead of calling passwordless /api/account/login.
      if (!data?.user?.signed_in && rememberedSessionRef.current) {
        await resetSessionToLogin(false);
        setConnected(true);
        return;
      }
      setAccount(data);
      setAuthTokenState(getAuthToken());
      setConnected(true);
    } catch (err) {
      if (err instanceof ApiHttpError && err.status === 401) {
        await resetSessionToLogin(err.code === "ACCOUNT_GONE");
        setConnected(true);
        return;
      }
      setConnected(false);
      const cached = await api.getCachedAccount();
      if (cached) setAccount(cached);
    }
  }, [api, resetSessionToLogin]);

  const syncFindings = useCallback(async () => {
    try {
      const items = await api.listFindings();
      setFindings(items);
      setFindingsVersion((v) => v + 1);
    } catch (err) {
      if (err instanceof ApiHttpError && err.status === 401) {
        setFindings([]);
        return;
      }
      const cached = await api.getCachedFindings();
      if (cached.length) setFindings(cached);
    }
  }, [api]);

  const syncAll = useCallback(async () => {
    await Promise.all([syncAccount(), syncFindings()]);
  }, [syncAccount, syncFindings]);

  // Check remembered login session immediately on app launch
  useEffect(() => {
    let cancelled = false;
    void initHapticsPreference();
    Promise.all([loadAuthSession(), loadSavedServerUrl()]).then(([session, savedUrl]) => {
      if (cancelled) return;
      setServerUrl(savedUrl);
      if (session) {
        rememberedSessionRef.current = session;
        setAuthToken(session.accessToken || null);
        setAuthTokenState(session.accessToken || null);
        setAuthMode("loading");
        setSplashStatus("Sincronizando microclima y zonas...");
      } else {
        rememberedSessionRef.current = null;
        setAuthToken(null);
        setAuthTokenState(null);
        setAuthMode("login");
      }
      setBootLoaded(true);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  // Run loading splash timers when returning with a remembered session OR right after login
  useEffect(() => {
    if (authMode !== "loading") return;
    setMinSplashElapsed(false);
    const minMs = splashLoadingDurationRef.current;
    const minTimer = setTimeout(() => {
      setMinSplashElapsed(true);
    }, minMs);
    const maxTimer = setTimeout(() => {
      setSplashVisible(false);
      setAuthMode("authenticated");
    }, Math.max(minMs + 1800, 3200));
    return () => {
      clearTimeout(minTimer);
      clearTimeout(maxTimer);
    };
  }, [authMode]);

  useEffect(() => {
    if (!bootLoaded) return;
    if (!rememberedSessionRef.current) {
      if (!initialBootRef.current) {
        initialBootRef.current = true;
        setInitialSyncDone(true);
      }
      return;
    }
    let active = true;
    syncAll().finally(() => {
      if (!active) return;
      if (!initialBootRef.current) {
        initialBootRef.current = true;
        setInitialSyncDone(true);
      }
    });
    return () => {
      active = false;
    };
  }, [bootLoaded, syncAll]);

  useEffect(() => {
    if (authMode !== "login") return;
    let active = true;
    api
      .checkInviteRequired()
      .then((res) => {
        if (!active) return;
        setInviteRequired(res.invite_only);
        setGoogleLogin(res.google_login);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [api, authMode]);

  useEffect(() => {
    if (authMode === "loading" && minSplashElapsed && initialSyncDone) {
      setSplashVisible(false);
      setAuthMode("authenticated");
    }
  }, [authMode, minSplashElapsed, initialSyncDone]);

  // Handle incoming Universal Links (https://boletaria.es/studio?...) & custom deep links (boletaria://studio?...)
  const handleIncomingDeepLink = useCallback((rawUrl: string | null) => {
    if (!rawUrl) return;
    const parsed = parseBoletariaShareUrl(rawUrl);
    if (!parsed) return;
    if (parsed.species) setSpecies(parsed.species);
    if (parsed.zoneId) setActiveZoneId(parsed.zoneId);
    if (parsed.date) {
      setDate(parsed.date);
      if (isLiveTenDayWindow(parsed.date, true)) {
        setLive(true);
        setScenario("climatology");
      } else {
        setLive(false);
        setScenario("climatology");
      }
    }
    setTab("map");
    setFocusRequest({
      id: Date.now(),
      lon: parsed.lon,
      lat: parsed.lat,
      zoneId: parsed.zoneId,
      zoom: 13.8,
      inspect: true,
    });
  }, []);

  useEffect(() => {
    Linking.getInitialURL()
      .then((initialUrl) => {
        if (initialUrl) handleIncomingDeepLink(initialUrl);
      })
      .catch(() => {});
    const sub = Linking.addEventListener("url", (event) => {
      handleIncomingDeepLink(event.url);
    });
    return () => {
      sub.remove();
    };
  }, [handleIncomingDeepLink]);

  const resolvedAvatarUri = useMemo(() => {
    const raw = account?.user?.avatar_url;
    const base = normalizeBaseUrl(serverUrl);
    if (!base) return null;
    if (raw) {
      if (/^https?:\/\//i.test(raw)) return raw;
      return `${base}${raw.startsWith("/") ? raw : `/${raw}`}`;
    }
    const avatarId = account?.user?.avatar_id || "avatar_01_explorador";
    return `${base}/static/images/avatars/${avatarId}.png`;
  }, [account?.user?.avatar_url, account?.user?.avatar_id, serverUrl]);

  useEffect(() => {
    setAvatarLoadError(false);
  }, [resolvedAvatarUri]);

  const handleSaveServerUrl = async (url: string) => {
    const clean = await saveServerUrl(url);
    setServerUrl(clean);
  };

  const handleDemoLogin = async () => {
    const data = await api.demoLogin();
    const nextToken = data.access_token || getAuthToken() || undefined;
    const session: StoredAuthSession = {
      email: data.user?.email || "explorador.beta@gmail.com",
      name: data.user?.name || "Explorador Beta",
      provider: "google",
      signedInAt: new Date().toISOString(),
      accessToken: nextToken,
      userId: data.user_id,
    };
    rememberedSessionRef.current = session;
    setAuthToken(nextToken || null);
    setAuthTokenState(nextToken || null);
    await saveAuthSession(session);
    setAccount(data);
    setConnected(true);
  };

  const completeSplashLogin = useCallback(
    async (params: {
      email: string;
      password?: string;
      idToken?: string;
      name?: string;
      inviteCode?: string;
      adult?: boolean;
      provider: "google" | "email";
      isRegister?: boolean;
    }) => {
      const cleanEmail = params.email.trim().toLowerCase();
      const derivedName =
        (params.name || "").trim() ||
        cleanEmail
          .split("@")[0]
          .replace(/[._-]+/g, " ")
          .replace(/\b\w/g, (ch) => ch.toUpperCase());

      let data: AuthAccountResponse;
      try {
        if (params.provider === "google") {
          data = await api.loginWithGoogle({
            idToken: params.idToken,
            email: cleanEmail,
            name: derivedName,
            inviteCode: params.inviteCode,
            adult: params.adult,
          });
        } else if (params.isRegister) {
          data = await api.registerWithEmail({
            name: derivedName,
            email: cleanEmail,
            password: params.password || "",
            inviteCode: params.inviteCode,
            adult: params.adult,
          });
        } else {
          data = await api.loginWithEmail({
            email: cleanEmail,
            password: params.password,
            name: derivedName,
          });
        }
        setConnected(true);
      } catch (err) {
        // Surface real server auth/validation errors (wrong password, duplicate email, invite required)
        if (err instanceof ApiHttpError && err.status >= 400 && err.status < 500) {
          throw err;
        }
        // Surface Supabase / backend 503 outages honestly — never fabricate a fake Pro session
        if (isServiceUnavailableError(err) || (err instanceof ApiHttpError && err.status >= 500)) {
          setConnected(false);
          throw new ApiHttpError(
            SERVICE_UNAVAILABLE_MSG,
            err instanceof ApiHttpError ? err.status : 503
          );
        }
        setConnected(false);
        // Sin cobertura no se inventa una cuenta: al estar vacía, borraría del teléfono los permisos guardados
        if (!__DEV__) {
          throw new Error("Para entrar hace falta conexión. Inténtalo donde haya cobertura: lo que tienes guardado no se pierde.");
        }
        // Local preview without a server, only while developing
        data = {
          user: {
            signed_in: true,
            name: derivedName,
            email: cleanEmail,
            avatar_id: "avatar_01_explorador",
            favorite_zone: activeZoneId,
            favorite_species: species,
            plan: "Gratis",
          },
          custom_zones: [],
          private_model: {
            model_version: "Boletáculo",
            calibration_status: "Sin calibrar",
            radius_m: 180,
            active_niche_days: 0,
            total_pins: 0,
            found_count: 0,
            empty_count: 0,
          },
          permits: [],
        };
      }

      const nextToken = data.access_token || getAuthToken() || undefined;
      const session: StoredAuthSession = {
        email: data.user?.email || cleanEmail,
        name: data.user?.name || derivedName,
        provider: params.provider,
        signedInAt: new Date().toISOString(),
        accessToken: nextToken,
        userId: data.user_id,
      };
      rememberedSessionRef.current = session;
      setAuthToken(nextToken || null);
      setAuthTokenState(nextToken || null);
      await saveAuthSession(session);
      setAccount(data);
      setSessionEpoch((n) => n + 1);
      // Show loading message over the spinning voxel, then fade out cleanly into Studio
      splashLoadingDurationRef.current = 1650;
      setSplashStatus("Cargando Boletaria Studio 3D...");
      setInitialSyncDone(false);
      setAuthMode("loading");
      syncFindings()
        .catch(() => {})
        .finally(() => {
          setInitialSyncDone(true);
        });
    },
    [api, activeZoneId, species, syncFindings]
  );

  const handleLogout = useCallback(async () => {
    rememberedSessionRef.current = null;
    await api.logout();
    setAuthTokenState(null);
    setPermitPlan(null);
    await refreshPermitNotices([]);
    setAccount(null);
    setFindings([]);
    setFocusRequest(null);
    setPendingPrompt(null);
    setSessionEpoch((n) => n + 1);
    setTab("map");
    setAuthMode("login");
    setSplashVisible(true);
  }, [api]);

  const handleDeleteAccount = useCallback(async () => {
    rememberedSessionRef.current = null;
    await api.deleteAccount();
    setAuthTokenState(null);
    setPermitPlan(null);
    await refreshPermitNotices([]);
    setAccount(null);
    setFindings([]);
    setFocusRequest(null);
    setPendingPrompt(null);
    setSessionEpoch((n) => n + 1);
    setTab("map");
    setAuthMode("login");
    setSplashVisible(true);
  }, [api]);

  const handleOpenZoneOnMap = (zone: CustomZone) => {
    setTab("map");
    setFocusRequest({
      id: Date.now(),
      lon: zone.center_lon,
      lat: zone.center_lat,
      zoneId: zone.id,
      zoom: Math.max(10.6, Math.min(15.6, 12.9 - Math.log2(Math.max(0.05, zone.radius_km)))),
      inspect: false,
    });
  };

  const handleOpenFindingOnMap = (finding: FindingRecord) => {
    setTab("map");
    setFocusRequest({
      id: Date.now(),
      lon: finding.lon,
      lat: finding.lat,
      zoom: 13.8,
      inspect: true,
    });
  };

  const handleAskCotoInRecolector = useCallback(
    (prompt: string, pin?: { lon: number; lat: number; zoneId?: string; label?: string }) => {
      setPendingPrompt({ id: Date.now(), text: prompt, pin });
      setTab("recolector");
    },
    []
  );

  const handleJumpToPointFromRecolector = useCallback(
    (lon: number, lat: number, zoneId?: string, dateIso?: string) => {
      if (zoneId) {
        setActiveZoneId(zoneId);
      }
      if (dateIso && /^\d{4}-\d{2}-\d{2}$/.test(dateIso)) {
        setDate(dateIso);
        if (isLiveTenDayWindow(dateIso, true)) {
          setLive(true);
          setScenario("climatology");
        } else {
          setLive(false);
          setScenario("climatology");
        }
      }
      setTab("map");
      setFocusRequest({
        id: Date.now(),
        lon,
        lat,
        zoneId,
        zoom: 13.4,
        inspect: true,
      });
    },
    []
  );

  const handleOpenDayOnMap = useCallback(
    (
      first:
        | {
            date: string;
            zoneId: string;
            species: SpeciesId;
            lon?: number;
            lat?: number;
            scenario?: ScenarioId | string;
            scenarioOverride?: ScenarioId | string;
            live?: boolean;
          }
        | string,
      zoneIdArg?: string,
      scenarioOverrideArg?: ScenarioId | string
    ) => {
      const targetDate = typeof first === "string" ? first : first.date;
      const targetZoneId = typeof first === "string" ? zoneIdArg : first.zoneId;
      const targetSpecies = typeof first === "string" ? undefined : first.species;
      const targetLon = typeof first === "string" ? undefined : first.lon;
      const targetLat = typeof first === "string" ? undefined : first.lat;
      const explicitScenario =
        typeof first === "string"
          ? scenarioOverrideArg
          : first.scenario ?? first.scenarioOverride;
      const explicitLive = typeof first === "string" ? undefined : first.live;

      setDate(targetDate);
      if (targetSpecies) setSpecies(targetSpecies);
      if (targetZoneId) setActiveZoneId(targetZoneId);

      if (explicitScenario) {
        if (explicitScenario === "live") {
          setLive(isLiveTenDayWindow(targetDate, true));
          setScenario("climatology");
        } else {
          setLive(Boolean(explicitLive && !explicitScenario.startsWith("climatology")));
          setScenario(explicitScenario);
        }
      } else if (typeof explicitLive === "boolean") {
        setLive(explicitLive && isLiveTenDayWindow(targetDate, true));
        setScenario("climatology");
      } else if (isLiveTenDayWindow(targetDate, true)) {
        setLive(true);
        setScenario("climatology");
      } else {
        setLive(false);
        setScenario("climatology");
      }

      if (typeof targetLon === "number" && typeof targetLat === "number") {
        setFocusRequest({
          id: Date.now(),
          lon: targetLon,
          lat: targetLat,
          zoneId: targetZoneId,
          zoom: 12.6,
          inspect: true,
        });
      }
      setTab("map");
    },
    []
  );

  const customZones = account?.custom_zones || [];
  const permits = account?.permits || [];

  // Los avisos de la cartera se rehacen cuando cambia. Sin cuenta cargada no se tocan: puede ser solo falta de cobertura
  useEffect(() => {
    if (!account) return;
    refreshPermitNotices(account.permits || []);
    keepPapers(account.permits || [], serverUrl, getAuthToken(), getTodayIso());
  }, [account, serverUrl]);
  const openPermits = useCallback(() => {
    setCalendarStart("permisos");
    setTab("calendar");
  }, []);
  useEffect(() => onPermitNoticeTap(openPermits), [openPermits]);
  const favoriteZoneId = account?.user?.favorite_zone || "guadarrama_lozoya";
  const favoriteSpecies = (account?.user?.favorite_species as SpeciesId) || species;

  const activeZoneLabel = useMemo(() => {
    const custom = customZones.find((z) => z.id === activeZoneId);
    if (custom) return custom.name;
    const base = BASE_ZONES.find((z) => z.id === activeZoneId);
    return base ? base.shortName : "Sierra de Madrid";
  }, [activeZoneId, customZones]);

  const isStudioTab = tab === "map";
  const isDarkStudio = isStudioTab && studioTheme === "dark";
  const studioSafeBg = isDarkStudio ? "#0F1311" : "#F3F0E8";
  const planTier = useMemo(() => getPlanTier(account?.user?.plan), [account?.user?.plan]);

  // Keep native iOS/Android StatusBar ink synchronized with Studio light/dark theme and editorial tabs
  useEffect(() => {
    const useLightIcons = !splashVisible && isDarkStudio;
    RNStatusBar.setBarStyle(useLightIcons ? "light-content" : "dark-content", true);
  }, [splashVisible, isDarkStudio, account?.user?.plan]);

  const handleUpdateProfile = useCallback(
    async (patch: { avatar_id?: string; plan?: string; name?: string }) => {
      const updated = await api.updateProfile(patch);
      setAccount(updated);
      setConnected(true);
      return updated;
    },
    [api]
  );

  return (
    <View style={[styles.root, { backgroundColor: isStudioTab ? studioSafeBg : LIGHT_THEME.panelHeader }]}>
      <View
        style={[
          styles.safe,
          {
            paddingTop: insets.top,
            backgroundColor: isStudioTab ? studioSafeBg : LIGHT_THEME.panelHeader,
          },
        ]}
      >
        <StatusBar style={!splashVisible && isDarkStudio ? "light" : "dark"} />

        {/* Editorial light brand header on non-Studio tabs */}
        {!isStudioTab ? (
          <View style={styles.brandHeader}>
            <BoletariaWordmark size={22} light={false} showMark={false} />
            <TouchableOpacity
              style={[
                styles.planHeaderPill,
                planTier.tier === "free"
                  ? styles.planHeaderPillFree
                  : planTier.tier === "professional"
                  ? styles.planHeaderPillProB2B
                  : styles.planHeaderPillPro,
              ]}
              onPress={() => {
                setTab("account");
              }}
              activeOpacity={0.8}
            >
              <Text
                style={[
                  styles.planHeaderPillText,
                  planTier.tier === "free"
                    ? styles.planHeaderTextFree
                    : planTier.tier === "professional"
                    ? styles.planHeaderTextProB2B
                    : styles.planHeaderTextPro,
                ]}
              >
                {planTier.shortLabel}
              </Text>
            </TouchableOpacity>
          </View>
        ) : null}

        <View style={[styles.body, !isStudioTab && { backgroundColor: LIGHT_THEME.bg }]}>
          {/* Keep MapScreen mounted at full size (never display:none) so WebGL canvas & pins stay accurate */}
          <View
            key={`map-${sessionEpoch}`}
            style={[styles.mapLayer, !isStudioTab && styles.mapLayerHidden]}
            pointerEvents={isStudioTab ? "auto" : "none"}
          >
            <MapScreen
              api={api}
              apiBaseUrl={serverUrl}
              authToken={authToken}
              isActive={isStudioTab}
              userPlan={account?.user?.plan}
              onOpenPlans={() => {
                setTab("account");
              }}
              species={species}
              onChangeSpecies={setSpecies}
              date={date}
              onChangeDate={setDate}
              scenario={scenario}
              live={live}
              onChangeScenario={(sc, isLive) => {
                setScenario(sc);
                setLive(isLive);
              }}
              activeZoneId={activeZoneId}
              onChangeZoneId={setActiveZoneId}
              customZones={customZones}
              permits={permits}
              onOpenPermits={openPermits}
              onGetPermit={setPermitPlan}
              studioTheme={studioTheme}
              onChangeStudioTheme={setStudioTheme}
              signedIn={Boolean(account?.user?.signed_in)}
              connected={connected}
              onAccountUpdated={syncAccount}
              onFindingsUpdated={syncFindings}
              findingsVersion={findingsVersion}
              focusRequest={focusRequest}
              openCreatorTrigger={openCreatorTrigger}
              onAskCotoInRecolector={handleAskCotoInRecolector}
            />
          </View>

          <View
            key={`recolector-${sessionEpoch}`}
            style={[
              styles.tabForeground,
              tab !== "recolector" && styles.keepAliveHidden,
            ]}
          >
            <RecolectorScreen
              apiBaseUrl={serverUrl}
              authToken={authToken}
              userName={account?.user?.name}
              userPlan={account?.user?.plan}
              activeZoneId={activeZoneId}
              activeZoneLabel={activeZoneLabel}
              species={species}
              date={date}
              scenario={scenario}
              live={live}
              pendingPrompt={pendingPrompt}
              onConsumePendingPrompt={() => setPendingPrompt(null)}
              onJumpToPoint={handleJumpToPointFromRecolector}
              onGetPermit={setPermitPlan}
              onOpenPlans={() => {
                setTab("account");
              }}
              onAccountUpdated={syncAccount}
            />
          </View>

          {!isStudioTab && tab !== "recolector" ? (
            <View style={styles.tabForeground}>
              {tab === "calendar" ? (
                <CalendarPermitsScreen
                  apiBaseUrl={serverUrl}
                  userPlan={account?.user?.plan}
                  customZones={customZones}
                  favoriteZoneId={favoriteZoneId}
                  favoriteSpecies={favoriteSpecies}
                  permits={permits}
                  onRefreshAccount={syncAccount}
                  onOpenDayOnMap={handleOpenDayOnMap}
                  onGetPermit={setPermitPlan}
                  startAt={calendarStart}
                  onOpenPlans={() => {
                    setTab("account");
                  }}
                />
              ) : null}

              {tab === "zones" ? (
                <View style={styles.accountWrap}>
                  <View style={styles.subTabBar}>
                    <TouchableOpacity
                      style={[styles.subTabBtn, zonesSubTab === "zones" && styles.subTabBtnActive]}
                      onPress={() => setZonesSubTab("zones")}
                      activeOpacity={0.8}
                    >
                      <Ionicons
                        name="heart-outline"
                        size={15}
                        color={zonesSubTab === "zones" ? LIGHT_THEME.onAccent : LIGHT_THEME.muted}
                      />
                      <Text
                        style={[
                          styles.subTabLabel,
                          zonesSubTab === "zones" && styles.subTabLabelActive,
                        ]}
                      >
                        Mis zonas
                      </Text>
                    </TouchableOpacity>

                    <TouchableOpacity
                      style={[styles.subTabBtn, zonesSubTab === "findings" && styles.subTabBtnActive]}
                      onPress={() => setZonesSubTab("findings")}
                      activeOpacity={0.8}
                    >
                      <Ionicons
                        name="bookmark-outline"
                        size={15}
                        color={zonesSubTab === "findings" ? LIGHT_THEME.onAccent : LIGHT_THEME.muted}
                      />
                      <Text
                        style={[
                          styles.subTabLabel,
                          zonesSubTab === "findings" && styles.subTabLabelActive,
                        ]}
                      >
                        Setales privados
                      </Text>
                    </TouchableOpacity>
                  </View>

                  <View style={styles.accountBody}>
                    {zonesSubTab === "zones" ? (
                      <ZonesScreen
                        api={api}
                        customZones={customZones}
                        favoriteZoneId={favoriteZoneId}
                        onRefreshAccount={syncAccount}
                        onOpenZoneOnMap={handleOpenZoneOnMap}
                        onCreateNewZoneOnMap={() => {
                          setTab("map");
                          setOpenCreatorTrigger((n) => n + 1);
                        }}
                      />
                    ) : (
                      <FindingsScreen
                        api={api}
                        species={species}
                        findings={findings}
                        privateModel={account?.private_model || null}
                        onRefreshAll={syncAll}
                        onOpenFindingOnMap={handleOpenFindingOnMap}
                      />
                    )}
                  </View>
                </View>
              ) : null}

              {tab === "account" ? (
                <SettingsScreen
                  serverUrl={serverUrl}
                  connected={connected}
                  user={account?.user || null}
                  access={account?.access || null}
                  avatars={account?.avatars || []}
                  onSaveServerUrl={handleSaveServerUrl}
                  onTestAndSync={syncAll}
                  onDemoLogin={handleDemoLogin}
                  onUpdateProfile={handleUpdateProfile}
                  onLogout={handleLogout}
                  onDeleteAccount={handleDeleteAccount}
                />
              ) : null}
            </View>
          ) : null}
        </View>

        <PermitAssistant
          plan={permitPlan}
          apiBaseUrl={serverUrl}
          signedIn={Boolean(account?.user?.signed_in)}
          onClose={() => setPermitPlan(null)}
          onSaved={syncAccount}
        />

        {/* Web-aligned Editorial Light Bottom Tab Bar — Calendario left, Studio highlighted center */}
        <View style={[styles.tabBar, { paddingBottom: Math.max(8, insets.bottom) }]}>
          {(
            [
              { key: "calendar", label: "Calendario" },
              { key: "recolector", label: "Recolector+" },
              { key: "map", label: "Studio" },
              { key: "zones", label: "Mis zonas" },
              { key: "account", label: "Cuenta" },
            ] as const
          ).map((item) => {
            const active = tab === item.key;
            const isCenterStudio = item.key === "map";
            const iconColor = isCenterStudio
              ? active
                ? LIGHT_THEME.onAccent
                : LIGHT_THEME.moss
              : active
              ? LIGHT_THEME.moss
              : LIGHT_THEME.muted;

            let iconNode: React.ReactNode = null;
            if (item.key === "map") {
              iconNode = (
                <Ionicons name={active ? "map" : "map-outline"} size={24} color={iconColor} />
              );
            } else if (item.key === "recolector") {
              iconNode = <BoletusTabIcon size={23} color={iconColor} filled={active} />;
            } else if (item.key === "calendar") {
              iconNode = (
                <Ionicons
                  name={active ? "calendar" : "calendar-outline"}
                  size={22}
                  color={iconColor}
                />
              );
            } else if (item.key === "zones") {
              iconNode = (
                <Ionicons name={active ? "heart" : "heart-outline"} size={22} color={iconColor} />
              );
            } else if (item.key === "account") {
              if (resolvedAvatarUri && !avatarLoadError) {
                iconNode = (
                  <View
                    style={[
                      styles.avatarRing,
                      active ? styles.avatarRingActive : styles.avatarRingIdle,
                    ]}
                  >
                    <Image
                      source={{ uri: resolvedAvatarUri }}
                      style={styles.avatarThumb}
                      onError={() => setAvatarLoadError(true)}
                    />
                  </View>
                );
              } else {
                iconNode = (
                  <Ionicons
                    name={active ? "person-circle" : "person-circle-outline"}
                    size={24}
                    color={iconColor}
                  />
                );
              }
            }

            return (
              <TouchableOpacity
                key={item.key}
                style={[styles.tabBtn, isCenterStudio && styles.tabBtnCenter]}
                onPress={() => {
                  setCalendarStart("calendario");
                  setTab(item.key);
                }}
                activeOpacity={0.78}
              >
                <View
                  style={[
                    styles.tabIconWrap,
                    isCenterStudio
                      ? [
                          styles.studioCenterPill,
                          active ? styles.studioCenterPillActive : styles.studioCenterPillIdle,
                        ]
                      : active && styles.tabIconWrapActive,
                  ]}
                >
                  {iconNode}
                </View>
                <Text
                  style={[
                    styles.tabLabel,
                    isCenterStudio && styles.tabLabelCenter,
                    active && styles.tabLabelActive,
                  ]}
                  numberOfLines={1}
                >
                  {item.label}
                </Text>
              </TouchableOpacity>
            );
          })}
        </View>
      </View>

      {/* Full-screen edge-to-edge spinning 3D Voxel Splash & Login Overlay */}
      <VoxelSplash
        visible={splashVisible}
        mode={authMode === "authenticated" ? "loading" : authMode}
        statusText={authMode === "loading" ? splashStatus : undefined}
        versionText="Beta 2027"
        apiBaseUrl={serverUrl}
        inviteRequired={inviteRequired}
        googleLogin={googleLogin}
        onLoginEmail={({ email: em, password: pw, name: nm, inviteCode: ic, isRegister, adult }) =>
          completeSplashLogin({
            email: em,
            password: pw,
            name: nm,
            inviteCode: ic,
            provider: "email",
            isRegister,
            adult,
          })
        }
        onLoginGoogle={({ email: em, name: nm, inviteCode: ic, adult }) =>
          completeSplashLogin({ email: em, name: nm, inviteCode: ic, adult, provider: "google" })
        }
      />
    </View>
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <BoletariaMobileApp />
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  safe: { flex: 1 },
  brandHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 16,
    paddingVertical: 10,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderBottomWidth: 1,
    borderBottomColor: LIGHT_THEME.border,
  },
  planHeaderPill: {
    paddingHorizontal: 11,
    paddingVertical: 4,
    borderRadius: LIGHT_THEME.radius.pill,
    borderWidth: 1,
  },
  planHeaderPillFree: {
    backgroundColor: LIGHT_THEME.panelSoft,
    borderColor: LIGHT_THEME.borderStrong,
  },
  planHeaderPillPro: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderColor: LIGHT_THEME.accentBorder,
  },
  planHeaderPillProB2B: {
    backgroundColor: LIGHT_THEME.chestnutSoft,
    borderColor: "rgba(139, 90, 51, 0.32)",
  },
  planHeaderPillText: {
    fontSize: 11.5,
    fontWeight: "700",
    letterSpacing: 0.2,
  },
  planHeaderTextFree: {
    color: LIGHT_THEME.textSoft,
  },
  planHeaderTextPro: {
    color: LIGHT_THEME.mossDark,
  },
  planHeaderTextProB2B: {
    color: LIGHT_THEME.chestnut,
  },
  body: { flex: 1, position: "relative", zIndex: 1 },
  mapLayer: {
    position: "absolute",
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
    zIndex: 1,
  },
  mapLayerHidden: { opacity: 0, zIndex: 0 },
  tabForeground: {
    position: "absolute",
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
    zIndex: 2,
    backgroundColor: LIGHT_THEME.bg,
  },
  keepAliveSlot: { flex: 1 },
  keepAliveHidden: { display: "none" },
  accountWrap: { flex: 1, backgroundColor: LIGHT_THEME.bg },
  subTabBar: {
    flexDirection: "row",
    gap: 8,
    paddingHorizontal: 14,
    paddingTop: 10,
    paddingBottom: 10,
    backgroundColor: LIGHT_THEME.bg,
    borderBottomWidth: 1,
    borderBottomColor: LIGHT_THEME.border,
  },
  subTabBtn: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    paddingVertical: 9,
    borderRadius: LIGHT_THEME.radius.md,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
  },
  subTabBtnActive: {
    backgroundColor: LIGHT_THEME.moss,
    borderColor: LIGHT_THEME.mossDark,
  },
  subTabLabel: {
    color: LIGHT_THEME.muted,
    fontSize: 13,
    fontWeight: "600",
  },
  subTabLabelActive: {
    color: LIGHT_THEME.onAccent,
    fontWeight: "700",
  },
  accountBody: { flex: 1 },
  tabBar: {
    flexDirection: "row",
    backgroundColor: LIGHT_THEME.panelHeader,
    borderTopWidth: 1,
    borderTopColor: LIGHT_THEME.border,
    paddingTop: 2,
    paddingBottom: 6,
    paddingHorizontal: 4,
    zIndex: 20,
    elevation: 20,
    overflow: "visible",
  },
  tabBtn: { flex: 1, alignItems: "center", justifyContent: "flex-end", gap: 2, paddingTop: 2 },
  tabBtnCenter: {
    flex: 1.15,
    marginTop: -14,
  },
  tabIconWrap: {
    paddingHorizontal: 12,
    paddingVertical: 3,
    borderRadius: LIGHT_THEME.radius.pill,
    minHeight: 32,
    alignItems: "center",
    justifyContent: "center",
  },
  tabIconWrapActive: {
    backgroundColor: LIGHT_THEME.accentSoft,
  },
  studioCenterPill: {
    width: 48,
    height: 48,
    borderRadius: 24,
    paddingHorizontal: 0,
    paddingVertical: 0,
    borderWidth: 1.5,
  },
  studioCenterPillActive: {
    backgroundColor: LIGHT_THEME.moss,
    borderColor: LIGHT_THEME.mossDark,
    shadowColor: "#1A241E",
    shadowOpacity: 0.2,
    shadowRadius: 6,
    shadowOffset: { width: 0, height: 3 },
    elevation: 4,
  },
  studioCenterPillIdle: {
    backgroundColor: LIGHT_THEME.panel,
    borderColor: LIGHT_THEME.accentBorder,
    shadowColor: "#1A241E",
    shadowOpacity: 0.08,
    shadowRadius: 5,
    shadowOffset: { width: 0, height: 2 },
    elevation: 2,
  },
  tabLabel: { color: LIGHT_THEME.muted, fontSize: 10.5, fontWeight: "600" },
  tabLabelCenter: { fontSize: 11, fontWeight: "700" },
  tabLabelActive: { color: LIGHT_THEME.moss, fontWeight: "700" },
  avatarRing: {
    width: 28,
    height: 28,
    borderRadius: 14,
    padding: 1.5,
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  avatarRingActive: {
    borderWidth: 2,
    borderColor: LIGHT_THEME.moss,
  },
  avatarRingIdle: {
    borderWidth: 1.2,
    borderColor: LIGHT_THEME.borderStrong,
  },
  avatarThumb: {
    width: 24,
    height: 24,
    borderRadius: 12,
  },
});
