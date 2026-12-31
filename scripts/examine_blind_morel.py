#!/usr/bin/env python3
"""Examina la regla congelada de las colmenillas con citas que nunca ha visto. No ajusta ni cambia nada.

Compara la nota del día de cada cita con la de la misma fecha (-7, 0 y +7 días) de los demás años: 0,50 es azar.
Las condiciones para aprobar están escritas en docs/knowledge/expansion/COLMENILLAS.md.

Uso, cada mes de julio:
  pip install omfiles requests && PYTHONPATH=src:scripts python3 scripts/examine_blind_morel.py --from-year 2027
Con `--from-year 1983 --to-year 2009` repite el examen de las citas antiguas.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import json
import threading
import time

import numpy as np
import requests

from boletus_madrid.model import blind_morel as bm
import run_honest_validation as hv

GBIF = "https://api.gbif.org/v1/occurrence/search"
MORCHELLA = 2594601
VARS = {"p": "precipitation", "t": "temperature_2m"}
FITTED = range(2010, 2027)  # años con los que se hizo o se examinó la regla


def citations(first: int, last: int) -> list:
    out, seen, offset = [], set(), 0
    while True:
        r = requests.get(GBIF, params={"taxonKey": MORCHELLA, "country": "ES", "year": f"{first},{last}", "hasCoordinate": "true",
                                       "hasGeospatialIssue": "false", "limit": 300, "offset": offset}, timeout=90)
        r.raise_for_status()
        page = r.json()
        for x in page["results"]:
            days = {p[:10] for p in str(x.get("eventDate", "")).split("/")}
            if len(days) != 1 or len(min(days)) != 10 or not x.get("day") or (x.get("coordinateUncertaintyInMeters") or 0) > 15000:
                continue
            day, lat, lon = date.fromisoformat(min(days)), x["decimalLatitude"], x["decimalLongitude"]
            key = (day, round(lat, 2), round(lon, 2))
            if key in seen or not bm.in_season(day) or not (36 <= lat <= 44.5 and -10 <= lon <= 4.5):
                continue
            seen.add(key)
            out.append({"day": day, "lat": lat, "lon": lon, "centre": 40 <= lat <= 42.6 and -7 <= lon <= -1.6})
        offset += 300
        if page["endOfRecords"]:
            return out


class _Blocks:
    """Lee el fichero remoto por trozos de 256 KB y no pide dos veces el mismo: las celdas vecinas comparten trozo."""

    SIZE = 1 << 18

    def __init__(self) -> None:
        self.remote, self.data, self.locks, self.guard, self.length = hv._S3Range(), {}, {}, threading.Lock(), None

    def size(self, path: str) -> int:
        if self.length is None:
            self.length = self.remote.size(path)
        return self.length

    def _block(self, path: str, i: int) -> bytes:
        with self.guard:
            lock = self.locks.setdefault(i, threading.Lock())
        with lock:
            if i not in self.data:
                self.data[i] = self.remote.cat_file(path, i * self.SIZE, min((i + 1) * self.SIZE, self.size(path)))
        return self.data[i]

    def cat_file(self, path: str, start: int = 0, end: int = 0, **_) -> bytes:
        a, b = start // self.SIZE, (end - 1) // self.SIZE
        return b"".join(self._block(path, i) for i in range(a, b + 1))[start - a * self.SIZE : end - a * self.SIZE]


def _read_job(args: tuple) -> tuple:
    """Una variable y un fichero: la fila horaria de cada celda, o el motivo por el que no se pudo leer."""
    from omfiles import OmFileReader

    job, cells = args
    try:
        blocks = _Blocks()
        hours = OmFileReader.from_fsspec(blocks, job[2]).shape[2]

        def one(cell):
            y, x = hv._cell(*cell, 0.25)
            return np.asarray(OmFileReader.from_fsspec(blocks, job[2]).read_array((slice(y, y + 1), slice(x, x + 1), slice(0, hours))), np.float32).ravel()

        with ThreadPoolExecutor(16) as pool:
            return job, np.stack(list(pool.map(one, cells)))
    except Exception as exc:
        return job, str(exc)[:90]


def weather(cells: list, first: int, last: int) -> tuple:
    """Lluvia y temperatura media diarias de ERA5 (0,25°), una fila por celda, del 1-ene de `first` en adelante."""
    hour = lambda y: int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp() // 3600)  # noqa: E731
    h0, h1 = hour(first), hour(last + 1)
    jobs = [(k, hour(y), f"data/copernicus_era5/{v}/year_{y}.om") for k, v in VARS.items() for y in range(first, min(last, hv.LAST_YEAR_FILE) + 1)]
    if last > hv.LAST_YEAR_FILE:
        a, b = hour(max(first, hv.LAST_YEAR_FILE + 1)) // hv.CHUNK_H, min(int(time.time() // 3600), h1 - 1) // hv.CHUNK_H
        jobs += [(k, c * hv.CHUNK_H, f"data/copernicus_era5/{v}/chunk_{c}.om") for k, v in VARS.items() for c in range(a, b + 1)]
    out = {k: np.full((len(cells), h1 - h0), np.nan, np.float32) for k in VARS}
    with ProcessPoolExecutor(6) as pool:
        for (k, start, path), res in pool.map(_read_job, [(j, cells) for j in jobs]):
            if isinstance(res, str):  # el último bloque puede no existir todavía
                print("  falta", path, res)
                continue
            a, b = max(start, h0), min(start + res.shape[1], h1)
            seg, dst = res[:, a - start : b - start], out[k][:, a - h0 : b - h0]
            dst[np.isfinite(seg)] = seg[np.isfinite(seg)]
    d = {k: a.reshape(len(cells), -1, 24) for k, a in out.items()}
    return d["p"].sum(2).astype(float), d["t"].mean(2).astype(float)


def rolling(a: np.ndarray, n: int) -> np.ndarray:
    out = np.full(a.shape, np.nan)
    out[:, n - 1 :] = np.lib.stride_tricks.sliding_window_view(a, n, axis=1).sum(-1)
    return out


def summary(values: np.ndarray, years: np.ndarray, equal_years: bool) -> list:
    """Media e intervalo del 95 % remuestreando años enteros."""
    k, inv = np.unique(years, return_inverse=True)
    total, n = np.bincount(inv, values), np.bincount(inv)
    pick = np.random.default_rng(1).integers(0, len(k), (5000, len(k)))
    boot = (total / n)[pick].mean(1) if equal_years else total[pick].sum(1) / n[pick].sum(1)
    mean = (total / n).mean() if equal_years else values.mean()
    return [round(float(v), 3) for v in (mean, *np.percentile(boot, [2.5, 97.5]))]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from-year", type=int, default=2027)
    ap.add_argument("--to-year", type=int, default=date.today().year)
    args = ap.parse_args()
    if args.to_year < args.from_year:
        raise SystemExit("Todavía no hay citas de esos años.")
    if set(range(args.from_year, args.to_year + 1)) & set(FITTED):
        print("AVISO: hay años de 2010 a 2026. La regla ya los conoce: esto no es un examen a ciegas.")
    rule = bm.load_rule()
    if rule is None:
        raise SystemExit("El fichero de la regla no es el que se congeló.")
    cites = citations(args.from_year, args.to_year)
    if not cites:
        raise SystemExit("Todavía no hay citas de esos años.")
    first, last = min(args.from_year, 2010), args.to_year
    cell = lambda c: (round(c["lat"] * 4) / 4, round(c["lon"] * 4) / 4)  # noqa: E731
    cells = sorted({cell(c) for c in cites})
    rain, temp = weather(cells, first, last)
    rain, temp = rolling(rain, bm.RAIN_DAYS), rolling(temp, bm.TEMP_DAYS) / bm.TEMP_DAYS
    start = date(first, 1, 1)
    doy = np.array([(start + timedelta(days=i)).timetuple().tm_yday for i in range(rain.shape[1])])
    rows = []
    for c in cites:
        k, i, n = cells.index(cell(c)), (c["day"] - start).days, c["day"].timetuple().tm_yday - 1
        idx = np.array([i] + [(date(y, 1, 1) - start).days + n + e for y in range(first, last + 1) if y != c["day"].year for e in (-7, 0, 7)])
        idx = idx[idx < rain.shape[1]]
        s = bm.log_score(rule, doy[idx], rain[k, idx], temp[k, idx])
        if not np.isfinite(s[0]):
            continue
        other = s[1:][np.isfinite(s[1:])]
        rows.append((c["day"].year, c["centre"], np.mean((s[0] > other) + 0.5 * (s[0] == other))))
    result = {"model_id": bm.MODEL_ID, "years": [args.from_year, args.to_year], "made_on": date.today().isoformat()}
    for name, wanted in (("centro", True), ("resto_de_España", False)):
        y, v = (np.array(q) for q in zip(*[(r[0], r[2]) for r in rows if r[1] is wanted])) if any(r[1] is wanted for r in rows) else ([], [])
        if len(v):
            result[name] = {"citas": len(v), "años": len(set(y)), "por_cita": summary(v, y, False), "por_año": summary(v, y, True),
                            "cada_año": {int(k): [int((y == k).sum()), round(float(v[y == k].mean()), 2)] for k in np.unique(y)}}
    for key, value in result.items():
        print(f"{key}: {json.dumps(value, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
