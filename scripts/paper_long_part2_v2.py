#!/usr/bin/env python3
"""Boletaria Long Technical Monograph v2 — Part 2 (Pages 15–26 of 26).

Implements `build_long_part2(gp, pp2, data, edition="public", total_pages=26)`
producing exactly 12 publication-grade scientific monograph pages:
  - Page 15 (Sec. 12.1): Motor Meteorológico de Montaña I (3 horizontes, 10 años, +1..+7 d)
  - Page 16 (Sec. 12.2): Motor Meteorológico de Montaña II (n=600 hindcast & n=488 V1->V3)
  - Page 17 (Sec. 12.3): Motor Meteorológico de Montaña III (Foehn, heladas 2026, auto-auditoría)
  - Page 18 (Sec. 13):   Validación multicomarca (8 comarcas, Madrid + CyL zero-shot, n=169)
  - Page 19 (Sec. 14):   Privacidad absoluta y aprendizaje federado privado (two-world zero-leak)
  - Page 20 (Sec. 15.1): Boletáculo® Vision v2.0 I (10.997 fotos, adaptador 1,6 MB congelado)
  - Page 21 (Sec. 15.2): Boletáculo® Vision v2.0 II (Zero-Shot -> v1.0 -> v2.0, 11 clases)
  - Page 22 (Sec. 15.3): Boletáculo® Vision v2.0 III (matriz 11x11, Safety Gate, ablación, óptico)
  - Page 23 (Sec. 16):   Realidad de campo (afluencia, escudo 7 señales, Recolector+, GNSS)
  - Page 24 (Sec. 17):   Incertidumbre operativa, aprendizaje activo y memoria temporal
  - Page 25 (Sec. 18):   Evolución continua v0.0 -> v1.0 -> Vision v2.0 -> ∞ y hoja de ruta
  - Page 26 (Sec. 19):   Bibliografía académica, fuentes institucionales, ética y colofón
"""

from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle


# =============================================================================
# Local Layout & Formatting Utilities (Guaranteed Zero Overflow)
# =============================================================================
def _fmt_int_es(val: float) -> str:
    """Format an integer with Spanish dot thousands separator."""
    return f"{int(round(val)):,}".replace(",", ".")


def _draw_card_title(
    ax,
    gp,
    x: float,
    y: float,
    title: str,
    max_w: float,
    color: str,
    fontsize: float = 6.85,
) -> None:
    clean = gp._sanitize_public_text(title)
    fs = gp._fit_fontsize(clean, max_w, gp._sans_family("bold"), fontsize, weight="bold", min_fontsize=5.2)
    ax.text(
        x, y, clean,
        fontfamily=gp._sans_family("bold"), fontsize=fs, fontweight="bold",
        color=color, va="top", ha="left",
    )


def _fmt_es_half_up(val: float, decimals: int = 3) -> str:
    """Format floating point number with Spanish comma using round-half-up."""
    eps = 1e-12 if val >= 0 else -1e-12
    scale = 10 ** decimals
    rounded = np.floor(abs(val) * scale + 0.5 + 1e-12) / scale
    if val < 0 and rounded != 0:
        rounded = -rounded
    return f"{rounded:.{decimals}f}".replace(".", ",")


def _measure_real_wrapped_height(
    gp,
    text: str,
    max_width: float,
    fontsize: float,
    linespacing: float,
    para_gap: float,
    is_sans: bool,
    weight: str = "normal",
    style: str = "normal",
) -> Tuple[float, List[List[str]], float]:
    """Compute exact Matplotlib rendered height (calibrated on Iowan Old Style & Helvetica Neue)."""
    clean = gp._sanitize_public_text(text)
    fam = gp._sans_family(weight, style) if is_sans else gp._serif_family(weight, style)
    max_pt = max_width * (gp.A4_W * 72.0) * 0.96
    blocks = clean.split("\n")
    wrapped_blocks: List[List[str]] = []
    for blk in blocks:
        lines = gp._wrap_paragraph_pt(blk, max_pt, fam, fontsize, weight, style) if blk.strip() else [""]
        wrapped_blocks.append(lines)
    # Empirically calibrated exact Matplotlib multi-line heights:
    # Iowan Old Style (serif) = 1.365 -> 1.385 safety; Helvetica Neue (sans) = 1.165 -> 1.185 safety
    mult = 1.185 if is_sans else 1.385
    line_h = (fontsize * linespacing * mult) / (gp.A4_H * 72.0)
    total_h = sum(len(lines) * line_h for lines in wrapped_blocks)
    if len(wrapped_blocks) > 1:
        total_h += (len(wrapped_blocks) - 1) * para_gap
    return total_h, wrapped_blocks, line_h


def _draw_fitted_body(
    ax,
    gp,
    x: float,
    y_top: float,
    max_w: float,
    avail_h: float,
    text: str,
    preferred_fs: float = 7.15,
    preferred_ls: float = 1.24,
    color: str = None,
    para_gap: float = 0.0055,
    is_sans: bool = False,
    min_fs: float = 5.3,
) -> float:
    """Draw wrapped multi-paragraph body text with exact calibrated line heights (zero overlap & zero overflow)."""
    col = color or gp.SOFT
    fs, ls, pg = preferred_fs, preferred_ls, para_gap
    chosen_blocks: List[List[str]] = []
    chosen_lh = 0.0
    for step in range(22):
        cand_fs = max(min_fs, preferred_fs - step * 0.12)
        cand_ls = max(1.12, preferred_ls - step * 0.008)
        cand_pg = max(0.0035, para_gap - step * 0.00015)
        h_est, wblocks, lh = _measure_real_wrapped_height(
            gp, text, max_w, cand_fs, cand_ls, cand_pg, is_sans=is_sans,
        )
        chosen_blocks, chosen_lh = wblocks, lh
        if h_est <= avail_h:
            fs, ls, pg = cand_fs, cand_ls, cand_pg
            break
    else:
        fs, ls, pg = min_fs, 1.12, 0.0035
        _, chosen_blocks, chosen_lh = _measure_real_wrapped_height(
            gp, text, max_w, fs, ls, pg, is_sans=is_sans,
        )

    fam = gp._sans_family() if is_sans else gp._serif_family()
    cur_y = y_top
    for b_idx, lines in enumerate(chosen_blocks):
        ax.text(
            x, cur_y, "\n".join(lines),
            fontfamily=fam, fontsize=fs, color=col,
            linespacing=ls, va="top", ha="left",
        )
        cur_y -= len(lines) * chosen_lh
        if b_idx < len(chosen_blocks) - 1:
            cur_y -= pg
    return cur_y


def _draw_table_cell(
    ax,
    gp,
    x: float,
    y: float,
    text: str,
    max_w: float,
    fontsize: float = 5.9,
    weight: str = "normal",
    style: str = "normal",
    color: str = None,
    serif: bool = False,
    ha: str = "left",
) -> None:
    clean = gp._sanitize_public_text(text)
    fam = gp._serif_family(weight, style) if serif else gp._sans_family(weight, style)
    fs = gp._fit_fontsize(clean, max_w, fam, fontsize, weight=weight, style=style, min_fontsize=4.6)
    ax.text(
        x, y, clean,
        fontfamily=fam, fontsize=fs, fontweight=weight, fontstyle=style,
        color=color or gp.INK, va="center", ha=ha,
    )


