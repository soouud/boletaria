#!/usr/bin/env python3
"""Mide dónde y cuándo hay gente buscando setas, para model/crowding.py. Escribe data/validation/crowding_study.json.

Una «visita» es una persona en un día y un sitio con alguna cita de hongos en GBIF, dentro de las 8 comarcas.
  1. Distancia: visitas por superficie de bosque según los minutos a pie desde la carretera (access.npz).
  2. Mes, día no laborable y lluvia: visitas por día. El efecto se compara siempre dentro del mismo mes y año.
Los observadores de setas no son exactamente recolectores, y solo se ve a quien publica sus citas.
La parte de la lluvia necesita data/weather_cache/honest_era5_2010_2026.npz (lo crea run_honest_validation.py).

Uso:  PYTHONPATH=src python3 scripts/run_crowding_study.py        (--refresh vuelve a descargar)
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import hashlib
import json

import numpy as np
import requests
from scipy.optimize import minimize

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.crs import wgs84_to_utm30n
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.model.crowding import is_non_working

RAW = DATA_DIR / "raw" / "crowding_gbif.json"
API = "https://api.gbif.org/v1/occurrence/search"
BINS = (0, 5, 10, 15, 20, 30, 45, 60, 90, 256)
FIRST, LAST = date(2017, 1, 1), date(2026, 11, 30)


def _alias(name: str | None) -> str:
    """Los nombres solo sirven para no contar dos veces a la misma persona: se guarda una huella."""
    return hashlib.sha256(name.encode()).hexdigest()[:12] if name else ""


def fetch() -> list:
    def page(job):
        zone, b, offset = job
        d = requests.get(API, timeout=60, params=dict(
            kingdomKey=5, hasCoordinate="true", basisOfRecord="HUMAN_OBSERVATION", year="2015,2026", limit=300, offset=offset,
            decimalLatitude=f"{b.min_lat},{b.max_lat}", decimalLongitude=f"{b.min_lon},{b.max_lon}")).json()
        return zone, d["count"], [[zone, r["decimalLongitude"], r["decimalLatitude"], r.get("coordinateUncertaintyInMeters"),
                                   (r.get("eventDate") or "")[:10], _alias(r.get("recordedBy"))] for r in d["results"]]
    boxes = {z: c.bbox_wgs84 for z, c in load_zones_config().items()}
    out: list = []
    with ThreadPoolExecutor(8) as ex:
        jobs = []
        for zone, n, rows in ex.map(page, [(z, b, 0) for z, b in boxes.items()]):
            out += rows
            jobs += [(zone, boxes[zone], o) for o in range(300, n, 300)]
        for _, _, rows in ex.map(page, jobs):
            out += rows
    return out


def distance_study(rows: list) -> dict:
    zones, visits = {}, {}
    for z in load_zones_config():
        g, st = load_raster_stack(DATA_DIR / "zones" / z, fires=False)
        zones[z] = (g, st["host_id"] > 0.5, st["walk_min"].astype(float))
    for z, lon, lat, unc, day, who in rows:
        if unc is None or unc > 150 or len(day) < 10:
            continue
        g, wood, walk = zones[z]
        r, c = (int(round(float(v))) for v in g.xy_to_rowcol(*wgs84_to_utm30n(lon, lat)))
        if 0 <= r < g.height and 0 <= c < g.width and wood[r, c]:
            visits[(z, who, day, r // 4, c // 4)] = (z, who, walk[r, c])
    seen = list(visits.values())
    observed, expected = np.zeros(len(BINS) - 1), np.zeros(len(BINS) - 1)
    for z, (_, wood, walk) in zones.items():
        t = [v[2] for v in seen if v[0] == z]
        observed += np.histogram(t, BINS)[0]
        expected += np.histogram(walk[wood], BINS)[0] / wood.sum() * len(t)

    def loss(p, sample):
        scale, floor = np.exp(p[0]), 1 / (1 + np.exp(-p[1]))
        f = lambda x: floor + (1 - floor) * np.exp(-x / scale)  # noqa: E731
        total = 0.0
        for z, (_, wood, walk) in zones.items():
            t = np.array([v[2] for v in sample if v[0] == z])
            if len(t):
                total -= np.log(f(t)).sum() - len(t) * np.log(f(walk[wood]).mean())
        return total

    def fit(sample):
        x = minimize(loss, [2.6, -3.2], args=(sample,), method="Nelder-Mead").x
        return float(np.exp(x[0])), float(1 / (1 + np.exp(-x[1])))

    by_person = defaultdict(list)
    for v in seen:
        by_person[v[1]].append(v)
    people, rng = sorted(by_person), np.random.default_rng(7)
    boot = np.array([fit([v for w in rng.choice(people, len(people)) for v in by_person[w]]) for _ in range(60)])
    scale, floor = fit(seen)
    return {
        "visitas": len(seen), "personas": len(people),
        "visitas_por_superficie_de_bosque": {f"{a}-{b} min": round(float(o / e), 2) for a, b, o, e in zip(BINS, BINS[1:], observed, expected)},
        "escala_min": round(scale, 1), "escala_ic95": np.percentile(boot[:, 0], [2.5, 97.5]).round(1).tolist(),
        "suelo": round(floor, 3), "suelo_ic95": np.percentile(boot[:, 1], [2.5, 97.5]).round(3).tolist(),
        "visitas_por_comarca": dict(Counter(v[0] for v in seen)),
    }


def calendar_study(rows: list) -> dict:
    per_day = Counter(d for _, _, d in {(z, who, day) for z, _, _, _, day, who in rows if len(day) == 10 and who})
    days = [FIRST + timedelta(days=i) for i in range((LAST - FIRST).days + 1)]
    y = np.array([per_day.get(d.isoformat(), 0) for d in days], dtype=float)
    month = np.array([d.month for d in days])
    autumn = np.isin(month, (10, 11))
    out = {"visitas": int(y.sum()), "dias": len(days),
           "por_mes_octubre_noviembre_es_1": {int(m): round(float(y[month == m].mean() / y[autumn].mean()), 2) for m in range(1, 13)}}
    era = DATA_DIR / "weather_cache" / "honest_era5_2010_2026.npz"
    if not era.exists():
        return out
    with np.load(era) as f:
        rain = f["precip"].mean(axis=0)
    rain = rain[[(d - date(2010, 1, 1)).days for d in days]]
    off = np.array([is_non_working(d) for d in days], dtype=float)
    pick = month >= 9
    x, yy = np.c_[off, rain >= 5.0].astype(float)[pick], y[pick]
    group = np.unique(np.array([d.year * 12 + d.month for d in days])[pick], return_inverse=True)[1]
    beta = np.zeros(2)
    for _ in range(50):  # Poisson with one level per month and year
        mu = np.exp(x @ beta)
        total = np.bincount(group, mu)
        fitted = mu * (np.bincount(group, yy) / total)[group]
        centre = np.c_[tuple(np.bincount(group, mu * x[:, j]) / total for j in range(2))][group]
        info = ((x - centre) * fitted[:, None]).T @ (x - centre)
        beta += np.linalg.solve(info, x.T @ (yy - fitted))
    se = np.sqrt(np.diag(np.linalg.inv(info)))
    for name, b, s in zip(("no_laborable_frente_a_laborable", "dia_con_5_mm_o_mas"), beta, se):
        out[name] = {"factor": round(float(np.exp(b)), 2), "ic95": [round(float(np.exp(b + k * s)), 2) for k in (-1.96, 1.96)]}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true")
    if ap.parse_args().refresh or not RAW.exists():
        RAW.parent.mkdir(parents=True, exist_ok=True)
        RAW.write_text(json.dumps(fetch()), encoding="utf-8")
    rows = json.loads(RAW.read_text(encoding="utf-8"))
    report = {
        "fuente": "GBIF, citas humanas de hongos 2015-2026 en las 8 comarcas. No se guardan nombres ni coordenadas.",
        "citas": len(rows), "distancia": distance_study(rows), "calendario_septiembre_a_diciembre": calendar_study(rows),
        "contadores_parque_nacional_2025": {
            "fuente": "Informe anual de uso público PNSG 2025, tabla 2 y gráfica 3",
            "no_laborable_frente_a_laborable": {"octubre": 2.95, "noviembre": 2.95}},
    }
    path = DATA_DIR / "validation" / "crowding_study.json"
    path.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
