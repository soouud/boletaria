#!/usr/bin/env python3
"""Generate publication-quality Matplotlib figures for the Boletaria AI+NWP Hindcast & Persistence Report.

Reads verified results from `data/validation/weather_ai_hindcast_study.json` and the cached
hindcast datasets in `data/weather_cache/hindcast_study/` (100% offline, reproducible).
Saves figures to `docs/figures/` and optionally copies them to an extra output directory.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import shutil
import sys
from typing import Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import run_weather_ai_hindcast_study as st

# Boletaria architectural & botanical palette
BG_PAPER = "#F6F2EA"
BG_PANEL = "#FBF8F2"
INK = "#1F2421"
INK_MUTED = "#5A625C"
GRID_COL = "#D9D2C5"
MOSS = "#2F5D46"        # Production Hybrid / Winner
TERRA = "#C96442"       # Baseline best_match (old)
OCHRE = "#C28C2E"       # ECMWF AIFS (AI)
SLATE = "#45697A"       # ECMWF IFS (NWP)
PLUM = "#7A4F6B"        # DeepMind GraphCast / 3-way
SAGE_LIGHT = "#88B097"


def _apply_style() -> None:
    plt.rcParams.update({
        "figure.facecolor": BG_PAPER,
        "axes.facecolor": BG_PANEL,
        "axes.edgecolor": "#BEB5A4",
        "axes.linewidth": 0.9,
        "axes.labelcolor": INK,
        "axes.titlecolor": INK,
        "text.color": INK,
        "xtick.color": INK_MUTED,
        "ytick.color": INK_MUTED,
        "grid.color": GRID_COL,
        "grid.linestyle": "--",
        "grid.linewidth": 0.65,
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
        "axes.titlesize": 11.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.8,
        "xtick.labelsize": 9.0,
        "ytick.labelsize": 9.0,
        "legend.fontsize": 8.6,
        "legend.frameon": True,
        "legend.facecolor": BG_PAPER,
        "legend.edgecolor": "#CFC7B8",
    })


def _compute_sweep_and_lead_var(zones_cfg: Dict) -> Dict:
    """Compute exact 1D variable weight sweep and lead-day metrics for the tuned 40%T / 75%P ensemble."""
    era_data, prev_data = {}, {}
    for season in st.SEASONS:
        sid = season["id"]
        for zid in st.STUDY_ZONES:
            z = zones_cfg[zid]
            era_data[(zid, sid)] = st._parse_era5_daily(
                json.loads((st.CACHE_DIR / f"era5_{zid}_{sid}.json").read_text(encoding="utf-8")),
                float(z.ref_station.get("elev_m", 1200.0)),
            )
            for m in ("best_match", "ecmwf_ifs025", "ecmwf_aifs025_single"):
                prev_data[(zid, sid, m)] = st._parse_prev_runs_daily(
                    json.loads((st.CACHE_DIR / f"prev_{m}_{zid}_{sid}.json").read_text(encoding="utf-8"))
                )

    obs_tm, ifs_tm, aifs_tm = [], [], []
    obs_tn, ifs_tn, aifs_tn = [], [], []
    obs_p, ifs_p, aifs_p = [], [], []
    obs_p3, ifs_p3, aifs_p3 = [], [], []
    tuned_by_lead = {k: [] for k in st.LEAD_DAYS}

    for zid in st.STUDY_ZONES:
        for season in st.SEASONS:
            sid = season["id"]
            era = era_data[(zid, sid)]["by_date"]
            ifs = prev_data[(zid, sid, "ecmwf_ifs025")]
            aifs = prev_data[(zid, sid, "ecmwf_aifs025_single")]
            s0 = date.fromisoformat(season["start"])
            s1 = date.fromisoformat(season["end"])
            dates = [(s0 + timedelta(days=i)).isoformat() for i in range((s1 - s0).days + 1)]
            for lead in st.LEAD_DAYS:
                for d in dates:
                    o, ri, ra = era.get(d), ifs[lead].get(d), aifs[lead].get(d)
                    if not (o and ri and ra):
                        continue
                    obs_tm.append(o["temp_mean"])
                    ifs_tm.append(ri["temp_mean"])
                    aifs_tm.append(ra["temp_mean"])
                    obs_tn.append(o["temp_min"])
                    ifs_tn.append(ri["temp_min"])
                    aifs_tn.append(ra["temp_min"])
                    obs_p.append(o["precip"])
                    ifs_p.append(ri["precip"])
                    aifs_p.append(ra["precip"])
                    tuned_by_lead[lead].append({
                        "obs_tm": o["temp_mean"],
                        "obs_tn": o["temp_min"],
                        "obs_p": o["precip"],
                        "prd_tm": 0.40 * ra["temp_mean"] + 0.60 * ri["temp_mean"],
                        "prd_tn": 0.40 * ra["temp_min"] + 0.60 * ri["temp_min"],
                        "prd_p": 0.75 * ra["precip"] + 0.25 * ri["precip"],
                    })
            for i in range(len(dates) - 2):
                d5, d6, d7 = dates[i], dates[i + 1], dates[i + 2]
                obs_p3.append(era[d5]["precip"] + era[d6]["precip"] + era[d7]["precip"])
                ifs_p3.append(ifs[5][d5]["precip"] + ifs[6][d6]["precip"] + ifs[7][d7]["precip"])
                aifs_p3.append(aifs[5][d5]["precip"] + aifs[6][d6]["precip"] + aifs[7][d7]["precip"])

    obs_tm, ifs_tm, aifs_tm = map(np.array, (obs_tm, ifs_tm, aifs_tm))
    obs_tn, ifs_tn, aifs_tn = map(np.array, (obs_tn, ifs_tn, aifs_tn))
    obs_p, ifs_p, aifs_p = map(np.array, (obs_p, ifs_p, aifs_p))
    obs_p3, ifs_p3, aifs_p3 = map(np.array, (obs_p3, ifs_p3, aifs_p3))

    ws = np.linspace(0.0, 1.0, 21)
    sweep = {"w": ws, "t_mae": [], "t_bias": [], "tmin_mae": [], "frost_f1": [], "p_mae": [], "p3_mae": [], "rain_f1": []}
    for w in ws:
        tm = w * aifs_tm + (1.0 - w) * ifs_tm
        tn = w * aifs_tn + (1.0 - w) * ifs_tn
        pr = w * aifs_p + (1.0 - w) * ifs_p
        p3 = w * aifs_p3 + (1.0 - w) * ifs_p3
        sweep["t_mae"].append(float(np.mean(np.abs(tm - obs_tm))))
        sweep["t_bias"].append(float(np.mean(tm - obs_tm)))
        sweep["tmin_mae"].append(float(np.mean(np.abs(tn - obs_tn))))
        sweep["frost_f1"].append(st._binary_metrics(obs_tn <= 0.0, tn <= 0.0)["f1"])
        sweep["p_mae"].append(float(np.mean(np.abs(pr - obs_p))))
        sweep["p3_mae"].append(float(np.mean(np.abs(p3 - obs_p3))))
        sweep["rain_f1"].append(st._binary_metrics(obs_p >= 3.0, pr >= 3.0)["f1"])

    tuned_lead_metrics = {f"lead_plus_{k}d": st._compute_meteo_metrics(tuned_by_lead[k]) for k in st.LEAD_DAYS}
    return {"sweep": sweep, "tuned_lead": tuned_lead_metrics}


def make_fig1_lead_evolution(report: Dict, extra: Dict, out_dir: Path) -> Path:
    leads = ["lead_plus_5d", "lead_plus_6d", "lead_plus_7d"]
    x_labels = ["+5 días", "+6 días", "+7 días"]
    x = np.arange(len(leads))

    m_full = report["level1_meteorology_full_2seasons"]["models"]
    tuned = extra["tuned_lead"]

    series = [
        ("best_match (NWP anterior)", [m_full["best_match"][l] for l in leads], TERRA, "o", "--"),
        ("ecmwf_ifs025 (NWP físico)", [m_full["ecmwf_ifs025"][l] for l in leads], SLATE, "s", "-."),
        ("ecmwf_aifs025 (IA pura)", [m_full["ecmwf_aifs025_single"][l] for l in leads], OCHRE, "^", "-."),
        ("Ensemble Boletaria (40%T / 75%P)", [tuned[l] for l in leads], MOSS, "D", "-"),
    ]

    fig, axes = plt.subplots(1, 3, figsize=(13.6, 4.4), dpi=180)
    fig.suptitle(
        "Figura 1 · Evolución del error meteorológico en medio plazo (+5 a +7 días, 2 otoños · 4 provincias · N = 1.848)",
        fontsize=12.5, fontweight="bold", y=0.99,
    )

    # Panel A: Temp MAE
    ax = axes[0]
    for label, vals, col, mk, ls in series:
        y = [v["temp_mean_mae_c"] for v in vals]
        lw = 2.6 if col == MOSS else 1.8
        ax.plot(x, y, label=label, color=col, marker=mk, linestyle=ls, linewidth=lw, markersize=6.5)
        if col in (TERRA, MOSS):
            for idx_pt, (xi, yi) in enumerate(zip(x, y)):
                if col == TERRA and idx_pt == 2:
                    dy = -0.095
                else:
                    dy = 0.055 if col == TERRA else -0.095
                ax.text(xi, yi + dy, f"{yi:.2f}°", ha="center", fontsize=8.2, fontweight="bold", color=col)
    ax.set_title("A) Error absoluto en temperatura media (MAE)")
    ax.set_ylabel("Error MAE (°C) — menor es mejor")
    ax.set_xticks(x, x_labels)
    ax.set_ylim(0.65, 1.82)
    ax.grid(True, axis="y")

    # Panel B: Thermal Bias
    ax = axes[1]
    ax.axhline(0.0, color=INK, linewidth=1.0, alpha=0.65)
    for label, vals, col, mk, ls in series:
        y = [v["temp_mean_bias_c"] for v in vals]
        lw = 2.6 if col == MOSS else 1.8
        ax.plot(x, y, label=label, color=col, marker=mk, linestyle=ls, linewidth=lw, markersize=6.5)
    ax.annotate(
        "Sesgo cálido ~+1 °C\n(oculta heladas reales)",
        xy=(1.0, 0.983), xytext=(0.35, 0.72),
        arrowprops=dict(arrowstyle="->", color=TERRA, lw=1.2),
        fontsize=8.0, color=TERRA, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.25", fc=BG_PAPER, ec=TERRA, lw=0.8),
    )
    ax.set_title("B) Sesgo térmico (Pronóstico − ERA5)")
    ax.set_ylabel("Sesgo (°C) — 0 es perfecto")
    ax.set_xticks(x, x_labels)
    ax.set_ylim(-0.35, 1.18)
    ax.grid(True, axis="y")

    # Panel C: Precip MAE
    ax = axes[2]
    for label, vals, col, mk, ls in series:
        y = [v["precip_mae_mm"] for v in vals]
        lw = 2.6 if col == MOSS else 1.8
        ax.plot(x, y, label=label, color=col, marker=mk, linestyle=ls, linewidth=lw, markersize=6.5)
        if col in (TERRA, MOSS):
            for xi, yi in zip(x, y):
                dy = 0.10 if col == TERRA else -0.17
                ax.text(xi, yi + dy, f"{yi:.2f}", ha="center", fontsize=8.2, fontweight="bold", color=col)
    ax.set_title("C) Error diario en precipitación (MAE)")
    ax.set_ylabel("Error MAE (mm/día) — menor es mejor")
    ax.set_xticks(x, x_labels)
    ax.set_ylim(1.70, 3.85)
    ax.grid(True, axis="y")

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, bbox_to_anchor=(0.5, 0.01))
    fig.tight_layout(rect=[0.0, 0.08, 1.0, 0.94])
    path = out_dir / "fig1_lead_evolution_temp_precip.png"
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def make_fig2_weight_curves(extra: Dict, out_dir: Path) -> Path:
    sw = extra["sweep"]
    w_pct = sw["w"] * 100.0

    fig, axes = plt.subplots(1, 3, figsize=(13.6, 4.4), dpi=180)
    fig.suptitle(
        "Figura 2 · Barrido de pesos por variable (0 % = ECMWF IFS físico · 100 % = ECMWF AIFS neuronal · N = 1.848)",
        fontsize=12.2, fontweight="bold", y=0.99,
    )

    # Panel A: Temp MAE
    ax = axes[0]
    ax.plot(w_pct, sw["t_mae"], color=SLATE, linewidth=2.4, marker="o", markersize=4.5, label="Temp. media MAE (°C)")
    ax.axvline(40.0, color=MOSS, linestyle="--", linewidth=1.8, label="Peso producción (40 % IA)")
    idx40 = 8  # 0.40
    ax.scatter([40.0], [sw["t_mae"][idx40]], color=MOSS, s=75, zorder=5)
    ax.annotate(
        f"40 % AIFS / 60 % IFS\nMAE = {sw['t_mae'][idx40]:.3f} °C\nSesgo = +{sw['t_bias'][idx40]:.2f} °C",
        xy=(40.0, sw["t_mae"][idx40]), xytext=(52.0, 1.155),
        arrowprops=dict(arrowstyle="->", color=MOSS, lw=1.2),
        fontsize=8.2, fontweight="bold", color=MOSS,
        bbox=dict(boxstyle="round,pad=0.28", fc=BG_PAPER, ec=MOSS, lw=0.9),
    )
    ax.set_title("A) Temperatura media (+5..+7 d)")
    ax.set_xlabel("% peso de ECMWF AIFS (IA)")
    ax.set_ylabel("MAE (°C) — menor es mejor")
    ax.grid(True)
    ax.legend(loc="upper left")

    # Panel B: Frost F1 & Tmin MAE
    ax = axes[1]
    ax.plot(w_pct, sw["frost_f1"], color=PLUM, linewidth=2.4, marker="s", markersize=4.5, label="F1 heladas ≤ 0 °C")
    ax.axvline(40.0, color=MOSS, linestyle="--", linewidth=1.8, label="Peso producción (40 % IA)")
    ax.scatter([40.0], [sw["frost_f1"][idx40]], color=MOSS, s=75, zorder=5)
    ax.annotate(
        f"100 % IA suaviza\nheladas (F1 = {sw['frost_f1'][-1]:.3f})",
        xy=(100.0, sw["frost_f1"][-1]), xytext=(56.0, 0.703),
        arrowprops=dict(arrowstyle="->", color=TERRA, lw=1.2),
        fontsize=8.0, fontweight="bold", color=TERRA,
        bbox=dict(boxstyle="round,pad=0.25", fc=BG_PAPER, ec=TERRA, lw=0.8),
    )
    ax.annotate(
        f"40 % IA: F1 = {sw['frost_f1'][idx40]:.3f}\nTmin MAE = {sw['tmin_mae'][idx40]:.3f} °C",
        xy=(40.0, sw["frost_f1"][idx40]), xytext=(8.0, 0.720),
        arrowprops=dict(arrowstyle="->", color=MOSS, lw=1.2),
        fontsize=8.0, fontweight="bold", color=MOSS,
        bbox=dict(boxstyle="round,pad=0.25", fc=BG_PAPER, ec=MOSS, lw=0.8),
    )
    ax.set_title("B) Detección de heladas (≤ 0 °C)")
    ax.set_xlabel("% peso de ECMWF AIFS (IA)")
    ax.set_ylabel("F1-Score — mayor es mejor")
    ax.set_ylim(0.68, 0.805)
    ax.grid(True)
    ax.legend(loc="upper right")

    # Panel C: Precip MAE + 3-day Precip MAE
    ax = axes[2]
    ax.plot(w_pct, sw["p_mae"], color=OCHRE, linewidth=2.4, marker="^", markersize=5.0, label="Lluvia diaria MAE (mm)")
    ax.axvline(75.0, color=MOSS, linestyle="--", linewidth=1.8, label="Peso producción (75 % IA)")
    idx75 = 15  # 0.75
    ax.scatter([75.0], [sw["p_mae"][idx75]], color=MOSS, s=75, zorder=5)
    ax.annotate(
        f"75 % AIFS / 25 % IFS\nMAE = {sw['p_mae'][idx75]:.3f} mm\n3d MAE = {sw['p3_mae'][idx75]:.2f} mm\nRain F1 = {sw['rain_f1'][idx75]:.3f}",
        xy=(75.0, sw["p_mae"][idx75]), xytext=(38.0, 2.48),
        arrowprops=dict(arrowstyle="->", color=MOSS, lw=1.2),
        fontsize=8.1, fontweight="bold", color=MOSS,
        bbox=dict(boxstyle="round,pad=0.28", fc=BG_PAPER, ec=MOSS, lw=0.9),
    )
    ax.set_title("C) Precipitación (+5..+7 d)")
    ax.set_xlabel("% peso de ECMWF AIFS (IA)")
    ax.set_ylabel("MAE (mm/día) — menor es mejor")
    ax.grid(True)
    ax.legend(loc="upper right")

    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.93])
    path = out_dir / "fig2_variable_weight_curves.png"
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def make_fig3_deepmind_vs_aifs(report: Dict, out_dir: Path) -> Path:
    gc = report["level1_meteorology_graphcast_paired_2025"]
    models = [
        ("best_match\n(NWP ant.)", "best_match", TERRA),
        ("ECMWF IFS\n(NWP físico)", "ecmwf_ifs025", SLATE),
        ("DeepMind\nGraphCast*", "gfs_graphcast025", PLUM),
        ("ECMWF AIFS\n(IA 24/7)", "ecmwf_aifs025_single", OCHRE),
        ("Ensemble 3 vías\n(NWP+AIFS+GC)", "ensemble_3way_nwp_aifs_graphcast", MOSS),
    ]
    labels = [m[0] for m in models]
    colors = [m[2] for m in models]
    x = np.arange(len(models))

    t_mae = [gc[m[1]]["pooled_5_to_7d"]["temp_mean_mae_c"] for m in models]
    p_mae = [gc[m[1]]["pooled_5_to_7d"]["precip_mae_mm"] for m in models]
    r_f1 = [gc[m[1]]["pooled_5_to_7d"]["rain_event_ge3mm"]["f1"] for m in models]
    f_f1 = [gc[m[1]]["pooled_5_to_7d"]["frost_lt0c"]["f1"] for m in models]

    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.6), dpi=180)
    fig.suptitle(
        "Figura 3 · Cara a cara: Google DeepMind GraphCast vs. ECMWF AIFS vs. NWP (Otoño 2025 pareado · N = 220)",
        fontsize=12.0, fontweight="bold", y=0.98,
    )

    # Panel A: Errors (lower is better)
    ax = axes[0]
    w = 0.36
    b1 = ax.bar(x - w / 2, t_mae, width=w, color=SLATE, alpha=0.9, label="Temp. MAE (°C)")
    b2 = ax.bar(x + w / 2, p_mae, width=w, color=OCHRE, alpha=0.9, label="Lluvia MAE (mm/día)")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.06, f"{h:.2f}", ha="center", va="bottom", fontsize=8.0, fontweight="bold")
    ax.set_title("A) Errores meteorológicos — menor es mejor")
    ax.set_xticks(x, labels)
    ax.set_ylabel("Error absoluto medio (MAE)")
    ax.set_ylim(0, 3.85)
    ax.grid(True, axis="y")
    ax.legend(loc="upper right")

    # Panel B: Detection F1 (higher is better)
    ax = axes[1]
    b3 = ax.bar(x - w / 2, r_f1, width=w, color=MOSS, alpha=0.9, label="Lluvia ≥ 3 mm (F1)")
    b4 = ax.bar(x + w / 2, f_f1, width=w, color=PLUM, alpha=0.9, label="Heladas ≤ 0 °C (F1)")
    for bars in (b3, b4):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.015, f"{h:.2f}", ha="center", va="bottom", fontsize=8.0, fontweight="bold")
    ax.set_title("B) Detección de eventos críticos — mayor es mejor")
    ax.set_xticks(x, labels)
    ax.set_ylabel("F1-Score (0 a 1)")
    ax.set_ylim(0, 0.96)
    ax.grid(True, axis="y")
    ax.legend(loc="lower right")

    fig.text(
        0.5, 0.015,
        "*Nota operativa: NOAA detuvo el feed en vivo de gfs_graphcast025 en Open-Meteo en 2026 (0/14 días live). ECMWF AIFS mantiene 100 % de disponibilidad operativa.",
        ha="center", fontsize=8.3, style="italic", color=INK_MUTED,
    )
    fig.tight_layout(rect=[0.0, 0.05, 1.0, 0.93])
    path = out_dir / "fig3_deepmind_vs_aifs_2025.png"
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def make_fig4_boletaculo_impact(report: Dict, out_dir: Path) -> Path:
    eco = report["level2_boletaculo_ecological_full_2seasons"]
    items = [
        ("best_match\n(anterior)", "best_match", TERRA),
        ("ECMWF IFS\n(NWP físico)", "ecmwf_ifs025", SLATE),
        ("ECMWF AIFS\n(IA pura)", "ecmwf_aifs025_single", OCHRE),
        ("Híbrido\n50% / 50%", "hybrid_w50_aifs_ifs", SAGE_LIGHT),
        ("Producción\n40%T / 75%P", "hybrid_var_t40_p75_aifs_ifs", MOSS),
    ]
    labels = [it[0] for it in items]
    colors = [it[2] for it in items]
    x = np.arange(len(items))

    p95 = [eco[it[1]]["p95_sector_mae_pts"] for it in items]
    ha = [eco[it[1]]["optimal_ha_mae"] for it in items]
    pk_fp = [eco[it[1]]["strong_bloom_p95_ge65"]["fp"] for it in items]
    pk_fn = [eco[it[1]]["strong_bloom_p95_ge65"]["fn"] for it in items]
    pk_f1 = [eco[it[1]]["strong_bloom_p95_ge65"]["f1"] for it in items]

    fig, axes = plt.subplots(1, 3, figsize=(13.8, 4.6), dpi=180)
    fig.suptitle(
        "Figura 4 · Impacto ecológico real dentro de Boletáculo® (+7 días sobre rásteres de 4 provincias · N = 600)",
        fontsize=12.2, fontweight="bold", y=0.98,
    )

    # Panel A: P95 sector MAE
    ax = axes[0]
    bars = ax.bar(x, p95, color=colors, width=0.62, edgecolor="#3A3A3A", linewidth=0.5)
    for bar, v in zip(bars, p95):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.16, f"{v:.2f} pts", ha="center", fontsize=8.3, fontweight="bold")
    ax.set_title("A) Error en mejores sectores (P95 MAE)")
    ax.set_ylabel("Puntos porcentuales — menor es mejor")
    ax.set_xticks(x, labels, fontsize=8.1)
    ax.set_ylim(0, 11.4)
    ax.grid(True, axis="y")

    # Panel B: Optimal harvestable ha MAE
    ax = axes[1]
    bars = ax.bar(x, ha, color=colors, width=0.62, edgecolor="#3A3A3A", linewidth=0.5)
    for bar, v in zip(bars, ha):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 30, f"{v:,.0f} ha".replace(",", "."), ha="center", fontsize=8.2, fontweight="bold")
    ax.set_title("B) Error en superficie óptima (≥ 55 %)")
    ax.set_ylabel("Hectáreas MAE — menor es mejor")
    ax.set_xticks(x, labels, fontsize=8.1)
    ax.set_ylim(0, 1960)
    ax.grid(True, axis="y")

    # Panel C: Strong Peak Bloom errors (FP = viajes en balde, FN = floradas perdidas) + F1 overlay
    ax = axes[2]
    w = 0.36
    b_fp = ax.bar(x - w / 2, pk_fp, width=w, color=TERRA, alpha=0.92, label="Falsas alarmas (viajes en balde)")
    b_fn = ax.bar(x + w / 2, pk_fn, width=w, color=SLATE, alpha=0.92, label="Picos reales perdidos (FN)")
    for bars in (b_fp, b_fn):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.6, f"{int(h)}", ha="center", fontsize=8.2, fontweight="bold")
    ax.set_title("C) Fallos en pico fuerte (P95 ≥ 65 %) y F1")
    ax.set_ylabel("N.º de días erróneos (de 600)")
    ax.set_xticks(x, labels, fontsize=8.1)
    ax.set_ylim(0, 37)
    ax.grid(True, axis="y")

    ax2 = ax.twinx()
    ax2.plot(x, pk_f1, color=MOSS, marker="D", linewidth=2.2, markersize=6, label="Peak F1-Score")
    for xi, fi in zip(x, pk_f1):
        dy_f1 = -0.028 if xi == 0 else 0.017
        ax2.text(
            xi, fi + dy_f1, f"F1={fi:.3f}", ha="center", fontsize=7.6, fontweight="bold", color=MOSS,
            bbox=dict(boxstyle="round,pad=0.16", fc=BG_PAPER, ec=MOSS, lw=0.6, alpha=0.92),
        )
    ax2.set_ylabel("Peak F1-Score", color=MOSS)
    ax2.set_ylim(0.72, 0.99)
    ax2.spines["right"].set_color(MOSS)

    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=7.6)

    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.93])
    path = out_dir / "fig4_boletaculo_ecological_impact.png"
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def make_fig5_provincial_breakdown(report: Dict, out_dir: Path) -> Path:
    bz = report["level2_boletaculo_ecological_by_zone"]
    zones = [
        ("guadarrama_lozoya", "Madrid\n(Lozoya)"),
        ("soria_urbion", "Soria\n(Urbión)"),
        ("segovia_montes", "Segovia\n(Valsaín)"),
        ("avila_gredos", "Ávila\n(Gredos)"),
    ]
    z_labels = [z[1] for z in zones]
    x = np.arange(len(zones))
    w = 0.26

    configs = [
        ("best_match", "best_match (anterior)", TERRA),
        ("hybrid_w50_aifs_ifs", "50/50 AIFS+IFS", SAGE_LIGHT),
        ("hybrid_var_t40_p75_aifs_ifs", "40%T / 75%P (producción)", MOSS),
    ]

    fig, axes = plt.subplots(1, 3, figsize=(13.6, 4.5), dpi=180)
    fig.suptitle(
        "Figura 5 · Consistencia geográfica: mejora en las 4 provincias (Boletáculo® +7 días · 150 ventanas/provincia)",
        fontsize=12.0, fontweight="bold", y=0.98,
    )

    metrics = [
        ("A) Mejores sectores P95 MAE (menor mejor)", lambda d: d["p95_sector_mae_pts"], "Puntos porcentuales", (0, 14.5), "{:.1f}"),
        ("B) Alerta de florada F1 (mayor mejor)", lambda d: d["florada_alert_ge25ha_p95_55"]["f1"], "F1-Score", (0.65, 0.96), "{:.3f}"),
        ("C) Pico fuerte ≥ 65 % F1 (mayor mejor)", lambda d: d["strong_bloom_p95_ge65"]["f1"], "F1-Score", (0.60, 1.03), "{:.3f}"),
    ]

    for ax, (title, fn, ylabel, ylim, fmt) in zip(axes, metrics):
        for i, (ckey, clabel, col) in enumerate(configs):
            vals = [fn(bz[zk][ckey]) for zk, _ in zones]
            offset = (i - 1) * w
            bars = ax.bar(x + offset, vals, width=w, color=col, label=clabel, edgecolor="#3A3A3A", linewidth=0.4)
            if ckey in ("best_match", "hybrid_var_t40_p75_aifs_ifs"):
                for bar, v in zip(bars, vals):
                    ax.text(
                        bar.get_x() + bar.get_width() / 2,
                        v + (ylim[1] - ylim[0]) * 0.015,
                        fmt.format(v),
                        ha="center", va="bottom", fontsize=7.6, fontweight="bold", color=col,
                    )
        ax.set_title(title, fontsize=10.5)
        ax.set_ylabel(ylabel)
        ax.set_xticks(x, z_labels)
        ax.set_ylim(*ylim)
        ax.grid(True, axis="y")

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.01))
    fig.tight_layout(rect=[0.0, 0.08, 1.0, 0.93])
    path = out_dir / "fig5_provincial_lozo_breakdown.png"
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Boletaria AI+NWP hindcast report figures.")
    parser.add_argument("--extra-copy-dir", type=str, default="", help="Optional second directory to copy PNGs into.")
    args = parser.parse_args()

    _apply_style()
    report = json.loads(st.OUTPUT_PATH.read_text(encoding="utf-8"))
    zones_cfg = st.load_zones_config()
    extra = _compute_sweep_and_lead_var(zones_cfg)

    out_dir = PROJECT_ROOT / "docs" / "figures"
    out_dir.mkdir(parents=True, exist_ok=True)

    paths: List[Path] = [
        make_fig1_lead_evolution(report, extra, out_dir),
        make_fig2_weight_curves(extra, out_dir),
        make_fig3_deepmind_vs_aifs(report, out_dir),
        make_fig4_boletaculo_impact(report, out_dir),
        make_fig5_provincial_breakdown(report, out_dir),
    ]

    if args.extra_copy_dir:
        copy_dir = Path(args.extra_copy_dir)
        copy_dir.mkdir(parents=True, exist_ok=True)
        for p in paths:
            shutil.copy2(p, copy_dir / p.name)

    for p in paths:
        print(f"[OK] {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
