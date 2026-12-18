import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Image, StatusBar as RNStatusBar, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider, useSafeAreaInsets } from "react-native-safe-area-context";
import { Ionicons } from "@expo/vector-icons";
import {
  BoletariaApi,
  DEFAULT_SERVER_URL,
  getTodayIso,
  isLiveTenDayWindow,
  loadSavedServerUrl,
  normalizeBaseUrl,
  saveServerUrl,
} from "./src/api/client";
import { BoletariaWordmark } from "./src/components/BoletariaWordmark";
import { BoletusTabIcon } from "./src/components/TabIcons";
import { VoxelSplash } from "./src/components/VoxelSplash";
import { CalendarPermitsScreen } from "./src/screens/CalendarPermitsScreen";
import { FindingsScreen } from "./src/screens/FindingsScreen";
import { FocusRequest, MapScreen } from "./src/screens/MapScreen";
import { RecolectorScreen } from "./src/screens/RecolectorScreen";
import { SettingsScreen } from "./src/screens/SettingsScreen";
import { ZonesScreen } from "./src/screens/ZonesScreen";
import { LIGHT_THEME, THEME } from "./src/theme";
import {
  AccountPayload,
  BASE_ZONES,
  CustomZone,
  FindingRecord,
  getPlanTier,
  SpeciesId,
} from "./src/types";

type TabKey = "map" | "recolector" | "calendar" | "zones" | "account";
type AccountSubTab = "findings" | "settings";

