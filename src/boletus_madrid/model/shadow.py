"""Frozen season-and-year model. Logged every day, and half of the «when» of the boletus score (model/when_blend.py).

Answers «how good is this date in this zone», not «where». It learns from open-licence citations and only
needs what the app already stores every day: rain, mean and minimum temperature of the last 90 days.

The weights live in `data/models/boletaculo_shadow_v1.npz` and must not change: a new version gets a new
file and a new MODEL_ID. Why it exists and how it will be judged: docs/knowledge/meteo/MODELO_CONGELADO.md
"""

from __future__ import annotations

from datetime import date, timedelta
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from ..config import DATA_DIR

MODEL_ID = "boletaculo-shadow-v1"
MODEL_PATH = DATA_DIR / "models" / "boletaculo_shadow_v1.npz"
ADDED_ZONES_PATH = DATA_DIR / "models" / "added_zones_normals.npz"
ADDED_ZONES_SHA256 = "9c7908b8414ce4124109beae2bbe2b7516930c0503f9e06d5fabdb7ece9d1262"  # scripts/build_zone.py prints the new one
MODEL_SHA256 = "4aa1aeb1532ac04be6cb74f3045571418078d908b68754ca2bcb7d99261b7914"
SPECIES = ("edulis", "pinophilus", "aereus", "reticulatus")
HISTORY_DAYS = 90
LAPSE_C_PER_M = -0.0065

# Signals compared with what is normal for that place and date
_RARE = ("rain15", "rain30", "rain45", "rain90", "temp20", "tmin10")


# --------------------------------------------------------------------------- signals (shared with training)
def _rolling_sum(a: np.ndarray, n: int) -> np.ndarray:
    out = np.full(a.shape, np.nan)
    c = np.concatenate([np.zeros(a.shape[:-1] + (1,)), np.cumsum(a, axis=-1)], axis=-1)
    out[..., n - 1 :] = c[..., n:] - c[..., :-n]
    return out


def _shift(a: np.ndarray, k: int) -> np.ndarray:
    out = np.full(a.shape, np.nan)
    out[..., k:] = a[..., :-k]
    return out


def _rolling_min(a: np.ndarray, n: int) -> np.ndarray:
    out = np.full(a.shape, np.nan)
    out[..., n - 1 :] = np.lib.stride_tricks.sliding_window_view(a, n, axis=-1).min(-1)
    return out


def _days_since(rain3: np.ndarray, threshold: float, cap: int = 60) -> np.ndarray:
    out = np.empty(rain3.shape)
    run = np.full(rain3.shape[:-1], float(cap))
    for i in range(rain3.shape[-1]):
        run = np.where(np.nan_to_num(rain3[..., i]) >= threshold, 0.0, np.minimum(run + 1, cap))
        out[..., i] = run
    return np.log1p(out)


def compute_signals(rain: np.ndarray, tmean: np.ndarray, tmin: np.ndarray) -> Dict[str, np.ndarray]:
    """Weather signals for every day of one or many daily series (last axis = days, no gaps)."""
    rain = np.maximum(np.asarray(rain, float), 0.0)
    tmean, tmin = np.asarray(tmean, float), np.asarray(tmin, float)
    root = lambda a: np.sqrt(np.maximum(a, 0.0))  # noqa: E731
    out = {f"rain{n}": root(_rolling_sum(rain, n)) for n in (3, 7, 15, 30, 45, 60, 90)}
    out["rain8_22"] = root(_shift(_rolling_sum(rain, 15), 7))
    out["rain15_45"] = root(_shift(_rolling_sum(rain, 31), 14))
    rain3 = _rolling_sum(rain, 3)
    out["since15mm"], out["since30mm"] = _days_since(rain3, 15.0), _days_since(rain3, 30.0)
    out["wet_days30"] = _rolling_sum((rain >= 1.0).astype(float), 30)
    for n in (7, 20, 45):
        out[f"temp{n}"] = _rolling_sum(tmean, n) / n
    out["tmin10"] = _rolling_sum(tmin, 10) / 10
    out["coldest14"], out["coldest30"] = _rolling_min(tmin, 14), _rolling_min(tmin, 30)
    out["cooling"] = _rolling_sum(tmean, 10) / 10 - _shift(_rolling_sum(tmean, 20) / 20, 10)
    out["range10"] = _rolling_sum(tmean - tmin, 10) / 10
    return out


