"""El examen de la segunda corrección (docs/knowledge/expansion/NAVARRA.md, apartado 8), tal como se escribió antes de probarla.

Comarcas que nadie había mirado, Baztan–Bidasoa y Aralar, montadas fuera de la app (relieve, geología y bosque). La nota es la del terreno.
Uso:  python3 n7_examen_norte.py <carpeta con las comarcas> <carpeta con ph_<comarca>.npy de SoilGrids> <subida de altitud en JSON>
Escribe data/validation/norte_humedo.json. De las personas solo queda un número al azar.
"""
import json, random, sys, time, urllib.parse, urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter

RAIZ = Path(__file__).resolve().parents[3]; sys.path[:0] = [str(RAIZ / "src"), str(Path(__file__).parent)]
from boletus_madrid.config import load_species_profiles
from boletus_madrid.geo.crs import utm30n_to_wgs84, wgs84_to_utm30n
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.model.suitability import compute_static_habitat

ZONAS, SUELOS, SUBE = Path(sys.argv[1]), Path(sys.argv[2]), json.loads(sys.argv[3])
EXAMEN = ("examen_baztan", "examen_aralar")
SP = ("edulis", "pinophilus", "aereus", "reticulatus")
CUADRO, CERCA, TOPE = 150.0, 5000.0, 10
CON_ARBOL = set("""Amanita Russula Boletus Tricholoma Cortinarius Thaxterogaster Calonarius Phlegmacium Cystinarius Aureonarius Lactarius Lactifluus Hydnum
Cantharellus Craterellus Hygrophorus Hebeloma Suillus Laccaria Butyriboletus Suillellus Inocybe Inosperma Pseudosperma Xerocomellus Caloboletus Scleroderma
Strobilomyces Leccinum Leccinellum Clavulina Imleria Hemileccinum Xerocomus Neoboletus Rubroboletus Hortiboletus Cyanoboletus Tylopilus Gyroporus Chalciporus
Paxillus Pisolithus Sarcodon Hydnellum Phellodon""".split())

P0 = load_species_profiles()
P1 = deepcopy(P0)
P1["aereus"]["fcc_percent"] = dict(P0["reticulatus"]["fcc_percent"])
P1["aereus"]["preferred_hosts"]["fagus_sylvatica"] = 0.35


