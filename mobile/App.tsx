import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";
import { Ionicons } from "@expo/vector-icons";
import {
  BoletariaApi,
  DEFAULT_SERVER_URL,
  getTodayIso,
  isLiveTenDayWindow,
  loadSavedServerUrl,
  saveServerUrl,
} from "./src/api/client";
import { BoletariaWordmark } from "./src/components/BoletariaWordmark";
import { StatusPulseBadge } from "./src/components/StatusPulseBadge";
import { VoxelSplash } from "./src/components/VoxelSplash";
import { CalendarPermitsScreen } from "./src/screens/CalendarPermitsScreen";
import { FindingsScreen } from "./src/screens/FindingsScreen";
import { FocusRequest, MapScreen } from "./src/screens/MapScreen";
import { RecolectorScreen } from "./src/screens/RecolectorScreen";
import { SettingsScreen } from "./src/screens/SettingsScreen";
import { ZonesScreen } from "./src/screens/ZonesScreen";
import { THEME } from "./src/theme";
import {
  AccountPayload,
  BASE_ZONES,
  CustomZone,
  FindingRecord,
  SpeciesId,
} from "./src/types";

type TabKey = "map" | "recolector" | "calendar" | "zones" | "account";
type AccountSubTab = "findings" | "settings";

function BoletariaMobileApp() {
  const [tab, setTab] = useState<TabKey>("map");
  const [accountSubTab, setAccountSubTab] = useState<AccountSubTab>("findings");

  const [serverUrl, setServerUrl] = useState<string>(DEFAULT_SERVER_URL);
  const [connected, setConnected] = useState<boolean>(false);

  const [species, setSpecies] = useState<SpeciesId>("edulis");
  const [date, setDate] = useState<string>(getTodayIso());
  const [scenario, setScenario] = useState<string>("climatology");
  const [live, setLive] = useState<boolean>(true);
  const [activeZoneId, setActiveZoneId] = useState<string>("guadarrama_lozoya");

  const [account, setAccount] = useState<AccountPayload | null>(null);
  const [findings, setFindings] = useState<FindingRecord[]>([]);
  const [focusRequest, setFocusRequest] = useState<FocusRequest | null>(null);
  const [openCreatorTrigger, setOpenCreatorTrigger] = useState<number>(0);
  const [pendingPrompt, setPendingPrompt] = useState<{ id: number; text: string } | null>(null);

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

  // Minimum display window so the spinning 3D voxel splash animates smoothly on launch
  useEffect(() => {
    const minTimer = setTimeout(() => {
      setMinSplashElapsed(true);
    }, 1550);
    // Safety cap in case LAN server is offline/slow
    const maxTimer = setTimeout(() => {
      setSplashVisible(false);
    }, 3400);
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
      zoom: Math.max(10.6, Math.min(14.0, 12.9 - Math.log2(Math.max(0.4, zone.radius_km)))),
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

  const handleAskCotoInRecolector = useCallback((prompt: string) => {
    setPendingPrompt({ id: Date.now(), text: prompt });
    setTab("recolector");
  }, []);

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

  return (
    <View style={styles.root}>
      <SafeAreaView style={styles.safe} edges={["top", "bottom"]}>
        <StatusBar style="light" />

      {/* Compact editorial brand header on non-map tabs */}
      {tab !== "map" ? (
        <View style={styles.brandHeader}>
          <BoletariaWordmark size={19} light showMark />
          <StatusPulseBadge connected={connected} />
        </View>
      ) : null}

      <View style={styles.body}>
        {/* Keep MapScreen mounted so 3D WebGL terrain stays instant when switching tabs */}
        <View style={[styles.screenSlot, tab !== "map" && styles.hidden]}>
          <MapScreen
            api={api}
            apiBaseUrl={serverUrl}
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
            activeZoneId={activeZoneId}
            activeZoneLabel={activeZoneLabel}
            species={species}
            date={date}
            scenario={scenario}
            live={live}
            pendingPrompt={pendingPrompt}
            onJumpToPoint={handleJumpToPointFromRecolector}
            onAccountUpdated={syncAccount}
          />
        ) : null}

        {tab === "calendar" ? (
          <CalendarPermitsScreen
            apiBaseUrl={serverUrl}
            customZones={customZones}
            favoriteZoneId={favoriteZoneId}
            favoriteSpecies={favoriteSpecies}
            permits={permits}
            onRefreshAccount={syncAccount}
            onOpenDayOnMap={handleOpenDayOnMap}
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
                  color={accountSubTab === "findings" ? THEME.text : THEME.muted}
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
                  name="wifi-outline"
                  size={15}
                  color={accountSubTab === "settings" ? THEME.text : THEME.muted}
                />
                <Text
                  style={[
                    styles.subTabLabel,
                    accountSubTab === "settings" && styles.subTabLabelActive,
                  ]}
                >
                  Conexión y cuenta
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
                  onSaveServerUrl={handleSaveServerUrl}
                  onTestAndSync={syncAll}
                  onDemoLogin={handleDemoLogin}
                />
              )}
            </View>
          </View>
        ) : null}
      </View>

      {/* Bottom Tab Bar */}
      <View style={styles.tabBar}>
        {(
          [
            { key: "map", label: "Mapa 3D", icon: "map-outline", activeIcon: "map" },
            {
              key: "recolector",
              label: "Recolector+",
              icon: "sparkles-outline",
              activeIcon: "sparkles",
            },
            {
              key: "calendar",
              label: "Calendario",
              icon: "calendar-outline",
              activeIcon: "calendar",
            },
            { key: "zones", label: "Mis zonas", icon: "heart-outline", activeIcon: "heart" },
            {
              key: "account",
              label: "Cuenta",
              icon: "person-circle-outline",
              activeIcon: "person-circle",
            },
          ] as const
        ).map((item) => {
          const active = tab === item.key;
          return (
            <TouchableOpacity
              key={item.key}
              style={styles.tabBtn}
              onPress={() => setTab(item.key)}
              activeOpacity={0.75}
            >
              <View style={[styles.tabIconWrap, active && styles.tabIconWrapActive]}>
                <Ionicons
                  name={active ? item.activeIcon : item.icon}
                  size={20}
                  color={active ? THEME.accentBright : THEME.muted}
                />
              </View>
              <Text
                style={[styles.tabLabel, active && styles.tabLabelActive]}
                numberOfLines={1}
              >
                {item.label}
              </Text>
            </TouchableOpacity>
          );
        })}
      </View>

      </SafeAreaView>

      {/* Full-screen edge-to-edge spinning 3D Voxel Splash Overlay */}
      <VoxelSplash visible={splashVisible} statusText={splashStatus} />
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
  root: { flex: 1, backgroundColor: THEME.bg },
  safe: { flex: 1, backgroundColor: THEME.bg },
  brandHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 16,
    paddingVertical: 10,
    backgroundColor: THEME.panel,
    borderBottomWidth: 1,
    borderBottomColor: THEME.border,
  },
  body: { flex: 1 },
  screenSlot: { flex: 1 },
  hidden: { display: "none" },
  accountWrap: { flex: 1, backgroundColor: THEME.bg },
  subTabBar: {
    flexDirection: "row",
    gap: 8,
    paddingHorizontal: 14,
    paddingTop: 10,
    paddingBottom: 8,
    backgroundColor: THEME.bg,
    borderBottomWidth: 1,
    borderBottomColor: THEME.border,
  },
  subTabBtn: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    paddingVertical: 9,
    borderRadius: THEME.radius.md,
    backgroundColor: THEME.panelSoft,
    borderWidth: 1,
    borderColor: THEME.border,
  },
  subTabBtnActive: {
    backgroundColor: THEME.accent,
    borderColor: THEME.accentBright,
  },
  subTabLabel: {
    color: THEME.muted,
    fontSize: 13,
    fontWeight: "600",
  },
  subTabLabelActive: {
    color: THEME.text,
    fontWeight: "700",
  },
  accountBody: { flex: 1 },
  tabBar: {
    flexDirection: "row",
    backgroundColor: THEME.panel,
    borderTopWidth: 1,
    borderTopColor: THEME.border,
    paddingTop: 6,
    paddingBottom: 6,
    paddingHorizontal: 4,
  },
  tabBtn: { flex: 1, alignItems: "center", justifyContent: "center", gap: 3 },
  tabIconWrap: {
    paddingHorizontal: 12,
    paddingVertical: 3,
    borderRadius: THEME.radius.pill,
  },
  tabIconWrapActive: {
    backgroundColor: "rgba(59, 91, 70, 0.34)",
  },
  tabLabel: { color: THEME.muted, fontSize: 10.5, fontWeight: "600" },
  tabLabelActive: { color: THEME.accentBright, fontWeight: "700" },
});
