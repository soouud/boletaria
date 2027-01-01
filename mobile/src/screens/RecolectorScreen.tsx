import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Animated,
  Easing,
  Image,
  Keyboard,
  KeyboardAvoidingView,
  Linking,
  Modal,
  Platform,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { Ionicons } from "@expo/vector-icons";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import * as ImagePicker from "expo-image-picker";
import * as Haptics from "../utils/haptics";
import {
  analyzeVisionPhoto,
  deleteVisionImage,
  extractJumpPoint,
  getCandidateSpeciesLabel,
  getRecolectorStatus,
  listVisionImages,
  RecolectorChatResponse,
  RecolectorDailyBriefResponse,
  RecolectorMapAction,
  RecolectorStatusResponse,
  RecolectorVisionCandidate,
  RecolectorVisionResponse,
  requestDailyBrief,
  resolveApiMediaUrl,
  sendRecolectorChat,
  StoredVisionImage,
} from "../api/recolector";
import { getAuthToken, getTodayIso } from "../api/client";
import { BottomSheetModal } from "../components/BottomSheetModal";
import { BoletusTabIcon } from "../components/TabIcons";
import { LIGHT_THEME } from "../theme";
import { formatSpeciesShortName, getPlanTier, PermitPlan, SpeciesId } from "../types";

export interface PinContext {
  lon: number;
  lat: number;
  zoneId?: string;
  label?: string;
}

export interface RecolectorScreenProps {
  apiBaseUrl: string;
  authToken?: string | null;
  userName?: string;
  userPlan?: string;
  activeZoneId: string;
  activeZoneLabel: string;
  species: SpeciesId;
  date: string;
  scenario: string;
  live: boolean;
  pendingPrompt?: { id: number; text: string; pin?: PinContext } | null;
  onConsumePendingPrompt?: () => void;
  onJumpToPoint?: (lon: number, lat: number, zoneId?: string, dateIso?: string) => void;
  /** Abre el asistente del permiso */
  onGetPermit?: (plan: PermitPlan) => void;
  onOpenPlans?: () => void;
  onAccountUpdated?: () => Promise<void>;
}

type ViewTab = "chat" | "images";

type MessageKind = "text" | "brief" | "vision" | "vision_loading" | "loading" | "error";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  kind: MessageKind;
  text?: string;
  pinContext?: PinContext;
  chatData?: RecolectorChatResponse;
  briefData?: RecolectorDailyBriefResponse;
  visionData?: RecolectorVisionResponse;
  localImageUri?: string;
}

interface ChatSession {
  id: string;
  title: string;
  updatedAt: string;
  zoneLabel: string;
  messages: ChatMessage[];
}

const CHAT_HISTORY_KEY = "boletaria_recolector_sessions_v1";
const VISION_DEFAULT_WARNING_ES =
  "No decidas con esta foto si una seta se come. Vision se equivoca y solo distingue diez boletos: " +
  "no reconoce las Amanitas mortales. Enséñasela a un micólogo antes de consumirla.";

function buildSessionTitle(msgs: ChatMessage[]): string {
  const firstUser = msgs.find((m) => m.role === "user" && m.text?.trim());
  if (firstUser?.text) {
    const clean = firstUser.text.trim().replace(/\s+/g, " ");
    return clean.length > 54 ? `${clean.slice(0, 52)}...` : clean;
  }
  const firstBrief = msgs.find((m) => m.kind === "brief");
  if (firstBrief) return "Informe del día";
  const firstVision = msgs.find((m) => m.kind === "vision");
  if (firstVision) return "Identificación Boletáculo Vision";
  return "Conversación Recolector+";
}

function makeMessageId(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

function extractFirstName(raw?: string | null): string {
  const parts = String(raw || "")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  return parts[0] || "";
}

function formatImageDate(iso?: string): string {
  if (!iso) return "";
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso.slice(0, 10);
    return d.toLocaleDateString("es-ES", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  } catch {
    return iso.slice(0, 10);
  }
}

function formatModelLabel(modelName?: string, modelVersion?: string, visionBackend?: string): string {
  const name = (modelName || "").trim();
  const ver = (modelVersion || "").trim();
  if (name && ver) {
    return name.includes(ver) ? name : `${name} ${ver}`;
  }
  if (name) return name;
  if (visionBackend === "boletaculo_vision_v2") return "Boletáculo Vision v2.0";
  if (visionBackend === "boletaculo_vision_v1") return "Boletáculo Vision v1.0";
  return "Boletáculo Vision";
}

/** «Otra seta» is where the deadly ones fall. Photos saved by older versions do not carry the mark. */
function isRiskyCandidate(candidate?: RecolectorVisionCandidate): boolean {
  return Boolean(candidate && (candidate.is_dangerous || candidate.category === "non_boletus"));
}

function getCandidateBarColor(candidate: RecolectorVisionCandidate): string {
  if (isRiskyCandidate(candidate)) return LIGHT_THEME.danger;
  if (candidate.category === "bluing_caution") return LIGHT_THEME.amber;
  return LIGHT_THEME.moss;
}

/** Renders simple markdown (**bold**, *italic*, clickable https:// links) as native nested Text spans. */
function FormattedMarkdown({ text, isUser = false }: { text: string; isUser?: boolean }) {
  const lines = String(text || "").split("\n");
  const baseStyle = isUser ? styles.userMsgText : styles.assistantMsgText;
  const boldStyle = isUser ? styles.userBold : styles.assistantBold;
  const italicStyle = isUser ? styles.userItalic : styles.assistantItalic;

  const renderInline = (line: string, lineIdx: number) => {
    const tokens = line.split(/(\*\*[^*]+\*\*|\*[^*]+\*|https?:\/\/[^\s<]*[^\s<.,;:)])/g);
    return (
      <Text key={`ln-${lineIdx}`} style={baseStyle}>
        {tokens.map((tok, i) => {
          if (tok.startsWith("**") && tok.endsWith("**") && tok.length > 4) {
            return (
              <Text key={`b-${i}`} style={boldStyle}>
                {tok.slice(2, -2)}
              </Text>
            );
          }
          if (tok.startsWith("*") && tok.endsWith("*") && tok.length > 2) {
            return (
              <Text key={`i-${i}`} style={italicStyle}>
                {tok.slice(1, -1)}
              </Text>
            );
          }
          if (/^https?:\/\//i.test(tok)) {
            const label = tok.replace(/^https?:\/\/(www\.)?/i, "").split("/")[0] || tok;
            return (
              <Text
                key={`u-${i}`}
                style={{
                  textDecorationLine: "underline",
                  color: isUser ? LIGHT_THEME.onAccent : LIGHT_THEME.mossDark,
                  fontWeight: "600",
                }}
                onPress={() => {
                  Linking.openURL(tok).catch(() => {});
                }}
              >
                {label} ↗
              </Text>
            );
          }
          return tok;
        })}
      </Text>
    );
  };

  return (
    <View style={styles.mdWrap}>
      {lines.map((line, idx) => {
        const trimmed = line.trim();
        if (!trimmed) {
          return <View key={`sp-${idx}`} style={styles.mdSpacer} />;
        }
        if (trimmed.startsWith("- ") || trimmed.startsWith("• ")) {
          return (
            <View key={`li-${idx}`} style={styles.mdBulletRow}>
              <View style={[styles.mdBulletDot, isUser && { backgroundColor: LIGHT_THEME.onAccent }]} />
              <View style={styles.mdBulletTextWrap}>{renderInline(trimmed.slice(2), idx)}</View>
            </View>
          );
        }
        return renderInline(line, idx);
      })}
    </View>
  );
}