function BoletariaMobileApp() {
  const insets = useSafeAreaInsets();
  const [tab, setTab] = useState<TabKey>("map");
  const [accountSubTab, setAccountSubTab] = useState<AccountSubTab>("findings");

  const [serverUrl, setServerUrl] = useState<string>(DEFAULT_SERVER_URL);
  const [connected, setConnected] = useState<boolean>(false);
  const [avatarLoadError, setAvatarLoadError] = useState<boolean>(false);

  const [species, setSpecies] = useState<SpeciesId>("edulis");
  const [date, setDate] = useState<string>(getTodayIso());
  const [scenario, setScenario] = useState<string>("climatology");
  const [live, setLive] = useState<boolean>(true);
  const [activeZoneId, setActiveZoneId] = useState<string>("guadarrama_lozoya");

  const [account, setAccount] = useState<AccountPayload | null>(null);
  const [findings, setFindings] = useState<FindingRecord[]>([]);
  const [focusRequest, setFocusRequest] = useState<FocusRequest | null>(null);
  const [openCreatorTrigger, setOpenCreatorTrigger] = useState<number>(0);
  const [pendingPrompt, setPendingPrompt] = useState<{
    id: number;
    text: string;
    pin?: { lon: number; lat: number; zoneId?: string; label?: string };
  } | null>(null);

  // Spinning 3D Voxel Splash state
  const [splashVisible, setSplashVisible] = useState<boolean>(true);
  const [splashStatus, setSplashStatus] = useState<string>("Preparando Boletaria Studio 3D...");
  const [minSplashElapsed, setMinSplashElapsed] = useState<boolean>(false);
  const [initialSyncDone, setInitialSyncDone] = useState<boolean>(false);
  const initialBootRef = useRef<boolean>(false);

  const api = useMemo(() => new BoletariaApi(serverUrl), [serverUrl]);

  const syncAccount = useCallback(async () => {
    try {
      const data = await api.getAccount();
      setAccount(data);
      setConnected(true);
    } catch {
      setConnected(false);
      const cached = await api.getCachedAccount();
      if (cached) setAccount(cached);
    }
  }, [api]);

  const syncFindings = useCallback(async () => {
    try {
      const items = await api.listFindings();
      setFindings(items);
    } catch {
      const cached = await api.getCachedFindings();
      if (cached.length) setFindings(cached);
    }
  }, [api]);

  const syncAll = useCallback(async () => {
    await Promise.all([syncAccount(), syncFindings()]);
  }, [syncAccount, syncFindings]);

  // Extended display window (+0.5s) so the spinning 3D voxel completes a smooth rotation on launch
  useEffect(() => {
    const minTimer = setTimeout(() => {
      setMinSplashElapsed(true);
    }, 3150);
    // Safety cap in case LAN server is offline/slow
    const maxTimer = setTimeout(() => {
      setSplashVisible(false);
    }, 5100);
    return () => {
      clearTimeout(minTimer);
      clearTimeout(maxTimer);
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    loadSavedServerUrl().then((saved) => {
      if (cancelled) return;
      setServerUrl(saved);
      setSplashStatus("Sincronizando microclima y zonas...");
    });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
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
  }, [syncAll]);

  useEffect(() => {
    if (minSplashElapsed && initialSyncDone) {
      setSplashVisible(false);
    }
  }, [minSplashElapsed, initialSyncDone]);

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
    setAccount(data);
    setConnected(true);
  };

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
    (lon: number, lat: number, zoneId?: string) => {
      if (zoneId) {
        setActiveZoneId(zoneId);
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
    (params: {
      date: string;
      zoneId: string;
      species: SpeciesId;
      lon?: number;
      lat?: number;
    }) => {
      setDate(params.date);
      setSpecies(params.species);
      setActiveZoneId(params.zoneId);

      // Enforce the strict +10d Tiempo Real window rule
      if (isLiveTenDayWindow(params.date, true)) {
        setLive(true);
        setScenario("climatology");
      } else {
        setLive(false);
        setScenario("climatology");
      }

      if (typeof params.lon === "number" && typeof params.lat === "number") {
        setFocusRequest({
          id: Date.now(),
          lon: params.lon,
          lat: params.lat,
          zoneId: params.zoneId,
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
  const favoriteZoneId = account?.user?.favorite_zone || "guadarrama_lozoya";
  const favoriteSpecies = (account?.user?.favorite_species as SpeciesId) || species;

  const activeZoneLabel = useMemo(() => {
    const custom = customZones.find((z) => z.id === activeZoneId);
    if (custom) return custom.name;
    const base = BASE_ZONES.find((z) => z.id === activeZoneId);
    return base ? base.shortName : "Sierra de Madrid";
  }, [activeZoneId, customZones]);

  const isStudioTab = tab === "map";
  const planTier = useMemo(() => getPlanTier(account?.user?.plan), [account?.user?.plan]);

  // Keep native iOS/Android StatusBar ink synchronized (fixes white status icons after plan Alert/Modal changes)
  useEffect(() => {
    const useLightIcons = splashVisible || isStudioTab;
    RNStatusBar.setBarStyle(useLightIcons ? "light-content" : "dark-content", true);
  }, [splashVisible, isStudioTab, account?.user?.plan]);

  const handleUpdateProfile = useCallback(
    async (patch: { avatar_id?: string; plan?: string; name?: string }) => {
      const updated = await api.updateProfile(patch);
      setAccount(updated);
      setConnected(true);
    },
    [api]
  );

  return (
    <View style={[styles.root, { backgroundColor: isStudioTab ? THEME.bg : LIGHT_THEME.panelHeader }]}>
      <View
        style={[
          styles.safe,
          {
            paddingTop: insets.top,
            backgroundColor: isStudioTab ? THEME.bg : LIGHT_THEME.panelHeader,
          },
        ]}
      >
        <StatusBar style={splashVisible || isStudioTab ? "light" : "dark"} />

        {/* Editorial light brand header on non-Studio tabs */}
        {!isStudioTab ? (
          <View style={styles.brandHeader}>
            <BoletariaWordmark size={20} light={false} showMark />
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
                setAccountSubTab("settings");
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
          {/* Keep MapScreen mounted so 3D WebGL terrain stays instant when switching tabs */}
          <View style={[styles.screenSlot, !isStudioTab && styles.hidden]}>
            <MapScreen
              api={api}
              apiBaseUrl={serverUrl}
              isActive={isStudioTab}
              userPlan={account?.user?.plan}
              onOpenPlans={() => {
                setTab("account");
                setAccountSubTab("settings");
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
              signedIn={Boolean(account?.user?.signed_in)}
              connected={connected}
              onAccountUpdated={syncAccount}
              onFindingsUpdated={syncFindings}
              focusRequest={focusRequest}
              openCreatorTrigger={openCreatorTrigger}
              onAskCotoInRecolector={handleAskCotoInRecolector}
            />
          </View>

          {tab === "recolector" ? (
            <RecolectorScreen
              apiBaseUrl={serverUrl}
              userName={account?.user?.name}
              userPlan={account?.user?.plan}
              activeZoneId={activeZoneId}
              activeZoneLabel={activeZoneLabel}
              species={species}
              date={date}
              scenario={scenario}
              live={live}
              pendingPrompt={pendingPrompt}
              onJumpToPoint={handleJumpToPointFromRecolector}
              onOpenPlans={() => {
                setTab("account");
                setAccountSubTab("settings");
              }}
              onAccountUpdated={syncAccount}
            />
          ) : null}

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
              onOpenPlans={() => {
                setTab("account");
                setAccountSubTab("settings");
              }}
            />
          ) : null}

          {tab === "zones" ? (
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
          ) : null}

          {tab === "account" ? (
            <View style={styles.accountWrap}>
              <View style={styles.subTabBar}>
                <TouchableOpacity
                  style={[styles.subTabBtn, accountSubTab === "findings" && styles.subTabBtnActive]}
                  onPress={() => setAccountSubTab("findings")}
                  activeOpacity={0.8}
                >
                  <Ionicons
                    name="bookmark-outline"
                    size={15}
                    color={accountSubTab === "findings" ? LIGHT_THEME.onAccent : LIGHT_THEME.muted}
                  />
                  <Text
                    style={[
                      styles.subTabLabel,
                      accountSubTab === "findings" && styles.subTabLabelActive,
                    ]}
                  >
                    Setales privados
                  </Text>
                </TouchableOpacity>

                <TouchableOpacity
                  style={[styles.subTabBtn, accountSubTab === "settings" && styles.subTabBtnActive]}
                  onPress={() => setAccountSubTab("settings")}
                  activeOpacity={0.8}
                >
                  <Ionicons
                    name="person-outline"
                    size={15}
                    color={accountSubTab === "settings" ? LIGHT_THEME.onAccent : LIGHT_THEME.muted}
                  />
                  <Text
                    style={[
                      styles.subTabLabel,
                      accountSubTab === "settings" && styles.subTabLabelActive,
                    ]}
                  >
                    Cuenta y conexión
                  </Text>
                </TouchableOpacity>
              </View>

              <View style={styles.accountBody}>
                {accountSubTab === "findings" ? (
                  <FindingsScreen
                    api={api}
                    species={species}
                    findings={findings}
                    privateModel={account?.private_model || null}
                    onRefreshAll={syncAll}
                    onOpenFindingOnMap={handleOpenFindingOnMap}
                  />
                ) : (
                  <SettingsScreen
                    serverUrl={serverUrl}
                    connected={connected}
                    user={account?.user || null}
                    avatars={account?.avatars || []}
                    onSaveServerUrl={handleSaveServerUrl}
                    onTestAndSync={syncAll}
                    onDemoLogin={handleDemoLogin}
                    onUpdateProfile={handleUpdateProfile}
                  />
                )}
              </View>
            </View>
          ) : null}
        </View>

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
                onPress={() => setTab(item.key)}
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

      {/* Full-screen edge-to-edge spinning 3D Voxel Splash Overlay */}
      <VoxelSplash
        visible={splashVisible}
        statusText={splashStatus}
        versionText="v0.4 · Beta"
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
  body: { flex: 1 },
  screenSlot: { flex: 1 },
  hidden: { display: "none" },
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
    paddingTop: 6,
    paddingBottom: 6,
    paddingHorizontal: 4,
  },
  tabBtn: { flex: 1, alignItems: "center", justifyContent: "flex-end", gap: 3 },
  tabBtnCenter: {
    flex: 1.15,
    marginTop: -6,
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