_LEVELS = tuple(compute_signals(*np.zeros((3, HISTORY_DAYS + 1))))
FEATURES = ("calendar", "normal_temp", "normal_rain30", *_LEVELS, *(f"rare_{k}" for k in _RARE))


def day_of_year(days: Sequence[str]) -> np.ndarray:
    return np.array([date.fromisoformat(d).timetuple().tm_yday for d in days])


def normals(signals: Dict[str, np.ndarray], doy: np.ndarray, half: int = 10) -> Dict[str, np.ndarray]:
    """Mean and spread of each compared signal by day of year (1..366), over all years, for each series."""
    out: Dict[str, np.ndarray] = {}
    sel = [np.minimum(np.abs(doy - d), 366 - np.abs(doy - d)) <= half for d in range(1, 367)]
    for k in _RARE:
        a = signals[k]
        out[f"{k}_mean"] = np.stack([np.nanmean(a[..., s], axis=-1) for s in sel], axis=-1)
        out[f"{k}_std"] = np.stack([np.nanstd(a[..., s], axis=-1) for s in sel], axis=-1)
    return out


def build_features(
    signals: Dict[str, np.ndarray], normal: Dict[str, np.ndarray], calendar: np.ndarray, idx: np.ndarray, doy: np.ndarray
) -> np.ndarray:
    """Rows = the requested days of ONE series (1-D signals); columns = FEATURES."""
    idx = np.asarray(idx)
    d = np.asarray(doy)[idx] - 1
    cols = [calendar[d], normal["temp20_mean"][d], normal["rain30_mean"][d]]
    cols += [signals[k][idx] for k in _LEVELS]
    cols += [(signals[k][idx] - normal[f"{k}_mean"][d]) / (normal[f"{k}_std"][d] + 1e-3) for k in _RARE]
    return np.stack(cols, axis=1)


# --------------------------------------------------------------------------- prediction, numpy only
def _trees(m: Dict[str, np.ndarray], X: np.ndarray) -> np.ndarray:
    """Sum of decision trees stored as flat arrays, all walked down at once. Leaves have feature = -1."""
    feat, thr, left, right, value = (m[f"tree_{k}"] for k in ("feature", "threshold", "left", "right", "value"))
    rows = np.arange(len(X))[None, :]
    node = np.repeat(np.asarray(m["tree_roots"])[:, None], len(X), axis=1)
    while True:
        f = feat[node]
        inner = f >= 0
        if not inner.any():
            return value[node].sum(axis=0)
        go_left = X[rows, np.maximum(f, 0)] <= thr[node]
        node = np.where(inner, np.where(go_left, left[node], right[node]), node)


def _networks(m: Dict[str, np.ndarray], X: np.ndarray) -> np.ndarray:
    Z = np.clip((X - m["mean"]) / m["std"], -4.0, 4.0)
    out = np.zeros(len(X))
    for k in range(int(m["net_count"])):
        a = Z
        for layer in range(3):
            a = a @ m[f"net{k}_w{layer}"] + m[f"net{k}_b{layer}"]
            if layer < 2:
                a = np.maximum(a, 0.0)
        out += a[:, 0]
    return out / int(m["net_count"])


def raw_score(m: Dict[str, np.ndarray], X: np.ndarray) -> np.ndarray:
    """Mean of trees, networks and a linear rule, each on the scale it had in training."""
    X = np.asarray(X, float)
    parts = (_trees(m, X), _networks(m, X), X @ m["linear"])
    return np.mean([(p - c) / s for p, c, s in zip(parts, m["part_mean"], m["part_std"])], axis=0)


