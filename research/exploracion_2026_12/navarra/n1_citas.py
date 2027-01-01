"""Citas de setas con 250 m de error o menos en las dos comarcas de Navarra. Se guardan en data/raw/navarra/, fuera de git.
De cada persona solo queda un número al azar, distinto cada vez que se ejecuta: el nombre no se escribe en ningún sitio."""
import json, random, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]; sys.path[:0] = [str(RAIZ / "src")]
from boletus_madrid.config import load_zones_config

DESTINO = RAIZ / "data" / "raw" / "navarra"; DESTINO.mkdir(parents=True, exist_ok=True)


def pedir(**q):
    u = "https://api.gbif.org/v1/occurrence/search?" + urllib.parse.urlencode(q, doseq=True)
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "python-urllib"}), timeout=60) as r:
                return json.load(r)
        except OSError:
            time.sleep(3 * (i + 1))
    raise RuntimeError(u)


personas, filas = {}, []
for z in ("navarra_ultzama", "navarra_erro"):
    b = load_zones_config(include_hidden=True)[z].bbox_wgs84
    q = dict(classKey=186, country="ES", decimalLatitude=f"{b.min_lat},{b.max_lat}", decimalLongitude=f"{b.min_lon},{b.max_lon}", year="2000,2026",
             coordinateUncertaintyInMeters="0,250", hasGeospatialIssue="false", occurrenceStatus="PRESENT", limit=300,
             basisOfRecord=["HUMAN_OBSERVATION", "PRESERVED_SPECIMEN", "OCCURRENCE"])
    n = pedir(**{**q, "limit": 0})["count"]
    with ThreadPoolExecutor(4) as ex:
        for p in ex.map(lambda d: pedir(**q, offset=d), range(0, n, 300)):
            for r in p["results"]:
                quien = (r.get("recordedBy") or "").strip().lower()
                # Sin nombre: cada una cuenta como una persona distinta
                k = personas.setdefault(quien or f"?{r['key']}", random.getrandbits(40))
                filas.append(dict(z=z, sp=r.get("species"), gen=r.get("genus"), iso=str(r.get("eventDate") or "")[:10], lat=r["decimalLatitude"], lon=r["decimalLongitude"],
                                  u=r["coordinateUncertaintyInMeters"], q=k, sin_nombre=not quien, id=r["key"]))
    print(z, n)
unicas = list({f["id"]: f for f in filas}.values())
(DESTINO / "citas.json").write_text(json.dumps(unicas))
print(len(unicas), "citas,", len(personas), "personas;", sum(f["sin_nombre"] for f in unicas), "sin nombre")
