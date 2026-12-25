#!/usr/bin/env python3
"""Prueba externa del «cuándo»: citas del centro de España que NO se usaron para ajustar el modelo.

Descarga de GBIF las 4 especies (40,0–42,6 N; 7,0–1,6 O; 2010–2026), descarta las que ya están en el
fichero de Madrid del repo y las de precisión peor que 10 km, y compara el componente dinámico con:

  A. Mismo sitio y día del año (±7 d), OTROS años. Rival: lluvia acumulada de 29 días.
  C. Mismo sitio, fechas al azar del mismo año. Rivales: calendario aprendido con los demás años, y
     calendario aprendido SOLO con las citas de Madrid (mismas condiciones que el modelo).

Fuera de las comarcas no hay ráster, así que el terreno es neutro (mediana de los puntos con cita de
Madrid) y no se evalúa el «dónde». IC95 por bootstrap de años completos.

Uso:  pip install omfiles requests && PYTHONPATH=src python3 scripts/run_external_validation.py
La primera vez descarga ERA5 de un centenar de celdas (varios minutos); después usa la caché.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import json
import time

import numpy as np
import requests

import run_honest_validation as hv
from boletus_madrid.config import DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.model.engine import _doy_to_solar_key
from boletus_madrid.model.suitability import compute_dynamic_fruiting
from boletus_madrid.weather.downscale import downscale_microclimate
from boletus_madrid.weather.open_meteo import DailyWeatherSeries

GBIF = "https://api.gbif.org/v1/occurrence/search"
RAW = DATA_DIR / "raw" / "external_gbif_centro.json"
ERA5 = DATA_DIR / "weather_cache" / "external_era5.npz"
OUT = DATA_DIR / "validation" / "external_validation.json"
MADRID = DATA_DIR / "validation" / "gbif_boletus_madrid_all.json"
MAX_UNCERTAINTY_M = 10_000


def _doy(iso: str) -> int:
    return date.fromisoformat(iso[:10]).timetuple().tm_yday


def load_citations(species) -> list:
    if not RAW.exists():
        out = []
        for sp in species:
            offset = 0
            while True:
                r = requests.get(GBIF, timeout=40, params=dict(
                    scientificName=f"Boletus {sp}", country="ES", hasCoordinate="true", hasGeospatialIssue="false",
                    year="2010,2026", decimalLatitude="40.0,42.6", decimalLongitude="-7.0,-1.6", limit=300, offset=offset))
                r.raise_for_status()
                j = r.json()
                for x in j["results"]:
                    days = {p[:10] for p in str(x.get("eventDate", "")).split("/")}
                    if len(days) == 1 and len(min(days)) == 10 and x.get("day"):
                        out.append(dict(gbifID=str(x["key"]), sp=sp, iso=min(days), lat=x["decimalLatitude"],
                                        lon=x["decimalLongitude"], unc=x.get("coordinateUncertaintyInMeters"),
                                        elev=x.get("elevation")))
                offset += 300
                if j["endOfRecords"]:
                    break
        RAW.parent.mkdir(parents=True, exist_ok=True)
        RAW.write_text(json.dumps(out), encoding="utf-8")
    madrid = json.loads(MADRID.read_text(encoding="utf-8"))
    ids = {r["gbifID"] for r in madrid}
    seen = {(r["species_key"], r["eventDate"][:10], round(r["lat"], 2), round(r["lon"], 2)) for r in madrid}
    recs = []
    for r in json.loads(RAW.read_text(encoding="utf-8")):
        near = (r["sp"], r["iso"], round(r["lat"], 2), round(r["lon"], 2))
        if r["gbifID"] in ids or near in seen or (r["unc"] or 0) > MAX_UNCERTAINTY_M:
            continue
        seen.add(near)
        recs.append(dict(r, year=int(r["iso"][:4]), doy=_doy(r["iso"]), cell=(round(r["lat"], 1), round(r["lon"], 1))))
    return recs


def load_cells(cells) -> dict:
    """Series diarias ERA5 2010-2026 por celda de 0,1°."""
    names = np.array([f"{a:.1f},{b:.1f}" for a, b in cells])
    if not (ERA5.exists() and set(names) <= set(np.load(ERA5)["cells"])):
        def hour(y):
            return int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp() // 3600)

        t0, t1 = hour(hv.Y0), hour(hv.Y1 + 1)
        jobs = []
        for v, (p, res) in hv.VARS.items():
            jobs += [(v, hour(y), f"data/{p}/year_{y}.om", res) for y in range(hv.Y0, hv.LAST_YEAR_FILE + 1)]
            first, last = hour(hv.LAST_YEAR_FILE + 1) // hv.CHUNK_H, int(time.time() // 3600) // hv.CHUNK_H
            jobs += [(v, c * hv.CHUNK_H, f"data/{p}/chunk_{c}.om", res) for c in range(first, last + 1)]
        hourly = {v: np.full((len(cells), t1 - t0), np.nan, np.float32) for v in hv.VARS}

        def run(job):
            try:
                return job, hv._read_points(job[2], job[3], cells)
            except Exception as exc:  # el último bloque puede no existir todavía
                return job, exc

        failed = 0
        with ThreadPoolExecutor(48) as pool:
            for (v, h0, path, _), res in pool.map(run, jobs):
                if isinstance(res, Exception):
                    failed += 1
                    print("  falta", path, str(res)[:80])
                    continue
                for i, arr in enumerate(res):
                    a, b = max(h0, t0), min(h0 + len(arr), t1)
                    seg, dst = arr[a - h0 : b - h0], hourly[v][i, a - t0 : b - t0]
                    dst[np.isfinite(seg)] = seg[np.isfinite(seg)]
        if failed > len(hv.VARS):
            raise RuntimeError(f"Faltan {failed} ficheros ERA5")
        d = {v: a.reshape(len(cells), -1, 24) for v, a in hourly.items()}
        wind = np.hypot(d["u"], d["v"]) * 3.6
        try:
            elev = np.array(
                [float(x[0]) for x in hv._read_points("data/copernicus_era5_land/static/HSURF.om", 0.1, cells, static=True)],
                dtype=np.float32,
            )
        except Exception:
            elev = np.full(len(cells), np.nan, dtype=np.float32)
        ERA5.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(ERA5, cells=names, elev=elev, p=d["p"].sum(2), t=d["t2m"].mean(2), tn=d["t2m"].min(2),
                            tx=d["t2m"].max(2), st=d["st"].mean(2), sm=d["sm"].mean(2), w=wind.mean(2))
    z = np.load(ERA5)
    row = {n: i for i, n in enumerate(z["cells"])}
    d = {k: z[k] for k in ("p", "t", "tn", "tx", "st", "sm", "w")}
    elev_arr = z["elev"] if "elev" in z.files else None
    dates = [(date(hv.Y0, 1, 1) + timedelta(days=i)).isoformat() for i in range(d["t"].shape[1])]
    doys = np.array([_doy(x) for x in dates])
    out = {}
    for c, name in zip(cells, names):
        s = {k: v[row[name]].astype(float) for k, v in d.items()}
        ok = np.isfinite(sum(s.values()))
        ref_el = float(elev_arr[row[name]]) if elev_arr is not None and np.isfinite(elev_arr[row[name]]) else 0.0
        out[c] = ok, DailyWeatherSeries(
            dates=dates, precip_mm=s["p"], temp_2m_c=s["t"], soil_temp_c=s["st"], soil_moisture=s["sm"],
            wind_kmh=s["w"], et0_mm=hv._hargreaves(s["t"], s["tn"], s["tx"], c[0], doys), ref_elevation_m=ref_el,
            source="era5", temp_min_c=s["tn"])
    return out


def neutral_terrain(profiles) -> tuple[dict, dict, dict]:
    cfg = load_zones_config()
    zones = {z: hv.Zone(z, profiles) for z in cfg if (DATA_DIR / "zones" / z / "layers.npz").exists()}
    pixels = []
    for r in json.loads(MADRID.read_text(encoding="utf-8")):
        for z in hv.ZONES:
            if z not in zones:
                continue
            b = cfg[z].bbox_wgs84
            if b.min_lon <= r["lon"] <= b.max_lon and b.min_lat <= r["lat"] <= b.max_lat:
                rc = zones[z].rc(r["lon"], r["lat"])
                if rc:
                    pixels.append({k: float(v[rc]) for k, v in zones[z].static.items()})
                    break
    st = {k: np.array([np.median([p[k] for p in pixels])]) for k in pixels[0]}
    return st, zones, cfg


def _site_elevation_m(rec: dict, zones: dict, cfg: dict, cell_ref_elev_m: float) -> float:
    """Resolve true site elevation from local zone DEM rasters or GBIF metadata before falling back to cell elevation."""
    for zid, zobj in zones.items():
        b = cfg[zid].bbox_wgs84
        if b.min_lon <= rec["lon"] <= b.max_lon and b.min_lat <= rec["lat"] <= b.max_lat:
            rc = zobj.rc(rec["lon"], rec["lat"])
            if rc:
                return float(zobj.static["dem"][rc])
    raw_el = rec.get("elev")
    if raw_el is not None:
        try:
            el = float(raw_el)
            if 100.0 <= el <= 3000.0:
                return el
        except (TypeError, ValueError):
            pass
    return float(cell_ref_elev_m)


def main() -> None:
    profiles = load_species_profiles()
    recs = load_citations(profiles)
    wx = load_cells(sorted({r["cell"] for r in recs}))
    index = {d: i for i, d in enumerate(next(iter(wx.values()))[1].dates)}
    terrain, zones, cfg = neutral_terrain(profiles)
    madrid = [(r["species_key"], int(r["eventDate"][:4]), _doy(r["eventDate"]))
              for r in json.loads(MADRID.read_text(encoding="utf-8")) if len(r["eventDate"]) >= 10]
    own = [(r["sp"], r["year"], r["doy"]) for r in recs]

    def usable(cell, iso):
        i = index.get(iso, -1)
        return i >= 28 and wx[cell][0][i - 28 : i + 1].all()

    def model(sp, cell, iso, site_elev_m):
        key = _doy_to_solar_key(iso)[1]
        w = hv._window(wx[cell][1], index[iso])
        st_local = dict(terrain)
        st_local["dem"] = np.array([float(site_elev_m)], dtype=np.float64)
        micro = downscale_microclimate(st_local, w, solar_key=key, solar_stats=(float(terrain[key][0]), 1.0))
        return float(compute_dynamic_fruiting(np.ones(1), micro, profiles[sp])["dynamic_fruiting"][0])

    def rain(cell, iso):
        i = index[iso]
        return float(wx[cell][1].precip_mm[i - 28 : i + 1].sum())

    def calendar(refs, sp, year, days, bw=15.0):
        ref = np.array([d for s, y, d in refs if s == sp and y != year])
        d = np.abs(ref[:, None] - np.atleast_1d(days))
        return np.exp(-np.minimum(d, 365 - d) ** 2 / (2 * bw * bw)).mean(0)

    rng = np.random.default_rng(hv.SEED)
    rows = []
    for r in recs:
        sp, cell, iso, yr = r["sp"], r["cell"], r["iso"], r["year"]
        if not usable(cell, iso):
            continue
        site_elev = _site_elevation_m(r, zones, cfg, wx[cell][1].ref_elevation_m)
        other = [(date(y, 1, 1) + timedelta(days=r["doy"] - 1 + off)).isoformat()
                 for y in range(hv.Y0, hv.Y1 + 1) if y != yr for off in (-7, 0, 7)]
        other = [x for x in other if usable(cell, x)]
        rand = [(date(yr, 1, 1) + timedelta(days=int(k))).isoformat() for k in rng.integers(0, 365, 60)]
        rand = [x for x in rand if usable(cell, x)][:20]
        days = [_doy(x) for x in rand]
        pos, mod = model(sp, cell, iso, site_elev), np.array([model(sp, cell, x, site_elev) for x in rand])
        cal0, cal = calendar(own, sp, yr, r["doy"])[0], calendar(own, sp, yr, days)
        mad0, mad = calendar(madrid, sp, yr, r["doy"])[0], calendar(madrid, sp, yr, days)
        rows.append(dict(
            year=yr, month=int(iso[5:7]), sp=sp,
            A_modelo=hv._matched(pos, [model(sp, cell, x, site_elev) for x in other]),
            A_lluvia_29d=hv._matched(rain(cell, iso), [rain(cell, x) for x in other]),
            C_modelo=hv._matched(pos, mod), C_calendario=hv._matched(cal0, cal),
            C_calendario_madrid=hv._matched(mad0, mad), C_calendario_x_modelo=hv._matched(mad0 * pos, mad * mod)))

    out = {"generado": date.today().isoformat(), "n_citas": len(rows), "ic95": "bootstrap de años completos"}
    groups = {"todas": rows, "otono": [r for r in rows if r["month"] >= 9]}
    groups.update({sp: [r for r in rows if r["sp"] == sp] for sp in profiles})
    for name, sub in groups.items():
        if len(sub) < 20:
            continue
        out[name] = {
            "A_vs_azar": hv._summ(sub, "A_modelo"),
            "A_vs_lluvia": hv._summ(sub, "A_modelo", "A_lluvia_29d"),
            "C_vs_calendario": hv._summ(sub, "C_modelo", "C_calendario"),
            "C_vs_calendario_madrid": hv._summ(sub, "C_modelo", "C_calendario_madrid"),
            "C_combinado_vs_calendario_madrid": hv._summ(sub, "C_calendario_x_modelo", "C_calendario_madrid"),
        }
        print(f"\n{name}")
        for k, v in out[name].items():
            extra = f" | {v['rival']}={v['auc_rival']:.3f} dif={v['diferencia']:+.3f} {v['ic95_diferencia']}" if "rival" in v else ""
            print(f"  {k:34s} {v['auc']:.3f} {v['ic95']} n={v['citas']}/{v['anios']}a{extra}")
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