# --------------------------------------------------------------------------- frozen artefact
_CACHE: Dict[str, Any] = {}


def file_sha256(path: Path = MODEL_PATH) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _with_added_zones(m: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
    """What is normal in the comarcas added after freezing (scripts/build_zone.py). What the model learnt does not change."""
    if not ADDED_ZONES_PATH.exists() or file_sha256(ADDED_ZONES_PATH) != ADDED_ZONES_SHA256:
        return m  # without them those comarcas use the formula alone
    with np.load(ADDED_ZONES_PATH, allow_pickle=False) as extra:
        return {**m, **{k: np.concatenate([m[k], extra[k].astype(m[k].dtype) if m[k].dtype.kind == "f" else extra[k]]) for k in extra.files}}


def load_model(path: Path = MODEL_PATH) -> Optional[Dict[str, np.ndarray]]:
    """The frozen weights, or None if the file is missing or is not the one that was frozen."""
    key = str(path)
    if key not in _CACHE:
        ok = Path(path).exists() and file_sha256(path) == MODEL_SHA256
        if ok:
            with np.load(path, allow_pickle=False) as npz:
                _CACHE[key] = _with_added_zones({k: npz[k] for k in npz.files})
        else:
            _CACHE[key] = None
    return _CACHE[key]


def predict_zone(
    zone_id: str, series: Any, targets: Sequence[str], species: Sequence[str] = SPECIES
) -> Dict[str, List[Dict[str, Any]]]:
    """Score per species and date for a zone, from a DailyWeatherSeries that covers the previous 90 days.

    `better_than_pct`: share of the reference years whose same week scored lower. It returns nothing for
    a date without its full 90 days: a gap must not look like a drought.
    """
    m = load_model()
    if m is None or zone_id not in m["zones"] or series is None or not getattr(series, "dates", None) or not targets:
        return {}
    z = int(np.flatnonzero(m["zones"] == zone_id)[0])
    parsed = [date.fromisoformat(str(d)[:10]) for d in series.dates]
    first, last = min(parsed), max(parsed)
    n = (last - first).days + 1
    if n <= HISTORY_DAYS:
        return {}
    days = [(first + timedelta(days=i)).isoformat() for i in range(n)]
    pos = {d: i for i, d in enumerate(days)}
    arr = np.full((3, n), np.nan)
    tmin = series.temp_min_c if series.temp_min_c is not None else np.full(len(series.dates), np.nan)
    for i, d in enumerate(series.dates):
        arr[:, pos[str(d)[:10]]] = series.precip_mm[i], series.temp_2m_c[i], tmin[i]
    arr[1:] += LAPSE_C_PER_M * (float(m["zone_elev_m"][z]) - float(series.ref_elevation_m))
    ok = np.isfinite(arr).all(0)
    idx = [pos[t] for t in targets if t in pos and pos[t] >= HISTORY_DAYS and ok[pos[t] - HISTORY_DAYS : pos[t] + 1].all()]
    if not idx:
        return {}
    signals = compute_signals(*np.where(ok, arr, 0.0))
    doy = day_of_year(days)
    normal = {k: m[f"normal_{k}"][z] for k in (f"{r}_{s}" for r in _RARE for s in ("mean", "std"))}
    out: Dict[str, List[Dict[str, Any]]] = {}
    for sp in species:
        s = SPECIES.index(sp)
        score = raw_score(m, build_features(signals, normal, m["calendar"][s], np.array(idx), doy))
        past = m["past_scores"][z, s][:, (doy[idx] - 1) // 7]  # years x requested dates
        better = np.nanmean(past < score, axis=0) * 100.0
        out[sp] = [
            {"date": days[i], "score": round(float(v), 4), "better_than_pct": round(float(b), 1)} for i, v, b in zip(idx, score, better)
        ]
    return out
