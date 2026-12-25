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
import * as Haptics from "expo-haptics";
import {
  BoletariaApi,
  isServiceUnavailableError,
  SERVICE_UNAVAILABLE_MSG,
} from "../api/client";
import { LIGHT_THEME, SERIF_FONT } from "../theme";
import { BASE_ZONES, CustomZone } from "../types";

interface Props {
  api: BoletariaApi;
  customZones: CustomZone[];
  favoriteZoneId: string;
  onRefreshAccount: () => Promise<void>;
  onOpenZoneOnMap: (zone: CustomZone) => void;
  onCreateNewZoneOnMap: () => void;
}

export function ZonesScreen({
  api,
  customZones,
  favoriteZoneId,
  onRefreshAccount,
  onOpenZoneOnMap,
  onCreateNewZoneOnMap,
}: Props) {
  const [busyId, setBusyId] = useState<string | null>(null);
  const [serviceBanner, setServiceBanner] = useState<string | null>(null);

  const handleSetFavorite = async (zone: CustomZone) => {
    setBusyId(zone.id);
    setServiceBanner(null);
    try {
      await api.setFavoriteZone(zone.id);
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      await onRefreshAccount();
    } catch (err: any) {
      if (isServiceUnavailableError(err)) {
        setServiceBanner(SERVICE_UNAVAILABLE_MSG);
      } else {
        Alert.alert("Error", err?.message || "No se pudo fijar la zona favorita.");
      }
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = (zone: CustomZone) => {
    Alert.alert(
      "Eliminar zona",
      `¿Quieres eliminar "${zone.name}" de Mis zonas?`,
      [
        { text: "Cancelar", style: "cancel" },
        {
          text: "Eliminar",
          style: "destructive",
          onPress: async () => {
            setBusyId(zone.id);
            setServiceBanner(null);
            try {
              await api.deleteCustomZone(zone.id);
              await onRefreshAccount();
            } catch (err: any) {
              if (isServiceUnavailableError(err)) {
                setServiceBanner(SERVICE_UNAVAILABLE_MSG);
              } else {
                Alert.alert("Error", err?.message || "No se pudo eliminar.");
              }
            } finally {
              setBusyId(null);
            }
          },
        },
      ]
    );
  };

  return (
    <ScrollView
      style={styles.root}
      contentContainerStyle={styles.content}
      showsVerticalScrollIndicator={false}
    >
      <View style={styles.headerBlock}>
        <Text style={styles.title}>Mis zonas</Text>
        <Text style={styles.subtitle}>
          Contornos delimitados en rosa sobre el terreno 3D y sincronizados con tu calendario
          micológico.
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

      <TouchableOpacity
        style={styles.createCta}
        onPress={onCreateNewZoneOnMap}
        activeOpacity={0.85}
      >
        <Ionicons name="add-circle-outline" size={18} color={LIGHT_THEME.onAccent} />
        <Text style={styles.createCtaText}>Crear nueva zona en el mapa 3D</Text>
      </TouchableOpacity>

      {customZones.length === 0 ? (
        <View style={styles.emptyCard}>
          <View style={styles.emptyIconWrap}>
            <Ionicons name="map-outline" size={26} color={LIGHT_THEME.muted} />
          </View>
          <Text style={styles.emptyTitle}>Aún no tienes zonas guardadas</Text>
          <Text style={styles.emptyText}>
            Pulsa el botón rosa en el mapa 3D para marcar tu sector y ajustar el radio de
            seguimiento.
          </Text>
        </View>
      ) : (
        customZones.map((z) => {
          const isFav = z.id === favoriteZoneId;
          const baseName =
            BASE_ZONES.find((b) => b.id === z.base_zone_id)?.shortName || z.base_zone_id;
          const radiusNum = Number(z.radius_km);
          const radiusText =
            radiusNum < 1
              ? `${Math.round(radiusNum * 1000)} m`
              : `${radiusNum.toFixed(2).replace(/\.?0+$/, "")} km`;
          const busy = busyId === z.id;

          return (
            <View key={z.id} style={[styles.card, isFav && styles.cardFav]}>
              <View style={styles.cardTop}>
                <View style={styles.zoneTitleWrap}>
                  <View style={[styles.zoneDot, isFav && styles.zoneDotFav]} />
                  <Text style={styles.zoneName} numberOfLines={2}>
                    {z.name}
                  </Text>
                </View>
                {isFav ? (
                  <View style={styles.favBadge}>
                    <Ionicons name="star" size={11} color={LIGHT_THEME.pinkBright} />
                    <Text style={styles.favBadgeText}>Favorita</Text>
                  </View>
                ) : null}
              </View>

              <View style={styles.metaPillsRow}>
                <View style={styles.metaPill}>
                  <Ionicons
                    name={z.shape === "polygon" ? "shapes-outline" : "resize-outline"}
                    size={12}
                    color={LIGHT_THEME.textSoft}
                  />
                  <Text style={styles.metaPillText}>
                    {z.shape === "polygon" ? "Forma libre" : `Radio ${radiusText}`}
                  </Text>
                </View>
                <View style={styles.metaPill}>
                  <Ionicons name="trail-sign-outline" size={12} color={LIGHT_THEME.textSoft} />
                  <Text style={styles.metaPillText}>{baseName}</Text>
                </View>
              </View>

              <Text style={styles.coordsText}>
                {Number(z.center_lat).toFixed(4)}° N, {Number(z.center_lon).toFixed(4)}° E
              </Text>

              <View style={styles.actionsRow}>
                <TouchableOpacity
                  style={styles.primaryAction}
                  onPress={() => onOpenZoneOnMap(z)}
                  disabled={busy}
                  activeOpacity={0.82}
                >
                  <Ionicons name="compass-outline" size={15} color={LIGHT_THEME.pinkBright} />
                  <Text style={styles.primaryActionText}>Ver en mapa</Text>
                </TouchableOpacity>

                {!isFav ? (
                  <TouchableOpacity
                    style={styles.secondaryAction}
                    onPress={() => handleSetFavorite(z)}
                    disabled={busy}
                    activeOpacity={0.82}
                  >
                    {busy ? (
                      <ActivityIndicator size="small" color={LIGHT_THEME.text} />
                    ) : (
                      <Text style={styles.secondaryActionText}>Usar favorita</Text>
                    )}
                  </TouchableOpacity>
                ) : null}

                <TouchableOpacity
                  style={styles.deleteBtn}
                  onPress={() => handleDelete(z)}
                  disabled={busy}
                  activeOpacity={0.8}
                >
                  <Ionicons name="trash-outline" size={16} color={LIGHT_THEME.danger} />
                </TouchableOpacity>
              </View>
            </View>
          );
        })
      )}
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
  eyebrow: {
    color: LIGHT_THEME.moss,
    fontSize: 10.5,
    fontWeight: "700",
    letterSpacing: 1.2,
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
  subtitle: {
    color: LIGHT_THEME.muted,
    fontSize: 13,
    lineHeight: 19,
  },
  createCta: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: LIGHT_THEME.moss,
    borderColor: LIGHT_THEME.mossDark,
    borderWidth: 1,
    borderRadius: 12,
    paddingVertical: 13,
    ...cardShadow,
  },
  createCtaText: {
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
  card: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 16,
    padding: 15,
    gap: 10,
    ...cardShadow,
  },
  cardFav: {
    borderColor: LIGHT_THEME.pinkBorder,
  },
  cardTop: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 10,
  },
  zoneTitleWrap: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    flex: 1,
  },
  zoneDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: LIGHT_THEME.muted,
  },
  zoneDotFav: {
    backgroundColor: LIGHT_THEME.pink,
  },
  zoneName: {
    color: LIGHT_THEME.text,
    fontSize: 16,
    fontWeight: "700",
    letterSpacing: -0.2,
    flex: 1,
  },
  favBadge: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    backgroundColor: LIGHT_THEME.pinkSoft,
    borderColor: LIGHT_THEME.pinkBorder,
    borderWidth: 1,
    borderRadius: 999,
    paddingHorizontal: 9,
    paddingVertical: 3,
  },
  favBadgeText: {
    color: LIGHT_THEME.pinkBright,
    fontSize: 11,
    fontWeight: "700",
  },
  metaPillsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 7,
  },
  metaPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 8,
    paddingHorizontal: 9,
    paddingVertical: 4,
  },
  metaPillText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12,
    fontWeight: "600",
  },
  coordsText: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
    fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace",
  },
  actionsRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    paddingTop: 10,
    borderTopWidth: 1,
    borderTopColor: LIGHT_THEME.border,
  },
  primaryAction: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    backgroundColor: LIGHT_THEME.pinkSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.pinkBorder,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 10,
  },
  primaryActionText: {
    color: LIGHT_THEME.pinkBright,
    fontWeight: "700",
    fontSize: 12.5,
  },
  secondaryAction: {
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    backgroundColor: LIGHT_THEME.panelHeader,
    paddingHorizontal: 11,
    paddingVertical: 8,
    borderRadius: 10,
  },
  secondaryActionText: {
    color: LIGHT_THEME.text,
    fontWeight: "600",
    fontSize: 12.5,
  },
  deleteBtn: {
    marginLeft: "auto",
    width: 36,
    height: 36,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: LIGHT_THEME.dangerBorder,
    backgroundColor: LIGHT_THEME.dangerSoft,
    alignItems: "center",
    justifyContent: "center",
  },
});
