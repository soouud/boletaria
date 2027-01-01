#!/usr/bin/env python3
"""Unifica todos los datasets locales de citas de setas (1975–2026) en un catálogo limpio y trazable.

Respeta estrictamente la separación por licencia comercial vs. solo evaluación:
  - `data/training/citas_unificadas_libres.csv`: SOLO citas de setas reales con licencia abierta
    verificada (CC0 o CC BY), sin nombres de personas y con coordenadas redondeadas a 0,01° (~1 km).
    Incluye la marca `es_inaturalist` (0/1) para poder filtrar iNaturalist en una línea.
  - `data/training/citas_unificadas_creditos.csv`: créditos de atribución de los datasets abiertos usados.
  - `data/training/citas_unificadas_solo_examen_ids.csv`: SOLO identificadores (gbif_id, seta, anio,
    licencia, fuente, dataset) de citas no comerciales (CC BY-NC) o con licencia sin verificar.
    Nunca guarda filas completas no comerciales en el repositorio.
  - `data/training/catalogo_citas_resumen.json`: resumen exacto por especie, periodo, licencia y huecos.

No modifica `citas_libres_1975_2009.csv` ni `citas_solo_examen_1975_2009.csv` (compatibilidad total).

Uso:  python3 scripts/unify_citation_catalog.py
"""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
TRAINING_DIR = ROOT / "data" / "training"
RAW_DIR = ROOT / "data" / "raw"
VALIDATION_DIR = ROOT / "data" / "validation"

INAT_DATASET_KEY = "50c9509d-22c7-4a22-a47d-8c48425ef4a7"
OPEN_LICENSES = {"CC0", "CC BY"}
MUSHROOM_GROUPS = {"edulis", "pinophilus", "aereus", "reticulatus", "niscalo", "cardo", "colmenillas"}
SPECIES_TO_GROUP = {
    "boletus edulis": "edulis",
    "boletus pinophilus": "pinophilus",
    "boletus aereus": "aereus",
    "boletus reticulatus": "reticulatus",
    "lactarius deliciosus": "niscalo",
    "lactarius sanguifluus": "niscalo",
    "lactarius vinosus": "niscalo",
    "lactarius quieticolor": "niscalo",
    "lactarius semisanguifluus": "niscalo",
    "pleurotus eryngii": "cardo",
}

OPEN_COLUMNS = [
    "seta",
    "especie",
    "fecha",
    "anio",
    "lat",
    "lon",
    "pais",
    "precision_m",
    "tipo",
    "licencia",
    "es_inaturalist",
    "periodo",
    "fuente",
    "gbif_id",
    "dataset",
]

EXAM_ID_COLUMNS = ["seta", "anio", "licencia", "fuente", "gbif_id", "dataset"]
CREDIT_COLUMNS = ["dataset", "titulo", "entidad", "licencia", "doi", "es_inaturalist", "citas_usadas"]


def _norm_license(raw: Any) -> str:
    s = str(raw or "").strip().upper()
    if not s:
        return "NO_VERIFICADA"
    if "ZERO" in s or s in ("CC0", "CC0_1_0", "CC0 1.0"):
        return "CC0"
    if "NC" in s or "NONCOMMERCIAL" in s:
        return "CC BY-NC"
    if s in ("CC BY", "CC_BY_4_0", "CC BY 4.0") or ("/BY/" in s and "NC" not in s):
        return "CC BY"
    return "NO_VERIFICADA"


def _norm_date(raw: Any) -> Optional[str]:
    s = str(raw or "").strip()
    if not s:
        return None
    parts = [p[:10] for p in s.split("/") if p]
    if len(set(parts)) != 1:
        return None
    day = parts[0]
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", day):
        return None
    if day[5:] == "01-01":
        return None
    return day


def _norm_float(raw: Any) -> Optional[float]:
    if raw is None or raw == "":
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _norm_group(raw_group: Any, raw_species: Any = "") -> Optional[str]:
    g = str(raw_group or "").strip().lower()
    if g in MUSHROOM_GROUPS:
        return g
    sp = str(raw_species or "").strip().lower()
    if sp in SPECIES_TO_GROUP:
        return SPECIES_TO_GROUP[sp]
    if sp.startswith("morchella"):
        return "colmenillas"
    return None


