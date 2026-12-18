import React, { useEffect, useMemo, useRef, useState } from "react";
import { Animated, Easing, StyleSheet, Text, View } from "react-native";
import Svg, { Defs, G, Line, LinearGradient, Path, RadialGradient, Rect, Stop } from "react-native-svg";
import { THEME } from "../theme";
import { BoletariaWordmark } from "./BoletariaWordmark";

export interface VoxelSpinnerProps {
  size?: number;
  light?: boolean;
}

export interface VoxelSplashProps {
  visible: boolean;
  statusText?: string;
  versionText?: string;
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

export function VoxelSpinner({ size = 148, light = true }: VoxelSpinnerProps) {
  // Start near the signature Boletaria Voxel 3/4 perspective angle
  const [angle, setAngle] = useState<number>(-0.34);

  useEffect(() => {
    let rafId = 0;
    let lastTs = 0;
    let currentAngle = -0.34;
    const angularSpeed = 0.92; // rad/s (~6.8s per smooth 360-degree rotation)

    const tick = (ts: number) => {
      if (lastTs === 0) lastTs = ts;
      const dt = Math.min(0.05, Math.max(0, (ts - lastTs) / 1000));
      lastTs = ts;
      currentAngle = (currentAngle + angularSpeed * dt) % (Math.PI * 2);
      setAngle(currentAngle);
      rafId = requestAnimationFrame(tick);
    };

    rafId = requestAnimationFrame(tick);
    return () => {
      if (rafId) cancelAnimationFrame(rafId);
    };
  }, []);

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
}

export function VoxelSplash({
  visible,
  statusText,
  versionText = "v0.4 · Beta",
  onHidden,
}: VoxelSplashProps) {
  const [shouldRender, setShouldRender] = useState<boolean>(visible);
  const fadeAnim = useRef(new Animated.Value(visible ? 1 : 0)).current;
  const scaleAnim = useRef(new Animated.Value(visible ? 1 : 1.03)).current;
  const onHiddenRef = useRef<(() => void) | undefined>(onHidden);
  onHiddenRef.current = onHidden;

  useEffect(() => {
    if (visible) {
      setShouldRender(true);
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

  if (!shouldRender) {
    return null;
  }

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
      {/* Forest Moss vertical gradient backdrop matching Boletaria web & app icon */}
      <Svg
        style={StyleSheet.absoluteFill}
        width="100%"
        height="100%"
        preserveAspectRatio="none"
        viewBox="0 0 100 100"
      >
        <Defs>
          <LinearGradient id="forestMossGrad" x1="0" y1="0" x2="0" y2="1">
            <Stop offset="0%" stopColor={THEME.moss} />
            <Stop offset="100%" stopColor={THEME.mossDark} />
          </LinearGradient>
          <RadialGradient id="centerGlow" cx="50%" cy="44%" rx="48%" ry="38%">
            <Stop offset="0%" stopColor={THEME.ivory} stopOpacity="0.09" />
            <Stop offset="100%" stopColor={THEME.mossDark} stopOpacity="0" />
          </RadialGradient>
        </Defs>
        <Rect x="0" y="0" width="100" height="100" fill="url(#forestMossGrad)" />
        <Rect x="0" y="0" width="100" height="100" fill="url(#centerGlow)" />
      </Svg>

      <Animated.View style={[styles.centerStack, { transform: [{ scale: scaleAnim }] }]}>
        <VoxelSpinner size={172} light />

        <View style={styles.wordmarkWrap}>
          <BoletariaWordmark size={38} light showMark={false} />
        </View>

        {statusText ? (
          <Text style={styles.statusText} numberOfLines={2}>
            {statusText}
          </Text>
        ) : null}
      </Animated.View>

      {versionText ? (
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
    backgroundColor: THEME.moss,
    alignItems: "center",
    justifyContent: "center",
    zIndex: 9999,
    elevation: 9999,
  },
  centerStack: {
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 32,
  },
  wordmarkWrap: {
    marginTop: 18,
  },
  statusText: {
    marginTop: 14,
    fontSize: 12.5,
    fontWeight: "500",
    letterSpacing: 0.4,
    color: "rgba(244, 241, 232, 0.78)",
    textAlign: "center",
  },
  bottomVersionWrap: {
    position: "absolute",
    bottom: 42,
    left: 0,
    right: 0,
    alignItems: "center",
  },
  bottomVersionText: {
    fontSize: 12,
    fontWeight: "600",
    letterSpacing: 1.1,
    color: "rgba(244, 241, 232, 0.68)",
  },
});
