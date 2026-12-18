import React, { useCallback, useEffect, useMemo, useState } from "react";
import { StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";
import { Ionicons } from "@expo/vector-icons";
import {
  BoletariaApi,
  DEFAULT_SERVER_URL,
  getTodayIso,
  loadSavedServerUrl,
  saveServerUrl,
} from "./src/api/client";
import { FocusRequest, MapScreen } from "./src/screens/MapScreen";
import { ZonesScreen } from "./src/screens/ZonesScreen";
import { FindingsScreen } from "./src/screens/FindingsScreen";
import { SettingsScreen } from "./src/screens/SettingsScreen";
import { THEME } from "./src/theme";
import { AccountPayload, CustomZone, FindingRecord, SpeciesId } from "./src/types";

type TabKey = "map" | "zones" | "findings" | "settings";

function BoletariaMobileApp() {
  const [tab, setTab] = useState<TabKey>("map");
  const [serverUrl, setServerUrl] = useState<string>(DEFAULT_SERVER_URL);
  const [connected, setConnected] = useState<boolean>(false);

  const [species, setSpecies] = useState<SpeciesId>("edulis");
  const [date] = useState<string>(getTodayIso());
  const [scenario, setScenario] = useState<string>("climatology");
  const [live, setLive] = useState<boolean>(true);
  const [activeZoneId, setActiveZoneId] = useState<string>("guadarrama_lozoya");

  const [account, setAccount] = useState<AccountPayload | null>(null);
  const [findings, setFindings] = useState<FindingRecord[]>([]);
  const [focusRequest, setFocusRequest] = useState<FocusRequest | null>(null);
  const [openCreatorTrigger, setOpenCreatorTrigger] = useState<number>(0);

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

  useEffect(() => {
    loadSavedServerUrl().then((saved) => {
      setServerUrl(saved);
    });
  }, []);

  useEffect(() => {
    syncAll();
  }, [syncAll]);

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

  const customZones = account?.custom_zones || [];
  const favoriteZoneId = account?.user?.favorite_zone || "guadarrama_lozoya";

  return (
    <SafeAreaView style={styles.safe} edges={["top", "bottom"]}>
      <StatusBar style="light" />

      <View style={styles.body}>
        {/* Keep MapScreen mounted so 3D WebGL terrain stays instant when switching tabs */}
        <View style={[styles.screenSlot, tab !== "map" && styles.hidden]}>
          <MapScreen
            api={api}
            apiBaseUrl={serverUrl}
            species={species}
            onChangeSpecies={setSpecies}
            date={date}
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
            onAccountUpdated={syncAccount}
            onFindingsUpdated={syncFindings}
            focusRequest={focusRequest}
            openCreatorTrigger={openCreatorTrigger}
          />
        </View>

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

        {tab === "findings" ? (
          <FindingsScreen
            api={api}
            species={species}
            findings={findings}
            privateModel={account?.private_model || null}
            onRefreshAll={syncAll}
            onOpenFindingOnMap={handleOpenFindingOnMap}
          />
        ) : null}

        {tab === "settings" ? (
          <SettingsScreen
            serverUrl={serverUrl}
            connected={connected}
            user={account?.user || null}
            onSaveServerUrl={handleSaveServerUrl}
            onTestAndSync={syncAll}
            onDemoLogin={handleDemoLogin}
          />
        ) : null}
      </View>

      {/* Bottom Tab Bar */}
      <View style={styles.tabBar}>
        {(
          [
            { key: "map", label: "Mapa 3D", icon: "map-outline", activeIcon: "map" },
            { key: "zones", label: "Mis zonas", icon: "heart-outline", activeIcon: "heart" },
            { key: "findings", label: "Setales", icon: "bookmark-outline", activeIcon: "bookmark" },
            { key: "settings", label: "Conexión", icon: "wifi-outline", activeIcon: "wifi" },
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
              <Ionicons
                name={active ? item.activeIcon : item.icon}
                size={21}
                color={active ? THEME.accentBright : THEME.muted}
              />
              <Text style={[styles.tabLabel, active && styles.tabLabelActive]}>{item.label}</Text>
            </TouchableOpacity>
          );
        })}
      </View>
    </SafeAreaView>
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
  safe: { flex: 1, backgroundColor: THEME.bg },
  body: { flex: 1 },
  screenSlot: { flex: 1 },
  hidden: { display: "none" },
  tabBar: {
    flexDirection: "row",
    backgroundColor: THEME.panel,
    borderTopWidth: 1,
    borderTopColor: THEME.border,
    paddingTop: 8,
    paddingBottom: 6,
  },
  tabBtn: { flex: 1, alignItems: "center", justifyContent: "center", gap: 3 },
  tabLabel: { color: THEME.muted, fontSize: 11, fontWeight: "600" },
  tabLabelActive: { color: THEME.accentBright },
});
