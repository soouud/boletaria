import AsyncStorage from "@react-native-async-storage/async-storage";
import React, { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, RefreshControl, ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { getWeekend, WeekendResponse, WeekendZone } from "../api/calendar";
import { getTodayIso } from "../api/client";
import { parseStudioUrlCoords } from "../api/recolector";
import { LIGHT_THEME as c, SERIF_FONT } from "../theme";
import type { PermitPlan, SpeciesId } from "../types";

const KEY = "boletaria_weekend_v1";

interface WeekendScreenProps {
  apiBaseUrl: string;
  onOpenDayOnMap: (params: { date: string; zoneId: string; species: SpeciesId; lon?: number; lat?: number }) => void;
  onGetPermit?: (plan: PermitPlan) => void;
}

const TONE: Record<string, { bar: string; text: string; back: string }> = {
  bueno: { bar: c.moss, text: c.mossDark, back: c.accentSoft },
  regular: { bar: "#C08A2E", text: "#7D5410", back: c.amberSoft },
  flojo: { bar: "#A9A395", text: c.muted, back: c.panelSoft },
  fuera: { bar: "#A9A395", text: c.muted, back: c.panelSoft },
};

/** «¿Dónde voy este fin de semana?»: lo mismo que /finde en la web. Sin porcentajes, de mejor a peor */
export function WeekendScreen({ apiBaseUrl, onOpenDayOnMap, onGetPermit }: WeekendScreenProps) {
  const [data, setData] = useState<WeekendResponse | null>(null);
  const [old, setOld] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const fresh = await getWeekend(apiBaseUrl);
      setData(fresh);
      setOld(false);
      AsyncStorage.setItem(KEY, JSON.stringify(fresh)).catch(() => {});
    } catch {
      // Sin cobertura, lo último que se vio, si ese fin de semana no ha pasado ya
      const saved: WeekendResponse | null = await AsyncStorage.getItem(KEY).then((raw) => (raw ? JSON.parse(raw) : null)).catch(() => null);
      const valid = Boolean(saved?.days?.length && saved.days[saved.days.length - 1] >= getTodayIso());
      setData(valid ? saved : null);
      setOld(valid);
    } finally {
      setLoading(false);
    }
  }, [apiBaseUrl]);

  useEffect(() => {
    load();
  }, [load]);

  const openOnMap = (z: WeekendZone) => {
    const spot = parseStudioUrlCoords(z.studio_url);
    onOpenDayOnMap({
      date: spot?.date || data?.days[0] || getTodayIso(),
      zoneId: z.zone_id,
      species: (z.species || "edulis") as SpeciesId,
      lon: spot?.lon,
      lat: spot?.lat,
    });
  };

  const getPermit = (z: WeekendZone) => {
    const permit = z.permit;
    if (!permit) return;
    if (permit.plan && onGetPermit) onGetPermit(permit.plan);
    else if (/^https:\/\//i.test(permit.url)) Linking.openURL(permit.url).catch(() => {});
  };

  const lead = !data
    ? ""
    : !data.in_season
      ? `Ahora no es temporada en ninguna comarca.${data.next_season ? ` Lo próximo en salir suele ser ${data.next_season.species_name}, en ${data.next_season.month}.` : ""}`
      : !data.from_forecast
        ? "Ahora mismo no tenemos la previsión. Esto es lo habitual en estas fechas."
        : data.zones.every((z) => z.level === "flojo" || z.level === "fuera")
          ? "Ninguna comarca destaca este fin de semana. Van de mejor a peor."
          : "De mejor a peor, con la previsión de hoy.";

  return (
    <ScrollView
      contentContainerStyle={styles.body}
      refreshControl={<RefreshControl refreshing={loading && Boolean(data)} onRefresh={load} tintColor={c.moss} />}
    >
      <Text style={styles.title}>¿Dónde voy este fin de semana?</Text>
      {data ? <Text style={styles.when}>{data.title}</Text> : null}
      {old ? <Text style={styles.old}>Sin conexión: esto es lo último que vimos. El tiempo puede haber cambiado.</Text> : null}
      {lead ? <Text style={styles.text}>{lead}</Text> : null}

      {loading && !data ? (
        <View style={styles.wait}>
          <ActivityIndicator size="large" color={c.moss} />
          <Text style={styles.soft}>Mirando el tiempo de las comarcas…</Text>
        </View>
      ) : null}

      {!loading && !data ? (
        <View style={styles.wait}>
          <Text style={styles.text}>No hemos podido cargar las comarcas.</Text>
          <TouchableOpacity style={[styles.btn, styles.main]} onPress={load} accessibilityRole="button">
            <Text style={styles.mainText}>Probar otra vez</Text>
          </TouchableOpacity>
        </View>
      ) : null}

      {data?.in_season
        ? data.zones.map((z) => {
            const tone = TONE[z.level] || TONE.flojo;
            return (
              <View key={z.zone_id} style={[styles.card, { borderLeftColor: tone.bar }]}>
                <View style={styles.top}>
                  <Text style={styles.zone}>{z.zone_name}</Text>
                  <Text style={[styles.level, { color: tone.text, backgroundColor: tone.back }]}>{z.level_label}</Text>
                </View>
                {z.species ? (
                  <>
                    <Text style={styles.text}>
                      <Text style={styles.strong}>{z.species_name + (z.trial ? " (en pruebas)" : "")}</Text>
                      {z.compared ? `. ${z.compared}.` : ""}
                    </Text>
                    {data.from_forecast && z.from_forecast === false ? (
                      <Text style={styles.soft}>Ahora no tenemos su previsión: es lo habitual en estas fechas.</Text>
                    ) : null}
                    {z.others.length ? <Text style={styles.soft}>También: {z.others.join(", ")}.</Text> : null}
                    <Text style={styles.text}>{z.access}</Text>
                    {z.warnings.map((w) => (
                      <Text key={w} style={styles.warn}>
                        {w}
                      </Text>
                    ))}
                    <TouchableOpacity style={[styles.btn, styles.main]} onPress={() => openOnMap(z)} accessibilityRole="button">
                      <Text style={styles.mainText}>Ver en el mapa</Text>
                    </TouchableOpacity>
                    {z.permit ? (
                      <TouchableOpacity style={styles.btn} onPress={() => getPermit(z)} accessibilityRole="button">
                        <Text style={styles.btnText}>Permiso de {z.permit.where}</Text>
                      </TouchableOpacity>
                    ) : null}
                  </>
                ) : null}
              </View>
            );
          })
        : null}

      {data?.in_season ? (
        <Text style={styles.soft}>
          Miramos el terreno de toda la comarca y el tiempo de las últimas semanas. Es una orientación: no asegura que haya setas.
        </Text>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  body: { padding: 18, gap: 14, paddingBottom: 36 },
  title: { color: c.text, fontFamily: SERIF_FONT, fontSize: 28, lineHeight: 34 },
  when: { color: c.mossDark, fontSize: 18, fontWeight: "700" },
  old: { color: "#7D5410", backgroundColor: c.amberSoft, borderWidth: 1, borderColor: c.amberBorder, borderRadius: c.radius.sm, padding: 12, fontSize: 16, lineHeight: 22 },
  text: { color: c.text, fontSize: 17, lineHeight: 24 },
  strong: { fontWeight: "700" },
  soft: { color: c.textSoft, fontSize: 16, lineHeight: 22 },
  warn: { color: "#8C2F20", fontSize: 17, lineHeight: 24, fontWeight: "600" },
  wait: { alignItems: "center", gap: 14, paddingVertical: 32 },
  card: { backgroundColor: c.panel, borderWidth: 1, borderColor: c.borderStrong, borderLeftWidth: 5, padding: 16, gap: 8, borderRadius: c.radius.sm },
  top: { flexDirection: "row", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 8 },
  zone: { color: c.text, fontFamily: SERIF_FONT, fontSize: 21, flexShrink: 1 },
  level: { fontSize: 15, fontWeight: "700", paddingHorizontal: 10, paddingVertical: 4, borderRadius: c.radius.xs, overflow: "hidden" },
  btn: { minHeight: 48, borderRadius: c.radius.sm, borderWidth: 1, borderColor: c.moss, alignItems: "center", justifyContent: "center", paddingHorizontal: 16, paddingVertical: 11, marginTop: 4 },
  btnText: { color: c.mossDark, fontSize: 17, fontWeight: "700", textAlign: "center" },
  main: { backgroundColor: c.moss },
  mainText: { color: c.onAccent, fontSize: 17, fontWeight: "700", textAlign: "center" },
});
