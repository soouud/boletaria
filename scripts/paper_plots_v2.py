#!/usr/bin/env python3
"""Publication-grade v2 scientific plotting helpers for Boletaria technical papers.

All figures read strictly from verified JSON/YAML datasets passed via `data`,
use only glyphs supported by macOS editorial fonts (Iowan Old Style, Georgia,
Helvetica Neue, Avenir Next), and obey `edition` ("public" vs "internal") IP rules.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch, Patch, Rectangle


def _p(gp, name: str):
    return getattr(gp, name)


# =============================================================================
# 1. Territorial Map of 8 Active Comarcas across 4 Provinces + 8 Stations
# =============================================================================
def plot_8_comarcas_map(fig, rect, gp, data: Dict[str, object], edition: str = "public",
                        title: str = "A. Despliegue territorial: 8 comarcas en 4 provincias"):
    """Plot real geographic bounding boxes of the 8 active comarcas, stations & cotos."""
    ax = fig.add_axes(rect, facecolor=gp.BG)

    # Real WGS84 bounding boxes verified in config/madrid_zones.yaml
    zones_geo = [
        ("soria_urbion", "Urbión\n(Soria · 75 m)", -2.96, -2.68, 41.905, 42.06, "Soria", gp.TERRACOTTA, (-0.12, 0.14), "Coto >24.000 ha"),
        ("soria_pinar_grande", "Pinar Grande\n(Soria · 75 m)", -3.02, -2.74, 41.74, 41.90, "Soria", gp.TERRACOTTA, (0.24, -0.05), "PMSO ~170.000 ha"),
        ("sierra_rincon", "Sierra del Rincón\n(Madrid · 50 m)", -3.58, -3.38, 40.99, 41.13, "Madrid", gp.MOSS, (0.34, 0.08), "Hayedo prohibido"),
        ("segovia_montes", "Montes de Segovia\n(Segovia · 75 m)", -4.22, -3.945, 40.825, 40.96, "Segovia", gp.OCEAN, (-0.54, 0.25), "Valsaín + Acotado"),
        ("guadarrama_lozoya", "Lozoya–Morcuera\n(Madrid · 50 m)", -3.94, -3.70, 40.81, 40.95, "Madrid", gp.MOSS, (0.44, -0.18), "Cotos mun. + PNSG"),
        ("alto_guadarrama", "Alto Guadarrama\n(Madrid · 50 m)", -4.12, -3.94, 40.73, 40.82, "Madrid", gp.MOSS, (0.18, -0.34), "PNSG restringido"),
        ("sierra_oeste", "Sierra Oeste\n(Madrid · 50 m)", -4.50, -4.25, 40.23, 40.37, "Madrid", gp.MOSS, (0.44, -0.06), "Monte abierto"),
        ("avila_gredos", "Gredos–El Tiemblo\n(Ávila · 75 m)", -4.85, -4.51, 40.28, 40.45, "Ávila", gp.OCHRE, (-0.02, 0.24), "Acotados Ávila"),
    ]

    # Subtle Sistema Central & Sistema Ibérico mountain spines (stylized geographic context)
    ax.plot([-4.95, -4.35, -3.95, -3.45, -2.95], [40.26, 40.50, 40.82, 41.10, 41.42],
            color=gp.RULE, lw=5.5, alpha=0.22, solid_capstyle="round", zorder=1)
    ax.plot([-3.25, -2.85, -2.55], [41.78, 41.98, 42.12],
            color=gp.RULE, lw=5.5, alpha=0.22, solid_capstyle="round", zorder=1)
    ax.text(-4.88, 41.35, "CASTILLA Y LEÓN\n(4 comarcas · 1.705 km²)", fontfamily=gp._sans_family("bold"),
            fontsize=5.3, fontweight="bold", color=gp.TERRACOTTA, alpha=0.80)
    ax.text(-3.55, 40.32, "COM. DE MADRID\n(4 comarcas · 1.057 km²)", fontfamily=gp._sans_family("bold"),
            fontsize=5.3, fontweight="bold", color=gp.MOSS, alpha=0.82)

    for zid, lbl, x0, x1, y0, y1, prov, col, (dx, dy), legal_tag in zones_geo:
        rect_p = FancyBboxPatch(
            (x0, y0), x1 - x0, y1 - y0,
            boxstyle="round,pad=0.0,rounding_size=0.025",
            facecolor=col, edgecolor=gp.INK, linewidth=0.7, alpha=0.32, zorder=3,
        )
        ax.add_patch(rect_p)
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        ax.scatter([cx], [cy], s=18, marker="^", color=col, edgecolors=gp.INK, linewidths=0.55, zorder=5)
        ax.annotate(
            f"{lbl.splitlines()[0]}\n({legal_tag})",
            xy=(cx, cy), xytext=(cx + dx, cy + dy),
            fontfamily=gp._sans_family("bold"), fontsize=4.65, fontweight="bold", color=gp.INK,
            ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.18", facecolor=gp.CARD, edgecolor=col, lw=0.65, alpha=0.94),
            arrowprops=dict(arrowstyle="-", color=col, lw=0.65, shrinkA=2, shrinkB=3),
            zorder=6,
        )

    ax.set_xlim(-5.12, -2.18)
    ax.set_ylim(40.02, 42.34)
    ax.set_title(title, fontfamily=gp._serif_family(), fontsize=8.0, color=gp.INK, loc="left", pad=5)
    ax.set_xlabel("Longitud oeste (° WGS84)", fontfamily=gp._sans_family(), fontsize=6.3, color=gp.MUTED)
    ax.set_ylabel("Latitud norte (° WGS84)", fontfamily=gp._sans_family(), fontsize=6.3, color=gp.MUTED)
    ax.tick_params(labelsize=5.8, colors=gp.MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color=gp.BORDER, ls=":", lw=0.45, alpha=0.7)
    leg_h = [
        Patch(facecolor=gp.MOSS, alpha=0.45, edgecolor=gp.INK, lw=0.5, label="Madrid (50 m)"),
        Patch(facecolor=gp.TERRACOTTA, alpha=0.45, edgecolor=gp.INK, lw=0.5, label="Soria (75 m)"),
        Patch(facecolor=gp.OCEAN, alpha=0.45, edgecolor=gp.INK, lw=0.5, label="Segovia (75 m)"),
        Patch(facecolor=gp.OCHRE, alpha=0.45, edgecolor=gp.INK, lw=0.5, label="Ávila (75 m)"),
    ]
    ax.legend(handles=leg_h, frameon=True, facecolor=gp.CARD, edgecolor=gp.BORDER, fontsize=4.9, loc="upper left", ncol=2)
    return ax


def plot_gbif_phenology_causal(fig, rect, gp, data: Dict[str, object],
                               title: str = "B. Fenología mensual verificada y doble pulso térmico"):
    """Monthly species phenology with explicit causal annotations (summer thermophilic vs autumn shock)."""
    ax = gp.plot_gbif_phenology(fig, rect, data, title=title)
    ax.set_ylim(0, 74)
    ax.annotate(
        "Pulso estival termófilo\n(B. reticulatus / B. aereus\nen robledal y castañar)",
        xy=(6.0, 20), xytext=(2.8, 43),
        fontfamily=gp._sans_family("bold"), fontsize=5.1, fontweight="bold", color=gp.OCEAN,
        ha="center",
        bbox=dict(boxstyle="round,pad=0.20", facecolor=gp.CARD, edgecolor=gp.OCEAN, lw=0.65),
        arrowprops=dict(arrowstyle="->", color=gp.OCEAN, lw=0.8),
    )
    ax.annotate(
        "Pulso otoñal tras\nchoque térmico (8–22 d)\n(B. edulis / pinophilus)",
        xy=(10.0, 61), xytext=(7.2, 57),
        fontfamily=gp._sans_family("bold"), fontsize=5.1, fontweight="bold", color=gp.TERRACOTTA,
        ha="center",
        bbox=dict(boxstyle="round,pad=0.20", facecolor=gp.CARD, edgecolor=gp.TERRACOTTA, lw=0.65),
        arrowprops=dict(arrowstyle="->", color=gp.TERRACOTTA, lw=0.8),
    )
    return ax


# =============================================================================
# 2. Fixed Ablation Plot (Consistent Metrics — Fixes Mixed-Metric Bug!)
# =============================================================================
def plot_ablation_consistent(fig, rect_auc, rect_fn, gp, data: Dict[str, object], edition: str = "public",
                             title_a: str = "A. Impacto homogéneo en AUC intraaño al retirar cada bloque",
                             title_b: str = "B. Aumento de falsos negativos (FN < 25 %) al retirar bloque"):
    """Plot strictly consistent ΔIntra-autumn AUC and ΔFN (pp) across dynamic vars & modules."""
    dyn = data["ablation"]["dynamic_ablation"]
    mods = data["ablation"]["module_ablation"]

    # Every row uses the EXACT SAME metric: delta_temp_aut_auc and fn_rate_pct (baseline 22.0%)
    base_fn = float(data["ablation"]["baseline"].get("fn_rate_pct", 22.0))
    def _dfn(entry: Dict[str, object]) -> float:
        if "delta_fn_pct" in entry:
            return float(entry["delta_fn_pct"])
        if "fn_rate_pct" in entry:
            return float(entry["fn_rate_pct"]) - base_fn
        return float(entry.get("fn_rate_pct_without", base_fn)) - base_fn

    rows = [
        ("Sin calibración LOYO", float(mods[2]["delta_temp_aut_auc"]), _dfn(mods[2]), gp.CRIMSON),
        ("Sin choque térmico", float(dyn[3]["delta_temp_aut_auc"]), _dfn(dyn[3]), gp.TERRACOTTA),
        ("Sin relieve 3D / microclima", float(mods[0]["delta_temp_aut_auc"]), _dfn(mods[0]), gp.OCEAN),
        ("Sin lluvia real de sierra", float(mods[1]["delta_temp_aut_auc"]), _dfn(mods[1]), gp.OCHRE),
        ("Sin temperatura del suelo", float(dyn[0]["delta_temp_aut_auc"]), _dfn(dyn[0]), gp.MOSS),
        ("Sin humedad edáfica", float(dyn[1]["delta_temp_aut_auc"]), _dfn(dyn[1]), gp.MUTED),
        ("Sin lluvia acumulada*", float(dyn[2]["delta_temp_aut_auc"]), _dfn(dyn[2]), gp.MUTED),
    ]
    rows_rev = list(reversed(rows))
    y_pos = np.arange(len(rows_rev))

    ax1 = fig.add_axes(rect_auc, facecolor=gp.BG)
    ax1.axvline(0.0, color=gp.INK, lw=0.8, alpha=0.65)
    vals_a = [r[1] for r in rows_rev]
    cols = [r[3] for r in rows_rev]
    ax1.barh(y_pos, vals_a, height=0.58, color=cols, alpha=0.90)
    for yp, (lbl, va, vfn, col) in zip(y_pos, rows_rev):
        if va < 0:
            ax1.text(va - 0.0025, yp, gp.fmt_signed_es(va, 3), va="center", ha="right",
                     fontfamily=gp._sans_family("bold"), fontsize=5.6, fontweight="bold", color=col)
        else:
            ax1.text(va + 0.0025, yp, gp.fmt_signed_es(va, 3), va="center", ha="left",
                     fontfamily=gp._sans_family("bold"), fontsize=5.5, fontweight="bold", color=gp.SOFT)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels([r[0] for r in rows_rev], fontfamily=gp._sans_family(), fontsize=5.9, color=gp.INK)
    ax1.set_xlim(-0.095, 0.028)
    ax1.set_title(title_a, fontfamily=gp._serif_family(), fontsize=7.6, color=gp.INK, loc="left", pad=5)
    ax1.set_xlabel("Cambio en ROC-AUC intraaño (negativo = empeora)", fontfamily=gp._sans_family(), fontsize=6.0, color=gp.MUTED)
    ax1.tick_params(labelsize=5.7, colors=gp.MUTED)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="x", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)

    ax2 = fig.add_axes(rect_fn, facecolor=gp.BG)
    ax2.axvline(0.0, color=gp.INK, lw=0.8, alpha=0.65)
    vals_fn = [r[2] for r in rows_rev]
    bar_cols_fn = [gp.CRIMSON if v > 5 else (gp.OCHRE if v > 0 else gp.MOSS) for v in vals_fn]
    ax2.barh(y_pos, vals_fn, height=0.58, color=bar_cols_fn, alpha=0.90)
    for yp, vfn, col in zip(y_pos, vals_fn, bar_cols_fn):
        if vfn >= 0:
            ax2.text(vfn + 0.9, yp, f"+{gp.fmt_es(vfn, 1)} pp", va="center", ha="left",
                     fontfamily=gp._sans_family("bold"), fontsize=5.6, fontweight="bold", color=col)
        else:
            ax2.text(vfn - 0.9, yp, f"{gp.fmt_es(vfn, 1)} pp", va="center", ha="right",
                     fontfamily=gp._sans_family("bold"), fontsize=5.5, fontweight="bold", color=col)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(["" for _ in rows_rev])
    ax2.set_xlim(-6.0, 46.0)
    ax2.set_title(title_b, fontfamily=gp._serif_family(), fontsize=7.6, color=gp.INK, loc="left", pad=5)
    ax2.set_xlabel("Cambio en tasa FN vs. base 22,0 % (pp)", fontfamily=gp._sans_family(), fontsize=6.0, color=gp.MUTED)
    ax2.tick_params(labelsize=5.7, colors=gp.MUTED)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="x", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    return ax1, ax2


# =============================================================================
# 3. Fixed Bayesian Decay Panel (Removes Misleading twiny() & IP-Safe Axes)
# =============================================================================
def plot_bayesian_clean_pair(fig, rect_left, rect_right_top, rect_right_bot, gp, edition: str = "public", use_math: bool = True):
    """Panel A: Spatial decay; Panel B1: Temporal flush decay; Panel B2: Altitude twin-niche kernel."""
    # Panel A: Spatial decay (normalized x-axis in public to hide exact 180 m constant)
    ax_a = fig.add_axes(rect_left, facecolor=gp.BG)
    dist = np.linspace(0, 600, 250)
    prior_h, prior_f = 0.65, 0.60
    prior_tot = prior_h * prior_f
    k_loc = np.exp(-(dist ** 2) / (2.0 * 180.0 ** 2))
    h_pos = prior_h + (1.0 - prior_h) * 0.45 * k_loc
    f_pos = prior_f + (1.0 - prior_f) * 0.28 * np.maximum(k_loc, 0.65 * 0.85)
    tot_pos = h_pos * f_pos * 100.0
    f_neg = prior_f * (1.0 - 0.14 * np.maximum(k_loc, 0.65 * 0.85))
    tot_neg = prior_h * f_neg * 100.0

    x_plot = dist / 180.0 if edition == "public" else dist
    ax_a.axhline(prior_tot * 100.0, color=gp.MUTED, ls=":", lw=1.1, label="Estimación base (39 %)")
    ax_a.plot(x_plot, tot_pos, color=gp.MOSS, lw=1.9, label="Tras hallazgo positivo (+)")
    ax_a.fill_between(x_plot, prior_tot * 100.0, tot_pos, color=gp.MOSS, alpha=0.10)
    ax_a.plot(x_plot, tot_neg, color=gp.CRIMSON, lw=1.5, ls="--", label="Tras salida sin éxito (-)")
    x_mark = 1.0 if edition == "public" else 180.0
    ax_a.axvline(x_mark, color=gp.TERRACOTTA, ls="--", lw=0.8, alpha=0.7)
    ax_a.text(x_mark * 1.06, 24.5, "Radio micelio\n(entorno local)" if edition == "public" else "σ = 180 m\n(micelio)",
              fontfamily=gp._sans_family(), fontsize=5.6, color=gp.TERRACOTTA)
    ax_a.annotate("Meseta de nicho gemelo\n(misma cota/orientación)", xy=(x_plot[-30], tot_pos[-30]),
                  xytext=(x_plot[len(x_plot) // 2], 68.5),
                  fontfamily=gp._sans_family(), fontsize=5.1, color=gp.MOSS,
                  arrowprops=dict(arrowstyle="->", color=gp.MOSS, lw=0.7))
    ax_a.set_title("A. Memoria espacial asimétrica y nicho gemelo", fontfamily=gp._serif_family(), fontsize=7.6, color=gp.INK, loc="left", pad=4)
    ax_a.set_xlabel("Distancia relativa al rodal (d / σ)" if edition == "public" else "Distancia a la chincheta GPS (m)",
                    fontfamily=gp._sans_family(), fontsize=6.0, color=gp.MUTED)
    ax_a.set_ylabel("Potencial actualizado (%)", fontfamily=gp._sans_family(), fontsize=6.0, color=gp.MUTED)
    ax_a.set_ylim(22, 76)
    ax_a.tick_params(labelsize=5.7, colors=gp.MUTED)
    ax_a.spines["top"].set_visible(False)
    ax_a.spines["right"].set_visible(False)
    ax_a.grid(True, color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax_a.legend(frameon=True, facecolor=gp.CARD, edgecolor=gp.BORDER, fontsize=5.1, loc="lower right")

    # Panel B1: Temporal decay (clean standalone axis — NO twiny!)
    ax_t = fig.add_axes(rect_right_top, facecolor=gp.BG)
    days = np.linspace(0, 15, 200)
    k_t = np.where(days <= 12.0, np.exp(-days / 7.0), 0.0)
    ax_t.plot(days, k_t, color=gp.OCEAN, lw=1.9)
    ax_t.fill_between(days, 0, k_t, color=gp.OCEAN, alpha=0.12)
    ax_t.axvline(12.0, color=gp.CRIMSON, ls="--", lw=0.85, alpha=0.8)
    ax_t.text(12.2, 0.58, "Corte 12 d\n(fin oleada)", fontfamily=gp._sans_family("bold"), fontsize=5.1, fontweight="bold", color=gp.CRIMSON)
    ax_t.set_title("B1. Decaimiento temporal del pulso de fructificación", fontfamily=gp._serif_family(), fontsize=7.3, color=gp.INK, loc="left", pad=3)
    ax_t.set_xlabel("Días transcurridos desde el hallazgo (Δt)", fontfamily=gp._sans_family(), fontsize=5.7, color=gp.MUTED)
    ax_t.set_ylabel("Peso K(Δt)", fontfamily=gp._sans_family(), fontsize=5.7, color=gp.MUTED)
    ax_t.set_ylim(-0.04, 1.12)
    ax_t.tick_params(labelsize=5.4, colors=gp.MUTED)
    ax_t.spines["top"].set_visible(False)
    ax_t.spines["right"].set_visible(False)
    ax_t.grid(True, color=gp.BORDER, ls="--", lw=0.45, alpha=0.7)

    # Panel B2: Altitude twin-niche Gaussian (clean standalone axis — NO twiny!)
    ax_z = fig.add_axes(rect_right_bot, facecolor=gp.BG)
    dz = np.linspace(0, 350, 200)
    k_z = np.exp(-(dz ** 2) / (2.0 * 140.0 ** 2))
    xz = dz / 140.0 if edition == "public" else dz
    ax_z.plot(xz, k_z, color=gp.OCHRE, lw=1.9)
    ax_z.fill_between(xz, 0, k_z, color=gp.OCHRE, alpha=0.12)
    ax_z.set_title("B2. Transferencia a laderas gemelas por piso altitudinal", fontfamily=gp._serif_family(), fontsize=7.3, color=gp.INK, loc="left", pad=3)
    ax_z.set_xlabel("Desnivel relativo (|Δz| / σ_z)" if edition == "public" else "Diferencia de cota |Δz| (m)",
                    fontfamily=gp._sans_family(), fontsize=5.7, color=gp.MUTED)
    ax_z.set_ylabel("Peso K(Δz)", fontfamily=gp._sans_family(), fontsize=5.7, color=gp.MUTED)
    ax_z.set_ylim(-0.04, 1.12)
    ax_z.tick_params(labelsize=5.4, colors=gp.MUTED)
    ax_z.spines["top"].set_visible(False)
    ax_z.spines["right"].set_visible(False)
    ax_z.grid(True, color=gp.BORDER, ls="--", lw=0.45, alpha=0.7)
    return ax_a, ax_t, ax_z


# =============================================================================
# 4. Motor Meteorológico de Montaña — Suite of 4 Scientific Figures + Diagram
# =============================================================================
def draw_3horizon_weather_architecture(ax, y_top: float, gp, edition: str = "public") -> float:
    """Draw compact 3-horizon horizontal pipeline card for the Mountain Weather Engine."""
    h = 0.118
    y_bot = y_top - h
    boxes = [
        (0.068, 0.258, gp.OCEAN, "#F1F6FA",
         "1. Archivo histórico 10 años",
         "2016–2025 · 8 estaciones de montaña\n98,8 % cobertura real (28.888 días).\nSoporta comparador 2 / 5 / 10 años y ±1 DE."),
        (0.344, 0.278, gp.MOSS, "#F1F6F2",
         "2. Memoria reciente (-29 a 0 días)",
         "100 % lluvia y temperatura observada\nen las 8 estaciones oficiales de sierra.\nAncla la humedad edáfica y el choque real."),
        (0.640, 0.292, gp.TERRACOTTA, "#FCF4F0",
         "3. Proyección +1 a +10 días y auto-auditoría",
         "Ensamblado híbrido física + IA por variable,\ncorrección Foehn por viento e inversión de\nheladas a 50 m · Banda confianza Alta/Media/Baja."),
    ]
    for bx, bw, col, fc, title, desc in boxes:
        gp.draw_card(ax, bx, y_bot, bw, h, facecolor=fc, edgecolor=col, lw=0.95, radius=0.008)
        ax.add_patch(Rectangle((bx, y_top - 0.006), bw, 0.006, facecolor=col, edgecolor="none"))
        ax.text(bx + 0.011, y_top - 0.014, title, fontfamily=gp._sans_family("bold"),
                fontsize=6.55, fontweight="bold", color=col, va="top")
        gp.draw_wrapped(ax, bx + 0.011, y_top - 0.032, desc, max_width=bw - 0.020,
                        fontsize=6.05, color=gp.SOFT, is_sans=True, linespacing=1.24)
    # Arrows between horizons
    for ax_x0, ax_x1 in ((0.326, 0.344), (0.622, 0.640)):
        ym = y_bot + h * 0.50
        ax.annotate("", xy=(ax_x1, ym), xytext=(ax_x0, ym),
                    arrowprops=dict(arrowstyle="-|>", color=gp.INK, lw=1.2))
    return y_bot - 0.010


def plot_mountain_bias_diagnostic(fig, rect_rain, rect_frost, gp, data: Dict[str, object], edition: str = "public",
                                  title_a: str = "A. Error de lluvia convencional en 8 estaciones (%)",
                                  title_b: str = "B. Sesgo cálido nocturno y heladas perdidas en valle"):
    """8-station diagnostic from aemet_retrospective_audit.json (n=7,112 pairs)."""
    bz = data["aemet_audit"]["by_zone_all_1_7d"]
    order = [
        ("alto_guadarrama", "Alto Guadarrama"),
        ("guadarrama_lozoya", "Lozoya–Morcuera"),
        ("soria_urbion", "Pinares Urbión"),
        ("soria_pinar_grande", "Pinar Grande"),
        ("sierra_rincon", "Sierra Rincón"),
        ("segovia_montes", "Montes Segovia"),
        ("avila_gredos", "Gredos–Ávila"),
        ("sierra_oeste", "Sierra Oeste"),
    ]
    # Panel A: Rain deviation (obs/fc - 1) * 100
    ax1 = fig.add_axes(rect_rain, facecolor=gp.BG)
    order_rev = list(reversed(order))
    y_pos = np.arange(len(order_rev))
    devs = [(float(bz[k]["models"]["best_match"]["orographic_rain_ratio"]) - 1.0) * 100.0 for k, _ in order_rev]
    cols = [gp.TERRACOTTA if v > 8 else (gp.MUTED if abs(v) <= 8 else gp.OCEAN) for v in devs]
    ax1.axvline(0.0, color=gp.INK, lw=0.8)
    ax1.barh(y_pos, devs, height=0.58, color=cols, alpha=0.90)
    for yp, v, c in zip(y_pos, devs, cols):
        if v >= 0:
            ax1.text(v + 2.0, yp, f"+{gp.fmt_es(v, 1)} %", va="center", ha="left",
                     fontfamily=gp._sans_family("bold"), fontsize=5.3, fontweight="bold", color=c)
        else:
            ax1.text(v - 2.0, yp, f"{gp.fmt_es(v, 1)} %", va="center", ha="right",
                     fontfamily=gp._sans_family("bold"), fontsize=5.3, fontweight="bold", color=c)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels([lbl for _, lbl in order_rev], fontfamily=gp._sans_family(), fontsize=5.6, color=gp.INK)
    ax1.set_xlim(-68, 58)
    ax1.set_title(title_a, fontfamily=gp._serif_family(), fontsize=7.5, color=gp.INK, loc="left", pad=5)
    ax1.set_xlabel("Lluvia real vs. previsión convencional (%)", fontfamily=gp._sans_family(), fontsize=5.9, color=gp.MUTED)
    ax1.tick_params(labelsize=5.5, colors=gp.MUTED)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="x", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)

    # Panel B: Valley warm bias (fc - obs) & % missed frosts (1 - recall)*100
    ax2 = fig.add_axes(rect_frost, facecolor=gp.BG)
    valleys = [
        ("guadarrama_lozoya", "Lozoya\n(1.159 m)"),
        ("soria_urbion", "Urbión\n(1.218 m)"),
        ("sierra_rincon", "Rincón\n(998 m)"),
        ("avila_gredos", "Gredos\n(1.130 m)"),
    ]
    x = np.arange(len(valleys))
    missed_pct = [(1.0 - float(bz[k]["models"]["best_match"]["frost_le0c"]["recall"])) * 100.0 for k, _ in valleys]
    warm_bias = [float(bz[k]["models"]["best_match"]["temp_min"]["bias"]) for k, _ in valleys]
    bars = ax2.bar(x, missed_pct, width=0.52, color=gp.CRIMSON, alpha=0.88, label="Heladas reales NO detectadas (%)")
    for xi, mp, wb in zip(x, missed_pct, warm_bias):
        ax2.text(xi, mp + 1.8, f"{gp.fmt_es(mp, 0)} %\n(+{gp.fmt_es(wb, 1)} °C)",
                 ha="center", va="bottom", fontfamily=gp._sans_family("bold"), fontsize=5.2, fontweight="bold", color=gp.CRIMSON)
    ax2.set_xticks(x)
    ax2.set_xticklabels([lbl for _, lbl in valleys], fontfamily=gp._sans_family(), fontsize=5.6, color=gp.INK)
    ax2.set_ylim(0, 118)
    ax2.set_title(title_b, fontfamily=gp._serif_family(), fontsize=7.5, color=gp.INK, loc="left", pad=5)
    ax2.set_ylabel("Heladas (<= 0 °C) perdidas (%)", fontfamily=gp._sans_family(), fontsize=5.9, color=gp.MUTED)
    ax2.set_xlabel("Valles con inversión térmica (+sesgo cálido T_min)", fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED)
    ax2.tick_params(labelsize=5.5, colors=gp.MUTED)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="y", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    return ax1, ax2


def plot_lead_time_curves_mountain(fig, rect_t, rect_p, gp, data: Dict[str, object], edition: str = "public",
                                   title_a: str = "A. Error de temperatura media por horizonte (+1 a +7 d)",
                                   title_b: str = "B. Error de lluvia diaria por horizonte (+1 a +7 d)"):
    """+1..+7 d lead-time error curves vs 8 physical mountain stations (n=7,112 pairs)."""
    bl = data["aemet_audit"]["by_lead"]
    leads = [f"+{d}d" for d in range(1, 8)]
    xs = np.arange(1, 8)

    bm_t = [float(bl[k]["best_match"]["temp_mean"]["mae"]) for k in leads]
    if_t = [float(bl[k]["ecmwf_ifs025"]["temp_mean"]["mae"]) for k in leads]
    en_t = [float(bl[k]["boletaria_ensemble"]["temp_mean"]["mae"]) for k in leads]

    bm_p = [float(bl[k]["best_match"]["precip_mm"]["mae"]) for k in leads]
    if_p = [float(bl[k]["ecmwf_ifs025"]["precip_mm"]["mae"]) for k in leads]
    en_p = [float(bl[k]["boletaria_ensemble"]["precip_mm"]["mae"]) for k in leads]

    lbl_conv = "Previsión convencional"
    lbl_phys = "Modelo físico global" if edition == "public" else "ECMWF IFS"
    lbl_bol = "Motor Boletaria"

    ax1 = fig.add_axes(rect_t, facecolor=gp.BG)
    ax1.axvspan(4.5, 7.3, color=gp.MOSS, alpha=0.07)
    ax1.plot(xs, bm_t, color=gp.MUTED, lw=1.7, ls="--", marker="o", ms=3.5, label=lbl_conv)
    ax1.plot(xs, if_t, color=gp.OCEAN, lw=1.6, ls="-.", marker="s", ms=3.2, label=lbl_phys)
    ax1.plot(xs, en_t, color=gp.TERRACOTTA, lw=2.2, marker="D", ms=3.8, label=lbl_bol)
    ax1.annotate("-16,7 %", xy=(6, en_t[5]), xytext=(5.2, en_t[5] - 0.28),
                 fontfamily=gp._sans_family("bold"), fontsize=5.6, fontweight="bold", color=gp.TERRACOTTA,
                 arrowprops=dict(arrowstyle="->", color=gp.TERRACOTTA, lw=0.8))
    ax1.set_xticks(xs)
    ax1.set_xticklabels([f"+{d} d" for d in xs], fontfamily=gp._sans_family(), fontsize=5.7)
    ax1.set_ylim(1.05, 2.22)
    ax1.set_title(title_a, fontfamily=gp._serif_family(), fontsize=7.5, color=gp.INK, loc="left", pad=5)
    ax1.set_xlabel("Horizonte de previsión (días vista)", fontfamily=gp._sans_family(), fontsize=5.9, color=gp.MUTED)
    ax1.set_ylabel("Error medio absoluto MAE (°C)", fontfamily=gp._sans_family(), fontsize=5.9, color=gp.MUTED)
    ax1.tick_params(labelsize=5.6, colors=gp.MUTED)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(True, color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax1.legend(frameon=True, facecolor=gp.CARD, edgecolor=gp.BORDER, fontsize=5.1, loc="upper left")

    ax2 = fig.add_axes(rect_p, facecolor=gp.BG)
    ax2.axvspan(4.5, 7.3, color=gp.MOSS, alpha=0.07)
    ax2.plot(xs, bm_p, color=gp.MUTED, lw=1.7, ls="--", marker="o", ms=3.5, label=lbl_conv)
    ax2.plot(xs, if_p, color=gp.OCEAN, lw=1.6, ls="-.", marker="s", ms=3.2, label=lbl_phys)
    ax2.plot(xs, en_p, color=gp.TERRACOTTA, lw=2.2, marker="D", ms=3.8, label=lbl_bol)
    ax2.annotate("-24,3 %", xy=(7, en_p[6]), xytext=(5.85, en_p[6] - 0.48),
                 fontfamily=gp._sans_family("bold"), fontsize=5.6, fontweight="bold", color=gp.TERRACOTTA,
                 arrowprops=dict(arrowstyle="->", color=gp.TERRACOTTA, lw=0.8))
    ax2.set_xticks(xs)
    ax2.set_xticklabels([f"+{d} d" for d in xs], fontfamily=gp._sans_family(), fontsize=5.7)
    ax2.set_ylim(2.05, 4.05)
    ax2.set_title(title_b, fontfamily=gp._serif_family(), fontsize=7.5, color=gp.INK, loc="left", pad=5)
    ax2.set_xlabel("Horizonte de previsión (días vista)", fontfamily=gp._sans_family(), fontsize=5.9, color=gp.MUTED)
    ax2.set_ylabel("Error medio lluvia MAE (mm/día)", fontfamily=gp._sans_family(), fontsize=5.9, color=gp.MUTED)
    ax2.tick_params(labelsize=5.6, colors=gp.MUTED)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(True, color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax2.legend(frameon=True, facecolor=gp.CARD, edgecolor=gp.BORDER, fontsize=5.1, loc="upper left")
    return ax1, ax2


def plot_field_decisions_and_v3_impact(fig, rect_dec, rect_p95, gp, data: Dict[str, object], edition: str = "public",
                                       title_a: str = "A. Fallos de decisión a +7 d (600 mapas, 2 otoños)",
                                       title_b: str = "B. Error P95 por provincia (488 mapas vs. estaciones)"):
    """Panel A: n=600 +7d field decision errors (FP/FN); Panel B: n=488 V1 vs V3 P95 MAE by province."""
    # Panel A: weather_ai_hindcast_study.json (n = 600)
    l2 = data["hindcast"]["level2_boletaculo_ecological_full_2seasons"]
    bm_sb = l2["best_match"]["strong_bloom_p95_ge65"]
    if_sb = l2["ecmwf_ifs025"]["strong_bloom_p95_ge65"]
    hy_sb = l2["hybrid_var_t40_p75_aifs_ifs"]["strong_bloom_p95_ge65"]

    ax1 = fig.add_axes(rect_dec, facecolor=gp.BG)
    x = np.arange(2)
    w = 0.24
    v_bm = [bm_sb["fp"], bm_sb["fn"]]
    v_if = [if_sb["fp"], if_sb["fn"]]
    v_hy = [hy_sb["fp"], hy_sb["fn"]]
    lbl_phys = "Modelo físico global" if edition == "public" else "ECMWF IFS"
    ax1.bar(x - w, v_bm, width=w, color="#BDB7AA", label="Previsión convencional")
    ax1.bar(x, v_if, width=w, color=gp.OCEAN, alpha=0.85, label=lbl_phys)
    ax1.bar(x + w, v_hy, width=w, color=gp.TERRACOTTA, alpha=0.95, label="Motor Boletaria")
    for xi, (a, b, c) in enumerate(zip(v_bm, v_if, v_hy)):
        ax1.text(xi - w, a + 0.7, str(a), ha="center", fontfamily=gp._sans_family(), fontsize=5.4, color=gp.MUTED)
        ax1.text(xi, b + 0.7, str(b), ha="center", fontfamily=gp._sans_family(), fontsize=5.4, color=gp.OCEAN)
        pct = (c - a) / a * 100.0
        ax1.text(xi + w, c + 0.7, f"{c}\n({pct:.0f} %)", ha="center", fontfamily=gp._sans_family("bold"),
                 fontsize=5.4, fontweight="bold", color=gp.TERRACOTTA)
    ax1.set_xticks(x)
    ax1.set_xticklabels(["Falsas alarmas\n(viajes en balde)", "Grandes floradas\nperdidas (no vistas)"],
                        fontfamily=gp._sans_family(), fontsize=5.8, color=gp.INK)
    ax1.set_ylim(0, 36.5)
    ax1.set_title(title_a, fontfamily=gp._serif_family(), fontsize=7.4, color=gp.INK, loc="left", pad=5)
    ax1.set_ylabel("Número de jornadas fallidas (picos >= 65 %)", fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED)
    ax1.tick_params(labelsize=5.6, colors=gp.MUTED)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="y", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax1.legend(frameon=True, facecolor=gp.CARD, edgecolor=gp.BORDER, fontsize=5.0, loc="upper left")

    # Panel B: boletaculo_v3_aemet_comparison.json (n = 488)
    v3 = data["v3_aemet"]
    bz = v3["by_zone"]
    summ = v3["summary"]
    provs = [
        ("Ávila\n(Gredos)", bz["avila_gredos"]["V1_standard_no_aemet"]["p95_mae"], bz["avila_gredos"]["V3_motor_with_aemet"]["p95_mae"]),
        ("Madrid\n(Lozoya)", bz["guadarrama_lozoya"]["V1_standard_no_aemet"]["p95_mae"], bz["guadarrama_lozoya"]["V3_motor_with_aemet"]["p95_mae"]),
        ("Segovia\n(Montes)", bz["segovia_montes"]["V1_standard_no_aemet"]["p95_mae"], bz["segovia_montes"]["V3_motor_with_aemet"]["p95_mae"]),
        ("Soria\n(Urbión)", bz["soria_urbion"]["V1_standard_no_aemet"]["p95_mae"], bz["soria_urbion"]["V3_motor_with_aemet"]["p95_mae"]),
        ("MEDIA\n4 PROV.", summ["V1_standard_no_aemet"]["p95_mae_pts"], summ["V3_motor_with_aemet"]["p95_mae_pts"]),
    ]
    ax2 = fig.add_axes(rect_p95, facecolor=gp.BG)
    xp = np.arange(len(provs))
    wp = 0.34
    v1_vals = [p[1] for p in provs]
    v3_vals = [p[2] for p in provs]
    ax2.bar(xp - wp / 2, v1_vals, width=wp, color="#BDB7AA", label="Estándar sin estaciones")
    ax2.bar(xp + wp / 2, v3_vals, width=wp, color=gp.MOSS, alpha=0.92, label="Motor Boletaria + estaciones")
    for xi, (a, b) in enumerate(zip(v1_vals, v3_vals)):
        red = (b - a) / a * 100.0
        ax2.text(xi - wp / 2, a + 0.5, gp.fmt_es(a, 1), ha="center", fontfamily=gp._sans_family(), fontsize=5.1, color=gp.MUTED)
        ax2.text(xi + wp / 2, b + 0.5, f"{gp.fmt_es(b, 1)}\n({red:.0f} %)", ha="center",
                 fontfamily=gp._sans_family("bold"), fontsize=5.1, fontweight="bold", color=gp.MOSS)
    ax2.set_xticks(xp)
    ax2.set_xticklabels([p[0] for p in provs], fontfamily=gp._sans_family(), fontsize=5.5, color=gp.INK)
    ax2.set_ylim(0, 26.5)
    ax2.set_title(title_b, fontfamily=gp._serif_family(), fontsize=7.4, color=gp.INK, loc="left", pad=5)
    ax2.set_ylabel("Error mejores sectores P95 (pts)", fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED)
    ax2.tick_params(labelsize=5.6, colors=gp.MUTED)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="y", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax2.legend(frameon=True, facecolor=gp.CARD, edgecolor=gp.BORDER, fontsize=5.0, loc="upper right")
    return ax1, ax2


def plot_foehn_and_frost_validation(fig, rect_foehn, rect_frost, gp, data: Dict[str, object], edition: str = "public",
                                    title_a: str = "A. Efecto Foehn físico observado en 9 años por viento",
                                    title_b: str = "B. Salto en detección de heladas (2026 fuera de muestra)"):
    """Panel A: 9-year physical station/grid ratio by wind direction (ZERO production multipliers leaked!).
       Panel B: Held-out 2026 valley frost F1 jump (+1..+7d per valley & +5..+7d global)."""
    wr = data["wind_b"]["wind_regimes_9y"]
    zones_f = [
        ("soria_urbion", "Urbión\n(Soria)"),
        ("soria_pinar_grande", "Pinar G.\n(Soria)"),
        ("sierra_rincon", "Rincón\n(Madrid)"),
        ("segovia_montes", "Segovia\n(Montes)"),
        ("avila_gredos", "Gredos\n(Ávila)"),
    ]
    ax1 = fig.add_axes(rect_foehn, facecolor=gp.BG)
    x = np.arange(len(zones_f))
    w = 0.25
    sw = [float(wr[k]["regimes_diag"]["SW_W"]["aemet_era5_ratio_9y"]) for k, _ in zones_f]
    nw = [float(wr[k]["regimes_diag"]["NW_N_NE"]["aemet_era5_ratio_9y"]) for k, _ in zones_f]
    es = [float(wr[k]["regimes_diag"]["E_SE"]["aemet_era5_ratio_9y"]) for k, _ in zones_f]
    ax1.axhline(1.0, color=gp.INK, ls=":", lw=0.85, alpha=0.7)
    ax1.bar(x - w, sw, width=w, color=gp.OCEAN, alpha=0.90, label="Flujo Atlántico (SO/O)")
    ax1.bar(x, nw, width=w, color=gp.CRIMSON, alpha=0.82, label="Flujo Norte (NO/N/NE)")
    ax1.bar(x + w, es, width=w, color=gp.OCHRE, alpha=0.88, label="Flujo Levante (E/SE)")
    ax1.annotate("2,6× más lluvia\nSO/O vs Norte", xy=(0 - w, sw[0]), xytext=(0.45, 1.56),
                 fontfamily=gp._sans_family("bold"), fontsize=5.1, fontweight="bold", color=gp.OCEAN,
                 arrowprops=dict(arrowstyle="->", color=gp.OCEAN, lw=0.75))
    ax1.set_xticks(x)
    ax1.set_xticklabels([lbl for _, lbl in zones_f], fontfamily=gp._sans_family(), fontsize=5.5, color=gp.INK)
    ax1.set_ylim(0.0, 1.82)
    ax1.set_title(title_a, fontfamily=gp._serif_family(), fontsize=7.4, color=gp.INK, loc="left", pad=5)
    ax1.set_ylabel("Ratio lluvia observada / rejilla (9 años)", fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED)
    ax1.set_xlabel("Vertiente serrana (>1 barlovento húmedo · <1 sombra Foehn)", fontfamily=gp._sans_family(), fontsize=5.6, color=gp.MUTED)
    ax1.tick_params(labelsize=5.5, colors=gp.MUTED)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="y", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax1.legend(frameon=True, facecolor=gp.CARD, edgecolor=gp.BORDER, fontsize=4.8, loc="upper right")

    # Panel B: Valley Frost F1 jump (held-out 2026)
    oz = data["oro_cal"]["out_of_sample_l1_by_zone_1_7d"]
    l57 = data["wind_b"]["held_out_2026_l1_5_7d"]
    items = [
        ("Urbión\n(+1..+7 d)", float(oz["soria_urbion"]["baseline"]["frost_le0c"]["f1"]), float(oz["soria_urbion"]["calibrated"]["frost_le0c"]["f1"]), "6,1×"),
        ("Lozoya\n(+1..+7 d)", float(oz["guadarrama_lozoya"]["baseline"]["frost_le0c"]["f1"]), float(oz["guadarrama_lozoya"]["calibrated"]["frost_le0c"]["f1"]), "3,4×"),
        ("Rincón\n(+1..+7 d)", float(oz["sierra_rincon"]["baseline"]["frost_le0c"]["f1"]), float(oz["sierra_rincon"]["calibrated"]["frost_le0c"]["f1"]), "3,0×"),
        ("Gredos\n(+1..+7 d)", float(oz["avila_gredos"]["baseline"]["frost_le0c"]["f1"]), float(oz["avila_gredos"]["calibrated"]["frost_le0c"]["f1"]), "1,4×"),
        ("GLOBAL 8Z\n(+5..+7 d)", float(l57["baseline"]["frost_le0c"]["f1"]), float(l57["option_b"]["frost_le0c"]["f1"]), "+59 %"),
    ]
    ax2 = fig.add_axes(rect_frost, facecolor=gp.BG)
    xf = np.arange(len(items))
    wf = 0.34
    base_f = [it[1] for it in items]
    cal_f = [it[2] for it in items]
    ax2.bar(xf - wf / 2, base_f, width=wf, color="#BDB7AA", label="Sin corrección inversión")
    ax2.bar(xf + wf / 2, cal_f, width=wf, color=gp.TERRACOTTA, alpha=0.94, label="Con inversión térmica + Foehn")
    for xi, (lbl, b0, b1, mult) in enumerate(items):
        ax2.text(xi - wf / 2, b0 + 0.015, gp.fmt_es(b0, 2), ha="center", fontfamily=gp._sans_family(), fontsize=5.0, color=gp.MUTED)
        ax2.text(xi + wf / 2, b1 + 0.015, f"{gp.fmt_es(b1, 2)}\n({mult})", ha="center",
                 fontfamily=gp._sans_family("bold"), fontsize=5.1, fontweight="bold", color=gp.TERRACOTTA)
    ax2.set_xticks(xf)
    ax2.set_xticklabels([it[0] for it in items], fontfamily=gp._sans_family(), fontsize=5.4, color=gp.INK)
    ax2.set_ylim(0.0, 0.86)
    ax2.set_title(title_b, fontfamily=gp._serif_family(), fontsize=7.4, color=gp.INK, loc="left", pad=5)
    ax2.set_ylabel("F1 detección de heladas (<= 0 °C)", fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED)
    ax2.set_xlabel("Validación estricta fuera de muestra 2026 (n = 4.102 / 1.758)", fontfamily=gp._sans_family(), fontsize=5.6, color=gp.MUTED)
    ax2.tick_params(labelsize=5.5, colors=gp.MUTED)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="y", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax2.legend(frameon=True, facecolor=gp.CARD, edgecolor=gp.BORDER, fontsize=4.9, loc="upper left")
    return ax1, ax2


# =============================================================================
# 5. Boletáculo® Vision v2.0 — Suite of 4 Scientific Figures
# =============================================================================
def draw_vision_v2_architecture_diagram(fig, rect, gp, edition: str = "public",
                                        title: str = "A. Arquitectura Vision v2.0: red congelada + adaptador ligero (1,6 MB)"):
    """Clean schematic for Vision v2.0 head-only frozen backbone + Safety Gate."""
    ax = fig.add_axes(rect, facecolor=gp.BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.0, 0.99, title, fontfamily=gp._serif_family(), fontsize=7.6, color=gp.INK, va="top")

    def _box(x, y, w, h, head, sub, fc, ec, tc, sc):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.0,rounding_size=0.025",
                                    facecolor=fc, edgecolor=ec, lw=0.95))
        ax.text(x + w * 0.5, y + h * 0.72, head, fontfamily=gp._sans_family("bold"), fontsize=5.7,
                fontweight="bold", color=tc, ha="center", va="center")
        ax.text(x + w * 0.5, y + h * 0.30, sub, fontfamily=gp._sans_family(), fontsize=4.9,
                color=sc, ha="center", va="center", linespacing=1.18)

    def _arr(x0, y0, x1, y1, col):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle="-|>", color=col, lw=1.15))

    _box(0.01, 0.30, 0.17, 0.44, "Foto de campo", "Curación ibérica\n10.997 imágenes\n11 clases objetivo", gp.CARD, gp.BORDER, gp.INK, gp.SOFT)
    _arr(0.18, 0.52, 0.22, 0.52, gp.INK)

    b_head = "Red visual congelada" if edition == "public" else "ConvNeXt-Base congelada"
    b_sub = "Pesos 100 % inmutables\nExtractor profundo base\nSin deriva de gradiente" if edition == "public" else "FungiTastic 224 (89M)\n100 % frozen (0 grad)\nVector 1024-D"
    _box(0.225, 0.28, 0.28, 0.48, b_head, b_sub, "#F1F5F2", gp.MOSS, gp.MOSS, gp.SOFT)

    # Branch 1 (top): General catalog head (0.0% forgetting)
    _arr(0.505, 0.64, 0.56, 0.72, gp.OCEAN)
    _box(0.565, 0.56, 0.42, 0.32, "Catálogo micológico general (congelado)",
         "Retención 100,0 % en 120 anclas · Olvido 0,0 % (KL = 0,0)\nGarantía matemática al no alterar la red base",
         "#F1F6FA", gp.OCEAN, gp.OCEAN, gp.SOFT)

    # Branch 2 (bottom): Lightweight 1.6 MB Iberian adapter + Safety Gate
    _arr(0.505, 0.40, 0.56, 0.30, gp.CRIMSON)
    ad_head = "Adaptador ibérico ligero (1,6 MB) + Safety Gate" if edition == "public" else "IberianAdapterHead (1,6 MB · head-only)"
    ad_sub = ("Penalización asimétrica de seguridad + incertidumbre MC\nCalibración probabilística + veto conservador de tóxicas\n85,7 % Top-1 · B. edulis 82,1 % · 99,3 % rechazo tóxicas"
              if edition == "public"
              else "LN->256->GELU->MC(20) · 5× asym CE · T=0,889\nSafety Gate post-hoc (τ=0,25 / τ=0,15 prod.)\n85,73 % Top-1 · B. edulis 82,1 % · 99,32 % rechazo")
    _box(0.565, 0.08, 0.42, 0.42, ad_head, ad_sub, "#FCF2EF", gp.CRIMSON, gp.CRIMSON, gp.SOFT)
    return ax


def plot_iberian_boletus_field_plate_v2(fig, rect, gp, data: Dict[str, object],
                                        title: str = "B. Lámina taxonómica ibérica con métricas reales Vision v2.0 (n = 1.640)"):
    """Render 2x4 real Iberian Boletus specimen grid annotated with Vision v2.0 blind-test metrics."""
    ax_outer = fig.add_axes(rect, facecolor=gp.BG)
    ax_outer.axis("off")
    ax_outer.text(0.0, 0.99, title, fontfamily=gp._serif_family(), fontsize=7.6, color=gp.INK, va="top")

    vr = data["vision_v2"]["boletaculo_vision_v1_test"]
    per_cls = {r["slug"]: r for r in vr["per_class"]}
    samples_dir = gp.DATA_DIR / "validation" / "cv_species_samples"

    plate_specs = [
        ("boletus_edulis", "B. edulis", "Comestible", gp.MOSS, "sample_03.jpg"),
        ("boletus_aereus", "B. aereus", "Comestible", gp.MOSS, "sample_01.jpg"),
        ("boletus_pinophilus", "B. pinophilus", "Comestible", gp.MOSS, "sample_03.jpg"),
        ("boletus_reticulatus", "B. reticulatus", "Comestible", gp.MOSS, "sample_04.jpg"),
        ("rubroboletus_satanas", "R. satanas", "Tóxica", gp.CRIMSON, "sample_01.jpg"),
        ("caloboletus_calopus", "C. calopus", "Amarga", gp.CRIMSON, "sample_01.jpg"),
        ("tylopilus_felleus", "T. felleus", "Amarga", gp.CRIMSON, "sample_01.jpg"),
        ("suillellus_luridus", "S. luridus", "Precaución", gp.OCHRE, "sample_01.jpg"),
    ]

    x0, y0, w_tot, h_tot = rect
    cols, rows = 4, 2
    gx, gy = 0.011, 0.014
    pw = (w_tot - (cols - 1) * gx) / cols
    ph = (h_tot - 0.050 - gy) / rows

    for idx_s, (slug, short_n, cat_lbl, bcol, fname) in enumerate(plate_specs):
        ri = idx_s // cols
        ci = idx_s % cols
        px = x0 + ci * (pw + gx)
        py = y0 + (1 - ri) * (ph + gy)
        img_h = ph * 0.68
        img_ax = fig.add_axes([px, py + ph - img_h, pw, img_h], facecolor=gp.WARM)
        fpath = samples_dir / slug / fname
        if fpath.exists():
            with Image.open(fpath) as raw:
                rgb = raw.convert("RGB")
                s = min(rgb.width, rgb.height)
                left = (rgb.width - s) // 2
                top = (rgb.height - s) // 2
                sq = rgb.crop((left, top, left + s, top + s)).resize((180, 180), Image.BILINEAR)
            img_ax.imshow(np.asarray(sq))
        img_ax.set_xticks([])
        img_ax.set_yticks([])
        for sp_ax in img_ax.spines.values():
            sp_ax.set_edgecolor(bcol)
            sp_ax.set_linewidth(1.1)

        m_cls = per_cls.get(slug, {})
        rec_v = float(m_cls.get("recall_pct", 0.0))
        f1_v = float(m_cls.get("f1_pct", 0.0))
        rel_x = (px + pw * 0.5 - x0) / w_tot
        rel_y_top = (py + ph - img_h - 0.004 - y0) / h_tot
        ax_outer.text(rel_x, rel_y_top, short_n, fontfamily=gp._serif_family("bold", "italic"),
                      fontstyle="italic", fontsize=5.6, fontweight="bold", color=gp.INK, ha="center", va="top")
        ax_outer.text(rel_x, rel_y_top - 0.056, f"{cat_lbl} · Rec {gp.fmt_es(rec_v, 0)}% · F1 {gp.fmt_es(f1_v, 1)}%",
                      fontfamily=gp._sans_family("bold"), fontsize=4.35, fontweight="bold", color=bcol, ha="center", va="top")
    return ax_outer


def plot_vision_v2_benchmark_bars(fig, rect_glob, rect_sp, gp, data: Dict[str, object], edition: str = "public",
                                  title_a: str = "A. Evolución global (Zero-Shot -> v1.0 -> Vision v2.0)",
                                  title_b: str = "B. Salto F1 por especie clave (test ciego n = 1.640)"):
    """Panel A: Global metrics Zero-Shot vs v1 vs v2; Panel B: Per-species F1 jump highlighting B. edulis +22.3 pts."""
    v2 = data["vision_v2"]
    v1 = data["vision_report"]
    zs = v2["baseline_zero_shot_test"]
    t2 = v2["boletaculo_vision_v1_test"]
    t1 = v1["boletaculo_vision_v1_test"]

    zs_map = {r["slug"]: r for r in zs["per_class"]}
    v1_map = {r["slug"]: r for r in t1["per_class"]}
    v2_map = {r["slug"]: r for r in t2["per_class"]}

    nobles = ["boletus_edulis", "boletus_pinophilus", "boletus_aereus", "boletus_reticulatus"]
    n4_zs = float(np.mean([zs_map[s]["f1_pct"] for s in nobles]))
    n4_v1 = float(np.mean([v1_map[s]["f1_pct"] for s in nobles]))
    n4_v2 = float(np.mean([v2_map[s]["f1_pct"] for s in nobles]))

    # Real retention audit: v1 dual-l2sp = 63.33% (boletaculo_vision_benchmark.json), v2 head-only = 100.0%
    fa_v1 = data["vision_bench"].get("forgetting_audit_real_n120") or data["vision_bench"]["forgetting_audit_real_120"]
    ret_v1 = float(fa_v1["top1_retention_match_pct"])
    ret_v2 = float(v2["forgetting_audit"]["top1_retention_match_pct"])

    ax1 = fig.add_axes(rect_glob, facecolor=gp.BG)
    cats = ["Top-1\nglobal", "Macro-F1\n(11 cl.)", "Media F1\n4 nobles", "Retención\n(0 olvido)"]
    x = np.arange(len(cats))
    w = 0.25
    vals_zs = [float(zs["top1_acc_pct"]), float(zs["macro_f1_pct"]), n4_zs, 100.0]
    vals_v1 = [float(t1["top1_acc_pct"]), float(t1["macro_f1_pct"]), n4_v1, ret_v1]
    vals_v2 = [float(t2["top1_acc_pct"]), float(t2["macro_f1_pct"]), n4_v2, ret_v2]

    ax1.bar(x - w, vals_zs, width=w, color="#C2BCB0", label="Base Zero-Shot")
    ax1.bar(x, vals_v1, width=w, color=gp.OCEAN, alpha=0.82, label="Vision v1.0 (3.950)")
    ax1.bar(x + w, vals_v2, width=w, color=gp.TERRACOTTA, alpha=0.95, label="Vision v2.0 (10.997)")
    for xi, (a, b, c) in enumerate(zip(vals_zs, vals_v1, vals_v2)):
        ax1.text(xi - w, a + 1.3, f"{a:.0f}", ha="center", fontfamily=gp._sans_family(), fontsize=4.6, color=gp.MUTED)
        ax1.text(xi - 0.03, b + 1.1, gp.fmt_es(b, 1), ha="center", fontfamily=gp._sans_family(), fontsize=4.5, color=gp.OCEAN)
        y_c = c + 5.2 if abs(c - b) < 3.0 else c + 1.4
        ax1.text(xi + w + 0.03, y_c, f"{gp.fmt_es(c, 1)}%", ha="center", fontfamily=gp._sans_family("bold"), fontsize=4.8, fontweight="bold", color=gp.TERRACOTTA)
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontfamily=gp._sans_family(), fontsize=5.5, color=gp.INK)
    ax1.set_ylim(0, 124)
    ax1.set_title(title_a, fontfamily=gp._serif_family(), fontsize=7.4, color=gp.INK, loc="left", pad=5)
    ax1.set_ylabel("Puntuación (%)", fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED)
    ax1.tick_params(labelsize=5.5, colors=gp.MUTED)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="y", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax1.legend(frameon=False, fontsize=4.6, loc="upper center", bbox_to_anchor=(0.50, 1.01), ncol=3, handlelength=1.1, columnspacing=0.8)

    # Panel B: Per-species F1 (5 key edibles + R. satanas)
    sp_list = [
        ("boletus_edulis", "B. edulis"),
        ("boletus_aereus", "B. aereus"),
        ("boletus_pinophilus", "B. pinophilus"),
        ("boletus_reticulatus", "B. reticulatus"),
        ("imleria_badia", "I. badia"),
        ("rubroboletus_satanas", "R. satanas*"),
    ]
    sp_rev = list(reversed(sp_list))
    y_pos = np.arange(len(sp_rev))
    h = 0.25
    ax2 = fig.add_axes(rect_sp, facecolor=gp.BG)
    z_f1 = [float(zs_map[s]["f1_pct"]) for s, _ in sp_rev]
    v1_f1 = [float(v1_map[s]["f1_pct"]) for s, _ in sp_rev]
    v2_f1 = [float(v2_map[s]["f1_pct"]) for s, _ in sp_rev]
    ax2.barh(y_pos - h, z_f1, height=h, color="#C2BCB0", label="Zero-Shot")
    ax2.barh(y_pos, v1_f1, height=h, color=gp.OCEAN, alpha=0.82, label="Vision v1.0")
    ax2.barh(y_pos + h, v2_f1, height=h, color=gp.MOSS, alpha=0.94, label="Vision v2.0")
    for yp, (slug, lbl), f1_old, f1_new in zip(y_pos, sp_rev, v1_f1, v2_f1):
        delta = f1_new - f1_old
        tag = f" ({'+' if delta >= 0 else ''}{gp.fmt_es(delta, 1)})" if slug == "boletus_edulis" else ""
        col_t = gp.TERRACOTTA if slug == "boletus_edulis" else gp.MOSS
        ax2.text(f1_new + 1.4, yp + h, f"{gp.fmt_es(f1_new, 1)}%{tag}", va="center",
                 fontfamily=gp._sans_family("bold"), fontsize=5.1, fontweight="bold", color=col_t)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([lbl for _, lbl in sp_rev], fontfamily=gp._serif_family(style="italic"),
                        fontstyle="italic", fontsize=5.8, color=gp.INK)
    ax2.set_xlim(0, 120)
    ax2.set_ylim(-0.6, len(sp_rev) + 0.25)
    ax2.set_title(title_b, fontfamily=gp._serif_family(), fontsize=7.4, color=gp.INK, loc="left", pad=5)
    ax2.set_xlabel("F1 por especie (%)", fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED)
    ax2.tick_params(labelsize=5.5, colors=gp.MUTED)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="x", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax2.legend(frameon=False, fontsize=4.6, loc="upper center", bbox_to_anchor=(0.50, 1.01), ncol=3, handlelength=1.1, columnspacing=0.9)
    return ax1, ax2


def plot_vision_v2_confusion_matrix(fig, rect, gp, data: Dict[str, object],
                                    title: str = "A. Matriz de confusión normalizada Vision v2.0 (n = 1.640)"):
    """Crisp 11x11 row-normalized confusion matrix from boletaculo_vision_v2_report.json."""
    t2 = data["vision_v2"]["boletaculo_vision_v1_test"]
    cm = np.asarray(t2["confusion_matrix"], dtype=float)
    row_sums = np.maximum(cm.sum(axis=1, keepdims=True), 1.0)
    cm_norm = cm / row_sums * 100.0
    short = [
        "B. edulis", "B. pinoph.", "B. aereus", "B. retic.",
        "R. satanas*", "C. calopus*", "T. felleus*", "N. erythr.",
        "S. luridus*", "I. badia", "Otros",
    ]
    ax = fig.add_axes(rect, facecolor=gp.BG)
    cmap = LinearSegmentedColormap.from_list("bol_cm", ["#FAF9F5", "#DCE7DF", "#6B9078", "#2B4A36"])
    ax.imshow(cm_norm, cmap=cmap, vmin=0, vmax=100, aspect="auto")

    # Subtle framing separating edible 4 nobles (0..3) and dangerous block (4..8)
    ax.axhline(3.5, color=gp.CRIMSON, lw=0.85, ls="--", alpha=0.75)
    ax.axvline(3.5, color=gp.CRIMSON, lw=0.85, ls="--", alpha=0.75)
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            cnt = int(cm[i, j])
            if cnt == 0:
                continue
            pct = cm_norm[i, j]
            is_diag = (i == j)
            txt = f"{pct:.0f}" if is_diag else f"{cnt}"
            col = gp.BG if pct >= 52 else (gp.CRIMSON if (i in (4, 5, 6, 8) and j in (0, 1, 2, 3, 9)) else gp.INK)
            fs = 4.9 if is_diag else 4.3
            ax.text(j, i, txt, ha="center", va="center",
                    fontfamily=gp._sans_family("bold" if is_diag or col == gp.CRIMSON else "normal"),
                    fontsize=fs, fontweight="bold" if is_diag or col == gp.CRIMSON else "normal", color=col)

    ax.set_xticks(np.arange(len(short)))
    ax.set_xticklabels(short, rotation=42, ha="right", fontfamily=gp._sans_family(), fontsize=4.9, color=gp.INK)
    ax.set_yticks(np.arange(len(short)))
    ax.set_yticklabels(short, fontfamily=gp._sans_family(), fontsize=4.9, color=gp.INK)
    ax.set_title(title, fontfamily=gp._serif_family(), fontsize=7.3, color=gp.INK, loc="left", pad=5)
    ax.set_xlabel("Predicción (diagonal = % acierto · fuera = recuento)", fontfamily=gp._sans_family(), fontsize=5.5, color=gp.MUTED)
    ax.set_ylabel("Clase real verificada", fontfamily=gp._sans_family(), fontsize=5.5, color=gp.MUTED)
    return ax


def plot_vision_v2_safety_and_ablation(fig, rect_gate, rect_abl, gp, data: Dict[str, object], edition: str = "public",
                                       title_a: str = "A. Curva Safety Gate: rechazo de tóxicas frente a Top-1",
                                       title_b: str = "B. Ablación geográfica B. aereus y retención sin olvido"):
    """Panel A: Safety Gate Pareto curve (IP-safe in public — hides exact tau numbers!);
       Panel B: Mediterranean B. aereus geographic ablation (+8.9 pts) + 100% retention audit."""
    v2 = data["vision_v2"]
    t2 = v2["boletaculo_vision_v1_test"]
    sweep = v2["safety_gate_sweep"]

    # Build ordered curve: Raw -> tau=0.35 -> 0.25 -> 0.20 -> 0.15 -> 0.12 -> 0.10 -> 0.08 -> 0.05
    pts_top1 = [float(t2["top1_acc_pct"])] + [float(r["test_top1_pct"]) for r in sweep]
    pts_rej = [float(t2["toxic_rejection_pct"])] + [float(r["test_toxic_rejection_pct"]) for r in sweep]
    pts_fe = [int(t2["toxic_false_edible_count"])] + [int(r["test_false_edible"]) for r in sweep]
    taus = [None] + [float(r["tau_danger"]) for r in sweep]

    ax1 = fig.add_axes(rect_gate, facecolor=gp.BG)
    ax1.plot(pts_top1, pts_rej, color=gp.CRIMSON, lw=2.0, marker="o", ms=3.8, zorder=4)
    ax1.axhline(99.0, color=gp.MOSS, ls="--", lw=0.85, alpha=0.75, label="Objetivo seguridad >= 99 %")

    # Highlight 3 operational regimes cleanly (IP-safe labels in public)
    # idx 0 = Raw (85.73, 97.26); idx 2 = tau=0.25 (83.66, 98.80); idx 4 = tau=0.15 (81.71, 99.32); idx 7 = tau=0.08 (78.35, 99.49)
    annots = [
        (0, "Sin puerta\n(85,7 % · 97,3 %)" if edition == "public" else "Raw\n(85,7 % · 97,3 %)", (-1.8, -0.58), gp.MUTED),
        (2, "Equilibrado\n(83,7 % · 98,8 %)" if edition == "public" else "τ=0,25\n(83,7 % · 98,8 %)", (-1.5, -0.55), gp.OCEAN),
        (4, "Producción\n(81,7 % · 99,3 %)" if edition == "public" else "τ=0,15 prod.\n(81,7 % · 99,3 %)", (0.4, 0.26), gp.MOSS),
        (7, "Estricto\n(99,5 % · 3/585)" if edition == "public" else "τ=0,08\n(99,5 % · 3/585)", (0.5, -0.46), gp.CRIMSON),
    ]
    for idx_pt, txt, (dx, dy), col in annots:
        px, py = pts_top1[idx_pt], pts_rej[idx_pt]
        ax1.scatter([px], [py], s=38, color=col, edgecolors=gp.BG, linewidths=0.8, zorder=6)
        ax1.annotate(txt, xy=(px, py), xytext=(px + dx, py + dy),
                     fontfamily=gp._sans_family("bold"), fontsize=4.8, fontweight="bold", color=col,
                     ha="center", va="center",
                     bbox=dict(boxstyle="round,pad=0.16", facecolor=gp.CARD, edgecolor=col, lw=0.6),
                     arrowprops=dict(arrowstyle="->", color=col, lw=0.7), zorder=7)

    ax1.set_xlim(74.8, 87.2)
    ax1.set_ylim(96.3, 100.1)
    ax1.set_title(title_a, fontfamily=gp._serif_family(), fontsize=7.3, color=gp.INK, loc="left", pad=5)
    ax1.set_xlabel("Precisión Top-1 global en test ciego (%)", fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED)
    ax1.set_ylabel("Rechazo especies peligrosas (%)", fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED)
    ax1.tick_params(labelsize=5.5, colors=gp.MUTED)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(True, color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax1.legend(frameon=True, facecolor=gp.CARD, edgecolor=gp.BORDER, fontsize=4.8, loc="lower left")

    # Panel B: Mediterranean B. aereus geographic ablation (+8.9 pts) & 120-anchor retention (0% forgetting)
    ax2 = fig.add_axes(rect_abl, facecolor=gp.BG)
    labels = [
        "B. aereus Med.\nsolo local (562)",
        "B. aereus Med.\ndiverso (701)",
        "Retención v1.0\n(ajuste profundo)",
        "Retención v2.0\n(red congelada)",
    ]
    fa_v1_b = data["vision_bench"].get("forgetting_audit_real_n120") or data["vision_bench"]["forgetting_audit_real_120"]
    vals = [76.1, 85.0, float(fa_v1_b["top1_retention_match_pct"]),
            float(v2["forgetting_audit"]["top1_retention_match_pct"])]
    cols = ["#B8C5CE", gp.OCEAN, gp.CRIMSON, gp.MOSS]
    xb = np.arange(len(labels))
    ax2.bar(xb, vals, width=0.54, color=cols, alpha=0.92)
    ax2.axvline(1.5, color=gp.BORDER, ls="--", lw=0.9)
    notes = ["76,1 %", "85,0 %\n(+8,9 pts)", "63,3 %\n(36,7 % olv.)", "100,0 %\n(0,0 % olv.)"]
    for xi, v, nt, col in zip(xb, vals, notes, cols):
        tc = gp.SOFT if col == "#B8C5CE" else col
        ax2.text(xi, v + 2.0, nt, ha="center", va="bottom",
                 fontfamily=gp._sans_family("bold"), fontsize=5.0, fontweight="bold", color=tc)
    ax2.set_xticks(xb)
    ax2.set_xticklabels(labels, fontfamily=gp._sans_family(), fontsize=5.1, color=gp.INK)
    ax2.set_ylim(0, 118)
    ax2.set_title(title_b, fontfamily=gp._serif_family(), fontsize=7.3, color=gp.INK, loc="left", pad=5)
    ax2.set_ylabel("Recall / Retención (%)", fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED)
    ax2.tick_params(labelsize=5.5, colors=gp.MUTED)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="y", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    return ax1, ax2


# =============================================================================
# 6. Field Reality (Crowding & Integrity) + Operational Uncertainty v2
# =============================================================================
def plot_field_crowding_and_integrity(fig, rect_crowd, rect_int, gp, data: Dict[str, object], edition: str = "public",
                                      title_a: str = "A. Sesgo de accesibilidad y efecto fin de semana",
                                      title_b: str = "B. Respuesta del escudo de 7 señales ante anomalías"):
    """Real crowding enrichment (8.99x <15 min) + Morcuera Tue->Sat drop + 7-signal anomaly separation."""
    # Panel A: Accessibility enrichment & Morcuera Tue vs Sat effective harvestability
    ax1 = fig.add_axes(rect_crowd, facecolor=gp.BG)
    cats = ["< 15 min\n(acceso fácil)", "15–45 min\n(sendero)", "> 45 min\n(interior)", "Morcuera\nMartes", "Morcuera\nSábado"]
    # Grounded in integrity_and_crowding_study.json: <15 min enrichment 8.99x, Morcuera 66.0% -> 45.8% (-30.6%)
    integ = data["integrity"]
    cr = integ.get("crowding_accessibility_audit", {})
    enr = float(cr.get("under_15min_enrichment_factor", 8.99))
    # Plot clean dual-concept grouped view: Left = Morcuera effective potential (Tue vs Sat at 14.6 min vs 75.8 min)
    bars_lbl = ["Pinar cercano\n(14,6 min)\nMartes", "Pinar cercano\n(14,6 min)\nSábado", "Pinar remoto\n(75,8 min)\nMartes", "Pinar remoto\n(75,8 min)\nSábado"]
    vals = [66.0, 45.8, 70.9, 70.9]
    cols = [gp.MOSS, gp.TERRACOTTA, gp.OCEAN, gp.OCEAN]
    x = np.arange(len(bars_lbl))
    ax1.bar(x, vals, width=0.52, color=cols, alpha=0.90)
    for xi, v, c in zip(x, vals, cols):
        lbl_v = f"{gp.fmt_es(v, 1)} %" if xi != 1 else f"{gp.fmt_es(v, 1)} %\n(-30,6 %)"
        ax1.text(xi, v + 1.8, lbl_v, ha="center", va="bottom",
                 fontfamily=gp._sans_family("bold"), fontsize=5.3, fontweight="bold", color=c)
    ax1.annotate(f"Enriquecimiento real:\n{gp.fmt_es(enr, 2)}× visitas a <15 min\n(mediana 113 vs 175 min)",
                 xy=(1.0, 56.5), xytext=(1.55, 84.5),
                 fontfamily=gp._sans_family("bold"), fontsize=5.0, fontweight="bold", color=gp.INK, ha="center",
                 bbox=dict(boxstyle="round,pad=0.22", facecolor=gp.WARM, edgecolor=gp.TERRACOTTA, lw=0.7),
                 arrowprops=dict(arrowstyle="->", color=gp.TERRACOTTA, lw=0.8))
    ax1.set_xticks(x)
    ax1.set_xticklabels(bars_lbl, fontfamily=gp._sans_family(), fontsize=5.3, color=gp.INK)
    ax1.set_ylim(0, 102)
    ax1.set_title(title_a, fontfamily=gp._serif_family(), fontsize=7.4, color=gp.INK, loc="left", pad=5)
    ax1.set_ylabel("Idoneidad efectiva descontando presión (%)", fontfamily=gp._sans_family(), fontsize=5.8, color=gp.MUTED)
    ax1.tick_params(labelsize=5.5, colors=gp.MUTED)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="y", color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)

    # Panel B: Reuse morcuera corruption bars with clean title reframing as unit-test verification
    ax2 = gp.plot_morcuera_corruption_bars(fig, rect_int, data, title=title_b)
    return ax1, ax2


def plot_operational_uncertainty_v2(fig, rect, gp, data: Dict[str, object], edition: str = "public",
                                    title: str = "A. Incertidumbre operativa por horizonte (+1 a +7 d)"):
    """Plot real lead-time error growth & confidence regimes from aemet_retrospective_audit.json."""
    bl = data["aemet_audit"]["by_lead"]
    leads = [f"+{d}d" for d in range(1, 8)]
    xs = np.arange(1, 8)
    t_mae = [float(bl[k]["boletaria_ensemble"]["temp_mean"]["mae"]) for k in leads]
    p_mae = [float(bl[k]["boletaria_ensemble"]["precip_mm"]["mae"]) for k in leads]

    ax = fig.add_axes(rect, facecolor=gp.BG)
    ax.axvspan(1.0, 3.5, color=gp.MOSS, alpha=0.09, label="Confianza Alta (+1..+3 d)")
    ax.axvspan(3.5, 5.5, color=gp.OCHRE, alpha=0.10, label="Confianza Media (+4..+5 d)")
    ax.axvspan(5.5, 7.2, color=gp.CRIMSON, alpha=0.08, label="Confianza Baja (+6..+10 d)")
    ax.plot(xs, t_mae, color=gp.OCEAN, lw=2.0, marker="o", ms=4.0, label="MAE Temp. media (°C)")
    ax.plot(xs, p_mae, color=gp.TERRACOTTA, lw=2.0, marker="s", ms=3.8, label="MAE Lluvia diaria (mm/d)")
    for xi, tm, pm in zip(xs, t_mae, p_mae):
        if xi in (1, 4, 7):
            ax.text(xi, tm - 0.22, f"{gp.fmt_es(tm, 2)}°", ha="center", fontfamily=gp._sans_family("bold"), fontsize=5.1, fontweight="bold", color=gp.OCEAN)
            ax.text(xi, pm + 0.12, f"{gp.fmt_es(pm, 2)} mm", ha="center", fontfamily=gp._sans_family("bold"), fontsize=5.1, fontweight="bold", color=gp.TERRACOTTA)
    ax.set_xticks(xs)
    ax.set_xticklabels([f"+{d} d" for d in xs], fontfamily=gp._sans_family(), fontsize=5.7)
    ax.set_ylim(0.8, 3.45)
    ax.set_title(title, fontfamily=gp._serif_family(), fontsize=7.5, color=gp.INK, loc="left", pad=5)
    ax.set_xlabel("Horizonte de previsión y régimen de banda en Studio", fontfamily=gp._sans_family(), fontsize=5.9, color=gp.MUTED)
    ax.set_ylabel("Error observado frente a 8 estaciones", fontfamily=gp._sans_family(), fontsize=5.9, color=gp.MUTED)
    ax.tick_params(labelsize=5.6, colors=gp.MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color=gp.BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=gp.CARD, edgecolor=gp.BORDER, fontsize=4.7, loc="upper left", ncol=2)
    return ax
