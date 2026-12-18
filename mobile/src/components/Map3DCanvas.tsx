import React, { forwardRef, useEffect, useImperativeHandle, useMemo, useRef } from "react";
import { StyleSheet, View } from "react-native";
import { WebView, WebViewMessageEvent } from "react-native-webview";
import { CustomZone, SpeciesId } from "../types";

const NativeWebView = WebView as unknown as React.ComponentType<any>;

export interface Map3DCanvasHandle {
  flyTo: (opts: {
    center: [number, number];
    zoom?: number;
    pitch?: number;
    bearing?: number;
  }) => void;
  set3D: (enabled: boolean) => void;
  setGpsPosition: (lon: number, lat: number) => void;
  setSelectedMarker: (lon: number | null, lat: number | null, inBounds?: boolean) => void;
  refreshFindings: () => void;
  reloadOverlay: () => void;
}

interface Props {
  apiBaseUrl: string;
  species: SpeciesId;
  date: string;
  scenario: string;
  live: boolean;
  is3D: boolean;
  activeCustomZone: CustomZone | null;
  previewCircle: { lon: number; lat: number; radiusKm: number } | null;
  pickMode: boolean;
  onMapTap: (lon: number, lat: number) => void;
  onPickCenter: (lon: number, lat: number) => void;
  onMapReady?: () => void;
}

function buildMapHtml(apiBaseUrl: string): string {
  const safeBase = JSON.stringify(apiBaseUrl.replace(/\/+$/, ""));
  return `<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <link href="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css" rel="stylesheet" />
  <script src="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js"></script>
  <style>
    * { box-sizing: border-box; }
    html, body, #map { margin: 0; padding: 0; width: 100%; height: 100%; background: #0f172a; overflow: hidden; }
    .coto-pill {
      background: rgba(25, 25, 24, 0.84);
      color: #f4f1e8;
      border: 1px solid rgba(251, 191, 36, 0.52);
      border-radius: 999px;
      padding: 2px 7px;
      font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif;
      font-size: 10px;
      font-weight: 600;
      white-space: nowrap;
      pointer-events: none;
    }
    .coto-pill.prohibited {
      border-color: rgba(248, 113, 113, 0.65);
      color: #fecaca;
    }
    .gps-dot {
      width: 16px;
      height: 16px;
      border-radius: 999px;
      background: #38bdf8;
      border: 3px solid #ffffff;
      box-shadow: 0 0 0 6px rgba(56, 189, 248, 0.28), 0 2px 6px rgba(0,0,0,0.45);
    }
  </style>
</head>
<body>
  <div id="map"></div>
  <script>
    (function () {
      const API_BASE = ${safeBase};
      const STUDY_BOUNDS = [-4.62, 40.18, -3.32, 41.22];
      let state = {
        species: "edulis",
        date: new Date().toISOString().slice(0, 10),
        scenario: "climatology",
        live: true,
        is3D: true,
        pickMode: false,
        rev: 1,
      };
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
        const d = Math.max(0.1, Number(radiusKm) || 1.5) / R;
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
        const qs = new URLSearchParams({
          species: state.species,
          date: state.date,
          scenario: state.scenario,
          hour: "13",
          live: state.live ? "true" : "false",
          hide_prohibited: "true",
          _v: String(state.rev),
        });
        return API_BASE + "/tiles/layer/suitability/{z}/{x}/{y}.png?" + qs.toString();
      }

      const map = new maplibregl.Map({
        container: "map",
        center: [-3.82, 40.88],
        zoom: 11.4,
        pitch: 56,
        bearing: -18,
        maxPitch: 76,
        attributionControl: false,
        style: {
          version: 8,
          sources: {
            "local-dem": {
              type: "raster-dem",
              tiles: [API_BASE + "/tiles/terrain/{z}/{x}/{y}.png"],
              tileSize: 256,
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
            "boletus-overlay": {
              type: "raster",
              tiles: [buildLayerTileUrl()],
              tileSize: 256,
              bounds: STUDY_BOUNDS,
              minzoom: 5,
              maxzoom: 13,
            },
            "cotos-boundaries": {
              type: "geojson",
              data: { type: "FeatureCollection", features: [] },
            },
            "user-findings": {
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
            { id: "bg-dark", type: "background", paint: { "background-color": "#0f172a" } },
            { id: "pnoa-layer", type: "raster", source: "pnoa-ortho" },
            {
              id: "boletus-layer",
              type: "raster",
              source: "boletus-overlay",
              paint: { "raster-opacity": 0.92, "raster-resampling": "linear" },
            },
            {
              id: "cotos-prohibited-fill",
              type: "fill",
              source: "cotos-boundaries",
              filter: ["==", ["get", "kind"], "prohibited"],
              paint: { "fill-color": "#0f172a", "fill-opacity": 0.68 },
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

      function loadCotos() {
        fetch(API_BASE + "/api/cotos")
          .then((r) => r.json())
          .then((fc) => {
            const src = map.getSource("cotos-boundaries");
            if (src) src.setData(fc);
            while (cotoMarkers.length) cotoMarkers.pop().remove();
            (fc.features || []).forEach((feat) => {
              const p = feat.properties || {};
              if (p.label_lon === undefined || p.label_lat === undefined) return;
              const el = document.createElement("div");
              el.className = "coto-pill " + (p.kind || "coto");
              el.textContent = p.short_name || p.name || "Coto";
              const m = new maplibregl.Marker({ element: el, anchor: "center" })
                .setLngLat([p.label_lon, p.label_lat])
                .addTo(map);
              cotoMarkers.push(m);
            });
          })
          .catch(() => {});
      }

      function loadFindings() {
        fetch(API_BASE + "/api/findings")
          .then((r) => r.json())
          .then((d) => {
            const src = map.getSource("user-findings");
            if (src && d.geojson) src.setData(d.geojson);
          })
          .catch(() => {});
      }

      function refreshOverlay() {
        state.rev += 1;
        const src = map.getSource("boletus-overlay");
        if (src) src.setTiles([buildLayerTileUrl()]);
      }

      function set3D(enabled) {
        state.is3D = Boolean(enabled);
        if (state.is3D) {
          map.setTerrain({ source: "local-dem", exaggeration: 1.45 });
          map.easeTo({ pitch: 56, duration: 550 });
        } else {
          map.setTerrain(null);
          map.easeTo({ pitch: 0, bearing: 0, duration: 550 });
        }
      }

      map.on("load", () => {
        loadCotos();
        loadFindings();
        postRN({ type: "ready" });
      });

      map.on("click", (e) => {
        const lon = e.lngLat.lng;
        const lat = e.lngLat.lat;
        if (state.pickMode) {
          postRN({ type: "pickCenter", lon, lat });
          return;
        }
        postRN({ type: "mapTap", lon, lat });
      });

      window.__boletariaBridge = function (msg) {
        if (!msg || !msg.type) return;
        if (msg.type === "setState") {
          const changed =
            msg.species !== state.species ||
            msg.date !== state.date ||
            msg.scenario !== state.scenario ||
            Boolean(msg.live) !== state.live;
          state.species = msg.species || state.species;
          state.date = msg.date || state.date;
          state.scenario = msg.scenario || state.scenario;
          state.live = Boolean(msg.live);
          state.pickMode = Boolean(msg.pickMode);
          if (changed && map.isStyleLoaded()) refreshOverlay();
        } else if (msg.type === "set3D") {
          if (map.isStyleLoaded()) set3D(msg.enabled);
        } else if (msg.type === "flyTo") {
          map.flyTo({
            center: msg.center,
            zoom: msg.zoom || 12.2,
            pitch: state.is3D ? (msg.pitch ?? 56) : 0,
            bearing: state.is3D ? (msg.bearing ?? -14) : 0,
            duration: 900,
          });
        } else if (msg.type === "setActiveCustomZone") {
          const src = map.getSource("custom-zones");
          if (!src) return;
          if (!msg.zone) {
            src.setData({ type: "FeatureCollection", features: [] });
          } else {
            const z = msg.zone;
            src.setData({
              type: "FeatureCollection",
              features: [{
                type: "Feature",
                properties: { id: z.id, name: z.name },
                geometry: { type: "Polygon", coordinates: [buildGeodesicCircleRing(z.center_lon, z.center_lat, z.radius_km, 72)] },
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
            src.setData({
              type: "FeatureCollection",
              features: [{
                type: "Feature",
                properties: { radius_km: c.radiusKm },
                geometry: { type: "Polygon", coordinates: [buildGeodesicCircleRing(c.lon, c.lat, c.radiusKm, 72)] },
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
          if (selectedMarker) { selectedMarker.remove(); selectedMarker = null; }
          if (msg.lon !== null && msg.lat !== null) {
            selectedMarker = new maplibregl.Marker({ color: msg.inBounds === false ? "#f59e0b" : "#10b981" })
              .setLngLat([msg.lon, msg.lat])
              .addTo(map);
          }
        } else if (msg.type === "refreshFindings") {
          loadFindings();
        } else if (msg.type === "reloadOverlay") {
          if (map.isStyleLoaded()) refreshOverlay();
        }
      };
    })();
  </script>
</body>
</html>`;
}

