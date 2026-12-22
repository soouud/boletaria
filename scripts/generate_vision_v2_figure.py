#!/usr/bin/env python3
"""Generate publication-grade 4-panel benchmark figure for Boletáculo Vision v2 (n=10,997)."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import LinearSegmentedColormap

PROJECT_ROOT = Path(__file__).resolve().parents[1]
V1_REPORT = PROJECT_ROOT / "data" / "validation" / "boletaculo_vision_v1_report.json"
V2_REPORT = PROJECT_ROOT / "data" / "validation" / "boletaculo_vision_v2_report.json"
OUT_PNG = PROJECT_ROOT / "docs" / "figures" / "fig7_boletaculo_vision_v2_benchmark.png"

# Boletaria editorial palette
BG = "#FAF9F5"
CARD = "#FFFFFF"
BORDER = "#E2DDD0"
TEXT = "#191918"
MUTED = "#6F6B63"
GRAY_BAR = "#C5BFB2"
BLUE = "#3C6E8F"
MOSS = "#3B5B46"
MOSS_DARK = "#24402E"
ACCENT = "#C96442"
CRIMSON = "#B44332"
BROWN = "#5C3A21"

SHORT_NAMES = {
    "boletus_edulis": "B. edulis",
    "boletus_pinophilus": "B. pinophilus",
    "boletus_aereus": "B. aereus",
    "boletus_reticulatus": "B. reticulatus",
    "rubroboletus_satanas": "R. satanas*",
    "caloboletus_calopus": "C. calopus*",
    "tylopilus_felleus": "T. felleus*",
    "neoboletus_erythropus": "N. erythropus",
    "suillellus_luridus": "S. luridus*",
    "imleria_badia": "I. badia",
    "otra_especie_no_boletus": "No Boletus",
}


def main() -> None:
    v1 = json.loads(V1_REPORT.read_text(encoding="utf-8"))
    v2 = json.loads(V2_REPORT.read_text(encoding="utf-8"))

    zs = v2["baseline_zero_shot_test"]
    m1 = v1["boletaculo_vision_v1_test"]
    m2 = v2["boletaculo_vision_v1_test"]
    sweep = v2["safety_gate_sweep"]

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.edgecolor": BORDER,
        "axes.linewidth": 0.9,
        "xtick.color": MUTED,
        "ytick.color": TEXT,
    })

    fig = plt.figure(figsize=(17.0, 11.8), dpi=220, facecolor=BG)
    gs = fig.add_gridspec(
        2, 2,
        left=0.075, right=0.972, top=0.878, bottom=0.085,
        wspace=0.24, hspace=0.33,
        height_ratios=[1.02, 1.04],
    )

    # Header title & subtitle
    fig.text(
        0.055, 0.955,
        "Boletáculo Vision v2 — Auditoría comparativa sobre 10.997 imágenes curadas",
        fontsize=17, fontweight="bold", color=TEXT,
    )
    fig.text(
        0.055, 0.927,
        "ConvNeXt-Base FungiTastic + IberianAdapterHead (penalización asimétrica 5×, Temperature Scaling, MC Dropout)  ·  "
        "Test ciego n = 1.640  ·  Retención FungiTastic (2.829 clases): 100,0 % (olvido 0,0 %)",
        fontsize=10.2, color=MUTED,
    )

    # =========================================================================
    # PANEL A: Global headline comparison (Zero-Shot vs Vision v1 vs Vision v2)
    # =========================================================================
    ax_a = fig.add_subplot(gs[0, 0])
    ax_a.set_facecolor(CARD)

    def _noble4_f1(m: dict) -> float:
        return float(np.mean([c["f1_pct"] for c in m["per_class"][:4]]))

    metrics_labels = [
        "Top-1\nGlobal",
        "Macro-F1\n(11 clases)",
        "Media F1\n4 Boletus nobles",
        "Boletus edulis\n(F1)",
        "Rechazo\nR. satanas*",
    ]
    # Zero-shot satanas rejection from v1 zero-shot / v2 zero-shot confusion
    zs_cm = np.array(zs["confusion_matrix"])
    edible_idx = [0, 1, 2, 3, 9]
    zs_sat_rej = (1.0 - zs_cm[4, edible_idx].sum() / max(1, zs_cm[4].sum())) * 100.0
    v1_cm = np.array(m1["confusion_matrix"])
    v1_sat_rej = (1.0 - v1_cm[4, edible_idx].sum() / max(1, v1_cm[4].sum())) * 100.0
    v2_cm = np.array(m2["confusion_matrix"])
    v2_sat_rej = (1.0 - v2_cm[4, edible_idx].sum() / max(1, v2_cm[4].sum())) * 100.0

    vals_zs = [zs["top1_acc_pct"], zs["macro_f1_pct"], _noble4_f1(zs), zs["per_class"][0]["f1_pct"], zs_sat_rej]
    vals_v1 = [m1["top1_acc_pct"], m1["macro_f1_pct"], _noble4_f1(m1), m1["per_class"][0]["f1_pct"], v1_sat_rej]
    vals_v2 = [m2["top1_acc_pct"], m2["macro_f1_pct"], _noble4_f1(m2), m2["per_class"][0]["f1_pct"], v2_sat_rej]

    x = np.arange(len(metrics_labels))
    w = 0.255
    b0 = ax_a.bar(x - w, vals_zs, width=w, color=GRAY_BAR, label="Zero-Shot Base (FungiTastic)", edgecolor="none", zorder=3)
    b1 = ax_a.bar(x, vals_v1, width=w, color=BLUE, alpha=0.82, label="Vision v1 (n = 3.950 · test 586)", edgecolor="none", zorder=3)
    b2 = ax_a.bar(x + w, vals_v2, width=w, color=MOSS, label="Vision v2 (n = 10.997 · test 1.640)", edgecolor="none", zorder=3)

    for b_idx, (bars, col, fw) in enumerate([(b0, MUTED, "normal"), (b1, BLUE, "bold"), (b2, MOSS_DARK, "bold")]):
        for i_bar, bar in enumerate(bars):
            h = bar.get_height()
            y_off = 3.8 if (i_bar == 4 and b_idx == 1) else 1.4
            ax_a.text(
                bar.get_x() + bar.get_width() / 2, h + y_off,
                f"{h:.1f}%", ha="center", va="bottom", fontsize=7.2, color=col, fontweight=fw,
            )

    # Highlight dynamic jump on Boletus edulis
    edulis_gain = vals_v2[3] - vals_v1[3]
    ax_a.annotate(
        f"+{edulis_gain:.1f} pts".replace(".", ","),
        xy=(3 + w, vals_v2[3] + 6.5), xytext=(3 + w, vals_v2[3] + 17.5),
        ha="center", fontsize=8.4, fontweight="bold", color="#FFFFFF",
        bbox=dict(boxstyle="round,pad=0.28", fc=ACCENT, ec="none"),
        arrowprops=dict(arrowstyle="->", color=ACCENT, lw=1.3),
        zorder=5,
    )

    ax_a.set_title("A. Evolución global: Zero-Shot vs. Vision v1 vs. Vision v2", loc="left", fontsize=11.5, fontweight="bold", color=TEXT, pad=26)
    ax_a.set_ylabel("Puntuación (%)", fontsize=9.5, fontweight="bold", color=TEXT)
    ax_a.set_xlabel("Indicador principal en test ciego", fontsize=9.2, fontweight="bold", color=TEXT, labelpad=6)
    ax_a.set_xticks(x)
    ax_a.set_xticklabels(metrics_labels, fontsize=8.5, color=TEXT)
    ax_a.set_ylim(0, 114)
    ax_a.grid(axis="y", linestyle="--", linewidth=0.6, color="#EAE5DA", zorder=0)
    ax_a.spines["top"].set_visible(False)
    ax_a.spines["right"].set_visible(False)
    ax_a.legend(
        loc="upper center", bbox_to_anchor=(0.5, 1.075), ncol=3,
        frameon=False, fontsize=7.6, handlelength=1.2, columnspacing=0.9,
    )

    # =========================================================================
    # PANEL B: Per-class F1 breakdown across all 11 species
    # =========================================================================
    ax_b = fig.add_subplot(gs[0, 1])
    ax_b.set_facecolor(CARD)

    slugs = [c["slug"] for c in m2["per_class"]]
    labels_b = [SHORT_NAMES[s] for s in slugs]
    f1_zs = [c["f1_pct"] for c in zs["per_class"]]
    f1_v1 = [c["f1_pct"] for c in m1["per_class"]]
    f1_v2 = [c["f1_pct"] for c in m2["per_class"]]
    is_dang = [bool(c["is_dangerous"]) for c in m2["per_class"]]

    y = np.arange(len(slugs))[::-1]
    h_bar = 0.27

    ax_b.barh(y + h_bar, f1_zs, height=h_bar, color=GRAY_BAR, label="Zero-Shot Base", zorder=3)
    ax_b.barh(y, f1_v1, height=h_bar, color=BLUE, alpha=0.72, label="Vision v1 (n = 586)", zorder=3)
    colors_v2 = [CRIMSON if d else MOSS for d in is_dang]
    ax_b.barh(y - h_bar, f1_v2, height=h_bar, color=colors_v2, label="Vision v2 (n = 1.640)", zorder=3)

    for yi, v_new, v_old, d in zip(y, f1_v2, f1_v1, is_dang):
        diff = v_new - v_old
        sign = "+" if diff >= 0 else "−"
        diff_txt = f"{v_new:.1f}% ({sign}{abs(diff):.1f})"
        txt_col = CRIMSON if d else (MOSS_DARK if diff >= 0 else MUTED)
        ax_b.text(v_new + 1.0, yi - h_bar, diff_txt, va="center", ha="left", fontsize=7.6, fontweight="bold", color=txt_col)

    ax_b.set_title("B. F1 por especie en las 11 clases ibéricas (* = tóxica / amarga)", loc="left", fontsize=11.5, fontweight="bold", color=TEXT, pad=26)
    ax_b.set_xlabel("F1-Score por especie (%)", fontsize=9.5, fontweight="bold", color=TEXT)
    ax_b.set_ylabel("Especie objetivo", fontsize=9.2, fontweight="bold", color=TEXT)
    ax_b.set_yticks(y)
    ax_b.set_yticklabels(labels_b, fontsize=8.6, color=TEXT)
    ax_b.set_xlim(0, 122)
    ax_b.grid(axis="x", linestyle="--", linewidth=0.6, color="#EAE5DA", zorder=0)
    ax_b.spines["top"].set_visible(False)
    ax_b.spines["right"].set_visible(False)

    leg_b = [
        mpatches.Patch(color=GRAY_BAR, label="Zero-Shot"),
        mpatches.Patch(color=BLUE, alpha=0.72, label="Vision v1"),
        mpatches.Patch(color=MOSS, label="Vision v2 (comest./otros)"),
        mpatches.Patch(color=CRIMSON, label="Vision v2 (tóx./amarga*)"),
    ]
    ax_b.legend(
        handles=leg_b, loc="upper center", bbox_to_anchor=(0.48, 1.075), ncol=4,
        frameon=False, fontsize=7.5, handlelength=1.1, columnspacing=0.85,
    )

    # =========================================================================
    # PANEL C: Normalized Confusion Matrix (%) on Blind Test n=1,640
    # =========================================================================
    ax_c = fig.add_subplot(gs[1, 0])
    ax_c.set_facecolor(CARD)

    cm_pct = v2_cm.astype(np.float64) / np.maximum(v2_cm.sum(axis=1, keepdims=True), 1.0) * 100.0
    cmap_bol = LinearSegmentedColormap.from_list("boletaria_moss", ["#FAF9F5", "#DCE8DF", "#6D977C", "#2A4D38"])
    im = ax_c.imshow(cm_pct, cmap=cmap_bol, vmin=0, vmax=100, aspect="auto")

    short_tick = [SHORT_NAMES[s] for s in slugs]
    ax_c.set_xticks(np.arange(len(slugs)))
    ax_c.set_yticks(np.arange(len(slugs)))
    ax_c.set_xticklabels(short_tick, rotation=38, ha="right", fontsize=8.0, color=TEXT)
    ax_c.set_yticklabels(short_tick, fontsize=8.0, color=TEXT)

    for r_i in range(len(slugs)):
        for c_i in range(len(slugs)):
            val = cm_pct[r_i, c_i]
            cnt = v2_cm[r_i, c_i]
            if cnt == 0:
                continue
            is_diag = r_i == c_i
            is_danger_err = (r_i in (4, 5, 6, 8)) and (c_i in (0, 1, 2, 3, 9))
            txt_c = "#FFFFFF" if val >= 55 else (CRIMSON if is_danger_err else TEXT)
            fw = "bold" if (is_diag or is_danger_err) else "normal"
            lbl = f"{val:.0f}%" if is_diag else f"{cnt}"
            ax_c.text(c_i, r_i, lbl, ha="center", va="center", fontsize=7.5 if is_diag else 7.1, color=txt_c, fontweight=fw)

    # Highlight critical Toxic/Bitter -> Noble Boletus zone (place label cleanly inside empty lower-middle area)
    rect_warn = mpatches.Rectangle((-0.5, 3.5), 4.0, 3.0, fill=False, edgecolor=CRIMSON, linewidth=1.6, linestyle="--", zorder=5)
    ax_c.add_patch(rect_warn)
    ax_c.text(
        1.5, 5.05, "Zona crítica:\ntóxica / amarga → noble",
        ha="center", va="center", fontsize=7.1, fontweight="bold", color=CRIMSON,
        bbox=dict(boxstyle="round,pad=0.18", fc="#FAF9F5", ec="none", alpha=0.88),
        zorder=6,
    )

    cbar = fig.colorbar(im, ax=ax_c, fraction=0.036, pad=0.02)
    cbar.set_label("Recall fila (%)", fontsize=8.5, color=MUTED)
    cbar.ax.tick_params(labelsize=7.8)

    ax_c.set_title("C. Matriz de confusión Vision v2 (n = 1.640 · diag. %, fuera = conteo)", loc="left", fontsize=11.3, fontweight="bold", color=TEXT, pad=12)
    ax_c.set_xlabel("Especie predicha", fontsize=9.3, fontweight="semibold", color=TEXT, labelpad=4)
    ax_c.set_ylabel("Especie real (Ground Truth)", fontsize=9.3, fontweight="semibold", color=TEXT)

    # =========================================================================
    # PANEL D: Safety Gate Trade-off Curve (tau) + Mediterranean B. aereus Ablation
    # =========================================================================
    gs_d = gs[1, 1].subgridspec(2, 1, height_ratios=[1.85, 1.0], hspace=0.46)
    ax_d1 = fig.add_subplot(gs_d[0, 0])
    ax_d1.set_facecolor(CARD)

    taus = ["Bruto\n(sin τ)"] + [f"τ={r['tau_danger']:.2f}" for r in sweep]
    rej_vals = [m2["toxic_rejection_pct"]] + [r["test_toxic_rejection_pct"] for r in sweep]
    top1_vals = [m2["top1_acc_pct"]] + [r["test_top1_pct"] for r in sweep]
    xd = np.arange(len(taus))

    ax_d1_r = ax_d1.twinx()
    l1 = ax_d1.plot(xd, rej_vals, color=CRIMSON, marker="o", linewidth=2.3, markersize=6, label="Rechazo tóxicas/amargas (%)", zorder=4)
    l2 = ax_d1_r.plot(xd, top1_vals, color=MOSS, marker="s", linewidth=2.1, linestyle="--", markersize=5.5, label="Top-1 Global (%)", zorder=4)

    # Highlight sweet spot tau=0.25 (idx=2) and strict tau=0.15 (idx=4)
    ax_d1.axvspan(1.7, 2.3, color="#F4F7F3", alpha=0.95, zorder=1)
    ax_d1.annotate(
        f"Punto dulce τ=0,25\n{rej_vals[2]:.1f}% rej · {top1_vals[2]:.1f}% Top-1".replace(".", ","),
        xy=(2, rej_vals[2]), xytext=(2.85, 97.30),
        fontsize=7.5, fontweight="bold", color=MOSS_DARK,
        bbox=dict(boxstyle="round,pad=0.26", fc="#F4F7F3", ec=MOSS, lw=0.9),
        arrowprops=dict(arrowstyle="->", color=MOSS, lw=1.1),
        zorder=6,
    )
    ax_d1.annotate(
        f"Estricto τ=0,15\n{rej_vals[4]:.1f}% rej ({sweep[3]['test_false_edible']} FE)".replace(".", ","),
        xy=(4, rej_vals[4]), xytext=(5.55, 98.78),
        fontsize=7.5, fontweight="bold", color=CRIMSON,
        bbox=dict(boxstyle="round,pad=0.25", fc="#FDF3F1", ec=CRIMSON, lw=0.9),
        arrowprops=dict(arrowstyle="->", color=CRIMSON, lw=1.1),
        zorder=6,
    )

    ax_d1.set_title("D1. Curva de Puerta de Seguridad post-hoc (τ) en test ciego", loc="left", fontsize=11.0, fontweight="bold", color=TEXT, pad=8)
    ax_d1.set_ylabel("Rechazo peligrosas (%)", fontsize=8.8, fontweight="semibold", color=CRIMSON)
    ax_d1_r.set_ylabel("Top-1 Global (%)", fontsize=8.8, fontweight="semibold", color=MOSS_DARK)
    ax_d1.set_xlabel("Umbral post-hoc de veto hacia clase peligrosa (τ)", fontsize=8.8, fontweight="semibold", color=TEXT, labelpad=4)
    ax_d1.set_xticks(xd)
    ax_d1.set_xticklabels(taus, fontsize=7.8, color=TEXT)
    ax_d1.set_ylim(96.8, 100.15)
    ax_d1_r.set_ylim(74.0, 88.5)
    ax_d1.tick_params(axis="y", colors=CRIMSON, labelsize=8.0)
    ax_d1_r.tick_params(axis="y", colors=MOSS_DARK, labelsize=8.0)
    ax_d1.grid(axis="y", linestyle="--", linewidth=0.6, color="#EAE5DA", zorder=0)
    ax_d1.spines["top"].set_visible(False)
    ax_d1_r.spines["top"].set_visible(False)

    lines = l1 + l2
    ax_d1.legend(lines, [l.get_label() for l in lines], loc="lower left", frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=7.6)

    # Bottom sub-panel D2: Controlled geographic ablation on Mediterranean B. aereus (n=113)
    ax_d2 = fig.add_subplot(gs_d[1, 0])
    ax_d2.set_facecolor(CARD)

    ab_labels = [
        "Sin diversidad global\n(562 train + peso 1,20×)",
        "Dataset completo\n(701 train · Vision v2)",
    ]
    ab_vals = [76.1, 85.0]
    ab_cols = [GRAY_BAR, MOSS]
    y_ab = np.arange(len(ab_labels))
    bars_ab = ax_d2.barh(y_ab, ab_vals, height=0.52, color=ab_cols, zorder=3)
    for bar, v, col in zip(bars_ab, ab_vals, [MUTED, MOSS_DARK]):
        ax_d2.text(v + 1.0, bar.get_y() + bar.get_height() / 2, f"{v:.1f}%", va="center", ha="left", fontsize=9.0, fontweight="bold", color=col)
    ax_d2.text(
        103.5, 1.0, "+8,9 pts", va="center", ha="center", fontsize=8.3, fontweight="bold", color="#FFFFFF",
        bbox=dict(boxstyle="round,pad=0.25", fc=MOSS, ec="none"),
    )

    ax_d2.set_title("D2. Ablación en B. aereus mediterráneo (mismo test n = 113)", loc="left", fontsize=10.5, fontweight="bold", color=TEXT, pad=6)
    ax_d2.set_xlabel("Recall en B. aereus ibérico/mediterráneo (%)", fontsize=8.8, fontweight="bold", color=TEXT)
    ax_d2.set_yticks(y_ab)
    ax_d2.set_yticklabels(ab_labels, fontsize=8.2, color=TEXT)
    ax_d2.set_xlim(0, 114)
    ax_d2.grid(axis="x", linestyle="--", linewidth=0.6, color="#EAE5DA", zorder=0)
    ax_d2.spines["top"].set_visible(False)
    ax_d2.spines["right"].set_visible(False)

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PNG, dpi=220, facecolor=BG)
    plt.close(fig)

    art_dir = Path("/Users/bcamposo/.gemini/antigravity/brain/5ea408a5-c514-4ff8-9aca-71c1caef0f0c/figures")
    art_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUT_PNG, art_dir / OUT_PNG.name)
    print("SAVED:", OUT_PNG, "and", art_dir / OUT_PNG.name)


if __name__ == "__main__":
    main()
