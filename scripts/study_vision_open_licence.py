#!/usr/bin/env python3
"""¿Cuánto acierta Vision partiendo de cero con licencias que permiten uso comercial?

- Fotos: iNaturalist vía GBIF, solo CC0 y CC BY comprobadas FOTO A FOTO (la licencia de la ficha no basta).
- Modelo base: SigLIP 2 ViT-B/16 a 224 px (Google, Apache 2.0), congelado, desde su depósito oficial.
- Cabeza: regresión logística. La opción --ajustar (reentrenar las 4 últimas capas) está SIN PROBAR. Validación en 5 partes separando por AUTOR: nadie está en los dos lados.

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


def finetune(rows, y, n_classes, train, test, epochs, blocks=4, batch=32):
    """Ajusta los últimos bloques. Los anteriores se calculan una vez y se guardan en memoria (2 GB)."""
    import math
    import time

    import timm
    import torch
    from torch import nn
    import torch.nn.functional as F

    torch.manual_seed(0)
    dev = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    cpu = dev == "cpu"
    amp = lambda: torch.autocast("cpu", dtype=torch.bfloat16, enabled=cpu)  # noqa: E731  (en GPU, precisión completa)
    m = timm.create_model("vit_base_patch16_siglip_224", pretrained=False, num_classes=0)
    m.load_pretrained(str(DATA / "siglip2_b16_224.npz"))
    m.eval().to(dev)
    first, last = m.blocks[: 12 - blocks], m.blocks[12 - blocks :]
    use = np.sort(np.concatenate([train, test]))
    slot = np.full(len(rows), -1)
    slot[use] = np.arange(len(use))
    Z = torch.empty(len(use), 196, 768, dtype=torch.bfloat16 if cpu else torch.float16)
    with torch.inference_mode(), amp():
        for k in range(0, len(use), batch):
            x = torch.from_numpy(np.stack([load_photo(rows[i][1]) for i in use[k : k + batch]])).to(dev)
            x = m.norm_pre(m._pos_embed(m.patch_embed(x)))
            for b in first:
                x = b(x)
            Z[k : k + batch] = x.to(Z.dtype).cpu()

    class Tail(nn.Module):
        def __init__(self):
            super().__init__()
            self.blocks, self.norm, self.pool, self.head = nn.ModuleList(last), m.norm, m.attn_pool, nn.Linear(768, n_classes)

        def forward(self, x):
            for b in self.blocks:
                x = b(x)
            return self.head(F.dropout(self.pool(self.norm(x)), 0.2, self.training))

    net = Tail().to(dev)
    body = [p for n, p in net.named_parameters() if not n.startswith("head.")]
    opt = torch.optim.AdamW([{"params": body, "lr": 3e-5}, {"params": net.head.parameters(), "lr": 1e-3}], weight_decay=0.05)
    keep = len(train) // batch * batch
    total = max(1, epochs * keep // batch)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, (s + 1) / 60) * 0.5 * (1 + math.cos(math.pi * s / total)))
    w = torch.tensor(1 / np.maximum(1, np.bincount(y[train], minlength=n_classes)), dtype=torch.float32).sqrt()
    w = (w / w.mean()).to(dev)
    rng, t0 = np.random.default_rng(0), time.time()
    for e in range(epochs):
        net.train()
        order = rng.permutation(train)[:keep]
        for k in range(0, keep, batch):
            j = order[k : k + batch]
            x = Z[slot[j]].float()[:, torch.rand(196) > 0.25].to(dev)  # quita trozos al azar para que no memorice
            with amp():
                o = net(x)
            loss = F.cross_entropy(o.float(), torch.from_numpy(y[j]).to(dev), weight=w, label_smoothing=0.1)
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            sched.step()
        print(f"  vuelta {e + 1}/{epochs}: {time.time() - t0:.0f} s", flush=True)
    net.eval()
    with torch.inference_mode(), amp():
        P = [net(Z[slot[test[k : k + 64]]].float().to(dev)).float().softmax(1).cpu().numpy() for k in range(0, len(test), 64)]
    return np.concatenate(P)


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
    ap.add_argument("--ajustar", type=int, default=0, metavar="VUELTAS",
                    help="SIN PROBAR: además, ajusta las 4 últimas capas con estas vueltas y compara en una partición")
    args = ap.parse_args()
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
    if args.ajustar:
        tr, te = folds[0]
        # Sin tr/te compartidos: ningún autor del examen aparece en el entrenamiento
        Q = finetune(rows, np.searchsorted(cl, y), len(cl), tr, te, args.ajustar)
        ut = np.unique(O[te])
        yt = np.array([obs[k]["clase"] for k in ut])

        def both(p):
            return dict(por_foto=report(p, cl, y[te]), juntando_fotos=report(np.array([p[O[te] == k].mean(0) for k in ut]), cl, yt))

        out["ajuste_4_ultimas_capas"] = dict(vueltas=args.ajustar, congelado=both(P[te]), ajustado=both(Q))
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
