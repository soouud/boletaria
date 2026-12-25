#!/usr/bin/env python3
"""Boletaria Short Paper v2 — 13-page executive visual scientific dossier (zero equations).

Implements:
    build_short_paper_v2(gp, data, pdf_path, preview_dir=None, edition="public") -> None

Design principles:
- Strictly 13 pages, zero equations, every figure paired with a crisp
  "Qué demuestra y por qué ocurre" biological/physical/operational takeaway.
- 100 % IP-safe in `edition == "public"` (native public phrasing + post-plot
  tick sanitization + defense-in-depth `gp._sanitize_figure_for_public`).
- Pixel-exact paragraph placement using live Matplotlib renderer bboxes so no
  two paragraphs, bullets, cards, or axes ever collide.
- Verified canonical 2026 metrics only (8 comarcas / n=169, LOYO n=91,
  Mountain Weather Engine n=7,112 / 3,048 / 600 / 488 / 4,102 / 1,758 / 244,
  Vision v2.0 n=10,997 / test n=1,640 / 120 anchors, federated K=5, field crowding).
- Safe Unicode glyphs only (ASCII + verified macOS editorial font set).
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Ellipse, Rectangle

import paper_plots_v2 as pp2


# Real Matplotlib visual line-height multipliers (Iowan Old Style has taller
# native metrics than Helvetica Neue; live bbox measurement guarantees zero overlap).
_SERIF_LINE_FACTOR = 1.46
_SANS_LINE_FACTOR = 1.24


def _resolve_timeline_png(gp, filename: str) -> Optional[Path]:
    """Locate transparent watercolor milestone artwork across standard asset paths."""
    candidates = [
        gp.PROJECT_ROOT / "web" / "images" / "paper_timeline" / filename,
        gp.PROJECT_ROOT / "web" / "images" / filename,
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


def _estimate_wrapped_height_exact(
    gp,
    text: str,
    max_width: float,
    fontsize: float,
    linespacing: float,
    is_sans: bool = False,
    weight: str = "normal",
    style: str = "normal",
    para_gap: float = 0.0055,
) -> float:
    """Accurate pre-render vertical height estimate accounting for real macOS font metrics."""
    clean = gp._sanitize_public_text(text)
    family = gp._sans_family(weight, style) if is_sans else gp._serif_family(weight, style)
    max_pt = max_width * (gp.A4_W * 72.0) * 0.96
    factor = _SANS_LINE_FACTOR if is_sans else _SERIF_LINE_FACTOR
    line_h = (fontsize * linespacing * factor) / (gp.A4_H * 72.0)
    blocks = clean.split("\n")
    total_h = 0.0
    for idx, blk in enumerate(blocks):
        lines = gp._wrap_paragraph_pt(blk, max_pt, family, fontsize, weight, style) if blk.strip() else [""]
        total_h += len(lines) * line_h
        if idx < len(blocks) - 1:
            total_h += para_gap
    return total_h


def _draw_wrapped_exact(
    fig,
    gp,
    ax,
    x: float,
    y_top: float,
    text: str,
    max_width: float,
    fontsize: float = 8.0,
    color: Optional[str] = None,
    linespacing: float = 1.26,
    is_sans: bool = False,
    weight: str = "normal",
    style: str = "normal",
    para_gap: float = 0.0055,
    family: Optional[str] = None,
) -> float:
    """Render wrapped multi-paragraph text with pixel-exact bbox advancement between paragraphs."""
    clean = gp._sanitize_public_text(text)
    col = color or gp.SOFT
    fam = family or (gp._sans_family(weight, style) if is_sans else gp._serif_family(weight, style))
    max_pt = max_width * (gp.A4_W * 72.0) * 0.96
    blocks = clean.split("\n")
    cur_y = y_top
    for idx, blk in enumerate(blocks):
        lines = gp._wrap_paragraph_pt(blk, max_pt, fam, fontsize, weight, style) if blk.strip() else [""]
        rendered = "\n".join(lines)
        t_artist = ax.text(
            x,
            cur_y,
            rendered,
            fontfamily=fam,
            fontsize=fontsize,
            color=col,
            linespacing=linespacing,
            fontweight=weight,
            fontstyle=style,
            va="top",
            ha="left",
        )
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        bb = t_artist.get_window_extent(renderer).transformed(ax.transData.inverted())
        cur_y = float(bb.y0)
        if idx < len(blocks) - 1:
            cur_y -= para_gap
    return cur_y


def _draw_autofit_exact(
    fig,
    gp,
    ax,
    x: float,
    y_top: float,
    text: str,
    max_width: float,
    max_height: float,
    font_candidates: Tuple[Tuple[float, float], ...] = (
        (7.35, 1.24),
        (7.00, 1.21),
        (6.65, 1.18),
        (6.30, 1.16),
        (5.95, 1.14),
        (5.60, 1.12),
    ),
    color: Optional[str] = None,
    is_sans: bool = False,
    weight: str = "normal",
    style: str = "normal",
    para_gap: float = 0.0050,
) -> float:
    """Choose the largest font candidate that fits strictly inside max_height and render with exact bboxes."""
    col = color or gp.SOFT
    chosen_idx = len(font_candidates) - 1
    for i, (fs, ls) in enumerate(font_candidates):
        est = _estimate_wrapped_height_exact(
            gp,
            text,
            max_width,
            fontsize=fs,
            linespacing=ls,
            is_sans=is_sans,
            weight=weight,
            style=style,
            para_gap=para_gap,
        )
        if est <= max_height:
            chosen_idx = i
            break

    # Draw and verify actual rendered bbox fits within max_height; step down if tight
    y_floor = y_top - max_height
    for idx_try in range(chosen_idx, len(font_candidates)):
        fs, ls = font_candidates[idx_try]
        n_before = len(ax.texts)
        y_end = _draw_wrapped_exact(
            fig,
            gp,
            ax,
            x,
            y_top,
            text,
            max_width=max_width,
            fontsize=fs,
            color=col,
            linespacing=ls,
            is_sans=is_sans,
            weight=weight,
            style=style,
            para_gap=para_gap,
        )
        if y_end >= y_floor or idx_try == len(font_candidates) - 1:
            return y_end
        # Remove trial artists and retry one step smaller
        for extra in list(ax.texts[n_before:]):
            extra.remove()
    return y_top


def _draw_takeaway_box(
    fig,
    gp,
    ax,
    y_top: float,
    y_bot: float,
    title: str,
    body: str,
    accent: str,
    facecolor: Optional[str] = None,
) -> None:
    """Draw a structured 'Qué demuestra y por qué ocurre' takeaway card with guaranteed zero overflow."""
    fc = facecolor or gp.WARM
    h = y_top - y_bot
    gp.draw_card(ax, 0.068, y_bot, 0.864, h, facecolor=fc, edgecolor=accent, lw=0.88, radius=0.008)
    ax.add_patch(Rectangle((0.068, y_bot), 0.007, h, facecolor=accent, edgecolor="none"))
    clean_title = gp._sanitize_public_text(title)
    t_fs = gp._fit_fontsize(clean_title, 0.824, gp._sans_family("bold"), 7.0, weight="bold", min_fontsize=5.8)
    ax.text(
        0.086,
        y_top - 0.0095,
        clean_title,
        fontfamily=gp._sans_family("bold"),
        fontsize=t_fs,
        fontweight="bold",
        color=accent,
        va="top",
    )
    body_top = y_top - 0.0255
    avail_h = max(0.030, body_top - y_bot - 0.008)
    _draw_autofit_exact(
        fig,
        gp,
        ax,
        0.086,
        body_top,
        body,
        max_width=0.828,
        max_height=avail_h,
        font_candidates=(
            (7.15, 1.22),
            (6.85, 1.19),
            (6.55, 1.17),
            (6.25, 1.15),
            (5.95, 1.13),
            (5.65, 1.11),
            (5.35, 1.10),
        ),
        color=gp.SOFT,
        is_sans=False,
        para_gap=0.0048,
    )


def _draw_figure_frame(
    fig,
    gp,
    ax,
    y_top: float,
    y_bot: float,
    banner: str,
    caption: str,
    caption_y: float,
    accent: Optional[str] = None,
) -> None:
    """Draw card container, top figure banner, and exact-fit sans caption."""
    col = accent or gp.MOSS
    gp.draw_card(ax, 0.068, y_bot, 0.864, y_top - y_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.82, radius=0.010)
    clean_banner = gp._sanitize_public_text(banner)
    b_fs = gp._fit_fontsize(clean_banner, 0.828, gp._sans_family("bold"), 6.9, weight="bold", min_fontsize=5.6)
    ax.text(
        0.086,
        y_top - 0.0105,
        clean_banner,
        fontfamily=gp._sans_family("bold"),
        fontsize=b_fs,
        fontweight="bold",
        color=col,
        va="top",
    )
    avail_cap = max(0.020, caption_y - y_bot - 0.007)
    _draw_autofit_exact(
        fig,
        gp,
        ax,
        0.086,
        caption_y,
        caption,
        max_width=0.828,
        max_height=avail_cap,
        font_candidates=((6.75, 1.20), (6.45, 1.17), (6.15, 1.15), (5.85, 1.13)),
        color=gp.MUTED,
        is_sans=True,
        para_gap=0.003,
    )


def build_short_paper_v2(
    gp,
    data: Dict[str, object],
    pdf_path: Path,
    preview_dir: Optional[Path] = None,
    edition: str = "public",
) -> None:
    """Build the 13-page executive visual dossier (zero equations, 100 % IP-safe in public)."""
    gp.ACTIVE_EDITION = edition
    pub = edition == "public"
    total_pages = 13
    pages: List = []

    zb = data["zones_bench"]
    zb_all = zb["overall"]["spatiotemporal"]
    zb_m = zb["by_region"]["madrid"]["spatiotemporal"]
    zb_c = zb["by_region"]["cyl"]["spatiotemporal"]
    fl_v04 = data["v04_studies"]["federated_learning"]
    eps8_row = next(r for r in fl_v04["dp_fedavg_results"] if r["epsilon"] == "8.0")
    eps3_row = next(r for r in fl_v04["dp_fedavg_results"] if r["epsilon"] == "3.0")

    # =========================================================================
    # PAGE 1 — EXECUTIVE COVER & VERIFIED 2026 KPIS
    # =========================================================================
    fig, ax = gp.new_page()
    ax.text(
        0.068,
        0.948,
        f"{gp.AUTHOR_OFFICIAL} · {gp.YEAR_OFFICIAL} · Dosier ejecutivo de Boletáculo®",
        fontfamily=gp._sans_family("bold"),
        fontsize=7.0,
        fontweight="bold",
        color=gp.TERRACOTTA,
        va="center",
    )
    ax.text(
        0.932,
        0.948,
        (
            f"Edición pública divulgativa ({total_pages} págs.) · IP protegida"
            if pub
            else f"CONFIDENCIAL NDA · Interna ({total_pages} págs.) · EPSG:25830"
        ),
        fontfamily=gp._sans_family("bold" if not pub else "normal"),
        fontweight="bold" if not pub else "normal",
        fontsize=6.85,
        color=gp.CRIMSON if not pub else gp.MUTED,
        ha="right",
        va="center",
    )
    ax.plot([0.068, 0.932], [0.936, 0.936], color=gp.INK, linewidth=1.1)
    ax.plot([0.068, 0.932], [0.931, 0.931], color=gp.BORDER, linewidth=0.5)

    wm_x_end, _ = gp.draw_wordmark(fig, ax, 0.068, 0.884, fontsize=36.0)
    tag_txt = "Boletáculo®, nuestro motor basado en IA · v0.0 -> v1.0 -> Vision v2.0 -> ∞"
    tag_fs = gp._fit_fontsize(tag_txt, 0.932 - (wm_x_end + 0.020), gp._sans_family("bold"), 6.8, weight="bold", min_fontsize=5.6)
    ax.text(
        wm_x_end + 0.020,
        0.889,
        tag_txt,
        fontfamily=gp._sans_family("bold"),
        fontsize=tag_fs,
        fontweight="bold",
        color=gp.MOSS,
        va="baseline",
    )

    y = 0.850
    y = _draw_wrapped_exact(
        fig,
        gp,
        ax,
        0.068,
        y,
        "Boletáculo®: cartografía 3D de montaña, previsión orográfica y visión segura para Boletus spp.",
        max_width=0.864,
        fontsize=14.0,
        color=gp.INK,
        family=gp._serif_family("bold"),
        weight="bold",
        linespacing=1.16,
    )
    y -= 0.008
    y = _draw_wrapped_exact(
        fig,
        gp,
        ax,
        0.068,
        y,
        "Dosier ejecutivo y científico sin ecuaciones: cómo predice dónde, cuándo y dónde es legal recolectar en "
        "8 comarcas activas, qué demuestran las validaciones frente a estaciones de sierra y visión ibérica, y cómo protege tus setales.",
        max_width=0.864,
        fontsize=8.3,
        color=gp.MUTED,
        family=gp._serif_family(style="italic"),
        style="italic",
        linespacing=1.22,
    )
    y -= 0.008
    ax.text(
        0.068,
        y,
        f"Autoría: {gp.AUTHOR_OFFICIAL} · {gp.YEAR_OFFICIAL} · Marco ETRS89 UTM 30N (EPSG:25830)",
        fontfamily=gp._sans_family("bold"),
        fontsize=7.2,
        fontweight="bold",
        color=gp.SOFT,
        va="top",
    )

    # Cover editorial plate (labelled strictly as cover illustration, NOT "Figura 1")
    gp.draw_botanical_cover_art(
        fig,
        [0.068, 0.422, 0.864, 0.282],
        "Ilustración de portada — Boletus edulis sobre relieve 3D de montaña en Boletaria Studio",
    )

    # Bottom-left executive summary + ownership card (pixel-exact separation)
    ay = 0.404
    ax.text(
        0.068,
        ay,
        "Qué es Boletáculo® en palabras claras",
        fontfamily=gp._sans_family("bold"),
        fontsize=7.45,
        fontweight="bold",
        color=gp.TERRACOTTA,
        va="top",
    )
    ay -= 0.017
    exec_text = (
        "Boletáculo® es el motor de IA que impulsa Boletaria Studio en 8 comarcas activas de Madrid, Soria, Segovia y "
        "Ávila (2.762 km² y 19 entidades legales o cotos). Combina cartografía forestal y relieve de detalle con un "
        "Motor Meteorológico de Montaña anclado a 8 estaciones oficiales de sierra (archivo 10 años, efecto Foehn e "
        "inversión nocturna) para anticipar brotaciones hasta +10 días. Boletáculo® Vision v2.0 identifica especies "
        "ibéricas con 0,0 % de olvido y hasta 99,5 % de rechazo a tóxicas, manteniendo tus setales siempre privados."
    )
    ay = _draw_autofit_exact(
        fig,
        gp,
        ax,
        0.068,
        ay,
        exec_text,
        max_width=0.448,
        max_height=0.175,
        font_candidates=((7.35, 1.22), (7.05, 1.20), (6.75, 1.18)),
        color=gp.SOFT,
    )
    card_top_l = ay - 0.014
    card_bot_l = 0.072
    gp.draw_card(ax, 0.068, card_bot_l, 0.448, max(0.088, card_top_l - card_bot_l), facecolor=gp.WARM, edgecolor=gp.BORDER, lw=0.82, radius=0.010)
    ax.text(
        0.084,
        card_top_l - 0.011,
        "Tecnología propietaria y compromiso científico",
        fontfamily=gp._sans_family("bold"),
        fontsize=6.9,
        fontweight="bold",
        color=gp.MOSS,
        va="top",
    )
    _draw_autofit_exact(
        fig,
        gp,
        ax,
        0.084,
        card_top_l - 0.028,
        "Boletáculo® es tecnología propietaria de Boletaria: tus coordenadas GPS nunca abandonan tu dispositivo "
        "(0 bytes enviados). Publicamos métricas trazables, estudios fenológicos y validaciones abiertas para la "
        "comunidad micológica respetando cotos regulados y Parques Nacionales.",
        max_width=0.416,
        max_height=max(0.050, (card_top_l - 0.028) - card_bot_l - 0.008),
        font_candidates=((7.05, 1.22), (6.70, 1.19), (6.35, 1.16)),
        color=gp.SOFT,
    )

    # Bottom-right 4-pillar verified KPI card
    gp.draw_card(ax, 0.534, 0.072, 0.398, 0.332, facecolor=gp.WARM, edgecolor=gp.BORDER, lw=0.92, radius=0.012)
    ax.text(
        0.554,
        0.392,
        "Cuatro pilares verificados en 2026",
        fontfamily=gp._sans_family("bold"),
        fontsize=7.35,
        fontweight="bold",
        color=gp.TERRACOTTA,
        va="top",
    )
    ax.plot([0.554, 0.914], [0.376, 0.376], color=gp.RULE, linewidth=0.6)

    kpis = [
        (
            "0,802 zero-shot",
            "8 comarcas · 4 provincias (2.762 km²)",
            "CyL 80,7 % en Top-30 % · 19 cotos y parques activos",
            gp.MOSS,
        ),
        (
            "-48 % error P95",
            "Motor Meteorológico de Montaña",
            "14,57 -> 7,62 pts · heladas +58,9 % · -52 % falsas alarmas",
            gp.OCEAN,
        ),
        (
            "0 bytes GPS",
            "Privacidad absoluta + federado (K = 5)",
            "Local 0,715 -> 0,751 · federado 0,691 -> 0,734",
            gp.TERRACOTTA,
        ),
        (
            "85,7 % · 0 olvido",
            "Boletáculo® Vision v2.0 (1,6 MB)",
            "B. edulis 82,1 % (+22,3) · 99,3 % rechazo tóxicas",
            gp.CRIMSON,
        ),
    ]
    ky = 0.364
    for idx_k, (val, lbl, sub, col) in enumerate(kpis):
        if idx_k > 0:
            ax.plot([0.554, 0.914], [ky + 0.007, ky + 0.007], color="#E5DEC9", linewidth=0.5)
        ax.text(0.554, ky, val, fontfamily=gp._serif_family("bold"), fontsize=11.0, fontweight="bold", color=col, va="top")
        ax.text(0.554, ky - 0.021, lbl, fontfamily=gp._sans_family("bold"), fontsize=6.9, fontweight="bold", color=gp.INK, va="top")
        ax.text(0.554, ky - 0.036, sub, fontfamily=gp._sans_family(), fontsize=6.05, color=gp.MUTED, va="top")
        ky -= 0.0605

    ax.plot([0.554, 0.914], [0.114, 0.114], color=gp.RULE, linewidth=0.6)
    _draw_wrapped_exact(
        fig,
        gp,
        ax,
        0.554,
        0.107,
        "Evidencia unificada: 8 comarcas · 169 citas · 8 estaciones [10 años, 98,8 %] · 10.997 fotos CV",
        max_width=0.360,
        fontsize=5.85,
        color=gp.MUTED,
        is_sans=True,
        linespacing=1.22,
    )

    ax.plot([0.068, 0.932], [0.056, 0.056], color=gp.RULE, linewidth=0.6)
    ax.text(
        0.068,
        0.043,
        f"{gp.AUTHOR_OFFICIAL} · {gp.YEAR_OFFICIAL} · Dosier ejecutivo de Boletáculo®",
        fontfamily=gp._sans_family(),
        fontsize=6.9,
        color=gp.MUTED,
        va="center",
    )
    if pub:
        ax.text(
            0.50,
            0.043,
            "Edición pública divulgativa · IP protegida",
            fontfamily=gp._sans_family(),
            fontsize=6.2,
            color=gp.MUTED,
            ha="center",
            va="center",
        )
    ax.text(
        0.932,
        0.043,
        f"Página 1 de {total_pages}",
        fontfamily=gp._sans_family("bold"),
        fontsize=7.0,
        fontweight="bold",
        color=gp.SOFT,
        ha="right",
        va="center",
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 2 — SEC. 1: WHAT EXACTLY DOES BOLETÁCULO® PREDICT?
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 2, total_pages, "1. Qué predice Boletáculo®")
    y = gp.draw_section_head(
        ax,
        0.916,
        "1",
        "¿Qué predice exactamente Boletáculo®? Ubicación, aparición y legalidad",
        "Tres preguntas independientes que responden cuándo salir al monte, hacia qué ladera y con qué permiso",
    )

    y = _draw_wrapped_exact(
        fig,
        gp,
        ax,
        0.068,
        y,
        "Interpretar con rigor un mapa micológico exige distinguir tres dimensiones que en campo se confunden a menudo: "
        "dónde puede vivir el micelio de forma estable, cuándo despierta la fructificación tras el clima real de sierra "
        "y dónde está legalmente permitida la recolección. Boletáculo® modela las tres capas por separado y las integra en Boletaria Studio.",
        max_width=0.864,
        fontsize=8.05,
        color=gp.SOFT,
        linespacing=1.24,
    )
    y -= 0.014

    pred_cards = [
        (
            "a) Dónde: hábitat a 50–75 m",
            gp.MOSS,
            "Idoneidad estructural del monte",
            "Evalúa en 726.079 celdas (2.762 km²) si un rodal reúne las condiciones físicas para sostener micelio de "
            "Boletus spp.: árboles huésped ectomicorrícicos (pino silvestre, roble melojo, castaño, haya o jara), "
            "sustrato silíceo frente a calizo, altitud, pendiente, orientación, humedad topográfica acumulada en "
            "vaguadas y sombras solares hora a hora.\n"
            "Cambia despacio y descarta de raíz crestas secas, rocas o zonas sin bosque simbionte.",
        ),
        (
            "b) Cuándo: clima y choque térmico",
            gp.OCEAN,
            "Pulso de fructificación en sierra",
            "El mejor pinar permanece vacío sin lluvia o tras una helada. Esta dimensión ancla los últimos 30 días "
            "(-29 a 0 d) a lluvia y frío 100 % observados en 8 estaciones oficiales de montaña, proyecta hasta +10 días "
            "con corrección orográfica (Foehn e inversión nocturna) y detecta el choque térmico (lluvia efectiva 8–22 días "
            "antes junto al enfriamiento otoñal).\n"
            "Responde si el bosque está despierto hoy o cuándo abrirá ventana la próxima semana.",
        ),
        (
            "c) Dónde es legal: 19 cotos y PN",
            gp.TERRACOTTA,
            "Geovallas normativas verificadas",
            "Un mapa útil no puede ignorar la regulación vigente. Boletaria integra 19 entidades legales activas en "
            "4 provincias: Parque Nacional Sierra de Guadarrama (PNSG), prohibición estricta del Hayedo de Montejo, "
            "cotos municipales de Rascafría, Lozoya, Miraflores y Canencia, Parque Micológico Montes de Soria "
            "(PMSO-50.001, ~170.000 ha), Coto Pinares de Urbión (>24.000 ha) y acotados de Segovia/Valsaín y Ávila/El Tiemblo.\n"
            "Cada punto consultado informa al instante si exige permiso o si está vedado.",
        ),
    ]
    cw = 0.276
    ch = 0.355
    cx0 = 0.068
    for title_p, col_p, sub_p, body_p in pred_cards:
        gp.draw_card(ax, cx0, y - ch, cw, ch, facecolor=gp.CARD, edgecolor=col_p, lw=0.95, radius=0.009)
        ax.add_patch(Rectangle((cx0, y - 0.008), cw, 0.008, facecolor=col_p, edgecolor="none"))
        ax.text(
            cx0 + 0.013,
            y - 0.017,
            title_p,
            fontfamily=gp._sans_family("bold"),
            fontsize=gp._fit_fontsize(title_p, cw - 0.026, gp._sans_family("bold"), 7.25, weight="bold", min_fontsize=6.2),
            fontweight="bold",
            color=col_p,
            va="top",
        )
        ax.text(
            cx0 + 0.013,
            y - 0.038,
            sub_p,
            fontfamily=gp._serif_family(style="italic"),
            fontstyle="italic",
            fontsize=7.0,
            color=gp.MUTED,
            va="top",
        )
        ax.plot([cx0 + 0.013, cx0 + cw - 0.013], [y - 0.055, y - 0.055], color=gp.BORDER, lw=0.55)
        _draw_autofit_exact(
            fig,
            gp,
            ax,
            cx0 + 0.013,
            y - 0.066,
            body_p,
            max_width=cw - 0.026,
            max_height=ch - 0.076,
            font_candidates=((7.15, 1.22), (6.85, 1.19), (6.55, 1.17), (6.25, 1.15)),
            color=gp.SOFT,
            para_gap=0.0075,
        )
        cx0 += cw + 0.018
    y -= ch + 0.015

    # Conceptual 4-stage pipeline diagram (zero equations)
    flow_h = 0.160
    gp.draw_card(ax, 0.068, y - flow_h, 0.864, flow_h, facecolor=gp.WARM, edgecolor=gp.BORDER, lw=0.85, radius=0.010)
    ax.text(
        0.086,
        y - 0.012,
        "Flujo de decisión en 4 etapas: de la ecología física a la salida responsable al monte",
        fontfamily=gp._sans_family("bold"),
        fontsize=7.05,
        fontweight="bold",
        color=gp.INK,
        va="top",
    )

    fy_mid = y - 0.093
    f_boxes = [
        (0.084, fy_mid - 0.044, 0.172, 0.090, "1. Dónde (50–75 m)\nÁrbol huésped, suelo,\nrelieve 3D y sombras", gp.CARD, gp.MOSS),
        (0.284, fy_mid - 0.044, 0.176, 0.090, "2. Cuándo (clima sierra)\n8 estaciones (-29..0 d)\ny proyección +1..+10 d", gp.CARD, gp.OCEAN),
        (0.490, fy_mid - 0.044, 0.190, 0.090, "3. Brotación y legalidad\nCruce biológico conjunto +\n19 cotos y parques activos", gp.CARD, gp.TERRACOTTA),
        (0.712, fy_mid - 0.044, 0.202, 0.090, "4. Ajuste de afluencia\nDistancia a aparcamiento y\nfin de semana -> hallazgo real", gp.CARD, gp.CRIMSON),
    ]
    for bx, by, bw, bh, blbl, bbg, bed in f_boxes:
        gp.draw_card(ax, bx, by, bw, bh, facecolor=bbg, edgecolor=bed, lw=1.0, radius=0.007)
        ax.text(
            bx + bw / 2,
            by + bh / 2,
            blbl,
            fontfamily=gp._sans_family("bold"),
            fontsize=6.15,
            fontweight="bold",
            color=gp.INK,
            ha="center",
            va="center",
            linespacing=1.26,
        )
    ax.text(0.270, fy_mid + 0.001, "+", fontfamily=gp._sans_family("bold"), fontsize=11.5, fontweight="bold", color=gp.MOSS, ha="center", va="center")
    ax.annotate("", xy=(0.486, fy_mid + 0.001), xytext=(0.462, fy_mid + 0.001), arrowprops=dict(arrowstyle="-|>", color=gp.TERRACOTTA, lw=1.35))
    ax.annotate("", xy=(0.708, fy_mid + 0.001), xytext=(0.682, fy_mid + 0.001), arrowprops=dict(arrowstyle="-|>", color=gp.CRIMSON, lw=1.35))
    y -= flow_h + 0.014

    # Fundamental clarification callout
    _draw_takeaway_box(
        fig,
        gp,
        ax,
        y_top=y,
        y_bot=0.072,
        title="Aclaración fundamental: fructificación biológica frente a cesta llena",
        body=(
            "Boletáculo® estima la fructificación ambiental del hongo, nunca promete regresar con la cesta llena. "
            "Tras una borrasca otoñal, un pinar óptimo puede brotar con fuerza y, sin embargo, un recolector que "
            "llegue un sábado al mediodía junto a un puerto muy transitado encontrará los rodales cercanos ya peinados.\n"
            "Por eso el motor separa explícitamente el potencial biológico del bosque de la presión humana (distancia "
            "a pie desde aparcamientos, pendiente del acceso y calendario festivo) y muestra las geovallas legales de "
            "cada comarca: ayuda a elegir salidas sostenibles, desconcentrar visitas y respetar siempre los acotados."
        ),
        accent=gp.TERRACOTTA,
        facecolor=gp.CARD,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 3 — SEC. 2: VERIFIED EVOLUTION (v0.0 -> v1.0 -> Vision v2.0 -> ∞)
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 3, total_pages, "2. Evolución verificada de Boletáculo®")
    y = gp.draw_section_head(
        ax,
        0.916,
        "2",
        "Evolución verificada de Boletáculo® (v0.0 -> v1.0 -> Vision v2.0 -> ∞)",
        "Cada versión nace de una hipótesis ecológica o física validada con datos reales antes de pasar a producción",
    )

    y = _draw_wrapped_exact(
        fig,
        gp,
        ax,
        0.068,
        y,
        "Boletáculo® es una arquitectura científica viva que madura campaña tras campaña: ninguna capacidad se despliega "
        "en Boletaria Studio sin demostrar mejora medible fuera de muestra. Estas seis etapas resumen el recorrido desde "
        "la base biofísica inicial hasta el despliegue multicomarca en 4 provincias, el Motor Meteorológico de Montaña y Vision v2.0.",
        max_width=0.864,
        fontsize=7.95,
        color=gp.SOFT,
        linespacing=1.22,
    )
    y -= 0.013

    timeline_steps = [
        (
            "v0.0",
            "Base biofísica",
            "Suelo, árboles huésped y clima global de referencia sin calibración de sierra.",
            "AUC 0,783 · 54,9 % FN",
            gp.MUTED,
            "boletaculo_v00.png",
        ),
        (
            "v0.1",
            "Relieve 3D y microclima",
            "Topografía a 50 m, sombras solares horarias y humedad acumulada en vaguadas.",
            "Capta umbrías y vaguadas",
            gp.OCEAN,
            "boletaculo_v01.png",
        ),
        (
            "v0.2",
            "Lluvia real y LOYO",
            "Fusión con pluviómetros de montaña y validación año a año en 16 campañas.",
            "AUC 0,792 · FN 22,0 %",
            gp.MOSS,
            "boletaculo_v02.png",
        ),
        (
            "v0.3",
            "GPS privado y escudo",
            "Memoria bayesiana local (0 bytes subidos), afluencia real y escudo de 7 señales.",
            "GPS 0,715 -> 0,751 · 0 B",
            gp.TERRACOTTA,
            "boletaculo_v03.png",
        ),
        (
            "v1.0",
            "8 comarcas + Montaña",
            "Despliegue en 4 provincias (19 cotos), archivo 10 años, Foehn e inversión nocturna.",
            "CyL 0,802 · P95 -48 %",
            gp.INK,
            "boletaculo_v04.png",
        ),
        (
            "v2.0 CV",
            "Vision v2.0 segura",
            "Adaptador ligero de 1,6 MB sobre red congelada (10.997 fotos) + Safety Gate.",
            "85,7 % · 0 olvido · 99,3 %",
            gp.CRIMSON,
            "boletaculo_v10.png",
        ),
    ]

    card_w = 0.264
    card_h = 0.260
    gap_x = 0.036
    row1_top = y
    row2_top = row1_top - card_h - 0.028

    for idx_t, (ver, stitle, sdesc, smetric, scol, fname) in enumerate(timeline_steps):
        row_i = idx_t // 3
        col_i = idx_t % 3
        cx = 0.068 + col_i * (card_w + gap_x)
        ctop = row1_top if row_i == 0 else row2_top
        cbot = ctop - card_h

        gp.draw_card(ax, cx, cbot, card_w, card_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.85, radius=0.010)
        ax.add_patch(Rectangle((cx, ctop - 0.007), card_w, 0.007, facecolor=scol, edgecolor="none"))

        pill_w = 0.062 if len(ver) > 4 else 0.050
        gp.draw_card(ax, cx + 0.010, ctop - 0.034, pill_w, 0.021, facecolor=scol, edgecolor="none", lw=0.0, radius=0.005)
        ax.text(
            cx + 0.010 + pill_w * 0.5,
            ctop - 0.0235,
            ver,
            fontfamily=gp._sans_family("bold"),
            fontsize=6.15,
            fontweight="bold",
            color=gp.BG,
            ha="center",
            va="center",
        )
        title_x = cx + 0.016 + pill_w
        t_fs = gp._fit_fontsize(stitle, (cx + card_w - 0.008) - title_x, gp._sans_family("bold"), 6.95, weight="bold", min_fontsize=5.7)
        ax.text(title_x, ctop - 0.0235, stitle, fontfamily=gp._sans_family("bold"), fontsize=t_fs, fontweight="bold", color=gp.INK, va="center")

        spng = _resolve_timeline_png(gp, fname)
        if spng is not None:
            gp.draw_transparent_png(fig, (cx + 0.022, cbot + 0.088, card_w - 0.044, 0.130), spng)

        _draw_autofit_exact(
            fig,
            gp,
            ax,
            cx + 0.012,
            cbot + 0.081,
            sdesc,
            max_width=card_w - 0.024,
            max_height=0.044,
            font_candidates=((6.70, 1.20), (6.35, 1.17), (6.00, 1.15)),
            color=gp.SOFT,
            is_sans=True,
        )
        gp.draw_card(ax, cx + 0.010, cbot + 0.009, card_w - 0.020, 0.024, facecolor=gp.WARM, edgecolor=gp.BORDER, lw=0.5, radius=0.005)
        m_fs = gp._fit_fontsize(smetric, card_w - 0.028, gp._sans_family("bold"), 6.2, weight="bold", min_fontsize=5.3)
        ax.text(
            cx + card_w / 2,
            cbot + 0.021,
            smetric,
            fontfamily=gp._sans_family("bold"),
            fontsize=m_fs,
            fontweight="bold",
            color=scol,
            ha="center",
            va="center",
        )

        if col_i < 2:
            arr_y = cbot + card_h * 0.54
            ax.annotate(
                "",
                xy=(cx + card_w + gap_x - 0.004, arr_y),
                xytext=(cx + card_w + 0.004, arr_y),
                arrowprops=dict(arrowstyle="-|>", color=gp.TERRACOTTA, lw=1.4),
            )

    # Serpentine connector Row 1 right -> Row 2 left
    mid_gap_y = (row1_top - card_h + row2_top) * 0.5
    x_v02 = 0.068 + 2 * (card_w + gap_x) + card_w * 0.5
    x_v03 = 0.068 + card_w * 0.5
    ax.plot([x_v02, x_v02], [row1_top - card_h, mid_gap_y], color=gp.TERRACOTTA, lw=1.2)
    ax.plot([x_v02, x_v03], [mid_gap_y, mid_gap_y], color=gp.TERRACOTTA, lw=1.2)
    ax.annotate("", xy=(x_v03, row2_top + 0.002), xytext=(x_v03, mid_gap_y), arrowprops=dict(arrowstyle="-|>", color=gp.TERRACOTTA, lw=1.3))

    # Open continuation track (-> ∞)
    inf_top = row2_top - card_h - 0.015
    inf_bot = 0.072
    inf_h = inf_top - inf_bot
    gp.draw_card(ax, 0.068, inf_bot, 0.864, inf_h, facecolor=gp.WARM, edgecolor=gp.MOSS, lw=0.95, radius=0.010)

    x_v20 = 0.068 + 2 * (card_w + gap_x) + card_w * 0.5
    ax.plot([x_v20, x_v20], [row2_top - card_h, inf_top], color=gp.MOSS, lw=1.2, ls=(0, (3, 3)))

    track_y = inf_bot + inf_h * 0.50
    ax.text(
        0.088,
        inf_top - 0.015,
        "v2.x -> ∞ · Línea de investigación continua (sin fecha de cierre)",
        fontfamily=gp._sans_family("bold"),
        fontsize=7.35,
        fontweight="bold",
        color=gp.MOSS,
        va="top",
    )
    _draw_autofit_exact(
        fig,
        gp,
        ax,
        0.088,
        inf_top - 0.034,
        "La próxima frontera incorpora observación satelital semanal a 10 m, pluviometría de cuenca y sensores de suelo, "
        "parcelas científicas de productividad (kg/ha), aprendizaje activo con validadores y expansión a Navarra, Pirineos y Galicia.",
        max_width=0.562,
        max_height=max(0.050, (inf_top - 0.034) - inf_bot - 0.010),
        font_candidates=((7.15, 1.24), (6.80, 1.21), (6.45, 1.18)),
        color=gp.SOFT,
    )

    ax.plot([0.676, 0.820], [track_y, track_y], color=gp.MOSS, lw=1.6, ls=(0, (3, 4)))
    for dx_pt, alp in [(0.684, 0.35), (0.718, 0.55), (0.752, 0.75), (0.786, 0.90)]:
        ax.scatter([dx_pt], [track_y], s=22, color=gp.TERRACOTTA, alpha=alp, zorder=5)

    rad_x = 0.035
    rad_y = rad_x * (gp.A4_W / gp.A4_H)
    ax.add_patch(Ellipse((0.868, track_y), width=2 * rad_x, height=2 * rad_y, facecolor=gp.MOSS, edgecolor=gp.TERRACOTTA, lw=1.5, zorder=6))
    ax.text(0.868, track_y, "∞", fontfamily=gp._serif_family("bold"), fontsize=20.5, fontweight="bold", color=gp.BG, ha="center", va="center", zorder=7)
    pages.append(fig)

    # =========================================================================
    # PAGE 4 — SEC. 3: OFFICIAL DATA SOURCES & 8-COMARCA TERRITORIAL DEPLOYMENT
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 4, total_pages, "3. Fuentes oficiales y despliegue territorial")
    y = gp.draw_section_head(
        ax,
        0.916,
        "3",
        "Fuentes oficiales y despliegue territorial en 8 comarcas",
        "2.762 km² (276.234 ha), 726.079 celdas y 19 entidades legales sobre cartografía pública verificable",
    )

    y = _draw_wrapped_exact(
        fig,
        gp,
        ax,
        0.068,
        y,
        "Cada mapa de Boletáculo® parte de cartografía pública, redes meteorológicas de montaña y citas micológicas "
        "verificadas, integradas en una malla métrica homogénea (50 m en Madrid y 75 m en Castilla y León).",
        max_width=0.864,
        fontsize=7.9,
        color=gp.SOFT,
        linespacing=1.22,
    )
    y -= 0.009

    y_after_src = gp.draw_official_sources_table(ax, y, compact=True)
    fig1_top = y_after_src - 0.011
    fig1_bot = 0.194
    _draw_figure_frame(
        fig,
        gp,
        ax,
        fig1_top,
        fig1_bot,
        "Figura 1 · Cobertura real en 8 comarcas de 4 provincias y calendario fenológico observado",
        "Figura 1. (A) Envolventes reales de las 8 comarcas activas (4 en Madrid a 50 m = 1.057 km²; 4 en Soria, Segovia y Ávila a "
        "75 m = 1.705 km²) y sus principales figuras legales (19 cotos/PN). (B) Distribución mensual de citas verificadas "
        "mostrando el doble pulso ecológico: estival termófilo y gran ola otoñal.",
        caption_y=0.232,
        accent=gp.MOSS,
    )

    plot_y = 0.276
    plot_h = fig1_top - plot_y - 0.044
    pp2.plot_8_comarcas_map(fig, [0.118, plot_y, 0.412, plot_h], gp, data, edition=edition)
    pp2.plot_gbif_phenology_causal(fig, [0.592, plot_y, 0.318, plot_h], gp, data)

    _draw_takeaway_box(
        fig,
        gp,
        ax,
        y_top=0.184,
        y_bot=0.072,
        title="Qué demuestra y por qué ocurre · Territorialidad, normativa y doble pulso biológico",
        body=(
            "Qué demuestra: el sistema cubre hoy 2.762 km² (726.079 celdas) en 4 provincias —Madrid (1.057 km²), Soria "
            "(819 km²), Segovia (347 km²) y Ávila (539 km²)— integrando 19 entidades legales activas (PNSG, Hayedo de Montejo, "
            "cotos municipales de sierra, PMSO-50.001 ~170.000 ha, Coto Urbión >24.000 ha y acotados de Segovia y Ávila).\n"
            "Por qué ocurre el doble pulso fenológico: los boletus ibéricos responden a dos regímenes térmicos distintos; "
            "en junio–julio brotan especies termófilas (B. reticulatus y B. aereus en melojar y castañar tras tormentas cálidas), "
            "mientras el pico principal de octubre–noviembre (B. edulis y B. pinophilus) exige lluvias sostenidas y enfriamiento otoñal."
        ),
        accent=gp.MOSS,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 5 — SEC. 4: HOW BOLETÁCULO® THINKS & CONSISTENT ABLATION STUDY
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 5, total_pages, "4. Cómo piensa Boletáculo® y ablación")
    y = gp.draw_section_head(
        ax,
        0.916,
        "4",
        "Cómo piensa Boletáculo® y estudio de ablación de componentes",
        "Arquitectura biofísica interpretable: por qué cada bloque ecológico importa al predecir sin caja negra",
    )

    y = _draw_wrapped_exact(
        fig,
        gp,
        ax,
        0.068,
        y,
        "En lugar de una caja negra opaca, Boletáculo® razona en tres bloques ecológicos medibles. Para auditar qué aporta "
        "cada bloque, el estudio de ablación retira un componente cada vez sobre los mismos 16 años (n = 91) y mide su "
        "impacto homogéneo en precisión intraaño y en tasa de falsos negativos (avisos perdidos).",
        max_width=0.864,
        fontsize=7.9,
        color=gp.SOFT,
        linespacing=1.22,
    )
    y -= 0.011

    cards_eco = [
        (
            "1. Hábitat estructural (dónde)",
            gp.MOSS,
            "Cruza árbol huésped simbionte (pilar espacial #1: 0,684 aislado), espesura de copas, acidez del suelo, "
            "altitud, pendiente, orientación y vaguadas húmedas. Sin árbol simbionte el potencial cae a cero.",
        ),
        (
            "2. Microclima y choque (cuándo)",
            gp.OCEAN,
            "Traslada lluvia y temperatura de sierra a cada ladera según cota y insolación 3D. Evalúa humedad edáfica "
            "acumulada y el choque térmico de 8–22 días que dispara la diferenciación de primordios.",
        ),
        (
            "3. Memoria privada de rodal",
            gp.TERRACOTTA,
            "Tus hallazgos confirmados refuerzan localmente el entorno micelial en tu dispositivo y transfieren señal "
            "suave a laderas ecológicamente gemelas durante la oleada activa, con 0 bytes enviados.",
        ),
    ]
    cx0 = 0.068
    cw = 0.276
    ch = 0.156
    for ctitle, ccol, cbody in cards_eco:
        gp.draw_card(ax, cx0, y - ch, cw, ch, facecolor=gp.WARM, edgecolor=gp.BORDER, lw=0.82, radius=0.008)
        ax.add_patch(Rectangle((cx0, y - 0.006), cw, 0.006, facecolor=ccol, edgecolor="none"))
        ax.text(cx0 + 0.012, y - 0.014, ctitle, fontfamily=gp._sans_family("bold"), fontsize=6.85, fontweight="bold", color=ccol, va="top")
        _draw_autofit_exact(
            fig,
            gp,
            ax,
            cx0 + 0.012,
            y - 0.032,
            cbody,
            max_width=cw - 0.024,
            max_height=ch - 0.040,
            font_candidates=((7.00, 1.20), (6.65, 1.18), (6.30, 1.16)),
            color=gp.SOFT,
        )
        cx0 += cw + 0.018
    y -= ch + 0.012

    fig2_top = y
    fig2_bot = 0.208
    _draw_figure_frame(
        fig,
        gp,
        ax,
        fig2_top,
        fig2_bot,
        "Figura 2 · Especialización térmica por especie y ablación homogénea de bloques (n = 91)",
        "Figura 2. (A) Ventanas térmicas diferenciadas del suelo para las 4 especies nobles. (B y C) Estudio de ablación "
        "bajo la misma métrica (ROC-AUC intraaño y cambio en falsos negativos frente a la base del 22,0 %): retirar la "
        "calibración año a año (LOYO) o el choque térmico produce las mayores caídas operativas. *Lluvia acumulada aislada sin choque.",
        caption_y=0.252,
        accent=gp.MOSS,
    )

    p2_y = 0.300
    p2_h = fig2_top - p2_y - 0.045
    ax_sp = gp.plot_species_temp_curves(
        fig,
        [0.118, p2_y, 0.236, p2_h],
        title="A. Ventana térmica por especie",
        use_math=False,
    )
    ax_sp.title.set_fontsize(7.15)
    ax_sp.xaxis.label.set_fontsize(5.6)
    ax_sp.yaxis.label.set_fontsize(5.6)
    ax_sp.tick_params(labelsize=5.3)
    if ax_sp.get_legend():
        for lt in ax_sp.get_legend().get_texts():
            lt.set_fontsize(4.7)

    ax_ab1, ax_ab2 = pp2.plot_ablation_consistent(
        fig,
        [0.506, p2_y, 0.212, p2_h],
        [0.742, p2_y, 0.172, p2_h],
        gp,
        data,
        edition=edition,
        title_a="B. Cambio en AUC intraaño",
        title_b="C. Subida de FN (pp)",
    )
    ax_ab1.title.set_fontsize(7.15)
    ax_ab2.title.set_fontsize(7.15)
    ax_ab1.tick_params(axis="y", labelsize=5.2)
    ax_ab1.xaxis.label.set_fontsize(5.4)
    ax_ab2.xaxis.label.set_fontsize(5.4)
    ax_ab2.set_xlim(-14.5, 49.0)

    _draw_takeaway_box(
        fig,
        gp,
        ax,
        y_top=0.197,
        y_bot=0.072,
        title="Qué demuestra y por qué ocurre · Sucesión térmica y coste real de no calibrar en sierra",
        body=(
            "Qué demuestra: cada especie ocupa su propio nicho térmico —de B. pinophilus en suelos fríos (9,5–17,5 °C) "
            "hasta B. aereus en sustratos cálidos (15,5–23,5 °C)— y la ablación confirma que prescindir de la calibración "
            "de montaña dispara los avisos perdidos del 22,0 % al 57,1 % (+35,1 pp) y hunde el AUC intraaño (-0,071).\n"
            "Por qué ocurre: los hongos ectomicorrícicos no fructifican por lluvia aislada sino por un disparo fisiológico "
            "acoplado (humedad edáfica + choque térmico de 8–22 días, #1 intraaño). Sin lluvia real de sierra y umbrales "
            "calibrados al gradiente altitudinal, el modelo llega tarde a las floradas reales o silencia la mitad de la campaña."
        ),
        accent=gp.TERRACOTTA,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 6 — SEC. 5: 16-YEAR LOYO BENCHMARK VS 7 MODELS (WHY BLACK BOX FAILS)
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 6, total_pages, "5. Comparativa frente a 7 modelos (16 años)")
    y = gp.draw_section_head(
        ax,
        0.916,
        "5",
        "Comparativa frente a 7 modelos en 16 años (por qué falla la caja negra)",
        "Validación estricta año a año (LOYO 2011–2026, n = 91): generalización biofísica frente a memorización",
    )

    y = _draw_wrapped_exact(
        fig,
        gp,
        ax,
        0.068,
        y,
        "Evaluamos ocho familias de modelos sobre exactamente las mismas 16 temporadas reales (2011–2026, n = 91). "
        "Para predecir cada otoño, el modelo solo puede aprender de los otros 15 años (validación LOYO), bloqueando "
        "cualquier fuga del futuro y revelando quién generaliza al clima real y quién memoriza caminos.",
        max_width=0.864,
        fontsize=7.85,
        color=gp.SOFT,
        linespacing=1.22,
    )
    y -= 0.010

    y_after_bt = gp.draw_benchmark_table(ax, y, data, row_step=0.0222)
    ax.text(
        0.068,
        y_after_bt - 0.005,
        "*Nota metodológica: Boletáculo® v0.3 + GPS (0,705* acoplado; 0,751 espacial) se evalúa en 50 particiones Monte Carlo sobre citas no vistas (N = 64 chinchetas).",
        fontfamily=gp._sans_family(style="italic"),
        fontstyle="italic",
        fontsize=5.8,
        color=gp.MUTED,
        va="top",
    )

    fig3_top = y_after_bt - 0.022
    fig3_bot = 0.214
    _draw_figure_frame(
        fig,
        gp,
        ax,
        fig3_top,
        fig3_bot,
        "Figura 3 · Precisión fuera de muestra (LOYO) frente a brecha de sobreajuste y falsos negativos",
        "Figura 3. (A) Boletáculo® lidera la precisión temporal anual (0,792) e intraaño (0,627 frente a 0,586 de Random Forest "
        "y 0,559 de Gradient Boosting). (B) Los árboles estadísticos exhiben brechas masivas de sobreajuste (+0,221 a +0,235) "
        "y hasta 93,4 % de falsos negativos, mientras Boletáculo® mantiene brecha casi nula (-0,001) y 22,0 % FN (17,8 % con GPS).",
        caption_y=0.256,
        accent=gp.MOSS,
    )

    p3_y = 0.300
    p3_h = fig3_top - p3_y - 0.044
    ax3a = gp.plot_benchmark_auc_bars(fig, [0.205, p3_y, 0.280, p3_h], data, use_math=False)
    if pub:
        # Ensure categorical tick labels in public edition are 100 % IP-clean and compact
        clean_y3 = [
            lbl.get_text()
            .replace("Regresión logística ERA5", "Reg. logística (clima)")
            .replace("MFE25", "forestal")
            .replace("ERA5", "clima global")
            for lbl in ax3a.get_yticklabels()
        ]
        ax3a.set_yticklabels(clean_y3, fontfamily=gp._sans_family(), fontsize=5.55, color=gp.INK)
    gp.plot_benchmark_overfit_fn(fig, [0.562, p3_y, 0.348, p3_h], data)

    _draw_takeaway_box(
        fig,
        gp,
        ax,
        y_top=0.203,
        y_bot=0.072,
        title="Qué demuestra y por qué ocurre · La trampa de la caja negra y la degeneración lineal",
        body=(
            "Qué demuestra: con ~100 citas verificadas, Random Forest y Gradient Boosting sufren una brecha entrenamiento-test "
            "de +0,235 y +0,221 y pierden hasta el 93,4 % de las floradas reales; la regresión logística marca 0,0 % FN "
            "solo porque degenera por sesgo prediciendo positivo casi en cualquier día. Boletáculo® v0.2 logra 0,792 anual, "
            "0,627 intraaño, 0,687 acoplado, 22,0 % FN (desde 54,9 %) y brecha -0,001; v0.3 + GPS eleva citas no vistas de 0,715 a 0,751 (17,8 % FN).\n"
            "Por qué ocurre: los algoritmos flexibles memorizan accesos y pistas donde pasean los aficionados, pero colapsan cuando "
            "cambia la meteorología de un otoño nuevo. La estructura biofísica restringe las hipótesis a relaciones ecológicas reales."
        ),
        accent=gp.TERRACOTTA,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 7 — SEC. 6: MOUNTAIN WEATHER ENGINE (I): 8 STATIONS, 10Y ARCHIVE, +10D
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 7, total_pages, "6. Motor Meteorológico de Montaña (I)")
    y = gp.draw_section_head(
        ax,
        0.916,
        "6",
        "Motor Meteorológico de Montaña (I): estaciones, archivo 10 años y +10 días",
        "Por qué la previsión convencional falla en sierra y cómo el anclaje físico reduce el error casi a la mitad",
    )

    intro_p7 = (
        "En sierra, los modelos generales suavizan valles y cumbres: pierden lluvia orográfica y subestiman heladas nocturnas. "
        "El Motor Meteorológico de Montaña une tres horizontes: archivo de 10 años (2016–2025, 98,8 % cobertura real en 8 "
        "estaciones, 28.888/29.224 días en ~3,5 MB para el comparador 2 / 5 / 10 años), memoria hídrica 100 % observada "
        "(-29..0 d) y previsión +1..+10 d con banda de confianza (Alta/Media/Baja) y auto-auditoría continua (+1..+14 d)."
    )
    y = _draw_wrapped_exact(fig, gp, ax, 0.068, y, intro_p7, max_width=0.864, fontsize=7.65, color=gp.SOFT, linespacing=1.20)
    y -= 0.011

    y = pp2.draw_3horizon_weather_architecture(ax, y, gp, edition=edition)

    fig4_top = y
    fig4_bot = 0.228
    _draw_figure_frame(
        fig,
        gp,
        ax,
        fig4_top,
        fig4_bot,
        "Figura 4 · Diagnóstico de sesgos en 8 estaciones físicas de montaña (n = 7.112 pares +1..+7 d)",
        "Figura 4. (A) Desviación porcentual entre lluvia real medida en sierra y previsión convencional: subestima hasta "
        "+37,1 % en Alto Guadarrama y +34,7 % en Lozoya, y sobreestima en -46,8 % en Ávila (Sierra Oeste en recalibración tras actualizar estación 3338). "
        "(B) Sesgo cálido nocturno (+2,0 a +3,8 °C) en valles de sierra que oculta entre el 85 % y el 96 % de las heladas reales.",
        caption_y=0.268,
        accent=gp.OCEAN,
    )

    p4_y = 0.314
    p4_h = fig4_top - p4_y - 0.044
    pp2.plot_mountain_bias_diagnostic(
        fig,
        [0.168, p4_y, 0.316, p4_h],
        [0.562, p4_y, 0.348, p4_h],
        gp,
        data,
        edition=edition,
    )

    _draw_takeaway_box(
        fig,
        gp,
        ax,
        y_top=0.217,
        y_bot=0.072,
        title="Qué demuestra y por qué ocurre · Impacto directo fin a fin (n = 488 mapas, 4 provincias)",
        body=(
            "Qué demuestra: en la auditoría fin a fin frente a estaciones reales (n = 488 mapas de 2 otoños en Madrid, Soria, "
            "Segovia y Ávila), anclar la memoria de 29 días a observaciones de sierra reduce el error de temperatura media "
            "1,15 -> 0,30 °C (-74 %), mínima nocturna 2,61 -> 0,64 °C (-76 %) y lluvia diaria 2,55 -> 0,85 mm/d (-67 %). "
            "El error en mejores sectores (P95) cae casi a la mitad: 14,57 -> 7,62 pts (-48 %; Ávila 21,63 -> 9,19, Madrid "
            "13,66 -> 8,78, Segovia 12,42 -> 7,11, Soria 10,57 -> 5,41), subiendo el F1 en picos >= 65 % de 0,743 a 0,857 "
            "(recall 70,6 % -> 88,3 %) y recortando las floradas perdidas de 53 a 21 (-60 %).\n"
            "Por qué ocurre: la memoria hídrica del micelio acumula 3–4 semanas de lluvia; arrastrar sesgos de rejilla durante "
            "29 días amplifica el error biológico, mientras anclar el pasado a pluviómetros físicos estabiliza toda la proyección."
        ),
        accent=gp.OCEAN,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 8 — SEC. 7: MOUNTAIN WEATHER ENGINE (II): FOEHN, FROST & +7D FIELD
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 8, total_pages, "7. Motor Meteorológico de Montaña (II)")
    y = gp.draw_section_head(
        ax,
        0.916,
        "7",
        "Motor Meteorológico de Montaña (II): efecto Foehn, heladas y salidas a +7 días",
        "Validación independiente en tres estudios: previsión +7 d (n = 600), estaciones (n = 488) y fuera de muestra 2026 (n = 244)",
    )

    y = _draw_wrapped_exact(
        fig,
        gp,
        ax,
        0.068,
        y,
        "La lluvia de sierra depende de qué vertiente recibe el viento húmedo (efecto Foehn) y las heladas otoñales se "
        "concentran en valles con inversión nocturna. Incorporamos ambos mecanismos y los validamos en tres bancos separados.",
        max_width=0.864,
        fontsize=7.8,
        color=gp.SOFT,
        linespacing=1.21,
    )
    y -= 0.010

    fig5_top = y
    fig5_bot = 0.232
    _draw_figure_frame(
        fig,
        gp,
        ax,
        fig5_top,
        fig5_bot,
        "Figura 5 · Física Foehn (9 años), salto en heladas (2026), decisiones a +7 d (n = 600) e impacto P95 (n = 488)",
        "Figura 5. (A) Contraste pluviométrico físico por dirección del viento en 9 años (2,6× en Urbión entre SO/O y Norte; "
        "patrón opuesto en Gredos). (B) Salto F1 de heladas en validación estricta 2026 (n = 4.102 en valles y n = 1.758 global +5..+7 d). "
        "(C) Estabilidad del propio índice a +7 d: avisos >=65 % no sostenidos y no anticipados (n = 600 mapas modelo vs. modelo, no cosechas). (D) Error P95 del índice por provincia (n = 488 mapas).",
        caption_y=0.274,
        accent=gp.TERRACOTTA,
    )

    top_row_y = 0.580
    top_row_h = fig5_top - top_row_y - 0.042
    bot_row_y = 0.322
    bot_row_h = 0.194

    ax5a, ax5b = pp2.plot_foehn_and_frost_validation(
        fig,
        [0.122, top_row_y, 0.362, top_row_h],
        [0.556, top_row_y, 0.354, top_row_h],
        gp,
        data,
        edition=edition,
        title_a="A. Efecto Foehn físico observado en 9 años por viento",
        title_b="B. Salto F1 en heladas (validación fuera de muestra 2026)",
    )
    ax5c, ax5d = pp2.plot_field_decisions_and_v3_impact(
        fig,
        [0.122, bot_row_y, 0.362, bot_row_h],
        [0.556, bot_row_y, 0.354, bot_row_h],
        gp,
        data,
        edition=edition,
        title_a="C. Fallos de decisión a +7 d (n = 600 mapas, 2 otoños)",
        title_b="D. Error P95 por provincia (n = 488 mapas vs. estaciones)",
    )
    # Give clean headroom above tall bars and legend boxes
    ax5a.set_ylim(0.0, 2.08)
    for txt_a in ax5a.texts:
        if "2,6×" in txt_a.get_text():
            txt_a.set_position((0.68, 1.76))
    ax5b.set_ylim(0.0, 0.90)
    ax5c.set_ylim(0.0, 39.0)
    ax5d.set_ylim(0.0, 28.0)
    for ax_sub in (ax5a, ax5b, ax5c, ax5d):
        ax_sub.title.set_fontsize(7.0)
        ax_sub.xaxis.label.set_fontsize(5.3)
        ax_sub.yaxis.label.set_fontsize(5.4)

    _draw_takeaway_box(
        fig,
        gp,
        ax,
        y_top=0.221,
        y_bot=0.072,
        title="Qué demuestra y por qué ocurre · Barlovento/sotavento, inversión de valle y ganancia operativa",
        body=(
            "Qué demuestra (tres bancos independientes): (1) En horizonte +5..+7 d (n = 3.048 pares vs. estaciones), el motor "
            "recorta error térmico -11,0 % (-16,7 % en +6 d), lluvia -21,9 % (-24,3 % en +7 d) y sube F1 heladas +31,9 % (0,379 -> 0,500); "
            "en n = 600 mapas a +7 d, las falsas alarmas caen 21 -> 10 (-52 %), floradas perdidas 29 -> 13 (-55 %), precisión en picos "
            "92,3 % (90,2 % cobertura) y error de área óptima -33 % (1.676 -> 1.125 ha). (2) En n = 488 mapas fin a fin, P95 cae "
            "14,57 -> 7,62 pts (-48 %). (3) En validación estricta fuera de muestra 2026, Foehn + inversión multiplican el F1 de heladas "
            "en valle 6,1× en Urbión (0,09 -> 0,55), 3,4× en Lozoya (0,18 -> 0,62) y 3,0× en Rincón (0,10 -> 0,31) [global +5..+7 d: "
            "0,389 -> 0,618, +58,9 %, recall 27,7 % -> 56,1 %], reduciendo en otoño 2026 (n = 244) el error P95 otro -11,8 % "
            "(7,22 -> 6,37 pts; Urbión 4,34, Gredos 7,98; F1 pico 0,917, recall 94,3 %).\n"
            "Por qué ocurre: al ascender por barlovento el aire húmedo descarga mucha más lluvia (Urbión 1,32× SO/O vs 0,51× Norte), "
            "mientras en noches despejadas el aire frío y denso se estanca en el fondo del valle helando los boletus."
        ),
        accent=gp.TERRACOTTA,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 9 — SEC. 8: 8-COMARCA ZERO-SHOT MULTIZONE VALIDATION
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 9, total_pages, "8. Validación multicomarca (Madrid y CyL)")
    y = gp.draw_section_head(
        ax,
        0.916,
        "8",
        "Validación multicomarca: generalización zero-shot en 8 comarcas",
        "Evaluación canónica homogénea sobre n = 169 citas deduplicadas (112 Madrid + 57 CyL; 845 pseudo-ausencias)",
    )

    y = _draw_wrapped_exact(
        fig,
        gp,
        ax,
        0.068,
        y,
        f"Sin reajustar ni un solo parámetro fuera de Madrid, evaluamos las 8 comarcas activas bajo idéntico protocolo "
        f"climatológico (n = 169 citas verificadas y 5× pseudo-ausencias = 845). El conjunto global logra ROC-AUC "
        f"{gp.fmt_es(zb_all['roc_auc'], 3)} (+{gp.fmt_es(zb_all['lift_pct_pts'], 1)} pts; {gp.fmt_es(zb_all['hit_rate_in_top30_bg'], 1)} % en Top-30 %), "
        f"y Castilla y León en modo zero-shot alcanza {gp.fmt_es(zb_c['roc_auc'], 3)} (+{gp.fmt_es(zb_c['lift_pct_pts'], 1)} pts; "
        f"{gp.fmt_es(zb_c['hit_rate_in_top30_bg'], 1)} % Top-30 %) frente a {gp.fmt_es(zb_m['roc_auc'], 3)} en Madrid.",
        max_width=0.864,
        fontsize=7.75,
        color=gp.SOFT,
        linespacing=1.21,
    )
    y -= 0.010

    fig6_top = y
    fig6_bot = 0.452
    _draw_figure_frame(
        fig,
        gp,
        ax,
        fig6_top,
        fig6_bot,
        "Figura 6 · Benchmark homogéneo en las 8 comarcas activas (4 Madrid + 4 Castilla y León zero-shot)",
        "Figura 6. (A) ROC-AUC espacio-temporal conjunto (barras sólidas) frente a idoneidad de hábitat aislada (barras claras); "
        "las líneas discontinuas marcan la media de CyL zero-shot (0,802) y Madrid (0,743). (B) Ganancia sobre fondo (+pts) y porcentaje "
        "de citas capturado dentro del 30 % superior del mapa. *Nota: Sierra Oeste cuenta con muestra pequeña (n = 2*).",
        caption_y=0.490,
        accent=gp.MOSS,
    )

    p6_y = 0.530
    p6_h = fig6_top - p6_y - 0.056
    gp.plot_multizone_benchmark(
        fig,
        [0.228, p6_y, 0.348, p6_h],
        [0.616, p6_y, 0.296, p6_h],
        data,
    )

    y_after_zt = gp.draw_multizone_table(ax, fig6_bot - 0.009, data, row_step=0.0192)

    _draw_takeaway_box(
        fig,
        gp,
        ax,
        y_top=y_after_zt - 0.009,
        y_bot=0.072,
        title="Qué demuestra y por qué ocurre · Por qué CyL zero-shot (0,802) supera a Madrid (0,743)",
        body=(
            "Qué demuestra: las reglas ecológicas y físicas de Boletáculo® transfieren de forma inmediata a nuevas provincias "
            "sin reentrenamiento —Pinares de Urbión 0,833 (+47,1 pts), Montes de Segovia 0,816 (hábitat 0,731), Pinar Grande "
            "0,781 (pulso temporal 0,819) y Gredos–Ávila 0,748 (hábitat 0,728); el 80,7 % de citas en CyL cae en el 30 % superior.\n"
            "Por qué ocurre: las sierras sorianas y segovianas albergan masas continuas y puras de pino silvestre donde la señal "
            "ecológica es nítida; en Pinar Grande casi todo el monte es buen hábitat (saturación espacial) y el pulso temporal "
            "(0,819) decide la semana exacta. Acoplar el Motor de Montaña ya redujo el error P95 de Gredos–Ávila de 21,63 a 9,19 "
            "(y a 7,98 pts en 2026 con Foehn e inversión), anticipando mejoras adicionales al integrar series diarias en todas las comarcas."
        ),
        accent=gp.TERRACOTTA,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 10 — SEC. 9: BOLETÁCULO® VISION V2.0 (10,997 CURATED IMAGES)
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 10, total_pages, "9. Boletáculo® Vision v2.0 (10.997 imágenes)")
    y = gp.draw_section_head(
        ax,
        0.916,
        "9",
        "Boletáculo® Vision v2.0: identificación ibérica segura sobre 10.997 imágenes",
        "Adaptador ligero de 1,6 MB sobre red visual congelada: 85,7 % Top-1, 0,0 % olvido y 99,3–99,5 % rechazo de tóxicas",
    )

    intro_p10 = (
        (
            "Para asistir al recolector con seguridad alimentaria real, Boletáculo® Vision v2.0 entrena un adaptador ligero "
            "de 1,6 MB sobre una red visual congelada empleando 10.997 fotografías curadas (7.622 entrenamiento, 1.615 validación, "
            "1.640 test ciego independiente y 120 anclas de control) junto a un Safety Gate calibrado que prioriza descartar especies peligrosas."
        )
        if pub
        else (
            "Boletáculo® Vision v2.0 entrena un IberianAdapterHead ligero de 1,6 MB (modo head-only sobre ConvNeXt-Base "
            "FungiTastic congelado) con 10.997 imágenes curadas (7.622 train, 1.615 val, 1.640 test ciego + 120 anclas), "
            "penalización asimétrica 5×, calibración T = 0,8886 y Safety Gate post-hoc (τ = 0,25 / 0,15 prod. / 0,08 estricto)."
        )
    )
    y = _draw_wrapped_exact(fig, gp, ax, 0.068, y, intro_p10, max_width=0.864, fontsize=7.7, color=gp.SOFT, linespacing=1.20)
    y -= 0.010

    fig7_top = y
    fig7_bot = 0.232
    _draw_figure_frame(
        fig,
        gp,
        ax,
        fig7_top,
        fig7_bot,
        "Figura 7 · Benchmark Vision v2.0 (test ciego n = 1.640), curva Safety Gate, ablación mediterránea y cero olvido",
        "Figura 7. (A) Salto global frente a Zero-Shot (64,1 % -> 85,7 % Top-1 y Macro-F1; media 4 nobles 80,1 %, +7,4 pts vs v1) "
        "recuperando el 100,0 % de retención. (B) Salto F1 por especie destacando B. edulis (+22,3 pts: 59,8 % -> 82,1 %) e I. badia (91,0 %). "
        "(C) Curva Safety Gate: 97,3 % bruto -> 98,8 % equilibrado -> 99,3 % producción -> 99,5 % estricto. "
        "(D) Ablación controlada en B. aereus Mediterráneo (+8,9 pts, n = 113) y auditoría de olvido (0,0 % vs 36,7 % en v1).",
        caption_y=0.274,
        accent=gp.CRIMSON,
    )

    v_top_y = 0.578
    v_top_h = fig7_top - v_top_y - 0.044
    v_bot_y = 0.320
    v_bot_h = 0.194

    ax7a, ax7b = pp2.plot_vision_v2_benchmark_bars(
        fig,
        [0.118, v_top_y, 0.366, v_top_h],
        [0.574, v_top_y, 0.336, v_top_h],
        gp,
        data,
        edition=edition,
        title_a="A. Salto global (Zero-Shot -> v1.0 -> Vision v2.0)",
        title_b="B. Salto F1 por especie clave (test ciego n = 1.640)",
    )
    # Move legends cleanly into clear headroom so NO bar or value is obscured
    ax7a.set_ylim(0, 128)
    ax7a.legend(
        frameon=False,
        fontsize=4.4,
        loc="upper center",
        bbox_to_anchor=(0.50, 1.01),
        ncol=3,
        handlelength=1.1,
        columnspacing=0.7,
    )
    ax7b.set_ylim(-0.55, 6.25)
    ax7b.legend(
        frameon=False,
        fontsize=4.5,
        loc="upper center",
        bbox_to_anchor=(0.50, 1.01),
        ncol=3,
        handlelength=1.1,
        columnspacing=0.8,
    )

    ax7c, ax7d = pp2.plot_vision_v2_safety_and_ablation(
        fig,
        [0.118, v_bot_y, 0.366, v_bot_h],
        [0.574, v_bot_y, 0.336, v_bot_h],
        gp,
        data,
        edition=edition,
        title_a="C. Curva Safety Gate: rechazo tóxicas vs. Top-1",
        title_b="D. Ablación B. aereus Med. y retención sin olvido",
    )
    ax7c.set_ylim(96.15, 100.30)
    ax7d.set_ylim(0, 124)
    for ax_sub in (ax7a, ax7b, ax7c, ax7d):
        ax_sub.title.set_fontsize(7.0)
        ax_sub.xaxis.label.set_fontsize(5.3)
        ax_sub.yaxis.label.set_fontsize(5.4)

    _draw_takeaway_box(
        fig,
        gp,
        ax,
        y_top=0.221,
        y_bot=0.072,
        title="Qué demuestra y por qué ocurre · Precisión ibérica, cero olvido y barrera frente a tóxicas",
        body=(
            "Qué demuestra: Vision v2.0 logra 85,7 % Top-1 y Macro-F1 (vs 64,1 % / 62,5 % Zero-Shot), eleva B. edulis +22,3 pts "
            "(59,8 % -> 82,1 % F1; media 4 nobles 80,1 %; B. pinophilus 82,9 %, B. reticulatus 72,5 %, B. aereus 82,2 % Top-1 / "
            "83,1 % F1 global y 85,0 % Mediterráneo; I. badia 91,0 %), garantiza 0,0 % olvido (100,0 % retención en 120 anclas, "
            "KL = 0,0, vs 36,7 % olvido en v1) y su Safety Gate sube el rechazo de tóxicas de 97,3 % bruto a 98,8 % equilibrado "
            "(83,7 % Top-1), 99,3 % en producción (81,7 % Top-1, solo 4/585 falsos comestibles) y 99,5 % estricto (0/139 R. satanas).\n"
            "Por qué ocurre: congelar la red visual impide olvidar el catálogo general; ampliar 2,8× el corpus con diversidad "
            "ibérica (+8,9 pts en ablación de B. aereus: 76,1 % -> 85,0 %) permite a un adaptador de 1,6 MB separar morfologías "
            "similares sin sobreajuste y vetar fotos dudosas. Nunca sustituye el criterio de un micólogo antes del consumo."
        ),
        accent=gp.CRIMSON,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 11 — SEC. 10: ABSOLUTE PRIVACY & FEDERATED LEARNING
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 11, total_pages, "10. Privacidad absoluta y federado")
    y = gp.draw_section_head(
        ax,
        0.916,
        "10",
        "Privacidad absoluta y aprendizaje federado (sin ver jamás tus setales)",
        "Dos mundos separados: memoria local de 0 bytes subidos y aprendizaje colectivo anónimo (K = 5)",
    )

    intro_p11 = (
        (
            "Ningún setero quiere exponer sus rodales privados en un servidor central. Inspirado en consorcios científicos "
            "biomédicos que entrenan modelos compartidos sin intercambiar datos confidenciales, Boletáculo® separa por completo "
            "tu memoria personal (alojada solo en tu cuenta) del aprendizaje colaborativo anónimo (prueba de concepto offline, aún no desplegada en producción)."
        )
        if pub
        else (
            "Ningún setero quiere subir sus setales a un servidor central. Inspirado en consorcios biomédicos federados "
            "(OpenFold, Nature Methods 2024; MELLODDY, JCIM 2023), esta prueba de concepto offline (aún no desplegada en producción) "
            "separa el almacenamiento privado del aprendizaje federado DP-FedAvg con privacidad diferencial."
        )
    )
    y = _draw_wrapped_exact(fig, gp, ax, 0.068, y, intro_p11, max_width=0.864, fontsize=7.8, color=gp.SOFT, linespacing=1.22)
    y -= 0.011

    # Clean 3-box privacy schematic (zero collisions!)
    diag_h = 0.146
    gp.draw_card(ax, 0.068, y - diag_h, 0.864, diag_h, facecolor=gp.WARM, edgecolor=gp.BORDER, lw=0.85, radius=0.010)
    ax.text(
        0.086,
        y - 0.011,
        "Arquitectura de privacidad por diseño: qué queda en tu dispositivo frente a qué mejora el motor común",
        fontfamily=gp._sans_family("bold"),
        fontsize=6.9,
        fontweight="bold",
        color=gp.TERRACOTTA,
        va="top",
    )

    box_2_txt = (
        "2. Resumen anónimo con ruido\nSolo señales agregadas de clima\nSin coordenadas ni comarca\nRuido de privacidad diferencial"
        if pub
        else "2. Resumen anónimo DP-FedAvg\nSolo 4 señales clima/suelo\nSin latitud, longitud ni comarca\n20 bytes/ronda + ruido DP"
    )
    d_boxes = [
        (
            0.084,
            y - 0.132,
            0.246,
            0.097,
            "1. En tu dispositivo (privado)\nTu setal GPS y fecha real\n0 bytes GPS enviados al servidor\nMejora local: 0,715 -> 0,751",
            gp.CARD,
            gp.MOSS,
        ),
        (
            0.378,
            y - 0.132,
            0.246,
            0.097,
            box_2_txt,
            gp.CARD,
            gp.OCEAN,
        ),
        (
            0.672,
            y - 0.132,
            0.242,
            0.097,
            "3. Motor colectivo mejorado\nPrueba de concepto (K = 5 grupos)\nAUC anual: 0,691 -> 0,734\nCombinado: 0,749 esp. · 18,8 % FN",
            gp.CARD,
            gp.TERRACOTTA,
        ),
    ]
    for bx, by, bw, bh, blbl, bbg, bed in d_boxes:
        gp.draw_card(ax, bx, by, bw, bh, facecolor=bbg, edgecolor=bed, lw=1.0, radius=0.007)
        ax.text(
            bx + bw / 2,
            by + bh / 2,
            blbl,
            fontfamily=gp._sans_family("bold"),
            fontsize=6.1,
            fontweight="bold",
            color=gp.INK,
            ha="center",
            va="center",
            linespacing=1.26,
        )
    ax.annotate("", xy=(0.374, y - 0.083), xytext=(0.334, y - 0.083), arrowprops=dict(arrowstyle="-|>", color=gp.OCEAN, lw=1.35))
    ax.annotate("", xy=(0.668, y - 0.083), xytext=(0.628, y - 0.083), arrowprops=dict(arrowstyle="-|>", color=gp.TERRACOTTA, lw=1.35))
    y -= diag_h + 0.012

    fig8_top = y
    fig8_bot = 0.222
    _draw_figure_frame(
        fig,
        gp,
        ax,
        fig8_top,
        fig8_bot,
        "Figura 8 · Prueba de concepto federada (K = 5, n = 91) y aprendizaje privado en dispositivo",
        f"Figura 8. (A) Desde una base sin federar (0,691), el aprendizaje federado privado eleva el AUC anual a "
        f"{gp.fmt_es(eps3_row['temp_year_auc'], 3)} (privacidad alta) y {gp.fmt_es(eps8_row['temp_year_auc'], 3)} "
        f"(punto operativo óptimo; FN baja de 23,1 % a {gp.fmt_es(eps8_row['fn_rate_pct'], 1)} %). (B) En paralelo, tus "
        f"chinchetas privadas en dispositivo elevan la precisión en citas no vistas de 0,715 a 0,751 (N = 64).",
        caption_y=0.260,
        accent=gp.MOSS,
    )

    p8_y = 0.308
    p8_h = fig8_top - p8_y - 0.044
    gp.plot_federated_privacy_curve(
        fig,
        [0.118, p8_y, 0.372, p8_h],
        data,
        title="A. Precisión según nivel de privacidad (LOYO)",
        use_math=False,
    )
    ax_gps_s = gp.plot_gps_learning_curve(
        fig,
        [0.562, p8_y, 0.346, p8_h],
        data,
        title="B. Mejora local por chinchetas GPS privadas",
    )
    if edition == "public":
        leg_gs = ax_gps_s.get_legend()
        if leg_gs is not None:
            for lt in leg_gs.get_texts():
                if "350" in lt.get_text():
                    lt.set_text("Solo nichos gemelos (remotos)")

    _draw_takeaway_box(
        fig,
        gp,
        ax,
        y_top=0.211,
        y_bot=0.072,
        title="Qué demuestra y por qué ocurre · Compromiso señal-ruido y sinergia privado + colectivo",
        body=(
            "Qué demuestra: es posible mejorar el motor global en simulación offline (0,691 -> 0,734 en la prueba de concepto con K = 5 grupos; no desplegado aún en producción) "
            "sin transmitir ni un solo byte de coordenadas GPS. Al superponer sobre ese modelo común tu memoria local privada "
            "en el dispositivo (0,715 -> 0,751), el sistema combinado alcanza 0,749 en precisión espacial, 0,720 acoplado y reduce "
            "los falsos negativos al 18,8 %.\n"
            "Por qué ocurre: en privacidad diferencial existe un compromiso físico entre señal y ruido; con pocos participantes "
            "(K = 5), un ruido extremo ahoga el gradiente climático y degrada el ajuste, mientras un presupuesto equilibrado "
            "preserva qué variables meteorológicas disparan la brotación protegiendo el anonimato individual."
        ),
        accent=gp.MOSS,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 12 — SEC. 11: FIELD REALITY (CROWDING, INTEGRITY SHIELD & GNSS)
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 12, total_pages, "11. Realidad de campo, escudo y GNSS")
    y = gp.draw_section_head(
        ax,
        0.916,
        "11",
        "Realidad de campo: afluencia humana, escudo anticorrupción y GNSS",
        "Cómo absorbe Boletáculo® la presión de fin de semana, los reportes anómalos y el error del móvil bajo bosque",
    )

    y = _draw_wrapped_exact(
        fig,
        gp,
        ax,
        0.068,
        y,
        "Un modelo útil en montaña debe sobrevivir a tres fricciones reales del campo: la concentración de visitas cerca de "
        "los aparcamientos, los reportes erróneos o manipulados y la pérdida de señal GPS bajo copas cerradas.",
        max_width=0.864,
        fontsize=7.85,
        color=gp.SOFT,
        linespacing=1.22,
    )
    y -= 0.010

    fig9_top = y
    fig9_bot = 0.452
    _draw_figure_frame(
        fig,
        gp,
        ax,
        fig9_top,
        fig9_bot,
        "Figura 9 · Presión de accesibilidad en La Morcuera y respuesta del escudo de 7 señales",
        "Figura 9. (A) Auditoría de accesibilidad (91 citas frente a 1.500 puntos forestales): enriquecimiento de 8,99× a menos de "
        "15 min de aparcamiento (mediana 113 vs 175 min) y caída del -30,6 % un sábado en pinar accesible (66,0 % -> 45,8 %) frente a "
        "rodal remoto estable (70,9 %). (B) Prueba unitaria del escudo de 7 señales ante anomalías gruesas (96,0–99,8 % cuarentena).",
        caption_y=0.490,
        accent=gp.TERRACOTTA,
    )

    p9_y = 0.534
    p9_h = fig9_top - p9_y - 0.044
    ax9a, ax9b = pp2.plot_field_crowding_and_integrity(
        fig,
        [0.114, p9_y, 0.338, p9_h],
        [0.594, p9_y, 0.318, p9_h],
        gp,
        data,
        edition=edition,
        title_a="A. Accesibilidad y efecto fin de semana",
        title_b="B. Escudo de 7 señales (prueba unitaria)",
    )
    ax9a.title.set_fontsize(7.1)
    ax9b.title.set_fontsize(7.1)
    ax9b.tick_params(axis="y", labelsize=5.45)

    # Two balanced explanatory cards ("Qué demuestra y por qué ocurre")
    mid_top = fig9_bot - 0.011
    mid_bot = 0.214
    mid_h = mid_top - mid_bot

    gp.draw_card(ax, 0.068, mid_bot, 0.422, mid_h, facecolor=gp.WARM, edgecolor=gp.TERRACOTTA, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, mid_bot), 0.006, mid_h, facecolor=gp.TERRACOTTA, edgecolor="none"))
    ax.text(
        0.085,
        mid_top - 0.011,
        "Qué demuestra A · Factor humano y desconcentración",
        fontfamily=gp._sans_family("bold"),
        fontsize=6.9,
        fontweight="bold",
        color=gp.TERRACOTTA,
        va="top",
    )
    _draw_autofit_exact(
        fig,
        gp,
        ax,
        0.085,
        mid_top - 0.028,
        "Qué demuestra: los pinares a <15 min de un aparcamiento reciben 8,99× más visitas que el interior del monte "
        "(mediana real 113 min frente a 175 min del bosque). En La Morcuera, un pinar cercano cae del 66,0 % efectivo "
        "un martes al 45,8 % un sábado (-30,6 %), mientras una ladera alejada mantiene el 70,9 % intacto.\n"
        "Por qué ocurre: la recolección sigue la ley del mínimo esfuerzo en días festivos. Modelar accesibilidad evita "
        "saturar las mismas pistas y guía hacia zonas más tranquilas y sostenibles.",
        max_width=0.392,
        max_height=mid_h - 0.036,
        font_candidates=((7.00, 1.21), (6.65, 1.18), (6.30, 1.16)),
        color=gp.SOFT,
        para_gap=0.0065,
    )

    gp.draw_card(ax, 0.510, mid_bot, 0.422, mid_h, facecolor=gp.CARD, edgecolor=gp.CRIMSON, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.510, mid_bot), 0.006, mid_h, facecolor=gp.CRIMSON, edgecolor="none"))
    ax.text(
        0.527,
        mid_top - 0.011,
        "Qué demuestra B · Escudo 7 señales y Recolector+",
        fontfamily=gp._sans_family("bold"),
        fontsize=6.9,
        fontweight="bold",
        color=gp.CRIMSON,
        va="top",
    )
    _draw_autofit_exact(
        fig,
        gp,
        ax,
        0.527,
        mid_top - 0.028,
        "Qué demuestra: en pruebas unitarias de laboratorio frente a anomalías sintéticas gruesas (no filtro activo en producción), reportes en asfalto (96,0 %), cumbre "
        "helada (99,8 %) o fotografía manipulada (99,4 %) pasan a cuarentena con peso cero. En paralelo, "
        "el flujo Recolector+ combina trazabilidad de permisos con Boletáculo® Vision v2.0 (99,3 % rechazo de tóxicas en τ=0,15).\n"
        "Por qué ocurre: las reglas heurísticas bloquean anomalías evidentes, pero no bastan contra engaños sutiles "
        "dentro de bosque apto; en producción el aprendizaje colaborativo exigirá límites por usuario y permiso explícito.",
        max_width=0.392,
        max_height=mid_h - 0.036,
        font_candidates=((7.00, 1.21), (6.65, 1.18), (6.30, 1.16)),
        color=gp.SOFT,
        para_gap=0.0065,
    )

    # Bottom GNSS engineering band
    _draw_takeaway_box(
        fig,
        gp,
        ax,
        y_top=0.203,
        y_bot=0.072,
        title="Ingeniería GNSS bajo dosel arbóreo: de ±25 m brutos a ±0,2 m sobre relieve oficial",
        body=(
            "Qué ocurre en bosque cerrado: el receptor GPS de un móvil bajo pinar denso o hayedo sufre rebotes de señal "
            "(deriva horizontal de 5–18 m, hasta 35 m en vaguada) y errores verticales de ±10 a ±25 m que descolocarían "
            "el piso térmico real de la ladera.\n"
            "Cómo lo corrige Boletáculo®: proyecta cada posición al vuelo sobre el relieve oficial de alta resolución "
            "(reduciendo el error altitudinal de ±25 m a ±0,2 m) y aplica un suavizado espacial de vecindad que absorbe la "
            "deriva horizontal y aporta una ganancia verificada de +0,116 ROC-AUC frente al píxel puntual aislado."
        ),
        accent=gp.OCEAN,
        facecolor=gp.WARM,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 13 — SEC. 12 & 13: RESEARCH FRONTIER, REFERENCES & COLOPHON
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 13, total_pages, "12–13. Frontera científica, referencias y colofón")
    y = gp.draw_section_head(
        ax,
        0.916,
        "12",
        "Frontera de investigación: operativo en 2026 frente a próxima generación",
        "Separación transparente entre capacidades ya validadas en producción y líneas activas de I+D",
    )

    col_top = y
    col_h = 0.312
    col_bot = col_top - col_h

    # Left column: Already validated and deployed in 2026
    gp.draw_card(ax, 0.068, col_bot, 0.422, col_h, facecolor=gp.WARM, edgecolor=gp.MOSS, lw=0.90, radius=0.009)
    ax.add_patch(Rectangle((0.068, col_top - 0.007), 0.422, 0.007, facecolor=gp.MOSS, edgecolor="none"))
    ax.text(
        0.084,
        col_top - 0.015,
        "Ya validado y desplegado en 2026",
        fontfamily=gp._sans_family("bold"),
        fontsize=7.15,
        fontweight="bold",
        color=gp.MOSS,
        va="top",
    )
    _draw_autofit_exact(
        fig,
        gp,
        ax,
        0.084,
        col_top - 0.034,
        "• Territorio y normativa: 8 comarcas activas en 4 provincias (2.762 km², 726.079 celdas) y 19 entidades legales "
        "o cotos con generalización zero-shot en CyL (0,802 AUC; 80,7 % Top-30 %).\n"
        "• Motor Meteorológico de Montaña: 8 estaciones oficiales, archivo 10 años (98,8 % cobertura, comparador 2/5/10 años), "
        "memoria 100 % observada (-29..0 d), corrección Foehn e inversión nocturna, previsión +1..+10 d con banda de confianza "
        "y auto-auditoría continua (+1..+14 d) [-48 % error P95; -52 % falsas alarmas].\n"
        "• Boletáculo® Vision v2.0: adaptador de 1,6 MB sobre red congelada (10.997 fotos), 85,7 % Top-1, B. edulis 82,1 % "
        "(+22,3 pts), 0,0 % olvido y 99,3–99,5 % rechazo de especies peligrosas.\n"
        "• Privacidad y campo: 0 bytes GPS enviados, memoria local, ajuste de afluencia, escudo 7 señales y proyección GNSS (±0,2 m).",
        max_width=0.390,
        max_height=col_h - 0.044,
        font_candidates=((6.75, 1.19), (6.45, 1.17), (6.15, 1.15), (5.85, 1.13)),
        color=gp.SOFT,
        para_gap=0.0055,
    )

    # Right column: Next scientific frontier
    gp.draw_card(ax, 0.510, col_bot, 0.422, col_h, facecolor=gp.CARD, edgecolor=gp.OCEAN, lw=0.90, radius=0.009)
    ax.add_patch(Rectangle((0.510, col_top - 0.007), 0.422, 0.007, facecolor=gp.OCEAN, edgecolor="none"))
    ax.text(
        0.526,
        col_top - 0.015,
        "Próxima frontera científica (I+D activa)",
        fontfamily=gp._sans_family("bold"),
        fontsize=7.15,
        fontweight="bold",
        color=gp.OCEAN,
        va="top",
    )
    _draw_autofit_exact(
        fig,
        gp,
        ax,
        0.526,
        col_top - 0.034,
        "• Satélite multiespectral semanal (10 m): seguimiento de vigor foliar, estrés por sequía y alteraciones rápidas "
        "(cortas o incendios) como complemento al clima diario de montaña, nunca sustituto.\n"
        "• Pluviometría de cuenca y sensores de suelo: integración de cabeceras hidrográficas y sondas edáficas directas "
        "para capturar tormentas convectivas locales y humedad real bajo dosel.\n"
        "• Productividad en peso (kg/ha): calibración con parcelas científicas de seguimiento para pasar de probabilidad "
        "de aparición a estimación cuantitativa de abundancia.\n"
        "• Aprendizaje activo y recuerdos humanos: priorizar salidas con validadores acreditados (-33 % esfuerzo) y "
        "desacoplar recuerdos con fechas imprecisas (0 % degradación frente a 65 % sin control).\n"
        "• Expansión ibérica: despliegue progresivo hacia Navarra, Pirineos y Galicia.",
        max_width=0.390,
        max_height=col_h - 0.044,
        font_candidates=((6.75, 1.19), (6.45, 1.17), (6.15, 1.15), (5.85, 1.13)),
        color=gp.SOFT,
        para_gap=0.0055,
    )

    y_ref = col_bot - 0.016
    y_ref = gp.draw_section_head(
        ax,
        y_ref,
        "13",
        "Referencias científicas fundamentales y colofón",
        "Literatura micológica, meteorología de montaña, privacidad federada y visión computacional",
    )

    if pub:
        refs = [
            "[1]  Martínez-Peña, F., et al. (2012). Modelos de producción de Boletus edulis en pinares de Pinus sylvestris. Forest Ecology and Management, 282, 63–69.",
            "[2]  Ágreda, T., et al. (2015). Demanda evaporativa y evolución de la producción micológica mediterránea. Global Change Biology, 21(9), 3499–3510.",
            "[3]  Boddy, L., Büntgen, U., Egli, S., et al. (2014). Climate variation effects on fungal fruiting. Fungal Ecology, 10, 20–33.",
            "[4]  de Frutos, P., Rodríguez-Prado, B., Latorre, J., & Martínez-Peña, F. (2019). Gestión micológica sostenible y valoración de la recolección en España. Forest Policy and Economics.",
            "[5]  Hidrología topográfica, sombreado solar 3D y reanálisis climático global: fundamentos físicos de microclima de ladera y modelización orográfica.",
            "[6]  McMahan, B., et al. (2017). Aprendizaje federado descentralizado (AISTATS). · Abadi, M., et al. (2016). Aprendizaje profundo con privacidad diferencial (CCS). · Consorcios biomédicos federados (2023–2024).",
            "[7]  Guo, C., et al. (2017). Calibración probabilística en redes neuronales (ICML). · Gal, Y., & Ghahramani, Z. (2016). Incertidumbre bayesiana por dropout (ICML). · Settles, B. (2009). Active Learning.",
            "[8]  Fuentes públicas y científicas en España: cartografía topográfica y forestal oficial, teledetección 3D, cartografía litológica, red de 8 estaciones oficiales de montaña, registros micológicos científicos verificados y normativa de cotos y Parques Nacionales.",
        ]
    else:
        refs = [
            "[1]  Martínez-Peña, F., de-Miguel, S., Pukkala, T., Bonet, J. A., et al. (2012). Yield models for ectomycorrhizal mushrooms in Pinus sylvestris forests (Boletus edulis). Forest Ecology and Management, 282, 63–69.",
            "[2]  Ágreda, T., Águeda, B., Olano, J. M., Vicente-Serrano, S. M., & Fernández-Toirán, M. (2015). Increased evapotranspiration demand in a Mediterranean climate might cause a decline in fungal yields. Global Change Biology, 21(9), 3499–3510.",
            "[3]  Boddy, L., Büntgen, U., Egli, S., et al. (2014). Climate variation effects on fungal fruiting. Fungal Ecology, 10, 20–33.",
            "[4]  de Frutos, P., Rodríguez-Prado, B., Latorre, J., & Martínez-Peña, F. (2019). Contingent valuation of wild edible mushroom picking in Spain. · Tobler, W. (1993).",
            "[5]  Quinn, P., et al. (1991). Hillslope flow paths and TWI (Hydrological Processes). · Horn, B. K. P. (1981). Hill shading (Proc. IEEE). · Hersbach, H., et al. (2020). ERA5 global reanalysis (QJRMS, 146).",
            "[6]  McMahan, B., et al. (2017). FedAvg (AISTATS). · Abadi, M., et al. (2016). DP-SGD (CCS). · Ahdritz, G., et al. (2024). OpenFold (Nature Methods). · Oldenhof, M., et al. (2023). MELLODDY (JCIM).",
            "[7]  Picek, L., et al. (2024). FungiTastic (CVPR/FGVC). · Liu, Z., et al. (2022). ConvNeXt (CVPR). · Guo, C., et al. (2017). Calibration (ICML). · Gal, Y., & Ghahramani, Z. (2016). MC Dropout (ICML). · Settles, B. (2009).",
            "[8]  Infraestructura oficial y datos: IGN/CNIG (MDT02/05, PNOA-LiDAR 2024), IDEM/IDECyL/MITECO (MFE25-GESFOR, SAIH, SIAR), IGME-CSIC, AEMET OpenData (8 estaciones), ECMWF IFS/AIFS, Cesefor/Micocyl, GBIF España e iNaturalist.",
        ]

    for ref in refs:
        y_ref = _draw_wrapped_exact(
            fig,
            gp,
            ax,
            0.068,
            y_ref,
            ref,
            max_width=0.864,
            fontsize=6.35,
            color=gp.SOFT,
            is_sans=True,
            linespacing=1.18,
        )
        y_ref -= 0.0052

    # Colophon & ethical foraging commitment
    ax.plot([0.34, 0.66], [0.160, 0.160], color=gp.RULE, lw=0.7)
    gp.draw_tiny_mushroom_vignette(ax, 0.50, 0.138, scale=0.82)
    ax.text(
        0.50,
        0.112,
        f"{gp.AUTHOR_OFFICIAL} · {gp.YEAR_OFFICIAL}",
        fontfamily=gp._serif_family("bold"),
        fontweight="bold",
        fontsize=9.1,
        color=gp.INK,
        ha="center",
        va="center",
    )
    ax.text(
        0.50,
        0.095,
        "Boletaria Studio · Boletáculo®, nuestro motor basado en IA · Dosier ejecutivo visual",
        fontfamily=gp._serif_family(style="italic"),
        fontstyle="italic",
        fontsize=7.45,
        color=gp.MUTED,
        ha="center",
        va="center",
    )
    ax.text(
        0.50,
        0.075,
        "Ética micológica: respeta siempre Parques Nacionales y cotos regulados, porta tu permiso vigente, usa cesta transpirable y navaja.",
        fontfamily=gp._sans_family(),
        fontsize=6.25,
        color=gp.MUTED,
        ha="center",
        va="center",
    )
    pages.append(fig)

    # =========================================================================
    # ASSERT PAGE COUNT, SANITIZE, EXPORT PDF & OPTIONAL PNG PREVIEWS
    # =========================================================================
    assert len(pages) == total_pages, f"Expected {total_pages} pages in short paper v2, got {len(pages)}"

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(str(pdf_path)) as pdf:
        meta = pdf.infodict()
        if pub:
            meta["Title"] = f"Boletáculo®, nuestro motor basado en IA — Dosier ejecutivo público ({total_pages} págs.)"
            meta["Author"] = gp.AUTHOR_OFFICIAL
            meta["Subject"] = (
                "Boletáculo® en Boletaria Studio (2026): 8 comarcas, Motor Meteorológico de Montaña, "
                "Vision v2.0 segura, privacidad absoluta y realidad de campo"
            )
        else:
            meta["Title"] = f"Boletáculo®, nuestro motor basado en IA — Dosier ejecutivo interno NDA ({total_pages} págs.)"
            meta["Author"] = gp.AUTHOR_OFFICIAL
            meta["Subject"] = (
                "CONFIDENCIAL NDA · Boletáculo® 2026: 8 comarcas, Motor Meteorológico de Montaña (AEMET/Foehn/inversión), "
                "Vision v2.0 (head-only 1,6 MB), DP-FedAvg y realidad de campo"
            )
        for i, fig_p in enumerate(pages, start=1):
            gp._sanitize_figure_for_public(fig_p)
            pdf.savefig(fig_p, facecolor=gp.BG)
            if preview_dir is not None:
                preview_dir.mkdir(parents=True, exist_ok=True)
                fig_p.savefig(preview_dir / f"page_{i}.png", dpi=150, facecolor=gp.BG)
            plt.close(fig_p)

    print(f"Short PDF v2 generated [{edition}] ({len(pages)} pages, {pdf_path.stat().st_size // 1024} KB): {pdf_path}")
