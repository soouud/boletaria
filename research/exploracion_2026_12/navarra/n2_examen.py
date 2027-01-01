"""¿Acierta el mapa la ladera? El examen escrito en docs/knowledge/expansion/NAVARRA.md, apartado 1, tal como se escribió.

Necesita n1_citas.py y las dos comarcas montadas. Escribe data/validation/navarra_ladera.json.
Uso:  BOLETARIA_HIDDEN_ZONES=1 python3 n2_examen.py [nombre de salida]
El examen se hizo con elevation_shift_m = 0. Con la corrección, la salida es navarra_ladera_corregida.json y no cuenta como examen.
"""
import json, math, sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter

RAIZ = Path(__file__).resolve().parents[3]; sys.path[:0] = [str(RAIZ / "src")]
from boletus_madrid.config import DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.geo.crs import wgs84_to_utm30n
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.model.suitability import compute_static_habitat

DIA = {"edulis": "2027-10-25", "pinophilus": "2027-10-25", "aereus": "2027-09-20", "reticulatus": "2027-09-20"}
# Setas que viven con los árboles (micorrícicas). Otros boletos, como Boletus erythropus, también sirven para comparar
CON_ARBOL = set("""Amanita Russula Boletus Tricholoma Cortinarius Thaxterogaster Calonarius Phlegmacium Cystinarius Aureonarius Lactarius Lactifluus Hydnum
Cantharellus Craterellus Hygrophorus Hebeloma Suillus Laccaria Butyriboletus Suillellus Inocybe Inosperma Pseudosperma Xerocomellus Caloboletus Scleroderma
Strobilomyces Leccinum Leccinellum Clavulina Imleria Hemileccinum Xerocomus Neoboletus Rubroboletus Hortiboletus Cyanoboletus Tylopilus Gyroporus Chalciporus
Paxillus Pisolithus Sarcodon Hydnellum Phellodon""".split())
CUADRO, CERCA, TOPE = 150.0, 5000.0, 10

Z = load_zones_config(include_hidden=True)
citas = json.load(open(RAIZ / "data/raw/navarra/citas.json"))
perfiles = load_species_profiles()


def mapas(zona: str) -> tuple:
    """Por seta: la nota que enseña la app y las piezas sueltas con las que se compara. Medias de 150 m."""
    e = BoletusEngine(pilot_dir=DATA_DIR / "zones" / zona, cfg=Z[zona])
    suave = lambda a: uniform_filter(np.nan_to_num(a.astype(np.float64)), 3, mode="nearest")
    out = {}
    for sp, dia in DIA.items():
        nota = e.evaluate(species=sp, target_date=dia, scenario="climatology", use_live_weather=False)["final_suitability"]
        pr = perfiles[sp]
        sube = Z[zona].elevation_shift_m  # 0 en el examen; con la corrección, lo que diga la configuración
        h = compute_static_habitat(e.static, pr, elevation_shift_m=sube)
        ph = pr["soil_ph"]
        sin = compute_static_habitat({**e.static, "soil_ph": np.full_like(e.static["soil_ph"], (ph["opt_low"] + ph["opt_high"]) / 2)}, pr, elevation_shift_m=sube)["static_habitat"]
        hoy = np.where(h["static_habitat"] > 0, nota / np.maximum(h["static_habitat"], 1e-9), np.nan)
        hoy = np.where(np.isfinite(hoy), hoy, np.nanmedian(hoy))
        out[sp] = {"mapa": suave(nota), "sin la regla del suelo": suave(sin * hoy), "solo el árbol": suave(h["host_score"]), "solo la altitud": suave(h["elev_score"]),
                   "solo el suelo": suave(h["ph_score"]), "solo la cubierta": suave(h["fcc_score"]), "solo la humedad del terreno": suave(h["twi_score"]),
                   "solo la pendiente": suave(h["slope_score"]), "solo la orientación": suave(h["aspect_score"])}
    return e, out


