"""¿Qué citas de aprendizaje son de iNaturalist? Se pregunta a GBIF el conjunto de datos (`datasetKey`) de cada cita libre y se casa con las que usó el modelo.

Entra: meta.json (las citas de la tabla de entrenamiento). Sale: duenos.json, sin nombres de nadie.
Uso:  BOLETARIA_EXPLORACION=... python3 s1_de_quien_es_cada_cita.py salida/
"""
import collections, json, os, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LAB, SAL = Path(os.environ["BOLETARIA_EXPLORACION"]), Path(sys.argv[1])
INAT = "50c9509d-22c7-4a22-a47d-8c48425ef4a7"
SP = ["Boletus edulis", "Boletus pinophilus", "Boletus aereus", "Boletus reticulatus"]

def get(path, q):
    for k in range(6):
        try: return json.load(urllib.request.urlopen("https://api.gbif.org/v1/" + path + "?" + urllib.parse.urlencode(q, doseq=True), timeout=90))
        except Exception as e: err = e; time.sleep(1 + k)
    raise err

def job(j):
    g, key, c, y = j; out, off = [], 0; q = dict(taxonKey=key, country=c, year=y, hasCoordinate="true", hasGeospatialIssue="false", limit=300, license=["CC0_1_0", "CC_BY_4_0"])
    if c == "FR": q["decimalLatitude"] = "42,47"
    while True:
        r = get("occurrence/search", dict(q, offset=off)); off += 300
        out += [dict(g=g, iso=str(x.get("eventDate", ""))[:10], lat=x["decimalLatitude"], lon=x["decimalLongitude"], unc=x.get("coordinateUncertaintyInMeters"), ds=x["datasetKey"], lic=x.get("license", "")[-30:]) for x in r["results"]]
        if r["endOfRecords"]: return out

if __name__ == "__main__":
    K = {s: get("species/match", dict(name=s, kingdom="Fungi", strict="true"))["usageKey"] for s in SP}
    J = [(s, K[s], c, y) for s in SP for c in ("ES", "PT", "FR", "IT") for y in range(2010, 2027)]
    with ThreadPoolExecutor(10) as ex: G = [x for r in ex.map(job, J) for x in r]
    exacto, cerca = collections.defaultdict(set), collections.defaultdict(set)
    for x in G:
        exacto[x["g"], x["iso"], round(x["lat"], 5), round(x["lon"], 5)].add(x["ds"]); cerca[x["g"], x["iso"], round(x["lat"], 2), round(x["lon"], 2)].add(x["ds"])
    M = json.loads((LAB / "meta.json").read_text()); out = {}; n = collections.Counter()
    for i, m in enumerate(M):
        if not m["obj"] or not ("by/4.0" in m["lic"] or "zero" in m["lic"]): continue
        e = exacto.get((m["g"], m["iso"], round(m["lat"], 5), round(m["lon"], 5))); a = cerca.get((m["g"], m["iso"], round(m["lat"], 2), round(m["lon"], 2)))
        d = e or a; n["exacta" if e else "a 1 km" if a else "sin casar"] += 1
        out[i] = dict(ds=sorted(d) if d else [], inat=(INAT in d and len(d) == 1) if d else None, doble=bool(d and INAT in d and len(d) > 1), otra_fuente=bool(a and a - {INAT}))
    SAL.mkdir(exist_ok=True, parents=True); (SAL / "duenos.json").write_text(json.dumps(out))
    print("citas libres en GBIF hoy", len(G), dict(n)); T = collections.Counter()
    for i, o in out.items():
        m = M[int(i)]; T["centro" if m["centro"] else "aprende", m["g"], m["c"], "iNaturalist" if o["inat"] else "las dos" if o["doble"] else "sin casar" if o["inat"] is None else "otra"] += 1
    for k, v in sorted(T.items()): print(*k, v)
