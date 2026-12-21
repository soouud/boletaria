#!/usr/bin/env python3
"""Generate Figure 6: Retrospective +1..+7 d Audit vs. 8 Real Physical AEMET Stations."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
AUDIT_JSON = PROJECT_ROOT / "data" / "validation" / "aemet_retrospective_audit.json"
OUT_FIG = PROJECT_ROOT / "docs" / "figures" / "fig6_aemet_8stations_audit.png"

PALETTE = {
    "bg": "#FAF8F2",
    "panel": "#FFFFFF",
    "grid": "#E5DFD2",
    "ink": "#2D2B26",
    "muted": "#6B675E",
    "bm": "#94A3B8",
    "ifs": "#2563EB",
    "aifs": "#D97706",
    "ens": "#2F5D46",
    "accent": "#C96442",
}


def main() -> None:
    rep = json.loads(AUDIT_JSON.read_text(encoding="utf-8"))
    leads = rep["leads"]
    lead_keys = [f"+{k}d" for k in leads]

    fig = plt.figure(figsize=(15.2, 9.4), dpi=180, facecolor=PALETTE["bg"])
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.08], hspace=0.35, wspace=0.34, left=0.06, right=0.97, top=0.89, bottom=0.09)

    ax_t = fig.add_subplot(gs[0, 0])
    ax_p = fig.add_subplot(gs[0, 1])
    ax_f1 = fig.add_subplot(gs[1, 0])
    ax_oro = fig.add_subplot(gs[1, 1])

    for ax in (ax_t, ax_p, ax_f1, ax_oro):
        ax.set_facecolor(PALETTE["panel"])
        ax.grid(True, linestyle="--", linewidth=0.7, color=PALETTE["grid"], alpha=0.9)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#C6BFA9")
        ax.spines["bottom"].set_color("#C6BFA9")
        ax.tick_params(colors=PALETTE["ink"], labelsize=9.5)

    model_specs = [
        ("best_match", "Legacy best_match", PALETTE["bm"], "--", "o"),
        ("ecmwf_ifs025", "ECMWF IFS (NWP)", PALETTE["ifs"], "-.", "s"),
        ("ecmwf_aifs025_single", "ECMWF AIFS (IA)", PALETTE["aifs"], ":", "^"),
        ("boletaria_ensemble", "Boletaria Ensemble", PALETTE["ens"], "-", "D"),
    ]

    # Panel A: T_mean MAE (+1..+7 d) vs physical AEMET stations
    for mkey, lbl, col, ls, mk in model_specs:
        ys = [rep["by_lead"][lk][mkey]["temp_mean"]["mae"] for lk in lead_keys]
        lw = 2.7 if mkey == "boletaria_ensemble" else 1.8
        ax_t.plot(leads, ys, label=lbl, color=col, linestyle=ls, marker=mk, linewidth=lw, markersize=5.5)
    ax_t.axvspan(4.75, 7.25, color=PALETTE["ens"], alpha=0.07)
    ax_t.set_title("A. Error térmico diario (T_media MAE) frente a 8 estaciones AEMET", fontsize=11, fontweight="bold", color=PALETTE["ink"], pad=9)
    ax_t.set_xlabel("Horizonte de previsión (días)", fontsize=9.5, color=PALETTE["muted"])
    ax_t.set_ylabel("MAE (°C · menor es mejor)", fontsize=9.5, color=PALETTE["muted"])
    ax_t.set_xticks(leads)
    ax_t.set_xticklabels(lead_keys)
    ax_t.legend(frameon=True, facecolor=PALETTE["bg"], edgecolor="#D8D2C2", fontsize=8.5, loc="upper left")

    # Panel B: Daily Precip MAE (+1..+7 d) vs physical AEMET rain gauges
    for mkey, lbl, col, ls, mk in model_specs:
        ys = [rep["by_lead"][lk][mkey]["precip_mm"]["mae"] for lk in lead_keys]
        lw = 2.7 if mkey == "boletaria_ensemble" else 1.8
        ax_p.plot(leads, ys, label=lbl, color=col, linestyle=ls, marker=mk, linewidth=lw, markersize=5.5)
    ax_p.axvspan(4.75, 7.25, color=PALETTE["ens"], alpha=0.07)
    ax_p.set_title("B. Error diario de lluvia (MAE mm/d) frente a pluviómetros AEMET", fontsize=11, fontweight="bold", color=PALETTE["ink"], pad=9)
    ax_p.set_xlabel("Horizonte de previsión (días)", fontsize=9.5, color=PALETTE["muted"])
    ax_p.set_ylabel("MAE (mm/día · menor es mejor)", fontsize=9.5, color=PALETTE["muted"])
    ax_p.set_xticks(leads)
    ax_p.set_xticklabels(lead_keys)

    # Panel C: Medium-range (+5..+7 d) Frost F1 (T_min <= 0 C) & Rain F1 (>= 3 mm)
    med = rep["summary_medium_5_7d"]
    m_keys = ["best_match", "ecmwf_ifs025", "ecmwf_aifs025_single", "boletaria_ensemble"]
    m_labels = ["Legacy\nbest_match", "ECMWF\nIFS", "ECMWF\nAIFS (IA)", "Boletaria\nEnsemble"]
    frost_f1 = [med[k]["frost_le0c"]["f1"] or 0.0 for k in m_keys]
    rain_f1 = [med[k]["rain_ge3mm"]["f1"] or 0.0 for k in m_keys]
    x = np.arange(len(m_keys))
    w = 0.34
    b1 = ax_f1.bar(x - w / 2, frost_f1, width=w, label="Helada nocturna (T_min ≤ 0 °C)", color="#0284C7", alpha=0.86)
    b2 = ax_f1.bar(x + w / 2, rain_f1, width=w, label="Lluvia efectiva (≥ 3 mm/día)", color=PALETTE["ens"], alpha=0.9)
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax_f1.text(bar.get_x() + bar.get_width() / 2, h + 0.015, f"{h:.3f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=PALETTE["ink"])
    ax_f1.set_ylim(0, min(1.0, max(max(frost_f1), max(rain_f1)) + 0.16))
    ax_f1.set_xticks(x)
    ax_f1.set_xticklabels(m_labels, fontsize=9)
    ax_f1.set_ylabel("F1-Score (+5..+7 d · mayor es mejor)", fontsize=9.5, color=PALETTE["muted"])
    ax_f1.set_title("C. Detección de eventos críticos (+5..+7 d) contra AEMET real", fontsize=11, fontweight="bold", color=PALETTE["ink"], pad=9)
    ax_f1.legend(frameon=True, facecolor=PALETTE["bg"], edgecolor="#D8D2C2", fontsize=8.5, loc="upper left")

    # Panel D: Per-station Orographic Rain Ratio (AEMET / Ensemble Forecast) on +1..+7 d
    z_items = []
    for zid, zdata in rep["by_zone_all_1_7d"].items():
        meta = zdata["meta"]
        ens = zdata["models"]["boletaria_ensemble"]
        ratio = ens.get("orographic_rain_ratio")
        tmin_bias = ens["temp_min"].get("bias")
        if ratio is not None:
            z_items.append((meta["name"], meta["idema"], ratio, tmin_bias or 0.0))
    z_items.sort(key=lambda t: t[2])
    y_pos = np.arange(len(z_items))
    ratios = [z[2] for z in z_items]
    bar_cols = [PALETTE["ens"] if r >= 1.05 else (PALETTE["accent"] if r <= 0.90 else "#64748B") for r in ratios]
    ax_oro.barh(y_pos, ratios, color=bar_cols, alpha=0.88, height=0.62)
    ax_oro.axvline(1.0, color=PALETTE["ink"], linestyle="--", linewidth=1.2)
    for idx, (zname, idema, r, tb) in enumerate(z_items):
        ax_oro.text(r + 0.03, idx, f"{r:.2f}×  (ΔT_min {tb:+.1f}°C)", va="center", ha="left", fontsize=8.3, color=PALETTE["ink"], fontweight="bold")
    ax_oro.set_yticks(y_pos)
    ax_oro.set_yticklabels([f"{z[0]} ({z[1]})" for z in z_items], fontsize=8.6)
    ax_oro.set_xlim(0, max(ratios) + 0.72)
    ax_oro.set_xlabel("Cociente lluvia real AEMET / previsión (1,00 = sin sesgo orográfico)", fontsize=9.2, color=PALETTE["muted"])
    ax_oro.set_title("D. Factor orográfico real y sesgo de T_min por estación AEMET", fontsize=11, fontweight="bold", color=PALETTE["ink"], pad=9)

    n_med = med["boletaria_ensemble"]["n"]
    fig.suptitle(
        f"Auditoría Retrospectiva (+1..+7 d) contra 8 Estaciones Físicas AEMET · Otoño 2025 + Nov–Dic 2026 (n = {n_med:,} pares +5..+7 d)".replace(",", "."),
        fontsize=13,
        fontweight="bold",
        color=PALETTE["ink"],
        y=0.96,
    )

    OUT_FIG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_FIG, dpi=180)
    plt.close(fig)
    print(f"Figure saved -> {OUT_FIG}")


if __name__ == "__main__":
    main()
