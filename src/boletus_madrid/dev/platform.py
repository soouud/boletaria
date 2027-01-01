"""Internal developer platform store, model/dataset inventory, pin audit, active learning, and archives."""

import csv
from datetime import date, datetime, timezone
import io
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

import numpy as np

from ..account.store import VALID_SPECIES, VALID_ZONES
from ..config import DATA_DIR
from ..geo.crs import utm30n_to_wgs84, wgs84_to_utm30n
from ..model.integrity import score_data_corruption_probability, walking_time_from_nearest_parking


VALID_DECISIONS = ("pending", "approved", "quarantined", "rejected")

ZONE_AEMET_STATIONS: Dict[str, Dict[str, str]] = {
    "guadarrama_lozoya": {"idema": "3104Y", "name": "Rascafría", "zone_name": "Valle del Lozoya (Rascafría)"},
    "alto_guadarrama": {"idema": "2462", "name": "Puerto de Navacerrada", "zone_name": "Alto Guadarrama (Navacerrada)"},
    "sierra_rincon": {"idema": "3110C", "name": "Buitrago del Lozoya", "zone_name": "Sierra del Rincón"},
    "sierra_oeste": {"idema": "3338", "name": "Robledo de Chavela", "zone_name": "Sierra Oeste"},
    "soria_pinar_grande": {"idema": "2030", "name": "Soria", "zone_name": "Pinar Grande – Montes de Soria"},
    "soria_urbion": {"idema": "2005Y", "name": "Vinuesa-Quintanarejo", "zone_name": "Pinares de Urbión"},
    "segovia_montes": {"idema": "2465", "name": "Segovia", "zone_name": "Montes de Segovia y Valsaín"},
    "avila_gredos": {"idema": "2444", "name": "Ávila", "zone_name": "Sierra de Gredos – El Tiemblo"},
    "cantalojas_galve": {"idema": "2096B", "name": "Liceras", "zone_name": "Cantalojas – Galve de Sorbe"},
    "burgos_pinares": {"idema": "2298", "name": "Palacios de la Sierra", "zone_name": "Pinares de Burgos"},
    "rioja_cameros": {"idema": "2017Y", "name": "La Póveda de Soria", "zone_name": "Sierra de Cameros (La Rioja)"},
}

MONTH_SHORT_ES = [
    "", "Ene", "Feb", "Mar", "Abr", "May", "Jun",
    "Jul", "Ago", "Sep", "Oct", "Nov", "Dic",
]

