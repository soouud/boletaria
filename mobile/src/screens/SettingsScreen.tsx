import React, { useState } from "react";
import {
  ActivityIndicator,
  Alert,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { BoletariaApi } from "../api/client";
import { THEME } from "../theme";
import { AccountUser } from "../types";

interface Props {
  serverUrl: string;
  connected: boolean;
  user: AccountUser | null;
  onSaveServerUrl: (url: string) => Promise<void>;
  onTestAndSync: () => Promise<void>;
  onDemoLogin: () => Promise<void>;
}

export function SettingsScreen({
  serverUrl,
  connected,
  user,
  onSaveServerUrl,
  onTestAndSync,
  onDemoLogin,
}: Props) {
  const [draftUrl, setDraftUrl] = useState(serverUrl);
  const [testing, setTesting] = useState(false);
  const [loggingIn, setLoggingIn] = useState(false);

  const handleSaveAndTest = async () => {
    setTesting(true);
    try {
      await onSaveServerUrl(draftUrl);
      const testApi = new BoletariaApi(draftUrl);
      const res = await testApi.checkHealth();
      await onTestAndSync();
      Alert.alert("Conectado", `Servidor Boletaria activo (${res.pilot || "OK"}).`);
    } catch (err: any) {
      Alert.alert(
        "No se pudo conectar",
        `Verifica que el servidor Flask esté lanzado con --host 0.0.0.0 en tu Mac y que ambos dispositivos estén en la misma Wi‑Fi.\n\nDetalle: ${err?.message || "Timeout"}`
      );
    } finally {
      setTesting(false);
    }
  };

  const handleDemo = async () => {
    setLoggingIn(true);
    try {
      await onDemoLogin();
    } catch (err: any) {
      Alert.alert("Error", err?.message || "No se pudo iniciar sesión Beta.");
    } finally {
      setLoggingIn(false);
    }
  };

  return (
    <ScrollView style={styles.root} contentContainerStyle={styles.content}>
      <Text style={styles.title}>Conexión y cuenta</Text>
      <Text style={styles.subtitle}>
        Apunta la app a tu servidor local de Boletaria en la misma red Wi‑Fi.
      </Text>

      <View style={styles.card}>
        <View style={styles.statusRow}>
          <View style={[styles.dot, { backgroundColor: connected ? THEME.accentBright : THEME.danger }]} />
          <Text style={[styles.statusText, { color: connected ? THEME.accentBright : THEME.danger }]}>
            {connected ? "Estado: Activo" : "Estado: Desconectado"}
          </Text>
        </View>

        <Text style={styles.label}>URL del servidor API local</Text>
        <TextInput
          value={draftUrl}
          onChangeText={setDraftUrl}
          placeholder="http://192.168.1.35:8050"
          placeholderTextColor={THEME.muted}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="url"
          style={styles.input}
        />
        <Text style={styles.hint}>
          En tu Mac ejecuta: PYTHONPATH=src python3 scripts/run_server.py --host 0.0.0.0 --port 8050
        </Text>

        <TouchableOpacity
          style={[styles.primaryBtn, testing && { opacity: 0.65 }]}
          onPress={handleSaveAndTest}
          disabled={testing}
        >
          {testing ? (
            <ActivityIndicator size="small" color="#fff" />
          ) : (
            <>
              <Ionicons name="pulse-outline" size={16} color="#fff" />
              <Text style={styles.primaryBtnText}>Guardar y comprobar conexión</Text>
            </>
          )}
        </TouchableOpacity>
      </View>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>Cuenta Beta</Text>
        {user?.signed_in ? (
          <View style={{ gap: 4 }}>
            <Text style={styles.userText}>{user.name}</Text>
            <Text style={styles.userMeta}>{user.email}</Text>
            <Text style={styles.userMeta}>Plan: {user.plan || "Beta · Recolector+"}</Text>
          </View>
        ) : (
          <>
            <Text style={styles.userMeta}>
              Inicia sesión para sincronizar tus zonas favoritas y tu Boletáculo Privado.
            </Text>
            <TouchableOpacity
              style={[styles.secondaryBtn, loggingIn && { opacity: 0.65 }]}
              onPress={handleDemo}
              disabled={loggingIn}
            >
              {loggingIn ? (
                <ActivityIndicator size="small" color={THEME.accentBright} />
              ) : (
                <Text style={styles.secondaryBtnText}>Activar cuenta Beta demo</Text>
              )}
            </TouchableOpacity>
          </>
        )}
      </View>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>Arquitectura Fase 2 (Offline)</Text>
        <Text style={styles.userMeta}>
          Tus zonas favoritas y setales se almacenan en caché local (AsyncStorage) listos para añadir descarga de teselas offline en la siguiente iteración.
        </Text>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: THEME.bg },
  content: { padding: 16, gap: 14, paddingBottom: 30 },
  title: { color: THEME.text, fontSize: 24, fontWeight: "700" },
  subtitle: { color: THEME.muted, fontSize: 13, lineHeight: 18 },
  card: {
    backgroundColor: THEME.panel,
    borderWidth: 1,
    borderColor: THEME.border,
    borderRadius: 14,
    padding: 15,
    gap: 10,
  },
  cardTitle: { color: THEME.text, fontSize: 15, fontWeight: "700" },
  statusRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  dot: { width: 9, height: 9, borderRadius: 5 },
  statusText: { fontSize: 13, fontWeight: "700" },
  label: { color: THEME.textSoft, fontSize: 12, fontWeight: "600" },
  input: {
    backgroundColor: THEME.panelSoft,
    color: THEME.text,
    borderWidth: 1,
    borderColor: THEME.borderStrong,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    fontFamily: "Courier",
  },
  hint: { color: THEME.muted, fontSize: 11.5, lineHeight: 16 },
  primaryBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: THEME.moss,
    borderRadius: 11,
    paddingVertical: 12,
    marginTop: 2,
  },
  primaryBtnText: { color: "#fff", fontWeight: "700", fontSize: 13.5 },
  secondaryBtn: {
    backgroundColor: THEME.accentSoft,
    borderWidth: 1,
    borderColor: THEME.accentBorder,
    borderRadius: 11,
    paddingVertical: 11,
    alignItems: "center",
  },
  secondaryBtnText: { color: THEME.accentBright, fontWeight: "700", fontSize: 13.5 },
  userText: { color: THEME.text, fontSize: 16, fontWeight: "700" },
  userMeta: { color: THEME.muted, fontSize: 12.5, lineHeight: 18 },
});
