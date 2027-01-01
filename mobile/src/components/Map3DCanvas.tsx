import React, { forwardRef, useEffect, useImperativeHandle, useMemo, useRef } from "react";
import { StyleSheet, View } from "react-native";
import { WebView, WebViewMessageEvent } from "react-native-webview";
import {
  BasemapId,
  CustomZone,
  ImprovingSector,
  OverlayLayerId,
  SpeciesId,
  StudioThemeMode,
} from "../types";

const NativeWebView = WebView as unknown as React.ComponentType<any>;

export interface Map3DCanvasHandle {
  flyTo: (opts: {
    center: [number, number];
    zoom?: number;
    pitch?: number;
    bearing?: number;
  }) => void;
  focusPointWithPadding: (lon: number, lat: number, bottomPx: number, zoom?: number) => void;
  setMapPadding: (bottomPx: number) => void;
  projectDrawnPoints: (points: Array<{ x: number; y: number }>) => void;
  resetNorth: () => void;
  set3D: (enabled: boolean) => void;
  setGpsPosition: (lon: number, lat: number) => void;
  setSelectedMarker: (lon: number | null, lat: number | null, inBounds?: boolean) => void;
  refreshFindings: () => void;
  reloadOverlay: () => void;
}

export interface Map3DCanvasProps {
  apiBaseUrl: string;
  authToken?: string | null;
  studioTheme?: StudioThemeMode;
  species: SpeciesId;
  date: string;
  scenario: string;
  live: boolean;
  layer: OverlayLayerId;
  basemap: BasemapId;
  hourSolar: number;
  showCotos: boolean;
  improvingSectors: ImprovingSector[];
  is3D: boolean;
  activeCustomZone: CustomZone | null;
  previewCircle: {
    lon: number;
    lat: number;
    radiusKm: number;
    shape?: "circle" | "polygon";
    polygon?: Array<[number, number]>;
  } | null;
  onMapTap: (lon: number, lat: number) => void;
  onDrawnCircleFitted?: (shape: {
    lon: number;
    lat: number;
    radiusKm: number;
    suggestedShape: "circle" | "polygon";
    polygon: Array<[number, number]>;
  }) => void;
  onBearingChange?: (bearing: number) => void;
  onPitchModeChange?: (is3D: boolean) => void;
  onMapReady?: () => void;
}