CHECKPOINT_SPECS: List[Dict[str, str]] = [
    {
        "id": "boletaculo-v0.0",
        "name": "Boletáculo® v0.0 (Zero-shot)",
        "family": "Biofísico S = H × F",
        "stage": "baseline",
        "status": "archived",
        "artifact": "validation/calibration_and_gps_study.json",
        "notes": "Parametrización teórica inicial sin calibración LOYO.",
    },
    {
        "id": "boletaculo-v0.1",
        "name": "Boletáculo® v0.1 (LOYO 16 años)",
        "family": "Biofísico + LOYO",
        "stage": "deprecated",
        "status": "archived",
        "artifact": "validation/calibration_and_gps_study.json",
        "notes": "Calibración Leave-One-Year-Out 2011–2026 con consenso API + MDT05.",
    },
    {
        "id": "boletaculo-v0.2",
        "name": "Boletáculo® v0.2 (Choque térmico + GPS)",
        "family": "Híbrido Biofísico + Bayesiano",
        "stage": "deprecated",
        "status": "archived",
        "artifact": "validation/ablation_study.json",
        "notes": "Choque térmico 8–22 d + memoria local 180 m.",
    },
    {
        "id": "boletaculo-v0.3",
        "name": "Boletáculo® v0.3 (Integridad + Tobler)",
        "family": "Híbrido + Integridad & Accesibilidad",
        "stage": "deprecated",
        "status": "archived",
        "artifact": "validation/integrity_and_crowding_study.json",
        "notes": "Clasificador logístico anticorrupción y presión humana Tobler (1993).",
    },
    {
        "id": "boletaculo-v0.4",
        "name": "Boletáculo® v0.4 (Producción Multi-zona + DP)",
        "family": "Producción Híbrida + DP-FedAvg ε=8",
        "stage": "production",
        "status": "active",
        "artifact": "validation/boletaculo_v04_studies.json",
        "notes": "Motor activo en Studio: 4 zonas Madrid, fusión AEMET/ERA5 y capa privada DP.",
    },
    {
        "id": "boletaculo-v0.5",
        "name": "Boletáculo® v0.5 (Incertidumbre + Active Learning)",
        "family": "Incertidumbre 4-fuentes + QBC",
        "stage": "research",
        "status": "experimental",
        "artifact": "validation/boletaculo_v05_uncertainty.json",
        "notes": "Descomposición epistémica/espacial/aleatoria y adquisición híbrida.",
    },
    {
        "id": "fungitastic-convnext-cv",
        "name": "FungiTastic ConvNeXt-Base CV",
        "family": "BVRA/convnext_base.in1k_ft_fungitastic_224",
        "stage": "research",
        "status": "experimental",
        "artifact": "validation/fungitastic_cv_benchmark.json",
        "notes": "Backbone 2829 clases + cabeza MC Dropout (T=50, p=0.3) 100% rechazo tóxico.",
    },
    {
        "id": "boletaculo-vision-v1",
        "name": "Boletáculo® Vision v1.0 (Ibérico 11 clases)",
        "family": "ConvNeXt-Base + IberianAdapterHead (MC Dropout + L2-SP/KD)",
        "stage": "staging",
        "status": "listo_para_entrenar",
        "artifact": "validation/boletaculo_vision_v1_report.json",
        "notes": "Fine-tuning ibérico anti-olvido (incluye B. aereus); ejecuta scripts/download_iberian_boletus_dataset.py + train_boletaculo_vision_v1.py.",
    },
]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_json_safe(path: Path, default: Any = None) -> Any:
    if default is None:
        default = {}
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json_atomic(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(path)


def _optional_float(val: Any, name: str, lo: Optional[float] = None, hi: Optional[float] = None) -> Optional[float]:
    if val in (None, ""):
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        raise ValueError(f"El campo '{name}' debe ser numérico.")
    if not math.isfinite(num):
        raise ValueError(f"El campo '{name}' no es válido.")
    if lo is not None and num < lo:
        raise ValueError(f"El campo '{name}' debe ser >= {lo}.")
    if hi is not None and num > hi:
        raise ValueError(f"El campo '{name}' debe ser <= {hi}.")
    return round(num, 3)


def _validate_lonlat(lon: Any, lat: Any) -> Tuple[float, float]:
    try:
        lon_f = float(lon)
        lat_f = float(lat)
    except (TypeError, ValueError):
        raise ValueError("Coordenadas 'lon' y 'lat' numéricas requeridas.")
    if not (math.isfinite(lon_f) and math.isfinite(lat_f)):
        raise ValueError("Coordenadas 'lon' y 'lat' inválidas.")
    if not (-180.0 <= lon_f <= 180.0 and -90.0 <= lat_f <= 90.0):
        raise ValueError("Coordenadas 'lon'/'lat' fuera de rango WGS84.")
    return round(lon_f, 5), round(lat_f, 5)


def _validate_iso_date(raw_date: Any, field: str = "date") -> str:
    clean = str(raw_date or "").strip()[:10]
    try:
        date.fromisoformat(clean)
    except ValueError:
        raise ValueError(f"Campo '{field}' debe tener formato YYYY-MM-DD.")
    return clean


class DevPlatformStore:
    """Persistent JSON store for internal dev pins, audit decisions, and DeepMind forecast snapshots."""

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = Path(data_dir) if data_dir is not None else DATA_DIR
        self.internal_pins_path = self.data_dir / "dev_internal_pins.json"
        self.pin_decisions_path = self.data_dir / "dev_pin_decisions.json"
        self.deepmind_path = self.data_dir / "dev_deepmind_forecasts.json"

    # ----------------------------------------------------------- internal pins
    def list_internal_pins(self) -> List[Dict[str, Any]]:
        raw = _load_json_safe(self.internal_pins_path, default=[])
        if not isinstance(raw, list):
            return []
        return [dict(item) for item in raw if isinstance(item, dict)]

    def add_internal_pin(
        self,
        species: str,
        lon: float,
        lat: float,
        target_date: Optional[str] = None,
        zone: Optional[str] = None,
        found: bool = True,
        verified_by: str = "Equipo Boletaria",
        confidence_tag: str = "verificada_campo",
        soil_moisture_obs: Optional[float] = None,
        soil_temp_obs: Optional[float] = None,
        soil_ph_obs: Optional[float] = None,
        notes: str = "",
    ) -> Dict[str, Any]:
        clean_sp = str(species or "edulis").strip()
        if clean_sp not in VALID_SPECIES:
            raise ValueError(f"Unknown species '{clean_sp}'.")
        lon_f, lat_f = _validate_lonlat(lon, lat)
        clean_date = _validate_iso_date(target_date or date.today().isoformat(), "date")
        clean_zone = str(zone or VALID_ZONES[0]).strip()
        if clean_zone not in VALID_ZONES:
            clean_zone = VALID_ZONES[0]

        pins = self.list_internal_pins()
        existing_ids = {str(p.get("id")) for p in pins}
        pin_id = f"ipin-{uuid4().hex[:8]}"
        while pin_id in existing_ids:
            pin_id = f"ipin-{uuid4().hex[:8]}"

        rec: Dict[str, Any] = {
            "id": pin_id,
            "zone": clean_zone,
            "species": clean_sp,
            "found": bool(found),
            "lon": lon_f,
            "lat": lat_f,
            "date": clean_date,
            "verified_by": str(verified_by or "Equipo Boletaria").strip() or "Equipo Boletaria",
            "confidence_tag": str(confidence_tag or "verificada_campo").strip() or "verificada_campo",
            "soil_moisture_obs": _optional_float(soil_moisture_obs, "soil_moisture_obs", 0.0, 100.0),
            "soil_temp_obs": _optional_float(soil_temp_obs, "soil_temp_obs", -20.0, 50.0),
            "soil_ph_obs": _optional_float(soil_ph_obs, "soil_ph_obs", 2.0, 11.0),
            "notes": str(notes or "").strip(),
            "created_at": _utc_now_iso(),
        }
        pins.insert(0, rec)
        _write_json_atomic(self.internal_pins_path, pins)
        return dict(rec)

    def delete_internal_pin(self, pin_id: str) -> bool:
        pins = self.list_internal_pins()
        kept = [p for p in pins if str(p.get("id")) != str(pin_id)]
        if len(kept) == len(pins):
            return False
        _write_json_atomic(self.internal_pins_path, kept)
        return True

    # ----------------------------------------------------------- pin decisions
    def get_pin_decisions(self) -> Dict[str, Dict[str, Any]]:
        raw = _load_json_safe(self.pin_decisions_path, default={})
        if not isinstance(raw, dict):
            return {}
        return {str(k): dict(v) for k, v in raw.items() if isinstance(v, dict)}

    def set_pin_decision(
        self,
        finding_id: int,
        decision: str,
        reviewer: str = "dev-team",
        note: str = "",
    ) -> Dict[str, Any]:
        clean_dec = str(decision or "").strip().lower()
        if clean_dec not in VALID_DECISIONS:
            raise ValueError(f"Invalid decision '{clean_dec}'. Expected one of: {', '.join(VALID_DECISIONS)}.")
        fid = int(finding_id)
        decisions = self.get_pin_decisions()
        rec = {
            "finding_id": fid,
            "decision": clean_dec,
            "reviewer": str(reviewer or "dev-team").strip() or "dev-team",
            "note": str(note or "").strip(),
            "reviewed_at": _utc_now_iso(),
        }
        decisions[str(fid)] = rec
        _write_json_atomic(self.pin_decisions_path, decisions)
        return dict(rec)

    # -------------------------------------------------------- deepmind archive
    def list_deepmind_forecasts(self) -> List[Dict[str, Any]]:
        raw = _load_json_safe(self.deepmind_path, default=[])
        if not isinstance(raw, list):
            return []
        return [dict(item) for item in raw if isinstance(item, dict)]

    def add_deepmind_snapshot(self, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        snaps = self.list_deepmind_forecasts()
        existing_ids = {str(s.get("id")) for s in snaps}
        snap_id = str(snapshot.get("id") or f"dm-{uuid4().hex[:8]}")
        while snap_id in existing_ids:
            snap_id = f"dm-{uuid4().hex[:8]}"
        rec = dict(snapshot)
        rec["id"] = snap_id
        rec.setdefault("created_at", _utc_now_iso())
        snaps.insert(0, rec)
        _write_json_atomic(self.deepmind_path, snaps)
        return dict(rec)

    def delete_deepmind_snapshot(self, snap_id: str) -> bool:
        snaps = self.list_deepmind_forecasts()
        kept = [s for s in snaps if str(s.get("id")) != str(snap_id)]
        if len(kept) == len(snaps):
            return False
        _write_json_atomic(self.deepmind_path, kept)
        return True


# ------------------------------------------------------------------ overview
def _dir_stats(path: Path) -> Tuple[int, float]:
    if not path.exists():
        return 0, 0.0
    if path.is_file():
        return 1, round(path.stat().st_size / (1024.0 * 1024.0), 2)
    files = [p for p in path.rglob("*") if p.is_file()]
    total_bytes = sum(p.stat().st_size for p in files)
    return len(files), round(total_bytes / (1024.0 * 1024.0), 2)


def build_overview(data_dir: Path) -> Dict[str, Any]:
    """Scan validation JSONs, models, rasters, and weather caches for /api/dev/overview."""
    d_dir = Path(data_dir)
    val_dir = d_dir / "validation"
    calib = _load_json_safe(val_dir / "calibration_and_gps_study.json", {})
    ablation = _load_json_safe(val_dir / "ablation_study.json", {})
    benchmarks = _load_json_safe(val_dir / "model_benchmarks.json", {})
    integrity = _load_json_safe(val_dir / "integrity_and_crowding_study.json", {})
    v04 = _load_json_safe(val_dir / "boletaculo_v04_studies.json", {})
    v05 = _load_json_safe(val_dir / "boletaculo_v05_uncertainty.json", {})
    cv_bench = _load_json_safe(val_dir / "fungitastic_cv_benchmark.json", {})
    exp_rep = _load_json_safe(val_dir / "experimental_metrics_report.json", {})
    bv1_rep = _load_json_safe(val_dir / "boletaculo_vision_v1_report.json", {})
    bv1_test = bv1_rep.get("boletaculo_vision_v1_test") or {}
    bv1_forg = bv1_rep.get("forgetting_audit") or {}

    bm_by_id = {
        str(m.get("id")): m
        for m in (benchmarks.get("models") or [])
        if isinstance(m, dict) and m.get("id")
    }
    zs = calib.get("zero_shot") or {}
    loyo = calib.get("loyo_calibrated") or {}
    abl_base = ablation.get("baseline") or {}
    hyb_bm = bm_by_id.get("boletaria_hybrid_loyo") or {}
    gps_bm = bm_by_id.get("boletaria_hybrid_gps_n64") or {}
    corr_cls = integrity.get("corruption_classifier") or {}
    crowd = integrity.get("crowding_study") or {}

    v04_clim = (v04.get("climate_sensitivity") or {}).get("aemet_baseline") or {}
    v04_fed_list = (v04.get("federated_learning") or {}).get("on_device_180m_bayesian_plus_fed_eps8") or []
    v04_fed64 = next((x for x in v04_fed_list if x.get("n_local_pins") == 64), {})
    v04_ft = v04.get("fungitastic_transfer_learning") or {}

    v05_sa = v05.get("study_a_uncertainty_and_active_learning") or {}
    v05_a1 = v05_sa.get("a1_architectural_viability_and_uncertainty_decomposition") or {}
    v05_tvd = v05_a1.get("total_variance_decomposition_S") or {}
    v05_comp_c = v05_a1.get("component_c_aleatoric_climate_ensemble") or {}
    v05_comp_d = v05_a1.get("component_d_cv_mc_dropout_fungitastic") or {}
    v05_a2_curves = (v05_sa.get("a2_active_learning_simulation") or {}).get("learning_curves") or {}
    v05_hyb_curve = v05_a2_curves.get("hybrid_uncertainty_diversity") or []
    v05_hyb_last = v05_hyb_curve[-1] if v05_hyb_curve else {}
    v05_sb = v05.get("study_b_memory_recall_synthetic_data") or {}
    v05_ver = v05_sb.get("verified_only_baseline_n25") or {}
    v05_ora = v05_sb.get("oracle_gps_upper_bound_n66") or {}

    def _clean_metrics(raw: Dict[str, Any]) -> Dict[str, Any]:
        return {k: v for k, v in raw.items() if v is not None}

    metrics_by_id: Dict[str, Dict[str, Any]] = {
        "boletaculo-v0.0": _clean_metrics({
            "coupled_auc": zs.get("coupled_auc"),
            "temp_year_auc": zs.get("temp_year_auc"),
            "temp_aut_auc": zs.get("temp_aut_auc"),
            "fn_rate_pct": zs.get("fn_rate_pct"),
        }),
        "boletaculo-v0.1": _clean_metrics({
            "coupled_auc": loyo.get("coupled_auc"),
            "temp_year_auc": loyo.get("temp_year_auc"),
            "temp_aut_auc": loyo.get("temp_aut_auc"),
            "fn_rate_pct": loyo.get("fn_rate_pct"),
        }),
        "boletaculo-v0.2": _clean_metrics({
            "spatial_150m_auc": abl_base.get("spatial_150m_auc"),
            "coupled_auc": abl_base.get("coupled_auc") or hyb_bm.get("coupled_auc"),
            "temp_year_auc": abl_base.get("temp_year_auc") or hyb_bm.get("temp_year_auc"),
            "temp_aut_auc": abl_base.get("temp_aut_auc") or hyb_bm.get("temp_aut_auc"),
            "fn_rate_pct": abl_base.get("fn_rate_pct") or hyb_bm.get("fn_rate_pct"),
            "gps_n64_coupled_auc": gps_bm.get("coupled_auc"),
        }),
        "boletaculo-v0.3": _clean_metrics({
            "corruption_roc_auc": corr_cls.get("roc_auc"),
            "corruption_brier": corr_cls.get("brier_score"),
            "quarantine_rate_corrupted_pct": corr_cls.get("quarantine_rate_corrupted_pct"),
            "false_quarantine_legitimate_pct": corr_cls.get("false_quarantine_legitimate_pct"),
            "accessibility_bias_roc_auc": crowd.get("accessibility_bias_roc_auc"),
        }),
        "boletaculo-v0.4": _clean_metrics({
            "coupled_auc": v04_clim.get("coupled_auc"),
            "temp_year_auc": v04_clim.get("temp_year_auc"),
            "temp_aut_auc": v04_clim.get("temp_aut_auc"),
            "fn_rate_pct": v04_clim.get("fn_rate_pct"),
            "fed_n64_spatial_auc": v04_fed64.get("spatial_unseen_auc"),
            "fed_n64_coupled_auc": v04_fed64.get("coupled_unseen_auc"),
            "fed_n64_fn_rate_pct": v04_fed64.get("fn_rate_pct"),
        }),
        "boletaculo-v0.5": _clean_metrics({
            "unvisited_sigma_total_wn3": (v05_tvd.get("unvisited_pixel_weathernext3") or {}).get("sigma_total_S"),
            "visited_sigma_total_wn3": (v05_tvd.get("visited_pixel_Neff_ge_1_weathernext3") or {}).get("sigma_total_S"),
            "aleatoric_sigma_reduction_wn3_pct": v05_comp_c.get("aleatoric_sigma_reduction_wn3_pct"),
            "al_n64_coupled_auc": v05_hyb_last.get("coupled_roc_auc"),
            "al_n64_fn_rate_pct": v05_hyb_last.get("fn_rate_pct"),
            "verified_only_coupled_auc": v05_ver.get("coupled_auc"),
            "oracle_coupled_auc": v05_ora.get("coupled_auc"),
        }),
        "fungitastic-convnext-cv": _clean_metrics({
            "num_params_millions": cv_bench.get("num_params_millions"),
            "num_classes": cv_bench.get("num_classes"),
            "weights_size_mb": cv_bench.get("weights_size_mb"),
            "cold_inference_ms": cv_bench.get("cold_inference_ms"),
            "warm_mean_ms": cv_bench.get("warm_mean_ms"),
            "zero_shot_acc_pct": (v04_ft.get("zero_shot_2829_classes") or {}).get("overall_acc_pct"),
            "l2_logreg_loocv_acc_pct": (v04_ft.get("l2_logreg_loocv") or {}).get("overall_acc_pct"),
            "mc_dropout_loocv_acc_pct": (v05_comp_d.get("loocv_classification") or {}).get("overall_acc_pct"),
            "toxic_rejection_pct": (v05_comp_d.get("loocv_classification") or {}).get("toxic_bitter_rejection_pct"),
        }),
        "boletaculo-vision-v1": _clean_metrics({
            "top1_acc_pct": bv1_test.get("top1_acc_pct"),
            "macro_f1_pct": bv1_test.get("macro_f1_pct"),
            "boletus_aereus_top1_pct": bv1_test.get("boletus_aereus_top1_pct"),
            "toxic_rejection_pct": bv1_test.get("toxic_rejection_pct"),
            "forgetting_delta_pct": bv1_forg.get("forgetting_delta_pct"),
            "mode": bv1_rep.get("mode"),
        }),
    }

    checkpoints: List[Dict[str, Any]] = []
    for spec in CHECKPOINT_SPECS:
        cp_metrics = metrics_by_id.get(spec["id"], {})
        artifact_exists = (d_dir / spec["artifact"]).exists()
        cp_status = spec["status"]
        if spec["id"] == "boletaculo-vision-v1" and artifact_exists and bv1_test:
            cp_status = "trained" if bv1_test.get("safety_gate_passed") else "safety_review"
        checkpoints.append({
            **spec,
            "status": cp_status,
            "metrics": cp_metrics,
            "artifact_present": artifact_exists,
        })

    config_dir = d_dir.parent / "config"
    dataset_specs = [
        ("Zonas Madrid (IGN MDT05 + MFE25 + LiDAR)", "Geoespacial", d_dir / "zones", "4 zonas activas · 50 m", "layers.npz + GeoTIFF"),
        ("Piloto Guadarrama-Lozoya", "Geoespacial", d_dir / "pilot_guadarrama", "Guadarrama / Rascafría", "Ráster legado 50 m"),
        ("Histórico AEMET 2010–2026", "Meteorología", d_dir / "weather_cache" / "aemet_historical", "4 estaciones IDEMA", "Series diarias 2010–2026"),
        ("Caché Live Open-Meteo / AEMET", "Meteorología", d_dir / "weather_cache", "Madrid + pronóstico +10d", "JSON diarios en caché"),
        ("Validación y Benchmarks", "Evaluación", val_dir, "2011–2026 LOYO + v0.4/v0.5", "GBIF N=182 / N=91 en zonas"),
        ("Taxonomía y Pesos CV", "Visión Artificial", d_dir / "models", "FungiTastic 2829 clases", "ConvNeXt-Base etiquetas"),
        ("Configuración de Zonas y Especies", "Configuración", config_dir, "4 zonas · 4 especies Boletus", "YAML estudio y fenología"),
    ]

    datasets: List[Dict[str, Any]] = []
    for name, category, path_obj, coverage, hint in dataset_specs:
        n_files, size_mb = _dir_stats(path_obj)
        try:
            rel_path = str(path_obj.relative_to(d_dir.parent))
        except ValueError:
            rel_path = str(path_obj)
        datasets.append({
            "name": name,
            "category": category,
            "path": rel_path,
            "files": n_files,
            "size_mb": size_mb,
            "coverage": coverage,
            "records_hint": hint,
        })

    val_jsons = list(val_dir.glob("*.json")) if val_dir.exists() else []
    metrics_summary = {
        "active_engine": "Boletáculo® v0.4",
        "research_engine": "Boletáculo® v0.5",
        "cv_model": cv_bench.get("repo_id") or "BVRA/convnext_base.in1k_ft_fungitastic_224",
        "n_checkpoints": len(checkpoints),
        "n_validation_files": len(val_jsons),
        "total_datasets_size_mb": round(sum(ds["size_mb"] for ds in datasets), 2),
        "production_coupled_auc": v04_clim.get("coupled_auc"),
        "production_temp_year_auc": v04_clim.get("temp_year_auc"),
        "production_fn_rate_pct": v04_clim.get("fn_rate_pct"),
        "v05_al_coupled_auc": v05_hyb_last.get("coupled_roc_auc"),
        "v05_oracle_coupled_auc": v05_ora.get("coupled_auc"),
        "cv_toxic_rejection_pct": (v05_comp_d.get("loocv_classification") or {}).get("toxic_bitter_rejection_pct"),
        "cv_zero_shot_acc_pct": (v04_ft.get("zero_shot_2829_classes") or {}).get("overall_acc_pct"),
        "gbif_in_4_zones": exp_rep.get("evaluated_in_4_zones"),
        "gbif_all_madrid": exp_rep.get("total_gbif_madrid_dedup"),
    }

    return {
        "checkpoints": checkpoints,
        "datasets": datasets,
        "metrics_summary": metrics_summary,
    }


def list_all_admin_findings(findings_store: Any) -> List[Dict[str, Any]]:
    """Every user's findings, with the exact spot: only for calculations. What the console shows goes through `_blur`."""
    rest = getattr(findings_store, "_rest", None)
    table = getattr(findings_store, "TABLE", None)
    columns = getattr(findings_store, "COLUMNS", None)
    to_dict = getattr(findings_store, "_to_dict", None)
    if rest is not None and table and columns and callable(to_dict):
        rows = rest.select_all(table, {"select": columns, "order": "finding_date.desc,num_id.desc"})
        return [to_dict(r) for r in rows]
    return list(findings_store.list_findings())


def _blur(finding: Dict[str, Any]) -> Dict[str, Any]:
    """A user's finding without what gives the spot away: no notes, no owner, and the place only to about 5 km."""
    return {
        **{k: finding.get(k) for k in ("id", "species", "found", "kg", "date")},
        "lon": round(round(float(finding["lon"]) / 0.06) * 0.06, 2),
        "lat": round(round(float(finding["lat"]) / 0.05) * 0.05, 2),
    }


def _coarse(value: float, step: int = 10) -> int:
    """Exact scores and minutes would point at one cell of the map as well as its coordinates do."""
    return int(round(float(value) / step)) * step


# ----------------------------------------------------------- users & pins KPIs
def build_users_and_pins(acc_store: Any, findings_store: Any, dev_store: DevPlatformStore) -> Dict[str, Any]:
    """Combine account payload, user findings, and curated internal pins."""
    findings = list_all_admin_findings(findings_store)
    acc_payload = acc_store.build_payload(findings)
    user = dict(acc_payload.get("user") or {})
    permits = list(acc_payload.get("permits") or [])
    reports = list(acc_payload.get("reports") or [])
    harvests = list(acc_payload.get("harvests") or [])
    internal_pins = dev_store.list_internal_pins()

    found_count = sum(1 for f in findings if bool(f.get("found")))
    empty_count = len(findings) - found_count
    harvests_total_kg = round(sum(float(h.get("kg") or 0.0) for h in harvests), 2)
    signed_in = bool(user.get("signed_in", False))
    registered_users = 1 if (signed_in or bool(user.get("email"))) else 0

    return {
        "kpis": {
            "registered_users": registered_users,
            "signed_in": signed_in,
            "user_pins_total": len(findings),
            "user_pins_found": found_count,
            "user_pins_empty": empty_count,
            "internal_pins_total": len(internal_pins),
            "permits_count": len(permits),
            "reports_count": len(reports),
            "harvests_count": len(harvests),
            "harvests_total_kg": harvests_total_kg,
            "waitlist_opted_in": bool(acc_payload.get("recolector_waitlist", False)),
        },
        "user": {
            "name": user.get("name", ""),
            "email": user.get("email", ""),
            "signed_in": signed_in,
            "plan": user.get("plan", ""),
            "favorite_zone": user.get("favorite_zone", ""),
            "favorite_species": user.get("favorite_species", ""),
            "avatar_url": user.get("avatar_url", ""),
            "recolector_waitlist": bool(acc_payload.get("recolector_waitlist", False)),
            "private_model": {k: v for k, v in (acc_payload.get("private_model") or {}).items() if k != "recent_pins"},
        },
        "user_pins": [_blur(f) for f in findings],
        "internal_pins": internal_pins,
    }


# ------------------------------------------------------------------- pin audit
def build_pin_audit(eng: Any, findings_store: Any, dev_store: DevPlatformStore) -> Dict[str, Any]:
    """Audit user findings with model inspection, Tobler walk time, and integrity classifier."""
    findings = list_all_admin_findings(findings_store)
    decisions = dev_store.get_pin_decisions()

    date_counts: Dict[str, int] = {}
    for f in findings:
        d_key = str(f.get("date") or "")[:10]
        date_counts[d_key] = date_counts.get(d_key, 0) + 1

    items: List[Dict[str, Any]] = []
    for f in findings:
        fid = int(f["id"])
        lon = float(f["lon"])
        lat = float(f["lat"])
        sp = str(f.get("species") or "edulis")
        f_date = str(f.get("date") or date.today().isoformat())[:10]
        found = bool(f.get("found", True))

        try:
            insp = eng.inspect_point(lon=lon, lat=lat, species=sp, target_date=f_date, use_live_weather=False)
        except Exception:
            insp = {"in_bounds": False}

        in_bounds = bool(insp.get("in_bounds", False))
        same_day_n = date_counts.get(f_date, 1)
        spam_burst = min(1.0, max(0.0, (same_day_n - 4) / 6.0)) if same_day_n > 4 else 0.0
        exif_risk = 0.28 if f.get("notes") else 0.45

        reasons: List[str] = []
        if not in_bounds:
            zone_id = str(insp.get("nearest_zone_id") or "outside")
            static_hab_pct = 0.0
            dyn_pct = 0.0
            final_pct = 0.0
            limiting_factor = "Fuera de zonas modeladas"
            legal_label = "Fuera de dominio"
            nearest_parking, _, walk_min = walking_time_from_nearest_parking(lon, lat)
            integrity = score_data_corruption_probability(
                static_habitat=0.0,
                dynamic_fruiting=0.0,
                exif_inconsistency=0.75,
                user_trust=0.40,
                consensus_divergence=0.70,
                spam_burst_score=spam_burst,
            )
            prob_pct = max(float(integrity["corruption_prob_pct"]), 50.0)
            out_of_confidence = True
            reasons.append("Coordenadas fuera de las zonas modeladas de Madrid")
        else:
            zone_id = str(insp.get("zone_id") or getattr(getattr(eng, "cfg", None), "zone_id", "guadarrama_lozoya"))
            scores = insp.get("scores") or {}
            terrain = insp.get("terrain") or {}
            legal = insp.get("legal") or {}
            static_hab_pct = float(scores.get("static_habitat_pct", 0.0))
            dyn_pct = float(scores.get("dynamic_fruiting_pct", 0.0))
            final_pct = float(scores.get("final_suitability_pct", 0.0))
            limiting_factor = str(scores.get("limiting_factor") or "")
            legal_label = str(legal.get("label") or "")

            slope_deg = float(terrain.get("slope_deg", 8.0))
            nearest_parking, _, walk_min = walking_time_from_nearest_parking(lon, lat, slope_deg=slope_deg)
            if insp.get("walk_min") is not None:
                nearest_parking, walk_min = "Carretera más cercana", float(insp["walk_min"])

            cons_div = 0.08 if final_pct >= 25.0 else (0.35 if found and final_pct < 12.0 else 0.15)
            integrity = score_data_corruption_probability(
                static_habitat=static_hab_pct / 100.0,
                dynamic_fruiting=dyn_pct / 100.0,
                exif_inconsistency=exif_risk,
                user_trust=0.65,
                consensus_divergence=cons_div,
                spam_burst_score=spam_burst,
            )
            prob_pct = float(integrity["corruption_prob_pct"])
            out_of_confidence = bool(prob_pct >= 50.0 or (found and static_hab_pct < 15.0))

            if static_hab_pct < 25.0:
                reasons.append(f"Hábitat estático bajo (unos {_coarse(static_hab_pct)} de 100)")
            if dyn_pct < 20.0:
                reasons.append(f"Fructificación dinámica desfavorable (unos {_coarse(dyn_pct)} de 100)")
            if legal.get("zone_id") == 0:
                reasons.append("Punto en zona de recolección prohibida")
            if walk_min < 15.0:
                reasons.append("Sesgo de accesibilidad cercano (menos de 15 min)")
            if not reasons:
                reasons.append("Hábitat, fenología y acceso coherentes con Boletáculo®")

        if prob_pct < 15.0:
            band = "confiable"
        elif prob_pct <= 45.0:
            band = "revision"
        else:
            band = "cuarentena"

        dec_rec = decisions.get(str(fid)) or {}
        items.append({
            **_blur(f),
            "finding_id": fid,
            "species": sp,
            "found": found,
            "date": f_date,
            "zone_id": zone_id,
            "in_bounds": in_bounds,
            "static_habitat_pct": _coarse(static_hab_pct),
            "dynamic_fruiting_pct": _coarse(dyn_pct),
            "final_suitability_pct": _coarse(final_pct),
            "limiting_factor": limiting_factor,
            "legal_label": legal_label,
            "nearest_parking": nearest_parking,
            "walk_min": _coarse(walk_min, 30),
            "corruption_prob_pct": _coarse(prob_pct, 5),
            "band": band,
            "reasons": reasons,
            "out_of_confidence": out_of_confidence,
            "decision": str(dec_rec.get("decision") or "pending"),
            "reviewer": str(dec_rec.get("reviewer") or ""),
            "review_note": str(dec_rec.get("note") or ""),
            "reviewed_at": str(dec_rec.get("reviewed_at") or ""),
        })

    summary = {
        "total": len(items),
        "reliable": sum(1 for x in items if x["band"] == "confiable"),
        "review": sum(1 for x in items if x["band"] == "revision"),
        "out_of_confidence": sum(1 for x in items if x["out_of_confidence"]),
        "approved": sum(1 for x in items if x["decision"] == "approved"),
        "quarantined": sum(1 for x in items if x["decision"] == "quarantined"),
    }
    return {"summary": summary, "items": items}


# ------------------------------------------------------------- active learning
def _zone_engines_map(eng: Any) -> Dict[str, Any]:
    engines = getattr(eng, "engines", None)
    if isinstance(engines, dict) and engines:
        return engines
    zid = getattr(getattr(eng, "cfg", None), "zone_id", "guadarrama_lozoya")
    return {str(zid): eng}


def build_active_learning(
    eng: Any,
    dev_store: DevPlatformStore,
    species: str = "edulis",
    target_date: Optional[str] = None,
) -> Dict[str, Any]:
    """Score 500 m blocks across modeled zones for hybrid uncertainty + diversity active learning."""
    if species not in eng.profiles:
        raise ValueError(f"Unknown species '{species}'.")
    clean_date = _validate_iso_date(target_date or date.today().isoformat(), "date")

    v05_path = dev_store.data_dir / "validation" / "boletaculo_v05_uncertainty.json"
    v05 = _load_json_safe(v05_path, {})
    sa = v05.get("study_a_uncertainty_and_active_learning") or {}
    a1 = sa.get("a1_architectural_viability_and_uncertainty_decomposition") or {}
    a2 = sa.get("a2_active_learning_simulation") or {}
    study_a = {
        "protocol": a2.get("protocol") or {},
        "learning_curves": a2.get("learning_curves") or {},
        "variance_decomposition": a1.get("total_variance_decomposition_S") or {},
        "sigma_reduction_spatial_pct": (a1.get("component_b_spatial_bayesian_local") or {}).get(
            "sigma_reduction_unvisited_to_repeated_pct"
        ),
        "aleatoric_reduction_wn3_pct": (a1.get("component_c_aleatoric_climate_ensemble") or {}).get(
            "aleatoric_sigma_reduction_wn3_pct"
        ),
    }

    pin_xy: List[Tuple[float, float]] = []
    for p in dev_store.list_internal_pins():  # the team's only: counting users' pins around each block would draw their spots
        try:
            px, py = wgs84_to_utm30n(float(p["lon"]), float(p["lat"]))
            pin_xy.append((float(px), float(py)))
        except (KeyError, TypeError, ValueError):
            continue

    candidates: List[Dict[str, Any]] = []
    zone_summary: List[Dict[str, Any]] = []

    for zid, zeng in _zone_engines_map(eng).items():
        res = zeng.evaluate(species=species, target_date=clean_date, scenario="autumn_bloom", use_live_weather=False)
        suit = res["final_suitability"]
        static_hab = res["static_habitat"]
        legal = zeng.legal_grid(clean_date)
        step = max(1, int(round(500.0 / zeng.grid.resolution_m)))

        zone_scores: List[float] = []
        zone_nearby = 0
        for r0 in range(0, zeng.grid.height - step + 1, step):
            for c0 in range(0, zeng.grid.width - step + 1, step):
                blk_l = legal[r0 : r0 + step, c0 : c0 + step]
                blk_st = static_hab[r0 : r0 + step, c0 : c0 + step]
                valid = (blk_l != 0) & (blk_st >= 0.30)
                if not np.any(valid):
                    continue

                s = float(np.mean(suit[r0 : r0 + step, c0 : c0 + step][valid]))
                st_mean = float(np.mean(blk_st[valid]))
                rc = r0 + step // 2
                cc = c0 + step // 2
                ux_arr, uy_arr = zeng.grid.rowcol_to_xy(np.array([float(rc)]), np.array([float(cc)]))
                ux_val, uy_val = float(ux_arr[0]), float(uy_arr[0])
                lon, lat = utm30n_to_wgs84(ux_val, uy_val)

                boundary_unc = 4.0 * s * (1.0 - s)
                n_pins = sum(1 for px, py in pin_xy if math.hypot(px - ux_val, py - uy_val) <= 1500.0)
                if n_pins > 0:
                    zone_nearby += 1
                sparsity = math.exp(-n_pins / 2.0)

                slope_deg = float(zeng.static["slope_deg"][rc, cc])
                nearest_parking, _, walk_min = walking_time_from_nearest_parking(
                    float(lon), float(lat), slope_deg=slope_deg
                )
                if "walk_min" in zeng.static:
                    nearest_parking, walk_min = "Carretera más cercana", float(zeng.static["walk_min"][rc, cc])
                acq_score = round(
                    min(100.0, 100.0 * (0.50 * boundary_unc + 0.35 * st_mean * sparsity + 0.15 * math.exp(-walk_min / 60.0))),
                    1,
                )
                zone_scores.append(acq_score)
                candidates.append({
                    "zone_id": zid,
                    "zone_name": zeng.cfg.name,
                    "lon": round(float(lon), 5),
                    "lat": round(float(lat), 5),
                    "elev_m": round(float(zeng.static["dem"][rc, cc]), 0),
                    "suitability_pct": round(s * 100.0, 1),
                    "static_habitat_pct": round(st_mean * 100.0, 1),
                    "boundary_uncertainty": round(boundary_unc, 3),
                    "nearby_pins": n_pins,
                    "sparsity": round(sparsity, 3),
                    "nearest_parking": nearest_parking,
                    "walk_min": round(float(walk_min), 1),
                    "acquisition_score": acq_score,
                })

        zone_summary.append({
            "zone_id": zid,
            "zone_name": zeng.cfg.name,
            "candidate_blocks": len(zone_scores),
            "blocks_with_nearby_pins": zone_nearby,
            "mean_acquisition_score": round(float(np.mean(zone_scores)), 1) if zone_scores else 0.0,
            "top_acquisition_score": round(max(zone_scores), 1) if zone_scores else 0.0,
        })

    candidates.sort(key=lambda item: (item["acquisition_score"], item["static_habitat_pct"]), reverse=True)
    targets: List[Dict[str, Any]] = []
    for idx, cand in enumerate(candidates[:16], start=1):
        targets.append({"rank": idx, **cand})

    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": t,
                "geometry": {"type": "Point", "coordinates": [t["lon"], t["lat"]]},
            }
            for t in targets
        ],
    }
    return {
        "species": species,
        "date": clean_date,
        "targets": targets,
        "geojson": geojson,
        "zone_summary": zone_summary,
        "study_a": study_a,
    }


