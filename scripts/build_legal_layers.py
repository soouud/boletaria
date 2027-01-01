#!/usr/bin/env python3
"""Genera la capa legal oficial (`legal.npz`) de todas las comarcas.

Fuentes: las de scripts/audit_legal_zones.py, más el límite del Parque Nacional, su zonificación (PRUG) y el
catálogo de Montes de Utilidad Pública. Escribe también config/legal_refs.json, con el ayuntamiento o gestor
que emite cada permiso. No toca layers.npz.

Uso:  PYTHONPATH=src python3 scripts/build_legal_layers.py        (--refresh vuelve a descargar)
Después, comprobar siempre con scripts/audit_legal_zones.py.
"""

from __future__ import annotations

import argparse
from datetime import date
import json
import re

import numpy as np

from audit_legal_zones import load_cyl_bans, load_source
from boletus_madrid.config import CONFIG_DIR, DATA_DIR, load_regional_zones
from boletus_madrid.geo import legal_official as lo
from boletus_madrid.geo.io import load_raster_stack

PARK_URL = "https://www.parquenacionalsierraguadarrama.es/normativa/actividades-prug/329-recogida-setas"
FOREST_URL = "https://www.comunidad.madrid/servicios/medio-rural/aprovechamientos-forestales"
NOTES = {
    "Rascafría": "5 €/día para quien viene de fuera, hasta 10 kg/día. Por internet, o en la Oficina de Turismo los fines de semana.",
    "Miraflores de la Sierra": "Foráneos: 5 €/día (hasta 10 kg). Consulta el calendario de batidas antes de salir.",
    "Lozoya": "Sin compra online para visitantes: el permiso diario se saca presencialmente en puntos autorizados del municipio.",
    "Manzanares el Real / Soto del Real": "Permiso online. Máximo 5 kg/día.",
    "Montes de Valsaín (OAPN)": "Pase propio del Organismo Autónomo Parques Nacionales. El permiso de Micocyl no sirve aquí.",
    "El Espinar": "Acotado municipal de El Espinar. Consulta la ficha oficial antes de salir.",
    "Gallegos": "El permiso se pide por correo electrónico al gestor del acotado.",
}
# Text that a saved permit must contain to be valid in each coto. When in doubt it does not match.
TOKENS = {
    "Rascafría": ["rascafria"],
    "Miraflores de la Sierra": ["miraflores"],
    "Lozoya": ["lozoya"],
    "Manzanares el Real / Soto del Real": ["pedriza", "san blas", "manzanares el real", "soto del real"],
    "Montes de Valsaín (OAPN)": ["valsain"],
    "Montes de Segovia (Micocyl)": ["montes de segovia", "50002", "50.002", "50 002", "50005", "50.005", "50 005"],
    "Montes de la Junta en Segovia (Micocyl)": ["montes de segovia", "50002", "50.002", "50 002", "50005", "50.005", "50 005"],
    "El Espinar": ["espinar", "50011", "50.011", "50 011"],
    "Gallegos": ["gallegos", "50004", "50.004", "50 004"],
}
FOREST_URLS = {
    "Canencia": "https://canencia.sedelectronica.es/",
    "Bustarviejo": "https://www.bustarviejo.org",
}


def _issuer(p: dict) -> str:
    key, town = str(p["Clave"]), str(p["Municipio"])
    if key.startswith("MUP"):
        return "Manzanares el Real / Soto del Real" if "Manzanares" in str(p["Responsabl"]) else town
    return {"SG-50001": "Montes de Valsaín (OAPN)", "SG-50002": "Montes de Segovia (Micocyl)",
            "SG-50005": "Montes de la Junta en Segovia (Micocyl)", "SG-50011": "El Espinar",
            "SG-50004": "Gallegos"}.get(key, town)