def citas(zona, g, con_roca) -> list:
    """Todas las setas con 250 m de error o menos desde el año 2000."""
    lon, lat = utm30n_to_wgs84(np.array([g.min_x, g.max_x, g.min_x, g.max_x]), np.array([g.min_y, g.min_y, g.max_y, g.max_y]))

    def pedir(**q):
        u = "https://api.gbif.org/v1/occurrence/search?" + urllib.parse.urlencode(q, doseq=True)
        for i in range(6):
            try:
                return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "research-script"}), timeout=60))
            except Exception:
                time.sleep(2 * (i + 1))
        raise RuntimeError(u)

    base = dict(taxonKey=5, country="ES", occurrenceStatus="PRESENT", hasGeospatialIssue="false", hasCoordinate="true", decimalLongitude=f"{lon.min()},{lon.max()}", decimalLatitude=f"{lat.min()},{lat.max()}",
                coordinateUncertaintyInMeters="0,250", year="2000,2027", limit=300)
    n = pedir(**{**base, "limit": 0})["count"]
    with ThreadPoolExecutor(6) as ex:
        R = [r for d in ex.map(lambda o: pedir(**base, offset=o), range(0, n, 300)) for r in d["results"]]
    numero, out = {}, []
    for r in {r["key"]: r for r in R}.values():
        quien = str(r.get("recordedBy") or r.get("identifiedBy") or r["key"]).strip().lower()
        k = numero.setdefault(quien, random.getrandbits(40))
        sp = str(r.get("species") or "").replace("Boletus ", "") if str(r.get("species") or "").startswith("Boletus ") else ""
        x, y = wgs84_to_utm30n(r["decimalLongitude"], r["decimalLatitude"]); row, col = (int(round(float(v))) for v in g.xy_to_rowcol(x, y))
        if 0 <= row < g.height and 0 <= col < g.width and con_roca[row, col]:
            out.append((k, sp if sp in SP else "", r.get("genus"), (int(x // CUADRO), int(y // CUADRO)), float(x), float(y), row, col))
    return out


def roca_conocida(zona, s) -> np.ndarray:
    """En las comarcas del examen la roca es la de Navarra (IDENA): fuera de allí no se sabe."""
    f = ZONAS / ".." / "raw" / "added" / f"{zona}_geologia.npz"
    return np.load(f)["unit"] > 0 if zona in EXAMEN else np.ones(s["dem"].shape, bool)


def notas(zona, s) -> dict:
    """Por seta, cuatro mapas: como está hoy, solo con la altitud, sin el cambio del suelo y con todo."""
    ph = np.load(SUELOS / f"ph_{zona}.npy"); roca = s["soil_ph"]
    lavado = {**s, "soil_ph": np.where(np.isfinite(ph), np.minimum(ph, roca), roca).astype(roca.dtype)}
    suave = lambda a: 100 * uniform_filter(np.nan_to_num(a.astype(float)), 3, mode="nearest")
    H = lambda capas, perfil, sube: suave(compute_static_habitat(capas, perfil, elevation_shift_m=sube)["static_habitat"])
    return {sp: {"como está": H(s, P0[sp], 0.0), "solo la altitud": H(s, P0[sp], SUBE[zona]), "altitud, copas y árbol": H(s, P1[sp], SUBE[zona]),
                 "corregido": H(lavado, P1[sp], SUBE[zona])} for sp in SP}


def examinar(zonas, al_azar: bool) -> list:
    rng, filas = np.random.default_rng(7), []
    for z in zonas:
        g, s, pts, M = D[z]
        arbol = s["host_id"] > 0.5; ar, aq = np.nonzero(arbol); ax, ay = (np.asarray(v, float) for v in g.rowcol_to_xy(ar, aq))
        tiene = defaultdict(set)
        for p in pts:
            if p[1]: tiene[p[1]].add(p[3])
        sitios = {(p[0], p[1], p[3]): p for p in reversed(pts) if p[1]}
        otras = list({(p[0], p[3]): p for p in reversed(pts) if p[2] in CON_ARBOL and not p[1]}.values())
        ox, oy, oq, orc = (np.array([p[i] for p in otras]) for i in (4, 5, 0, slice(6, 8)))
        for (quien, sp, _), p in sitios.items():
            if al_azar:
                i = np.flatnonzero(np.hypot(ax - p[4], ay - p[5]) < CERCA); i = rng.choice(i, min(400, len(i)), replace=False); rc = np.c_[ar[i], aq[i]]
            else:
                ok = (np.hypot(ox - p[4], oy - p[5]) < CERCA) & np.array([o[3] not in tiene[sp] for o in otras]); suyas = ok & (oq == quien)
                rc = orc[np.flatnonzero(suyas if suyas.sum() >= 10 else ok)]
            v = {k: (float(m[p[6], p[7]]), float(np.mean((m[p[6], p[7]] > m[rc[:, 0], rc[:, 1]] + 1e-9) + .5 * (np.abs(m[p[6], p[7]] - m[rc[:, 0], rc[:, 1]]) <= 1e-9))) if len(rc) >= 10 else None)
                 for k, m in M[sp].items()}
            filas.append(dict(z=z, sp=sp, q=quien, b=(z, int(p[4] // 2000), int(p[5] // 2000)), v=v))
    n = Counter(f["q"] for f in filas)
    for f in filas: f["w"] = min(n[f["q"]], TOPE) / n[f["q"]]
    return filas


def media(filas, saca) -> dict:
    v, w = np.array([saca(f) for f in filas], float), np.array([f["w"] for f in filas])
    out = {"sitios": len(filas), "personas": len({f["q"] for f in filas}), "valor": round(float((v * w).sum() / w.sum()), 3)}
    for nombre, c in (("personas", "q"), ("cuadros", "b")):
        ids = {x: i for i, x in enumerate(sorted({f[c] for f in filas}, key=str))}; k = np.array([ids[f[c]] for f in filas]); a, b = np.bincount(k, v * w), np.bincount(k, w)
        t = np.random.default_rng(3).integers(0, len(ids), (4000, len(ids))); out[f"ic95_{nombre}"] = [round(float(x), 3) for x in np.percentile(a[t].sum(1) / b[t].sum(1), [2.5, 97.5])]
    return out


def resumen(zonas) -> dict:
    A, O = examinar(zonas, True), [f for f in examinar(zonas, False) if f["v"]["corregido"][1] is not None]
    return {k: {"con menos de 10 puntos": media(A, lambda f: f["v"][k][0] < 10), "B. aereus con menos de 10": media([f for f in A if f["sp"] == "aereus"], lambda f: f["v"][k][0] < 10),
                "frente a un punto cualquiera con árboles": media(A, lambda f: f["v"][k][1]), "frente a otra seta de la misma persona": media(O, lambda f: f["v"][k][1]),
                "por seta, con menos de 10": {sp: [len(x), round(float(np.mean([f["v"][k][0] < 10 for f in x])), 2)] for sp in SP for x in [[f for f in A if f["sp"] == sp]] if x}}
            for k in ("como está", "solo la altitud", "altitud, copas y árbol", "corregido")}


if __name__ == "__main__":
    D = {}
    for z in SUBE:
        g, s = load_raster_stack((ZONAS if z in EXAMEN else RAIZ / "data" / "zones") / z, fires=False)
        D[z] = (g, s, citas(z, g, roca_conocida(z, s)), notas(z, s)); print(z, len(D[z][2]), "citas;", Counter(p[1] for p in D[z][2] if p[1]), flush=True)
    R = {"_que_es": "Segunda corrección para el norte húmedo. Reglas escritas antes: NAVARRA.md, apartado 8. Citas de uso no comercial incluidas: solo examinan", "subida_de_altitud_m": SUBE,
         "examen": resumen(EXAMEN), "ya miradas, no cuentan": resumen([z for z in SUBE if z not in EXAMEN])}
    e = R["examen"]["corregido"]; u = e["frente a un punto cualquiera con árboles"]
    R["condiciones"] = {"1_menos_del_25": e["con menos de 10 puntos"]["valor"] < .25, "2_aereus_menos_del_33": e["B. aereus con menos de 10"]["valor"] < .33,
                        "3_gana_a_un_punto_cualquiera": u["ic95_personas"][0] > .5 and u["ic95_cuadros"][0] > .5}
    R["aprueba"] = all(R["condiciones"].values())
    (RAIZ / "data/validation/norte_humedo.json").write_text(json.dumps(R, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for parte in ("examen", "ya miradas, no cuentan"):
        print("\n##", parte)
        for k, v in R[parte].items(): print(f"{k:24s}", *(f"| {n}: {d['valor']} {d['ic95_personas']} {d['ic95_cuadros']} (n={d['sitios']})" for n, d in v.items() if "valor" in d), "|", v["por seta, con menos de 10"])
    print(R["condiciones"], "APRUEBA" if R["aprueba"] else "SUSPENDE")
