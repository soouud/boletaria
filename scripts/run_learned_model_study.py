#!/usr/bin/env python3
"""¿Gana un modelo sencillo que APRENDE de las citas al calendario y al modelo actual?

- Se entrena con citas de España FUERA del centro y se examina en el centro (40,0–42,6 N; 7,0–1,6 O),
  siempre sin el año que se examina: ni las citas ni el calendario lo han visto.
- Prueba D: la cita frente a 40 días del mismo año y zona en que alguien registró plantas (o setas) a
  menos de 50 km. Así un día sin cita significa «había gente mirando», no «no había nadie».
- Prueba A: el mismo sitio y fecha en otros años. Aquí el calendario no puede ayudar.
- Rivales: calendario por especie corregido por la gente, y el componente dinámico de la app (terreno neutro).
- IC95: remuestreo de años completos.

Uso:  pip install omfiles requests scikit-learn && PYTHONPATH=src python3 scripts/run_learned_model_study.py
La primera vez descarga GBIF y ERA5 (unos 15 minutos). Después usa data/weather_cache (~2 minutos).
Aviso: casi todas las citas españolas de GBIF son CC BY-NC. Esto es una evaluación interna; para calibrar
un producto de pago hay que resolver antes esa licencia.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import json
import time

import numpy as np
import requests

import run_external_validation as ev
import run_honest_validation as hv
from boletus_madrid.config import DATA_DIR, load_species_profiles
from boletus_madrid.model.engine import _doy_to_solar_key
from boletus_madrid.model.suitability import compute_dynamic_fruiting
from boletus_madrid.weather.downscale import downscale_microclimate
from boletus_madrid.weather.open_meteo import DailyWeatherSeries

GBIF = "https://api.gbif.org/v1/occurrence/search"
CACHE = DATA_DIR / "weather_cache"
CITAS, ESFUERZO, ERA5 = (CACHE / f"learned_{n}" for n in ("citas.json", "esfuerzo.json", "era5.npz"))
OUT = DATA_DIR / "validation" / "learned_model_study.json"
SPECIES = ("edulis", "pinophilus", "aereus", "reticulatus")
Y0, Y1 = 2010, 2026
D0 = date(2009, 1, 1)
INAT = "50c9509d-22c7-4a22-a47d-8c48425ef4a7"  # iNaturalist en GBIF
VARS = {k: hv.VARS[k] for k in ("p", "t2m", "st", "sm")}
FEATURES = ("calendario", "temp_normal", "temp_normal2", "rareza_lluvia45", "rareza_humedad30", "raiz_lluvia45")
SETS = {"calendario": (0,), "calendario+clima": (0, 1, 2), "calendario+clima+lluvia": (0, 1, 2, 3, 4, 5)}


def day(iso: str) -> int:
    return (date.fromisoformat(iso) - D0).days


# --------------------------------------------------------------------------- descargas
def _gbif(**q):
    for attempt in range(4):
        try:
            r = requests.get(GBIF, params=q, timeout=60)
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if attempt == 3:
                raise


def download_citations() -> list:
    out, seen = [], set()
    for sp in SPECIES:
        offset, end = 0, False
        while not end:
            j = _gbif(scientificName=f"Boletus {sp}", country="ES", hasCoordinate="true", hasGeospatialIssue="false",
                      year=f"{Y0},{Y1}", limit=300, offset=offset)
            offset, end = offset + 300, j["endOfRecords"]
            for x in j["results"]:
                days = {p[:10] for p in str(x.get("eventDate", "")).split("/")}
                lat, lon = x["decimalLatitude"], x["decimalLongitude"]
                key = (sp, min(days), round(lat, 2), round(lon, 2))
                if (len(days) != 1 or len(key[1]) != 10 or not x.get("day") or lat <= 35 or key in seen
                        or (x.get("coordinateUncertaintyInMeters") or 0) > 15_000):
                    continue
                seen.add(key)
                out.append(dict(sp=sp, iso=key[1], lat=lat, lon=lon, cell=[round(lat * 4) / 4, round(lon * 4) / 4]))
    return out


def download_effort(recs) -> dict:
    """Citas por día a menos de 50 km: de plantas (cuándo sale la gente) y de cualquier hongo."""
    groups = {"plantas": dict(kingdomKey=6, basisOfRecord="HUMAN_OBSERVATION", datasetKey=INAT), "setas": dict(kingdomKey=5)}
    keys = sorted({(g, *r["cell"], int(r["iso"][:4])) for r in recs for g in groups})

    def one(k):
        g, lat, lon, y = k
        j = _gbif(geoDistance=f"{lat},{lon},50km", year=y, limit=0, facet="eventDate", facetLimit=400, **groups[g])
        return k, {c["name"][:10]: c["count"] for c in (j["facets"][0]["counts"] if j["facets"] else [])}

    out = {g: {} for g in groups}
    with ThreadPoolExecutor(10) as pool:
        for (g, lat, lon, y), v in pool.map(one, keys):
            out[g][f"{lat},{lon},{y}"] = v
    return out


def download_era5(cells) -> None:
    def hour(y):
        return int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp() // 3600)

    t0, t1, jobs = hour(D0.year), hour(Y1 + 1), []
    for v, (p, res) in VARS.items():
        jobs += [(v, hour(y), f"data/{p}/year_{y}.om", res) for y in range(D0.year, hv.LAST_YEAR_FILE + 1)]
        first, last = hour(hv.LAST_YEAR_FILE + 1) // hv.CHUNK_H, int(time.time() // 3600) // hv.CHUNK_H
        jobs += [(v, c * hv.CHUNK_H, f"data/{p}/chunk_{c}.om", res) for c in range(first, last + 1)]
    hourly = {v: np.full((len(cells), t1 - t0), np.nan, np.float32) for v in VARS}

    def run(task):
        (v, h0, path, res), i0 = task
        try:
            rows = hv._read_points(path, res, cells[i0 : i0 + 25])
        except Exception as exc:  # el último bloque puede no existir todavía
            return f"{path}: {exc}"[:120]
        for k, arr in enumerate(rows):
            a, b = max(h0, t0), min(h0 + len(arr), t1)
            seg, dst = arr[a - h0 : b - h0], hourly[v][i0 + k, a - t0 : b - t0]
            dst[np.isfinite(seg)] = seg[np.isfinite(seg)]

    with ThreadPoolExecutor(64) as pool:
        failed = [x for x in pool.map(run, [(j, i) for j in jobs for i in range(0, len(cells), 25)]) if x]
    if len(failed) > len(VARS) * (len(cells) // 25 + 1):
        raise RuntimeError(f"Faltan {len(failed)} lecturas de ERA5: {failed[:3]}")
    d = {v: a.reshape(len(cells), -1, 24) for v, a in hourly.items()}
    np.savez_compressed(ERA5, cells=np.array(cells), p=d["p"].sum(2), t=d["t2m"].mean(2), tn=d["t2m"].min(2),
                        tx=d["t2m"].max(2), st=d["st"].mean(2), sm=d["sm"].mean(2))


# --------------------------------------------------------------------------- señales
def rolling(a, n):
    """Suma de los n días que acaban en cada día; NaN si falta alguno."""
    pad = np.zeros((a.shape[0], 1))
    c = np.cumsum(np.concatenate([pad, np.nan_to_num(a)], 1), 1)
    miss = np.cumsum(np.concatenate([pad, ~np.isfinite(a)], 1), 1)
    out = np.full(a.shape, np.nan)
    out[:, n - 1 :] = np.where(miss[:, n:] == miss[:, :-n], c[:, n:] - c[:, :-n], np.nan)
    return out


class Weather:
    def __init__(self):
        z = np.load(ERA5)
        self.row = {tuple(c): i for i, c in enumerate(z["cells"])}
        self.lat = z["cells"][:, 0]
        self.P, self.T, self.TN, self.TX, self.ST, self.SM = (z[k].astype(float) for k in ("p", "t", "tn", "tx", "st", "sm"))
        self.dates = [D0 + timedelta(days=i) for i in range(self.P.shape[1])]
        self.doy = np.array([d.timetuple().tm_yday for d in self.dates])
        self.last = int(np.where(np.isfinite(self.P[0]))[0].max())
        self.rain45, self.wet30, self.t20 = rolling(self.P, 45), rolling(self.SM, 30) / 30, rolling(self.T, 20) / 20
        self.normal = np.stack([np.nanmean(self.T[:, np.abs((self.doy - d + 182) % 365 - 182) <= 10], 1) for d in range(1, 367)], 1)
        self.et0 = np.stack([hv._hargreaves(self.T[i], self.TN[i], self.TX[i], self.lat[i], self.doy) for i in range(len(self.lat))])

    def same_date(self, i, skip=None):
        """Índices del mismo día del año (±7 d) en todos los años, salvo `skip`."""
        ks = [day(f"{y}-01-01") + int(self.doy[i]) - 1 + o for y in range(Y0, Y1 + 1) if y != skip for o in (-7, 0, 7)]
        return np.array([k for k in ks if 120 <= k <= self.last])

    def rarity(self, f, c, i):
        v = f[c, self.same_date(i)]
        v = v[np.isfinite(v)]
        return float((v < f[c, i]).mean()) if len(v) and np.isfinite(f[c, i]) else np.nan

    def features(self, cal, sp, c, i):
        d = self.doy[i] - 1
        t = self.normal[c, d] / 10
        return [np.log(cal[sp][d] + 1e-4), t, t * t, self.rarity(self.rain45, c, i), self.rarity(self.wet30, c, i),
                np.sqrt(max(self.rain45[c, i], 0))]


# --------------------------------------------------------------------------- calendario y ajuste
def _smooth(days, weights=None, bw=12.0):
    d = np.abs(np.asarray(days, float)[:, None] - np.arange(1, 367))
    return np.average(np.exp(-np.minimum(d, 366 - d) ** 2 / (2 * bw * bw)), axis=0, weights=weights)


def fit_calendar(wx, recs, effort):
    h = np.zeros(367)
    for r in recs:
        e = effort.get(r["key"], {})
        for k, v in e.items():
            if len(k) == 10 and k[5:] != "01-01":
                h[date.fromisoformat(k).timetuple().tm_yday] += v / sum(e.values())
    people = _smooth(np.arange(367), h) + 0.15 / 366
    return {sp: _smooth([wx.doy[r["i"]] for r in recs if r["sp"] == sp]) / people for sp in SPECIES}


def fit_pairs(data, cols):
    """Logística por parejas: cita menos control, a lo sumo 15 controles y peso 1 por cita."""
    from sklearn.linear_model import LogisticRegression

    X, w = [], []
    for x in data:
        d = x[0][cols] - x[1:][:, cols]
        d = d[np.isfinite(d).all(1)][:15]
        X.append(d)
        w += [1 / max(1, len(d))] * len(d)
    X, w = np.concatenate(X), np.array(w)
    s = X.std(0)
    m = LogisticRegression(fit_intercept=False).fit(np.r_[X / s, -X / s], np.repeat([1, 0], len(X)), np.r_[w, w])
    return m.coef_[0] / s


# --------------------------------------------------------------------------- modelo de la app
_APP: dict = {}


def _app_scores(task):
    if not _APP:
        prof = load_species_profiles()
        _APP.update(wx=Weather(), prof=prof, terrain=ev.neutral_terrain(prof))
    sp, c, idx = task
    wx, terrain, out = _APP["wx"], _APP["terrain"], []
    for i in idx:
        s = slice(i - 28, i + 1)
        if i > wx.last or not np.isfinite(wx.P[c, s] + wx.SM[c, s]).all():
            out.append(np.nan)
            continue
        dates = [d.isoformat() for d in wx.dates[s]]
        w = DailyWeatherSeries(dates=dates, precip_mm=wx.P[c, s], temp_2m_c=wx.T[c, s], soil_temp_c=wx.ST[c, s],
                               soil_moisture=wx.SM[c, s], wind_kmh=np.full(29, 8.0), et0_mm=wx.et0[c, s],
                               ref_elevation_m=0.0, source="era5", temp_min_c=wx.TN[c, s])
        key = _doy_to_solar_key(dates[-1])[1]
        micro = downscale_microclimate(terrain, w, solar_key=key, solar_stats=(float(terrain[key][0]), 1.0))
        out.append(float(compute_dynamic_fruiting(np.ones(1), micro, _APP["prof"][sp])["dynamic_fruiting"][0]))
    return out


def study(wx, recs, effort) -> dict:
    rng = np.random.default_rng(hv.SEED)
    for r in recs:
        days = [(day(k), v) for k, v in effort.get(r["key"], {}).items() if len(k) == 10 and k[5:] != "01-01"]
        days = [(i, v) for i, v in days if abs(i - r["i"]) > 3 and i <= wx.last]
        r["D"] = None
        if len(days) >= 8:
            i, v = map(np.array, zip(*days))
            r["D"] = rng.choice(i, 40, p=v / v.sum())
        r["A"] = wx.same_date(r["i"], skip=r["year"])
    centre, rest = [r for r in recs if r["centre"]], [r for r in recs if not r["centre"]]
    rows = {"D": [], "A": []}
    for y in range(Y0, Y1 + 1):
        test, train = [r for r in centre if r["year"] == y], [r for r in rest if r["year"] != y]
        if not test:
            continue
        cal = fit_calendar(wx, train, effort)

        def table(r, ctrl):
            return np.array([wx.features(cal, r["sp"], r["c"], i) for i in [r["i"], *ctrl]])

        fitted = [x for x in (table(r, r["D"]) for r in train if r["D"] is not None) if np.isfinite(x[0]).all()]
        coef = {n: fit_pairs(fitted, list(cols)) for n, cols in SETS.items()}
        for r in test:
            for name in rows:
                if r[name] is None:
                    continue
                x = table(r, r[name])
                if np.isfinite(x[0]).all():
                    row = {n: hv._matched((x[:, list(cols)] @ coef[n])[0], (x[:, list(cols)] @ coef[n])[1:][np.isfinite(x[1:]).all(1)])
                           for n, cols in SETS.items()}
                    rows[name].append(dict(row, year=y, sp=r["sp"], task=(r["sp"], r["c"], [int(r["i"]), *map(int, r[name])])))
    out = {}
    with ProcessPoolExecutor(4) as pool:
        for name, rr in rows.items():
            for row, s in zip(rr, pool.map(_app_scores, [r["task"] for r in rr], chunksize=8)):
                s = np.array(s)
                row["modelo_app"] = hv._matched(s[0], s[1:][np.isfinite(s[1:])]) if np.isfinite(s[0]) else np.nan
            rr = [r for r in rr if np.isfinite(r["modelo_app"])]
            out[name] = {
                "aprendido_vs_calendario": hv._summ(rr, "calendario+clima+lluvia", "calendario"),
                "aprendido_vs_calendario+clima": hv._summ(rr, "calendario+clima+lluvia", "calendario+clima"),
                "aprendido_vs_modelo_app": hv._summ(rr, "calendario+clima+lluvia", "modelo_app"),
                "por_especie": {sp: {"n": len(q), **{m: round(float(np.mean([r[m] for r in q])), 3) for m in (*SETS, "modelo_app")}}
                                for sp in SPECIES if (q := [r for r in rr if r["sp"] == sp])},
            }
    return out


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    if not CITAS.exists():
        CITAS.write_text(json.dumps(download_citations()), encoding="utf-8")
    recs = json.loads(CITAS.read_text(encoding="utf-8"))
    if not ESFUERZO.exists():
        ESFUERZO.write_text(json.dumps(download_effort(recs)), encoding="utf-8")
    effort = json.loads(ESFUERZO.read_text(encoding="utf-8"))
    if not ERA5.exists():
        download_era5(sorted({tuple(r["cell"]) for r in recs}))
    wx = Weather()
    for r in recs:
        r.update(c=wx.row[tuple(r["cell"])], i=day(r["iso"]), year=int(r["iso"][:4]),
                 key=f"{r['cell'][0]},{r['cell'][1]},{r['iso'][:4]}",
                 centre=40 <= r["lat"] <= 42.6 and -7 <= r["lon"] <= -1.6)
    out = {"generado": date.today().isoformat(), "citas": len(recs), "citas_centro": sum(r["centre"] for r in recs),
           "variables": FEATURES}
    for quien in ("plantas", "setas"):
        out[f"control_{quien}"] = res = study(wx, recs, effort[quien])
        for test, block in res.items():
            print(f"\ncontrol {quien} · prueba {test}")
            for k, v in block.items():
                if "rival" in v:
                    print(f"  {k:32s} {v['auc']:.3f} {v['ic95']} n={v['citas']} | {v['auc_rival']:.3f} dif={v['diferencia']:+.3f} {v['ic95_diferencia']}")
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