def tag_cotos(cotos: dict) -> dict:
    """Assign a stable `ref` to every official coto and return the texts by ref."""
    refs = {}
    keys = sorted({(str(f["properties"]["Clave"]), _issuer(f["properties"])) for f in cotos["features"]})
    code = {k: i for i, k in enumerate(keys, 1)}
    for f in cotos["features"]:
        p = f["properties"]
        issuer = _issuer(p)
        if "no disponible" in str(p["Responsabl"]).replace("\xa0", " "):
            p["ref"] = lo.REF_NO_PERMITS
            continue
        p["ref"] = code[(str(p["Clave"]), issuer)]
        links = [u for u in re.findall(r'href="([^"]+)"', str(p["Responsabl"])) if u.startswith("https://")]
        name = re.sub(r"\s*\(SG-\d+\)", "", str(p["Nombre"]))
        refs[p["ref"]] = {
            "label": f"Regulado — {name} ({p['Clave']}). Permiso requerido",
            "municipality": issuer,
            "permit_url": SALE_PAGES.get(str(p["Clave"])) or SALE_PAGES.get(issuer) or (links[0] if links else PARK_URL),
            "permit_label": f"{'Ver cómo se saca' if issuer in IN_PERSON else 'Sacar el permiso'} — {issuer}",
            "permit_note": NOTES.get(issuer, "Permiso de Micocyl: 5 €/día, máximo 5 kg/día."),
            "permit_tokens": list(TOKENS.get(issuer, ())),
        }
    return refs


# Titular de cada acotado de Castilla y León en nuestras comarcas, deducido del monte público que ocupa:
# (nombre, enlace del permiso, nota, textos que debe llevar el permiso además del código)
CYL_URL = "https://www.micologiacyl.es"
SALE = "https://permisos.micologiacyl.es/acotado/{}/expedicion_permiso_online"  # el formulario de cada coto en el portal de Cesefor
# Más directos que los del mapa del Parque Nacional: por clave del coto o por quien da el permiso
SALE_PAGES = {
    "SG-50002": SALE.format("montes-de-segovia"), "SG-50005": SALE.format("montes-comunidad-castilla-y-leon-en-segovia"),
    "Rascafría": "https://tienda.rascafria.org/tienda/setas/permiso-recolector-foraneo/",  # debajo salen el local y el vinculado
    "Manzanares el Real / Soto del Real": "https://setaspedrizasanblas.es/permisos-2/",
}
ONLINE = ("SO-50001", "PMSO-50001", "SO-50002", "SO-50003", "AV-50003")
IN_PERSON = ("Lozoya",)  # su web explica dónde se saca, pero no lo vende
CYL_CARD = ("SO-50005", "SO-50007", "SO-50014", "SO-50019")  # con ficha propia: titular y teléfono
CYL_ASK = "La fuente oficial no indica cómo se obtiene el permiso. Pregunta al titular antes de recolectar."
CYL_COTOS = {
    "PMSO-50001": ("Montes de Soria", SALE.format("montes-de-soria"),
                   "10 € dos días seguidos para quien viene de fuera, máximo 5 kg al día. El permiso de Pinares de Urbión no sirve aquí.", ["montes de soria"]),
    "SO-50001": ("Pinares de Urbión", "https://www.pinaresdeurbion.es/licencias/",
                 "Máximo 5 kg/día. El permiso de Montes de Soria no sirve aquí.", ["pinares de urbion"]),
    # La asociación lo dice en su web: su permiso vale en PMSO-50001, SO-50002 y SO-50003
    "SO-50002": ("Montes de Soria", SALE.format("montes-de-soria"),
                 "Vale el permiso de Montes de Soria: 10 € dos días seguidos, máximo 5 kg al día. El de Pinares de Urbión no sirve aquí.",
                 ["montes de soria"]),
    "SO-50003": ("Montes de la Junta en Soria", SALE.format("montes-de-soria"),
                 "Vale el permiso de Montes de Soria: 10 € dos días seguidos, máximo 5 kg al día. El de Pinares de Urbión no sirve aquí.",
                 ["montes de soria"]),
    "BU-50013": ("Neila", "https://micologiacyl.es/areas/bu-50013",
                 "Lo da el Ayuntamiento de Neila (947 395 464). Pregunta el precio de este año.", ["neila"]),
    "AV-50001": ("El Tiemblo", "https://micologiacyl.es/areas/av-50001",
                 "Lo da el Ayuntamiento de El Tiemblo (918 625 002): 2 € al día, 3 € dos días o 30 € la temporada para quien viene de fuera. "
                 "No consta que sirva el de Micocyl.", ["tiemblo"]),
    "AV-50003": ("Gredos (Micocyl)", SALE.format("gredos"),
                 "5 €/día o 30 €/temporada, máximo 5 kg/día. No entres en montes quemados ni donde trabaje maquinaria: no se permite recolectar.",
                 ["gredos", "50006", "50.006", "50 006"]),
    "AV-50004": ("Casillas", "https://micologiacyl.es/areas/av-50004",
                 "Lo da el Ayuntamiento de Casillas (918 667 115), y se vende también en bares y tiendas: 10 € al día, 15 € dos días o 30 € "
                 "la temporada para quien viene de fuera.", ["casillas"]),
    "AV-50008": ("Gavilanes", CYL_URL, CYL_ASK, ["gavilanes"]),
}


