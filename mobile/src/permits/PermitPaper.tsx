import React, { useEffect, useState } from "react";
import { ActivityIndicator, Alert, Image, Modal, ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import * as DocumentPicker from "expo-document-picker";
import type { File } from "expo-file-system";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { attachPermitDocument } from "../api/calendar";
import { getAuthToken } from "../api/client";
import { LIGHT_THEME as c } from "../theme";
import type { PermitRecord } from "../types";
import { dayToSpanish } from "./fill";
import { fetchPaper, localPaper } from "./papers";
import { permitStatus } from "./reminders";

interface PermitPaperProps {
  permit: PermitRecord | null;
  apiBaseUrl: string;
  onClose: () => void;
  onChanged: () => Promise<void> | void;
}

function validity(p: PermitRecord): string {
  if (!p.valid_to) return "Míralo en el permiso";
  if (p.valid_from === p.valid_to) return `solo el ${dayToSpanish(p.valid_to)}`;
  return `${p.valid_from ? `del ${dayToSpanish(p.valid_from)} al ` : "hasta el "}${dayToSpanish(p.valid_to)}`;
}

/** El permiso para enseñarlo en el monte: el PDF o la foto de verdad. Sin documento, lo dice: los datos solos no son un permiso */
export function PermitPaper({ permit, apiBaseUrl, onClose, onChanged }: PermitPaperProps) {
  const insets = useSafeAreaInsets();
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let alive = true;
    const saved = permit ? localPaper(permit) : null;
    setFile(saved);
    setFailed(false);
    setBusy(false);
    if (permit?.has_document && !permit.is_demo && !saved) {
      setBusy(true);
      fetchPaper(permit, apiBaseUrl, getAuthToken())
        .then((f) => alive && (f ? setFile(f) : setFailed(true)))
        .catch(() => alive && setFailed(true))
        .finally(() => alive && setBusy(false));
    }
    return () => {
      alive = false;
    };
  }, [permit, apiBaseUrl]);

  if (!permit) return null;
  const st = permitStatus(permit, new Date());
  const isPhoto = String(permit.document_mime || "").startsWith("image/");

  const open = () =>
    file?.preview({ title: `Permiso de ${permit.coto_name}`, mimeType: permit.document_mime || "application/pdf" })
      .catch(() => Alert.alert("No se puede abrir", "Este teléfono no tiene con qué abrir el PDF. Instala un lector de PDF y prueba otra vez."));

  const attach = async () => {
    const res = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true }).catch(() => null);
    const picked = res && !res.canceled ? res.assets[0] : null;
    if (!picked) return;
    setBusy(true);
    try {
      await attachPermitDocument(apiBaseUrl, permit.id, { uri: picked.uri, name: picked.name || "permiso.pdf", type: picked.mimeType || "application/pdf" });
      await onChanged();
      onClose();
    } catch (err: any) {
      Alert.alert("No se ha guardado", err?.message || "Prueba otra vez cuando tengas cobertura.");
    } finally {
      setBusy(false);
    }
  };

  const row = (label: string, value: string) => (
    <View style={styles.row} key={label}>
      <Text style={styles.key}>{label}</Text>
      <Text style={styles.value}>{value}</Text>
    </View>
  );

  const button = (label: string, onPress: () => void) => (
    <TouchableOpacity style={styles.btn} onPress={onPress} disabled={busy} accessibilityRole="button" activeOpacity={0.82}>
      <Text style={styles.btnText}>{label}</Text>
    </TouchableOpacity>
  );

  return (
    <Modal visible animationType="slide" presentationStyle="fullScreen" onRequestClose={onClose}>
      <View style={[styles.root, { paddingTop: insets.top, paddingBottom: insets.bottom }]}>
        <View style={styles.head}>
          <Text style={[styles.status, st.tone === "expired" && { color: c.danger }, st.tone !== "valid" && st.tone !== "expired" && { color: c.amber }]}>
            {st.label}
          </Text>
          <TouchableOpacity onPress={onClose} style={styles.close} accessibilityRole="button" accessibilityLabel="Cerrar">
            <Ionicons name="close" size={28} color={c.text} />
          </TouchableOpacity>
        </View>
        <ScrollView contentContainerStyle={styles.body}>
          <Text style={styles.title}>{permit.coto_name}</Text>

          {permit.is_demo ? (
            <Text style={styles.warn}>Es un permiso de muestra: no vale en el monte.</Text>
          ) : file ? (
            <>
              {isPhoto ? (
                <TouchableOpacity onPress={open} accessibilityRole="imagebutton" accessibilityLabel="Ver el permiso en grande">
                  <Image source={{ uri: file.uri }} style={styles.photo} resizeMode="contain" />
                </TouchableOpacity>
              ) : null}
              {button(isPhoto ? "Ver en grande" : "Abrir el permiso (PDF)", open)}
              <Text style={styles.small}>Está guardado en este teléfono: se abre sin cobertura.</Text>
            </>
          ) : busy ? (
            <ActivityIndicator size="large" color={c.moss} style={{ padding: 24 }} />
          ) : (
            <>
              <Text style={styles.warn}>
                {failed
                  ? "No tengo copia en el teléfono y ahora no puedo bajarla. Ábrelo una vez con cobertura y se quedará guardado."
                  : "Aquí solo están los datos que apuntaste, no el permiso. Adjunta el PDF o una foto, o lleva el original."}
              </Text>
              {failed ? null : button("Adjuntar el PDF o una foto", attach)}
            </>
          )}

          <View style={styles.table}>
            {/^DOC-\d{4}-/.test(permit.code) ? null : row("Número", permit.code)}
            {row("Vale", validity(permit))}
            {permit.holder_name ? row("Titular", permit.holder_name) : null}
            {permit.municipality ? row("Municipio", permit.municipality) : null}
            {row("Máximo", permit.daily_quota_kg ? `${permit.daily_quota_kg} kg al día` : "Míralo en el permiso")}
          </View>
          <Text style={styles.small}>Lleva también el DNI. Si te lo pide un agente, manda el documento oficial.</Text>
        </ScrollView>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#FFFFFF" },
  head: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", paddingHorizontal: 18, paddingVertical: 8 },
  status: { color: c.moss, fontSize: 18, fontWeight: "700", flex: 1 },
  close: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  body: { padding: 18, gap: 16, paddingBottom: 36 },
  title: { color: c.text, fontSize: 24, fontWeight: "700", lineHeight: 30 },
  photo: { width: "100%", height: 420, backgroundColor: c.panelSoft, borderRadius: c.radius.sm },
  warn: { color: c.text, fontSize: 17, lineHeight: 24, padding: 14, backgroundColor: c.amberSoft, borderWidth: 1, borderColor: c.amberBorder, borderRadius: c.radius.sm },
  small: { color: c.muted, fontSize: 15, lineHeight: 21 },
  btn: { minHeight: 52, padding: 14, borderRadius: c.radius.sm, backgroundColor: c.moss, alignItems: "center", justifyContent: "center" },
  btnText: { color: c.onAccent, fontSize: 18, fontWeight: "700", textAlign: "center" },
  table: { borderTopWidth: 1, borderTopColor: c.border },
  row: { paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: c.border },
  key: { color: c.muted, fontSize: 15 },
  value: { color: c.text, fontSize: 18, fontWeight: "600" },
});