def examinar(con_los_suyos: bool = True, tope=TOPE, al_azar: bool = False, seed: int = 7) -> list:
    rng = np.random.default_rng(seed)
    filas = []
    for zona, (e, M) in MAPAS.items():
        g, arbol = e.grid, e.static["host_id"] > 0.5
        P = []
        for c in citas:
            if c["z"] != zona:
                continue
            x, y = wgs84_to_utm30n(c["lon"], c["lat"])
            r, q = (int(round(float(v))) for v in g.xy_to_rowcol(x, y))
            if 0 <= r < g.height and 0 <= q < g.width:
                sp = (c["sp"] or "").replace("Boletus ", "") if (c["sp"] or "").startswith("Boletus ") else ""
                P.append((c["q"], sp if sp in DIA else "", c["gen"], (int(x // CUADRO), int(y // CUADRO)), float(x), float(y), r, q))
        tiene = defaultdict(set)
        for p in P:
            if p[1]:
                tiene[p[1]].add(p[3])
        sitios = {(p[0], p[1], p[3]): p for p in reversed(P) if p[1]}
        otras = {}
        for p in reversed(P):
            if p[2] in CON_ARBOL and not p[1]:
                otras[(p[0], p[3])] = p
        otras = list(otras.values())
        ox, oy, oq = np.array([p[4] for p in otras]), np.array([p[5] for p in otras]), np.array([p[0] for p in otras])
        orc = np.array([p[6:8] for p in otras])
        ar, aq = np.nonzero(arbol)
        ax, ay = (np.asarray(v, float) for v in g.rowcol_to_xy(ar, aq))
        for (quien, sp, cuadro), p in sitios.items():
            if al_azar:
                i = np.flatnonzero(np.hypot(ax - p[4], ay - p[5]) < CERCA)
                i = rng.choice(i, min(400, len(i)), replace=False)
                rc = np.c_[ar[i], aq[i]]
            else:
                ok = (np.hypot(ox - p[4], oy - p[5]) < CERCA) & np.array([o[3] not in tiene[sp] for o in otras])
                suyas = ok & (oq == quien)
                i = np.flatnonzero(suyas if con_los_suyos and suyas.sum() >= 10 else ok)
                rc = orc[i]
            if len(rc) < 10:
                continue
            f = {}
            for k, m in M[sp].items():
                v, w = m[p[6], p[7]], m[rc[:, 0], rc[:, 1]]
                f[k] = float(np.mean((v > w + 1e-9) + 0.5 * (np.abs(v - w) <= 1e-9)))
            filas.append(dict(zona=zona, sp=sp, q=quien, bloque=(zona, int(p[4] // 2000), int(p[5] // 2000)), n=len(rc), **{"v": f}))
    cuantos = Counter(f["q"] for f in filas)
    for f in filas:
        f["w"] = 1.0 if tope is None else min(cuantos[f["q"]], tope) / cuantos[f["q"]] if tope else 1.0 / cuantos[f["q"]]
    return filas


def media(filas: list, clave: str, rival: str = None, seed: int = 3) -> dict:
    v = np.array([f["v"][clave] - (f["v"][rival] if rival else 0) for f in filas]); w = np.array([f["w"] for f in filas])
    out = {"valor": round(float((v * w).sum() / w.sum()), 3)}
    for nombre, campo in (("personas", "q"), ("cuadros", "bloque")):
        ids = {x: i for i, x in enumerate(sorted({f[campo] for f in filas}, key=str))}
        k = np.array([ids[f[campo]] for f in filas]); a, b = np.bincount(k, v * w), np.bincount(k, w)
        s = np.random.default_rng(seed).integers(0, len(ids), (4000, len(ids)))
        d = a[s].sum(1) / b[s].sum(1)
        out[f"ic95_{nombre}"] = [round(float(x), 3) for x in np.percentile(d, [2.5, 97.5])]
    return out


if __name__ == "__main__":
    MAPAS = {z: mapas(z) for z in ("navarra_ultzama", "navarra_erro")}
    F, A = examinar(), examinar(al_azar=True)
    cuenta = lambda fs: dict(sitios=len(fs), personas=len({f["q"] for f in fs}), cuadros=len({f["bloque"] for f in fs}))
    R = {"_que_es": "AUC emparejado de cada sitio de boletus frente a otros a menos de 5 km (0,5 azar). Reglas escritas antes en docs/knowledge/expansion/NAVARRA.md. Cada persona pesa como mucho 10 sitios",
         "principal": {**cuenta(F), **media(F, "mapa")},
         "punto_cualquiera_con_arboles": {**cuenta(A), **media(A, "mapa")},
         "por_comarca": {z: {**cuenta(s), **media(s, "mapa")} for z in MAPAS for s in [[f for f in F if f["zona"] == z]]},
         "por_seta": {sp: {**cuenta(s), **media(s, "mapa")} for sp in DIA for s in [[f for f in F if f["sp"] == sp]] if len(s) >= 10},
         "piezas": {k: media(F, k) for k in F[0]["v"] if k != "mapa"},
         "mapa_menos_rival": {k: media(F, "mapa", k) for k in ("solo el árbol", "solo la altitud", "sin la regla del suelo")},
         "otras_formas_de_pesar": {"todas las personas igual": media(examinar(tope=0), "mapa"), "sin límite": media(examinar(tope=None), "mapa"),
                                   "comparando con los sitios de todos": media(examinar(con_los_suyos=False), "mapa")}}
    p = R["principal"]
    R["aprueba"] = bool(p["ic95_personas"][0] > 0.5 and p["ic95_cuadros"][0] > 0.5)
    (RAIZ / "data/validation" / (sys.argv[1] if len(sys.argv) > 1 else "navarra_ladera.json")).write_text(json.dumps(R, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(R, ensure_ascii=False, indent=1))
