import { memo, useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  Animated,
  Easing,
  Image,
  Keyboard,
  KeyboardAvoidingView,
  Linking,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  useWindowDimensions,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import * as Haptics from "../utils/haptics";
import Svg, { G, Line, Path } from "react-native-svg";
import { THEME } from "../theme";
import { BoletariaWordmark } from "./BoletariaWordmark";

const BLUEPRINT_LEFT = require("../../assets/login_boletus_blueprint_left.png");
const BLUEPRINT_RIGHT = require("../../assets/login_boletus_blueprint_right.png");
const PAPER_BEIGE = "#F3F0E8";
const INK = "#191918";
const INK_SOFT = "#4A4843";
const INK_MUTED = "#726D64";
const RULE_SOFT = "#C8C1B2";
const INPUT_BORDER = "#B8B1A2";

export interface VoxelSpinnerProps {
  size?: number;
  light?: boolean;
  animated?: boolean;
}

export type VoxelSplashMode = "checking" | "login" | "loading";

export interface VoxelSplashProps {
  visible: boolean;
  mode?: VoxelSplashMode;
  statusText?: string;
  versionText?: string;
  apiBaseUrl?: string;
  inviteRequired?: boolean;
  googleLogin?: boolean;
  onLoginEmail?: (params: {
    email: string;
    password: string;
    name?: string;
    inviteCode?: string;
    adult?: boolean;
    isRegister: boolean;
  }) => Promise<void>;
  onLoginGoogle?: (params: {
    email: string;
    name?: string;
    inviteCode?: string;
    adult?: boolean;
  }) => Promise<void>;
  onHidden?: () => void;
}

interface Vec3 {
  x: number;
  y: number;
  z: number;
}

interface Vec2 {
  x: number;
  y: number;
  z: number;
}

// 3D Voxel Cube geometry (half-size 70, scaled so corners stay clear inside viewBox -128..128)
const S = 70;
const CUBE_VERTS: readonly Vec3[] = [
  { x: -S, y: -S, z: -S }, // 0: back-top-left
  { x: S, y: -S, z: -S }, // 1: back-top-right
  { x: S, y: S, z: -S }, // 2: back-bottom-right
  { x: -S, y: S, z: -S }, // 3: back-bottom-left
  { x: -S, y: -S, z: S }, // 4: front-top-left
  { x: S, y: -S, z: S }, // 5: front-top-right
  { x: S, y: S, z: S }, // 6: front-bottom-right
  { x: -S, y: S, z: S }, // 7: front-bottom-left
];

const CUBE_EDGES: readonly [number, number][] = [
  // Back face
  [0, 1],
  [1, 2],
  [2, 3],
  [3, 0],
  // Front face
  [4, 5],
  [5, 6],
  [6, 7],
  [7, 4],
  // Depth connectors
  [0, 4],
  [1, 5],
  [2, 6],
  [3, 7],
];

// Hand-drawn Picassian continuous Boletus contour (extracted from boletaria_logo_v2_full_2d.svg)
// Subtle sculptural 3D Z-relief preserves volume even when viewed edge-on during 360-degree spin.
const BOLETUS_OUTER_3D: readonly Vec3[] = [
  { x: -46.36, y: 6.44, z: -5.0 },
  { x: -52.7, y: -6.92, z: -8.5 },
  { x: -42.41, y: -30.84, z: -4.5 },
  { x: -16.3, y: -46.54, z: 3.5 },
  { x: 15.75, y: -44.38, z: 5.5 },
  { x: 42.13, y: -28.86, z: 8.5 },
  { x: 52.87, y: -7.45, z: 6.0 },
  { x: 47.57, y: 8.76, z: 2.0 },
  { x: 27.45, y: 13.03, z: -3.5 },
  { x: 14.33, y: 11.15, z: -5.5 },
  { x: 18.37, y: 30.48, z: 4.5 },
  { x: 25.31, y: 50.52, z: 7.5 },
  { x: 15.26, y: 63.91, z: 3.0 },
  { x: -2.97, y: 66.34, z: -2.5 },
  { x: -18.28, y: 56.55, z: -7.5 },
  { x: -16.31, y: 35.99, z: -5.0 },
  { x: -11.25, y: 14.37, z: 4.0 },
  { x: -30.8, y: 14.49, z: 1.5 },
  { x: -46.36, y: 6.44, z: -5.0 },
];

// Inner hymenium (gill/pore) curve
const BOLETUS_GILLS_3D: readonly Vec3[] = [
  { x: -33.92, y: 7.4, z: -2.0 },
  { x: -9.11, y: 2.2, z: 8.5 },
  { x: 21.49, y: 3.97, z: 8.5 },
  { x: 37.61, y: 7.88, z: 2.5 },
];

// Organic chestnut cap paint dab sampled directly from boletaria_mark.svg, placed in 3D space
// Slightly behind the contour from front view and gently angled so it retains presence across the spin.
const CAP_DAB_RAW: readonly [number, number][] = [
  [45.77, -28.42],
  [44.4, -22.2],
  [41.57, -16.61],
  [37.09, -10.68],
  [31.4, -9.15],
  [23.06, -10.79],
  [13.96, -11.98],
  [5.11, -13.79],
  [1.26, -19.43],
  [1.48, -26.29],
  [-0.33, -35.44],
  [2.72, -41.96],
  [10.44, -47.33],
  [19.02, -50.37],
  [27.24, -46.77],
  [32.14, -40.53],
  [38.14, -35.97],
  [44.85, -30.91],
];

// Organic warm stone/ivory stem paint dab sampled directly from boletaria_mark.svg
const STEM_DAB_RAW: readonly [number, number][] = [
  [11.28, 35.62],
  [10.7, 41.93],
  [6.69, 46.86],
  [0.63, 48.63],
  [-5.66, 50.49],
  [-11.6, 51.9],
  [-17.6, 47.93],
  [-23.8, 44.54],
  [-25.67, 37.71],
  [-25.87, 30.44],
  [-23.16, 23.09],
  [-18.83, 18.66],
  [-12.39, 19.18],
  [-6.07, 22.85],
  [-0.22, 23.93],
  [4.37, 28.1],
  [9.12, 31.85],
];

function liftDabTo3D(
  pts: readonly [number, number][],
  cx: number,
  cy: number,
  zBase: number,
  yTiltRad: number,
  scale = 1,
  dx = 0,
  dy = 0
): Vec3[] {
  const cosT = Math.cos(yTiltRad);
  const sinT = Math.sin(yTiltRad);
  return pts.map(([px, py]) => {
    const lx = (px - cx) * scale;
    const ly = (py - cy) * scale;
    return {
      x: cx + dx + lx * cosT,
      y: cy + dy + ly,
      z: zBase + lx * sinT,
    };
  });
}

const CAP_CX = 20.5;
const CAP_CY = -30.0;
const CAP_DAB_OUTER_3D: readonly Vec3[] = liftDabTo3D(CAP_DAB_RAW, CAP_CX, CAP_CY, -11, 0.24, 1);
const CAP_DAB_INNER_3D: readonly Vec3[] = liftDabTo3D(CAP_DAB_RAW, CAP_CX, CAP_CY, -10.5, 0.24, 0.68, -1.6, -1.1);

const STEM_CX = -8.2;
const STEM_CY = 35.0;
const STEM_DAB_OUTER_3D: readonly Vec3[] = liftDabTo3D(STEM_DAB_RAW, STEM_CX, STEM_CY, -7, -0.22, 1);
const STEM_DAB_INNER_3D: readonly Vec3[] = liftDabTo3D(STEM_DAB_RAW, STEM_CX, STEM_CY, -6.5, -0.22, 0.68, -1.4, -0.8);

const CAM_Z = 520;
const FOCAL = 465;

function rotateAndProject(p: Vec3, sinY: number, cosY: number, sinX: number, cosX: number): Vec2 {
  // Rotate around Y axis (continuous 360-degree spin)
  const x1 = p.x * cosY + p.z * sinY;
  const z1 = -p.x * sinY + p.z * cosY;

  // Tilt around X axis (isometric-like elevation)
  const y2 = p.y * cosX - z1 * sinX;
  const z2 = p.y * sinX + z1 * cosX;

  const perspective = FOCAL / (CAM_Z - z2);
  return {
    x: x1 * perspective,
    y: y2 * perspective,
    z: z2,
  };
}

function fmt(n: number): string {
  return n.toFixed(1);
}

// Smooth Catmull-Rom spline converted to SVG cubic Bezier path
function pointsToSmoothPath(pts: readonly Vec2[], closed: boolean): string {
  const n = pts.length;
  if (n < 2) return "";
  let d = `M ${fmt(pts[0].x)} ${fmt(pts[0].y)}`;
  const segCount = closed ? n : n - 1;

  for (let i = 0; i < segCount; i++) {
    const p0 = pts[(i - 1 + n) % n];
    const p1 = pts[i];
    const p2 = pts[(i + 1) % n];
    const p3 = pts[(i + 2) % n];

    const prev = !closed && i === 0 ? p1 : p0;
    const next = !closed && i === n - 2 ? p2 : p3;

    const cp1x = p1.x + (p2.x - prev.x) / 6;
    const cp1y = p1.y + (p2.y - prev.y) / 6;
    const cp2x = p2.x - (next.x - p1.x) / 6;
    const cp2y = p2.y - (next.y - p1.y) / 6;

    d += ` C ${fmt(cp1x)} ${fmt(cp1y)}, ${fmt(cp2x)} ${fmt(cp2y)}, ${fmt(p2.x)} ${fmt(p2.y)}`;
  }

  if (closed) d += " Z";
  return d;
}

function avgZ(pts: readonly Vec2[]): number {
  let sum = 0;
  for (let i = 0; i < pts.length; i++) sum += pts[i].z;
  return pts.length ? sum / pts.length : 0;
}

type RenderPrimitive =
  | {
      kind: "edge";
      key: string;
      z: number;
      x1: number;
      y1: number;
      x2: number;
      y2: number;
      isBack: boolean;
    }
  | {
      kind: "dab";
      key: string;
      z: number;
      outerD: string;
      innerD: string;
      outerFill: string;
      outerStroke: string;
      outerStrokeWidth: number;
      innerFill: string;
    }
  | {
      kind: "contour";
      key: string;
      z: number;
      d: string;
      strokeWidth: number;
    };

export const VoxelSpinner = memo(function VoxelSpinner({
  size = 148,
  light = true,
  animated = true,
}: VoxelSpinnerProps) {
  // Start near the signature Boletaria Voxel 3/4 perspective angle
  const angleRef = useRef<number>(-0.34);
  const [angle, setAngle] = useState<number>(-0.34);

  useEffect(() => {
    if (!animated) return;
    let rafId = 0;
    let lastTs = 0;
    let currentAngle = angleRef.current;
    const angularSpeed = 0.92; // rad/s (~6.8s per smooth 360-degree rotation)

    const tick = (ts: number) => {
      if (lastTs === 0) lastTs = ts;
      const dt = Math.min(0.05, Math.max(0, (ts - lastTs) / 1000));
      lastTs = ts;
      currentAngle = (currentAngle + angularSpeed * dt) % (Math.PI * 2);
      angleRef.current = currentAngle;
      setAngle(currentAngle);
      rafId = requestAnimationFrame(tick);
    };

    rafId = requestAnimationFrame(tick);
    return () => {
      if (rafId) cancelAnimationFrame(rafId);
    };
  }, [animated]);

  const primitives = useMemo<RenderPrimitive[]>(() => {
    const ry = angle;
    const rx = 0.24 + 0.06 * Math.sin(angle);
    const sinY = Math.sin(ry);
    const cosY = Math.cos(ry);
    const sinX = Math.sin(rx);
    const cosX = Math.cos(rx);

    // Project 8 cube vertices and find the furthest vertex to style its 3 incident back edges
    const projCube = CUBE_VERTS.map((v) => rotateAndProject(v, sinY, cosY, sinX, cosX));
    let backVertexIdx = 0;
    for (let i = 1; i < projCube.length; i++) {
      if (projCube[i].z < projCube[backVertexIdx].z) {
        backVertexIdx = i;
      }
    }

    const items: RenderPrimitive[] = [];

    for (let i = 0; i < CUBE_EDGES.length; i++) {
      const [aIdx, bIdx] = CUBE_EDGES[i];
      const va = projCube[aIdx];
      const vb = projCube[bIdx];
      const isBack = aIdx === backVertexIdx || bIdx === backVertexIdx;
      items.push({
        kind: "edge",
        key: `e-${i}`,
        z: (va.z + vb.z) * 0.5 + (isBack ? -24 : 0),
        x1: va.x,
        y1: va.y,
        x2: vb.x,
        y2: vb.y,
        isBack,
      });
    }

    // Project organic cap paint dab (chestnut)
    const projCapOuter = CAP_DAB_OUTER_3D.map((v) => rotateAndProject(v, sinY, cosY, sinX, cosX));
    const projCapInner = CAP_DAB_INNER_3D.map((v) => rotateAndProject(v, sinY, cosY, sinX, cosX));
    items.push({
      kind: "dab",
      key: "dab-cap",
      z: avgZ(projCapOuter),
      outerD: pointsToSmoothPath(projCapOuter, true),
      innerD: pointsToSmoothPath(projCapInner, true),
      outerFill: light ? "#B87B4B" : THEME.chestnut,
      outerStroke: "none",
      outerStrokeWidth: 0,
      innerFill: light ? "#D09260" : "#A67145",
    });

    // Project organic stem paint dab (warm stone / soft ivory)
    const projStemOuter = STEM_DAB_OUTER_3D.map((v) => rotateAndProject(v, sinY, cosY, sinX, cosX));
    const projStemInner = STEM_DAB_INNER_3D.map((v) => rotateAndProject(v, sinY, cosY, sinX, cosX));
    items.push({
      kind: "dab",
      key: "dab-stem",
      z: avgZ(projStemOuter),
      outerD: pointsToSmoothPath(projStemOuter, true),
      innerD: pointsToSmoothPath(projStemInner, true),
      outerFill: light ? "rgba(244, 241, 232, 0.28)" : "#DDD8CE",
      outerStroke: light ? "rgba(244, 241, 232, 0.44)" : "#C5BEB2",
      outerStrokeWidth: 0.9,
      innerFill: light ? "rgba(244, 241, 232, 0.36)" : "#F2EFE8",
    });

    // Project hand-drawn Picassian continuous Boletus contour & inner gill curve
    const projOuter = BOLETUS_OUTER_3D.map((v) => rotateAndProject(v, sinY, cosY, sinX, cosX));
    items.push({
      kind: "contour",
      key: "boletus-outer",
      z: avgZ(projOuter),
      d: pointsToSmoothPath(projOuter, false),
      strokeWidth: 3.6,
    });

    const projGills = BOLETUS_GILLS_3D.map((v) => rotateAndProject(v, sinY, cosY, sinX, cosX));
    items.push({
      kind: "contour",
      key: "boletus-gills",
      z: avgZ(projGills),
      d: pointsToSmoothPath(projGills, false),
      strokeWidth: 2.2,
    });

    // Painter's algorithm: draw back-to-front by true 3D Z depth
    items.sort((a, b) => a.z - b.z);
    return items;
  }, [angle, light]);

  const strokePrimary = light ? THEME.text : THEME.ink;
  const strokeBack = light ? "rgba(244, 241, 232, 0.34)" : "#B7B0A4";

  return (
    <View style={[styles.spinnerWrap, { width: size, height: size }]}>
      <Svg width={size} height={size} viewBox="-126 -126 252 252" fill="none">
        {primitives.map((item) => {
          if (item.kind === "edge") {
            return (
              <Line
                key={item.key}
                x1={item.x1}
                y1={item.y1}
                x2={item.x2}
                y2={item.y2}
                stroke={item.isBack ? strokeBack : strokePrimary}
                strokeWidth={item.isBack ? 1.55 : 2.25}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            );
          }

          if (item.kind === "dab") {
            return (
              <G key={item.key}>
                <Path
                  d={item.outerD}
                  fill={item.outerFill}
                  stroke={item.outerStroke}
                  strokeWidth={item.outerStrokeWidth}
                />
                <Path d={item.innerD} fill={item.innerFill} opacity={0.42} />
              </G>
            );
          }

          return (
            <Path
              key={item.key}
              d={item.d}
              fill="none"
              stroke={strokePrimary}
              strokeWidth={item.strokeWidth}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          );
        })}
      </Svg>
    </View>
  );
});

function GoogleGLogo({ size = 18 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24">
      <Path
        fill="#4285F4"
        d="M23.49 12.27c0-.79-.07-1.54-.2-2.27H12v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z"
      />
      <Path
        fill="#34A853"
        d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96H1.29v3.09C3.26 21.3 7.31 24 12 24z"
      />
      <Path
        fill="#FBBC05"
        d="M5.27 14.29A7.24 7.24 0 0 1 4.89 12c0-.8.14-1.57.38-2.29V6.62H1.29A11.99 11.99 0 0 0 0 12c0 1.94.46 3.77 1.29 5.38l3.98-3.09z"
      />
      <Path
        fill="#EA4335"
        d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.98 3.09c.95-2.85 3.6-4.96 6.73-4.96z"
      />
    </Svg>
  );
}

export function VoxelSplash({
  visible,
  mode = "loading",
  statusText,
  versionText = "Beta 2027",
  apiBaseUrl = "https://boletaria.es",
  inviteRequired = false,
  googleLogin = false,
  onLoginEmail,
  onLoginGoogle,
  onHidden,
}: VoxelSplashProps) {
  const { width: winWidth, height: winHeight } = useWindowDimensions();
  const [shouldRender, setShouldRender] = useState<boolean>(visible);
  const fadeAnim = useRef(new Animated.Value(visible ? 1 : 0)).current;
  const scaleAnim = useRef(new Animated.Value(visible ? 1 : 1.03)).current;
  const onHiddenRef = useRef<(() => void) | undefined>(onHidden);
  onHiddenRef.current = onHidden;

  // Login form state (shown when mode === "login")
  const [isRegister, setIsRegister] = useState<boolean>(false);
  const [googlePromptOpen, setGooglePromptOpen] = useState<boolean>(false);
  const [googleEmail, setGoogleEmail] = useState<string>("");
  const [name, setName] = useState<string>("");
  const [email, setEmail] = useState<string>("");
  const [password, setPassword] = useState<string>("");
  const [inviteCode, setInviteCode] = useState<string>("");
  const [adult, setAdult] = useState<boolean>(false);
  const [showInviteInput, setShowInviteInput] = useState<boolean>(false);
  const [showPassword, setShowPassword] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<"email" | "google" | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [keyboardVisible, setKeyboardVisible] = useState<boolean>(false);

  useEffect(() => {
    const showSub = Keyboard.addListener(
      Platform.OS === "ios" ? "keyboardWillShow" : "keyboardDidShow",
      () => setKeyboardVisible(true)
    );
    const hideSub = Keyboard.addListener(
      Platform.OS === "ios" ? "keyboardWillHide" : "keyboardDidHide",
      () => setKeyboardVisible(false)
    );
    return () => {
      showSub.remove();
      hideSub.remove();
    };
  }, []);

  useEffect(() => {
    if (visible) {
      setShouldRender(true);
      setErrorMsg(null);
      setSubmitting(null);
      Animated.parallel([
        Animated.timing(fadeAnim, {
          toValue: 1,
          duration: 240,
          easing: Easing.out(Easing.cubic),
          useNativeDriver: true,
        }),
        Animated.timing(scaleAnim, {
          toValue: 1,
          duration: 280,
          easing: Easing.out(Easing.cubic),
          useNativeDriver: true,
        }),
      ]).start();
      return;
    }

    if (!shouldRender) return;

    Animated.parallel([
      Animated.timing(fadeAnim, {
        toValue: 0,
        duration: 420,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: true,
      }),
      Animated.timing(scaleAnim, {
        toValue: 1.03,
        duration: 420,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: true,
      }),
    ]).start(({ finished }) => {
      if (finished) {
        setShouldRender(false);
        onHiddenRef.current?.();
      }
    });
  }, [visible, shouldRender, fadeAnim, scaleAnim]);

  const handleSubmitEmail = async () => {
    const cleanEmail = email.trim().toLowerCase();
    if (!cleanEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
      setErrorMsg("Introduce un correo electrónico válido.");
      return;
    }
    if (password.trim().length < 4) {
      setErrorMsg("Introduce tu contraseña (mínimo 4 caracteres).");
      return;
    }
    if (isRegister && name.trim().length < 2) {
      setErrorMsg("Introduce tu nombre para crear la cuenta.");
      return;
    }
    if (isRegister && inviteRequired && !inviteCode.trim()) {
      setShowInviteInput(true);
      setErrorMsg("El registro requiere un código de invitación.");
      return;
    }
    if (isRegister && !adult) {
      setErrorMsg("Para crear la cuenta tienes que haber cumplido 18 años. Marca la casilla si es así.");
      return;
    }
    setErrorMsg(null);
    setSubmitting("email");
    Haptics.selectionAsync().catch(() => {});
    Keyboard.dismiss();
    try {
      await onLoginEmail?.({
        email: cleanEmail,
        password: password.trim(),
        name: name.trim() || undefined,
        inviteCode: inviteCode.trim() || undefined,
        isRegister,
        adult: isRegister ? adult : undefined,
      });
    } catch (err: any) {
      if (err?.status === 403 || err?.code === "INVITE_REQUIRED") {
        setShowInviteInput(true);
      }
      setErrorMsg(err?.message || "No se pudo iniciar sesión. Inténtalo de nuevo.");
    } finally {
      setSubmitting(null);
    }
  };

  const handlePressGoogle = async () => {
    setErrorMsg(null);
    Haptics.selectionAsync().catch(() => {});
    const typed = (googleEmail || email).trim().toLowerCase();
    if (!googlePromptOpen) {
      if (typed && typed.endsWith("@gmail.com")) {
        setGoogleEmail(typed);
      }
      setGooglePromptOpen(true);
      return;
    }
    const cleanGoogle = googleEmail.trim().toLowerCase();
    if (!cleanGoogle || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanGoogle)) {
      setErrorMsg("Introduce tu cuenta de Google (ej. nombre@gmail.com).");
      return;
    }
    setSubmitting("google");
    Keyboard.dismiss();
    try {
      await onLoginGoogle?.({
        email: cleanGoogle,
        inviteCode: inviteCode.trim() || undefined,
        adult: adult || undefined,
      });
    } catch (err: any) {
      if (err?.status === 403 || err?.code === "INVITE_REQUIRED") {
        setShowInviteInput(true);
      }
      setErrorMsg(err?.message || "No se pudo completar el acceso con Google.");
    } finally {
      setSubmitting(null);
    }
  };

  if (!shouldRender) {
    return null;
  }

  const isWideLayout = winWidth >= 900;
  const isLoginMode = mode === "login";
  const showLoadingStatus = mode === "loading" && Boolean(statusText);
  const blueprintOpacity = isLoginMode ? (isWideLayout ? 0.82 : 0.2) : 0.34;
  const blueprintWidth = isWideLayout
    ? Math.min(Math.max(240, (winWidth - 440) / 2), 540)
    : Math.min(winWidth * 0.62, 280);
  const blueprintHeight = Math.min(blueprintWidth * (4 / 3), winHeight * 0.92);

  return (
    <Animated.View
      pointerEvents={visible ? "auto" : "none"}
      style={[
        styles.splashOverlay,
        {
          opacity: fadeAnim,
        },
      ]}
    >
      {/* Hand-drawn graphite pencil blueprints blended natively onto unified warm beige (#F3F0E8) */}
      <View style={styles.blueprintLayer} pointerEvents="none">
        <Image
          source={BLUEPRINT_LEFT}
          resizeMode="contain"
          style={[
            styles.blueprintSheet,
            isWideLayout ? styles.blueprintLeftWide : styles.blueprintLeftCompact,
            {
              width: blueprintWidth,
              height: blueprintHeight,
              opacity: blueprintOpacity,
            },
          ]}
        />
        <Image
          source={BLUEPRINT_RIGHT}
          resizeMode="contain"
          style={[
            styles.blueprintSheet,
            isWideLayout ? styles.blueprintRightWide : styles.blueprintRightCompact,
            {
              width: blueprintWidth,
              height: blueprintHeight,
              opacity: blueprintOpacity,
            },
          ]}
        />
      </View>

      <KeyboardAvoidingView
        style={styles.kav}
        behavior={Platform.OS === "ios" ? "padding" : "height"}
      >
        <ScrollView
          contentContainerStyle={[
            styles.scrollInner,
            isLoginMode && styles.scrollInnerLogin,
          ]}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
          bounces={false}
        >
          <Animated.View style={[styles.centerStack, { transform: [{ scale: scaleAnim }] }]}>
            <VoxelSpinner
              size={isLoginMode ? (keyboardVisible ? 88 : 116) : 164}
              light={false}
              animated={!isLoginMode}
            />

            <View style={[styles.wordmarkWrap, isLoginMode && styles.wordmarkWrapLogin]}>
              <BoletariaWordmark size={isLoginMode ? 33 : 38} light={false} showMark={false} />
            </View>

            {showLoadingStatus ? (
              <Text style={styles.statusText} numberOfLines={2}>
                {statusText}
              </Text>
            ) : null}
          </Animated.View>

          {isLoginMode ? (
            <View style={styles.authFrame}>
              {/* Architectural drafting corner registration hairlines matching web/login.html */}
              <View style={styles.authCropVertical} pointerEvents="none" />
              <View style={styles.authCropHorizontal} pointerEvents="none" />
              <View style={styles.authCard}>
                {googleLogin && googlePromptOpen ? (
                  <View style={styles.googleStepWrap}>
                    <View style={styles.googleStepHead}>
                      <GoogleGLogo size={18} />
                      <Text style={styles.googleStepTitle}>Acceder con Google</Text>
                      <TouchableOpacity
                        onPress={() => {
                          setGooglePromptOpen(false);
                          setErrorMsg(null);
                        }}
                        hitSlop={8}
                      >
                        <Ionicons name="close" size={18} color={INK_MUTED} />
                      </TouchableOpacity>
                    </View>

                    <View style={styles.inputWrap}>
                      <Ionicons name="logo-google" size={16} color={INK_MUTED} />
                      <TextInput
                        style={styles.authInput}
                        value={googleEmail}
                        onChangeText={(t) => {
                          setGoogleEmail(t);
                          if (errorMsg) setErrorMsg(null);
                        }}
                        placeholder="tu.correo@gmail.com"
                        placeholderTextColor="#9A958A"
                        keyboardType="email-address"
                        autoCapitalize="none"
                        autoCorrect={false}
                        autoComplete="email"
                        returnKeyType="done"
                        onSubmitEditing={handlePressGoogle}
                        editable={submitting === null}
                      />
                    </View>

                    <TouchableOpacity
                      style={styles.adultRow}
                      onPress={() => {
                        setAdult((v) => !v);
                        if (errorMsg) setErrorMsg(null);
                      }}
                      disabled={submitting !== null}
                      accessibilityRole="checkbox"
                      accessibilityState={{ checked: adult }}
                    >
                      <Ionicons name={adult ? "checkbox" : "square-outline"} size={26} color={INK} />
                      <Text style={styles.adultText}>He cumplido 18 años. Solo hace falta la primera vez.</Text>
                    </TouchableOpacity>

                    <TouchableOpacity
                      style={[styles.googleBtn, submitting !== null && { opacity: 0.6 }]}
                      onPress={handlePressGoogle}
                      disabled={submitting !== null}
                      activeOpacity={0.85}
                    >
                      {submitting === "google" ? (
                        <ActivityIndicator size="small" color={INK} />
                      ) : (
                        <>
                          <GoogleGLogo size={18} />
                          <Text style={styles.googleBtnText}>Continuar con esta cuenta</Text>
                        </>
                      )}
                    </TouchableOpacity>
                  </View>
                ) : (
                  <>
                    {googleLogin ? (
                      <>
                        <TouchableOpacity
                          style={[styles.googleBtn, submitting !== null && { opacity: 0.6 }]}
                          onPress={handlePressGoogle}
                          disabled={submitting !== null}
                          activeOpacity={0.85}
                        >
                          <GoogleGLogo size={18} />
                          <Text style={styles.googleBtnText}>Continuar con Google</Text>
                        </TouchableOpacity>

                        <View style={styles.dividerRow}>
                          <View style={styles.dividerLine} />
                          <Text style={styles.dividerText}>o con correo electrónico</Text>
                          <View style={styles.dividerLine} />
                        </View>
                      </>
                    ) : null}

                    {isRegister ? (
                      <View style={styles.inputWrap}>
                        <Ionicons name="person-outline" size={17} color={INK_MUTED} />
                        <TextInput
                          style={styles.authInput}
                          value={name}
                          onChangeText={(t) => {
                            setName(t);
                            if (errorMsg) setErrorMsg(null);
                          }}
                          placeholder="Nombre"
                          placeholderTextColor="#9A958A"
                          autoCapitalize="words"
                          returnKeyType="next"
                          editable={submitting === null}
                        />
                      </View>
                    ) : null}

                    {(isRegister && (inviteRequired || showInviteInput)) ? (
                      <View style={styles.inputWrap}>
                        <Ionicons name="key-outline" size={17} color={INK_MUTED} />
                        <TextInput
                          style={styles.authInput}
                          value={inviteCode}
                          onChangeText={(t) => {
                            setInviteCode(t);
                            if (errorMsg) setErrorMsg(null);
                          }}
                          placeholder={
                            inviteRequired
                              ? "Código de invitación"
                              : "Código de invitación (opcional)"
                          }
                          placeholderTextColor="#9A958A"
                          autoCapitalize="characters"
                          autoCorrect={false}
                          returnKeyType="next"
                          editable={submitting === null}
                        />
                      </View>
                    ) : isRegister ? (
                      <TouchableOpacity
                        style={styles.inviteToggleBtn}
                        onPress={() => setShowInviteInput(true)}
                        disabled={submitting !== null}
                        activeOpacity={0.75}
                      >
                        <Text style={styles.inviteToggleText}>¿Tienes código de invitación?</Text>
                      </TouchableOpacity>
                    ) : null}

                    <View style={styles.inputWrap}>
                      <Ionicons name="mail-outline" size={17} color={INK_MUTED} />
                      <TextInput
                        style={styles.authInput}
                        value={email}
                        onChangeText={(t) => {
                          setEmail(t);
                          if (errorMsg) setErrorMsg(null);
                        }}
                        placeholder="Correo electrónico"
                        placeholderTextColor="#9A958A"
                        keyboardType="email-address"
                        autoCapitalize="none"
                        autoCorrect={false}
                        autoComplete="email"
                        returnKeyType="next"
                        editable={submitting === null}
                      />
                    </View>

                    <View style={styles.inputWrap}>
                      <Ionicons name="lock-closed-outline" size={17} color={INK_MUTED} />
                      <TextInput
                        style={styles.authInput}
                        value={password}
                        onChangeText={(t) => {
                          setPassword(t);
                          if (errorMsg) setErrorMsg(null);
                        }}
                        placeholder="Contraseña"
                        placeholderTextColor="#9A958A"
                        secureTextEntry={!showPassword}
                        autoCapitalize="none"
                        autoCorrect={false}
                        returnKeyType="done"
                        onSubmitEditing={handleSubmitEmail}
                        editable={submitting === null}
                      />
                      <TouchableOpacity
                        onPress={() => setShowPassword((v) => !v)}
                        hitSlop={8}
                      >
                        <Ionicons
                          name={showPassword ? "eye-off-outline" : "eye-outline"}
                          size={18}
                          color={INK_MUTED}
                        />
                      </TouchableOpacity>
                    </View>

                    {isRegister ? (
                      <>
                        <TouchableOpacity
                          style={styles.adultRow}
                          onPress={() => {
                            setAdult((v) => !v);
                            if (errorMsg) setErrorMsg(null);
                          }}
                          disabled={submitting !== null}
                          accessibilityRole="checkbox"
                          accessibilityState={{ checked: adult }}
                        >
                          <Ionicons name={adult ? "checkbox" : "square-outline"} size={26} color={INK} />
                          <Text style={styles.adultText}>He cumplido 18 años.</Text>
                        </TouchableOpacity>
                        <View style={styles.legalRow}>
                          <Text style={styles.legalLead}>Consulta </Text>
                          <TouchableOpacity
                            onPress={() =>
                              Linking.openURL(
                                `${(apiBaseUrl || "https://boletaria.es").replace(/\/+$/, "")}/privacidad`
                              ).catch(() => {})
                            }
                            accessibilityRole="link"
                            hitSlop={6}
                          >
                            <Text style={styles.legalLinkText}>Privacidad</Text>
                          </TouchableOpacity>
                          <Text style={styles.legalLead}> y </Text>
                          <TouchableOpacity
                            onPress={() =>
                              Linking.openURL(
                                `${(apiBaseUrl || "https://boletaria.es").replace(/\/+$/, "")}/aviso-legal`
                              ).catch(() => {})
                            }
                            accessibilityRole="link"
                            hitSlop={6}
                          >
                            <Text style={styles.legalLinkText}>Aviso legal</Text>
                          </TouchableOpacity>
                          <Text style={styles.legalLead}>.</Text>
                        </View>
                      </>
                    ) : null}

                    <TouchableOpacity
                      style={[styles.primaryAuthBtn, submitting !== null && { opacity: 0.6 }]}
                      onPress={handleSubmitEmail}
                      disabled={submitting !== null}
                      activeOpacity={0.86}
                    >
                      {submitting === "email" ? (
                        <ActivityIndicator size="small" color={PAPER_BEIGE} />
                      ) : (
                        <Text style={styles.primaryAuthBtnText}>
                          {isRegister ? "Crear cuenta" : "Iniciar sesión"}
                        </Text>
                      )}
                    </TouchableOpacity>

                    <TouchableOpacity
                      style={styles.switchModeBtn}
                      onPress={() => {
                        Haptics.selectionAsync().catch(() => {});
                        setIsRegister((v) => !v);
                        setErrorMsg(null);
                      }}
                      disabled={submitting !== null}
                      activeOpacity={0.75}
                    >
                      <Text style={styles.switchModeText}>
                        {isRegister ? "¿Ya tienes cuenta? " : "¿Primera vez en Boletaria? "}
                        <Text style={styles.switchModeLink}>
                          {isRegister ? "Inicia sesión" : "Crear cuenta"}
                        </Text>
                      </Text>
                    </TouchableOpacity>
                  </>
                )}

                {errorMsg ? (
                  <View style={styles.errorRow}>
                    <Ionicons name="alert-circle-outline" size={14} color="#B91C1C" />
                    <Text style={styles.errorText}>{errorMsg}</Text>
                  </View>
                ) : null}
              </View>
            </View>
          ) : null}
        </ScrollView>
      </KeyboardAvoidingView>

      {versionText && !keyboardVisible ? (
        <View style={styles.bottomVersionWrap} pointerEvents="none">
          <Text style={styles.bottomVersionText}>{versionText}</Text>
        </View>
      ) : null}
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  spinnerWrap: {
    alignItems: "center",
    justifyContent: "center",
  },
  splashOverlay: {
    position: "absolute",
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
    backgroundColor: PAPER_BEIGE,
    zIndex: 9999,
    elevation: 9999,
  },
  blueprintLayer: {
    position: "absolute",
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
    overflow: "hidden",
  },
  adultRow: { flexDirection: "row", alignItems: "center", gap: 10, minHeight: 48 },
  adultText: { flex: 1, color: INK, fontSize: 15, lineHeight: 20 },
  inviteToggleBtn: {
    alignSelf: "flex-end",
    paddingVertical: 2,
    paddingHorizontal: 2,
  },
  inviteToggleText: {
    color: INK_MUTED,
    fontSize: 12,
    fontWeight: "600",
    textDecorationLine: "underline",
  },
  blueprintSheet: {
    position: "absolute",
  },
  blueprintLeftWide: {
    left: 0,
    top: "50%",
    transform: [{ translateY: -260 }],
  },
  blueprintRightWide: {
    right: 0,
    top: "50%",
    transform: [{ translateY: -260 }],
  },
  blueprintLeftCompact: {
    left: -24,
    top: 18,
  },
  blueprintRightCompact: {
    right: -24,
    bottom: 24,
  },
  kav: {
    flex: 1,
    width: "100%",
  },
  scrollInner: {
    flexGrow: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 24,
    paddingTop: 32,
    paddingBottom: 76,
  },
  scrollInnerLogin: {
    justifyContent: "center",
    paddingTop: 48,
    paddingBottom: 82,
    gap: 22,
  },
  centerStack: {
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 16,
  },
  wordmarkWrap: {
    marginTop: 14,
  },
  wordmarkWrapLogin: {
    marginTop: 8,
  },
  statusText: {
    marginTop: 14,
    fontSize: 12.5,
    fontWeight: "500",
    letterSpacing: 0.4,
    color: INK_SOFT,
    textAlign: "center",
  },
  authFrame: {
    position: "relative",
    width: "100%",
    maxWidth: 368,
  },
  authCropVertical: {
    position: "absolute",
    top: -10,
    bottom: -10,
    left: 0,
    right: 0,
    borderLeftWidth: 1,
    borderRightWidth: 1,
    borderColor: "rgba(25, 25, 24, 0.24)",
  },
  authCropHorizontal: {
    position: "absolute",
    left: -10,
    right: -10,
    top: 0,
    bottom: 0,
    borderTopWidth: 1,
    borderBottomWidth: 1,
    borderColor: "rgba(25, 25, 24, 0.24)",
  },
  authCard: {
    width: "100%",
    backgroundColor: PAPER_BEIGE,
    borderWidth: 1,
    borderColor: INK,
    borderRadius: 0,
    padding: 22,
    gap: 11,
  },
  googleBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 10,
    backgroundColor: PAPER_BEIGE,
    borderWidth: 1,
    borderColor: INPUT_BORDER,
    borderRadius: 0,
    paddingVertical: 12,
    paddingHorizontal: 14,
  },
  googleBtnText: {
    color: INK,
    fontSize: 13.5,
    fontWeight: "600",
  },
  googleStepWrap: {
    gap: 11,
  },
  googleStepHead: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  googleStepTitle: {
    flex: 1,
    color: INK,
    fontSize: 14,
    fontWeight: "700",
  },
  dividerRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    marginVertical: 2,
  },
  dividerLine: {
    flex: 1,
    height: 1,
    backgroundColor: RULE_SOFT,
  },
  dividerText: {
    color: INK_MUTED,
    fontSize: 11.5,
    fontWeight: "500",
  },
  inputWrap: {
    flexDirection: "row",
    alignItems: "center",
    gap: 9,
    backgroundColor: PAPER_BEIGE,
    borderWidth: 1,
    borderColor: INPUT_BORDER,
    borderRadius: 0,
    paddingHorizontal: 12,
    height: 44,
  },
  authInput: {
    flex: 1,
    color: INK,
    fontSize: 14,
    paddingVertical: 0,
  },
  primaryAuthBtn: {
    backgroundColor: INK,
    borderWidth: 1,
    borderColor: INK,
    borderRadius: 0,
    paddingVertical: 13,
    alignItems: "center",
    justifyContent: "center",
    marginTop: 2,
  },
  primaryAuthBtnText: {
    color: PAPER_BEIGE,
    fontSize: 14,
    fontWeight: "600",
    letterSpacing: 0.3,
  },
  switchModeBtn: {
    paddingVertical: 4,
    alignItems: "center",
  },
  switchModeText: {
    color: INK_SOFT,
    fontSize: 12.5,
  },
  switchModeLink: {
    color: INK,
    fontWeight: "700",
  },
  legalRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    marginTop: -2,
    marginBottom: 2,
    paddingLeft: 2,
  },
  legalLead: {
    color: INK_MUTED,
    fontSize: 11.5,
    lineHeight: 16,
  },
  legalLinkText: {
    color: INK_SOFT,
    fontSize: 11.5,
    lineHeight: 16,
    fontWeight: "600",
    textDecorationLine: "underline",
  },
  errorRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    backgroundColor: PAPER_BEIGE,
    borderWidth: 1,
    borderColor: "#B91C1C",
    borderRadius: 0,
    paddingHorizontal: 10,
    paddingVertical: 8,
  },
  errorText: {
    flex: 1,
    color: "#991B1B",
    fontSize: 12,
    lineHeight: 16,
  },
  bottomVersionWrap: {
    position: "absolute",
    bottom: 34,
    left: 0,
    right: 0,
    alignItems: "center",
  },
  bottomVersionText: {
    fontSize: 11.5,
    fontWeight: "500",
    letterSpacing: 1.4,
    textTransform: "uppercase",
    color: INK_MUTED,
  },
});
