import React, { useEffect, useMemo, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Image,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { BoletariaApi } from "../api/client";
import { LIGHT_THEME } from "../theme";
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
  const [avatarFailed, setAvatarFailed] = useState(false);

  useEffect(() => {
    setDraftUrl(serverUrl);
  }, [serverUrl]);

  const avatarUri = useMemo(() => {
    if (!user?.avatar_url) return null;
    const raw = String(user.avatar_url).trim();
    if (!raw) return null;
    if (/^https?:\/\//i.test(raw)) return raw;
    const base = String(serverUrl || "").replace(/\/+$/, "");
    if (!base) return null;
    return `${base}${raw.startsWith("/") ? "" : "/"}${raw}`;
  }, [serverUrl, user?.avatar_url]);

  useEffect(() => {
    setAvatarFailed(false);
  }, [avatarUri]);

  const handleSaveAndTest = async () => {
    setTesting(true);
    try {
      await onSaveServerUrl(draftUrl);
      const testApi = new BoletariaApi(draftUrl);
      const res = await testApi.checkHealth();
      await onTestAndSync();
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      Alert.alert("Conectado", `Servidor Boletaria activo (${res.pilot || "OK"}).`);
    } catch (err: any) {
      Alert.alert(
        "No se pudo conectar",
        `Verifica que el servidor Flask esté lanzado con --host 0.0.0.0 en tu Mac y que ambos dispositivos estén en la misma red Wi-Fi.\n\nDetalle: ${
          err?.message || "Timeout"
        }`
      );
    } finally {
      setTesting(false);
    }
  };

  const handleDemo = async () => {
    setLoggingIn(true);
    try {
      await onDemoLogin();
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
    } catch (err: any) {
      Alert.alert("Error", err?.message || "No se pudo iniciar sesión Beta.");
    } finally {
      setLoggingIn(false);
    }
  };

  return (
    <ScrollView
      style={styles.root}
      contentContainerStyle={styles.content}
      showsVerticalScrollIndicator={false}
    >
      <View style={styles.headerBlock}>
        <Text style={styles.eyebrow}>SERVIDOR Y SESIÓN</Text>
        <Text style={styles.title}>Conexión y cuenta</Text>
        <Text style={styles.subtitle}>
          Enlaza la app con tu instancia local de Boletaria en la misma red Wi-Fi para
          sincronizar terreno 3D, calendario, permisos y setales privados.
        </Text>
      </View>

      {/* Server URL Card */}
      <View style={styles.card}>
        <View style={styles.cardHeaderRow}>
          <Text style={styles.cardTitle}>Servidor Boletaria</Text>
          {!connected ? (
            <View style={styles.offlineBadge}>
              <Ionicons name="cloud-offline-outline" size={13} color={LIGHT_THEME.danger} />
              <Text style={styles.offlineBadgeText}>Sin conexión al servidor</Text>
            </View>
          ) : null}
        </View>

        <Text style={styles.label}>URL del servidor API local</Text>
        <TextInput
          value={draftUrl}
          onChangeText={setDraftUrl}
          placeholder="http://192.168.1.35:8050"
          placeholderTextColor={LIGHT_THEME.muted}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="url"
          style={styles.input}
        />

        <TouchableOpacity
          style={[styles.primaryBtn, testing && { opacity: 0.65 }]}
          onPress={handleSaveAndTest}
          disabled={testing}
          activeOpacity={0.85}
        >
          {testing ? (
            <ActivityIndicator size="small" color={LIGHT_THEME.onAccent} />
          ) : (
            <>
              <Ionicons name="pulse-outline" size={16} color={LIGHT_THEME.onAccent} />
              <Text style={styles.primaryBtnText}>Guardar y comprobar conexión</Text>
            </>
          )}
        </TouchableOpacity>
      </View>

      {/* Beta Demo Account Card */}
      <View style={styles.card}>
        <View style={styles.cardHeaderRow}>
          <Text style={styles.cardTitle}>Cuenta Beta</Text>
          {user?.signed_in ? (
            <View style={styles.planBadge}>
              <Text style={styles.planBadgeText}>{user.plan || "Beta · Recolector+"}</Text>
            </View>
          ) : null}
        </View>

        {user?.signed_in ? (
          <View style={styles.userBox}>
            <View style={styles.avatarCircle}>
              {avatarUri && !avatarFailed ? (
                <Image
                  source={{ uri: avatarUri }}
                  style={styles.avatarImage}
                  resizeMode="cover"
                  onError={() => setAvatarFailed(true)}
                />
              ) : (
                <Ionicons name="person-outline" size={20} color={LIGHT_THEME.moss} />
              )}
            </View>
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={styles.userText}>{user.name}</Text>
              <Text style={styles.userMeta}>{user.email}</Text>
            </View>
          </View>
        ) : (
          <>
            <Text style={styles.bodyText}>
              Inicia sesión con la cuenta Beta demo para sincronizar tus zonas favoritas, tu
              cartera de permisos y tu Boletáculo Privado.
            </Text>
            <TouchableOpacity
              style={[styles.secondaryBtn, loggingIn && { opacity: 0.65 }]}
              onPress={handleDemo}
              disabled={loggingIn}
              activeOpacity={0.85}
            >
              {loggingIn ? (
                <ActivityIndicator size="small" color={LIGHT_THEME.moss} />
              ) : (
                <>
                  <Ionicons name="log-in-outline" size={16} color={LIGHT_THEME.moss} />
                  <Text style={styles.secondaryBtnText}>Activar cuenta Beta demo</Text>
                </>
              )}
            </TouchableOpacity>
          </>
        )}
      </View>

      {/* Connection Helper Card */}
      <View style={styles.card}>
        <View style={styles.helperHeader}>
          <Ionicons name="terminal-outline" size={16} color={LIGHT_THEME.moss} />
          <Text style={styles.cardTitle}>Guía rápida de conexión local</Text>
        </View>

        <View style={styles.stepRow}>
          <Text style={styles.stepNum}>1</Text>
          <Text style={styles.stepText}>
            Conecta el móvil y tu ordenador a la misma red Wi-Fi local.
          </Text>
        </View>
        <View style={styles.stepRow}>
          <Text style={styles.stepNum}>2</Text>
          <Text style={styles.stepText}>
            Arranca el servidor Boletaria aceptando conexiones de red:
          </Text>
        </View>
        <View style={styles.codeBlock}>
          <Text style={styles.codeText} selectable>
            PYTHONPATH=src python3 scripts/run_server.py --host 0.0.0.0 --port 8050
          </Text>
        </View>
        <View style={styles.stepRow}>
          <Text style={styles.stepNum}>3</Text>
          <Text style={styles.stepText}>
            Introduce la IP local de tu Mac (por ejemplo{" "}
            <Text style={styles.inlineMono}>http://192.168.1.35:8050</Text>) y pulsa{" "}
            <Text style={{ color: LIGHT_THEME.text, fontWeight: "600" }}>
              Guardar y comprobar conexión
            </Text>
            .
          </Text>
        </View>
      </View>

      {/* Offline Cache Summary */}
      <View style={styles.card}>
        <View style={styles.helperHeader}>
          <Ionicons name="cloud-done-outline" size={16} color={LIGHT_THEME.textSoft} />
          <Text style={styles.cardTitle}>Caché local en campo</Text>
        </View>
        <Text style={styles.bodyText}>
          Tus zonas favoritas, permisos y setales se conservan en almacenamiento local del
          dispositivo para seguir consultándolos cuando pierdes cobertura en el monte.
        </Text>
      </View>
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
  content: { padding: 16, gap: 14, paddingBottom: 32 },
  headerBlock: { gap: 4, marginBottom: 2 },
  eyebrow: {
    color: LIGHT_THEME.moss,
    fontSize: 10.5,
    fontWeight: "700",
    letterSpacing: 1.2,
  },
  title: {
    color: LIGHT_THEME.text,
    fontSize: 25,
    fontWeight: "700",
    fontFamily: Platform.OS === "ios" ? "Georgia" : "serif",
  },
  subtitle: {
    color: LIGHT_THEME.muted,
    fontSize: 13,
    lineHeight: 19,
  },
  card: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 16,
    padding: 15,
    gap: 11,
    ...cardShadow,
  },
  cardHeaderRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
    flexWrap: "wrap",
  },
  cardTitle: {
    color: LIGHT_THEME.text,
    fontSize: 15.5,
    fontWeight: "700",
  },
  offlineBadge: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    paddingHorizontal: 9,
    paddingVertical: 4,
    borderRadius: 999,
    borderWidth: 1,
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderColor: LIGHT_THEME.dangerBorder,
  },
  offlineBadgeText: {
    color: LIGHT_THEME.danger,
    fontSize: 11.5,
    fontWeight: "700",
  },
  label: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12,
    fontWeight: "600",
  },
  input: {
    backgroundColor: LIGHT_THEME.panelHeader,
    color: LIGHT_THEME.text,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 13.5,
    fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace",
  },
  primaryBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: LIGHT_THEME.moss,
    borderWidth: 1,
    borderColor: LIGHT_THEME.mossDark,
    borderRadius: 11,
    paddingVertical: 12,
    marginTop: 2,
  },
  primaryBtnText: {
    color: LIGHT_THEME.onAccent,
    fontWeight: "700",
    fontSize: 13.5,
  },
  planBadge: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 999,
    paddingHorizontal: 9,
    paddingVertical: 3,
  },
  planBadgeText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 11,
    fontWeight: "700",
  },
  userBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 12,
    padding: 12,
  },
  avatarCircle: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  avatarImage: {
    width: 44,
    height: 44,
    borderRadius: 22,
  },
  userText: {
    color: LIGHT_THEME.text,
    fontSize: 15.5,
    fontWeight: "700",
  },
  userMeta: {
    color: LIGHT_THEME.muted,
    fontSize: 12.5,
  },
  bodyText: {
    color: LIGHT_THEME.muted,
    fontSize: 12.5,
    lineHeight: 18.5,
  },
  secondaryBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 7,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 11,
    paddingVertical: 11,
  },
  secondaryBtnText: {
    color: LIGHT_THEME.mossDark,
    fontWeight: "700",
    fontSize: 13.5,
  },
  helperHeader: {
    flexDirection: "row",
    alignItems: "center",
    gap: 7,
  },
  stepRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 9,
  },
  stepNum: {
    width: 20,
    height: 20,
    borderRadius: 10,
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    color: LIGHT_THEME.mossDark,
    fontSize: 11,
    fontWeight: "700",
    textAlign: "center",
    lineHeight: 18,
    overflow: "hidden",
  },
  stepText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12.5,
    lineHeight: 18,
    flex: 1,
  },
  codeBlock: {
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 10,
    paddingHorizontal: 11,
    paddingVertical: 9,
  },
  codeText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 11.5,
    fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace",
    lineHeight: 16,
  },
  inlineMono: {
    color: LIGHT_THEME.text,
    fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace",
    fontSize: 12,
  },
});
