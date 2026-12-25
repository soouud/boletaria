#!/usr/bin/env python3
"""Long Technical Monograph — Part 1 (Pages 1–14 of 26) for Boletaria / Boletáculo®.

Implements:
    build_long_part1(gp, pp2, data, edition="public", total_pages=26) -> List[Figure]

Coverage:
    - Page  1: Scientific cover, updated 2026 structured abstract, 4 KPI pills, 4-Pillar Executive Table
    - Page  2: Sec. 1 — Scientific motivation, 3 coupled target levels + legal geofence, 4-Part Roadmap (19 secs.)
    - Page  3: Sec. 2.1 — Integrated official sources catalog (Table 1) & data governance/licensing
    - Page  4: Sec. 2.2 — 8 active comarcas across 4 provinces (Table 2), DEM + causal phenology (Fig. 1)
    - Page  5: Sec. 3 — Data engineering & preprocessing (UTM, Priority-Flood, 19 cotos, 8-station/Foehn/inversion)
    - Page  6: Sec. 4.1 — Architecture I: static habitat H, MFD hydrology, 3D sun & upgraded end-to-end flow (Fig. 2)
    - Page  7: Sec. 4.2 — Architecture II: dynamic F (Foehn + valley inversion), 2-level Bayes & clean decay pair (Fig. 3)
    - Page  8: Sec. 5 — Multi-axis zero-leakage validation matrix (Table 3) & methodological reconciliation
    - Page  9: Sec. 6 — Zero-shot baseline (Table 4), empirical ROC + species thermal niches (Fig. 4) & early-FPR lift
    - Page 10: Sec. 7 — Empirical ablation I: static habitat H (Table 5, Fig. 5) & biological paradoxes
    - Page 11: Sec. 8 — Empirical ablation II: dynamic F, modules & V1->V3 (Table 6, Fig. 6)
    - Page 12: Sec. 9 — Error analysis & 8-station orographic audit across 4 provinces (Fig. 7, Table 7)
    - Page 13: Sec. 10 — Iterative improvement: LOYO [A]/[B]/[D] (Fig. 8, Table 8) & GPS 83%/17% decomposition
    - Page 14: Sec. 11 — Comparative benchmark vs. 7 alternative models (Table 9, Fig. 9) & causal diagnosis

All strings strictly obey macOS editorial font safe-glyph rules and public-edition IP protection.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle


# Exact Matplotlib rendered line-height multipliers measured on macOS editorial fonts
# (Iowan Old Style = 1.365 actual; Helvetica Neue = 1.165 actual -> +1.5% safety margin).
_SERIF_LINE_MULT = 1.385
_SANS_LINE_MULT = 1.185


def _pub_or_int(edition: str, pub_txt: str, int_txt: str) -> str:
    return pub_txt if edition == "public" else int_txt


def _measure_wrapped(
    gp,
    text: str,
    max_width: float,
    fontsize: float = 7.2,
    linespacing: float = 1.22,
    para_gap: float = 0.0055,
    is_sans: bool = False,
    weight: str = "normal",
    style: str = "normal",
    family: Optional[str] = None,
) -> float:
    """Measure exact rendered height of multi-paragraph wrapped text in normalized page units."""
    clean = gp._sanitize_public_text(text)
    if family is None:
        family = gp._sans_family(weight, style) if is_sans else gp._serif_family(weight, style)
    max_pt = max_width * (gp.A4_W * 72.0) * 0.96
    blocks = clean.split("\n")
    mult = _SANS_LINE_MULT if is_sans else _SERIF_LINE_MULT
    line_h = (fontsize * linespacing * mult) / (gp.A4_H * 72.0)
    total_h = 0.0
    for b_idx, blk in enumerate(blocks):
        lines = gp._wrap_paragraph_pt(blk, max_pt, family, fontsize, weight, style) if blk.strip() else [""]
        total_h += len(lines) * line_h
        if b_idx < len(blocks) - 1:
            total_h += para_gap
    return total_h


def _draw_wrapped(
    gp,
    ax,
    x: float,
    y: float,
    text: str,
    max_width: Optional[float] = None,
    fontsize: float = 7.2,
    color: Optional[str] = None,
    family: Optional[str] = None,
    linespacing: float = 1.22,
    weight: str = "normal",
    style: str = "normal",
    ha: str = "left",
    para_gap: float = 0.0055,
    is_sans: bool = False,
) -> float:
    """Wrap and render text with exact font-aware vertical advance (zero inter-paragraph overlap)."""
    clean = gp._sanitize_public_text(text)
    if color is None:
        color = gp.SOFT
    if family is None:
        family = gp._sans_family(weight, style) if is_sans else gp._serif_family(weight, style)
    if max_width is None:
        max_width = max(0.10, 0.932 - x)

    max_pt = max_width * (gp.A4_W * 72.0) * 0.96
    blocks = clean.split("\n")
    mult = _SANS_LINE_MULT if is_sans else _SERIF_LINE_MULT
    line_h = (fontsize * linespacing * mult) / (gp.A4_H * 72.0)
    cur_y = y
    for b_idx, blk in enumerate(blocks):
        lines = gp._wrap_paragraph_pt(blk, max_pt, family, fontsize, weight, style) if blk.strip() else [""]
        ax.text(
            x, cur_y, "\n".join(lines),
            fontfamily=family, fontsize=fontsize, color=color,
            linespacing=linespacing, fontweight=weight, fontstyle=style,
            va="top", ha=ha,
        )
        cur_y -= len(lines) * line_h
        if b_idx < len(blocks) - 1:
            cur_y -= para_gap
    return cur_y


def _fit_wrapped_in_box(
    gp,
    ax,
    x: float,
    y_top: float,
    max_width: float,
    max_height: float,
    text: str,
    candidates: Sequence[Tuple[float, float]] = (
        (7.15, 1.20),
        (6.85, 1.17),
        (6.55, 1.15),
        (6.25, 1.13),
        (5.95, 1.11),
        (5.65, 1.09),
    ),
    color: Optional[str] = None,
    is_sans: bool = False,
    para_gap: float = 0.0045,
) -> float:
    """Choose the largest (fontsize, linespacing) that strictly fits inside max_height and render."""
    chosen_fs, chosen_ls = candidates[-1]
    for fs, ls in candidates:
        if _measure_wrapped(gp, text, max_width, fontsize=fs, linespacing=ls, para_gap=para_gap, is_sans=is_sans) <= max_height:
            chosen_fs, chosen_ls = fs, ls
            break
    return _draw_wrapped(
        gp, ax, x, y_top, text,
        max_width=max_width, fontsize=chosen_fs, color=color,
        linespacing=chosen_ls, para_gap=para_gap, is_sans=is_sans,
    )


def _draw_context_intro(
    gp,
    ax,
    y_top: float,
    title: str,
    body: str,
    accent: str,
    facecolor: Optional[str] = None,
    fontsize: float = 7.15,
    linespacing: float = 1.20,
    para_gap: float = 0.005,
) -> float:
    """Draw an exact-measured contextual introduction card with left accent bar."""
    if facecolor is None:
        facecolor = gp.WARM
    text_w = 0.864 - 0.042
    body_h = _measure_wrapped(gp, body, text_w, fontsize=fontsize, linespacing=linespacing, para_gap=para_gap)
    card_h = 0.028 + body_h + 0.009
    y_bot = y_top - card_h
    gp.draw_card(ax, 0.068, y_bot, 0.864, card_h, facecolor=facecolor, edgecolor=gp.BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y_bot), 0.007, card_h, facecolor=accent, edgecolor="none"))
    ax.text(0.088, y_top - 0.009, gp._sanitize_public_text(title),
            fontfamily=gp._sans_family("bold"), fontsize=7.05, fontweight="bold", color=accent, va="top")
    _draw_wrapped(gp, ax, 0.088, y_top - 0.025, body, max_width=text_w,
                  fontsize=fontsize, color=gp.SOFT, linespacing=linespacing, para_gap=para_gap)
    return y_bot - 0.010


def _draw_table_header(ax, y_top: float, h_hdr: float, cols: List[Tuple[float, str, str]], gp, fs: float = 5.8) -> None:
    """Draw shaded table header row with explicit left/right alignments."""
    ax.add_patch(Rectangle((0.068, y_top - h_hdr), 0.864, h_hdr, facecolor=gp.WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y_top - h_hdr, y_top - h_hdr], color=gp.BORDER, lw=0.7)
    ym = y_top - h_hdr * 0.5
    for x_c, lbl, ha in cols:
        ax.text(
            x_c, ym, lbl,
            fontfamily=gp._sans_family("bold"), fontsize=fs, fontweight="bold",
            color=gp.MUTED, va="center", ha=ha,
        )


def _plot_8station_rain_deviation(
    fig,
    rect,
    gp,
    data: Dict[str, object],
    edition: str = "public",
    title: str = "B. Sesgo pluviométrico en 8 estaciones (% · n = 7.112)",
):
    """Plot 8-station observed vs. conventional precipitation deviation across 4 provinces."""
    bz = data["aemet_audit"]["by_zone_all_1_7d"]
    order = [
        ("alto_guadarrama", "Alto Guadarrama (M)"),
        ("guadarrama_lozoya", "Lozoya–Morcuera (M)"),
        ("soria_urbion", "Pinares Urbión (SO)"),
        ("soria_pinar_grande", "Pinar Grande (SO)"),
        ("sierra_rincon", "Sierra Rincón (M)"),
        ("segovia_montes", "Montes Segovia (SG)"),
        ("avila_gredos", "Gredos–Ávila (AV)"),
        ("sierra_oeste", "Sierra Oeste (M)"),
    ]
    order_rev = list(reversed(order))
    y_pos = np.arange(len(order_rev))
    devs = [(float(bz[k]["models"]["best_match"]["orographic_rain_ratio"]) - 1.0) * 100.0 for k, _ in order_rev]
    cols = [gp.TERRACOTTA if v > 8.0 else (gp.MUTED if abs(v) <= 8.0 else gp.OCEAN) for v in devs]

    ax = fig.add_axes(rect, facecolor=gp.BG)
    ax.axvline(0.0, color=gp.INK, lw=0.8)
    ax.barh(y_pos, devs, height=0.58, color=cols, alpha=0.90)
    for yp, v, c in zip(y_pos, devs, cols):
        if v >= 0:
            ax.text(v + 2.2, yp, f"+{gp.fmt_es(v, 1)} %", va="center", ha="left",
                    fontfamily=gp._sans_family("bold"), fontsize=5.2, fontweight="bold", color=c)
        else:
            ax.text(v - 2.2, yp, f"{gp.fmt_es(v, 1)} %", va="center", ha="right",
                    fontfamily=gp._sans_family("bold"), fontsize=5.2, fontweight="bold", color=c)

    ax.set_yticks(y_pos)
    ax.set_yticklabels([lbl for _, lbl in order_rev], fontfamily=gp._sans_family(), fontsize=5.4, color=gp.INK)
    ax.set_xlim(-70.0, 62.0)
    ax.set_title(title, fontfamily=gp._serif_family(), fontsize=7.5, color=gp.INK, loc="left", pad=5)
    ax.set_xlabel("Desviación lluvia observada vs. rejilla (%)", fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED)
    ax.tick_params(labelsize=5.5, colors=gp.MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    return ax


def build_long_part1(
    gp,
    pp2,
    data: Dict[str, object],
    edition: str = "public",
    total_pages: int = 26,
) -> List[Figure]:
    """Build Pages 1–14 of the 26-page Boletaria scientific monograph."""
    gp.ACTIVE_EDITION = edition
    pages: List[Figure] = []

    report = data["report"]
    ablation = data["ablation"]
    m4 = report["metrics_in_4_zones"]
    mm = report["metrics_all_madrid_temporal"]
    ps = report["per_species"]
    bz_audit = data["aemet_audit"]["by_zone_all_1_7d"]

    # =========================================================================
    # PAGE 1 — SCIENTIFIC COVER, STRUCTURED ABSTRACT (2026), 4 KPIS & 4 PILLARS
    # =========================================================================
    fig, ax = gp.new_page()
    ax.text(
        0.068, 0.948,
        f"{gp.AUTHOR_OFFICIAL} · {gp.YEAR_OFFICIAL} · "
        + _pub_or_int(edition, "Informe técnico científico", "Monografía científica completa (NDA)"),
        fontfamily=gp._sans_family("bold"), fontsize=7.0, fontweight="bold", color=gp.TERRACOTTA, va="center",
    )
    ax.text(
        0.932, 0.948,
        _pub_or_int(
            edition,
            f"Edición pública ({total_pages} págs.) · IP protegida",
            f"CONFIDENCIAL NDA · Interna ({total_pages} págs.) · EPSG:25830",
        ),
        fontfamily=gp._sans_family("bold" if edition == "internal" else "normal"),
        fontweight="bold" if edition == "internal" else "normal",
        fontsize=6.85, color=gp.CRIMSON if edition == "internal" else gp.MUTED, ha="right", va="center",
    )
    ax.plot([0.068, 0.932], [0.936, 0.936], color=gp.INK, linewidth=1.1)
    ax.plot([0.068, 0.932], [0.931, 0.931], color=gp.BORDER, linewidth=0.5)

    wm_x_end, _ = gp.draw_wordmark(fig, ax, 0.068, 0.885, fontsize=34.0)
    ax.text(
        wm_x_end + 0.020, 0.890,
        "Boletáculo®, nuestro motor basado en IA · Boletaria Studio",
        fontfamily=gp._sans_family("bold"), fontsize=6.9, fontweight="bold", color=gp.MOSS, va="baseline",
    )

    y = 0.854
    y = _draw_wrapped(
        gp, ax, 0.068, y,
        "Boletáculo®, nuestro motor basado en IA: cartografía geoespacial 3D, meteorología de montaña, visión ibérica y aprendizaje federado",
        max_width=0.864, fontsize=12.6, color=gp.INK, family=gp._serif_family("bold"), weight="bold", linespacing=1.12,
    )
    y -= 0.002
    ax.text(
        0.068, y,
        f"{gp.AUTHOR_OFFICIAL} · {gp.YEAR_OFFICIAL} · 8 comarcas · 4 provincias · 2.762,34 km² (EPSG:25830 · 50/75 m)",
        fontfamily=gp._sans_family("bold"), fontsize=7.25, fontweight="bold", color=gp.SOFT, va="top",
    )
    y -= 0.0145
    kw_txt = _pub_or_int(
        edition,
        "Palabras clave: Boletáculo® · Boletaria Studio · cartografía 3D · Motor Meteorológico de Montaña · efecto Foehn · inversión térmica · Vision v2.0 · aprendizaje federado privado",
        "Palabras clave: Boletáculo® · Boletaria Studio · Quinn TWI · AEMET · AIFS/IFS · Foehn · inversión térmica · ConvNeXt Vision v2.0 · DP-FedAvg · Active Learning",
    )
    y = _draw_wrapped(
        gp, ax, 0.068, y, kw_txt,
        max_width=0.864, fontsize=6.35, color=gp.MUTED, is_sans=True, style="italic", linespacing=1.18,
    )
    y -= 0.006

    # Structured Abstract (exact font-measured spacing — ZERO inter-item collisions!)
    abs_items = [
        (
            "Dominio y reto:",
            "La fructificación ectomicorrícica de Boletus edulis, B. pinophilus, B. aereus y B. reticulatus en montaña "
            "mediterránea depende de microhábitats de ladera y pulsos termo-hídricos que las mallas meteorológicas "
            "convencionales suavizan (errores de lluvia de +37 % a -49 % y 85–96 % de heladas perdidas en valle), "
            "mientras las cajas negras entrenadas en muestra reducida memorizan corredores de acceso y fallan al generalizar.",
        ),
        (
            "Qué predice:",
            "Boletáculo® modela de forma separada y acoplada (I = H × F) el hábitat permanente del micelio (H, 50/75 m) "
            "y la probabilidad dinámica de brotación (F, lluvia real de sierra, humedad edáfica y choque térmico) sobre "
            "8 comarcas activas en 4 provincias (2.762,34 km² · 726.079 celdas), integrando 19 entidades legales de cotos y parques.",
        ),
        (
            "Fuentes y datos:",
            _pub_or_int(
                edition,
                "Consolida 13 fuentes oficiales y científicas: relieve 3D, inventario forestal interprovincial, teledetección "
                "de copas, litología, cartografía legal de cotos y parques, archivo histórico de 10 años en 8 estaciones oficiales "
                "de montaña (98,8 % cobertura real; 28.888/29.224 comarca-días), 169 citas científicas verificadas en 8 comarcas "
                "(panel LOYO de 16 años) y un corpus ibérico curado de 10.997 imágenes para Boletáculo® Vision v2.0.",
                "Consolida 13 fuentes oficiales: IGN MDT05/MDT02, IDEM/IDECyL MFE25-GESFOR, PNOA-LiDAR 2024, IGME 1:50.000, "
                "19 geovallas de cotos y Parques Nacionales, archivo AEMET de 10 años en 8 estaciones (98,8 %; 28.888/29.224 "
                "comarca-días), ERA5-Land, ensamblado AIFS+IFS, 169 citas GBIF en 8 comarcas (panel LOYO 16 años n = 91) y "
                "10.997 imágenes curadas iNaturalist (test ciego n = 1.640 + 120 anclas) para Boletáculo® Vision v2.0.",
            ),
        ),
        (
            "Metodología:",
            _pub_or_int(
                edition,
                "Prior físico con pertenencia suave C1, Ley de Liebig, hidrología multidireccional y sombras solares 3D; "
                "Motor Meteorológico de Montaña V3 (+10 días híbrido física+IA, efecto Foehn por viento e inversión nocturna); "
                "calibración LOYO sin fuga (16 años); aprendizaje bayesiano privado en dispositivo y federado privado; y "
                "Boletáculo® Vision v2.0 con red visual congelada, adaptador ligero de 1,6 MB y Safety Gate conservador.",
                "Prior físico con coseno C1, Liebig, Quinn MFD y ray-marching 3D; Motor Meteorológico V3 (+10 d híbrido "
                "AIFS+IFS por variable, Foehn direccional e inversión de heladas); calibración LOYO 16 años; Bayes privado "
                "SQLite (180 m) + DP-FedAvg (ε = 8); y Boletáculo® Vision v2.0 (ConvNeXt congelada + adaptador head-only "
                "de 1,6 MB, pérdida asimétrica 5×, Temperature Scaling y Safety Gate τ = 0,15 / 0,08).",
            ),
        ),
        (
            "Resultados 2026:",
            "En 8 comarcas (n = 169) logra 0,761 ROC-AUC global y 0,802 zero-shot en Castilla y León (+37,4 pts; 80,7 % "
            "Top-30 %). En LOYO 16 años reduce FN de 54,9 % a 22,0 % (anual 0,792; intraaño 0,627). El Motor V3 recorta "
            "el error P95 de 14,57 a 7,62 pts (n = 488; F1 0,743 -> 0,857) y a 6,37 pts / F1 0,917 en 2026 (n = 244), "
            "multiplicando 3,0–6,1× la detección de heladas. Vision v2.0 (n = 1.640) alcanza 85,73 % Top-1/Macro-F1, "
            "82,1 % en B. edulis (+22,3 pts), 0,0 % olvido (120 anclas) y 99,32–99,49 % rechazo de tóxicas; federado eleva el prior a 0,734.",
        ),
    ]
    abs_text_w = 0.916 - 0.194
    abs_gap = 0.0050
    # Choose exact font size so Abstract fits cleanly leaving ~0.31 for KPIs + 4-pillar table
    abs_fs, abs_ls = 6.35, 1.15
    for cand_fs, cand_ls in ((6.75, 1.16), (6.55, 1.15), (6.35, 1.14), (6.15, 1.13)):
        tot_h = sum(
            _measure_wrapped(gp, t, abs_text_w, fontsize=cand_fs, linespacing=cand_ls) + abs_gap
            for _, t in abs_items
        )
        if tot_h <= 0.352:
            abs_fs, abs_ls = cand_fs, cand_ls
            break
    abs_body_h = sum(
        _measure_wrapped(gp, t, abs_text_w, fontsize=abs_fs, linespacing=abs_ls) + abs_gap
        for _, t in abs_items
    )
    abs_h = 0.032 + abs_body_h + 0.005
    gp.draw_card(ax, 0.068, y - abs_h, 0.864, abs_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.85, radius=0.010)
    ax.text(0.086, y - 0.010, "Resumen estructurado (edición integral 2026)",
            fontfamily=gp._sans_family("bold"), fontsize=7.25, fontweight="bold", color=gp.TERRACOTTA, va="top")
    ax.plot([0.086, 0.914], [y - 0.024, y - 0.024], color=gp.RULE, lw=0.6)

    ay = y - 0.031
    for lbl, txt in abs_items:
        ax.text(0.086, ay, lbl, fontfamily=gp._sans_family("bold"), fontsize=6.75, fontweight="bold", color=gp.MOSS, va="top")
        ay = _draw_wrapped(gp, ax, 0.194, ay, txt, max_width=abs_text_w, fontsize=abs_fs, color=gp.SOFT, linespacing=abs_ls)
        ay -= abs_gap

    y -= (abs_h + 0.010)

    # 4 unified 2026 KPI pills
    kpi_h = 0.064
    kpi_w = 0.204
    kpi_gap = 0.016
    cover_kpis = [
        ("0,802", "CyL zero-shot (4 prov.)", "8 comarcas · 0,761 global (n = 169)", gp.MOSS),
        ("14,57 -> 7,62", "Motor Montaña V3 (P95)", "2026: 6,37 pts · F1 0,917 · 3–6× hel.", gp.OCEAN),
        ("85,7 % · 0 %", "Boletáculo® Vision v2.0", "10.997 imgs · 1,6 MB · 99,3–99,5 % tóx.", gp.CRIMSON),
        ("0,691 -> 0,734", "Federado y GPS privado", "GPS local 0,751 · 0 B GPS en nube", gp.TERRACOTTA),
    ]
    for ik, (kv, kl, ks, kc) in enumerate(cover_kpis):
        kx = 0.068 + ik * (kpi_w + kpi_gap)
        gp.draw_card(ax, kx, y - kpi_h, kpi_w, kpi_h, facecolor=gp.WARM, edgecolor=gp.BORDER, lw=0.75, radius=0.008)
        ax.add_patch(Rectangle((kx, y - 0.0055), kpi_w, 0.0055, facecolor=kc, edgecolor="none"))
        ax.text(kx + 0.011, y - 0.012, kv, fontfamily=gp._serif_family("bold"), fontsize=9.6, fontweight="bold", color=kc, va="top")
        kl_fs = gp._fit_fontsize(kl, kpi_w - 0.020, gp._sans_family("bold"), 6.0, weight="bold")
        ks_fs = gp._fit_fontsize(ks, kpi_w - 0.020, gp._sans_family(), 5.35)
        ax.text(kx + 0.011, y - 0.033, kl, fontfamily=gp._sans_family("bold"), fontsize=kl_fs, fontweight="bold", color=gp.INK, va="top")
        ax.text(kx + 0.011, y - 0.047, ks, fontfamily=gp._sans_family(), fontsize=ks_fs, color=gp.MUTED, va="top")
    y -= (kpi_h + 0.011)

    # 4-Pillar System Executive Table
    ax.text(
        0.068, y,
        "Tabla ejecutiva · Síntesis verificada de los cuatro pilares arquitectónicos de Boletáculo® (2026)",
        fontfamily=gp._sans_family("bold"), fontsize=6.9, fontweight="bold", color=gp.INK, va="top",
    )
    y -= 0.013
    tbl_bot = 0.070
    tbl_h = y - tbl_bot
    gp.draw_card(ax, 0.068, tbl_bot, 0.864, tbl_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)
    _draw_table_header(
        ax, y, 0.022,
        [
            (0.078, "Pilar del sistema", "left"),
            (0.278, "Escala y evidencia verificada", "left"),
            (0.558, "Resultado principal auditado", "left"),
            (0.768, "Garantía operativa", "left"),
        ],
        gp, fs=5.95,
    )

    pillars = [
        (
            "I. Cartografía 3D y cotos",
            "8 comarcas · 4 provincias · 2.762,34 km²\n726.079 celdas (50/75 m) · n = 169 citas",
            "0,761 global · 0,802 CyL zero-shot\n+37,4 pts lift · 80,7 % en Top-30 %",
            "19 entidades legales activas\nGeovalla determinista cotos/PN",
            gp.MOSS,
        ),
        (
            "II. Motor Montaña V3 (+10 d)",
            "8 estaciones sierra (98,8 % en 10 años)\n7.112 pares · 600 + 488 + 244 mapas",
            "P95: 14,57 -> 7,62 pts (F1 0,857)\n2026: 6,37 pts · F1 0,917 · Rec 94,3 %",
            "Foehn por viento · heladas 3–6×\nAuto-auditoría viva +1..+14 d",
            gp.OCEAN,
        ),
        (
            "III. Bayes GPS y Federado",
            "LOYO 16 años Madrid (n = 91 · 0,792 an.)\n50 cortes MC disjuntos · 7 señales escudo",
            "FN baja 54,9 % -> 22,0 % (LOYO)\nGPS local 0,751 · Federado 0,734",
            "0 bytes GPS en servidor\nBrecha sobreajuste -0,001",
            gp.TERRACOTTA,
        ),
        (
            "IV. Boletáculo® Vision v2.0",
            "10.997 imágenes ibéricas (11 clases)\nTest ciego n = 1.640 · 120 anclas control",
            "85,73 % Top-1 / Macro-F1 global\nB. edulis 82,1 % (+22,3 pts vs v1.0)",
            "Adaptador 1,6 MB · 0,0 % olvido\nSafety Gate 99,32–99,49 % tóx.",
            gp.CRIMSON,
        ),
    ]
    avail_rows_h = tbl_h - 0.024
    row_step_p = avail_rows_h / 4.0
    ry = y - 0.022 - row_step_p * 0.5
    for idx_p, (p_name, p_scale, p_res, p_guar, p_col) in enumerate(pillars):
        if idx_p > 0:
            ax.plot([0.076, 0.924], [ry + row_step_p * 0.5, ry + row_step_p * 0.5], color="#EFECE3", lw=0.55)
        if idx_p % 2 == 1:
            ax.add_patch(Rectangle((0.070, ry - row_step_p * 0.46), 0.860, row_step_p * 0.92,
                                   facecolor=gp.WARM, edgecolor="none", alpha=0.45))
        ax.add_patch(Rectangle((0.070, ry - row_step_p * 0.36), 0.0045, row_step_p * 0.72, facecolor=p_col, edgecolor="none"))
        ax.text(0.082, ry, p_name, fontfamily=gp._sans_family("bold"), fontsize=6.35, fontweight="bold", color=p_col, va="center")
        ax.text(0.278, ry, p_scale, fontfamily=gp._sans_family(), fontsize=5.95, color=gp.SOFT, va="center", linespacing=1.22)
        ax.text(0.558, ry, p_res, fontfamily=gp._sans_family("bold"), fontsize=5.95, fontweight="bold", color=gp.INK, va="center", linespacing=1.22)
        ax.text(0.768, ry, p_guar, fontfamily=gp._sans_family(), fontsize=5.85, color=gp.MUTED, va="center", linespacing=1.22)
        ry -= row_step_p

    ax.plot([0.068, 0.932], [0.056, 0.056], color=gp.RULE, linewidth=0.6)
    ax.text(0.068, 0.043, f"{gp.AUTHOR_OFFICIAL} · {gp.YEAR_OFFICIAL}", fontfamily=gp._sans_family(), fontsize=6.9, color=gp.MUTED, va="center")
    if edition == "public":
        ax.text(0.50, 0.043, "Edición pública divulgativa · IP protegida", fontfamily=gp._sans_family(), fontsize=6.2, color=gp.MUTED, ha="center", va="center")
    ax.text(0.932, 0.043, f"Página 1 de {total_pages}", fontfamily=gp._sans_family("bold"), fontsize=7.0, fontweight="bold", color=gp.SOFT, ha="right", va="center")
    pages.append(fig)

    # =========================================================================
    # PAGE 2 — SEC. 1: SCIENTIFIC FRAMING, 3 TARGET LEVELS & 4-PART ROADMAP
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 2, total_pages, "1. Introducción y mapa estructural")
    y = gp.draw_section_head(
        ax, 0.916, "1",
        "Introducción científica y mapa estructural del informe",
        "Por qué la ecología micológica en montaña exige modelización híbrida informada por física",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "El problema epistémico: señal biológica oculta, relieve abrupto y muestra escasa",
        "A diferencia de un cultivo agrícola observable desde satélite, el micelio ectomicorrícico permanece enterrado "
        "bajo el mantillo en simbiosis obligada con árboles concretos y solo fructifica cuando convergen precipitación "
        "previa, retención hídrica del suelo y enfriamiento sin helada letal. Esta realidad impone tres obstáculos que "
        "invalidan los clasificadores convencionales de caja negra en montaña ibérica: (1) sesgo de observador —las "
        "citas ciudadanas se concentran cerca de puertos y pistas, haciendo que modelos no restringidos memoricen "
        "accesos en lugar de biología—; (2) no estacionariedad climática —los modelos globales suavizan sierras de "
        "2.000 m, invirtiendo el signo real de la lluvia entre barlovento y sotavento y ocultando heladas de valle—; "
        "y (3) ausencia de ceros verdaderos en registros históricos. Boletáculo® resuelve los tres retos imponiendo "
        "una arquitectura física interpretable que calibra pocos parámetros causales, ancla observaciones reales en "
        "sierra y separa estrictamente potencial biológico, presión humana y regulación legal del monte.",
        accent=gp.MOSS, fontsize=6.95, linespacing=1.18,
    )

    y = gp.draw_subhead(ax, 0.068, y, "1.1 Variable objetivo declarada: tres niveles acoplados y geovalla normativa", color=gp.TERRACOTTA)
    obj_cards = [
        (
            "(a) Hábitat espacial permanente — H(x, y)",
            gp.MOSS,
            "Determina dónde puede sostenerse el micelio a escala de 50 m (Madrid) y 75 m (Castilla y León) combinando "
            "siete variables estructurales: especie arbórea huésped, altitud, cobertura de copas, acidez litológica, "
            "humedad topográfica acumulada, pendiente y exposición solar 3D. Responde a: ¿es este rodal biológicamente viable?",
        ),
        (
            "(b) Dinámica meteorológica y Motor de Montaña — F(x, y, t)",
            gp.OCEAN,
            "Estima cuándo se dispara la fructificación acoplando 10 años de archivo en 8 estaciones oficiales de sierra, "
            "memoria reciente observada (-29 a 0 días) y proyección +10 días corregida por efecto Foehn direccional e "
            "inversión térmica nocturna de valles, traducidos a humedad edáfica, lluvia efectiva y choque térmico por ladera.",
        ),
        (
            "(c) Índice acoplado I(x, y, t) = H × F + geovalla legal de cotos y presión humana",
            gp.TERRACOTTA,
            "Combina multiplicativamente dónde y cuándo coinciden bosque apto y estímulo climático (un pinar en sequía o "
            "una borrasca sobre roca desnuda caen a cero). Sobre I se superponen dos capas operativas: la geovalla legal "
            "de 19 entidades (Parques Nacionales, reservas prohibidas y cotos regulados) y el factor de afluencia (Sec. 16), "
            "que distingue fructificación ambiental de probabilidad real de hallazgo frente a presión de fin de semana.",
        ),
    ]
    for ot, ocol, ob in obj_cards:
        bh = 0.024 + _measure_wrapped(gp, ob, 0.822, fontsize=6.95, linespacing=1.18) + 0.008
        gp.draw_card(ax, 0.068, y - bh, 0.864, bh, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)
        ax.add_patch(Rectangle((0.068, y - bh), 0.007, bh, facecolor=ocol, edgecolor="none"))
        ax.text(0.088, y - 0.008, ot, fontfamily=gp._sans_family("bold"), fontsize=7.0, fontweight="bold", color=ocol, va="top")
        _draw_wrapped(gp, ax, 0.088, y - 0.024, ob, max_width=0.822, fontsize=6.95, color=gp.SOFT, linespacing=1.18)
        y -= (bh + 0.007)

    # Exact 4-Part Roadmap Box covering ALL 19 sections accurately
    rm_top = y - 0.002
    rm_bot = 0.070
    rm_h = rm_top - rm_bot
    gp.draw_card(ax, 0.068, rm_bot, 0.864, rm_h, facecolor=gp.WARM, edgecolor=gp.MOSS, lw=0.85, radius=0.009)
    ax.text(
        0.086, rm_top - 0.010,
        "1.2 Mapa estructural del documento: cuatro partes y diecinueve secciones (págs. 1–26)",
        fontfamily=gp._sans_family("bold"), fontsize=7.1, fontweight="bold", color=gp.MOSS, va="top",
    )
    ax.plot([0.086, 0.914], [rm_top - 0.024, rm_top - 0.024], color=gp.RULE, lw=0.6)

    parts = [
        (
            "Parte I\nSecs. 1–4\nPágs. 2–7",
            gp.MOSS,
            "Fundamentos, dominio de 8 comarcas y arquitectura física + bayesiana",
            "Catálogo de 13 fuentes oficiales (Sec. 2.1), despliegue territorial en 4 provincias y fenología causal (Sec. 2.2), "
            "ingeniería métrica/hidrológica y preprocesado orográfico (Sec. 3), y formulación de H_est, F_din y Bayes privado (Secs. 4.1–4.2).",
        ),
        (
            "Parte II\nSecs. 5–11\nPágs. 8–14",
            gp.OCEAN,
            "Protocolo multieje, ablaciones, auditoría de 8 estaciones y benchmark",
            "Matriz de validación sin fuga y reconciliación de muestras (Sec. 5), resultados base y nichos térmicos (Sec. 6), "
            "ablaciones LOO espacial y climática (Secs. 7–8), auditoría orográfica en 8 estaciones (Sec. 9), mejora LOYO/GPS (Sec. 10) y benchmark frente a 7 modelos (Sec. 11).",
        ),
        (
            "Parte III\nSecs. 12–13\nPágs. 15–18",
            gp.TERRACOTTA,
            "Motor Meteorológico de Montaña V3 (3 págs.) y validación zero-shot",
            "Arquitectura +10 d y archivo 10 años, impacto en n = 600 y n = 488 mapas, efecto Foehn direccional, inversión "
            "térmica en 2026 fuera de muestra y auto-auditoría viva (Sec. 12); validación multicomarca zero-shot en 8 comarcas (Sec. 13).",
        ),
        (
            "Parte IV\nSecs. 14–19\nPágs. 19–26",
            gp.CRIMSON,
            "Privacidad federada, Vision v2.0 (3 págs.), campo, incertidumbre y cierre",
            "Aprendizaje federado privado (Sec. 14), Boletáculo® Vision v2.0 en 10.997 fotos y 1,6 MB sin olvido (Sec. 15), "
            "realidad de campo, afluencia, escudo anticorrupción y GNSS (Sec. 16), incertidumbre operativa y aprendizaje activo (Sec. 17), evolución verificada (Sec. 18) y bibliografía (Sec. 19).",
        ),
    ]
    p_area_h = rm_h - 0.030
    p_step = p_area_h / 4.0
    py = rm_top - 0.029
    for ptag, pcol, phead, pdesc in parts:
        box_b = py - p_step + 0.005
        box_h = p_step - 0.007
        gp.draw_card(ax, 0.084, box_b, 0.118, box_h, facecolor=pcol, edgecolor="none", lw=0.0, radius=0.006)
        ax.text(0.143, box_b + box_h * 0.5, ptag, fontfamily=gp._sans_family("bold"), fontsize=5.75, fontweight="bold",
                color=gp.BG, ha="center", va="center", linespacing=1.16)
        ax.text(0.214, py - 0.003, phead, fontfamily=gp._sans_family("bold"), fontsize=6.55, fontweight="bold", color=pcol, va="top")
        _draw_wrapped(gp, ax, 0.214, py - 0.017, pdesc, max_width=0.700, fontsize=6.25, color=gp.SOFT, is_sans=True, linespacing=1.15)
        py -= p_step

    pages.append(fig)

    # =========================================================================
    # PAGE 3 — SEC. 2.1: INTEGRATED OFFICIAL DATA SOURCES & GOVERNANCE
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 3, total_pages, "2.1 Fuentes oficiales y trazabilidad")
    y = gp.draw_section_head(
        ax, 0.916, "2.1",
        "Fuentes oficiales integradas y trazabilidad cartográfica",
        "Inventario auditable de las 13 capas públicas, meteorológicas y científicas en Boletáculo®",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "Trazabilidad primaria, armonización interprovincial y cuarentena de validación",
        "La validez científica de un modelo ecológico depende directamente de la procedencia, vigencia y resolución "
        "de sus capas de entrada. Boletáculo® integra exclusivamente cartografía institucional, redes de observación "
        "meteorológica de montaña y colecciones científicas auditables, armonizadas sobre el marco geodésico oficial "
        "ETRS89 UTM 30N (EPSG:25830). La Tabla 1 documenta las 13 capas del sistema agrupadas en tres bloques "
        "funcionales: cinco capas estructurales y normativas (anatomía del bosque y cotos), tres capas climáticas "
        "(archivo histórico de 10 años, observación reciente y previsión de montaña), dos colecciones biológicas "
        "independientes (validación micológica y visión computacional) y tres fuentes de frontera para v1.x.",
        accent=gp.OCEAN, fontsize=7.05, linespacing=1.19,
    )

    ax.text(
        0.068, y,
        "Tabla 1 · Catálogo integrado de las 13 fuentes cartográficas, meteorológicas, normativas y biológicas",
        fontfamily=gp._sans_family("bold"), fontsize=6.95, fontweight="bold", color=gp.INK, va="top",
    )
    y -= 0.014
    y = gp.draw_official_sources_table(ax, y, compact=False) - 0.012

    gov_bot = 0.070
    gov_h = y - gov_bot
    gp.draw_card(ax, 0.068, gov_bot, 0.864, gov_h, facecolor=gp.WARM, edgecolor=gp.MOSS, lw=0.85, radius=0.009)
    ax.text(
        0.086, y - 0.010,
        "Gobernanza de datos, licencias públicas y política de no contaminación",
        fontfamily=gp._sans_family("bold"), fontsize=7.05, fontweight="bold", color=gp.MOSS, va="top",
    )
    ax.plot([0.086, 0.914], [y - 0.025, y - 0.025], color=gp.RULE, lw=0.6)
    gov_txt = _pub_or_int(
        edition,
        "• Licencias abiertas y versionado reproducible: toda la base topográfica, forestal, litológica y de observación "
        "procede de infraestructuras públicas reutilizables (CC-BY 4.0 / normativa de datos abiertos), almacenadas en "
        "instantáneas inmutables por comarca para garantizar auditorías repetibles.\n"
        "• Separación estricta entre entradas y validación: las 169 citas micológicas verificadas en 8 comarcas (y el "
        "panel longitudinal de 16 años) nunca se emplean para dibujar polígonos espaciales ni memorizar coordenadas; "
        "quedan en cuarentena exclusiva para evaluación fuera de muestra (LOYO y transferencia zero-shot).\n"
        "• Continuidad climática y anclaje en sierra: el archivo de 10 años en 8 estaciones oficiales de montaña "
        "(98,8 % de cobertura real) ancla la lluvia y el frío observados, mientras el reanálisis continuo completa la "
        "temperatura edáfica base y el Motor de Montaña proyecta +10 días corrigiendo Foehn e inversión nocturna.\n"
        "• Integridad normativa en el visor: las 19 entidades legales integradas (Parques Nacionales, reservas "
        "prohibidas y cotos micológicos regulados) operan como geovalla explícita vinculada a los permisos oficiales.",
        "• Licencias abiertas y versionado reproducible: IGN (MDT05/MDT02, PNOA-LiDAR), IDEM/IDECyL (MFE25-GESFOR), "
        "IGME-CSIC y AEMET OpenData operan bajo licencias abiertas CC-BY 4.0 / RISP, congelados en instantáneas "
        "versionadas por comarca para asegurar reproducibilidad completa de cada experimento.\n"
        "• Separación estricta entre entradas y validación: los registros GBIF (169 citas en 8 comarcas; 91 en panel "
        "LOYO Madrid 2011–2026) jamás entrenan reglas espaciales ni coordenadas fijas; se reservan íntegramente para "
        "auditoría temporal LOYO y prueba geográfica zero-shot en Castilla y León.\n"
        "• Complementariedad estación–modelo: 8 estaciones AEMET (98,8 % cobertura 2016–2025) anclan lluvia y mínimas "
        "reales (-29..0 d), ERA5-Land suministra temperatura edáfica continua y el ensamblado AIFS+IFS (+Foehn/inversión) "
        "extiende el horizonte a +10 días; en v1.x se incorporarán SAIH, SIAR, Sentinel-2 y parcelas Cesefor/Micocyl.\n"
        "• Integridad legal determinista: 19 entidades normativas activas (PNSG, Hayedo de Montejo, PMSO-50.001, "
        "Coto Urbión, Valsaín/Segovia y Acotados de Ávila) señalizan prohibiciones y permisos oficiales en el mapa.",
    )
    _fit_wrapped_in_box(
        gp, ax, 0.086, y - 0.031, 0.828, gov_h - 0.038, gov_txt,
        candidates=((6.95, 1.18), (6.70, 1.16), (6.45, 1.14), (6.15, 1.12)),
        color=gp.SOFT, para_gap=0.0055,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 4 — SEC. 2.2: 8 COMARCAS IN 4 PROVINCES (TABLE 2) & CAUSAL PHENOLOGY
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 4, total_pages, "2.2 Dominio de 8 comarcas y fenología")
    y = gp.draw_section_head(
        ax, 0.916, "2.2",
        "Dominio de estudio: ocho comarcas en cuatro provincias y fenología",
        "2.762,34 km² (726.079 celdas) entre 435 m y 2.324 m con contraste ecológico, climático y normativo",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "Un laboratorio multicomarca diseñado para evaluar transferencia ecológica real",
        "En lugar de restringir la validación a una sola sierra, el despliegue 2026 abarca ocho comarcas activas en "
        "cuatro provincias (Madrid, Soria, Segovia y Ávila): cuatro dominios piloto de calibración en el Sistema Central "
        "madrileño (1.057,5 km² a 50 m) y cuatro grandes comarcas micológicas de Castilla y León (1.704,9 km² a 75 m) "
        "reservadas como prueba geográfica zero-shot. El gradiente cubre casi 1.900 m de desnivel, pinares silvestres "
        "ibéricos, robledales, hayedos, castañares y jarales, respaldado por un archivo de 10 años en 8 estaciones.",
        accent=gp.MOSS, fontsize=6.95, linespacing=1.18,
    )

    ax.text(
        0.068, y,
        "Tabla 2 · Inventario operativo de las 8 comarcas activas en 4 provincias (EPSG:25830 · cobertura 2016–2025)",
        fontfamily=gp._sans_family("bold"), fontsize=6.8, fontweight="bold", color=gp.INK, va="top",
    )
    y -= 0.013

    t2_top = y
    t2_row_step = 0.0200
    t2_h = 0.023 + 9 * t2_row_step + 0.005
    gp.draw_card(ax, 0.068, t2_top - t2_h, 0.864, t2_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)
    _draw_table_header(
        ax, t2_top, 0.023,
        [
            (0.076, "Comarca activa", "left"),
            (0.228, "Prov.", "left"),
            (0.283, "Res.", "left"),
            (0.330, "km² (celdas)", "left"),
            (0.452, "Estación ref. (cota · cob. 10a)", "left"),
            (0.730, "Régimen legal / coto", "left"),
            (0.924, "Citas", "right"),
        ],
        gp, fs=5.65,
    )

    comarcas_rows = [
        ("Lozoya–Morcuera", "Madrid", "50 m", "314,2 (125.664)",
         _pub_or_int(edition, "Rascafría (1.159 m) · 99,0 %", "Rascafría 1.159 m [3104Y] · 99,0 %"),
         "Cotos mun. + PNSG", "49", False),
        ("Alto Guadarrama", "Madrid", "50 m", "152,0 (60.786)",
         _pub_or_int(edition, "Pto. Navacerrada (1.894 m) · 100 %", "Navacerrada 1.894 m [2462] · 100 %"),
         "PNSG restringido", "21", False),
        ("Sierra del Rincón", "Madrid", "50 m", "262,7 (105.090)",
         _pub_or_int(edition, "Buitrago (998 m) · 92,1 %", "Buitrago 998 m [3110C] · 92,1 %"),
         "Hayedo prohib. + libre", "40", False),
        ("Sierra Oeste", "Madrid", "50 m", "328,6 (131.455)",
         _pub_or_int(edition, "Robledo (770 m) · 100 %", "Robledo 770 m [3338] · 100 %"),
         "Monte abierto / fincas", "2*", False),
        ("Pinar Grande", "Soria", "75 m", "416,4 (74.018)",
         _pub_or_int(edition, "Soria (1.082 m) · 100 %", "Soria 1.082 m [2030] · 100 %"),
         "PMSO-50.001 (~170k ha)", "19", False),
        ("Pinares de Urbión", "Soria", "75 m", "402,8 (71.610)",
         _pub_or_int(edition, "Vinuesa (1.218 m) · 99,6 %", "Vinuesa 1.218 m [2005Y] · 99,6 %"),
         "Coto Urbión (>24k ha)", "16", False),
        ("Montes de Segovia", "Segovia", "75 m", "346,8 (61.661)",
         _pub_or_int(edition, "Segovia (1.005 m) · 100 %", "Segovia 1.005 m [2465] · 100 %"),
         "Valsaín + Acotado SG", "17", False),
        ("Gredos–El Tiemblo", "Ávila", "75 m", "538,9 (95.795)",
         _pub_or_int(edition, "Ávila (1.130 m) · 100 %", "Ávila 1.130 m [2444] · 100 %"),
         "Acotados AV / Tiemblo", "5", False),
        ("TOTAL 8 COMARCAS", "4 prov.", "50/75 m", "2.762,3 (726.079)",
         "Archivo 2016–2025: 98,8 % (28.888/29.224)",
         "19 entidades legales", "169", True),
    ]
    ry = t2_top - 0.034
    for idx_z, (zn, zp, zres, zarea, zst, zleg, zcnt, is_tot) in enumerate(comarcas_rows):
        if is_tot:
            ax.plot([0.072, 0.928], [ry + t2_row_step * 0.50, ry + t2_row_step * 0.50], color=gp.BORDER, lw=0.85)
            ax.add_patch(Rectangle((0.070, ry - t2_row_step * 0.44), 0.860, t2_row_step * 0.90,
                                   facecolor=gp.WARM, edgecolor="none", alpha=0.88))
        elif idx_z > 0:
            ax.plot([0.076, 0.924], [ry + t2_row_step * 0.50, ry + t2_row_step * 0.50], color="#EFECE3", lw=0.45)
        is_cyl = zp in ("Soria", "Segovia", "Ávila")
        wt = "bold" if is_tot else "normal"
        col_z = gp.TERRACOTTA if is_cyl else gp.MOSS
        ax.text(0.076, ry, zn, fontfamily=gp._sans_family("bold"), fontsize=5.8, fontweight="bold",
                color=gp.INK if not is_tot else gp.MOSS, va="center")
        ax.text(0.228, ry, zp, fontfamily=gp._sans_family("bold" if is_tot else "normal"), fontsize=5.6,
                fontweight="bold" if is_tot else "normal", color=col_z if not is_tot else gp.INK, va="center")
        ax.text(0.283, ry, zres, fontfamily=gp._sans_family(wt), fontsize=5.5, fontweight=wt, color=gp.OCEAN, va="center")
        ax.text(0.330, ry, zarea, fontfamily=gp._sans_family(wt), fontsize=5.5, fontweight=wt, color=gp.SOFT, va="center")
        ax.text(0.452, ry, zst, fontfamily=gp._sans_family(wt), fontsize=5.4, fontweight=wt,
                color=gp.INK if is_tot else gp.MUTED, va="center")
        ax.text(0.730, ry, zleg, fontfamily=gp._sans_family(wt), fontsize=5.4, fontweight=wt, color=gp.SOFT, va="center")
        ax.text(0.924, ry, zcnt, fontfamily=gp._sans_family("bold"), fontsize=5.7, fontweight="bold",
                color=col_z if not is_tot else gp.TERRACOTTA, va="center", ha="right")
        ry -= t2_row_step

    y = t2_top - t2_h - 0.009

    # Fig. 1 Card (DEM + Causal Phenology)
    fig1_bot = 0.194
    fig1_h = y - fig1_bot
    gp.draw_card(ax, 0.068, fig1_bot, 0.864, fig1_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    ax.text(
        0.086, y - 0.010,
        "Figura 1 · Relieve digital de Lozoya–Morcuera y fenología mensual con doble pulso térmico",
        fontfamily=gp._sans_family("bold"), fontsize=6.85, fontweight="bold", color=gp.MOSS, va="top",
    )
    dem_title = _pub_or_int(edition, "A. Relieve 50 m — Lozoya y Morcuera", "A. Relieve IGN MDT05 — Lozoya y Morcuera")
    plot_h1 = max(0.178, fig1_h - 0.114)
    plot_y1 = fig1_bot + 0.076
    gp.plot_lozoya_dem(fig, [0.110, plot_y1, 0.408, plot_h1], data, title=dem_title)
    pp2.plot_gbif_phenology_causal(
        fig, [0.588, plot_y1, 0.318, plot_h1], gp, data,
        title="B. Fenología mensual y doble pulso térmico",
    )
    _draw_wrapped(
        gp, ax, 0.086, fig1_bot + 0.043,
        "Figura 1. (A) Relieve topográfico (920–2.129 m, curvas cada 200 m) en Lozoya–Morcuera con citas verificadas "
        "por especie. (B) Distribución mensual en Madrid (n = 182 citas deduplicadas): pulso estival termófilo "
        "(mayo–julio) frente al máximo otoñal principal (octubre–noviembre) tras el enfriamiento atlántico (* n = 2 en Sierra Oeste).",
        max_width=0.828, fontsize=6.55, color=gp.MUTED, is_sans=True, linespacing=1.18,
    )

    # Bottom Biological & Operational Interpretation Card
    bio_top = fig1_bot - 0.008
    bio_bot = 0.070
    bio_h = bio_top - bio_bot
    gp.draw_card(ax, 0.068, bio_bot, 0.864, bio_h, facecolor=gp.WARM, edgecolor=gp.TERRACOTTA, lw=0.8, radius=0.009)
    ax.text(0.086, bio_top - 0.009, "Interpretación biológica y operativa del doble pulso fenológico",
            fontfamily=gp._sans_family("bold"), fontsize=6.9, fontweight="bold", color=gp.TERRACOTTA, va="top")
    bio_txt = (
        "La bimodalidad de la Figura 1B no es ruido muestral, sino dos estrategias ecofisiológicas opuestas. Entre mayo "
        "y julio las tormentas convectivas activan especies termófilas (B. reticulatus y B. aereus) en robledales y "
        "castañares de media ladera (800–1.300 m) con suelos templados. En octubre–noviembre, las borrascas atlánticas "
        "seguidas de un descenso térmico (8–22 días) disparan la gran oleada de B. edulis y B. pinophilus: la brotación "
        "arranca en pinares altos (1.600–1.900 m) y migra progresivamente hacia cotas medias conforme llegan las primeras "
        "heladas en cumbre, obligando al motor predictivo a resolver simultáneamente cota, orientación y helada nocturna."
    )
    _fit_wrapped_in_box(
        gp, ax, 0.086, bio_top - 0.024, 0.828, bio_h - 0.030, bio_txt,
        candidates=((6.95, 1.18), (6.70, 1.16), (6.45, 1.14), (6.15, 1.12)),
        color=gp.SOFT,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 5 — SEC. 3: DATA ENGINEERING & PREPROCESSING (THE PHYSICAL "WHY")
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 5, total_pages, "3. Ingeniería y preprocesamiento de datos")
    y = gp.draw_section_head(
        ax, 0.916, "3",
        "Ingeniería y preprocesamiento de datos: el «porqué» físico",
        "Cuatro operaciones deterministas que eliminan sesgos geométricos, hidrológicos y orográficos ocultos",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "Por qué el preprocesamiento decide el techo real de precisión del modelo",
        "En modelización geoespacial aplicada a montaña, los errores más graves rara vez proceden de la ecuación "
        "final: suelen filtrarse antes al trabajar en coordenadas geográficas distorsionadas, al calcular escorrentía "
        "sobre modelos digitales con depresiones ruidosas o al inyectar datos meteorológicos de malla gruesa sin "
        "corregir desnivel, inversión de valles ni efecto Foehn. Esta sección fija las cuatro transformaciones "
        "deterministas ejecutadas sobre las 726.079 celdas antes de evaluar Boletáculo®.",
        accent=gp.OCEAN, fontsize=7.0, linespacing=1.18,
    )

    sec3_blocks = [
        (
            "3.1 Proyección métrica ETRS89 UTM 30N (EPSG:25830 · 50/75 m) y remuestreo dual",
            "Operar directamente en grados WGS84 introduce una distorsión geométrica del 24 % a 40,8° N (un grado de "
            "longitud mide ~84,3 km frente a ~111,1 km en latitud), sesgando pendientes, trazado de sombras solares y "
            "núcleos espaciales. Reproyectar todas las capas a EPSG:25830 garantiza celdas cuadradas exactas (50 m en "
            "Madrid; 75 m en las cuatro extensas comarcas de Castilla y León). Las variables continuas (elevación y "
            "espesura del dosel) se agregan mediante promedio, mientras las capas discretas (hospedador arbóreo y límites "
            "legales de cotos) emplean moda o vecino más cercano para jamás fabricar clases intermedias inexistentes.",
        ),
        (
            "3.2 Relleno hidrológico determinista: Priority-Flood (Barnes et al., 2014)",
            "Para evitar que micro-depresiones artificiales del relieve bloqueen el drenaje superficial, Priority-Flood "
            "siembra el borde del ráster en un montículo mínimo y eleva cada sumidero interior a z + ε (10^-4 m), "
            "asegurando salida monotónica hacia el perímetro antes de computar la humedad topográfica multidireccional.",
        ),
        (
            "3.3 Armonización forestal multiprovincial, 19 geovallas de cotos y deduplicación biológica",
            _pub_or_int(
                edition,
                "Los inventarios forestales autonómicos (Madrid y Castilla y León) difieren en taxonomía y geometría; "
                "normalizamos todas las masas arboladas a siete clases funcionales ectomicorrícicas (pino silvestre, "
                "roble melojo, castaño, haya, encina, jara pringosa y pastizal), combinadas con espesura de copas, "
                "litología y 19 entidades normativas de parques y cotos. Los registros micológicos científicos se filtran "
                "(incertidumbre <= 2 km) y deduplican por (especie, ~100 m, fecha) para impedir que varias fotografías del "
                "mismo corro inflen artificialmente el ROC-AUC.",
                "Los inventarios WFS de Madrid (IDEM MFE25-IFN4) y Castilla y León (IDECyL MFE25-GESFOR) se armonizan "
                "a siete clases funcionales ectomicorrícicas (P. sylvestris, Q. pyrenaica, C. sativa, F. sylvatica, "
                "Q. ilex, C. ladanifer y pastizal) junto con PNOA-LiDAR FCC, IGME 1:50.000 y 19 entidades legales de "
                "cotos/Parques Nacionales. Las citas GBIF (incertidumbre <= 2 km) se deduplican por (especie, round(lat,3), "
                "round(lon,3), fecha) (~100 m × día) evitando sobreconteo del mismo corro.",
            ),
        ),
        (
            "3.4 Anclaje en 8 estaciones de montaña (98,8 % en 10 años), inversión nocturna y preprocesado Foehn",
            _pub_or_int(
                edition,
                "Anclar el modelo a las 8 estaciones oficiales de sierra (28.888/29.224 comarca-días en 2016–2025) exige "
                "tres correcciones físicas previas: (1) igualar la cota del reanálisis a la elevación real de la estación "
                "mediante gradiente adiabático estándar para no duplicar el enfriamiento en cumbre; (2) corregir el sesgo "
                "cálido nocturno por inversión térmica en fondos de valle (+2,0 a +3,8 °C, causante del 85–96 % de heladas "
                "perdidas); y (3) ajustar la lluvia según la dirección sinóptica del viento para capturar el contraste "
                "entre barlovento húmedo (flujo atlántico SO/O) y sombra pluviométrica Foehn (flujo norte).",
                "Anclar el motor a las 8 estaciones AEMET (28.888/29.224 comarca-días en 2016–2025; 98,8 %) requiere tres "
                "correcciones físicas previas: (1) normalizar ERA5-Land a z_est mediante gradiente adiabático estándar "
                "(-6,5 °C/km) antes de transferir anomalías térmicas al suelo; (2) corregir el sesgo cálido nocturno "
                "por inversión radiativa en valles (+2,0 a +3,8 °C, que ocultaba el 85–96 % de heladas <= 0 °C); y "
                "(3) aplicar escalado direccional Foehn según régimen de viento (SO/O barlovento vs. NO/N/NE sotavento).",
            ),
        ),
    ]
    for title_b, body_b in sec3_blocks:
        y = gp.draw_subhead(ax, 0.068, y, title_b, color=gp.MOSS)
        y = _draw_wrapped(gp, ax, 0.068, y, body_b, max_width=0.864, fontsize=6.95, color=gp.SOFT, linespacing=1.18)
        y -= 0.0085

    eq_bot = 0.072
    eq_h = min(0.154, y - eq_bot)
    if edition == "public":
        gp._draw_nda_formula_placeholder(
            ax, y, eq_h,
            "Fusión altimétrica, inversión nocturna de valle y preprocesado Foehn (arquitectura propietaria)",
            "El preprocesador climático acopla las series observadas en las 8 estaciones oficiales de montaña con campos "
            "continuos de temperatura edáfica normalizados a la cota real mediante corrección adiabática, incorporando "
            "además un ajuste por inversión térmica nocturna en valles y escalado pluviométrico condicionado al régimen "
            "de viento para corregir la sombra orográfica (Foehn) antes de calcular la dinámica micológica.",
            border_color=gp.OCEAN,
        )
    else:
        gp.draw_card(ax, 0.068, y - eq_h, 0.864, eq_h, facecolor=gp.WARM, edgecolor=gp.OCEAN, lw=0.85, radius=0.010)
        ax.text(0.086, y - 0.010, "Ecuaciones de fusión altimétrica AEMET–ERA5, inversión térmica y Foehn (preprocesado V3)",
                fontfamily=gp._sans_family("bold"), fontsize=6.7, fontweight="bold", color=gp.OCEAN, va="top")
        ax.text(
            0.50, y - 0.038,
            r"$\Delta T_{\mathrm{lapse}} = -0.0065\,(z_{\mathrm{est}} - z_{\mathrm{ref}}),\qquad "
            r"T_{\mathrm{suelo}}(t) = T_{\mathrm{suelo,ERA5}}(t) + \Delta T_{\mathrm{lapse}} + 0.60\,\left[T_{\mathrm{AEMET}}(t) - (T_{2\mathrm{m,ERA5}}(t)+\Delta T_{\mathrm{lapse}})\right]$",
            fontsize=7.75, color=gp.INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.078,
            r"$P_{\mathrm{cor}}(t) = k_{\mathrm{Foehn}}(z,\,\theta_t)\,P_{\mathrm{raw}}(t),\qquad "
            r"T_{\min,\mathrm{cor}}(t) = T_{\min,\mathrm{raw}}(t) + \Delta T_{\mathrm{inv}}(z,\,\mathrm{cielo}_t,\,V_t)$",
            fontsize=8.25, color=gp.TERRACOTTA, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.114,
            "Archivo histórico 2016–2025: 98,8 % cobertura real (28.888/29.224 comarca-días en 8 estaciones AEMET).",
            fontfamily=gp._sans_family("bold"), fontsize=6.55, fontweight="bold", color=gp.MOSS, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.135,
            "k_Foehn(z, θ) captura la asimetría SO/O frente a N/NE; ΔT_inv corrige el desplome frío nocturno en valles (Sec. 12).",
            fontfamily=gp._sans_family(), fontsize=6.4, color=gp.MUTED, ha="center", va="center",
        )
    pages.append(fig)

    # =========================================================================
    # PAGE 6 — SEC. 4.1: ARCHITECTURE I (HABITAT H, MFD, 3D SUN & END-TO-END FLOW)
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 6, total_pages, "4.1 Arquitectura I: hábitat H y flujo global")
    y = gp.draw_section_head(
        ax, 0.916, "4.1",
        "Arquitectura I: hábitat espacial H, hidrología y sol 3D",
        "Cómo codificamos el prior permanente del micelio (dónde) e integramos el flujo completo del motor",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "Diseño biofísico del prior estructural H_est",
        "La rama espacial de Boletáculo® estima la aptitud permanente de cada parcela de 50/75 m respetando dos "
        "axiomas biológicos: las respuestas ecológicas son continuas (sin saltos artificiales) y los factores vitales "
        "no son compensables entre sí (la ausencia de árbol simbionte anula el hábitat aunque llueva en abundancia). "
        "La Figura 2 integra esta rama con el Motor Meteorológico de Montaña, la geovalla de cotos, el aprendizaje "
        "bayesiano privado, el canal federado y Boletáculo® Vision v2.0.",
        accent=gp.MOSS, fontsize=6.95, linespacing=1.18,
    )

    h_eq = 0.120
    if edition == "public":
        gp._draw_nda_formula_placeholder(
            ax, y, h_eq,
            "Prior estructural de hábitat H_est y compuerta fisiológica (arquitectura propietaria)",
            "El índice acoplado I(x, y, t) = H_est(x, y) × F_din(x, y, t) combina siete variables biofísicas en H_est "
            "mediante curvas suaves diferenciables (coseno alzado C1) y agregación no compensatoria basada en la Ley del "
            "Mínimo de Liebig, con una compuerta fisiológica que anula el potencial si falta cualquier requisito vital.",
            border_color=gp.MOSS,
        )
    else:
        gp.draw_card(ax, 0.068, y - h_eq, 0.864, h_eq, facecolor=gp.WARM, edgecolor=gp.MOSS, lw=0.85, radius=0.010)
        ax.text(0.086, y - 0.009, "Ecuaciones del prior estructural de hábitat H_est (hidrología MFD y sustrato)",
                fontfamily=gp._sans_family("bold"), fontsize=6.7, fontweight="bold", color=gp.MOSS, va="top")
        ax.text(
            0.50, y - 0.036,
            r"$I(x,y,t) = H_{\mathrm{est}}(x,y)\times F_{\mathrm{din}}(x,y,t),\qquad "
            r"\mu(x;a,b,c,d)=\frac{1}{2}\left[1-\cos\!\left(\pi\frac{x-a}{b-a}\right)\right]\;\;(x\in[a,b])$",
            fontsize=8.2, color=gp.INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.068,
            r"$H_{\mathrm{est}} = \mu_{\mathrm{host}}^{0.30}\,\mu_{\mathrm{elev}}^{0.16}\,\mu_{\mathrm{fcc}}^{0.16}\,\mu_{\mathrm{pH}}^{0.14}\,\mu_{\mathrm{twi}}^{0.10}\,\mu_{\mathrm{pend}}^{0.08}\,\mu_{\mathrm{asp}}^{0.06},\qquad "
            r"\mathrm{TWI}=\ln\!\left(\frac{A / w_c}{\max(\tan\beta,\,0.015)}\right)$",
            fontsize=8.0, color=gp.INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.100,
            r"$\mathrm{Compuerta\;fisiológica:}\;\;H_{\mathrm{est}} = 0\;\;\mathrm{si}\;\;\min(\mu_{\mathrm{host}},\,\mu_{\mathrm{elev}},\,\mu_{\mathrm{pend}},\,\mu_{\mathrm{pH}})\leq 0.01$",
            fontsize=8.0, color=gp.MOSS, ha="center", va="center",
        )
    y -= (h_eq + 0.009)

    qa_blocks = [
        (
            "¿Por qué coseno alzado C1 frente a umbrales escalonados?",
            "En ecología forestal no existe una frontera brusca entre 1.049 m y 1.050 m. La transición cosenoidal posee "
            "derivada continua (C1) en los bordes del rango óptimo, evitando artefactos en bandas altitudinales o térmicas "
            "y estabilizando las derivadas locales durante la calibración.",
        ),
        (
            "¿Por qué media geométrica ponderada con compuerta (Ley de Liebig)?",
            "Una suma lineal permitiría que una buena altitud y pendiente compensaran la ausencia total de bosque "
            "(como un aparcamiento asfaltado a 1.500 m). El producto geométrico con compuerta fuerza el hábitat a cero "
            "cuando falla cualquier requisito limitante: árbol simbionte, rango altitudinal, pendiente o acidez del suelo.",
        ),
        (
            _pub_or_int(
                edition,
                "¿Por qué flujo multidireccional (MFD) y trazado de sombras solares 3D?",
                "¿Por qué flujo MFD (Quinn, 1991) supera a D8 y cómo opera la radiación solar 3D?",
            ),
            _pub_or_int(
                edition,
                "El drenaje D8 clásico concentra el 100 % de la escorrentía en un único vecino y dibuja líneas irreales en "
                "laderas convexas. El flujo multidireccional reparte el área drenante entre todos los vecinos descendentes, "
                "identificando vaguadas húmedas clave en otoños secos. La radiación 3D traza rayos horarios hasta el "
                "horizonte orográfico integrando haz directo y fracción difusa para distinguir umbrías frescas de solanas.",
                "El algoritmo D8 envía el 100 % del flujo al vecino más bajo generando trazos rectilíneos irreales en "
                "laderas convexas. Quinn MFD reparte el área drenante según (dz/dist)·ancho de contorno (0,5 cardinal; "
                "0,354 diagonal), revelando vaguadas húmedas. Para radiación, ray-marching traza rayos horarios hasta "
                "4,5 km integrando componente directa y 16 % de radiación difusa amortiguada por el dosel FCC.",
            ),
        ),
    ]
    for qt, qb in qa_blocks:
        y = gp.draw_subhead(ax, 0.068, y, qt, color=gp.OCEAN)
        y = _draw_wrapped(gp, ax, 0.068, y, qb, max_width=0.864, fontsize=6.85, color=gp.SOFT, linespacing=1.17)
        y -= 0.0075

    # Fig. 2 — Upgraded End-to-End Architecture Flowchart WITH Substantive Caption
    f2_top = y - 0.002
    f2_bot = 0.070
    f2_h = f2_top - f2_bot
    gp.draw_card(ax, 0.068, f2_bot, 0.864, f2_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    ax.text(
        0.086, f2_top - 0.010,
        "Figura 2 · Arquitectura integral de Boletáculo®: 8 comarcas, Motor de Montaña, cotos, Bayes/Federado y Vision v2.0",
        fontfamily=gp._sans_family("bold"), fontsize=6.7, fontweight="bold", color=gp.MOSS, va="top",
    )

    cap_top = f2_bot + 0.056
    diag_y_bot = cap_top + 0.014
    diag_y_top = f2_top - 0.028
    diag_h = diag_y_top - diag_y_bot
    bh3 = (diag_h - 0.018) / 3.0
    by_top = diag_y_top - bh3
    by_mid = by_top - bh3 - 0.009
    by_bot = diag_y_bot

    bh2 = (diag_h - 0.014) / 2.0
    by2_top = diag_y_top - bh2
    by2_bot = diag_y_bot

    def _fbox(x, yb, w, h, txt, bg, ec):
        gp.draw_card(ax, x, yb, w, h, facecolor=bg, edgecolor=ec, lw=0.95, radius=0.006)
        fs_b = gp._fit_fontsize(txt, w - 0.012, gp._sans_family("bold"), 5.55, weight="bold", min_fontsize=4.5)
        ax.text(x + w * 0.5, yb + h * 0.5, txt, fontfamily=gp._sans_family("bold"), fontsize=fs_b, fontweight="bold",
                color=gp.INK, ha="center", va="center", linespacing=1.18)

    _fbox(0.084, by_top, 0.176, bh3,
          "1A. Base 8 comarcas\n4 prov. · 50/75 m\nRelieve · bosque · pH", gp.WARM, gp.MOSS)
    _fbox(0.084, by_mid, 0.176, bh3,
          "1B. Motor Montaña V3\n8 est. (10a) + prev. +10 d\nFoehn + inversión T_min", gp.WARM, gp.OCEAN)
    _fbox(0.084, by_bot, 0.176, bh3,
          "1C. Cotos y cámara\n19 entidades legales\nFoto campo (10.997 CV)", gp.WARM, gp.OCHRE)

    _fbox(0.288, by_top, 0.176, bh3,
          "2A. Hábitat H_est\nCoseno C1 + Liebig\nFlujo MFD + sol 3D", gp.CARD, gp.MOSS)
    _fbox(0.288, by_mid, 0.176, bh3,
          _pub_or_int(edition,
                      "2B. Dinámica F_din\nLluvia pond. + suelo\nChoque térmico + helada",
                      "2B. Dinámica F_din\nAPI-25 + humedad suelo\nChoque térmico + helada"),
          gp.CARD, gp.TERRACOTTA)
    _fbox(0.288, by_bot, 0.176, bh3,
          "2C. Vision v2.0\n1,6 MB · 0 % olvido\nSafety Gate 99,3–99,5 %", gp.CARD, gp.CRIMSON)

    _fbox(0.494, by2_top, 0.184, bh2,
          "3A. Índice I = H × F\nGeovalla cotos + afluencia\nBandas Alta / Media / Baja", gp.WARM, gp.INK)
    _fbox(0.494, by2_bot, 0.184, bh2,
          "3B. Control y auditoría\nContraste vivo +1..+14 d\nEscudo 7 señales (CV+EXIF)", gp.CARD, gp.OCEAN)

    _fbox(0.708, by2_top, 0.208, bh2,
          _pub_or_int(edition,
                      "4A. Bayes GPS privado\nMicelio local + gemelos\n0 B coordenadas en nube",
                      "4A. Bayes GPS privado\nSQLite local (180 m + 12 d)\n0 B coordenadas en nube"),
          gp.CARD, gp.BOLETUS_BROWN)
    _fbox(0.708, by2_bot, 0.208, bh2,
          _pub_or_int(edition,
                      "4B. Federado privado\nAgregación anónima + AL\nMejora prior sin exponer setal",
                      "4B. DP-FedAvg (ε = 8)\nAgregación anónima + AL\nMejora prior sin exponer setal"),
          gp.WARM, gp.MOSS)

    for yc_a, col_a in ((by_top + bh3 * 0.5, gp.MOSS), (by_mid + bh3 * 0.5, gp.OCEAN), (by_bot + bh3 * 0.5, gp.OCHRE)):
        ax.annotate("", xy=(0.285, yc_a), xytext=(0.262, yc_a), arrowprops=dict(arrowstyle="-|>", color=col_a, lw=1.05))
    ax.annotate("", xy=(0.491, by2_top + bh2 * 0.65), xytext=(0.466, by_top + bh3 * 0.5),
                arrowprops=dict(arrowstyle="-|>", color=gp.MOSS, lw=1.05))
    ax.annotate("", xy=(0.491, by2_top + bh2 * 0.22), xytext=(0.466, by_mid + bh3 * 0.5),
                arrowprops=dict(arrowstyle="-|>", color=gp.TERRACOTTA, lw=1.05))
    ax.annotate("", xy=(0.491, by2_bot + bh2 * 0.35), xytext=(0.466, by_bot + bh3 * 0.5),
                arrowprops=dict(arrowstyle="-|>", color=gp.CRIMSON, lw=1.05))
    ax.annotate("", xy=(0.705, by2_top + bh2 * 0.5), xytext=(0.680, by2_top + bh2 * 0.5),
                arrowprops=dict(arrowstyle="-|>", color=gp.BOLETUS_BROWN, lw=1.15))
    ax.annotate("", xy=(0.705, by2_bot + bh2 * 0.5), xytext=(0.680, by2_bot + bh2 * 0.5),
                arrowprops=dict(arrowstyle="-|>", color=gp.MOSS, lw=1.15))

    _draw_wrapped(
        gp, ax, 0.086, cap_top,
        "Figura 2. Flujo integral de Boletáculo®: tres corrientes (capas estáticas 50/75 m en 8 comarcas, Motor "
        "Meteorológico de Montaña V3 con corrección Foehn/heladas y geovallas legales + Vision v2.0) convergen en el "
        "prior acoplado I = H × F con bandas de confianza. Las salidas del usuario refinan el mapa en local (Bayes "
        "privado) y solo señales agregadas auditadas por el escudo de 7 señales alimentan la mejora federada.",
        max_width=0.828, fontsize=6.45, color=gp.MUTED, is_sans=True, linespacing=1.16,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 7 — SEC. 4.2: ARCHITECTURE II (DYNAMIC F, 2-LEVEL BAYES & FIG. 3)
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 7, total_pages, "4.2 Arquitectura II: dinámica F y Bayes privado")
    y = gp.draw_section_head(
        ax, 0.916, "4.2",
        "Arquitectura II: microclima dinámico F y aprendizaje bayesiano",
        "Downscaling a ladera con Foehn e inversión nocturna, y memoria privada asimétrica en dos niveles",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "De la lluvia de estación al microclima de ladera y a la personalización privada",
        "Una misma borrasca de 35 mm produce respuestas opuestas en una solana ventosa a 1.100 m y en una umbría de "
        "pino silvestre a 1.650 m. La rama dinámica F_din proyecta la señal del Motor Meteorológico de Montaña a cada "
        "celda mediante gradiente térmico, radiación 3D amortiguada por copas, ajuste direccional Foehn, corrección de "
        "heladas en valles y memoria hídrica exponencial. Sobre el prior resultante, un motor bayesiano en dos niveles "
        "actualiza el mapa estrictamente en el dispositivo del usuario sin alterar jamás los mapas de terceros.",
        accent=gp.OCEAN, fontsize=6.9, linespacing=1.17,
    )

    eq1_h = 0.142
    if edition == "public":
        gp._draw_nda_formula_placeholder(
            ax, y, eq1_h,
            "Downscaling microclimático F_din: Foehn direccional, inversión de valle y choque térmico",
            "El motor dinámico traslada las observaciones de montaña y la previsión +10 d a cada parcela de 50/75 m "
            "combinando gradiente altitudinal, insolación 3D modulada por el dosel, escalado pluviométrico Foehn según "
            "viento, corrección de heladas por inversión térmica en fondos de valle, intercepción foliar, memoria hídrica "
            "exponencial y un disparador fenológico de choque térmico penalizado por helada reciente o viento desecante.",
            border_color=gp.OCEAN,
        )
    else:
        gp.draw_card(ax, 0.068, y - eq1_h, 0.864, eq1_h, facecolor=gp.WARM, edgecolor=gp.OCEAN, lw=0.85, radius=0.010)
        ax.text(0.086, y - 0.009, "Ecuaciones F_din: downscaling 50/75 m, Foehn direccional, inversión T_min y choque térmico",
                fontfamily=gp._sans_family("bold"), fontsize=6.6, fontweight="bold", color=gp.OCEAN, va="top")
        ax.text(
            0.50, y - 0.035,
            r"$T_{\mathrm{suelo}} = \overline{T}_{5\mathrm{d}} - 0.0065\,\Delta z + 1.45\,\hat{R}_{\mathrm{sol}}(1 - 0.65\,\mathrm{FCC}),\quad "
            r"\mathrm{API}_{25} = \sum_{k=0}^{25} \max\!\left(k_{\mathrm{Foehn}}(\theta_k) P_k (1 + 0.00035\,\Delta z) - 1.2\,\mathrm{FCC}^{1.3},\,0\right) e^{-0.030 k}$",
            fontsize=7.1, color=gp.INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.070,
            r"$S_{\mathrm{shock}} = \mathrm{clip}\!\left(\frac{P_{8\mathrm{-}22\mathrm{d}}^{\mathrm{Foehn}} - 4}{20}\right)\cdot\mathrm{clip}\!\left(\frac{(T_{\min,5\mathrm{d}}+\Delta T_{\mathrm{inv}}) - 2.5}{3.5}\right)\cdot\mathrm{clip}\!\left(1 - \frac{\max(V_{\mathrm{ef}}-18,\,0)}{18},\,0.15,\,1\right)$",
            fontsize=7.6, color=gp.INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.103,
            r"$F_{\mathrm{din}} = \mu_{T}^{0.34}\,\mu_{\theta}^{0.26}\,\max(\mu_{\mathrm{API}},\,0.12)^{0.18}\,\left(0.15+0.85\,S_{\mathrm{shock}}\right)^{0.22}$",
            fontsize=8.2, color=gp.TERRACOTTA, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.128,
            "k_Foehn(θ_k) escala la lluvia según dirección del viento; ΔT_inv < 0 corrige el sesgo cálido nocturno en valles serranos.",
            fontfamily=gp._sans_family(), fontsize=6.35, color=gp.MUTED, ha="center", va="center",
        )
    y -= (eq1_h + 0.008)

    eq2_h = 0.128
    if edition == "public":
        gp._draw_nda_formula_placeholder(
            ax, y, eq2_h,
            "Aprendizaje bayesiano privado en dos niveles con aislamiento estricto en dispositivo",
            "Nivel 1 (micelio local): refuerza la idoneidad en torno al rodal hallado mediante un núcleo gaussiano suave.\n"
            "Nivel 2 (nichos gemelos): propaga la evidencia de oleada activa hacia laderas con igual huésped, cota y "
            "orientación durante una ventana temporal acotada (corte 12 días). Cada cuenta se ejecuta en aislamiento "
            "estricto en el propio dispositivo (0 bytes de coordenadas enviados al servidor).",
            border_color=gp.MOSS,
        )
    else:
        gp.draw_card(ax, 0.068, y - eq2_h, 0.864, eq2_h, facecolor=gp.CARD, edgecolor=gp.MOSS, lw=0.85, radius=0.010)
        ax.text(0.086, y - 0.009, "Motor bayesiano privado en dos niveles (SQLite local aislado por usuario)",
                fontfamily=gp._sans_family("bold"), fontsize=6.6, fontweight="bold", color=gp.MOSS, va="top")
        ax.text(
            0.50, y - 0.035,
            r"$\mathbf{Nivel\;1\;(\sigma=180\;\mathrm{m}):}\;\; K_{\mathrm{loc}}(d)=\max_{i:\,y_i=1}\exp\!\left(-\frac{d_i^2}{2\cdot 180^2}\right),\quad "
            r"H_{\mathrm{post}} = H_{\mathrm{est}} + (1 - H_{\mathrm{est}})\,0.45\,K_{\mathrm{loc}}$",
            fontsize=7.7, color=gp.INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.068,
            r"$\mathbf{Nivel\;2\;(0\leq\Delta t\leq 12\;\mathrm{d}):}\;\; S_{\mathrm{niche}}=\mathbb{I}(h=h_i)\,e^{-\Delta t/7}\exp\!\left(-\frac{(z-z_i)^2}{2\cdot 140^2}\right)\exp\!\left(-\frac{(N-N_i)^2}{2\cdot 0.55^2}\right)$",
            fontsize=7.6, color=gp.INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.100,
            r"$S = \max\!\left(e^{-\Delta t/7}K_{\mathrm{loc}},\,0.65\,S_{\mathrm{niche}}\right),\qquad "
            r"F_{\mathrm{post}} = \left[F_{\mathrm{din}} + (1 - F_{\mathrm{din}})\,0.28\,S^{+}\right]\left(1 - 0.14\,S^{-}\right)$",
            fontsize=7.8, color=gp.MOSS, ha="center", va="center",
        )
    y -= (eq2_h + 0.008)

    # Fig. 3 Card — pp2.plot_bayesian_clean_pair (NO twiny() bug!)
    f3_bot = 0.212
    f3_h = y - f3_bot
    gp.draw_card(ax, 0.068, f3_bot, 0.864, f3_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    ax.text(
        0.086, y - 0.010,
        "Figura 3 · Perfiles limpios de actualización bayesiana: memoria espacial, pulso temporal y nicho altitudinal",
        fontfamily=gp._sans_family("bold"), fontsize=6.75, fontweight="bold", color=gp.MOSS, va="top",
    )

    ax_top_3 = y - 0.035
    ax_bot_3 = f3_bot + 0.066
    ax_h_3 = ax_top_3 - ax_bot_3
    sub_gap = 0.048
    sub_h = (ax_h_3 - sub_gap) * 0.5
    pp2.plot_bayesian_clean_pair(
        fig,
        rect_left=[0.114, ax_bot_3, 0.368, ax_h_3],
        rect_right_top=[0.556, ax_bot_3 + sub_h + sub_gap, 0.354, sub_h],
        rect_right_bot=[0.556, ax_bot_3, 0.354, sub_h],
        gp=gp,
        edition=edition,
    )
    _draw_wrapped(
        gp, ax, 0.086, f3_bot + 0.034,
        "Figura 3. (A) Actualización asimétrica tras hallazgo (+) frente a salida sin éxito (-) respecto al prior "
        "(39 %), mostrando la meseta de transferencia a nichos gemelos. (B1–B2) Ejes independientes (sin doble escala) "
        "para el decaimiento temporal de la oleada (corte 12 d) y el núcleo altitudinal hacia laderas equivalentes.",
        max_width=0.828, fontsize=6.4, color=gp.MUTED, is_sans=True, linespacing=1.16,
    )

    # Deep Biological & Field-Decision Rationale Card
    rat_top = f3_bot - 0.008
    rat_bot = 0.070
    rat_h = rat_top - rat_bot
    gp.draw_card(ax, 0.068, rat_bot, 0.864, rat_h, facecolor=gp.WARM, edgecolor=gp.TERRACOTTA, lw=0.8, radius=0.009)
    ax.text(0.086, rat_top - 0.009, "Fundamento biológico y de decisión en campo de la asimetría bayesiana",
            fontfamily=gp._sans_family("bold"), fontsize=6.8, fontweight="bold", color=gp.TERRACOTTA, va="top")
    rat_txt = _pub_or_int(
        edition,
        "• Por qué el ajuste es asimétrico (refuerzo alto tras hallazgo vs. atenuación prudente en salida vacía): "
        "hallar un ejemplar prueba la existencia de micelio perenne estable, mientras una jornada sin capturas puede "
        "deberse a recolección previa de otros aficionados o camuflaje bajo hojarasca; castigar igual destruiría rodales.\n"
        "• Por qué el corte temporal se fija en 12 días: coincide con la vida útil y senescencia del carpóforo en "
        "montaña; superado ese lapso la oleada concluye y el índice vuelve a depender de la nueva dinámica climática.\n"
        "• Valor operativo de la meseta gemela: transferir señal hacia laderas homólogas evita masificar un único "
        "corro y orienta al recolector hacia alternativas igual de activas cuando su acceso habitual está saturado.",
        "• Por qué la actualización es asimétrica (+0,45 / +0,28 positivo frente a -0,14 negativo): un hallazgo "
        "confirma micelio perenne activo durante décadas, mientras una salida en blanco es una observación ruidosa "
        "(recolección previa de terceros o baja detectabilidad); penalizar simétricamente borraría setales válidos.\n"
        "• Por qué corte rígido a 12 días (τ = 7 d): refleja la senescencia fisiológica de los carpóforos maduros; "
        "pasados 12 días el brote concluye y el modelo exige evidencia meteorológica fresca para reactivar la alerta.\n"
        "• Valor operativo de la meseta gemela (0,65 · S_niche): propaga la ventana de brotación hacia laderas de "
        "igual huésped, cota y orientación, permitiendo explorar sectores equivalentes menos presionados.",
    )
    _fit_wrapped_in_box(
        gp, ax, 0.086, rat_top - 0.024, 0.828, rat_h - 0.030, rat_txt,
        candidates=((6.55, 1.15), (6.30, 1.13), (6.05, 1.11), (5.80, 1.10)),
        color=gp.SOFT, para_gap=0.0040,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 8 — SEC. 5: MULTI-AXIS ZERO-LEAKAGE PROTOCOL & RECONCILIATION
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 8, total_pages, "5. Protocolo de validación multieje")
    y = gp.draw_section_head(
        ax, 0.916, "5",
        "Diseño experimental y protocolo de validación multieje",
        "Cuatro auditorías independientes sin fuga de datos y reconciliación transparente de muestras",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "Por qué el k-fold convencional falla en ecología y por qué auditamos cuatro ejes",
        "Dividir registros micológicos al azar mediante k-fold introduce una fuga severa de datos: dos citas recogidas "
        "el mismo fin de semana en el mismo pinar comparten la misma meteorología y topografía, de modo que el modelo "
        "reconoce la semana ya vista e infla artificialmente su puntuación. Además, validar un motor completo que integra "
        "cartografía 3D, previsión meteorológica de montaña y visión computacional exige evaluar cada subsistema en su "
        "propio régimen fuera de muestra. La Tabla 3 fija los cuatro ejes independientes que estructuran este informe.",
        accent=gp.TERRACOTTA, fontsize=6.95, linespacing=1.18,
    )

    ax.text(
        0.068, y,
        "Tabla 3 · Matriz de validación multieje sin fuga de datos (cuatro ejes independientes en Boletáculo®)",
        fontfamily=gp._sans_family("bold"), fontsize=6.9, fontweight="bold", color=gp.INK, va="top",
    )
    y -= 0.0135

    t3_top = y
    t3_step = 0.058
    t3_h = 0.023 + 4 * t3_step + 0.004
    gp.draw_card(ax, 0.068, t3_top - t3_h, 0.864, t3_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)
    _draw_table_header(
        ax, t3_top, 0.023,
        [
            (0.078, "Eje de validación", "left"),
            (0.248, "Conjunto y escala verificada", "left"),
            (0.495, "Protocolo anti-fuga", "left"),
            (0.708, "Métricas primarias", "left"),
            (0.924, "Sec.", "right"),
        ],
        gp, fs=5.8,
    )

    axis_rows = [
        (
            "Eje 1 · Temporal\nLOYO (16 años)",
            "n = 91 citas (4 comarcas Madrid)\n1.365 fondos espaciales (15:1)\n728 controles anuales · 492 otoñales",
            "Leave-One-Year-Out 2011–2026\n(15 años entreno -> año oculto)\n+ 50 cortes MC disjuntos GPS",
            "ROC-AUC anual, intraaño\ny acoplado · FN (< 25 %)\nBrecha Train − Test",
            "6–11",
            gp.MOSS,
        ),
        (
            "Eje 2 · Geográfico\nzero-shot (4 prov.)",
            "n = 169 citas unificadas (8 zonas)\n112 Madrid + 57 Castilla y León\n845 controles (ratio 5:1)",
            "0 % reentrenamiento en Soria,\nSegovia y Ávila (parámetros\ncongelados tras Madrid)",
            "ROC-AUC S = H×F y H\nPR-AUC · Lift (+pts)\nAcierto en Top-30 %",
            "13",
            gp.TERRACOTTA,
        ),
        (
            "Eje 3 · Meteorología\nretrosp. y viva",
            "7.112 pares (+1..+7 d, 8 est.)\n600 + 488 mapas (2024–2025)\n244 mapas 2026 + vivo +1..+14 d",
            "Contraste frente a 8 estaciones\nfísicas · 2026 fuera de muestra\nInstantáneas congeladas en disco",
            "MAE T / P · P95 MAE mapa\nF1 picos >= 65 % · Recall\nF1 heladas (<= 0 °C)",
            "12",
            gp.OCEAN,
        ),
        (
            "Eje 4 · Visión\nVision v2.0",
            "10.997 imágenes (11 clases)\nTest ciego estratificado n = 1.640\n120 anclas ajenas a Boletus",
            "Deduplicación perceptual previa\nTest sellado + auditoría de olvido\nsobre red base congelada",
            "Top-1 · Macro-F1 · Recall\nRechazo tóxicas (Gate)\nECE calibración · KL olvido",
            "15",
            gp.CRIMSON,
        ),
    ]
    ry = t3_top - 0.023 - t3_step * 0.5
    for idx_ax, (a_eje, a_set, a_prot, a_met, a_sec, a_col) in enumerate(axis_rows):
        if idx_ax > 0:
            ax.plot([0.076, 0.924], [ry + t3_step * 0.5, ry + t3_step * 0.5], color="#EFECE3", lw=0.55)
        if idx_ax % 2 == 1:
            ax.add_patch(Rectangle((0.070, ry - t3_step * 0.46), 0.860, t3_step * 0.92,
                                   facecolor=gp.WARM, edgecolor="none", alpha=0.42))
        ax.add_patch(Rectangle((0.070, ry - t3_step * 0.38), 0.0045, t3_step * 0.76, facecolor=a_col, edgecolor="none"))
        ax.text(0.082, ry, a_eje, fontfamily=gp._sans_family("bold"), fontsize=6.1, fontweight="bold",
                color=a_col, va="center", linespacing=1.20)
        ax.text(0.248, ry, a_set, fontfamily=gp._sans_family(), fontsize=5.8, color=gp.SOFT, va="center", linespacing=1.20)
        ax.text(0.495, ry, a_prot, fontfamily=gp._sans_family(), fontsize=5.8, color=gp.INK, va="center", linespacing=1.20)
        ax.text(0.708, ry, a_met, fontfamily=gp._sans_family("bold"), fontsize=5.75, fontweight="bold",
                color=gp.SOFT, va="center", linespacing=1.20)
        ax.text(0.924, ry, a_sec, fontfamily=gp._sans_family("bold"), fontsize=6.05, fontweight="bold",
                color=a_col, va="center", ha="right")
        ry -= t3_step

    y = t3_top - t3_h - 0.011

    y = gp.draw_subhead(ax, 0.068, y, "5.1 Significado operativo de las métricas de evaluación", color=gp.MOSS)
    y = _draw_wrapped(
        gp, ax, 0.068, y,
        "No medimos abstracciones desconectadas del monte. El ROC-AUC cuantifica la probabilidad de puntuar más alto "
        "una cita real que un fondo o fecha de control (0,500 = azar; 1,000 = separación perfecta), mientras el "
        "AUC intraaño (septiembre–diciembre) exige acertar la semana concreta del brote y no el contraste trivial "
        "verano–invierno. La tasa FN (< 25 %) mide qué fracción de floradas reales habrían pasado desapercibidas por "
        "debajo del umbral operativo de salida. En mapas meteorológicos (Eje 3), el error P95 evalúa específicamente el "
        "5 % superior de píxeles donde decide acudir el recolector; y en visión (Eje 4), el rechazo de tóxicas acota "
        "el riesgo asimétrico de seguridad alimentaria por encima de la exactitud global.",
        max_width=0.864, fontsize=6.9, color=gp.SOFT, linespacing=1.18,
    )
    y -= 0.010

    # Methodological Reconciliation Card (ZERO unexplained numeric drifts!)
    rec_bot = 0.070
    rec_h = y - rec_bot
    gp.draw_card(ax, 0.068, rec_bot, 0.864, rec_h, facecolor=gp.WARM, edgecolor=gp.TERRACOTTA, lw=0.9, radius=0.009)
    ax.text(
        0.086, y - 0.010,
        "Reconciliación metodológica: trazabilidad exacta entre n = 91, n = 182, n = 169 y cotas base",
        fontfamily=gp._sans_family("bold"), fontsize=7.0, fontweight="bold", color=gp.TERRACOTTA, va="top",
    )
    ax.plot([0.086, 0.914], [y - 0.025, y - 0.025], color=gp.RULE, lw=0.6)
    rec_txt = (
        "1. Por qué coexisten tres tamaños muestrales (n = 182, n = 91 y n = 169) sin contradicción alguna:\n"
        "• n = 182 (y n = 161 con serie climática diaria completa 2010–2026) es el censo deduplicado de Boletus spp. "
        "en toda la Comunidad de Madrid, usado para la fenología regional (Fig. 1B) y el contraste temporal provincial.\n"
        "• n = 91 es el subconjunto del panel longitudinal de 16 años (2011–2026) dentro de las 4 comarcas piloto "
        "de Madrid (50 m) con ventana meteorológica completa emparejada; sustenta las Secciones 6 a 11 (LOYO, ablación y benchmark).\n"
        "• n = 169 (112 Madrid + 57 Castilla y León) corresponde al benchmark unificado de las 8 comarcas activas "
        "en 4 provincias (Sec. 13), extraído con protocolo homogéneo de 5 controles por presencia (n_bg = 845).\n"
        "2. Por qué difieren ligeramente las líneas base (0,766 vs. 0,783 temporal; 0,701 vs. 0,711 espacial):\n"
        "La Sección 6 reporta el protocolo exploratorio inicial 2010–2026 (0,766 temporal; 0,701 espacial en ventana "
        "local), mientras las Secciones 7 a 11 fijan la máscara homogénea LOYO 2011–2026 con controles emparejados "
        "por estación (0,783 anual en régimen [A] y 0,711 espacial en el baseline de ablación). Toda tabla contrasta "
        "modelos estrictamente sobre la misma muestra y los mismos controles."
    )
    _fit_wrapped_in_box(
        gp, ax, 0.086, y - 0.031, 0.828, rec_h - 0.038, rec_txt,
        candidates=((6.75, 1.16), (6.50, 1.14), (6.25, 1.13), (6.00, 1.11)),
        color=gp.SOFT, para_gap=0.0042,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 9 — SEC. 6: ZERO-SHOT BASELINE, EMPIRICAL ROC & THERMAL NICHES
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 9, total_pages, "6. Resultados base, ROC y nichos por especie")
    y = gp.draw_section_head(
        ax, 0.916, "6",
        "Resultados base, curvas ROC empíricas y nichos por especie",
        "Capacidad discriminativa pura del prior biofísico (0 % entrenamiento) y causas térmicas por especie",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "Cuánto acierta la física sola antes de ajustar un único parámetro",
        "Antes de aplicar calibración LOYO, auditamos el prior biofísico puro (régimen zero-shot, 0 % entrenamiento) "
        "sobre el panel inicial de Madrid (n = 91 en cuatro comarcas; n = 161 temporal provincial). La Tabla 4 unifica "
        "el desglose por eje de evaluación y por especie, mientras la Figura 4 empareja las curvas ROC empíricas reales "
        "con los nichos térmicos del suelo que explican por qué especialistas y generalistas se comportan de forma distinta.",
        accent=gp.MOSS, fontsize=6.95, linespacing=1.18,
    )

    ax.text(
        0.068, y,
        "Tabla 4 · Resultados base zero-shot del prior biofísico (4 ejes de evaluación y desglose por especie)",
        fontfamily=gp._sans_family("bold"), fontsize=6.8, fontweight="bold", color=gp.INK, va="top",
    )
    y -= 0.013

    t4_top = y
    t4_step = 0.0212
    t4_h = 0.023 + 9 * t4_step + 0.005
    gp.draw_card(ax, 0.068, t4_top - t4_h, 0.864, t4_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)
    _draw_table_header(
        ax, t4_top, 0.023,
        [
            (0.078, "Bloque / especie evaluada (zero-shot)", "left"),
            (0.410, "Muestra", "left"),
            (0.540, "ROC esp.", "left"),
            (0.640, "ROC temp.", "left"),
            (0.745, "Media real vs. control", "left"),
        ],
        gp, fs=5.75,
    )

    lbl_vec = _pub_or_int(edition, "Hábitat H (vecindad local 3×3)", "Hábitat H (vecindad 150 m)")
    lbl_cpl = _pub_or_int(edition, "Modelo acoplado I = H × F (ventana local)", "Modelo acoplado I = H × F (150 m)")
    axis_t4 = [
        ("Hábitat estático H (celda exacta 50 m)", "4 zonas (n = 91)",
         gp.fmt_es(m4["spatial_habitat_exact50m_roc_auc"]), "—",
         f"{gp.fmt_es(m4['spatial_mean_presence_exact50m_pct'], 1)} % vs. {gp.fmt_es(m4['spatial_mean_background_pct'], 1)} %", False),
        (lbl_vec, "4 zonas (n = 91)",
         gp.fmt_es(m4["spatial_habitat_150m_roc_auc"]), "—",
         f"{gp.fmt_es(m4['spatial_mean_presence_150m_pct'], 1)} % vs. {gp.fmt_es(m4['spatial_mean_background_pct'], 1)} %", True),
        ("Fructificación dinámica F (temporal anual)", "4Z (91) / Mad (161)",
         "—", f"{gp.fmt_es(m4['temporal_full_year_roc_auc'])} / {gp.fmt_es(mm['temporal_full_year_roc_auc'])}",
         f"{gp.fmt_es(m4['temporal_mean_fruiting_presence_pct'], 1)} % vs. {gp.fmt_es(m4['temporal_mean_fruiting_year_ctrl_pct'], 1)} %", True),
        (lbl_cpl, "4 zonas (n = 91)",
         "—", gp.fmt_es(m4["coupled_full_model_150m_roc_auc"]),
         f"{gp.fmt_es(m4['coupled_mean_presence_150m_pct'], 1)} % vs. {gp.fmt_es(m4['coupled_mean_background_pct'], 1)} %", False),
    ]
    ry = t4_top - 0.034
    for idx_r, (c1, c2, c3, c4, c5, hi) in enumerate(axis_t4):
        if idx_r > 0:
            ax.plot([0.076, 0.924], [ry + t4_step * 0.50, ry + t4_step * 0.50], color="#EFECE3", lw=0.45)
        wt = "bold" if hi else "normal"
        ax.text(0.078, ry, c1, fontfamily=gp._sans_family(wt), fontsize=6.15, fontweight=wt, color=gp.INK, va="center")
        ax.text(0.410, ry, c2, fontfamily=gp._sans_family(), fontsize=6.0, color=gp.MUTED, va="center")
        ax.text(0.540, ry, c3, fontfamily=gp._sans_family("bold" if c3 != "—" else "normal"), fontsize=6.15,
                fontweight="bold" if c3 != "—" else "normal", color=gp.MOSS if c3 != "—" else gp.MUTED, va="center")
        ax.text(0.640, ry, c4, fontfamily=gp._sans_family("bold" if c4 != "—" else "normal"), fontsize=6.1,
                fontweight="bold" if c4 != "—" else "normal", color=gp.TERRACOTTA if c4 != "—" else gp.MUTED, va="center")
        ax.text(0.745, ry, c5, fontfamily=gp._sans_family(), fontsize=6.0, color=gp.SOFT, va="center")
        ry -= t4_step

    ax.add_patch(Rectangle((0.070, ry - t4_step * 0.44), 0.860, t4_step * 0.90, facecolor=gp.WARM, edgecolor="none"))
    ax.plot([0.072, 0.928], [ry + t4_step * 0.46, ry + t4_step * 0.46], color=gp.BORDER, lw=0.7)
    ax.text(0.078, ry, "Desglose por especie (vecindad local / temporal anual)",
            fontfamily=gp._sans_family("bold"), fontsize=5.8, fontweight="bold", color=gp.TERRACOTTA, va="center")
    ax.text(0.410, ry, "Citas 4Z / Mad", fontfamily=gp._sans_family("bold"), fontsize=5.7, fontweight="bold", color=gp.MUTED, va="center")
    ax.text(0.540, ry, "Esp. local", fontfamily=gp._sans_family("bold"), fontsize=5.7, fontweight="bold", color=gp.MUTED, va="center")
    ax.text(0.640, ry, "Temp. an.", fontfamily=gp._sans_family("bold"), fontsize=5.7, fontweight="bold", color=gp.MUTED, va="center")
    ax.text(0.745, ry, "Fructif. real vs. control", fontfamily=gp._sans_family("bold"), fontsize=5.7, fontweight="bold", color=gp.MUTED, va="center")
    ry -= t4_step

    sp_order = [
        ("pinophilus", "Boletus pinophilus"),
        ("reticulatus", "Boletus reticulatus"),
        ("edulis", "Boletus edulis"),
        ("aereus", "Boletus aereus"),
    ]
    for idx_s, (sk, sname) in enumerate(sp_order):
        if idx_s > 0:
            ax.plot([0.076, 0.924], [ry + t4_step * 0.50, ry + t4_step * 0.50], color="#EFECE3", lw=0.45)
        d = ps[sk]
        ax.text(0.078, ry, sname, fontfamily=gp._serif_family("bold", "italic"), fontstyle="italic",
                fontweight="bold", fontsize=6.85, color=gp.INK, va="center")
        ax.text(0.410, ry, f"{d['n_in_zones']} / {d['n_all_madrid']}", fontfamily=gp._sans_family(), fontsize=6.05, color=gp.SOFT, va="center")
        ax.text(0.540, ry, gp.fmt_es(d["spatial_150m_roc_auc"]), fontfamily=gp._sans_family("bold"),
                fontsize=6.25, fontweight="bold", color=gp.MOSS, va="center")
        ax.text(0.640, ry, gp.fmt_es(d["temporal_year_roc_auc"]), fontfamily=gp._sans_family("bold"),
                fontsize=6.25, fontweight="bold", color=gp.TERRACOTTA, va="center")
        ax.text(0.745, ry, f"{gp.fmt_es(d['mean_fruiting_presence_pct'], 1)} % vs. {gp.fmt_es(d['mean_fruiting_ctrl_pct'], 1)} %",
                fontfamily=gp._sans_family(), fontsize=6.0, color=gp.SOFT, va="center")
        ry -= t4_step

    y = t4_top - t4_h - 0.009

    # Fig. 4 Card: Empirical ROC + Species Thermal Niches
    f4_bot = 0.222
    f4_h = y - f4_bot
    gp.draw_card(ax, 0.068, f4_bot, 0.864, f4_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    ax.text(
        0.086, y - 0.010,
        "Figura 4 · Curvas ROC empíricas reales (n = 91) y curvas térmicas que explican cada especie",
        fontfamily=gp._sans_family("bold"), fontsize=6.8, fontweight="bold", color=gp.MOSS, va="top",
    )

    p4_y = f4_bot + 0.074
    p4_h = max(0.164, f4_h - 0.110)
    ax_roc = gp.plot_empirical_roc_curves(
        fig, [0.112, p4_y, 0.372, p4_h], data,
        title="A. Curvas ROC empíricas (n = 91 en 4 zonas)",
    )
    if edition == "public":
        leg = ax_roc.get_legend()
        if leg is not None:
            pub_leg_txts = [
                "Azar (AUC = 0,500)",
                f"Temporal anual base ({gp.fmt_es(m4['temporal_full_year_roc_auc'])})",
                f"Hábitat espacial local ({gp.fmt_es(m4['spatial_habitat_150m_roc_auc'])})",
                f"Modelo acoplado local ({gp.fmt_es(m4['coupled_full_model_150m_roc_auc'])})",
                f"Temporal intraaño ({gp.fmt_es(m4['temporal_autumn_only_roc_auc'])})",
            ]
            for lt, nt in zip(leg.get_texts(), pub_leg_txts):
                lt.set_text(nt)

    gp.plot_species_temp_curves(
        fig, [0.560, p4_y, 0.348, p4_h],
        title="B. Nichos térmicos del suelo por especie",
        use_math=(edition == "internal"),
    )
    _draw_wrapped(
        gp, ax, 0.086, f4_bot + 0.039,
        "Figura 4. (A) Curvas ROC exactas sobre n = 91 citas (zero-shot): obsérvese la fuerte pendiente inicial en "
        "FPR <= 30 %. (B) Respuesta térmica edáfica de las cuatro especies: el contraste entre especialistas montanos "
        "fríos (B. pinophilus) y termófilos estivales (B. reticulatus/aereus) explica las diferencias de la Tabla 4.",
        max_width=0.828, fontsize=6.45, color=gp.MUTED, is_sans=True, linespacing=1.16,
    )

    # Bottom Card: Real Early-FPR Lift + Ecological Niche Interpretation
    n4_top = f4_bot - 0.008
    n4_bot = 0.070
    n4_h = n4_top - n4_bot
    gp.draw_card(ax, 0.068, n4_bot, 0.864, n4_h, facecolor=gp.WARM, edgecolor=gp.OCEAN, lw=0.8, radius=0.009)
    ax.text(0.086, n4_top - 0.009, "Lectura operativa de la zona temprana ROC y ecología por especie",
            fontfamily=gp._sans_family("bold"), fontsize=6.85, fontweight="bold", color=gp.OCEAN, va="top")
    n4_txt = _pub_or_int(
        edition,
        "• Ganancia en falsos positivos bajos (FPR <= 20–30 %, zona útil en campo): para un recolector importa cuántas "
        "floradas captura concentrando visitas en el 20–30 % superior del mapa. En la Figura 4A, la rama temporal capta "
        "54,9 % de citas con 20 % FPR (2,7× azar) y 69,2 % con 30 % FPR; el hábitat espacial capta 48,4 % con 20 % FPR (2,4×) y 64,8 % con 30 %.\n"
        "• Especialistas frente a generalistas: B. pinophilus habita pinares fríos de alta cota (> 1.300 m; suelos frescos "
        "~10–17 °C), elevando su ROC espacial a 0,873. B. reticulatus concentra su ventana térmica estival (suelos templados "
        "~15–22 °C), alcanzando 0,801 temporal. B. edulis coloniza pinares, robledales y hayedos con nicho amplio (0,619 "
        "espacial base), dependiendo de la dinámica climática (0,765 acoplado en 8 comarcas); B. aereus acusa baja muestra en 4 zonas (n = 8; 0,696 en 8 comarcas).",
        "• Ganancia en falsos positivos bajos (FPR <= 20–30 %, zona útil en campo): para un recolector importa cuántas "
        "floradas captura concentrando visitas en el 20–30 % superior del mapa. En la Figura 4A, la rama temporal capta "
        "54,9 % de citas con 20 % FPR (2,7× azar) y 69,2 % con 30 % FPR; el hábitat espacial capta 48,4 % con 20 % FPR (2,4×) y 64,8 % con 30 %.\n"
        "• Especialistas frente a generalistas: B. pinophilus habita pinares fríos de alta cota (> 1.300 m; óptimo 9,5–17,5 °C), "
        "elevando su ROC espacial a 0,873. B. reticulatus concentra su ventana estival (14,5–22,5 °C), alcanzando 0,801 "
        "temporal. B. edulis coloniza pinares, robledales y hayedos con nicho amplio (0,619 espacial base), dependiendo "
        "críticamente de la dinámica climática (0,765 acoplado en 8 comarcas); B. aereus acusa baja muestra en 4 zonas (n = 8; 0,696 en 8 comarcas, n = 15).",
    )
    _fit_wrapped_in_box(
        gp, ax, 0.086, n4_top - 0.024, 0.828, n4_h - 0.030, n4_txt,
        candidates=((6.55, 1.15), (6.30, 1.13), (6.05, 1.12), (5.80, 1.10)),
        color=gp.SOFT, para_gap=0.0045,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 10 — SEC. 7: EMPIRICAL ABLATION I (STATIC HABITAT H — IP-SAFE TABLE 5)
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 10, total_pages, "7. Ablación empírica I: hábitat espacial H")
    y = gp.draw_section_head(
        ax, 0.916, "7",
        "Estudio de ablación empírica I: variables espaciales de H",
        "Leave-One-Out (LOO) frente a poder discriminativo aislado en las siete capas estáticas",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "Cómo auditar si cada capa cartográfica aporta señal real no redundante",
        "Sobre el baseline calibrado (H local = 0,711; acoplado = 0,687; FN = 22,0 %) sometemos cada una de las siete "
        "variables espaciales a dos pruebas complementarias: (1) ablación Leave-One-Out (LOO), retirando una única capa "
        "y midiendo el cambio Δ respecto al modelo completo (Δ < 0 implica que retirar la variable empeora el modelo); "
        "y (2) evaluación aislada (standalone), midiendo cuánto discrimina esa capa por sí sola. Leer ambas columnas "
        "juntas explica paradojas clave causadas por ruido GPS de ciencia ciudadana y homogeneidad litológica local.",
        accent=gp.OCEAN, fontsize=6.95, linespacing=1.18,
    )

    st_list = sorted(ablation["static_ablation"], key=lambda d: d["standalone_spatial_auc"], reverse=True)
    t_st_top = y
    t_st_step = 0.0230
    t_st_h = 0.023 + len(st_list) * t_st_step + 0.005
    gp.draw_card(ax, 0.068, t_st_top - t_st_h, 0.864, t_st_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)

    col2_hdr = "Rol en H" if edition == "public" else "Peso"
    cx_st = [0.076, 0.292, 0.420, 0.478, 0.556, 0.634, 0.712, 0.790, 0.862]
    _draw_table_header(
        ax, t_st_top, 0.023,
        [
            (cx_st[0], "Tabla 5 · Variable estática H", "left"),
            (cx_st[1], col2_hdr, "left"),
            (cx_st[2], "Comp.", "left"),
            (cx_st[3], "Esp. sin", "left"),
            (cx_st[4], "ΔEsp.", "left"),
            (cx_st[5], "Acop. sin", "left"),
            (cx_st[6], "ΔAcop.", "left"),
            (cx_st[7], "ΔFN", "left"),
            (cx_st[8], "Aislada", "left"),
        ],
        gp, fs=5.7,
    )

    pub_role_map = {
        "host": "Núcleo primario",
        "elevation": "Filtro estructural",
        "fcc": "Filtro estructural",
        "soil_ph": "Filtro edáfico",
        "twi": "Modulador hídrico",
        "slope": "Modulador relieve",
        "aspect": "Modulador solar",
    }
    pub_lbl_map = {
        "host": "Árbol huésped (mapa forestal)",
        "slope": "Pendiente del terreno",
        "aspect": "Orientación / exposición solar",
        "fcc": "Cobertura de copas (dosel 3D)",
        "elevation": "Altitud (relieve digital)",
        "twi": "Humedad topográfica (flujo MFD)",
        "soil_ph": "Acidez del suelo (litología)",
    }

    ry = t_st_top - 0.035
    for idx_st, d in enumerate(st_list):
        if idx_st > 0:
            ax.plot([0.076, 0.924], [ry + t_st_step * 0.50, ry + t_st_step * 0.50], color="#EFECE3", lw=0.45)
        v_lbl = pub_lbl_map[d["key"]] if edition == "public" else d["label"]
        v_col2 = pub_role_map[d["key"]] if edition == "public" else f"{d['weight']:.2f}".replace(".", ",")
        ax.text(cx_st[0], ry, v_lbl, fontfamily=gp._sans_family("bold"), fontsize=6.05, fontweight="bold", color=gp.INK, va="center")
        ax.text(cx_st[1], ry, v_col2, fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED if edition == "public" else gp.SOFT, va="center")
        ax.text(cx_st[2], ry, "Sí" if d["gated"] else "No", fontfamily=gp._sans_family(), fontsize=6.0,
                color=gp.MOSS if d["gated"] else gp.MUTED, va="center")
        ax.text(cx_st[3], ry, gp.fmt_es(d["spatial_150m_auc_without"]), fontfamily=gp._sans_family(), fontsize=6.05, color=gp.SOFT, va="center")
        ds = float(d["delta_spatial_auc"])
        ax.text(cx_st[4], ry, gp.fmt_signed_es(ds), fontfamily=gp._sans_family("bold"), fontsize=6.05, fontweight="bold",
                color=gp.CRIMSON if ds < 0 else gp.MOSS, va="center")
        ax.text(cx_st[5], ry, gp.fmt_es(d["coupled_auc_without"]), fontfamily=gp._sans_family(), fontsize=6.05, color=gp.SOFT, va="center")
        dc = float(d["delta_coupled_auc"])
        ax.text(cx_st[6], ry, gp.fmt_signed_es(dc), fontfamily=gp._sans_family("bold"), fontsize=6.05, fontweight="bold",
                color=gp.CRIMSON if dc < 0 else gp.MOSS, va="center")
        dfn = float(d["delta_fn_pct"])
        ax.text(cx_st[7], ry, f"{gp.fmt_signed_es(dfn, 1)} %", fontfamily=gp._sans_family(), fontsize=5.95,
                color=gp.TERRACOTTA if dfn > 0 else gp.SOFT, va="center")
        ax.text(cx_st[8], ry, gp.fmt_es(d["standalone_spatial_auc"]), fontfamily=gp._sans_family("bold"),
                fontsize=6.15, fontweight="bold", color=gp.OCEAN, va="center")
        ry -= t_st_step

    # Fig. 5 Card WITH explicit substantive caption
    fig5_top = t_st_top - t_st_h - 0.009
    fig5_bot = 0.272
    gp.draw_card(ax, 0.068, fig5_bot, 0.864, fig5_top - fig5_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig5_top - 0.010, "Figura 5 · Ablación Leave-One-Out frente a poder discriminativo aislado en hábitat H",
            fontfamily=gp._sans_family("bold"), fontsize=6.8, fontweight="bold", color=gp.MOSS, va="top")

    p5_y = fig5_bot + 0.066
    p5_h = max(0.148, (fig5_top - fig5_bot) - 0.102)
    st_rev = list(reversed(st_list))
    yp = np.arange(len(st_rev))
    ds_vals = [d["delta_spatial_auc"] for d in st_rev]
    dc_vals = [d["delta_coupled_auc"] for d in st_rev]
    short_st = {
        "host": "Huésped",
        "slope": "Pendiente",
        "aspect": "Orientación",
        "fcc": _pub_or_int(edition, "Dosel copas", "Dosel FCC"),
        "elevation": "Altitud",
        "twi": _pub_or_int(edition, "Humedad top.", "TWI MFD"),
        "soil_ph": "pH suelo",
    }

    ax_s1 = fig.add_axes([0.180, p5_y, 0.305, p5_h], facecolor=gp.BG)
    ax_s1.axvline(0.0, color=gp.INK, lw=0.8)
    ax_s1.barh(yp + 0.16, ds_vals, height=0.28, color=gp.MOSS, alpha=0.90, label="ΔAUC espacial")
    ax_s1.barh(yp - 0.16, dc_vals, height=0.28, color=gp.TERRACOTTA, alpha=0.90, label="ΔAUC acoplado")
    ax_s1.set_yticks(yp)
    ax_s1.set_yticklabels([short_st[d["key"]] for d in st_rev], fontfamily=gp._sans_family(), fontsize=5.85, color=gp.INK)
    ax_s1.set_xlim(-0.022, 0.019)
    ax_s1.set_title("A. Cambio LOO al retirar variable", fontfamily=gp._serif_family(), fontsize=7.5, color=gp.INK, loc="left", pad=4)
    ax_s1.set_xlabel("ΔROC-AUC (< 0 = la capa aporta señal)", fontfamily=gp._sans_family(), fontsize=5.85, color=gp.MUTED)
    ax_s1.tick_params(labelsize=5.5, colors=gp.MUTED)
    ax_s1.spines["top"].set_visible(False)
    ax_s1.spines["right"].set_visible(False)
    ax_s1.grid(axis="x", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax_s1.legend(frameon=True, facecolor=gp.CARD, edgecolor=gp.BORDER, fontsize=5.0, loc="lower right")

    ax_s2 = fig.add_axes([0.562, p5_y, 0.346, p5_h], facecolor=gp.BG)
    sa_vals = [d["standalone_spatial_auc"] for d in st_rev]
    ax_s2.axvline(0.5, color=gp.CRIMSON, ls=":", lw=1.0, label="Azar (0,500)")
    ax_s2.axvline(ablation["baseline"]["spatial_150m_auc"], color=gp.TERRACOTTA, ls="--", lw=0.9, label="H completo (0,711)")
    ax_s2.barh(yp, sa_vals, height=0.50, color=gp.OCEAN, alpha=0.88)
    for y_i, sv in zip(yp, sa_vals):
        x_lbl = sv - 0.006 if sv > 0.67 else sv + 0.006
        ha_lbl = "right" if sv > 0.67 else "left"
        col_lbl = gp.BG if sv > 0.67 else gp.OCEAN
        ax_s2.text(x_lbl, y_i, gp.fmt_es(sv), va="center", ha=ha_lbl,
                   fontfamily=gp._sans_family("bold"), fontsize=5.55, fontweight="bold", color=col_lbl)
    ax_s2.set_yticks(yp)
    ax_s2.set_yticklabels(["" for _ in st_rev])
    ax_s2.set_xlim(0.42, 0.78)
    ax_s2.set_title("B. ROC-AUC aislado (una sola variable)", fontfamily=gp._serif_family(), fontsize=7.5, color=gp.INK, loc="left", pad=4)
    ax_s2.set_xlabel("ROC-AUC espacial aislado (ventana local)", fontfamily=gp._sans_family(), fontsize=5.85, color=gp.MUTED)
    ax_s2.tick_params(labelsize=5.5, colors=gp.MUTED)
    ax_s2.spines["top"].set_visible(False)
    ax_s2.spines["right"].set_visible(False)
    ax_s2.grid(axis="x", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax_s2.legend(frameon=True, facecolor=gp.CARD, edgecolor=gp.BORDER, fontsize=5.0, loc="lower right")

    _draw_wrapped(
        gp, ax, 0.086, fig5_bot + 0.032,
        "Figura 5. (A) Cambio LOO en ROC-AUC espacial y acoplado al retirar cada capa de H (baseline 0,711 / 0,687). "
        "(B) Poder predictivo individual: huésped (0,684), pendiente (0,658), orientación (0,652) y dosel (0,631) "
        "lideran la señal aislada; las interacciones de compuerta bajo error GPS explican las diferencias con el LOO.",
        max_width=0.828, fontsize=6.4, color=gp.MUTED, is_sans=True, linespacing=1.15,
    )

    # Bottom Deep Biological Interpretation Card (explains ALL paradoxes cleanly!)
    int5_top = fig5_bot - 0.008
    int5_bot = 0.070
    int5_h = int5_top - int5_bot
    gp.draw_card(ax, 0.068, int5_bot, 0.864, int5_h, facecolor=gp.WARM, edgecolor=gp.TERRACOTTA, lw=0.85, radius=0.010)
    ax.text(0.086, int5_top - 0.009, "Interpretación biológica de todas las paradojas de ablación en H",
            fontfamily=gp._sans_family("bold"), fontsize=6.9, fontweight="bold", color=gp.TERRACOTTA, va="top")
    ax.plot([0.086, 0.914], [int5_top - 0.024, int5_top - 0.024], color=gp.RULE, lw=0.6)
    gps_err_phrase = _pub_or_int(edition, "decenas de metros de ruido GPS", "50–150 m de ruido GPS")
    int5_txt = (
        f"1. Paradoja de huésped (+0,013 LOO esp. vs. 0,684 aislada), altitud (+0,006) y dosel (+0,005): las citas de "
        f"ciencia ciudadana arrastran {gps_err_phrase} hacia pistas o lindes sin arbolado. Al desactivar la compuerta "
        f"estricta, esas citas limítrofes dejan de puntuarse en cero y suben levemente el AUC espacial aislado; pero "
        f"el índice acoplado empeora (-0,004 sin huésped; -0,012 sin dosel por pérdida de microclima) y los FN suben +1,1 pp.\n"
        "2. Humedad topográfica (ΔEsp. 0,000, pero ΔAcop. -0,002 y ΔFN +1,1 pp): en otoños húmedos toda la ladera fructifica, "
        "pero en otoños secos las vaguadas acumuladoras actúan como refugios hídricos críticos; apagar el drenaje MFD los borra.\n"
        "3. Pendiente (-0,017 esp.) y litología pH (aislada 0,508; ΔFN +2,2 pp): en la Sierra de Madrid (casi íntegramente "
        "silícea) el pH apenas varía salvo en cuñas calizas puntuales, pero al escalar a Soria y Segovia (Sec. 13), donde "
        "coexisten parameras calizas y macizos silíceos, la compuerta litológica es decisiva para descartar sustratos hostiles."
    )
    _fit_wrapped_in_box(
        gp, ax, 0.086, int5_top - 0.030, 0.828, int5_h - 0.036, int5_txt,
        candidates=((6.65, 1.15), (6.40, 1.14), (6.15, 1.12), (5.90, 1.10)),
        color=gp.SOFT, para_gap=0.0045,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 11 — SEC. 8: EMPIRICAL ABLATION II (DYNAMIC F, MODULES & V1->V3)
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 11, total_pages, "8. Ablación empírica II: dinámica F y módulos")
    y = gp.draw_section_head(
        ax, 0.916, "8",
        "Estudio de ablación empírica II: dinámica F, módulos y Motor V3",
        "Métricas estrictamente homogéneas (ΔAUC intraaño y ΔFN) al apagar cada bloque dinámico",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "Auditoría uniforme de las variables climáticas, módulos base y salto generacional V1 -> V3",
        "Aplicamos el mismo protocolo LOO a los cuatro predictores dinámicos de F y a los cuatro módulos arquitectónicos "
        "de Boletáculo®, añadiendo en la Tabla 6 el salto verificado al Motor Meteorológico de Montaña V3 sobre n = 488 "
        "mapas reales. La Figura 6 corrige la heterogeneidad habitual en gráficos de ablación comparando estrictamente "
        "las mismas dos métricas (ΔROC-AUC intraaño y ΔFN en puntos porcentuales) en todos los bloques.",
        accent=gp.TERRACOTTA, fontsize=6.9, linespacing=1.18,
    )

    # Table 6 (4 dynamic + 4 modules + 1 V1->V3 row = 9 rows; ZERO weights in public!)
    t_dm_top = y
    t_dm_step = 0.0220
    t_dm_h = 0.023 + 9 * t_dm_step + 0.005
    gp.draw_card(ax, 0.068, t_dm_top - t_dm_h, 0.864, t_dm_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)

    cx_dm = [0.076, 0.405, 0.492, 0.580, 0.665, 0.748, 0.832]
    _draw_table_header(
        ax, t_dm_top, 0.023,
        [
            (cx_dm[0], "Tabla 6 · Variable F, módulo retirado o salto V3", "left"),
            (cx_dm[1], "ΔAnual", "left"),
            (cx_dm[2], "ΔIntraaño", "left"),
            (cx_dm[3], "ΔAcop.", "left"),
            (cx_dm[4], "FN sin", "left"),
            (cx_dm[5], "ΔFN", "left"),
            (cx_dm[6], "Aisl. / nota", "left"),
        ],
        gp, fs=5.7,
    )

    pub_dyn_names = {
        "temp_suelo": "[F] Temperatura del suelo (5 d)",
        "humedad_suelo": "[F] Humedad edáfica local",
        "lluvia_api25": "[F] Lluvia acumulada ponderada*",
        "choque_termico": "[F] Choque térmico (8–22 d)",
    }

    ry = t_dm_top - 0.034
    for idx_d, d in enumerate(ablation["dynamic_ablation"]):
        if idx_d > 0:
            ax.plot([0.076, 0.924], [ry + t_dm_step * 0.50, ry + t_dm_step * 0.50], color="#EFECE3", lw=0.45)
        if edition == "public":
            d_lbl = pub_dyn_names[d["key"]]
        else:
            d_lbl = f"[F] {d['label']} (w = {d['weight']:.2f})".replace(".", ",")
        ax.text(cx_dm[0], ry, d_lbl, fontfamily=gp._sans_family("bold"), fontsize=6.0, fontweight="bold", color=gp.INK, va="center")
        ax.text(cx_dm[1], ry, gp.fmt_signed_es(d["delta_temp_year_auc"]), fontfamily=gp._sans_family("bold"), fontsize=6.0,
                fontweight="bold", color=gp.CRIMSON if d["delta_temp_year_auc"] < -0.01 else gp.SOFT, va="center")
        ax.text(cx_dm[2], ry, gp.fmt_signed_es(d["delta_temp_aut_auc"]), fontfamily=gp._sans_family("bold"), fontsize=6.0,
                fontweight="bold", color=gp.CRIMSON if d["delta_temp_aut_auc"] < -0.005 else gp.SOFT, va="center")
        ax.text(cx_dm[3], ry, gp.fmt_signed_es(d["delta_coupled_auc"]), fontfamily=gp._sans_family(), fontsize=6.0, color=gp.SOFT, va="center")
        ax.text(cx_dm[4], ry, f"{gp.fmt_es(d['fn_rate_pct_without'], 1)} %", fontfamily=gp._sans_family(), fontsize=5.95, color=gp.SOFT, va="center")
        ax.text(cx_dm[5], ry, f"{gp.fmt_signed_es(d['delta_fn_pct'], 1)} pp", fontfamily=gp._sans_family("bold"), fontsize=5.95,
                fontweight="bold", color=gp.CRIMSON if d["delta_fn_pct"] > 2 else gp.SOFT, va="center")
        ax.text(cx_dm[6], ry, f"ot. {gp.fmt_es(d['standalone_temp_aut_auc'])}", fontfamily=gp._sans_family("bold"),
                fontsize=5.95, fontweight="bold", color=gp.OCEAN, va="center")
        ry -= t_dm_step

    ax.plot([0.072, 0.928], [ry + t_dm_step * 0.50, ry + t_dm_step * 0.50], color=gp.TERRACOTTA, lw=0.75, ls="--")
    mod_sc_map = {
        "sin_downscaling_3d": "Sin downscaling microclimático 3D",
        "sin_aemet_fusion": _pub_or_int(edition, "Sin estaciones oficiales de sierra", "Sin fusión AEMET (solo ERA5-Land)"),
        "sin_calibracion_loyo": "Sin calibración LOYO (pesos literatura)",
        "sin_gps_bayesiano": "Sin aprendizaje bayesiano GPS (N = 64 -> 0)",
    }
    for idx_m, m in enumerate(ablation["module_ablation"]):
        if idx_m > 0:
            ax.plot([0.076, 0.924], [ry + t_dm_step * 0.50, ry + t_dm_step * 0.50], color="#EFECE3", lw=0.45)
        mlbl = mod_sc_map.get(m["key"], m["label"])
        ax.text(cx_dm[0], ry, f"[M] {mlbl}", fontfamily=gp._sans_family("bold"), fontsize=5.95, fontweight="bold",
                color=gp.MOSS if idx_m == 3 else gp.INK, va="center")
        if m["key"] == "sin_gps_bayesiano":
            ax.text(cx_dm[1], ry, "—", fontfamily=gp._sans_family(), fontsize=6.0, color=gp.MUTED, va="center")
            ax.text(cx_dm[2], ry, "—", fontfamily=gp._sans_family(), fontsize=6.0, color=gp.MUTED, va="center")
            ax.text(cx_dm[3], ry, gp.fmt_signed_es(m["delta_unseen_auc"]), fontfamily=gp._sans_family("bold"),
                    fontsize=6.0, fontweight="bold", color=gp.CRIMSON, va="center")
            ax.text(cx_dm[4], ry, "—", fontfamily=gp._sans_family(), fontsize=5.95, color=gp.MUTED, va="center")
            ax.text(cx_dm[5], ry, "—", fontfamily=gp._sans_family(), fontsize=5.95, color=gp.MUTED, va="center")
            ax.text(cx_dm[6], ry, "50 cortes MC", fontfamily=gp._sans_family(), fontsize=5.85, color=gp.MOSS, va="center")
        else:
            ax.text(cx_dm[1], ry, gp.fmt_signed_es(m["delta_temp_year_auc"]), fontfamily=gp._sans_family("bold"),
                    fontsize=6.0, fontweight="bold", color=gp.CRIMSON if m["delta_temp_year_auc"] < -0.01 else gp.SOFT, va="center")
            ax.text(cx_dm[2], ry, gp.fmt_signed_es(m["delta_temp_aut_auc"]), fontfamily=gp._sans_family("bold"),
                    fontsize=6.0, fontweight="bold", color=gp.CRIMSON if m["delta_temp_aut_auc"] < -0.01 else gp.SOFT, va="center")
            ax.text(cx_dm[3], ry, gp.fmt_signed_es(m["delta_coupled_auc"]), fontfamily=gp._sans_family(), fontsize=6.0, color=gp.SOFT, va="center")
            ax.text(cx_dm[4], ry, f"{gp.fmt_es(m['fn_rate_pct'], 1)} %", fontfamily=gp._sans_family("bold"), fontsize=5.95,
                    fontweight="bold", color=gp.CRIMSON if m["fn_rate_pct"] > 30 else gp.SOFT, va="center")
            ax.text(cx_dm[5], ry, f"{gp.fmt_signed_es(m['delta_fn_pct'], 1)} pp", fontfamily=gp._sans_family("bold"), fontsize=5.95,
                    fontweight="bold", color=gp.CRIMSON if m["delta_fn_pct"] > 5 else gp.SOFT, va="center")
            note_m = "Acoplado" if m["key"] == "sin_aemet_fusion" else ("Colapso FN" if m["key"] == "sin_calibracion_loyo" else "Microclima")
            ax.text(cx_dm[6], ry, note_m, fontfamily=gp._sans_family(), fontsize=5.85, color=gp.MUTED, va="center")
        ry -= t_dm_step

    # 9th highlighted row: Mountain Weather Engine V1 -> V3 jump (n = 488 maps)
    ax.plot([0.072, 0.928], [ry + t_dm_step * 0.50, ry + t_dm_step * 0.50], color=gp.OCEAN, lw=0.8)
    ax.add_patch(Rectangle((0.070, ry - t_dm_step * 0.44), 0.860, t_dm_step * 0.90, facecolor="#EFF5F9", edgecolor="none"))
    ax.text(cx_dm[0], ry, "[V3] Motor Meteorológico Montaña (V1 -> V3 · n=488)",
            fontfamily=gp._sans_family("bold"), fontsize=5.9, fontweight="bold", color=gp.OCEAN, va="center")
    ax.text(cx_dm[1], ry, "P95 -48 %", fontfamily=gp._sans_family("bold"), fontsize=5.9, fontweight="bold", color=gp.OCEAN, va="center")
    ax.text(cx_dm[2], ry, "F1 +0,114", fontfamily=gp._sans_family("bold"), fontsize=5.9, fontweight="bold", color=gp.MOSS, va="center")
    ax.text(cx_dm[3], ry, "7,62 pts", fontfamily=gp._sans_family("bold"), fontsize=5.9, fontweight="bold", color=gp.INK, va="center")
    ax.text(cx_dm[4], ry, "FN 53->21", fontfamily=gp._sans_family("bold"), fontsize=5.8, fontweight="bold", color=gp.MOSS, va="center")
    ax.text(cx_dm[5], ry, "-60 % FN", fontfamily=gp._sans_family("bold"), fontsize=5.8, fontweight="bold", color=gp.MOSS, va="center")
    ax.text(cx_dm[6], ry, "Sec. 12", fontfamily=gp._sans_family("bold"), fontsize=5.8, fontweight="bold", color=gp.TERRACOTTA, va="center")

    # Fig. 6 Card using pp2.plot_ablation_consistent (clean concise titles + wide left x-lim!)
    fig6_top = t_dm_top - t_dm_h - 0.009
    fig6_bot = 0.226
    gp.draw_card(ax, 0.068, fig6_bot, 0.864, fig6_top - fig6_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig6_top - 0.010, "Figura 6 · Ablación homogénea: ΔROC-AUC intraaño y ΔFN (pp) frente al baseline (22,0 %)",
            fontfamily=gp._sans_family("bold"), fontsize=6.75, fontweight="bold", color=gp.MOSS, va="top")

    p6_y = fig6_bot + 0.066
    p6_h = max(0.148, (fig6_top - fig6_bot) - 0.104)
    _, ax_fn6 = pp2.plot_ablation_consistent(
        fig,
        rect_auc=[0.228, p6_y, 0.318, p6_h],
        rect_fn=[0.592, p6_y, 0.318, p6_h],
        gp=gp,
        data=data,
        edition=edition,
        title_a="A. Impacto en AUC intraaño (ΔAUC)",
        title_b="B. Aumento de falsos negativos (ΔFN pp)",
    )
    ax_fn6.set_xlim(-11.0, 47.0)
    _draw_wrapped(
        gp, ax, 0.086, fig6_bot + 0.032,
        "Figura 6. Comparación estrictamente homogénea en todos los bloques: (A) caída del ROC-AUC intraaño "
        "(sept–dic) y (B) incremento de falsos negativos (< 25 %) respecto al baseline calibrado (22,0 %). "
        "* La lluvia acumulada exhibe colinealidad con humedad/choque en AUC, pero retirarla eleva FN en +2,2 pp.",
        max_width=0.828, fontsize=6.4, color=gp.MUTED, is_sans=True, linespacing=1.15,
    )

    # Bottom Biological & Engineering Interpretation Card
    c6_top = fig6_bot - 0.008
    c6_bot = 0.070
    c6_h = c6_top - c6_bot
    gp.draw_card(ax, 0.068, c6_bot, 0.864, c6_h, facecolor=gp.WARM, edgecolor=gp.TERRACOTTA, lw=0.85, radius=0.010)
    ax.text(0.086, c6_top - 0.009, "Lectura física de las interacciones dinámicas y contribución de cada módulo",
            fontfamily=gp._sans_family("bold"), fontsize=6.85, fontweight="bold", color=gp.TERRACOTTA, va="top")
    ax.plot([0.086, 0.914], [c6_top - 0.023, c6_top - 0.023], color=gp.RULE, lw=0.6)
    c6_txt = _pub_or_int(
        edition,
        "• Calibración LOYO (-0,071 intraaño; FN 22,0 % -> 57,1 %): es la pieza crítica contra brotes perdidos; volver "
        "a umbrales teóricos rígidos provoca un colapso de sensibilidad (+35,1 pp FN). El choque térmico lidera la "
        "discriminación otoñal aislada (0,616; -0,022 LOO) y la temperatura del suelo manda en el ciclo anual (-0,079).\n"
        "• Por qué «sin lluvia acumulada*» (+0,005 ot.) y «sin estaciones de sierra» (+0,014 an.) no implican redundancia: "
        "en el primer caso, la humedad edáfica y el choque comparten señal pluvial, pero retirar la memoria de lluvia sube "
        "los FN (+2,2 pp). En el segundo, la rejilla global acierta el contraste verano–invierno pero pierde precisión "
        "otoñal (-0,010) y acoplada (-0,005); en 488 mapas reales (Sec. 12), el Motor V3 recorta el error P95 en un 48 %.",
        "• Calibración LOYO (-0,071 intraaño; FN 22,0 % -> 57,1 %): volver a parámetros rígidos de literatura dispara "
        "los falsos negativos en +35,1 pp. Dentro del otoño, el choque térmico (8–22 d) es el predictor líder (0,616 "
        "aislada; -0,022 LOO), mientras la temperatura del suelo (5 d) gobierna el ciclo anual (-0,079; FN -> 30,8 %).\n"
        "• Colinealidad en API-25 y trade-off anual sin AEMET: retirar API-25 sube +0,005 intraaño por solape con "
        "humedad y choque, pero degrada FN (+2,2 pp). Sin AEMET el suavizado de ERA5-Land infla el contraste estacional "
        "(+0,014 anual) mientras falla en las semanas otoñales (-0,010) y acopladas (-0,005); en 488 mapas (Sec. 12), "
        "el salto V1 -> V3 con las 8 estaciones recorta el error P95 de 14,57 a 7,62 pts y los picos perdidos de 53 a 21.",
    )
    _fit_wrapped_in_box(
        gp, ax, 0.086, c6_top - 0.029, 0.828, c6_h - 0.035, c6_txt,
        candidates=((6.60, 1.15), (6.35, 1.14), (6.10, 1.12), (5.85, 1.10)),
        color=gp.SOFT, para_gap=0.0045,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 12 — SEC. 9: ERROR ANALYSIS & 8-STATION OROGRAPHIC AUDIT (4 PROVS.)
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 12, total_pages, "9. Auditoría orográfica en 8 estaciones")
    y = gp.draw_section_head(
        ax, 0.916, "9",
        "Análisis de errores y auditoría orográfica de ocho estaciones",
        "Por qué las rejillas meteorológicas fallan en sierra: efecto Foehn e inversión nocturna en 4 provincias",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "Del diagnóstico de 49 falsos negativos a la auditoría física de 7.112 pares en 4 provincias",
        "Al auditar uno a uno los 49 falsos negativos (< 25 %) del prototipo base, descubrimos que el 63 % (31/49) "
        "procedía del sesgo pluviométrico de la rejilla meteorológica gruesa (Fig. 7A). Extendimos la auditoría a las "
        "8 estaciones oficiales de montaña que cubren las cuatro provincias (n = 7.112 pares diarios +1..+7 d; archivo "
        "de 10 años al 98,8 %). Los resultados destapan dos fallos físicos sistemáticos que ninguna calibración ciega "
        "puede ocultar: asimetría pluviométrica Foehn (+37 % a -49 %) e inversión térmica nocturna en valles.",
        accent=gp.CRIMSON, fontsize=6.9, linespacing=1.18,
    )

    # Fig. 7 Card: Left = FN Anatomy (EXACT top-to-bottom label order!), Right = 8-station rain deviation
    fig7_top = y
    fig7_bot = 0.506
    gp.draw_card(ax, 0.068, fig7_bot, 0.864, fig7_top - fig7_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig7_top - 0.010, "Figura 7 · Causas de los 49 FN iniciales y sesgo de lluvia observado en 8 estaciones",
            fontfamily=gp._sans_family("bold"), fontsize=6.8, fontweight="bold", color=gp.MOSS, va="top")

    p7_y = fig7_bot + 0.062
    p7_h = max(0.148, (fig7_top - fig7_bot) - 0.098)
    ax_fn = gp.plot_fn_anatomy(fig, [0.180, p7_y, 0.292, p7_h], data, title="A. Anatomía de 49 FN (< 25 %)")
    if edition == "public":
        # IMPORTANT: gp.plot_fn_anatomy sets yticks=[3, 2, 1, 0] (top-to-bottom: 31, 14, 2, 2)!
        ax_fn.set_yticklabels(
            ["Lluvia acumulada\n(rejilla global)", "Árbol huésped\n(mapa forestal)", "Choque térmico\n(rejilla global)", "Altitud\n(relieve base)"],
            fontfamily=gp._sans_family(), fontsize=6.05, color=gp.SOFT,
        )
    _plot_8station_rain_deviation(fig, [0.600, p7_y, 0.312, p7_h], gp, data, edition=edition)

    _draw_wrapped(
        gp, ax, 0.086, fig7_bot + 0.030,
        "Figura 7. (A) El 63 % de los fallos iniciales (31/49) procede de la lluvia estimada en rejilla global. "
        "(B) Auditoría sobre 7.112 pares (+1..+7 d) en las 8 estaciones de montaña: barlovento subestimado hasta "
        "+37,1 % (Alto Guadarrama) y sotavento sobreestimado hasta -46,8 % (Gredos; Sierra Oeste en recalibración con estación 3338).",
        max_width=0.828, fontsize=6.35, color=gp.MUTED, is_sans=True, linespacing=1.15,
    )

    # Table 7: All 8 mountain stations across 4 provinces
    t7_top = fig7_bot - 0.021
    ax.text(
        0.068, t7_top + 0.005,
        "Tabla 7 · Auditoría física de las 8 estaciones de montaña en 4 provincias (cobertura 10 años + n = 7.112 pares)",
        fontfamily=gp._sans_family("bold"), fontsize=6.75, fontweight="bold", color=gp.INK, va="bottom",
    )
    t7_step = 0.0212
    t7_h = 0.023 + 9 * t7_step + 0.005
    gp.draw_card(ax, 0.068, t7_top - t7_h, 0.864, t7_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)
    _draw_table_header(
        ax, t7_top, 0.023,
        [
            (0.076, "Comarca y estación oficial", "left"),
            (0.352, "Cota", "left"),
            (0.415, "Cob. 10a", "left"),
            (0.495, "Desv. lluvia", "left"),
            (0.605, "Sesgo T_min", "left"),
            (0.710, "Hel. perd.", "left"),
            (0.805, "Régimen físico", "left"),
        ],
        gp, fs=5.7,
    )

    st8_specs = [
        ("alto_guadarrama", _pub_or_int(edition, "Alto Guadarrama · Pto. Navacerrada (M)", "Alto Guadarrama · Navacerrada [2462]"),
         "1.894 m", "100,0 %", "Cumbre barlovento"),
        ("guadarrama_lozoya", _pub_or_int(edition, "Lozoya–Morcuera · Rascafría (M)", "Lozoya–Morcuera · Rascafría [3104Y]"),
         "1.159 m", "99,0 %", "Barlov. + valle inv."),
        ("soria_urbion", _pub_or_int(edition, "Pinares de Urbión · Vinuesa (SO)", "Pinares de Urbión · Vinuesa [2005Y]"),
         "1.218 m", "99,6 %", "Barlov. + valle inv."),
        ("soria_pinar_grande", _pub_or_int(edition, "Pinar Grande · Soria (SO)", "Pinar Grande · Soria [2030]"),
         "1.082 m", "100,0 %", "Meseta continental"),
        ("sierra_rincon", _pub_or_int(edition, "Sierra del Rincón · Buitrago (M)", "Sierra del Rincón · Buitrago [3110C]"),
         "998 m", "92,1 %", "Foehn + valle inv."),
        ("segovia_montes", _pub_or_int(edition, "Montes de Segovia · Segovia (SG)", "Montes de Segovia · Segovia [2465]"),
         "1.005 m", "100,0 %", "Sombra Foehn N/O"),
        ("avila_gredos", _pub_or_int(edition, "Gredos–El Tiemblo · Ávila (AV)", "Gredos–El Tiemblo · Ávila [2444]"),
         "1.130 m", "100,0 %", "Foehn + valle inv."),
        ("sierra_oeste", _pub_or_int(edition, "Sierra Oeste · Robledo Chavela (M)", "Sierra Oeste · Robledo [3338]"),
         "770 m", "100,0 %", "Sotavento / piedem."),
    ]
    ry = t7_top - 0.034
    for idx_8, (zk, zlbl, zelv, zcov, zreg) in enumerate(st8_specs):
        if idx_8 > 0:
            ax.plot([0.076, 0.924], [ry + t7_step * 0.50, ry + t7_step * 0.50], color="#EFECE3", lw=0.45)
        bm = bz_audit[zk]["models"]["best_match"]
        ratio_v = float(bm["orographic_rain_ratio"])
        dev_pct = (ratio_v - 1.0) * 100.0
        tmin_b = float(bm["temp_min"]["bias"])
        missed_f = (1.0 - float(bm["frost_le0c"]["recall"])) * 100.0
        is_inv = tmin_b >= 2.0

        ax.text(0.076, ry, zlbl, fontfamily=gp._sans_family("bold"), fontsize=5.8, fontweight="bold", color=gp.INK, va="center")
        ax.text(0.352, ry, zelv, fontfamily=gp._sans_family(), fontsize=5.7, color=gp.SOFT, va="center")
        ax.text(0.415, ry, zcov, fontfamily=gp._sans_family(), fontsize=5.7, color=gp.MOSS, va="center")
        dev_str = f"{gp.fmt_signed_es(dev_pct, 1)} % ({gp.fmt_es(ratio_v, 2)}×)"
        dev_col = gp.TERRACOTTA if dev_pct > 10 else (gp.OCEAN if dev_pct < -10 else gp.MUTED)
        ax.text(0.495, ry, dev_str, fontfamily=gp._sans_family("bold"), fontsize=5.7, fontweight="bold", color=dev_col, va="center")
        tb_str = f"{gp.fmt_signed_es(tmin_b, 2)} °C"
        ax.text(0.605, ry, tb_str, fontfamily=gp._sans_family("bold" if is_inv else "normal"), fontsize=5.7,
                fontweight="bold" if is_inv else "normal", color=gp.CRIMSON if is_inv else gp.SOFT, va="center")
        ax.text(0.710, ry, f"{gp.fmt_es(missed_f, 1)} %", fontfamily=gp._sans_family("bold" if missed_f >= 80 else "normal"),
                fontsize=5.7, fontweight="bold" if missed_f >= 80 else "normal",
                color=gp.CRIMSON if missed_f >= 80 else gp.SOFT, va="center")
        ax.text(0.805, ry, zreg, fontfamily=gp._sans_family(), fontsize=5.6, color=gp.MUTED, va="center")
        ry -= t7_step

    ax.plot([0.072, 0.928], [ry + t7_step * 0.50, ry + t7_step * 0.50], color=gp.BORDER, lw=0.8)
    ax.add_patch(Rectangle((0.070, ry - t7_step * 0.44), 0.860, t7_step * 0.90, facecolor=gp.WARM, edgecolor="none", alpha=0.88))
    ax.text(0.076, ry, "RESUMEN 8 ESTACIONES (n = 7.112 pares)", fontfamily=gp._sans_family("bold"), fontsize=5.75, fontweight="bold", color=gp.INK, va="center")
    ax.text(0.352, ry, "770–1.894", fontfamily=gp._sans_family("bold"), fontsize=5.65, fontweight="bold", color=gp.SOFT, va="center")
    ax.text(0.415, ry, "98,8 %", fontfamily=gp._sans_family("bold"), fontsize=5.75, fontweight="bold", color=gp.MOSS, va="center")
    ax.text(0.495, ry, "+37 a -49 %", fontfamily=gp._sans_family("bold"), fontsize=5.7, fontweight="bold", color=gp.TERRACOTTA, va="center")
    ax.text(0.605, ry, "+2,0..+3,8 °C", fontfamily=gp._sans_family("bold"), fontsize=5.7, fontweight="bold", color=gp.CRIMSON, va="center")
    ax.text(0.710, ry, "85–96 % valle", fontfamily=gp._sans_family("bold"), fontsize=5.65, fontweight="bold", color=gp.CRIMSON, va="center")
    ax.text(0.805, ry, "Corr. Sec. 12", fontfamily=gp._sans_family("bold"), fontsize=5.6, fontweight="bold", color=gp.OCEAN, va="center")

    # Bottom Foehn Physics, Field Consequence & Limitations Card (cross-ref Sec. 16 for GPS!)
    lim_top = t7_top - t7_h - 0.008
    lim_bot = 0.070
    lim_h = lim_top - lim_bot
    gp.draw_card(ax, 0.068, lim_bot, 0.864, lim_h, facecolor=gp.WARM, edgecolor=gp.CRIMSON, lw=0.85, radius=0.009)
    ax.text(0.086, lim_top - 0.009, "Física del efecto Foehn, heladas perdidas en valle y consecuencias en campo",
            fontfamily=gp._sans_family("bold"), fontsize=6.85, fontweight="bold", color=gp.CRIMSON, va="top")
    ax.plot([0.086, 0.914], [lim_top - 0.023, lim_top - 0.023], color=gp.RULE, lw=0.6)
    lim_txt = (
        "• Asimetría Foehn y consecuencias operativas: al suavizar cordilleras de 2.000 m, las previsiones estándar "
        "subestiman hasta +37 % la lluvia real en cabeceras expuestas (Navacerrada, Lozoya, Urbión) provocando "
        "picos del índice no anticipados, mientras sobreestiman 38–47 % a sotavento (Rincón, Segovia, Gredos; Sierra Oeste en recalibración) "
        "generando avisos >=65 % no sostenidos. En 10.928 días previos de Madrid, Navacerrada llegó a +79 % de lluvia otoñal real.\n"
        "• Inversión nocturna en cuatro valles (Lozoya, Urbión, Rincón, Gredos): en noches anticiclónicas el aire frío "
        "drena hacia el fondo de valle creando un sesgo cálido de +2,0 a +3,8 °C que oculta el 85–96 % de las heladas "
        "(<= 0 °C) capaces de congelar el brote. Su corrección física (F1 heladas 3,0–6,1×) se valida en la Sección 12.\n"
        "• Alcance y referencias cruzadas: el efecto del error posicional GPS en ciencia ciudadana (50 m -> ventana local: "
        "+0,116 AUC) y la degradación GNSS bajo dosel forestal se auditan de forma dedicada en la Sección 16."
    )
    _fit_wrapped_in_box(
        gp, ax, 0.086, lim_top - 0.029, 0.828, lim_h - 0.035, lim_txt,
        candidates=((6.50, 1.15), (6.25, 1.13), (6.00, 1.12), (5.75, 1.10)),
        color=gp.SOFT, para_gap=0.0040,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 13 — SEC. 10: ITERATIVE IMPROVEMENT (LOYO [A]/[B]/[D] & GPS CURVE)
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 13, total_pages, "10. Mejora iterativa: LOYO y curva GPS")
    y = gp.draw_section_head(
        ax, 0.916, "10",
        "Mejora iterativa: calibración LOYO y curva GPS privada",
        "De parámetros teóricos a calibración fuera de muestra [A]->[B]->[D] y memoria privada N = 0..64",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "Cómo dos palancas independientes eliminan falsos negativos y personalizan cada rodal",
        "Con el sesgo orográfico de la Sección 9 diagnosticado, cuantificamos dos mejoras sucesivas sin fuga de datos: "
        "(1) sustituir la lluvia de rejilla por estaciones reales de sierra recalibrando seis parámetros físicos en "
        "16 temporadas LOYO (v0.0 -> v0.2), y (2) medir cómo progresa la precisión espacial al acumular entre 0 y 64 "
        "chinchetas privadas en el dispositivo (v0.3, 50 particiones Monte Carlo). Contrastar [A], [B] y [D] en la "
        "Tabla 8 resuelve por qué la lluvia real casi duplica el peso útil del disparo pluvial-térmico frente a [B].",
        accent=gp.MOSS, fontsize=6.9, linespacing=1.18,
    )

    # Fig. 8 Card
    fig8_top = y
    fig8_bot = 0.502
    gp.draw_card(ax, 0.068, fig8_bot, 0.864, fig8_top - fig8_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig8_top - 0.010, "Figura 8 · Progresión experimental [A]->[D] (16 años LOYO) y curva de memoria GPS privada",
            fontfamily=gp._sans_family("bold"), fontsize=6.8, fontweight="bold", color=gp.MOSS, va="top")

    p8_y = fig8_bot + 0.066
    p8_h = max(0.156, (fig8_top - fig8_bot) - 0.102)
    ax_reg = gp.plot_regime_progression(
        fig, [0.112, p8_y, 0.365, p8_h], data,
        title="A. Regímenes [A] a [D] (LOYO 16 años)",
    )
    if edition == "public":
        ax_reg.set_xticklabels(["Temp.\nanual", "Temp.\nintraaño", "Acoplado\n(local)", "Tasa FN\n(< 25 %)"],
                               fontfamily=gp._sans_family(), fontsize=6.1, color=gp.SOFT)
        leg_r = ax_reg.get_legend()
        if leg_r is not None:
            for lt, nt in zip(leg_r.get_texts(), ["[A] Base rejilla", "[B] LOYO rejilla", "[C] Estac. + rejilla", "[D] Estac. + LOYO"]):
                lt.set_text(nt)

    ax_gps = gp.plot_gps_learning_curve(
        fig, [0.556, p8_y, 0.348, p8_h], data,
        title="B. Curva empírica GPS (50 cortes MC)",
    )
    if edition == "public":
        leg_g = ax_gps.get_legend()
        if leg_g is not None:
            for lt in leg_g.get_texts():
                if "350" in lt.get_text():
                    lt.set_text("Solo nichos gemelos (remotos)")

    fig8_cap = _pub_or_int(
        edition,
        "Figura 8. (A) Progresión LOYO (n = 91): anclar estaciones de montaña [D] frente a LOYO sobre rejilla [B] "
        "restaura el peso de lluvia y choque térmico, elevando el AUC intraaño a 0,627 y bajando FN de 54,9 % a 22,0 %. "
        "(B) Al crecer N de 0 a 64 pines privados, el ROC-AUC en citas no vistas sube de 0,715 a 0,751 (Top-15 %: 41,0 -> 45,4 %).",
        "Figura 8. (A) Progresión LOYO (n = 91): al pasar de LOYO sobre ERA5 [B] a estaciones AEMET [D], el peso "
        "conjunto de API-25 y choque térmico casi se duplica (0,24 -> 0,40), elevando el AUC intraaño a 0,627 y bajando "
        "FN de 54,9 % a 22,0 %. (B) De N = 0 a 64 pines privados, el AUC no visto sube de 0,715 a 0,751 (Top-15 %: 41,0 -> 45,4 %).",
    )
    _draw_wrapped(gp, ax, 0.086, fig8_bot + 0.034, fig8_cap, max_width=0.828, fontsize=6.4, color=gp.MUTED, is_sans=True, linespacing=1.15)

    # Table 8 FULL WIDTH ([A] vs [B] vs [D] — ZERO contradictions, NDA-redacted in public!)
    t8_top = fig8_bot - 0.021
    ax.text(
        0.068, t8_top + 0.005,
        _pub_or_int(
            edition,
            "Tabla 8 · Evolución física [A] Literatura vs. [B] LOYO-Reanálisis vs. [D] LOYO-Estaciones (valores exactos bajo NDA)",
            "Tabla 8 · Evolución exacta de hiperparámetros LOYO: [A] Literatura vs. [B] LOYO-ERA5 vs. [D] LOYO-AEMET",
        ),
        fontfamily=gp._sans_family("bold"), fontsize=6.7, fontweight="bold", color=gp.INK, va="bottom",
    )
    t8_step = 0.0228
    t8_h = 0.023 + 7 * t8_step + 0.005
    gp.draw_card(ax, 0.068, t8_top - t8_h, 0.864, t8_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)

    cx_8 = [0.076, 0.270, 0.422, 0.585, 0.745]
    _draw_table_header(
        ax, t8_top, 0.023,
        [
            (cx_8[0], "Parámetro ecofisiológico", "left"),
            (cx_8[1], "[A] Literatura", "left"),
            (cx_8[2], _pub_or_int(edition, "[B] LOYO rejilla", "[B] LOYO-ERA5"), "left"),
            (cx_8[3], _pub_or_int(edition, "[D] LOYO estaciones", "[D] LOYO-AEMET"), "left"),
            (cx_8[4], "Significado biológico", "left"),
        ],
        gp, fs=5.7,
    )

    if edition == "internal":
        t8_rows = [
            ("Decaimiento API (λ)", "0,065 d^-1 (~11 d)", "0,030 d^-1 (~23 d)", "0,030 d^-1 (~23 d)", "Retención en mantillo"),
            ("Intercepción máx. (FCC)", "2,4 mm/día", "1,2 mm/día", "1,2 mm/día", "Escorrentía cortical"),
            ("Suelo hídrico (api_floor)", "10^-6", "0,12", "0,12", "Refugio en vaguadas"),
            ("Ventana pulso lluvia", "10–20 días", "10–20 días", "8–22 días", "Latencia del micelio"),
            ("Disparo lluvia efectiva", "12–40 mm", "12–40 mm", "4–24 mm", "Lluvia útil real sierra"),
            ("Corte helada (T_min,5d)", "2,0 °C", "2,0 °C", "2,5 °C", "Freno de primordios"),
            ("Pesos (T / Hum / API / Ch.)", "32/28/22/18 (40%)", "40/36/12/12 (24%)", "34/26/18/22 (40%)", "Lluvia+Ch.: 24 -> 40 %"),
        ]
    else:
        t8_rows = [
            ("Persistencia hídrica suelo", "Rápida (~11 d)", "Ampliada (LOYO)", "Reservado NDA (~23 d)", "Retención en mantillo"),
            ("Intercepción por copas", "Alta (dosel denso)", "Reducida (LOYO)", "Reservado NDA", "Escorrentía cortical"),
            ("Suelo mínimo de humedad", "Casi nulo (rígido)", "Amortiguado (LOYO)", "Reservado NDA", "Refugio en vaguadas"),
            ("Ventana pulso de lluvia", "Estrecha (base)", "Sin recalibrar", "Ampliada (LOYO / NDA)", "Latencia del micelio"),
            ("Umbral lluvia efectiva", "Exigente (base)", "Rejilla ruidosa", "Calibrado sierra (NDA)", "Lluvia útil real sierra"),
            ("Sensibilidad a heladas", "Umbral teórico", "Umbral teórico", "Reforzada (LOYO / NDA)", "Freno de primordios"),
            ("Balance T/Hum vs Lluvia+Ch.", "Base equilibrada", "Cae peso pluvial", "Restaura lluvia+choque", "Señal real ~1,7× vs [B]"),
        ]

    ry = t8_top - 0.035
    for idx_8, (p_n, p_a, p_b, p_d, p_bio) in enumerate(t8_rows):
        if idx_8 > 0:
            ax.plot([0.076, 0.924], [ry + t8_step * 0.50, ry + t8_step * 0.50], color="#EFECE3", lw=0.45)
        is_last = idx_8 == len(t8_rows) - 1
        if is_last:
            ax.add_patch(Rectangle((0.070, ry - t8_step * 0.44), 0.860, t8_step * 0.90, facecolor=gp.WARM, edgecolor="none", alpha=0.88))
        ax.text(cx_8[0], ry, p_n, fontfamily=gp._sans_family("bold" if is_last else "normal"), fontsize=5.9,
                fontweight="bold" if is_last else "normal", color=gp.INK, va="center")
        ax.text(cx_8[1], ry, p_a, fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED, va="center")
        ax.text(cx_8[2], ry, p_b, fontfamily=gp._sans_family("bold" if is_last else "normal"), fontsize=5.8,
                fontweight="bold" if is_last else "normal", color=gp.OCEAN if is_last else gp.SOFT, va="center")
        ax.text(cx_8[3], ry, p_d, fontfamily=gp._sans_family("bold"), fontsize=5.8, fontweight="bold",
                color=gp.TERRACOTTA, va="center")
        ax.text(cx_8[4], ry, p_bio, fontfamily=gp._sans_family("bold" if is_last else "normal"), fontsize=5.75,
                fontweight="bold" if is_last else "normal", color=gp.MOSS if is_last else gp.MUTED, va="center")
        ry -= t8_step

    # Bottom Biological Interpretation & GPS 83% / 17% Card
    b10_top = t8_top - t8_h - 0.008
    b10_bot = 0.070
    b10_h = b10_top - b10_bot
    gp.draw_card(ax, 0.068, b10_bot, 0.864, b10_h, facecolor=gp.WARM, edgecolor=gp.MOSS, lw=0.85, radius=0.009)
    ax.text(0.086, b10_top - 0.009, "Interpretación ecofisiológica: mantillo (~23 d), resolución [B]->[D] y memoria GPS",
            fontfamily=gp._sans_family("bold"), fontsize=6.85, fontweight="bold", color=gp.MOSS, va="top")
    ax.plot([0.086, 0.914], [b10_top - 0.023, b10_top - 0.023], color=gp.RULE, lw=0.6)
    b10_txt = _pub_or_int(
        edition,
        "• Vida media de humedad en mantillo (~23 días) y disparo real de lluvia: el mantillo de acículas y hojarasca "
        "conserva agua útil durante más de tres semanas, y el escurrimiento por troncos modera la pérdida por copas.\n"
        "• Por qué [D] corrige la anomalía de [B]: cuando LOYO solo dispone de lluvia de rejilla global ([B]), el ruido "
        "orográfico obliga al optimizador a degradar el peso pluvial y depender de temperatura. Al inyectar lluvia real "
        "de estaciones de sierra ([D]), el bloque pluvial y de choque térmico recupera protagonismo causal, elevando el "
        "AUC intraaño a 0,627 y recortando los falsos negativos del 54,9 % al 22,0 % sin sobreajuste.\n"
        "• Descomposición GPS (Fig. 8B · 83 % micelio local / 17 % nicho gemelo): al escalar de 0 a 64 chinchetas "
        "privadas, el AUC en citas ocultas sube de 0,715 a 0,751 (+0,036; banda p10–p90: 0,703–0,801) frente a +0,006 "
        "en la ablación solo nichos remotos (0,715 -> 0,721), confirmando que el 83 % proviene de localizar micelio perenne.",
        "• Vida media edáfica (~23 d; λ = 0,030 d^-1) y disparo real (4–24 mm): el mantillo de pinar y melojar retiene "
        "humedad más del doble que la hipótesis inicial (~11 d), y la lluvia efectiva de sierra activa primordios antes "
        "que los umbrales de rejilla.\n"
        "• Resolución causal [A] -> [B] -> [D] (peso lluvia + choque: 40 % -> 24 % -> 40 %): en [B] (LOYO-ERA5), el ruido "
        "orográfico de ERA5-Land forzó a desplomar el peso conjunto API-25 + choque al 24 % (12+12 %). Al sustituirlo por "
        "pluviómetros AEMET ([D]), LOYO restauró dicho peso al 40 % (18+22 %), subiendo intraaño a 0,627 y bajando FN a 22,0 %.\n"
        "• Descomposición GPS (Fig. 8B · 83 % / 17 %): de N = 0 a 64 pines, el AUC no visto pasa de 0,715 a 0,751 "
        "(+0,036; Top-15 %: 41,0 -> 45,4 %) frente a +0,006 en la ablación > 350 m (0,721): el 83 % refleja micelio perenne "
        "local (σ = 180 m) y el 17 % transferencia ecológica hacia laderas gemelas.",
    )
    _fit_wrapped_in_box(
        gp, ax, 0.086, b10_top - 0.029, 0.828, b10_h - 0.035, b10_txt,
        candidates=((6.55, 1.15), (6.30, 1.13), (6.05, 1.12), (5.80, 1.10)),
        color=gp.SOFT, para_gap=0.0042,
    )
    pages.append(fig)

    # =========================================================================
    # PAGE 14 — SEC. 11: MULTI-MODEL BENCHMARK VS 7 ALTERNATIVES (TABLE 9, FIG. 9)
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 14, total_pages, "11. Benchmark comparativo frente a 7 modelos")
    y = gp.draw_section_head(
        ax, 0.916, "11",
        "Benchmark comparativo frente a siete modelos alternativos",
        "Evaluación homogénea bajo LOYO (16 años, n = 91), auditoría de sobreajuste y diagnóstico causal",
    )

    y = _draw_context_intro(
        gp, ax, y,
        "Por qué el acoplado espacial por sí solo engaña sin auditar intraaño, FN y transferencia",
        "Contrastamos ocho sistemas sobre exactamente las mismas 91 citas, 1.365 fondos espaciales, 728 controles anuales "
        "y 492 controles otoñales: azar uniforme, heurística cota/mes, solo árbol huésped, Regresión Logística climática, "
        "Random Forest y Gradient Boosting (LOYO sobre 18 variables), y Boletáculo® v0.2 / v0.3. Un análisis riguroso "
        "exige leer juntas cuatro columnas de la Tabla 9: AUC intraaño, tasa FN, brecha Train − Test y generalización.",
        accent=gp.OCEAN, fontsize=6.9, linespacing=1.18,
    )

    # Explicit "Tabla 9" heading above gp.draw_benchmark_table
    ax.text(
        0.068, y,
        "Tabla 9 · Benchmark homogéneo de ocho modelos bajo validación LOYO estricta (16 años, n = 91)",
        fontfamily=gp._sans_family("bold"), fontsize=6.8, fontweight="bold", color=gp.INK, va="top",
    )
    y -= 0.013

    n_texts_before = len(ax.texts)
    y_after_bt = gp.draw_benchmark_table(ax, y, data, row_step=0.0212)
    if edition == "public":
        pub_bench_repl = {
            "Solo huésped arbóreo (MFE25)": "Solo árbol huésped (mapa forestal)",
            "Regresión logística sobre ERA5-Land": "Regresión logística (rejilla global)",
            "Boletáculo® v0.2 (MDT05 + AEMET + LOYO)": "Boletáculo® v0.2 (relieve + estac. + LOYO)",
        }
        for txt_obj in ax.texts[n_texts_before:]:
            raw_t = txt_obj.get_text()
            if raw_t in pub_bench_repl:
                txt_obj.set_text(pub_bench_repl[raw_t])

    # Explicit footnote explaining 0,705* directly below Tabla 9
    y_fn_note = y_after_bt - 0.005
    y_fn_end = _draw_wrapped(
        gp, ax, 0.068, y_fn_note,
        "* Nota Tabla 9: 0,705* corresponde al índice acoplado de Boletáculo® v0.3 con memoria GPS privada en "
        "dispositivo (N = 64) evaluado en 50 particiones Monte Carlo disjuntas (0,751 ROC-AUC espacial no visto; FN = 17,8 %).",
        max_width=0.864, fontsize=6.15, color=gp.MUTED, is_sans=True, style="italic", linespacing=1.15,
    )

    # Fig. 9 Card (with clean left margin so y-tick labels sit strictly inside card!)
    fig9_top = y_fn_end - 0.007
    fig9_bot = 0.270
    gp.draw_card(ax, 0.068, fig9_bot, 0.864, fig9_top - fig9_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig9_top - 0.009, "Figura 9 · Desempeño fuera de muestra frente a sobreajuste y falsos negativos (n = 91)",
            fontfamily=gp._sans_family("bold"), fontsize=6.7, fontweight="bold", color=gp.MOSS, va="top")

    p9_y = fig9_bot + 0.058
    p9_h = max(0.138, (fig9_top - fig9_bot) - 0.092)
    ax_b1 = gp.plot_benchmark_auc_bars(fig, [0.214, p9_y, 0.274, p9_h], data, use_math=(edition == "internal"))
    if edition == "public":
        clean_y_b = []
        for t in ax_b1.get_yticklabels():
            s = t.get_text()
            s = s.replace("Regresión logística ERA5", "Reg. logística global")
            s = s.replace("Solo huésped MFE25", "Solo huésped forestal")
            clean_y_b.append(s)
        ax_b1.set_yticklabels(clean_y_b, fontfamily=gp._sans_family(), fontsize=5.45, color=gp.INK)
    else:
        clean_y_i = [t.get_text().replace("Regresión logística ERA5", "Reg. logística ERA5") for t in ax_b1.get_yticklabels()]
        ax_b1.set_yticklabels(clean_y_i, fontfamily=gp._sans_family(), fontsize=5.45, color=gp.INK)

    gp.plot_benchmark_overfit_fn(fig, [0.582, p9_y, 0.326, p9_h], data)
    _draw_wrapped(
        gp, ax, 0.086, fig9_bot + 0.028,
        "Figura 9. (A) Boletáculo® v0.2/v0.3 lidera las métricas temporales (0,792 anual; 0,627 intraaño). "
        "(B) Random Forest y Gradient Boosting sufren brechas masivas (+0,235 y +0,221) y 93,4 % FN en RF.",
        max_width=0.828, fontsize=6.35, color=gp.MUTED, is_sans=True, linespacing=1.15,
    )

    # Killer Causal Argument Card
    kill_top = fig9_bot - 0.008
    kill_bot = 0.070
    kill_h = kill_top - kill_bot
    gp.draw_card(ax, 0.068, kill_bot, 0.864, kill_h, facecolor=gp.WARM, edgecolor=gp.TERRACOTTA, lw=0.9, radius=0.010)
    ax.text(0.086, kill_top - 0.009, "Diagnóstico causal: por qué colapsan las cajas negras pese a su aparente ventaja espacial",
            fontfamily=gp._sans_family("bold"), fontsize=6.8, fontweight="bold", color=gp.TERRACOTTA, va="top")
    ax.plot([0.086, 0.914], [kill_top - 0.023, kill_top - 0.023], color=gp.RULE, lw=0.6)
    kill_txt = (
        "1. Por qué el 0,0 % FN de Regresión Logística es un artefacto degenerado: al carecer de topografía y árbol "
        "huésped, asigna probabilidades casi constantes por encima del umbral (0,25) a todo el territorio; así evita "
        "falsos negativos a costa de alertar permanentemente, con discriminación espacial nula (0,500) y peor que el azar en otoño (0,491).\n"
        "2. La trampa de memorización en Random Forest y Gradient Boosting: en n = 91 alcanzan 1,000 y 0,989 en "
        "entrenamiento memorizando los mismos corredores viales y puertos madrileños repetidos año tras año (brecha "
        "+0,235 y +0,221). Esa memorización estática infla su acoplado en Madrid (0,765–0,768), pero colapsan al predecir "
        "cuándo brota el otoño (0,586 y 0,559 vs. 0,627; brecha intraaño +0,413 y +0,395) y descalibran alertas (93,4 % FN en RF).\n"
        "3. Prueba definitiva de generalización (puente a Sec. 13): un modelo que memoriza pistas de Madrid fracasa al "
        "cambiar de provincia; al restringirse a seis parámetros físicos con brecha nula (-0,001), Boletáculo® transfiere "
        "sin reentrenamiento a Castilla y León logrando 0,802 ROC-AUC zero-shot (+37,4 pts y 80,7 % en Top-30 %)."
    )
    _fit_wrapped_in_box(
        gp, ax, 0.086, kill_top - 0.029, 0.828, kill_h - 0.035, kill_txt,
        candidates=((6.50, 1.15), (6.25, 1.13), (6.00, 1.12), (5.75, 1.10)),
        color=gp.SOFT, para_gap=0.0040,
    )
    pages.append(fig)

    assert len(pages) == 14, f"Expected 14 pages in Part 1, built {len(pages)}"
    return pages
