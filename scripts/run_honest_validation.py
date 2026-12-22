#!/usr/bin/env python3
"""Prueba honesta: ¿aporta algo Boletáculo sobre un calendario y un mapa de arbolado?

Tres preguntas, cada una con controles que anulan la respuesta fácil:

  A. CUÁNDO  · mismo sitio y mismo día del año, OTROS años. El calendario vale 0,5 por construcción:
               solo puntúa quien sabe distinguir un año bueno de uno malo.
  B. DÓNDE   · misma fecha, otros puntos de la comarca. Citas y controles reciben el MISMO trato
               (píxel contra píxel, o máximo 3x3 contra máximo 3x3). Rival: solo tipo de árbol.
  C. TODO EL AÑO · mismo sitio, fechas al azar del mismo año. Rival: calendario aprendido con las
               citas de los demás años.

Métrica: AUC emparejado (probabilidad de que la cita puntúe más que uno de sus propios controles).
IC95 por bootstrap de AÑOS completos: las citas de un mismo otoño comparten meteorología y no son independientes.
El modelo SUPERA a su rival solo si el IC95 de la diferencia queda entero por encima de 0.

Meteorología: ERA5 (lluvia, viento) y ERA5-Land (temperatura, suelo), leídos del archivo público de
Open-Meteo en AWS, sin claves. Si existe el histórico de AEMET en disco se evalúa además la fusión.

Límite conocido: los umbrales del modelo se ajustaron con estas mismas citas, así que el resultado es,
si acaso, optimista. Para citas no usadas en el ajuste: scripts/run_external_validation.py. La prueba
definitiva son salidas de campo nuevas, con positivos y negativos.

Uso:  pip install omfiles requests && PYTHONPATH=src python3 scripts/run_honest_validation.py
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import maximum_filter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from boletus_madrid.config import DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.geo.crs import wgs84_to_utm30n
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.model.engine import _doy_to_solar_key
from boletus_madrid.model.suitability import compute_dynamic_fruiting, compute_static_habitat
from boletus_madrid.weather.aemet import blend_station_days, fuse_aemet_with_open_meteo
from boletus_madrid.weather.downscale import downscale_microclimate
from boletus_madrid.weather.open_meteo import DailyWeatherSeries

ZONES = ("guadarrama_lozoya", "alto_guadarrama", "sierra_rincon", "sierra_oeste")
Y0, Y1 = 2010, 2026
S3 = "https://openmeteo.s3.amazonaws.com/"
CHUNK_H = 504
LAST_YEAR_FILE = 2021
VARS = {
    "t2m": ("copernicus_era5_land/temperature_2m", 0.1),
    "st": ("copernicus_era5_land/soil_temperature_0_to_7cm", 0.1),
    "sm": ("copernicus_era5_land/soil_moisture_0_to_7cm", 0.1),
    "p": ("copernicus_era5/precipitation", 0.25),
    "u": ("copernicus_era5/wind_u_component_10m", 0.25),
    "v": ("copernicus_era5/wind_v_component_10m", 0.25),
}
SEED = 20261222
N_SPACE = 40
N_YEAR = 20
SEASON_WINDOW_D = 7


# --------------------------------------------------------------------------- meteorología
class _S3Range:
    """Lector mínimo por rangos HTTP, con la interfaz que espera omfiles."""

    def __init__(self) -> None:
        import requests

        self.s = requests.Session()

    def _get(self, path, **kw):
        for attempt in range(4):
            try:
                r = self.s.get(S3 + path, timeout=60, **kw)
                r.raise_for_status()
                return r
            except Exception:
                if attempt == 3:
                    raise

    def size(self, path):
        return int(self._get(path, headers={"Range": "bytes=0-0"}).headers["Content-Range"].split("/")[1])

    def cat_file(self, path, start=None, end=None, **_):
        return self._get(path, headers={"Range": f"bytes={start}-{end - 1}"}).content


def _cell(lat: float, lon: float, res: float):
    return int(round((lat + 90) / res)), int(round((lon + 180) / res))


def _read_points(path: str, res: float, pts, static: bool = False):
    from omfiles import OmFileReader

    rd = OmFileReader.from_fsspec(_S3Range(), path)
    out = []
    for lat, lon in pts:
        y, x = _cell(lat, lon, res)
        sl = (slice(y, y + 1), slice(x, x + 1)) + (() if static else (slice(0, rd.shape[2]),))
        out.append(np.asarray(rd.read_array(sl), dtype=np.float32).ravel())
    return out


def _hargreaves(tmean, tmin, tmax, lat, doys):
    """ET0 diaria (mm) a partir de temperaturas; ERA5 abierto no trae ET0 directa."""
    phi = np.radians(lat)
    dr = 1 + 0.033 * np.cos(2 * np.pi * doys / 365)
    dec = 0.409 * np.sin(2 * np.pi * doys / 365 - 1.39)
    ws = np.arccos(-np.tan(phi) * np.tan(dec))
    ra = 24 * 60 / np.pi * 0.0820 * dr * (ws * np.sin(phi) * np.sin(dec) + np.cos(phi) * np.cos(dec) * np.sin(ws))
    return np.maximum(0.0, 0.0023 * 0.408 * ra * (tmean + 17.8) * np.sqrt(np.maximum(tmax - tmin, 0.0)))


def load_weather(zones_cfg) -> dict:
    """Series diarias 2010-2026 por comarca (centro de la zona, como en producción)."""
    pts = [
        (0.5 * (zones_cfg[z].bbox_wgs84.min_lat + zones_cfg[z].bbox_wgs84.max_lat),
         0.5 * (zones_cfg[z].bbox_wgs84.min_lon + zones_cfg[z].bbox_wgs84.max_lon))
        for z in ZONES
    ]
    cache = DATA_DIR / "weather_cache" / f"honest_era5_{Y0}_{Y1}.npz"
    if not cache.exists():
        t0 = int(datetime(Y0, 1, 1, tzinfo=timezone.utc).timestamp() // 3600)
        t1 = int(datetime(Y1 + 1, 1, 1, tzinfo=timezone.utc).timestamp() // 3600)
        split = int(datetime(LAST_YEAR_FILE + 1, 1, 1, tzinfo=timezone.utc).timestamp() // 3600)
        last = min(t1, int(datetime.now(timezone.utc).timestamp() // 3600))
        jobs = []
        for v, (path, res) in VARS.items():
            for y in range(Y0, LAST_YEAR_FILE + 1):
                h = int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp() // 3600)
                jobs.append((v, h, f"data/{path}/year_{y}.om", res))
            for c in range(split // CHUNK_H, last // CHUNK_H + 1):
                jobs.append((v, c * CHUNK_H, f"data/{path}/chunk_{c}.om", res))
        hourly = {v: np.full((len(pts), t1 - t0), np.nan, dtype=np.float32) for v in VARS}

        def _run(job):
            try:
                return job, _read_points(job[2], job[3], pts)
            except Exception as exc:  # el último bloque puede no existir todavía
                return job, exc

        failed = []
        with ThreadPoolExecutor(12) as pool:
            for (v, h0, path, _), res in pool.map(_run, jobs):
                if isinstance(res, Exception):
                    failed.append(path)
                    continue
                for i, arr in enumerate(res):
                    a, b = max(h0, t0), min(h0 + len(arr), t1)
                    seg = arr[a - h0 : b - h0]
                    dst = hourly[v][i, a - t0 : b - t0]
                    dst[np.isfinite(seg)] = seg[np.isfinite(seg)]
        if len(failed) > len(VARS):
            raise RuntimeError(f"Faltan {len(failed)} ficheros ERA5, p. ej. {failed[:3]}")
        elev = [float(a[0]) for a in _read_points("data/copernicus_era5_land/static/HSURF.om", 0.1, pts, static=True)]
        day = {v: a.reshape(len(pts), -1, 24) for v, a in hourly.items()}
        spd = np.hypot(day["u"], day["v"]) * 3.6
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            cache, elev=elev, precip=day["p"].sum(2), t=day["t2m"].mean(2), tmin=day["t2m"].min(2),
            tmax=day["t2m"].max(2), st=day["st"].mean(2), sm=day["sm"].mean(2), wmean=spd.mean(2), wmax=spd.max(2),
        )
    d = np.load(cache)
    n = d["t"].shape[1]
    d0 = date(Y0, 1, 1)
    dates = [(d0 + timedelta(days=i)).isoformat() for i in range(n)]
    doys = np.array([date.fromisoformat(x).timetuple().tm_yday for x in dates])
    out = {}
    for i, z in enumerate(ZONES):
        ok = np.isfinite(d["t"][i] + d["sm"][i] + d["st"][i] + d["precip"][i] + d["wmean"][i])
        end = int(np.flatnonzero(ok)[-1]) + 1
        if not ok[:end].all():
            raise RuntimeError(f"Huecos en ERA5 para {z}")
        s = slice(0, end)
        out[z] = DailyWeatherSeries(
            dates=dates[:end], precip_mm=d["precip"][i][s].astype(float), temp_2m_c=d["t"][i][s].astype(float),
            soil_temp_c=d["st"][i][s].astype(float), soil_moisture=d["sm"][i][s].astype(float),
            wind_kmh=d["wmean"][i][s].astype(float),
            et0_mm=_hargreaves(d["t"][i][s], d["tmin"][i][s], d["tmax"][i][s], pts[i][0], doys[s]),
            ref_elevation_m=float(d["elev"][i]), source="era5", temp_min_c=d["tmin"][i][s].astype(float),
        )
    return out


def _window(s: DailyWeatherSeries, i: int) -> DailyWeatherSeries:
    a = slice(i - 28, i + 1)
    return replace(
        s, dates=s.dates[a], precip_mm=s.precip_mm[a], temp_2m_c=s.temp_2m_c[a], soil_temp_c=s.soil_temp_c[a],
        soil_moisture=s.soil_moisture[a], wind_kmh=s.wind_kmh[a], et0_mm=s.et0_mm[a], temp_min_c=s.temp_min_c[a],
        wind_dir_deg=None,
    )


# --------------------------------------------------------------------------- modelo (código de producción)
class Zone:
    def __init__(self, zid, profiles):
        self.grid, self.static = load_raster_stack(DATA_DIR / "zones" / zid, fires=False)
        self.profiles = profiles
        self.solar = {k: (float(np.mean(v)), float(np.std(v))) for k, v in self.static.items() if k.startswith("solar_")}
        self._h = {}

    def rc(self, lon, lat):
        ux, uy = wgs84_to_utm30n(lon, lat)
        r, c = self.grid.xy_to_rowcol(float(ux), float(uy))
        r, c = int(np.rint(r)), int(np.rint(c))
        return (r, c) if 1 <= r < self.grid.height - 1 and 1 <= c < self.grid.width - 1 else None

    def habitat(self, sp, iso):
        key = (sp, _doy_to_solar_key(iso)[1])
        if key not in self._h:
            self._h[key] = compute_static_habitat(self.static, self.profiles[sp], season_solar_key=key[1])
        return self._h[key]

    def score(self, sp, iso, wx, rows=None, cols=None):
        """(final, dinámico). Sin rows/cols, para toda la malla."""
        key = _doy_to_solar_key(iso)[1]
        hab = self.habitat(sp, iso)["static_habitat"]
        st = self.static
        if rows is not None:
            st = {k: v[rows, cols] for k, v in st.items()}
            hab = hab[rows, cols]
        mc = downscale_microclimate(st, wx, solar_key=key, solar_stats=self.solar[key])
        dyn = compute_dynamic_fruiting(hab, mc, self.profiles[sp])
        return dyn["final_suitability"], dyn["dynamic_fruiting"]


# --------------------------------------------------------------------------- estadística
def _matched(pos, ctrl) -> float:
    c = np.asarray(ctrl, dtype=float)
    return float(np.mean((pos > c) + 0.5 * (pos == c)))


def _summ(rows, name, rival=None, n_boot=4000):
    """AUC emparejado medio e IC95 por años; con rival, también la diferencia pareada."""
    rows = [r for r in rows if name in r and (rival is None or rival in r)]
    ev = {}
    for r in rows:
        ev.setdefault(r["year"], []).append((r[name], r[rival] if rival else 0.5))
    sums = np.array([np.sum(v, axis=0) for v in ev.values()])
    cnt = np.array([len(v) for v in ev.values()], dtype=float)
    idx = np.random.default_rng(SEED).integers(0, len(cnt), size=(n_boot, len(cnt)))
    boot = sums[idx].sum(1) / cnt[idx].sum(1)[:, None]
    mean = sums.sum(0) / cnt.sum()

    def ci(x):
        return [round(float(q), 3) for q in np.percentile(x, [2.5, 97.5])]

    out = {"auc": round(float(mean[0]), 3), "ic95": ci(boot[:, 0]), "citas": len(rows), "anios": len(cnt)}
    if rival:
        diff = ci(boot[:, 0] - boot[:, 1])
        out.update(rival=rival, auc_rival=round(float(mean[1]), 3), diferencia=round(float(mean[0] - mean[1]), 3),
                   ic95_diferencia=diff, supera=bool(diff[0] > 0))
    return out


def main() -> None:
    zones_cfg = load_zones_config()
    profiles = load_species_profiles()
    weather = {"era5": load_weather(zones_cfg)}
    fused = {}
    hist_dir = DATA_DIR / "weather_cache" / "aemet_historical"
    for z in ZONES:
        cfg, b = zones_cfg[z], zones_cfg[z].bbox_wgs84
        ref_elev = float(cfg.ref_station["elev_m"])
        files = {st["idema"]: hist_dir / f"aemet_hist_{st['idema']}_2010_2026.json" for st in cfg.stations}
        days = {k: json.loads(f.read_text(encoding="utf-8")) for k, f in files.items() if f.exists()}
        if len(days) == len(files):  # la misma mezcla de estaciones que usa la app
            # fetch_aemet_historical.py guarda la mínima como «tmin_c»; la app lee «temp_min_c»
            keep = {"precip_mm": "precip_mm", "temp_2m_c": "temp_2m_c", "tmin_c": "temp_min_c", "temp_min_c": "temp_min_c", "wind_kmh": "wind_kmh"}
            days = {k: {d: {n: r[v] for v, n in keep.items() if v in r} for d, r in h.items()} for k, h in days.items()}
            obs = blend_station_days(days, cfg.stations, 0.5 * (b.min_lat + b.max_lat), 0.5 * (b.min_lon + b.max_lon), ref_elev)
            fused[z] = fuse_aemet_with_open_meteo(weather["era5"][z], obs, station_elev_m=ref_elev)
    if len(fused) == len(ZONES):
        weather["aemet"] = fused
    zones = {z: Zone(z, profiles) for z in ZONES}
    index = {z: {d: i for i, d in enumerate(weather["era5"][z].dates)} for z in ZONES}

    recs, seen = [], set()
    for r in json.loads((DATA_DIR / "validation" / "gbif_boletus_madrid_all.json").read_text(encoding="utf-8")):
        iso = str(r["eventDate"])[:10]
        key = (r["species_key"], round(r["lat"], 3), round(r["lon"], 3), iso)
        if key in seen:
            continue
        seen.add(key)
        for z in ZONES:
            b = zones_cfg[z].bbox_wgs84
            if b.min_lon <= r["lon"] <= b.max_lon and b.min_lat <= r["lat"] <= b.max_lat:
                rc = zones[z].rc(r["lon"], r["lat"])
                if rc and index[z].get(iso, -1) >= 28:
                    recs.append(dict(z=z, sp=r["species_key"], iso=iso, rc=rc, unc=r.get("uncertainty_m")))
                break
    doy = np.array([date.fromisoformat(r["iso"]).timetuple().tm_yday for r in recs])
    year = np.array([int(r["iso"][:4]) for r in recs])
    spp = np.array([r["sp"] for r in recs])

    def calendar(sp, yr, days, bw=15.0):
        ref = doy[(year != yr) & (spp == sp)]
        d = np.abs(ref[:, None] - np.atleast_1d(days))
        d = np.minimum(d, 365 - d)
        return np.exp(-(d ** 2) / (2 * bw * bw)).mean(0)

    rng = np.random.default_rng(SEED)
    when, where, allyear = [], [], []
    for k, r in enumerate(recs):
        z, sp, iso = zones[r["z"]], r["sp"], r["iso"]
        idx = index[r["z"]]
        base = dict(year=int(iso[:4]), sp=sp, month=int(iso[5:7]), unc=r["unc"], z=r["z"])
        rr, cc = np.array([r["rc"][0]]), np.array([r["rc"][1]])
        d = date.fromisoformat(iso)

        other = []
        for y in range(Y0, Y1 + 1):
            if y == d.year:
                continue
            mid = date(y, 1, 1) + timedelta(days=int(doy[k]) - 1)
            for off in (-SEASON_WINDOW_D, 0, SEASON_WINDOW_D):
                c = (mid + timedelta(days=off)).isoformat()
                if idx.get(c, -1) >= 28:
                    other.append(c)
        jan1 = date(d.year, 1, 1)
        rand = [(jan1 + timedelta(days=int(x))).isoformat() for x in rng.integers(0, 365, N_YEAR * 2)]
        rand = [c for c in rand if idx.get(c, -1) >= 28][:N_YEAR]

        a_row, c_row = dict(base), dict(base)
        for w, series in weather.items():
            ser = series[r["z"]]

            def f(x):
                return float(z.score(sp, x, _window(ser, idx[x]), rr, cc)[1][0])

            pos = f(iso)
            a_row[f"boletaculo_{w}"] = _matched(pos, [f(x) for x in other])
            c_row[f"boletaculo_{w}"] = _matched(pos, [f(x) for x in rand])
            # Regla mínima con la misma meteo: lluvia acumulada en la ventana de 29 días del modelo
            i = idx[iso]

            def rain(j):
                return float(ser.precip_mm[j - 28 : j + 1].sum())

            a_row[f"solo_lluvia_{w}"] = _matched(rain(i), [rain(idx[x]) for x in other])
            if w == "era5":
                cal_pos = float(calendar(sp, d.year, doy[k])[0])
                cd = [date.fromisoformat(x).timetuple().tm_yday for x in rand]
                cal = calendar(sp, d.year, np.array(cd))
                c_row["calendario"] = _matched(cal_pos, cal)
                c_row["calendario_x_boletaculo"] = _matched(cal_pos * pos, cal * np.array([f(x) for x in rand]))
        when.append(a_row)
        allyear.append(c_row)

        b_row = dict(base)
        gr = rng.integers(1, z.grid.height - 1, N_SPACE * 12)
        gc = rng.integers(1, z.grid.width - 1, N_SPACE * 12)
        host = z.habitat(sp, iso)["host_score"]
        forest = host[gr, gc] > 0.01
        final = z.score(sp, iso, _window(weather["era5"][r["z"]], idx[iso]))[0]
        r0, c0 = r["rc"]
        for tag, sel in (("comarca", slice(0, N_SPACE)), ("bosque", np.flatnonzero(forest)[:N_SPACE])):
            for patch in ("pixel", "3x3"):
                F, H = (final, host) if patch == "pixel" else (maximum_filter(final, 3), maximum_filter(host, 3))
                b_row[f"boletaculo_{tag}_{patch}"] = _matched(F[r0, c0], F[gr[sel], gc[sel]])
                b_row[f"solo_arbol_{tag}_{patch}"] = _matched(H[r0, c0], H[gr[sel], gc[sel]])
        where.append(b_row)

    def autumn(rows):
        return [x for x in rows if 9 <= x["month"] <= 12]

    out = {
        "generado": date.today().isoformat(),
        "meteo": sorted(weather),
        "n_citas": len(recs),
        "criterio": "supera = IC95 de la diferencia pareada entero por encima de 0",
        "A_cuando_mismo_dia_otros_anios": {},
        "B_donde_misma_fecha": {},
        "C_todo_el_anio": {},
    }
    for w in weather:
        A = out["A_cuando_mismo_dia_otros_anios"]
        m = f"boletaculo_{w}"
        A[f"{w}_todas"] = _summ(when, m)
        A[f"{w}_otono"] = _summ(autumn(when), m)
        A[f"{w}_primavera_verano"] = _summ([x for x in when if x["month"] < 9], m)
        A[f"{w}_vs_solo_lluvia"] = _summ(when, m, f"solo_lluvia_{w}")
        for sp in profiles:
            sub = [x for x in when if x["sp"] == sp]
            if len(sub) >= 8:
                A[f"{w}_{sp}"] = _summ(sub, m)
    if "aemet" in weather:  # lo que se gana, con su margen, por usar estaciones en vez de ERA5
        out["A_cuando_mismo_dia_otros_anios"]["aemet_vs_era5"] = _summ(when, "boletaculo_aemet", "boletaculo_era5")
        out["C_todo_el_anio"]["aemet_vs_era5"] = _summ(allyear, "boletaculo_aemet", "boletaculo_era5")
    for tag in ("comarca", "bosque"):
        for patch in ("pixel", "3x3"):
            out["B_donde_misma_fecha"][f"{tag}_{patch}"] = _summ(
                where, f"boletaculo_{tag}_{patch}", f"solo_arbol_{tag}_{patch}")
    good = [x for x in where if x["unc"] is not None and x["unc"] <= 100]
    out["B_donde_misma_fecha"]["comarca_pixel_gps_100m"] = _summ(
        good, "boletaculo_comarca_pixel", "solo_arbol_comarca_pixel")
    for w in weather:
        out["C_todo_el_anio"][f"{w}_vs_calendario"] = _summ(allyear, f"boletaculo_{w}", "calendario")
    out["C_todo_el_anio"]["combinado_vs_calendario"] = _summ(allyear, "calendario_x_boletaculo", "calendario")

    path = DATA_DIR / "validation" / "honest_validation.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for sec in ("A_cuando_mismo_dia_otros_anios", "B_donde_misma_fecha", "C_todo_el_anio"):
        print(f"\n{sec}")
        for k, v in out[sec].items():
            extra = f" | {v['rival']}={v['auc_rival']:.3f} dif={v['diferencia']:+.3f} {v['ic95_diferencia']} supera={v['supera']}" if "rival" in v else ""
            print(f"  {k:28s} AUC={v['auc']:.3f} {v['ic95']} n={v['citas']}/{v['anios']}a{extra}")


if __name__ == "__main__":
    main()