# ------------------------------------------------------------ rainfall history
def _load_station_series(data_dir: Path, idema: str) -> Dict[str, Dict[str, Any]]:
    path = Path(data_dir) / "weather_cache" / "aemet_historical" / f"aemet_hist_{idema}_2010_2026.json"
    raw = _load_json_safe(path, {})
    return raw if isinstance(raw, dict) else {}


def build_rainfall_history(
    data_dir: Path,
    zone_id: str = "all",
    year: Optional[int] = None,
) -> Dict[str, Any]:
    """Aggregate AEMET 2010-2026 historical precipitation and temperature series."""
    clean_zone = str(zone_id or "all").strip()
    if clean_zone != "all" and clean_zone not in ZONE_AEMET_STATIONS:
        raise ValueError(f"Unknown zone '{clean_zone}'.")

    stations: List[Dict[str, Any]] = []
    loaded_by_zone: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for zid, meta in ZONE_AEMET_STATIONS.items():
        series = _load_station_series(data_dir, meta["idema"])
        loaded_by_zone[zid] = series
        dates_sorted = sorted(series.keys())
        stations.append({
            "zone_id": zid,
            "zone_name": meta["zone_name"],
            "idema": meta["idema"],
            "station_name": meta["name"],
            "file_present": len(series) > 0,
            "obs_days": len(series),
            "start_date": dates_sorted[0] if dates_sorted else None,
            "end_date": dates_sorted[-1] if dates_sorted else None,
        })

    selected_zids = list(ZONE_AEMET_STATIONS.keys()) if clean_zone == "all" else [clean_zone]
    daily_merged: Dict[str, Dict[str, List[float]]] = {}
    for zid in selected_zids:
        for d_str, rec in loaded_by_zone[zid].items():
            if not isinstance(rec, dict) or len(d_str) < 10:
                continue
            bucket = daily_merged.setdefault(d_str, {"precip": [], "temp": [], "wind": []})
            if rec.get("precip_mm") is not None:
                bucket["precip"].append(float(rec["precip_mm"]))
            if rec.get("temp_2m_c") is not None:
                bucket["temp"].append(float(rec["temp_2m_c"]))
            if rec.get("wind_kmh") is not None:
                bucket["wind"].append(float(rec["wind_kmh"]))

    daily_records: List[Dict[str, Any]] = []
    years_set = set()
    for d_str in sorted(daily_merged.keys()):
        try:
            y_int = int(d_str[:4])
            m_int = int(d_str[5:7])
        except ValueError:
            continue
        years_set.add(y_int)
        b = daily_merged[d_str]
        p_val = round(sum(b["precip"]) / len(b["precip"]), 2) if b["precip"] else 0.0
        t_val = round(sum(b["temp"]) / len(b["temp"]), 1) if b["temp"] else None
        w_val = round(sum(b["wind"]) / len(b["wind"]), 1) if b["wind"] else None
        daily_records.append({
            "date": d_str,
            "year": y_int,
            "month": m_int,
            "precip_mm": p_val,
            "temp_2m_c": t_val,
            "wind_kmh": w_val,
        })

    years_available = sorted(years_set)
    annual_series: List[Dict[str, Any]] = []
    month_year_totals: Dict[Tuple[int, int], float] = {}
    month_temps: Dict[int, List[float]] = {m: [] for m in range(1, 13)}

    by_year: Dict[int, List[Dict[str, Any]]] = {}
    for rec in daily_records:
        by_year.setdefault(rec["year"], []).append(rec)
        key_ym = (rec["year"], rec["month"])
        month_year_totals[key_ym] = month_year_totals.get(key_ym, 0.0) + rec["precip_mm"]
        if rec["temp_2m_c"] is not None:
            month_temps[rec["month"]].append(rec["temp_2m_c"])

    for y in years_available:
        rows = by_year[y]
        total_mm = round(sum(r["precip_mm"] for r in rows), 1)
        autumn_mm = round(sum(r["precip_mm"] for r in rows if r["month"] in (9, 10, 11)), 1)
        wet_days = sum(1 for r in rows if r["precip_mm"] >= 5.0)
        temps = [r["temp_2m_c"] for r in rows if r["temp_2m_c"] is not None]
        mean_t = round(sum(temps) / len(temps), 1) if temps else None
        annual_series.append({
            "year": y,
            "total_mm": total_mm,
            "autumn_mm": autumn_mm,
            "wet_days_5mm": wet_days,
            "mean_temp_c": mean_t,
            "obs_days": len(rows),
        })

    monthly_climatology: List[Dict[str, Any]] = []
    for m in range(1, 13):
        vals_m = [tot for (yy, mm), tot in month_year_totals.items() if mm == m]
        mean_mm = round(sum(vals_m) / len(vals_m), 1) if vals_m else 0.0
        t_m = month_temps[m]
        mean_t_m = round(sum(t_m) / len(t_m), 1) if t_m else None
        monthly_climatology.append({
            "month": m,
            "month_name": MONTH_SHORT_ES[m],
            "mean_mm": mean_mm,
            "mean_temp_c": mean_t_m,
        })

    if year is not None and year in years_available:
        selected_year: Optional[int] = year
    else:
        selected_year = years_available[-1] if years_available else None

    daily_series = [
        {
            "date": r["date"],
            "precip_mm": r["precip_mm"],
            "temp_2m_c": r["temp_2m_c"],
            "wind_kmh": r["wind_kmh"],
        }
        for r in daily_records
        if selected_year is not None and r["year"] == selected_year
    ]

    return {
        "stations": stations,
        "years_available": years_available,
        "annual_series": annual_series,
        "monthly_climatology": monthly_climatology,
        "selected_zone": clean_zone,
        "selected_year": selected_year,
        "daily_series": daily_series,
    }


