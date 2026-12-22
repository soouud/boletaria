#!/usr/bin/env python3
"""¿Cuánto acierta Vision partiendo de cero con licencias que permiten uso comercial?

- Fotos: iNaturalist vía GBIF, solo CC0 y CC BY comprobadas FOTO A FOTO (la licencia de la ficha no basta).
- Modelo base: SigLIP 2 ViT-B/16 a 224 px (Google, Apache 2.0), congelado, desde su depósito oficial.
- Cabeza: regresión logística. Para entrenar de verdad: train_vision_open.py. Validación en 5 partes separando por AUTOR: nadie está en los dos lados.

No es el identificador definitivo: es la medida de partida que hay que superar.

Uso:  pip install torch timm scikit-learn pillow && python3 scripts/study_vision_open_licence.py
Descarga 1,5 GB de pesos y unas 7.400 fotos. Usa la GPU del Mac si la hay (MPS).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import random
import re
import urllib.parse
import urllib.request

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "raw" / "vision_open"
OUT = ROOT / "data" / "validation" / "vision_open_licence_study.json"
WEIGHTS_URL = "https://storage.googleapis.com/big_vision/siglip2/siglip2_b16_224.npz"
INAT = "50c9509d-22c7-4a22-a47d-8c48425ef4a7"
OPEN = re.compile(r"creativecommons\.org/(publicdomain/zero|licenses/by/)")
PER_CLASS = 420  # observaciones
CLASSES = {
    **{s.lower().replace(" ", "_"): [s] for s in (
        "Boletus edulis", "Boletus pinophilus", "Boletus aereus", "Boletus reticulatus", "Rubroboletus satanas",
        "Caloboletus calopus", "Tylopilus felleus", "Neoboletus erythropus", "Suillellus luridus", "Imleria badia")},
    "amanita_mortal": ["Amanita phalloides", "Amanita virosa", "Amanita verna"],
    "galerina_cortinarius": ["Galerina marginata", "Cortinarius rubellus", "Cortinarius orellanus"],
    "otras": ["Amanita muscaria", "Russula cyanoxantha", "Lactarius deliciosus", "Macrolepiota procera", "Cantharellus cibarius",
              "Suillus luteus", "Leccinum scabrum", "Paxillus involutus", "Amanita rubescens", "Xerocomellus chrysenteron"],
}
EDIBLE = ("boletus_edulis", "boletus_pinophilus", "boletus_aereus", "boletus_reticulatus", "imleria_badia")
DANGER = ("rubroboletus_satanas", "caloboletus_calopus", "tylopilus_felleus", "neoboletus_erythropus", "suillellus_luridus",
          "amanita_mortal", "galerina_cortinarius")


def _gbif(**q):
    with urllib.request.urlopen("https://api.gbif.org/v1/occurrence/search?" + urllib.parse.urlencode(q), timeout=60) as r:
        return json.load(r)


def list_class(item) -> list:
    name, species = item
    need, out = PER_CLASS // len(species), []
    for sp in species:
        got = []
        for lic in ("CC_BY_4_0", "CC0_1_0"):
            offset, end = 0, False
            while not end and offset < 1500 and len(got) < need * 2:
                j = _gbif(scientificName=sp, mediaType="StillImage", basisOfRecord="HUMAN_OBSERVATION", license=lic,
                          continent="EUROPE", datasetKey=INAT, limit=300, offset=offset)
                offset, end = offset + 300, j["endOfRecords"]
                for x in j["results"]:
                    ph = [dict(id=m["identifier"].split("/photos/")[1].split("/")[0], ext=m["identifier"].rsplit(".", 1)[1], lic=m["license"])
                          for m in x["media"] if OPEN.search(str(m.get("license"))) and "inaturalist-open-data" in m["identifier"]][:3]
                    if ph:
                        got.append(dict(clase=name, especie=sp, obs=x["key"], autor=x.get("recordedBy") or str(x["key"]),
                                        titular=x.get("rightsHolder"), fotos=ph))
        random.Random(1).shuffle(got)
        out += got[:need]
    return out


def download(photo) -> None:
    f = DATA / "img" / f"{photo['id']}.jpg"
    if not f.exists():
        url = f"https://inaturalist-open-data.s3.amazonaws.com/photos/{photo['id']}/medium.{photo['ext']}"
        with urllib.request.urlopen(url, timeout=30) as r:
            f.write_bytes(r.read())


def load_photo(i) -> np.ndarray:
    from PIL import Image

    im = Image.open(DATA / "img" / f"{i}.jpg").convert("RGB").resize((224, 224), Image.BICUBIC)
    return (np.asarray(im, np.float32) / 127.5 - 1).transpose(2, 0, 1)


def embed(ids) -> np.ndarray:
    import timm
    import torch

    weights = DATA / "siglip2_b16_224.npz"
    if not weights.exists():
        urllib.request.urlretrieve(WEIGHTS_URL, weights)
    dev = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    model = timm.create_model("vit_base_patch16_siglip_224", pretrained=False, num_classes=0)
    model.load_pretrained(str(weights))
    model.eval().to(dev)

    out = []
    with torch.inference_mode():
        for k in range(0, len(ids), 32):
            out.append(model(torch.from_numpy(np.stack([load_photo(i) for i in ids[k : k + 32]])).to(dev)).float().cpu().numpy())
            if k % 640 == 0:
                print(f"  {k}/{len(ids)}", flush=True)
    return np.concatenate(out)


def report(P, cl, y) -> dict:
    p = cl[P.argmax(1)]
    danger = np.isin(y, DANGER)
    edible = np.isin(p, EDIBLE)
    veto = edible & (P[:, np.isin(cl, DANGER)].sum(1) < 0.08)
    ok_edible = np.isin(y, EDIBLE)
    return dict(n=len(y), acierto=round(float(np.mean(p == y)) * 100, 1),
                acierto_medio_por_clase=round(float(np.mean([np.mean(p[y == c] == c) for c in np.unique(y)])) * 100, 1),
                peligrosas=int(danger.sum()), dadas_por_comestibles=int((edible & danger).sum()),
                dadas_por_comestibles_con_filtro_008=int((veto & danger).sum()),
                comestibles_que_el_filtro_deja_sin_respuesta_pct=round(float(np.mean((edible & ~veto)[ok_edible])) * 100, 1))


def main() -> None:
    import argparse

    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.parse_args()
    (DATA / "img").mkdir(parents=True, exist_ok=True)
    manifest, feats = DATA / "manifest.json", DATA / "siglip2_b16_224_feats.npz"
    if not manifest.exists():
        with ThreadPoolExecutor(5) as pool:
            manifest.write_text(json.dumps([o for r in pool.map(list_class, CLASSES.items()) for o in r], ensure_ascii=False))
    obs = json.loads(manifest.read_text())
    rows = [(k, f["id"]) for k, o in enumerate(obs) for f in o["fotos"]]
    if not feats.exists():
        with ThreadPoolExecutor(24) as pool:
            list(pool.map(download, [f for o in obs for f in o["fotos"]]))
        ids = sorted({i for _, i in rows})
        np.savez(feats, ids=np.array(ids), x=embed(ids))
    z = np.load(feats)
    where = {i: n for n, i in enumerate(z["ids"])}
    O = np.array([k for k, _ in rows])
    X = z["x"][[where[i] for _, i in rows]]
    X = X / np.linalg.norm(X, axis=1, keepdims=True)
    y, author = np.array([obs[k]["clase"] for k in O]), np.array([obs[k]["autor"] for k in O])
    cl = np.unique(y)
    folds = list(GroupKFold(5).split(X, y, author))

    def crossval(task):
        """Predicciones fuera de muestra con, como mucho, n observaciones por clase para entrenar."""
        n, k = task
        tr, te = folds[k]
        if n:
            rng = np.random.default_rng(0)
            keep = np.concatenate([rng.permutation(np.unique(O[tr][y[tr] == c]))[:n] for c in cl])
            tr = tr[np.isin(O[tr], keep)]
        m = make_pipeline(StandardScaler(), LogisticRegression(C=3e-3, max_iter=300, class_weight="balanced"))
        return n, te, m.fit(X[tr], y[tr]).predict_proba(X[te])

    sizes = (10, 25, 50, 100, 200, None)
    probs = {n: np.zeros((len(y), len(cl))) for n in sizes}
    with ThreadPoolExecutor(4) as pool:
        for n, te, p in pool.map(crossval, [(n, k) for n in sizes for k in range(5)]):
            probs[n][te] = p
    P = probs[None]
    uo = np.unique(O)
    pred = cl[P.argmax(1)]
    out = {
        "modelo_base": "SigLIP 2 ViT-B/16 224 (Apache 2.0), congelado", "licencia_fotos": "solo CC0 y CC BY, foto a foto",
        "observaciones": len(obs), "fotos": len(rows), "autores": len(set(author)),
        "por_foto": report(P, cl, y),
        "juntando_fotos_de_la_misma_seta": report(np.array([P[O == k].mean(0) for k in uo]), cl, np.array([obs[k]["clase"] for k in uo])),
        "por_clase": {c: dict(observaciones=int(len(np.unique(O[y == c]))), acierto=round(float(np.mean(pred[y == c] == c)) * 100, 1),
                              confunde_con={a: int(n) for n, a in sorted(((np.sum(pred[y == c] == a), a) for a in cl if a != c), reverse=True)[:2]})
                      for c in cl},
        "setas_por_clase_para_entrenar": {str(n or "todas"): report(probs[n], cl, y) for n in sizes},
    }
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
