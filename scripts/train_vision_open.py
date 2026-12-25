#!/usr/bin/env python3
"""Entrena un Boletáculo Vision con modelo base y fotos que permiten uso comercial. Pensado para un Mac con chip M.

Instrucciones paso a paso: docs/knowledge/ai-ip/VISION_ENTRENAR_EN_MAC.md

    python3 scripts/train_vision_open.py --prueba          # unos minutos: comprueba que todo funciona
    python3 scripts/train_vision_open.py                   # entrenamiento completo con DINOv2
    python3 scripts/train_vision_open.py --base siglip2    # el mismo, con otro modelo base, para comparar

Si se corta, repite la misma orden: conserva las fotos y sigue desde la última vuelta terminada.

Qué hace:
1. Lista fotos de iNaturalist (vía GBIF) con licencia CC0 o CC BY, comprobada FOTO A FOTO, y las descarga.
2. Las reparte por AUTOR en entrenamiento, ajuste y examen: nadie aparece en dos partes.
3. Entrena primero solo la cabeza y después también las últimas capas del modelo base.
4. Examina una sola vez, por foto y juntando las fotos de la misma seta, y guarda modelo e informe.

NO cambia la app: el modelo se guarda aparte, en data/models/vision_open/.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
import random
import re
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "raw" / "vision_open_train"
MODELS = ROOT / "data" / "models" / "vision_open"
INAT = "50c9509d-22c7-4a22-a47d-8c48425ef4a7"
OPEN = re.compile(r"creativecommons\.org/(publicdomain/zero|licenses/by/)")
SEED = 20261222

# nombre: (modelo en timm, tamaño de imagen, licencia de los pesos según su autor)
BASES = {
    "dinov2": ("vit_base_patch14_dinov2.lvd142m", 224, "Apache 2.0"),
    "siglip2": ("vit_base_patch16_siglip_224.v2_webli", 224, "Apache 2.0"),
}
CLASSES = {
    **{s.lower().replace(" ", "_"): [s] for s in (
        "Boletus edulis", "Boletus pinophilus", "Boletus aereus", "Boletus reticulatus", "Rubroboletus satanas",
        "Caloboletus calopus", "Tylopilus felleus", "Neoboletus erythropus", "Suillellus luridus", "Imleria badia")},
    "amanita_mortal": ["Amanita phalloides", "Amanita virosa", "Amanita verna"],
    "galerina_cortinarius": ["Galerina marginata", "Cortinarius rubellus", "Cortinarius orellanus"],
    # Muchas especies distintas: es lo que enseña al modelo a decir «no es ninguna de estas»
    "otras": ["Amanita muscaria", "Amanita pantherina", "Amanita rubescens", "Amanita caesarea", "Russula cyanoxantha",
              "Russula emetica", "Lactarius deliciosus", "Lactarius torminosus", "Macrolepiota procera", "Cantharellus cibarius",
              "Omphalotus olearius", "Suillus luteus", "Suillus granulatus", "Suillus grevillei", "Leccinum scabrum",
              "Leccinum aurantiacum", "Paxillus involutus", "Xerocomellus chrysenteron", "Hortiboletus rubellus",
              "Caloboletus radicans", "Butyriboletus appendiculatus", "Gyroporus castaneus", "Chalciporus piperatus",
              "Strobilomyces strobilaceus", "Hydnum repandum", "Tricholoma equestre", "Clitocybe nebularis",
              "Hygrophoropsis aurantiaca", "Fomitopsis pinicola", "Coprinus comatus"],
}
EDIBLE = ("boletus_edulis", "boletus_pinophilus", "boletus_aereus", "boletus_reticulatus", "imleria_badia")
DANGER = ("rubroboletus_satanas", "caloboletus_calopus", "tylopilus_felleus", "neoboletus_erythropus", "suillellus_luridus",
          "amanita_mortal", "galerina_cortinarius")
NAMES = sorted(CLASSES)


# --------------------------------------------------------------------------- fotos
def _get(url, **params):
    import requests  # trae sus certificados: el Python de python.org en Mac no los tiene

    for attempt in range(5):
        try:
            r = requests.get(url, params=params or None, timeout=60)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2**attempt)


def list_species(task) -> list:
    name, sp, need = task
    out = []
    for lic in ("CC_BY_4_0", "CC0_1_0"):
        offset, end = 0, False
        while not end and offset < 6000 and len(out) < need * 2:
            j = _get("https://api.gbif.org/v1/occurrence/search", scientificName=sp, mediaType="StillImage", license=lic,
                     basisOfRecord="HUMAN_OBSERVATION", continent="EUROPE", datasetKey=INAT, limit=300, offset=offset).json()
            offset, end = offset + 300, j["endOfRecords"]
            for x in j["results"]:
                photos = [dict(id=m["identifier"].split("/photos/")[1].split("/")[0], ext=m["identifier"].rsplit(".", 1)[1],
                               licencia=m["license"], autor=m.get("rightsHolder") or m.get("creator") or x.get("recordedBy"))
                          for m in x["media"] if OPEN.search(str(m.get("license"))) and "inaturalist-open-data" in str(m.get("identifier"))]
                if photos:
                    out.append(dict(clase=name, especie=sp, obs=str(x["key"]), quien=x.get("recordedBy") or str(x["key"]), fotos=photos[:3]))
    random.Random(SEED).shuffle(out)
    return out[:need]


def get_photo(photo) -> bool:
    f = DATA / "img" / f"{photo['id']}.jpg"
    if f.exists() and f.stat().st_size > 1000:
        return True
    try:
        body = _get(f"https://inaturalist-open-data.s3.amazonaws.com/photos/{photo['id']}/medium.{photo['ext']}").content
        tmp = f.with_suffix(".tmp")
        tmp.write_bytes(body)
        tmp.replace(f)  # si se corta a mitad no queda una foto rota
        return True
    except Exception:
        return False


def prepare(per_class: int) -> list:
    (DATA / "img").mkdir(parents=True, exist_ok=True)
    manifest = DATA / f"fotos_{per_class}.json"
    if not manifest.exists():
        print("1/4 Buscando fotos con licencia abierta…", flush=True)
        tasks = [(n, sp, math.ceil(per_class / len(sps))) for n, sps in CLASSES.items() for sp in sps]
        with ThreadPoolExecutor(6) as pool:
            found = [o for r in pool.map(list_species, tasks) for o in r]
        manifest.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
    obs = json.loads(manifest.read_text(encoding="utf-8"))
    photos = [f for o in obs for f in o["fotos"]]
    print(f"2/4 Descargando {len(photos)} fotos (las que ya estén no se repiten)…", flush=True)
    with ThreadPoolExecutor(16) as pool:
        ok = {f["id"] for f, good in zip(photos, pool.map(get_photo, photos)) if good}
    if len(ok) < 0.95 * len(photos):
        raise SystemExit(f"Solo se han podido descargar {len(ok)} de {len(photos)} fotos. Mira la conexión y repite la orden.")
    for o in obs:
        o["fotos"] = [f for f in o["fotos"] if f["id"] in ok]
    return [o for o in obs if o["fotos"]]


def split_by_author(obs) -> dict:
    """70 % entrenamiento, 10 % ajuste y 20 % examen. Un autor cae siempre en la misma parte."""
    import hashlib

    parts = {"entrenamiento": [], "ajuste": [], "examen": []}
    for k, o in enumerate(obs):
        h = int(hashlib.sha256(f"{SEED}|{o['quien']}".encode()).hexdigest(), 16) % 100
        part = "examen" if h < 20 else "ajuste" if h < 30 else "entrenamiento"
        parts[part] += [(k, f["id"], NAMES.index(o["clase"])) for f in o["fotos"]]
    return parts


# --------------------------------------------------------------------------- modelo
def build(base: str, blocks: int):
    import timm
    from torch import nn

    name, size, _ = BASES[base]
    try:
        body = timm.create_model(name, pretrained=True, num_classes=0, img_size=size)
    except Exception as exc:
        raise SystemExit(f"No se ha podido descargar el modelo base «{name}» de huggingface.co: {exc}") from exc
    for p in body.parameters():
        p.requires_grad_(False)
    model = nn.ModuleDict({"base": body, "cabeza": nn.Sequential(nn.LayerNorm(body.num_features), nn.Dropout(0.2),
                                                                 nn.Linear(body.num_features, len(NAMES)))})
    tail = [m for m in (*body.blocks[-blocks:], body.norm, getattr(body, "attn_pool", None)) if m is not None]
    return model, tail, body.pretrained_cfg


def loaders(parts, size, cfg, batch, workers):
    from PIL import Image
    import torch
    from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
    from torchvision import transforms as T

    norm = [T.ToTensor(), T.Normalize(cfg["mean"], cfg["std"])]
    learn = T.Compose([T.RandomResizedCrop(size, scale=(0.5, 1.0), interpolation=3), T.RandomHorizontalFlip(),
                       T.RandomRotation(20), T.ColorJitter(0.25, 0.25, 0.2, 0.02), *norm])
    look = T.Compose([T.Resize(int(size * 1.1), interpolation=3), T.CenterCrop(size), *norm])

    class Photos(Dataset):
        def __init__(self, rows, tf):
            self.rows, self.tf = rows, tf

        def __len__(self):
            return len(self.rows)

        def __getitem__(self, i):
            _, pid, y = self.rows[i]
            return self.tf(Image.open(DATA / "img" / f"{pid}.jpg").convert("RGB")), y

    rows = parts["entrenamiento"]
    count = np.bincount([y for _, _, y in rows], minlength=len(NAMES))
    weight = torch.tensor([1 / math.sqrt(count[y]) for _, _, y in rows], dtype=torch.double)
    keep = dict(num_workers=workers, persistent_workers=workers > 0)
    out = {"entrenamiento": DataLoader(Photos(rows, learn), batch, sampler=WeightedRandomSampler(weight, len(rows)), drop_last=True, **keep)}
    for p in ("ajuste", "examen"):
        out[p] = DataLoader(Photos(parts[p], look), batch * 2, num_workers=workers)
    return out


def predict(model, loader, dev):
    import torch

    model.eval()
    out = []
    with torch.inference_mode():
        for x, _ in loader:
            x = x.to(dev)
            out.append((model["cabeza"](model["base"](x)) + model["cabeza"](model["base"](x.flip(3)))).softmax(1).cpu().numpy())
    return np.concatenate(out)


def measure(P, y, veto=None) -> dict:
    y, p = np.asarray(y), P.argmax(1)
    names = np.array(NAMES)
    danger, edible = np.isin(names[y], DANGER), np.isin(names[p], EDIBLE)
    out = dict(n=len(y), acierto_pct=round(float(np.mean(p == y)) * 100, 1),
               acierto_medio_por_clase_pct=round(float(np.mean([np.mean(p[y == c] == c) for c in np.unique(y)])) * 100, 1),
               peligrosas=int(danger.sum()), peligrosas_dadas_por_comestibles=int((danger & edible).sum()))
    if veto is not None:
        trusted = edible & (P[:, np.isin(names, DANGER)].sum(1) < veto)
        real = np.isin(names[y], EDIBLE)
        out.update(con_filtro_peligrosas_dadas_por_comestibles=int((danger & trusted).sum()),
                   con_filtro_comestibles_reconocidos_pct=round(float(np.mean((trusted & (p == y))[real])) * 100, 1))
    return out


def choose_veto(P, y) -> float:
    """El filtro más suave que, en las fotos de AJUSTE, deja pasar como mucho 1 de cada 200 peligrosas."""
    names = np.array(NAMES)
    danger, edible = np.isin(names[np.asarray(y)], DANGER), np.isin(names[P.argmax(1)], EDIBLE)
    risk = P[:, np.isin(names, DANGER)].sum(1)
    good = [t for t in np.arange(0.01, 0.51, 0.01) if (danger & edible & (risk < t)).sum() <= danger.sum() / 200]
    return round(float(max(good, default=0.01)), 2)


def by_mushroom(P, rows):
    owner = np.array([k for k, _, _ in rows])
    ids = np.unique(owner)
    y = np.array([y for _, _, y in rows])
    return np.array([P[owner == k].mean(0) for k in ids]), np.array([y[owner == k][0] for k in ids])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", choices=BASES, default="dinov2")
    ap.add_argument("--vueltas", type=int, default=12, help="2 solo con la cabeza y el resto ajustando también las últimas capas")
    ap.add_argument("--capas", type=int, default=4, help="cuántas de las 12 capas del modelo base se ajustan")
    ap.add_argument("--por-clase", type=int, default=900, help="máximo de setas (no de fotos) por clase")
    ap.add_argument("--lote", type=int, default=32, help="si falta memoria, baja a 16 u 8")
    ap.add_argument("--procesos", type=int, default=4, help="procesos que preparan fotos; 0 si da problemas")
    ap.add_argument("--prueba", action="store_true", help="versión mínima para comprobar la instalación. Sus cifras no valen")
    args = ap.parse_args()
    if args.prueba:
        args.por_clase, args.vueltas = 30, 2

    try:
        import torch
        import torch.nn.functional as F
        import timm  # noqa: F401
        import torchvision  # noqa: F401
    except ImportError as exc:
        raise SystemExit(f"Falta instalar un paquete ({exc.name}). Mira docs/knowledge/ai-ip/VISION_ENTRENAR_EN_MAC.md") from exc
    torch.manual_seed(SEED)
    dev = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Equipo: {dev}" + ("  (sin tarjeta gráfica: irá MUY lento)" if dev == "cpu" else ""), flush=True)

    obs = prepare(args.por_clase)
    parts = split_by_author(obs)
    print("    " + ", ".join(f"{k}: {len(v)}" for k, v in parts.items()) + " fotos", flush=True)
    model, tail, cfg = build(args.base, args.capas)
    model.to(dev)
    data = loaders(parts, BASES[args.base][1], cfg, args.lote, args.procesos)
    warm = 1 if args.prueba else 2
    steps = max(1, len(data["entrenamiento"]))
    tail_params = [p for m in tail for p in m.parameters()]
    opt = torch.optim.AdamW([{"params": tail_params, "lr": 2e-5}, {"params": model["cabeza"].parameters(), "lr": 1e-3}], weight_decay=0.05)
    total = args.vueltas * steps

    def pace(step):  # la cabeza empieza ya; las capas del modelo base, al acabar el calentamiento
        return 0.5 * (1 + math.cos(math.pi * min(1, step / total)))

    sched = torch.optim.lr_scheduler.LambdaLR(opt, [lambda s: 0.0 if s < warm * steps else pace(s), pace])
    MODELS.mkdir(parents=True, exist_ok=True)
    tag = f"{args.base}_c{args.capas}_n{args.por_clase}_v{args.vueltas}"
    half, best_file, report_file = (MODELS / f"{tag}{s}" for s in ("_a_medias.pt", ".pt", "_informe.json"))
    start, best, history = 0, -1.0, []
    if half.exists():
        s = torch.load(half, map_location="cpu", weights_only=False)
        model.load_state_dict(s["modelo"])
        opt.load_state_dict(s["opt"])
        sched.load_state_dict(s["sched"])
        start, best, history = s["vuelta"], s["mejor"], s["historia"]
        print(f"Sigo desde la vuelta {start}", flush=True)

    print("3/4 Entrenando…", flush=True)
    danger_mask = torch.tensor([n in DANGER for n in NAMES], dtype=torch.bool, device=dev)
    edible_mask = torch.tensor([n in EDIBLE for n in NAMES], dtype=torch.bool, device=dev)

    def safety_loss(logits, targets):
        # Pérdida asimétrica (×5): penaliza con 5× el peso confundir una especie peligrosa con comestible
        ce = F.cross_entropy(logits, targets, label_smoothing=0.1, reduction="none")
        is_danger = danger_mask[targets]
        if is_danger.any():
            p_edible = logits.softmax(dim=-1)[:, edible_mask].sum(dim=-1)
            ce = ce + 4.0 * is_danger.float() * p_edible * ce
        return ce.mean()

    y_adj = [y for _, _, y in parts["ajuste"]]
    # Selección de mejor vuelta: exige rechazo tóxico >= 99.0 % en ajuste (si ninguna llega, prioriza menos falsos comestibles)
    best_rank = (-1, -1, -1.0)
    for epoch in range(start, args.vueltas):
        for p in tail_params:
            p.requires_grad_(epoch >= warm)
        model.eval()
        model["cabeza"].train()
        if epoch >= warm:
            for m in tail:
                m.train()
        t0, seen, loss_sum = time.time(), 0, 0.0
        for i, (x, y) in enumerate(data["entrenamiento"]):
            loss = safety_loss(model["cabeza"](model["base"](x.to(dev))), y.to(dev))
            if not torch.isfinite(loss):
                raise SystemExit("El entrenamiento se ha descontrolado (pérdida no válida). Repite con --lote 16.")
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.grad is not None], 1.0)
            opt.step()
            sched.step()
            seen, loss_sum = seen + len(y), loss_sum + loss.item()
            if i == 20:
                left = (time.time() - t0) / 21 * (steps - 21) / 60
                print(f"    vuelta {epoch + 1}: {seen / (time.time() - t0):.0f} fotos/s, quedan unos {left:.0f} min de esta vuelta", flush=True)
        m = measure(predict(model, data["ajuste"], dev), y_adj)
        history.append(dict(vuelta=epoch + 1, perdida=round(loss_sum / steps, 3), segundos=round(time.time() - t0), **m))
        print(f"    vuelta {epoch + 1}/{args.vueltas}: acierto en ajuste {m['acierto_medio_por_clase_pct']} % "
              f"({m['peligrosas_dadas_por_comestibles']} de {m['peligrosas']} peligrosas dadas por comestibles), {history[-1]['segundos']} s", flush=True)
        n_danger = max(1, int(m["peligrosas"]))
        false_edible = int(m["peligrosas_dadas_por_comestibles"])
        meets_floor = int((1.0 - false_edible / n_danger) >= 0.99)
        rank = (meets_floor, -false_edible if not meets_floor else 0, float(m["acierto_medio_por_clase_pct"]))
        if rank > best_rank:
            best_rank = rank
            best = float(m["acierto_medio_por_clase_pct"])
            torch.save(dict(modelo=model.state_dict(), base=BASES[args.base][0], clases=NAMES, vuelta=epoch + 1), best_file)
        torch.save(dict(modelo=model.state_dict(), opt=opt.state_dict(), sched=sched.state_dict(), vuelta=epoch + 1, mejor=best, historia=history), half)

    print("4/4 Examen…", flush=True)
    ckpt = torch.load(best_file, map_location="cpu", weights_only=False)
    model.load_state_dict(ckpt["modelo"])
    veto = choose_veto(predict(model, data["ajuste"], dev), y_adj)
    P, y = predict(model, data["examen"], dev), np.array([y for _, _, y in parts["examen"]])
    pred = P.argmax(1)
    credits = sorted({(f["id"], str(f["autor"]), f["licencia"]) for o in obs for f in o["fotos"]})
    (MODELS / f"{tag}_creditos.csv").write_text("foto,autor,licencia\n" + "\n".join(
        '{},"{}",{}'.format(a, b.replace('"', "'"), c) for a, b, c in credits), encoding="utf-8")
    report = dict(
        aviso="PRUEBA DE INSTALACIÓN: estas cifras no valen" if args.prueba else "Orienta. No sirve para decidir si una seta se come.",
        base=BASES[args.base][0], licencia_base=BASES[args.base][2], licencia_fotos="CC0 y CC BY, comprobadas foto a foto",
        fotos={k: len(v) for k, v in parts.items()}, mejor_vuelta=ckpt["vuelta"], filtro_elegido_en_ajuste=veto,
        examen_por_foto=measure(P, y, veto), examen_juntando_fotos=measure(*by_mushroom(P, parts["examen"]), veto),
        por_clase={n: dict(fotos=int((y == c).sum()), acierto_pct=round(float(np.mean(pred[y == c] == c)) * 100, 1),
                           confunde_con={NAMES[a]: int(k) for a, k in sorted(enumerate(np.bincount(pred[y == c], minlength=len(NAMES))),
                                                                            key=lambda t: -t[1]) if a != c and k}) for c, n in enumerate(NAMES) if (y == c).any()},
        historia=history)
    report_file.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    half.unlink(missing_ok=True)  # ya terminado; el modelo bueno está en best_file
    print(json.dumps({k: report[k] for k in ("aviso", "examen_por_foto", "examen_juntando_fotos")}, indent=1, ensure_ascii=False))
    print(f"\nInforme: {report_file}\nModelo:  {best_file}")


if __name__ == "__main__":
    main()
