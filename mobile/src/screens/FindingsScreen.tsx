import React, { useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import * as Location from "expo-location";
import * as Haptics from "expo-haptics";
import {
  BoletariaApi,
  getTodayIso,
  isServiceUnavailableError,
  SERVICE_UNAVAILABLE_MSG,
} from "../api/client";
import { BottomSheetModal } from "../components/BottomSheetModal";
import { BoletusTabIcon } from "../components/TabIcons";
import { LIGHT_THEME, SERIF_FONT } from "../theme";
import {
  FindingRecord,
  formatSpeciesDisplayName,
  PrivateModelSummary,
  SPECIES_GROUPS,
  SpeciesId,
} from "../types";
import { playSetalSavedSound } from "../utils/sounds";

interface Props {
  api: BoletariaApi;
  species: SpeciesId;
  findings: FindingRecord[];
  privateModel: PrivateModelSummary | null;
  onRefreshAll: () => Promise<void>;
  onOpenFindingOnMap: (finding: FindingRecord) => void;
}

function formatDateEs(iso?: string): string {
  if (!iso) return "—";
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso));
  return m ? `${m[3]}/${m[2]}/${m[1]}` : String(iso);
}

export function FindingsScreen({
  api,
  species,
  findings,
  privateModel,
  onRefreshAll,
  onOpenFindingOnMap,
}: Props) {
  const [savingGps, setSavingGps] = useState(false);
  const [logFound, setLogFound] = useState<boolean>(true);
  const [serviceBanner, setServiceBanner] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [editingFinding, setEditingFinding] = useState<FindingRecord | null>(null);
  const [updatingSpecies, setUpdatingSpecies] = useState(false);

  const handleChangeSpecies = async (nextSpecies: SpeciesId) => {
    if (!editingFinding || updatingSpecies) return;
    if (editingFinding.species === nextSpecies) {
      setEditingFinding(null);
      return;
    }
    setUpdatingSpecies(true);
    setServiceBanner(null);
    try {
      await api.updateFindingSpecies(editingFinding, nextSpecies);
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setEditingFinding(null);
      await onRefreshAll();
    } catch (err: any) {
      if (isServiceUnavailableError(err)) {
        setServiceBanner(SERVICE_UNAVAILABLE_MSG);
      } else {
        Alert.alert("Error", err?.message || "No se pudo actualizar la especie.");
      }
    } finally {
      setUpdatingSpecies(false);
    }
  };

  const handleSaveCurrentGps = async () => {
    setSavingGps(true);
    setServiceBanner(null);
    try {
      const { status } = await Location.requestForegroundPermissionsAsync();
      if (status !== "granted") {
        Alert.alert(
          "Permiso GPS requerido",
          "Activa la ubicación para registrar un punto en tu posición actual."
        );
        return;
      }
      const pos = await Location.getCurrentPositionAsync({
        accuracy: Location.Accuracy.High,
      });
      await api.addFinding({
        lon: pos.coords.longitude,
        lat: pos.coords.latitude,
        species,
        date: getTodayIso(),
        found: logFound,
        notes: logFound
          ? "Registrado con GPS desde la app móvil"
          : "Salida sin éxito registrada con GPS desde la app móvil",
      });
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      playSetalSavedSound();
      await onRefreshAll();
      Alert.alert(
        logFound ? "Setal guardado" : "Salida sin éxito guardada",
        logFound
          ? "Tu Boletáculo Privado se ha recalibrado con este punto."
          : "Tu mapa personal ajusta a la baja este sector con esta salida sin éxito."
      );
    } catch (err: any) {
      if (isServiceUnavailableError(err)) {
        setServiceBanner(SERVICE_UNAVAILABLE_MSG);
      } else {
        Alert.alert("Error", err?.message || "No se pudo guardar el registro por GPS.");
      }
    } finally {
      setSavingGps(false);
    }
  };

  const handleDelete = (f: FindingRecord) => {
    Alert.alert("Eliminar setal", "¿Eliminar esta chincheta de tu Boletáculo Privado?", [
      { text: "Cancelar", style: "cancel" },
      {
        text: "Eliminar",
        style: "destructive",
        onPress: async () => {
          setDeletingId(f.id);
          setServiceBanner(null);
          try {
            await api.deleteFinding(f.id);
            await onRefreshAll();
          } catch (err: any) {
            if (isServiceUnavailableError(err)) {
              setServiceBanner(SERVICE_UNAVAILABLE_MSG);
            } else {
              Alert.alert("Error", err?.message || "No se pudo eliminar.");
            }
          } finally {
            setDeletingId(null);
          }
        },
      },
    ]);
  };

  const foundCount =
    privateModel?.found_count ?? findings.filter((item) => item.found !== false && !item.spot).length;
  const emptyCount =
    privateModel?.empty_count ?? findings.filter((item) => item.found === false).length;

  return (
    <ScrollView
      style={styles.root}
      contentContainerStyle={styles.content}
      showsVerticalScrollIndicator={false}
    >
      <View style={styles.headerBlock}>
        <View style={styles.headerEyebrowRow}>
          <Text style={styles.eyebrow}>BOLETÁCULO PRIVADO</Text>
          {privateModel?.calibration_status ? (
            <View style={styles.modelPill}>
              <View style={styles.modelDot} />
              <Text style={styles.modelPillText}>{privateModel.calibration_status}</Text>
            </View>
          ) : null}
        </View>
        <Text style={styles.title}>Setales privados</Text>
        <Text style={styles.subtitle}>
          Capa privada aislada en tu cuenta. Cada hallazgo recalibra automáticamente tu mapa
          personal.
        </Text>
      </View>

      {serviceBanner ? (
        <View style={styles.outageBanner}>
          <Ionicons name="cloud-offline-outline" size={16} color={LIGHT_THEME.amber} />
          <Text style={styles.outageBannerText}>{serviceBanner}</Text>
          <TouchableOpacity onPress={() => setServiceBanner(null)} hitSlop={8}>
            <Ionicons name="close" size={16} color={LIGHT_THEME.textSoft} />
          </TouchableOpacity>
        </View>
      ) : null}

      <View style={styles.kpiRow}>
        <View style={styles.kpiCard}>
          <Text style={styles.kpiVal}>{privateModel?.total_pins ?? findings.length}</Text>
          <Text style={styles.kpiLbl}>Setales</Text>
        </View>
        <View style={styles.kpiCard}>
          <Text style={styles.kpiVal}>{foundCount}</Text>
          <Text style={styles.kpiLbl}>Con hallazgo</Text>
        </View>
        <View style={styles.kpiCard}>
          <Text style={[styles.kpiVal, { color: LIGHT_THEME.terracotta }]}>{emptyCount}</Text>
          <Text style={styles.kpiLbl}>Sin éxito</Text>
        </View>
      </View>

      <View style={styles.outcomeToggleRow}>
        <TouchableOpacity
          style={[styles.outcomeBtn, logFound && styles.outcomeBtnFoundActive]}
          onPress={() => {
            Haptics.selectionAsync().catch(() => {});
            setLogFound(true);
          }}
          activeOpacity={0.82}
        >
          <Ionicons
            name="checkmark-circle-outline"
            size={15}
            color={logFound ? LIGHT_THEME.mossDark : LIGHT_THEME.muted}
          />
          <Text style={[styles.outcomeBtnText, logFound && styles.outcomeBtnTextFound]}>
            Con hallazgo
          </Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.outcomeBtn, !logFound && styles.outcomeBtnEmptyActive]}
          onPress={() => {
            Haptics.selectionAsync().catch(() => {});
            setLogFound(false);
          }}
          activeOpacity={0.82}
        >
          <Ionicons
            name="close-circle-outline"
            size={15}
            color={!logFound ? LIGHT_THEME.terracotta : LIGHT_THEME.muted}
          />
          <Text style={[styles.outcomeBtnText, !logFound && styles.outcomeBtnTextEmpty]}>
            Salida sin éxito
          </Text>
        </TouchableOpacity>
      </View>

      <TouchableOpacity
        style={[
          styles.gpsSaveCta,
          !logFound && styles.gpsSaveCtaEmpty,
          savingGps && { opacity: 0.65 },
        ]}
        onPress={handleSaveCurrentGps}
        disabled={savingGps}
        activeOpacity={0.85}
      >
        {savingGps ? (
          <ActivityIndicator size="small" color={LIGHT_THEME.onAccent} />
        ) : (
          <>
            <Ionicons name="locate" size={18} color={LIGHT_THEME.onAccent} />
            <Text style={styles.gpsSaveText}>
              {logFound
                ? "Registrar setal en mi GPS actual"
                : "Registrar salida sin éxito en mi GPS"}
            </Text>
          </>
        )}
      </TouchableOpacity>

      {findings.length === 0 ? (
        <View style={styles.emptyCard}>
          <View style={styles.emptyIconWrap}>
            <Ionicons name="bookmark-outline" size={26} color={LIGHT_THEME.muted} />
          </View>
          <Text style={styles.emptyTitle}>Sin setales registrados</Text>
          <Text style={styles.emptyText}>
            Toca cualquier punto del mapa 3D o usa el botón GPS de arriba cuando encuentres un
            setal en el monte.
          </Text>
        </View>
      ) : (
        findings.map((f) => {
          const busy = deletingId === f.id;
          return (
            <View key={f.id} style={styles.pinCard}>
              <View style={styles.pinInfo}>
                <View style={styles.pinHeaderRow}>
                  <Text style={styles.pinSpecies}>{formatSpeciesDisplayName(f.species)}</Text>
                  <View style={styles.datePill}>
                    <Text style={styles.datePillText}>{formatDateEs(f.date)}</Text>
                  </View>
                  {f.found === false ? (
                    <View style={styles.emptyOutingPill}>
                      <Text style={styles.emptyOutingPillText}>Sin éxito</Text>
                    </View>
                  ) : null}
                  {f.kg != null && f.kg > 0 ? (
                    <View style={styles.kgPill}>
                      <Text style={styles.kgPillText}>{f.kg} kg</Text>
                    </View>
                  ) : null}
                </View>

                <Text style={styles.pinCoords}>
                  {Number(f.lat).toFixed(4)}° N, {Number(f.lon).toFixed(4)}° E
                </Text>

                {f.notes ? <Text style={styles.pinNotes}>{f.notes}</Text> : null}
              </View>

              <View style={styles.pinActions}>
                <TouchableOpacity
                  style={styles.editBtn}
                  onPress={() => {
                    Haptics.selectionAsync().catch(() => {});
                    setEditingFinding(f);
                  }}
                  disabled={busy}
                  activeOpacity={0.8}
                  accessibilityLabel="Editar especie"
                >
                  <Ionicons name="create-outline" size={16} color={LIGHT_THEME.textSoft} />
                </TouchableOpacity>
                <TouchableOpacity
                  style={styles.goBtn}
                  onPress={() => onOpenFindingOnMap(f)}
                  disabled={busy}
                  activeOpacity={0.8}
                  accessibilityLabel="Ver en Studio"
                >
                  <Ionicons name="navigate-outline" size={16} color={LIGHT_THEME.moss} />
                </TouchableOpacity>
                <TouchableOpacity
                  style={styles.delBtn}
                  onPress={() => handleDelete(f)}
                  disabled={busy}
                  activeOpacity={0.8}
                  accessibilityLabel="Eliminar setal"
                >
                  {busy ? (
                    <ActivityIndicator size="small" color={LIGHT_THEME.danger} />
                  ) : (
                    <Ionicons name="trash-outline" size={16} color={LIGHT_THEME.danger} />
                  )}
                </TouchableOpacity>
              </View>
            </View>
          );
        })
      )}

      {/* Edit Finding Species Modal */}
      <BottomSheetModal
        visible={editingFinding !== null}
        onClose={() => setEditingFinding(null)}
        sheetStyle={styles.editSheet}
        header={
          <View style={styles.editHeader}>
            <Text style={styles.editTitle}>Cambiar especie del setal</Text>
            <TouchableOpacity onPress={() => setEditingFinding(null)} hitSlop={8}>
              <Ionicons name="close" size={20} color={LIGHT_THEME.textSoft} />
            </TouchableOpacity>
          </View>
        }
      >
        <View style={styles.editSpeciesList}>
          {SPECIES_GROUPS.map((grp) => (
            <View key={grp.key} style={{ gap: 6 }}>
              <Text
                style={{
                  color: LIGHT_THEME.muted,
                  fontSize: 10,
                  fontWeight: "700",
                  letterSpacing: 0.8,
                  marginTop: grp.key === "otras_setas" ? 8 : 0,
                }}
              >
                {grp.title}
              </Text>
              {grp.items.map((sp) => {
                const active = editingFinding?.species === sp.id;
                return (
                  <TouchableOpacity
                    key={sp.id}
                    style={[styles.editSpeciesRow, active && styles.editSpeciesRowActive]}
                    onPress={() => handleChangeSpecies(sp.id)}
                    disabled={updatingSpecies}
                    activeOpacity={0.8}
                  >
                    <View style={styles.editSpeciesLeft}>
                      <BoletusTabIcon
                        size={18}
                        color={active ? LIGHT_THEME.moss : LIGHT_THEME.muted}
                        filled={active}
                      />
                      <Text
                        style={[
                          styles.editSpeciesName,
                          active && styles.editSpeciesNameActive,
                        ]}
                      >
                        {sp.name}
                      </Text>
                    </View>
                    {updatingSpecies && active ? (
                      <ActivityIndicator size="small" color={LIGHT_THEME.moss} />
                    ) : active ? (
                      <Ionicons name="checkmark" size={18} color={LIGHT_THEME.moss} />
                    ) : null}
                  </TouchableOpacity>
                );
              })}
            </View>
          ))}
        </View>
      </BottomSheetModal>
    </ScrollView>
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
  content: { padding: 16, gap: 13, paddingBottom: 32 },
  headerBlock: { gap: 4, marginBottom: 2 },
  headerEyebrowRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  eyebrow: {
    color: LIGHT_THEME.moss,
    fontSize: 10.5,
    fontWeight: "700",
    letterSpacing: 1.2,
  },
  modelPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 999,
    paddingHorizontal: 8,
    paddingVertical: 2,
  },
  modelDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: LIGHT_THEME.moss,
  },
  modelPillText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 10.5,
    fontWeight: "700",
  },
  title: {
    color: LIGHT_THEME.text,
    fontFamily: SERIF_FONT,
    fontSize: 25,
    fontWeight: "700",
    letterSpacing: -0.3,
  },
  outageBanner: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    backgroundColor: LIGHT_THEME.amberSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.amberBorder,
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  outageBannerText: {
    flex: 1,
    color: LIGHT_THEME.text,
    fontSize: 12.5,
    lineHeight: 17,
    fontWeight: "600",
  },
  outcomeToggleRow: {
    flexDirection: "row",
    gap: 8,
  },
  outcomeBtn: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    paddingVertical: 9,
    paddingHorizontal: 10,
    borderRadius: 11,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
  },
  outcomeBtnFoundActive: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderColor: LIGHT_THEME.accentBorder,
  },
  outcomeBtnEmptyActive: {
    backgroundColor: "rgba(201, 100, 66, 0.12)",
    borderColor: "rgba(201, 100, 66, 0.42)",
  },
  outcomeBtnText: {
    color: LIGHT_THEME.muted,
    fontSize: 12.5,
    fontWeight: "600",
  },
  outcomeBtnTextFound: {
    color: LIGHT_THEME.mossDark,
    fontWeight: "700",
  },
  outcomeBtnTextEmpty: {
    color: LIGHT_THEME.terracotta,
    fontWeight: "700",
  },
  gpsSaveCtaEmpty: {
    backgroundColor: LIGHT_THEME.terracotta,
    borderColor: "#A64D2F",
  },
  emptyOutingPill: {
    backgroundColor: "rgba(201, 100, 66, 0.12)",
    borderWidth: 1,
    borderColor: "rgba(201, 100, 66, 0.35)",
    borderRadius: 7,
    paddingHorizontal: 7,
    paddingVertical: 2,
  },
  emptyOutingPillText: {
    color: LIGHT_THEME.terracotta,
    fontSize: 11,
    fontWeight: "700",
  },
  subtitle: {
    color: LIGHT_THEME.muted,
    fontSize: 13,
    lineHeight: 19,
  },
  kpiRow: { flexDirection: "row", gap: 10 },
  kpiCard: {
    flex: 1,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 14,
    paddingVertical: 13,
    paddingHorizontal: 10,
    alignItems: "center",
    ...cardShadow,
  },
  kpiVal: {
    color: LIGHT_THEME.moss,
    fontSize: 20,
    fontWeight: "800",
  },
  kpiLbl: {
    color: LIGHT_THEME.muted,
    fontSize: 11,
    marginTop: 3,
    fontWeight: "600",
  },
  gpsSaveCta: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: LIGHT_THEME.moss,
    borderWidth: 1,
    borderColor: LIGHT_THEME.mossDark,
    borderRadius: 12,
    paddingVertical: 13,
    paddingHorizontal: 14,
    ...cardShadow,
  },
  gpsSaveText: {
    color: LIGHT_THEME.onAccent,
    fontWeight: "700",
    fontSize: 13.5,
  },
  emptyCard: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 16,
    padding: 26,
    alignItems: "center",
    gap: 9,
    ...cardShadow,
  },
  emptyIconWrap: {
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    alignItems: "center",
    justifyContent: "center",
  },
  emptyTitle: { color: LIGHT_THEME.text, fontSize: 15.5, fontWeight: "700" },
  emptyText: { color: LIGHT_THEME.muted, fontSize: 13, textAlign: "center", lineHeight: 19 },
  pinCard: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 10,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 15,
    padding: 14,
    ...cardShadow,
  },
  pinInfo: { flex: 1, gap: 5 },
  pinHeaderRow: {
    flexDirection: "row",
    alignItems: "center",
    flexWrap: "wrap",
    gap: 6,
  },
  pinSpecies: {
    color: LIGHT_THEME.text,
    fontSize: 15,
    fontWeight: "700",
    fontStyle: "italic",
  },
  datePill: {
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 7,
    paddingHorizontal: 7,
    paddingVertical: 2,
  },
  datePillText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 11,
    fontWeight: "600",
  },
  kgPill: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 7,
    paddingHorizontal: 7,
    paddingVertical: 2,
  },
  kgPillText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 11,
    fontWeight: "700",
  },
  pinCoords: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
    fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace",
  },
  pinNotes: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12.5,
    lineHeight: 17,
  },
  pinActions: { flexDirection: "row", gap: 6 },
  editBtn: {
    width: 36,
    height: 36,
    borderRadius: 10,
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    alignItems: "center",
    justifyContent: "center",
  },
  goBtn: {
    width: 36,
    height: 36,
    borderRadius: 10,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    alignItems: "center",
    justifyContent: "center",
  },
  delBtn: {
    width: 36,
    height: 36,
    borderRadius: 10,
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.dangerBorder,
    alignItems: "center",
    justifyContent: "center",
  },
  editSheet: {
    backgroundColor: LIGHT_THEME.panel,
    borderTopLeftRadius: 22,
    borderTopRightRadius: 22,
    borderTopWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    paddingHorizontal: 16,
    paddingBottom: 26,
  },
  editHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingBottom: 12,
  },
  editTitle: {
    color: LIGHT_THEME.text,
    fontSize: 16.5,
    fontWeight: "700",
    letterSpacing: -0.2,
  },
  editSpeciesList: {
    gap: 8,
  },
  editSpeciesRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 12,
    paddingHorizontal: 13,
    paddingVertical: 12,
  },
  editSpeciesRowActive: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderColor: LIGHT_THEME.accentBorder,
  },
  editSpeciesLeft: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  editSpeciesName: {
    color: LIGHT_THEME.text,
    fontSize: 14.5,
    fontStyle: "italic",
    fontWeight: "600",
  },
  editSpeciesNameActive: {
    color: LIGHT_THEME.mossDark,
    fontWeight: "700",
  },
});
