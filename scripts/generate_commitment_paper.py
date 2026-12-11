#!/usr/bin/env python3
"""Generate an editorial-grade 7-page scientific sustainability monograph PDF for Boletaria.

Outputs:
  - web/docs/boletaria_compromiso_sostenibilidad.pdf
  - Optional 150-DPI page PNG previews for visual QA (--preview-dir)
"""

import argparse
import json
import math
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
from matplotlib.patches import Ellipse, FancyBboxPatch, Rectangle, FancyArrowPatch

# Editorial Palette (matched 1:1 with generate_business_plan.py)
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
DANGER = "#B44332"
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
DEFAULT_PDF = PROJECT_ROOT / "web" / "docs" / "boletaria_compromiso_sostenibilidad.pdf"
HERO_IMG_PATH = PROJECT_ROOT / "web" / "images" / "boletus_compromiso.png"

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


def load_verified_data() -> dict:
    """Load verified empirical datasets from data/validation and catalog."""
    data = {}
    val_dir = PROJECT_ROOT / "data" / "validation"
    for key, fname in [
        ("integrity", "integrity_and_crowding_study.json"),
        ("morcuera", "morcuera_classifier_demo.json"),
        ("ablation", "ablation_study.json"),
    ]:
        p = val_dir / fname
        if p.exists():
            data[key] = json.loads(p.read_text(encoding="utf-8"))
    cotos_p = PROJECT_ROOT / "data" / "cotos_espana_catalogo.json"
    if cotos_p.exists():
        data["cotos"] = json.loads(cotos_p.read_text(encoding="utf-8"))
    return data


