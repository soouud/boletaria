import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Keyboard,
  KeyboardAvoidingView,
  Linking,
  Modal,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import * as DocumentPicker from "expo-document-picker";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { WebView } from "react-native-webview";
import { createPermit, PermitDocument } from "../api/calendar";
import { getAuthToken } from "../api/client";
import { LIGHT_THEME } from "../theme";
import type { PermitPlan } from "../types";
import { cleanDni, dayFromSpanish, dayToSpanish, dniLooksWrong, fillScript, PermitHolder, portalFor, readFillResult } from "./fill";
import { EMPTY_HOLDER, forgetHolder, loadHolder, saveHolder } from "./holder";
import { askForPermitNotices, refreshPermitNotices } from "./notices";

const NativeWebView = WebView as unknown as React.ComponentType<any>;
const p = LIGHT_THEME;

type Step = "prepare" | "web" | "save";

interface PermitAssistantProps {
  plan: PermitPlan | null;
  apiBaseUrl: string;
  signedIn: boolean;
  onClose: () => void;
  onSaved: () => Promise<void> | void;
}

const hostOf = (url: string) => /^https?:\/\/([^/:?#]+)/i.exec(url || "")?.[1]?.toLowerCase() || "";

const FIELDS: Array<{ key: keyof PermitHolder; label: string; keyboard?: "email-address" | "phone-pad" | "number-pad"; caps?: "words" | "characters" }> = [
  { key: "nombre", label: "Nombre", caps: "words" },
  { key: "apellidos", label: "Apellidos", caps: "words" },
  { key: "dni", label: "DNI, NIE o pasaporte", caps: "characters" },
  { key: "correo", label: "Correo (ahí llega el permiso)", keyboard: "email-address" },
  { key: "movil", label: "Móvil", keyboard: "phone-pad" },
  { key: "cp", label: "Código postal de donde estás empadronado", keyboard: "number-pad" },
];

/**
 * Ayuda a sacar un permiso sin comprarlo por nadie: 1) dice cuál es y prepara los datos, 2) abre la web oficial y, si se
 * le pide, escribe en ella nombre y DNI, 3) guarda el permiso en la cartera. Quien revisa, acepta y paga es la persona.
 */
export function PermitAssistant({ plan, apiBaseUrl, signedIn, onClose, onSaved }: PermitAssistantProps) {
  const insets = useSafeAreaInsets();
  const webRef = useRef<any>(null);
  const flowIdRef = useRef<string>("");
  const [step, setStep] = useState<Step>("prepare");
  const [holder, setHolder] = useState<PermitHolder | null>(null);
  const [draft, setDraft] = useState<PermitHolder>(EMPTY_HOLDER);
  const [editing, setEditing] = useState(false);
  const [pageUrl, setPageUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [code, setCode] = useState("");
  const [validTo, setValidTo] = useState("");
  const [validFrom, setValidFrom] = useState("");
  const [doc, setDoc] = useState<PermitDocument | null>(null);
  const [saving, setSaving] = useState(false);

  const reportFunnel = (funnelStep: "opened" | "portal_opened" | "saved", hasDoc = false) => {
    if (!plan || !apiBaseUrl) return;
    const token = getAuthToken();
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
    fetch(`${apiBaseUrl.replace(/\/+$/, "")}/api/metrics/permit-funnel`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        step: funnelStep,
        surface: "mobile",
        coto: plan.coto,
        portal_host: hostOf(plan.url),
        flow_id: flowIdRef.current,
        has_document: hasDoc,
      }),
    }).catch(() => {});
  };

  useEffect(() => {
    if (!plan) return;
    flowIdRef.current = `m${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`;
    setStep("prepare");
    setEditing(false);
    setPageUrl(plan.url);
    setMessage("");
    setCode("");
    setDoc(null);
    setValidFrom(dayToSpanish(plan.date));
    setValidTo(dayToSpanish(plan.valid_to));
    reportFunnel("opened");
    loadHolder().then((saved) => {
      setHolder(saved);
      setDraft(saved || EMPTY_HOLDER);
    });
  }, [plan]);

  const firstPortal = useMemo(() => portalFor(plan?.url || ""), [plan]);
  const portal = portalFor(pageUrl);
  const away = Boolean(pageUrl) && hostOf(pageUrl) !== hostOf(plan?.url || "");

  if (!plan) return null;

  const storeHolder = async () => {
    if (!draft.nombre.trim() || !draft.apellidos.trim() || !cleanDni(draft.dni)) {
      Alert.alert("Faltan datos", "Escribe al menos el nombre, los apellidos y el DNI.");
      return;
    }
    const store = async () => {
      try {
        await saveHolder(draft);
        setHolder(draft);
        setEditing(false);
        Keyboard.dismiss();
      } catch {
        Alert.alert("No se han podido guardar", "Este teléfono no deja guardarlos de forma segura. Puedes escribirlos tú en la web oficial.");
      }
    };
    if (dniLooksWrong(draft.dni)) {
      Alert.alert("Revisa el DNI", "La letra no cuadra con el número.", [
        { text: "Corregir", style: "cancel" },
        { text: "Está bien así", onPress: store },
      ]);
      return;
    }
    await store();
  };

  const dropHolder = () =>
    Alert.alert("Borrar tus datos", "Se borrarán de este teléfono. Los permisos guardados no cambian.", [
      { text: "Cancelar", style: "cancel" },
      {
        text: "Borrar",
        style: "destructive",
        onPress: async () => {
          await forgetHolder().catch(() => {});
          setHolder(null);
          setDraft(EMPTY_HOLDER);
        },
      },
    ]);

  const openOutside = () => {
    const target = /^https:\/\//i.test(pageUrl) ? pageUrl : plan.url;
    if (/^https:\/\//i.test(target)) {
      reportFunnel("portal_opened");
      Linking.openURL(target).catch(() => {});
    }
  };

  const openWeb = () => {
    if (Platform.OS === "web") {
      openOutside();
      return;
    }
    reportFunnel("portal_opened");
    setMessage(firstPortal?.before || "");
    setStep("web");
  };

  const fillPage = () => {
    if (!portal || !holder) return;
    webRef.current?.injectJavaScript(fillScript(portal, holder, plan.date));
  };

  const onPageMessage = (raw: string) => {
    const result = portal && readFillResult(raw);
    if (!result) return;
    if (!result.filled && !result.kept) {
      setMessage(portal.before || "Aquí no hay casillas que rellenar. Sigue hasta la página donde piden tus datos.");
      return;
    }
    const kept = result.kept ? " No he tocado lo que ya estaba escrito." : "";
    setMessage(`He rellenado ${result.filled === 1 ? "1 casilla" : `${result.filled} casillas`}: revísalas.${kept} ${portal.left}`);
  };

  /** La app del banco se abre con su propio tipo de enlace: eso lo lleva el teléfono, no esta ventana. Un `tel:` solo marca, no llama */
  const allowNavigation = (req: { url: string; isTopFrame?: boolean }) => {
    if (/^(https|about|blob):/i.test(req.url)) return true;
    if (req.isTopFrame === false && /^data:/i.test(req.url)) return true;
    if (req.isTopFrame !== false && !/^(http|javascript|file|data|sms|mailto|content):/i.test(req.url)) {
      Linking.openURL(req.url).catch(() => {});
    }
    return false;
  };

  const pickDocument = async () => {
    const res = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true }).catch(() => null);
    const file = res && !res.canceled ? res.assets[0] : null;
    if (file) setDoc({ uri: file.uri, name: file.name || "permiso.pdf", type: file.mimeType || "application/pdf" });
  };

  const save = async () => {
    if (!code.trim() && !doc) {
      Alert.alert("Falta el permiso", "Adjunta el PDF o una foto, o escribe el número que trae.");
      return;
    }
    const from = dayFromSpanish(validFrom);
    const to = dayFromSpanish(validTo);
    if (!from || !to || to < from) {
      Alert.alert("Revisa las fechas", "Van así: día/mes/año. Por ejemplo, 09/10/2027.");
      return;
    }
    setSaving(true);
    try {
      await createPermit(
        apiBaseUrl,
        {
          coto_name: plan.coto,
          municipality: plan.coto,
          code: code.trim(),
          valid_from: from,
          valid_to: to,
          daily_quota_kg: plan.quota_kg,
        },
        doc
      );
      reportFunnel("saved", Boolean(doc));
      await onSaved();
      const told = await askForPermitNotices();
      if (told) await refreshPermitNotices();
      Alert.alert(
        "Permiso guardado",
        `Lo tienes en «Calendario», apartado «Permisos». Llévalo junto al DNI.${told ? " Te avisaré antes de que empiece y cuando vaya a caducar." : ""}`
      );
      onClose();
    } catch (err: any) {
      Alert.alert("No se ha guardado", err?.message || "Prueba otra vez.");
    } finally {
      setSaving(false);
    }
  };

  const button = (label: string, onPress: () => void, kind: "main" | "soft" = "main", disabled = false) => (
    <TouchableOpacity
      style={[styles.btn, kind === "soft" && styles.btnSoft, disabled && { opacity: 0.55 }]}
      onPress={onPress}
      disabled={disabled}
      activeOpacity={0.82}
      accessibilityRole="button"
    >
      <Text style={[styles.btnText, kind === "soft" && styles.btnSoftText]}>{label}</Text>
    </TouchableOpacity>
  );

  const titles: Record<Step, string> = { prepare: "1 de 3 · Prepara", web: "2 de 3 · En su web", save: "3 de 3 · Guárdalo" };

  return (
    <Modal visible animationType="slide" onRequestClose={step === "prepare" ? onClose : () => setStep("prepare")}>
      <KeyboardAvoidingView
        style={[styles.root, { paddingTop: insets.top, paddingBottom: insets.bottom }]}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
        <View style={styles.head}>
          <View style={{ flex: 1 }}>
            <Text style={styles.stepText}>{titles[step]}</Text>
            <Text style={styles.title} numberOfLines={2}>
              Permiso de {plan.coto}
            </Text>
          </View>
          <TouchableOpacity onPress={onClose} style={styles.close} accessibilityRole="button" accessibilityLabel="Cerrar">
            <Ionicons name="close" size={26} color={p.textSoft} />
          </TouchableOpacity>
        </View>

        {step === "prepare" ? (
          <ScrollView contentContainerStyle={styles.body} keyboardShouldPersistTaps="handled">
            <View style={styles.card}>
              <Text style={styles.cardTitle}>Para el {plan.day_text}</Text>
              <Text style={styles.text}>{plan.note}</Text>
              <Text style={styles.small}>El precio y las normas pueden cambiar: manda lo que diga la web oficial.</Text>
            </View>

            {firstPortal ? (
              <View style={styles.card}>
                <Text style={styles.cardTitle}>Tus datos</Text>
                {holder && !editing ? (
                  <>
                    <Text style={styles.text}>
                      {holder.nombre} {holder.apellidos} · DNI acabado en {cleanDni(holder.dni).slice(-4)}
                    </Text>
                    <View style={styles.row}>
                      {button("Cambiar", () => setEditing(true), "soft")}
                      {button("Borrar", dropHolder, "soft")}
                    </View>
                  </>
                ) : !editing ? (
                  <>
                    <Text style={styles.text}>Si los guardas en el teléfono, puedo escribirlos por ti en la web oficial.</Text>
                    {button("Poner mis datos", () => setEditing(true), "soft")}
                  </>
                ) : (
                  <>
                    {FIELDS.map((f) => (
                      <View key={f.key}>
                        <Text style={styles.label}>{f.label}</Text>
                        <TextInput
                          value={draft[f.key]}
                          onChangeText={(v) => setDraft((d) => ({ ...d, [f.key]: v }))}
                          style={styles.input}
                          keyboardType={f.keyboard || "default"}
                          autoCapitalize={f.caps || "none"}
                          autoCorrect={false}
                          accessibilityLabel={f.label}
                        />
                      </View>
                    ))}
                    {button("Guardar en este teléfono", storeHolder, "soft")}
                  </>
                )}
                <Text style={styles.small}>
                  Van cifrados y solo están en este teléfono: Boletaria no los recibe. Se borran al cerrar sesión.
                </Text>
              </View>
            ) : (
              <View style={styles.card}>
                <Text style={styles.text}>En esta web tendrás que escribir tú los datos. Ten a mano el DNI y la tarjeta.</Text>
                {holder ? button("Borrar mis datos guardados", dropHolder, "soft") : null}
              </View>
            )}

            {button("Abrir la web oficial", openWeb)}
            {button("Ya lo tengo: guardarlo", () => setStep("save"), "soft")}
          </ScrollView>
        ) : null}

        {step === "web" ? (
          <View style={{ flex: 1 }}>
            <View style={styles.address}>
              <Ionicons name="lock-closed" size={14} color={p.moss} />
              <Text style={styles.addressText} numberOfLines={1}>
                {hostOf(pageUrl)}
              </Text>
              {loading ? <ActivityIndicator size="small" color={p.moss} /> : null}
              <TouchableOpacity onPress={openOutside} accessibilityRole="link">
                <Text style={styles.link}>Abrir en el navegador</Text>
              </TouchableOpacity>
            </View>
            <NativeWebView
              ref={webRef}
              source={{ uri: plan.url }}
              originWhitelist={["*"]}
              onShouldStartLoadWithRequest={allowNavigation}
              setSupportMultipleWindows={false}
              allowsBackForwardNavigationGestures
              onLoadStart={() => setLoading(true)}
              onLoadEnd={() => setLoading(false)}
              onNavigationStateChange={(nav: { url?: string }) => nav.url && setPageUrl(nav.url)}
              onFileDownload={({ nativeEvent }: any) => {
                const u = String(nativeEvent?.downloadUrl || "");
                if (/^https:\/\//i.test(u)) Linking.openURL(u).catch(() => {});
              }}
              onMessage={(e: any) => onPageMessage(String(e.nativeEvent?.data || ""))}
              style={{ flex: 1 }}
            />
            <View style={styles.foot}>
              <Text style={styles.footText}>
                {away
                  ? "Has salido de la web del coto. Si es la página de pago, Boletaria no escribe ni mira nada en ella."
                  : message || (portal && holder ? "Cuando veas las casillas, toca «Rellenar mis datos»." : "Rellénalo y págalo aquí, en su web oficial.")}
              </Text>
              <View style={styles.row}>
                {portal && holder && !away ? button("Rellenar mis datos", fillPage) : null}
                {button("Ya lo tengo", () => setStep("save"), portal && holder && !away ? "soft" : "main")}
              </View>
            </View>
          </View>
        ) : null}

        {step === "save" ? (
          <ScrollView contentContainerStyle={styles.body} keyboardShouldPersistTaps="handled">
            {signedIn ? (
              <View style={styles.card}>
                <Text style={styles.text}>Suele llegar por correo o por SMS. Guárdalo aquí y lo tendrás a mano en el monte.</Text>
                {button(doc ? `Adjunto: ${doc.name}` : "Adjuntar el PDF o una foto", pickDocument, "soft")}
                <Text style={styles.label}>Número del permiso {doc ? "(si lo ves)" : ""}</Text>
                <TextInput value={code} onChangeText={setCode} style={styles.input} autoCapitalize="characters" autoCorrect={false} />
                <View style={styles.row}>
                  <View style={{ flex: 1 }}>
                    <Text style={styles.label}>Vale desde</Text>
                    <TextInput value={validFrom} onChangeText={setValidFrom} style={styles.input} keyboardType="numbers-and-punctuation" />
                  </View>
                  <View style={{ flex: 1 }}>
                    <Text style={styles.label}>Hasta</Text>
                    <TextInput value={validTo} onChangeText={setValidTo} style={styles.input} keyboardType="numbers-and-punctuation" />
                  </View>
                </View>
                <Text style={styles.small}>Comprueba las fechas con las del permiso: son las que usará la app para decirte si vale.</Text>
                {button(saving ? "Guardando…" : "Guardar el permiso", save, "main", saving)}
              </View>
            ) : (
              <View style={styles.card}>
                <Text style={styles.text}>Para guardarlo en Boletaria, entra antes en tu cuenta. El permiso vale igual: llévalo en el móvil o impreso.</Text>
              </View>
            )}
            {button("Volver a la web oficial", openWeb, "soft")}
          </ScrollView>
        ) : null}
      </KeyboardAvoidingView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: p.bg },
  head: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingHorizontal: 18,
    paddingVertical: 12,
    backgroundColor: p.panelHeader,
    borderBottomWidth: 1,
    borderBottomColor: p.border,
  },
  stepText: { color: p.muted, fontSize: 14, fontWeight: "600" },
  title: { color: p.text, fontSize: 20, fontWeight: "700", lineHeight: 26 },
  close: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  body: { padding: 18, gap: 14, paddingBottom: 32 },
  card: { backgroundColor: p.panel, borderWidth: 1, borderColor: p.border, borderRadius: p.radius.md, padding: 16, gap: 10 },
  cardTitle: { color: p.text, fontSize: 17, fontWeight: "700" },
  text: { color: p.textSoft, fontSize: 16, lineHeight: 23 },
  small: { color: p.muted, fontSize: 14, lineHeight: 20 },
  label: { color: p.text, fontSize: 15, fontWeight: "600", marginBottom: 4 },
  input: {
    borderWidth: 1,
    borderColor: p.borderStrong,
    borderRadius: p.radius.sm,
    backgroundColor: p.panel,
    color: p.text,
    fontSize: 17,
    minHeight: 48,
    paddingHorizontal: 12,
  },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  btn: {
    flexGrow: 1,
    minHeight: 50,
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderRadius: p.radius.sm,
    backgroundColor: p.moss,
    alignItems: "center",
    justifyContent: "center",
  },
  btnText: { color: p.onAccent, fontSize: 17, fontWeight: "700", textAlign: "center" },
  btnSoft: { backgroundColor: p.panel, borderWidth: 1, borderColor: p.accentBorder },
  btnSoftText: { color: p.mossDark },
  address: { flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 14, paddingVertical: 10, backgroundColor: p.panelSoft },
  addressText: { flex: 1, color: p.text, fontSize: 14, fontWeight: "600" },
  link: { color: p.mossDark, fontSize: 14, fontWeight: "600", textDecorationLine: "underline" },
  foot: { gap: 10, padding: 14, backgroundColor: p.panelHeader, borderTopWidth: 1, borderTopColor: p.border },
  footText: { color: p.text, fontSize: 15, lineHeight: 21 },
});
