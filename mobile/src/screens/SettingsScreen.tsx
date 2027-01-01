import React, { useEffect, useMemo, useState } from "react";
import {
  Linking,
  ActivityIndicator,
  Alert,
  Image,
  LayoutAnimation,
  Platform,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  TouchableOpacity,
  UIManager,
  View,
} from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { BoletariaApi } from "../api/client";
import { LIGHT_THEME, SERIF_FONT } from "../theme";
import { AccountUser, AvatarCatalogItem, BaseZoneId, getPlanTier } from "../types";
import { askForPermitNotices, PREFS_STORAGE_KEY, refreshPermitNotices } from "../permits/notices";
import { syncNotificationPreferences } from "../utils/notifications";
import {
  deleteOfflinePack,
  downloadOfflinePack,
  loadOfflinePackIndex,
  OFFLINE_PACK_SPECS,
  OFFLINE_SCOPE_NOTE,
  OfflinePackMeta,
} from "../utils/offlinePacks";

interface Props {
  serverUrl: string;
  connected: boolean;
  user: AccountUser | null;
  avatars?: AvatarCatalogItem[];
  onSaveServerUrl: (url: string) => Promise<void>;
  onTestAndSync: () => Promise<void>;
  onDemoLogin: () => Promise<void>;
  onUpdateProfile?: (patch: {
    avatar_id?: string;
    plan?: string;
    name?: string;
  }) => Promise<void>;
  onLogout?: () => Promise<void>;
  onDeleteAccount?: () => Promise<void>;
}


interface DevicePrefs {
  notifOptimal: boolean;
  notifForecast: boolean;
  notifPermits: boolean;
  notifRecolector: boolean;
  hapticsEnabled: boolean;
}

const DEFAULT_PREFS: DevicePrefs = {
  notifOptimal: true,
  notifForecast: true,
  notifPermits: true,
  notifRecolector: false,
  hapticsEnabled: true,
};

const FALLBACK_AVATARS: AvatarCatalogItem[] = [
  { id: "avatar_01_explorador", url: "/static/images/avatars/avatar_01_explorador.png", label: "Explorador" },
  { id: "avatar_02_micologo", url: "/static/images/avatars/avatar_02_micologo.png", label: "Micólogo" },
  { id: "avatar_03_montanero", url: "/static/images/avatars/avatar_03_montanero.png", label: "Montañero" },
  { id: "avatar_04_fotografo", url: "/static/images/avatars/avatar_04_fotografo.png", label: "Fotógrafo" },
  { id: "avatar_05_chef", url: "/static/images/avatars/avatar_05_chef.png", label: "Chef" },
  { id: "avatar_06_botanico", url: "/static/images/avatars/avatar_06_botanico.png", label: "Botánico" },
  { id: "avatar_07_guardabosques", url: "/static/images/avatars/avatar_07_guardabosques.png", label: "Guarda" },
  { id: "avatar_08_meteorologo", url: "/static/images/avatars/avatar_08_meteorologo.png", label: "Meteo" },
  { id: "avatar_09_cartografo", url: "/static/images/avatars/avatar_09_cartografo.png", label: "Cartógrafo" },
  { id: "avatar_10_artesano", url: "/static/images/avatars/avatar_10_artesano.png", label: "Cestero" },
];

interface PlanOption {
  id: string;
  name: string;
  price: string;
  cadence: string;
  badge?: string;
  highlights: string[];
}

const PLAN_OPTIONS: PlanOption[] = [
  {
    id: "Explorer",
    name: "Gratis",
    price: "Gratis",
    cadence: "0 €/año",
    highlights: [
      "Permisos, zonas prohibidas y cierres completos",
      "Estado y tendencia de cada comarca, y mapa detallado de una",
      "Setales sin límite (prueba de 7 días de Pro en lanzamiento)",
    ],
  },
  {
    id: "Pro Recolector",
    name: "Pro Recolector",
    price: "44,90 €",
    cadence: "/año (o pase de 90 días por 24,90 €)",
    badge: "Recomendado",
    highlights: [
      "Proyección +10 días en tiempo real y Top 5 sectores",
      "50 consultas/mes con Recolector+ y Vision con uso razonable",
      "Setales privados y zonas favoritas ilimitadas",
    ],
  },
  {
    id: "Profesional · Guías y Formación",
    name: "Profesional · Guías",
    price: "Sin cuota",
    cadence: "la primera temporada, en pruebas",
    highlights: [
      "Herramientas completas Studio 3D + Recolector+",
      "Gestión de cursos y salidas en la pestaña Actividades",
    ],
  },
];

function isServiceUnavailableError(err: any): boolean {
  const status = Number(err?.status ?? err?.statusCode ?? 0);
  if (status === 503) return true;
  const msg = String(err?.message || "");
  return /\b503\b|service unavailable|temporalmente no disponible/i.test(msg);
}

const SERVICE_503_MSG =
  "Servicio de cuentas temporalmente no disponible (HTTP 503). Inténtalo de nuevo en unos minutos.";