function buildMapHtml(apiBaseUrl: string): string {
  const base = apiBaseUrl.replace(/\/+$/, "");
  const safeBase = JSON.stringify(base);
  return `<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <link href="${base}/static/vendor/maplibre-gl-4.7.1/maplibre-gl.css" rel="stylesheet" />
  <script src="${base}/static/vendor/maplibre-gl-4.7.1/maplibre-gl.js"></script>
  <style>
    * { box-sizing: border-box; }
    html, body, #map { margin: 0; padding: 0; width: 100%; height: 100%; background: #0f1311; overflow: hidden; }
    body.studio-theme-light, body.studio-theme-light #map { background: #F3F0E8; }

    /* Architectural sharp cartography map pills (Web Studio parity) */
    .coto-pill,
    .lm-pill,
    .contour-pill {
      background: rgba(15, 19, 17, 0.92);
      color: #F4F1E8;
      border: 1px solid rgba(229, 169, 59, 0.55);
      border-left: 3px solid #E5A93B;
      border-radius: 0;
      padding: 3px 7px;
      font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif;
      font-size: 10px;
      font-weight: 600;
      line-height: 1.25;
      letter-spacing: 0.01em;
      text-transform: none;
      max-width: 185px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      pointer-events: none;
      box-sizing: border-box;
      box-shadow: 2px 2px 0 rgba(0, 0, 0, 0.36);
    }
    .coto-pill.prohibited {
      border-color: rgba(223, 83, 75, 0.65);
      border-left-color: #DF534B;
      background: rgba(38, 13, 13, 0.92);
      color: #FCA5A5;
    }
    .coto-pill.burned {
      border-color: rgba(217, 119, 6, 0.60);
      border-left-color: #D97706;
      background: rgba(28, 25, 23, 0.92);
      color: #FCD34D;
    }

    /* Paper-Beige Light Mode cartography pills */
    body.studio-theme-light .coto-pill,
    body.studio-theme-light .lm-pill,
    body.studio-theme-light .contour-pill {
      background: rgba(243, 240, 232, 0.95);
      color: #191918;
      border: 1px solid #191918;
      border-left: 3px solid #2D5A3D;
      box-shadow: 2px 2px 0 rgba(25, 25, 24, 0.22);
    }
    body.studio-theme-light .coto-pill.prohibited {
      background: rgba(254, 242, 242, 0.96);
      color: #991B1B;
      border-color: #B91C1C;
      border-left: 3px solid #B91C1C;
    }
    body.studio-theme-light .coto-pill.burned {
      background: rgba(245, 240, 232, 0.96);
      color: #44403C;
      border-color: #44403C;
      border-left: 3px solid #C96442;
    }

    /* Custom Architectural Surveyor Map Pin (Web Studio .arch-pin parity) */
    .arch-pin {
      width: 36px;
      height: 48px;
      pointer-events: none;
    }
    .arch-pin-inner {
      width: 36px;
      height: 48px;
      display: flex;
      align-items: flex-end;
      justify-content: center;
      filter: drop-shadow(0 3px 6px rgba(0, 0, 0, 0.52));
      transform-origin: 50% 100%;
      animation: archPinDrop 0.30s cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    @keyframes archPinDrop {
      0%   { opacity: 0; transform: translateY(-10px) scale(0.92); }
      100% { opacity: 1; transform: translateY(0) scale(1); }
    }
    .arch-pin svg {
      width: 36px;
      height: 48px;
      display: block;
      overflow: visible;
    }
    .arch-pin-pulse {
      transform-box: fill-box;
      transform-origin: center;
      animation: archPinPulse 2.4s ease-out infinite;
    }
    @keyframes archPinPulse {
      0%   { transform: scale(0.7); opacity: 0.85; }
      100% { transform: scale(2.15); opacity: 0; }
    }

    .gps-dot {
      width: 16px;
      height: 16px;
      border-radius: 999px;
      background: #38bdf8;
      border: 3px solid #ffffff;
      box-shadow: 0 0 0 6px rgba(56, 189, 248, 0.28), 0 2px 6px rgba(0,0,0,0.45);
    }
    .maplibregl-marker {
      opacity: 1 !important;
    }
  </style>
</head>
<body class="studio-theme-light">
  <div id="map"></div>
  <script>
    (function () {
      const API_BASE = ${safeBase};
      const API_ORIGIN = (function () {
        try {
          return new URL(API_BASE).origin;
        } catch (e) {
          return "";
        }
      })();
      function isSameApiOrigin(url) {
        if (typeof url !== "string" || !url) return false;
        if (API_BASE && (url === API_BASE || url.startsWith(API_BASE + "/") || url.startsWith(API_BASE + "?"))) {
          return true;
        }
        if (!API_ORIGIN) return false;
        try {
          return new URL(url, API_BASE).origin === API_ORIGIN;
        } catch (e) {
          return false;
        }
      }
      function authFetchHeaders() {
        return state.authToken ? { Authorization: "Bearer " + state.authToken } : {};
      }
      function localTodayIso() {
        const now = new Date();
        return (
          now.getFullYear() +
          "-" +
          String(now.getMonth() + 1).padStart(2, "0") +
          "-" +
          String(now.getDate()).padStart(2, "0")
        );
      }
      const STUDY_BOUNDS = [-5.05, 40.10, -2.50, 42.20];
      let state = {
        species: "edulis",
        date: localTodayIso(),
        scenario: "climatology",
        live: true,
        layer: "suitability",
        basemap: "satellite_pro",
        studioTheme: "light",
        hourSolar: 13,
        showCotos: false,
        improvingSectors: [],
        selectedPin: null,
        is3D: true,
        authToken: window.__boletariaInitialAuthToken || null,
        personalVersion: "",
        rev: 1,
      };
      let mapLoaded = false;
      let selectedMarker = null;
      let gpsMarker = null;
      const cotoMarkers = [];

      function postRN(payload) {
        if (window.ReactNativeWebView && window.ReactNativeWebView.postMessage) {
          window.ReactNativeWebView.postMessage(JSON.stringify(payload));
        }
      }

      function buildGeodesicCircleRing(lon, lat, radiusKm, steps) {
        const R = 6371.0;
        const d = Math.max(0.03, Number(radiusKm) || 1.5) / R;
        const lat1 = (lat * Math.PI) / 180;
        const lon1 = (lon * Math.PI) / 180;
        const ring = [];
        const n = steps || 72;
        for (let i = 0; i <= n; i++) {
          const brng = (i / n) * 2 * Math.PI;
          const lat2 = Math.asin(Math.sin(lat1) * Math.cos(d) + Math.cos(lat1) * Math.sin(d) * Math.cos(brng));
          const lon2 = lon1 + Math.atan2(Math.sin(brng) * Math.sin(d) * Math.cos(lat1), Math.cos(d) - Math.sin(lat1) * Math.sin(lat2));
          ring.push([(lon2 * 180) / Math.PI, (lat2 * 180) / Math.PI]);
        }
        return ring;
      }

      function buildLayerTileUrl() {
        const layerId = encodeURIComponent(state.layer || "suitability");
        const qs = new URLSearchParams({
          species: state.species,
          date: state.date,
          scenario: state.scenario,
          hour: String(state.hourSolar),
          live: state.live ? "true" : "false",
          hide_prohibited: "true",
          _v: String(state.rev),
        });
        // Ask for the map adjusted to your own findings. Without this tag, the server draws the shared one
        if (state.personalVersion && (state.layer === "suitability" || state.layer === "static_habitat")) {
          qs.set("pm", state.personalVersion);
        }
        return API_BASE + "/tiles/layer/" + layerId + "/{z}/{x}/{y}.png?" + qs.toString();
      }

      const map = new maplibregl.Map({
        container: "map",
        center: [-3.82, 40.88],
        zoom: 11.4,
        pitch: 56,
        bearing: -18,
        maxPitch: 76,
        pixelRatio: Math.min(window.devicePixelRatio || 1, 1.5),
        maxTileCacheSize: 100,
        attributionControl: false,
        transformRequest: (url) =>
          state.authToken && isSameApiOrigin(url)
            ? { url, headers: { Authorization: "Bearer " + state.authToken } }
            : { url },
        style: {
          version: 8,
          sources: {
            "local-dem": {
              type: "raster-dem",
              tiles: [API_BASE + "/tiles/terrain/{z}/{x}/{y}.png?v=20261219"],
              tileSize: 256,
              bounds: STUDY_BOUNDS,
              maxzoom: 13,
              encoding: "mapbox",
            },
            "pnoa-ortho": {
              type: "raster",
              tiles: [
                "https://www.ign.es/wmts/pnoa-ma?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=OI.OrthoimageCoverage&STYLE=default&FORMAT=image/jpeg&TILEMATRIXSET=GoogleMapsCompatible&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}"
              ],
              tileSize: 256,
              maxzoom: 19,
            },
            "esri-sat": {
              type: "raster",
              tiles: [
                "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
              ],
              tileSize: 256,
              maxzoom: 17,
            },
            "opentopo": {
              type: "raster",
              tiles: ["https://tile.opentopomap.org/{z}/{x}/{y}.png"],
              tileSize: 256,
              maxzoom: 15,
            },
            "boletus-overlay": {
              type: "raster",
              tiles: [buildLayerTileUrl()],
              tileSize: 256,
              bounds: STUDY_BOUNDS,
              minzoom: 5,
              maxzoom: 13,
            },
            "study-zones": {
              type: "geojson",
              data: { type: "FeatureCollection", features: [] },
            },
            "cotos-boundaries": {
              type: "geojson",
              data: { type: "FeatureCollection", features: [] },
            },
            "improving-spots": {
              type: "geojson",
              data: { type: "FeatureCollection", features: [] },
            },
            "user-findings": {
              type: "geojson",
              data: { type: "FeatureCollection", features: [] },
            },
            "selected-pin": {
              type: "geojson",
              data: { type: "FeatureCollection", features: [] },
            },
            "custom-zones": {
              type: "geojson",
              data: { type: "FeatureCollection", features: [] },
            },
            "custom-zone-preview": {
              type: "geojson",
              data: { type: "FeatureCollection", features: [] },
            },
          },
          layers: [
            { id: "bg-dark", type: "background", paint: { "background-color": "#0d161b" } },
            {
              id: "sat-layer",
              type: "raster",
              source: "esri-sat",
              layout: { visibility: "visible" },
              paint: {
                "raster-saturation": 0.16,
                "raster-contrast": 0.12,
                "raster-brightness-min": 0.03,
                "raster-brightness-max": 0.96,
                "raster-fade-duration": 0,
              },
            },
            {
              id: "pnoa-layer",
              type: "raster",
              source: "pnoa-ortho",
              layout: { visibility: "none" },
              paint: {
                "raster-saturation": 0.18,
                "raster-contrast": 0.10,
                "raster-fade-duration": 0,
              },
            },
            { id: "opentopo-layer", type: "raster", source: "opentopo", layout: { visibility: "none" }, paint: { "raster-fade-duration": 0 } },
            {
              id: "dem-hillshade",
              type: "hillshade",
              source: "local-dem",
              layout: { visibility: "none" },
              paint: {
                "hillshade-shadow-color": "#0a1614",
                "hillshade-highlight-color": "#fff7e8",
                "hillshade-accent-color": "#263630",
                "hillshade-illumination-direction": 315,
                "hillshade-illumination-anchor": "map",
                "hillshade-exaggeration": 0.65,
              },
            },
            {
              id: "boletus-layer",
              type: "raster",
              source: "boletus-overlay",
              paint: { "raster-opacity": 0.92, "raster-resampling": "linear", "raster-fade-duration": 80 },
            },
            {
              id: "zones-planned-line",
              type: "line",
              source: "study-zones",
              filter: ["==", ["get", "status"], "planned"],
              paint: {
                "line-color": "#fbbf24",
                "line-width": 1.8,
                "line-dasharray": [3, 2],
                "line-opacity": 0.75,
              },
            },
            {
              id: "zones-active-casing",
              type: "line",
              source: "study-zones",
              filter: ["==", ["get", "status"], "active"],
              paint: {
                "line-color": "#0f172a",
                "line-width": 4.8,
                "line-opacity": 0.78,
              },
            },
            {
              id: "zones-active-line",
              type: "line",
              source: "study-zones",
              filter: ["==", ["get", "status"], "active"],
              paint: {
                "line-color": "#10b981",
                "line-width": 2.4,
                "line-opacity": 0.96,
              },
            },
            {
              id: "cotos-burned-fill",
              type: "fill",
              source: "cotos-boundaries",
              filter: ["==", ["get", "kind"], "burned"],
              layout: { visibility: "visible" },
              paint: { "fill-color": "#1c1917", "fill-opacity": 0.42 },
            },
            {
              id: "cotos-burned-line",
              type: "line",
              source: "cotos-boundaries",
              filter: ["==", ["get", "kind"], "burned"],
              layout: { visibility: "visible" },
              paint: {
                "line-color": "#d97706",
                "line-width": 1.8,
                "line-dasharray": [3, 2],
                "line-opacity": 0.85,
              },
            },
            {
              id: "cotos-prohibited-fill",
              type: "fill",
              source: "cotos-boundaries",
              filter: ["==", ["get", "kind"], "prohibited"],
              layout: { visibility: "visible" },
              paint: { "fill-color": "#0f172a", "fill-opacity": 0.68 },
            },
            {
              id: "cotos-regulated-casing",
              type: "line",
              source: "cotos-boundaries",
              filter: ["==", ["get", "kind"], "coto"],
              layout: { visibility: "none" },
              paint: { "line-color": "#0f172a", "line-width": 5.0, "line-opacity": 0.85 },
            },
            {
              id: "cotos-prohibited-casing",
              type: "line",
              source: "cotos-boundaries",
              filter: ["==", ["get", "kind"], "prohibited"],
              layout: { visibility: "none" },
              paint: { "line-color": "#0f172a", "line-width": 5.0, "line-opacity": 0.85 },
            },
            {
              id: "cotos-regulated-line",
              type: "line",
              source: "cotos-boundaries",
              filter: ["==", ["get", "kind"], "coto"],
              layout: { visibility: "none" },
              paint: {
                "line-color": "#fbbf24",
                "line-width": 2.8,
                "line-dasharray": [4, 2.5],
                "line-opacity": 0.98,
              },
            },
            {
              id: "cotos-prohibited-line",
              type: "line",
              source: "cotos-boundaries",
              filter: ["==", ["get", "kind"], "prohibited"],
              layout: { visibility: "none" },
              paint: {
                "line-color": "#ff4d4f",
                "line-width": 3.0,
                "line-dasharray": [4, 2.5],
                "line-opacity": 0.98,
              },
            },
            {
              id: "improving-halo",
              type: "circle",
              source: "improving-spots",
              layout: { visibility: "none" },
              paint: {
                "circle-radius": 13,
                "circle-color": "rgba(56, 189, 248, 0.25)",
                "circle-stroke-width": 2,
                "circle-stroke-color": "#38bdf8",
              },
            },
            {
              id: "improving-core",
              type: "circle",
              source: "improving-spots",
              layout: { visibility: "none" },
              paint: {
                "circle-radius": 5,
                "circle-color": "#38bdf8",
                "circle-stroke-width": 1.5,
                "circle-stroke-color": "#0f172a",
              },
            },
            {
              id: "findings-halo",
              type: "circle",
              source: "user-findings",
              paint: {
                "circle-radius": ["case", ["get", "found"], 14, 9],
                "circle-color": ["case", ["get", "found"], "rgba(250, 204, 21, 0.28)", "rgba(148, 163, 184, 0.22)"],
                "circle-stroke-width": 2,
                "circle-stroke-color": ["case", ["get", "found"], "#facc15", "#94a3b8"],
              },
            },
            {
              id: "findings-pins",
              type: "circle",
              source: "user-findings",
              paint: {
                "circle-radius": ["case", ["get", "found"], 7, 5],
                "circle-color": ["case", ["get", "found"], "#facc15", "#94a3b8"],
                "circle-stroke-width": 2,
                "circle-stroke-color": "#0f172a",
              },
            },
            {
              id: "selected-pin-halo",
              type: "circle",
              source: "selected-pin",
              paint: {
                "circle-radius": 14,
                "circle-color": ["case", ["get", "inBounds"], "rgba(16, 185, 129, 0.28)", "rgba(245, 158, 11, 0.28)"],
                "circle-stroke-width": 2,
                "circle-stroke-color": ["case", ["get", "inBounds"], "#10b981", "#f59e0b"],
              },
            },
            {
              id: "selected-pin-core",
              type: "circle",
              source: "selected-pin",
              paint: {
                "circle-radius": 5.5,
                "circle-color": ["case", ["get", "inBounds"], "#10b981", "#f59e0b"],
                "circle-stroke-width": 2,
                "circle-stroke-color": "#ffffff",
              },
            },
            {
              id: "custom-zones-fill",
              type: "fill",
              source: "custom-zones",
              paint: { "fill-color": "#ec4899", "fill-opacity": 0.05 },
            },
            {
              id: "custom-zones-line",
              type: "line",
              source: "custom-zones",
              paint: { "line-color": "#ec4899", "line-width": 3.0, "line-dasharray": [4, 2] },
            },
            {
              id: "custom-zone-preview-fill",
              type: "fill",
              source: "custom-zone-preview",
              paint: { "fill-color": "#ec4899", "fill-opacity": 0.24 },
            },
            {
              id: "custom-zone-preview-line",
              type: "line",
              source: "custom-zone-preview",
              paint: { "line-color": "#f472b6", "line-width": 2.8, "line-dasharray": [3, 2] },
            },
          ],
          terrain: { source: "local-dem", exaggeration: 1.45 },
        },
      });

      map.on("error", function () {
        // Ignore transient external tile load errors
      });

      function setLayerVis(id, visible) {
        if (map.getLayer(id)) {
          map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
        }
      }

      function applyBasemap(bm) {
        state.basemap = bm || "satellite_pro";
        const isPnoa = state.basemap === "pnoa_clean";
        const isTopo = state.basemap === "opentopo";
        const isHillshade = state.basemap === "hillshade";
        const isSat = !isPnoa && !isTopo && !isHillshade;
        setLayerVis("sat-layer", isSat);
        setLayerVis("pnoa-layer", isPnoa);
        setLayerVis("opentopo-layer", isTopo);
        setLayerVis("dem-hillshade", isHillshade);
      }

      function isAutumnLegalDate(dateIso) {
        const s = String(dateIso || "").slice(5, 10);
        if (s.length !== 5 || s[2] !== "-") return true;
        return s >= "09-22" && s <= "12-21";
      }

      function formatCompactCotoLabel(p, inAutumn) {
        const kind = p.kind || "coto";
        const raw = String(p.short_name || p.name || "").trim();
        const low = raw.toLowerCase();
        if (kind === "burned") {
          const m = raw.match(/(20\d\d)\s*[–-]\s*20(\d\d)/);
          if (m) return "Quemado " + m[1] + "–" + m[2];
          const y = raw.match(/20\d\d/);
          return y ? "Quemado " + y[0] : "Zona quemada";
        }
        if (p.autumn_only && !inAutumn) {
          return "Veda fuera de otoño";
        }
        if (kind === "prohibited") {
          if (low.includes("guadarrama")) return "Prohibido · P.N. Guadarrama";
          if (low.includes("hayedo") || low.includes("montejo")) return "Prohibido · Hayedo de Montejo";
          if (low.includes("iruelas")) return "Prohibido · Valle de Iruelas";
          if (low.includes("laguna negra") || low.includes("urbión") || low.includes("urbion")) return "No recolectar · Laguna Negra";
          if (low.includes("sin permisos")) return "Prohibido · Sin permisos";
          const clean = raw
            .replace(/\s*\(\s*(?:prohibido|no recolectar|incendio\s+\d+)\s*\)\s*/ig, " ")
            .replace(/\s+/g, " ")
            .trim();
          return clean.length > 26 ? "Prohibido · " + clean.slice(0, 23) + "…" : "Prohibido · " + (clean || "Zona vetada");
        }
        return "";
      }

      function ensureLegalHatchPatterns() {
        if (!map.hasImage("burned-hatch")) {
          const bc = document.createElement("canvas");
          bc.width = 16;
          bc.height = 16;
          const bctx = bc.getContext("2d");
          if (bctx) {
            bctx.clearRect(0, 0, 16, 16);
            bctx.strokeStyle = "rgba(217, 119, 6, 0.52)";
            bctx.lineWidth = 1.8;
            bctx.beginPath();
            bctx.moveTo(-4, 0);
            bctx.lineTo(16, 20);
            bctx.moveTo(4, -4);
            bctx.lineTo(20, 12);
            bctx.stroke();
            const bImg = bctx.getImageData(0, 0, 16, 16);
            map.addImage("burned-hatch", { width: 16, height: 16, data: bImg.data });
            if (!map.getLayer("cotos-burned-hatch") && map.getLayer("cotos-prohibited-fill")) {
              map.addLayer(
                {
                  id: "cotos-burned-hatch",
                  type: "fill",
                  source: "cotos-boundaries",
                  filter: ["==", ["get", "kind"], "burned"],
                  layout: { visibility: "visible" },
                  paint: { "fill-pattern": "burned-hatch", "fill-opacity": 0.55 },
                },
                "cotos-prohibited-fill"
              );
            }
          }
        }
        if (!map.hasImage("prohibited-hatch")) {
          const c = document.createElement("canvas");
          c.width = 16;
          c.height = 16;
          const ctx = c.getContext("2d");
          if (ctx) {
            ctx.clearRect(0, 0, 16, 16);
            ctx.strokeStyle = "rgba(248, 113, 113, 0.55)";
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.moveTo(-4, 16);
            ctx.lineTo(16, -4);
            ctx.moveTo(4, 20);
            ctx.lineTo(20, 4);
            ctx.stroke();
            const imgData = ctx.getImageData(0, 0, 16, 16);
            map.addImage("prohibited-hatch", { width: 16, height: 16, data: imgData.data });
            if (!map.getLayer("cotos-prohibited-hatch") && map.getLayer("cotos-regulated-casing")) {
              map.addLayer(
                {
                  id: "cotos-prohibited-hatch",
                  type: "fill",
                  source: "cotos-boundaries",
                  filter: ["==", ["get", "kind"], "prohibited"],
                  layout: { visibility: "visible" },
                  paint: { "fill-pattern": "prohibited-hatch", "fill-opacity": 0.45 },
                },
                "cotos-regulated-casing"
              );
            }
          }
        }
      }

      function syncCotosLegalDateFilters() {
        const inAutumn = isAutumnLegalDate(state.date);
        const prohibitedFilter = inAutumn
          ? ["==", ["get", "kind"], "prohibited"]
          : ["any", ["==", ["get", "kind"], "prohibited"], ["==", ["get", "autumn_only"], true]];
        const regulatedFilter = inAutumn
          ? ["==", ["get", "kind"], "coto"]
          : ["all", ["==", ["get", "kind"], "coto"], ["!=", ["get", "autumn_only"], true]];
        ["cotos-prohibited-fill", "cotos-prohibited-hatch", "cotos-prohibited-casing", "cotos-prohibited-line"].forEach((id) => {
          if (map.getLayer(id)) map.setFilter(id, prohibitedFilter);
        });
        ["cotos-regulated-casing", "cotos-regulated-line"].forEach((id) => {
          if (map.getLayer(id)) map.setFilter(id, regulatedFilter);
        });
        cotoMarkers.forEach((m) => {
          const p = m._cotoProps;
          const el = m.getElement();
          if (!p || !el) return;
          if (p.autumn_only) {
            m._activeNow = !inAutumn;
            el.className = "coto-pill prohibited";
            el.textContent = formatCompactCotoLabel(p, inAutumn);
          } else {
            m._activeNow = true;
          }
          el.style.display = (state.showCotos && m._activeNow !== false) ? "block" : "none";
        });
      }

      function applyCotosVisibility(show) {
        state.showCotos = Boolean(show);
        setLayerVis("cotos-regulated-casing", state.showCotos);
        setLayerVis("cotos-prohibited-casing", state.showCotos);
        setLayerVis("cotos-regulated-line", state.showCotos);
        setLayerVis("cotos-prohibited-line", state.showCotos);
        // Prohibited red mesh and burned fire scars always remain visible for safety
        setLayerVis("cotos-prohibited-fill", true);
        setLayerVis("cotos-prohibited-hatch", true);
        setLayerVis("cotos-burned-fill", true);
        setLayerVis("cotos-burned-hatch", true);
        setLayerVis("cotos-burned-line", true);
        syncCotosLegalDateFilters();
      }

      function applyImprovingSectors(sectors) {
        const list = Array.isArray(sectors) ? sectors : [];
        state.improvingSectors = list;
        const features = list
          .filter((s) => s && Number.isFinite(Number(s.lon)) && Number.isFinite(Number(s.lat)))
          .map((s) => ({
            type: "Feature",
            properties: s,
            geometry: { type: "Point", coordinates: [Number(s.lon), Number(s.lat)] },
          }));
        const src = map.getSource("improving-spots");
        if (src) {
          src.setData({ type: "FeatureCollection", features });
        }
        const visible = features.length > 0;
        setLayerVis("improving-halo", visible);
        setLayerVis("improving-core", visible);
      }

      function loadCotos() {
        fetch(API_BASE + "/api/cotos", { headers: authFetchHeaders() })
          .then((r) => (r.ok ? r.json() : null))
          .then((fc) => {
            if (!fc) return;
            const src = map.getSource("cotos-boundaries");
            if (src) src.setData(fc);
            while (cotoMarkers.length) cotoMarkers.pop().remove();
            // Compact deduplicated pills: only major prohibited, burned, or off-season autumn-only areas
            // (0 floating pills for open regulated cotos; amber outlines + inspector card show permit info)
            const bestByKey = new Map();
            (fc.features || []).forEach((feat) => {
              const p = feat.properties || {};
              const kind = p.kind || "coto";
              const isAutumnOnly = Boolean(p.autumn_only);
              if (kind !== "prohibited" && kind !== "burned" && !isAutumnOnly) return;
              const areaHa = Number(p.area_ha);
              const hasArea = Number.isFinite(areaHa) && areaHa > 0;
              const minArea = kind === "prohibited" ? 180 : 250;
              if (hasArea && areaHa < minArea) return;
              if (p.label_lon === undefined || p.label_lat === undefined) return;
              const label = formatCompactCotoLabel(p, false);
              if (!label) return;
              const dedupKey = (p.zone_id || "all") + "::" + (isAutumnOnly ? "autumn_only" : kind) + "::" + label;
              const prev = bestByKey.get(dedupKey);
              const rankArea = hasArea ? areaHa : 1;
              if (!prev || rankArea > prev.areaHa) {
                bestByKey.set(dedupKey, { p, label, coords: [p.label_lon, p.label_lat], areaHa: rankArea });
              }
            });
            bestByKey.forEach(({ p, label, coords }) => {
              const el = document.createElement("div");
              el.className = "coto-pill " + (p.autumn_only ? "prohibited" : (p.kind || "prohibited"));
              el.textContent = label;
              const m = new maplibregl.Marker({ element: el, anchor: "center", opacityWhenCovered: "1" })
                .setLngLat(coords)
                .addTo(map);
              m._cotoProps = p;
              m._activeNow = !p.autumn_only;
              cotoMarkers.push(m);
            });
            applyCotosVisibility(state.showCotos);
          })
          .catch(() => {});
      }

      function loadFindings() {
        fetch(API_BASE + "/api/findings", { headers: authFetchHeaders() })
          .then((r) => (r.ok ? r.json() : null))
          .then((d) => {
            if (!d) return;
            const src = map.getSource("user-findings");
            if (src && d && d.geojson) src.setData(d.geojson);
            const nextVersion = String((d && d.personal_version) || "");
            if (nextVersion !== state.personalVersion) {
              state.personalVersion = nextVersion;
              refreshOverlay(true);
            }
          })
          .catch(() => {});
      }

      function refreshOverlay(bumpRev) {
        if (bumpRev) state.rev += 1;
        const src = map.getSource("boletus-overlay");
        if (src) src.setTiles([buildLayerTileUrl()]);
      }

      let programmaticPitchUntil = 0;
      let lastReportedIs3D = true;
      let terrainRestoreTimer = null;

      function set3D(enabled) {
        if (terrainRestoreTimer) {
          clearTimeout(terrainRestoreTimer);
          terrainRestoreTimer = null;
        }
        state.is3D = Boolean(enabled);
        lastReportedIs3D = state.is3D;
        programmaticPitchUntil = Date.now() + 750;
        if (state.is3D) {
          if (!map.getTerrain()) {
            map.setTerrain({ source: "local-dem", exaggeration: 1.45 });
          }
          map.easeTo({ pitch: 56, duration: 500 });
        } else {
          map.easeTo({ pitch: 0, bearing: 0, duration: 480 });
        }
      }

      function loadStudyZones() {
        fetch(API_BASE + "/api/zones", { headers: authFetchHeaders() })
          .then((r) => (r.ok ? r.json() : null))
          .then((gj) => {
            const src = map.getSource("study-zones");
            if (src && gj) src.setData(gj);
          })
          .catch(() => {});
      }

      function createArchitecturalPinElement(inBounds) {
        const accent = inBounds ? "#34D399" : "#C96442";
        const accentSoft = inBounds ? "rgba(52, 211, 153, 0.36)" : "rgba(201, 100, 66, 0.38)";
        const wrap = document.createElement("div");
        wrap.className = "arch-pin " + (inBounds ? "arch-pin-in" : "arch-pin-out");
        wrap.innerHTML =
          '<div class="arch-pin-inner">' +
            '<svg viewBox="0 0 36 48" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">' +
              '<circle class="arch-pin-pulse" cx="18" cy="43" r="4.5" stroke="' + accent + '" stroke-width="1.25" fill="' + accentSoft + '" />' +
              '<line x1="11.5" y1="43" x2="15.2" y2="43" stroke="#F4F1E8" stroke-width="1.2" />' +
              '<line x1="20.8" y1="43" x2="24.5" y2="43" stroke="#F4F1E8" stroke-width="1.2" />' +
              '<circle cx="18" cy="43" r="2.2" fill="' + accent + '" stroke="#121715" stroke-width="1" />' +
              '<line x1="18" y1="27" x2="18" y2="41" stroke="#F4F1E8" stroke-width="2.4" />' +
              '<line x1="18" y1="27" x2="18" y2="41" stroke="#121715" stroke-width="1.15" />' +
              '<polygon points="18,2 30,14 18,27 6,14" fill="#121715" stroke="#F4F1E8" stroke-width="1.5" stroke-linejoin="miter" />' +
              '<polygon points="18,6 26,14 18,23 10,14" fill="none" stroke="rgba(244,241,232,0.28)" stroke-width="0.85" />' +
              '<polygon points="18,9.5 22.5,14 18,18.5 13.5,14" fill="' + accent + '" />' +
            "</svg>" +
          "</div>";
        return wrap;
      }

      function applyStudioTheme(themeMode) {
        state.studioTheme = themeMode === "dark" ? "dark" : "light";
        document.body.classList.toggle("studio-theme-light", state.studioTheme === "light");
      }

      function applySelectedMarker(lon, lat, inBounds) {
        if (selectedMarker) {
          selectedMarker.remove();
          selectedMarker = null;
        }
        const src = map.getSource("selected-pin");
        if (lon === null || lat === null || !Number.isFinite(Number(lon)) || !Number.isFinite(Number(lat))) {
          state.selectedPin = null;
          if (src) src.setData({ type: "FeatureCollection", features: [] });
          return;
        }
        const numLon = Number(lon);
        const numLat = Number(lat);
        const inside = inBounds !== false;
        state.selectedPin = { lon: numLon, lat: numLat, inBounds: inside };
        if (src) {
          src.setData({
            type: "FeatureCollection",
            features: [{
              type: "Feature",
              properties: { inBounds: inside },
              geometry: { type: "Point", coordinates: [numLon, numLat] },
            }],
          });
        }
        selectedMarker = new maplibregl.Marker({
          element: createArchitecturalPinElement(inside),
          anchor: "bottom",
          offset: [0, 5],
        })
          .setLngLat([numLon, numLat])
          .addTo(map);
      }

      map.on("load", () => {
        mapLoaded = true;
        ensureLegalHatchPatterns();
        loadStudyZones();
        loadCotos();
        loadFindings();
        applyBasemap(state.basemap);
        applyCotosVisibility(state.showCotos);
        applyImprovingSectors(state.improvingSectors);
        if (state.selectedPin) {
          applySelectedMarker(state.selectedPin.lon, state.selectedPin.lat, state.selectedPin.inBounds);
        }
        postRN({ type: "bearingChange", bearing: map.getBearing() || 0 });
        postRN({ type: "ready" });
      });

      function resyncSelectedMarker() {
        if (state.selectedPin && selectedMarker) {
          selectedMarker.setLngLat([state.selectedPin.lon, state.selectedPin.lat]);
        }
      }
      map.on("moveend", resyncSelectedMarker);
      map.on("idle", resyncSelectedMarker);

      if (typeof ResizeObserver !== "undefined") {
        const mapEl = document.getElementById("map");
        if (mapEl) {
          let lastW = 0, lastH = 0;
          const ro = new ResizeObserver(() => {
            const w = mapEl.clientWidth || 0;
            const h = mapEl.clientHeight || 0;
            if (w > 0 && h > 0 && (w !== lastW || h !== lastH)) {
              lastW = w;
              lastH = h;
              map.resize();
              if (state.selectedPin && selectedMarker) {
                selectedMarker.setLngLat([state.selectedPin.lon, state.selectedPin.lat]);
              }
            }
          });
          ro.observe(mapEl);
        }
      }

      let lastSentBearing = -999;
      map.on("rotate", () => {
        const b = map.getBearing() || 0;
        if (Math.abs(b - lastSentBearing) >= 1.5) {
          lastSentBearing = b;
          postRN({ type: "bearingChange", bearing: b });
        }
      });
      map.on("rotateend", () => {
        const b = map.getBearing() || 0;
        lastSentBearing = b;
        postRN({ type: "bearingChange", bearing: b });
      });

      // Never mutate map.setTerrain() inside an active pitch gesture (freezes MapLibre on mobile WKWebView).
      function syncPitchModeFromGesture(isEnd) {
        if (Date.now() < programmaticPitchUntil) return;
        const p = map.getPitch() || 0;
        if (lastReportedIs3D && p < 6) {
          lastReportedIs3D = false;
          state.is3D = false;
          postRN({ type: "pitchModeChange", is3D: false });
        } else if (!lastReportedIs3D && p >= 10) {
          lastReportedIs3D = true;
          state.is3D = true;
          postRN({ type: "pitchModeChange", is3D: true });
        }
        if (isEnd && state.is3D && !map.getTerrain()) {
          if (terrainRestoreTimer) clearTimeout(terrainRestoreTimer);
          terrainRestoreTimer = setTimeout(() => {
            terrainRestoreTimer = null;
            if (state.is3D && !map.getTerrain()) {
              map.setTerrain({ source: "local-dem", exaggeration: 1.45 });
            }
          }, 80);
        }
      }
      map.on("pitch", () => syncPitchModeFromGesture(false));
      map.on("pitchend", () => syncPitchModeFromGesture(true));

      map.on("click", (e) => {
        const lon = e.lngLat.lng;
        const lat = e.lngLat.lat;
        postRN({ type: "mapTap", lon, lat });
      });

      window.__boletariaBridge = function (msg) {
        if (!msg || !msg.type) return;
        if (msg.type === "setState") {
          const nextLayer = msg.layer || state.layer;
          const nextHour = Number.isFinite(Number(msg.hourSolar)) ? Number(msg.hourSolar) : state.hourSolar;
          const changed =
            msg.species !== state.species ||
            msg.date !== state.date ||
            msg.scenario !== state.scenario ||
            Boolean(msg.live) !== state.live ||
            nextLayer !== state.layer ||
            nextHour !== state.hourSolar;
          const dateChanged = msg.date !== state.date;
          state.species = msg.species || state.species;
          state.date = msg.date || state.date;
          state.scenario = msg.scenario || state.scenario;
          state.live = Boolean(msg.live);
          state.layer = nextLayer;
          state.hourSolar = nextHour;
          if (dateChanged && mapLoaded) syncCotosLegalDateFilters();
          if (changed && mapLoaded) refreshOverlay(false);
        } else if (msg.type === "setBasemap") {
          state.basemap = msg.basemap || "satellite_pro";
          if (mapLoaded) applyBasemap(state.basemap);
        } else if (msg.type === "setStudioTheme") {
          applyStudioTheme(msg.studioTheme);
        } else if (msg.type === "setShowCotos") {
          state.showCotos = Boolean(msg.showCotos);
          if (mapLoaded) applyCotosVisibility(state.showCotos);
        } else if (msg.type === "setImprovingSectors") {
          state.improvingSectors = Array.isArray(msg.sectors) ? msg.sectors : [];
          if (mapLoaded) applyImprovingSectors(state.improvingSectors);
        } else if (msg.type === "set3D") {
          if (mapLoaded) set3D(msg.enabled);
        } else if (msg.type === "flyTo") {
          map.resize();
          map.flyTo({
            center: msg.center,
            zoom: msg.zoom || 12.2,
            pitch: state.is3D ? (msg.pitch ?? 56) : 0,
            bearing: state.is3D ? (msg.bearing ?? -14) : 0,
            duration: 900,
          });
        } else if (msg.type === "focusPointWithPadding") {
          map.stop();
          const mapH = (map.getContainer() && map.getContainer().clientHeight) || 680;
          const rawPadBottom = Math.max(0, Number(msg.bottomPx) || 0);
          const safePadBottom = Math.min(rawPadBottom, Math.round(mapH * 0.56));
          map.setPadding({ top: 82, bottom: safePadBottom, left: 0, right: 0 });
          const easeOpts = {
            center: [msg.lon, msg.lat],
            duration: 520,
          };
          if (Number.isFinite(Number(msg.zoom))) {
            easeOpts.zoom = Number(msg.zoom);
          }
          map.easeTo(easeOpts);
        } else if (msg.type === "setMapPadding") {
          map.stop();
          const mapH = (map.getContainer() && map.getContainer().clientHeight) || 680;
          const rawPadBottom = Math.max(0, Number(msg.bottomPx) || 0);
          const safePadBottom = Math.min(rawPadBottom, Math.round(mapH * 0.56));
          if (safePadBottom === 0) {
            map.setPadding({ top: 0, bottom: 0, left: 0, right: 0 });
          } else {
            map.easeTo({
              padding: { top: 82, bottom: safePadBottom, left: 0, right: 0 },
              duration: 300,
            });
          }
        } else if (msg.type === "projectDrawnPoints") {
          const pts = Array.isArray(msg.points) ? msg.points : [];
          const geo = [];
          for (let i = 0; i < pts.length; i++) {
            const p = pts[i];
            if (!p || !Number.isFinite(p.x) || !Number.isFinite(p.y)) continue;
            const ll = map.unproject([p.x, p.y]);
            if (ll && Number.isFinite(ll.lng) && Number.isFinite(ll.lat)) {
              geo.push({ lon: ll.lng, lat: ll.lat });
            }
          }
          if (geo.length >= 3) {
            let minLon = Infinity, maxLon = -Infinity, minLat = Infinity, maxLat = -Infinity;
            for (let i = 0; i < geo.length; i++) {
              if (geo[i].lon < minLon) minLon = geo[i].lon;
              if (geo[i].lon > maxLon) maxLon = geo[i].lon;
              if (geo[i].lat < minLat) minLat = geo[i].lat;
              if (geo[i].lat > maxLat) maxLat = geo[i].lat;
            }
            const midLon = (minLon + maxLon) * 0.5;
            const midLat = (minLat + maxLat) * 0.5;
            const cosLat = Math.max(0.2, Math.cos((midLat * Math.PI) / 180));
            const kmPerDegLat = 111.32;
            const kmPerDegLon = 111.32 * cosLat;

            let sumDist = 0;
            for (let i = 0; i < geo.length; i++) {
              const dx = (geo[i].lon - midLon) * kmPerDegLon;
              const dy = (geo[i].lat - midLat) * kmPerDegLat;
              sumDist += Math.hypot(dx, dy);
            }
            const meanR = sumDist / geo.length;
            const spanX = ((maxLon - minLon) * kmPerDegLon) * 0.5;
            const spanY = ((maxLat - minLat) * kmPerDegLat) * 0.5;
            const boxR = (spanX + spanY) * 0.5;
            // Blend mean radial distance & bounding box radius so unclosed/slightly oval strokes fit naturally
            const estR = 0.55 * boxR + 0.45 * meanR;
            const clampedR = Math.max(0.05, Math.min(8.0, Math.round(estR * 100) / 100));

            // Detect whether the drawn stroke is roughly circular or a custom freeform polygon
            let varSum = 0;
            for (let i = 0; i < geo.length; i++) {
              const dx = (geo[i].lon - midLon) * kmPerDegLon;
              const dy = (geo[i].lat - midLat) * kmPerDegLat;
              const d = Math.hypot(dx, dy);
              varSum += (d - meanR) * (d - meanR);
            }
            const stdR = Math.sqrt(varSum / geo.length);
            const cv = meanR > 1e-4 ? stdR / meanR : 0;
            const aspect = Math.max(spanX, spanY) > 1e-4 ? Math.min(spanX, spanY) / Math.max(spanX, spanY) : 1;
            const suggestedShape = aspect >= 0.72 && cv <= 0.22 ? "circle" : "polygon";

            const polyRing = geo.map((g) => [Number(g.lon.toFixed(5)), Number(g.lat.toFixed(5))]);
            if (polyRing.length >= 3) {
              const first = polyRing[0];
              const last = polyRing[polyRing.length - 1];
              if (first[0] !== last[0] || first[1] !== last[1]) {
                polyRing.push([first[0], first[1]]);
              }
            }

            postRN({
              type: "drawnCircleFitted",
              lon: midLon,
              lat: midLat,
              radiusKm: clampedR,
              suggestedShape,
              polygon: polyRing,
            });
          }
        } else if (msg.type === "resetNorth") {
          map.easeTo({ bearing: 0, duration: 480 });
        } else if (msg.type === "setActiveCustomZone") {
          const src = map.getSource("custom-zones");
          if (!src) return;
          if (!msg.zone) {
            src.setData({ type: "FeatureCollection", features: [] });
          } else {
            const z = msg.zone;
            const ring =
              z.shape === "polygon" && Array.isArray(z.polygon) && z.polygon.length >= 4
                ? z.polygon
                : buildGeodesicCircleRing(z.center_lon, z.center_lat, z.radius_km, 72);
            src.setData({
              type: "FeatureCollection",
              features: [{
                type: "Feature",
                properties: { id: z.id, name: z.name },
                geometry: { type: "Polygon", coordinates: [ring] },
              }],
            });
          }
        } else if (msg.type === "setPreviewCircle") {
          const src = map.getSource("custom-zone-preview");
          if (!src) return;
          if (!msg.circle) {
            src.setData({ type: "FeatureCollection", features: [] });
          } else {
            const c = msg.circle;
            const ring =
              c.shape === "polygon" && Array.isArray(c.polygon) && c.polygon.length >= 4
                ? c.polygon
                : buildGeodesicCircleRing(c.lon, c.lat, c.radiusKm, 72);
            src.setData({
              type: "FeatureCollection",
              features: [{
                type: "Feature",
                properties: { radius_km: c.radiusKm },
                geometry: { type: "Polygon", coordinates: [ring] },
              }],
            });
          }
        } else if (msg.type === "setGps") {
          if (gpsMarker) gpsMarker.remove();
          const el = document.createElement("div");
          el.className = "gps-dot";
          gpsMarker = new maplibregl.Marker({ element: el, anchor: "center" })
            .setLngLat([msg.lon, msg.lat])
            .addTo(map);
        } else if (msg.type === "setSelectedMarker") {
          applySelectedMarker(msg.lon, msg.lat, msg.inBounds);
        } else if (msg.type === "setAuthToken") {
          const nextToken = msg.authToken || null;
          const changed = nextToken !== state.authToken;
          state.authToken = nextToken;
          if (changed && mapLoaded) {
            loadStudyZones();
            loadCotos();
            loadFindings();
            refreshOverlay(true);
          }
        } else if (msg.type === "refreshFindings") {
          loadFindings();
        } else if (msg.type === "reloadOverlay") {
          if (mapLoaded) refreshOverlay(true);
        }
      };
    })();
  </script>
</body>
</html>`;
}

