#!/usr/bin/env python3
"""Entrena y examina el modelo congelado (src/boletus_madrid/model/shadow.py).

Necesita los datos generados en ``data/raw/exploracion`` (ver ``research/exploracion_2026_12``).

    PYTHONPATH=src python3 scripts/train_shadow_model.py examinar   # sin los años examinados ni el centro de España
    PYTHONPATH=src python3 scripts/train_shadow_model.py congelar   # escribe el fichero definitivo

OJO: `congelar` crea un modelo NUEVO. El que está en producción no se toca: cambia MODEL_ID y el nombre del fichero.

- Aprende solo de citas CC0 y CC BY, y ninguna del centro de España (40,0–42,6 N; 7,0–1,6 O).
- Tiempo: ERA5 fuera de España; dentro, estaciones de AEMET mezcladas, como en la app.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
import glob
import json
import math
import os
from pathlib import Path
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from boletus_madrid.model import shadow as sh  # noqa: E402

DATA = Path(os.environ.get("BOLETARIA_EXPLORACION", ROOT / "data" / "raw" / "exploracion"))
OUT = ROOT / "data" / "validation" / "shadow_model_v1.json"
FOLDS = [(2010, 2011, 2012), (2013, 2014), (2015, 2016), (2017, 2018), (2019, 2020), (2021, 2022), (2023, 2024), (2025, 2026)]
D0 = date(2009, 1, 1)
N_DAYS = (date(2027, 1, 1) - D0).days
E0 = (D0 - date(1970, 1, 1)).days
C = sh.FEATURES.index
LINEAR = [C("calendar"), C("normal_temp"), C("rain45"), C("rare_rain45"), C("rare_rain90")]


def _gc(la: float, lo: float) -> tuple[int, int]:
    return (int(round((la - 36) / 0.25)), int(round((lo + 10) / 0.25)))


def _dem() -> dict[tuple[int, int], np.ndarray]:
    import rasterio

    out: dict[tuple[int, int], np.ndarray] = {}
    for f in glob.glob("dem/*.tif"):
        la, lo = map(int, f[4:-4].split("_"))
        with rasterio.open(f) as r:
            out[la, lo] = r.read(1).astype(np.float32)
    return out


def _topo(D: dict[tuple[int, int], np.ndarray], la: float, lo: float) -> list[float]:
    t = (math.floor(la), math.floor(lo))
    a = D.get(t)
    if a is None:
        return [float("nan")] * 6
    h, w = a.shape
    i = min(h - 1, int((t[0] + 1 - la) * h))
    j = min(w - 1, int((lo - t[1]) * w))
    g = lambda k: a[max(0, i - k) : i + k + 1, max(0, j - k) : j + k + 1]
    s = g(2)
    dy = 111200 / h
    dx = 111200 * math.cos(math.radians(la)) / w
    gy, gx = np.gradient(s, dy, dx)
    sy, sx = float(gy.mean()), float(gx.mean())
    sl = math.degrees(math.atan(math.hypot(sx, sy)))
    asp = math.atan2(-sx, sy)
    return [float(np.median(g(1))), sl, math.cos(asp) * min(sl, 30) / 30, math.sin(asp) * min(sl, 30) / 30, float(g(1).mean() - g(6).mean()), float(g(6).std())]


def _carga(cells: list[tuple[int, int]]) -> dict[str, np.ndarray]:
    ix = np.array(cells)
    out: dict[str, np.ndarray] = {}
    for k, ch in {"p": 1, "t": 3}.items():
        A = np.full((ch, len(cells), N_DAYS), np.nan, np.float32)
        for f in glob.glob(f"era/{k}_*.npy"):
            d = int(f.split("_")[-1][:-4]) - E0
            a = np.load(f)[:, ix[:, 0], ix[:, 1]]
            n = a.shape[2]
            s = max(0, -d)
            e = min(n, N_DAYS - d)
            if e > s:
                b = a[:, :, s:e]
                dst = A[:, :, d + s : d + e]
                ok = np.isfinite(b)
                dst[ok] = b[ok]
        out[k] = A
    return dict(P=out["p"][0], T=out["t"][0], TN=out["t"][1])


def smooth(days, bw=12.0):
    x = np.abs(np.asarray(days, float)[:, None] - np.arange(1, 367))
    return np.exp(-np.minimum(x, 366 - x) ** 2 / (2 * bw * bw)).mean(0)


def fit_calendar(doy, cited, sp, use):
    """Época de cada especie frente a los días en que había gente mirando."""
    people = smooth(doy[use & ~cited]) + 0.15 / 366
    return np.stack([np.log(smooth(doy[use & cited & (sp == s)]) / people + 1e-3) for s in range(4)])


def groups(cited):
    b = np.r_[np.flatnonzero(cited), len(cited)]
    return list(zip(b[:-1], b[1:]))


def fit(X, cited, seeds=3):
    """Árboles + redes pequeñas + regla lineal. Devuelve solo matrices de numpy."""
    import lightgbm as lgb
    from sklearn.linear_model import LogisticRegression
    from sklearn.neural_network import MLPClassifier

    g = groups(cited)
    size = np.concatenate([np.full(b - a, b - a - 1) for a, b in g])
    w = np.where(cited, 1.0, 1.0 / np.maximum(size, 1))
    m = {"mean": X.mean(0), "std": X.std(0) + 1e-6}
    feat, thr, left, right, value, roots = [], [], [], [], [], []

    def add(node):
        k = len(feat)
        for lst, v in ((feat, -1), (thr, 0.0), (left, 0), (right, 0), (value, node.get("leaf_value", 0.0))):
            lst.append(v)
        if "split_feature" in node:
            feat[k], thr[k] = node["split_feature"], node["threshold"]
            left[k], right[k] = add(node["left_child"]), add(node["right_child"])
        return k

    for s in range(seeds):
        t = lgb.LGBMClassifier(n_estimators=250, learning_rate=0.03, num_leaves=15, min_child_samples=80, subsample=0.7, subsample_freq=1,
                               colsample_bytree=0.4, reg_lambda=10, n_jobs=1, random_state=s, verbose=-1).fit(X, cited, sample_weight=w)
        roots += [add(i["tree_structure"]) for i in t.booster_.dump_model()["tree_info"]]
    m.update(tree_feature=np.array(feat, np.int32), tree_threshold=np.array(thr), tree_left=np.array(left, np.int32),
             tree_right=np.array(right, np.int32), tree_value=np.array(value) / seeds, tree_roots=np.array(roots, np.int32))
    Z = np.clip((X - m["mean"]) / m["std"], -4, 4)
    pick = np.r_[np.repeat(np.flatnonzero(cited), 8), np.flatnonzero(~cited)]
    m["net_count"] = np.array(4)
    for k in range(4):
        n = MLPClassifier((48, 24), alpha=3.0, learning_rate_init=1e-3, max_iter=25, early_stopping=True, validation_fraction=0.1,
                          batch_size=256, random_state=k).fit(Z[pick], cited[pick])
        for i in range(3):
            m[f"net{k}_w{i}"], m[f"net{k}_b{i}"] = n.coefs_[i], n.intercepts_[i]
    D, wd = [], []
    for a, b in g:
        d = X[a, LINEAR] - X[a + 1 : b, LINEAR][:15]
        D.append(d)
        wd += [1 / max(1, len(d))] * len(d)
    D, wd = np.concatenate(D), np.array(wd)
    s = D.std(0) + 1e-6
    lr = LogisticRegression(fit_intercept=False, max_iter=300).fit(np.r_[D / s, -D / s], np.repeat([1, 0], len(D)), np.r_[wd, wd])
    m["linear"] = np.zeros(X.shape[1])
    m["linear"][LINEAR] = lr.coef_[0] / s
    parts = (sh._trees(m, X), sh._networks(m, X), X @ m["linear"])
    m["part_mean"], m["part_std"] = np.array([p.mean() for p in parts]), np.array([p.std() for p in parts])
    return m


def load():
    """Tabla de citas y días de comparación, con las señales calculadas por el código de la app."""
    os.chdir(DATA)

    meta = json.loads(Path("meta.json").read_text())
    z, pt = np.load("tabla.npz"), np.load("puntos.npz")
    st, tp, y, col = z["st"], z["tp"], z["y"], list(z["col"])
    obj = np.array([m["obj"] for m in meta])
    keep = obj[st] & (tp != "A")
    doy, st_k, tp_k, cited = z["X"][keep, col.index("doy")].astype(int), st[keep], tp[keep], y[keep] == 1
    year = np.array([m["y"] for m in meta])
    start = np.array([(date(int(a), 1, 1) - D0).days for a in range(2009, 2028)])
    idx = start[year[st_k] - 2009] + doy - 1
    am = np.load("tabla_am.npz")
    a = am["tp"] == "A"
    st_all, tp_all = np.r_[st_k, am["st"][a]], np.r_[tp_k, am["tp"][a]]
    idx_all, cited_all = np.r_[idx, am["i"][a]], np.r_[cited, am["y"][a] == 1]
    ids = np.unique(st_all)
    spain = {int(s): i for i, s in enumerate(pt["sid"])}
    abroad = [i for i in ids if i not in spain]
    cells = sorted({_gc(meta[i]["lat"], meta[i]["lon"]) for i in abroad})
    where = {c: i for i, c in enumerate(cells)}
    W, D = _carga(cells), _dem()
    around = [(p, q) for p in (-0.1, 0, 0.1) for q in (-0.1, 0, 0.1)]
    elc = [np.nanmean([_topo(D, 36 + c[0] * 0.25 + p, -10 + c[1] * 0.25 + q)[0] for p, q in around]) for c in cells]
    n = W["P"].shape[1]
    A = np.empty((len(ids), 3, n), np.float32)
    for r, i in enumerate(ids):
        if int(i) in spain:
            k = spain[int(i)]
            A[r] = pt["am_P"][k], pt["am_T"][k], pt["am_TN"][k]
        else:
            c = where[_gc(meta[i]["lat"], meta[i]["lon"])]
            h = _topo(D, meta[i]["lat"], meta[i]["lon"])[0]
            dz = sh.LAPSE_C_PER_M * ((h if np.isfinite(h) else elc[c]) - elc[c])
            A[r] = W["P"][c], W["T"][c] + dz, W["TN"][c] + dz
    last = (date(2026, 12, 10) - D0).days
    A = np.nan_to_num(A[:, :, : last + 1])
    all_doy = sh.day_of_year([(D0 + timedelta(days=i)).isoformat() for i in range(last + 1)])
    X = np.empty((len(st_all), len(sh.FEATURES)), np.float32)
    row = np.searchsorted(ids, st_all)
    order = np.argsort(row, kind="stable")
    bounds = np.r_[np.flatnonzero(np.r_[True, np.diff(row[order]) > 0]), len(order)]
    flat = np.zeros(366)
    for a0 in range(0, len(ids), 200):
        sig = sh.compute_signals(*A[a0 : a0 + 200].transpose(1, 0, 2))
        nor = sh.normals(sig, all_doy)
        for r in range(a0, min(a0 + 200, len(ids))):
            o = order[bounds[r] : bounds[r + 1]]
            X[o] = sh.build_features({k: v[r - a0] for k, v in sig.items()}, {k: v[r - a0] for k, v in nor.items()}, flat, idx_all[o], all_doy)
    m = [meta[i] for i in st_all]
    return dict(
        X=X, cited=cited_all, st=st_all, tp=tp_all, doy=all_doy[idx_all], year=year[st_all],
        sp=np.array([sh.SPECIES.index(q["g"].split()[1]) for q in m]), spain=np.array([q["c"] == "ES" for q in m]),
        free=np.array(["by/4.0" in q["lic"] or "zero" in q["lic"] for q in m]), centre=np.array([q["centro"] for q in m]))


def with_calendar(X, cal, sp, doy):
    X = np.array(X, float)
    X[:, C("calendar")] = cal[sp, doy - 1]
    return X


def exam_fold(k):
    d = np.load(DATA / "shadow_tabla.npz")
    held = np.isin(d["year"], FOLDS[k])
    tr = d["free"] & ~d["centre"] & ~held & (d["tp"] != "A")  # la misma receta que se congela
    cal = fit_calendar(d["doy"], d["cited"], d["sp"], tr)
    m = fit(with_calendar(d["X"][tr], cal, d["sp"][tr], d["doy"][tr]), d["cited"][tr])
    out = {}
    for test in ("Dp", "Ds", "A"):  # días con gente, días con buscadores de setas, misma fecha de otros años
        te = held & d["spain"] & (d["tp"] == test)
        X = with_calendar(d["X"][te], cal, d["sp"][te], d["doy"][te])
        for name, v in (("congelado", sh.raw_score(m, X)), ("calendario", X[:, C("calendar")])):
            s = {}
            for a, b in groups(d["cited"][te]):
                s[int(d["st"][te][a])] = float(np.mean((v[a] > v[a + 1 : b]) + 0.5 * (v[a] == v[a + 1 : b])))
            out[test, name] = s
    return out


def boot(v, years, ref=None, n=3000):
    x = v if ref is None else v - ref
    u = np.unique(years)
    r = np.random.default_rng(1)
    S, N = np.array([x[years == k].sum() for k in u]), np.array([(years == k).sum() for k in u])
    ix = r.integers(0, len(u), (n, len(u)))
    return round(float(x.mean()), 3), [round(float(q), 3) for q in np.percentile(S[ix].sum(1) / N[ix].sum(1), [2.5, 97.5])]


def main() -> None:
    cache = DATA / "shadow_tabla.npz"
    if not cache.exists():
        np.savez(cache, **load())
    if sys.argv[1:] == ["examinar"]:
        with ProcessPoolExecutor(4) as pool:
            parts = list(pool.map(exam_fold, range(len(FOLDS))))
        d = np.load(cache)
        info = {int(s): (int(y), bool(c)) for s, y, c in zip(d["st"], d["year"], d["centre"])}
        out = {}
        for key in parts[0]:
            if key[1] != "congelado":
                continue
            v = {k: x for p in parts for k, x in p[key].items()}
            c = {k: x for p in parts for k, x in p[key[0], "calendario"].items()}
            for zone, want in (("resto_de_España", False), ("centro", True)):
                ids = [i for i in v if info[i][1] == want]
                a, b, yy = np.array([v[i] for i in ids]), np.array([c[i] for i in ids]), np.array([info[i][0] for i in ids])
                r = dict(auc=boot(a, yy), calendario=boot(b, yy), diferencia=boot(a, yy, b), citas=len(ids))
                out.setdefault(key[0], {})[zone] = r
                print(key[0], zone, r, flush=True)
        OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    elif sys.argv[1:] == ["congelar"]:
        import freeze_shadow_model

        freeze_shadow_model.freeze(np.load(cache), fit, fit_calendar, with_calendar, DATA)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
