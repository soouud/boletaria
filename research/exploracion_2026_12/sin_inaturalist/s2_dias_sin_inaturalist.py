"""Días de comparación sin iNaturalist: cuántas plantas y cuántos hongos se apuntaron cada día cerca de cada cita, contando solo registros CC0 o CC BY
que no son de iNaturalist (el total menos los suyos). Solo cuentas por día: no se baja ninguna observación.
Uso:  BOLETARIA_EXPLORACION=... python3 s2_dias_sin_inaturalist.py salida/
"""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from s1_de_quien_es_cada_cita import INAT, get

LAB, SAL = Path(os.environ["BOLETARIA_EXPLORACION"]), Path(sys.argv[1])
M, D = json.loads((LAB / "meta.json").read_text()), json.loads((SAL / "duenos.json").read_text())
zona = lambda m: (round(m["lat"] * 2) / 2, round(m["lon"] * 2) / 2, m["y"])  # la misma rejilla de medio grado que la tabla original

def dias(j):
    q, la, lo, y = j; b = dict(geoDistance=f"{la},{lo},50km", year=y, limit=0, facet="startDayOfYear", facetLimit=400, license=["CC0_1_0", "CC_BY_4_0"])
    b.update(dict(kingdomKey=6, basisOfRecord="HUMAN_OBSERVATION") if q == "plantas" else dict(kingdomKey=5))
    def cuenta(**x):
        f = get("occurrence/search", dict(b, **x))["facets"]; return {int(c["name"]): c["count"] for c in (f[0]["counts"] if f else [])}
    todo, suyo = cuenta(), cuenta(datasetKey=INAT)
    return j, {d: n - suyo.get(d, 0) for d, n in todo.items() if n > suyo.get(d, 0) and d > 1}

if __name__ == "__main__":
    Z = sorted({zona(M[int(i)]) for i, o in D.items() if o["inat"] is False and not M[int(i)]["centro"]}); J = [(q, *z) for z in Z for q in ("plantas", "setas")]; print("zonas y años", len(Z), flush=True)
    O = {"plantas": {}, "setas": {}}
    with ThreadPoolExecutor(10) as ex:
        for j, v in ex.map(dias, J): O[j[0]][f"{j[1]},{j[2]},{j[3]}"] = v
    (SAL / "dias.json").write_text(json.dumps(O)); print({q: (len(v), sum(len(x) >= 8 for x in v.values())) for q, v in O.items()})