export function RecolectorScreen({
  apiBaseUrl,
  authToken,
  userName,
  userPlan,
  activeZoneId,
  activeZoneLabel,
  species,
  date,
  scenario,
  live,
  pendingPrompt,
  onConsumePendingPrompt,
  onJumpToPoint,
  onGetPermit,
  onOpenPlans,
  onAccountUpdated,
}: RecolectorScreenProps) {
  const insets = useSafeAreaInsets();
  const planTier = useMemo(() => getPlanTier(userPlan), [userPlan]);
  const effectiveAuthToken = authToken ?? getAuthToken();
  const authImageHeaders = useMemo(
    () => (effectiveAuthToken ? { Authorization: `Bearer ${effectiveAuthToken}` } : undefined),
    [effectiveAuthToken]
  );
  const [viewTab, setViewTab] = useState<ViewTab>("chat");
  const [activeSessionId, setActiveSessionId] = useState<string>(() => makeMessageId("chat"));
  const [savedSessions, setSavedSessions] = useState<ChatSession[]>([]);
  const [historyOpen, setHistoryOpen] = useState<boolean>(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputText, setInputText] = useState("");
  const [busy, setBusy] = useState(false);
  const [allZones, setAllZones] = useState(false);
  const [status, setStatus] = useState<RecolectorStatusResponse | null>(null);
  const visionAvailable = status?.vision?.available !== false;

  // Vision progress animation
  const visionProgressAnim = useRef(new Animated.Value(0.05)).current;
  const [visionPct, setVisionPct] = useState(5);
  const [visionStage, setVisionStage] = useState("Preparando y normalizando imagen...");
  const visionTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Camera / gallery chooser modal
  const [photoSheetOpen, setPhotoSheetOpen] = useState(false);

  // Stored Vision gallery state
  const [visionImages, setVisionImages] = useState<StoredVisionImage[]>([]);
  const [loadingImages, setLoadingImages] = useState(false);
  const [refreshingImages, setRefreshingImages] = useState(false);
  const [selectedImage, setSelectedImage] = useState<StoredVisionImage | null>(null);
  const [deletingImageId, setDeletingImageId] = useState<string | null>(null);

  const scrollRef = useRef<React.ComponentRef<typeof ScrollView> | null>(null);
  const lastHandledPromptIdRef = useRef<number | null>(null);
  const historyLoadedRef = useRef<boolean>(false);
  const busyRef = useRef(false);

  useEffect(() => {
    busyRef.current = busy;
  }, [busy]);

  const firstName = useMemo(() => {
    return extractFirstName(userName) || extractFirstName(status?.user_name);
  }, [userName, status?.user_name]);

  const scrollToEndSoon = useCallback(() => {
    setTimeout(() => {
      scrollRef.current?.scrollToEnd({ animated: true });
    }, 80);
  }, []);

  const stopVisionTimer = useCallback(() => {
    if (visionTimerRef.current) {
      clearInterval(visionTimerRef.current);
      visionTimerRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      stopVisionTimer();
    };
  }, [stopVisionTimer]);

  const refreshStatus = useCallback(async () => {
    try {
      const data = await getRecolectorStatus(apiBaseUrl);
      setStatus(data);
    } catch {
      // Non-blocking: UI works gracefully even before backend responds
    }
  }, [apiBaseUrl]);

  const refreshVisionGallery = useCallback(
    async (isPullRefresh = false) => {
      if (isPullRefresh) {
        setRefreshingImages(true);
      } else {
        setLoadingImages(true);
      }
      try {
        const items = await listVisionImages(apiBaseUrl);
        setVisionImages(items);
      } catch {
        // Keep last loaded list on transient error
      } finally {
        setLoadingImages(false);
        setRefreshingImages(false);
      }
    },
    [apiBaseUrl]
  );

  useEffect(() => {
    refreshStatus();
    refreshVisionGallery();
  }, [refreshStatus, refreshVisionGallery]);

  useEffect(() => {
    if (viewTab === "images") {
      refreshVisionGallery();
    }
  }, [viewTab, refreshVisionGallery]);

  const startVisionProgress = useCallback(() => {
    stopVisionTimer();
    const startTs = Date.now();
    const estMs = 5200;
    visionProgressAnim.setValue(0.05);
    setVisionPct(5);
    setVisionStage("Preparando y normalizando imagen...");

    visionTimerRef.current = setInterval(() => {
      const elapsed = Date.now() - startTs;
      const ratio = elapsed / estMs;
      // Smooth asymptotic advance up to 92% while inference runs
      const pct =
        ratio < 0.85
          ? Math.round(5 + ratio * 84)
          : Math.min(92, Math.round(76 + (1 - Math.exp(-(ratio - 0.85) * 1.4)) * 16));

      setVisionPct(pct);
      if (pct >= 76) {
        setVisionStage("Calculando Top-3 y nivel de fiabilidad...");
      } else if (pct >= 48) {
        setVisionStage("Evaluando especies ibéricas y posibles tóxicas...");
      } else if (pct >= 22) {
        setVisionStage("Extrayendo rasgos morfológicos (sombrero, poros y pie)...");
      } else {
        setVisionStage("Preparando y normalizando imagen...");
      }

      Animated.timing(visionProgressAnim, {
        toValue: pct / 100,
        duration: 180,
        easing: Easing.out(Easing.quad),
        useNativeDriver: false,
      }).start();
    }, 160);
  }, [stopVisionTimer, visionProgressAnim]);

  const finishVisionProgress = useCallback(async () => {
    stopVisionTimer();
    setVisionPct(100);
    setVisionStage("Diagnóstico completado");
    await new Promise<void>((resolve) => {
      Animated.timing(visionProgressAnim, {
        toValue: 1,
        duration: 200,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: false,
      }).start(() => {
        setTimeout(resolve, 140);
      });
    });
  }, [stopVisionTimer, visionProgressAnim]);

  // Scroll chat into view cleanly when keyboard opens
  useEffect(() => {
    const showEv = Platform.OS === "ios" ? "keyboardWillShow" : "keyboardDidShow";
    const sub = Keyboard.addListener(showEv, () => {
      scrollToEndSoon();
    });
    return () => sub.remove();
  }, [scrollToEndSoon]);

  // Load saved past conversations from device storage (deduplicating any prior accidental copies)
  useEffect(() => {
    AsyncStorage.getItem(CHAT_HISTORY_KEY)
      .then((raw) => {
        if (!raw) return;
        const parsed = JSON.parse(raw) as ChatSession[];
        if (!Array.isArray(parsed)) return;
        const seenIds = new Set<string>();
        const cleaned: ChatSession[] = [];
        for (const s of parsed) {
          if (!s || !s.id || seenIds.has(s.id)) continue;
          seenIds.add(s.id);
          cleaned.push(s);
        }
        setSavedSessions(cleaned);
      })
      .catch(() => {})
      .finally(() => {
        historyLoadedRef.current = true;
      });
  }, []);

  // Automatically persist active conversation whenever settled messages update (strictly 1 entry per activeSessionId)
  useEffect(() => {
    if (!historyLoadedRef.current) return;
    const settled = messages.filter(
      (m) => m.kind !== "loading" && m.kind !== "vision_loading"
    );
    if (settled.length === 0) return;

    const session: ChatSession = {
      id: activeSessionId,
      title: buildSessionTitle(settled),
      updatedAt: new Date().toISOString(),
      zoneLabel: activeZoneLabel,
      messages: settled,
    };

    setSavedSessions((prev) => {
      const filtered = prev.filter((s) => s.id !== activeSessionId);
      const next = [session, ...filtered].slice(0, 50);
      AsyncStorage.setItem(CHAT_HISTORY_KEY, JSON.stringify(next)).catch(() => {});
      return next;
    });
  }, [messages, activeSessionId, activeZoneLabel]);

  const handleResetConversation = useCallback(() => {
    if (busyRef.current) return;
    setActiveSessionId(makeMessageId("chat"));
    setMessages([]);
    setInputText("");
    setViewTab("chat");
    Haptics.selectionAsync().catch(() => {});
  }, []);

  const handleOpenSavedSession = useCallback((session: ChatSession) => {
    if (busyRef.current) return;
    setActiveSessionId(session.id);
    setMessages(session.messages);
    setViewTab("chat");
    setHistoryOpen(false);
    Haptics.selectionAsync().catch(() => {});
    scrollToEndSoon();
  }, [scrollToEndSoon]);

  const handleDeleteSavedSession = useCallback(
    (sessionId: string) => {
      setSavedSessions((prev) => {
        const next = prev.filter((s) => s.id !== sessionId);
        AsyncStorage.setItem(CHAT_HISTORY_KEY, JSON.stringify(next)).catch(() => {});
        return next;
      });
      if (sessionId === activeSessionId) {
        setActiveSessionId(makeMessageId("chat"));
        setMessages([]);
      }
      Haptics.selectionAsync().catch(() => {});
    },
    [activeSessionId]
  );

  const messagesRef = useRef<ChatMessage[]>([]);
  messagesRef.current = messages;

  const handleSendChat = useCallback(
    async (rawText: string, action?: string, pinContext?: PinContext) => {
      const clean = rawText.trim();
      if (!clean && !action) return;
      if (busyRef.current) return;

      setViewTab("chat");
      const userMsg: ChatMessage = {
        id: makeMessageId("usr"),
        role: "user",
        kind: "text",
        text: clean || action || "",
        pinContext,
      };
      const loaderId = makeMessageId("ast");
      const loaderMsg: ChatMessage = {
        id: loaderId,
        role: "assistant",
        kind: "loading",
        text: "Analizando condiciones en Boletáculo...",
      };

      setMessages((prev) => [...prev, userMsg, loaderMsg]);
      setBusy(true);
      scrollToEndSoon();

      try {
        const targetZone = pinContext ? (pinContext.zoneId || activeZoneId) : (allZones ? "all" : activeZoneId);
        const resp = await sendRecolectorChat(apiBaseUrl, {
          message: clean,
          zone: targetZone,
          species,
          date,
          scenario,
          live,
          action,
          lon: pinContext?.lon,
          lat: pinContext?.lat,
          // A pin inquiry opens a new conversation: nothing to remember yet
          memory: pinContext
            ? undefined
            : [...messagesRef.current].reverse().find((m) => m.chatData?.memory)?.chatData?.memory,
        });
        if (resp.quota) {
          setStatus((prev) => (prev ? { ...prev, quota: resp.quota } : prev));
        }
        setMessages((prev) =>
          prev.map((m) =>
            m.id === loaderId
              ? {
                  id: loaderId,
                  role: "assistant",
                  kind: "text",
                  text: resp.reply || "",
                  chatData: resp,
                }
              : m
          )
        );
        // Keep the top legal/permit headline visible on long place answers instead of jumping past it
        if ((resp.reply || "").length <= 360) {
          scrollToEndSoon();
        }
      } catch (err: unknown) {
        const message = err instanceof Error ? err.message : "No se pudo conectar con Recolector+.";
        setMessages((prev) =>
          prev.map((m) =>
            m.id === loaderId
              ? {
                  id: loaderId,
                  role: "assistant",
                  kind: "error",
                  text: message,
                }
              : m
          )
        );
        scrollToEndSoon();
      } finally {
        setBusy(false);
      }
    },
    [activeZoneId, allZones, apiBaseUrl, date, live, scenario, scrollToEndSoon, species]
  );

  const handleDailyBrief = useCallback(async () => {
    if (busyRef.current) return;

    setViewTab("chat");
    const userMsg: ChatMessage = {
      id: makeMessageId("usr"),
      role: "user",
      kind: "text",
      text: `Informe del día · ${activeZoneLabel} (${date})`,
    };
    const loaderId = makeMessageId("brief");
    const loaderMsg: ChatMessage = {
      id: loaderId,
      role: "assistant",
      kind: "loading",
      text: "Calculando informe diario con datos de Boletáculo...",
    };

    setMessages((prev) => [...prev, userMsg, loaderMsg]);
    setBusy(true);
    scrollToEndSoon();

    try {
      const resp = await requestDailyBrief(apiBaseUrl, {
        zone: activeZoneId,
        species,
        date,
        scenario,
        live,
      });
      if (resp.quota) {
        setStatus((prev) => (prev ? { ...prev, quota: resp.quota } : prev));
      }
      setMessages((prev) =>
        prev.map((m) =>
          m.id === loaderId
            ? {
                id: loaderId,
                role: "assistant",
                kind: "brief",
                briefData: resp,
              }
            : m
        )
      );
      scrollToEndSoon();
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "No se pudo generar el informe diario.";
      setMessages((prev) =>
        prev.map((m) =>
          m.id === loaderId
            ? {
                id: loaderId,
                role: "assistant",
                kind: "error",
                text: message,
              }
            : m
        )
      );
      scrollToEndSoon();
    } finally {
      setBusy(false);
    }
  }, [activeZoneId, activeZoneLabel, apiBaseUrl, date, live, scenario, scrollToEndSoon, species]);

  const runVisionUpload = useCallback(
    async (asset: ImagePicker.ImagePickerAsset) => {
      if (busyRef.current) return;

      const stayInImages = !planTier.canUseRecolector;
      setViewTab(stayInImages ? "images" : "chat");
      const userMsg: ChatMessage = {
        id: makeMessageId("usr"),
        role: "user",
        kind: "text",
        text: "Foto enviada a Boletáculo Vision",
      };
      const loaderId = makeMessageId("vis");
      const loaderMsg: ChatMessage = {
        id: loaderId,
        role: "assistant",
        kind: "vision_loading",
        localImageUri: asset.uri,
      };

      if (!stayInImages) {
        setMessages((prev) => [...prev, userMsg, loaderMsg]);
      }
      setBusy(true);
      startVisionProgress();
      if (!stayInImages) scrollToEndSoon();

      try {
        const resp = await analyzeVisionPhoto(apiBaseUrl, {
          uri: asset.uri,
          fileName: asset.fileName || "campo.jpg",
          mimeType: asset.mimeType || "image/jpeg",
          zone: activeZoneId,
          species,
          date,
        });

        await finishVisionProgress();
        Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});

        if (stayInImages) {
          setSelectedImage({
            id: makeMessageId("img"),
            image_url: resp.image_url || asset.uri,
            uploaded_at: new Date().toISOString(),
            model_name: resp.model_name,
            model_version: resp.model_version,
            vision_backend: resp.vision_backend,
            top_candidates: resp.top_candidates || [],
            expert_summary: resp.expert_summary,
            safety_alert: resp.safety_alert,
            warning: resp.warning,
          });
        } else {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === loaderId
                ? {
                    id: loaderId,
                    role: "assistant",
                    kind: "vision",
                    visionData: resp,
                    localImageUri: asset.uri,
                  }
                : m
            )
          );
          scrollToEndSoon();
        }
        refreshVisionGallery();
        if (onAccountUpdated) {
          onAccountUpdated().catch(() => {});
        }
      } catch (err: unknown) {
        stopVisionTimer();
        const message = err instanceof Error ? err.message : "No se pudo analizar la fotografía.";
        if (stayInImages) {
          Alert.alert("Error de análisis", message);
        } else {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === loaderId
                ? {
                    id: loaderId,
                    role: "assistant",
                    kind: "error",
                    text: message,
                  }
                : m
            )
          );
          scrollToEndSoon();
        }
      } finally {
        setBusy(false);
      }
    },
    [
      activeZoneId,
      apiBaseUrl,
      date,
      finishVisionProgress,
      onAccountUpdated,
      planTier.canUseRecolector,
      refreshVisionGallery,
      scrollToEndSoon,
      species,
      startVisionProgress,
      stopVisionTimer,
    ]
  );

  const handlePickFromCamera = useCallback(async () => {
    setPhotoSheetOpen(false);
    try {
      const perm = await ImagePicker.requestCameraPermissionsAsync();
      if (!perm.granted) {
        Alert.alert(
          "Permiso de cámara requerido",
          "Activa el acceso a la cámara en los ajustes del dispositivo para fotografiar ejemplares en el monte."
        );
        return;
      }
      const result = await ImagePicker.launchCameraAsync({
        mediaTypes: ["images"],
        allowsEditing: false,
        quality: 0.85,
      });
      if (!result.canceled && result.assets && result.assets.length > 0) {
        await runVisionUpload(result.assets[0]);
      }
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "No se pudo abrir la cámara.";
      Alert.alert("Cámara no disponible", message);
    }
  }, [runVisionUpload]);

  const handlePickFromGallery = useCallback(async () => {
    setPhotoSheetOpen(false);
    try {
      const perm = await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (!perm.granted) {
        Alert.alert(
          "Permiso de galería requerido",
          "Activa el acceso a tus fotos para analizar imágenes con Boletáculo Vision."
        );
        return;
      }
      const result = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ["images"],
        allowsEditing: false,
        quality: 0.85,
      });
      if (!result.canceled && result.assets && result.assets.length > 0) {
        await runVisionUpload(result.assets[0]);
      }
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "No se pudo abrir la galería.";
      Alert.alert("Error de galería", message);
    }
  }, [runVisionUpload]);

  // Handle deep-linked prompts (e.g. from Map Inspector "Consultar coto en Recolector+")
  useEffect(() => {
    if (!pendingPrompt || !pendingPrompt.text.trim()) return;
    if (lastHandledPromptIdRef.current === pendingPrompt.id) return;
    lastHandledPromptIdRef.current = pendingPrompt.id;
    onConsumePendingPrompt?.();
    // Start a fresh conversation cleanly for the pin inquiry while preserving prior chats in history
    setActiveSessionId(makeMessageId("chat"));
    setMessages([]);
    handleSendChat(pendingPrompt.text, undefined, pendingPrompt.pin);
  }, [pendingPrompt, handleSendChat, onConsumePendingPrompt]);

  const handleSubmitComposer = useCallback(() => {
    const trimmed = inputText.trim();
    if (!trimmed || busy) return;
    setInputText("");
    handleSendChat(trimmed);
  }, [busy, handleSendChat, inputText]);

  const handleDeleteStoredImage = useCallback(
    (img: StoredVisionImage) => {
      Alert.alert(
        "Eliminar imagen",
        "¿Seguro que quieres eliminar esta captura de tu historial de Boletáculo Vision?",
        [
          { text: "Cancelar", style: "cancel" },
          {
            text: "Eliminar",
            style: "destructive",
            onPress: async () => {
              setDeletingImageId(img.id);
              try {
                await deleteVisionImage(apiBaseUrl, img.id);
                setVisionImages((prev) => prev.filter((it) => it.id !== img.id));
                setSelectedImage((curr) => (curr?.id === img.id ? null : curr));
                Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
                if (onAccountUpdated) {
                  await onAccountUpdated();
                }
              } catch (err: unknown) {
                const msg = err instanceof Error ? err.message : "No se pudo eliminar la imagen.";
                Alert.alert("Error", msg);
              } finally {
                setDeletingImageId(null);
              }
            },
          },
        ]
      );
    },
    [apiBaseUrl, onAccountUpdated]
  );

  const handleJumpAction = useCallback(
    (lon: number, lat: number, zoneId?: string, dateIso?: string) => {
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {});
      if (onJumpToPoint) {
        onJumpToPoint(lon, lat, zoneId, dateIso);
      }
    },
    [onJumpToPoint]
  );

  const renderVisionCandidates = (candidates: RecolectorVisionCandidate[]) => {
    const list = (candidates || []).slice(0, 3);
    if (list.length === 0) return null;

    return (
      <View style={styles.visionList}>
        {list.map((cand, idx) => {
          const pct = Math.max(0, Math.min(100, Number(cand.confidence_pct) || 0));
          const barColor = getCandidateBarColor(cand);
          const speciesLabel = getCandidateSpeciesLabel(cand);
          return (
            <View key={`${speciesLabel}-${idx}`} style={styles.visionRow}>
              <View style={styles.visionRowHead}>
                <View style={styles.visionRowTitleWrap}>
                  {isRiskyCandidate(cand) ? (
                    <Ionicons
                      name="warning-outline"
                      size={14}
                      color={LIGHT_THEME.danger}
                      style={{ marginRight: 4 }}
                    />
                  ) : null}
                  <Text style={styles.visionSpeciesName} numberOfLines={1}>
                    {speciesLabel}
                  </Text>
                  {cand.common_name ? (
                    <Text style={styles.visionCommonName} numberOfLines={1}>
                      {" "}
                      · {cand.common_name}
                    </Text>
                  ) : null}
                </View>
                <Text
                  style={[
                    styles.visionPctText,
                    isRiskyCandidate(cand) && { color: LIGHT_THEME.danger },
                  ]}
                >
                  {pct.toFixed(1)}%
                </Text>
              </View>
              <View style={styles.visionBarTrack}>
                <View
                  style={[
                    styles.visionBarFill,
                    { width: `${pct}%`, backgroundColor: barColor },
                  ]}
                />
              </View>
            </View>
          );
        })}
      </View>
    );
  };

  /** «Sacar el permiso para el sábado»: los de días pasados, en una conversación vieja, ya no salen */
  const renderPermitPlans = (plans?: PermitPlan[]) => {
    const pending = (plans || []).filter((plan) => plan.date >= getTodayIso());
    if (!onGetPermit || !pending.length) return null;
    return (
      <View style={styles.permitPlans}>
        {pending.map((plan) => (
          <TouchableOpacity
            key={plan.url}
            style={styles.permitPlanBtn}
            onPress={() => onGetPermit(plan)}
            activeOpacity={0.82}
            accessibilityRole="button"
          >
            <Text style={styles.permitPlanText}>
              {plan.button}
              {pending.length > 1 ? ` · ${plan.coto}` : ""}
            </Text>
          </TouchableOpacity>
        ))}
        <Text style={styles.permitPlanNote}>Te ayudo a rellenarlo. Lo revisas y lo pagas tú, en su web oficial.</Text>
      </View>
    );
  };

  const renderSpotSection = (payload: {
    recommended_spot?: RecolectorMapAction | null;
    recommended_point?: RecolectorMapAction | null;
    map_actions?: RecolectorMapAction[];
    studio_url?: string;
  }) => {
    const jump = extractJumpPoint(payload);
    if (!jump) return null;
    const spot = jump.spot;
    const alternatives = (payload.map_actions || []).slice(1, 3);
    const pa = spot?.permit_access;

    let permitStyle = styles.permitPillOk;
    let permitTextStyle = styles.permitTextOk;
    if (pa) {
      if (pa.status === "prohibited") {
        permitStyle = styles.permitPillDanger;
        permitTextStyle = styles.permitTextDanger;
      } else if (pa.can_access === false) {
        permitStyle = styles.permitPillWarn;
        permitTextStyle = styles.permitTextWarn;
      }
    }

    return (
      <View style={styles.spotBlock}>
        <View style={styles.spotCard}>
          <View style={styles.spotHeaderRow}>
            <Ionicons name="location" size={14} color={LIGHT_THEME.moss} />
            <Text style={styles.spotKicker}>UBICACIÓN RECOMENDADA</Text>
          </View>

          {spot?.zone_name ? (
            <Text style={styles.spotTitle}>
              {spot.zone_name}
              {spot.elev_m != null ? ` · ${Math.round(spot.elev_m)} m` : ""}
              {spot.suitability_pct != null
                ? ` (${Math.round(spot.suitability_pct)}%)`
                : ""}
            </Text>
          ) : null}

          <Text style={styles.spotMeta}>
            {jump.lat.toFixed(4)}° N, {jump.lon.toFixed(4)}° E
            {spot?.host_label ? ` · ${spot.host_label}` : ""}
          </Text>

          {pa?.label_es ? (
            <View style={[styles.permitPill, permitStyle]}>
              <Ionicons
                name={
                  pa.status === "prohibited"
                    ? "close-circle-outline"
                    : pa.can_access === false
                    ? "alert-circle-outline"
                    : "shield-checkmark-outline"
                }
                size={13}
                color={permitTextStyle.color}
              />
              <Text style={[styles.permitPillText, permitTextStyle]}>{pa.label_es}</Text>
            </View>
          ) : null}

          {onJumpToPoint ? (
            <TouchableOpacity
              style={styles.jumpBtn}
              onPress={() => handleJumpAction(jump.lon, jump.lat, jump.zoneId, jump.date || spot?.date)}
              activeOpacity={0.82}
            >
              <Ionicons name="navigate-outline" size={16} color={LIGHT_THEME.onAccent} />
              <Text style={styles.jumpBtnText}>Ver punto en mapa 3D</Text>
              <Ionicons name="arrow-forward" size={15} color={LIGHT_THEME.onAccent} />
            </TouchableOpacity>
          ) : null}
        </View>

        {alternatives.length > 0 && onJumpToPoint ? (
          <View style={styles.altRow}>
            {alternatives.map((alt, i) => (
              <TouchableOpacity
                key={`alt-${i}-${alt.lon}-${alt.lat}`}
                style={styles.altChip}
                onPress={() => handleJumpAction(alt.lon, alt.lat, alt.zone_id, alt.date)}
                activeOpacity={0.8}
              >
                <Ionicons name="pin-outline" size={13} color={LIGHT_THEME.moss} />
                <Text style={styles.altChipText} numberOfLines={1}>
                  Alt. #{alt.rank ?? i + 2}: {alt.zone_name || "Sector"}
                  {alt.suitability_pct != null ? ` · ${Math.round(alt.suitability_pct)}%` : ""}
                </Text>
              </TouchableOpacity>
            ))}
          </View>
        ) : null}
      </View>
    );
  };

  const renderMessage = (msg: ChatMessage) => {
    if (msg.role === "user") {
      return (
        <View key={msg.id} style={styles.userBubble}>
          <Text style={styles.userMsgText}>{msg.text}</Text>
          {msg.pinContext ? (
            <TouchableOpacity
              style={styles.userPinChip}
              onPress={() => {
                Haptics.selectionAsync().catch(() => {});
                onJumpToPoint?.(
                  msg.pinContext!.lon,
                  msg.pinContext!.lat,
                  msg.pinContext!.zoneId
                );
              }}
              activeOpacity={0.8}
            >
              <Ionicons name="location-outline" size={13} color={LIGHT_THEME.onAccent} />
              <Text style={styles.userPinChipText} numberOfLines={1}>
                {msg.pinContext.label ? `${msg.pinContext.label} · ` : ""}
                {msg.pinContext.lat.toFixed(4)}° N, {msg.pinContext.lon.toFixed(4)}° E
              </Text>
              <Text style={styles.userPinChipAction}>Ver en Studio</Text>
              <Ionicons name="chevron-forward" size={12} color={LIGHT_THEME.onAccent} />
            </TouchableOpacity>
          ) : null}
        </View>
      );
    }

    if (msg.kind === "loading") {
      return (
        <View key={msg.id} style={styles.assistantBubble}>
          <View style={styles.loadingRow}>
            <ActivityIndicator size="small" color={LIGHT_THEME.moss} />
            <Text style={styles.loadingText}>{msg.text || "Analizando..."}</Text>
          </View>
        </View>
      );
    }

    if (msg.kind === "vision_loading") {
      const animatedWidth = visionProgressAnim.interpolate({
        inputRange: [0, 1],
        outputRange: ["5%", "100%"],
      });
      return (
        <View key={msg.id} style={styles.assistantBubble}>
          {msg.localImageUri ? (
            <Image
              source={{ uri: msg.localImageUri }}
              style={styles.visionChatThumb}
              resizeMode="cover"
            />
          ) : null}
          <View style={styles.progressWrap}>
            <View style={styles.progressHead}>
              <View style={styles.progressTitleRow}>
                <Ionicons name="scan-outline" size={15} color={LIGHT_THEME.moss} />
                <Text style={styles.progressTitle}>Analizando con Boletáculo Vision...</Text>
              </View>
              <Text style={styles.progressPct}>{visionPct}%</Text>
            </View>
            <View style={styles.progressTrack}>
              <Animated.View style={[styles.progressFill, { width: animatedWidth }]} />
            </View>
            <Text style={styles.progressStage}>{visionStage}</Text>
          </View>
        </View>
      );
    }

    if (msg.kind === "error") {
      return (
        <View key={msg.id} style={[styles.assistantBubble, styles.errorBubble]}>
          <View style={styles.errorRow}>
            <Ionicons name="alert-circle-outline" size={17} color={LIGHT_THEME.danger} />
            <Text style={styles.errorText}>{msg.text}</Text>
          </View>
        </View>
      );
    }

    if (msg.kind === "brief" && msg.briefData) {
      const b = msg.briefData;
      const m = b.metrics || {};
      const s = b.sections || {};
      return (
        <View key={msg.id} style={styles.assistantBubble}>
          <View style={styles.briefHeader}>
            <Text style={styles.briefTitle}>{b.title || "Informe diario Recolector+"}</Text>
            {b.verdict_label ? (
              <View style={styles.verdictPill}>
                <Text style={styles.verdictPillText}>{b.verdict_label}</Text>
              </View>
            ) : null}
          </View>

          <View style={styles.kpiGrid}>
            <View style={styles.kpiBox}>
              <Text style={styles.kpiValue}>{Math.round(Number(m.max_suitability_pct || 0))}%</Text>
              <Text style={styles.kpiLabel}>Máx. legal</Text>
            </View>
            <View style={styles.kpiBox}>
              <Text style={styles.kpiValue}>
                {Math.round(Number(m.optimal_harvestable_ha || 0))} ha
              </Text>
              <Text style={styles.kpiLabel}>Óptimas</Text>
            </View>
            <View style={styles.kpiBox}>
              <Text style={styles.kpiValue}>{Math.round(Number(m.rain_25d_mm || 0))} mm</Text>
              <Text style={styles.kpiLabel}>Lluvia 25d</Text>
            </View>
            <View style={styles.kpiBox}>
              <Text style={styles.kpiValue}>{Number(m.soil_temp_c || 0).toFixed(1)}°C</Text>
              <Text style={styles.kpiLabel}>Tª suelo</Text>
            </View>
          </View>

          <View style={styles.briefSections}>
            {s.estado_brotacion ? (
              <Text style={styles.briefSectionText}>
                <Text style={styles.assistantBold}>Cómo está: </Text>
                {s.estado_brotacion}
              </Text>
            ) : null}
            {s.meteo_y_suelo ? (
              <Text style={styles.briefSectionText}>
                <Text style={styles.assistantBold}>Lluvia y suelo: </Text>
                {s.meteo_y_suelo}
              </Text>
            ) : null}
            {s.ventana_dias ? (
              <Text style={styles.briefSectionText}>
                <Text style={styles.assistantBold}>Próximos días: </Text>
                {s.ventana_dias}
              </Text>
            ) : null}
            {s.normativa_cotos ? (
              <Text style={styles.briefSectionText}>
                <Text style={styles.assistantBold}>Normativa: </Text>
                {s.normativa_cotos}
              </Text>
            ) : null}
            {s.estrategia_campo ? (
              <Text style={styles.briefSectionText}>
                <Text style={styles.assistantBold}>Estrategia: </Text>
                {s.estrategia_campo}
              </Text>
            ) : null}
          </View>

          {renderSpotSection(b)}

          <View style={styles.metaTagsRow}>
            <View style={styles.metaTag}>
              <Text style={styles.metaTagText}>
                {b.cached ? "Caché · 0 cuota" : "Recién generado"}
              </Text>
            </View>
            {b.species_name ? (
              <View style={styles.metaTag}>
                <Text style={styles.metaTagText}>{b.species_name}</Text>
              </View>
            ) : null}
          </View>
        </View>
      );
    }

    if (msg.kind === "vision" && msg.visionData) {
      const v = msg.visionData;
      const previewUri = msg.localImageUri || resolveApiMediaUrl(apiBaseUrl, v.image_url);
      const isRemotePreview = !msg.localImageUri && Boolean(previewUri);
      const modelLabel = formatModelLabel(v.model_name, v.model_version, v.vision_backend);

      return (
        <View key={msg.id} style={styles.assistantBubble}>
          {previewUri ? (
            <Image
              source={{
                uri: previewUri,
                headers: isRemotePreview ? authImageHeaders : undefined,
              }}
              style={styles.visionChatThumb}
              resizeMode="cover"
            />
          ) : null}

          <View style={styles.visionAlertBanner}>
            <Ionicons name="warning-outline" size={15} color={LIGHT_THEME.danger} />
            <Text style={styles.visionAlertText}>{v.warning || v.safety_notice}</Text>
          </View>

          <View style={styles.visionHeadRow}>
            <Ionicons name="eye-outline" size={16} color={LIGHT_THEME.moss} />
            <Text style={styles.visionHeadTitle}>
              {v.abstained ? "Ninguna especie destaca lo suficiente" : "Las tres especies más parecidas"}
            </Text>
          </View>

          {renderVisionCandidates(v.top_candidates || [])}

          {v.expert_summary ? (
            <Text style={styles.visionSummaryText}>{v.expert_summary}</Text>
          ) : null}

          <View style={styles.metaTagsRow}>
            <View style={styles.metaTag}>
              <Ionicons name="layers-outline" size={11} color={LIGHT_THEME.moss} />
              <Text style={styles.metaTagText}>{modelLabel}</Text>
            </View>
            <View style={styles.metaTag}>
              <Text style={styles.metaTagText}>0 cuota chat</Text>
            </View>
          </View>
        </View>
      );
    }

    const chat = msg.chatData;
    const isGreeting = chat?.intent === "greeting";
    return (
      <View key={msg.id} style={styles.assistantBubble}>
        <FormattedMarkdown text={msg.text || chat?.reply || ""} />
        {!isGreeting && chat ? renderSpotSection(chat) : null}
        {chat ? renderPermitPlans(chat.permit_plans) : null}
      </View>
    );
  };

  const renderWelcomeBanner = () => (
    <View style={styles.welcomeWrap}>
      <Text style={styles.welcomeGreeting}>
        {firstName ? `Hola, ${firstName}` : "Hola"}
      </Text>
      <Text style={styles.welcomeSub}>¿Qué salida preparamos hoy?</Text>

      <TouchableOpacity
        style={styles.contextChip}
        onPress={() => {
          setAllZones((prev) => !prev);
          Haptics.selectionAsync().catch(() => {});
        }}
        activeOpacity={0.8}
        accessibilityLabel="Cambiar entre comarca activa y todas las comarcas"
      >
        <View style={styles.contextDot} />
        <Text style={styles.contextChipText} numberOfLines={1}>
          {allZones ? "Todas las comarcas" : activeZoneLabel} · {date} · {formatSpeciesShortName(species)}
        </Text>
        <Ionicons
          name={allZones ? "globe-outline" : "swap-horizontal-outline"}
          size={13}
          color={LIGHT_THEME.mossDark}
          style={{ marginLeft: 4 }}
        />
      </TouchableOpacity>

      <View style={styles.quickGrid}>
        <TouchableOpacity
          style={[styles.quickCard, styles.quickCardFeatured]}
          onPress={() => handleSendChat("¿Cuál es la mejor ubicación hoy?", "best_location")}
          disabled={busy}
          activeOpacity={0.82}
        >
          <View style={styles.quickIconWrap}>
            <Ionicons name="location-outline" size={19} color={LIGHT_THEME.moss} />
          </View>
          <Text style={styles.quickCardTitle}>Mejor ubicación hoy</Text>
          <Text style={styles.quickCardDesc}>
            Sector legal con mayor potencial, listo para saltar al mapa 3D.
          </Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={styles.quickCard}
          onPress={handleDailyBrief}
          disabled={busy}
          activeOpacity={0.82}
        >
          <View style={styles.quickIconWrap}>
            <Ionicons name="calendar-outline" size={19} color={LIGHT_THEME.moss} />
          </View>
          <Text style={styles.quickCardTitle}>Informe del día</Text>
          <Text style={styles.quickCardDesc}>
            Cómo está el monte, la lluvia, el suelo y los próximos días.
          </Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={styles.quickCard}
          onPress={() => handleSendChat("Normativa y permisos", "permits_rules")}
          disabled={busy}
          activeOpacity={0.82}
        >
          <View style={styles.quickIconWrap}>
            <Ionicons name="shield-checkmark-outline" size={19} color={LIGHT_THEME.moss} />
          </View>
          <Text style={styles.quickCardTitle}>Normativa y permisos</Text>
          <Text style={styles.quickCardDesc}>
            Pases municipales, cupos vigentes y zonas con restricción.
          </Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.quickCard, styles.quickCardVision, !visionAvailable && { opacity: 0.68 }]}
          onPress={() => setPhotoSheetOpen(true)}
          disabled={busy}
          activeOpacity={0.82}
        >
          <View style={[styles.quickIconWrap, styles.quickIconVision]}>
            <Ionicons name="camera-outline" size={19} color={LIGHT_THEME.chestnut} />
          </View>
          <Text style={styles.quickCardTitle}>Identificar foto</Text>
          <Text style={styles.quickCardDesc}>
            {visionAvailable
              ? "Cámara o galería con Top-3 orientativo de Boletáculo Vision."
              : "Servicio Vision no disponible ahora mismo. Inténtalo más tarde."}
          </Text>
        </TouchableOpacity>
      </View>
    </View>
  );

  const renderImagesGallery = () => (
    <ScrollView
      style={styles.galleryScroll}
      contentContainerStyle={styles.galleryContent}
      refreshControl={
        <RefreshControl
          refreshing={refreshingImages}
          onRefresh={() => refreshVisionGallery(true)}
          tintColor={LIGHT_THEME.moss}
        />
      }
    >
      <View style={styles.galleryTopBar}>
        <View style={styles.galleryTitleWrap}>
          <Text style={styles.galleryTitle}>Historial de Boletáculo Vision</Text>
          <Text style={styles.gallerySubtitle}>
            Toca cualquier captura para ver el Top-3 y los detalles del modelo.
          </Text>
        </View>
        <TouchableOpacity
          style={styles.galleryAddBtn}
          onPress={() => setPhotoSheetOpen(true)}
          disabled={busy}
          activeOpacity={0.82}
        >
          <Ionicons name="camera-outline" size={16} color={LIGHT_THEME.moss} />
          <Text style={styles.galleryAddText}>Analizar</Text>
        </TouchableOpacity>
      </View>

      {busy ? (
        <View style={styles.galleryProgressCard}>
          <View style={styles.progressHead}>
            <View style={styles.progressTitleRow}>
              <Ionicons name="scan-outline" size={15} color={LIGHT_THEME.moss} />
              <Text style={styles.progressTitle}>Analizando con Boletáculo Vision...</Text>
            </View>
            <Text style={styles.progressPct}>{visionPct}%</Text>
          </View>
          <View style={styles.progressTrack}>
            <Animated.View
              style={[
                styles.progressFill,
                {
                  width: visionProgressAnim.interpolate({
                    inputRange: [0, 1],
                    outputRange: ["5%", "100%"],
                  }),
                },
              ]}
            />
          </View>
          <Text style={styles.progressStage}>{visionStage}</Text>
        </View>
      ) : null}

      {loadingImages && visionImages.length === 0 ? (
        <View style={styles.galleryEmptyCard}>
          <ActivityIndicator size="small" color={LIGHT_THEME.moss} />
          <Text style={styles.galleryEmptySub}>Cargando imágenes...</Text>
        </View>
      ) : visionImages.length === 0 ? (
        <View style={styles.galleryEmptyCard}>
          <Ionicons name="images-outline" size={32} color={LIGHT_THEME.muted} />
          <Text style={styles.galleryEmptyTitle}>Aún no has analizado fotos</Text>
          <Text style={styles.galleryEmptySub}>
            Haz una foto en el monte o elige una de tu galería para guardarla aquí junto con su
            diagnóstico orientativo Top-3.
          </Text>
          <TouchableOpacity
            style={styles.galleryEmptyCta}
            onPress={() => setPhotoSheetOpen(true)}
            activeOpacity={0.82}
          >
            <Ionicons name="camera-outline" size={16} color={LIGHT_THEME.onAccent} />
            <Text style={styles.galleryEmptyCtaText}>Identificar primera foto</Text>
          </TouchableOpacity>
        </View>
      ) : (
        <View style={styles.galleryGrid}>
          {visionImages.map((img) => {
            const thumbUrl = resolveApiMediaUrl(apiBaseUrl, img.image_url);
            const top1 = img.top_candidates && img.top_candidates[0];
            const topLabel = top1 ? getCandidateSpeciesLabel(top1) : "Sin clasificar";
            const topPct =
              top1 != null
                ? Number(top1.confidence_pct || 0)
                : Number(img.reliability_pct || 0);
            const dateStr = formatImageDate(img.uploaded_at || img.created_at);

            return (
              <TouchableOpacity
                key={img.id}
                style={styles.galleryCard}
                onPress={() => setSelectedImage(img)}
                activeOpacity={0.82}
              >
                <View style={styles.galleryThumbWrap}>
                  {thumbUrl ? (
                    <Image
                      source={{ uri: thumbUrl, headers: authImageHeaders }}
                      style={styles.galleryThumb}
                      resizeMode="cover"
                    />
                  ) : (
                    <View style={styles.galleryThumbFallback}>
                      <Ionicons name="image-outline" size={26} color={LIGHT_THEME.muted} />
                    </View>
                  )}
                  <View
                    style={[
                      styles.galleryPctBadge,
                      isRiskyCandidate(top1) && {
                        backgroundColor: LIGHT_THEME.danger,
                        borderColor: LIGHT_THEME.danger,
                      },
                    ]}
                  >
                    <Text style={styles.galleryPctText}>{topPct.toFixed(0)}%</Text>
                  </View>
                </View>

                <View style={styles.galleryCardBody}>
                  <Text style={styles.gallerySpeciesText} numberOfLines={1}>
                    {topLabel}
                  </Text>
                  <Text style={styles.galleryMetaText} numberOfLines={1}>
                    {dateStr || "Reciente"}
                  </Text>
                </View>
              </TouchableOpacity>
            );
          })}
        </View>
      )}
    </ScrollView>
  );

  const renderFreeChatGate = () => (
    <ScrollView
      style={styles.root}
      contentContainerStyle={styles.freeGateContent}
      showsVerticalScrollIndicator={false}
    >
      <View style={styles.freeGateCard}>
        <View style={styles.freeGateIconCircle}>
          <BoletusTabIcon size={28} color={LIGHT_THEME.moss} filled />
        </View>
        <View style={styles.freeGateBadge}>
          <Text style={styles.freeGateBadgeText}>Plan actual: Gratis (Explorer)</Text>
        </View>
        <Text style={styles.freeGateTitle}>Chat de Recolector+ en Pro</Text>
        <Text style={styles.freeGateSub}>
          El chat conversacional con el agente micológico está incluido a partir del plan Pro
          Recolector. En tu plan Gratis puedes seguir enviando fotos desde la pestaña Imágenes.
        </Text>

        <View style={styles.freeGatePerks}>
          {[
            "50 consultas/mes sobre sectores óptimos, cotos, permisos y clima",
            "Informes diarios completos y recomendación directa al mapa 3D",
            "Descarga de mapas offline con predicción +10 días sin cobertura",
          ].map((perk) => (
            <View key={perk} style={styles.freeGatePerkRow}>
              <Ionicons name="checkmark-circle" size={16} color={LIGHT_THEME.moss} />
              <Text style={styles.freeGatePerkText}>{perk}</Text>
            </View>
          ))}
        </View>

        <TouchableOpacity
          style={styles.freeGateCta}
          onPress={() => {
            Haptics.selectionAsync().catch(() => {});
            onOpenPlans?.();
          }}
          activeOpacity={0.85}
        >
          <Text style={styles.freeGateCtaText}>Activar Pro Recolector</Text>
          <Ionicons name="arrow-forward" size={16} color={LIGHT_THEME.onAccent} />
        </TouchableOpacity>

        <TouchableOpacity
          style={styles.freeGateSecondaryCta}
          onPress={() => {
            Haptics.selectionAsync().catch(() => {});
            setViewTab("images");
          }}
          activeOpacity={0.82}
        >
          <Ionicons name="camera-outline" size={16} color={LIGHT_THEME.mossDark} />
          <Text style={styles.freeGateSecondaryText}>Analizar imagen</Text>
        </TouchableOpacity>
      </View>
    </ScrollView>
  );

  return (
    <KeyboardAvoidingView
      style={styles.root}
      behavior={Platform.OS === "ios" ? "padding" : "height"}
      keyboardVerticalOffset={Platform.OS === "ios" ? insets.top + 52 : 0}
    >
      {/* Top Editorial Header */}
      <View style={styles.header}>
        <View style={styles.headerLeft}>
          <View style={styles.headerToggle}>
            <TouchableOpacity
              style={[styles.toggleBtn, viewTab === "chat" && styles.toggleBtnActive]}
              onPress={() => setViewTab("chat")}
              activeOpacity={0.8}
            >
              <Ionicons
                name={planTier.canUseRecolector ? "chatbubble-ellipses-outline" : "lock-closed-outline"}
                size={14}
                color={viewTab === "chat" ? LIGHT_THEME.mossDark : LIGHT_THEME.muted}
              />
              <Text
                style={[styles.toggleText, viewTab === "chat" && styles.toggleTextActive]}
              >
                Chat
              </Text>
            </TouchableOpacity>

            <TouchableOpacity
              style={[styles.toggleBtn, viewTab === "images" && styles.toggleBtnActive]}
              onPress={() => setViewTab("images")}
              activeOpacity={0.8}
            >
              <Ionicons
                name="images-outline"
                size={14}
                color={viewTab === "images" ? LIGHT_THEME.mossDark : LIGHT_THEME.muted}
              />
              <Text
                style={[styles.toggleText, viewTab === "images" && styles.toggleTextActive]}
              >
                Imágenes{visionImages.length > 0 ? ` (${visionImages.length})` : ""}
              </Text>
            </TouchableOpacity>
          </View>
        </View>

        {planTier.canUseRecolector ? (
          <View style={styles.headerActions}>
            <TouchableOpacity
              style={styles.historyBtn}
              onPress={() => setHistoryOpen(true)}
              activeOpacity={0.8}
              accessibilityLabel="Chats pasados"
            >
              <Ionicons name="time-outline" size={16} color={LIGHT_THEME.textSoft} />
              {savedSessions.length > 0 ? (
                <Text style={styles.historyBtnCount}>{savedSessions.length}</Text>
              ) : null}
            </TouchableOpacity>

            <TouchableOpacity
              style={[styles.newBtn, busy && { opacity: 0.5 }]}
              onPress={handleResetConversation}
              disabled={busy}
              activeOpacity={0.8}
            >
              <Ionicons name="add-outline" size={16} color={LIGHT_THEME.text} />
              <Text style={styles.newBtnText}>Nueva</Text>
            </TouchableOpacity>
          </View>
        ) : (
          <TouchableOpacity
            style={styles.newBtn}
            onPress={() => setPhotoSheetOpen(true)}
            disabled={busy}
            activeOpacity={0.8}
          >
            <Ionicons name="camera-outline" size={15} color={LIGHT_THEME.mossDark} />
            <Text style={styles.newBtnText}>Foto</Text>
          </TouchableOpacity>
        )}
      </View>

      {viewTab === "images" ? (
        renderImagesGallery()
      ) : !planTier.canUseRecolector ? (
        renderFreeChatGate()
      ) : (
        <>
          <ScrollView
            ref={scrollRef}
            style={styles.threadScroll}
            contentContainerStyle={[
              styles.threadContent,
              messages.length === 0 && styles.threadContentEmpty,
            ]}
            keyboardShouldPersistTaps="handled"
          >
            {messages.length === 0
              ? renderWelcomeBanner()
              : messages.map((msg) => renderMessage(msg))}
          </ScrollView>

          {/* Bottom Composer */}
          <View style={styles.composerWrap}>
            <View style={styles.composerRow}>
              <TouchableOpacity
                style={[styles.cameraBtn, (busy || !visionAvailable) && { opacity: 0.5 }]}
                onPress={() => setPhotoSheetOpen(true)}
                disabled={busy}
                activeOpacity={0.8}
                accessibilityLabel={
                  visionAvailable
                    ? "Analizar foto con Boletáculo Vision"
                    : "Boletáculo Vision no disponible ahora mismo"
                }
              >
                <Ionicons name="camera-outline" size={20} color={LIGHT_THEME.moss} />
              </TouchableOpacity>

              <TextInput
                style={styles.textInput}
                value={inputText}
                onChangeText={setInputText}
                onFocus={scrollToEndSoon}
                placeholder="Pregunta por cotos, clima..."
                placeholderTextColor={LIGHT_THEME.muted}
                multiline
                maxLength={600}
                editable={!busy}
                returnKeyType="send"
                blurOnSubmit={false}
              />

              <TouchableOpacity
                style={[
                  styles.sendBtn,
                  (!inputText.trim() || busy) && styles.sendBtnDisabled,
                ]}
                onPress={handleSubmitComposer}
                disabled={!inputText.trim() || busy}
                activeOpacity={0.82}
                accessibilityLabel="Enviar consulta"
              >
                {busy ? (
                  <ActivityIndicator size="small" color={LIGHT_THEME.onAccent} />
                ) : (
                  <Ionicons name="send" size={17} color={LIGHT_THEME.onAccent} />
                )}
              </TouchableOpacity>
            </View>

            {/* Compact left-aligned safety disclaimer below input bar */}
            <Text style={styles.safetyFooter}>
              Orientativo: no certifica comestibilidad ni sustituye a un micólogo.
            </Text>
          </View>
        </>
      )}

      {/* Camera / Gallery Action Sheet Modal */}
      <Modal
        visible={photoSheetOpen}
        transparent
        animationType="fade"
        onRequestClose={() => setPhotoSheetOpen(false)}
      >
        <TouchableOpacity
          style={styles.modalBackdrop}
          activeOpacity={1}
          onPress={() => setPhotoSheetOpen(false)}
        >
          <View style={styles.sheetCard} onStartShouldSetResponder={() => true}>
            <View style={styles.sheetHeader}>
              <View style={styles.sheetTitleRow}>
                <Ionicons name="eye-outline" size={18} color={LIGHT_THEME.moss} />
                <Text style={styles.sheetTitle}>Boletáculo Vision</Text>
              </View>
              <TouchableOpacity
                onPress={() => setPhotoSheetOpen(false)}
                style={styles.modalCloseBtn}
              >
                <Ionicons name="close" size={20} color={LIGHT_THEME.textSoft} />
              </TouchableOpacity>
            </View>
            <Text style={styles.sheetSub}>
              Captura un ejemplar en el monte o selecciona una foto existente para obtener el
              Top-3 orientativo.
            </Text>

            {!visionAvailable ? (
              <View style={[styles.visionAlertBanner, { marginBottom: 12 }]}>
                <Ionicons name="cloud-offline-outline" size={15} color={LIGHT_THEME.danger} />
                <Text style={styles.visionAlertText}>
                  La identificación por foto no está disponible ahora mismo. Nunca inventamos
                  especies sin el modelo activo; inténtalo más tarde.
                </Text>
              </View>
            ) : null}

            <View style={styles.sheetActions}>
              <TouchableOpacity
                style={[styles.sheetPrimaryOption, !visionAvailable && { opacity: 0.45 }]}
                onPress={handlePickFromCamera}
                disabled={!visionAvailable}
                activeOpacity={0.82}
              >
                <View style={styles.sheetOptionIcon}>
                  <Ionicons name="camera-outline" size={21} color={LIGHT_THEME.moss} />
                </View>
                <View style={styles.sheetOptionCopy}>
                  <Text style={styles.sheetOptionTitle}>Hacer foto</Text>
                  <Text style={styles.sheetOptionDesc}>
                    Abrir cámara nativa y analizar al instante
                  </Text>
                </View>
                <Ionicons name="chevron-forward" size={18} color={LIGHT_THEME.muted} />
              </TouchableOpacity>

              <TouchableOpacity
                style={[styles.sheetOption, !visionAvailable && { opacity: 0.45 }]}
                onPress={handlePickFromGallery}
                disabled={!visionAvailable}
                activeOpacity={0.82}
              >
                <View style={styles.sheetOptionIcon}>
                  <Ionicons name="image-outline" size={21} color={LIGHT_THEME.text} />
                </View>
                <View style={styles.sheetOptionCopy}>
                  <Text style={styles.sheetOptionTitle}>Galería</Text>
                  <Text style={styles.sheetOptionDesc}>
                    Elegir una imagen guardada en tu dispositivo
                  </Text>
                </View>
                <Ionicons name="chevron-forward" size={18} color={LIGHT_THEME.muted} />
              </TouchableOpacity>
            </View>
          </View>
        </TouchableOpacity>
      </Modal>

      {/* Vision Image Detail Modal (static dim backdrop + sliding sheet) */}
      <BottomSheetModal
        visible={selectedImage != null}
        onClose={() => setSelectedImage(null)}
        sheetStyle={styles.detailCard}
        header={
          <View style={styles.detailHeader}>
            <View style={styles.detailTitleRow}>
              <Ionicons name="eye-outline" size={18} color={LIGHT_THEME.moss} />
              <Text style={styles.detailTitle}>Diagnóstico Boletáculo Vision</Text>
            </View>
            <TouchableOpacity
              style={styles.modalCloseBtn}
              onPress={() => setSelectedImage(null)}
            >
              <Ionicons name="close" size={20} color={LIGHT_THEME.text} />
            </TouchableOpacity>
          </View>
        }
      >

        {selectedImage ? (
          <ScrollView
            style={styles.detailScroll}
            contentContainerStyle={styles.detailScrollContent}
          >
            {resolveApiMediaUrl(apiBaseUrl, selectedImage.image_url) ? (
              <Image
                source={{
                  uri: resolveApiMediaUrl(apiBaseUrl, selectedImage.image_url) || "",
                  headers: authImageHeaders,
                }}
                style={styles.detailPhoto}
                resizeMode="cover"
              />
            ) : null}

            <View style={styles.detailMetaRow}>
              <View style={styles.metaTag}>
                <Ionicons name="layers-outline" size={12} color={LIGHT_THEME.moss} />
                <Text style={styles.metaTagText}>
                  {formatModelLabel(
                    selectedImage.model_name,
                    selectedImage.model_version,
                        selectedImage.vision_backend
                      )}
                    </Text>
                  </View>
                  {formatImageDate(selectedImage.uploaded_at || selectedImage.created_at) ? (
                    <View style={styles.metaTag}>
                      <Ionicons name="calendar-outline" size={12} color={LIGHT_THEME.muted} />
                      <Text style={styles.metaTagText}>
                        {formatImageDate(
                          selectedImage.uploaded_at || selectedImage.created_at
                        )}
                      </Text>
                    </View>
                  ) : null}
                </View>

                <View style={styles.visionAlertBanner}>
                  <Ionicons name="warning-outline" size={15} color={LIGHT_THEME.danger} />
                  <Text style={styles.visionAlertText}>
                    {selectedImage.warning || VISION_DEFAULT_WARNING_ES}
                  </Text>
                </View>

                <Text style={styles.detailSectionLabel}>Predicciones Top-3</Text>
                {renderVisionCandidates(selectedImage.top_candidates || [])}

                {selectedImage.expert_summary ? (
                  <Text style={styles.detailSummary}>{selectedImage.expert_summary}</Text>
                ) : null}

                <TouchableOpacity
                  style={[
                    styles.detailDeleteBtn,
                    deletingImageId === selectedImage.id && { opacity: 0.6 },
                  ]}
                  onPress={() => handleDeleteStoredImage(selectedImage)}
                  disabled={deletingImageId === selectedImage.id}
                  activeOpacity={0.82}
                >
                  {deletingImageId === selectedImage.id ? (
                    <ActivityIndicator size="small" color={LIGHT_THEME.danger} />
                  ) : (
                    <>
                      <Ionicons name="trash-outline" size={16} color={LIGHT_THEME.danger} />
                      <Text style={styles.detailDeleteText}>Eliminar imagen</Text>
                    </>
                  )}
                </TouchableOpacity>
              </ScrollView>
            ) : null}
      </BottomSheetModal>

      {/* Past Conversations History Sheet */}
      <BottomSheetModal
        visible={historyOpen}
        onClose={() => setHistoryOpen(false)}
        sheetStyle={styles.historySheet}
        header={
          <View style={styles.detailHeader}>
            <View style={styles.detailTitleRow}>
              <Ionicons name="time-outline" size={18} color={LIGHT_THEME.moss} />
              <Text style={styles.detailTitle}>Chats pasados</Text>
            </View>
            <TouchableOpacity
              style={styles.modalCloseBtn}
              onPress={() => setHistoryOpen(false)}
            >
              <Ionicons name="close" size={20} color={LIGHT_THEME.text} />
            </TouchableOpacity>
          </View>
        }
      >
        {savedSessions.length === 0 ? (
          <View style={styles.historyEmptyBox}>
            <Ionicons name="chatbubbles-outline" size={28} color={LIGHT_THEME.muted} />
            <Text style={styles.historyEmptyTitle}>Aún no tienes chats guardados</Text>
            <Text style={styles.historyEmptySub}>
              Tus consultas y análisis anteriores aparecerán aquí automáticamente.
            </Text>
          </View>
        ) : (
          <ScrollView
            style={styles.historyScroll}
            contentContainerStyle={styles.historyListContent}
            showsVerticalScrollIndicator={false}
          >
            {savedSessions.map((sess) => {
              const isCurrent = sess.id === activeSessionId && messages.length > 0;
              return (
                <View
                  key={sess.id}
                  style={[styles.historyRow, isCurrent && styles.historyRowActive]}
                >
                  <TouchableOpacity
                    style={styles.historyRowMain}
                    onPress={() => handleOpenSavedSession(sess)}
                    activeOpacity={0.8}
                  >
                    <Text style={styles.historyRowTitle} numberOfLines={2}>
                      {sess.title}
                    </Text>
                    <Text style={styles.historyRowMeta} numberOfLines={1}>
                      {sess.zoneLabel} · {formatImageDate(sess.updatedAt)} ·{" "}
                      {sess.messages.length} msgs
                    </Text>
                  </TouchableOpacity>
                  <TouchableOpacity
                    style={styles.historyDeleteBtn}
                    onPress={() => handleDeleteSavedSession(sess.id)}
                    hitSlop={8}
                  >
                    <Ionicons name="trash-outline" size={16} color={LIGHT_THEME.danger} />
                  </TouchableOpacity>
                </View>
              );
            })}
          </ScrollView>
        )}
      </BottomSheetModal>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    backgroundColor: LIGHT_THEME.bg,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderBottomWidth: 1,
    borderBottomColor: LIGHT_THEME.border,
    backgroundColor: LIGHT_THEME.panelHeader,
    gap: 10,
  },
  headerLeft: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    flexWrap: "wrap",
  },
  headerTitle: {
    color: LIGHT_THEME.text,
    fontSize: 18,
    fontWeight: "800",
    letterSpacing: -0.3,
  },
  headerToggle: {
    flexDirection: "row",
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 10,
    padding: 3,
    gap: 3,
  },
  toggleBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 7,
  },
  toggleBtnActive: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
  },
  toggleText: {
    color: LIGHT_THEME.muted,
    fontSize: 12,
    fontWeight: "600",
  },
  toggleTextActive: {
    color: LIGHT_THEME.mossDark,
  },
  newBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingHorizontal: 11,
    paddingVertical: 6,
    borderRadius: 999,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
  },
  newBtnText: {
    color: LIGHT_THEME.text,
    fontSize: 12,
    fontWeight: "700",
  },

  /* Thread & Welcome */
  threadScroll: {
    flex: 1,
  },
  threadContent: {
    padding: 14,
    gap: 12,
    paddingBottom: 20,
  },
  threadContentEmpty: {
    flexGrow: 1,
    justifyContent: "center",
    paddingVertical: 20,
  },
  welcomeWrap: {
    gap: 12,
  },
  welcomeKicker: {
    alignSelf: "flex-start",
    flexDirection: "row",
    alignItems: "center",
    gap: 7,
    paddingVertical: 5,
    paddingHorizontal: 11,
    paddingLeft: 6,
    borderRadius: 999,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
  },
  welcomeKickerMark: {
    width: 22,
    height: 22,
    borderRadius: 11,
    backgroundColor: LIGHT_THEME.moss,
    alignItems: "center",
    justifyContent: "center",
  },
  welcomeKickerText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 11.5,
    fontWeight: "700",
    letterSpacing: 0.2,
  },
  welcomeGreeting: {
    color: LIGHT_THEME.text,
    fontSize: 30,
    fontWeight: "700",
    letterSpacing: -0.6,
    marginTop: 2,
  },
  welcomeSub: {
    color: LIGHT_THEME.textSoft,
    fontSize: 19,
    fontWeight: "500",
    marginTop: -6,
  },
  contextChip: {
    alignSelf: "flex-start",
    flexDirection: "row",
    alignItems: "center",
    gap: 7,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 999,
    paddingVertical: 6,
    paddingHorizontal: 12,
    maxWidth: "100%",
  },
  contextDot: {
    width: 7,
    height: 7,
    borderRadius: 4,
    backgroundColor: LIGHT_THEME.moss,
  },
  contextChipText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12,
    fontWeight: "600",
  },
  quickGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 10,
    marginTop: 6,
  },
  quickCard: {
    width: "48%",
    flexGrow: 1,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 14,
    padding: 13,
    gap: 6,
  },
  quickCardFeatured: {
    borderColor: LIGHT_THEME.accentBorder,
    backgroundColor: LIGHT_THEME.panel,
  },
  quickCardVision: {
    borderColor: LIGHT_THEME.amberBorder,
  },
  quickIconWrap: {
    width: 34,
    height: 34,
    borderRadius: 10,
    backgroundColor: LIGHT_THEME.accentSoft,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 2,
  },
  quickIconVision: {
    backgroundColor: LIGHT_THEME.chestnutSoft,
  },
  quickCardTitle: {
    color: LIGHT_THEME.text,
    fontSize: 13.5,
    fontWeight: "700",
  },
  quickCardDesc: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
    lineHeight: 16,
  },

  /* Chat Bubbles */
  userBubble: {
    alignSelf: "flex-end",
    maxWidth: "84%",
    backgroundColor: LIGHT_THEME.moss,
    borderRadius: 16,
    borderBottomRightRadius: 4,
    paddingVertical: 10,
    paddingHorizontal: 14,
  },
  userMsgText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 14,
    lineHeight: 20,
  },
  userBold: {
    color: LIGHT_THEME.onAccent,
    fontWeight: "700",
  },
  userItalic: {
    color: LIGHT_THEME.onAccent,
    fontStyle: "italic",
  },
  assistantBubble: {
    alignSelf: "flex-start",
    width: "100%",
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 16,
    borderBottomLeftRadius: 4,
    padding: 14,
    gap: 10,
  },
  assistantMsgText: {
    color: LIGHT_THEME.text,
    fontSize: 13.5,
    lineHeight: 20,
  },
  assistantBold: {
    color: LIGHT_THEME.text,
    fontWeight: "700",
  },
  assistantItalic: {
    color: LIGHT_THEME.textSoft,
    fontStyle: "italic",
  },
  mdWrap: {
    gap: 4,
  },
  mdSpacer: {
    height: 5,
  },
  mdBulletRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 8,
    paddingLeft: 2,
  },
  mdBulletDot: {
    width: 5,
    height: 5,
    borderRadius: 3,
    backgroundColor: LIGHT_THEME.moss,
    marginTop: 7,
  },
  mdBulletTextWrap: {
    flex: 1,
  },
  loadingRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  loadingText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 13,
  },
  errorBubble: {
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderColor: LIGHT_THEME.dangerBorder,
  },
  errorRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  errorText: {
    flex: 1,
    color: LIGHT_THEME.danger,
    fontSize: 13,
    lineHeight: 18,
  },

  /* Daily Brief */
  briefHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
    flexWrap: "wrap",
  },
  briefTitle: {
    color: LIGHT_THEME.text,
    fontSize: 15,
    fontWeight: "700",
    flexShrink: 1,
  },
  verdictPill: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 999,
    paddingHorizontal: 10,
    paddingVertical: 3,
  },
  verdictPillText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 11,
    fontWeight: "700",
  },
  kpiGrid: {
    flexDirection: "row",
    gap: 7,
  },
  kpiBox: {
    flex: 1,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 10,
    paddingVertical: 8,
    paddingHorizontal: 6,
    alignItems: "center",
  },
  kpiValue: {
    color: LIGHT_THEME.mossDark,
    fontSize: 14,
    fontWeight: "800",
  },
  kpiLabel: {
    color: LIGHT_THEME.muted,
    fontSize: 10,
    marginTop: 2,
  },
  briefSections: {
    gap: 6,
  },
  briefSectionText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12.5,
    lineHeight: 18,
  },

  /* Recommended Spot Card */
  spotBlock: {
    gap: 8,
    marginTop: 2,
  },
  spotCard: {
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 12,
    padding: 12,
    gap: 5,
  },
  spotHeaderRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
  },
  spotKicker: {
    color: LIGHT_THEME.mossDark,
    fontSize: 10.5,
    fontWeight: "800",
    letterSpacing: 0.6,
  },
  spotTitle: {
    color: LIGHT_THEME.text,
    fontSize: 14,
    fontWeight: "700",
  },
  spotMeta: {
    color: LIGHT_THEME.muted,
    fontSize: 12,
  },
  permitPlans: { marginTop: 10, gap: 8 },
  permitPlanBtn: {
    minHeight: 48,
    paddingHorizontal: 14,
    paddingVertical: 12,
    borderRadius: 10,
    backgroundColor: LIGHT_THEME.moss,
    alignItems: "center",
    justifyContent: "center",
  },
  permitPlanText: { color: LIGHT_THEME.onAccent, fontSize: 16, fontWeight: "700", textAlign: "center" },
  permitPlanNote: { color: LIGHT_THEME.muted, fontSize: 13, lineHeight: 18 },
  permitPill: {
    alignSelf: "flex-start",
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    borderRadius: 999,
    paddingHorizontal: 9,
    paddingVertical: 3,
    borderWidth: 1,
    marginTop: 2,
  },
  permitPillOk: {
    backgroundColor: LIGHT_THEME.accentSoft,
    borderColor: LIGHT_THEME.accentBorder,
  },
  permitPillWarn: {
    backgroundColor: LIGHT_THEME.amberSoft,
    borderColor: LIGHT_THEME.amberBorder,
  },
  permitPillDanger: {
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderColor: LIGHT_THEME.dangerBorder,
  },
  permitPillText: {
    fontSize: 11,
    fontWeight: "700",
  },
  permitTextOk: {
    color: LIGHT_THEME.mossDark,
  },
  permitTextWarn: {
    color: LIGHT_THEME.amber,
  },
  permitTextDanger: {
    color: LIGHT_THEME.danger,
  },
  jumpBtn: {
    marginTop: 6,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 7,
    backgroundColor: LIGHT_THEME.moss,
    borderWidth: 1,
    borderColor: LIGHT_THEME.mossDark,
    borderRadius: 10,
    paddingVertical: 10,
    paddingHorizontal: 14,
  },
  jumpBtnText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 13,
    fontWeight: "700",
  },
  altRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 6,
  },
  altChip: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 999,
    paddingVertical: 5,
    paddingHorizontal: 10,
    maxWidth: "100%",
  },
  altChipText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 11.5,
    fontWeight: "600",
  },

  /* Vision Progress & Results */
  visionChatThumb: {
    width: "100%",
    height: 175,
    borderRadius: 10,
    backgroundColor: LIGHT_THEME.panelSoft,
  },
  progressWrap: {
    gap: 7,
  },
  progressHead: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  progressTitleRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    flex: 1,
  },
  progressTitle: {
    color: LIGHT_THEME.text,
    fontSize: 13,
    fontWeight: "700",
  },
  progressPct: {
    color: LIGHT_THEME.mossDark,
    fontSize: 13,
    fontWeight: "800",
  },
  progressTrack: {
    height: 8,
    borderRadius: 999,
    backgroundColor: LIGHT_THEME.panelSoft,
    overflow: "hidden",
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
  },
  progressFill: {
    height: "100%",
    borderRadius: 999,
    backgroundColor: LIGHT_THEME.moss,
  },
  progressStage: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
  },
  visionHeadRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  visionHeadTitle: {
    color: LIGHT_THEME.text,
    fontSize: 13.5,
    fontWeight: "700",
  },
  visionList: {
    gap: 9,
  },
  visionRow: {
    gap: 4,
  },
  visionRowHead: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  visionRowTitleWrap: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
  },
  visionSpeciesName: {
    color: LIGHT_THEME.text,
    fontSize: 13,
    fontWeight: "700",
    fontStyle: "italic",
    flexShrink: 1,
  },
  visionCommonName: {
    color: LIGHT_THEME.muted,
    fontSize: 12,
    flexShrink: 1,
  },
  visionPctText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 12.5,
    fontWeight: "800",
  },
  visionBarTrack: {
    height: 7,
    borderRadius: 999,
    backgroundColor: LIGHT_THEME.panelSoft,
    overflow: "hidden",
  },
  visionBarFill: {
    height: "100%",
    borderRadius: 999,
  },
  visionSummaryText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 12.5,
    lineHeight: 18,
  },
  visionAlertBanner: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 7,
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.dangerBorder,
    borderRadius: 10,
    padding: 9,
  },
  visionAlertText: {
    flex: 1,
    color: LIGHT_THEME.danger,
    fontSize: 11.5,
    lineHeight: 16,
    fontWeight: "600",
  },
  metaTagsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 6,
    marginTop: 2,
  },
  metaTag: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 999,
    paddingHorizontal: 9,
    paddingVertical: 3,
  },
  metaTagText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 11,
    fontWeight: "600",
  },

  /* Composer */
  composerWrap: {
    borderTopWidth: 1,
    borderTopColor: LIGHT_THEME.border,
    backgroundColor: LIGHT_THEME.panelHeader,
    paddingHorizontal: 12,
    paddingTop: 10,
    paddingBottom: 8,
    gap: 6,
  },
  composerRow: {
    flexDirection: "row",
    alignItems: "flex-end",
    gap: 8,
  },
  cameraBtn: {
    width: 42,
    height: 42,
    borderRadius: 12,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    alignItems: "center",
    justifyContent: "center",
  },
  textInput: {
    flex: 1,
    minHeight: 42,
    maxHeight: 110,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: Platform.OS === "ios" ? 10 : 8,
    color: LIGHT_THEME.text,
    fontSize: 14,
  },
  sendBtn: {
    width: 42,
    height: 42,
    borderRadius: 12,
    backgroundColor: LIGHT_THEME.moss,
    borderWidth: 1,
    borderColor: LIGHT_THEME.mossDark,
    alignItems: "center",
    justifyContent: "center",
  },
  sendBtnDisabled: {
    opacity: 0.42,
  },
  safetyFooter: {
    color: LIGHT_THEME.muted,
    fontSize: 10,
    lineHeight: 13.5,
    textAlign: "left",
    alignSelf: "stretch",
    paddingHorizontal: 2,
  },

  /* Vision Gallery Tab */
  galleryScroll: {
    flex: 1,
  },
  galleryContent: {
    padding: 14,
    gap: 14,
    paddingBottom: 28,
  },
  galleryTopBar: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 10,
  },
  galleryTitleWrap: {
    flex: 1,
    gap: 2,
  },
  galleryTitle: {
    color: LIGHT_THEME.text,
    fontSize: 17,
    fontWeight: "700",
  },
  gallerySubtitle: {
    color: LIGHT_THEME.muted,
    fontSize: 12,
  },
  galleryAddBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 10,
    paddingVertical: 8,
    paddingHorizontal: 11,
  },
  galleryAddText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 12.5,
    fontWeight: "700",
  },
  galleryEmptyCard: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 16,
    padding: 28,
    alignItems: "center",
    gap: 10,
  },
  galleryEmptyTitle: {
    color: LIGHT_THEME.text,
    fontSize: 15,
    fontWeight: "700",
  },
  galleryEmptySub: {
    color: LIGHT_THEME.muted,
    fontSize: 12.5,
    lineHeight: 18,
    textAlign: "center",
  },
  galleryEmptyCta: {
    marginTop: 4,
    flexDirection: "row",
    alignItems: "center",
    gap: 7,
    backgroundColor: LIGHT_THEME.moss,
    borderRadius: 10,
    paddingVertical: 10,
    paddingHorizontal: 16,
  },
  galleryEmptyCtaText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 13,
    fontWeight: "700",
  },
  galleryGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 10,
  },
  galleryCard: {
    width: "48%",
    flexGrow: 1,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 14,
    overflow: "hidden",
  },
  galleryThumbWrap: {
    position: "relative",
    width: "100%",
    height: 128,
    backgroundColor: LIGHT_THEME.panelSoft,
  },
  galleryThumb: {
    width: "100%",
    height: "100%",
  },
  galleryThumbFallback: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  galleryPctBadge: {
    position: "absolute",
    top: 8,
    right: 8,
    backgroundColor: LIGHT_THEME.moss,
    borderWidth: 1,
    borderColor: LIGHT_THEME.mossDark,
    borderRadius: 999,
    paddingHorizontal: 8,
    paddingVertical: 3,
  },
  galleryPctText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 11,
    fontWeight: "800",
  },
  galleryCardBody: {
    padding: 10,
    gap: 2,
  },
  gallerySpeciesText: {
    color: LIGHT_THEME.text,
    fontSize: 12.5,
    fontWeight: "700",
    fontStyle: "italic",
  },
  galleryMetaText: {
    color: LIGHT_THEME.muted,
    fontSize: 11,
  },

  /* Modals */
  modalBackdrop: {
    flex: 1,
    backgroundColor: "rgba(20, 26, 22, 0.45)",
    justifyContent: "flex-end",
  },
  sheetCard: {
    backgroundColor: LIGHT_THEME.panel,
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    borderTopWidth: 1,
    borderColor: LIGHT_THEME.border,
    padding: 18,
    paddingBottom: 28,
    gap: 12,
  },
  sheetHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  sheetTitleRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  sheetTitle: {
    color: LIGHT_THEME.text,
    fontSize: 16.5,
    fontWeight: "700",
  },
  sheetSub: {
    color: LIGHT_THEME.muted,
    fontSize: 12.5,
    lineHeight: 18,
  },
  sheetActions: {
    gap: 10,
    marginTop: 2,
  },
  sheetPrimaryOption: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 14,
    padding: 13,
  },
  sheetOption: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 14,
    padding: 13,
  },
  sheetOptionIcon: {
    width: 40,
    height: 40,
    borderRadius: 11,
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    alignItems: "center",
    justifyContent: "center",
  },
  sheetOptionCopy: {
    flex: 1,
    gap: 2,
  },
  sheetOptionTitle: {
    color: LIGHT_THEME.text,
    fontSize: 14.5,
    fontWeight: "700",
  },
  sheetOptionDesc: {
    color: LIGHT_THEME.muted,
    fontSize: 12,
  },
  modalCloseBtn: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: LIGHT_THEME.panelSoft,
    alignItems: "center",
    justifyContent: "center",
  },

  /* Image Detail Modal */
  detailBackdrop: {
    flex: 1,
    backgroundColor: "rgba(20, 26, 22, 0.45)",
    justifyContent: "flex-end",
  },
  detailCard: {
    maxHeight: "88%",
    backgroundColor: LIGHT_THEME.panel,
    borderTopLeftRadius: 22,
    borderTopRightRadius: 22,
    borderTopWidth: 1,
    borderColor: LIGHT_THEME.border,
    overflow: "hidden",
  },
  detailHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 16,
    paddingVertical: 14,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderBottomWidth: 1,
    borderBottomColor: LIGHT_THEME.border,
  },
  detailTitleRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  detailTitle: {
    color: LIGHT_THEME.text,
    fontSize: 16,
    fontWeight: "700",
  },
  detailScroll: {
    flexGrow: 0,
  },
  detailScrollContent: {
    padding: 16,
    gap: 14,
    paddingBottom: 30,
  },
  detailPhoto: {
    width: "100%",
    height: 230,
    borderRadius: 14,
    backgroundColor: LIGHT_THEME.panelSoft,
  },
  detailMetaRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
  detailSectionLabel: {
    color: LIGHT_THEME.text,
    fontSize: 13.5,
    fontWeight: "700",
    marginBottom: -4,
  },
  detailSummary: {
    color: LIGHT_THEME.textSoft,
    fontSize: 13,
    lineHeight: 19,
  },
  detailDeleteBtn: {
    marginTop: 4,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: LIGHT_THEME.dangerSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.dangerBorder,
    borderRadius: 12,
    paddingVertical: 12,
  },
  detailDeleteText: {
    color: LIGHT_THEME.danger,
    fontSize: 13.5,
    fontWeight: "700",
  },
  headerActions: {
    flexDirection: "row",
    alignItems: "center",
    gap: 7,
  },
  historyBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingHorizontal: 10,
    paddingVertical: 7,
    borderRadius: 10,
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
  },
  historyBtnCount: {
    color: LIGHT_THEME.mossDark,
    fontSize: 11.5,
    fontWeight: "700",
  },
  userPinChip: {
    marginTop: 8,
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    paddingHorizontal: 9,
    paddingVertical: 6,
    borderRadius: 9,
    backgroundColor: "rgba(255, 255, 255, 0.16)",
    borderWidth: 1,
    borderColor: "rgba(255, 255, 255, 0.28)",
  },
  userPinChipText: {
    flex: 1,
    color: LIGHT_THEME.onAccent,
    fontSize: 11,
    fontWeight: "600",
  },
  userPinChipAction: {
    color: LIGHT_THEME.onAccent,
    fontSize: 11,
    fontWeight: "800",
    textDecorationLine: "underline",
  },
  historySheet: {
    backgroundColor: LIGHT_THEME.panel,
    borderTopLeftRadius: 22,
    borderTopRightRadius: 22,
    borderTopWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
    paddingHorizontal: 16,
    paddingBottom: 24,
    maxHeight: "76%",
  },
  historyEmptyBox: {
    alignItems: "center",
    paddingVertical: 28,
    gap: 8,
  },
  historyEmptyTitle: {
    color: LIGHT_THEME.text,
    fontSize: 15,
    fontWeight: "700",
  },
  historyEmptySub: {
    color: LIGHT_THEME.muted,
    fontSize: 12.5,
    textAlign: "center",
    lineHeight: 18,
  },
  historyScroll: {
    maxHeight: 420,
  },
  historyListContent: {
    gap: 8,
    paddingBottom: 10,
  },
  historyRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 12,
    paddingLeft: 12,
    paddingRight: 8,
    paddingVertical: 10,
  },
  historyRowActive: {
    borderColor: LIGHT_THEME.moss,
    backgroundColor: LIGHT_THEME.accentSoft,
  },
  historyRowMain: {
    flex: 1,
    gap: 3,
  },
  historyRowTitle: {
    color: LIGHT_THEME.text,
    fontSize: 13.5,
    fontWeight: "700",
    lineHeight: 18,
  },
  historyRowMeta: {
    color: LIGHT_THEME.muted,
    fontSize: 11.5,
  },
  historyDeleteBtn: {
    width: 34,
    height: 34,
    borderRadius: 9,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: LIGHT_THEME.dangerSoft,
  },
  freeGateContent: {
    padding: 18,
    paddingTop: 26,
    paddingBottom: 34,
  },
  freeGateCard: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 20,
    padding: 22,
    gap: 13,
    alignItems: "center",
  },
  freeGateIconCircle: {
    width: 60,
    height: 60,
    borderRadius: 30,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    alignItems: "center",
    justifyContent: "center",
  },
  freeGateBadge: {
    paddingHorizontal: 11,
    paddingVertical: 4,
    borderRadius: 999,
    backgroundColor: LIGHT_THEME.panelSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.borderStrong,
  },
  freeGateBadgeText: {
    color: LIGHT_THEME.textSoft,
    fontSize: 11.5,
    fontWeight: "700",
  },
  freeGateTitle: {
    color: LIGHT_THEME.text,
    fontSize: 20.5,
    fontWeight: "700",
    letterSpacing: -0.3,
    textAlign: "center",
  },
  freeGateSub: {
    color: LIGHT_THEME.muted,
    fontSize: 13.5,
    lineHeight: 20,
    textAlign: "center",
  },
  freeGatePerks: {
    alignSelf: "stretch",
    backgroundColor: LIGHT_THEME.panelHeader,
    borderWidth: 1,
    borderColor: LIGHT_THEME.border,
    borderRadius: 14,
    padding: 14,
    gap: 10,
    marginTop: 4,
  },
  freeGatePerkRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 9,
  },
  freeGatePerkText: {
    flex: 1,
    color: LIGHT_THEME.textSoft,
    fontSize: 13,
    lineHeight: 18.5,
  },
  freeGateCta: {
    marginTop: 6,
    alignSelf: "stretch",
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: LIGHT_THEME.moss,
    borderRadius: 13,
    paddingVertical: 14,
  },
  freeGateCtaText: {
    color: LIGHT_THEME.onAccent,
    fontSize: 14,
    fontWeight: "700",
  },
  freeGateSecondaryCta: {
    alignSelf: "stretch",
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 7,
    backgroundColor: LIGHT_THEME.accentSoft,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 12,
    paddingVertical: 12,
  },
  freeGateSecondaryText: {
    color: LIGHT_THEME.mossDark,
    fontSize: 13.5,
    fontWeight: "700",
  },
  galleryProgressCard: {
    backgroundColor: LIGHT_THEME.panel,
    borderWidth: 1,
    borderColor: LIGHT_THEME.accentBorder,
    borderRadius: 14,
    padding: 13,
    gap: 8,
  },
});