def tag_cyl_cotos(cotos: dict) -> dict:
    refs = {}
    for i, f in enumerate(sorted(cotos["features"], key=lambda f: f["properties"]["c_clave_id"]), 201):
        key = f["properties"]["c_clave_id"]
        f["properties"]["ref"] = i
        name, url, note, tokens = CYL_COTOS.get(key, (key, f"https://micologiacyl.es/areas/{key.lower()}" if key in CYL_CARD else CYL_URL, CYL_ASK, []))
        prefix, num = key.split("-")
        full = [f"{prefix}{a}{num[:2]}{b}{num[2:]}".lower() for a in "- " for b in ("", ".", " ")]
        refs[i] = {
            "label": f"Regulado — {'Parque' if prefix.startswith('PM') else 'Acotado'} micológico {key}"
                     f"{'' if name == key else f' ({name})'}. Permiso requerido",
            "municipality": name,
            "permit_url": url,
            "permit_label": f"{'Sacar el permiso' if key in ONLINE else 'Ver la ficha oficial'} — {name}",
            "permit_note": note,
            "permit_tokens": tokens + full,
        }
    return refs


def fixed_refs() -> dict:
    return {
        lo.REF_BANNED: {
            "label": "Prohibido — Parque Nacional Sierra de Guadarrama (Reserva o Uso Restringido A)",
            "municipality": "Parque Nacional Sierra de Guadarrama", "permit_url": PARK_URL,
            "permit_label": "Consultar normativa del Parque Nacional",
            "permit_note": "Recolección prohibida todo el año, también con permiso municipal.",
        },
        lo.REF_HAYEDO: {
            "label": "Prohibido — Hayedo de Montejo (Sitio Natural de Interés Nacional)",
            "municipality": "Montejo de la Sierra (Hayedo)", "permit_url": "https://www.sierradelrincon.org",
            "permit_label": "Consultar normativa Reserva Sierra del Rincón",
            "permit_note": "Recolección totalmente prohibida en el Hayedo de Montejo.",
        },
        lo.REF_PARK_NO_PLAN: {
            "label": "Prohibido — Parque Nacional, terreno sin aprovechamiento micológico aprobado",
            "municipality": "Parque Nacional Sierra de Guadarrama", "permit_url": PARK_URL,
            "permit_label": "Ver cotos autorizados del Parque Nacional",
            "permit_note": "En el Parque solo se puede recolectar en los cotos con plan aprobado.",
        },
        lo.REF_URBION_RESERVE: {
            "label": "No recolectar — Zona de Reserva de la Laguna Negra y Urbión, sin confirmar",
            "municipality": "Parque Natural Laguna Negra y Urbión",
            "permit_url": "https://patrimonionatural.org/espacios-naturales/parque-natural/parque-natural-laguna-negra-y-circos-glaciares-de-urbion",
            "permit_label": "Consultar normativa del Parque Natural",
            "permit_note": "Es la zona de mayor protección y su plan no aclara si se pueden recolectar setas. Confirma con el Parque antes de hacerlo.",
        },
        lo.REF_IRUELAS_RESERVE: {
            "label": "No recolectar — Zona de Reserva del Valle de Iruelas, sin acceso libre",
            "municipality": "Reserva Natural Valle de Iruelas",
            "permit_url": "https://patrimonionatural.org/espacios-naturales/reserva-natural/reserva-natural-valle-de-iruelas",
            "permit_label": "Consultar normativa de la Reserva Natural",
            "permit_note": "El plan de la Reserva no permite el acceso libre a esta zona. Confirma con la Reserva antes de entrar.",
        },
        lo.REF_IRUELAS_FIRE: {
            "label": "Prohibido — monte 60 «Valle de Iruelas», cerrado tras el incendio de julio de 2026",
            "municipality": "Valle de Iruelas (incendio 2026)",
            "permit_url": "https://www.micocyl.es/noticias/prohibida-la-recoleccion-de-setas-en-el-monte-no-60-valle-de-iruelas-del-acotado-gredos",
            "permit_label": "Ver aviso oficial",
            "permit_note": "Recolección prohibida también con permiso. Hay trabajos con maquinaria y riesgo de caída de árboles quemados.",
        },
        lo.REF_UNVERIFIED_BAN: {
            "label": "No recolectar — zona protegida con límite aproximado, sin verificar",
            "municipality": "Límite sin verificar", "permit_url": PARK_URL,
            "permit_label": "Consultar normativa",
            "permit_note": "No tenemos el límite oficial de esta zona. Confirma con el gestor del monte antes de recolectar.",
        },
        lo.REF_UNLISTED: {
            "label": "Sin verificar — este punto no figura en ningún acotado oficial consultado",
            "municipality": "Titular sin verificar", "permit_url": PARK_URL,
            "permit_label": "Consultar cotos oficiales",
            "permit_note": "Puede ser monte privado o de otro gestor. Confirma quién es el titular: un permiso de un coto vecino no sirve.",
            "permit_tokens": [],
        },
        lo.REF_NO_PERMITS: {
            "label": "Prohibido — acotado que ahora no emite permisos",
            "municipality": "Acotado sin permisos disponibles", "permit_url": PARK_URL,
            "permit_label": "Consultar cotos oficiales",
            "permit_note": "Según el Parque Nacional, este acotado no tiene permisos disponibles en la actualidad.",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    src = {k: load_source(k, args.refresh) for k in ("cotos", "prohibido", "parque", "enp", "zonificacion", "montes_up")}
    cyl_cotos, cyl_bans = load_source("cyl_cotos", args.refresh), load_cyl_bans(args.refresh)
    refs = {**tag_cotos(src["cotos"]), **tag_cyl_cotos(cyl_cotos), **fixed_refs()}
    forests = {int(f["properties"]["CD_UP"]): f["properties"] for f in src["montes_up"]["features"]}

    used = set()
    targets = [DATA_DIR / "zones" / z for z in load_regional_zones()] + [DATA_DIR / "pilot_guadarrama"]
    for zdir in targets:
        grid, st = load_raster_stack(zdir, official_legal=False, fires=False)
        old = st["legal_zone"]
        if "forest_official" in st:
            # Replace legacy synthetic bans and made-up forest with the official forest mask
            redo = (st["forest_official"] > 0) | (np.rint(old) == 0)
            old = np.where(redo, np.where(st["host_id"] > 0, 1, 2), old)
        else:
            old = np.where(np.rint(old) == 0, np.where(st["host_id"] > 0, 1, 2), old)
        out = lo.build_official_legal(
            grid, old, src["cotos"], src["prohibido"], src["parque"], src["enp"], src["zonificacion"], src["montes_up"],
            cyl_cotos, cyl_bans)
        np.savez_compressed(zdir / "legal.npz", **{k: v.astype(np.int16) for k, v in out.items()})
        used |= {int(v) for v in np.unique(out["legal_ref"])}
        pct = [round(100 * float((out["legal_zone"] == v).mean()), 1) for v in (0, 1, 2)]
        print(f"{zdir.name:20s} prohibido/regulado/general = {pct} %, solo otoño = {100 * float(out['legal_autumn'].mean()):.1f} %")

    for code in sorted(used):
        if code > lo.REF_PUBLIC_FOREST:
            p = forests[code - lo.REF_PUBLIC_FOREST]
            town = str(p["DS_MUNICIPIO"])
            refs[code] = {
                "label": f"Monte público — {p['DS_NOMBRE']} (MUP {p['CD_UP']}). Consulta si hace falta permiso",
                "municipality": town, "permit_url": FOREST_URLS.get(town, FOREST_URL),
                "permit_label": f"Consultar normativa — {town}",
                "permit_note": f"No figura entre los cotos micológicos consultados. Confirma en el Ayuntamiento de {town} si se puede recolectar.",
                "permit_tokens": [],
            }
    payload = {
        "generado": date.today().isoformat(),
        "fuentes": "Parque Nacional de la Sierra de Guadarrama (mapa de setas, 24-10-2025) IDEM Comunidad de Madrid, IDECyL Junta de Castilla y León y avisos de Micocyl",
        "refs": {str(k): refs[k] for k in sorted(refs) if k in used},
    }
    (CONFIG_DIR / "legal_refs.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