def new_page():
    fig = plt.figure(figsize=(A4_W, A4_H), dpi=150, facecolor=BG)
    ax = fig.add_axes([0, 0, 1, 1], facecolor=BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    frame = Rectangle((0.035, 0.030), 0.930, 0.940, fill=False, edgecolor="#E8E2D5", linewidth=0.7)
    ax.add_patch(frame)
    return fig, ax


def draw_wordmark(fig, ax, x: float, y: float, fontsize: float = 42.0, color: str = INK):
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
    ax.text(0.068, 0.948, "Boletaria research group  ·  Dosier científico de sostenibilidad (2026)",
            fontfamily=SANS, fontsize=7.1, fontweight="bold", color=MUTED, va="center")
    ax.text(0.932, 0.948, section_label,
            fontfamily=SANS, fontsize=7.1, color=TERRACOTTA, fontweight="bold", ha="right", va="center")
    ax.plot([0.068, 0.932], [0.936, 0.936], color=RULE, linewidth=0.6)

    ax.plot([0.068, 0.932], [0.056, 0.056], color=RULE, linewidth=0.6)
    ax.text(0.068, 0.043, "Boletaria research group · 2026 · Micología sostenible, evidencia forestal y salvaguardas tecnológicas",
            fontfamily=SANS, fontsize=6.8, color=MUTED, va="center")
    ax.text(0.932, 0.043, f"Página {page_num} de {total_pages}",
            fontfamily=SANS, fontsize=7.1, fontweight="bold", color=SOFT, ha="right", va="center")


def draw_section_head(ax, y: float, num: str, title: str, eyebrow: str = None) -> float:
    if eyebrow:
        ax.text(0.068, y, eyebrow, fontfamily=SANS, fontsize=7.4, fontweight="bold",
                color=TERRACOTTA, va="top")
        y -= 0.016
    full_title = f"{num}.  {title}"
    max_pt = 0.864 * (A4_W * 72.0) * 0.99
    fs = 13.4
    while fs > 10.0 and measure_text_pt(full_title, SERIF_BI, fs, "bold", "normal") > max_pt:
        fs -= 0.3
    ax.text(0.068, y, full_title, fontfamily=SERIF_BI, fontsize=fs, fontweight="bold",
            color=INK, va="top")
    y -= 0.026
    ax.plot([0.068, 0.19], [y, y], color=TERRACOTTA, linewidth=1.6)
    ax.plot([0.195, 0.932], [y, y], color=BORDER, linewidth=0.6)
    return y - 0.014


def draw_wrapped(ax, x: float, y: float, text: str, max_width: float, fontsize: float = 9.0,
                 color: str = SOFT, family: str = SERIF, linespacing: float = 1.36,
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


def simulate_10y_ecology(kg: float, pressure: int, buttons_pct: float, practice: str):
    """Exact mirror of web/static/compromiso_sim.js ecological trajectory (years 0..10)."""
    bio_yield_kg_ha = 33.0
    buttons_frac = max(0.0, min(1.0, buttons_pct / 100.0))
    bag_penalty = 0.16 if practice == "bolsa_pisoteo" else (0.24 if practice == "rastrillado" else 0.0)
    trampling_factor = 1.0 if practice == "cesta" else (1.25 if practice == "bolsa_pisoteo" else 1.35)

    pressure_norm = max(0.0, min(1.0, (pressure - 2) / 23.0))
    trampling_loss = min(0.42, 0.30 * (pressure_norm ** 0.85) * trampling_factor)

    demand_kg_ha = kg * pressure * 1.35
    over_extraction = max(0.0, (demand_kg_ha - bio_yield_kg_ha) / bio_yield_kg_ha)

    vitality = 1.0
    spore_bank = 1.0
    soil_integrity = 1.0
    years = list(range(11))
    yields = []
    vitalities = []

    for yr in years:
        if yr == 0:
            yields.append(100.0)
            vitalities.append(100.0)
            continue
        if practice == "rastrillado":
            soil_integrity = max(0.14, soil_integrity * 0.78)
        elif practice == "bolsa_pisoteo":
            soil_integrity = max(0.58, soil_integrity * (1.0 - 0.038 * pressure_norm) + 0.015 * (1.0 - pressure_norm))
        else:
            soil_integrity = min(1.0, soil_integrity * (1.0 - 0.012 * pressure_norm) + 0.03 * (1.0 - trampling_loss))

        spore_input = max(0.05, (1.0 - buttons_frac * 0.85) * (1.0 - bag_penalty) * soil_integrity)
        extraction_stress = 0.065 * min(2.2, over_extraction) + 0.08 * buttons_frac * (0.4 + 0.6 * pressure_norm)
        natural_recovery = 0.01 if practice == "rastrillado" else 0.065 * (1.0 - pressure_norm * 0.6)

        spore_bank = max(0.10, min(1.0, spore_bank + natural_recovery * spore_input - extraction_stress))
        vitality = max(0.08, min(1.0, 0.58 * soil_integrity + 0.42 * spore_bank))

        raw_yield = (
            100.0
            * vitality
            * (1.0 - trampling_loss)
            * (max(0.18, 1.0 - 0.55 * (1.0 - math.exp(-yr * 0.45))) if practice == "rastrillado" else 1.0)
        )
        yields.append(max(4.0, min(100.0, raw_yield)))
        vitalities.append(max(6.0, min(100.0, vitality * 100.0)))

    return years, yields, vitalities, demand_kg_ha, trampling_loss


def draw_cover_art(fig, ax, rect):
    """Draw framed hero illustration (boletus_compromiso.png) on cover."""
    cx, cy, cw, ch = rect
    draw_card(ax, cx, cy, cw, ch, facecolor=CARD, edgecolor=BORDER, lw=0.9, radius=0.010, zorder=2)
    if HERO_IMG_PATH.exists():
        img = mpimg.imread(str(HERO_IMG_PATH))
        ih, iw = img.shape[0], img.shape[1]
        aspect = iw / float(ih)
        pad_x = 0.010
        pad_top = 0.010
        pad_bot = 0.028
        max_w_in = (cw - 2 * pad_x) * A4_W
        max_h_in = (ch - pad_top - pad_bot) * A4_H
        if max_w_in / aspect <= max_h_in:
            w_in = max_w_in
            h_in = max_w_in / aspect
        else:
            h_in = max_h_in
            w_in = h_in * aspect
        w_ax = w_in / A4_W
        h_ax = h_in / A4_H
        ix = cx + (cw - w_ax) / 2.0
        iy = cy + pad_bot + ((ch - pad_top - pad_bot) - h_ax) / 2.0
        img_ax = fig.add_axes([ix, iy, w_ax, h_ax], facecolor=CARD)
        img_ax.imshow(img, interpolation="lanczos")
        img_ax.axis("off")
    ax.text(cx + cw / 2.0, cy + 0.013, "Cosecha prudente · talla >= 4 cm · suelo intacto",
            fontfamily=SANS, fontsize=6.4, fontweight="bold", color=MUTED, ha="center", va="center", zorder=4)


def build_page_1(total_pages: int):
    """Page 1: Editorial cover, executive scientific thesis, 4 key metrics, and monograph index."""
    fig, ax = new_page()

    draw_card(ax, 0.068, 0.900, 0.435, 0.026, facecolor=WARM, edgecolor=BORDER, lw=0.7, radius=0.012)
    ax.text(0.080, 0.913, "Monografía científica  ·  Sostenibilidad forestal",
            fontfamily=SANS, fontsize=7.2, fontweight="bold", color=MOSS, va="center")

    draw_wordmark(fig, ax, 0.068, 0.832, fontsize=40.0, color=INK)
    ax.text(0.068, 0.812, "Boletaria research group  ·  2026",
            fontfamily=SANS, fontsize=8.0, fontweight="bold", color=BOLETUS_BROWN, va="center")
    ax.plot([0.068, 0.185], [0.799, 0.799], color=TERRACOTTA, linewidth=2.2)
    ax.plot([0.192, 0.625], [0.799, 0.799], color=BORDER, linewidth=0.7)

    cover_left_w = 0.642 - 0.068 - 0.022
    draw_wrapped(
        ax, 0.068, 0.788,
        "Sobreexplotación micológica, capacidad de carga y conservación del monte",
        max_width=cover_left_w, fontsize=14.0, color=INK, family=SERIF_BI,
        linespacing=1.18, weight="bold", style="italic", justify=False,
    )
    draw_wrapped(
        ax, 0.068, 0.726,
        "Síntesis de 29 años de ensayos forestales, productividad ibérica, normativa (Decreto 31/2017, Micocyl, Madrid, La Rioja y Aragón), dinámica a 10 años y salvaguardas de Boletáculo®, nuestro motor basado en IA.",
        max_width=cover_left_w, fontsize=8.25, color=MUTED, family=SERIF, linespacing=1.30,
    )

    draw_cover_art(fig, ax, [0.648, 0.692, 0.284, 0.234])

    # Executive Scientific Thesis Card
    draw_card(ax, 0.068, 0.542, 0.864, 0.120, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
    draw_accent_bar(ax, 0.068, 0.542, 0.120, MOSS, w=0.005)
    ax.text(0.086, 0.651, "Tesis científica central", fontfamily=SANS, fontsize=7.8, fontweight="bold",
            color=MOSS, va="top", zorder=5)
    draw_wrapped(
        ax, 0.086, 0.631,
        "El debate sobre si coger setas agota el monte tiene una respuesta científica precisa: cortar o girar con cuidado el cuerpo fructífero visible (el carpóforo) no daña la red micorrícica subterránea tras casi tres décadas de seguimiento (Egli et al., 2006). Sin embargo, la sobrepresión humana mal gestionada sí desploma la brotación futura: el pisoteo intensivo aplasta los primordios (~30 % menos cosecha), el rastrillado del mantillo rompe las hifas (-75 a -90 %) y la masificación junto a aparcamientos multiplica entre 4x y 6x la capacidad regenerativa real de un pinar ibérico (26–40,5 kg/ha/año).",
        max_width=0.864 - 0.034, fontsize=8.35, color=SOFT, family=SERIF, linespacing=1.35,
    )

    # 4 Headline Metrics (2x2 grid)
    ax.text(0.068, 0.530, "Cuatro cifras científicas que explican el equilibrio del setal",
            fontfamily=SANS, fontsize=7.8, fontweight="bold", color=TERRACOTTA, va="top")

    cards = [
        ("~30 %", "Reducción por pisoteo intensivo", TERRACOTTA,
         "En el ensayo suizo de 29 años (Egli et al., 2006), recolectar sin alterar el suelo fue inocuo, pero pisotear repetidamente las parcelas redujo ~30 % la emergencia de carpóforos al aplastar primordios."),
        ("-75 a -90 %", "Colapso por rastrillado del mantillo", DANGER,
         "Levantar pinocha, musgo y humus con rastrillos rompe las raíces micorrizadas superficiales y deseca el micelio (Luoma et al., 2006; Pilz & Norvell), hundiendo la cosecha durante años."),
        ("26–40,5 kg", "Productividad real por ha y año", MOSS,
         "En pinares ibéricos de Pinus sylvestris y P. pinaster (Martínez-Peña et al., 2012; Micocyl), la producción media anual ronda 26–40,5 kg/ha de peso fresco (punto medio ~33 kg/ha/año)."),
        ("2–4 kg", "Cupo responsable por persona y día", OCEAN,
         "Limitar la cesta al autoconsumo prudente (2–4 kg/jornada), respetar talla mínima >= 4 cm y dejar un 20–30 % de ejemplares maduros sin recoger protege el banco de esporas y la equidad."),
    ]
    cw, ch = 0.420, 0.130
    positions = [(0.068, 0.378), (0.512, 0.378), (0.068, 0.232), (0.512, 0.232)]
    for (num_txt, title_txt, col, desc_txt), (cx, cy) in zip(cards, positions):
        draw_card(ax, cx, cy, cw, ch, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.009)
        draw_accent_bar(ax, cx, cy + 0.010, ch - 0.020, col, w=0.0045)
        ax.text(cx + 0.018, cy + ch - 0.015, num_txt, fontfamily=SERIF_BI, fontsize=15.5,
                fontweight="bold", color=col, va="top")
        ax.text(cx + 0.018, cy + ch - 0.047, title_txt, fontfamily=SANS, fontsize=8.0,
                fontweight="bold", color=INK, va="top")
        draw_wrapped(ax, cx + 0.018, cy + ch - 0.067, desc_txt, max_width=cw - 0.032,
                     fontsize=7.75, color=SOFT, family=SERIF, linespacing=1.30)

    # Bottom Roadmap / Index of the 7-Page Monograph
    draw_card(ax, 0.068, 0.078, 0.864, 0.134, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.009)
    ax.add_patch(Rectangle((0.068, 0.186), 0.864, 0.026, facecolor=BOLETUS_BROWN, edgecolor="none", zorder=3))
    ax.text(0.084, 0.199, "Estructura de la monografía (7 páginas)", fontfamily=SANS, fontsize=7.5,
            fontweight="bold", color="#FFFFFF", va="center", zorder=4)

    toc_items = [
        ("Pág. 2 · Evidencia de campo (29 años)", "Egli et al. (2006) frente a rastrillado del mantillo (Luoma et al., 2006)."),
        ("Pág. 3 · Productividad y carga", "26–40,5 kg/ha/año en pinares (Martínez-Peña et al.) y sesgo de acceso."),
        ("Pág. 4 · Normativa española", "Decreto 31/2017 de CyL, Micocyl, Madrid, La Rioja, Aragón y cupo 2–4 kg."),
        ("Pág. 5 · Declive a 10 años", "4 mecanismos de desaparición local y simulación multianual comparada."),
        ("Pág. 6 · Salvaguardas de Boletáculo®", "Privacidad zero-leak, Boletaria Studio, afluencia y Recolector+."),
        ("Pág. 7 · Reglas y bibliografía", "Compromiso práctico de recolección y referencias científicas completas."),
    ]
    col_x = [0.084, 0.506]
    for idx, (t, d) in enumerate(toc_items):
        col_i = idx % 2
        row_i = idx // 2
        tx = col_x[col_i]
        ty = 0.172 - row_i * 0.031
        ax.text(tx, ty, t, fontfamily=SANS, fontsize=7.1, fontweight="bold", color=TERRACOTTA, va="top")
        ax.text(tx, ty - 0.0125, d, fontfamily=SERIF, fontsize=7.0, color=SOFT, va="top")

    ax.plot([0.068, 0.932], [0.056, 0.056], color=RULE, linewidth=0.6)
    ax.text(0.068, 0.043, "Boletaria research group · 2026 · Dosier científico de sostenibilidad y conservación micológica",
            fontfamily=SANS, fontsize=6.9, color=MUTED, va="center")
    ax.text(0.932, 0.043, f"Página 1 de {total_pages}",
            fontfamily=SANS, fontsize=7.1, fontweight="bold", color=SOFT, ha="right", va="center")
    return fig


def build_page_2(total_pages: int):
    """Page 2: 29-year field evidence (Egli et al., 2006) + Duff raking impact (Luoma et al., Pilz & Norvell)."""
    fig, ax = new_page()
    draw_running_chrome(ax, 2, total_pages, "Evidencia experimental de campo (29 años)")

    y = draw_section_head(
        ax, 0.912, "1", "Recolección limpia frente a pisoteo: el experimento suizo de 29 años (Egli et al., 2006)",
        eyebrow="Ensayo de larga duración en Biological Conservation",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Entre 1975 y 2003, el Instituto Federal Suizo de Investigación Forestal (WSL) mantuvo en la reserva micológica de La Chanéaz el experimento de campo más largo jamás publicado sobre recolección de hongos silvestres (Egli et al., 2006, Biological Conservation, 129: 271–276). Se compararon parcelas testigo sin cosecha frente a parcelas recolectadas sistemáticamente mediante corte con navaja o arranque por torsión suave, separando además el efecto mecánico del pisoteo humano.",
        max_width=0.864, fontsize=8.5, color=SOFT, family=SERIF, linespacing=1.35,
    )

    # 3 Comparison Cards: Cutting vs Pulling vs Trampling
    y -= 0.008
    c_h = 0.112
    c_y = y - c_h
    cw = 0.274
    egli_cards = [
        ("Corte limpio frente a torsión", MOSS,
         "Sin diferencia significativa",
         "Tanto cortar con navaja como girar con suavidad el pie mantuvieron intacta la producción de carpóforos durante 29 campañas seguidas, siempre sin remover el sustrato."),
        ("Carpóforo frente a micelio", OCEAN,
         "Analogía árbol-fruto",
         "El boletus visible es solo el órgano reproductor temporal; el organismo perenne es la red de hifas micorrícicas unida a las raíces vivas de pinos, robles o hayas."),
        ("Efecto aislado del pisoteo", TERRACOTTA,
         "~30 % menos emergencia",
         "Pisotear repetidamente la parcela compactó el horizonte orgánico y aplastó primordios submilimétricos antes de brotar, reduciendo la cosecha en torno a un 30 %."),
    ]
    for idx, (ct, cc, cstat, cdesc) in enumerate(egli_cards):
        cx = 0.068 + idx * (cw + 0.021)
        draw_card(ax, cx, c_y, cw, c_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
        draw_accent_bar(ax, cx, c_y + c_h - 0.006, 0.006, cc, w=cw)
        ax.text(cx + 0.012, c_y + c_h - 0.016, ct, fontfamily=SANS, fontsize=7.3, fontweight="bold", color=INK, va="top")
        ax.text(cx + 0.012, c_y + c_h - 0.034, cstat, fontfamily=SERIF_BI, fontsize=8.4, fontweight="bold", color=cc, va="top")
        draw_wrapped(ax, cx + 0.012, c_y + c_h - 0.055, cdesc, max_width=cw - 0.024, fontsize=7.25,
                     color=SOFT, family=SERIF, linespacing=1.24)

    y = c_y - 0.018
    y = draw_section_head(
        ax, y, "2", "Impacto del rastrillado del mantillo: colapso sostenido de -75 a -90 %",
        eyebrow="Evidencia experimental de perturbación del suelo",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "A diferencia de la recogida limpia sobre el mantillo, apartar la capa de pinocha, hojas y musgo con rastrillos, azadillas o bastones para buscar botones ocultos provoca una lesión estructural directa sobre el micelio activo. Estudios experimentales controlados en bosques de coníferas (Luoma et al., 2006, Forest Ecology and Management, 236: 65–75; Pilz & Norvell, 2003) demostraron que el rastrillado profundo rompe las puntas ectomicorrícicas finas de los primeros 2–5 cm de suelo y expone el sustrato a desecación rápida.\n"
        "Cuando la hojarasca removida no se repone de inmediato, la producción de carpóforos en las campañas siguientes se desploma entre un 75 % y un 90 % y tarda años en recuperarse. Incluso reponiendo manualmente la pinocha tras rastrillar, las pérdidas medias rondaron el 45–55 % respecto a las parcelas testigo intactas.",
        max_width=0.864, fontsize=8.45, color=SOFT, family=SERIF, linespacing=1.35, para_gap=0.005,
    )

    # Chart 1: Experimental Impact Bar Chart
    ch_top = y - 0.014
    ch_bot = 0.168
    ch_h = ch_top - ch_bot
    draw_card(ax, 0.068, ch_bot, 0.864, ch_h, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.086, ch_top - 0.014, "Impacto experimental por práctica de recolección sobre la cosecha futura",
            fontfamily=SANS, fontsize=7.8, fontweight="bold", color=BOLETUS_BROWN, va="top")
    ax.text(0.086, ch_top - 0.030, "Producción relativa frente a parcela testigo sin perturbar (100 %); síntesis de Egli et al. (2006) y Luoma et al. (2006)",
            fontfamily=SERIF, fontsize=7.3, style="italic", color=MUTED, va="top")

    chart_ax = fig.add_axes([0.330, ch_bot + 0.034, 0.575, ch_h - 0.082], facecolor=CARD)
    practices = [
        "Rastrillado profundo\nsin reposición (Luoma et al.)",
        "Rastrillado superficial\ncon reposición (Luoma et al.)",
        "Pisoteo repetido\nen senda/rodal (Egli et al.)",
        "Corte o torsión limpia\nsin pisoteo (Egli et al.)",
    ]
    vals = [17.5, 45.0, 70.0, 99.0]  # midpoint of -75 to -90% => 10-25% retained (17.5% mean), ~45%, ~70%, ~99-100%
    colors = [DANGER, TERRACOTTA, OCHRE, MOSS]
    notes = ["10–25 %  (caída -75 a -90 %)", "~45 %  (caída -55 %)", "~70 % (-30 %)", "~100 %  (sin daño micelio)"]

    y_pos = np.arange(len(practices))
    bars = chart_ax.barh(y_pos, vals, height=0.54, color=colors, edgecolor="none", zorder=3)
    chart_ax.axvline(100.0, color=MOSS, linestyle="--", linewidth=1.1, alpha=0.75, zorder=2)
    chart_ax.axvspan(10.0, 25.0, ymin=0.0, ymax=0.25, color=DANGER, alpha=0.08, zorder=1)
    # Error bar showing 10-25% range on deep raking
    chart_ax.errorbar([17.5], [0], xerr=[[7.5], [7.5]], fmt="none", ecolor=INK, elinewidth=1.2, capsize=3.5, zorder=5)

    for b, val, note in zip(bars, vals, notes):
        txt_x = max(val + 2.5, 28.0) if val < 25 else val + 2.5
        chart_ax.text(txt_x, b.get_y() + b.get_height() / 2.0, note,
                      fontfamily=SANS, fontsize=7.0, fontweight="bold", color=INK, va="center")

    chart_ax.set_yticks(y_pos)
    chart_ax.set_yticklabels(practices, fontfamily=SANS, fontsize=7.2, color=INK)
    chart_ax.set_xlim(0, 148)
    chart_ax.set_xlabel("Producción futura relativa de carpóforos (%)", fontfamily=SANS, fontsize=7.2, color=SOFT)
    chart_ax.grid(axis="x", linestyle=":", linewidth=0.55, color=BORDER, zorder=0)
    chart_ax.spines["top"].set_visible(False)
    chart_ax.spines["right"].set_visible(False)
    chart_ax.tick_params(axis="x", labelsize=7.0, colors=MUTED)

    # Bottom takeaway callout
    draw_card(ax, 0.068, 0.078, 0.864, 0.072, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.008)
    draw_accent_bar(ax, 0.068, 0.078, 0.072, TERRACOTTA, w=0.0045)
    ax.text(0.085, 0.139, "Conclusión operativa del experimento de campo",
            fontfamily=SANS, fontsize=7.5, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.085, 0.122,
        "La recolección responsable no es incompatible con la conservación del bosque: el verdadero vector de degradación no es cortar setas maduras con cesta, sino compactar el suelo por masificación peatonal (~30 % de merma) y remover el mantillo con rastrillos (-75 a -90 % de colapso productivo).",
        max_width=0.832, fontsize=7.95, color=SOFT, family=SERIF, linespacing=1.28,
    )

    return fig


def build_page_3(data: dict, total_pages: int):
    """Page 3: Real Iberian pine productivity (26-40.5 kg/ha/yr) + Carrying capacity + Crowding bias."""
    fig, ax = new_page()
    draw_running_chrome(ax, 3, total_pages, "Productividad ibérica y capacidad de carga")

    y = draw_section_head(
        ax, 0.912, "3", "Productividad real en pinares ibéricos y cálculo de capacidad de carga",
        eyebrow="Martínez-Peña et al. (2012), Micocyl y de Frutos et al. (2019)",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Las series permanentes de Cesefor–Micocyl en pinares montanos de Pinus sylvestris y Pinus pinaster en el norte y centro de España (Martínez-Peña et al., 2012, Mycorrhiza) cuantifican con exactitud cuánta biomasa fúngica produce realmente un bosque ibérico. En masas productivas, el rendimiento medio de Boletus edulis se sitúa entre 26 y 40,5 kg/ha/año de peso fresco (media ~33 kg/ha/año), concentrado en masas maduras de 40–70 años, con fuerte variabilidad interanual (otoños secos por debajo de 5 kg/ha frente a picos históricos > 200 kg/ha).",
        max_width=0.864, fontsize=8.45, color=SOFT, family=SERIF, linespacing=1.34,
    )

    # Mathematical Carrying Capacity Card
    y -= 0.008
    cap_h = 0.162
    cap_y = y - cap_h
    draw_card(ax, 0.068, cap_y, 0.864, cap_h, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.009)
    draw_accent_bar(ax, 0.068, cap_y, cap_h, MOSS, w=0.005)
    ax.text(0.086, cap_y + cap_h - 0.012, "Balance de capacidad de carga en una hectárea de pinar productivo (~33 kg/ha/año)",
            fontfamily=SANS, fontsize=7.6, fontweight="bold", color=MOSS, va="top")

    eq_cols = [
        ("Oferta biológica renovable", MOSS,
         "• Producción: 26–40,5 kg/ha/año\n• Reserva esporas (20–30 %) + fauna:\n  ~9–10 kg/ha permanecen en monte.\n• Envolvente sostenible: ~23 kg/ha/año."),
        ("Escenario sostenible (Boletaria)", OCEAN,
         "• 4 recolectores/ha · cesta de 2,5 kg\n• Frecuencia pico estacional (1,35x):\n  D = 2,5 x 4 x 1,35 = 13,5 kg/ha/año\n• Ratio demanda/oferta: 0,41x (equilibrio)."),
        ("Sábado masificado (de Frutos et al.)", DANGER,
         "• 20 recolectores/ha · cestas 6–8 kg\n• Demanda potencial en el rodal:\n  D = 120 a 160 kg/ha en pocas semanas\n• Ratio: 4x a 6x la producción anual."),
    ]
    ew = 0.268
    for idx, (et, ec, ed) in enumerate(eq_cols):
        ex = 0.086 + idx * (ew + 0.014)
        ey = cap_y + 0.012
        eh = cap_h - 0.042
        draw_card(ax, ex, ey, ew, eh, facecolor=CARD, edgecolor=BORDER, lw=0.7, radius=0.007)
        ax.text(ex + 0.011, ey + eh - 0.010, et, fontfamily=SANS, fontsize=7.15, fontweight="bold", color=ec, va="top")
        draw_wrapped(ax, ex + 0.011, ey + eh - 0.029, ed, max_width=ew - 0.020, fontsize=7.0,
                     color=SOFT, family=SERIF, linespacing=1.22, justify=False)

    # Verified Crowding / Accessibility Bias explanation
    crowd = data.get("integrity", {}).get("crowding_study", {})
    bins = crowd.get("walk_time_bins", [])
    n_gbif = crowd.get("n_sightings", 91)
    enrich_15 = bins[0].get("sampling_enrichment", 8.99) if bins else 8.99
    gbif_30 = crowd.get("gbif_within_30min_pct", 15.4)
    bg_30 = crowd.get("bg_within_30min_pct", 2.7)
    auc_acc = crowd.get("accessibility_bias_roc_auc", 0.678)

    y = cap_y - 0.014
    y = draw_wrapped(
        ax, 0.068, y,
        f"¿Por qué se supera tan fácil la capacidad de carga en ciertas laderas? Tal como modelizan de Frutos et al. (2019, Forest Policy and Economics), la presión recolectora no se reparte homogéneamente por el monte, sino que se concentra junto a los aparcamientos. En nuestra auditoría sobre n={n_gbif} citas reales de la Sierra de Guadarrama y Montejo, el radio a < 15 min a pie de un parking concentra {enrich_15:.2f}x más densidad de muestreo ({gbif_30:.1f} % de citas a < 30 min frente a solo {bg_30:.1f} % de la superficie forestal; ROC-AUC de sesgo de acceso = {auc_acc:.3f}).",
        max_width=0.864, fontsize=8.25, color=SOFT, family=SERIF, linespacing=1.32,
    )

    # Dual Panel Chart
    ch_top = y - 0.012
    ch_bot = 0.080
    ch_h = ch_top - ch_bot
    draw_card(ax, 0.068, ch_bot, 0.864, ch_h, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.086, ch_top - 0.013, "A. Demanda frente a capacidad del pinar (kg/ha·año)",
            fontfamily=SANS, fontsize=7.5, fontweight="bold", color=BOLETUS_BROWN, va="top")
    ax.text(0.515, ch_top - 0.013, "B. Concentración por distancia al aparcamiento (n=91)",
            fontfamily=SANS, fontsize=7.5, fontweight="bold", color=TERRACOTTA, va="top")

    # Left panel: Demand vs Supply
    ax_l = fig.add_axes([0.128, ch_bot + 0.055, 0.332, ch_h - 0.100], facecolor=CARD)
    scen_names = ["Boletaria\n(2,5 kg·4 rec)", "Cupo 3 kg\n(6 rec/ha)", "Sábado pico\n(6 kg·16 rec)", "Saturación\n(8 kg·20 rec)"]
    scen_vals = [13.5, 24.3, 129.6, 160.0]
    scen_cols = [MOSS, OCEAN, TERRACOTTA, DANGER]
    x_i = np.arange(len(scen_names))
    b_l = ax_l.bar(x_i, scen_vals, width=0.56, color=scen_cols, zorder=3)
    ax_l.axhspan(26.0, 40.5, color=MOSS, alpha=0.14, zorder=1, label="Oferta real (26–40,5 kg/ha)")
    ax_l.axhline(33.0, color=MOSS, linestyle="--", linewidth=1.1, zorder=2)
    for b, v in zip(b_l, scen_vals):
        ax_l.text(b.get_x() + b.get_width() / 2.0, v + 3.5, f"{v:.0f} kg",
                  fontfamily=SANS, fontsize=6.9, fontweight="bold", color=INK, ha="center")
    ax_l.set_xticks(x_i)
    ax_l.set_xticklabels(scen_names, fontfamily=SANS, fontsize=6.5, color=INK)
    ax_l.set_ylim(0, 185)
    ax_l.set_ylabel("kg / ha · año", fontfamily=SANS, fontsize=7.0, color=SOFT)
    ax_l.grid(axis="y", linestyle=":", linewidth=0.5, color=BORDER, zorder=0)
    ax_l.spines["top"].set_visible(False)
    ax_l.spines["right"].set_visible(False)
    ax_l.tick_params(axis="y", labelsize=6.8, colors=MUTED)
    ax_l.legend(loc="upper left", frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=6.4)

    # Right panel: Walk time enrichment from verified JSON
    ax_r = fig.add_axes([0.555, ch_bot + 0.055, 0.350, ch_h - 0.100], facecolor=CARD)
    if bins:
        b_labels = [b["bin"].replace("–", "-") for b in bins]
        b_enrich = [float(b["sampling_enrichment"]) for b in bins]
    else:
        b_labels = ["< 15 min", "15-30 min", "30-60 min", "60-120 min", "> 120 min"]
        b_enrich = [8.99, 4.55, 1.35, 1.44, 0.64]
    r_cols = [DANGER, TERRACOTTA, OCHRE, OCEAN, MOSS]
    xr = np.arange(len(b_labels))
    b_r = ax_r.bar(xr, b_enrich, width=0.56, color=r_cols, zorder=3)
    ax_r.axhline(1.0, color=MUTED, linestyle="--", linewidth=1.0, zorder=2, label="Reparto neutro (1,0x)")
    for b, v in zip(b_r, b_enrich):
        lbl_y = max(v + 0.25, 1.24)
        ax_r.text(b.get_x() + b.get_width() / 2.0, lbl_y, f"{v:.2f}x".replace(".", ","),
                  fontfamily=SANS, fontsize=6.9, fontweight="bold", color=INK, ha="center")
    ax_r.set_xticks(xr)
    ax_r.set_xticklabels(b_labels, fontfamily=SANS, fontsize=6.5, color=INK)
    ax_r.set_ylim(0, 10.6)
    ax_r.set_ylabel("Sobrerrepresentación relativa (x)", fontfamily=SANS, fontsize=7.0, color=SOFT)
    ax_r.grid(axis="y", linestyle=":", linewidth=0.5, color=BORDER, zorder=0)
    ax_r.spines["top"].set_visible(False)
    ax_r.spines["right"].set_visible(False)
    ax_r.tick_params(axis="y", labelsize=6.8, colors=MUTED)
    ax_r.legend(loc="upper right", frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=6.4)

    return fig


def build_page_4(total_pages: int):
    """Page 4: Complete Spanish regulatory comparison + 2-4 kg recommended quota & field protocol."""
    fig, ax = new_page()
    draw_running_chrome(ax, 4, total_pages, "Normativa española y cupos responsables")

    y = draw_section_head(
        ax, 0.912, "4", "Comparativa completa de normativa en España y cupo recomendado (2–4 kg)",
        eyebrow="Decreto 31/2017 de Castilla y León, Micocyl, Madrid, La Rioja y Aragón",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "En España la regulación micológica combina decretos autonómicos para montes libres (normalmente 3 kg/persona/día) con acotados municipales o parques micológicos que fijan permisos nominales de 5 a 10 kg/día y financian la guardería forestal. Boletaria recomienda en todo caso un objetivo ético de autoconsumo de 2 a 4 kg/persona/jornada, respetando siempre la norma local más restrictiva.",
        max_width=0.864, fontsize=8.45, color=SOFT, family=SERIF, linespacing=1.34,
    )

    # Comprehensive Regulatory Table
    table_top = y - 0.010
    hdr_h = 0.030
    row_h = 0.064
    col_x = [0.068, 0.252, 0.378, 0.650]
    col_w = [0.184, 0.126, 0.272, 0.282]

    headers = ("Marco / territorio", "Cupo persona/día", "Talla mínima y reglas de campo", "Objetivo ecológico y gestión")
    ry_hdr = table_top - hdr_h
    ax.add_patch(Rectangle((0.068, ry_hdr), 0.864, hdr_h, facecolor=BOLETUS_BROWN, edgecolor=BORDER, linewidth=0.55, zorder=2))
    for c_idx, htxt in enumerate(headers):
        ax.text(col_x[c_idx] + 0.008, ry_hdr + hdr_h / 2.0, htxt, fontfamily=SANS, fontsize=7.2,
                fontweight="bold", color="#FFFFFF", va="center", zorder=3)

    reg_rows = [
        ("Decreto 31/2017\nCastilla y León\n(montes libres)",
         "3 kg / día\n(autoconsumo)",
         "Sombrero >= 4 cm en Boletus edulis (y otras tallas por especie). Prohibido rastrillos, azadas y bolsas plásticas; cesta rígida aireada obligatoria.",
         "Frenar extracción comercial encubierta y permitir que el ejemplar abra poros y esporule antes del corte."),
        ("Red Micocyl y\nMontes de Soria\n(cotos de CyL)",
         "5 kg / día\nrecreativo\n(30-50 kg com.)",
         "Permiso nominal QR/PDF obligatorio (~5 EUR/día). Tallas mínimas del Decreto 31/2017; prohibido arrancar ejemplares inmaduros o remover humus.",
         "Financiar guardería forestal, señalización de acotados (~170.000 ha en Soria) y ordenación micológica."),
        ("Comunidad de Madrid\n(Guadarrama / Lozoya /\nRascafría / Canencia)",
         "0 kg en PNSG\n5–10 kg / día en\ncotos locales",
         "Prohibición total en Parque Nacional Sierra de Guadarrama y Hayedo de Montejo. En montes municipales (Rascafría, Lozoya, Canencia): permiso, navaja < 11 cm y cesta.",
         "Proteger ecosistemas vulnerables del PNSG y ordenar la alta presión metropolitana del fin de semana."),
        ("La Rioja\n(decreto regulador\ny acotados)",
         "3 kg / día libre\n5–6 kg / día en\nacotados",
         "En terrenos no acotados prohíbe recoger lunes y martes (salvo festivos). Cesta rígida transpirable; prohibida remoción del suelo y recogida nocturna.",
         "Establecer días de descanso en libres para regeneración y asegurar dispersión continua de esporas."),
        ("Aragón\n(Decreto 179/2014 /\nAlbarracín / Pirineo)",
         "3 kg / día libre\n5–12 kg / día en\nacotados",
         "Tallas mínimas por especie; prohibido cualquier utensilio que remueva el mantillo y recolección nocturna. Prohibido en P.N. Ordesa y Monte Perdido.",
         "Compatibilizar turismo micológico ordenado (MicoAragón, Albarracín) con conservación pirenaica e ibérica."),
        ("Criterio ético\nBoletaria\n(recomendado)",
         "2–4 kg / jornada\n(siempre <= tope\nlegal local)",
         "0 % botones < 4 cm. Dejar intactos el 20–30 % de ejemplares maduros/pasados; tapar el hueco con pinocha tras cortar; usar cesta de mimbre.",
         "Preservar el banco genético de esporas, evitar pisoteo innecesario y compartir el monte con equidad."),
    ]

    for r_idx, row in enumerate(reg_rows):
        ry = ry_hdr - (r_idx + 1) * row_h
        is_ethical = (r_idx == len(reg_rows) - 1)
        bg = "#EEF3EE" if is_ethical else (CARD if r_idx % 2 == 0 else WARM)
        ax.add_patch(Rectangle((0.068, ry), 0.864, row_h, facecolor=bg, edgecolor=BORDER, linewidth=0.55, zorder=2))
        if is_ethical:
            draw_accent_bar(ax, 0.068, ry, row_h, MOSS, w=0.0045, zorder=4)
        for c_idx, cell in enumerate(row):
            fg = MOSS if (is_ethical and c_idx in (0, 1)) else (INK if c_idx == 0 else (TERRACOTTA if c_idx == 1 else SOFT))
            wt = "bold" if c_idx in (0, 1) else "normal"
            fam = SANS if c_idx in (0, 1) else SERIF
            fs = 6.9 if c_idx in (0, 1) else 7.05
            wrapped = wrap_text_to_width(cell, col_w[c_idx] - 0.015, fam, fs, wt, "normal")
            txt = "\n".join(wrapped)
            ax.text(col_x[c_idx] + 0.008, ry + row_h / 2.0, txt, fontfamily=fam, fontsize=fs,
                    fontweight=wt, color=fg, va="center", linespacing=1.18, zorder=3)

    # Bottom 4 Operational Rules of Thumb
    rules_top = ry_hdr - len(reg_rows) * row_h - 0.020
    ax.text(0.068, rules_top, "Protocolo práctico de campo: 4 reglas innegociables del recolector responsable",
            fontfamily=SANS, fontsize=7.7, fontweight="bold", color=TERRACOTTA, va="top")

    rules = [
        ("1. Talla mínima >= 4 cm", MOSS,
         "Nunca cortes botones cerrados: hasta alcanzar unos 4 cm de sombrero el himenio no abre los poros ni libera esporas maduras."),
        ("2. Cesta de mimbre o malla rígida", OCEAN,
         "Jamás bolsas de plástico ni cubos cerrados: fermentan las setas, multiplican toxinas bacterianas e impiden la lluvia de esporas."),
        ("3. Suelo y mantillo intactos", DANGER,
         "Cero rastrillos, cero bastones removiendo musgo. Corta o gira con suavidad y vuelve a cubrir suavemente el alvéolo con pinocha."),
        ("4. Dejar 20–30 % maduros y rotar zonas", OCHRE,
         "Respeta ejemplares pasados (son auténticas fábricas de esporas), camina con cuidado fuera de regueros y evita volver al mismo rodal cada 48 h."),
    ]
    rw, rh = 0.422, 0.088
    r_y_top = rules_top - 0.018
    r_positions = [
        (0.068, r_y_top - rh),
        (0.510, r_y_top - rh),
        (0.068, r_y_top - 2 * rh - 0.012),
        (0.510, r_y_top - 2 * rh - 0.012),
    ]
    for (rt, rc, rd), (rx, ry_pos) in zip(rules, r_positions):
        draw_card(ax, rx, ry_pos, rw, rh, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
        draw_accent_bar(ax, rx, ry_pos + 0.008, rh - 0.016, rc, w=0.0045)
        ax.text(rx + 0.016, ry_pos + rh - 0.013, rt, fontfamily=SANS, fontsize=7.6, fontweight="bold", color=rc, va="top")
        draw_wrapped(ax, rx + 0.016, ry_pos + rh - 0.032, rd, max_width=rw - 0.028, fontsize=7.35,
                     color=SOFT, family=SERIF, linespacing=1.24)

    return fig


def build_page_5(total_pages: int):
    """Page 5: 4 mechanisms of local decline & disappearance + 10-year comparative simulation chart."""
    fig, ax = new_page()
    draw_running_chrome(ax, 5, total_pages, "Mecanismos de declive y simulación a 10 años")

    y = draw_section_head(
        ax, 0.912, "5", "Los 4 mecanismos de declive y desaparición local del setal",
        eyebrow="Dinámica ecológica acumulada",
    )

    mechs = [
        ("1. Compactación y aplastamiento de primordios (~30 %)", TERRACOTTA,
         "Los primordios bajo la pinocha son milimétricos y extremadamente frágiles. El tránsito intenso junto a parkings compacta el poro edáfico, reduce el oxígeno e infiltra peor el agua, recortando en torno a un 30 % la emergencia (Egli et al., 2006)."),
        ("2. Ruptura física del micelio por rastrillado (-75 a -90 %)", DANGER,
         "Levantar la capa superficial de hojarasca y musgo desgarra las hifas activas y las raíces micorrizadas finas, secando el mantillo en pocos días. Sin reposición provoca caídas del 75 % al 90 % en las campañas siguientes (Luoma et al., 2006)."),
        ("3. Bloqueo de esporulación por botones inmaduros (< 4 cm)", OCEAN,
         "Cosechar ejemplares jóvenes antes de que el himenio libere esporas y transportarlos en bolsas cerradas corta el reclutamiento sexual necesario para renovar genéticamente los setales y colonizar pinos o robles jóvenes."),
        ("4. Sinergia con sequía estival y cambio climático", OCHRE,
         "En montaña mediterránea el micelio soporta veranos cálidos gracias a las reservas del huésped arbóreo y a la esponja de humus. Un rodal erosionado y compactado pierde retención hídrica superficial y puede pasar años sin fructificar."),
    ]
    mw, mh = 0.422, 0.114
    m_pos = [
        (0.068, y - mh),
        (0.510, y - mh),
        (0.068, y - 2 * mh - 0.012),
        (0.510, y - 2 * mh - 0.012),
    ]
    for (mt, mc, md), (mx, my) in zip(mechs, m_pos):
        draw_card(ax, mx, my, mw, mh, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
        draw_accent_bar(ax, mx, my + 0.008, mh - 0.016, mc, w=0.0045)
        ax.text(mx + 0.016, my + mh - 0.013, mt, fontfamily=SANS, fontsize=7.4, fontweight="bold", color=mc, va="top")
        draw_wrapped(ax, mx + 0.016, my + mh - 0.032, md, max_width=mw - 0.028, fontsize=7.4,
                     color=SOFT, family=SERIF, linespacing=1.25)

    # 10-Year Multi-Annual Simulation Chart (same ecological model as compromiso_sim.js)
    y_after_mechs = y - 2 * mh - 0.028
    y_after_mechs = draw_section_head(
        ax, y_after_mechs, "6", "Trayectoria multianual a 10 años: práctica responsable, masificación y rastrillado",
        eyebrow="Modelo ecológico calibrado (año 0 = 100 % · capacidad media = 33 kg/ha/año)",
    )

    ch_top = y_after_mechs - 0.006
    ch_bot = 0.080
    ch_h = ch_top - ch_bot
    draw_card(ax, 0.068, ch_bot, 0.864, ch_h, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.010)

    s_resp = simulate_10y_ecology(kg=2.5, pressure=4, buttons_pct=0, practice="cesta")
    s_mass = simulate_10y_ecology(kg=6.0, pressure=16, buttons_pct=35, practice="bolsa_pisoteo")
    s_rake = simulate_10y_ecology(kg=10.0, pressure=24, buttons_pct=70, practice="rastrillado")

    sim_ax = fig.add_axes([0.130, ch_bot + 0.120, 0.770, ch_h - 0.195], facecolor=CARD)
    yrs = s_resp[0]

    sim_ax.axhspan(0, 25, color=DANGER, alpha=0.08, zorder=1)
    sim_ax.text(6.75, 14.5, "Umbral de agotamiento / desaparición local (< 25 %)",
                fontfamily=SANS, fontsize=6.85, fontweight="bold", color=DANGER, ha="center", alpha=0.92, zorder=2)
    sim_ax.axhline(100, color=MOSS, linestyle="--", linewidth=1.1, alpha=0.75, zorder=2)

    sim_ax.plot(yrs, s_resp[1], color=MOSS, linewidth=2.4, marker="o", markersize=4.0,
                label=f"Responsable Boletaria (2,5 kg · 4 rec/ha · cesta) -> A10: {round(s_resp[1][-1])} %", zorder=5)
    sim_ax.plot(yrs, s_mass[1], color=TERRACOTTA, linewidth=2.3, marker="s", markersize=3.8,
                label=f"Masificado (6 kg · 16 rec/ha · 35 % botones) -> A10: {round(s_mass[1][-1])} %", zorder=4)
    sim_ax.plot(yrs, s_rake[1], color=DANGER, linewidth=2.3, linestyle="-.", marker="^", markersize=4.0,
                label=f"Sobreexplotación + rastrillado (10 kg · 24 rec/ha) -> A10: {round(s_rake[1][-1])} %", zorder=4)

    # Subtle vitality curve for masificado to show spore bank erosion
    sim_ax.plot(yrs, s_mass[2], color=OCEAN, linewidth=1.5, linestyle=":",
                label=f"Vitalidad micelio / esporas (masificado) -> A10: {round(s_mass[2][-1])} %", zorder=3)

    # Direct end-point annotations
    for y_end, col in [
        (s_resp[1][-1], MOSS),
        (s_mass[1][-1], TERRACOTTA),
        (s_rake[1][-1], DANGER),
    ]:
        sim_ax.text(10.12, y_end, f"{round(y_end)} %", fontfamily=SANS, fontsize=7.2,
                    fontweight="bold", color=col, va="center")

    sim_ax.set_xlim(-0.2, 10.85)
    sim_ax.set_ylim(0, 112)
    sim_ax.set_xticks(yrs)
    sim_ax.set_xticklabels(["Hoy" if yv == 0 else f"A{yv}" for yv in yrs], fontfamily=SANS, fontsize=7.1, color=INK)
    sim_ax.set_ylabel("Producción relativa de carpóforos (%)", fontfamily=SANS, fontsize=7.3, color=SOFT)
    sim_ax.grid(True, linestyle=":", linewidth=0.55, color=BORDER, zorder=0)
    sim_ax.spines["top"].set_visible(False)
    sim_ax.spines["right"].set_visible(False)
    sim_ax.tick_params(axis="y", labelsize=7.0, colors=MUTED)
    sim_ax.legend(loc="lower center", bbox_to_anchor=(0.48, 1.02), ncol=2, frameon=True,
                  facecolor=BG, edgecolor=BORDER, fontsize=6.45, columnspacing=1.2)

    # Summary strip inside bottom of card
    sum_y = ch_bot + 0.015
    sum_h = 0.068
    sw = 0.264
    sum_items = [
        ("Responsable (año 10)", f"{round(s_resp[1][-1])} % prod. · {round(s_resp[2][-1])} % micelio", MOSS,
         "Demanda ~13,5 kg/ha; esporulación íntegra."),
        ("Masificado (año 10)", f"{round(s_mass[1][-1])} % prod. · {round(s_mass[2][-1])} % micelio", TERRACOTTA,
         "Demanda ~130 kg/ha; pisoteo y corte prematuro."),
        ("Rastrillado (año 10)", f"{round(s_rake[1][-1])} % prod. · {round(s_rake[2][-1])} % micelio", DANGER,
         "Colapso bajo umbral < 25 % desde año 2–3."),
    ]
    for idx, (st, sv, sc, sd) in enumerate(sum_items):
        sx = 0.086 + idx * (sw + 0.018)
        draw_card(ax, sx, sum_y, sw, sum_h, facecolor=WARM, edgecolor=BORDER, lw=0.65, radius=0.006)
        ax.text(sx + 0.010, sum_y + sum_h - 0.009, st, fontfamily=SANS, fontsize=6.8, fontweight="bold", color=MUTED, va="top")
        ax.text(sx + 0.010, sum_y + sum_h - 0.025, sv, fontfamily=SANS, fontsize=7.4, fontweight="bold", color=sc, va="top")
        ax.text(sx + 0.010, sum_y + 0.012, sd, fontfamily=SERIF, fontsize=6.45, color=SOFT, va="bottom")

    return fig


def build_page_6(data: dict, total_pages: int):
    """Page 6: Technological safeguards integrated in Boletaria."""
    fig, ax = new_page()
    draw_running_chrome(ax, 6, total_pages, "Salvaguardas tecnológicas en Boletaria")

    y = draw_section_head(
        ax, 0.912, "7", "Salvaguardas ambientales integradas en Boletáculo®, nuestro motor basado en IA",
        eyebrow="Diseño tecnológico antimasificación y protección forestal",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Una plataforma geoespacial de alta precisión mal diseñada puede acelerar el deterioro del monte si concentra a cientos de usuarios sobre los mismos pines exactos. Por ese motivo, Boletaria Studio y Boletáculo®, nuestro motor basado en IA, incorporan cinco salvaguardas estructurales —desde la IA privada hasta el asistente de campo Recolector+— para desconcentrar, educar y cumplir la ley.",
        max_width=0.864, fontsize=8.45, color=SOFT, family=SERIF, linespacing=1.34,
    )

    # Morcuera experiment snippet from verified JSON
    morcuera = data.get("morcuera", {})
    exp_list = morcuera.get("crowding_experiment_morcuera", [])
    lad_a = exp_list[0] if len(exp_list) > 0 else {}
    lad_b = exp_list[1] if len(exp_list) > 1 else {}
    a_tue = lad_a.get("tuesday", {}).get("effective_suitability", 0.6597) * 100.0
    a_sat = lad_a.get("saturday", {}).get("effective_suitability", 0.4579) * 100.0
    b_sat = lad_b.get("saturday", {}).get("effective_suitability", 0.7086) * 100.0
    b_walk = lad_b.get("walk_min", 75.8)

    a_tue_s = f"{a_tue:.1f}".replace(".", ",")
    a_sat_s = f"{a_sat:.1f}".replace(".", ",")
    b_walk_s = f"{b_walk:.1f}".replace(".", ",")
    b_sat_s = f"{b_sat:.1f}".replace(".", ",")

    safeguards = [
        ("1. Privacidad estricta zero-leak (IA bayesiana de Boletáculo® aislada)", MOSS,
         "Tus coordenadas GPS y setales familiares jamás se publican, venden ni entrenan el mapa de otros usuarios. Cada recolector actualiza únicamente su propio modelo bayesiano cifrado en Boletáculo® (elevando la discriminación en rodales propios sin viralizar ubicaciones sensibles)."),
        ("2. Modelo de afluencia y desconcentración del monte", TERRACOTTA,
         f"Boletáculo® integra tiempos de marcha Tobler desde parkings OSM, multiplicador de calendario y presión humana. En nuestra validación en La Morcuera, la ladera cercana al parking cae en sábado del {a_tue_s} % al {a_sat_s} % de idoneidad efectiva, mientras una vaguada a {b_walk_s} min conserva {b_sat_s} %, repartiendo la carga fuera de los cuellos de botella."),
        ("3. Parques nacionales y reservas ocultables por defecto", DANGER,
         "El Parque Nacional de la Sierra de Guadarrama y reservas integrales como el Hayedo de Montejo o P.N. de Ordesa figuran delimitados con geovalla clara y opción de ocultación preventiva, evitando recomendar recolecciones en zonas de prohibición absoluta."),
        ("4. Integración directa con cotos regulados y permisos QR", OCEAN,
         "Boletaria Studio muestra los cotos oficiales (Micocyl, Rascafría, Lozoya, Miraflores, Ultzama, Albarracín, MicoAragón), sus topes legales de kg/día, días de veda y enlaces oficiales de permiso para canalizar la recaudación hacia la guardería del monte."),
        ("5. Pedagogía activa y seguridad sanitaria en Recolector+", OCHRE,
         "El agente de campo Recolector+ (apoyado en visión computacional FungiTastic CV) recuerda de oficio la talla mínima (>= 4 cm), el cupo prudente de 2–4 kg, el uso de cesta transpirable y activa alertas conservadoras ante posibles confusiones con especies tóxicas."),
    ]

    cur_y = y - 0.012
    card_h = 0.102
    gap = 0.012
    for title, col, desc in safeguards:
        cy = cur_y - card_h
        draw_card(ax, 0.068, cy, 0.864, card_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
        draw_accent_bar(ax, 0.068, cy + 0.008, card_h - 0.016, col, w=0.005)
        ax.text(0.088, cy + card_h - 0.013, title, fontfamily=SANS, fontsize=8.0, fontweight="bold", color=col, va="top")
        draw_wrapped(ax, 0.088, cy + card_h - 0.034, desc, max_width=0.828, fontsize=7.9,
                     color=SOFT, family=SERIF, linespacing=1.30)
        cur_y = cy - gap

    # Architecture Flow Strip at bottom
    flow_y = 0.080
    flow_h = 0.122
    draw_card(ax, 0.068, flow_y, 0.864, flow_h, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.009)
    ax.text(0.086, flow_y + flow_h - 0.011, "Flujo de decisión responsable en tiempo real",
            fontfamily=SANS, fontsize=7.6, fontweight="bold", color=BOLETUS_BROWN, va="top")

    steps = [
        ("1. Filtro legal", "Excluye P.N. y\nzona vedada", DANGER),
        ("2. Carga y afluencia", "Penaliza bordes\nsaturados", TERRACOTTA),
        ("3. Prior privado", "Tu GPS nunca\nsale del silo", MOSS),
        ("4. Recolector+", "Talla >= 4 cm y\ncupo 2–4 kg", OCEAN),
    ]
    bw = 0.184
    bh = flow_h - 0.042
    by = flow_y + 0.011
    for idx, (st, sd, sc) in enumerate(steps):
        bx = 0.086 + idx * (bw + 0.030)
        draw_card(ax, bx, by, bw, bh, facecolor=CARD, edgecolor=sc, lw=1.0, radius=0.007)
        ax.text(bx + bw / 2.0, by + bh * 0.72, st, fontfamily=SANS, fontsize=7.2, fontweight="bold", color=sc, ha="center", va="center")
        ax.text(bx + bw / 2.0, by + bh * 0.32, sd, fontfamily=SERIF, fontsize=7.0, color=SOFT, ha="center", va="center", linespacing=1.18)
        if idx < len(steps) - 1:
            arr = FancyArrowPatch((bx + bw + 0.003, by + bh / 2.0), (bx + bw + 0.027, by + bh / 2.0),
                                  arrowstyle="-|>", mutation_scale=10, linewidth=1.2, color=BOLETUS_BROWN, zorder=5)
            ax.add_patch(arr)

    return fig


def build_page_7(total_pages: int):
    """Page 7: Field pledge, operational commitment and complete scientific/regulatory bibliography."""
    fig, ax = new_page()
    draw_running_chrome(ax, 7, total_pages, "Compromiso ético y bibliografía completa")

    y = draw_section_head(
        ax, 0.912, "8", "Compromiso ético de campo y responsabilidad compartida",
        eyebrow="Carta de buenas prácticas de Boletaria",
    )

    # Pledge card
    pledge_h = 0.132
    pledge_y = y - pledge_h
    draw_card(ax, 0.068, pledge_y, 0.864, pledge_h, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.009)
    draw_accent_bar(ax, 0.068, pledge_y, pledge_h, MOSS, w=0.005)
    ax.text(0.086, pledge_y + pledge_h - 0.011, "Compromiso operativo para recolectores y gestores del monte",
            fontfamily=SANS, fontsize=7.7, fontweight="bold", color=MOSS, va="top")

    pledge_left = (
        "1. Autoconsumo prudente (2–4 kg/día) y respeto estricto al cupo municipal vigente.\n"
        "2. Respeto de talla mínima (>= 4 cm) y cero extracción de botones inmaduros.\n"
        "3. Uso obligatorio de cesta rígida transpirable (mimbre o malla); nunca bolsas plásticas."
    )
    pledge_right = (
        "4. Cero rastrillos ni remoción del mantillo; tapar el corte con pinocha tras recoger.\n"
        "5. Dejar intactos un 20–30 % de ejemplares maduros como banco natural de esporas.\n"
        "6. Cumplir prohibiciones en parques nacionales y respetar siempre al personal de guardería."
    )
    draw_wrapped(ax, 0.086, pledge_y + pledge_h - 0.031, pledge_left, max_width=0.405, fontsize=7.6,
                 color=SOFT, family=SERIF, linespacing=1.30, para_gap=0.004, justify=False)
    draw_wrapped(ax, 0.510, pledge_y + pledge_h - 0.031, pledge_right, max_width=0.405, fontsize=7.6,
                 color=SOFT, family=SERIF, linespacing=1.30, para_gap=0.004, justify=False)

    # Full Bibliography
    y = pledge_y - 0.022
    y = draw_section_head(
        ax, y, "9", "Bibliografía científica, técnica y normativa completa",
        eyebrow="Fuentes revisadas por pares y legislación forestal vigente",
    )

    bib_groups = [
        ("A. Ecología experimental de recolección y perturbación del suelo", MOSS, [
            "Egli, S., Peter, M., Buser, C., Stahel, W., & Ayer, F. (2006). Mushroom picking does not impair future harvests – results of a long-term study in Switzerland. Biological Conservation, 129(2), 271–276.",
            "Luoma, D. L., Eberhart, J. L., Abbott, R., Moore, A., Amaranthus, M. P., & Pilz, D. (2006). Effects of mushroom harvest technique on subsequent American matsutake production. Forest Ecology and Management, 236(1), 65–75.",
            "Pilz, D., & Norvell, L. (2003). Ecology and management of commercially harvested chanterelle mushrooms (y guías USDA Forest Service sobre impacto del rastrillado en hongos ectomicorrícicos).",
        ]),
        ("B. Productividad micológica ibérica y economía de la masificación", TERRACOTTA, [
            "Martínez-Peña, F., Ágreda, T., Águeda, B., Ortega-Martínez, P., & Fernández-Toirán, L. M. (2012). Edible sporocarp production by age class in a Scots pine stand in Northern Spain. Mycorrhiza / Cesefor–Micocyl.",
            "de Frutos, P., Rodríguez-Prado, B., Latorre, J., & Martínez-Peña, F. (2019). Environmental valuation and management of wild mushroom picking in Spain. Forest Policy and Economics, 100, 177–187.",
            "Bonet, J. A., Pukkala, T., Fischer, C. R., Palahí, M., Martínez de Aragón, J., & Colinas, C. (2010). Empirical models for predicting the production of wild mushrooms in Scots pine forests in the Central Pyrenees. Annals of Forest Science.",
        ]),
        ("C. Presión humana, accesibilidad y modelización geoespacial", OCEAN, [
            "Tobler, W. (1993). Three presentations on geographical analysis and modeling: Non-isotropic geographic modeling (hiking function). NCGIA Technical Report 93-1, UC Santa Barbara.",
            "Wood, S. A., Guerry, A. D., Silver, J. M., & Lacayo, M. (2013). Using social media to quantify nature-based tourism and recreation. Scientific Reports, 3, 2976.",
            "Boletaria research group (2026). Integrity and Crowding Study (n=91 GBIF Madrid, accesibilidad Tobler desde parkings OSM) y Morcuera Classifier Demo (data/validation/*.json).",
        ]),
        ("D. Normativa forestal y regulación de cotos micológicos en España", BOLETUS_BROWN, [
            "Junta de Castilla y León (2017). Decreto 31/2017, de 5 de octubre, por el que se regula el Recurso Micológico Silvestre en Castilla y León (BOCyL; cupo general libre de 3 kg/día y talla mínima de 4 cm en B. edulis) y Red Micocyl / Montes de Soria.",
            "Gobierno de La Rioja. Decreto regulador de la recolección micológica en montes de La Rioja (3 kg/día en terrenos libres, días de veda semanal y ordenanzas de cotos acotados).",
            "Gobierno de Aragón (2014). Decreto 179/2014, de 4 de noviembre, por el que se regula la recolección y el aprovechamiento de setas silvestres en terrenos forestales de Aragón (BOA; MicoAragón, Albarracín).",
            "Comunidad de Madrid. Ley 30/2014 de Parques Nacionales y PRUG del Parque Nacional de la Sierra de Guadarrama (prohibición estricta), normativa del Hayedo de Montejo y ordenanzas municipales de Rascafría, Lozoya, Miraflores y Canencia.",
        ]),
    ]

    cur_y = y - 0.004
    for g_title, g_col, refs in bib_groups:
        ax.text(0.068, cur_y, g_title, fontfamily=SANS, fontsize=7.6, fontweight="bold", color=g_col, va="top")
        cur_y -= 0.016
        for ref in refs:
            new_y = draw_wrapped(ax, 0.083, cur_y, ref, max_width=0.848, fontsize=7.3,
                                 color=SOFT, family=SERIF, linespacing=1.24, justify=False)
            bar_h = max(0.016, cur_y - new_y - 0.002)
            draw_accent_bar(ax, 0.072, new_y + 0.002, bar_h, g_col, w=0.0025)
            cur_y = new_y - 0.0045
        cur_y -= 0.006

    # Closing Colophon
    col_y = 0.074
    col_h = 0.038
    draw_card(ax, 0.068, col_y, 0.864, col_h, facecolor=WARM, edgecolor=BORDER, lw=0.75, radius=0.008)
    ax.text(0.500, col_y + col_h / 2.0,
            "Boletaria research group (2026) · Boletaria Studio y Boletáculo® · compromiso ambiental\nLa determinación presencial por un micólogo experto es insustituible antes del consumo.",
            fontfamily=SERIF, fontsize=6.9, style="italic", color=SOFT, ha="center", va="center", linespacing=1.30)

    return fig


def main():
    parser = argparse.ArgumentParser(description="Generate Boletaria 7-page Sustainability Commitment PDF.")
    parser.add_argument("--output", type=Path, default=DEFAULT_PDF, help="Output PDF path")
    parser.add_argument("--preview-dir", type=Path, default=None, help="Optional directory for 150-DPI page PNG previews")
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.preview_dir is not None:
        args.preview_dir.mkdir(parents=True, exist_ok=True)

    data = load_verified_data()
    total_pages = 7
    builders = [
        lambda: build_page_1(total_pages),
        lambda: build_page_2(total_pages),
        lambda: build_page_3(data, total_pages),
        lambda: build_page_4(total_pages),
        lambda: build_page_5(total_pages),
        lambda: build_page_6(data, total_pages),
        lambda: build_page_7(total_pages),
    ]

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with PdfPages(args.output) as pdf:
            meta = pdf.infodict()
            meta["Title"] = "Boletaria: sobreexplotación micológica, capacidad de carga y conservación del monte"
            meta["Author"] = "Boletaria research group"
            meta["Subject"] = "Dosier científico de sostenibilidad forestal y recolección micológica responsable (2026)"
            meta["Keywords"] = "Boletaria, Boletaria Studio, Boletáculo®, sostenibilidad micológica, Egli 2006, Luoma 2006, Micocyl, España"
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
