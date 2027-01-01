"""Después del examen: ¿está bien colocado el mapa? ¿dónde falla la nota? No cambia el resultado, lo explica."""
import json, sys
from collections import Counter, defaultdict
import numpy as np
import n2_examen as n2
from n2_examen import *
n2.MAPAS = MAPAS = {z: mapas(z) for z in ("navarra_ultzama", "navarra_erro")}
ARB = {0: "sin árbol", 1: "pino", 2: "roble", 3: "castaño", 4: "haya", 5: "encina", 6: "jara"}
def puntos(filtro):
    out, ya = [], set()
    for c in citas:
        if not filtro(c): continue
        e, _ = MAPAS[c["z"]]; x, y = wgs84_to_utm30n(c["lon"], c["lat"]); r, q = (int(round(float(v))) for v in e.grid.xy_to_rowcol(x, y))
        k = (c["z"], c["q"], int(x // 150), int(y // 150), c["sp"])
        if k in ya or not (0 <= r < e.grid.height and 0 <= q < e.grid.width): continue
        ya.add(k); out.append((c["z"], r, q))
    return out
def arbol(P): 
    c = Counter(ARB[int(MAPAS[z][0].static["host_id"][r, q])] for z, r, q in P); return len(P), {k: round(100 * v / len(P)) for k, v in c.most_common(5)}
print("bosque en el mapa", {z: {ARB[int(k)]: round(100 * float((e.static["host_id"] == k).mean())) for k in np.unique(e.static["host_id"])} for z, (e, _) in MAPAS.items()})
for n, f in {"Suillus (solo con pino)": lambda c: c["gen"] == "Suillus", "Níscalos": lambda c: c["sp"] in ("Lactarius deliciosus", "Lactarius sanguifluus", "Lactarius vinosus"),
             "Mucidula mucida (solo con haya)": lambda c: c["sp"] == "Mucidula mucida", "Lactarius blennius (solo con haya)": lambda c: c["sp"] == "Lactarius blennius", "Russula fellea / R. faginea (haya)": lambda c: c["sp"] in ("Russula fellea", "Russula faginea"),
             "Lactarius quietus (solo con roble)": lambda c: c["sp"] == "Lactarius quietus", "Agaricus campestris (prado)": lambda c: c["sp"] in ("Agaricus campestris", "Marasmius oreades"),
             "B. edulis": lambda c: c["sp"] == "Boletus edulis", "B. reticulatus": lambda c: c["sp"] == "Boletus reticulatus", "B. aereus": lambda c: c["sp"] == "Boletus aereus", "B. pinophilus": lambda c: c["sp"] == "Boletus pinophilus",
             "Todas las de árbol": lambda c: c["gen"] in CON_ARBOL}.items(): print(f"{n:38}", *arbol(puntos(f)))
print("\nnota del mapa en los sitios de cada boletus, y cuántos tienen menos de 10")
for sp in DIA:
    P = puntos(lambda c: c["sp"] == "Boletus " + sp); v = np.array([100 * MAPAS[z][1][sp]["mapa"][r, q] for z, r, q in P]); pr = perfiles[sp]
    A = np.concatenate([100 * MAPAS[z][1][sp]["mapa"][MAPAS[z][0].static["host_id"] > .5] for z in MAPAS])
    print(sp, len(v), "mediana", round(np.median(v)), "· menos de 10:", round(100 * (v < 10).mean()), "% · en todo el bosque: mediana", round(np.median(A)), "menos de 10:", round(100 * (A < 10).mean()), "%")
    print("   peso de cada árbol", pr["preferred_hosts"], "pH", pr["soil_ph"], "altitud", pr["elevation_m"])
    for k in ("solo el árbol", "solo el suelo", "solo la altitud", "solo la cubierta", "solo la pendiente"): print("    ", k, "casi cero en", round(100 * np.mean([MAPAS[z][1][sp][k][r, q] < .05 for z, r, q in P])), "% de los sitios")
ph = lambda P: np.array([MAPAS[z][0].static["soil_ph"][r, q] for z, r, q in P])
B = ph(puntos(lambda c: (c["sp"] or "").replace("Boletus ", "") in DIA and c["gen"] == "Boletus")); O = ph(puntos(lambda c: c["gen"] in CON_ARBOL and (c["sp"] or "").replace("Boletus ", "") not in DIA))
print("\nsitios sobre caliza o margas (pH del mapa > 7,2): boletus", round(100 * np.mean(B > 7.2)), "% · otras setas de árbol", round(100 * np.mean(O > 7.2)), "%")
t = [100 * MAPAS[z][1][sp]["mapa"][r, q] < 10 for sp in DIA for z, r, q in puntos(lambda c: c["sp"] == "Boletus " + sp)]
print("\nlos cuatro boletus: sitios con menos de 10 puntos,", round(100 * np.mean(t)), "% de", len(t))
