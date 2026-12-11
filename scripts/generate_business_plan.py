#!/usr/bin/env python3
"""Generate an editorial-grade 12-page business plan PDF for Boletaria.

Outputs:
  - web/docs/boletaria_plan_negocio.pdf
  - Optional 150-DPI page PNG previews for visual QA (--preview-dir)
"""

import argparse
import json
import sys
import warnings
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.ft2font import FT2Font
from matplotlib.patches import FancyBboxPatch, Circle, Ellipse, Rectangle, FancyArrowPatch
from matplotlib.path import Path as MplPath
from matplotlib.patches import PathPatch

# Editorial Palette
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
BOLETUS_BROWN = "#5C3A21"
SAND = "#E6D8BE"

SERIF = "Iowan Old Style"
SERIF_BI = "Georgia"  # Supports native Bold Italic + U+0131 in matplotlib PDF backend
SANS = "Helvetica Neue"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": [SERIF, "Georgia", "Times New Roman"],
    "font.sans-serif": [SANS, "Avenir Next", "Arial"],
    "mathtext.fontset": "stix",
    "axes.edgecolor": RULE,
    "axes.linewidth": 0.7,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})

A4_W, A4_H = 8.27, 11.69  # inches
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PDF = PROJECT_ROOT / "web" / "docs" / "boletaria_plan_negocio.pdf"
APP_RENDERS_PATH = PROJECT_ROOT / "web" / "images" / "mockups" / "boletaria_app_renders.png"

_FONT_FACE_CACHE = {}
_TEXT_WIDTH_CACHE = {}


def _get_font_face(family: str, weight: str = "normal", style: str = "normal"):
    key = (family, weight, style)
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


def measure_text_pt(text: str, family: str, fontsize: float,
                    weight: str = "normal", style: str = "normal") -> float:
    """Measure exact proportional string width in points via cached FT2Font metrics."""
    if not text:
        return 0.0
    key = (text, family, round(fontsize, 2), weight, style)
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
    if len(_TEXT_WIDTH_CACHE) > 8192:
        _TEXT_WIDTH_CACHE.clear()
    _TEXT_WIDTH_CACHE[key] = w
    return w


def measure_space_pt(family: str, fontsize: float, weight: str = "normal", style: str = "normal") -> float:
    key = ("__SPACE__", family, fontsize, weight, style)
    cached = _TEXT_WIDTH_CACHE.get(key)
    if cached is not None:
        return cached
    w_ab = measure_text_pt("a b", family, fontsize, weight, style)
    w_a = measure_text_pt("a", family, fontsize, weight, style)
    w_b = measure_text_pt("b", family, fontsize, weight, style)
    sw = max(w_ab - w_a - w_b, fontsize * 0.25)
    _TEXT_WIDTH_CACHE[key] = sw
    return sw


def wrap_text_to_width(text: str, max_width: float, family: str, fontsize: float,
                       weight: str = "normal", style: str = "normal") -> list:
    """Wrap paragraph blocks greedily to exact axes-fraction max_width using font metrics."""
    max_pt = max_width * (A4_W * 72.0) * 0.99
    space_pt = measure_space_pt(family, fontsize, weight, style)
    wrapped_blocks = []
    for blk in text.split("\n"):
        stripped = blk.strip()
        if not stripped:
            wrapped_blocks.append("")
            continue
        words = [w for w in stripped.split(" ") if w]
        lines = []
        cur_words = []
        cur_w = 0.0
        for word in words:
            ww = measure_text_pt(word, family, fontsize, weight, style)
            added = ww if not cur_words else (space_pt + ww)
            if cur_w + added <= max_pt:
                cur_words.append(word)
                cur_w += added
            else:
                if cur_words:
                    joined = " ".join(cur_words)
                    if measure_text_pt(joined, family, fontsize, weight, style) > max_pt and len(cur_words) > 1:
                        overflow = cur_words.pop()
                        lines.append(" ".join(cur_words))
                        cur_words = [overflow, word]
                        cur_w = measure_text_pt(" ".join(cur_words), family, fontsize, weight, style)
                    else:
                        lines.append(joined)
                        cur_words = [word]
                        cur_w = ww
                else:
                    lines.append(word)
                    cur_words = []
                    cur_w = 0.0
        if cur_words:
            lines.append(" ".join(cur_words))
        wrapped_blocks.append("\n".join(lines))
    return wrapped_blocks


def load_validation_metrics() -> dict:
    """Load verified experimental metrics from validation artifacts."""
    val_dir = PROJECT_ROOT / "data" / "validation"
    metrics = {}
    for name, fname in [
        ("aemet", "aemet_thermal_shock_study.json"),
        ("gps", "calibration_and_gps_study.json"),
        ("ablation", "ablation_study.json"),
        ("integrity", "integrity_and_crowding_study.json"),
        ("morcuera", "morcuera_classifier_demo.json"),
    ]:
        p = val_dir / fname
        if p.exists():
            metrics[name] = json.loads(p.read_text(encoding="utf-8"))
    cotos_path = PROJECT_ROOT / "data" / "cotos_espana_catalogo.json"
    if cotos_path.exists():
        metrics["cotos_catalog"] = json.loads(cotos_path.read_text(encoding="utf-8"))
    return metrics


