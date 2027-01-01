"""El examen de SIN_INATURALIST.md: la misma receta y las mismas vueltas que scripts/train_shadow_model.py, cambiando solo con qué se aprende.
Uso:  BOLETARIA_EXPLORACION=... PYTHONPATH=src:scripts python3 s3_examen.py salida/ tabla | examen | resumen | candidato
"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import numpy as np

SAL = Path(sys.argv[1]).resolve(); RAIZ = Path(__file__).resolve().parents[3]; sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]
import train_shadow_model as tsm
from train_shadow_model import DATA, D0, FOLDS, boot, fit, fit_calendar, groups, sh, with_calendar

VERSIONES = ("actual", "sin_sus_citas", "estricta", "control")
NOMBRE = {s: f"Boletus {s}" for s in sh.SPECIES}

def tabla():
    """Las 902 citas que no son de iNaturalist, con días de comparación nuevos y las señales calculadas como en `load()`."""
    os.chdir(DATA); meta = json.loads(Path("meta.json").read_text()); D = json.loads((SAL / "duenos.json").read_text()); E = json.loads((SAL / "dias.json").read_text())
    rng = np.random.default_rng(11); last = (date(2026, 12, 10) - D0).days; filas = []
    for i, o in D.items():
        m = meta[int(i)]
        if o["inat"] is not False or m["centro"]: continue
        hoy = (date.fromisoformat(m["iso"]) - D0).days; z = f"{round(m['lat'] * 2) / 2},{round(m['lon'] * 2) / 2},{m['y']}"
        for q, tp in (("plantas", "Dp"), ("setas", "Ds")):
            c = [((date(m["y"], 1, 1) - D0).days + int(d) - 1, n) for d, n in E[q].get(z, {}).items()]; c = [(d, n) for d, n in c if abs(d - hoy) > 3 and d <= last]
            if len(c) < 8: continue
            d, w = map(np.array, zip(*c)); filas.append((int(i), tp, np.r_[hoy, rng.choice(d, 30, p=w / w.sum())]))
    pt = np.load("puntos.npz"); spain = {int(s): k for k, s in enumerate(pt["sid"])}; ids = sorted({f[0] for f in filas}); abroad = [i for i in ids if i not in spain]
    cells = sorted({tsm._gc(meta[i]["lat"], meta[i]["lon"]) for i in abroad}); where = {c: k for k, c in enumerate(cells)}; W, dem = tsm._carga(cells), tsm._dem()
    around = [(p, q) for p in (-0.1, 0, 0.1) for q in (-0.1, 0, 0.1)]
    elc = [np.nanmean([tsm._topo(dem, 36 + c[0] * 0.25 + p, -10 + c[1] * 0.25 + q)[0] for p, q in around]) for c in cells]
    aP, aT, aN = pt["am_P"], pt["am_T"], pt["am_TN"]; all_doy = sh.day_of_year([(D0 + timedelta(days=k)).isoformat() for k in range(last + 1)]); flat = np.zeros(366); S = {}
    for a0 in range(0, len(ids), 100):
        g = ids[a0 : a0 + 100]; A = np.empty((len(g), 3, last + 1), np.float32)
        for r, i in enumerate(g):
            if i in spain: k = spain[i]; A[r] = aP[k][: last + 1], aT[k][: last + 1], aN[k][: last + 1]
            else:
                c = where[tsm._gc(meta[i]["lat"], meta[i]["lon"])]; h = tsm._topo(dem, meta[i]["lat"], meta[i]["lon"])[0]; dz = sh.LAPSE_C_PER_M * ((h if np.isfinite(h) else elc[c]) - elc[c])
                A[r] = W["P"][c][: last + 1], W["T"][c][: last + 1] + dz, W["TN"][c][: last + 1] + dz
        sig = sh.compute_signals(*np.nan_to_num(A).transpose(1, 0, 2)); nor = sh.normals(sig, all_doy)
        for r, i in enumerate(g):
            for f, tp, idx in filas:
                if f == i: S[i, tp] = (sh.build_features({k: v[r] for k, v in sig.items()}, {k: v[r] for k, v in nor.items()}, flat, idx, all_doy).astype(np.float32), idx)
    X, cited, st, tps, doy = [], [], [], [], []
    for i, tp, _ in filas: x, idx = S[i, tp]; X.append(x); cited += [True] + [False] * 30; st += [i] * 31; tps += [tp] * 31; doy.append(all_doy[idx])
    st = np.array(st); m = [meta[i] for i in st]
    np.savez(SAL / "estricta.npz", X=np.concatenate(X), cited=np.array(cited), st=st, tp=np.array(tps), doy=np.concatenate(doy), year=np.array([q["y"] for q in m]), sp=np.array([sh.SPECIES.index(q["g"].split()[1]) for q in m]))
    print("citas", len(ids), {t: sum(f[1] == t for f in filas) for t in ("Dp", "Ds")})

def aprende(v):
    """(X, citada, seta, día, año) con lo que aprende cada versión, sin el centro."""
    if v == "estricta": e = np.load(SAL / "estricta.npz"); return [e[k] for k in ("X", "cited", "sp", "doy", "year")]
    d = np.load(DATA / "shadow_tabla.npz"); use = d["free"] & ~d["centre"] & (d["tp"] != "A"); st = d["st"]; D = json.loads((SAL / "duenos.json").read_text())
    if v == "sin_sus_citas": use = use & np.isin(st, [int(i) for i, o in D.items() if o["inat"] is False])
    if v == "control": ids = np.unique(st[use]); n = sum(o["inat"] is False for i, o in D.items() if int(i) in set(ids.tolist())); use = use & np.isin(st, np.random.default_rng(5).choice(ids, n, replace=False))
    return [d[k][use] for k in ("X", "cited", "sp", "doy", "year")]

def vuelta(j):
    v, k = j; f = SAL / f"v_{v}_{k}.json"
    if f.exists(): return
    X, cited, sp, doy, year = aprende(v); tr = ~np.isin(year, FOLDS[k]); cal = fit_calendar(doy, cited, sp, tr); m = fit(with_calendar(X[tr], cal, sp[tr], doy[tr]), cited[tr])
    d = np.load(DATA / "shadow_tabla.npz"); held = np.isin(d["year"], FOLDS[k]); out = {}
    for t in ("Dp", "Ds", "A"):
        te = held & d["spain"] & (d["tp"] == t); Z = with_calendar(d["X"][te], cal, d["sp"][te], d["doy"][te]); s = sh.raw_score(m, Z)
        out[t] = {int(d["st"][te][a]): float(np.mean((s[a] > s[a + 1 : b]) + 0.5 * (s[a] == s[a + 1 : b]))) for a, b in groups(d["cited"][te])}
    f.write_text(json.dumps(out)); print(v, k, flush=True)

def resumen():
    d = np.load(DATA / "shadow_tabla.npz"); info = {int(s): (int(y), bool(c), int(p)) for s, y, c, p in zip(d["st"], d["year"], d["centre"], d["sp"])}
    V = {v: {t: {} for t in ("Dp", "Ds", "A")} for v in VERSIONES}
    for v in VERSIONES:
        for k in range(len(FOLDS)):
            for t, s in json.loads((SAL / f"v_{v}_{k}.json").read_text()).items(): V[v][t].update({int(i): x for i, x in s.items()})
    R = {}
    for v in VERSIONES:
        for t in ("Dp", "Ds", "A"):
            G = {"centro": lambda i: info[i][1], "resto_de_España": lambda i: not info[i][1], **{f"España, {s}": (lambda n: lambda i: info[i][2] == n)(n) for n, s in enumerate(sh.SPECIES)}}
            for zona, q in G.items():
                ids = [i for i in V[v][t] if q(i)]
                if len(ids) < 40: continue
                a, r, y = (np.array([f(i) for i in ids]) for f in (V[v][t].get, V["actual"][t].get, lambda i: info[i][0])); x = dict(nota=boot(a, y), citas=len(ids))
                if v != "actual": x["diferencia_con_la_actual"] = boot(a, y, r)
                R.setdefault(v, {}).setdefault(t, {})[zona] = x
    ok = {v: all(R[v][t]["centro"]["diferencia_con_la_actual"][0] >= -0.02 and R[v][t]["centro"]["diferencia_con_la_actual"][1][0] > -0.03 for t in ("Dp", "A")) for v in VERSIONES[1:]}
    pub = json.loads((RAIZ / "data/validation/shadow_model_v1.json").read_text()); igual = {f"{t} {z}": [R["actual"][t][z]["nota"][0], pub[t][z]["auc"][0]] for t in pub for z in pub[t]}
    n = {v: int(x[1].sum()) for v, x in ((v, aprende(v)) for v in VERSIONES)}
    out = dict(_que_es="Modelo congelado sin iNaturalist. 0,5 es azar. Reglas en docs/knowledge/meteo/SIN_INATURALIST.md", grupos_de_aprendizaje=n, actual_frente_a_publicado=igual, sirve=ok, notas=R)
    (RAIZ / "data/validation/sin_inaturalist.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(dict(n=n, igual=igual, sirve=ok), ensure_ascii=False))
    for t in ("Dp", "Ds", "A"):
        for z in R["actual"][t]: print(t, z, R["actual"][t][z]["citas"], " | ".join(f"{v} {R[v][t][z]['nota'][0]:.3f} {R[v][t][z].get('diferencia_con_la_actual', '')}" for v in VERSIONES))

def candidato(v):
    """La versión que sirve, entrenada con todos los años y con lo normal de cada comarca. Se queda aquí: la app no lo lee."""
    import freeze_shadow_model as fz
    sh.MODEL_ID, sh.MODEL_PATH = "boletaculo-shadow-v2-candidato", Path(__file__).resolve().parent / "boletaculo_shadow_v2_candidato.npz"
    X, cited, sp, doy, year = aprende(v)  # `freeze` espera la tabla entera: aquí ya viene solo lo que se aprende
    tp = np.load(SAL / "estricta.npz")["tp"] if v == "estricta" else np.full(len(cited), "Dp")
    fz.freeze(dict(X=X, cited=cited, sp=sp, doy=doy, free=np.ones(len(cited), bool), centre=np.zeros(len(cited), bool), tp=tp, spain=np.zeros(len(cited), bool)), fit, fit_calendar, with_calendar, DATA)

if __name__ == "__main__":
    if sys.argv[2] == "tabla": tabla()
    elif sys.argv[2] == "examen":
        with ProcessPoolExecutor(3) as ex: list(ex.map(vuelta, [(v, k) for k in range(len(FOLDS)) for v in VERSIONES]))
    elif sys.argv[2] == "resumen": resumen()
    elif sys.argv[2] == "candidato": candidato(sys.argv[3])