# =============================================================================
# Main Builder: Pages 15–26 of 26
# =============================================================================
def build_long_part2(
    gp,
    pp2,
    data: Dict[str, object],
    edition: str = "public",
    total_pages: int = 26,
) -> List[Figure]:
    """Build Pages 15–26 of the 26-page Boletaria Long Technical Monograph."""
    is_int = (edition == "internal")
    pages: List[Figure] = []

    # Defensive non-mutating alias for paper_plots_v2 forgetting audit lookup
    vb_raw = data.get("vision_bench", {})
    if isinstance(vb_raw, dict) and "forgetting_audit_real_120" not in vb_raw and "forgetting_audit_real_n120" in vb_raw:
        data = {
            **data,
            "vision_bench": {**vb_raw, "forgetting_audit_real_120": vb_raw["forgetting_audit_real_n120"]},
        }

    # Unpack canonical verified datasets
    aa = data["aemet_audit"]
    hc = data["hindcast"]
    v3 = data["v3_aemet"]
    wb = data["wind_b"]
    oc = data["oro_cal"]
    la = data["live_audit"]
    zb = data["zones_bench"]
    fl = data["v04_studies"]["federated_learning"]
    s2_ft = data["v04_studies"]["fungitastic_transfer_learning"]["sentinel2_transfer_learning"]
    v2 = data["vision_v2"]
    v1 = data["vision_report"]
    vb = data["vision_bench"]
    integ = data["integrity"]
    mdemo = data["morcuera_demo"]
    v05 = data["v05_uncertainty"]

    # =========================================================================
    # PAGE 15 — SEC 12.1: MOTOR METEOROLOGICO DE MONTANA I (3 HORIZONTES, +1..+7 D)
    # =========================================================================
    med57 = aa["summary_medium_5_7d"]
    m_conv = med57["best_match"]
    m_phys = med57["ecmwf_ifs025"]
    m_ai = med57["ecmwf_aifs025_single"]
    m_bol = med57["boletaria_ensemble"]
    l6 = aa["by_lead"]["+6d"]
    l7 = aa["by_lead"]["+7d"]

    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 15, total_pages, "12.1 Motor Meteorológico de Montaña I")
    y = gp.draw_section_head(
        ax, 0.916, "12.1",
        "Motor Meteorológico de Montaña I: 3 horizontes y auditoría +1..+7 d",
        "Archivo físico de 10 años (98,8 % cobertura), memoria de sierra y ensamblado híbrido física + IA",
    )

    intro_p15 = (
        "Las previsiones meteorológicas generales se calculan sobre mallas atmosféricas de 9 a 25 km que alisan "
        "cumbres, puertos y vaguadas. En montaña ibérica esa simplificación provoca dos fallos graves: subestima o "
        "desplaza las lluvias orográficas y atenúa las heladas nocturnas de valle. Además, a partir de +4..+5 días vista "
        "el error de fase sinóptico crece con rapidez. Para resolver ambos cuellos de botella, el Motor Meteorológico "
        "de Montaña articula tres horizontes continuos apoyados en 8 estaciones físicas oficiales (28.888 / 29.224 "
        "comarca-días reales entre 2016 y 2025, 98,8 % de cobertura en ~3,5 MB) y auditados en n = 7.112 pares (+1..+7 d)."
    )
    if is_int:
        intro_p15 = (
            "Las rejillas globales (~9–25 km, ERA5/IFS/best_match) alisan cumbres y vaguadas de sierra, introduciendo "
            "errores orográficos de lluvia y sesgo cálido nocturno. A partir de +4..+5 d, los frentes divergen en fase. "
            "El Motor Meteorológico de Montaña (V3) integra tres horizontes sobre 8 estaciones AEMET (28.888 / 29.224 "
            "comarca-días en 2016–2025, 98,8 % real en ~3,5 MB SQLite) y se audita sobre n = 7.112 pares reales (+1..+7 d)."
        )
    y = gp.draw_context_intro(
        ax, y,
        "Por qué la micología de montaña exige un motor meteorológico en tres horizontes",
        intro_p15,
        accent=gp.TERRACOTTA, fontsize=7.2, linespacing=1.22,
    )

    y = pp2.draw_3horizon_weather_architecture(ax, y, gp, edition=edition)

    # Figura 10 card
    fig10_top = y
    fig10_bot = 0.362
    gp.draw_card(ax, 0.068, fig10_bot, 0.864, fig10_top - fig10_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    _draw_card_title(
        ax, gp, 0.086, fig10_top - 0.011,
        "Figura 10 · Error medio absoluto por horizonte (+1 a +7 d) frente a 8 estaciones físicas de montaña (n = 7.112 pares)",
        0.828, gp.MOSS, fontsize=6.7,
    )
    plot_h10 = max(0.145, (fig10_top - 0.044) - (fig10_bot + 0.064))
    pp2.plot_lead_time_curves_mountain(
        fig,
        [0.118, fig10_bot + 0.066, 0.358, plot_h10],
        [0.558, fig10_bot + 0.066, 0.352, plot_h10],
        gp, data, edition=edition,
    )
    cap10 = (
        f"Figura 10. Auditoría directa contra las 8 estaciones oficiales de montaña (n = 7.112 pares diarios). "
        f"La ventaja del Motor Boletaria se amplía al entrar en medio plazo (+5..+7 d, zona sombreada): a +6 d reduce el "
        f"MAE de T_med un -16,7 % ({gp.fmt_es(l6['best_match']['temp_mean']['mae'], 3)} -> "
        f"{gp.fmt_es(l6['boletaria_ensemble']['temp_mean']['mae'], 3)} °C) y a +7 d recorta el MAE de lluvia un -24,3 % "
        f"({gp.fmt_es(l7['best_match']['precip_mm']['mae'], 3)} -> {gp.fmt_es(l7['boletaria_ensemble']['precip_mm']['mae'], 3)} mm/d)."
    )
    _draw_fitted_body(ax, gp, 0.086, fig10_bot + 0.036, 0.828, 0.032, cap10, preferred_fs=6.6, preferred_ls=1.18, color=gp.MUTED, is_sans=True)

    # Tabla 10 (+5..+7 d, n = 3.048 pairs)
    y_t10 = fig10_bot - 0.010
    _draw_card_title(
        ax, gp, 0.068, y_t10,
        f"Tabla 10 · Auditoría meteorológica a medio plazo (+5..+7 d, n = {_fmt_int_es(m_conv['n'])} pares) frente a 8 estaciones físicas",
        0.864, gp.INK, fontsize=6.75,
    )
    y_t10 -= 0.014
    rows_t10 = [
        (
            "Previsión convencional" if not is_int else "Open-Meteo best_match (conv.)",
            m_conv, False, gp.MUTED, "Línea base",
        ),
        (
            "Modelo físico global" if not is_int else "ECMWF IFS 0,25° (físico NWP)",
            m_phys, False, gp.OCEAN,
            f"{gp.fmt_signed_es((m_phys['temp_mean']['mae'] - m_conv['temp_mean']['mae']) / m_conv['temp_mean']['mae'] * 100, 1)} % T / "
            f"{gp.fmt_signed_es((m_phys['precip_mm']['mae'] - m_conv['precip_mm']['mae']) / m_conv['precip_mm']['mae'] * 100, 1)} % P",
        ),
        (
            "Modelo neuronal global" if not is_int else "ECMWF AIFS 0,25° (IA global)",
            m_ai, False, gp.OCHRE,
            f"{gp.fmt_signed_es((m_ai['temp_mean']['mae'] - m_conv['temp_mean']['mae']) / m_conv['temp_mean']['mae'] * 100, 1)} % T / "
            f"{gp.fmt_signed_es((m_ai['precip_mm']['mae'] - m_conv['precip_mm']['mae']) / m_conv['precip_mm']['mae'] * 100, 1)} % P",
        ),
        (
            "Motor Boletaria (híbrido)" if not is_int else "Motor Boletaria (T 40/60 + P 75/25)",
            m_bol, True, gp.TERRACOTTA,
            "-11,0 % T · -21,9 % P · +31,9 % Hel.",
        ),
    ]
    rstep10 = 0.0235
    t10_h = 0.024 + len(rows_t10) * rstep10 + 0.006
    gp.draw_card(ax, 0.068, y_t10 - t10_h, 0.864, t10_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y_t10 - 0.022), 0.864, 0.022, facecolor=gp.WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y_t10 - 0.022, y_t10 - 0.022], color=gp.BORDER, lw=0.7)

    cx10 = [0.078, 0.342, 0.432, 0.522, 0.622, 0.706, 0.790]
    w10 = [0.256, 0.084, 0.084, 0.094, 0.078, 0.078, 0.136]
    hdrs10 = ["Modelo evaluado (+5..+7 d)", "T_med MAE", "T_min MAE", "Lluvia MAE", "Helada F1", "Lluv.>=3 F1", "Balance vs. base"]
    for xc, wc, ht in zip(cx10, w10, hdrs10):
        _draw_table_cell(ax, gp, xc, y_t10 - 0.011, ht, wc, fontsize=5.6, weight="bold", color=gp.MUTED)

    ry = y_t10 - 0.035
    for idx_r, (mlbl, md, is_hi, mcol, bal_txt) in enumerate(rows_t10):
        if idx_r > 0:
            ax.plot([0.074, 0.926], [ry + rstep10 * 0.50, ry + rstep10 * 0.50], color="#EFECE3", lw=0.5)
        if is_hi:
            ax.add_patch(Rectangle((0.070, ry - rstep10 * 0.44), 0.860, rstep10 * 0.88, facecolor=gp.WARM, edgecolor="none", alpha=0.88))
        wt = "bold" if is_hi else "normal"
        _draw_table_cell(ax, gp, cx10[0], ry, mlbl, w10[0], fontsize=6.05, weight=wt, color=mcol if is_hi else gp.INK)
        _draw_table_cell(ax, gp, cx10[1], ry, f"{gp.fmt_es(md['temp_mean']['mae'], 3)} °C", w10[1], fontsize=6.0, weight=wt, color=mcol if is_hi else gp.SOFT)
        _draw_table_cell(ax, gp, cx10[2], ry, f"{gp.fmt_es(md['temp_min']['mae'], 3)} °C", w10[2], fontsize=6.0, weight=wt, color=mcol if is_hi else gp.SOFT)
        _draw_table_cell(ax, gp, cx10[3], ry, f"{gp.fmt_es(md['precip_mm']['mae'], 3)} mm", w10[3], fontsize=6.0, weight=wt, color=gp.MOSS if is_hi else gp.SOFT)
        _draw_table_cell(ax, gp, cx10[4], ry, gp.fmt_es(md["frost_le0c"]["f1"], 3), w10[4], fontsize=6.0, weight="bold" if is_hi else "normal", color=gp.OCEAN if is_hi else gp.SOFT)
        _draw_table_cell(ax, gp, cx10[5], ry, gp.fmt_es(md["rain_ge3mm"]["f1"], 3), w10[5], fontsize=6.0, weight="bold" if is_hi else "normal", color=gp.MOSS if is_hi else gp.SOFT)
        _draw_table_cell(ax, gp, cx10[6], ry, bal_txt, w10[6], fontsize=5.6, weight="bold" if is_hi else "normal", color=mcol)
        ry -= rstep10

    # Bottom physical explanation card
    bot15_top = y_t10 - t10_h - 0.010
    bot15_h = bot15_top - 0.072
    gp.draw_card(ax, 0.068, 0.072, 0.864, bot15_h, facecolor=gp.WARM, edgecolor=gp.OCEAN, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.072), 0.007, bot15_h, facecolor=gp.OCEAN, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.088, bot15_top - 0.010,
        "Física de la divergencia a +4..+7 días y ventaja del ensamblado por variable",
        0.826, gp.OCEAN, fontsize=6.75,
    )
    if not is_int:
        phys_p15 = (
            "En el corto plazo (+1..+3 d), las previsiones convencionales de alta resolución resuelven bien la brisa y "
            "el paso inmediato de frentes; sin embargo, a partir de +4..+5 días la turbulencia baroclina induce errores "
            "de fase (adelantos o retrasos de 12–24 h en borrascas atlánticas) que multiplican el MAE diario de lluvia y "
            "temperatura. Los modelos neuronales globales amortiguan la varianza de fase en precipitación (-21,9 % MAE "
            "en conjunto), mientras que los modelos físicos globales preservan mejor la física radiativa nocturna de T_min "
            "y heladas (F1 0,511 frente a 0,379). Combinar ambos por variable captura simultáneamente la estabilidad "
            "pluviométrica y la sensibilidad térmica crítica para el choque de fructificación y la detección de heladas."
        )
    else:
        gc_p = hc["level1_meteorology_graphcast_paired_2025"]
        phys_p15 = (
            "A partir de +4..+5 d, los errores de fase baroclinos degradan rápidamente best_match (MAE lluvia 3,729 mm a +7 d). "
            "ECMWF AIFS atenúa la varianza de fase en frentes de lluvia (2,687 mm) mientras ECMWF IFS preserva mejor la "
            "dinámica nocturna de heladas (F1 0,511 vs. 0,466): el ensamblado por variable (T: 40 % AIFS + 60 % IFS; "
            "P: 75 % AIFS + 25 % IFS) logra el mínimo error conjunto en T_med (1,711 °C), T_min (2,539 °C) y lluvia (2,676 mm).\n"
            f"Nota NDA AIFS vs. GraphCast (emparejado 2025, n = 220 pares +5..+7 d): AIFS supera consistentemente a GFS GraphCast "
            f"en T_med ({gp.fmt_es(gc_p['ecmwf_aifs025_single']['pooled_5_to_7d']['temp_mean_mae_c'], 3)} vs. "
            f"{gp.fmt_es(gc_p['gfs_graphcast025']['pooled_5_to_7d']['temp_mean_mae_c'], 3)} °C), T_min "
            f"({gp.fmt_es(gc_p['ecmwf_aifs025_single']['pooled_5_to_7d']['temp_min_mae_c'], 3)} vs. "
            f"{gp.fmt_es(gc_p['gfs_graphcast025']['pooled_5_to_7d']['temp_min_mae_c'], 3)} °C), lluvia "
            f"({gp.fmt_es(gc_p['ecmwf_aifs025_single']['pooled_5_to_7d']['precip_mae_mm'], 3)} vs. "
            f"{gp.fmt_es(gc_p['gfs_graphcast025']['pooled_5_to_7d']['precip_mae_mm'], 3)} mm) y lluvia >=3 mm F1 "
            f"({gp.fmt_es(gc_p['ecmwf_aifs025_single']['pooled_5_to_7d']['rain_event_ge3mm']['f1'], 3)} vs. "
            f"{gp.fmt_es(gc_p['gfs_graphcast025']['pooled_5_to_7d']['rain_event_ge3mm']['f1'], 3)}), confirmando AIFS+IFS en producción."
        )
    _draw_fitted_body(ax, gp, 0.088, bot15_top - 0.028, 0.826, bot15_h - 0.036, phys_p15, preferred_fs=7.0, preferred_ls=1.22, color=gp.SOFT, para_gap=0.0025)
    pages.append(fig)

    # =========================================================================
    # PAGE 16 — SEC 12.2: IMPACTO EN MAPAS BOLETACULO (2 OTONOS, 4 PROVINCIAS)
    # =========================================================================
    hc_l1 = hc["level1_meteorology_full_2seasons"]
    hc_l2 = hc["level2_boletaculo_ecological_full_2seasons"]
    hc_bm = hc_l2["best_match"]
    hc_if = hc_l2["ecmwf_ifs025"]
    hc_hy = hc_l2["hybrid_var_t40_p75_aifs_ifs"]
    v3_s = v3["summary"]
    v3_z = v3["by_zone"]

    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 16, total_pages, "12.2 Impacto en mapas Boletáculo® (2 otoños)")
    y = gp.draw_section_head(
        ax, 0.916, "12.2",
        "Impacto del Motor de Montaña en mapas Boletáculo® (4 provincias)",
        "Dos benchmarks estrictamente independientes sobre 2 otoños completos: previsión pura (+7 d) e integral (V1 -> V3)",
    )

    intro_p16 = (
        "Para cuantificar sin ambigüedad cuánto mejora la decisión real del recolector, separamos dos estudios "
        "complementarios sobre dos otoños completos en Madrid, Soria, Segovia y Ávila: (A) un hindcast de previsión "
        "pura a +7 d (N = 1.848 pares meteo +5..+7 d; n = 600 mapas Boletáculo®), donde cambia únicamente el modelo "
        "de previsión manteniendo idéntica la memoria pasada; y (B) una validación integral extremo a extremo "
        "(n = 488 mapas V1 -> V3) frente a mapas de verdad terreno construidos con estaciones físicas reales de montaña."
    )
    y = gp.draw_context_intro(
        ax, y,
        "Separación rigurosa de los dos experimentos ecológicos (Estudio A: n = 600 · Estudio B: n = 488)",
        intro_p16,
        accent=gp.MOSS, fontsize=7.15, linespacing=1.21,
    )

    # Figura 11 card
    fig11_top = y
    fig11_bot = 0.492
    gp.draw_card(ax, 0.068, fig11_bot, 0.864, fig11_top - fig11_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    _draw_card_title(
        ax, gp, 0.086, fig11_top - 0.011,
        "Figura 11 · Fallos de decisión a +7 d en previsión pura (A, n = 600) y error P95 por provincia vs. estaciones (B, n = 488)",
        0.828, gp.TERRACOTTA, fontsize=6.65,
    )
    plot_h11 = max(0.148, (fig11_top - 0.044) - (fig11_bot + 0.064))
    pp2.plot_field_decisions_and_v3_impact(
        fig,
        [0.114, fig11_bot + 0.064, 0.362, plot_h11],
        [0.556, fig11_bot + 0.064, 0.354, plot_h11],
        gp, data, edition=edition,
    )
    cap11 = (
        f"Figura 11. (A) Estudio A (n = 600 mapas +7 d): las falsas alarmas (picos >= 65 %) bajan de {hc_bm['strong_bloom_p95_ge65']['fp']} a "
        f"{hc_hy['strong_bloom_p95_ge65']['fp']} (-52 %) y los picos >=65 % del índice no anticipados de {hc_bm['strong_bloom_p95_ge65']['fn']} a "
        f"{hc_hy['strong_bloom_p95_ge65']['fn']} (-55 %); validación cruzada dejando fuera cada provincia (LOZOCV) mejora en 4/4 provincias. "
        f"(B) Estudio B (n = 488): P95 MAE cae de {gp.fmt_es(v3_s['V1_standard_no_aemet']['p95_mae_pts'], 2)} a "
        f"{gp.fmt_es(v3_s['V3_motor_with_aemet']['p95_mae_pts'], 2)} pts (-48 %): Ávila {gp.fmt_es(v3_z['avila_gredos']['V1_standard_no_aemet']['p95_mae'], 2)}->{gp.fmt_es(v3_z['avila_gredos']['V3_motor_with_aemet']['p95_mae'], 2)}, "
        f"Madrid {gp.fmt_es(v3_z['guadarrama_lozoya']['V1_standard_no_aemet']['p95_mae'], 2)}->{gp.fmt_es(v3_z['guadarrama_lozoya']['V3_motor_with_aemet']['p95_mae'], 2)}, "
        f"Segovia {gp.fmt_es(v3_z['segovia_montes']['V1_standard_no_aemet']['p95_mae'], 2)}->{gp.fmt_es(v3_z['segovia_montes']['V3_motor_with_aemet']['p95_mae'], 2)}, "
        f"Soria {gp.fmt_es(v3_z['soria_urbion']['V1_standard_no_aemet']['p95_mae'], 2)}->{gp.fmt_es(v3_z['soria_urbion']['V3_motor_with_aemet']['p95_mae'], 2)}."
    )
    _draw_fitted_body(ax, gp, 0.086, fig11_bot + 0.036, 0.828, 0.033, cap11, preferred_fs=6.45, preferred_ls=1.16, color=gp.MUTED, is_sans=True)

    # Tabla 11: Unified 2-block table (Block A n=600, Block B n=488)
    y_t11 = fig11_bot - 0.009
    _draw_card_title(
        ax, gp, 0.068, y_t11,
        "Tabla 11 · Comparativa cuantitativa separada: Estudio A (previsión pura +7 d) y Estudio B (integral V1 -> V3 vs. estaciones)",
        0.864, gp.INK, fontsize=6.65,
    )
    y_t11 -= 0.013

    # Compute exact table rows from JSON
    t11_blocks = [
        (
            "BLOQUE A · Hindcast previsión pura +7 d (n = 600 mapas; meteo +5..+7 d N = 1.848: T_med 1,493->1,042 °C [-30,2 %], T_min 1,899->1,341 [-29,4 %], Lluvia 3,318->2,264 mm [-31,8 %], acum. 3 d 7,421->4,893–4,964 mm)",
            [
                ("A1. Previsión convencional" if not is_int else "A1. best_match (base)",
                 f"{gp.fmt_es(hc_bm['mean_suit_mae_pts'], 2)} pts", f"{gp.fmt_es(hc_bm['p95_sector_mae_pts'], 2)} pts",
                 f"{_fmt_int_es(hc_bm['optimal_ha_mae'])} ha",
                 f"{hc_bm['strong_bloom_p95_ge65']['fp']} / {hc_bm['strong_bloom_p95_ge65']['fn']}",
                 f"{gp.fmt_es(hc_bm['strong_bloom_p95_ge65']['precision']*100, 1)} / {gp.fmt_es(hc_bm['strong_bloom_p95_ge65']['recall']*100, 1)} %",
                 gp.fmt_es(hc_bm["strong_bloom_p95_ge65"]["f1"], 3), False, gp.MUTED),
                ("A2. Modelo físico global" if not is_int else "A2. ECMWF IFS 0,25°",
                 f"{gp.fmt_es(hc_if['mean_suit_mae_pts'], 2)} pts", f"{gp.fmt_es(hc_if['p95_sector_mae_pts'], 2)} pts",
                 f"{_fmt_int_es(hc_if['optimal_ha_mae'])} ha",
                 f"{hc_if['strong_bloom_p95_ge65']['fp']} / {hc_if['strong_bloom_p95_ge65']['fn']}",
                 f"{gp.fmt_es(hc_if['strong_bloom_p95_ge65']['precision']*100, 1)} / {gp.fmt_es(hc_if['strong_bloom_p95_ge65']['recall']*100, 1)} %",
                 gp.fmt_es(hc_if["strong_bloom_p95_ge65"]["f1"], 3), False, gp.OCEAN),
                ("A3. Motor Boletaria (+7 d)" if not is_int else "A3. Híbrido T40/60 + P75/25",
                 f"{gp.fmt_es(hc_hy['mean_suit_mae_pts'], 2)} (-14,9 %)", f"{gp.fmt_es(hc_hy['p95_sector_mae_pts'], 2)} (-19,5 %)",
                 f"{_fmt_int_es(hc_hy['optimal_ha_mae'])} (-32,8 %)",
                 f"{hc_hy['strong_bloom_p95_ge65']['fp']} / {hc_hy['strong_bloom_p95_ge65']['fn']} (-52/-55 %)",
                 f"{gp.fmt_es(hc_hy['strong_bloom_p95_ge65']['precision']*100, 1)} / {gp.fmt_es(hc_hy['strong_bloom_p95_ge65']['recall']*100, 1)} %",
                 _fmt_es_half_up(hc_hy["strong_bloom_p95_ge65"]["f1"], 3), True, gp.TERRACOTTA),
            ],
        ),
        (
            "BLOQUE B · Validación integral vs. estaciones reales de montaña (n = 488 mapas; 29 d: T_med 1,147->0,303 °C [-74 %], T_min 2,605->0,636 [-76 %], Lluvia 2,547->0,847 mm [-67 %])",
            [
                ("B1. V1 estándar sin estaciones",
                 f"{gp.fmt_es(v3_s['V1_standard_no_aemet']['mean_suit_mae_pts'], 2)} pts",
                 f"{gp.fmt_es(v3_s['V1_standard_no_aemet']['p95_mae_pts'], 2)} pts",
                 f"{_fmt_int_es(v3_s['V1_standard_no_aemet']['opt_ha_mae'])} ha",
                 f"{v3_s['V1_standard_no_aemet']['peak_ge65_fp']} / {v3_s['V1_standard_no_aemet']['peak_ge65_fn']}",
                 f"{gp.fmt_es(v3_s['V1_standard_no_aemet']['peak_ge65_precision_pct'], 1)} / {gp.fmt_es(v3_s['V1_standard_no_aemet']['peak_ge65_recall_pct'], 1)} %",
                 gp.fmt_es(v3_s["V1_standard_no_aemet"]["peak_ge65_f1"], 3), False, gp.MUTED),
                ("B2. Modelo físico sin estaciones" if not is_int else "B2. NWP IFS sin AEMET",
                 f"{gp.fmt_es(v3_s['NWP_ifs_no_aemet']['mean_suit_mae_pts'], 2)} pts",
                 f"{gp.fmt_es(v3_s['NWP_ifs_no_aemet']['p95_mae_pts'], 2)} pts",
                 f"{_fmt_int_es(v3_s['NWP_ifs_no_aemet']['opt_ha_mae'])} ha",
                 f"{v3_s['NWP_ifs_no_aemet']['peak_ge65_fp']} / {v3_s['NWP_ifs_no_aemet']['peak_ge65_fn']}",
                 f"{gp.fmt_es(v3_s['NWP_ifs_no_aemet']['peak_ge65_precision_pct'], 1)} / {gp.fmt_es(v3_s['NWP_ifs_no_aemet']['peak_ge65_recall_pct'], 1)} %",
                 gp.fmt_es(v3_s["NWP_ifs_no_aemet"]["peak_ge65_f1"], 3), False, gp.OCEAN),
                ("B3. V2 Motor híbrido sin estaciones",
                 f"{gp.fmt_es(v3_s['V2_motor_no_aemet']['mean_suit_mae_pts'], 2)} pts",
                 f"{gp.fmt_es(v3_s['V2_motor_no_aemet']['p95_mae_pts'], 2)} pts",
                 f"{_fmt_int_es(v3_s['V2_motor_no_aemet']['opt_ha_mae'])} ha",
                 f"{v3_s['V2_motor_no_aemet']['peak_ge65_fp']} / {v3_s['V2_motor_no_aemet']['peak_ge65_fn']}",
                 f"{gp.fmt_es(v3_s['V2_motor_no_aemet']['peak_ge65_precision_pct'], 1)} / {gp.fmt_es(v3_s['V2_motor_no_aemet']['peak_ge65_recall_pct'], 1)} %",
                 gp.fmt_es(v3_s["V2_motor_no_aemet"]["peak_ge65_f1"], 3), False, gp.OCHRE),
                ("B4. V3 Motor + estaciones reales",
                 f"{gp.fmt_es(v3_s['V3_motor_with_aemet']['mean_suit_mae_pts'], 2)} (-41 %)",
                 f"{gp.fmt_es(v3_s['V3_motor_with_aemet']['p95_mae_pts'], 2)} (-48 %)",
                 f"{_fmt_int_es(v3_s['V3_motor_with_aemet']['opt_ha_mae'])} (-38 %)",
                 f"{v3_s['V3_motor_with_aemet']['peak_ge65_fp']} / {v3_s['V3_motor_with_aemet']['peak_ge65_fn']} (FN -60 %)",
                 f"{gp.fmt_es(v3_s['V3_motor_with_aemet']['peak_ge65_precision_pct'], 1)} / {gp.fmt_es(v3_s['V3_motor_with_aemet']['peak_ge65_recall_pct'], 1)} %",
                 gp.fmt_es(v3_s["V3_motor_with_aemet"]["peak_ge65_f1"], 3), True, gp.MOSS),
            ],
        ),
    ]

    rstep11 = 0.0218
    sub_h11 = 0.0195
    t11_h = 0.022 + 2 * sub_h11 + 7 * rstep11 + 0.008
    gp.draw_card(ax, 0.068, y_t11 - t11_h, 0.864, t11_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y_t11 - 0.021), 0.864, 0.021, facecolor=gp.WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y_t11 - 0.021, y_t11 - 0.021], color=gp.BORDER, lw=0.7)

    cx11 = [0.076, 0.300, 0.415, 0.530, 0.642, 0.766, 0.878]
    w11 = [0.218, 0.110, 0.110, 0.106, 0.118, 0.106, 0.048]
    hdrs11 = ["Configuración evaluada", "Idon. med.", "P95 MAE", "Ha ópt. MAE", "FP / FN (>=65)", "Prec. / Rec.", "F1"]
    for xc, wc, ht in zip(cx11, w11, hdrs11):
        _draw_table_cell(ax, gp, xc, y_t11 - 0.0105, ht, wc, fontsize=5.5, weight="bold", color=gp.MUTED)

    cur_y = y_t11 - 0.021
    for b_idx, (sub_lbl, b_rows) in enumerate(t11_blocks):
        ax.add_patch(Rectangle((0.070, cur_y - sub_h11), 0.860, sub_h11, facecolor="#F0EBE0" if b_idx == 0 else "#EBF2EC", edgecolor="none"))
        _draw_table_cell(ax, gp, 0.078, cur_y - sub_h11 * 0.5, sub_lbl, 0.844, fontsize=5.3, weight="bold", color=gp.TERRACOTTA if b_idx == 0 else gp.MOSS)
        cur_y -= sub_h11
        for r_idx, (nm, c_m, c_p95, c_ha, c_fpfn, c_pr, c_f1, is_hi, col) in enumerate(b_rows):
            ry = cur_y - rstep11 * 0.5
            if r_idx > 0:
                ax.plot([0.074, 0.926], [cur_y, cur_y], color="#EFECE3", lw=0.45)
            if is_hi:
                ax.add_patch(Rectangle((0.070, cur_y - rstep11 + 0.001), 0.860, rstep11 - 0.002, facecolor=gp.WARM, edgecolor="none", alpha=0.85))
            wt = "bold" if is_hi else "normal"
            _draw_table_cell(ax, gp, cx11[0], ry, nm, w11[0], fontsize=5.75, weight=wt, color=col if is_hi else gp.INK)
            _draw_table_cell(ax, gp, cx11[1], ry, c_m, w11[1], fontsize=5.65, weight=wt, color=col if is_hi else gp.SOFT)
            _draw_table_cell(ax, gp, cx11[2], ry, c_p95, w11[2], fontsize=5.65, weight="bold" if is_hi else "normal", color=col if is_hi else gp.SOFT)
            _draw_table_cell(ax, gp, cx11[3], ry, c_ha, w11[3], fontsize=5.65, weight=wt, color=col if is_hi else gp.SOFT)
            _draw_table_cell(ax, gp, cx11[4], ry, c_fpfn, w11[4], fontsize=5.6, weight="bold" if is_hi else "normal", color=col if is_hi else gp.SOFT)
            _draw_table_cell(ax, gp, cx11[5], ry, c_pr, w11[5], fontsize=5.6, weight=wt, color=gp.INK if is_hi else gp.SOFT)
            _draw_table_cell(ax, gp, cx11[6], ry, c_f1, w11[6], fontsize=5.8, weight="bold", color=col)
            cur_y -= rstep11

    # Bottom ecological explanation card
    bot16_top = y_t11 - t11_h - 0.009
    bot16_h = bot16_top - 0.072
    gp.draw_card(ax, 0.068, 0.072, 0.864, bot16_h, facecolor=gp.WARM, edgecolor=gp.MOSS, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.072), 0.007, bot16_h, facecolor=gp.MOSS, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.088, bot16_top - 0.010,
        "Por qué anclar la memoria de -29..0 días en estaciones reales reduce a la mitad el error del mapa",
        0.826, gp.MOSS, fontsize=6.75,
    )
    why_p16 = (
        "El contraste entre las filas B1–B3 y B4 de la Tabla 11 revela una ley física clave de la micología predictiva: "
        "la fructificación de hoy depende del balance hídrico acumulado durante las 3–4 semanas previas y del choque "
        "térmico ocurrido 8–22 días atrás, de modo que ~80 % de la señal biológica del mapa reside en el pasado reciente "
        "(-29..0 d) y no solo en el pronóstico futuro. Sustituir únicamente el pronóstico +7 d sin estaciones reales "
        "(V1 -> V2) apenas recorta el P95 MAE de 14,57 a 13,69 pts (-6 %). Al anclar esos 29 días previos en las "
        "8 estaciones oficiales de montaña (V2 -> V3), el error 29 d de lluvia cae un -67 % y el de T_min un -76 %, "
        "reduciendo los picos >=65 % del índice no anticipados un -60 % (53 -> 21, prueba modelo vs. modelo con estaciones, no cosechas reales) y el P95 MAE de 14,57 a 7,62 pts."
    )
    _draw_fitted_body(ax, gp, 0.088, bot16_top - 0.027, 0.826, bot16_h - 0.034, why_p16, preferred_fs=6.95, preferred_ls=1.20, color=gp.SOFT)
    pages.append(fig)

    # =========================================================================
    # PAGE 17 — SEC 12.3: EFECTO FOEHN, INVERSIÓN TÉRMICA Y AUTO-AUDITORÍA
    # =========================================================================
    wr9 = wb["wind_regimes_9y"]
    l57_b = wb["held_out_2026_l1_5_7d"]
    l2_b = wb["held_out_2026_l2_boletaculo"]
    l2_uncal = oc["out_of_sample_l2_boletaculo_2026"]["v3_uncalibrated"]
    l1_17 = oc["out_of_sample_l1_1_7d"]
    l1_z17 = oc["out_of_sample_l1_by_zone_1_7d"]
    inv_la = la["inventory"]
    rdy_la = la["readiness_extended_8_10d"]

    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 17, total_pages, "12.3 Efecto Foehn, heladas y auto-auditoría")
    y = gp.draw_section_head(
        ax, 0.916, "12.3",
        "Efecto Foehn por viento, inversión térmica y auto-auditoría",
        "Contraste físico de 9 años, validación ciega en otoño 2026 (n = 244 mapas) y vigilancia diaria +1..+14 d",
    )

    urb_sw = float(wr9["soria_urbion"]["regimes_diag"]["SW_W"]["aemet_era5_ratio_9y"])
    urb_nw = float(wr9["soria_urbion"]["regimes_diag"]["NW_N_NE"]["aemet_era5_ratio_9y"])
    gre_sw = float(wr9["avila_gredos"]["regimes_diag"]["SW_W"]["aemet_era5_ratio_9y"])
    gre_nw = float(wr9["avila_gredos"]["regimes_diag"]["NW_N_NE"]["aemet_era5_ratio_9y"])
    seg_nw = float(wr9["segovia_montes"]["regimes_diag"]["NW_N_NE"]["aemet_era5_ratio_9y"])
    seg_es = float(wr9["segovia_montes"]["regimes_diag"]["E_SE"]["aemet_era5_ratio_9y"])
    rin_nw = float(wr9["sierra_rincon"]["regimes_diag"]["NW_N_NE"]["aemet_era5_ratio_9y"])
    rin_es = float(wr9["sierra_rincon"]["regimes_diag"]["E_SE"]["aemet_era5_ratio_9y"])

    intro_p17 = (
        f"Incluso con memoria real de estaciones, los pronósticos +1..+10 d heredan dos sesgos mesoescalares propios "
        f"de cordilleras ibéricas. Primero, la asimetría orográfica por viento (efecto Foehn): sobre 9 años de series "
        f"observadas (2016–2025), Urbión recibe {gp.fmt_es(urb_sw, 3)}× la lluvia de rejilla con flujo atlántico SO/O "
        f"frente a {gp.fmt_es(urb_nw, 3)}× con Norte (NO/N/NE) —un contraste de {gp.fmt_es(urb_sw / urb_nw, 2)}×—, "
        f"mientras Gredos invierte el patrón ({gp.fmt_es(gre_sw, 3)}× vs. {gp.fmt_es(gre_nw, 3)}×), y Segovia "
        f"({gp.fmt_es(seg_nw, 3)}× vs. {gp.fmt_es(seg_es, 3)}×) y Sierra del Rincón ({gp.fmt_es(rin_nw, 3)}× vs. "
        f"{gp.fmt_es(rin_es, 3)}×) oscilan fuertemente entre Norte y Levante. Segundo, las piscinas nocturnas de aire "
        f"frío en valles generan un sesgo cálido en T_min de +{gp.fmt_es(l57_b['baseline']['temp_min']['bias'], 2)} °C (+5..+7 d)."
    )
    y = gp.draw_context_intro(
        ax, y,
        "Dos firmas físicas de sierra invisibles en rejillas gruesas: Foehn direccional e inversión nocturna",
        intro_p17,
        accent=gp.OCEAN, fontsize=7.05, linespacing=1.20,
    )

    # Figura 12 card
    fig12_top = y
    fig12_bot = 0.432
    gp.draw_card(ax, 0.068, fig12_bot, 0.864, fig12_top - fig12_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    _draw_card_title(
        ax, gp, 0.086, fig12_top - 0.011,
        "Figura 12 · Contraste físico Foehn en 9 años por viento (A) y validación fuera de muestra 2026 de heladas (B)",
        0.828, gp.TERRACOTTA, fontsize=6.65,
    )
    plot_y12 = fig12_bot + 0.090
    plot_h12 = max(0.145, (fig12_top - 0.044) - plot_y12)
    pp2.plot_foehn_and_frost_validation(
        fig,
        [0.114, plot_y12, 0.362, plot_h12],
        [0.556, plot_y12, 0.354, plot_h12],
        gp, data, edition=edition,
    )
    cap12 = (
        f"Figura 12. (A) Ratio físico real estación/rejilla en 9 años por sector de viento (>1 barlovento; <1 sombra Foehn). "
        f"(B) Validación ciega 2026 (+1..+7 d, n = {_fmt_int_es(l1_17['baseline']['temp_min']['n'])}): F1 heladas sube de "
        f"{gp.fmt_es(l1_17['baseline']['frost_le0c']['f1'], 3)} a {gp.fmt_es(l1_17['calibrated']['frost_le0c']['f1'], 3)} (+56,5 %): "
        f"Urbión 0,091->0,553 (6,1×), Lozoya 0,181->0,623 (3,4×), Rincón 0,103->0,313 (3,0×), Gredos 0,309->0,441 (1,4×). "
        f"En +5..+7 d (n = {_fmt_int_es(l57_b['baseline']['temp_min']['n'])}): F1 heladas {gp.fmt_es(l57_b['baseline']['frost_le0c']['f1'], 3)} -> "
        f"{gp.fmt_es(l57_b['option_b']['frost_le0c']['f1'], 3)} (+58,9 %, recall 27,7->56,1 %), T_min MAE 2,638->2,218 °C (-15,9 %, sesgo +1,24->+0,09 °C), lluvia 3,194->2,993 mm (-6,3 %)."
    )
    _draw_fitted_body(ax, gp, 0.086, fig12_bot + 0.044, 0.828, 0.040, cap12, preferred_fs=6.3, preferred_ls=1.15, color=gp.MUTED, is_sans=True)

    # Bottom 2 clean side-by-side cards
    cards17_top = fig12_bot - 0.011
    cards17_h = cards17_top - 0.072

    # Card Left: Held-out Autumn 2026 L2 (n=244) + rain vs frost asymmetry
    gp.draw_card(ax, 0.068, 0.072, 0.422, cards17_h, facecolor=gp.CARD, edgecolor=gp.TERRACOTTA, lw=0.85, radius=0.009)
    ax.add_patch(Rectangle((0.068, cards17_top - 0.006), 0.422, 0.006, facecolor=gp.TERRACOTTA, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.084, cards17_top - 0.014,
        "1. Validación ciega otoño 2026 (n = 244 mapas) y física de helada",
        0.390, gp.TERRACOTTA, fontsize=6.55,
    )

    # Mini 3-row table inside Left Card
    mt_y = cards17_top - 0.036
    mt_h = 0.084
    gp.draw_card(ax, 0.082, mt_y - mt_h, 0.394, mt_h, facecolor=gp.WARM, edgecolor=gp.BORDER, lw=0.65, radius=0.005)
    mcx = [0.088, 0.236, 0.300, 0.368, 0.432]
    mw = [0.144, 0.060, 0.064, 0.060, 0.042]
    for xc, wc, ht in zip(mcx, mw, ["Versión L2 (2026)", "Med.", "P95", "Ha opt.", "F1"]):
        _draw_table_cell(ax, gp, xc, mt_y - 0.010, ht, wc, fontsize=5.2, weight="bold", color=gp.MUTED)
    ax.plot([0.084, 0.474], [mt_y - 0.019, mt_y - 0.019], color=gp.BORDER, lw=0.55)

    mrows17 = [
        ("V3 sin calibrar", gp.fmt_es(l2_uncal["mean_suit_mae_pts"], 2), gp.fmt_es(l2_uncal["p95_mae_pts"], 2), _fmt_int_es(l2_uncal["opt_ha_mae"]), gp.fmt_es(l2_uncal["peak_f1"], 3), False),
        ("Calibración estática", gp.fmt_es(l2_b["option_a"]["mean_suit_mae_pts"], 2), gp.fmt_es(l2_b["option_a"]["p95_mae_pts"], 2), _fmt_int_es(l2_b["option_a"]["opt_ha_mae"]), gp.fmt_es(l2_b["option_a"]["peak_f1"], 3), False),
        ("Foehn + inv. (Prod.)", gp.fmt_es(l2_b["option_b"]["mean_suit_mae_pts"], 2), gp.fmt_es(l2_b["option_b"]["p95_mae_pts"], 2), _fmt_int_es(l2_b["option_b"]["opt_ha_mae"]), gp.fmt_es(l2_b["option_b"]["peak_f1"], 3), True),
    ]
    mry = mt_y - 0.030
    for r_i, (rn, rm, rp, rha, rf1, hi) in enumerate(mrows17):
        wt = "bold" if hi else "normal"
        col = gp.TERRACOTTA if hi else gp.SOFT
        _draw_table_cell(ax, gp, mcx[0], mry, rn, mw[0], fontsize=5.45, weight=wt, color=col if hi else gp.INK)
        _draw_table_cell(ax, gp, mcx[1], mry, rm, mw[1], fontsize=5.45, weight=wt, color=col)
        _draw_table_cell(ax, gp, mcx[2], mry, rp, mw[2], fontsize=5.55, weight="bold" if hi else "normal", color=gp.MOSS if hi else gp.SOFT)
        _draw_table_cell(ax, gp, mcx[3], mry, rha, mw[3], fontsize=5.45, weight=wt, color=col)
        _draw_table_cell(ax, gp, mcx[4], mry, rf1, mw[4], fontsize=5.5, weight="bold" if hi else "normal", color=col)
        mry -= 0.0205

    bz26 = l2_b["option_b"]["by_zone"]
    txt_l17 = (
        f"• Mejora estrictamente fuera de muestra en otoño 2026 (n = {l2_b['option_b']['n_windows']} mapas): "
        f"la idoneidad media cae -8,2 % (3,80 -> 3,49 pts), el P95 MAE recorta un -11,8 % adicional (7,22 -> 6,37 pts: "
        f"Urbión {gp.fmt_es(bz26['soria_urbion']['p95_mae'], 2)}, Segovia {gp.fmt_es(bz26['segovia_montes']['p95_mae'], 2)}, "
        f"Lozoya {gp.fmt_es(bz26['guadarrama_lozoya']['p95_mae'], 2)}, Gredos {gp.fmt_es(bz26['avila_gredos']['p95_mae'], 2)}), "
        f"las hectáreas óptimas mejoran -10,4 % (2.070 -> 1.854 ha) y la detección de picos alcanza F1 = 0,917 "
        f"(Recall 94,3 %, Precisión 89,3 %, FP = 12, FN = 6).\n"
        "• Asimetría ecológica lluvia frente a helada: un error puntual en un episodio lluvioso se integra y amortigua "
        "sobre 25 días de memoria del suelo; en cambio, una sola noche no detectada por debajo de -2,5 °C quema los "
        "primordios y corta en seco la brotación. Por ello eliminar el sesgo nocturno (+1,24 -> +0,09 °C) aporta un "
        "salto directo en fiabilidad de campo."
    )
    if is_int:
        txt_l17 += (
            "\n• Nota NDA: calibración ajustada exclusivamente en 2016–2025 (rain_mult_by_regime + tmin_offset_c) "
            "y evaluada sin reajuste en todo 2026."
        )
    _draw_fitted_body(ax, gp, 0.084, mt_y - mt_h - 0.010, 0.390, (mt_y - mt_h - 0.010) - 0.080, txt_l17, preferred_fs=6.7, preferred_ls=1.20, color=gp.SOFT, para_gap=0.0025)

    # Card Right: Continuous daily self-audit (+1..+14 d)
    gp.draw_card(ax, 0.510, 0.072, 0.422, cards17_h, facecolor=gp.WARM, edgecolor=gp.OCEAN, lw=0.85, radius=0.009)
    ax.add_patch(Rectangle((0.510, cards17_top - 0.006), 0.422, 0.006, facecolor=gp.OCEAN, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.526, cards17_top - 0.014,
        "2. Auto-auditoría diaria continua (+1..+14 d) y control +8..+10 d",
        0.390, gp.OCEAN, fontsize=6.55,
    )

    # Mini 4-KPI row inside Right Card
    kpi_y = cards17_top - 0.036
    kpi_h = 0.056
    kpis17 = [
        (str(inv_la["total_observed_rows"]), "Jornadas obs.\n100 % reales", gp.MOSS),
        ("100 %", "Cobertura T_min\ny estaciones", gp.OCEAN),
        (str(inv_la["total_snapshots"]), "Snapshots vivos\n(8 × 14 días)", gp.TERRACOTTA),
        (f">={rdy_la['recommended_min_pairs']}", "Puerta recalib.\n(+8..+10 d)", gp.INK),
    ]
    kw = (0.394 - 3 * 0.008) / 4.0
    for k_i, (kv, kl, kc) in enumerate(kpis17):
        kx = 0.524 + k_i * (kw + 0.008)
        gp.draw_card(ax, kx, kpi_y - kpi_h, kw, kpi_h, facecolor=gp.CARD, edgecolor=kc, lw=0.75, radius=0.005)
        ax.text(kx + kw * 0.5, kpi_y - 0.017, kv, fontfamily=gp._sans_family("bold"), fontsize=7.6, fontweight="bold", color=kc, ha="center", va="center")
        ax.text(kx + kw * 0.5, kpi_y - 0.040, kl, fontfamily=gp._sans_family(), fontsize=4.75, color=gp.MUTED, ha="center", va="center", linespacing=1.15)

    txt_r17 = (
        f"• Auditoría en producción sin intervención manual: cada día el motor congela un registro inmutable de sus "
        f"previsiones +1..+14 d en las 8 comarcas ({inv_la['total_snapshots']} instantáneas activas por ciclo, 8 × 14) "
        f"y las contrasta automáticamente contra las observaciones reales ({inv_la['total_observed_rows']} jornadas "
        f"consolidadas con {gp.fmt_es(inv_la['aemet_obs_share_pct'], 1)} % de estaciones oficiales y T_min real) "
        f"en cuanto vence cada fecha objetivo.\n"
        f"• Transparencia honesta de horizonte: en Boletaria Studio cada predicción comunica su banda de confianza "
        f"(Alta +1..+3 d · Media +4..+5 d · Baja +6..+10 d) calibrada directamente sobre el error observado en sierra.\n"
        f"• Puerta estadística anti-sobreajuste (+8..+10 d): el sistema mantiene pesos conservadores en el rango "
        f"extendido hasta acumular al menos {rdy_la['recommended_min_pairs']} pares verificados en vivo "
        f"(estado actual: {rdy_la['verified_pairs']} pares verificados tras la puesta en marcha), impidiendo cualquier "
        f"recalibración prematura sobre muestras cortas."
    )
    _draw_fitted_body(ax, gp, 0.526, kpi_y - kpi_h - 0.012, 0.390, (kpi_y - kpi_h - 0.012) - 0.080, txt_r17, preferred_fs=6.7, preferred_ls=1.20, color=gp.SOFT, para_gap=0.0028)
    pages.append(fig)

    # =========================================================================
    # PAGE 18 — SEC 13: VALIDACIÓN MULTICOMARCA (8 COMARCAS, ZERO-SHOT CYL)
    # =========================================================================
    zb_all = zb["overall"]
    zb_m = zb["by_region"]["madrid"]
    zb_c = zb["by_region"]["cyl"]
    zb_z = zb["by_zone"]

    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 18, total_pages, "13. Validación multicomarca (8 comarcas)")
    y = gp.draw_section_head(
        ax, 0.916, "13",
        "Validación multicomarca: generalización zero-shot en 8 comarcas",
        "Evaluación homogénea canónica sobre 4 provincias (Madrid, Soria, Segovia y Ávila; n = 169 citas verificadas)",
    )

    intro_p18 = (
        f"Para demostrar que Boletáculo® captura leyes biofísicas transferibles y no memoriza una sola sierra, "
        f"evaluamos las 8 comarcas activas (2.762 km²) bajo un único protocolo canónico homogéneo (n = {zb['n_total_occurrences']} "
        f"citas científicas deduplicadas: {zb_m['spatiotemporal']['n_pos']} en Madrid y {zb_c['spatiotemporal']['n_pos']} "
        f"en Castilla y León, con 5× controles espaciotemporales y 5× espaciales del mismo día) sin reentrenar ningún "
        f"parámetro fuera de Madrid. El conjunto alcanza ROC-AUC global {gp.fmt_es(zb_all['spatiotemporal']['roc_auc'], 3)}, "
        f"y Castilla y León zero-shot logra {gp.fmt_es(zb_c['spatiotemporal']['roc_auc'], 3)} (PR-AUC "
        f"{gp.fmt_es(zb_c['spatiotemporal']['pr_auc'], 3)}, Lift +{gp.fmt_es(zb_c['spatiotemporal']['lift_pct_pts'], 1)} pts, "
        f"{gp.fmt_es(zb_c['spatiotemporal']['hit_rate_in_top30_bg'], 1)} % en el Top-30 %), superando la línea climatológica de Madrid ({gp.fmt_es(zb_m['spatiotemporal']['roc_auc'], 3)})."
    )
    y = gp.draw_context_intro(
        ax, y,
        "Protocolo canónico unificado (n = 169) sin reajuste de parámetros en Castilla y León",
        intro_p18,
        accent=gp.TERRACOTTA, fontsize=7.05, linespacing=1.19,
    )

    # Figura 13 card
    fig13_top = y
    fig13_bot = 0.494
    gp.draw_card(ax, 0.068, fig13_bot, 0.864, fig13_top - fig13_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    _draw_card_title(
        ax, gp, 0.086, fig13_top - 0.010,
        "Figura 13 · Benchmark multicomarca: ROC-AUC espaciotemporal (S = H×F) frente a hábitat (H), Lift y acierto Top-30 %",
        0.828, gp.MOSS, fontsize=6.65,
    )
    plot_y13 = fig13_bot + 0.074
    plot_h13 = max(0.145, (fig13_top - 0.056) - plot_y13)
    gp.plot_multizone_benchmark(
        fig,
        [0.228, plot_y13, 0.352, plot_h13],
        [0.618, plot_y13, 0.295, plot_h13],
        data,
    )
    cap13 = (
        "Figura 13. (A) ROC-AUC acoplado (S = H×F) frente a hábitat puro (H) en las 4 comarcas zero-shot de Castilla y León "
        "(terracota) y las 4 de Madrid (verde). (B) Lift medio (+pts sobre fondo forestal) y porcentaje de citas en el 30 % "
        "superior del mapa. *Sierra Oeste (n = 2) se muestra con cautela muestral."
    )
    _draw_fitted_body(ax, gp, 0.086, fig13_bot + 0.032, 0.828, 0.028, cap13, preferred_fs=6.4, preferred_ls=1.15, color=gp.MUTED, is_sans=True)

    # Tabla 12 using gp.draw_multizone_table
    y_t12 = gp.draw_subhead(ax, 0.068, fig13_bot - 0.008, "13.1 Cifras canónicas unificadas por comarca y región (Tabla 12 · n = 169)", color=gp.MOSS)
    y_after_t12 = gp.draw_multizone_table(ax, y_t12, data, row_step=0.0185)

    # Deep ecological interpretation card
    eco18_top = y_after_t12 - 0.009
    eco18_h = eco18_top - 0.072
    gp.draw_card(ax, 0.068, 0.072, 0.864, eco18_h, facecolor=gp.WARM, edgecolor=gp.OCEAN, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.072), 0.007, eco18_h, facecolor=gp.OCEAN, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.088, eco18_top - 0.009,
        "Tres claves ecológicas que explican el comportamiento de la transferencia zero-shot",
        0.826, gp.OCEAN, fontsize=6.7,
    )
    eco18_txt = (
        f"1. Por qué Castilla y León zero-shot ({gp.fmt_es(zb_c['spatiotemporal']['roc_auc'], 3)}) supera a Madrid ({gp.fmt_es(zb_m['spatiotemporal']['roc_auc'], 3)}): "
        f"en Urbión ({gp.fmt_es(zb_z['soria_urbion']['spatiotemporal']['roc_auc'], 3)}) y Montes de Segovia ({gp.fmt_es(zb_z['segovia_montes']['spatiotemporal']['roc_auc'], 3)}, "
        f"H = {gp.fmt_es(zb_z['segovia_montes']['spatial']['roc_auc'], 3)}), las masas continuas de Pinus sylvestris sobre sustrato silíceo y "
        f"un gradiente otoñal continental nítido producen un contraste fuerte entre días secos y brotes reales (+37,4 pts de Lift, 80,7 % en Top-30 %).\n"
        f"2. La paradoja ecológica de Pinar Grande (H = {gp.fmt_es(zb_z['soria_pinar_grande']['spatial']['roc_auc'], 3)} frente a F = {gp.fmt_es(zb_z['soria_pinar_grande']['temporal']['roc_auc'], 3)}): "
        "cuando una comarca entera constituye una masa homogénea de pinar maduro altamente apto (saturación espacial de hábitat), "
        "diferenciar un rodal del contiguo por topografía ofrece menor margen, pero la señal climática F(t) gobierna de forma "
        f"determinante cuándo se abre la ventana (llevando el acoplado S = H×F hasta {gp.fmt_es(zb_z['soria_pinar_grande']['spatiotemporal']['roc_auc'], 3)}).\n"
        f"3. Cómo Gredos–Ávila (H = {gp.fmt_es(zb_z['avila_gredos']['spatial']['roc_auc'], 3)}, S = {gp.fmt_es(zb_z['avila_gredos']['spatiotemporal']['roc_auc'], 3)}) cerró su brecha climática: "
        "su fuerte gradiente orográfico y efecto Foehn penalizaban el índice temporal climatológico (F = 0,632); al acoplar "
        "el Motor de Montaña con estaciones reales y calibración Foehn/heladas (Sec. 12.2–12.3), su error P95 cayó un -63 % acumulado (21,63 -> 9,19 -> 7,98 pts)."
    )
    _draw_fitted_body(ax, gp, 0.088, eco18_top - 0.025, 0.826, eco18_h - 0.031, eco18_txt, preferred_fs=6.75, preferred_ls=1.18, color=gp.SOFT, para_gap=0.0022)
    pages.append(fig)

    # =========================================================================
    # PAGE 19 — SEC 14: PRIVACIDAD ABSOLUTA Y APRENDIZAJE FEDERADO PRIVADO
    # =========================================================================
    nofed = fl["no_federated_prior"]
    fed_rows = fl["dp_fedavg_results"]
    ondev_rows = fl["on_device_180m_bayesian_plus_fed_eps8"]
    od_best = ondev_rows[-1]

    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 19, total_pages, "14. Privacidad absoluta y aprendizaje federado")
    y = gp.draw_section_head(
        ax, 0.916, "14",
        "Privacidad absoluta y aprendizaje federado privado",
        "Arquitectura two-world: prueba de concepto federada offline (K = 5, no desplegada aún en producción)",
    )

    # Math / NDA box (compact)
    eq19_h = 0.114
    if not is_int:
        gp._draw_nda_formula_placeholder(
            ax, y, eq19_h,
            "Aprendizaje federado privado con privacidad diferencial (arquitectura de dos mundos)",
            "Inspirado en consorcios científicos federados del ámbito farmacéutico que entrenan modelos colectivos sin exponer "
            "datos confidenciales, Boletáculo® aísla al 100 % las ubicaciones GPS en el dispositivo del recolector (0 bytes subidos) "
            "y solo agrega de forma anónima pequeños ajustes sobre los parámetros climáticos generales protegidos con ruido calibrado.",
            border_color=gp.MOSS,
        )
    else:
        gp.draw_card(ax, 0.068, y - eq19_h, 0.864, eq19_h, facecolor=gp.WARM, edgecolor=gp.MOSS, lw=0.85, radius=0.008)
        _draw_card_title(
            ax, gp, 0.086, y - 0.009,
            "Formulación DP-FedAvg con zCDP -> (ε, δ) (inspirado en MELLODDY; modelado abierto tipo OpenFold)",
            0.828, gp.MOSS, fontsize=6.55,
        )
        ax.text(
            0.50, y - 0.041,
            r"$\Delta_k^{(r)} = \mathrm{clip}_C\!\left(\theta_k^{(r,E)} - \theta^{(r)}\right),\qquad "
            r"\theta^{(r+1)} = \theta^{(r)} + \frac{1}{K}\sum_{k=1}^{K}\Delta_k^{(r)} + \mathcal{N}\!\left(0,\,\sigma_{\mathrm{srv}}^2 I_5\right)$",
            fontsize=8.1, color=gp.INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.075,
            r"$\phi_i = [\mu_T,\,\mu_\theta,\,\mu_{\mathrm{API}},\,S_{\mathrm{shock}}]^\top \in \mathbb{R}^4\;\;(\mathrm{sin\;lat/lon/comarca/fecha}),\qquad "
            r"\varepsilon = \rho + 2\sqrt{\rho\,\ln(1/\delta)},\;\;\rho = \frac{R}{2\,\sigma_{\mathrm{mult}}^2}$",
            fontsize=7.6, color=gp.OCEAN, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.101,
            f"Simulación PoC: K = {fl['n_clients']} clientes · R = {fl['n_rounds']} rondas · C = {gp.fmt_es(fl['clip_norm'], 2)} · "
            f"δ = 10^-4 · Envío = {fl['payload_bytes_per_client_round']} bytes/ronda · Núcleo 180 m = 0 bytes subidos.",
            fontfamily=gp._sans_family(), fontsize=6.2, color=gp.MUTED, ha="center", va="center",
        )
    y -= (eq19_h + 0.010)

    # Compact 3-box Two-World Zero-Leak schematic
    sch19_h = 0.098
    gp.draw_card(ax, 0.068, y - sch19_h, 0.864, sch19_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.009)
    _draw_card_title(
        ax, gp, 0.086, y - 0.008,
        "Separación estructural two-world zero-leak (sin fuga posible de setales ni fechas)",
        0.828, gp.TERRACOTTA, fontsize=6.45,
    )
    by19 = y - sch19_h + 0.011
    bh19 = 0.065
    if not is_int:
        boxes19 = [
            (0.084, 0.250, gp.MOSS, "Mundo 1 · Dispositivo local\nSetales GPS, memoria espacial\ny almacén local cifrado.\n0 bytes geográficos subidos."),
            (0.375, 0.250, gp.OCEAN, "Canal federado anónimo\nSolo ajustes climáticos globales\nacotados + ruido diferencial.\nSin coordenadas, zona ni fecha."),
            (0.666, 0.250, gp.TERRACOTTA, "Mundo 2 · Modelo climático común\nAgrega contribuciones anónimas\ny mejora la fenología global\nsin conocer ningún rodal."),
        ]
    else:
        boxes19 = [
            (0.084, 0.250, gp.MOSS, "Mundo 1 · Dispositivo local\nNúcleo 180 m + SQLite cifrada.\nCoordenadas y fechas privadas.\n0 bytes espaciales subidos."),
            (0.375, 0.250, gp.OCEAN, "Canal DP-FedAvg (20 B/ronda)\nGradiente recortado Δ_k en R^5\nsobre 4 rasgos ecofisiológicos.\nRuido gaussiano zCDP."),
            (0.666, 0.250, gp.TERRACOTTA, "Mundo 2 · Servidor agregador\nPromedia K = 5 clientes sin PII.\nActualiza pesos climáticos θ\nsin ver jamás mapa ni setal."),
        ]
    for bx, bw, bed, blbl in boxes19:
        gp.draw_card(ax, bx, by19, bw, bh19, facecolor=gp.WARM, edgecolor=bed, lw=0.9, radius=0.006)
        bfs = gp._fit_fontsize(blbl, bw - 0.014, gp._sans_family("bold"), 5.75, weight="bold", min_fontsize=4.6)
        ax.text(bx + bw * 0.5, by19 + bh19 * 0.5, blbl, fontfamily=gp._sans_family("bold"), fontsize=bfs, fontweight="bold", color=gp.INK, ha="center", va="center", linespacing=1.24)
    ax.annotate("", xy=(0.372, by19 + bh19 * 0.5), xytext=(0.337, by19 + bh19 * 0.5), arrowprops=dict(arrowstyle="-|>", color=gp.OCEAN, lw=1.25))
    ax.annotate("", xy=(0.663, by19 + bh19 * 0.5), xytext=(0.628, by19 + bh19 * 0.5), arrowprops=dict(arrowstyle="-|>", color=gp.TERRACOTTA, lw=1.25))
    y -= (sch19_h + 0.010)

    # Figura 14 (Left) + Compact Table 13 (Right) inside unified card
    fig14_top = y
    fig14_bot = 0.270
    gp.draw_card(ax, 0.068, fig14_bot, 0.864, fig14_top - fig14_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    _draw_card_title(
        ax, gp, 0.086, fig14_top - 0.011,
        "Figura 14 y Tabla 13 · Curva privacidad–utilidad en LOYO 16 años (simulación K = 5, 25 semillas) y acople GPS local",
        0.828, gp.MOSS, fontsize=6.6,
    )
    plot_h14 = max(0.180, (fig14_top - 0.056) - (fig14_bot + 0.062))
    gp.plot_federated_privacy_curve(
        fig,
        [0.114, fig14_bot + 0.064, 0.370, plot_h14],
        data,
        title="A. Utilidad LOYO frente a presupuesto DP" if is_int else "A. Utilidad frente a nivel de privacidad",
        use_math=is_int,
    )

    # Right side: Compact Table 13
    t13_x, t13_w = 0.506, 0.412
    t13_top = fig14_top - 0.036
    _draw_card_title(ax, gp, t13_x, t13_top, "Tabla 13 · Métricas LOYO y acople local (n = 91)", t13_w, gp.INK, fontsize=6.25)
    t13_y = t13_top - 0.016
    rstep13 = 0.0255
    t13_rows_data = [
        ("Sin federar (prior)", gp.fmt_es(nofed["temp_year_auc"], 3), gp.fmt_es(nofed["temp_aut_auc"], 3), gp.fmt_es(nofed["coupled_auc"], 3), f"{gp.fmt_es(nofed['fn_rate_pct'], 1)} %", False, gp.MUTED),
    ]
    lbl_map_pub = {"1.0": "Muy estricta (N1)", "3.0": "Alta (N3)", "8.0": "Óptima (N8)", "inf": "Sin ruido (límite)"}
    lbl_map_int = {"1.0": "DP ε = 1,0", "3.0": "DP ε = 3,0", "8.0": "DP ε = 8,0 (ópt.)", "inf": "DP ε = ∞ (límite)"}
    for r_fl in fed_rows:
        ek = r_fl["epsilon"]
        rl = lbl_map_int[ek] if is_int else lbl_map_pub[ek]
        is_opt = (ek == "8.0")
        c_row = gp.MOSS if is_opt else (gp.CRIMSON if ek == "1.0" else gp.INK)
        yr_str = f"{gp.fmt_es(r_fl['temp_year_auc'], 3)}±{gp.fmt_es(r_fl['temp_year_auc_std'], 3)}" if ek != "inf" else gp.fmt_es(r_fl["temp_year_auc"], 3)
        t13_rows_data.append((rl, yr_str, gp.fmt_es(r_fl["temp_aut_auc"], 3), gp.fmt_es(r_fl["coupled_auc"], 3), f"{gp.fmt_es(r_fl['fn_rate_pct'], 1)} %", is_opt, c_row))
    # Final coupled on-device GPS row
    t13_rows_data.append((
        "+ GPS local (privado)" if not is_int else f"+ GPS 180 m (N={od_best['n_local_pins']})",
        f"{gp.fmt_es(od_best['spatial_unseen_auc'], 3)} esp.",
        "—",
        gp.fmt_es(od_best["coupled_unseen_auc"], 3),
        "18,8 %",
        True,
        gp.TERRACOTTA,
    ))

    t13_h = 0.022 + len(t13_rows_data) * rstep13 + 0.006
    gp.draw_card(ax, t13_x, t13_y - t13_h, t13_w, t13_h, facecolor=gp.BG, edgecolor=gp.BORDER, lw=0.75, radius=0.006)
    ax.add_patch(Rectangle((t13_x, t13_y - 0.020), t13_w, 0.020, facecolor=gp.WARM, edgecolor="none"))
    ax.plot([t13_x, t13_x + t13_w], [t13_y - 0.020, t13_y - 0.020], color=gp.BORDER, lw=0.6)
    cx13 = [t13_x + 0.007, t13_x + 0.145, t13_x + 0.242, t13_x + 0.302, t13_x + 0.358]
    w13 = [0.135, 0.094, 0.056, 0.052, 0.048]
    for xc, wc, ht in zip(cx13, w13, ["Régimen", "Anual (±DE)", "Intra.", "Acop.", "FN"]):
        _draw_table_cell(ax, gp, xc, t13_y - 0.010, ht, wc, fontsize=5.35, weight="bold", color=gp.MUTED)

    ry = t13_y - 0.032
    for i13, (rl, yr, au, cp, fnv, hi, col) in enumerate(t13_rows_data):
        if i13 == len(t13_rows_data) - 1:
            ax.plot([t13_x + 0.004, t13_x + t13_w - 0.004], [ry + rstep13 * 0.50, ry + rstep13 * 0.50], color=gp.BORDER, lw=0.75)
        elif i13 > 0:
            ax.plot([t13_x + 0.005, t13_x + t13_w - 0.005], [ry + rstep13 * 0.50, ry + rstep13 * 0.50], color="#EFECE3", lw=0.45)
        if hi:
            ax.add_patch(Rectangle((t13_x + 0.002, ry - rstep13 * 0.44), t13_w - 0.004, rstep13 * 0.88, facecolor=gp.WARM, edgecolor="none", alpha=0.85))
        wt = "bold" if hi else "normal"
        _draw_table_cell(ax, gp, cx13[0], ry, rl, w13[0], fontsize=5.45, weight=wt, color=col)
        _draw_table_cell(ax, gp, cx13[1], ry, yr, w13[1], fontsize=5.35, weight=wt, color=col if hi else gp.SOFT)
        _draw_table_cell(ax, gp, cx13[2], ry, au, w13[2], fontsize=5.35, weight=wt, color=gp.SOFT)
        _draw_table_cell(ax, gp, cx13[3], ry, cp, w13[3], fontsize=5.35, weight=wt, color=gp.OCEAN if hi else gp.SOFT)
        _draw_table_cell(ax, gp, cx13[4], ry, fnv, w13[4], fontsize=5.4, weight="bold" if hi else "normal", color=gp.CRIMSON if "24," in fnv else (gp.MOSS if hi else gp.SOFT))
        ry -= rstep13

    cap14 = (
        "Figura 14 y Tabla 13. En validación LOYO (16 años), el prior sin federar parte de 0,691 anual y asciende a 0,734 "
        "(99 % del límite sin ruido 0,735) con FN reducido de 23,1 % a 20,1 %. Al superponer la memoria GPS privada en "
        "dispositivo, el AUC espacial no visto sube a 0,749 y el acoplado a 0,720 (FN 18,8 %), con 0 bytes de ubicación enviados."
    )
    _draw_fitted_body(ax, gp, 0.086, fig14_bot + 0.036, 0.828, 0.032, cap14, preferred_fs=6.45, preferred_ls=1.16, color=gp.MUTED, is_sans=True)

    # Bottom honest scientific note card
    bot19_top = fig14_bot - 0.011
    bot19_h = bot19_top - 0.072
    gp.draw_card(ax, 0.068, 0.072, 0.864, bot19_h, facecolor=gp.WARM, edgecolor=gp.OCEAN, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.072), 0.007, bot19_h, facecolor=gp.OCEAN, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.088, bot19_top - 0.010,
        "Alcance honesto de la prueba de concepto (K = 5) y comportamiento del ruido diferencial",
        0.826, gp.OCEAN, fontsize=6.7,
    )
    hon19_txt = (
        "1. Prueba de concepto simulada (K = 5 clientes, n = 91 citas, 25 semillas): estos resultados demuestran la "
        "viabilidad matemática de aprender parámetros climáticos compartidos sin exponer jamás setales, pero representan "
        "una simulación controlada sobre nuestra serie histórica de 16 años, no una red ya poblada por miles de terminales. "
        "En despliegue real con más participantes, la relación señal-ruido del agregador privado mejora con sqrt(K).\n"
        "2. Por qué el ruido extremo degrada muestras pequeñas: bajo el régimen de ruido máximo"
        + (" (ε = 1,0, σ_srv = 0,1727)" if is_int else "")
        + ", la perturbación gaussiana supera la magnitud del gradiente sobre 91 observaciones y hunde el AUC anual a 0,666 "
        "(por debajo del prior sin federar 0,691). Un equilibrio calibrado recupera el 99 % de la ganancia sin ruido (0,734) "
        "garantizando por diseño que ningún paquete interceptado permita reconstruir coordenadas, comarcas ni fechas.\n"
        + (
            "3. Precisión bibliográfica: citamos MELLODDY (Oldenhof et al., 2023) como precedente industrial de aprendizaje "
            "federado entre rivales con datos secretos, y OpenFold (Ahdritz et al., 2024) estrictamente por su disciplina "
            "de reproducibilidad científica abierta, no como plataforma federada."
            if is_int else
            "3. Referente biomédico: la separación estructural sigue el principio consolidado en consorcios farmacéuticos "
            "federados, donde entidades competidoras entrenan modelos comunes sin revelar nunca sus activos privados."
        )
    )
    _draw_fitted_body(ax, gp, 0.088, bot19_top - 0.027, 0.826, bot19_h - 0.034, hon19_txt, preferred_fs=6.85, preferred_ls=1.19, color=gp.SOFT, para_gap=0.0024)
    pages.append(fig)

    # =========================================================================
    # PAGE 20 — SEC 15.1: BOLETÁCULO® VISION v2.0 I (10.997 FOTOS, 1,6 MB)
    # =========================================================================
    sp2 = v2["split_sizes"]
    t2 = v2["boletaculo_vision_v1_test"]
    n_train_emb = int(sp2["train"])
    n_train_uniq = n_train_emb // 3
    n_ret_anc = int(v2["forgetting_audit"]["n_retention"])
    tot_imgs_v2 = n_train_uniq + int(sp2["val"]) + int(sp2["test"]) + n_ret_anc

    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 20, total_pages, "15.1 Boletáculo® Vision v2.0: datos y arquitectura")
    y = gp.draw_section_head(
        ax, 0.916, "15.1",
        "Boletáculo® Vision v2.0: curación ibérica (10.997) y arquitectura",
        "Adaptador ligero de 1,6 MB sobre red visual congelada: mayor precisión ibérica con 0,0 % de olvido garantizado",
    )

    intro_p20 = (
        f"Boletáculo® Vision v2.0 da un salto cualitativo desde v1.0 (3.950 fotos, checkpoint profundo de 106 MiB con "
        f"deriva del 36,67 % sobre especies generales) hasta un corpus curado de {_fmt_int_es(tot_imgs_v2)} fotografías "
        f"reales de campo en 11 clases ibéricas ({_fmt_int_es(n_train_uniq)} entrenamiento × 3 aumentos = {_fmt_int_es(n_train_emb)} "
        f"representaciones visuales, {_fmt_int_es(sp2['val'])} validación, {_fmt_int_es(sp2['test'])} test estrictamente "
        f"ciego + {n_ret_anc} anclas externas independientes). Todas las particiones se deduplican perceptualmente "
        f"y se separan por observación completa para impedir que dos fotos del mismo ejemplar crucen entre train y test."
    )
    y = gp.draw_context_intro(
        ax, y,
        "Escala, limpieza taxonómica y cero fuga de ejemplares en el corpus Vision v2.0",
        intro_p20,
        accent=gp.TERRACOTTA, fontsize=7.05, linespacing=1.20,
    )

    # Math / NDA Box
    eq20_h = 0.106
    if not is_int:
        gp._draw_nda_formula_placeholder(
            ax, y, eq20_h,
            "Arquitectura Boletáculo® Vision v2.0: adaptador ligero (1,6 MB), calibración y Safety Gate",
            "Sobre una red visual congelada (pesos 100 % inmutables que preservan íntegro el catálogo micológico general), "
            "entrenamos un adaptador ligero ibérico de 1,6 MB con pérdida asimétrica orientada a seguridad alimentaria, "
            "calibración probabilística en validación, incertidumbre estocástica y Safety Gate conservador de veto ante tóxicas.",
            border_color=gp.OCEAN,
        )
    else:
        gp.draw_card(ax, 0.068, y - eq20_h, 0.864, eq20_h, facecolor=gp.WARM, edgecolor=gp.OCEAN, lw=0.85, radius=0.008)
        _draw_card_title(
            ax, gp, 0.086, y - 0.009,
            "Formulación Vision v2.0: ConvNeXt-Base congelado + IberianAdapterHead (1,6 MB) + pérdida asimétrica 5×",
            0.828, gp.OCEAN, fontsize=6.5,
        )
        ax.text(
            0.50, y - 0.039,
            r"$z_i = f_{\mathrm{ConvNeXt}}^{\mathrm{frozen}}(x_i)\in\mathbb{R}^{1024},\quad "
            r"\ell_i = W_2\,\mathrm{MC\,Drop}_{0.3}\!\left(\mathrm{GELU}(W_1\,\mathrm{LN}(z_i))\right)\in\mathbb{R}^{11},\quad "
            r"p_i = \mathrm{softmax}(\ell_i / T)$",
            fontsize=7.8, color=gp.INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.071,
            r"$\mathcal{L}_{\mathrm{Asym}} = \mathrm{CE}_w(\ell_i, y_i) + 4.0\,\mathbb{I}[y_i\in\mathcal{D}]\,(-\log(1 - \sum_{c\in\mathcal{E}} p_{i,c})),\qquad "
            r"T = 0.8886,\quad \mathrm{MC}(20)\;\bar{\sigma}=0.0912$",
            fontsize=7.55, color=gp.CRIMSON, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.094,
            "Safety Gate post-hoc calibrado en val (n = 1.615): Equilibrado τ = 0,25 · Producción τ = 0,15 · Estricto τ = 0,08 · 0 grad. en backbone -> KL = 0,0.",
            fontfamily=gp._sans_family(), fontsize=6.05, color=gp.MUTED, ha="center", va="center",
        )
    y -= (eq20_h + 0.010)

    # Figura 15 card: Architecture top + 2x4 field plate bottom
    fig15_top = y
    fig15_bot = 0.168
    gp.draw_card(ax, 0.068, fig15_bot, 0.864, fig15_top - fig15_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    _draw_card_title(
        ax, gp, 0.086, fig15_top - 0.011,
        "Figura 15 · Arquitectura congelada anti-olvido (1,6 MB) y lámina taxonómica ibérica con métricas Vision v2.0 (n = 1.640)",
        0.828, gp.MOSS, fontsize=6.6,
    )
    inner_top = fig15_top - 0.032
    inner_bot = fig15_bot + 0.044
    inner_h = inner_top - inner_bot
    arch_h = inner_h * 0.37
    plate_h = inner_h * 0.59
    pp2.draw_vision_v2_architecture_diagram(fig, [0.090, inner_top - arch_h, 0.820, arch_h], gp, edition=edition)
    pp2.plot_iberian_boletus_field_plate_v2(fig, [0.094, inner_bot, 0.812, plate_h], gp, data)

    cap15 = (
        "Figura 15. (A) Flujo bifurcado de Vision v2.0: al mantener congelada la red visual base, el catálogo general conserva "
        "exactamente el 100,0 % de sus predicciones (KL = 0,0) mientras el adaptador de 1,6 MB especializa las 11 clases ibéricas. "
        "(B) Ocho especies reales del conjunto verificado con su Recall y F1 en el test ciego n = 1.640."
    )
    _draw_fitted_body(ax, gp, 0.086, fig15_bot + 0.034, 0.828, 0.030, cap15, preferred_fs=6.45, preferred_ls=1.16, color=gp.MUTED, is_sans=True)

    # Bottom architectural argument strip
    bot20_top = fig15_bot - 0.010
    bot20_h = bot20_top - 0.072
    gp.draw_card(ax, 0.068, 0.072, 0.864, bot20_h, facecolor=gp.WARM, edgecolor=gp.MOSS, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.072), 0.007, bot20_h, facecolor=gp.MOSS, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.088, bot20_top - 0.009,
        "Por qué congelar la red base y entrenar un adaptador ligero de 1,6 MB supera al ajuste profundo",
        0.826, gp.MOSS, fontsize=6.65,
    )
    arch20_txt = (
        "Frente a la intuición clásica de descongelar capas profundas, nuestras pruebas sobre el corpus ibérico confirman "
        "tres ventajas decisivas del adaptador ligero (1,6 MB): (1) mayor generalización real en test ciego (85,73 % "
        "Top-1 frente a 84,94 % en ajuste profundo, al evitar sobreajuste a fondos de hojarasca); (2) huella 65× menor "
        "(1,6 MB frente a 106 MiB en v1.0), abriendo la puerta a ejecución local en teléfono móvil sin cobertura en sierra; "
        "y (3) garantía matemática de 0,0 % de olvido catastrófico sobre especies externas frente al 36,67 % de deriva observado en v1.0."
    )
    _draw_fitted_body(ax, gp, 0.088, bot20_top - 0.025, 0.826, bot20_h - 0.030, arch20_txt, preferred_fs=6.8, preferred_ls=1.18, color=gp.SOFT)
    pages.append(fig)

    # =========================================================================
    # PAGE 21 — SEC 15.2: EVOLUCIÓN ZERO-SHOT -> v1.0 -> v2.0 Y 11 CLASES
    # =========================================================================
    zs2 = v2["baseline_zero_shot_test"]
    t1_v1 = v1["boletaculo_vision_v1_test"]
    zs_map = {r["slug"]: r for r in zs2["per_class"]}
    v1_map = {r["slug"]: r for r in t1_v1["per_class"]}
    v2_list = t2["per_class"]
    nobles = ["boletus_edulis", "boletus_pinophilus", "boletus_aereus", "boletus_reticulatus"]
    n4_v1 = float(np.mean([v1_map[s]["f1_pct"] for s in nobles]))
    n4_v2 = float(np.mean([r["f1_pct"] for r in v2_list if r["slug"] in nobles]))

    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 21, total_pages, "15.2 Vision v2.0: evolución y 11 clases")
    y = gp.draw_section_head(
        ax, 0.916, "15.2",
        "Evolución Zero-Shot -> v1.0 -> v2.0 y desglose de 11 clases",
        "Evaluación homogénea en test ciego de n = 1.640 ejemplares reales y salto de +22,3 pts en Boletus edulis",
    )

    # Tabla 14: ALL 11 classes + Summary Row dynamically read
    _draw_card_title(
        ax, gp, 0.068, y,
        f"Tabla 14 · Rendimiento por especie en test ciego Vision v2.0 (n = {_fmt_int_es(t2['n_samples'])}) frente a Zero-Shot y Vision v1.0",
        0.864, gp.INK, fontsize=6.65,
    )
    y -= 0.013

    cat_es = {
        "edible": "Comestible",
        "toxic": "Tóxica",
        "bitter": "Amarga",
        "bluing_caution": "Azulea/prec.",
        "edible_lookalike": "Afín comest.",
        "non_boletus": "No Boletus",
    }
    rstep14 = 0.0205
    t14_h = 0.022 + 12 * rstep14 + 0.008
    gp.draw_card(ax, 0.068, y - t14_h, 0.864, t14_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y - 0.021), 0.864, 0.021, facecolor=gp.WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y - 0.021, y - 0.021], color=gp.BORDER, lw=0.7)

    cx14 = [0.076, 0.280, 0.370, 0.432, 0.510, 0.592, 0.676, 0.760, 0.842]
    w14 = [0.198, 0.086, 0.056, 0.072, 0.076, 0.078, 0.078, 0.076, 0.084]
    hdrs14 = ["Especie (11 clases)", "Categoría", "Test n", "ZS F1", "v1.0 F1", "v2.0 Prec.", "v2.0 Rec.", "v2.0 F1", "ΔF1 (v2-v1)"]
    for xc, wc, ht in zip(cx14, w14, hdrs14):
        _draw_table_cell(ax, gp, xc, y - 0.0105, ht, wc, fontsize=5.5, weight="bold", color=gp.MUTED)

    ry = y - 0.032
    for idx_c, rv2 in enumerate(v2_list):
        slug = rv2["slug"]
        rz = zs_map[slug]
        rv1 = v1_map[slug]
        if idx_c > 0:
            ax.plot([0.074, 0.926], [ry + rstep14 * 0.50, ry + rstep14 * 0.50], color="#EFECE3", lw=0.45)
        is_edulis = (slug == "boletus_edulis")
        is_hi = slug in ("boletus_edulis", "boletus_aereus", "rubroboletus_satanas")
        if is_edulis:
            ax.add_patch(Rectangle((0.070, ry - rstep14 * 0.45), 0.860, rstep14 * 0.90, facecolor="#FBF0EB", edgecolor="none"))
        df1 = float(rv2["f1_pct"]) - float(rv1["f1_pct"])
        wt = "bold" if is_hi else "normal"
        dcol = gp.CRIMSON if rv2["is_dangerous"] else (gp.MOSS if rv2["category"] == "edible" else gp.OCEAN)
        sp_disp = rv2["scientific_name"].replace("Otros hongos silvestres no Boletus", "Otros no-Boletus (neg. duros)")
        _draw_table_cell(ax, gp, cx14[0], ry, sp_disp, w14[0], fontsize=5.95, weight=wt, style="italic" if "Otros" not in sp_disp else "normal", color=gp.TERRACOTTA if is_edulis else gp.INK, serif=True)
        _draw_table_cell(ax, gp, cx14[1], ry, cat_es.get(rv2["category"], rv2["category"]), w14[1], fontsize=5.55, weight="bold" if rv2["is_dangerous"] else "normal", color=dcol)
        _draw_table_cell(ax, gp, cx14[2], ry, str(rv2["support"]), w14[2], fontsize=5.65, color=gp.MUTED)
        _draw_table_cell(ax, gp, cx14[3], ry, f"{gp.fmt_es(rz['f1_pct'], 1)} %", w14[3], fontsize=5.65, color=gp.CRIMSON if rz["f1_pct"] < 1.0 else gp.SOFT)
        _draw_table_cell(ax, gp, cx14[4], ry, f"{gp.fmt_es(rv1['f1_pct'], 1)} %", w14[4], fontsize=5.65, color=gp.SOFT)
        _draw_table_cell(ax, gp, cx14[5], ry, f"{gp.fmt_es(rv2['precision_pct'], 1)} %", w14[5], fontsize=5.65, weight=wt, color=gp.SOFT)
        _draw_table_cell(ax, gp, cx14[6], ry, f"{gp.fmt_es(rv2['recall_pct'], 1)} %", w14[6], fontsize=5.7, weight="bold", color=gp.TERRACOTTA if is_edulis else (gp.MOSS if rv2["recall_pct"] >= 90 else gp.INK))
        _draw_table_cell(ax, gp, cx14[7], ry, f"{gp.fmt_es(rv2['f1_pct'], 1)} %", w14[7], fontsize=5.75, weight="bold", color=gp.TERRACOTTA if is_edulis else gp.INK)
        d_col_txt = gp.TERRACOTTA if df1 >= 15 else (gp.MOSS if df1 > 0 else gp.MUTED)
        _draw_table_cell(ax, gp, cx14[8], ry, f"{gp.fmt_signed_es(df1, 1)} pts", w14[8], fontsize=5.7, weight="bold" if df1 >= 4 else "normal", color=d_col_txt)
        ry -= rstep14

    # Summary row (Macro-F1 & 4 Nobles)
    ax.plot([0.072, 0.928], [ry + rstep14 * 0.50, ry + rstep14 * 0.50], color=gp.BORDER, lw=0.8)
    ax.add_patch(Rectangle((0.070, ry - rstep14 * 0.45), 0.860, rstep14 * 0.90, facecolor=gp.WARM, edgecolor="none", alpha=0.90))
    _draw_table_cell(ax, gp, cx14[0], ry, "Global Macro-F1 · (Media 4 nobles)", w14[0] + 0.08, fontsize=5.7, weight="bold", color=gp.MOSS)
    _draw_table_cell(ax, gp, cx14[2], ry, _fmt_int_es(t2["n_samples"]), w14[2], fontsize=5.7, weight="bold", color=gp.INK)
    _draw_table_cell(ax, gp, cx14[3], ry, f"{gp.fmt_es(zs2['macro_f1_pct'], 1)} %", w14[3], fontsize=5.7, weight="bold", color=gp.MUTED)
    _draw_table_cell(ax, gp, cx14[4], ry, f"{gp.fmt_es(t1_v1['macro_f1_pct'], 1)} % ({gp.fmt_es(n4_v1, 1)})", w14[4] + 0.008, fontsize=5.4, weight="bold", color=gp.OCEAN)
    _draw_table_cell(ax, gp, cx14[5], ry, "Top-1:", w14[5], fontsize=5.6, weight="bold", color=gp.MUTED)
    _draw_table_cell(ax, gp, cx14[6], ry, f"{gp.fmt_es(t2['top1_acc_pct'], 2)} %", w14[6], fontsize=5.75, weight="bold", color=gp.MOSS)
    _draw_table_cell(ax, gp, cx14[7], ry, f"{gp.fmt_es(t2['macro_f1_pct'], 2)} %", w14[7], fontsize=5.75, weight="bold", color=gp.MOSS)
    _draw_table_cell(ax, gp, cx14[8], ry, f"4-nob. +{gp.fmt_es(round(n4_v2, 2) - round(n4_v1, 2), 2)}", w14[8], fontsize=5.55, weight="bold", color=gp.TERRACOTTA)
    y -= (t14_h + 0.011)

    # Figura 16 card
    fig16_top = y
    fig16_bot = 0.210
    gp.draw_card(ax, 0.068, fig16_bot, 0.864, fig16_top - fig16_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    _draw_card_title(
        ax, gp, 0.086, fig16_top - 0.011,
        "Figura 16 · Evolución global (Zero-Shot -> v1.0 -> Vision v2.0) y salto F1 por especie en test ciego (n = 1.640)",
        0.828, gp.MOSS, fontsize=6.6,
    )
    plot_y16 = fig16_bot + 0.078
    plot_h16 = max(0.170, (fig16_top - 0.044) - plot_y16)
    pp2.plot_vision_v2_benchmark_bars(
        fig,
        [0.114, plot_y16, 0.355, plot_h16],
        [0.562, plot_y16, 0.348, plot_h16],
        gp, data, edition=edition,
    )
    cap16 = (
        f"Figura 16. (A) Vision v2.0 eleva el Top-1 y Macro-F1 a {gp.fmt_es(t2['top1_acc_pct'], 2)} %, la media F1 de los "
        f"4 boletus nobles a {gp.fmt_es(n4_v2, 2)} % (+{gp.fmt_es(round(n4_v2, 2) - round(n4_v1, 2), 2)} pts vs. v1.0) y recupera el 100,0 % "
        f"de retención sin olvido (vs. 63,3 % en v1.0). (B) Salto sobresaliente en B. edulis (+22,3 pts F1), "
        f"B. pinophilus (+4,6 pts), B. reticulatus (+5,2 pts) e I. badia (+6,0 pts)."
    )
    _draw_fitted_body(ax, gp, 0.086, fig16_bot + 0.036, 0.828, 0.032, cap16, preferred_fs=6.4, preferred_ls=1.15, color=gp.MUTED, is_sans=True)

    # Biological / Data Interpretation Card
    bot21_top = fig16_bot - 0.010
    bot21_h = bot21_top - 0.072
    gp.draw_card(ax, 0.068, 0.072, 0.864, bot21_h, facecolor=gp.WARM, edgecolor=gp.TERRACOTTA, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.072), 0.007, bot21_h, facecolor=gp.TERRACOTTA, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.088, bot21_top - 0.009,
        "Lectura biológica y de datos: cómo la curación de 10.997 imágenes resolvió el cuello de botella de Boletus edulis",
        0.826, gp.TERRACOTTA, fontsize=6.65,
    )
    bio21_txt = (
        "En Vision v1.0 (3.950 imágenes), B. edulis sufría infrarrepresentación relativa frente a especies morfológicamente "
        "hermanas (B. reticulatus y B. pinophilus), estancando su sensibilidad en 54,7 % (F1 59,79 %). Ampliar el corpus "
        "ibérico a 10.997 fotografías reales balanceadas (~150 ejemplares independientes por clase en test ciego, casi 3× más "
        "potencia estadística) incorporando estadios jóvenes de sombrero blanco, ejemplares maduros y planos de retículo "
        "y poros impulsó el Recall de B. edulis al 84,56 % (F1 82,08 %, +22,29 pts) y elevó la media de los 4 nobles en "
        "+7,35 pts (72,78 -> 80,13 %). La variación aparente en B. aereus (85,7 -> 83,1 % F1) responde a un test 2× más "
        "amplio y exigente (n = 152 frente a 79), manteniendo 85,0 % de sensibilidad en ejemplares mediterráneos (n = 113)."
    )
    _draw_fitted_body(ax, gp, 0.088, bot21_top - 0.025, 0.826, bot21_h - 0.031, bio21_txt, preferred_fs=6.8, preferred_ls=1.18, color=gp.SOFT)
    pages.append(fig)

    # =========================================================================
    # PAGE 22 — SEC 15.3: MATRIZ 11x11, SAFETY GATE, ABLACIÓN Y LÍMITES ÓPTICOS
    # =========================================================================
    sw_map = {float(r["tau_danger"]): r for r in v2["safety_gate_sweep"]}
    sw_bal = sw_map[0.25]
    sw_prd = sw_map[0.15]
    sw_str = sw_map[0.08]
    fa_v1 = vb["forgetting_audit_real_n120"]
    fa_v2 = v2["forgetting_audit"]

    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 22, total_pages, "15.3 Matriz, Safety Gate, ablación y óptico")
    y = gp.draw_section_head(
        ax, 0.916, "15.3",
        "Matriz de confusión, Safety Gate, ablación y límites ópticos",
        "Seguridad alimentaria en n = 585 muestras peligrosas, diversidad geográfica en B. aereus y satélite multiespectral",
    )

    # Figura 17: Spacious 2x2 scientific dashboard card
    fig17_top = y
    fig17_bot = 0.222
    gp.draw_card(ax, 0.068, fig17_bot, 0.864, fig17_top - fig17_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    _draw_card_title(
        ax, gp, 0.086, fig17_top - 0.011,
        "Figura 17 · Matriz 11×11 (A), curva Safety Gate (B), ablación geográfica y olvido cero (C) y diagnóstico operativo (D)",
        0.828, gp.MOSS, fontsize=6.55,
    )

    # Top row panels: A (left) and B (right)
    top_y_ax = 0.575
    top_h_ax = (fig17_top - 0.048) - top_y_ax
    bot_y_ax = 0.296
    bot_h_ax = 0.195

    pp2.plot_vision_v2_confusion_matrix(
        fig, [0.138, top_y_ax, 0.352, top_h_ax], gp, data,
        title="A. Matriz normalizada Vision v2.0 (n = 1.640)",
    )
    pp2.plot_vision_v2_safety_and_ablation(
        fig,
        [0.562, top_y_ax, 0.348, top_h_ax],
        [0.120, bot_y_ax, 0.376, bot_h_ax],
        gp, data, edition=edition,
        title_a="B. Safety Gate: rechazo peligrosas vs. Top-1",
        title_b="C. Ablación B. aereus (n=113) y retención (n=120)",
    )

    # Panel D (bottom-right inset diagnostic card inside Figure 17)
    d_x, d_y, d_w, d_h = 0.522, 0.264, 0.394, 0.244
    gp.draw_card(ax, d_x, d_y, d_w, d_h, facecolor=gp.WARM, edgecolor=gp.CRIMSON, lw=0.8, radius=0.007)
    _draw_card_title(
        ax, gp, d_x + 0.012, d_y + d_h - 0.009,
        "D. Regímenes Safety Gate (n = 585 peligrosas) y confusiones",
        d_w - 0.022, gp.CRIMSON, fontsize=6.0,
    )

    # Mini 4-row Safety Gate summary inside Panel D
    sg_y = d_y + d_h - 0.027
    sg_rows = [
        ("Sin puerta" if not is_int else "Raw (sin puerta)", f"{gp.fmt_es(t2['top1_acc_pct'], 2)} %", f"{gp.fmt_es(t2['toxic_rejection_pct'], 2)} %", f"{t2['toxic_false_edible_count']} FE", False, gp.MUTED),
        ("Equilibrado" if not is_int else "Equilib. (τ=0,25)", f"{gp.fmt_es(sw_bal['test_top1_pct'], 2)} %", f"{gp.fmt_es(sw_bal['test_toxic_rejection_pct'], 2)} %", f"{sw_bal['test_false_edible']} FE", False, gp.OCEAN),
        ("Producción" if not is_int else "Prod. (τ=0,15)", f"{gp.fmt_es(sw_prd['test_top1_pct'], 2)} %", f"{gp.fmt_es(sw_prd['test_toxic_rejection_pct'], 2)} %", f"{sw_prd['test_false_edible']} FE", True, gp.MOSS),
        ("Estricto" if not is_int else "Estricto (τ=0,08)", f"{gp.fmt_es(sw_str['test_top1_pct'], 2)} %", f"{gp.fmt_es(sw_str['test_toxic_rejection_pct'], 2)} %", f"{sw_str['test_false_edible']} FE*", True, gp.CRIMSON),
    ]
    scx = [d_x + 0.012, d_x + 0.140, d_x + 0.228, d_x + 0.318]
    sw_cols = [0.124, 0.084, 0.084, 0.068]
    for xc, wc, ht in zip(scx, sw_cols, ["Modo", "Top-1", "Rechazo", "Falso com."]):
        _draw_table_cell(ax, gp, xc, sg_y, ht, wc, fontsize=5.1, weight="bold", color=gp.MUTED)
    ax.plot([d_x + 0.010, d_x + d_w - 0.010], [sg_y - 0.008, sg_y - 0.008], color=gp.BORDER, lw=0.5)
    sry = sg_y - 0.018
    for rnm, rt1, rrj, rfe, hi, col in sg_rows:
        wt = "bold" if hi else "normal"
        _draw_table_cell(ax, gp, scx[0], sry, rnm, sw_cols[0], fontsize=5.3, weight=wt, color=col)
        _draw_table_cell(ax, gp, scx[1], sry, rt1, sw_cols[1], fontsize=5.3, weight=wt, color=gp.INK if hi else gp.SOFT)
        _draw_table_cell(ax, gp, scx[2], sry, rrj, sw_cols[2], fontsize=5.3, weight="bold" if hi else "normal", color=col)
        _draw_table_cell(ax, gp, scx[3], sry, rfe, sw_cols[3], fontsize=5.3, weight="bold", color=col)
        sry -= 0.0175

    d_note_y = sry - 0.004
    d_note = (
        "• Fuga casi nula en tóxicas: sin puerta, 10 de los 16 falsos comestibles son la amarga T. felleus y solo 1/139 "
        "R. satanas (99,28 % rechazo). En producción el rechazo sube al 99,32 % (4 FE) y en modo estricto* al 99,49 % "
        "(0/139 R. satanas, 0/143 C. calopus y 0/156 S. luridus; solo 3 T. felleus).\n"
        "• Confusiones benignas y ablación geográfica: los errores residuales ocurren entre especies hermanas "
        "(pinophilus <-> edulis: 16; erythropus <-> luridus: 15+14; aereus <-> reticulatus: 12+11). Incluir diversidad "
        "morfológica global en entrenamiento eleva el recall mediterráneo de B. aereus en +8,9 pts (76,1 -> 85,0 %, n = 113) "
        f"y la red congelada garantiza 0,0 % de olvido (KL = 0,0 vs. {gp.fmt_es(fa_v1['forgetting_delta_pct'], 2)} % / KL = {gp.fmt_es(fa_v1['mean_kl_div'], 3)} en v1.0)."
    )
    _draw_fitted_body(ax, gp, d_x + 0.012, d_note_y, d_w - 0.024, d_note_y - (d_y + 0.007), d_note, preferred_fs=5.95, preferred_ls=1.15, color=gp.SOFT, para_gap=0.002)

    cap17 = (
        "Figura 17. Separación limpia entre el bloque de 4 boletus nobles y las 4 especies peligrosas/amargas (líneas rojas). "
        "El Safety Gate post-hoc permite elegir el compromiso operativo sin reentrenar, garantizando retención 100,0 % en las 120 anclas."
    )
    _draw_fitted_body(ax, gp, 0.086, fig17_bot + 0.028, 0.828, 0.024, cap17, preferred_fs=6.3, preferred_ls=1.15, color=gp.MUTED, is_sans=True)

    # Bottom Card: Sentinel-2 / Multispectral Optical Limits
    bot22_top = fig17_bot - 0.010
    bot22_h = bot22_top - 0.072
    gp.draw_card(ax, 0.068, 0.072, 0.864, bot22_h, facecolor=gp.WARM, edgecolor=gp.OCEAN, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.072), 0.007, bot22_h, facecolor=gp.OCEAN, edgecolor="none"))
    s2_title = (
        "Límites del satélite óptico multiespectral (10 m) frente a la pila biofísica y meteorológica"
        if not is_int else
        f"Papel complementario y límites físicos del satélite Sentinel-2 ({s2_ft['tensor_shape']}, 10 m)"
    )
    _draw_card_title(ax, gp, 0.088, bot22_top - 0.009, s2_title, 0.826, gp.OCEAN, fontsize=6.65)
    if not is_int:
        s2_txt = (
            "• Qué aporta el satélite multiespectral (resolución 10 m, paso semanal): permite vigilar el vigor del dosel "
            "arbóreo (NDVI), el estrés hídrico foliar (NDMI) y detectar cortas forestales, derribos por vendaval o incendios "
            "recientes aún no actualizados en el inventario forestal oficial.\n"
            "• Tres límites físicos que impiden sustituir al Motor de Montaña: (1) la cubierta densa de copas bloquea la "
            "observación óptica directa del suelo micelial; (2) la nubosidad orográfica oculta la sierra justo durante los "
            "frentes otoñales que disparan el brote; y (3) la reflectancia superficial no captura el choque térmico diario "
            "(8–22 d) ni las inversiones nocturnas de heladas en vaguada. Conclusión: capa auxiliar de estado del bosque, "
            "nunca sustituto del relieve 3D ni de las estaciones físicas de montaña."
        )
    else:
        s2_txt = (
            f"• Aplicabilidad de Sentinel-2 ({s2_ft['tensor_shape']}, parche 640×640 m a 10 m): {s2_ft['applicability']} "
            "Resulta valioso para vigilar NDVI/NDMI semanal y cambios recientes de masa (cortas o incendios no reflejados en MFE25).\n"
            f"• Tres límites estructurales: (1) {s2_ft['limits'][0]} (2) {s2_ft['limits'][1]} (3) {s2_ft['limits'][2]} "
            "Conclusión: en v2.x actuará como capa semanal de estado del dosel, nunca en sustitución de AEMET/SAIH ni del MDT."
        )
    _draw_fitted_body(ax, gp, 0.088, bot22_top - 0.026, 0.826, bot22_h - 0.032, s2_txt, preferred_fs=6.75, preferred_ls=1.18, color=gp.SOFT, para_gap=0.0022)
    pages.append(fig)

    # =========================================================================
    # PAGE 23 — SEC 16: REALIDAD DE CAMPO (AFLUENCIA, INTEGRIDAD, RECOLECTOR+, GNSS)
    # =========================================================================
    crowd = integ["crowding_study"]
    cclf = integ["corruption_classifier"]
    mcrowd = mdemo["crowding_experiment_morcuera"]
    slope_a, slope_b = mcrowd[0], mcrowd[1]

    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 23, total_pages, "16. Realidad de campo, Recolector+ y GNSS")
    y = gp.draw_section_head(
        ax, 0.916, "16",
        "Realidad de campo: afluencia, integridad, Recolector+ y GNSS",
        "De P(brotación) a P(hallazgo), prueba unitaria del escudo de 7 señales, agente conectado e ingeniería posicional",
    )

    # Figura 18 card
    fig18_top = y
    fig18_bot = 0.514
    gp.draw_card(ax, 0.068, fig18_bot, 0.864, fig18_top - fig18_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    _draw_card_title(
        ax, gp, 0.086, fig18_top - 0.011,
        "Figura 18 · Sesgo de accesibilidad y efecto fin de semana en Morcuera (A) y test unitario del escudo de 7 señales (B)",
        0.828, gp.CRIMSON, fontsize=6.6,
    )
    plot_y18 = fig18_bot + 0.096
    plot_h18 = max(0.175, (fig18_top - 0.044) - plot_y18)
    pp2.plot_field_crowding_and_integrity(
        fig,
        [0.114, plot_y18, 0.354, plot_h18],
        [0.620, plot_y18, 0.292, plot_h18],
        gp, data, edition=edition,
    )
    cap18 = (
        f"Figura 18. (A) Auditoría de accesibilidad ({crowd['n_sightings']} citas reales frente a {crowd['n_random_forest_bg']} puntos forestales, "
        f"AUC sesgo = {gp.fmt_es(crowd['accessibility_bias_roc_auc'], 3)}): los rodales a < 15 min acumulan 8,99× más visitas (mediana 113,4 vs. 175,3 min); "
        f"en Puerto de la Morcuera la ladera cercana (14,6 min) cae -30,6 % en sábado (66,0 -> 45,8 %), mientras el pinar remoto (75,8 min) retiene 70,9 %. "
        f"(B) Respuesta P(corrupción) ante 2 reportes válidos (P1–P2) y 4 trampas sintéticas gruesas (P3–P6)."
    )
    _draw_fitted_body(ax, gp, 0.086, fig18_bot + 0.042, 0.828, 0.038, cap18, preferred_fs=6.3, preferred_ls=1.15, color=gp.MUTED, is_sans=True)

    # Middle 2 cards side-by-side: (Left) Crowding + honest unit-test framing; (Right) Recolector+ with Vision v2.0
    mid23_top = fig18_bot - 0.010
    mid23_bot = 0.232
    mid23_h = mid23_top - mid23_bot

    gp.draw_card(ax, 0.068, mid23_bot, 0.422, mid23_h, facecolor=gp.CARD, edgecolor=gp.CRIMSON, lw=0.85, radius=0.009)
    ax.add_patch(Rectangle((0.068, mid23_top - 0.006), 0.422, 0.006, facecolor=gp.CRIMSON, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.084, mid23_top - 0.013,
        "16.1 Afluencia recolectora y lectura honesta del escudo de 7 señales",
        0.390, gp.CRIMSON, fontsize=6.5,
    )
    left23_txt = (
        "• De biología a cesta real: acoplar el potencial biológico con el coste de marcha en pendiente"
        + (" (función de Tobler, 1993 + tráfico DGT)" if is_int else " y la ocupación de accesos")
        + " explica por qué laderas óptimas junto a aparcamientos se esquilman el sábado (-30,6 % en Morcuera) mientras "
        "vaguadas a > 60 min permanecen intactas.\n"
        "• Escudo de 7 señales (coherencia de hábitat H, clima F, metadatos EXIF, confirmación Vision v2.0, reputación, "
        "consenso vecino y detección de ráfagas): clasifica cada reporte en confiable, revisión o cuarentena automática "
        "(peso = 0,0) para impedir contaminación del modelo.\n"
        f"• Encuadre metodológico honesto: en nuestro test unitario adversarial ({cclf['n_legitimate']} citas reales frente "
        f"a {cclf['n_corrupted']} trampas sintéticas gruesas en asfalto, agua, cresta helada y EXIF falso), el filtro "
        f"separa el 100 % (AUC = 1,00, Brier = {gp.fmt_es(cclf['brier_score'], 4)}, falsa cuarentena {gp.fmt_es(cclf['false_quarantine_legitimate_pct'], 1)} %). "
        "Presentamos esta cifra estrictamente como verificación unitaria contra anomalías evidentes, no como garantía "
        "frente a engaños sutiles dentro de bosque apto, que exigirán auditoría continua en campo."
    )
    _draw_fitted_body(ax, gp, 0.084, mid23_top - 0.031, 0.390, mid23_h - 0.038, left23_txt, preferred_fs=6.7, preferred_ls=1.18, color=gp.SOFT, para_gap=0.0024)

    gp.draw_card(ax, 0.510, mid23_bot, 0.422, mid23_h, facecolor=gp.WARM, edgecolor=gp.TERRACOTTA, lw=0.85, radius=0.009)
    ax.add_patch(Rectangle((0.510, mid23_top - 0.006), 0.422, 0.006, facecolor=gp.TERRACOTTA, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.526, mid23_top - 0.013,
        "16.2 Recolector+: agente de campo conectado a Vision v2.0 y cotos",
        0.390, gp.TERRACOTTA, fontsize=6.5,
    )
    right23_txt = (
        "A diferencia de un chatbot genérico desconectado del territorio, Recolector+ opera en Boletaria Studio "
        "mediante herramientas verificadas (tool-calling) directamente sobre toda la pila científica:\n"
        "• Lectura exacta del píxel: consulta cota, pendiente, humedad topográfica, orientación y árbol simbionte bajo "
        "la ubicación consultada en cualquiera de las 8 comarcas activas.\n"
        "• Diagnóstico meteorológico de montaña: resume la lluvia real y el choque térmico de los últimos 29 días, "
        "alerta de inversión térmica de heladas o sombra Foehn y muestra la banda de confianza (+1..+10 d).\n"
        "• Cumplimiento normativo instantáneo: cruza la coordenada contra las 19 geovallas legales activas (Parques "
        "Nacionales, reservas prohibidas y cotos regulados de Madrid, Soria, Segovia y Ávila) enlazando al permiso oficial.\n"
        "• Visión segura y descongestión: invoca Boletáculo® Vision v2.0 (1,6 MB, 99,32 % rechazo de peligrosas en "
        "producción) al fotografiar un ejemplar y propone alternativas serenas cuando prevé saturación de fin de semana."
    )
    _draw_fitted_body(ax, gp, 0.526, mid23_top - 0.031, 0.390, mid23_h - 0.038, right23_txt, preferred_fs=6.7, preferred_ls=1.18, color=gp.SOFT, para_gap=0.0024)

    # Bottom Compact GNSS Canopy Engineering Callout
    bot23_top = mid23_bot - 0.011
    bot23_h = bot23_top - 0.072
    gp.draw_card(ax, 0.068, 0.072, 0.864, bot23_h, facecolor=gp.CARD, edgecolor=gp.OCEAN, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.072), 0.007, bot23_h, facecolor=gp.OCEAN, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.088, bot23_top - 0.010,
        "16.3 Ingeniería GNSS móvil bajo dosel forestal: desacoplo vertical exacto y estabilidad del kernel local",
        0.826, gp.OCEAN, fontsize=6.65,
    )
    gnss_txt = (
        "• Ruido real del smartphone bajo pinar o robledal: los receptores móviles L1/L5 registran un error horizontal "
        "CEP50 de 5–18 m (CEP95 15–35 m), pero un error vertical bruto 1,5–2,5× superior (±15–30 m, típicamente ±25 m). "
        "Usar esa altitud GNSS bruta falsearía cotas límite e introduciría un sesgo térmico artificial de ±0,15 °C.\n"
        "• Proyección obligatoria sobre relieve oficial: Boletáculo® ignora por diseño la altitud Z del GPS y proyecta "
        "(lat, lon) sobre el modelo digital del terreno oficial, reduciendo el error vertical de ±25 m a ±0,2–0,5 m. "
        "Sobre una ladera de 22°, una deriva horizontal de 15 m desplaza la cota proyectada apenas 6,1 m (< 0,04 °C).\n"
        "• Estabilidad del núcleo micelial y controles de app: incluso ante una deriva de 18 m, el kernel espacial sufre "
        "una atenuación despreciable: exp(-18² / (2σ²)) ≈ 0,995 (< 0,5 % de variación"
        + (" sobre σ = 180 m" if is_int else " sobre el radio local del rodal")
        + "). Si el chip informa incertidumbre > 25 m, la app solicita 8–10 s de reposo estático y evalúa coherencia "
        "de arbolado en el entorno inmediato para no penalizar citas legítimas en ecotonos de claro y bosque."
    )
    _draw_fitted_body(ax, gp, 0.088, bot23_top - 0.027, 0.826, bot23_h - 0.033, gnss_txt, preferred_fs=6.75, preferred_ls=1.18, color=gp.SOFT, para_gap=0.0022)
    pages.append(fig)

    # =========================================================================
    # PAGE 24 — SEC 17: INCERTIDUMBRE OPERATIVA, APRENDIZAJE ACTIVO Y MEMORIA
    # =========================================================================
    al_eff = v05["study_a_uncertainty_and_active_learning"]["a2_active_learning_simulation"]["sample_efficiency"]["match_random_at_n42"]
    b_th = v05["study_b_memory_recall_synthetic_data"]["threshold_analysis"]

    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 24, total_pages, "17. Incertidumbre, aprendizaje activo y memoria")
    y = gp.draw_section_head(
        ax, 0.916, "17",
        "Incertidumbre operativa, aprendizaje activo y memoria temporal",
        "Incertidumbre real ya desplegada en Boletaria Studio, protocolo con validadores y disciplina de fechas imprecisas",
    )

    # Figura 19 card
    fig19_top = y
    fig19_bot = 0.486
    gp.draw_card(ax, 0.068, fig19_bot, 0.864, fig19_top - fig19_bot, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.010)
    _draw_card_title(
        ax, gp, 0.086, fig19_top - 0.011,
        "Figura 19 · Incertidumbre meteorológica real por horizonte (+1..+7 d) y eficiencia muestral del aprendizaje activo",
        0.828, gp.MOSS, fontsize=6.6,
    )
    plot_y19 = fig19_bot + 0.082
    plot_h19 = max(0.185, (fig19_top - 0.048) - plot_y19)
    pp2.plot_operational_uncertainty_v2(
        fig, [0.114, plot_y19, 0.362, plot_h19], gp, data, edition=edition,
        title="A. Incertidumbre operativa por horizonte (+1 a +7 d)",
    )
    gp.plot_active_learning_curves(
        fig, [0.558, plot_y19, 0.352, plot_h19], data,
        metric="spatial",
        title="B. Curvas de aprendizaje activo espacial (30 semillas)",
        use_math=is_int,
    )
    cap19 = (
        f"Figura 19. (A) Crecimiento empírico del error del Motor Boletaria frente a 8 estaciones físicas (+1 d a +7 d), "
        f"base de las bandas de confianza Alta (+1..+3 d), Media (+4..+5 d) y Baja (+6..+10 d) en Studio. "
        f"(B) Simulación de aprendizaje activo (30 semillas): el criterio híbrido Incertidumbre × Diversidad alcanza el "
        f"AUC espacial de n = 42 salidas aleatorias con n = {gp.fmt_es(al_eff['hybrid_uncertainty_diversity']['n_labels_to_match_spatial_auc'], 1)} "
        f"(-{gp.fmt_es(al_eff['hybrid_uncertainty_diversity']['labels_saved_spatial_auc_pct'], 1)} % etiquetas), mientras QBC puro se estanca por redundancia."
    )
    _draw_fitted_body(ax, gp, 0.086, fig19_bot + 0.038, 0.828, 0.034, cap19, preferred_fs=6.35, preferred_ls=1.15, color=gp.MUTED, is_sans=True)

    # Middle 2 analytical cards
    mid24_top = fig19_bot - 0.011
    mid24_bot = 0.214
    mid24_h = mid24_top - mid24_bot

    gp.draw_card(ax, 0.068, mid24_bot, 0.422, mid24_h, facecolor=gp.WARM, edgecolor=gp.OCEAN, lw=0.85, radius=0.009)
    ax.add_patch(Rectangle((0.068, mid24_top - 0.006), 0.422, 0.006, facecolor=gp.OCEAN, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.084, mid24_top - 0.013,
        "17.1 Incertidumbre real ya operativa en Boletaria Studio",
        0.390, gp.OCEAN, fontsize=6.55,
    )
    left24_txt = (
        "En lugar de depender de métricas sintéticas desconectadas del producto, Boletaria Studio expone ya dos "
        "mecanismos de incertidumbre calibrados sobre datos reales:\n"
        "• Bandas de confianza por horizonte meteorológico: cada mapa futuro etiqueta de forma visible Alta (+1..+3 d: "
        "T_med ~1,21–1,48 °C), Media (+4..+5 d) y Baja (+6..+10 d: lluvia ~2,82 mm/d), junto al comparador histórico de "
        "10 años con banda ±1 DE y la auto-auditoría diaria frente a las 8 estaciones de montaña.\n"
        f"• Dispersión estocástica en Boletáculo® Vision v2.0: mediante {v2['mc_passes']} pasadas estocásticas sobre el "
        f"adaptador ligero de 1,6 MB (dispersión predictiva media σ = {gp.fmt_es(v2['mean_mc_std_pred'], 3)}), el sistema "
        f"identifica fotografías ambiguas o fuera de distribución y se abstiene automáticamente en el "
        f"{gp.fmt_es(t2['abstain_rate_pct'], 1)} % de casos dudosos, escalando el aviso al usuario antes de emitir veredicto."
    )
    _draw_fitted_body(ax, gp, 0.084, mid24_top - 0.031, 0.390, mid24_h - 0.038, left24_txt, preferred_fs=6.75, preferred_ls=1.18, color=gp.SOFT, para_gap=0.0025)

    gp.draw_card(ax, 0.510, mid24_bot, 0.422, mid24_h, facecolor=gp.CARD, edgecolor=gp.MOSS, lw=0.85, radius=0.009)
    ax.add_patch(Rectangle((0.510, mid24_top - 0.006), 0.422, 0.006, facecolor=gp.MOSS, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.526, mid24_top - 0.013,
        "17.2 Por qué el aprendizaje activo se reserva a validadores acreditados",
        0.390, gp.MOSS, fontsize=6.55,
    )
    right24_txt = (
        "Aunque la Figura 19B confirma un ahorro teórico del -33,3 % en muestreos espaciales (-16,7 % en acoplado) al "
        "combinar incertidumbre y diversidad, el aprendizaje activo NO debe delegarse a recolectores ocasionales por "
        "dos límites físicos bien conocidos en ecología de campo:\n"
        "• Sesgo de accesibilidad (8,99× a < 15 min, AUC = 0,678): las celdas más inciertas se concentran en laderas "
        "alejadas (> 90 min a pie), donde un usuario recreativo rara vez aceptará desplazarse.\n"
        "• Detección imperfecta (p_det < 1): regresar con la cesta vacía NO demuestra ausencia del micelio —pudo ser "
        "recolectado horas antes por presión de fin de semana o permanecer oculto bajo pinocha—. Tratar un paseo sin "
        "éxito como ausencia cierta introduciría falsos negativos severos. Por ello el aprendizaje activo se diseña "
        "exclusivamente para validadores acreditados con transectos de esfuerzo estandarizado y permiso forestal."
    )
    _draw_fitted_body(ax, gp, 0.526, mid24_top - 0.031, 0.390, mid24_h - 0.038, right24_txt, preferred_fs=6.75, preferred_ls=1.18, color=gp.SOFT, para_gap=0.0025)

    # Bottom concise 1-paragraph design note on imprecise human memories
    bot24_top = mid24_bot - 0.011
    bot24_h = bot24_top - 0.072
    gp.draw_card(ax, 0.068, 0.072, 0.864, bot24_h, facecolor=gp.WARM, edgecolor=gp.TERRACOTTA, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.072), 0.007, bot24_h, facecolor=gp.TERRACOTTA, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.088, bot24_top - 0.010,
        "17.3 Nota de diseño sobre recuerdos históricos con fecha imprecisa (desacoplo temporal w_temp = 0)",
        0.826, gp.TERRACOTTA, fontsize=6.65,
    )
    mem24_txt = (
        "Los recolectores experimentados suelen recordar con notable precisión el rodal donde brotaron boletus en "
        "campañas pasadas, pero con incertidumbre de semanas sobre la fecha exacta. Dado que el núcleo fenológico de "
        "choque térmico opera sobre una ventana física estrecha de 8–22 días, introducir fechas aproximadas con error "
        "|Δt| > 15 días en el calibrador temporal F(t) contamina directamente la firma climática (degradando 49 de 75 "
        "escenarios de prueba y elevando hasta +33 pp las falsas alarmas si se inyectan de forma ingenua). En "
        "consecuencia, la regla arquitectónica de Boletáculo® es tajante: cualquier recuerdo retrospectivo sin fecha "
        "verificada por metadatos o con incertidumbre |Δt| > 15 días recibe peso temporal nulo (w_temp = 0), "
        "contribuyendo únicamente como prior espacial local sobre H dentro de un radio acotado (<= 500 m) y manteniendo "
        f"cero escenarios degradados ({b_th['n_scenarios_decoupled_degraded']}/75) sobre la calibración climática."
    )
    _draw_fitted_body(ax, gp, 0.088, bot24_top - 0.028, 0.826, bot24_h - 0.035, mem24_txt, preferred_fs=6.85, preferred_ls=1.19, color=gp.SOFT)
    pages.append(fig)

    # =========================================================================
    # PAGE 25 — SEC 18: EVOLUCIÓN CONTINUA v0.0 -> v1.0 -> VISION v2.0 -> ∞
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 25, total_pages, "18. Evolución continua y hoja de ruta")
    y = gp.draw_section_head(
        ax, 0.916, "18",
        "Evolución continua (v0.0 -> Vision v2.0 -> ∞) y hoja de ruta",
        "Síntesis versionada de hitos ya verificados en producción y próxima frontera científica verificable",
    )

    # Tabla 15 (evo_long updated with all real shipped milestones)
    _draw_card_title(
        ax, gp, 0.068, y,
        "Tabla 15 · Trayectoria versionada de Boletáculo®: de la línea base biofísica a la producción multicomarca actual",
        0.864, gp.INK, fontsize=6.65,
    )
    y -= 0.013

    if not is_int:
        evo_rows = [
            ("v0.0", "Base biofísica sin calibrar (relieve 50 m + bosque + reanálisis climático)", "AUC anual 0,783 · FN 54,9 %", gp.MUTED, False),
            ("v0.1", "Relieve 3D + sombras solares horarias + humedad topográfica + microclima 50 m", "Microclima de vaguadas y laderas", gp.OCEAN, False),
            ("v0.2", "Fusión con 16 años de clima observado en montaña + calibración temporal LOYO", "AUC anual 0,792 · FN 22,0 %", gp.MOSS, False),
            ("v0.3", "Memoria privada local GPS + presión recolectora + escudo de 7 señales", "GPS 0,715 -> 0,751 · Test unit. 100 %", gp.TERRACOTTA, False),
            ("v0.4", "Aprendizaje federado privado (dos mundos zero-leak) + análisis sensibilidad", "DP 0,691 -> 0,734 (+GPS 0,749 / 18,8 % FN)", gp.OCEAN, False),
            ("v1.0", "8 comarcas activas en 4 provincias (Madrid, Soria, Segovia, Ávila) + 19 cotos", "CyL zero-shot 0,802 · Global 0,761 (n=169)", gp.MOSS, True),
            ("Motor V3", "8 estaciones (10 años, 98,8 %) + +1..+10 d + Foehn + inversión + auto-auditoría", "P95 -48 % (14,57->7,62->6,37) · Hel. +59 %", gp.TERRACOTTA, True),
            ("Vision v2.0", "Corpus 10.997 fotos (11 cl.) · adaptador 1,6 MB congelado + Safety Gate + MC", "85,73 % Top-1 · edulis +22,3 · 0 % olvido", gp.CRIMSON, True),
            ("v2.x -> ∞", "Relieve 2 m + kg/ha, redes de cuenca/suelo, satélite semanal, inferencia móvil", "Evolución continua guiada por auditoría", gp.INK, False),
        ]
    else:
        evo_rows = [
            ("v0.0", "Base biofísica sin calibrar (MDT05 + MFE25 + ERA5-Land ~9 km)", "AUC anual 0,783 · FN 54,9 %", gp.MUTED, False),
            ("v0.1", "Relieve 3D + sombras solares horarias + TWI Quinn + microclima 50 m", "Microclima de vaguadas y laderas", gp.OCEAN, False),
            ("v0.2", "Fusión 12.766 d AEMET montaña + calibración LOYO 16 años (choque térmico)", "AUC anual 0,792 · FN 22,0 %", gp.MOSS, False),
            ("v0.3", "Núcleo local GPS 180 m + afluencia (Tobler) + escudo anticorrupción 7 señales", "GPS 0,715 -> 0,751 · Test unit. 100 %", gp.TERRACOTTA, False),
            ("v0.4", "DP-FedAvg (K=5, two-world zero-leak) + sensibilidad climática + GNSS", "DP 0,691 -> 0,734 (+GPS 0,749 / 18,8 % FN)", gp.OCEAN, False),
            ("v1.0", "8 comarcas en 4 provincias (MDT05 + MFE25/GESFOR + 19 cotos / PNSG)", "CyL zero-shot 0,802 · Global 0,761 (n=169)", gp.MOSS, True),
            ("Motor V3", "8 est. AEMET (10 a, 98,8 %) + AIFS/IFS (T 40/60, P 75/25) + Foehn + Tmin + audit", "P95 -48 % (14,57->7,62->6,37) · Hel. +59 %", gp.TERRACOTTA, True),
            ("Vision v2.0", "ConvNeXt congelado + IberianAdapterHead 1,6 MB (10.997 imgs) + 5× + Gate", "85,73 % Top-1 · edulis +22,3 · 0 % olvido", gp.CRIMSON, True),
            ("v2.x -> ∞", "MDT02 (2 m) + Cesefor kg/ha, SAIH/SIAR + Sentinel-2 semanal, on-device móvil", "Evolución continua guiada por auditoría", gp.INK, False),
        ]

    rstep15 = 0.0235
    t15_h = 0.022 + len(evo_rows) * rstep15 + 0.007
    gp.draw_card(ax, 0.068, y - t15_h, 0.864, t15_h, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y - 0.021), 0.864, 0.021, facecolor=gp.WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y - 0.021, y - 0.021], color=gp.BORDER, lw=0.7)
    cx15 = [0.078, 0.166, 0.618]
    w15 = [0.084, 0.446, 0.308]
    for xc, wc, ht in zip(cx15, w15, ["Versión", "Arquitectura y capacidades incorporadas", "Hitos verificados / frontera"]):
        _draw_table_cell(ax, gp, xc, y - 0.0105, ht, wc, fontsize=5.7, weight="bold", color=gp.MUTED)

    ry = y - 0.033
    for idx_e, (vr, ds, hm, cl, hi) in enumerate(evo_rows):
        if idx_e > 0:
            ax.plot([0.074, 0.926], [ry + rstep15 * 0.50, ry + rstep15 * 0.50], color="#EFECE3", lw=0.45)
        if hi:
            ax.add_patch(Rectangle((0.070, ry - rstep15 * 0.44), 0.860, rstep15 * 0.88, facecolor=gp.WARM, edgecolor="none", alpha=0.82))
        _draw_table_cell(ax, gp, cx15[0], ry, vr, w15[0], fontsize=5.95, weight="bold", color=cl)
        _draw_table_cell(ax, gp, cx15[1], ry, ds, w15[1], fontsize=5.85, weight="bold" if hi else "normal", color=gp.INK)
        _draw_table_cell(ax, gp, cx15[2], ry, hm, w15[2], fontsize=5.8, weight="bold", color=cl)
        ry -= rstep15
    y -= (t15_h + 0.014)

    # Section 18.1: Shipped & Validated in Production (2 cards side by side)
    y = gp.draw_subhead(ax, 0.068, y, "18.1 Logros ya validados y operativos en producción (Boletaria Studio)", color=gp.MOSS)
    ship_h = 0.214
    gp.draw_card(ax, 0.068, y - ship_h, 0.422, ship_h, facecolor=gp.WARM, edgecolor=gp.MOSS, lw=0.85, radius=0.009)
    ax.add_patch(Rectangle((0.068, y - 0.006), 0.422, 0.006, facecolor=gp.MOSS, edgecolor="none"))
    _draw_card_title(ax, gp, 0.084, y - 0.014, "Territorio multicomarca, normativa legal y Motor de Montaña V3", 0.390, gp.MOSS, fontsize=6.5)
    ship_l = (
        "• 8 comarcas activas en 4 provincias (2.762 km²: Madrid a 50 m; Soria, Segovia y Ávila a 75 m) con transferencia "
        "zero-shot validada en Castilla y León (ROC-AUC 0,802, Lift +37,4 pts, n = 169 canónico) y 19 geovallas de cotos "
        "y Parques Nacionales integradas.\n"
        "• Archivo real de 10 años en 8 estaciones de montaña (28.888 días, 98,8 % cobertura), memoria hídrica/térmica "
        "-29..0 d real y previsión +1..+10 d con efecto Foehn por viento e inversión de heladas: P95 MAE reducido un "
        "-48 % (14,57 -> 7,62 pts) y un -11,8 % extra en otoño 2026 fuera de muestra (6,37 pts, recall 94,3 %).\n"
        "• Vigilancia diaria automática +1..+14 d (280 jornadas reales, 112 snapshots activos) y bandas de confianza en Studio."
    )
    _draw_fitted_body(ax, gp, 0.084, y - 0.032, 0.390, ship_h - 0.040, ship_l, preferred_fs=6.75, preferred_ls=1.18, color=gp.SOFT, para_gap=0.0025)

    gp.draw_card(ax, 0.510, y - ship_h, 0.422, ship_h, facecolor=gp.WARM, edgecolor=gp.TERRACOTTA, lw=0.85, radius=0.009)
    ax.add_patch(Rectangle((0.510, y - 0.006), 0.422, 0.006, facecolor=gp.TERRACOTTA, edgecolor="none"))
    _draw_card_title(ax, gp, 0.526, y - 0.014, "Visión ibérica segura v2.0, privacidad zero-leak y Recolector+", 0.390, gp.TERRACOTTA, fontsize=6.5)
    ship_r = (
        "• Boletáculo® Vision v2.0 sobre 10.997 fotografías reales (test ciego n = 1.640): adaptador ligero de 1,6 MB "
        "sobre red congelada que logra 85,73 % Top-1 / Macro-F1, eleva B. edulis +22,3 pts (82,08 % F1) y garantiza "
        "0,0 % exacto de olvido en 120 anclas (KL = 0,0).\n"
        "• Safety Gate calibrado en n = 585 peligrosas: 99,32 % de rechazo en producción (4 FE) y 99,49 % en modo "
        "estricto (0/139 R. satanas, 0/143 C. calopus, 0/156 S. luridus), con abstención automática del 14,3 % sin puerta (19,7 % en modo estricto τ=0,08).\n"
        "• Arquitectura de privacidad absoluta (0 bytes espaciales compartidos), proyección altitudinal GNSS exacta "
        "(±25 m -> ±0,2 m), modelo de afluencia descontada y agente conectado Recolector+."
    )
    _draw_fitted_body(ax, gp, 0.526, y - 0.032, 0.390, ship_h - 0.040, ship_r, preferred_fs=6.75, preferred_ls=1.18, color=gp.SOFT, para_gap=0.0025)
    y -= (ship_h + 0.014)

    # Section 18.2: Next Verifiable Frontier (4 clean roadmap cards in 2x2 grid)
    y = gp.draw_subhead(ax, 0.068, y, "18.2 Próxima frontera verificable de ingeniería e investigación (v2.x -> ∞)", color=gp.OCEAN)
    rem_h = y - 0.072
    row_gap = 0.010
    card_rh = (rem_h - row_gap) * 0.5

    roadmap_cards = [
        (
            0.068, y - card_rh, gp.MOSS,
            "1. Relieve a 2 m y productividad real (kg/ha)",
            "Evolucionar a modelos digitales del terreno de 2 m"
            + (" (IGN MDT02 + PNOA-LiDAR)" if is_int else " y teledetección forestal 3D")
            + " acoplados con parcelas científicas de seguimiento"
            + (" (Cesefor/Micocyl)" if is_int else "")
            + " mediante modelos zero-inflated que desacoplen probabilidad de aparición y rendimiento estimado (kg/ha).",
        ),
        (
            0.510, y - card_rh, gp.OCEAN,
            "2. Hidrología de cuenca y satélite multiespectral semanal",
            "Incorporar redes pluviométricas de cabeceras y humedad edáfica directa"
            + (" (SAIH, SIAR y redes autonómicas)" if is_int else " junto a redes regionales de sierra")
            + " y capas semanales multiespectrales a 10 m (NDVI/NDMI) para detectar sequía del dosel, cortas o incendios.",
        ),
        (
            0.068, y - 2 * card_rh - row_gap, gp.OCHRE,
            "3. Inferencia móvil on-device y red de validadores",
            "Desplegar el adaptador Vision v2.0 de 1,6 MB localmente en smartphone sin cobertura de red en montaña, "
            "calibrar ausencias controladas (Brier Score) y activar aprendizaje activo solo con validadores acreditados.",
        ),
        (
            0.510, y - 2 * card_rh - row_gap, gp.CRIMSON,
            "4. Expansión ibérica con idéntica auditoría zero-shot",
            "Consolidar las 8 comarcas operativas de Madrid y Castilla y León (Soria, Segovia y Ávila) y escalar el "
            "mismo protocolo trazable (relieve + bosque + estaciones + cotos) hacia Navarra, Pirineos, Galicia y Cantábrica.",
        ),
    ]
    for rx, ry_b, rcol, rtitle, rbody in roadmap_cards:
        gp.draw_card(ax, rx, ry_b, 0.422, card_rh, facecolor=gp.CARD, edgecolor=gp.BORDER, lw=0.8, radius=0.008)
        ax.add_patch(Rectangle((rx, ry_b), 0.007, card_rh, facecolor=rcol, edgecolor="none"))
        _draw_card_title(ax, gp, rx + 0.017, ry_b + card_rh - 0.010, rtitle, 0.394, rcol, fontsize=6.45)
        _draw_fitted_body(ax, gp, rx + 0.017, ry_b + card_rh - 0.028, 0.394, card_rh - 0.034, rbody, preferred_fs=6.7, preferred_ls=1.18, color=gp.SOFT)
    pages.append(fig)

    # =========================================================================
    # PAGE 26 — SEC 19: BIBLIOGRAFÍA ACADÉMICA, ÉTICA Y COLOFÓN
    # =========================================================================
    fig, ax = gp.new_page()
    gp.draw_running_chrome(ax, 26, total_pages, "19. Bibliografía académica y colofón")
    y = gp.draw_section_head(
        ax, 0.916, "19",
        "Bibliografía académica, fuentes institucionales y colofón",
        "Referencias verificadas de micología ibérica, meteorología de montaña, visión computacional y privacidad",
    )

    if is_int:
        refs = [
            "[1]  Martínez-Peña, F., de-Miguel, S., Pukkala, T., Bonet, J. A., Ortega-Martínez, P., Aldea, J., & Martínez de Aragón, J. (2012). Yield models for ectomycorrhizal mushrooms in Pinus sylvestris forests with special focus on Boletus edulis and Lactarius group deliciosus. Forest Ecology and Management, 282, 63–69.",
            "[2]  Ágreda, T., Águeda, B., Olano, J. M., Vicente-Serrano, S. M., & Fernández-Toirán, M. (2015). Increased evapotranspiration demand in a Mediterranean climate might cause a decline in fungal yields under global warming. Global Change Biology, 21(9), 3499–3510.",
            "[3]  Boddy, L., Büntgen, U., Egli, S., Gange, A. C., Heegaard, E., Kirk, P. M., Mohammad, A., & Kauserud, H. (2014). Climate variation effects on fungal fruiting. Fungal Ecology, 10, 20–33.",
            "[4]  Whiteman, C. D. (2000). Mountain Meteorology: Fundamentals and Applications. Oxford University Press. · Barry, R. G. (2008). Mountain Weather and Climate (3rd ed.). Cambridge University Press. (Orography, Foehn dynamics & cold-air pooling).",
            "[5]  Lang, S., Alexe, M., Chantry, M., Dramsch, J., Pinault, F., Raoult, B., et al. (2024). AIFS — ECMWF's data-driven forecasting system. arXiv:2406.01465. · Lam, R., et al. (2023). Learning skillful medium-range global weather forecasting (GraphCast). Science, 382(6677), 1416–1421.",
            "[6]  Hersbach, H., et al. (2020). The ERA5 global reanalysis. QJRMS, 146, 1999–2049. · Bauer, P., Thorpe, A., & Brunet, G. (2015). The quiet revolution of numerical weather prediction. Nature, 525, 47–55.",
            "[7]  Quinn, P., Beven, K., Chevallier, P., & Planchon, O. (1991). The prediction of hillslope flow paths for distributed hydrological modelling using digital terrain models. Hydrological Processes, 5(1), 59–79.",
            "[8]  Horn, B. K. P. (1981). Hill shading and the reflectance map. Proc. IEEE, 69(1), 14–47. · Barnes, R., Lehman, C., & Mulla, D. (2014). Priority-Flood: an optimal depression-filling and watershed-labeling algorithm for DEMs. Computers & Geosciences, 62, 117–127.",
            "[9]  Picek, L., Šulc, M., Patel, Y., & Matas, J. (2024). FungiTastic: a multi-modal dataset and benchmark for fungal species recognition. CVPR / FGVC. · Liu, Z., et al. (2022). A ConvNet for the 2020s (ConvNeXt). CVPR. · Guo, C., et al. (2017). On calibration of modern neural networks. ICML.",
            "[10] Gal, Y., & Ghahramani, Z. (2016). Dropout as a Bayesian approximation: representing model uncertainty in deep learning. ICML. · Houlsby, N., et al. (2011). Bayesian Active Learning for Classification and Preference Learning (BALD). · Settles, B. (2009). Active Learning literature survey (UW-Madison TR 1648).",
            "[11] McMahan, B., Moore, E., Ramage, D., Hampson, S., & Arcas, B. A. (2017). Communication-efficient learning of deep networks from decentralized data (FedAvg). AISTATS. · Abadi, M., et al. (2016). Deep learning with differential privacy. CCS. · Bun, M., & Steinke, T. (2016). Concentrated differential privacy (zCDP).",
            "[12] Oldenhof, M., Ács, G., Pejó, B., Schuffenhauer, A., Holway, N., Sturm, N., et al. (2023). Industry-scale orchestrated federated learning for drug discovery (MELLODDY). JCIM, 63(10), 2925–2938. · Ahdritz, G., et al. (2024). OpenFold: retraining AlphaFold2 yields new insights. Nature Methods, 21, 1514–1524.",
            "[13] de Frutos, P., Rodríguez-Prado, B., Latorre, J., & Martínez-Peña, F. (2019). Contingent valuation of wild edible mushroom picking in Spain. · Wood, S. A., et al. (2013). · Tobler, W. (1993). Three presentations on geographical analysis and modeling.",
            "[14] Cartografía y redes oficiales españolas: IGN/CNIG (MDT02, MDT05, PNOA-LiDAR 2024), IDEM, IDECyL y MITECO (MFE25-IFN4/GESFOR, Parques Nacionales y Cotos, SAIH, SIAR), IGME-CSIC (MAGNA 1:50.000), AEMET OpenData (8 estaciones de montaña), Cesefor/Micocyl, GBIF España e iNaturalist.",
        ]
    else:
        refs = [
            "[1]  Martínez-Peña, F., de-Miguel, S., Pukkala, T., Bonet, J. A., Ortega-Martínez, P., Aldea, J., & Martínez de Aragón, J. (2012). Yield models for ectomycorrhizal mushrooms in Pinus sylvestris forests with special focus on Boletus edulis and Lactarius group deliciosus. Forest Ecology and Management, 282, 63–69.",
            "[2]  Ágreda, T., Águeda, B., Olano, J. M., Vicente-Serrano, S. M., & Fernández-Toirán, M. (2015). Increased evapotranspiration demand in a Mediterranean climate might cause a decline in fungal yields under global warming. Global Change Biology, 21(9), 3499–3510.",
            "[3]  Boddy, L., Büntgen, U., Egli, S., Gange, A. C., Heegaard, E., Kirk, P. M., Mohammad, A., & Kauserud, H. (2014). Climate variation effects on fungal fruiting. Fungal Ecology, 10, 20–33.",
            "[4]  Whiteman, C. D. (2000). Mountain Meteorology: Fundamentals and Applications. Oxford University Press. · Barry, R. G. (2008). Mountain Weather and Climate (3rd ed.). Cambridge University Press. (Dinámica orográfica, efecto Foehn e inversión térmica en valles).",
            "[5]  Bauer, P., Thorpe, A., & Brunet, G. (2015). The quiet revolution of numerical weather prediction. Nature, 525, 47–55. · Literatura reciente de predicción atmosférica global guiada por datos y ensamblado híbrido físico-neuronal a medio plazo (2023–2025).",
            "[6]  Hersbach, H., et al. (2020). Global climate reanalysis (QJRMS, 146, 1999–2049). · Platt, J. (1999). Probabilistic outputs for support vector machines. · Huber, P. J. (1964). Robust estimation of a location parameter.",
            "[7]  Beven, K. J., & Kirkby, M. J. (1979). A physically based, variable contributing area model of basin hydrology. Hydrological Sciences Bulletin, 24(1), 43–69. · Literatura clásica de índices topográficos de acumulación hídrica en ladera (1991).",
            "[8]  Horn, B. K. P. (1981). Hill shading and the reflectance map. Proc. IEEE, 69(1), 14–47. · Barnes, R., Lehman, C., & Mulla, D. (2014). Priority-Flood: an optimal depression-filling and watershed-labeling algorithm for DEMs. Computers & Geosciences, 62, 117–127.",
            "[9]  Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (2017). On calibration of modern neural networks. ICML. · Literatura moderna de visión por computador fina y reconocimiento fotográfico micológico con redes profundas y transferencia regularizada (2022–2024).",
            "[10] Gal, Y., & Ghahramani, Z. (2016). Dropout as a Bayesian approximation: representing model uncertainty in deep learning. ICML. · Houlsby, N., et al. (2011). Bayesian Active Learning for Classification and Preference Learning (BALD). · Settles, B. (2009). Active Learning literature survey (UW-Madison TR 1648).",
            "[11] McMahan, B., Moore, E., Ramage, D., Hampson, S., & Arcas, B. A. (2017). Communication-efficient learning of deep networks from decentralized data. AISTATS. · Abadi, M., et al. (2016). Deep learning with differential privacy. CCS. · Bun, M., & Steinke, T. (2016). Concentrated differential privacy (zCDP).",
            "[12] Oldenhof, M., Ács, G., Pejó, B., Schuffenhauer, A., Holway, N., Sturm, N., et al. (2023). Industry-scale orchestrated federated learning for drug discovery. Journal of Chemical Information and Modeling, 63(10), 2925–2938.",
            "[13] de Frutos, P., Rodríguez-Prado, B., Latorre, J., & Martínez-Peña, F. (2019). Contingent valuation of wild edible mushroom picking in Spain. · Wood, S. A., et al. (2013). Using social media to quantify nature-based tourism and recreation. · Modelos geográficos de coste peatonal en pendiente (1993).",
            "[14] Fuentes cartográficas, ambientales y meteorológicas públicas oficiales de España: modelos digitales del terreno y teledetección forestal 3D, inventarios forestales nacionales y autonómicos, cartografía litológica oficial, redes meteorológicas de alta montaña, catálogos legales de Parques Nacionales y cotos micológicos, y repositorios científicos verificados de biodiversidad.",
        ]

    # Measure total reference height with exact calibrated sans line height to balance Page 26 cleanly
    ref_avail = y - 0.308
    ref_fs, ref_ls, ref_gap = 6.90, 1.22, 0.0082
    for step in range(14):
        cfs = 6.90 - step * 0.10
        cls = max(1.13, 1.22 - step * 0.006)
        cgap = max(0.0036, 0.0082 - step * 0.00035)
        tot_h = sum(_measure_real_wrapped_height(gp, r, 0.864, cfs, cls, 0.0, is_sans=True)[0] + cgap for r in refs)
        if tot_h <= ref_avail:
            ref_fs, ref_ls, ref_gap = cfs, cls, cgap
            break

    for ref in refs:
        h_r, wblocks_r, lh_r = _measure_real_wrapped_height(gp, ref, 0.864, ref_fs, ref_ls, 0.0, is_sans=True)
        ax.text(
            0.068, y, "\n".join(wblocks_r[0]),
            fontfamily=gp._sans_family(), fontsize=ref_fs, color=gp.SOFT,
            linespacing=ref_ls, va="top", ha="left",
        )
        y -= (h_r + ref_gap)

    # Ethics, Sustainability & IP Card
    rep_top = min(y - 0.008, 0.298)
    rep_bot = 0.148
    rep_h = rep_top - rep_bot
    gp.draw_card(ax, 0.068, rep_bot, 0.864, rep_h, facecolor=gp.WARM, edgecolor=gp.MOSS, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, rep_bot), 0.007, rep_h, facecolor=gp.MOSS, edgecolor="none"))
    _draw_card_title(
        ax, gp, 0.088, rep_top - 0.011,
        "Tecnología propietaria, trazabilidad científica y compromiso ético con el monte",
        0.826, gp.MOSS, fontsize=6.9,
    )
    eth_txt = (
        "Boletáculo® es tecnología propietaria basada en IA de Boletaria, integrada en Boletaria Studio. Todas las "
        "métricas, tablas y figuras de esta monografía proceden de ejecuciones reproducibles y trazables sobre "
        "cartografía oficial, series físicas de montaña de 10 años y conjuntos verificados sin fuga de datos. Boletaria "
        "mantiene el compromiso de publicar periódicamente informes metodológicos, boletines fenológicos y métricas "
        "auditadas para aportar rigor a la micología ibérica, protegiendo de forma absoluta la privacidad de los setales.\n"
        "Recolección ética y sostenible: cero mapas virales de rodales concretos, respeto estricto a Parques Nacionales, "
        "reservas prohibidas y cotos micológicos regulados, cesta transpirable, navaja y conservación de ejemplares maduros."
    )
    _draw_fitted_body(ax, gp, 0.088, rep_top - 0.029, 0.826, rep_h - 0.036, eth_txt, preferred_fs=7.15, preferred_ls=1.22, color=gp.SOFT, para_gap=0.0065)

    # Colophon & Tiny Mushroom Vignette
    ax.plot([0.34, 0.66], [0.136, 0.136], color=gp.RULE, lw=0.7)
    gp.draw_tiny_mushroom_vignette(ax, 0.50, 0.116, scale=0.76)
    ax.text(
        0.50, 0.094, f"{gp.AUTHOR_OFFICIAL} · {gp.YEAR_OFFICIAL}",
        fontfamily=gp._serif_family("bold"), fontweight="bold", fontsize=9.0, color=gp.INK, ha="center", va="center",
    )
    sub_col = (
        "Boletaria Studio · Boletáculo®, nuestro motor basado en IA · Monografía técnica (v2.0 / V3)"
        if not is_int else
        "CONFIDENCIAL NDA · Boletaria Studio · Boletáculo® · Monografía científica interna completa (v2.0 / V3)"
    )
    ax.text(
        0.50, 0.079, sub_col,
        fontfamily=gp._serif_family(style="italic"), fontstyle="italic", fontsize=7.25, color=gp.MUTED, ha="center", va="center",
    )
    ax.text(
        0.50, 0.065, "Documento técnico verificado · Marco geodésico ETRS89 UTM 30N (EPSG:25830)",
        fontfamily=gp._sans_family(), fontsize=6.25, color=gp.MUTED, ha="center", va="center",
    )
    pages.append(fig)

    if len(pages) != 12:
        raise RuntimeError(f"build_long_part2 expected 12 pages (15–26), generated {len(pages)}")
    return pages