export const Map3DCanvas = forwardRef<Map3DCanvasHandle, Map3DCanvasProps>(
  (
    {
      apiBaseUrl,
      authToken,
      studioTheme = "light",
      species,
      date,
      scenario,
      live,
      layer,
      basemap,
      hourSolar,
      showCotos,
      improvingSectors,
      is3D,
      activeCustomZone,
      previewCircle,
      onMapTap,
      onDrawnCircleFitted,
      onBearingChange,
      onPitchModeChange,
      onMapReady,
    },
    ref
  ) => {
    const webRef = useRef<any>(null);
    const readyRef = useRef(false);
    const gestureSyncIs3DRef = useRef<boolean | null>(null);
    const latestRef = useRef({
      authToken,
      studioTheme,
      species,
      date,
      scenario,
      live,
      layer,
      basemap,
      hourSolar,
      showCotos,
      improvingSectors,
      is3D,
      activeCustomZone,
      previewCircle,
    });
    latestRef.current = {
      authToken,
      studioTheme,
      species,
      date,
      scenario,
      live,
      layer,
      basemap,
      hourSolar,
      showCotos,
      improvingSectors,
      is3D,
      activeCustomZone,
      previewCircle,
    };

    const html = useMemo(() => buildMapHtml(apiBaseUrl), [apiBaseUrl]);

    useEffect(() => {
      readyRef.current = false;
    }, [apiBaseUrl]);

    const send = (msg: Record<string, unknown>) => {
      if (!webRef.current) return;
      webRef.current.injectJavaScript(
        `window.__boletariaBridge && window.__boletariaBridge(${JSON.stringify(msg)}); true;`
      );
    };

    useImperativeHandle(ref, () => ({
      flyTo: (opts) => send({ type: "flyTo", ...opts }),
      focusPointWithPadding: (lon, lat, bottomPx, zoom) =>
        send({ type: "focusPointWithPadding", lon, lat, bottomPx, zoom }),
      setMapPadding: (bottomPx) => send({ type: "setMapPadding", bottomPx }),
      projectDrawnPoints: (points) => send({ type: "projectDrawnPoints", points }),
      resetNorth: () => send({ type: "resetNorth" }),
      set3D: (enabled) => send({ type: "set3D", enabled }),
      setGpsPosition: (lon, lat) => send({ type: "setGps", lon, lat }),
      setSelectedMarker: (lon, lat, inBounds) =>
        send({ type: "setSelectedMarker", lon, lat, inBounds }),
      refreshFindings: () => send({ type: "refreshFindings" }),
      reloadOverlay: () => send({ type: "reloadOverlay" }),
    }));

    useEffect(() => {
      if (!readyRef.current) return;
      send({
        type: "setState",
        species,
        date,
        scenario,
        live,
        layer,
        hourSolar,
      });
    }, [species, date, scenario, live, layer, hourSolar]);

    useEffect(() => {
      if (!readyRef.current) return;
      send({ type: "setAuthToken", authToken: authToken || null });
    }, [authToken]);

    useEffect(() => {
      if (!readyRef.current) return;
      send({ type: "setBasemap", basemap });
    }, [basemap]);

    useEffect(() => {
      if (!readyRef.current) return;
      send({ type: "setStudioTheme", studioTheme });
    }, [studioTheme]);

    useEffect(() => {
      if (!readyRef.current) return;
      send({ type: "setShowCotos", showCotos });
    }, [showCotos]);

    useEffect(() => {
      if (!readyRef.current) return;
      send({ type: "setImprovingSectors", sectors: improvingSectors });
    }, [improvingSectors]);

    useEffect(() => {
      if (!readyRef.current) return;
      if (gestureSyncIs3DRef.current === is3D) {
        gestureSyncIs3DRef.current = null;
        return;
      }
      gestureSyncIs3DRef.current = null;
      send({ type: "set3D", enabled: is3D });
    }, [is3D]);

    useEffect(() => {
      if (!readyRef.current) return;
      send({ type: "setActiveCustomZone", zone: activeCustomZone });
    }, [activeCustomZone]);

    useEffect(() => {
      if (!readyRef.current) return;
      send({ type: "setPreviewCircle", circle: previewCircle });
    }, [previewCircle]);

    const handleMessage = (event: WebViewMessageEvent) => {
      try {
        const payload = JSON.parse(event.nativeEvent.data);
        if (payload.type === "ready") {
          readyRef.current = true;
          const cur = latestRef.current;
          send({
            type: "setState",
            species: cur.species,
            date: cur.date,
            scenario: cur.scenario,
            live: cur.live,
            layer: cur.layer,
            hourSolar: cur.hourSolar,
          });
          send({ type: "setAuthToken", authToken: cur.authToken || null });
          send({ type: "setStudioTheme", studioTheme: cur.studioTheme });
          send({ type: "setBasemap", basemap: cur.basemap });
          send({ type: "setShowCotos", showCotos: cur.showCotos });
          send({ type: "setImprovingSectors", sectors: cur.improvingSectors });
          send({ type: "set3D", enabled: cur.is3D });
          send({ type: "setActiveCustomZone", zone: cur.activeCustomZone });
          send({ type: "setPreviewCircle", circle: cur.previewCircle });
          onMapReady?.();
        } else if (payload.type === "mapTap") {
          onMapTap(payload.lon, payload.lat);
        } else if (payload.type === "drawnCircleFitted") {
          onDrawnCircleFitted?.({
            lon: Number(payload.lon),
            lat: Number(payload.lat),
            radiusKm: Number(payload.radiusKm),
            suggestedShape: payload.suggestedShape === "polygon" ? "polygon" : "circle",
            polygon: Array.isArray(payload.polygon) ? payload.polygon : [],
          });
        } else if (payload.type === "bearingChange") {
          onBearingChange?.(Number(payload.bearing) || 0);
        } else if (payload.type === "pitchModeChange") {
          const next3D = Boolean(payload.is3D);
          if (next3D !== latestRef.current.is3D) {
            gestureSyncIs3DRef.current = next3D;
            onPitchModeChange?.(next3D);
          }
        }
      } catch {
        // Ignore malformed bridge messages
      }
    };

    return (
      <View style={styles.container}>
        <NativeWebView
          key={apiBaseUrl}
          ref={webRef}
          source={{ html, baseUrl: apiBaseUrl }}
          injectedJavaScriptBeforeContentLoaded={`window.__boletariaInitialAuthToken = ${JSON.stringify(authToken || null)}; true;`}
          originWhitelist={["*"]}
          javaScriptEnabled
          domStorageEnabled
          mixedContentMode="always"
          onMessage={handleMessage}
          style={styles.webview}
        />
      </View>
    );
  }
);

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#0f172a" },
  webview: { flex: 1, backgroundColor: "#0f172a" },
});
