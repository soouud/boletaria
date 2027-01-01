"""Exploración, no examen: ¿una fórmula mejor sabría distinguir el sitio? Se aprende en una comarca y se examina en la otra, con la misma cuenta que n2.
Nada de esto va a la app: las citas son de uso no comercial."""
import json, sys
import numpy as np
import n2_examen as n2
from n2_examen import *
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

n2.MAPAS = MAPAS = {z: mapas(z) for z in ("navarra_ultzama", "navarra_erro")}
NUM = ["dem", "slope_deg", "northness", "eastness", "twi", "tpi_local", "tpi_broad", "fcc_pct", "soil_ph", "soil_sand_pct", "wind_exposure"]
def rasgos(zona):
    e, _ = MAPAS[zona]; s = e.static; suave = lambda a: uniform_filter(np.nan_to_num(a.astype(float)), 3, mode="nearest")
    X = [suave(s[k]) for k in NUM] + [suave((s["host_id"] == k).astype(float)) for k in (1, 2, 4)] + [suave((s["host_id"] < .5).astype(float)), suave(np.minimum(s["walk_min"], 120))]
    X = np.dstack(X); X[..., 0] += Z[zona].elevation_shift_m; return X
NOMBRES = NUM + ["pino", "roble", "haya", "claro cerca", "minutos andando"]
XX = {z: rasgos(z) for z in MAPAS}
def tabla(zona, sp_s):
    e, _ = MAPAS[zona]; y, x, q, ya = [], [], [], set()
    for c in citas:
        if c["z"] != zona: continue
        sp = (c["sp"] or "").replace("Boletus ", "") if c["gen"] == "Boletus" else ""; pos = sp in sp_s
        if not pos and (c["gen"] not in CON_ARBOL or sp in DIA): continue
        a, b = wgs84_to_utm30n(c["lon"], c["lat"]); r, k = (int(round(float(v))) for v in e.grid.xy_to_rowcol(a, b)); u = (c["q"], pos, int(a // 150), int(b // 150))
        if u in ya or not (0 <= r < e.grid.height and 0 <= k < e.grid.width): continue
        ya.add(u); y.append(pos); x.append(XX[zona][r, k]); q.append(c["q"])
    y = np.array(y); q = np.array(q); n = Counter(zip(q, y)); w = np.array([min(n[a, b], 10) / n[a, b] for a, b in zip(q, y)]); w[y] *= w[~y].sum() / w[y].sum(); return np.array(x), y, w
MOD = {"regresión": lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=500)), "árboles": lambda: HistGradientBoostingClassifier(max_iter=80, learning_rate=.05, max_leaf_nodes=8, min_samples_leaf=25, l2_regularization=5)}
def probar(sp_s, quita=()):
    usa = [i for i, n in enumerate(NOMBRES) if n not in quita]
    for z in MAPAS:
        otra = next(o for o in MAPAS if o != z); x, y, w = tabla(otra, sp_s)
        for n, f in MOD.items():
            m = f(); kw = {"logisticregression__sample_weight": w} if n == "regresión" else {"sample_weight": w}; m.fit(x[:, usa], y, **kw)
            p = m.predict_proba(XX[z].reshape(-1, len(NOMBRES))[:, usa])[:, 1].reshape(XX[z].shape[:2])
            for sp in sp_s: MAPAS[z][1][sp][n] = p
    return [f for f in examinar() if f["sp"] in sp_s]
R = {}
for n, s in {"los cuatro boletus": list(DIA), "edulis": ["edulis"], "reticulatus": ["reticulatus"]}.items():
    F = probar(s); R[n] = {k: media(F, k) for k in ("mapa", *MOD)}; print(n, len(F), {k: (v["valor"], v["ic95_personas"], v["ic95_cuadros"]) for k, v in R[n].items()})
F = probar(list(DIA), quita=("minutos andando",)); print("sin los minutos andando", {k: (v["valor"], v["ic95_personas"]) for k in MOD for v in [media(F, k)]})
json.dump(dict(_que_es="Exploración: aprender en una comarca de Navarra y examinar en la otra. Misma cuenta que navarra_ladera.json. 0,5 azar", resultado=R), open(RAIZ / "data/validation/navarra_se_puede_aprender.json", "w"), ensure_ascii=False, indent=1)