export const Map3DCanvas = forwardRef<Map3DCanvasHandle, Props>(
  (
    {
      apiBaseUrl,
      species,
      date,
      scenario,
      live,
      is3D,
      activeCustomZone,
      previewCircle,
      pickMode,
      onMapTap,
      onPickCenter,
      onMapReady,
    },
    ref
  ) => {
    const webRef = useRef<any>(null);
    const readyRef = useRef(false);

    const html = useMemo(() => buildMapHtml(apiBaseUrl), [apiBaseUrl]);

    const send = (msg: Record<string, unknown>) => {
      if (!webRef.current) return;
      webRef.current.injectJavaScript(
        `window.__boletariaBridge && window.__boletariaBridge(${JSON.stringify(msg)}); true;`
      );
    };

    useImperativeHandle(ref, () => ({
      flyTo: (opts) => send({ type: "flyTo", ...opts }),
      set3D: (enabled) => send({ type: "set3D", enabled }),
      setGpsPosition: (lon, lat) => send({ type: "setGps", lon, lat }),
      setSelectedMarker: (lon, lat, inBounds) =>
        send({ type: "setSelectedMarker", lon, lat, inBounds }),
      refreshFindings: () => send({ type: "refreshFindings" }),
      reloadOverlay: () => send({ type: "reloadOverlay" }),
    }));

    useEffect(() => {
      if (!readyRef.current) return;
      send({ type: "setState", species, date, scenario, live, pickMode });
    }, [species, date, scenario, live, pickMode]);

    useEffect(() => {
      if (!readyRef.current) return;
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
          send({ type: "setState", species, date, scenario, live, pickMode });
          send({ type: "set3D", enabled: is3D });
          send({ type: "setActiveCustomZone", zone: activeCustomZone });
          send({ type: "setPreviewCircle", circle: previewCircle });
          onMapReady?.();
        } else if (payload.type === "mapTap") {
          onMapTap(payload.lon, payload.lat);
        } else if (payload.type === "pickCenter") {
          onPickCenter(payload.lon, payload.lat);
        }
      } catch {
        // Ignore malformed bridge messages
      }
    };

    return (
      <View style={styles.container}>
        <NativeWebView
          ref={webRef}
          source={{ html, baseUrl: apiBaseUrl }}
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