function resolveAvatarUrl(serverUrl: string, rawPath?: string): string | null {
  if (!rawPath) return null;
  const raw = String(rawPath).trim();
  if (!raw) return null;
  if (/^https?:\/\//i.test(raw)) return raw;
  const base = String(serverUrl || "").replace(/\/+$/, "");
  if (!base) return null;
  return `${base}${raw.startsWith("/") ? "" : "/"}${raw}`;
}

export function SettingsScreen({
  serverUrl,
  connected,
  user,
  avatars,
  onSaveServerUrl,
  onTestAndSync,
  onDemoLogin,
  onUpdateProfile,
  onLogout,
  onDeleteAccount,
}: Props) {
  const [draftUrl, setDraftUrl] = useState(serverUrl);
  const [testing, setTesting] = useState(false);
  const [loggingIn, setLoggingIn] = useState(false);
  const [deletingAccount, setDeletingAccount] = useState(false);
  const [notifSyncing, setNotifSyncing] = useState(false);
  const [notifSyncNote, setNotifSyncNote] = useState<string | null>(null);
  const [avatarFailed, setAvatarFailed] = useState(false);
  const [avatarPickerOpen, setAvatarPickerOpen] = useState(false);
  const [savingAvatarId, setSavingAvatarId] = useState<string | null>(null);
  const [savingPlanId, setSavingPlanId] = useState<string | null>(null);
  const [plansSectionOpen, setPlansSectionOpen] = useState(false);
  const [offlineSectionOpen, setOfflineSectionOpen] = useState(false);
  const [prefsSectionOpen, setPrefsSectionOpen] = useState(false);
  const [serverSectionOpen, setServerSectionOpen] = useState(!connected);
  const [prefs, setPrefs] = useState<DevicePrefs>(DEFAULT_PREFS);
  const [offlinePacks, setOfflinePacks] = useState<Record<string, OfflinePackMeta>>({});
  const [downloadingZoneId, setDownloadingZoneId] = useState<BaseZoneId | null>(null);
  const [downloadPct, setDownloadPct] = useState<number>(0);
  const [downloadStage, setDownloadStage] = useState<string>("");
  const [serviceBannerError, setServiceBannerError] = useState<string | null>(null);

  const toggleSection = (setter: React.Dispatch<React.SetStateAction<boolean>>) => {
    if (Platform.OS === "android" && UIManager.setLayoutAnimationEnabledExperimental) {
      UIManager.setLayoutAnimationEnabledExperimental(true);
    }
    LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut);
    Haptics.selectionAsync().catch(() => {});
    setter((v) => !v);
  };

  useEffect(() => {
    loadOfflinePackIndex().then(setOfflinePacks).catch(() => {});
  }, []);

  useEffect(() => {
    setDraftUrl(serverUrl);
  }, [serverUrl]);

  useEffect(() => {
    if (!connected) setServerSectionOpen(true);
  }, [connected]);

  useEffect(() => {
    AsyncStorage.getItem(PREFS_STORAGE_KEY)
      .then((raw) => {
        if (!raw) return;
        const parsed = JSON.parse(raw) as Partial<DevicePrefs>;
        setPrefs((prev) => ({ ...prev, ...parsed }));
      })
      .catch(() => {});
  }, []);

  const syncDevicePrefsToServer = async (
    nextPrefs: DevicePrefs,
    requestPermission = false
  ) => {
    setNotifSyncing(true);
    try {
      const res = await syncNotificationPreferences(
        serverUrl,
        {
          notifOptimal: nextPrefs.notifOptimal,
          notifForecast: nextPrefs.notifForecast,
          notifPermits: nextPrefs.notifPermits,
          notifRecolector: nextPrefs.notifRecolector,
        },
        { requestPermission }
      );
      setNotifSyncNote(res.message);
    } catch {
      setNotifSyncNote("Preferencias guardadas en este dispositivo.");
    } finally {
      setNotifSyncing(false);
    }
  };

  /** Los avisos de permisos los pone este teléfono, no el servidor */
  const switchPermitNotices = async (on: boolean) => {
    const granted = on ? await askForPermitNotices() : true;
    await refreshPermitNotices();
    if (!granted) {
      Alert.alert("El teléfono no deja avisarte", "Activa las notificaciones de Boletaria en los ajustes del teléfono.", [
        { text: "Ahora no", style: "cancel" },
        { text: "Abrir ajustes", onPress: () => Linking.openSettings().catch(() => {}) },
      ]);
    }
  };

  const updatePref = <K extends keyof DevicePrefs>(key: K, value: DevicePrefs[K]) => {
    const next: DevicePrefs = { ...prefs, [key]: value };
    setPrefs(next);
    AsyncStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify(next))
      .catch(() => {})
      .then(() => (key === "notifPermits" ? switchPermitNotices(Boolean(value)) : undefined));
    if (key === "hapticsEnabled" ? value : prefs.hapticsEnabled) {
      Haptics.selectionAsync().catch(() => {});
    }
    if (key !== "hapticsEnabled") {
      syncDevicePrefsToServer(next, Boolean(value)).catch(() => {});
    }
  };

  const handleConfirmDeleteAccount = () => {
    if (!onDeleteAccount || deletingAccount) return;
    Alert.alert(
      "Eliminar cuenta permanentemente",
      "Esta acción borrará de forma irreversible tu cuenta, tus setales privados, tus zonas favoritas, permisos y alertas del calendario. ¿Quieres continuar?",
      [
        { text: "Cancelar", style: "cancel" },
        {
          text: "Continuar",
          style: "destructive",
          onPress: () => {
            Alert.alert(
              "Confirmación definitiva",
              "No podrás recuperar tus datos una vez eliminada la cuenta. ¿Confirmas la eliminación permanente?",
              [
                { text: "Cancelar", style: "cancel" },
                {
                  text: "Eliminar cuenta",
                  style: "destructive",
                  onPress: async () => {
                    setDeletingAccount(true);
                    try {
                      setServiceBannerError(null);
                      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Warning).catch(
                        () => {}
                      );
                      await onDeleteAccount();
                    } catch (err: any) {
                      const is503 = isServiceUnavailableError(err);
                      const msg = is503
                        ? SERVICE_503_MSG
                        : err?.message ||
                          "Comprueba tu conexión con el servidor de Boletaria e inténtalo de nuevo.";
                      if (is503) setServiceBannerError(SERVICE_503_MSG);
                      Alert.alert("No se pudo eliminar la cuenta", msg);
                    } finally {
                      setDeletingAccount(false);
                    }
                  },
                },
              ]
            );
          },
        },
      ]
    );
  };

  const avatarCatalog = useMemo(
    () => (avatars && avatars.length > 0 ? avatars : FALLBACK_AVATARS),
    [avatars]
  );

  const currentAvatarUri = useMemo(() => {
    if (user?.avatar_url) return resolveAvatarUrl(serverUrl, user.avatar_url);
    const id = user?.avatar_id || "avatar_01_explorador";
    const match = avatarCatalog.find((a) => a.id === id);
    return resolveAvatarUrl(serverUrl, match?.url || `/static/images/avatars/${id}.png`);
  }, [serverUrl, user?.avatar_url, user?.avatar_id, avatarCatalog]);

  useEffect(() => {
    setAvatarFailed(false);
  }, [currentAvatarUri]);

  const currentPlanLabel = user?.plan || "Beta · Recolector+";
  const planTier = useMemo(() => getPlanTier(user?.plan), [user?.plan]);

  const totalOfflineMb = useMemo(() => {
    return Object.values(offlinePacks).reduce((sum, p) => sum + (p.estimatedMb || 0), 0);
  }, [offlinePacks]);

  const handleDownloadOffline = async (zoneId: BaseZoneId) => {
    if (!planTier.canDownloadOffline) {
      Alert.alert(
        "Función Pro",
        "La descarga de mapas offline con previsión +10 días está disponible desde el plan Pro Recolector."
      );
      return;
    }
    setDownloadingZoneId(zoneId);
    setDownloadPct(5);
    setDownloadStage("Preparando descarga offline...");
    try {
      setServiceBannerError(null);
      const meta = await downloadOfflinePack({
        baseUrl: serverUrl,
        zoneId,
        onProgress: (pct, stage) => {
          setDownloadPct(pct);
          setDownloadStage(stage);
        },
      });
      setOfflinePacks((prev) => ({ ...prev, [zoneId]: meta }));
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
    } catch (err: any) {
      const is503 = isServiceUnavailableError(err);
      if (is503) setServiceBannerError(SERVICE_503_MSG);
      Alert.alert(
        "No se pudo descargar",
        is503
          ? SERVICE_503_MSG
          : err?.message || "Verifica la conexión con el servidor Boletaria para descargar el paquete."
      );
    } finally {
      setDownloadingZoneId(null);
      setDownloadPct(0);
      setDownloadStage("");
    }
  };

  const handleDeleteOffline = (zoneId: BaseZoneId, label: string) => {
    Alert.alert(
      "Eliminar descarga offline",
      `¿Eliminar el paquete offline de ${label} del teléfono?`,
      [
        { text: "Cancelar", style: "cancel" },
        {
          text: "Eliminar",
          style: "destructive",
          onPress: async () => {
            const next = await deleteOfflinePack(zoneId);
            setOfflinePacks(next);
            Haptics.selectionAsync().catch(() => {});
          },
        },
      ]
    );
  };

  const isPlanActive = (plan: PlanOption) => {
    const cur = currentPlanLabel.toLowerCase();
    if (cur === plan.id.toLowerCase() || cur === plan.name.toLowerCase()) return true;
    if (plan.id === "Pro Recolector" && cur.includes("beta") && cur.includes("recolector")) {
      return true;
    }
    return false;
  };

  const handleSelectAvatar = async (avatarId: string) => {
    if (!onUpdateProfile) return;
    setSavingAvatarId(avatarId);
    setServiceBannerError(null);
    try {
      await onUpdateProfile({ avatar_id: avatarId });
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
    } catch (err: any) {
      const is503 = isServiceUnavailableError(err);
      if (is503) setServiceBannerError(SERVICE_503_MSG);
      Alert.alert("Error", is503 ? SERVICE_503_MSG : err?.message || "No se pudo actualizar tu avatar.");
    } finally {
      setSavingAvatarId(null);
    }
  };

  const handleSelectPlan = async (plan: PlanOption) => {
    if (!onUpdateProfile || isPlanActive(plan)) return;
    setSavingPlanId(plan.id);
    setServiceBannerError(null);
    try {
      await onUpdateProfile({ plan: plan.id });
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      Alert.alert("Plan actualizado", `Tu cuenta ahora tiene activo el plan ${plan.name}.`);
    } catch (err: any) {
      const is503 = isServiceUnavailableError(err);
      if (is503) setServiceBannerError(SERVICE_503_MSG);
      Alert.alert("Error", is503 ? SERVICE_503_MSG : err?.message || "No se pudo actualizar el plan.");
    } finally {
      setSavingPlanId(null);
    }
  };

  const handleSaveAndTest = async () => {
    setTesting(true);
    setServiceBannerError(null);
    try {
      await onSaveServerUrl(draftUrl);
      const testApi = new BoletariaApi(draftUrl);
      const res = await testApi.checkHealth();
      await onTestAndSync();
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      Alert.alert("Conectado", `Servidor Boletaria sincronizado (${res.pilot || "OK"}).`);
    } catch (err: any) {
      const is503 = isServiceUnavailableError(err);
      if (is503) {
        setServiceBannerError(SERVICE_503_MSG);
        Alert.alert("Servicio temporalmente no disponible", SERVICE_503_MSG);
      } else {
        Alert.alert(
          "No se pudo conectar",
          `Verifica que el servidor Flask esté lanzado con --host 0.0.0.0 en tu Mac y que ambos dispositivos estén en la misma red Wi-Fi.\n\nDetalle: ${
            err?.message || "Timeout"
          }`
        );
      }
    } finally {
      setTesting(false);
    }
  };

  const handleDemo = async () => {
    setLoggingIn(true);
    setServiceBannerError(null);
    try {
      await onDemoLogin();
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
    } catch (err: any) {
      const is503 = isServiceUnavailableError(err);
      if (is503) setServiceBannerError(SERVICE_503_MSG);
      Alert.alert("Error", is503 ? SERVICE_503_MSG : err?.message || "No se pudo iniciar sesión Beta.");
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
        <Text style={styles.title}>Perfil, plan y ajustes</Text>
        <Text style={styles.subtitle}>
          Personaliza tu avatar, gestiona tu suscripción y configura las notificaciones de campo en
          tu teléfono.
        </Text>
      </View>

      {serviceBannerError ? (
        <View style={styles.serviceErrorBanner}>
          <Ionicons name="cloud-offline-outline" size={17} color={LIGHT_THEME.danger} />
          <Text style={styles.serviceErrorText}>{serviceBannerError}</Text>
          <TouchableOpacity
            onPress={() => setServiceBannerError(null)}
            hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}
          >
            <Ionicons name="close" size={16} color={LIGHT_THEME.danger} />
          </TouchableOpacity>
        </View>
      ) : null}

      {/* 1. Perfil y selector de Avatar */}
      <View style={styles.card}>
        <View style={styles.cardHeaderRow}>
          <Text style={styles.cardTitle}>Tu perfil</Text>
          {user?.signed_in ? (
            <View style={styles.planBadge}>
              <Text style={styles.planBadgeText}>{currentPlanLabel}</Text>
            </View>
          ) : null}
        </View>

        {user?.signed_in ? (
          <>
            <View style={styles.userBox}>
              <View style={styles.avatarCircle}>
                {currentAvatarUri && !avatarFailed ? (
                  <Image
                    source={{ uri: currentAvatarUri }}
                    style={styles.avatarImage}
                    resizeMode="cover"
                    onError={() => setAvatarFailed(true)}
                  />
                ) : (
                  <Ionicons name="person-outline" size={22} color={LIGHT_THEME.moss} />
                )}
              </View>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={styles.userText}>{user.name}</Text>
                <Text style={styles.userMeta}>{user.email}</Text>
              </View>
              <TouchableOpacity
                style={styles.changeAvatarBtn}
                onPress={() => setAvatarPickerOpen((v) => !v)}
                activeOpacity={0.8}
              >
                <Text style={styles.changeAvatarText}>
                  {avatarPickerOpen ? "Ocultar" : "Avatar"}
                </Text>
                <Ionicons
                  name={avatarPickerOpen ? "chevron-up" : "chevron-down"}
                  size={13}
                  color={LIGHT_THEME.mossDark}
                />
              </TouchableOpacity>
            </View>

            {avatarPickerOpen ? (
              <View style={styles.avatarGridWrap}>
                <Text style={styles.sectionSubLabel}>Elige tu avatar de recolector</Text>
                <View style={styles.avatarGrid}>
                  {avatarCatalog.map((av) => {
                    const selected = (user.avatar_id || "avatar_01_explorador") === av.id;
                    const busy = savingAvatarId === av.id;
                    const uri = resolveAvatarUrl(serverUrl, av.url);
                    return (
                      <TouchableOpacity
                        key={av.id}
                        style={[styles.avatarItem, selected && styles.avatarItemSelected]}
                        onPress={() => handleSelectAvatar(av.id)}
                        disabled={Boolean(savingAvatarId)}
                        activeOpacity={0.8}
                      >
                        <View
                          style={[
                            styles.avatarThumbWrap,
                            selected && styles.avatarThumbWrapSelected,
                          ]}
                        >
                          {busy ? (
                            <ActivityIndicator size="small" color={LIGHT_THEME.moss} />
                          ) : uri ? (
                            <Image source={{ uri }} style={styles.avatarGridImg} />
                          ) : (
                            <Ionicons name="person-outline" size={20} color={LIGHT_THEME.muted} />
                          )}
                        </View>
                        <Text
                          style={[styles.avatarLabel, selected && styles.avatarLabelSelected]}
                          numberOfLines={1}
                        >
                          {av.label.split(" ")[0]}
                        </Text>
                      </TouchableOpacity>
                    );
                  })}
                </View>
              </View>
            ) : null}
          </>
        ) : (
          <>
            <Text style={styles.bodyText}>
              Inicia sesión con la cuenta Beta demo para elegir tu avatar, gestionar tu plan y
              sincronizar tus zonas favoritas y setales privados.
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

      {/* 2. Tu plan y suscripción (plegable) */}
      <View style={styles.card}>
        <TouchableOpacity
          style={styles.cardHeaderRow}
          onPress={() => toggleSection(setPlansSectionOpen)}
          activeOpacity={0.8}
        >
          <View style={styles.helperHeader}>
            <Ionicons name="ribbon-outline" size={17} color={LIGHT_THEME.moss} />
            <Text style={styles.cardTitle}>Tu plan de Boletaria</Text>
          </View>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
            <View style={styles.currentPlanPill}>
              <Text style={styles.currentPlanPillText}>{planTier.shortLabel}</Text>
            </View>
            <Ionicons
              name={plansSectionOpen ? "chevron-up" : "chevron-down"}
              size={16}
              color={LIGHT_THEME.muted}
            />
          </View>
        </TouchableOpacity>

        {plansSectionOpen ? (
          <>
            <Text style={styles.bodyText}>
              Consulta lo que incluye tu modalidad actual ({currentPlanLabel}) o cambia de plan
              cuando lo necesites. La facturación comercial y las cuotas de uso se activarán en
              otoño de 2027.
            </Text>

            <View style={styles.foundersCallout}>
              <View style={styles.foundersTopRow}>
                <View style={styles.foundersTag}>
                  <Text style={styles.foundersTagText}>FUNDADORES · PLAZAS LIMITADAS</Text>
                </View>
                <Text style={styles.foundersPrice}>29 €/año</Text>
              </View>
              <Text style={styles.foundersBody}>
                Tarifa Fundadores disponible desde agosto de 2027 con plazas limitadas para quienes
                reserven antes del arranque comercial de otoño de 2027. Incluye todas las funciones
                de Pro Recolector.
              </Text>
            </View>

            <View style={styles.planList}>
              {PLAN_OPTIONS.map((plan) => {
                const active = isPlanActive(plan);
                const busy = savingPlanId === plan.id;
                return (
                  <TouchableOpacity
                    key={plan.id}
                    style={[styles.planCard, active && styles.planCardActive]}
                    onPress={() => handleSelectPlan(plan)}
                    disabled={active || Boolean(savingPlanId) || !user?.signed_in}
                    activeOpacity={0.82}
                  >
                    <View style={styles.planTopRow}>
                      <View style={{ flex: 1, gap: 2 }}>
                        <View style={styles.planNameRow}>
                          <Text style={styles.planName}>{plan.name}</Text>
                          {active ? (
                            <View style={styles.planActiveTag}>
                              <Text style={styles.planActiveTagText}>Plan actual</Text>
                            </View>
                          ) : plan.badge ? (
                            <View style={styles.planRecTag}>
                              <Text style={styles.planRecTagText}>{plan.badge}</Text>
                            </View>
                          ) : null}
                        </View>
                      </View>
                      <View style={styles.planPriceCol}>
                        <Text style={[styles.planPrice, active && { color: LIGHT_THEME.mossDark }]}>
                          {plan.price}
                        </Text>
                        <Text style={styles.planCadence}>{plan.cadence}</Text>
                      </View>
                    </View>

                    <View style={styles.planPerks}>
                      {plan.highlights.map((h) => (
                        <View key={h} style={styles.planPerkRow}>
                          <Ionicons
                            name="checkmark-circle-outline"
                            size={14}
                            color={active ? LIGHT_THEME.moss : LIGHT_THEME.muted}
                          />
                          <Text style={styles.planPerkText}>{h}</Text>
                        </View>
                      ))}
                    </View>

                    {!active && user?.signed_in ? (
                      <View style={styles.planSelectFooter}>
                        {busy ? (
                          <ActivityIndicator size="small" color={LIGHT_THEME.moss} />
                        ) : (
                          <Text style={styles.planSelectText}>Elegir {plan.name}</Text>
                        )}
                      </View>
                    ) : null}
                  </TouchableOpacity>
                );
              })}
            </View>
          </>
        ) : null}
      </View>

      {/* 3. Mapas offline en campo (plegable) */}
      <View style={styles.card}>
        <TouchableOpacity
          style={styles.cardHeaderRow}
          onPress={() => toggleSection(setOfflineSectionOpen)}
          activeOpacity={0.8}
        >
          <View style={styles.helperHeader}>
            <Ionicons name="cloud-download-outline" size={17} color={LIGHT_THEME.moss} />
            <Text style={styles.cardTitle}>Mapas offline</Text>
          </View>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
            {planTier.canDownloadOffline ? (
              <View style={styles.planBadge}>
                <Text style={styles.planBadgeText}>
                  {totalOfflineMb > 0 ? `${totalOfflineMb.toFixed(1)} MB` : "Disponible"}
                </Text>
              </View>
            ) : (
              <View style={styles.offlineLockPill}>
                <Ionicons name="lock-closed-outline" size={11} color={LIGHT_THEME.chestnut} />
                <Text style={styles.offlineLockText}>Desde Pro</Text>
              </View>
            )}
            <Ionicons
              name={offlineSectionOpen ? "chevron-up" : "chevron-down"}
              size={16}
              color={LIGHT_THEME.muted}
            />
          </View>
        </TouchableOpacity>

        {offlineSectionOpen ? (
          <>
            <View style={styles.offlineScopeBox}>
              <Text style={styles.offlineScopeTitle}>Qué incluye cada descarga offline:</Text>
              <Text style={styles.offlineScopeItem}>
                • {OFFLINE_SCOPE_NOTE} Incluye predicciones +10 días (6 especies: 4 Boletus,
                Níscalo y Seta de cardo), perímetros de cotos, zonas activas y Top 5 sectores.
              </Text>
              <Text style={styles.offlineScopeNote}>
                Se omite la serie climatológica posterior al día +10 para mantener un tamaño ligero.
                La cartografía base requiere carga previa con conexión; Recolector+ y Boletáculo
                Vision operan en la nube y requieren datos móviles.
              </Text>
            </View>

            {!planTier.canDownloadOffline ? (
              <View style={styles.offlineUpgradeBox}>
                <Text style={styles.offlineUpgradeText}>
                  Tu plan actual es Gratis. Activa Pro Recolector arriba para descargar datos +10d
                  y cotos sin conexión (la cartografía base requiere carga previa).
                </Text>
              </View>
            ) : (
              <View style={styles.offlineList}>
                {OFFLINE_PACK_SPECS.map((spec) => {
                  const saved = offlinePacks[spec.zoneId];
                  const isBusy = downloadingZoneId === spec.zoneId;
                  return (
                    <View key={spec.zoneId} style={styles.offlineRow}>
                      <View style={{ flex: 1, gap: 2 }}>
                        <View style={styles.offlineRowTop}>
                          <Text style={styles.offlineZoneName} numberOfLines={1}>
                            {spec.shortName}
                          </Text>
                          <Text style={styles.offlineSizeText}>
                            ~{spec.estimatedMb.toFixed(1).replace(".", ",")} MB
                          </Text>
                        </View>

                        {isBusy ? (
                          <View style={styles.offlineProgWrap}>
                            <View style={styles.offlineProgTrack}>
                              <View
                                style={[styles.offlineProgFill, { width: `${downloadPct}%` }]}
                              />
                            </View>
                            <Text style={styles.offlineProgLabel} numberOfLines={1}>
                              {downloadStage} ({downloadPct}%)
                            </Text>
                          </View>
                        ) : saved ? (
                          <Text style={styles.offlineSavedMeta}>
                            Descargado ({saved.baseDate.slice(8, 10)}/{saved.baseDate.slice(5, 7)}) ·
                            Cobertura +10d hasta {saved.validUntilDate.slice(8, 10)}/
                            {saved.validUntilDate.slice(5, 7)}
                          </Text>
                        ) : (
                          <Text style={styles.offlineSubMeta}>{spec.areaLabel}</Text>
                        )}
                      </View>

                      <View style={styles.offlineActions}>
                        <TouchableOpacity
                          style={[
                            styles.offlineDlBtn,
                            saved && styles.offlineDlBtnSaved,
                            Boolean(downloadingZoneId) && { opacity: 0.55 },
                          ]}
                          onPress={() => handleDownloadOffline(spec.zoneId)}
                          disabled={Boolean(downloadingZoneId)}
                          activeOpacity={0.82}
                        >
                          {isBusy ? (
                            <ActivityIndicator size="small" color={LIGHT_THEME.onAccent} />
                          ) : (
                            <>
                              <Ionicons
                                name={saved ? "refresh-outline" : "download-outline"}
                                size={14}
                                color={saved ? LIGHT_THEME.mossDark : LIGHT_THEME.onAccent}
                              />
                              <Text
                                style={[
                                  styles.offlineDlText,
                                  saved && { color: LIGHT_THEME.mossDark },
                                ]}
                              >
                                {saved ? "Actualizar" : "Descargar"}
                              </Text>
                            </>
                          )}
                        </TouchableOpacity>

                        {saved && !isBusy ? (
                          <TouchableOpacity
                            style={styles.offlineDelBtn}
                            onPress={() => handleDeleteOffline(spec.zoneId, spec.shortName)}
                            disabled={Boolean(downloadingZoneId)}
                          >
                            <Ionicons name="trash-outline" size={14} color={LIGHT_THEME.danger} />
                          </TouchableOpacity>
                        ) : null}
                      </View>
                    </View>
                  );
                })}
              </View>
            )}
          </>
        ) : null}
      </View>

      {/* 4. Notificaciones y ajustes del teléfono (plegable) */}
      <View style={styles.card}>
        <TouchableOpacity
          style={styles.cardHeaderRow}
          onPress={() => toggleSection(setPrefsSectionOpen)}
          activeOpacity={0.8}
        >
          <View style={styles.helperHeader}>
            <Ionicons name="notifications-outline" size={17} color={LIGHT_THEME.moss} />
            <Text style={styles.cardTitle}>Notificaciones y ajustes</Text>
          </View>
          <Ionicons
            name={prefsSectionOpen ? "chevron-up" : "chevron-down"}
            size={16}
            color={LIGHT_THEME.muted}
          />
        </TouchableOpacity>

        {prefsSectionOpen ? (
          <>
            <View style={styles.prefRow}>
              <View style={styles.prefCopy}>
                <Text style={styles.prefTitle}>Alertas de brotación óptima</Text>
                <Text style={styles.prefSub}>
                  Avisar cuando tu zona favorita alcance el 70% de idoneidad.
                </Text>
              </View>
              <Switch
                value={prefs.notifOptimal}
                onValueChange={(v) => updatePref("notifOptimal", v)}
                trackColor={{ false: LIGHT_THEME.borderStrong, true: LIGHT_THEME.moss }}
                thumbColor="#FFFFFF"
              />
            </View>

            <View style={styles.prefDivider} />

            <View style={styles.prefRow}>
              <View style={styles.prefCopy}>
                <Text style={styles.prefTitle}>Lluvias y ventana +10 días</Text>
                <Text style={styles.prefSub}>
                  Notificar cambios meteorológicos favorables en tiempo real.
                </Text>
              </View>
              <Switch
                value={prefs.notifForecast}
                onValueChange={(v) => updatePref("notifForecast", v)}
                trackColor={{ false: LIGHT_THEME.borderStrong, true: LIGHT_THEME.moss }}
                thumbColor="#FFFFFF"
              />
            </View>

            <View style={styles.prefDivider} />

            <View style={styles.prefRow}>
              <View style={styles.prefCopy}>
                <Text style={styles.prefTitle}>Recordatorio de permisos y cotos</Text>
                <Text style={styles.prefSub}>
                  Te avisa la tarde antes de ir y cuando uno va a caducar. Funciona sin cobertura.
                </Text>
              </View>
              <Switch
                value={prefs.notifPermits}
                onValueChange={(v) => updatePref("notifPermits", v)}
                trackColor={{ false: LIGHT_THEME.borderStrong, true: LIGHT_THEME.moss }}
                thumbColor="#FFFFFF"
              />
            </View>

            <View style={styles.prefDivider} />

            <View style={styles.prefRow}>
              <View style={styles.prefCopy}>
                <Text style={styles.prefTitle}>Avisos de Recolector+</Text>
                <Text style={styles.prefSub}>
                  Resumen semanal de actividad y consejos de temporada.
                </Text>
              </View>
              <Switch
                value={prefs.notifRecolector}
                onValueChange={(v) => updatePref("notifRecolector", v)}
                trackColor={{ false: LIGHT_THEME.borderStrong, true: LIGHT_THEME.moss }}
                thumbColor="#FFFFFF"
              />
            </View>

            <View style={styles.prefDivider} />

            <View style={styles.prefRow}>
              <View style={styles.prefCopy}>
                <Text style={styles.prefTitle}>Respuesta háptica en el mapa</Text>
                <Text style={styles.prefSub}>
                  Vibración sutil al fijar chinchetas, dibujar zonas o mover los 10 días.
                </Text>
              </View>
              <Switch
                value={prefs.hapticsEnabled}
                onValueChange={(v) => updatePref("hapticsEnabled", v)}
                trackColor={{ false: LIGHT_THEME.borderStrong, true: LIGHT_THEME.moss }}
                thumbColor="#FFFFFF"
              />
            </View>

            <View style={styles.prefDivider} />

            <View style={styles.notifSyncBox}>
              <View style={styles.notifSyncTop}>
                <Ionicons name="radio-outline" size={14} color={LIGHT_THEME.mossDark} />
                <Text style={styles.notifSyncText}>
                  {notifSyncing
                    ? "Sincronizando preferencias con Boletaria..."
                    : notifSyncNote ||
                      "Tus preferencias de aviso se sincronizan automáticamente con el servidor."}
                </Text>
              </View>
              <TouchableOpacity
                style={[styles.notifSyncBtn, notifSyncing && { opacity: 0.6 }]}
                onPress={() => syncDevicePrefsToServer(prefs, true)}
                disabled={notifSyncing}
                activeOpacity={0.8}
              >
                {notifSyncing ? (
                  <ActivityIndicator size="small" color={LIGHT_THEME.mossDark} />
                ) : (
                  <Text style={styles.notifSyncBtnText}>Sincronizar dispositivo</Text>
                )}
              </TouchableOpacity>
            </View>
          </>
        ) : null}
      </View>

      {/* 4. Conexión al servidor local (colapsable) */}
      <View style={styles.card}>
        <TouchableOpacity
          style={styles.cardHeaderRow}
          onPress={() => setServerSectionOpen((v) => !v)}
          activeOpacity={0.8}
        >
          <View style={styles.helperHeader}>
            <Ionicons name="server-outline" size={16} color={LIGHT_THEME.textSoft} />
            <Text style={styles.cardTitle}>Conexión con servidor local</Text>
          </View>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
            {!connected ? (
              <View style={styles.offlineBadge}>
                <Text style={styles.offlineBadgeText}>Sin conexión</Text>
              </View>
            ) : null}
            <Ionicons
              name={serverSectionOpen ? "chevron-up" : "chevron-down"}
              size={16}
              color={LIGHT_THEME.muted}
            />
          </View>
        </TouchableOpacity>

        {serverSectionOpen ? (
          <View style={{ gap: 10 }}>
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
                  <Ionicons name="refresh-outline" size={16} color={LIGHT_THEME.onAccent} />
                  <Text style={styles.primaryBtnText}>Guardar y comprobar conexión</Text>
                </>
              )}
            </TouchableOpacity>

            <View style={styles.codeBlock}>
              <Text style={styles.codeText} selectable>
                PYTHONPATH=src python3 scripts/run_server.py --host 0.0.0.0 --port 8050
              </Text>
            </View>
          </View>
        ) : null}
      </View>
      {/* Cerrar sesión y eliminación permanente de cuenta */}
      {user?.signed_in && onLogout ? (
        <View style={styles.accountDangerGroup}>
          <TouchableOpacity
            style={styles.logoutBtn}
            onPress={() => {
              Alert.alert("Cerrar sesión", "¿Quieres salir de tu cuenta en este dispositivo?", [
                { text: "Cancelar", style: "cancel" },
                {
                  text: "Cerrar sesión",
                  style: "destructive",
                  onPress: () => {
                    Haptics.notificationAsync(Haptics.NotificationFeedbackType.Warning).catch(
                      () => {}
                    );
                    onLogout().catch(() => {});
                  },
                },
              ]);
            }}
            activeOpacity={0.82}
          >
            <Ionicons name="log-out-outline" size={17} color={LIGHT_THEME.danger} />
            <Text style={styles.logoutBtnText}>Cerrar sesión</Text>
          </TouchableOpacity>

          {onDeleteAccount ? (
            <TouchableOpacity
              style={[styles.deleteAccountBtn, deletingAccount && { opacity: 0.6 }]}
              onPress={handleConfirmDeleteAccount}
              disabled={deletingAccount}
              activeOpacity={0.78}
            >
              {deletingAccount ? (
                <ActivityIndicator size="small" color={LIGHT_THEME.muted} />
              ) : (
                <>
                  <Ionicons name="trash-outline" size={14} color={LIGHT_THEME.muted} />
                  <Text style={styles.deleteAccountBtnText}>Eliminar cuenta permanentemente</Text>
                </>
              )}
            </TouchableOpacity>
          ) : null}
        </View>
      ) : null}

      <View style={styles.legalLinks}>
        {([["Privacidad", "/privacidad"], ["Aviso legal", "/aviso-legal"]] as const).map(([label, path]) => (
          <TouchableOpacity
            key={path}
            style={styles.legalLink}
            accessibilityRole="link"
            onPress={() => Linking.openURL(`${serverUrl.replace(/\/+$/, "")}${path}`).catch(() => {})}
          >
            <Text style={styles.deleteAccountBtnText}>{label}</Text>
          </TouchableOpacity>
        ))}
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
  content: { padding: 16, gap: 14, paddingBottom: 34 },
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
    fontFamily: SERIF_FONT,
    letterSpacing: -0.3,
  },
  serviceErrorBanner: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.dangerBorder,
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  serviceErrorText: {
    flex: 1,
    color: LIGHT_THEME.danger,
    fontSize: 12.5,
    fontWeight: "600",
    lineHeight: 17,
  },
  foundersCallout: {
    backgroundColor: LIGHT_THEME.chestnutSoft,
    borderWidth: 1,
    borderColor: "rgba(139, 90, 51, 0.28)",
    borderRadius: 12,
    padding: 11,
    gap: 6,
  },
  foundersTopRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  foundersTag: {
    backgroundColor: LIGHT_THEME.chestnut,
    borderRadius: 999,
    paddingHorizontal: 8,
    paddingVertical: 3,
  },
  foundersTagText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 9.5,
    fontWeight: "800",
    letterSpacing: 0.6,
  },
  foundersPrice: {
    color: LIGHT_THEME.chestnutBright,
    fontSize: 15,
    fontWeight: "800",
  },
  foundersBody: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12,
    lineHeight: 17,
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
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 999,
    borderWidth: 1,
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderColor: LIGHT_THEME.dangerBorder,
  },
  offlineBadgeText: {
    color: LIGHT_THEME.danger,
    fontSize: 11,
    fontWeight: "700",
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
    gap: 11,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 12,
    padding: 11,
  },
  avatarCircle: {
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1.5,
    borderColor: LIGHT_THEME.accentBorder,
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  avatarImage: {
    width: 48,
    height: 48,
    borderRadius: 24,
  },
  userText: {
    color: LIGHT_THEME.text,
    fontSize: 15.5,
    fontWeight: "700",
  },
  userMeta: {
    color: LIGHT_THEME.muted,
    fontSize: 12,
  },
  changeAvatarBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 9,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
  },
  changeAvatarText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 12,
    fontWeight: "700",
  },
  avatarGridWrap: {
    gap: 8,
    paddingTop: 4,
  },
  sectionSubLabel: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12,
    fontWeight: "600",
  },
  avatarGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
  avatarItem: {
    width: "18%",
    minWidth: 56,
    alignItems: "center",
    gap: 4,
    paddingVertical: 6,
    borderRadius: 11,
    borderWidth: 1,
    borderColor: "transparent",
  },
  avatarItemSelected: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderColor: LIGHT_THEME.accentBorder,
  },
  avatarThumbWrap: {
    width: 42,
    height: 42,
    borderRadius: 21,
    overflow: "hidden",
    borderWidth: 1.5,
    borderColor: LIGHT_THEME.border,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: LIGHT_THEME.panelSoft,
  },
  avatarThumbWrapSelected: {
    borderColor: LIGHT_THEME.moss,
    borderWidth: 2,
  },
  avatarGridImg: {
    width: 42,
    height: 42,
    borderRadius: 21,
  },
  avatarLabel: {
    color: LIGHT_THEME.muted,
    fontSize: 10.5,
    fontWeight: "600",
  },
  avatarLabelSelected: {
    color: LIGHT_THEME.mossDark,
    fontWeight: "700",
  },

  // Plans
  currentPlanPill: {
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 999,
    paddingHorizontal: 9,
    paddingVertical: 3,
  },
  currentPlanPillText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 11,
    fontWeight: "600",
  },
  planList: {
    gap: 10,
  },
  planCard: {
    borderRadius: 13,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    backgroundColor: LIGHT_THEME.panelHeader,
    padding: 12,
    gap: 8,
  },
  planCardActive: {
    borderColor: LIGHT_THEME.moss,
    borderWidth: 1.5,
    backgroundColor: LIGHT_THEME.accentSoft,
  },
  planTopRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    justifyContent: "space-between",
    gap: 10,
  },
  planNameRow: {
    flexDirection: "row",
    alignItems: "center",
    flexWrap: "wrap",
    gap: 6,
  },
  planName: {
    color: LIGHT_THEME.text,
    fontSize: 14.5,
    fontWeight: "700",
  },
  planActiveTag: {
    backgroundColor: LIGHT_THEME.moss,
    borderRadius: 999,
    paddingHorizontal: 8,
    paddingVertical: 2,
  },
  planActiveTagText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 10,
    fontWeight: "700",
  },
  planRecTag: {
    backgroundColor: LIGHT_THEME.chestnutSoft,
    borderRadius: 999,
    paddingHorizontal: 8,
    paddingVertical: 2,
  },
  planRecTagText: {
    color: LIGHT_THEME.chestnut,
    fontSize: 10,
    fontWeight: "700",
  },
  planPriceCol: {
    alignItems: "flex-end",
  },
  planPrice: {
    color: LIGHT_THEME.text,
    fontSize: 16,
    fontWeight: "800",
  },
  planCadence: {
    color: LIGHT_THEME.muted,
    fontSize: 10.5,
  },
  planPerks: {
    gap: 4,
  },
  planPerkRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 6,
  },
  planPerkText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12,
    lineHeight: 17,
    flex: 1,
  },
  planSelectFooter: {
    borderTopWidth: 1,
    borderTopColor: LIGHT_THEME.border,
    paddingTop: 8,
    alignItems: "center",
  },
  planSelectText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 12.5,
    fontWeight: "700",
  },

  // Notifications & Device Preferences
  prefRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 12,
    paddingVertical: 2,
  },
  prefCopy: {
    flex: 1,
    gap: 2,
  },
  prefTitle: {
    color: LIGHT_THEME.text,
    fontSize: 13.5,
    fontWeight: "600",
  },
  prefSub: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
    lineHeight: 16,
  },
  prefDivider: {
    height: 1,
    backgroundColor: LIGHT_THEME.border,
  },
  notifSyncBox: {
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 11,
    padding: 10,
    gap: 8,
  },
  notifSyncTop: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 7,
  },
  notifSyncText: {
    flex: 1,
    color: LIGHT_THEME.textSoft,
    fontSize: 11.5,
    lineHeight: 16,
  },
  notifSyncBtn: {
    alignSelf: "flex-start",
    paddingHorizontal: 11,
    paddingVertical: 6,
    borderRadius: 9,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
  },
  notifSyncBtnText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 11.5,
    fontWeight: "700",
  },

  // Server & common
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
  offlineLockPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingHorizontal: 9,
    paddingVertical: 3,
    borderRadius: 999,
    backgroundColor: LIGHT_THEME.chestnutSoft,
    borderWidth: 1,
    borderColor: "rgba(139, 90, 51, 0.28)",
  },
  offlineLockText: {
    color: LIGHT_THEME.chestnut,
    fontSize: 11,
    fontWeight: "700",
  },
  offlineScopeBox: {
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 12,
    padding: 11,
    gap: 5,
  },
  offlineScopeTitle: {
    color: LIGHT_THEME.text,
    fontSize: 12.5,
    fontWeight: "700",
  },
  offlineScopeItem: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12,
    lineHeight: 17,
  },
  offlineScopeNote: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
    lineHeight: 16,
  },
  offlineUpgradeBox: {
    backgroundColor: LIGHT_THEME.panelSoft,
    borderRadius: 11,
    padding: 11,
  },
  offlineUpgradeText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12.5,
    lineHeight: 18,
  },
  offlineList: {
    gap: 9,
  },
  offlineRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 12,
    padding: 11,
  },
  offlineRowTop: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 6,
  },
  offlineZoneName: {
    color: LIGHT_THEME.text,
    fontSize: 13.5,
    fontWeight: "700",
    flex: 1,
  },
  offlineSizeText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 11.5,
    fontWeight: "700",
  },
  offlineSubMeta: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
  },
  offlineSavedMeta: {
    color: LIGHT_THEME.moss,
    fontSize: 11.5,
    fontWeight: "600",
  },
  offlineProgWrap: {
    marginTop: 4,
    gap: 4,
  },
  offlineProgTrack: {
    height: 5,
    borderRadius: 999,
    backgroundColor: LIGHT_THEME.panelSoft,
    overflow: "hidden",
  },
  offlineProgFill: {
    height: "100%",
    borderRadius: 999,
    backgroundColor: LIGHT_THEME.moss,
  },
  offlineProgLabel: {
    color: LIGHT_THEME.mossDark,
    fontSize: 11,
    fontWeight: "600",
  },
  offlineActions: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  offlineDlBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    backgroundColor: LIGHT_THEME.moss,
    borderRadius: 9,
    paddingHorizontal: 10,
    paddingVertical: 7,
  },
  offlineDlBtnSaved: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
  },
  offlineDlText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 11.5,
    fontWeight: "700",
  },
  offlineDelBtn: {
    width: 30,
    height: 30,
    borderRadius: 8,
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.dangerBorder,
    alignItems: "center",
    justifyContent: "center",
  },
  accountDangerGroup: {
    gap: 8,
    marginTop: 2,
  },
  logoutBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.dangerBorder,
    borderRadius: 14,
    paddingVertical: 13,
  },
  logoutBtnText: {
    color: LIGHT_THEME.danger,
    fontSize: 14,
    fontWeight: "700",
  },
  deleteAccountBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    paddingVertical: 10,
    paddingHorizontal: 12,
    borderRadius: 11,
  },
  deleteAccountBtnText: {
    color: LIGHT_THEME.muted,
    fontSize: 12.5,
    fontWeight: "600",
    textDecorationLine: "underline",
  },
  legalLinks: { flexDirection: "row", justifyContent: "center", gap: 20, marginTop: 14 },
  legalLink: { minHeight: 44, justifyContent: "center", paddingHorizontal: 6 },
});
