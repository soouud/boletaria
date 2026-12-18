import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import * as Location from "expo-location";
import * as Haptics from "expo-haptics";
import { BoletariaApi, haversineKm } from "../api/client";
import { Map3DCanvas, Map3DCanvasHandle } from "../components/Map3DCanvas";
import { THEME } from "../theme";
import {
  BASE_ZONES,
  CustomZone,
  InspectResponse,
  SPECIES_OPTIONS,
  SpeciesId,
} from "../types";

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
  species: SpeciesId;
  onChangeSpecies: (sp: SpeciesId) => void;
  date: string;
  scenario: string;
  live: boolean;
  onChangeScenario: (sc: string, isLive: boolean) => void;
  activeZoneId: string;
  onChangeZoneId: (zoneId: string) => void;
  customZones: CustomZone[];
  signedIn: boolean;
  onAccountUpdated: () => Promise<void>;
  onFindingsUpdated: () => Promise<void>;
  focusRequest: FocusRequest | null;
  openCreatorTrigger: number;
}

function zoomForRadius(rKm: number): number {
  const r = Math.max(0.4, rKm || 1.5);
  return Math.max(10.6, Math.min(14.0, 12.9 - Math.log2(r)));
}

export function MapScreen({
  api,
  apiBaseUrl,
  species,
  onChangeSpecies,
  date,
  scenario,
  live,
  onChangeScenario,
  activeZoneId,
  onChangeZoneId,
  customZones,
  signedIn,
  onAccountUpdated,
  onFindingsUpdated,
  focusRequest,
  openCreatorTrigger,
}: Props) {
  const mapRef = useRef<Map3DCanvasHandle>(null);

  const [is3D, setIs3D] = useState(true);
  const [zoneMenuOpen, setZoneMenuOpen] = useState(false);
  const [filterOpen, setFilterOpen] = useState(false);

  // Favorite zone creator state
  const [creatorOpen, setCreatorOpen] = useState(false);
  const [pickMode, setPickMode] = useState(false);
  const [creatorCenter, setCreatorCenter] = useState<{ lon: number; lat: number } | null>(null);
  const [creatorName, setCreatorName] = useState("");
  const [creatorRadius, setCreatorRadius] = useState(1.5);
  const [creatorSetFav, setCreatorSetFav] = useState(true);
  const [savingZone, setSavingZone] = useState(false);

  // Inspector state
  const [inspecting, setInspecting] = useState(false);
  const [inspectData, setInspectData] = useState<InspectResponse | null>(null);
  const [savingPin, setSavingPin] = useState(false);
  const [locatingGps, setLocatingGps] = useState(false);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const showToast = (msg: string) => {
    setToastMsg(msg);
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => setToastMsg(null), 3200);
  };

  const activeCustomZone = useMemo(
    () => customZones.find((z) => z.id === activeZoneId) || null,
    [customZones, activeZoneId]
  );

  const activeZoneLabel = useMemo(() => {
    if (activeCustomZone) return activeCustomZone.name;
    const base = BASE_ZONES.find((z) => z.id === activeZoneId);
    return base ? base.shortName : "Lozoya–Morcuera";
  }, [activeCustomZone, activeZoneId]);

  const activeSpeciesLabel = useMemo(
    () => SPECIES_OPTIONS.find((s) => s.id === species)?.shortName || "B. edulis",
    [species]
  );

  const previewCircle = useMemo(() => {
    if (!creatorOpen || !creatorCenter) return null;
    return { lon: creatorCenter.lon, lat: creatorCenter.lat, radiusKm: creatorRadius };
  }, [creatorOpen, creatorCenter, creatorRadius]);

  // Handle external navigation requests (from Mis zonas / Setales tabs)
  useEffect(() => {
    if (!focusRequest) return;
    if (focusRequest.zoneId) {
      onChangeZoneId(focusRequest.zoneId);
    }
    mapRef.current?.flyTo({
      center: [focusRequest.lon, focusRequest.lat],
      zoom: focusRequest.zoom || 13.4,
    });
    if (focusRequest.inspect) {
      handleInspect(focusRequest.lon, focusRequest.lat, true);
    }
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
    }
  };

  const openCreator = () => {
    setZoneMenuOpen(false);
    setInspectData(null);
    setCreatorOpen(true);
    setPickMode(true);
    setCreatorCenter(null);
    setCreatorName("");
    setCreatorRadius(1.5);
    setCreatorSetFav(true);
    showToast("Toca un punto del mapa para fijar el centro de tu zona.");
  };

  const closeCreator = () => {
    setCreatorOpen(false);
    setPickMode(false);
    setCreatorCenter(null);
  };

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
      });
      await onAccountUpdated();
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      closeCreator();
      showToast(`"${res.custom_zone.name}" guardada en Mis zonas favoritas.`);
    } catch (err: any) {
      Alert.alert("No se pudo guardar", err?.message || "Revisa la conexión con el servidor.");
    } finally {
      setSavingZone(false);
    }
  };

  const handleInspect = async (lon: number, lat: number, skipAutoFly = false) => {
    setInspecting(true);
    mapRef.current?.setSelectedMarker(lon, lat, true);
    try {
      const d = await api.inspectPoint({
        lon,
        lat,
        zone: activeZoneId,
        species,
        date,
        scenario,
        live,
      });
      setInspectData(d);
      mapRef.current?.setSelectedMarker(lon, lat, d.in_bounds);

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
      showToast(err?.message || "Sin conexión con el servidor local.");
    } finally {
      setInspecting(false);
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
        date,
        found: true,
      });
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      mapRef.current?.refreshFindings();
      mapRef.current?.reloadOverlay();
      await Promise.all([onFindingsUpdated(), onAccountUpdated()]);
      showToast("Setal guardado en tu Boletáculo Privado.");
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
    } catch (err: any) {
      showToast("No se pudo obtener tu ubicación GPS.");
    } finally {
      setLocatingGps(false);
    }
  };

  const isProhibited = Boolean(inspectData?.legal && inspectData.legal.zone_id === 0);

  return (
    <View style={styles.root}>
      <Map3DCanvas
        ref={mapRef}
        apiBaseUrl={apiBaseUrl}
        species={species}
        date={date}
        scenario={scenario}
        live={live}
        is3D={is3D}
        activeCustomZone={activeCustomZone}
        previewCircle={previewCircle}
        pickMode={pickMode}
        onMapTap={(lon, lat) => handleInspect(lon, lat)}
        onPickCenter={handlePickCenter}
      />

      {/* Top floating bar: Zone dropdown + Pink + Zona + Species chip */}
      <View style={styles.topBar}>
        <TouchableOpacity
          style={[styles.pillBtn, activeCustomZone ? styles.pillBtnFavActive : styles.pillBtnAccent]}
          onPress={() => setZoneMenuOpen(true)}
          activeOpacity={0.82}
        >
          <Text
            style={[
              styles.pillText,
              { color: activeCustomZone ? THEME.pinkBright : THEME.accentBright },
            ]}
            numberOfLines={1}
          >
            {activeZoneLabel}
          </Text>
          <Ionicons
            name="chevron-down"
            size={14}
            color={activeCustomZone ? THEME.pinkBright : THEME.accentBright}
          />
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.pillBtn, styles.pillBtnPink]}
          onPress={() => (creatorOpen ? closeCreator() : openCreator())}
          activeOpacity={0.82}
        >
          <Ionicons name="add" size={15} color={THEME.pinkBright} />
          <Text style={[styles.pillText, { color: THEME.pinkBright }]}>Zona</Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.pillBtn, styles.pillBtnNeutral]}
          onPress={() => setFilterOpen(true)}
          activeOpacity={0.82}
        >
          <Ionicons name="options-outline" size={14} color={THEME.text} />
          <Text style={styles.pillText} numberOfLines={1}>
            {activeSpeciesLabel}
          </Text>
        </TouchableOpacity>
      </View>

      {/* Toast */}
      {toastMsg ? (
        <View style={styles.toast}>
          <Text style={styles.toastText}>{toastMsg}</Text>
        </View>
      ) : null}

      {/* Pink floating favorite zone creator */}
      {creatorOpen ? (
        <View style={styles.creatorCard}>
          <View style={styles.rowBetween}>
            <Text style={styles.creatorTitle}>Nueva zona favorita</Text>
            <TouchableOpacity onPress={closeCreator}>
              <Ionicons name="close" size={18} color={THEME.textSoft} />
            </TouchableOpacity>
          </View>

          <View style={styles.coordBox}>
            <Text style={styles.coordText}>
              {creatorCenter
                ? `${creatorCenter.lat.toFixed(4)}° N, ${creatorCenter.lon.toFixed(4)}° E`
                : "Toca el mapa para fijar el centro"}
            </Text>
            <TouchableOpacity
              style={[styles.miniPickBtn, pickMode && styles.miniPickBtnActive]}
              onPress={() => setPickMode(!pickMode)}
            >
              <Text style={styles.miniPickText}>{pickMode ? "Tocando..." : "Mover"}</Text>
            </TouchableOpacity>
          </View>

          <TextInput
            value={creatorName}
            onChangeText={setCreatorName}
            placeholder="Nombre (ej. Pinar de Canencia)"
            placeholderTextColor={THEME.muted}
            style={styles.input}
            maxLength={60}
          />

          <View style={styles.rowBetween}>
            <Text style={styles.smallLabel}>Radio: {creatorRadius.toFixed(2).replace(/\.00$/, "")} km</Text>
            <View style={styles.stepperRow}>
              <TouchableOpacity
                style={styles.stepBtn}
                onPress={() => setCreatorRadius((r) => Math.max(0.5, Number((r - 0.25).toFixed(2))))}
              >
                <Ionicons name="remove" size={16} color={THEME.text} />
              </TouchableOpacity>
              <TouchableOpacity
                style={styles.stepBtn}
                onPress={() => setCreatorRadius((r) => Math.min(8.0, Number((r + 0.25).toFixed(2))))}
              >
                <Ionicons name="add" size={16} color={THEME.text} />
              </TouchableOpacity>
            </View>
          </View>

          <View style={styles.rowBetween}>
            <Text style={styles.smallLabel}>Usar como favorita en calendario</Text>
            <Switch
              value={creatorSetFav}
              onValueChange={setCreatorSetFav}
              trackColor={{ false: "#334155", true: THEME.pink }}
              thumbColor="#ffffff"
            />
          </View>

          <TouchableOpacity
            style={[styles.savePinkBtn, savingZone && { opacity: 0.6 }]}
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
      ) : null}

      {/* Floating bottom-right controls: 3D/Cenital + GPS */}
      <View style={[styles.floatingRight, inspectData ? { bottom: 235 } : { bottom: 18 }]}>
        <View style={styles.modeSwitch}>
          <TouchableOpacity
            style={[styles.modeBtn, is3D && styles.modeBtnActive]}
            onPress={() => setIs3D(true)}
          >
            <Text style={[styles.modeBtnText, is3D && styles.modeBtnTextActive]}>3D</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.modeBtn, !is3D && styles.modeBtnActive]}
            onPress={() => setIs3D(false)}
          >
            <Text style={[styles.modeBtnText, !is3D && styles.modeBtnTextActive]}>Cenital</Text>
          </TouchableOpacity>
        </View>

        <TouchableOpacity
          style={styles.gpsBtn}
          onPress={handleUseGps}
          disabled={locatingGps}
          activeOpacity={0.82}
        >
          {locatingGps ? (
            <ActivityIndicator size="small" color={THEME.accentBright} />
          ) : (
            <Ionicons name="locate" size={20} color={THEME.text} />
          )}
        </TouchableOpacity>
      </View>

      {/* Bottom Inspector Sheet */}
      {inspecting || inspectData ? (
        <View style={styles.inspectorSheet}>
          <View style={styles.rowBetween}>
            <Text style={styles.inspectorTitle}>
              {inspectData?.zone_name || "Inspector Microclimático"}
            </Text>
            <TouchableOpacity
              onPress={() => {
                setInspectData(null);
                mapRef.current?.setSelectedMarker(null, null);
              }}
            >
              <Ionicons name="close" size={20} color={THEME.textSoft} />
            </TouchableOpacity>
          </View>

          {inspecting ? (
            <View style={{ paddingVertical: 18, alignItems: "center" }}>
              <ActivityIndicator color={THEME.accentBright} />
            </View>
          ) : inspectData && !inspectData.in_bounds ? (
            <Text style={styles.outText}>
              Punto fuera de las 4 comarcas activas ({inspectData.distance_km} km hasta{" "}
              {inspectData.nearest_zone}).
            </Text>
          ) : inspectData ? (
            <View style={{ gap: 8, marginTop: 4 }}>
              <View style={styles.scoreRow}>
                {isProhibited ? (
                  <View style={styles.prohibitedPill}>
                    <Text style={styles.prohibitedText}>••% · Prohibido recolectar</Text>
                  </View>
                ) : (
                  <View style={styles.scoreLine}>
                    <Text style={styles.scoreBig}>
                      {inspectData.scores?.final_suitability_pct ?? 0}%
                    </Text>
                    <Text style={styles.scoreSub}>idoneidad hoy</Text>
                  </View>
                )}

                {inspectData.legal ? (
                  <View
                    style={[
                      styles.legalChip,
                      inspectData.legal.zone_id === 0
                        ? styles.legalBan
                        : inspectData.legal.zone_id === 1
                        ? styles.legalWarn
                        : styles.legalOk,
                    ]}
                  >
                    <Text style={styles.legalChipText} numberOfLines={1}>
                      {inspectData.legal.municipality || inspectData.legal.label}
                    </Text>
                  </View>
                ) : null}
              </View>

              <View style={styles.metaGrid}>
                <Text style={styles.metaItem}>
                  Cota: <Text style={styles.metaStrong}>{Math.round(inspectData.terrain?.elevation_m || 0)} m</Text>
                </Text>
                <Text style={styles.metaItem}>
                  Bosque: <Text style={styles.metaStrong}>{inspectData.ecology?.host_label || "—"}</Text>
                </Text>
                <Text style={styles.metaItem}>
                  T suelo: <Text style={styles.metaStrong}>{inspectData.microclimate?.soil_temp_c ?? "—"} °C</Text>
                </Text>
                <Text style={styles.metaItem}>
                  Lluvia 25d: <Text style={styles.metaStrong}>{inspectData.microclimate?.precip_25d_mm ?? "—"} mm</Text>
                </Text>
              </View>

              {!isProhibited ? (
                <TouchableOpacity
                  style={[styles.saveSetalBtn, savingPin && { opacity: 0.6 }]}
                  onPress={handleSavePrivateSetal}
                  disabled={savingPin}
                >
                  {savingPin ? (
                    <ActivityIndicator size="small" color={THEME.accentBright} />
                  ) : (
                    <>
                      <Ionicons name="bookmark-outline" size={16} color={THEME.accentBright} />
                      <Text style={styles.saveSetalText}>Guardar setal en Boletáculo Privado</Text>
                    </>
                  )}
                </TouchableOpacity>
              ) : null}
            </View>
          ) : null}
        </View>
      ) : null}

      {/* Zone selector modal */}
      <Modal visible={zoneMenuOpen} transparent animationType="fade" onRequestClose={() => setZoneMenuOpen(false)}>
        <Pressable style={styles.modalBackdrop} onPress={() => setZoneMenuOpen(false)}>
          <Pressable style={styles.modalCard} onPress={() => {}}>
            <Text style={styles.modalEyebrow}>MADRID · COMARCAS</Text>
            <ScrollView style={{ maxHeight: 360 }}>
              {BASE_ZONES.map((z) => {
                const active = activeZoneId === z.id;
                return (
                  <TouchableOpacity
                    key={z.id}
                    style={[styles.modalRow, active && styles.modalRowActive]}
                    onPress={() => flyToZone(z.id)}
                  >
                    <Text style={[styles.modalRowText, active && { color: THEME.accentBright, fontWeight: "700" }]}>
                      {z.name}
                    </Text>
                    {active ? <Ionicons name="checkmark" size={16} color={THEME.accentBright} /> : null}
                  </TouchableOpacity>
                );
              })}

              {customZones.length > 0 ? (
                <>
                  <Text style={[styles.modalEyebrow, { marginTop: 12 }]}>MIS ZONAS FAVORITAS</Text>
                  {customZones.map((cz) => {
                    const active = activeZoneId === cz.id;
                    return (
                      <TouchableOpacity
                        key={cz.id}
                        style={[styles.modalRow, active && styles.modalRowPinkActive]}
                        onPress={() => flyToZone(cz.id)}
                      >
                        <Text style={[styles.modalRowText, active && { color: THEME.pinkBright, fontWeight: "700" }]}>
                          {cz.name}
                        </Text>
                        {active ? <Ionicons name="checkmark" size={16} color={THEME.pinkBright} /> : null}
                      </TouchableOpacity>
                    );
                  })}
                </>
              ) : null}
            </ScrollView>
          </Pressable>
        </Pressable>
      </Modal>

      {/* Species & Scenario modal */}
      <Modal visible={filterOpen} transparent animationType="fade" onRequestClose={() => setFilterOpen(false)}>
        <Pressable style={styles.modalBackdrop} onPress={() => setFilterOpen(false)}>
          <Pressable style={styles.modalCard} onPress={() => {}}>
            <Text style={styles.modalEyebrow}>ESPECIE OBJETIVO</Text>
            {SPECIES_OPTIONS.map((sp) => {
              const active = species === sp.id;
              return (
                <TouchableOpacity
                  key={sp.id}
                  style={[styles.modalRow, active && styles.modalRowActive]}
                  onPress={() => {
                    onChangeSpecies(sp.id);
                    setFilterOpen(false);
                  }}
                >
                  <Text style={[styles.modalRowText, active && { color: THEME.accentBright, fontWeight: "700" }]}>
                    {sp.name}
                  </Text>
                  {active ? <Ionicons name="checkmark" size={16} color={THEME.accentBright} /> : null}
                </TouchableOpacity>
              );
            })}

            <Text style={[styles.modalEyebrow, { marginTop: 14 }]}>ESCENARIO METEOROLÓGICO</Text>
            {[
              { id: "live", label: "Tiempo Real (AEMET + Open-Meteo)", live: true, sc: "climatology" },
              { id: "climatology", label: "Climatología histórica (AEMET)", live: false, sc: "climatology" },
              { id: "autumn_bloom", label: "Simulación: Otoño óptimo", live: false, sc: "autumn_bloom" },
            ].map((opt) => {
              const active = (opt.live && live) || (!opt.live && !live && scenario === opt.sc);
              return (
                <TouchableOpacity
                  key={opt.id}
                  style={[styles.modalRow, active && styles.modalRowActive]}
                  onPress={() => {
                    onChangeScenario(opt.sc, opt.live);
                    setFilterOpen(false);
                  }}
                >
                  <Text style={[styles.modalRowText, active && { color: THEME.accentBright, fontWeight: "700" }]}>
                    {opt.label}
                  </Text>
                  {active ? <Ionicons name="checkmark" size={16} color={THEME.accentBright} /> : null}
                </TouchableOpacity>
              );
            })}
          </Pressable>
        </Pressable>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: THEME.bg },
  topBar: {
    position: "absolute",
    top: 12,
    left: 12,
    right: 12,
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  pillBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 999,
    borderWidth: 1,
    backgroundColor: THEME.panelGlass,
  },
  pillBtnAccent: { borderColor: THEME.accentBorder, flex: 1, justifyContent: "space-between" },
  pillBtnFavActive: {
    borderColor: THEME.pinkBorder,
    backgroundColor: "rgba(38, 20, 30, 0.94)",
    flex: 1,
    justifyContent: "space-between",
  },
  pillBtnPink: { borderColor: THEME.pinkBorder, backgroundColor: "rgba(38, 20, 30, 0.94)" },
  pillBtnNeutral: { borderColor: THEME.borderStrong },
  pillText: { color: THEME.text, fontSize: 12.5, fontWeight: "600", flexShrink: 1 },
  toast: {
    position: "absolute",
    top: 62,
    left: 16,
    right: 16,
    backgroundColor: THEME.panelGlass,
    borderColor: THEME.accentBorder,
    borderWidth: 1,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 9,
  },
  toastText: { color: THEME.text, fontSize: 12.5, textAlign: "center" },
  creatorCard: {
    position: "absolute",
    top: 62,
    left: 14,
    right: 14,
    backgroundColor: THEME.panelGlass,
    borderColor: THEME.pinkBorder,
    borderWidth: 1,
    borderRadius: 16,
    padding: 14,
    gap: 10,
  },
  creatorTitle: { color: THEME.pinkBright, fontSize: 14, fontWeight: "700" },
  rowBetween: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 10 },
  coordBox: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    backgroundColor: THEME.bg,
    borderWidth: 1,
    borderColor: THEME.border,
    borderRadius: 10,
    paddingHorizontal: 10,
    paddingVertical: 8,
  },
  coordText: { color: THEME.textSoft, fontSize: 11.5, fontFamily: "Courier" },
  miniPickBtn: {
    borderWidth: 1,
    borderColor: THEME.borderStrong,
    paddingHorizontal: 9,
    paddingVertical: 4,
    borderRadius: 7,
  },
  miniPickBtnActive: { borderColor: THEME.pink, backgroundColor: THEME.pinkSoft },
  miniPickText: { color: THEME.text, fontSize: 11, fontWeight: "600" },
  input: {
    backgroundColor: THEME.panelSoft,
    color: THEME.text,
    borderWidth: 1,
    borderColor: THEME.borderStrong,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 9,
    fontSize: 13.5,
  },
  smallLabel: { color: THEME.textSoft, fontSize: 12.5 },
  stepperRow: { flexDirection: "row", gap: 8 },
  stepBtn: {
    width: 34,
    height: 30,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: THEME.borderStrong,
    backgroundColor: THEME.panelSoft,
    alignItems: "center",
    justifyContent: "center",
  },
  savePinkBtn: {
    backgroundColor: "#DB2777",
    borderRadius: 10,
    paddingVertical: 11,
    alignItems: "center",
  },
  savePinkBtnText: { color: "#fff", fontWeight: "700", fontSize: 13.5 },
  floatingRight: {
    position: "absolute",
    right: 12,
    alignItems: "flex-end",
    gap: 10,
  },
  modeSwitch: {
    flexDirection: "row",
    backgroundColor: THEME.panelGlass,
    borderWidth: 1,
    borderColor: THEME.borderStrong,
    borderRadius: 999,
    padding: 3,
  },
  modeBtn: { paddingHorizontal: 11, paddingVertical: 6, borderRadius: 999 },
  modeBtnActive: { backgroundColor: THEME.accentSoft, borderWidth: 1, borderColor: THEME.accentBorder },
  modeBtnText: { color: THEME.textSoft, fontSize: 12, fontWeight: "600" },
  modeBtnTextActive: { color: THEME.accentBright },
  gpsBtn: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: THEME.panelGlass,
    borderWidth: 1,
    borderColor: THEME.borderStrong,
    alignItems: "center",
    justifyContent: "center",
  },
  inspectorSheet: {
    position: "absolute",
    left: 12,
    right: 12,
    bottom: 12,
    backgroundColor: THEME.panelGlass,
    borderWidth: 1,
    borderColor: THEME.borderStrong,
    borderRadius: 18,
    padding: 14,
  },
  inspectorTitle: { color: THEME.text, fontSize: 14.5, fontWeight: "700" },
  outText: { color: THEME.amber, fontSize: 12.5, marginTop: 6, lineHeight: 18 },
  scoreRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 },
  scoreLine: { flexDirection: "row", alignItems: "baseline", gap: 6 },
  scoreBig: { color: THEME.accentBright, fontSize: 28, fontWeight: "800" },
  scoreSub: { color: THEME.muted, fontSize: 12 },
  prohibitedPill: {
    backgroundColor: THEME.dangerSoft,
    borderColor: "rgba(248, 113, 113, 0.4)",
    borderWidth: 1,
    borderRadius: 8,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  prohibitedText: { color: THEME.danger, fontWeight: "700", fontSize: 12.5 },
  legalChip: { borderRadius: 999, paddingHorizontal: 10, paddingVertical: 4, maxWidth: "52%" },
  legalOk: { backgroundColor: THEME.accentSoft },
  legalWarn: { backgroundColor: "rgba(251, 191, 36, 0.16)" },
  legalBan: { backgroundColor: THEME.dangerSoft },
  legalChipText: { color: THEME.text, fontSize: 11, fontWeight: "600" },
  metaGrid: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  metaItem: { color: THEME.muted, fontSize: 12, width: "47%" },
  metaStrong: { color: THEME.text, fontWeight: "600" },
  saveSetalBtn: {
    marginTop: 4,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: THEME.accentSoft,
    borderColor: THEME.accentBorder,
    borderWidth: 1,
    borderRadius: 11,
    paddingVertical: 10,
  },
  saveSetalText: { color: THEME.accentBright, fontWeight: "700", fontSize: 13 },
  modalBackdrop: {
    flex: 1,
    backgroundColor: "rgba(0,0,0,0.58)",
    justifyContent: "center",
    padding: 20,
  },
  modalCard: {
    backgroundColor: THEME.panel,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: THEME.borderStrong,
    padding: 16,
  },
  modalEyebrow: {
    color: THEME.muted,
    fontSize: 10.5,
    fontWeight: "700",
    letterSpacing: 0.9,
    marginBottom: 8,
  },
  modalRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingVertical: 11,
    paddingHorizontal: 10,
    borderRadius: 10,
  },
  modalRowActive: { backgroundColor: THEME.accentSoft },
  modalRowPinkActive: { backgroundColor: THEME.pinkSoft },
  modalRowText: { color: THEME.text, fontSize: 14 },
});