def _norm_tipo(raw: Any) -> str:
    s = str(raw or "").strip().lower()
    if s in ("herbario", "preserved_specimen"):
        return "herbario"
    return "observacion"


def _period_label(year: int) -> str:
    return "1975-2009" if year <= 2009 else "2010-2026"


def _is_valid_iberia(lat: Optional[float], lon: Optional[float]) -> bool:
    return lat is not None and lon is not None and 36.0 <= lat <= 44.5 and -10.0 <= lon <= 4.5


def _write_csv(path: Path, columns: List[str], rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, columns, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def _load_existing_credits() -> Dict[str, Dict[str, Any]]:
    credits: Dict[str, Dict[str, Any]] = {}
    p_old = TRAINING_DIR / "citas_libres_creditos.csv"
    if p_old.exists():
        with p_old.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                dk = str(r.get("dataset") or "").strip()
                if dk:
                    credits[dk] = {
                        "dataset": dk,
                        "titulo": str(r.get("titulo") or "").strip(),
                        "entidad": str(r.get("entidad") or "").strip(),
                        "licencia": "",
                        "doi": str(r.get("doi") or "").strip(),
                        "es_inaturalist": 1 if dk == INAT_DATASET_KEY else 0,
                    }
    p_nc = RAW_DIR / "niscalo_cardo_credits.csv"
    for p_extra in (p_nc, RAW_DIR / "boletus_2010_2026_credits.csv"):
        if not p_extra.exists():
            continue
        with p_extra.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                dk = str(r.get("dataset_key") or "").strip()
                if not dk:
                    continue
                cur = credits.get(dk, {"dataset": dk, "titulo": "", "entidad": "", "licencia": "", "doi": "", "es_inaturalist": 0})
                cur["titulo"] = cur["titulo"] or str(r.get("title") or "").strip()
                cur["entidad"] = cur["entidad"] or str(r.get("publisher") or "").strip()
                cur["licencia"] = _norm_license(r.get("license")) if r.get("license") else cur["licencia"]
                cur["doi"] = cur["doi"] or str(r.get("doi") or "").strip()
                cur["es_inaturalist"] = 1 if (dk == INAT_DATASET_KEY or str(r.get("is_inaturalist", "")).lower() == "true") else 0
                credits[dk] = cur
    return credits


def build_unified_catalog() -> Dict[str, Any]:
    open_rows: List[Dict[str, Any]] = []
    open_seen: set = set()
    open_gbif_ids: set = set()

    exam_rows: List[Dict[str, Any]] = []
    exam_seen: set = set()

    host_plant_counts: Dict[str, int] = {"open": 0, "eval_only": 0}
    sources_read: List[str] = []

    # 1) 1975-2009 open citations (canonical Git source)
    p_1975_open = TRAINING_DIR / "citas_libres_1975_2009.csv"
    if p_1975_open.exists():
        sources_read.append(str(p_1975_open.relative_to(ROOT)))
        with p_1975_open.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                seta = _norm_group(r.get("seta"), r.get("especie"))
                fecha = _norm_date(r.get("fecha"))
                lat, lon = _norm_float(r.get("lat")), _norm_float(r.get("lon"))
                lic = _norm_license(r.get("licencia"))
                prec = _norm_float(r.get("precision_m"))
                if not seta or not fecha or not _is_valid_iberia(lat, lon) or lic not in OPEN_LICENSES:
                    continue
                if prec is not None and prec > 15000:
                    continue
                rlat, rlon = round(lat, 2), round(lon, 2)
                dedup = (seta, fecha, rlat, rlon)
                if dedup in open_seen:
                    continue
                open_seen.add(dedup)
                gid = str(r.get("gbif_id") or "").strip()
                if gid:
                    open_gbif_ids.add(gid)
                dk = str(r.get("dataset") or "").strip()
                yr = int(fecha[:4])
                open_rows.append(
                    {
                        "seta": seta,
                        "especie": str(r.get("especie") or "").strip(),
                        "fecha": fecha,
                        "anio": yr,
                        "lat": rlat,
                        "lon": rlon,
                        "pais": str(r.get("pais") or "ES").strip().upper() or "ES",
                        "precision_m": "" if prec is None else (int(prec) if prec.is_integer() else round(prec, 1)),
                        "tipo": _norm_tipo(r.get("tipo")),
                        "licencia": lic,
                        "es_inaturalist": 1 if dk == INAT_DATASET_KEY else 0,
                        "periodo": _period_label(yr),
                        "fuente": "gbif_1975_2009",
                        "gbif_id": gid,
                        "dataset": dk,
                    }
                )

    # 2) 2010-2026 open niscalo & cardo (strictly mushroom rows; exclude host_cardo thistle plant)
    p_nc_open = RAW_DIR / "niscalo_cardo_occurrences_open.csv"
    if p_nc_open.exists():
        sources_read.append(str(p_nc_open.relative_to(ROOT)))
        with p_nc_open.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if str(r.get("group") or "").strip().lower() == "host_cardo":
                    host_plant_counts["open"] += 1
                    continue
                if str(r.get("is_open_commercial", "")).strip().lower() != "true":
                    continue
                seta = _norm_group(r.get("group"), r.get("scientific_name"))
                fecha = _norm_date(r.get("event_date"))
                lat, lon = _norm_float(r.get("lat")), _norm_float(r.get("lon"))
                lic = _norm_license(r.get("license"))
                prec = _norm_float(r.get("uncertainty_m"))
                if not seta or not fecha or not _is_valid_iberia(lat, lon) or lic not in OPEN_LICENSES:
                    continue
                if prec is not None and prec > 15000:
                    continue
                rlat, rlon = round(lat, 2), round(lon, 2)
                dedup = (seta, fecha, rlat, rlon)
                if dedup in open_seen:
                    continue
                open_seen.add(dedup)
                gid = str(r.get("gbif_id") or "").strip()
                if gid:
                    open_gbif_ids.add(gid)
                dk = str(r.get("dataset_key") or "").strip()
                yr = int(fecha[:4])
                is_inat = 1 if (dk == INAT_DATASET_KEY or str(r.get("is_inaturalist", "")).strip().lower() == "true") else 0
                open_rows.append(
                    {
                        "seta": seta,
                        "especie": str(r.get("scientific_name") or "").strip(),
                        "fecha": fecha,
                        "anio": yr,
                        "lat": rlat,
                        "lon": rlon,
                        "pais": str(r.get("country_code") or "ES").strip().upper() or "ES",
                        "precision_m": "" if prec is None else (int(prec) if prec.is_integer() else round(prec, 1)),
                        "tipo": _norm_tipo(r.get("basis_of_record")),
                        "licencia": lic,
                        "es_inaturalist": is_inat,
                        "periodo": _period_label(yr),
                        "fuente": "gbif_niscalo_cardo_2010_2026",
                        "gbif_id": gid,
                        "dataset": dk,
                    }
                )

    # 2b) 2010-2026 open Boletus (strictly CC0 / CC BY verified directly in GBIF)
    p_bol_open = RAW_DIR / "boletus_2010_2026_open.csv"
    if p_bol_open.exists():
        sources_read.append(str(p_bol_open.relative_to(ROOT)))
        with p_bol_open.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                seta = _norm_group(r.get("seta"), r.get("especie"))
                fecha = _norm_date(r.get("fecha"))
                lat, lon = _norm_float(r.get("lat")), _norm_float(r.get("lon"))
                lic = _norm_license(r.get("licencia"))
                prec = _norm_float(r.get("precision_m"))
                if not seta or not fecha or not _is_valid_iberia(lat, lon) or lic not in OPEN_LICENSES:
                    continue
                if prec is not None and prec > 15000:
                    continue
                rlat, rlon = round(lat, 2), round(lon, 2)
                dedup = (seta, fecha, rlat, rlon)
                if dedup in open_seen:
                    continue
                open_seen.add(dedup)
                gid = str(r.get("gbif_id") or "").strip()
                if gid:
                    open_gbif_ids.add(gid)
                dk = str(r.get("dataset_key") or "").strip()
                yr = int(fecha[:4])
                is_inat = 1 if (dk == INAT_DATASET_KEY or str(r.get("es_inaturalist", "")).strip() == "1") else 0
                open_rows.append(
                    {
                        "seta": seta,
                        "especie": str(r.get("especie") or "").strip(),
                        "fecha": fecha,
                        "anio": yr,
                        "lat": rlat,
                        "lon": rlon,
                        "pais": str(r.get("pais") or "ES").strip().upper() or "ES",
                        "precision_m": "" if prec is None else (int(prec) if prec.is_integer() else round(prec, 1)),
                        "tipo": _norm_tipo(r.get("tipo")),
                        "licencia": lic,
                        "es_inaturalist": is_inat,
                        "periodo": _period_label(yr),
                        "fuente": "gbif_boletus_2010_2026",
                        "gbif_id": gid,
                        "dataset": dk,
                    }
                )

    def _add_exam_id(seta: Optional[str], anio: Any, licencia: str, fuente: str, gid: Any, dataset: Any) -> None:
        g_clean = str(gid or "").strip()
        if not seta or not g_clean or g_clean in open_gbif_ids:
            return
        key = (seta, g_clean)
        if key in exam_seen:
            return
        exam_seen.add(key)
        try:
            yr_str = str(int(anio)) if anio not in (None, "") else ""
        except (TypeError, ValueError):
            yr_str = ""
        exam_rows.append(
            {
                "seta": seta,
                "anio": yr_str,
                "licencia": licencia,
                "fuente": fuente,
                "gbif_id": g_clean,
                "dataset": str(dataset or "").strip(),
            }
        )

    # 3) 1975-2009 eval-only IDs (CC BY-NC)
    p_1975_exam = TRAINING_DIR / "citas_solo_examen_1975_2009.csv"
    if p_1975_exam.exists():
        sources_read.append(str(p_1975_exam.relative_to(ROOT)))
        with p_1975_exam.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                _add_exam_id(
                    _norm_group(r.get("seta")),
                    "",
                    "CC BY-NC",
                    "gbif_1975_2009",
                    r.get("gbif_id"),
                    r.get("dataset"),
                )

    # 4) 2010-2026 eval-only niscalo & cardo (CC BY-NC)
    p_nc_eval = RAW_DIR / "niscalo_cardo_occurrences_eval_all.json"
    if p_nc_eval.exists():
        sources_read.append(str(p_nc_eval.relative_to(ROOT)))
        d_eval = json.loads(p_nc_eval.read_text(encoding="utf-8"))
        for r in d_eval.get("records") or []:
            if str(r.get("group") or "").strip().lower() == "host_cardo":
                if not r.get("is_open_commercial"):
                    host_plant_counts["eval_only"] += 1
                continue
            if r.get("is_open_commercial"):
                continue
            _add_exam_id(
                _norm_group(r.get("group"), r.get("scientific_name")),
                r.get("year"),
                _norm_license(r.get("license")),
                "gbif_niscalo_cardo_2010_2026",
                r.get("gbif_id"),
                r.get("dataset_key"),
            )

    # 5) 2010-2026 boletus CyL & Madrid (unverified license -> strictly eval_only IDs until audited!)
    p_cyl = RAW_DIR / "ml_cyl_boletus_occurrences.csv"
    if p_cyl.exists():
        sources_read.append(str(p_cyl.relative_to(ROOT)))
        with p_cyl.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                _add_exam_id(
                    _norm_group(r.get("species"), r.get("scientific_name")),
                    r.get("year"),
                    "NO_VERIFICADA",
                    "gbif_cyl_boletus_2010_2026",
                    r.get("gbif_id"),
                    r.get("dataset_key"),
                )

    for fn_mad, tag_mad in (
        ("gbif_boletus_madrid.json", "gbif_madrid_boletus"),
        ("gbif_boletus_madrid_all.json", "gbif_madrid_boletus_all"),
    ):
        p_mad = VALIDATION_DIR / fn_mad
        if p_mad.exists():
            sources_read.append(str(p_mad.relative_to(ROOT)))
            recs = json.loads(p_mad.read_text(encoding="utf-8"))
            for r in recs:
                day = _norm_date(r.get("eventDate"))
                yr = day[:4] if day else ""
                _add_exam_id(
                    _norm_group(r.get("species_key"), r.get("scientificName") or r.get("species")),
                    yr,
                    "NO_VERIFICADA",
                    tag_mad,
                    r.get("gbifID"),
                    r.get("datasetName") or "",
                )

    open_rows.sort(key=lambda r: (r["seta"], r["fecha"], r["gbif_id"]))
    exam_rows.sort(key=lambda r: (r["seta"], r["anio"], r["gbif_id"]))

    # Build credits for datasets actually used in open_rows
    credit_meta = _load_existing_credits()
    ds_counts = Counter(r["dataset"] for r in open_rows if r["dataset"])
    ds_lic = {}
    for r in open_rows:
        if r["dataset"] and r["dataset"] not in ds_lic:
            ds_lic[r["dataset"]] = r["licencia"]
    credit_rows: List[Dict[str, Any]] = []
    for dk, cnt in ds_counts.most_common():
        meta = credit_meta.get(dk, {})
        credit_rows.append(
            {
                "dataset": dk,
                "titulo": meta.get("titulo") or dk,
                "entidad": meta.get("entidad") or "",
                "licencia": meta.get("licencia") or ds_lic.get(dk, ""),
                "doi": meta.get("doi") or "",
                "es_inaturalist": 1 if (dk == INAT_DATASET_KEY or meta.get("es_inaturalist")) else 0,
                "citas_usadas": cnt,
            }
        )

    _write_csv(TRAINING_DIR / "citas_unificadas_libres.csv", OPEN_COLUMNS, open_rows)
    _write_csv(TRAINING_DIR / "citas_unificadas_creditos.csv", CREDIT_COLUMNS, credit_rows)
    _write_csv(TRAINING_DIR / "citas_unificadas_solo_examen_ids.csv", EXAM_ID_COLUMNS, exam_rows)

    by_species_open: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "1975-2009": 0, "2010-2026": 0, "sin_inaturalist": 0})
    for r in open_rows:
        st = by_species_open[r["seta"]]
        st["total"] += 1
        st[r["periodo"]] += 1
        if not r["es_inaturalist"]:
            st["sin_inaturalist"] += 1

    by_species_exam = dict(sorted(Counter(r["seta"] for r in exam_rows).items()))
    summary = {
        "generado_por": "scripts/unify_citation_catalog.py",
        "fuentes_leidas": sources_read,
        "libres_entrenables": {
            "total": len(open_rows),
            "sin_inaturalist": sum(1 for r in open_rows if not r["es_inaturalist"]),
            "inaturalist_cc_by": sum(1 for r in open_rows if r["es_inaturalist"]),
            "licencias": dict(sorted(Counter(r["licencia"] for r in open_rows).items())),
            "por_especie": {k: dict(v) for k, v in sorted(by_species_open.items())},
            "datasets_acreditados": len(credit_rows),
        },
        "solo_examen_ids": {
            "total": len(exam_rows),
            "licencias": dict(sorted(Counter(r["licencia"] for r in exam_rows).items())),
            "por_especie": by_species_exam,
        },
        "planta_huesped_excluida_eryngium_campestre": host_plant_counts,
        "huecos_conocidos": [
            "Ausencias de campo («fui al monte y no había setas»): 0 registros propios todavía; pendiente de la beta de primavera y otoño 2027.",
        ],
    }
    (TRAINING_DIR / "catalogo_citas_resumen.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    res = build_unified_catalog()
    print(json.dumps(res, ensure_ascii=False, indent=2))
