"""Editorial A4 PDF report generator for historical mushroom-site reliability audits."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
import io
import math
from pathlib import Path
import threading
from typing import Any, Dict, List, Optional, Tuple
import urllib.request
import warnings

import matplotlib

matplotlib.use("Agg")
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.ft2font import FT2Font
from matplotlib.patches import Ellipse, FancyBboxPatch, Rectangle
import numpy as np
from PIL import Image

from ..config import DATA_DIR
from ..geo.crs import utm30n_to_wgs84, wgs84_to_utm30n
from ..geo.io import load_raster_stack
from ..model import crowding

# =============================================================================
# Brand Palette & Typography (Matches Boletaria Editorial Papers & Business Plan)
# =============================================================================
BG = "#FAF9F5"
WARM = "#F3EFE5"
CARD = "#FFFFFF"
BORDER = "#DDD6C7"
RULE = "#CFC7B6"
INK = "#191918"
SOFT = "#3B3934"
MUTED = "#746F65"
TERRACOTTA = "#C96442"
MOSS = "#3B5B46"
OCEAN = "#3C6E8F"
OCHRE = "#C48A34"
CRIMSON = "#A64438"
SAND = "#E6D8BE"
BOLETUS_BROWN = "#5C3A21"

SERIF_REG = "Iowan Old Style"
SERIF_STYLED = "Georgia"
SANS_REG = "Helvetica Neue"
SANS_BOLD = "Avenir Next"
SANS_ITALIC = "Arial"

matplotlib.rcParams.update({
    "font.family": "serif",
    "font.serif": [SERIF_REG, SERIF_STYLED, "Times New Roman"],
    "font.sans-serif": [SANS_REG, SANS_BOLD, "Arial"],
    "mathtext.fontset": "stix",
    "axes.edgecolor": RULE,
    "axes.linewidth": 0.7,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})

A4_W, A4_H = 8.27, 11.69
_PDF_LOCK = threading.Lock()
_FONT_CACHE_LOCK = threading.Lock()
_FONT_FACE_CACHE: Dict[Tuple[str, str, str], Tuple[FT2Font, Dict[str, float]]] = {}
_TEXT_WIDTH_CACHE: Dict[Tuple[str, float, str, str, str], float] = {}
SAT_CACHE_DIR = DATA_DIR / "tile_cache" / "sat"
ESRI_SAT_URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"

MONTH_LABELS_ES: Dict[int, str] = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}

MONTH_SHORT_ES: Dict[int, str] = {
    1: "Ene",
    2: "Feb",
    3: "Mar",
    4: "Abr",
    5: "May",
    6: "Jun",
    7: "Jul",
    8: "Ago",
    9: "Sep",
    10: "Oct",
    11: "Nov",
    12: "Dic",
}

TIME_SLOT_CONFIG: Dict[str, Dict[str, Any]] = {
    "manana": {"label": "Mañana", "hour_solar": 9.5, "approx": "~09:30"},
    "mediodia": {"label": "Mediodía", "hour_solar": 13.5, "approx": "~13:30"},
    "tarde": {"label": "Tarde", "hour_solar": 17.5, "approx": "~17:30"},
    "noche": {"label": "Noche", "hour_solar": 21.5, "approx": "~21:30"},
}

SCENARIO_LABELS_ES = {
    "autumn_bloom": "Otoño óptimo (lluvias +14 d)",
    "early_warm_storm": "Tormenta fin de verano",
    "dry_windy": "Sequía + viento norte",
    "late_frost": "Helada tardía noviembre",
    "live": "Tiempo real (AEMET + Open-Meteo)",
}

FACTOR_ORDER = [
    "Huésped vegetal",
    "Altitud",
    "Pendiente",
    "Cobertura dosel (FCC)",
    "pH suelo",
    "Humedad edáfica",
    "Temperatura suelo",
    "Lluvia acumulada (25 días)",
    "Choque térmico",
    "Estacionalidad",
    "Últimos tres meses",
    "Lluvia de las últimas semanas",  # níscalo and seta de cardo use these two instead of the four weather factors above
    "Temperatura de las últimas semanas",
]

FACTOR_SHORT = {
    "Huésped vegetal": "Huésped",
    "Altitud": "Altitud",
    "Pendiente": "Pendiente",
    "Cobertura dosel (FCC)": "Dosel FCC",
    "pH suelo": "pH suelo",
    "Humedad edáfica": "Hum. suelo",
    "Temperatura suelo": "T. suelo",
    "Lluvia acumulada (25 días)": "Lluvia 25d",
    "Choque térmico": "Choque T.",
    "Estacionalidad": "Época",
    "Últimos tres meses": "3 meses",
    "Lluvia de las últimas semanas": "Lluvia sem.",
    "Temperatura de las últimas semanas": "Temp. sem.",
}

METRICS_LEGEND_ITEMS: List[Tuple[str, str]] = [
    (
        "1. Concordancia y Dictámenes (ALTA / MEDIA / BAJA)",
        "Porcentaje de setales en zona con idoneidad >= 50 % en otoño óptimo (150 m). "
        "ALTA (>= 65 %) valida concordancia física robusta; MEDIA (35-64 %) indica borde ecológico; BAJA (< 35 %) señala limitante severo o coordenada desplazada.",
    ),
    (
        "2. Hábitat Estático (H)",
        "Aptitud estructural permanente del monte basada en huésped arbóreo (MFE25), piso altitudinal, pH y textura edáfica, "
        "índice TWI y cobertura de copas (FCC). No cambia con la meteorología diaria.",
    ),
    (
        "3. Otoño Óptimo (radio 150 m)",
        "Idoneidad máxima dentro de una ventana 3x3 píxeles (150 m) bajo condiciones otoñales favorables (18 oct). "
        "Compensa la imprecisión habitual del GPS bajo arbolado denso frente al píxel puntual exacto.",
    ),
    (
        "4. Climatología Histórica del Mes y Franja Horaria / Noche",
        "El motor infiere automáticamente temperatura del suelo, humedad, viento y lluvia desde la serie histórica AEMET (2010-2026) "
        "del mes estimado de cada hallazgo (sin escenarios manuales). En Noche (~21:30) la insolación figura como 0 % · Noche (sin sol directo).",
    ),
    (
        "5. Índice Topográfico de Humedad (TWI)",
        "Estima la convergencia de humedad por pendiente y área drenante sobre MDT05. Valores altos (> 7) identifican vaguadas "
        "frescas y concavidades que retienen agua tras la lluvia.",
    ),
    (
        "6. Cobertura del Dosel Arbóreo (FCC)",
        "Fracción de cabida cubierta (%) por copas forestales. Un dosel intermedio-alto protege el mantillo frente a la "
        "evaporación del viento, aunque copas muy densas interceptan la lluvia ligera.",
    ),
    (
        "7. Lluvia Acumulada (25 días) y Pulso +10..20 d",
        "Acumulación exponencial ponderada de precipitación en los 25 días previos y volumen caído en la ventana +10..20 días "
        "previa, clave junto al enfriamiento suave para disparar el choque térmico.",
    ),
    (
        "8. Afluencia (estimación)",
        "Gente buscando setas que cabe esperar (baja, media o alta) según el mes, el día y los minutos a pie desde la carretera más "
        "cercana. Calibrada con 1.241 visitas de observadores; no cuenta personas y no está descontada del potencial.",
    ),
]


def _walk_txt(minutes: Optional[float]) -> str:
    return "s/d" if minutes is None else "+4 h" if minutes >= 240 else f"{minutes:.0f} min"


def _serif_family(weight: str = "normal", style: str = "normal") -> str:
    if weight in ("normal", "regular") and style == "normal":
        return SERIF_REG
    return SERIF_STYLED


def _sans_family(weight: str = "normal", style: str = "normal") -> str:
    if style == "italic":
        return SANS_ITALIC
    if weight in ("bold", "semibold", "heavy"):
        return SANS_BOLD
    return SANS_REG


def _fmt_es(val: float, decimals: int = 1) -> str:
    return f"{val:.{decimals}f}".replace(".", ",")


def _get_font_face(family: str, weight: str, style: str) -> Tuple[FT2Font, Dict[str, float]]:
    key = (family, weight, style)
    with _FONT_CACHE_LOCK:
        entry = _FONT_FACE_CACHE.get(key)
        if entry is not None:
            return entry
        fpath = findfont(FontProperties(family=family, weight=weight, style=style))
        ft = FT2Font(fpath)
        ft.set_size(100.0, 72.0)

        def _raw(s: str) -> float:
            ft.clear()
            ft.set_text(s, 0.0)
            return float(ft.get_width_height()[0]) / 64.0

        sp = max(_raw("a b") - _raw("a") - _raw("b"), 25.0)
        entry = (ft, {" ": sp})
        _FONT_FACE_CACHE[key] = entry
        return entry


def _measure_pt(text: str, family: str, fontsize: float, weight: str, style: str) -> float:
    if not text:
        return 0.0
    key = (family, round(fontsize, 2), weight, style, text)
    cached = _TEXT_WIDTH_CACHE.get(key)
    if cached is not None:
        return cached
    ft, cmap = _get_font_face(family, weight, style)
    total = 0.0
    for ch in text:
        cw = cmap.get(ch)
        if cw is None:
            ft.clear()
            ft.set_text(ch, 0.0)
            cw = float(ft.get_width_height()[0]) / 64.0
            cmap[ch] = cw
        total += cw
    w = total * (fontsize / 100.0)
    if len(_TEXT_WIDTH_CACHE) > 4096:
        _TEXT_WIDTH_CACHE.clear()
    _TEXT_WIDTH_CACHE[key] = w
    return w


def _wrap_paragraph_pt(text: str, max_pt: float, family: str, fontsize: float, weight: str, style: str) -> List[str]:
    words = text.split()
    if not words:
        return [""]
    lines: List[str] = []
    cur = words[0]
    for w in words[1:]:
        cand = f"{cur} {w}"
        if _measure_pt(cand, family, fontsize, weight, style) <= max_pt:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def _draw_wrapped(
    ax,
    x: float,
    y: float,
    text: str,
    max_width: float,
    fontsize: float = 8.0,
    color: str = SOFT,
    linespacing: float = 1.32,
    weight: str = "normal",
    style: str = "normal",
    para_gap: float = 0.004,
    is_sans: bool = False,
) -> float:
    family = _sans_family(weight, style) if is_sans else _serif_family(weight, style)
    max_pt = max_width * (A4_W * 72.0) * 0.99
    blocks = text.split("\n")
    line_h = (fontsize * linespacing * 1.04) / (A4_H * 72.0)
    cur_y = y
    for b_idx, blk in enumerate(blocks):
        lines = _wrap_paragraph_pt(blk, max_pt, family, fontsize, weight, style) if blk.strip() else [""]
        ax.text(
            x, cur_y, "\n".join(lines),
            fontfamily=family, fontsize=fontsize, color=color,
            linespacing=linespacing, fontweight=weight, fontstyle=style,
            va="top", ha="left",
        )
        cur_y -= len(lines) * line_h
        if b_idx < len(blocks) - 1:
            cur_y -= para_gap
    return cur_y


def _new_page() -> Tuple[Figure, Any]:
    fig = Figure(figsize=(A4_W, A4_H), dpi=150, facecolor=BG)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1], facecolor=BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.add_patch(Rectangle((0.035, 0.030), 0.930, 0.940, fill=False, edgecolor="#E8E2D5", linewidth=0.7))
    return fig, ax


def _draw_card(ax, x: float, y_bottom: float, w: float, h: float, facecolor: str = CARD, edgecolor: str = BORDER, lw: float = 0.8, radius: float = 0.010):
    patch = FancyBboxPatch(
        (x, y_bottom), w, h,
        boxstyle=f"round,pad=0.0,rounding_size={radius}",
        facecolor=facecolor, edgecolor=edgecolor, linewidth=lw,
    )
    ax.add_patch(patch)
    return patch


def _draw_wordmark(fig: Figure, ax, x: float, y_baseline: float, fontsize: float = 24.0) -> Tuple[float, float]:
    pref_w = _measure_pt("Boletar", SERIF_REG, fontsize, "normal", "normal") / (A4_W * 72.0)
    ax.text(x, y_baseline, "Boletar", fontfamily=SERIF_REG, fontsize=fontsize, color=INK, va="baseline", ha="left")
    x_suf = x + pref_w
    t_suf = ax.text(x_suf, y_baseline, "\u0131a", fontfamily=SERIF_STYLED, fontsize=fontsize, fontweight="bold", fontstyle="italic", color=INK, va="baseline", ha="left")
    t_i = ax.text(x_suf, y_baseline, "\u0131", fontfamily=SERIF_STYLED, fontsize=fontsize, fontweight="bold", fontstyle="italic", color=INK, alpha=0.0, va="baseline", ha="left")
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    bb_i = t_i.get_window_extent(renderer).transformed(ax.transData.inverted())
    bb_suf = t_suf.get_window_extent(renderer).transformed(ax.transData.inverted())
    t_i.remove()

    w_i = bb_i.x1 - bb_i.x0
    cx = bb_i.x0 + w_i * 0.85
    aspect = (A4_W / 1.0) / (A4_H / 1.0)
    dot_rx = w_i * 0.180
    dot_ry = dot_rx * aspect
    dot_cy = bb_i.y1 + dot_ry * 1.15
    ax.add_patch(Ellipse((cx, dot_cy), width=2.0 * dot_rx, height=2.0 * dot_ry, facecolor=BOLETUS_BROWN, edgecolor="none", zorder=12))
    return float(bb_suf.x1), float(bb_suf.y1)


def _draw_tiny_mushroom_vignette(ax, cx: float, cy: float, scale: float = 0.85):
    t = np.linspace(0, np.pi, 50)
    x_cap = cx + 0.022 * scale * np.cos(t)
    y_cap = cy + 0.013 * scale * np.sin(t)
    ax.fill(x_cap, y_cap, color=BOLETUS_BROWN, alpha=0.28)
    ax.plot(x_cap, y_cap, color=INK, lw=1.1)
    ax.plot([cx - 0.022 * scale, cx + 0.022 * scale], [cy, cy], color=INK, lw=1.0)
    sx = [cx - 0.008 * scale, cx - 0.011 * scale, cx - 0.006 * scale, cx + 0.006 * scale, cx + 0.011 * scale, cx + 0.008 * scale]
    sy = [cy, cy - 0.011 * scale, cy - 0.017 * scale, cy - 0.017 * scale, cy - 0.011 * scale, cy]
    ax.fill(sx, sy, color=SAND, alpha=0.70)
    ax.plot(sx, sy, color=INK, lw=1.1)


def _draw_running_chrome(ax, page_num: int, total_pages: int, section_label: str):
    ax.text(0.068, 0.948, "BOLETARIA  ·  AUDITORÍA DE SETALES", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=INK, va="center")
    ax.text(0.932, 0.948, section_label.upper(), fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=TERRACOTTA, ha="right", va="center")
    ax.plot([0.068, 0.932], [0.936, 0.936], color=RULE, linewidth=0.6)

    ax.plot([0.068, 0.932], [0.056, 0.056], color=RULE, linewidth=0.6)
    ax.text(0.068, 0.043, "Boletaria", fontfamily=_sans_family(), fontsize=6.9, color=MUTED, va="center")
    ax.text(0.932, 0.043, f"Página {page_num} de {total_pages}", fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=SOFT, ha="right", va="center")


def _select_zone_engine(eng: Any, lon: float, lat: float) -> Tuple[Optional[str], Optional[Any]]:
    sub_engines = getattr(eng, "engines", None)
    if not sub_engines:
        return getattr(eng.cfg, "zone_id", "guadarrama_lozoya"), eng
    ux, uy = wgs84_to_utm30n(lon, lat)
    for zid, z_eng in sub_engines.items():
        rf, cf = z_eng.grid.xy_to_rowcol(float(ux), float(uy))
        ri, ci = int(np.rint(rf)), int(np.rint(cf))
        if 0 <= ri < z_eng.grid.height and 0 <= ci < z_eng.grid.width:
            return zid, z_eng
    return None, None


def _verdict_style(verdict: str) -> Tuple[str, str]:
    if verdict == "ALTA":
        return MOSS, "ALTA CONCORDANCIA"
    if verdict == "MEDIA":
        return OCHRE, "CONCORDANCIA MEDIA"
    if verdict == "BAJA":
        return CRIMSON, "BAJA CONCORDANCIA"
    return MUTED, "FUERA DE ZONA"


def _parse_month(raw_month: Any, fallback: int) -> int:
    if raw_month is None or raw_month == "":
        return fallback
    try:
        m = int(raw_month)
        if 1 <= m <= 12:
            return m
    except (TypeError, ValueError):
        pass
    return fallback


def _resolve_time_slot(raw_slot: Any, fallback: str = "mediodia") -> str:
    if isinstance(raw_slot, str):
        key = raw_slot.strip().lower()
        if key in TIME_SLOT_CONFIG:
            return key
    return fallback if fallback in TIME_SLOT_CONFIG else "mediodia"


def evaluate_audit_points(
    eng: Any,
    points: List[Dict[str, Any]],
    species: str = "edulis",
    target_date: Optional[str] = None,
    scenario: str = "autumn_bloom",
    hour_solar: float = 13.0,
    use_live_weather: bool = False,
    default_month: Optional[int] = None,
    default_time_slot: str = "mediodia",
) -> Dict[str, Any]:
    """Evaluate a list of historical finding coordinates for reliability reporting."""
    raw_date = (target_date or date.today().isoformat())[:10]
    if species not in eng.profiles:
        raise ValueError(f"Unknown species '{species}'.")

    date_month = 10
    if len(raw_date) >= 7:
        date_month = _parse_month(raw_date[5:7], 10)
    base_month = _parse_month(default_month, date_month)
    base_slot = _resolve_time_slot(default_time_slot, "mediodia")
    base_hour = float(TIME_SLOT_CONFIG[base_slot]["hour_solar"]) if default_time_slot else float(hour_solar)

    species_name = eng.profiles[species]["scientific_name"]
    scen_label = "Climatología histórica AEMET por mes (2010–2026)"

    evaluated: List[Dict[str, Any]] = []
    zones_meta: Dict[str, Dict[str, Any]] = {}

    for idx, pt in enumerate(points, start=1):
        lon = float(pt["lon"])
        lat = float(pt["lat"])
        label = str(pt.get("label") or f"Setal P{idx}").strip()

        pt_month = _parse_month(pt.get("month"), base_month)
        pt_slot = _resolve_time_slot(pt.get("time_slot"), base_slot)
        pt_hour = float(TIME_SLOT_CONFIG[pt_slot]["hour_solar"])
        is_night = pt_slot == "noche"
        pt_date = f"2026-{pt_month:02d}-15"

        cur = eng.inspect_point(
            lon=lon,
            lat=lat,
            species=species,
            target_date=pt_date,
            scenario="climatology",
            hour_solar=pt_hour,
            use_live_weather=False,
        )

        common_time_meta = {
            "month": pt_month,
            "month_label": MONTH_LABELS_ES[pt_month],
            "month_short": MONTH_SHORT_ES[pt_month],
            "time_slot": pt_slot,
            "time_slot_label": TIME_SLOT_CONFIG[pt_slot]["label"],
            "time_slot_approx": TIME_SLOT_CONFIG[pt_slot]["approx"],
            "hour_solar": pt_hour,
            "is_night": is_night,
            "eval_date": pt_date,
        }

        if not cur.get("in_bounds"):
            evaluated.append({
                "id": f"P{idx}",
                "label": label,
                "in_bounds": False,
                "lon": round(lon, 5),
                "lat": round(lat, 5),
                "nearest_zone": cur.get("nearest_zone", "Sierra de Guadarrama"),
                "distance_km": cur.get("distance_km", 0.0),
                "verdict": "FUERA",
                **common_time_meta,
            })
            continue

        zid, z_eng = _select_zone_engine(eng, lon, lat)
        if zid and z_eng is not None and zid not in zones_meta:
            zones_meta[zid] = {
                "zone_id": zid,
                "zone_name": cur.get("zone_name") or z_eng.cfg.name,
                "short_zone": getattr(z_eng.cfg, "short_name", z_eng.cfg.name),
                "pilot_dir": str(z_eng.pilot_dir),
            }

        cur_date_str = str(cur.get("date") or "2026-10-18")
        cur_year = cur_date_str[:4] if len(cur_date_str) >= 4 and cur_date_str[:4].isdigit() else "2026"
        cur_month = int(cur_date_str[5:7]) if len(cur_date_str) >= 7 and cur_date_str[5:7].isdigit() else 10
        ref_bloom_date = f"{cur_year}-04-18" if (species == "cardo" and 3 <= cur_month <= 6) else f"{cur_year}-10-18"

        autumn_opt = z_eng.inspect_point(
            lon=lon,
            lat=lat,
            species=species,
            target_date=ref_bloom_date,
            scenario="autumn_bloom",
            hour_solar=pt_hour,
            use_live_weather=False,
        )
        # 150 m (3x3 pixel window) neighborhood max in optimal season to absorb GPS jitter
        ux, uy = wgs84_to_utm30n(lon, lat)
        rf, cf = z_eng.grid.xy_to_rowcol(float(ux), float(uy))
        ri = int(np.clip(np.rint(rf), 0, z_eng.grid.height - 1))
        ci = int(np.clip(np.rint(cf), 0, z_eng.grid.width - 1))
        r0, r1 = max(0, ri - 1), min(z_eng.grid.height, ri + 2)
        c0, c1 = max(0, ci - 1), min(z_eng.grid.width, ci + 2)

        aut_eval = z_eng.evaluate(species, ref_bloom_date, "autumn_bloom", False)
        autumn_150m_pct = round(float(np.max(aut_eval["final_suitability"][r0:r1, c0:c1])) * 100.0, 1)
        habitat_150m_pct = round(float(np.max(aut_eval["static_habitat"][r0:r1, c0:c1])) * 100.0, 1)

        slope_deg = float(cur["terrain"]["slope_deg"])
        month = int(str(cur["date"])[5:7])
        walk_grid = z_eng.static.get("walk_min")
        walk_min = float(walk_grid[ri, ci]) if walk_grid is not None else None
        # Same rule as the app: nothing about crowds where nobody should go
        crowd = {"weekend": "no procede", "weekday": "no procede"} if cur["legal"]["zone_id"] == 0 or cur.get("fire") else {}
        if walk_min is not None and not crowd:
            base = crowding.MONTH_FACTOR[month]
            crowd = {day: crowding.LEVELS[int(crowding.level_grid(walk_min, base * k))]
                     for day, k in (("weekend", crowding.NON_WORKING_FACTOR), ("weekday", 1.0))}

        # Reliability concordance scored on optimal autumn within 150 m GPS tolerance
        if autumn_150m_pct >= 65.0:
            verdict = "ALTA"
        elif autumn_150m_pct >= 35.0:
            verdict = "MEDIA"
        else:
            verdict = "BAJA"

        terrain_data = dict(cur["terrain"])
        if is_night:
            terrain_data["instant_sun_illum"] = 0.0

        evaluated.append({
            "id": f"P{idx}",
            "label": label,
            "in_bounds": True,
            "zone_id": zid,
            "zone_name": cur.get("zone_name") or z_eng.cfg.name,
            "short_zone": getattr(z_eng.cfg, "short_name", z_eng.cfg.name),
            "lon": cur["lon"],
            "lat": cur["lat"],
            "verdict": verdict,
            "current_suitability_pct": cur["scores"]["final_suitability_pct"],
            "static_habitat_pct": cur["scores"]["static_habitat_pct"],
            "dynamic_fruiting_pct": cur["scores"]["dynamic_fruiting_pct"],
            "autumn_exact_pct": autumn_opt["scores"]["final_suitability_pct"],
            "autumn_150m_pct": autumn_150m_pct,
            "habitat_150m_pct": habitat_150m_pct,
            "limiting_factor": cur["scores"]["limiting_factor"],
            "breakdown_pct": cur["scores"]["breakdown_pct"],
            "autumn_limiting_factor": autumn_opt["scores"]["limiting_factor"],
            "autumn_breakdown_pct": autumn_opt["scores"]["breakdown_pct"],
            "terrain": terrain_data,
            "ecology": cur["ecology"],
            "microclimate": cur["microclimate"],
            "legal": cur["legal"],
            "weather_source": cur["weather_source"],
            "access": {
                "walk_min": walk_min,
                "crowd_weekend": crowd.get("weekend", "sin dato"),
                "crowd_weekday": crowd.get("weekday", "sin dato"),
            },
            **common_time_meta,
        })

    in_pts = [p for p in evaluated if p["in_bounds"]]
    n_in = len(in_pts)
    n_concordant = sum(1 for p in in_pts if p["autumn_150m_pct"] >= 50.0)
    mean_factor_pct = {}
    for fk in FACTOR_ORDER:
        vals = [p["breakdown_pct"][fk] for p in in_pts if fk in p["breakdown_pct"]]
        if vals or (not n_in and fk in FACTOR_ORDER[:10]):
            mean_factor_pct[fk] = round(float(np.mean(vals)), 1) if vals else 0.0

    summary = {
        "n_total": len(evaluated),
        "n_in_bounds": n_in,
        "n_out_of_bounds": len(evaluated) - n_in,
        "concordance_pct": round((n_concordant / n_in) * 100.0, 1) if n_in else 0.0,
        "n_high": sum(1 for p in in_pts if p["verdict"] == "ALTA"),
        "n_medium": sum(1 for p in in_pts if p["verdict"] == "MEDIA"),
        "n_low": sum(1 for p in in_pts if p["verdict"] == "BAJA"),
        "mean_habitat_pct": round(float(np.mean([p["static_habitat_pct"] for p in in_pts])), 1) if n_in else 0.0,
        "mean_autumn_150m_pct": round(float(np.mean([p["autumn_150m_pct"] for p in in_pts])), 1) if n_in else 0.0,
        "mean_current_pct": round(float(np.mean([p["current_suitability_pct"] for p in in_pts])), 1) if n_in else 0.0,
        "mean_elev_m": round(float(np.mean([p["terrain"]["elevation_m"] for p in in_pts])), 0) if n_in else 0.0,
        "mean_factors_pct": mean_factor_pct,
    }

    return {
        "generated_on": date.today().isoformat(),
        "target_date": f"2026-{base_month:02d}-15",
        "species": species,
        "species_name": species_name,
        "climatology_mode": "aemet_historical_monthly",
        "climatology_label": scen_label,
        "scenario": "climatology",
        "use_live_weather": False,
        "scenario_label": scen_label,
        "default_month": base_month,
        "default_month_label": MONTH_LABELS_ES[base_month],
        "default_time_slot": base_slot,
        "default_time_slot_label": TIME_SLOT_CONFIG[base_slot]["label"],
        "default_time_slot_approx": TIME_SLOT_CONFIG[base_slot]["approx"],
        "hour_solar": round(base_hour, 1),
        "zones_meta": zones_meta,
        "summary": summary,
        "points": evaluated,
    }


def _lonlat_to_tile_xy(lon: float, lat: float, z: int) -> Tuple[float, float]:
    n = 2.0 ** z
    tx = (lon + 180.0) / 360.0 * n
    lat_rad = math.radians(max(-85.0, min(85.0, lat)))
    ty = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return tx, ty


def _fetch_single_sat_tile(args: Tuple[int, int, int, Path]) -> Tuple[int, int, Optional[np.ndarray]]:
    z, tx, ty, cache_dir = args
    cache_path = cache_dir / f"{z}_{tx}_{ty}.jpg"
    if cache_path.exists() and cache_path.stat().st_size > 200:
        try:
            with Image.open(cache_path) as im:
                return tx, ty, np.asarray(im.convert("RGB"), dtype=np.uint8)
        except Exception:
            pass

    url = ESRI_SAT_URL.format(z=z, x=tx, y=ty)
    req = urllib.request.Request(url, headers={"User-Agent": "Boletaria-AuditPDF/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            raw = resp.read()
        with Image.open(io.BytesIO(raw)) as im:
            rgb = im.convert("RGB")
            arr = np.asarray(rgb, dtype=np.uint8)
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_path.write_bytes(raw)
        return tx, ty, arr
    except Exception:
        return tx, ty, None


def _try_build_esri_crop(
    min_lon: float,
    min_lat: float,
    max_lon: float,
    max_lat: float,
    offline_state: Optional[Dict[str, bool]] = None,
) -> Optional[Dict[str, Any]]:
    if offline_state and offline_state.get("offline"):
        return None
    chosen_z = None
    tile_box = None
    for z in (14, 13, 12, 11):
        tx0_f, ty1_f = _lonlat_to_tile_xy(min_lon, min_lat, z)
        tx1_f, ty0_f = _lonlat_to_tile_xy(max_lon, max_lat, z)
        x0, x1 = int(math.floor(tx0_f)), int(math.floor(tx1_f))
        y0, y1 = int(math.floor(ty0_f)), int(math.floor(ty1_f))
        n_tiles = (x1 - x0 + 1) * (y1 - y0 + 1)
        if n_tiles <= 16:
            chosen_z = z
            tile_box = (x0, x1, y0, y1, tx0_f, tx1_f, ty0_f, ty1_f)
            break

    if chosen_z is None or tile_box is None:
        return None

    x0, x1, y0, y1, tx0_f, tx1_f, ty0_f, ty1_f = tile_box
    tasks = [(chosen_z, tx, ty, SAT_CACHE_DIR) for ty in range(y0, y1 + 1) for tx in range(x0, x1 + 1)]
    results: Dict[Tuple[int, int], np.ndarray] = {}

    # Probe first tile so offline/sandbox environments fail fast without waiting on a full batch
    first_tx, first_ty, first_arr = _fetch_single_sat_tile(tasks[0])
    if first_arr is None:
        if offline_state is not None:
            offline_state["offline"] = True
        return None
    results[(first_tx, first_ty)] = first_arr

    if len(tasks) > 1:
        with ThreadPoolExecutor(max_workers=min(6, len(tasks) - 1)) as pool:
            for tx, ty, arr in pool.map(_fetch_single_sat_tile, tasks[1:]):
                if arr is None:
                    if offline_state is not None:
                        offline_state["offline"] = True
                    return None
                results[(tx, ty)] = arr

    nx = x1 - x0 + 1
    ny = y1 - y0 + 1
    canvas = np.zeros((ny * 256, nx * 256, 3), dtype=np.uint8)
    for ty in range(y0, y1 + 1):
        for tx in range(x0, x1 + 1):
            r_off = (ty - y0) * 256
            c_off = (tx - x0) * 256
            canvas[r_off : r_off + 256, c_off : c_off + 256] = results[(tx, ty)]

    return {
        "mode": "esri",
        "zoom": chosen_z,
        "image": canvas,
        "extent": [float(x0), float(x1 + 1), float(y1 + 1), float(y0)],
        "xlim": (tx0_f, tx1_f),
        "ylim": (ty1_f, ty0_f),
        "source_label": "Fuente: Satélite Esri World Imagery (teselas 256 px)",
    }


def _build_mdt_fcc_crop(
    pilot_dir: str,
    min_x: float,
    max_x: float,
    min_y: float,
    max_y: float,
) -> Optional[Dict[str, Any]]:
    pdir = Path(pilot_dir)
    if not (pdir / "layers.npz").exists() or not (pdir / "grid_meta.json").exists():
        return None
    grid, static = load_raster_stack(pdir)
    dem = static["dem"].astype(np.float32)
    fcc = static["fcc_pct"].astype(np.float32)

    r_top_f, c_left_f = grid.xy_to_rowcol(np.array([min_x]), np.array([max_y]))
    r_bot_f, c_right_f = grid.xy_to_rowcol(np.array([max_x]), np.array([min_y]))
    r0 = int(np.clip(math.floor(float(r_top_f[0])), 0, grid.height - 2))
    r1 = int(np.clip(math.ceil(float(r_bot_f[0])) + 1, r0 + 2, grid.height))
    c0 = int(np.clip(math.floor(float(c_left_f[0])), 0, grid.width - 2))
    c1 = int(np.clip(math.ceil(float(c_right_f[0])) + 1, c0 + 2, grid.width))

    dem_crop = dem[r0:r1, c0:c1]
    fcc_crop = np.clip(fcc[r0:r1, c0:c1] / 100.0, 0.0, 1.0)

    dy, dx = np.gradient(dem_crop, grid.resolution_m)
    slope = np.arctan(np.hypot(dx, dy))
    aspect = np.arctan2(-dx, dy)
    az = math.radians(315.0)
    alt = math.radians(42.0)
    hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    hs = np.clip(hs, 0.0, 1.0)
    shade = 0.52 + 0.48 * hs

    d_min, d_max = float(np.min(dem_crop)), float(np.max(dem_crop))
    elev_norm = np.clip((dem_crop - d_min) / max(d_max - d_min, 20.0), 0.0, 1.0)

    # Editorial topographic base (warm ochre valley -> pale stone peak) blended with forest FCC greens
    base_r = 0.87 - 0.14 * elev_norm
    base_g = 0.84 - 0.14 * elev_norm
    base_b = 0.74 - 0.10 * elev_norm

    forest_r, forest_g, forest_b = 0.24, 0.42, 0.29
    blend = 0.78 * fcc_crop
    rgb = np.zeros((dem_crop.shape[0], dem_crop.shape[1], 3), dtype=np.float32)
    rgb[..., 0] = (base_r * (1.0 - blend) + forest_r * blend) * shade
    rgb[..., 1] = (base_g * (1.0 - blend) + forest_g * blend) * shade
    rgb[..., 2] = (base_b * (1.0 - blend) + forest_b * blend) * shade
    rgb = np.clip(rgb, 0.0, 1.0)

    crop_min_x = grid.min_x + c0 * grid.resolution_m
    crop_max_x = grid.min_x + c1 * grid.resolution_m
    crop_max_y = grid.max_y - r0 * grid.resolution_m
    crop_min_y = grid.max_y - r1 * grid.resolution_m

    return {
        "mode": "mdt_fcc",
        "image": (rgb * 255.0).astype(np.uint8),
        "dem": dem_crop,
        "extent": [crop_min_x, crop_max_x, crop_min_y, crop_max_y],
        "xlim": (min_x, max_x),
        "ylim": (min_y, max_y),
        "source_label": "Fuente: IGN MDT05 + cobertura forestal FCC (respaldo local)",
    }


def _choose_scale_bar_meters(span_m: float) -> Tuple[float, str]:
    target = span_m * 0.23
    for cand, lbl in [
        (5000.0, "5 km"),
        (2000.0, "2 km"),
        (1000.0, "1 km"),
        (500.0, "500 m"),
        (250.0, "250 m"),
    ]:
        if target >= cand * 0.72:
            return cand, lbl
    return 500.0, "500 m"


def _compute_zone_crop_bbox(zone_pts: List[Dict[str, Any]], box_aspect: float) -> Tuple[float, float, float, float, float, float, float, float]:
    uxs = []
    uys = []
    for p in zone_pts:
        ux, uy = wgs84_to_utm30n(p["lon"], p["lat"])
        uxs.append(float(ux))
        uys.append(float(uy))
    cx = 0.5 * (min(uxs) + max(uxs))
    cy = 0.5 * (min(uys) + max(uys))
    margin_m = 1800.0
    span_x = max((max(uxs) - min(uxs)) + 2.0 * margin_m, 3800.0)
    span_y = max((max(uys) - min(uys)) + 2.0 * margin_m, 3200.0)

    if span_x / span_y < box_aspect:
        span_x = span_y * box_aspect
    else:
        span_y = span_x / box_aspect

    min_x, max_x = cx - 0.5 * span_x, cx + 0.5 * span_x
    min_y, max_y = cy - 0.5 * span_y, cy + 0.5 * span_y

    corners_x = np.array([min_x, max_x, min_x, max_x])
    corners_y = np.array([min_y, min_y, max_y, max_y])
    clon, clat = utm30n_to_wgs84(corners_x, corners_y)
    return (
        min_x, max_x, min_y, max_y,
        float(np.min(clon)), float(np.min(clat)), float(np.max(clon)), float(np.max(clat)),
    )


def _draw_zone_satellite_card(
    fig: Figure,
    page_ax,
    card_rect: Tuple[float, float, float, float],
    zone_meta: Dict[str, Any],
    zone_pts: List[Dict[str, Any]],
    offline_state: Optional[Dict[str, bool]] = None,
):
    cx, cy, cw, ch = card_rect
    _draw_card(page_ax, cx, cy, cw, ch, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.010)

    hdr_h = 0.036
    ftr_h = 0.028
    pad_x = 0.012
    map_x = cx + pad_x
    map_w = cw - 2.0 * pad_x
    map_y = cy + ftr_h
    map_h = ch - hdr_h - ftr_h

    # Header inside card
    mean_aut = float(np.mean([p["autumn_150m_pct"] for p in zone_pts]))
    pin_ids = ", ".join(p["id"] for p in zone_pts[:6])
    if len(zone_pts) > 6:
        pin_ids += f" (+{len(zone_pts) - 6})"
    page_ax.text(
        cx + pad_x, cy + ch - 0.014,
        zone_meta["short_zone"],
        fontfamily=_serif_family("bold"), fontsize=9.2, fontweight="bold", color=INK, va="center",
    )
    page_ax.text(
        cx + cw - pad_x, cy + ch - 0.014,
        f"{len(zone_pts)} setal(es): {pin_ids}  ·  Otoño 150m: {_fmt_es(mean_aut, 0)} %",
        fontfamily=_sans_family("bold"), fontsize=6.0, fontweight="bold", color=MOSS, ha="right", va="center",
    )

    box_aspect = (map_w * A4_W) / (map_h * A4_H)
    min_x, max_x, min_y, max_y, min_lon, min_lat, max_lon, max_lat = _compute_zone_crop_bbox(zone_pts, box_aspect)
    span_x_m = max_x - min_x

    crop_data = _try_build_esri_crop(min_lon, min_lat, max_lon, max_lat, offline_state=offline_state)
    if crop_data is None:
        crop_data = _build_mdt_fcc_crop(zone_meta["pilot_dir"], min_x, max_x, min_y, max_y)

    ax_m = fig.add_axes([map_x, map_y, map_w, map_h], facecolor="#EAE5D8")
    ax_m.set_xticks([])
    ax_m.set_yticks([])
    for sp in ax_m.spines.values():
        sp.set_edgecolor(BORDER)
        sp.set_linewidth(0.75)

    if crop_data is None:
        ax_m.text(0.5, 0.5, "Mapa comarcal no disponible", fontfamily=_sans_family(), fontsize=7.5, color=MUTED, ha="center", va="center")
        src_text = "Fuente: sin cartografía local"
    else:
        origin_arg = "upper" if crop_data["mode"] == "esri" else "upper"
        ax_m.imshow(crop_data["image"], extent=crop_data["extent"], origin=origin_arg, aspect="auto", zorder=1)
        if crop_data["mode"] == "mdt_fcc" and "dem" in crop_data:
            dem_c = crop_data["dem"]
            ex = crop_data["extent"]
            ax_m.contour(
                np.linspace(ex[0], ex[1], dem_c.shape[1]),
                np.linspace(ex[3], ex[2], dem_c.shape[0]),
                dem_c,
                levels=7,
                colors="#3B3934",
                alpha=0.22,
                linewidths=0.45,
                zorder=2,
            )
        ax_m.set_xlim(*crop_data["xlim"])
        ax_m.set_ylim(*crop_data["ylim"])
        src_text = crop_data["source_label"]

        # Plot P1..PN pins in Terracotta #C96442 with white border
        pxs: List[float] = []
        pys: List[float] = []
        for pt in zone_pts:
            if crop_data["mode"] == "esri":
                px, py = _lonlat_to_tile_xy(pt["lon"], pt["lat"], crop_data["zoom"])
            else:
                ux, uy = wgs84_to_utm30n(pt["lon"], pt["lat"])
                px, py = float(ux), float(uy)
            pxs.append(px)
            pys.append(py)

        ax_m.scatter(
            pxs, pys,
            s=195,
            c=TERRACOTTA,
            edgecolors="#FFFFFF",
            linewidths=1.6,
            zorder=8,
        )
        for px, py, pt in zip(pxs, pys, zone_pts):
            fs = 5.3 if len(pt["id"]) <= 2 else 4.6
            ax_m.text(
                px, py, pt["id"],
                fontfamily=_sans_family("bold"), fontsize=fs, fontweight="bold",
                color="#FAF9F5", ha="center", va="center", zorder=9,
            )

    # Scale bar in axes coords (bottom-left)
    scale_m, scale_lbl = _choose_scale_bar_meters(span_x_m)
    bar_frac = float(np.clip(scale_m / max(span_x_m, 1.0), 0.10, 0.34))
    sb_bg = FancyBboxPatch(
        (0.025, 0.038), bar_frac + 0.050, 0.095,
        boxstyle="round,pad=0.0,rounding_size=0.015",
        facecolor="#FAF9F5", edgecolor=INK, linewidth=0.5, alpha=0.88,
        transform=ax_m.transAxes, zorder=10,
    )
    ax_m.add_patch(sb_bg)
    ax_m.plot([0.048, 0.048 + bar_frac], [0.068, 0.068], color=INK, lw=1.8, transform=ax_m.transAxes, zorder=11)
    ax_m.plot([0.048, 0.048], [0.056, 0.080], color=INK, lw=1.2, transform=ax_m.transAxes, zorder=11)
    ax_m.plot([0.048 + bar_frac, 0.048 + bar_frac], [0.056, 0.080], color=INK, lw=1.2, transform=ax_m.transAxes, zorder=11)
    ax_m.text(
        0.048 + 0.5 * bar_frac, 0.096, scale_lbl,
        fontfamily=_sans_family("bold"), fontsize=5.6, fontweight="bold", color=INK,
        ha="center", va="bottom", transform=ax_m.transAxes, zorder=11,
    )

    # Card footer with clear source and coordinates
    page_ax.text(
        cx + pad_x, cy + 0.012,
        src_text,
        fontfamily=_sans_family(), fontsize=5.8, color=MUTED, va="center",
    )
    page_ax.text(
        cx + cw - pad_x, cy + 0.012,
        f"Encuadre: {_fmt_es(span_x_m / 1000.0, 1)} km ancho",
        fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold", color=SOFT, ha="right", va="center",
    )


def _draw_satellite_page(
    fig: Figure,
    ax,
    audit_data: Dict[str, Any],
    zone_groups: List[Tuple[str, List[Dict[str, Any]]]],
    out_pts: List[Dict[str, Any]],
    total_pages: int,
):
    _draw_running_chrome(ax, 2, total_pages, "Cartografía por comarca · Chinchetas")
    ax.text(
        0.068, 0.916,
        "Localización satelital y topográfica por comarca",
        fontfamily=_serif_family("bold"), fontsize=13.5, fontweight="bold", color=INK, va="top",
    )
    _draw_wrapped(
        ax, 0.068, 0.892,
        "Cada recorte ajusta su encuadre en torno a los setales marcados en esa comarca (margen mínimo ~1,8 km) "
        "para inspeccionar orientaciones, vaguadas y cobertura arbórea sin perder detalle.",
        max_width=0.864, fontsize=7.6, color=SOFT, is_sans=True, linespacing=1.25,
    )

    zones_meta = audit_data.get("zones_meta", {})
    n_z = len(zone_groups)
    offline_state: Dict[str, bool] = {"offline": False}

    if n_z == 1:
        zid, zpts = zone_groups[0]
        _draw_zone_satellite_card(fig, ax, (0.068, 0.285, 0.864, 0.560), zones_meta[zid], zpts, offline_state=offline_state)
        # Summary card below single wide crop
        _draw_card(ax, 0.068, 0.078, 0.864, 0.186, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.010)
        ax.text(0.088, 0.244, f"SÍNTESIS CARTOGRÁFICA · {zones_meta[zid]['zone_name'].upper()}",
                fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=TERRACOTTA, va="top")
        lines = []
        for pt in zpts[:5]:
            lines.append(
                f"{pt['id']} ({pt['month_short']} · {pt['time_slot_label']}): {int(round(pt['terrain']['elevation_m']))} m · "
                f"{pt['ecology']['host_label'].split('(')[0].strip()} · Otoño 150m {_fmt_es(pt['autumn_150m_pct'], 1)} % ({pt['verdict']})"
            )
        if len(zpts) > 5:
            lines.append(f"... y {len(zpts) - 5} setales adicionales en esta comarca.")
        if out_pts:
            lines.append(f"Nota: {len(out_pts)} punto(s) fuera de perímetro no se dibujan en los recortes comarcales.")
        _draw_wrapped(ax, 0.088, 0.220, "\n".join(lines), max_width=0.824, fontsize=7.2, color=SOFT, is_sans=True, linespacing=1.35)

    elif n_z == 2:
        rects = [
            (0.068, 0.478, 0.864, 0.368),
            (0.068, 0.082, 0.864, 0.368),
        ]
        for (zid, zpts), rect in zip(zone_groups, rects):
            _draw_zone_satellite_card(fig, ax, rect, zones_meta[zid], zpts, offline_state=offline_state)

    else:
        grid_rects = [
            (0.068, 0.478, 0.422, 0.368),
            (0.510, 0.478, 0.422, 0.368),
            (0.068, 0.082, 0.422, 0.368),
            (0.510, 0.082, 0.422, 0.368),
        ]
        for (zid, zpts), rect in zip(zone_groups[:4], grid_rects):
            _draw_zone_satellite_card(fig, ax, rect, zones_meta[zid], zpts, offline_state=offline_state)

        if n_z == 3:
            sx, sy, sw, sh = grid_rects[3]
            _draw_card(ax, sx, sy, sw, sh, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
            ax.text(sx + 0.016, sy + sh - 0.022, "RESUMEN MULTI-COMARCA",
                    fontfamily=_sans_family("bold"), fontsize=7.2, fontweight="bold", color=TERRACOTTA, va="top")
            ax.plot([sx + 0.016, sx + sw - 0.016], [sy + sh - 0.044, sy + sh - 0.044], color=RULE, lw=0.6)
            summary_lines = []
            for zid, zpts in zone_groups:
                z_aut = float(np.mean([p["autumn_150m_pct"] for p in zpts]))
                z_hab = float(np.mean([p["static_habitat_pct"] for p in zpts]))
                summary_lines.append(
                    f"· {zones_meta[zid]['short_zone']}: {len(zpts)} pto(s) | "
                    f"H {_fmt_es(z_hab, 0)} % | Otoño 150m {_fmt_es(z_aut, 0)} %"
                )
            if out_pts:
                out_ids = ", ".join(p["id"] for p in out_pts)
                summary_lines.append(f"\nFuera de perímetro ({len(out_pts)}): {out_ids} (no cartografiados en recorte comarcal).")
            summary_lines.append(
                "\nLas chinchetas terracota (#C96442) muestran la posición exacta declarada; la barra inferior indica la escala real en metros."
            )
            _draw_wrapped(ax, sx + 0.016, sy + sh - 0.060, "\n".join(summary_lines), max_width=sw - 0.032, fontsize=7.2, color=SOFT, is_sans=True, linespacing=1.36)


def _plot_points_comparison(fig: Figure, rect: List[float], in_pts: List[Dict[str, Any]]):
    ax = fig.add_axes(rect, facecolor=BG)
    if not in_pts:
        ax.text(0.5, 0.5, "Sin puntos dentro de zona analizada", fontfamily=_sans_family(), fontsize=8, color=MUTED, ha="center", va="center")
        ax.axis("off")
        return ax

    shown = in_pts[:12]
    idx = np.arange(len(shown))
    w = 0.25
    hab = [p["static_habitat_pct"] for p in shown]
    aut = [p["autumn_150m_pct"] for p in shown]
    cur = [p["current_suitability_pct"] for p in shown]

    ax.axhline(50.0, color=MOSS, ls="--", lw=0.85, alpha=0.75, zorder=1)
    ax.bar(idx - w, hab, width=w, color=OCEAN, edgecolor=INK, linewidth=0.35, label="Hábitat H (%)", zorder=3)
    ax.bar(idx, aut, width=w, color=MOSS, edgecolor=INK, linewidth=0.35, label="Otoño 150 m (%)", zorder=3)
    ax.bar(idx + w, cur, width=w, color=TERRACOTTA, edgecolor=INK, linewidth=0.35, label="Clima del mes (%)", zorder=3)

    ax.set_xticks(idx)
    ax.set_xticklabels([p["id"] for p in shown], fontfamily=_sans_family("bold"), fontsize=6.6, fontweight="bold", color=INK)
    ax.set_ylim(0, 108)
    ax.set_ylabel("Probabilidad / Índice (%)", fontfamily=_sans_family(), fontsize=6.4, color=MUTED)
    ax.set_title("A. Comparativa por setal marcado", fontfamily=_serif_family(), fontsize=8.2, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=6.1, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color=BORDER, ls=":", lw=0.5, alpha=0.8)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.7, loc="upper right", ncol=1)
    return ax


def _plot_mean_factors(fig: Figure, rect: List[float], mean_factors: Dict[str, float], has_pts: bool):
    ax = fig.add_axes(rect, facecolor=BG)
    if not has_pts:
        ax.axis("off")
        return ax

    names = [k for k in reversed(FACTOR_ORDER) if k in mean_factors]
    vals = [mean_factors.get(k, 0.0) for k in names]
    short_lbls = [FACTOR_SHORT.get(k, k) for k in names]
    cols = [MOSS if v >= 65.0 else (OCHRE if v >= 35.0 else CRIMSON) for v in vals]
    y_pos = np.arange(len(names))

    ax.axvline(65.0, color=MOSS, ls="--", lw=0.75, alpha=0.65, zorder=1)
    ax.barh(y_pos, vals, height=0.58, color=cols, edgecolor=INK, linewidth=0.35, alpha=0.90, zorder=3)
    for yp, v, col in zip(y_pos, vals, cols):
        ax.text(min(v + 2.0, 96.0) if v < 82.0 else v - 3.0, yp, f"{_fmt_es(v, 0)} %",
                va="center", ha="left" if v < 82.0 else "right",
                fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold",
                color=col if v < 82.0 else BG,
                bbox=(dict(facecolor=BG, edgecolor="none", pad=0.6) if v < 82.0 else None),
                zorder=5)

    ax.set_yticks(y_pos)
    ax.set_yticklabels(short_lbls, fontfamily=_sans_family(), fontsize=6.3, color=INK)
    ax.set_xlim(0, 108)
    ax.set_xlabel("Valor medio en tus setales (%)", fontfamily=_sans_family(), fontsize=6.4, color=MUTED)
    ax.set_title(f"B. Perfil medio de los {len(names)} factores", fontfamily=_serif_family(), fontsize=8.2, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=6.1, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", color=BORDER, ls=":", lw=0.5, alpha=0.8)
    return ax


def _draw_point_card(ax, y_top: float, card_h: float, pt: Dict[str, Any]) -> float:
    actual_h = 0.130 if not pt["in_bounds"] else card_h
    _draw_card(ax, 0.068, y_top - actual_h, 0.864, actual_h, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.010)
    col_v, verdict_txt = _verdict_style(pt["verdict"])
    ax.add_patch(Rectangle((0.068, y_top - actual_h), 0.008, actual_h, facecolor=col_v, edgecolor="none"))

    time_badge = f"{pt['month_label']} · {pt['time_slot_label']} ({pt['time_slot_approx']})"

    if not pt["in_bounds"]:
        ax.text(0.088, y_top - 0.018, f"{pt['id']}  ·  {pt['label']}  ({pt['lat']}, {pt['lon']})",
                fontfamily=_serif_family("bold"), fontsize=9.8, fontweight="bold", color=INK, va="top")
        ax.text(0.755, y_top - 0.020, time_badge,
                fontfamily=_sans_family("bold"), fontsize=6.2, fontweight="bold", color=OCEAN, ha="right", va="top")
        ax.text(0.914, y_top - 0.018, verdict_txt, fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=MUTED, ha="right", va="top")
        ax.plot([0.088, 0.914], [y_top - 0.044, y_top - 0.044], color=RULE, lw=0.6)
        _draw_wrapped(
            ax, 0.088, y_top - 0.058,
            f"Ubicación fuera del perímetro modelado actualmente en Madrid. Comarca más cercana: {pt['nearest_zone']} "
            f"(a {_fmt_es(pt['distance_km'], 2)} km). Para auditar este setal sitúa la chincheta dentro de los polígonos verdes.",
            max_width=0.820, fontsize=8.0, color=SOFT, linespacing=1.32,
        )
        return actual_h

    # Header bar with Comarca + Mes / Franja + Verdict pill
    ax.text(0.088, y_top - 0.015, f"{pt['id']}  ·  {pt['short_zone']}  ({pt['lat']}, {pt['lon']})",
            fontfamily=_serif_family("bold"), fontsize=9.4, fontweight="bold", color=INK, va="top")
    pill_w = 0.165
    ax.text(0.914 - pill_w - 0.014, y_top - 0.017, time_badge,
            fontfamily=_sans_family("bold"), fontsize=6.4, fontweight="bold", color=OCEAN, ha="right", va="top")
    _draw_card(ax, 0.914 - pill_w, y_top - 0.036, pill_w, 0.023, facecolor=WARM, edgecolor=col_v, lw=0.75, radius=0.006)
    ax.text(0.914 - pill_w * 0.5, y_top - 0.0245, verdict_txt, fontfamily=_sans_family("bold"), fontsize=6.1, fontweight="bold", color=col_v, ha="center", va="center")
    ax.plot([0.088, 0.914], [y_top - 0.043, y_top - 0.043], color=RULE, lw=0.55)

    # 4 mini-KPIs row
    kpi_y = y_top - 0.052
    kpi_h = 0.050
    kpi_w = 0.198
    kpis = [
        ("OTONO OPTIMO (150 m)", f"{_fmt_es(pt['autumn_150m_pct'], 1)} %", f"Punto exacto: {_fmt_es(pt['autumn_exact_pct'], 1)} %", col_v),
        ("HABITAT ESTATICO (H)", f"{_fmt_es(pt['static_habitat_pct'], 1)} %", f"Radio 150 m: {_fmt_es(pt['habitat_150m_pct'], 1)} %", OCEAN),
        (f"CLIMA DE {pt['month_label'].upper()}", f"{_fmt_es(pt['current_suitability_pct'], 1)} %", f"Fructif. F: {_fmt_es(pt['dynamic_fruiting_pct'], 1)} %", TERRACOTTA),
        ("AFLUENCIA EN FINDE (EST.)", pt["access"]["crowd_weekend"].capitalize(), _walk_txt(pt["access"]["walk_min"]) + " desde carretera", MUTED),
    ]
    for k_i, (k_t, k_v, k_s, k_c) in enumerate(kpis):
        kx = 0.088 + k_i * (kpi_w + 0.011)
        _draw_card(ax, kx, kpi_y - kpi_h, kpi_w, kpi_h, facecolor=WARM, edgecolor=BORDER, lw=0.6, radius=0.006)
        ax.text(kx + 0.009, kpi_y - 0.007, k_t, fontfamily=_sans_family("bold"), fontsize=5.3, fontweight="bold", color=MUTED, va="top")
        ax.text(kx + 0.009, kpi_y - 0.020, k_v, fontfamily=_serif_family("bold"), fontsize=10.2, fontweight="bold", color=k_c, va="top")
        ax.text(kx + 0.009, kpi_y - 0.037, k_s, fontfamily=_sans_family(), fontsize=5.4, color=SOFT, va="top")

    # 3 Technical parameter columns
    tech_y = kpi_y - kpi_h - 0.010
    tech_h = 0.106
    col_w = 0.268
    t_info = pt["terrain"]
    e_info = pt["ecology"]
    m_info = pt["microclimate"]
    l_info = pt["legal"]
    acc = pt["access"]
    muni = l_info.get("municipality") or l_info.get("label", "")

    if pt.get("is_night"):
        sun_line = "Sol franja: 0 % · Noche (sin sol directo)"
    else:
        sun_line = f"Sol franja: {int(round(t_info['instant_sun_illum'] * 100))} % (elev. {_fmt_es(t_info['sun_elev_deg'], 1)} deg)"

    blocks = [
        ("RELIEVE Y SOL 3D (MDT05)", OCEAN,
         f"Altitud: {_fmt_es(t_info['elevation_m'], 1)} m · Pend.: {_fmt_es(t_info['slope_deg'], 1)} deg\n"
         f"Orientación: {int(round(t_info['aspect_deg']))} deg · TWI: {_fmt_es(t_info['twi'], 2)}\n"
         f"Sol diario: {_fmt_es(t_info['solar_daily_kwh'], 2)} kWh/m2\n"
         f"{sun_line}"),
        ("ECOLOGÍA Y SUELO (IDEM)", MOSS,
         f"Huésped: {e_info['host_label']}\n"
         f"Cobertura dosel (FCC): {_fmt_es(e_info['fcc_pct'], 1)} %\n"
         f"pH suelo: {_fmt_es(e_info['soil_ph'], 2)} · Arena: {_fmt_es(e_info['soil_sand_pct'], 1)} %\n"
         f"Normativa: {l_info['label']}"),
        ("MICROCLIMA Y ACCESO", TERRACOTTA,
         f"T. suelo: {_fmt_es(m_info['soil_temp_c'], 1)} C · Hum.: {_fmt_es(m_info['soil_moisture_m3m3'], 3)}\n"
         f"Lluvia 25d: {_fmt_es(m_info['api_mm'], 1)} mm · +10..20d: {_fmt_es(m_info['rain_pulse_10_20d_mm'], 1)} mm\n"
         f"Viento sotobosque: {_fmt_es(m_info['effective_wind_kmh'], 1)} km/h\n"
         f"Carretera: a {_walk_txt(acc['walk_min'])} a pie"),
    ]
    for b_i, (bt, bc, btxt) in enumerate(blocks):
        bx = 0.088 + b_i * (col_w + 0.011)
        _draw_card(ax, bx, tech_y - tech_h, col_w, tech_h, facecolor=BG, edgecolor=BORDER, lw=0.6, radius=0.006)
        ax.text(bx + 0.008, tech_y - 0.007, bt, fontfamily=_sans_family("bold"), fontsize=5.6, fontweight="bold", color=bc, va="top")
        _draw_wrapped(ax, bx + 0.008, tech_y - 0.022, btxt, max_width=col_w - 0.016, fontsize=6.4, color=SOFT, linespacing=1.28, is_sans=True)

    # Factor bars (2 columns, dynamic rows so that all the factors fit above the diagnosis)
    fac_y = tech_y - tech_h - 0.011
    ax.text(0.088, fac_y, "DESGLOSE DE FACTORES BIOFÍSICOS (CLIMATOLOGÍA DEL MES vs. ÓPTIMO OTOÑAL EN PARÉNTESIS)",
            fontfamily=_sans_family("bold"), fontsize=5.7, fontweight="bold", color=INK, va="top")
    bd_cur = pt["breakdown_pct"]
    bd_aut = pt["autumn_breakdown_pct"]
    present_factors = [k for k in FACTOR_ORDER if k in bd_cur]
    rows_per_col = max(4, (len(present_factors) + 1) // 2)
    row_step = {4: 0.024, 5: 0.019}.get(rows_per_col, 0.0155)
    row_top = fac_y - (0.015 if rows_per_col > 4 else 0.017)
    for idx_f, fk in enumerate(present_factors):
        col_i = idx_f // rows_per_col
        row_i = idx_f % rows_per_col
        fx = 0.088 + col_i * 0.418
        fy = row_top - row_i * row_step
        val_c = float(bd_cur.get(fk, 0.0))
        val_a = float(bd_aut.get(fk, 0.0))
        bar_c = MOSS if val_c >= 65.0 else (OCHRE if val_c >= 35.0 else CRIMSON)

        ax.text(fx, fy, FACTOR_SHORT.get(fk, fk), fontfamily=_sans_family(), fontsize=6.0 if rows_per_col > 4 else 6.2, color=INK, va="center")
        bar_x = fx + 0.082
        bar_w = 0.210
        ax.add_patch(Rectangle((bar_x, fy - 0.0045), bar_w, 0.009, facecolor="#EAE4D7", edgecolor="none"))
        ax.add_patch(Rectangle((bar_x, fy - 0.0045), bar_w * np.clip(val_c / 100.0, 0.0, 1.0), 0.009, facecolor=bar_c, edgecolor="none"))
        ax.plot([bar_x + bar_w * np.clip(val_a / 100.0, 0.0, 1.0)] * 2, [fy - 0.006, fy + 0.006], color=INK, lw=0.8)
        ax.text(bar_x + bar_w + 0.008, fy, f"{_fmt_es(val_c, 0)}% ({_fmt_es(val_a, 0)}%)", fontfamily=_sans_family("bold"), fontsize=5.8, color=SOFT, va="center")

    # Bottom diagnosis strip inside card
    diag_y = y_top - card_h + 0.033
    ax.plot([0.088, 0.914], [diag_y, diag_y], color=RULE, lw=0.5)
    diag_msg = (
        f"Limitante en {pt['month_label']}: {pt['limiting_factor']}  |  Limitante en otoño óptimo: {pt['autumn_limiting_factor']}  |  "
        f"Afluencia estimada: {acc['crowd_weekend']} en finde, {acc['crowd_weekday']} entre semana · {muni}"
    )
    _draw_wrapped(ax, 0.088, diag_y - 0.007, diag_msg, max_width=0.826, fontsize=6.4, color=SOFT, is_sans=True, linespacing=1.22)
    return card_h


def _draw_closing_and_legend_block(ax, y_top: float, audit_data: Dict[str, Any], compact: bool = False):
    summary = audit_data["summary"]
    sum_h = 0.072 if compact else 0.086
    _draw_card(ax, 0.068, y_top - sum_h, 0.864, sum_h, facecolor=WARM, edgecolor=BORDER, lw=0.75, radius=0.010)
    _draw_wrapped(
        ax, 0.086, y_top - 0.012,
        f"RESUMEN DE CIERRE ({audit_data['species_name']}):\n"
        f"Has evaluado {summary['n_total']} ubicaciones históricas ({summary['n_in_bounds']} dentro de comarcas modeladas) con una "
        f"concordancia global del {_fmt_es(summary['concordance_pct'], 1)} %. Si deseas incorporar tus ubicaciones verificadas al aprendizaje "
        f"bayesiano local privado, regístralas como chinchetas desde el visor 3D (permanecen aisladas en tu instancia).",
        max_width=0.864 - 0.036,
        fontsize=7.0 if compact else 7.6,
        color=SOFT,
        linespacing=1.26 if compact else 1.32,
        para_gap=0.003,
    )

    leg_top = y_top - sum_h - (0.012 if compact else 0.018)
    leg_h = 0.342 if compact else 0.385
    _draw_card(ax, 0.068, leg_top - leg_h, 0.864, leg_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(
        0.086, leg_top - 0.014,
        "LEYENDA DE MÉTRICAS DEL INFORME",
        fontfamily=_sans_family("bold"), fontsize=7.2 if compact else 8.0, fontweight="bold", color=TERRACOTTA, va="top",
    )
    ax.text(
        0.914, leg_top - 0.014,
        "8 indicadores biofísicos, topográficos y de acceso",
        fontfamily=_sans_family(), fontsize=6.4, color=MUTED, ha="right", va="top",
    )
    ax.plot([0.086, 0.914], [leg_top - 0.034, leg_top - 0.034], color=RULE, lw=0.6)

    col_w = 0.398
    col_xs = [0.086, 0.514]
    item_fs = 6.3 if compact else 7.0
    title_fs = 6.9 if compact else 7.6
    item_ls = 1.22 if compact else 1.28
    item_gap = 0.008 if compact else 0.011

    for col_idx in range(2):
        cur_y = leg_top - 0.046
        col_items = METRICS_LEGEND_ITEMS[col_idx * 4 : (col_idx + 1) * 4]
        for title, desc in col_items:
            ax.text(
                col_xs[col_idx], cur_y, title,
                fontfamily=_serif_family("bold"), fontsize=title_fs, fontweight="bold", color=INK, va="top",
            )
            cur_y -= 0.016 if compact else 0.019
            cur_y = _draw_wrapped(
                ax, col_xs[col_idx], cur_y, desc,
                max_width=col_w, fontsize=item_fs, color=SOFT, linespacing=item_ls, is_sans=True,
            )
            cur_y -= item_gap

    if not compact:
        _draw_tiny_mushroom_vignette(ax, 0.50, 0.295, scale=1.05)
        ax.text(0.50, 0.252, "Boletaria  ·  Cartografía Micológica 3D",
                fontfamily=_serif_family(style="italic"), fontstyle="italic", fontsize=9.4, color=INK, ha="center", va="center")


def generate_audit_report_pdf(audit_data: Dict[str, Any], preview_dir: Optional[Path] = None) -> bytes:
    """Render editorial multi-page A4 PDF report for evaluated historical points."""
    with _PDF_LOCK:
        points = audit_data["points"]
        in_pts = [p for p in points if p["in_bounds"]]
        out_pts = [p for p in points if not p["in_bounds"]]
        summary = audit_data["summary"]

        zone_groups_dict: Dict[str, List[Dict[str, Any]]] = {}
        for p in in_pts:
            zid = p.get("zone_id")
            if zid:
                zone_groups_dict.setdefault(zid, []).append(p)
        zone_groups = list(zone_groups_dict.items())
        has_map_page = len(zone_groups) > 0

        n_detail_pages = max(1, math.ceil(len(points) / 2)) if points else 0
        needs_extra_legend_page = (len(points) % 2 == 0)
        total_pages = 1 + (1 if has_map_page else 0) + n_detail_pages + (1 if needs_extra_legend_page else 0)

        pages: List[Figure] = []

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")

            # -----------------------------------------------------------------
            # PAGE 1 — EDITORIAL SUMMARY & GLOBAL RELIABILITY AUDIT
            # -----------------------------------------------------------------
            fig, ax = _new_page()
            ax.plot([0.068, 0.932], [0.946, 0.946], color=INK, linewidth=1.2)
            ax.text(0.068, 0.934, "AUDITORÍA PERSONAL DE FIABILIDAD  ·  SETALES HISTÓRICOS",
                    fontfamily=_sans_family("bold"), fontsize=7.2, fontweight="bold", color=TERRACOTTA, va="top")

            wm_x1, _ = _draw_wordmark(fig, ax, 0.068, 0.892, fontsize=23.0)
            ax.text(wm_x1 + 0.016, 0.895, "·  Informe de Concordancia",
                    fontfamily=_serif_family(style="italic"), fontstyle="italic", fontsize=14.0, color=MOSS, va="baseline")
            ax.text(0.932, 0.896, f"{audit_data['generated_on']}",
                    fontfamily=_sans_family("bold"), fontsize=7.5, fontweight="bold", color=MUTED, ha="right", va="baseline")

            def_mo = audit_data.get("default_month_label", "Octubre")
            def_sl = audit_data.get("default_time_slot_label", "Mediodía")
            def_ap = audit_data.get("default_time_slot_approx", "~13:30")
            meta_line = (
                f"Especie: {audit_data['species_name']}  ·  Climatología inferida: Histórica AEMET por mes (2010–2026)  ·  "
                f"Referencia base: {def_mo} / {def_sl} ({def_ap})  ·  Puntos: {summary['n_total']} ({summary['n_in_bounds']} en zona)"
            )
            _draw_wrapped(ax, 0.068, 0.870, meta_line, max_width=0.864, fontsize=7.7, color=SOFT, is_sans=True)
            ax.plot([0.068, 0.932], [0.850, 0.850], color=RULE, linewidth=0.7)

            # 4 Global KPI Cards
            kpi_top = 0.838
            kpi_h = 0.072
            kpi_w = 0.205
            kpis = [
                ("CONCORDANCIA >= 50 %", f"{_fmt_es(summary['concordance_pct'], 1)} %",
                 f"Alta {summary['n_high']} · Media {summary['n_medium']} · Baja {summary['n_low']}", MOSS),
                ("MEDIA HÁBITAT (H)", f"{_fmt_es(summary['mean_habitat_pct'], 1)} %",
                 "Huésped, suelo, TWI y dosel", OCEAN),
                ("OTOÑO ÓPTIMO (150 m)", f"{_fmt_es(summary['mean_autumn_150m_pct'], 1)} %",
                 "Referencia estacional GPS", TERRACOTTA),
                ("CLIMA DEL MES", f"{_fmt_es(summary['mean_current_pct'], 1)} %",
                 f"Cota media: {int(round(summary['mean_elev_m']))} m", OCHRE),
            ]
            for i_k, (kt, kv, ks, kc) in enumerate(kpis):
                kx = 0.068 + i_k * (kpi_w + 0.0145)
                _draw_card(ax, kx, kpi_top - kpi_h, kpi_w, kpi_h, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.008)
                ax.text(kx + 0.011, kpi_top - 0.010, kt, fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold", color=MUTED, va="top")
                ax.text(kx + 0.011, kpi_top - 0.025, kv, fontfamily=_serif_family("bold"), fontsize=14.0, fontweight="bold", color=kc, va="top")
                ax.text(kx + 0.011, kpi_top - 0.052, ks, fontfamily=_sans_family(), fontsize=6.0, color=SOFT, va="top")

            # Figure 1 card: A. Per-point comparison + B. Mean 8 factors
            fig_top = 0.750
            fig_bot = 0.455
            _draw_card(ax, 0.068, fig_bot, 0.864, fig_top - fig_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
            ax.text(0.086, fig_top - 0.013, "DIAGNÓSTICO GLOBAL DE TUS SETALES EN EL MODELO 3D",
                    fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=TERRACOTTA, va="top")
            _plot_points_comparison(fig, [0.112, 0.515, 0.385, 0.190], in_pts)
            _plot_mean_factors(fig, [0.590, 0.515, 0.316, 0.190], summary["mean_factors_pct"], bool(in_pts))
            _draw_wrapped(
                ax, 0.086, 0.488,
                "Cómo interpretar este bloque: el Hábitat Estructural H indica si el monte es establemente apto; Otoño 150 m mide el pico máximo "
                "en un entorno de 150 m (compensando imprecisión GPS de campo) y En su mes infiere la activación AEMET del mes estimado.",
                max_width=0.864 - 0.036, fontsize=6.9, color=MUTED, is_sans=True, linespacing=1.25,
            )

            # Executive Table Card (with Mes / Franja column)
            tbl_top = 0.440
            tbl_h = 0.312
            _draw_card(ax, 0.068, tbl_top - tbl_h, 0.864, tbl_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
            ax.add_patch(Rectangle((0.068, tbl_top - 0.024), 0.864, 0.024, facecolor=WARM, edgecolor="none"))
            ax.plot([0.068, 0.932], [tbl_top - 0.024, tbl_top - 0.024], color=BORDER, lw=0.65)
            cols_x = [0.076, 0.106, 0.232, 0.334, 0.468, 0.578, 0.648, 0.722, 0.788, 0.854]
            hdrs = ["Pin", "Comarca", "Mes / Franja", "Lat, Lon (Cota)", "Huésped", "Hábitat H", "Otoño 150m", "En su mes", "A pie", "Dictamen"]
            for xc, hc in zip(cols_x, hdrs):
                ax.text(xc, tbl_top - 0.012, hc, fontfamily=_sans_family("bold"), fontsize=5.5, fontweight="bold", color=INK, va="center")

            max_rows = 11
            ry = tbl_top - 0.041
            for idx_r, pt in enumerate(points[:max_rows]):
                if idx_r > 0:
                    ax.plot([0.076, 0.924], [ry + 0.0115, ry + 0.0115], color="#EFECE3", lw=0.45)
                c_ver, _ = _verdict_style(pt["verdict"])
                mf_txt = f"{pt.get('month_short', 'Oct')} · {pt.get('time_slot_label', 'Mediodía')}"
                ax.text(cols_x[0], ry, pt["id"], fontfamily=_sans_family("bold"), fontsize=6.0, fontweight="bold", color=c_ver, va="center")
                if not pt["in_bounds"]:
                    ax.text(cols_x[1], ry, pt["nearest_zone"][:16], fontfamily=_sans_family(), fontsize=5.5, color=MUTED, va="center")
                    ax.text(cols_x[2], ry, mf_txt, fontfamily=_sans_family(), fontsize=5.4, color=MUTED, va="center")
                    ax.text(cols_x[3], ry, f"{pt['lat']:.3f}, {pt['lon']:.3f}", fontfamily=_sans_family(), fontsize=5.4, color=MUTED, va="center")
                    ax.text(cols_x[4], ry, f"A {_fmt_es(pt['distance_km'], 1)} km", fontfamily=_sans_family(), fontsize=5.5, color=MUTED, va="center")
                    ax.text(cols_x[9], ry, "FUERA", fontfamily=_sans_family("bold"), fontsize=5.7, fontweight="bold", color=MUTED, va="center")
                else:
                    ax.text(cols_x[1], ry, pt["short_zone"][:18], fontfamily=_sans_family("bold"), fontsize=5.4, fontweight="bold", color=INK, va="center")
                    ax.text(cols_x[2], ry, mf_txt, fontfamily=_sans_family(), fontsize=5.3, color=OCEAN, va="center")
                    ax.text(cols_x[3], ry, f"{pt['lat']:.3f},{pt['lon']:.3f} ({int(round(pt['terrain']['elevation_m']))}m)", fontfamily=_sans_family(), fontsize=5.3, color=SOFT, va="center")
                    host_short = pt["ecology"]["host_label"].split("(")[0].strip()[:14]
                    ax.text(cols_x[4], ry, host_short, fontfamily=_sans_family(), fontsize=5.5, color=SOFT, va="center")
                    ax.text(cols_x[5], ry, f"{_fmt_es(pt['static_habitat_pct'], 1)} %", fontfamily=_sans_family(), fontsize=5.7, color=OCEAN, va="center")
                    ax.text(cols_x[6], ry, f"{_fmt_es(pt['autumn_150m_pct'], 1)} %", fontfamily=_sans_family("bold"), fontsize=5.7, fontweight="bold", color=c_ver, va="center")
                    ax.text(cols_x[7], ry, f"{_fmt_es(pt['current_suitability_pct'], 1)} %", fontfamily=_sans_family(), fontsize=5.7, color=TERRACOTTA, va="center")
                    ax.text(cols_x[8], ry, _walk_txt(pt["access"]["walk_min"]), fontfamily=_sans_family(), fontsize=5.6, color=SOFT, va="center")
                    ax.text(cols_x[9], ry, pt["verdict"], fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold", color=c_ver, va="center")
                ry -= 0.0238

            if len(points) > max_rows:
                ax.text(0.50, tbl_top - tbl_h + 0.011, f"... y {len(points) - max_rows} puntos adicionales detallados en las fichas técnicas siguientes.",
                        fontfamily=_sans_family("normal", "italic"), fontstyle="italic", fontsize=6.3, color=MUTED, ha="center", va="center")

            # Note box at bottom of Page 1
            _draw_card(ax, 0.068, 0.068, 0.864, 0.048, facecolor=WARM, edgecolor=BORDER, lw=0.75, radius=0.008)
            _draw_wrapped(
                ax, 0.084, 0.107,
                "Nota de fiabilidad: ningún sensor satelital detecta qué árboles concretos están micorrizados en el subsuelo. Un setal histórico "
                "con H >= 50 % y Otoño 150 m >= 50 % confirma alta fiabilidad física del modelo; discrepancias puntuales ayudan a calibrar tus chinchetas privadas.",
                max_width=0.864 - 0.032, fontsize=6.8, color=SOFT, linespacing=1.24,
            )

            ax.plot([0.068, 0.932], [0.056, 0.056], color=RULE, linewidth=0.6)
            ax.text(0.068, 0.043, "Boletaria · Auditoría Personal de Setales", fontfamily=_sans_family(), fontsize=6.9, color=MUTED, va="center")
            ax.text(0.932, 0.043, f"Página 1 de {total_pages}", fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=SOFT, ha="right", va="center")
            pages.append(fig)

            # -----------------------------------------------------------------
            # PAGE 2 — SATELLITE / MDT05+FCC CROPS BY COMARCA
            # -----------------------------------------------------------------
            next_page_num = 2
            if has_map_page:
                fig_m, ax_m = _new_page()
                _draw_satellite_page(fig_m, ax_m, audit_data, zone_groups, out_pts, total_pages)
                pages.append(fig_m)
                next_page_num = 3

            # -----------------------------------------------------------------
            # PAGES 3..K — TECHNICAL DOSSIERS (2 POINTS PER PAGE)
            # -----------------------------------------------------------------
            for p_idx in range(0, len(points), 2):
                page_num = next_page_num + (p_idx // 2)
                fig, ax = _new_page()
                pair = points[p_idx : p_idx + 2]
                pair_lbl = f"Fichas Técnicas · {', '.join(p['id'] for p in pair)}"
                _draw_running_chrome(ax, page_num, total_pages, pair_lbl)

                h_used = _draw_point_card(ax, 0.916, 0.405, pair[0])
                if len(pair) > 1:
                    _draw_point_card(ax, 0.916 - h_used - 0.016, 0.405, pair[1])
                else:
                    # Odd number of points: bottom half holds closing summary + 2-column metric legend
                    _draw_closing_and_legend_block(ax, 0.916 - h_used - 0.014, audit_data, compact=True)

                pages.append(fig)

            # -----------------------------------------------------------------
            # FINAL PAGE (WHEN EVEN POINTS) — CLOSING SUMMARY & 8-METRIC LEGEND
            # -----------------------------------------------------------------
            if needs_extra_legend_page:
                fig_l, ax_l = _new_page()
                _draw_running_chrome(ax_l, total_pages, total_pages, "Glosario y Leyenda de Métricas")
                _draw_closing_and_legend_block(ax_l, 0.916, audit_data, compact=False)
                pages.append(fig_l)

            out_buf = io.BytesIO()
            with PdfPages(out_buf) as pdf:
                meta = pdf.infodict()
                meta["Title"] = f"Boletaria — Auditoría de Setales ({audit_data['species_name']})"
                meta["Author"] = "Boletaria"
                meta["Subject"] = "Informe técnico personalizado de fiabilidad micológica 3D"
                for i_p, fig_p in enumerate(pages, start=1):
                    pdf.savefig(fig_p, facecolor=BG)
                    if preview_dir is not None:
                        preview_dir.mkdir(parents=True, exist_ok=True)
                        fig_p.savefig(preview_dir / f"page_{i_p}.png", dpi=150, facecolor=BG)

            glyph_warns = [str(w.message) for w in caught if "Glyph" in str(w.message) or "missing" in str(w.message).lower()]
            if glyph_warns:
                raise RuntimeError(f"Glyph rendering warning(s): {glyph_warns[:3]}")

        return out_buf.getvalue()