def rainfall_history_to_csv(hist_data: Dict[str, Any]) -> str:
    """Serialize daily rainfall series to CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["date", "zone", "precip_mm", "temp_2m_c", "wind_kmh"])
    zone = hist_data.get("selected_zone", "all")
    for row in hist_data.get("daily_series") or []:
        writer.writerow([
            row.get("date", ""),
            zone,
            row.get("precip_mm", ""),
            row.get("temp_2m_c", ""),
            row.get("wind_kmh", ""),
        ])
    return buf.getvalue()


# ----------------------------------------------------------- DeepMind archive
def capture_deepmind_snapshot(
    eng: Any,
    dev_store: DevPlatformStore,
    zone_id: str = "guadarrama_lozoya",
    species: str = "edulis",
    model_name: str = "WeatherNext 3",
    base_date: Optional[str] = None,
    days: int = 10,
    use_live: bool = False,
    notes: str = "",
) -> Dict[str, Any]:
    """Capture a live/scenario forecast evolution snapshot + climatology baseline comparison."""
    clean_sp = str(species or "edulis").strip()
    if clean_sp not in eng.profiles:
        raise ValueError(f"Unknown species '{clean_sp}'.")
    clean_date = _validate_iso_date(base_date or date.today().isoformat(), "date")
    days_n = max(1, min(int(days), 14))
    engines = _zone_engines_map(eng)
    clean_zone = zone_id if zone_id in engines else next(iter(engines))
    zeng = engines[clean_zone]

    fc = zeng.forecast_evolution(
        species=clean_sp,
        base_date=clean_date,
        days=days_n,
        scenario="autumn_bloom",
        use_live_weather=bool(use_live),
    )
    fc_base = zeng.forecast_evolution(
        species=clean_sp,
        base_date=clean_date,
        days=days_n,
        scenario="climatology",
        use_live_weather=False,
    )
    wx = zeng.get_weather(
        clean_date,
        scenario="autumn_bloom",
        use_live_weather=bool(use_live),
        forecast_days=max(10, days_n),
    )
    temp_by_date = {d: round(float(t), 1) for d, t in zip(wx.dates, wx.temp_2m_c)}

    days_out: List[Dict[str, Any]] = []
    for item in fc.get("days") or []:
        p_mm = float(item.get("precip_mm") or 0.0)
        d_iso = str(item.get("date"))
        days_out.append({
            "date": d_iso,
            "precip_mm": round(p_mm, 1),
            "temp_2m_c": temp_by_date.get(d_iso, item.get("soil_temp_c")),
            "spread_mm": round(0.12 * p_mm + 0.4, 2),
            "suitability_pct": item.get("mean_suitability_pct"),
            "max_suitability_pct": item.get("max_suitability_pct"),
            "optimal_harvestable_ha": item.get("optimal_harvestable_ha"),
        })

    base_days = fc_base.get("days") or []
    cap_mean = round(sum(float(d.get("suitability_pct") or 0.0) for d in days_out) / max(len(days_out), 1), 1)
    base_mean = round(sum(float(d.get("mean_suitability_pct") or 0.0) for d in base_days) / max(len(base_days), 1), 1)
    cap_rain = round(sum(float(d.get("precip_mm") or 0.0) for d in days_out), 1)
    base_rain = round(sum(float(d.get("precip_mm") or 0.0) for d in base_days), 1)

    snapshot = {
        "mode": "capture",
        "model_name": str(model_name or "WeatherNext 3").strip() or "WeatherNext 3",
        "zone_id": clean_zone,
        "zone_name": zeng.cfg.name,
        "species": clean_sp,
        "init_date": clean_date,
        "weather_source": fc.get("weather_source", ""),
        "trend_label": fc.get("trend_label", ""),
        "notes": str(notes or "").strip(),
        "days": days_out,
        "baseline_comparison": {
            "baseline_source": "climatology_aemet",
            "capture_mean_suitability_pct": cap_mean,
            "baseline_mean_suitability_pct": base_mean,
            "delta_suitability_pts": round(cap_mean - base_mean, 1),
            "capture_total_precip_mm": cap_rain,
            "baseline_total_precip_mm": base_rain,
        },
    }
    return dev_store.add_deepmind_snapshot(snapshot)


def create_manual_deepmind_snapshot(
    dev_store: DevPlatformStore,
    model_name: str,
    zone_id: str,
    species: str,
    init_date: str,
    days: List[Dict[str, Any]],
    notes: str = "",
) -> Dict[str, Any]:
    """Validate and archive a manually entered DeepMind forecast snapshot."""
    clean_sp = str(species or "edulis").strip()
    if clean_sp not in VALID_SPECIES:
        raise ValueError(f"Unknown species '{clean_sp}'.")
    clean_zone = str(zone_id or VALID_ZONES[0]).strip()
    if clean_zone not in VALID_ZONES:
        raise ValueError(f"Unknown zone '{clean_zone}'.")
    clean_init = _validate_iso_date(init_date, "init_date")
    if not isinstance(days, list) or not days:
        raise ValueError("El campo 'days' debe ser una lista no vacía.")

    clean_days: List[Dict[str, Any]] = []
    for idx, row in enumerate(days, start=1):
        if not isinstance(row, dict):
            raise ValueError(f"Día #{idx} inválido.")
        d_iso = _validate_iso_date(row.get("date"), f"days[{idx}].date")
        p_mm = _optional_float(row.get("precip_mm"), "precip_mm", 0.0, 500.0)
        t_c = _optional_float(row.get("temp_2m_c"), "temp_2m_c", -30.0, 50.0)
        spread = _optional_float(row.get("spread_mm"), "spread_mm", 0.0, 200.0)
        suit = _optional_float(row.get("suitability_pct"), "suitability_pct", 0.0, 100.0)
        clean_days.append({
            "date": d_iso,
            "precip_mm": 0.0 if p_mm is None else round(p_mm, 1),
            "temp_2m_c": t_c,
            "spread_mm": spread,
            "suitability_pct": suit,
        })

    snapshot = {
        "mode": "manual",
        "model_name": str(model_name or "WeatherNext 3").strip() or "WeatherNext 3",
        "zone_id": clean_zone,
        "zone_name": (ZONE_AEMET_STATIONS.get(clean_zone) or {}).get("zone_name", clean_zone),
        "species": clean_sp,
        "init_date": clean_init,
        "weather_source": "manual-deepmind",
        "notes": str(notes or "").strip(),
        "days": clean_days,
    }
    return dev_store.add_deepmind_snapshot(snapshot)


def build_deepmind_forecasts_payload(dev_store: DevPlatformStore) -> Dict[str, Any]:
    """List archived snapshots enriched with observed AEMET precip/temp deltas when available."""
    snaps = dev_store.list_deepmind_forecasts()
    station_cache: Dict[str, Dict[str, Dict[str, Any]]] = {}

    enriched: List[Dict[str, Any]] = []
    for snap in snaps:
        zid = str(snap.get("zone_id") or "guadarrama_lozoya")
        idema = (ZONE_AEMET_STATIONS.get(zid) or {}).get("idema")
        if idema and idema not in station_cache:
            station_cache[idema] = _load_station_series(dev_store.data_dir, idema)
        obs_map = station_cache.get(idema or "", {})

        days_enriched: List[Dict[str, Any]] = []
        for row in snap.get("days") or []:
            d_copy = dict(row)
            d_iso = str(row.get("date") or "")[:10]
            obs = obs_map.get(d_iso)
            if isinstance(obs, dict):
                obs_p = obs.get("precip_mm")
                obs_t = obs.get("temp_2m_c")
                d_copy["obs_precip_mm"] = round(float(obs_p), 1) if obs_p is not None else None
                d_copy["obs_temp_2m_c"] = round(float(obs_t), 1) if obs_t is not None else None
                if obs_p is not None and row.get("precip_mm") is not None:
                    d_copy["precip_delta_mm"] = round(float(row["precip_mm"]) - float(obs_p), 1)
                if obs_t is not None and row.get("temp_2m_c") is not None:
                    d_copy["temp_delta_c"] = round(float(row["temp_2m_c"]) - float(obs_t), 1)
            days_enriched.append(d_copy)

        s_copy = dict(snap)
        s_copy["days"] = days_enriched
        enriched.append(s_copy)

    val_dir = dev_store.data_dir / "validation"
    v04 = _load_json_safe(val_dir / "boletaculo_v04_studies.json", {})
    v05 = _load_json_safe(val_dir / "boletaculo_v05_uncertainty.json", {})
    v05_c = (
        (v05.get("study_a_uncertainty_and_active_learning") or {})
        .get("a1_architectural_viability_and_uncertainty_decomposition") or {}
    ).get("component_c_aleatoric_climate_ensemble") or {}
    clim = v04.get("climate_sensitivity") or {}

    return {
        "snapshots": enriched,
        "count": len(enriched),
        "climate_comparison": {
            "aemet_baseline": clim.get("aemet_baseline") or {},
            "era5_no_aemet_fusion": clim.get("era5_no_aemet_fusion") or {},
            "weathernext3_vs_ecmwf": v05_c.get("regimes") or {},
            "aleatoric_sigma_reduction_wn3_pct": v05_c.get("aleatoric_sigma_reduction_wn3_pct"),
            "aleatoric_variance_reduction_wn3_pct": v05_c.get("aleatoric_variance_reduction_wn3_pct"),
        },
    }