def new_page():
    fig = plt.figure(figsize=(A4_W, A4_H), dpi=150, facecolor=BG)
    ax = fig.add_axes([0, 0, 1, 1], facecolor=BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    frame = Rectangle((0.035, 0.030), 0.930, 0.940, fill=False, edgecolor="#E8E2D5", linewidth=0.7)
    ax.add_patch(frame)
    return fig, ax


def draw_wordmark(fig, ax, x: float, y: float, fontsize: float = 44.0, color: str = INK):
    """Draw the Boletaria wordmark: 'Boletar' regular + bold-italic 'ia' with lifted #5C3A21 dot."""
    t1 = ax.text(
        x, y, "Boletar",
        fontfamily=SERIF, fontsize=fontsize, color=color,
        va="baseline", ha="left", zorder=5,
    )
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    inv = ax.transData.inverted()
    bb1 = inv.transform_bbox(t1.get_window_extent(renderer))

    x2 = bb1.x1 + 0.0005
    ax.text(
        x2, y, "\u0131a",
        fontfamily=SERIF_BI, fontsize=fontsize, fontweight="bold", fontstyle="italic",
        color=color, va="baseline", ha="left", zorder=5,
    )
    t_i = ax.text(
        x2, y, "\u0131",
        fontfamily=SERIF_BI, fontsize=fontsize, fontweight="bold", fontstyle="italic",
        color=color, alpha=0.0, va="baseline", ha="left",
    )
    fig.canvas.draw()
    bbi = inv.transform_bbox(t_i.get_window_extent(renderer))

    r_in = fontsize / 72.0 * 0.092
    rx = r_in / A4_W
    ry = r_in / A4_H
    dot_x = bbi.x0 + bbi.width * 0.80
    dot_y = bbi.y1 + ry * 1.15
    ax.add_patch(Ellipse(
        (dot_x, dot_y), 2.0 * rx, 2.0 * ry,
        facecolor=BOLETUS_BROWN, edgecolor="none", zorder=10,
    ))
    return bb1.x0, bb1.y0


def draw_running_chrome(ax, page_num: int, total_pages: int, section_label: str):
    ax.text(0.068, 0.948, "Boletaria research group  ·  Plan de negocio y estrategia (2026)",
            fontfamily=SANS, fontsize=7.1, fontweight="bold", color=MUTED, va="center")
    ax.text(0.932, 0.948, section_label,
            fontfamily=SANS, fontsize=7.1, color=TERRACOTTA, fontweight="bold", ha="right", va="center")
    ax.plot([0.068, 0.932], [0.936, 0.936], color=RULE, linewidth=0.6)

    ax.plot([0.068, 0.932], [0.056, 0.056], color=RULE, linewidth=0.6)
    ax.text(0.068, 0.043, "Boletaria research group · 2026 · IA geoespacial privada, Recolector+ y marketplace trazable",
            fontfamily=SANS, fontsize=6.9, color=MUTED, va="center")
    ax.text(0.932, 0.043, f"Página {page_num} de {total_pages}",
            fontfamily=SANS, fontsize=7.1, fontweight="bold", color=SOFT, ha="right", va="center")


def draw_section_head(ax, y: float, num: str, title: str, eyebrow: str = None) -> float:
    if eyebrow:
        ax.text(0.068, y, eyebrow, fontfamily=SANS, fontsize=7.4, fontweight="bold",
                color=TERRACOTTA, va="top")
        y -= 0.016
    full_title = f"{num}.  {title}"
    max_pt = 0.864 * (A4_W * 72.0) * 0.99
    fs = 13.8
    while fs > 10.2 and measure_text_pt(full_title, SERIF_BI, fs, "bold", "normal") > max_pt:
        fs -= 0.3
    ax.text(0.068, y, full_title, fontfamily=SERIF_BI, fontsize=fs, fontweight="bold",
            color=INK, va="top")
    y -= 0.027
    ax.plot([0.068, 0.19], [y, y], color=TERRACOTTA, linewidth=1.6)
    ax.plot([0.195, 0.932], [y, y], color=BORDER, linewidth=0.6)
    return y - 0.014


def draw_wrapped(ax, x: float, y: float, text: str, max_width: float, fontsize: float = 9.0,
                 color: str = SOFT, family: str = SERIF, linespacing: float = 1.38,
                 weight: str = "normal", style: str = "normal", ha: str = "left",
                 para_gap: float = 0.005, zorder: int = 6, justify: bool = True) -> float:
    """Wrap and draw text strictly constrained to max_width (axes fraction), with clean editorial justification."""
    blocks = wrap_text_to_width(text, max_width, family, fontsize, weight, style)
    line_h = (fontsize * linespacing * 1.04) / (A4_H * 72.0)
    target_pt = max_width * (A4_W * 72.0) * 0.99
    space_pt = measure_space_pt(family, fontsize, weight, style)
    cur_y = y
    do_justify = bool(justify and ha == "left" and weight == "normal")

    for b_idx, wrapped in enumerate(blocks):
        lines = wrapped.split("\n")
        for l_idx, line in enumerate(lines):
            is_last = (l_idx == len(lines) - 1)
            words = [w for w in line.split(" ") if w]
            natural_pt = measure_text_pt(line, family, fontsize, weight, style) if line else 0.0
            words_pt = sum(measure_text_pt(w, family, fontsize, weight, style) for w in words) if words else 0.0

            if (
                do_justify
                and not is_last
                and len(words) >= 4
                and natural_pt >= 0.62 * target_pt
                and target_pt > words_pt
            ):
                gap_pt = (target_pt - words_pt) / (len(words) - 1)
                if gap_pt <= space_pt * 4.5:
                    cur_x = x
                    for w in words:
                        ax.text(
                            cur_x, cur_y, w,
                            fontfamily=family, fontsize=fontsize, color=color,
                            fontweight=weight, fontstyle=style,
                            va="top", ha="left", zorder=zorder,
                        )
                        cur_x += (measure_text_pt(w, family, fontsize, weight, style) + gap_pt) / (A4_W * 72.0)
                    cur_y -= line_h
                    continue

            ax.text(
                x, cur_y, line,
                fontfamily=family, fontsize=fontsize, color=color,
                fontweight=weight, fontstyle=style,
                va="top", ha=ha, zorder=zorder,
            )
            cur_y -= line_h

        if b_idx < len(blocks) - 1:
            cur_y -= para_gap
    return cur_y


def draw_card(ax, x: float, y_bottom: float, w: float, h: float,
              facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010, zorder=2):
    patch = FancyBboxPatch(
        (x, y_bottom), w, h,
        boxstyle=f"round,pad=0.0,rounding_size={radius}",
        facecolor=facecolor, edgecolor=edgecolor, linewidth=lw, zorder=zorder,
    )
    ax.add_patch(patch)
    return patch


def draw_accent_bar(ax, x: float, y_bottom: float, h: float, color: str, w: float = 0.0045, zorder=3):
    ax.add_patch(Rectangle((x, y_bottom), w, h, facecolor=color, edgecolor="none", zorder=zorder))


def draw_cover_emblem(fig, rect):
    """Minimalist editorial botanical + 3D LiDAR contour emblem on Page 1."""
    ax = fig.add_axes(rect, facecolor=CARD)
    ax.set_xlim(0, 220)
    ax.set_ylim(210, 0)
    ax.axis("off")

    ax.add_patch(FancyBboxPatch((2, 2), 216, 206, boxstyle="round,pad=0,rounding_size=12",
                                facecolor=CARD, edgecolor=BORDER, linewidth=0.9))
    ax.add_patch(Circle((168, 44), 22, facecolor=TERRACOTTA, edgecolor="none", alpha=0.14))
    ax.add_patch(Circle((168, 44), 15, facecolor="none", edgecolor=TERRACOTTA,
                        linewidth=0.9, linestyle=(0, (2.5, 2.5)), alpha=0.7))

    xs = np.linspace(16, 204, 100)
    for idx, base_y in enumerate([132, 146, 160, 174, 187]):
        cy = base_y - 7.5 * np.sin((xs - 20) / (34.0 + idx * 4)) - 0.02 * (xs - 110)
        ax.plot(xs, cy, color=MOSS if idx < 3 else RULE, linewidth=0.95, alpha=0.55 if idx < 3 else 0.7)

    stem_verts = [(96, 148), (92, 126), (95, 102), (105, 96), (115, 102), (118, 126), (114, 148), (96, 148)]
    stem_codes = [MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
                  MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4, MplPath.CLOSEPOLY]
    ax.add_patch(PathPatch(MplPath(stem_verts, stem_codes), facecolor=WARM, edgecolor=INK, linewidth=1.25, zorder=4))

    cap_verts = [
        (54, 102),
        (56, 62), (82, 48), (105, 48),
        (128, 48), (154, 62), (156, 102),
        (134, 111), (76, 111), (54, 102),
        (54, 102),
    ]
    cap_codes = [
        MplPath.MOVETO,
        MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.CLOSEPOLY,
    ]
    ax.add_patch(PathPatch(MplPath(cap_verts, cap_codes), facecolor=BOLETUS_BROWN, edgecolor=INK, linewidth=1.25, zorder=5))
    ax.add_patch(Ellipse((86, 74), 26, 10, angle=-18, facecolor=SAND, edgecolor="none", alpha=0.22, zorder=6))

    ax.add_patch(Circle((156, 145), 4.0, facecolor=TERRACOTTA, edgecolor=CARD, linewidth=1.1, zorder=7))
    ax.add_patch(Circle((156, 145), 9.0, facecolor="none", edgecolor=TERRACOTTA, linewidth=0.8, alpha=0.5, zorder=6))
    ax.text(110, 198, "IA 3D · LiDAR 2-5 m · privacidad", fontfamily=SANS, fontsize=6.4,
            color=MUTED, ha="center", va="center")


def build_page_1(metrics: dict, total_pages: int):
    fig, ax = new_page()

    draw_card(ax, 0.068, 0.898, 0.365, 0.026, facecolor=WARM, edgecolor=BORDER, lw=0.7, radius=0.012)
    ax.text(0.080, 0.911, "Documento estratégico  ·  Plan de negocio",
            fontfamily=SANS, fontsize=7.2, fontweight="bold", color=BOLETUS_BROWN, va="center")

    draw_wordmark(fig, ax, 0.068, 0.828, fontsize=42.0, color=INK)
    ax.text(0.068, 0.808, "Boletaria research group  ·  2026",
            fontfamily=SANS, fontsize=8.0, fontweight="bold", color=BOLETUS_BROWN, va="center")
    ax.plot([0.068, 0.185], [0.794, 0.794], color=TERRACOTTA, linewidth=2.2)
    ax.plot([0.192, 0.628], [0.794, 0.794], color=BORDER, linewidth=0.7)

    cover_left_w = 0.655 - 0.068 - 0.025
    draw_wrapped(
        ax, 0.068, 0.783,
        "Plan de negocio y estrategia de captación de clientes",
        max_width=cover_left_w, fontsize=15.4, color=INK, family=SERIF_BI,
        linespacing=1.20, weight="bold", style="italic", justify=False,
    )
    draw_wrapped(
        ax, 0.068, 0.728,
        "Plataforma SaaS privada con Boletáculo®, nuestro motor basado en IA (v0.0 -> v0.4 -> v1.0), visor 3D Boletaria Studio, federación DP-FedAvg, Recolector+ con FungiTastic CV y marketplace trazable.",
        max_width=cover_left_w, fontsize=8.3, color=MUTED, family=SERIF, linespacing=1.30,
    )

    draw_cover_emblem(fig, [0.655, 0.708, 0.275, 0.214])

    ab_base = metrics.get("ablation", {}).get("baseline", {})
    ab_loyo = next((m for m in metrics.get("ablation", {}).get("module_ablation", []) if m.get("key") == "sin_calibracion_loyo"), {})
    fn_before = ab_loyo.get("fn_rate_pct", 57.1)
    fn_after = ab_base.get("fn_rate_pct", 22.0)

    draw_card(ax, 0.068, 0.552, 0.864, 0.126, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
    draw_accent_bar(ax, 0.068, 0.552, 0.126, BOLETUS_BROWN, w=0.005)
    ax.text(0.086, 0.668, "Tesis ejecutiva", fontfamily=SANS, fontsize=7.8, fontweight="bold",
            color=BOLETUS_BROWN, va="top", zorder=5)
    draw_wrapped(
        ax, 0.086, 0.648,
        f"Todo recolector sabe en qué sierras nacen los boletus, pero el éxito real ocurre a escala de 2 a 5 metros: vaguadas húmedas, sombras microtopográficas, copas LiDAR y choques térmicos locales. Boletáculo®, nuestro motor basado en IA (v0.0 -> v0.4 -> v1.0), reduce los falsos negativos del {fn_before:.1f} % al {fn_after:.1f} %, resuelve el dilema entre privacidad y aprendizaje mediante federación privada DP-FedAvg (inspirada en consorcios biomédicos como OpenFold y Melloddy, donde distintas farmacéuticas entrenan modelos comunes sin revelar sus moléculas) e integra Boletaria Studio, Recolector+ con FungiTastic CV y marketplace.",
        max_width=0.864 - 0.034, fontsize=8.1, color=SOFT, family=SERIF, linespacing=1.32,
    )

    ax.text(0.068, 0.538, "Cuatro pilares de Boletáculo®, producto y ventaja competitiva",
            fontfamily=SANS, fontsize=7.8, fontweight="bold", color=TERRACOTTA, va="top")

    pillars = [
        ("Privacidad y aprendizaje federado", MOSS,
         "Tus pines GPS jamás abandonan tu cuenta ni revelan tu comarca. Boletáculo® v0.4 agrega solo gradientes anónimos DP-FedAvg sobre curvas ambientales para mejorar sin «spoilear» zonas."),
        ("Boletáculo® y Boletaria Studio", OCEAN,
         "Evoluciona de ERA5 (v0.0) y piloto 50 m (v0.4) hacia mallas LiDAR/MDT02 de 2-5 m (v1.0) en el visor 3D Boletaria Studio con T suelo, choque térmico, copas FCC, TWI y presión humana."),
        ("Recolector+ y FungiTastic CV", TERRACOTTA,
         "Agente propio conectado en tiempo real al relieve IGN, GPS, AEMET/SAIH, afluencia y permisos; ejecuta FungiTastic CV sobre fotos de campo y detecta corrupción de datos."),
        ("Licencias QR y marketplace", OCHRE,
         "Cartera de permisos QR en 1 clic sin cobertura (evita multas de 100-3.000 EUR) conectada a un marketplace trazable con alertas de oferta 7-10 días y comisión del 9 %."),
    ]
    pw, ph = 0.420, 0.125
    positions = [(0.068, 0.390), (0.512, 0.390), (0.068, 0.250), (0.512, 0.250)]
    for (title, col, desc), (px, py) in zip(pillars, positions):
        draw_card(ax, px, py, pw, ph, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.009)
        draw_accent_bar(ax, px, py + 0.010, ph - 0.020, col, w=0.0045)
        ax.text(px + 0.018, py + ph - 0.017, title, fontfamily=SERIF_BI, fontsize=10.3,
                fontweight="bold", color=INK, va="top")
        draw_wrapped(ax, px + 0.018, py + ph - 0.043, desc, max_width=pw - 0.032, fontsize=8.0,
                     color=SOFT, family=SERIF, linespacing=1.34)

    ax.text(0.068, 0.222, "Métricas económicas y objetivo SOM año 3",
            fontfamily=SANS, fontsize=7.8, fontweight="bold", color=MUTED, va="top")
    kpis = [
        ("> 82 %", "Margen bruto SaaS", "COGS ~0,55 EUR/Pro/mes sobre ingresos recurrentes", MOSS),
        ("~100 Pro", "Break-even infraestructura", "Cubre AWS base + APIs (330 EUR/mes a 1.000 MAU)", TERRACOTTA),
        ("13.600 B2C", "+ 280 B2B SOM año 3", "160.000 usuarios registrados · ~1,15 M EUR ARR total", OCEAN),
    ]
    kw = 0.274
    for idx, (big, label, sub, col) in enumerate(kpis):
        kx = 0.068 + idx * (kw + 0.021)
        ky = 0.082
        kh = 0.120
        draw_card(ax, kx, ky, kw, kh, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.009)
        ax.plot([kx + 0.015, kx + kw - 0.015], [ky + kh - 0.008, ky + kh - 0.008], color=col, linewidth=2.4)
        ax.text(kx + 0.018, ky + kh - 0.024, big, fontfamily=SERIF_BI, fontsize=17.5,
                fontweight="bold", color=col, va="top")
        ax.text(kx + 0.018, ky + kh - 0.066, label, fontfamily=SANS, fontsize=8.1,
                fontweight="bold", color=INK, va="top")
        draw_wrapped(ax, kx + 0.018, ky + kh - 0.086, sub, max_width=kw - 0.032, fontsize=7.4,
                     color=MUTED, family=SANS, linespacing=1.28)

    ax.plot([0.068, 0.932], [0.056, 0.056], color=RULE, linewidth=0.6)
    ax.text(0.068, 0.043, "Boletaria research group · 2026 · Plan de negocio · Boletáculo®, IA geoespacial privada y SaaS",
            fontfamily=SANS, fontsize=6.9, color=MUTED, va="center")
    ax.text(0.932, 0.043, f"Página 1 de {total_pages}",
            fontfamily=SANS, fontsize=7.1, fontweight="bold", color=SOFT, ha="right", va="center")
    return fig


def build_page_2(metrics: dict, total_pages: int):
    fig, ax = new_page()
    draw_running_chrome(ax, 2, total_pages, "Propuesta de valor y privacidad")

    y = draw_section_head(
        ax, 0.910, "1", "Boletáculo®, nuestro motor basado en IA (v0.0 -> v1.0), frente a mapas de comarca",
        eyebrow="Propuesta de valor diferencial",
    )

    ab = metrics.get("ablation", {})
    ab_base = ab.get("baseline", {})
    ab_loyo = next((m for m in ab.get("module_ablation", []) if m.get("key") == "sin_calibracion_loyo"), {})
    ab_gps = next((m for m in ab.get("module_ablation", []) if m.get("key") == "sin_gps_bayesiano"), {})
    fn_before = ab_loyo.get("fn_rate_pct", 57.1)
    fn_after = ab_base.get("fn_rate_pct", 22.0)
    aut_before = ab_loyo.get("temp_aut_auc", 0.559)
    aut_after = ab_base.get("temp_aut_auc", 0.630)
    auc_0 = ab_gps.get("unseen_roc_auc_without_n0", 0.715)
    auc_64 = ab_gps.get("unseen_roc_auc_with_n64", 0.751)

    y = draw_wrapped(
        ax, 0.068, y,
        f"Todo recolector experimentado sabe en qué comarcas hay boletus; el cuello de botella está en identificar qué vaguada o ladera umbría fructifica esta semana. Boletáculo®, nuestro motor basado en IA, evoluciona de forma medible: base biofísica ERA5 (v0.0), relieve 3D/TWI (v0.1), fusión AEMET LOYO 16 años (v0.2: FN del {fn_before:.1f} % al {fn_after:.1f} %; AUC otoño {aut_before:.3f} -> {aut_after:.3f}), IA bayesiana privada y afluencia (v0.3: AUC en setales no vistos {auc_0:.3f} -> {auc_64:.3f}), federado DP-FedAvg + FungiTastic + WeatherNext 3 (v0.4) y LiDAR 2-5 m nacional (v1.0).",
        max_width=0.864, fontsize=8.35, color=SOFT, family=SERIF, linespacing=1.34, para_gap=0.004,
    )

    y -= 0.005
    table_top = y
    row_h = 0.028
    rows = [
        ("Dimensión", "Apps tradicionales de comarca", "Boletaria · motor Boletáculo®"),
        ("Resolución espacial", "Comarcal o cuadrícula gruesa (1-9 km)", "50 m actuales (v0.4) -> 2-5 m LiDAR (v1.0)"),
        ("Microtopografía 3D", "Elevación media y clima genérico", "Boletaria Studio: TWI, copas FCC, sombras y viento"),
        ("Motor predictivo IA", "Lluvia acumulada simple o reglas fijas", "Boletáculo®: T suelo + choque térmico + AEMET"),
        ("Privacidad frente a mejora", "Pines públicos o modelo estancado", "Two-World + federado privado DP-FedAvg"),
        ("Agente de campo", "Clasificador foto genérico sin contexto", "Recolector+ con GPS, IGN 3D, AEMET y FungiTastic CV"),
        ("Licencias y mercado", "Sin gestión de cotos ni salida comercial", "Cartera QR en 1 clic + marketplace trazable B2B/B2C"),
    ]
    col_x = [0.068, 0.275, 0.585]

    for r_idx, row in enumerate(rows):
        ry = table_top - (r_idx + 1) * row_h
        is_hdr = r_idx == 0
        bg = BOLETUS_BROWN if is_hdr else (CARD if r_idx % 2 == 1 else WARM)
        ax.add_patch(Rectangle((0.068, ry), 0.864, row_h, facecolor=bg, edgecolor=BORDER, linewidth=0.55, zorder=2))
        for c_idx, cell in enumerate(row):
            fg = "#FFFFFF" if is_hdr else (INK if c_idx == 0 else (MOSS if c_idx == 2 else MUTED))
            wt = "bold" if (is_hdr or c_idx in (0, 2)) else "normal"
            ax.text(col_x[c_idx] + 0.010, ry + row_h / 2, cell,
                    fontfamily=SANS, fontsize=7.5 if not is_hdr else 7.7,
                    fontweight=wt, color=fg, va="center", zorder=3)

    y = table_top - len(rows) * row_h - 0.015
    y = draw_section_head(
        ax, y, "2", "Dilema entre privacidad y evolución: aprendizaje federado privado",
        eyebrow="Mejora colectiva de Boletáculo® sin «spoilear» setales ni comarcas",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Si los hallazgos no retroalimentan el modelo global, la IA se estanca; si se envían a un servidor central, se exponen setales y se «spoilean» comarcas enteras. Un ejemplo concreto de cómo resolver este conflicto proviene del sector biomédico y farmacéutico: en consorcios como OpenFold (Ahdritz et al., Nature Methods 2024) y Melloddy (Oldenhof et al., JCIM 2023), compañías farmacéuticas competidoras colaboran entrenando modelos predictivos compartidos sin revelar jamás sus moléculas confidenciales. Aplicando ese mismo principio mediante nuestra arquitectura Two-World + DP-FedAvg, las coordenadas GPS nunca salen del usuario ni revelan su comarca; cada cliente envía solo 20 bytes/ronda de gradientes con privacidad diferencial (eps=8,0), elevando el AUC anual global de 0,691 a 0,734.",
        max_width=0.864, fontsize=8.05, color=SOFT, family=SERIF, linespacing=1.28,
    )

    diag_y0 = 0.076
    diag_h = y - diag_y0 - 0.008
    draw_card(ax, 0.068, diag_y0, 0.864, diag_h, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.010)

    lx, ly, lw, lh = 0.084, diag_y0 + 0.012, 0.354, diag_h - 0.024
    draw_card(ax, lx, ly, lw, lh, facecolor=CARD, edgecolor=MOSS, lw=1.2, radius=0.008, zorder=3)
    ax.add_patch(Rectangle((lx, ly + lh - 0.028), lw, 0.028, facecolor=MOSS, edgecolor="none", zorder=4))
    ax.text(lx + lw / 2, ly + lh - 0.014, "Mundo 1 · Boletáculo® global (propietario)",
            fontfamily=SANS, fontsize=7.2, fontweight="bold", color="#FFFFFF", ha="center", va="center", zorder=5)

    public_items = [
        ("Capas base LiDAR / MDT02", "Pendiente, copas FCC, vaguadas TWI, radiación 3D", OCEAN),
        ("Física meteo + WeatherNext 3", "AEMET/SAIH, choque térmico y curvas globales", OCHRE),
        ("Agregación DP-FedAvg privada", "20 bytes/ronda · eleva AUC global 0,691 -> 0,734", MOSS),
        ("Estudios abiertos y cero GPS", "Publicamos métricas agregadas · sin fuga territorial", SOFT),
    ]
    item_h = min(0.032, (lh - 0.044) / 4.0 - 0.004)
    item_step = (lh - 0.036) / 4.0
    for idx, (t, d, c) in enumerate(public_items):
        by = ly + lh - 0.033 - (idx + 1) * item_step + 0.004
        draw_card(ax, lx + 0.012, by, lw - 0.024, item_h, facecolor=BG, edgecolor=BORDER, lw=0.6, radius=0.005, zorder=4)
        draw_accent_bar(ax, lx + 0.012, by + 0.004, item_h - 0.008, c, w=0.004, zorder=5)
        ax.text(lx + 0.023, by + item_h * 0.66, t, fontfamily=SANS, fontsize=7.0, fontweight="bold", color=INK, va="center", zorder=5)
        ax.text(lx + 0.023, by + item_h * 0.27, d, fontfamily=SANS, fontsize=6.25, color=MUTED, va="center", zorder=5)

    bx = 0.500
    ax.plot([bx, bx], [ly + 0.008, ly + lh - 0.008], color=TERRACOTTA, linewidth=1.5, linestyle="--", zorder=4)
    draw_card(ax, bx - 0.044, ly + lh * 0.67, 0.088, 0.042, facecolor=TERRACOTTA, edgecolor=CARD, lw=1.0, radius=0.006, zorder=6)
    ax.text(bx, ly + lh * 0.67 + 0.028, "Aislamiento", fontfamily=SANS, fontsize=6.1, fontweight="bold", color="#FFFFFF", ha="center", va="center", zorder=7)
    ax.text(bx, ly + lh * 0.67 + 0.013, "zero-leak", fontfamily=SANS, fontsize=6.1, fontweight="bold", color="#FFFFFF", ha="center", va="center", zorder=7)

    # Top arrow: Mundo 1 -> Mundo 2 (Prior Boletáculo)
    arr_r_y = ly + lh * 0.38 + 0.019
    arr_r = FancyArrowPatch((lx + lw + 0.002, arr_r_y), (0.562 - 0.002, arr_r_y),
                            arrowstyle="-|>", mutation_scale=10.5, linewidth=1.4, color=OCEAN, zorder=5)
    ax.add_patch(arr_r)
    draw_card(ax, bx - 0.044, ly + lh * 0.38, 0.088, 0.038, facecolor=WARM, edgecolor=OCEAN, lw=0.75, radius=0.005, zorder=6)
    ax.text(bx, arr_r_y, "Lectura prior\nBoletáculo® (->)", fontfamily=SANS, fontsize=5.8, color=OCEAN, fontweight="bold", ha="center", va="center", zorder=7)

    # Bottom arrow: Mundo 2 -> Mundo 1 (DP-FedAvg anonymous gradients)
    arr_l_y = ly + lh * 0.09 + 0.020
    arr_l = FancyArrowPatch((0.562 - 0.002, arr_l_y), (lx + lw + 0.002, arr_l_y),
                            arrowstyle="-|>", mutation_scale=10.5, linewidth=1.4, color=MOSS, zorder=5)
    ax.add_patch(arr_l)
    draw_card(ax, bx - 0.044, ly + lh * 0.09, 0.088, 0.040, facecolor=WARM, edgecolor=MOSS, lw=0.75, radius=0.005, zorder=6)
    ax.text(bx, arr_l_y, "(<-) DP-FedAvg\nsin GPS/comarca", fontfamily=SANS, fontsize=5.7, color=MOSS, fontweight="bold", ha="center", va="center", zorder=7)

    rx, ry, rw, rh = 0.562, ly, 0.354, lh
    draw_card(ax, rx, ry, rw, rh, facecolor=CARD, edgecolor=BOLETUS_BROWN, lw=1.2, radius=0.008, zorder=3)
    ax.add_patch(Rectangle((rx, ry + rh - 0.028), rw, 0.028, facecolor=BOLETUS_BROWN, edgecolor="none", zorder=4))
    ax.text(rx + rw / 2, ry + rh - 0.014, "Mundo 2 · Entorno privado del usuario",
            fontfamily=SANS, fontsize=7.2, fontweight="bold", color="#FFFFFF", ha="center", va="center", zorder=5)

    private_items = [
        ("Chinchetas GPS personales", "Cifradas por usuario · jamás salen ni revelan zona", BOLETUS_BROWN),
        ("Ajuste bayesiano local (v0.3)", "Aprende tu microhábitat (AUC 0,715 -> 0,751)", TERRACOTTA),
        ("Privacidad diferencial (DP)", "Añade ruido gaussiano antes de enviar gradientes", MOSS),
        ("Sin «spoiling» ni cruces", "Imposible reconstruir setales, fechas o comarcas", OCEAN),
    ]
    for idx, (t, d, c) in enumerate(private_items):
        by = ry + rh - 0.033 - (idx + 1) * item_step + 0.004
        draw_card(ax, rx + 0.012, by, rw - 0.024, item_h, facecolor=BG, edgecolor=BORDER, lw=0.6, radius=0.005, zorder=4)
        draw_accent_bar(ax, rx + 0.012, by + 0.004, item_h - 0.008, c, w=0.004, zorder=5)
        ax.text(rx + 0.023, by + item_h * 0.66, t, fontfamily=SANS, fontsize=7.0, fontweight="bold", color=INK, va="center", zorder=5)
        ax.text(rx + 0.023, by + item_h * 0.27, d, fontfamily=SANS, fontsize=6.25, color=MUTED, va="center", zorder=5)

    return fig


def build_page_3(total_pages: int):
    """Page 3: Mobile App Renders (Recolector+ + FungiTastic CV + 3D Map) & 3 Feature Callouts."""
    fig, ax = new_page()
    draw_running_chrome(ax, 3, total_pages, "Producto móvil · renders de la app y Recolector+")

    y = draw_section_head(
        ax, 0.910, "3", "Renders de la app móvil: Boletaria Studio, Recolector+ y FungiTastic CV",
        eyebrow="Experiencia integrada en campo y trazabilidad",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Boletaria unifica en tres pantallas nativas (iOS / Android) toda la operativa del recolector y del restaurante: el visor 3D Boletaria Studio impulsado por Boletáculo®, nuestro motor basado en IA (v0.4 -> v1.0), con presión humana y setales privados offline; nuestro agente Recolector+ conectado en tiempo real al relieve IGN, GPS, AEMET, afluencia, permisos y FungiTastic CV; y cartera QR + marketplace trazable.",
        max_width=0.864, fontsize=8.5, color=SOFT, family=SERIF, linespacing=1.35,
    )

    img = mpimg.imread(str(APP_RENDERS_PATH))
    img_h_px, img_w_px = img.shape[0], img.shape[1]
    aspect = img_w_px / float(img_h_px)

    card_x = 0.068
    card_w = 0.864
    pad_x = 0.012
    pad_y = 0.012
    img_w_ax = card_w - 2 * pad_x
    img_w_in = img_w_ax * A4_W
    img_h_in = img_w_in / aspect
    img_h_ax = img_h_in / A4_H

    card_h = img_h_ax + 2 * pad_y
    card_top = y - 0.010
    card_bot = card_top - card_h

    draw_card(ax, card_x, card_bot, card_w, card_h, facecolor=CARD, edgecolor=BORDER, lw=0.9, radius=0.010, zorder=2)
    img_ax = fig.add_axes([card_x + pad_x, card_bot + pad_y, img_w_ax, img_h_ax], facecolor=BG)
    img_ax.imshow(img, interpolation="lanczos")
    img_ax.axis("off")

    feat_top = card_bot - 0.020
    ax.text(0.068, feat_top, "Capacidades móviles integradas en los renders",
            fontfamily=SANS, fontsize=7.8, fontweight="bold", color=TERRACOTTA, va="top")

    box_top = feat_top - 0.018
    box_bot = 0.080
    box_h = box_top - box_bot
    bw = 0.274

    features = [
        ("1. Boletaria Studio y Boletáculo®", MOSS,
         "• Visor 3D Boletaria Studio sobre Boletáculo® (50 m -> v1.0 LiDAR 2-5 m) con potencial, choque térmico, TWI y T suelo.\n• Capa de afluencia humana (distancia a parking + presión) para evitar laderas saturadas.\n• Setales privados cifrados y mapas comarcales descargados 100 % offline sin cobertura."),
        ("2. Recolector+ y FungiTastic CV", OCEAN,
         "• Agente propio conectado en tiempo real al relieve IGN, GPS, AEMET/SAIH, afluencia y permisos.\n• Ejecuta FungiTastic CV sobre fotos de campo (especie, alerta tóxicas y control de corrupción).\n• Backend LLM aún abierto: APIs privadas (Gemini, Claude, OpenAI) o modelo open-weights en cloud propio."),
        ("3. Licencias QR y marketplace", TERRACOTTA,
         "• Cartera de permisos municipales con código QR y geovalla en vivo para evitar multas de 100-3.000 EUR.\n• Renovación de pase diario en 1 clic (Apple Pay / Google Pay) en caché offline.\n• Publicación directa de lotes con pasaporte GPS + CV hacia restaurantes B2B y particulares."),
    ]
    for idx, (ft, fc, fd) in enumerate(features):
        bx = 0.068 + idx * (bw + 0.021)
        draw_card(ax, bx, box_bot, bw, box_h, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.009)
        draw_accent_bar(ax, bx, box_bot + box_h - 0.007, 0.007, fc, w=bw)
        ax.text(bx + 0.013, box_bot + box_h - 0.018, ft, fontfamily=SERIF_BI, fontsize=8.5,
                fontweight="bold", color=INK, va="top")
        draw_wrapped(ax, bx + 0.013, box_bot + box_h - 0.043, fd, max_width=bw - 0.024,
                     fontsize=7.45, color=SOFT, family=SERIF, linespacing=1.28, para_gap=0.004)

    return fig


def build_page_4_mobile_gnss_cv(total_pages: int):
    """Page 4: Mobile GNSS Localization Under Canopy & In-App New Boletus Identification Flow."""
    fig, ax = new_page()
    draw_running_chrome(ax, 4, total_pages, "Geolocalización móvil y captura visual en campo")

    y = draw_section_head(
        ax, 0.914, "4",
        "Localización móvil bajo bosque e identificación de un nuevo boletus en la app",
        eyebrow="Tecnología embarcada en smartphone (iOS / Android) y Recolector+",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "El teléfono móvil del recolector concentra dos procesos críticos sobre el terreno: fijar la coordenada exacta del setal bajo masa arbórea (donde la señal GNSS sufre multitrayecto) y validar visualmente la especie antes de recolectar o entrenar la capa bayesiana privada de Boletáculo®, nuestro motor basado en IA.",
        max_width=0.864, fontsize=8.1, color=SOFT, family=SERIF, linespacing=1.30,
    )
    y -= 0.010

    # Two main feature cards side-by-side
    top_y = y
    box_h = 0.308
    bw = 0.422
    # Left Card: Mobile GNSS Technology
    draw_card(ax, 0.068, top_y - box_h, bw, box_h, facecolor=CARD, edgecolor=OCEAN, lw=0.95, radius=0.010)
    draw_accent_bar(ax, 0.068, top_y - 0.008, 0.008, OCEAN, w=bw)
    ax.text(0.084, top_y - 0.020, "4.1 Tecnología de localización móvil en monte",
            fontfamily=SERIF_BI, fontsize=9.1, fontweight="bold", color=OCEAN, va="top")
    draw_wrapped(
        ax, 0.084, top_y - 0.044,
        "• Receptor GNSS multibanda (L1/L5): combina constelaciones GPS, Galileo, GLONASS y BeiDou para mitigar rebotes en troncos y laderas encajadas.\n"
        "• Fusión inercial y barométrica: sensores IMU y magnetómetro mantienen el rumbo cuando el usuario camina lento bajo hayas o castaños densos.\n"
        "• Proyección altimétrica sobre IGN MDT02/05: descartamos la cota Z bruta del teléfono (error ±10-25 m) proyectando lat/lon sobre la malla oficial (precisión vertical ±0,2-0,5 m).\n"
        "• Geovalla legal offline y privacidad: verifica al instante límites de Parques Nacionales y cotos descargados, guardando la chincheta con 0 bytes GPS enviados fuera de tu cuenta.",
        max_width=bw - 0.030, fontsize=7.4, color=SOFT, family=SERIF, linespacing=1.24, para_gap=0.004,
    )

    # Right Card: In-app Boletus identification workflow
    rx = 0.510
    draw_card(ax, rx, top_y - box_h, bw, box_h, facecolor=CARD, edgecolor=MOSS, lw=0.95, radius=0.010)
    draw_accent_bar(ax, rx, top_y - 0.008, 0.008, MOSS, w=bw)
    ax.text(rx + 0.016, top_y - 0.020, "4.2 Identificación de un nuevo boletus en la app",
            fontfamily=SERIF_BI, fontsize=9.1, fontweight="bold", color=MOSS, va="top")
    draw_wrapped(
        ax, rx + 0.016, top_y - 0.044,
        "• 1. Captura guiada (Recolector+): el usuario fotografía sombrero, poros y pie desde la app móvil; el visor extrae coordenadas GNSS + EXIF en local.\n"
        "• 2. Clasificación visual FungiTastic CV: red ConvNeXt-Base adaptada por Transfer Learning a especies ibéricas (rescata B. aereus de 0 % a 50,0 %; B. pinophilus 75 % Top-1 / 100 % Top-3).\n"
        "• 3. Puerta de seguridad tóxicas (100 %): descarta sin falsos comestibles Rubroboletus satanas, Caloboletus calopus y Tylopilus felleus antes de la cesta.\n"
        "• 4. Registro integral en 1 toque: crea la chincheta privada (calibrando Boletáculo® en 180 m) y permite anotar los kilos recolectados en el diario de cestas.",
        max_width=bw - 0.030, fontsize=7.4, color=SOFT, family=SERIF, linespacing=1.24, para_gap=0.004,
    )

    # Pipeline strip
    pipe_top = top_y - box_h - 0.016
    pipe_h = 0.104
    draw_card(ax, 0.068, pipe_top - pipe_h, 0.864, pipe_h, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.009)
    ax.text(0.084, pipe_top - 0.011, "Flujo móvil en campo (offline-first, < 1 s en CPU / NPU del dispositivo o servidor privado)",
            fontfamily=SANS, fontsize=7.1, fontweight="bold", color=TERRACOTTA, va="top")
    steps = [
        ("1. GNSS + IMU", "Lat/Lon + cota IGN\nCEP50 5-15 m", OCEAN),
        ("2. Foto FungiTastic", "266 ms/foto CPU\nMacro-F1 57,9 %", MOSS),
        ("3. Filtro seguridad", "100 % rechazo\ntóxicas/amargas", TERRACOTTA),
        ("4. Geovalla y QR", "Comprueba permiso\ny cupo diario kg", OCHRE),
        ("5. Boletáculo®", "Calibra radio 180 m\n0 B GPS compartidos", BOLETUS_BROWN),
    ]
    sw = 0.150
    sgap = 0.014
    sx0 = 0.082
    sy0 = pipe_top - pipe_h + 0.011
    sh = 0.060
    for idx_s, (st_t, st_d, st_c) in enumerate(steps):
        sx = sx0 + idx_s * (sw + sgap)
        draw_card(ax, sx, sy0, sw, sh, facecolor=CARD, edgecolor=st_c, lw=0.9, radius=0.007)
        ax.text(sx + sw / 2, sy0 + sh - 0.011, st_t, fontfamily=SANS, fontsize=6.6, fontweight="bold", color=st_c, ha="center", va="top")
        ax.text(sx + sw / 2, sy0 + 0.013, st_d, fontfamily=SANS, fontsize=5.9, color=SOFT, ha="center", va="bottom", linespacing=1.22)
        if idx_s < len(steps) - 1:
            ax.annotate("", xy=(sx + sw + sgap - 0.002, sy0 + sh / 2), xytext=(sx + sw + 0.002, sy0 + sh / 2),
                        arrowprops=dict(arrowstyle="->", color=MUTED, lw=1.0))

    # Bottom table: GNSS canopy sensitivity summary (investor concise view -> full study in Tech Paper)
    tbl_top = pipe_top - pipe_h - 0.018
    ax.text(0.068, tbl_top, "Precisión esperada de ubicación móvil por entorno forestal y mitigación en Boletáculo®",
            fontfamily=SANS, fontsize=7.3, fontweight="bold", color=INK, va="top")
    rows = [
        ("Entorno en sierra", "CEP50 / CEP95 horiz.", "Cota móvil -> IGN", "Impacto en Boletáculo® (radio 180 m)"),
        ("Cielo abierto / claro de pinar", "2 - 4 m / 5 - 8 m", "±8 m -> ±0,2 m", "Despreciable (< 5 % de radio 180 m)"),
        ("Pinar montano (P. sylvestris)", "5 - 10 m / 12 - 18 m", "±15 m -> ±0,3 m", "Absorbido en ventana 150 m y 180 m"),
        ("Hayedo / barranco cerrado", "10 - 18 m / 20 - 35 m", "±25 m -> ±0,5 m", "Promediado 10 s + vecindad (+0,116 AUC)"),
    ]
    rt_y = tbl_top - 0.018
    rh = 0.038
    cx = [0.068, 0.286, 0.466, 0.628]
    for r_idx, row in enumerate(rows):
        ry = rt_y - (r_idx + 1) * rh
        is_hdr = r_idx == 0
        bg = MOSS if is_hdr else (CARD if r_idx % 2 == 1 else WARM)
        ax.add_patch(Rectangle((0.068, ry), 0.864, rh, facecolor=bg, edgecolor=BORDER, lw=0.55))
        for c_idx, val in enumerate(row):
            fg = "#FFFFFF" if is_hdr else (INK if c_idx == 0 else SOFT)
            wt = "bold" if (is_hdr or c_idx == 0) else "normal"
            ax.text(cx[c_idx] + 0.008, ry + rh / 2, val, fontfamily=SANS,
                    fontsize=6.55 if not is_hdr else 6.7, fontweight=wt, color=fg, va="center")

    draw_card(ax, 0.068, 0.074, 0.864, 0.066, facecolor=WARM, edgecolor=TERRACOTTA, lw=0.8, radius=0.008)
    draw_wrapped(
        ax, 0.084, 0.128,
        "Ventaja estratégica de producto: al unir localización L1/L5 ajustada a MDT IGN, validación fotográfica FungiTastic (100 % descarte de tóxicas) y registro de colecta en la misma pantalla de campo, cada nuevo hallazgo mejora la experiencia privada del recolector sin sacrificar la integridad científica del modelo (análisis completo de sensibilidad GNSS disponible en el Paper técnico de Tecnología).",
        max_width=0.832, fontsize=7.4, color=SOFT, family=SERIF, linespacing=1.26,
    )
    return fig


def build_page_4(metrics: dict, total_pages: int):
    """Page 5: Human-Pressure Model (Morcuera Tue vs Sat) + Intuitive 6-Pin Morcuera Classifier Demo."""
    fig, ax = new_page()
    draw_running_chrome(ax, 5, total_pages, "Afluencia y demo real en La Morcuera")

    crowd = metrics.get("integrity", {}).get("crowding_study", {})
    clf = metrics.get("integrity", {}).get("corruption_classifier", {})
    morcuera = metrics.get("morcuera", {})
    bins = crowd.get("walk_time_bins", [])
    enrich_15 = bins[0].get("sampling_enrichment", 8.99) if bins else 8.99
    gbif_30 = crowd.get("gbif_within_30min_pct", 15.4)
    bg_30 = crowd.get("bg_within_30min_pct", 2.7)
    auc_acc = crowd.get("accessibility_bias_roc_auc", 0.678)

    y = draw_section_head(
        ax, 0.914, "4", "Modelo validado de afluencia humana y comparativa en La Morcuera",
        eyebrow="Presión recolectora en campo y telemetría legal",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        f"Siguiendo estudios revisados por pares (de Frutos et al., 2019; Wood et al., 2013; Tobler, 1993), validamos sobre n={crowd.get('n_sightings', 91)} citas que las zonas a < 15 min de parkings concentran {enrich_15:.2f}x más muestreo ({gbif_30:.1f} % a < 30 min frente a {bg_30:.1f} % del bosque; ROC-AUC = {auc_acc:.3f}). Boletaria combina caminata Tobler desde parkings OSM, multiplicador de calendario, aforadores DGT y reportes de validadores (sin scraping de Google Maps Popular Times, fuera de Places API y contra ToS).",
        max_width=0.864, fontsize=8.0, color=SOFT, family=SERIF, linespacing=1.28,
    )

    # Martes vs Sábado Comparativa en Puerto de la Morcuera (2 cards side-by-side)
    y -= 0.006
    ax.text(0.068, y, "Experimento real en Puerto de la Morcuera: impacto de afluencia (martes frente a sábado)",
            fontfamily=SANS, fontsize=7.4, fontweight="bold", color=BOLETUS_BROWN, va="top")
    y -= 0.014
    exp_list = morcuera.get("crowding_experiment_morcuera", [])
    lad_a = exp_list[0] if len(exp_list) > 0 else {}
    lad_b = exp_list[1] if len(exp_list) > 1 else {}

    a_tue = lad_a.get("tuesday", {}).get("effective_suitability", 0.6597) * 100.0
    a_sat = lad_a.get("saturday", {}).get("effective_suitability", 0.4579) * 100.0
    a_drop = lad_a.get("drop_saturday_vs_tuesday_pct", 30.6)
    a_walk = lad_a.get("walk_min", 14.6)

    b_tue = lad_b.get("tuesday", {}).get("effective_suitability", 0.9003) * 100.0
    b_sat = lad_b.get("saturday", {}).get("effective_suitability", 0.7086) * 100.0
    b_drop = lad_b.get("drop_saturday_vs_tuesday_pct", 21.3)
    b_walk = lad_b.get("walk_min", 75.8)

    cw = 0.422
    ch = 0.092
    cy = y - ch
    def fmt_es(val: float, decimals: int = 1) -> str:
        return f"{val:.{decimals}f}".replace(".", ",")

    compare_cards = [
        (f"Ladera A: cerca del parking ({fmt_es(a_walk)} min a pie)", TERRACOTTA,
         f"Martes: {fmt_es(a_tue)} %  ->  Sábado: {fmt_es(a_sat)} %   (caída -{fmt_es(a_drop)} %)",
         "Alta competencia de fin de semana junto al Puerto de la Morcuera: la probabilidad efectiva cae por debajo del 50 %, avisando a Recolector+ de sobreexplotación."),
        (f"Ladera B: vaguada remota ({fmt_es(b_walk)} min a pie)", MOSS,
         f"Martes: {fmt_es(b_tue)} %  ->  Sábado: {fmt_es(b_sat)} %   (caída -{fmt_es(b_drop)} %)",
         "A > 1 hora del aparcamiento, el rodal preserva un potencial útil del 70,9 % incluso en sábado, guiando al usuario hacia zonas productivas sin masificación."),
    ]
    for idx, (ct, cc, c_stat, cd) in enumerate(compare_cards):
        cx = 0.068 + idx * (cw + 0.020)
        draw_card(ax, cx, cy, cw, ch, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.008)
        draw_accent_bar(ax, cx, cy + 0.008, ch - 0.016, cc, w=0.0045)
        ax.text(cx + 0.015, cy + ch - 0.010, ct, fontfamily=SANS, fontsize=7.3, fontweight="bold", color=INK, va="top")
        ax.text(cx + 0.015, cy + ch - 0.028, c_stat, fontfamily=SANS, fontsize=7.6, fontweight="bold", color=cc, va="top")
        draw_wrapped(ax, cx + 0.015, cy + ch - 0.046, cd, max_width=cw - 0.028, fontsize=7.15,
                     color=SOFT, family=SERIF, linespacing=1.22)

    # Bottom Section: Intuitive 6-Pin Morcuera / Lozoya Data Corruption Classifier
    y = cy - 0.018
    y = draw_section_head(
        ax, y, "5", "Clasificador de corrupción de datos (0-100 %): ejemplo La Morcuera y Lozoya",
        eyebrow="Protección frente a corrupción de datos y falsa ubicación",
    )

    clf_auc = clf.get("roc_auc", 1.0)
    clf_brier = clf.get("brier_score", 0.0056)
    q_corr = clf.get("quarantine_rate_corrupted_pct", 100.0)
    fq_leg = clf.get("false_quarantine_legitimate_pct", 1.1)

    y = draw_wrapped(
        ax, 0.068, y,
        f"Sin fórmulas opacas: cada pin se contrasta automáticamente frente a 7 pistas lógicas (árbol huésped MFE25, suelo, helada/clima, metadatos EXIF, foto FungiTastic CV, historial y ráfaga anómala). Resultado global: ROC-AUC {clf_auc:.3f}, Brier {clf_brier:.4f}, {q_corr:.1f} % de trampas bloqueadas y solo {fq_leg:.1f} % de falsa cuarentena. Así decide el sistema sobre 6 puntos reales entre Puerto de la Morcuera y el Valle del Lozoya:",
        max_width=0.864, fontsize=8.0, color=SOFT, family=SERIF, linespacing=1.28,
    )

    # 6-Pin Scorecard Table from morcuera_classifier_demo.json
    pins = morcuera.get("pins", [])
    table_top = y - 0.008
    row_h = 0.044
    hdr_h = 0.028
    col_x = [0.068, 0.285, 0.375, 0.475, 0.560]
    col_w = [0.217, 0.090, 0.100, 0.085, 0.372]

    headers = ("Punto real (Morcuera / Lozoya)", "P(corrup.)", "Decisión", "Peso cal.", "Diagnóstico intuitivo")
    ry_hdr = table_top - hdr_h
    ax.add_patch(Rectangle((0.068, ry_hdr), 0.864, hdr_h, facecolor=BOLETUS_BROWN, edgecolor=BORDER, linewidth=0.55, zorder=2))
    for c_idx, htxt in enumerate(headers):
        ax.text(col_x[c_idx] + 0.007, ry_hdr + hdr_h / 2, htxt, fontfamily=SANS, fontsize=7.1,
                fontweight="bold", color="#FFFFFF", va="center", zorder=3)

    decision_labels = {
        "confiable": ("Confiable", MOSS),
        "revision": ("Revisión", OCHRE),
        "cuarentena": ("Cuarentena", TERRACOTTA),
    }

    for r_idx, pin in enumerate(pins[:6]):
        ry = ry_hdr - (r_idx + 1) * row_h
        bg = CARD if r_idx % 2 == 0 else WARM
        ax.add_patch(Rectangle((0.068, ry), 0.864, row_h, facecolor=bg, edgecolor=BORDER, linewidth=0.55, zorder=2))
        dec_txt, dec_col = decision_labels.get(pin.get("decision", ""), (pin.get("decision", ""), SOFT))

        lbl = pin.get("short_label", f"{pin.get('id', '')} · {pin.get('title', '')}")
        prob_str = f"{pin.get('corruption_prob_pct', 0.0):.1f} %".replace(".", ",")
        wt_str = f"{pin.get('calibration_weight', 0.0):.3f}".replace(".", ",")
        story = pin.get("story", "")

        # Column 0 wrapped
        w_lbl = wrap_text_to_width(lbl, col_w[0] - 0.012, SANS, 6.85, "bold", "normal")[0]
        ax.text(col_x[0] + 0.006, ry + row_h / 2, w_lbl, fontfamily=SANS, fontsize=6.85,
                fontweight="bold", color=INK, va="center", linespacing=1.18, zorder=3)
        # Col 1, 2, 3
        ax.text(col_x[1] + 0.006, ry + row_h / 2, prob_str, fontfamily=SANS, fontsize=7.2,
                fontweight="bold", color=dec_col, va="center", zorder=3)
        ax.text(col_x[2] + 0.006, ry + row_h / 2, dec_txt, fontfamily=SANS, fontsize=7.1,
                fontweight="bold", color=dec_col, va="center", zorder=3)
        ax.text(col_x[3] + 0.006, ry + row_h / 2, wt_str, fontfamily=SANS, fontsize=7.0,
                color=SOFT, va="center", zorder=3)
        # Col 4 wrapped intuitive story
        w_story = wrap_text_to_width(story, col_w[4] - 0.014, SERIF, 6.85, "normal", "normal")[0]
        ax.text(col_x[4] + 0.007, ry + row_h / 2, w_story, fontfamily=SERIF, fontsize=6.85,
                color=SOFT, va="center", linespacing=1.18, zorder=3)

    return fig


def build_page_5(total_pages: int):
    """Page 5: Municipal Licenses (1-Click Pass) + Traceable Marketplace Ecosystem."""
    fig, ax = new_page()
    draw_running_chrome(ax, 6, total_pages, "Licencias municipales y marketplace")

    y = draw_section_head(
        ax, 0.912, "6", "Licencias municipales en 1 clic: retención, cumplimiento y CAC ~0",
        eyebrow="Acelerador legal y puerta de distribución",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "La recolección en España está fragmentada en decenas de acotados municipales y autonómicos con reglas cambiantes (Micocyl en Castilla y León, Rascafría, Canencia, Miraflores y reservas locales). Recolectar sin pase vigente o cruzar el límite de un parque nacional expone al usuario a sanciones de 100 a 3.000 EUR y decomiso de la cesta. Boletaria convierte esta fricción en ventaja de producto y captación.",
        max_width=0.864, fontsize=8.45, color=SOFT, family=SERIF, linespacing=1.34,
    )

    y -= 0.008
    lic_h = 0.120
    lic_y = y - lic_h
    kw = 0.274
    lic_cards = [
        ("Geovalla de PN y coto en tiempo real", OCEAN,
         "Boletaria Studio avisa al instante si el usuario cruza de un monte acotado a un parque nacional o zona de reserva restringida."),
        ("Pase diario QR en 1 clic offline", MOSS,
         "Compra/renovación integrada con Apple Pay o Google Pay y cartera QR en caché local: válida ante guardas aunque no haya cobertura."),
        ("Distribución CAC ~0 vía QR en cotos", TERRACOTTA,
         "Acuerdos con ayuntamientos para imprimir nuestro QR en los permisos oficiales: cada recolector legal descubre la app sin coste de marketing."),
    ]
    for idx, (lt, lc, ld) in enumerate(lic_cards):
        lx = 0.068 + idx * (kw + 0.021)
        draw_card(ax, lx, lic_y, kw, lic_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
        draw_accent_bar(ax, lx, lic_y + lic_h - 0.006, 0.006, lc, w=kw)
        ax.text(lx + 0.013, lic_y + lic_h - 0.016, lt, fontfamily=SANS, fontsize=7.4, fontweight="bold", color=INK, va="top")
        draw_wrapped(ax, lx + 0.013, lic_y + lic_h - 0.038, ld, max_width=kw - 0.026, fontsize=7.5,
                     color=SOFT, family=SERIF, linespacing=1.30)

    y = lic_y - 0.020
    y = draw_section_head(
        ax, y, "7", "Marketplace trazable: del bosque al restaurante en < 24 h",
        eyebrow="Monetización transaccional (B2B y B2C)",
    )

    diag_h = 0.295
    diag_y = y - diag_h - 0.004
    draw_card(ax, 0.068, diag_y, 0.864, diag_h, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.088, diag_y + diag_h - 0.015, "Diagrama del marketplace trazable de tres lados",
            fontfamily=SANS, fontsize=7.7, fontweight="bold", color=BOLETUS_BROWN, va="top")

    nx1, ny1, nw1, nh1 = 0.090, diag_y + 0.060, 0.215, 0.155
    draw_card(ax, nx1, ny1, nw1, nh1, facecolor=CARD, edgecolor=MOSS, lw=1.3, radius=0.009, zorder=4)
    ax.add_patch(Rectangle((nx1, ny1 + nh1 - 0.030), nw1, 0.030, facecolor=MOSS, edgecolor="none", zorder=5))
    ax.text(nx1 + nw1 / 2, ny1 + nh1 - 0.015, "Recolectores con licencia",
            fontfamily=SANS, fontsize=7.2, fontweight="bold", color="#FFFFFF", ha="center", va="center", zorder=6)
    draw_wrapped(ax, nx1 + 0.012, ny1 + nh1 - 0.042,
                 "• Permiso QR coto verificado\n• Lote con foto CV + GPS zona\n• Peso, calibre y hora corte\n• Cobro directo garantizado",
                 max_width=nw1 - 0.024, fontsize=7.1, color=SOFT, family=SANS, linespacing=1.30, para_gap=0.002)

    hx, hy, hw, hh = 0.382, diag_y + 0.045, 0.236, 0.185
    draw_card(ax, hx, hy, hw, hh, facecolor=CARD, edgecolor=TERRACOTTA, lw=1.6, radius=0.011, zorder=4)
    ax.add_patch(Rectangle((hx, hy + hh - 0.033), hw, 0.033, facecolor=BOLETUS_BROWN, edgecolor="none", zorder=5))
    ax.text(hx + hw / 2, hy + hh - 0.0165, "Boletaria: trazabilidad y escrow",
            fontfamily=SANS, fontsize=7.2, fontweight="bold", color="#FFFFFF", ha="center", va="center", zorder=6)
    draw_wrapped(ax, hx + 0.013, hy + hh - 0.044,
                 "• Pasaporte GPS + CV + permiso\n• Escrow hasta recepción conforme\n• Frescura < 24 h sin mayoristas\n• Alertas oferta chefs 7-10 días",
                 max_width=hw - 0.026, fontsize=7.1, color=INK, family=SANS, linespacing=1.30, para_gap=0.002)
    draw_card(ax, hx + 0.022, hy + 0.012, hw - 0.044, 0.034, facecolor=TERRACOTTA, edgecolor="none", radius=0.006, zorder=5)
    ax.text(hx + hw / 2, hy + 0.029, "Comisión 9 % (rango 8-12 %)",
            fontfamily=SANS, fontsize=7.3, fontweight="bold", color="#FFFFFF", ha="center", va="center", zorder=6)

    rx2, ry2, rw2, rh2 = 0.695, diag_y + 0.145, 0.215, 0.115
    draw_card(ax, rx2, ry2, rw2, rh2, facecolor=CARD, edgecolor=OCHRE, lw=1.3, radius=0.009, zorder=4)
    ax.add_patch(Rectangle((rx2, ry2 + rh2 - 0.028), rw2, 0.028, facecolor=OCHRE, edgecolor="none", zorder=5))
    ax.text(rx2 + rw2 / 2, ry2 + rh2 - 0.014, "Restaurantes (B2B)",
            fontfamily=SANS, fontsize=7.2, fontweight="bold", color="#FFFFFF", ha="center", va="center", zorder=6)
    draw_wrapped(ax, rx2 + 0.012, ry2 + rh2 - 0.038,
                 "• SaaS 59 EUR/mes + pedidos\n• Olas oferta 7-10d anticipación\n• Factura + pasaporte sanitario",
                 max_width=rw2 - 0.024, fontsize=7.1, color=SOFT, family=SANS, linespacing=1.30)

    rx3, ry3, rw3, rh3 = 0.695, diag_y + 0.018, 0.215, 0.115
    draw_card(ax, rx3, ry3, rw3, rh3, facecolor=CARD, edgecolor=OCEAN, lw=1.3, radius=0.009, zorder=4)
    ax.add_patch(Rectangle((rx3, ry3 + rh3 - 0.028), rw3, 0.028, facecolor=OCEAN, edgecolor="none", zorder=5))
    ax.text(rx3 + rw3 / 2, ry3 + rh3 - 0.014, "Particulares (B2C)",
            fontfamily=SANS, fontsize=7.2, fontweight="bold", color="#FFFFFF", ha="center", va="center", zorder=6)
    draw_wrapped(ax, rx3 + 0.012, ry3 + rh3 - 0.038,
                 "• Compra directa de cestas\n• Especie verificada por IA CV\n• Origen sierra y entrega < 24 h",
                 max_width=rw3 - 0.024, fontsize=7.1, color=SOFT, family=SANS, linespacing=1.30)

    ax.add_patch(FancyArrowPatch((nx1 + nw1 + 0.004, ny1 + nh1 * 0.65), (hx - 0.004, hy + hh * 0.65),
                                 arrowstyle="-|>", mutation_scale=11, lw=1.4, color=MOSS, zorder=6))
    ax.text((nx1 + nw1 + hx) / 2, ny1 + nh1 * 0.65 + 0.012, "Lotes +\nlicencia",
            fontfamily=SANS, fontsize=6.5, fontweight="bold", color=MOSS, ha="center", va="bottom")

    ax.add_patch(FancyArrowPatch((hx - 0.004, hy + hh * 0.35), (nx1 + nw1 + 0.004, ny1 + nh1 * 0.35),
                                 arrowstyle="-|>", mutation_scale=11, lw=1.4, color=TERRACOTTA, zorder=6))
    ax.text((nx1 + nw1 + hx) / 2, ny1 + nh1 * 0.35 - 0.010, "Escrow +\ndemanda",
            fontfamily=SANS, fontsize=6.5, fontweight="bold", color=TERRACOTTA, ha="center", va="top")

    ax.add_patch(FancyArrowPatch((hx + hw + 0.004, hy + hh * 0.72), (rx2 - 0.004, ry2 + rh2 * 0.50),
                                 arrowstyle="-|>", mutation_scale=11, lw=1.4, color=OCHRE, zorder=6))
    ax.text((hx + hw + rx2) / 2, ry2 + rh2 * 0.50 + 0.016, "Alertas 7-10d\n& lotes",
            fontfamily=SANS, fontsize=6.5, fontweight="bold", color=OCHRE, ha="center", va="bottom")

    ax.add_patch(FancyArrowPatch((hx + hw + 0.004, hy + hh * 0.28), (rx3 - 0.004, ry3 + rh3 * 0.50),
                                 arrowstyle="-|>", mutation_scale=11, lw=1.4, color=OCEAN, zorder=6))
    ax.text((hx + hw + rx3) / 2, ry3 + rh3 * 0.50 - 0.016, "Cestas < 24 h\ntrazables",
            fontfamily=SANS, fontsize=6.5, fontweight="bold", color=OCEAN, ha="center", va="top")

    vp_top = diag_y - 0.014
    vp_y = 0.078
    vp_h = vp_top - vp_y
    actors = [
        ("Restaurantes B2B", OCHRE,
         "Planifican carta 7-10 días antes gracias al motor de floradas de Boletáculo®; reciben producto < 24 h con factura y pasaporte sanitario."),
        ("Particulares gourmet", OCEAN,
         "Compran boletus silvestres frescos con doble validación (FungiTastic CV + validador oficial) y origen certificado."),
        ("Vendedores con licencia", MOSS,
         "Monetizan excedentes legales con retención en escrow y una comisión justa del 9 % frente al canal mayorista opaco."),
    ]
    for idx, (at, ac, ad) in enumerate(actors):
        ax_pos = 0.068 + idx * (kw + 0.021)
        draw_card(ax, ax_pos, vp_y, kw, vp_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
        draw_accent_bar(ax, ax_pos, vp_y + 0.008, vp_h - 0.016, ac, w=0.004)
        ax.text(ax_pos + 0.014, vp_y + vp_h - 0.013, at, fontfamily=SERIF_BI, fontsize=9.4, fontweight="bold", color=INK, va="top")
        draw_wrapped(ax, ax_pos + 0.014, vp_y + vp_h - 0.036, ad, max_width=kw - 0.026, fontsize=7.5,
                     color=SOFT, family=SERIF, linespacing=1.28)

    return fig


def build_page_6(total_pages: int):
    """Page 6: Complete Pricing Plans Detail + Florada Alerts Definition (Recolector+ rebranded)."""
    fig, ax = new_page()
    draw_running_chrome(ax, 7, total_pages, "Detalle de planes y alertas de florada")

    y = draw_section_head(
        ax, 0.912, "8", "Detalle completo de planes de precios y alertas de florada",
        eyebrow="Arquitectura de monetización SaaS y B2B",
    )

    fl_h = 0.092
    fl_y = y - fl_h
    draw_card(ax, 0.068, fl_y, 0.864, fl_h, facecolor=WARM, edgecolor=MOSS, lw=1.0, radius=0.008)
    draw_accent_bar(ax, 0.068, fl_y, fl_h, MOSS, w=0.005)
    ax.text(0.086, fl_y + fl_h - 0.012, "¿Qué son las «alertas de pico de brotación (floradas)»?",
            fontfamily=SANS, fontsize=7.8, fontweight="bold", color=MOSS, va="top", zorder=5)
    draw_wrapped(
        ax, 0.086, fl_y + fl_h - 0.030,
        "Notificación push proactiva emitida entre 5 y 10 días antes del pico de recolección cuando Boletáculo®, nuestro motor basado en IA, detecta que la combinación de lluvia acumulada (API-25) + choque térmico medido en estaciones AEMET (ventana 8-22 días) sin heladas letales eleva el potencial de una comarca y especie por encima del 70 % con tendencia positiva a +5/+10 días.",
        max_width=0.864 - 0.034, fontsize=8.0, color=INK, family=SERIF, linespacing=1.30,
    )

    tiers_top = fl_y - 0.014
    tw = 0.204
    th = 0.145
    ty = tiers_top - th
    tiers = [
        ("Explorer", "0 EUR", "Entrada orgánica", MUTED,
         "Recolector ocasional que consulta Boletaria Studio 3D base, previsión meteorológica a +2 días, guía botánica y hasta 5 chinchetas."),
        ("Pro recolector", "7,99 EUR/mes", "o 39 EUR/año (temporada)", MOSS,
         "Aficionado frecuente: IA bayesiana privada ilimitada, previsión +10d, mapas offline, floradas, 20 consultas Recolector+ con CV y cartera QR."),
        ("Pro+ IA y guía", "14,99 EUR/mes", "o 89 EUR/año", TERRACOTTA,
         "Recolector experto o guía con licencia: malla LiDAR 2-5 m, 200 consultas/mes Recolector+ y FungiTastic CV, afluencia, GPX/KML y vendedor."),
        ("Restaurante B2B", "59 EUR/mes", "+ 9 % comisión pedidos", OCHRE,
         "Chef y compra gastronómica: alertas oferta +7-10 días, pasaporte sanitario/coto/CV, compra directa B2B con escrow y factura."),
    ]
    for idx, (t_name, t_price, t_sub, t_col, t_desc) in enumerate(tiers):
        tx = 0.068 + idx * (tw + 0.016)
        is_feat = idx == 1
        draw_card(ax, tx, ty, tw, th, facecolor=CARD, edgecolor=t_col if is_feat else BORDER,
                  lw=1.3 if is_feat else 0.8, radius=0.008)
        ax.add_patch(Rectangle((tx, ty + th - 0.026), tw, 0.026, facecolor=t_col, edgecolor="none", zorder=3))
        ax.text(tx + tw / 2, ty + th - 0.013, t_name, fontfamily=SANS, fontsize=7.3,
                fontweight="bold", color="#FFFFFF", ha="center", va="center", zorder=4)
        ax.text(tx + 0.011, ty + th - 0.036, t_price, fontfamily=SERIF_BI, fontsize=12.4,
                fontweight="bold", color=INK, va="top")
        ax.text(tx + 0.011, ty + th - 0.060, t_sub, fontfamily=SANS, fontsize=6.6,
                fontweight="bold", color=t_col, va="top")
        draw_wrapped(ax, tx + 0.011, ty + th - 0.078, t_desc, max_width=tw - 0.022, fontsize=6.80,
                     color=SOFT, family=SERIF, linespacing=1.24)

    mat_top = ty - 0.016
    ax.text(0.068, mat_top, "Matriz completa de funcionalidades por nivel",
            fontfamily=SANS, fontsize=7.7, fontweight="bold", color=BOLETUS_BROWN, va="top")

    m_top = mat_top - 0.016
    row_h = 0.034
    mat_rows = [
        ("Capacidad / servicio", "Explorer (0 EUR)", "Pro (7,99 EUR/mes)", "Pro+ (14,99 EUR/mes)", "Restaurante B2B (59 EUR)"),
        ("Previsión y horizonte", "A +2 días posteriores", "Previsión +10 días", "Previsión +10d (2-5 m)", "Alertas oferta +7-10 días"),
        ("IA privada (Boletáculo®)", "Hasta 5 chinchetas", "Ilimitada en nube cifrada", "Ilimitada + malla LiDAR", "Demanda geolocalizada"),
        ("Recolector+ y FungiTastic CV", "Guía botánica estática", "20 consultas / mes", "200 consultas / mes", "Pasaporte CV en cada lote"),
        ("Mapas offline y exportación", "Solo online (Boletaria Studio)", "Mapas comarcales offline", "Offline + GPX / KML", "Panel web + histórico lotes"),
        ("Alertas de florada (>70 %)", "No incluidas", "Push 5-10 días antes", "Push + umbrías/cotas", "Olas de cosecha regional"),
        ("Afluencia (Tobler + DGT)", "No incluida", "Resumen comarcal", "Capa completa 3D + DGT", "Disponibilidad por sierra"),
        ("Licencias QR y marketplace", "Enlaces informativos", "Cartera licencias QR", "QR + vendedor verificado", "Compra B2B + escrow (9 %)"),
    ]
    col_x = [0.068, 0.278, 0.440, 0.602, 0.764]
    col_w = [0.210, 0.162, 0.162, 0.162, 0.168]

    for r_idx, row in enumerate(mat_rows):
        ry = m_top - (r_idx + 1) * row_h
        is_hdr = r_idx == 0
        bg = BOLETUS_BROWN if is_hdr else (CARD if r_idx % 2 == 1 else WARM)
        ax.add_patch(Rectangle((0.068, ry), 0.864, row_h, facecolor=bg, edgecolor=BORDER, linewidth=0.55, zorder=2))
        for c_idx, cell in enumerate(row):
            fg = "#FFFFFF" if is_hdr else (INK if c_idx == 0 else (MOSS if c_idx == 2 else (TERRACOTTA if c_idx == 3 else SOFT)))
            wt = "bold" if (is_hdr or c_idx == 0 or (r_idx == 1 and c_idx == 1)) else "normal"
            wrapped = wrap_text_to_width(cell, col_w[c_idx] - 0.014, SANS, 6.95, wt, "normal")[0]
            ax.text(col_x[c_idx] + 0.007, ry + row_h / 2, wrapped,
                    fontfamily=SANS, fontsize=6.95 if not is_hdr else 7.1,
                    fontweight=wt, color=fg, va="center", linespacing=1.18, zorder=3)

    ax.text(0.068, m_top - len(mat_rows) * row_h - 0.010,
            "Nota: Pases anuales estacionales disponibles en Pro (39 EUR/año) y Pro+ (89 EUR/año), reduciendo el churn fuera de temporada.",
            fontfamily=SANS, fontsize=6.8, color=MUTED, va="top")

    return fig


def build_page_7(total_pages: int):
    """Page 7 (NEW): FungiTastic Feasibility (CV + Sentinel-2 10 m) & National Expansion Across Spain."""
    fig, ax = new_page()
    draw_running_chrome(ax, 8, total_pages, "Viabilidad FungiTastic y expansión nacional")

    # Top Section: FungiTastic Technical Audit
    y = draw_section_head(
        ax, 0.912, "9", "Viabilidad de FungiTastic (CV y satélite Sentinel-2 a 10 m) en Recolector+",
        eyebrow="Auditoría técnica de modelos preentrenados y transfer learning",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "El benchmark FungiTastic (Picek et al., CVPR/FGVC 2024) combina visión computacional de campo con parches satelitales y climáticos. Boletáculo® v0.4 adopta una integración selectiva: aprovecha de inmediato los pesos visuales en Recolector+ y evita trasladar a ciegas los pesos climáticos centroeuropeos al monte mediterráneo.",
        max_width=0.864, fontsize=8.35, color=SOFT, family=SERIF, linespacing=1.32,
    )

    y -= 0.007
    ft_h = 0.165
    ft_y = y - ft_h
    cw = 0.422
    ft_cards = [
        ("Integrable de inmediato · visión computacional", MOSS,
         "• Pesos preentrenados ConvNeXt, Swin y BEiT sobre ~350k observaciones y > 600k fotografías reales.\n• Transfer learning 1024-D en Boletáculo® v0.4: sube B. aereus de 0 % a 50,0 % (Macro-F1 57,9 %), con 100 % de descarte de tóxicas/amargas.\n• Verificación automática de cada pin (P1 vs P6) en 0,6 s/foto CPU para alimentar el clasificador de corrupción."),
        ("No sustituible directo · transfer learning Sentinel-2", TERRACOTTA,
         "• Sus cubos satelitales [6 x 64 x 64] (Sentinel-2 a 10 m + ERA5 mensual) provienen de Dinamarca y Chequia.\n• Ese dominio norte-central no sustituye al choque térmico diario ni a la fenología mediterránea española.\n• Hoja de ruta clara: usar sus embeddings espectrales de 10 m con fine-tuning sobre GBIF España, cotos y pines verificados."),
    ]
    for idx, (ft, fc, fd) in enumerate(ft_cards):
        fx = 0.068 + idx * (cw + 0.020)
        draw_card(ax, fx, ft_y, cw, ft_h, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.008)
        ax.add_patch(Rectangle((fx, ft_y + ft_h - 0.028), cw, 0.028, facecolor=fc, edgecolor="none", zorder=3))
        ax.text(fx + 0.013, ft_y + ft_h - 0.014, ft, fontfamily=SANS, fontsize=7.3, fontweight="bold",
                color="#FFFFFF", va="center", zorder=4)
        draw_wrapped(ax, fx + 0.013, ft_y + ft_h - 0.038, fd, max_width=cw - 0.026, fontsize=7.4,
                     color=SOFT, family=SERIF, linespacing=1.28, para_gap=0.004)

    # Bottom Section: National Expansion Across Spain on Open Public Layers
    y = ft_y - 0.020
    y = draw_section_head(
        ax, y, "10", "Expansión nacional de Boletaria sobre capas públicas españolas",
        eyebrow="Escalado por fases sin barreras de licencia cartográfica",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Toda la arquitectura geoespacial de Boletáculo®, nuestro motor basado en IA, se apoya en infraestructura cartográfica pública abierta del Estado y de la UE, permitiendo replicar el motor de alta resolución en cualquier provincia española en cuestión de semanas:",
        max_width=0.864, fontsize=8.3, color=SOFT, family=SERIF, linespacing=1.30,
    )

    y -= 0.006
    ph_h = 0.172
    ph_y = y - ph_h
    kw = 0.274
    phases = [
        ("Fase 1 · Madrid piloto validado", MOSS,
         "Sierra de Guadarrama, Valle del Lozoya, Somosierra y Sierra del Rincón.\n• Malla operativa Boletáculo® v0.4 validada con AEMET, SAIH Tajo y citas GBIF.\n• Laboratorio vivo de afluencia (Morcuera / Canencia) y permisos QR piloto."),
        ("Fase 2 · CyL, Navarra y País Vasco", OCEAN,
         "Montes de Soria (> 40.000 permisos/año de ~80-90k regionales), Ultzama, Erro y Euskadi.\n• Integración directa con Micocyl, SAIH Duero/Ebro, SIAR y Euskalmet."),
        ("Fase 3 · Norte, Pirineos y sur", OCHRE,
         "Galicia (MeteoGalicia), Cataluña (Meteocat), Aragón (MicoAragón/Albarracín), La Rioja y Andalucía.\n• Hayedos, pinares y castañares sobre el mismo pipeline Boletáculo® v1.0."),
    ]
    for idx, (pt, pc, pd) in enumerate(phases):
        px = 0.068 + idx * (kw + 0.021)
        draw_card(ax, px, ph_y, kw, ph_h, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.008)
        draw_accent_bar(ax, px, ph_y + ph_h - 0.006, 0.006, pc, w=kw)
        ax.text(px + 0.012, ph_y + ph_h - 0.014, pt, fontfamily=SANS, fontsize=7.2, fontweight="bold", color=pc, va="top")
        draw_wrapped(ax, px + 0.012, ph_y + ph_h - 0.032, pd, max_width=kw - 0.024, fontsize=7.0,
                     color=SOFT, family=SERIF, linespacing=1.24, para_gap=0.003)
        if idx < 2:
            ax.add_patch(FancyArrowPatch((px + kw + 0.002, ph_y + ph_h / 2), (px + kw + 0.019, ph_y + ph_h / 2),
                                         arrowstyle="-|>", mutation_scale=10, lw=1.2, color=BOLETUS_BROWN))

    # Open Public Layers Stack Strip at bottom (3x3 covering SAIH, SIAR, regional meteo, cotos & citizen science)
    st_top = ph_y - 0.012
    st_bot = 0.075
    st_h = st_top - st_bot
    draw_card(ax, 0.068, st_bot, 0.864, st_h, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.008)
    draw_accent_bar(ax, 0.068, st_bot, st_h, BOLETUS_BROWN, w=0.005)
    ax.text(0.086, st_bot + st_h - 0.010, "Fuentes oficiales abiertas para cobertura nacional (coste de licencia 0 EUR)",
            fontfamily=SANS, fontsize=7.4, fontweight="bold", color=BOLETUS_BROWN, va="top")

    layers = [
        ("IGN MDT02/05 + PNOA-LiDAR", "Relieve 2-5 m, TWI Quinn, copas FCC"),
        ("MITECO MFE25 / IFN4 + IGME", "Árboles huésped y litología MAGNA 50k"),
        ("AEMET OpenData (> 800 est.)", "Lluvia diaria y choque térmico real"),
        ("SAIH (conf. hidrográficas)", "Pluviómetros Tajo, Duero, Ebro, etc."),
        ("SIAR y redes autonómicas", "MAPA + MeteoGalicia, Meteocat, Euskalmet"),
        ("Portales oficiales de cotos", "Micocyl, Navarra, La Rioja, Aragón, Madrid"),
        ("GBIF España + Cesefor", "Citas científicas históricas validadas"),
        ("iNaturalist + Biodiv. Virtual", "Fenología ciudadana filtrada con CV"),
        ("Copernicus Sentinel-2 (10 m)", "NDVI y transfer learning espectral"),
    ]
    lw_box = 0.268
    lh_box = 0.038
    row_gap = 0.006
    for i, (lt, ld) in enumerate(layers):
        row_i = i // 3
        col_i = i % 3
        lx = 0.086 + col_i * (lw_box + 0.012)
        ly = st_bot + st_h - 0.028 - (row_i + 1) * lh_box - row_i * row_gap
        draw_card(ax, lx, ly, lw_box, lh_box, facecolor=CARD, edgecolor=BORDER, lw=0.6, radius=0.005, zorder=3)
        ax.text(lx + 0.008, ly + lh_box * 0.65, lt, fontfamily=SANS, fontsize=6.55, fontweight="bold", color=INK, va="center", zorder=4)
        ax.text(lx + 0.008, ly + lh_box * 0.27, ld, fontfamily=SANS, fontsize=6.15, color=MUTED, va="center", zorder=4)

    return fig


def build_page_8_competition(total_pages: int):
    """Page 8 (NEW): Competitive Market Study (Sporas.io + 7 Spanish Apps) & Boletaria vs Sporas.io Pros/Cons."""
    fig, ax = new_page()
    draw_running_chrome(ax, 9, total_pages, "Competencia en España y análisis de Sporas.io")

    y = draw_section_head(
        ax, 0.914, "11", "Estudio competitivo del ecosistema micológico en España",
        eyebrow="Posicionamiento frente a predictores ibéricos, apps de cotos y guías",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "El mercado español combina un competidor directo de predicción (Sporas.io, ~20.000 usuarios declarados y «Pase» ~4,99 EUR/mes), portales oficiales de permisos (Micocyl, 80-90k pases/año) y apps verticales de mapas, guías o foto-ID. Ninguna integra microtopografía 3D LiDAR, IA bayesiana privada, agente multimodal y marketplace trazable.",
        max_width=0.864, fontsize=8.1, color=SOFT, family=SERIF, linespacing=1.28,
    )

    # Competitive table (header + 9 rows)
    t_top = y - 0.006
    hdr_h = 0.026
    row_h = 0.036
    comp_rows = [
        ("Plataforma", "Enfoque principal", "Modelo y alcance", "Brecha clave frente a Boletaria"),
        ("Boletaria (Boletáculo®)", "Boletaria Studio 3D + Recolector+ + B2B", "SaaS propietario · 0 / 7,99 / 14,99 / 59 EUR", "Boletáculo® v0.4->v1.0, federado DP-FedAvg y B2B"),
        ("Sporas.io", "Predicción ibérica (ES/PT/AD) + cotos", "~20.000 usuarios · Pase ~4,99 EUR/mes", "Mapas 2D más gruesos; sin IA privada, CV ni B2B"),
        ("Micocyl (Cesefor/CyL)", "Portal oficial permisos y mapas CyL", "80-90k permisos/año · Solo CyL", "Gestión administrativa; sin IA predictiva 3D ni app nacional"),
        ("Cotos de Setas", "Contornos de cotos, normativa y pases", "App utilidad legal en España", "Sin predicción climática/topográfica ni agente CV"),
        ("Picture Mushroom", "Identificación visual por foto (CV)", "Suscripción global de foto-ID", "Sin mapas de clima/relieve ibérico ni normativa de cotos"),
        ("MushTool", "Guía de bolsillo + pines GPS básicos", "Freemium / catálogo botánico", "Sin motor predictivo de floradas, 3D ni trazabilidad"),
        ("Fungipedia", "Enciclopedia botánica offline España", "Portal referencia + app guía", "Divulgativa; sin modelos climáticos ni permisos"),
        ("Setasmanía", "Guía ibérica + chat social de hallazgos", "Comunidad social de seteros", "Riesgo de exposición de setales; sin IA geoespacial"),
        ("Mykko", "Gestión de setales propios y meteo", "App nacional de seguimiento", "Sin LiDAR 2-5 m, LOYO, afluencia humana ni CV"),
    ]
    col_x = [0.068, 0.215, 0.455, 0.675]
    col_w = [0.147, 0.240, 0.220, 0.257]

    ry_hdr = t_top - hdr_h
    ax.add_patch(Rectangle((0.068, ry_hdr), 0.864, hdr_h, facecolor=BOLETUS_BROWN, edgecolor=BORDER, linewidth=0.55, zorder=2))
    for c_idx, htxt in enumerate(comp_rows[0]):
        ax.text(col_x[c_idx] + 0.006, ry_hdr + hdr_h / 2, htxt, fontfamily=SANS, fontsize=6.9,
                fontweight="bold", color="#FFFFFF", va="center", zorder=3)

    for r_idx, row in enumerate(comp_rows[1:]):
        ry = ry_hdr - (r_idx + 1) * row_h
        is_us = r_idx == 0
        is_sporas = r_idx == 1
        bg = "#EBF1EC" if is_us else ("#FDF5ED" if is_sporas else (CARD if r_idx % 2 == 0 else WARM))
        ax.add_patch(Rectangle((0.068, ry), 0.864, row_h, facecolor=bg, edgecolor=BORDER, linewidth=0.55, zorder=2))
        for c_idx, cell in enumerate(row):
            fg = MOSS if (is_us and c_idx in (0, 3)) else (TERRACOTTA if (is_sporas and c_idx == 0) else (INK if c_idx == 0 else SOFT))
            wt = "bold" if (c_idx == 0 or is_us) else "normal"
            wrapped = wrap_text_to_width(cell, col_w[c_idx] - 0.012, SANS, 6.55, wt, "normal")[0]
            ax.text(col_x[c_idx] + 0.006, ry + row_h / 2, wrapped, fontfamily=SANS,
                    fontsize=6.55, fontweight=wt, color=fg, va="center", linespacing=1.15, zorder=3)

    # Bottom section: Deep Dive Pros & Cons vs Sporas.io
    y = ry_hdr - (len(comp_rows) - 1) * row_h - 0.016
    y = draw_section_head(
        ax, y, "12", "Análisis profundo: Boletaria frente a Sporas.io (pros y contras)",
        eyebrow="Comparativa técnica y estratégica frente al competidor directo",
    )

    pc_bot = 0.075
    pc_h = y - pc_bot
    cw = 0.422
    pros_cons = [
        ("Dónde destaca hoy Sporas.io (contras y reto)", TERRACOTTA, "#FDF5ED",
         "• Cobertura ibérica ya desplegada en > 20 especies en España, Portugal y Andorra.\n"
         "• Mapa amplio de contornos de cotos oficiales (CyL, Navarra, La Rioja) visible gratis, con fichas de precios, cupos y días hábiles en el Pase (~4,99 EUR/mes).\n"
         "• Agregación operativa de pluviómetros SAIH y redes autonómicas sobre sus mapas térmicos.\n"
         "• Base inicial validada de ~20.000 usuarios que confirma disposición a pagar por predicción en España."),
        ("Por qué gana tecnológicamente Boletaria (pros)", MOSS, "#F5F9F6",
         "• Boletáculo®, nuestro motor basado en IA (v0.0 -> v0.4 -> v1.0), con visor 3D Boletaria Studio, sombras orográficas y TWI Quinn a 50 m -> LiDAR 2-5 m (frente a mapas térmicos de grano más grueso).\n"
         "• Validación científica LOYO 16 años sobre 91 citas reales (2011-2026) con estudio transparente de ablación.\n"
         "• Aprendizaje federado privado (DP-FedAvg, inspirado en los consorcios farmacéuticos OpenFold y Melloddy): Boletáculo® mejora globalmente sin exponer setales ni comarcas.\n"
         "• Recolector+ multimodal con FungiTastic CV, modelo de afluencia humana, clasificador de corrupción, informes abiertos agregados y capa B2B (QR y marketplace)."),
    ]
    for idx, (pt, pc, pbg, pd) in enumerate(pros_cons):
        px = 0.068 + idx * (cw + 0.020)
        draw_card(ax, px, pc_bot, cw, pc_h, facecolor=pbg, edgecolor=pc, lw=1.0, radius=0.008)
        ax.add_patch(Rectangle((px, pc_bot + pc_h - 0.027), cw, 0.027, facecolor=pc, edgecolor="none", zorder=3))
        ax.text(px + 0.012, pc_bot + pc_h - 0.0135, pt, fontfamily=SANS, fontsize=7.2, fontweight="bold",
                color="#FFFFFF", va="center", zorder=4)
        draw_wrapped(ax, px + 0.013, pc_bot + pc_h - 0.036, pd, max_width=cw - 0.026, fontsize=7.2,
                     color=INK, family=SERIF, linespacing=1.26, para_gap=0.004)

    return fig


def build_page_9_cotos_and_sources(metrics: dict, total_pages: int):
    """Page 9 (NEW): Recolector+ Flexible LLM Architecture, Official Sources (SAIH/SIAR) & Cotos Catalog."""
    fig, ax = new_page()
    draw_running_chrome(ax, 10, total_pages, "Arquitectura Recolector+, fuentes y catálogo de cotos")

    y = draw_section_head(
        ax, 0.914, "13", "Arquitectura abierta de Recolector+ y fuentes oficiales ampliadas",
        eyebrow="Flexibilidad de backend LLM e integración hidrometeorológica",
    )

    card_h = 0.145
    card_y = y - card_h
    cw = 0.422
    top_cards = [
        ("Arquitectura abierta de lenguaje en Recolector+", OCEAN,
         "Recolector+ todavía no ata su backend de lenguaje a un único proveedor. Puede ejecutarse indistintamente sobre:\n"
         "• LLMs privados vía API (Gemini, Claude u OpenAI) con contexto estructurado de relieve, AEMET/SAIH y permisos.\n"
         "• Un modelo open-weights alojado en infraestructura cloud propia, eligiendo dinámicamente según latencia, privacidad y coste por consulta."),
        ("Nuevas fuentes oficiales del dato integradas", MOSS,
         "Ampliamos AEMET y GBIF con redes hidrometeorológicas y portales oficiales de España:\n"
         "• SAIH de confederaciones hidrográficas (Tajo, Duero, Ebro, etc.) y red agroclimática SIAR.\n"
         "• Pluviómetros autonómicos: MeteoGalicia, Meteocat y Euskalmet.\n"
         "• Portales de cotos (CyL/Micocyl, Navarra, La Rioja, Aragón, Madrid) + iNaturalist y Biodiversidad Virtual."),
    ]
    for idx, (ct, cc, cd) in enumerate(top_cards):
        cx = 0.068 + idx * (cw + 0.020)
        draw_card(ax, cx, card_y, cw, card_h, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.008)
        ax.add_patch(Rectangle((cx, card_y + card_h - 0.025), cw, 0.025, facecolor=cc, edgecolor="none", zorder=3))
        ax.text(cx + 0.011, card_y + card_h - 0.0125, ct, fontfamily=SANS, fontsize=7.1, fontweight="bold",
                color="#FFFFFF", va="center", zorder=4)
        draw_wrapped(ax, cx + 0.012, card_y + card_h - 0.034, cd, max_width=cw - 0.024, fontsize=7.0,
                     color=SOFT, family=SERIF, linespacing=1.24, para_gap=0.003)

    y = card_y - 0.018
    y = draw_section_head(
        ax, y, "14", "Catálogo estructurado de cotos de España (cotos_espana_catalogo.json)",
        eyebrow="Fichas reales orientativas de regulación, tarifas, cupos y portales",
    )

    cotos = metrics.get("cotos_catalog", {}).get("cotos", [])
    t_top = y - 0.004
    hdr_h = 0.025
    row_h = 0.044 if len(cotos) <= 11 else 0.040
    col_x = [0.068, 0.245, 0.365, 0.560, 0.720, 0.785]
    col_w = [0.177, 0.120, 0.195, 0.160, 0.065, 0.147]

    headers = ("Municipio / coto", "Comunidad", "Regulación clave", "Precio orientativo", "Cupo", "Portal oficial")
    ry_hdr = t_top - hdr_h
    ax.add_patch(Rectangle((0.068, ry_hdr), 0.864, hdr_h, facecolor=BOLETUS_BROWN, edgecolor=BORDER, linewidth=0.55, zorder=2))
    for c_idx, htxt in enumerate(headers):
        ax.text(col_x[c_idx] + 0.005, ry_hdr + hdr_h / 2, htxt, fontfamily=SANS, fontsize=6.6,
                fontweight="bold", color="#FFFFFF", va="center", zorder=3)

    for r_idx, coto in enumerate(cotos[:11]):
        ry = ry_hdr - (r_idx + 1) * row_h
        bg = CARD if r_idx % 2 == 0 else WARM
        ax.add_patch(Rectangle((0.068, ry), 0.864, row_h, facecolor=bg, edgecolor=BORDER, linewidth=0.5, zorder=2))

        cupo_val = coto.get("cupo_kg", 0)
        cupo_str = "Prohibido" if cupo_val == 0 and "hayedo" in coto.get("id", "") else f"{cupo_val} kg/d"
        portal = coto.get("enlace_oficial", "").replace("https://www.", "").replace("https://", "")
        cells = [
            coto.get("municipio_coto", ""),
            coto.get("comunidad_autonoma", "").replace("Comunidad de ", "").replace("Comunidad Foral de ", ""),
            coto.get("estado_permiso", ""),
            coto.get("precio_aproximado_eur", ""),
            cupo_str,
            portal,
        ]
        for c_idx, cell in enumerate(cells):
            fg = TERRACOTTA if (c_idx == 4 and cupo_str == "Prohibido") else (MOSS if c_idx == 4 else (OCEAN if c_idx == 5 else (INK if c_idx == 0 else SOFT)))
            wt = "bold" if c_idx in (0, 4) else "normal"
            wrapped = wrap_text_to_width(cell, col_w[c_idx] - 0.009, SANS, 6.0, wt, "normal")[0]
            ax.text(col_x[c_idx] + 0.0045, ry + row_h / 2, wrapped, fontfamily=SANS,
                    fontsize=6.0, fontweight=wt, color=fg, va="center", linespacing=1.12, zorder=3)

    note_y = ry_hdr - len(cotos[:11]) * row_h - 0.010
    draw_wrapped(
        ax, 0.068, note_y,
        "Nota: Tarifas y cupos orientativos sujetos a ordenanzas y bandos anuales de cada ayuntamiento o parque micológico. Archivo estructurado en data/cotos_espana_catalogo.json.",
        max_width=0.864, fontsize=6.8, color=MUTED, family=SANS, linespacing=1.22,
    )

    return fig


def build_page_10(total_pages: int):
    """Page 10: TAM / SAM / SOM Market Sizing (anchored on Sporas.io ~20k + Micocyl 80-90k) & 3-Year Growth."""
    fig, ax = new_page()
    draw_running_chrome(ax, 11, total_pages, "Estimación de mercado TAM / SAM / SOM")

    y = draw_section_head(
        ax, 0.912, "15", "Base de usuarios (TAM / SAM / SOM) y proyección a 3 años",
        eyebrow="Dimensionamiento anclado en Sporas.io (~20k), Micocyl y Lovrić et al.",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "El dimensionamiento se apoya en tres referencias reales: Lovrić et al. (2020) (~26 % de hogares europeos recolectan, ~2,5 M en España), Micocyl (80.000-90.000 permisos/año solo en Castilla y León, > 65 M EUR de impacto) y Sporas.io, que ya declara ~20.000 usuarios con suscripción «Pase» (~4,99 EUR/mes) únicamente con mapas térmicos 2D. Incorporar Boletáculo® y Boletaria Studio 3D al metro, aprendizaje federado privado (DP-FedAvg), Recolector+ y QR en cotos justifica captar una base de pago muy superior.",
        max_width=0.864, fontsize=8.25, color=SOFT, family=SERIF, linespacing=1.32,
    )

    y -= 0.008
    ms_h = 0.130
    ms_y = y - ms_h
    kw = 0.274
    ms_cards = [
        ("TAM Europa", "18 - 25 M recolectores", "> 150 M EUR/año (SaaS + B2B)", OCEAN,
         "Basado en Lovrić et al. (2020): ~26 % de hogares europeos recolectan NWFPs en España, Francia, Italia, Europa central y países nórdicos."),
        ("SAM España", "350k - 500k digitales", "22 - 30 M EUR/año (+10k B2B)", MOSS,
         "Recolectores digitales sobre ~2,5 M hogares y 80-90k pases CyL/año + ~10k restaurantes. Sporas.io (~20k usuarios) cubre hoy < 6 % del SAM."),
        ("SOM año 3", "160.000 registrados", "13.600 B2C + 280 B2B · ~1,15 M ARR", TERRACOTTA,
         "Superar el techo de ~20k de Sporas.io vía distribución QR en cotos (CAC ~0), estudios abiertos, Recolector+ y marketplace B2B."),
    ]
    for idx, (mt, m_big, m_sub, mc, md) in enumerate(ms_cards):
        mx = 0.068 + idx * (kw + 0.021)
        draw_card(ax, mx, ms_y, kw, ms_h, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.008)
        draw_accent_bar(ax, mx, ms_y + ms_h - 0.006, 0.006, mc, w=kw)
        ax.text(mx + 0.013, ms_y + ms_h - 0.014, mt, fontfamily=SANS, fontsize=7.4, fontweight="bold", color=MUTED, va="top")
        ax.text(mx + 0.013, ms_y + ms_h - 0.032, m_big, fontfamily=SERIF_BI, fontsize=11.8, fontweight="bold", color=mc, va="top")
        ax.text(mx + 0.013, ms_y + ms_h - 0.056, m_sub, fontfamily=SANS, fontsize=6.9, fontweight="bold", color=INK, va="top")
        draw_wrapped(ax, mx + 0.013, ms_y + ms_h - 0.074, md, max_width=kw - 0.024, fontsize=6.95,
                     color=SOFT, family=SERIF, linespacing=1.24)

    t_top = ms_y - 0.014
    row_h = 0.030
    som_rows = [
        ("Horizonte SOM", "Usuarios registrados", "Pago B2C (Pro / Pro+)", "Restaurantes B2B + GMV", "ARR total estimado"),
        ("Año 1 · validación y cotos", "12.000 usuarios", "900 suscripciones (~7,5 %)", "20 B2B + 120 k EUR GMV", "~70 k EUR ARR"),
        ("Año 2 · tracción nacional", "55.000 usuarios", "4.400 suscripciones (~8,0 %)", "90 B2B + 650 k EUR GMV", "~360 k EUR ARR"),
        ("Año 3 · liderazgo ibérico", "160.000 usuarios", "13.600 suscripciones (~8,5 %)", "280 B2B + 2,2 M EUR GMV", "~1,15 M EUR ARR"),
    ]
    col_x = [0.068, 0.275, 0.435, 0.620, 0.805]
    for r_idx, row in enumerate(som_rows):
        ry = t_top - (r_idx + 1) * row_h
        is_hdr = r_idx == 0
        bg = BOLETUS_BROWN if is_hdr else (CARD if r_idx % 2 == 1 else WARM)
        ax.add_patch(Rectangle((0.068, ry), 0.864, row_h, facecolor=bg, edgecolor=BORDER, linewidth=0.55, zorder=2))
        for c_idx, cell in enumerate(row):
            fg = "#FFFFFF" if is_hdr else (MOSS if c_idx == 4 else (INK if c_idx == 0 else SOFT))
            wt = "bold" if (is_hdr or c_idx in (0, 4)) else "normal"
            ax.text(col_x[c_idx] + 0.008, ry + row_h / 2, cell, fontfamily=SANS,
                    fontsize=7.2 if not is_hdr else 7.3, fontweight=wt, color=fg, va="center", zorder=3)

    ch_top = t_top - len(som_rows) * row_h - 0.018
    ch_bot = 0.084
    draw_card(ax, 0.068, ch_bot, 0.864, ch_top - ch_bot, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.088, ch_top - 0.016, "Trayectoria SOM a 3 años: usuarios registrados, suscriptores de pago y ARR",
            fontfamily=SANS, fontsize=7.9, fontweight="bold", color=INK, va="top")

    g_ax = fig.add_axes([0.135, ch_bot + 0.055, 0.720, (ch_top - ch_bot) - 0.115], facecolor=CARD)
    years = np.array([1, 2, 3])
    reg_k = np.array([12.0, 55.0, 160.0])
    paid_k = np.array([0.92, 4.49, 13.88])
    arr_k = np.array([70.0, 360.0, 1150.0])

    w = 0.30
    g_ax.bar(years - w / 2, reg_k, width=w, color=SAND, edgecolor=BOLETUS_BROWN, linewidth=0.8, label="Registrados (miles)", zorder=3)
    g_ax.bar(years + w / 2, paid_k, width=w, color=MOSS, edgecolor=CARD, linewidth=0.6, label="Pago B2C + B2B (miles)", zorder=3)

    for i in range(3):
        g_ax.text(years[i] - w / 2, reg_k[i] + 3.5, f"{int(reg_k[i])}k", fontfamily=SANS, fontsize=7.6, fontweight="bold", color=BOLETUS_BROWN, ha="center", va="bottom")
        g_ax.text(years[i] + w / 2, paid_k[i] + 3.5, f"{paid_k[i]:.1f}k", fontfamily=SANS, fontsize=7.6, fontweight="bold", color=MOSS, ha="center", va="bottom")

    g_ax.set_xticks(years)
    g_ax.set_xticklabels(["Año 1\n(12k reg · 900 Pro + 20 B2B)", "Año 2\n(55k reg · 4.400 Pro + 90 B2B)", "Año 3\n(160k reg · 13.600 Pro + 280 B2B)"],
                         fontfamily=SANS, fontsize=7.5, fontweight="bold", color=INK)
    g_ax.set_ylabel("Base de usuarios (miles)", fontfamily=SANS, fontsize=7.9, color=SOFT)
    g_ax.set_ylim(0, 195)
    g_ax.grid(axis="y", linestyle=":", linewidth=0.55, color=BORDER, zorder=0)
    g_ax.spines["top"].set_visible(False)

    g_ax2 = g_ax.twinx()
    g_ax2.plot(years, arr_k / 1000.0, color=TERRACOTTA, marker="o", markersize=7.5, linewidth=2.4, label="ARR total (M EUR)", zorder=6)
    arr_specs = [
        (1.00, arr_k[0] / 1000.0 + 0.13, "~70k EUR", "bottom"),
        (2.14, arr_k[1] / 1000.0 - 0.12, "~360k EUR", "top"),
        (3.00, arr_k[2] / 1000.0 - 0.14, "~1,15M EUR", "top"),
    ]
    for ax_x, ax_y, al, va_pos in arr_specs:
        g_ax2.text(ax_x, ax_y, al, fontfamily=SANS, fontsize=8.0, fontweight="bold",
                   color=TERRACOTTA, ha="center", va=va_pos,
                   bbox=dict(boxstyle="round,pad=0.18", facecolor=CARD, edgecolor=TERRACOTTA, lw=0.6, alpha=0.94))

    g_ax2.set_ylabel("ARR anual recurrente (M EUR)", fontfamily=SANS, fontsize=7.9, color=TERRACOTTA)
    g_ax2.set_ylim(0, 1.40)
    g_ax2.spines["top"].set_visible(False)
    g_ax2.tick_params(axis="y", labelsize=7.5, colors=TERRACOTTA)
    g_ax.tick_params(axis="y", labelsize=7.5, colors=MUTED)

    h1, l1 = g_ax.get_legend_handles_labels()
    h2, l2 = g_ax2.get_legend_handles_labels()
    g_ax.legend(h1 + h2, l1 + l2, loc="upper left", frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=7.2)

    return fig


def build_page_11(total_pages: int):
    """Page 11: AWS Cloud Architecture, Flexible Recolector+ LLM Routing & Real Cost Structure."""
    fig, ax = new_page()
    draw_running_chrome(ax, 12, total_pages, "Arquitectura cloud (AWS) y costes")

    y = draw_section_head(
        ax, 0.910, "16", "Arquitectura cloud en AWS, routing LLM y estructura de costes",
        eyebrow="Escalabilidad técnica y eficiencia de capital",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Boletáculo®, nuestro motor basado en IA, opera sobre AWS desacoplada para servir teselas COG a Boletaria Studio en < 80 ms p95, ingerir AEMET/SAIH/SIAR/WeatherNext 3, agregar gradientes anónimos DP-FedAvg y aislar pesos bayesianos por usuario en RDS cifrado. Recolector+ mantiene su capa de lenguaje abierta entre APIs privadas (Gemini, Claude, OpenAI) o modelos open-weights propios según latencia, privacidad y coste.",
        max_width=0.864, fontsize=8.4, color=SOFT, family=SERIF, linespacing=1.35,
    )

    y -= 0.008
    table_top = y
    row_h = 0.0305
    cost_rows = [
        ("Partida / arquitectura AWS y ops", "1.000 MAU", "10.000 MAU", "50.000 MAU"),
        ("Compute AWS (ECS Fargate / EC2 + ALB · motor tiles y downscaling)", "85 EUR", "420 EUR", "1.650 EUR"),
        ("Almacenamiento y tiles (S3 COG + CloudFront CDN, < 80 ms p95)", "35 EUR", "240 EUR", "980 EUR"),
        ("Modelos privados por usuario (RDS PostgreSQL + pesos cifrados)", "45 EUR", "180 EUR", "620 EUR"),
        ("Capas base y meteo (IGN + AEMET/SAIH/SIAR + Open-Meteo)", "30 EUR", "160 EUR", "550 EUR"),
        ("Inferencia Recolector+ (API / open-weights) + FungiTastic CV", "40 EUR", "380 EUR", "1.850 EUR"),
        ("Operación web/móvil, CI/CD, monitorización y soporte", "95 EUR", "280 EUR", "750 EUR"),
        ("Total coste mensual", "330 EUR/mes", "1.660 EUR/mes", "6.400 EUR/mes"),
        ("Coste unitario por MAU", "0,33 EUR/MAU", "0,17 EUR/MAU", "0,13 EUR/MAU"),
    ]
    col_x = [0.068, 0.565, 0.688, 0.810]
    col_w = [0.497, 0.123, 0.122, 0.122]

    for r_idx, row in enumerate(cost_rows):
        ry = table_top - (r_idx + 1) * row_h
        is_hdr = r_idx == 0
        is_tot = r_idx == 7
        is_unit = r_idx == 8
        if is_hdr:
            bg = BOLETUS_BROWN
        elif is_tot:
            bg = WARM
        elif is_unit:
            bg = "#EBF1EC"
        else:
            bg = CARD if r_idx % 2 == 1 else "#FAF8F2"
        ax.add_patch(Rectangle((0.068, ry), 0.864, row_h, facecolor=bg, edgecolor=BORDER, linewidth=0.55, zorder=2))
        for c_idx, cell in enumerate(row):
            ha = "left" if c_idx == 0 else "right"
            tx = col_x[c_idx] + (0.010 if c_idx == 0 else col_w[c_idx] - 0.012)
            if is_hdr:
                fg, wt = "#FFFFFF", "bold"
            elif is_tot:
                fg, wt = INK, "bold"
            elif is_unit:
                fg, wt = MOSS, "bold"
            else:
                fg = INK if c_idx == 0 else SOFT
                wt = "bold" if c_idx == 3 else "normal"
            ax.text(tx, ry + row_h / 2, cell, fontfamily=SANS,
                    fontsize=7.3 if not (is_hdr or is_tot or is_unit) else 7.6,
                    fontweight=wt, color=fg, ha=ha, va="center", zorder=3)

    chart_top = table_top - len(cost_rows) * row_h - 0.025
    chart_bottom = 0.088
    draw_card(ax, 0.068, chart_bottom, 0.864, chart_top - chart_bottom, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.088, chart_top - 0.018, "Desglose de coste mensual (EUR) y compresión unitaria por escala",
            fontfamily=SANS, fontsize=8.0, fontweight="bold", color=INK, va="top")

    c_ax = fig.add_axes([0.135, chart_bottom + 0.055, 0.535, (chart_top - chart_bottom) - 0.115], facecolor=CARD)
    scales = ["1.000 MAU", "10.000 MAU", "50.000 MAU"]
    x_pos = np.arange(len(scales))

    cats = [
        ("Compute AWS (ECS/EC2)", np.array([85, 420, 1650]), OCEAN),
        ("S3 COG + CloudFront CDN", np.array([35, 240, 980]), MOSS),
        ("RDS modelos privados", np.array([45, 180, 620]), BOLETUS_BROWN),
        ("IGN + AEMET + Open-Meteo", np.array([30, 160, 550]), OCHRE),
        ("Recolector+ y FungiTastic CV", np.array([40, 380, 1850]), TERRACOTTA),
        ("App ops, CI/CD y soporte", np.array([95, 280, 750]), MUTED),
    ]
    bottoms = np.zeros(len(scales))
    for label, vals, col in cats:
        c_ax.bar(x_pos, vals, width=0.48, bottom=bottoms, label=label, color=col, edgecolor=CARD, linewidth=0.6, zorder=3)
        bottoms += vals

    totals = [330, 1660, 6400]
    unit_costs = ["0,33 EUR/MAU", "0,17 EUR/MAU", "0,13 EUR/MAU"]
    for i, (tot, uc) in enumerate(zip(totals, unit_costs)):
        tot_str = f"{tot:,}".replace(",", ".")
        c_ax.text(x_pos[i], tot + 170, f"{tot_str} EUR/mes\n({uc})",
                  fontfamily=SANS, fontsize=7.6, fontweight="bold", color=INK, ha="center", va="bottom")

    c_ax.set_xticks(x_pos)
    c_ax.set_xticklabels(scales, fontfamily=SANS, fontsize=8.2, fontweight="bold", color=INK)
    c_ax.set_ylabel("Coste mensual total (EUR)", fontfamily=SANS, fontsize=8.0, color=SOFT)
    c_ax.set_ylim(0, 7800)
    c_ax.grid(axis="y", linestyle=":", linewidth=0.6, color=BORDER, zorder=0)
    c_ax.spines["top"].set_visible(False)
    c_ax.spines["right"].set_visible(False)
    c_ax.tick_params(axis="y", labelsize=7.5, colors=MUTED)

    c_ax.legend(loc="upper left", bbox_to_anchor=(1.03, 1.00), frameon=False,
                fontsize=7.3, title="Partidas cloud", title_fontsize=7.6)

    box_w = 0.210
    draw_card(ax, 0.702, chart_bottom + 0.042, box_w, 0.135, facecolor=WARM, edgecolor=BORDER, lw=0.7, radius=0.007, zorder=4)
    ax.text(0.715, chart_bottom + 0.162, "Economías de escala", fontfamily=SANS, fontsize=7.4,
            fontweight="bold", color=MOSS, va="top", zorder=5)
    draw_wrapped(
        ax, 0.715, chart_bottom + 0.142,
        "-61 % de coste por usuario activo (0,33 -> 0,13 EUR/MAU) gracias al cacheado CDN de teselas IA compartidas y cuotas por nivel.",
        max_width=box_w - 0.024, fontsize=7.4, color=SOFT, family=SERIF, linespacing=1.32,
    )

    return fig


def build_page_12(total_pages: int):
    """Page 12: Unit Economics, Break-Even Chart & Go-To-Market (Open Contribution & Science) + 18m Roadmap."""
    fig, ax = new_page()
    draw_running_chrome(ax, 13, total_pages, "Unit economics, break-even y go-to-market")

    y = draw_section_head(
        ax, 0.912, "17", "Unit economics y punto de equilibrio (24 meses)",
        eyebrow="Rentabilidad SaaS y eficiencia operativa",
    )

    ue_h = 0.062
    ue_y = y - ue_h
    ue_items = [
        ("COGS / usuario Pro", "~0,55 EUR/mes", OCEAN),
        ("Margen bruto SaaS", "> 82 %", MOSS),
        ("Ratio LTV / CAC", "> 4,0x", TERRACOTTA),
        ("Break-even infra", "~100 Pro", BOLETUS_BROWN),
    ]
    uw = 0.204
    for idx, (ul, uv, uc) in enumerate(ue_items):
        ux = 0.068 + idx * (uw + 0.016)
        draw_card(ax, ux, ue_y, uw, ue_h, facecolor=WARM, edgecolor=BORDER, lw=0.75, radius=0.007)
        draw_accent_bar(ax, ux, ue_y + 0.008, ue_h - 0.016, uc, w=0.004)
        ax.text(ux + 0.013, ue_y + ue_h - 0.010, ul, fontfamily=SANS, fontsize=6.7,
                fontweight="bold", color=MUTED, va="top", zorder=5)
        ax.text(ux + 0.013, ue_y + ue_h - 0.029, uv, fontfamily=SERIF_BI, fontsize=11.0,
                fontweight="bold", color=uc, va="top", zorder=5)

    ch_top = ue_y - 0.012
    ch_bot = 0.455
    draw_card(ax, 0.068, ch_bot, 0.864, ch_top - ch_bot, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.009)
    ax.text(0.086, ch_top - 0.013, "Trayectoria a 24 meses: MRR total frente a costes y puntos de equilibrio",
            fontfamily=SANS, fontsize=7.8, fontweight="bold", color=INK, va="top")

    b_ax = fig.add_axes([0.135, ch_bot + 0.044, 0.765, (ch_top - ch_bot) - 0.085], facecolor=CARD)
    months = np.arange(1, 25)
    pro_users = np.array([
        25, 55, 105, 165, 220, 290, 390, 560, 740, 880, 960, 1040,
        1140, 1280, 1450, 1650, 1890, 2150, 2450, 2850, 3250, 3550, 3780, 4000,
    ], dtype=float)
    b2b_rest = np.array([
        0, 0, 1, 2, 3, 5, 7, 10, 13, 15, 16, 17,
        19, 21, 23, 26, 29, 32, 36, 42, 47, 51, 54, 58,
    ], dtype=float)
    mrr_total = pro_users * 7.0 + b2b_rest * (59.0 + 0.09 * 800.0)
    infra_cost = 290.0 + 0.42 * pro_users + 0.55 * pro_users
    team_ops = np.array([
        3200, 3400, 3600, 3900, 4400, 5000, 5800, 6800, 7800, 8600, 9200, 9800,
        10600, 11400, 12200, 13000, 13600, 14200, 14800, 15400, 15900, 16400, 16800, 17200,
    ], dtype=float)
    total_cost = infra_cost + team_ops

    b_ax.plot(months, mrr_total / 1000.0, color=MOSS, linewidth=2.2, label="Ingresos recurrentes (MRR + marketplace)", zorder=5)
    b_ax.plot(months, total_cost / 1000.0, color=TERRACOTTA, linewidth=1.9, linestyle="--", label="Coste operativo total (infra + equipo + GTM)", zorder=4)
    b_ax.plot(months, infra_cost / 1000.0, color=OCEAN, linewidth=1.4, linestyle=":", label="Solo infraestructura AWS + COGS IA", zorder=4)
    b_ax.fill_between(months, mrr_total / 1000.0, total_cost / 1000.0,
                      where=(mrr_total >= total_cost), color=MOSS, alpha=0.10, interpolate=True)

    b_ax.scatter([3], [mrr_total[2] / 1000.0], color=OCEAN, s=38, zorder=6, edgecolor=CARD, linewidth=1.0)
    b_ax.annotate(
        "Break-even infra (~100 Pro · M3)",
        xy=(3, mrr_total[2] / 1000.0), xytext=(2.0, 9.2),
        fontfamily=SANS, fontsize=6.8, fontweight="bold", color=OCEAN,
        bbox=dict(boxstyle="round,pad=0.18", facecolor=CARD, edgecolor="none", alpha=0.88),
        arrowprops=dict(arrowstyle="->", color=OCEAN, lw=0.9),
    )

    b_ax.scatter([16], [mrr_total[15] / 1000.0], color=MOSS, s=46, zorder=6, edgecolor=CARD, linewidth=1.0)
    b_ax.annotate(
        "Break-even operativo (~1.600 Pro + 25 B2B)",
        xy=(16, mrr_total[15] / 1000.0), xytext=(6.2, 24.5),
        fontfamily=SANS, fontsize=6.9, fontweight="bold", color=MOSS,
        arrowprops=dict(arrowstyle="->", color=MOSS, lw=1.0),
    )

    b_ax.set_xlim(1, 24)
    b_ax.set_ylim(0, 38)
    b_ax.set_xticks([1, 3, 6, 9, 12, 15, 18, 21, 24])
    b_ax.set_xticklabels([f"M{m}" for m in [1, 3, 6, 9, 12, 15, 18, 21, 24]], fontfamily=SANS, fontsize=7.2, color=INK)
    b_ax.set_ylabel("Miles EUR/mes", fontfamily=SANS, fontsize=7.4, color=SOFT)
    b_ax.grid(True, linestyle=":", linewidth=0.55, color=BORDER, zorder=0)
    b_ax.spines["top"].set_visible(False)
    b_ax.spines["right"].set_visible(False)
    b_ax.tick_params(axis="y", labelsize=7.0, colors=MUTED)
    b_ax.legend(loc="upper left", frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=6.7)

    y = ch_bot - 0.018
    y = draw_section_head(
        ax, y, "18", "Estrategia go-to-market, comunidad científica y hoja de ruta",
        eyebrow="Captación de bajo CAC y escalado",
    )

    gtm_h = 0.128
    gtm_y = y - gtm_h
    gw = 0.204
    gtm_cards = [
        ("QR en permisos de cotos", MOSS,
         "Acuerdos con ayuntamientos para imprimir QR en pases de coto: acceso offline + prueba Pro con CAC ~0."),
        ("Contribución abierta y\ncomunidad científica", OCEAN,
         "Estudios periódicos, boletines fenológicos y datasets agregados abiertos: autoridad sin exponer código propietario ni setales privados."),
        ("Sociedades micológicas", TERRACOTTA,
         "Validadores oficiales con Pro+ gratuito prescriben Boletaria en salidas y blindan la integridad."),
        ("Campañas sept-nov", OCHRE,
         "Pauta hipersegmentada 7-10d tras lluvias y choque térmico reales; conversión directa al pase 39 EUR."),
    ]
    for idx, (gt, gc, gd) in enumerate(gtm_cards):
        gx = 0.068 + idx * (gw + 0.016)
        draw_card(ax, gx, gtm_y, gw, gtm_h, facecolor=CARD, edgecolor=BORDER, lw=0.75, radius=0.007)
        draw_accent_bar(ax, gx, gtm_y + gtm_h - 0.005, 0.005, gc, w=gw)
        ax.text(gx + 0.011, gtm_y + gtm_h - 0.012, gt, fontfamily=SANS, fontsize=6.9, fontweight="bold",
                color=gc, va="top", linespacing=1.18)
        body_offset = 0.041 if "\n" in gt else 0.030
        draw_wrapped(ax, gx + 0.011, gtm_y + gtm_h - body_offset, gd, max_width=gw - 0.022, fontsize=6.55,
                     color=SOFT, family=SERIF, linespacing=1.22)

    rm_top = gtm_y - 0.012
    rm_h = 0.0315
    rm_rows = [
        ("Fase / horizonte", "Hitos técnicos y de producto", "Tracción y negocio objetivo"),
        ("M1 - M4 · Boletáculo® v0.4", "Motor propietario Boletáculo®, estudios abiertos, DP-FedAvg y beta Recolector+ con CV", "20 validadores · 300 beta"),
        ("M5 - M9 · otoño 1 SaaS", "Boletaria Studio Pro/Pro+, S3 COG < 80 ms, mapas offline, QR municipal y piloto Boletáculo®", "5-10 cotos QR · > 100 Pro (BE infra)"),
        ("M10 - M14 · nacional y B2B", "Escrow sanitario, floradas Boletáculo®, DGT + OSM Tobler, expansión Soria/CyL, Navarra y Euskadi", "850 Pro · 15-20 B2B (59 EUR + 9%)"),
        ("M15 - M18 · Boletáculo® v1.0", "Despliegue nacional v1.0 (LiDAR 2-5 m + Sentinel-2), Pirineos, Galicia, Aragón y Andalucía", "> 1.600 Pro + 25 B2B (BE operativo)"),
    ]
    col_x = [0.068, 0.255, 0.655]
    col_w = [0.187, 0.400, 0.277]

    for r_idx, row in enumerate(rm_rows):
        ry = rm_top - (r_idx + 1) * rm_h
        is_hdr = r_idx == 0
        bg = BOLETUS_BROWN if is_hdr else (CARD if r_idx % 2 == 1 else WARM)
        ax.add_patch(Rectangle((0.068, ry), 0.864, rm_h, facecolor=bg, edgecolor=BORDER, linewidth=0.55, zorder=2))
        for c_idx, cell in enumerate(row):
            fg = "#FFFFFF" if is_hdr else (INK if c_idx == 0 else (MOSS if c_idx == 2 else SOFT))
            wt = "bold" if (is_hdr or c_idx in (0, 2)) else "normal"
            wrapped = wrap_text_to_width(cell, col_w[c_idx] - 0.016, SANS, 6.9, wt, "normal")[0]
            ax.text(col_x[c_idx] + 0.008, ry + rm_h / 2, wrapped, fontfamily=SANS,
                    fontsize=6.9 if not is_hdr else 7.2, fontweight=wt, color=fg, va="center", linespacing=1.18, zorder=3)

    return fig


def main():
    parser = argparse.ArgumentParser(description="Generate Boletaria 12-page Business Plan PDF.")
    parser.add_argument("--output", type=Path, default=DEFAULT_PDF, help="Output PDF path")
    parser.add_argument("--preview-dir", type=Path, default=None, help="Optional directory for 150-DPI page PNG previews")
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.preview_dir is not None:
        args.preview_dir.mkdir(parents=True, exist_ok=True)

    metrics = load_validation_metrics()
    total_pages = 13
    builders = [
        lambda: build_page_1(metrics, total_pages),
        lambda: build_page_2(metrics, total_pages),
        lambda: build_page_3(total_pages),
        lambda: build_page_4_mobile_gnss_cv(total_pages),
        lambda: build_page_4(metrics, total_pages),
        lambda: build_page_5(total_pages),
        lambda: build_page_6(total_pages),
        lambda: build_page_7(total_pages),
        lambda: build_page_8_competition(total_pages),
        lambda: build_page_9_cotos_and_sources(metrics, total_pages),
        lambda: build_page_10(total_pages),
        lambda: build_page_11(total_pages),
        lambda: build_page_12(total_pages),
    ]

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with PdfPages(args.output) as pdf:
            meta = pdf.infodict()
            meta["Title"] = "Boletaria: plan de negocio y estrategia de captación de clientes"
            meta["Author"] = "Boletaria research group"
            meta["Subject"] = "Plan de negocio, Boletáculo® (motor basado en IA), Boletaria Studio, Recolector+ y marketplace (2026)"
            meta["Keywords"] = "Boletaria, Boletaria Studio, Boletáculo®, Recolector+, FungiTastic, DP-FedAvg, OpenFold, Melloddy, LiDAR"
            for idx, builder in enumerate(builders, start=1):
                fig = builder()
                pdf.savefig(fig, facecolor=BG)
                if args.preview_dir is not None:
                    png_path = args.preview_dir / f"page_{idx}.png"
                    fig.savefig(png_path, dpi=150, facecolor=BG)
                plt.close(fig)

        glyph_warns = [str(w.message) for w in caught if "Glyph" in str(w.message) or "missing" in str(w.message).lower()]
        if glyph_warns:
            for gw in glyph_warns:
                print(f"GLYPH WARNING: {gw}", file=sys.stderr)
            raise SystemExit(f"Found {len(glyph_warns)} glyph warning(s)!")
        print("Glyph check passed: 0 missing-glyph warnings.")

    size_kb = args.output.stat().st_size // 1024
    print(f"Generated {args.output} ({total_pages} pages, {size_kb} KB)")


if __name__ == "__main__":
    main()
