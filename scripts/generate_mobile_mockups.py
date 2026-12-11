#!/usr/bin/env python3
"""Generate a high-resolution 3-screen mobile app showcase composite for Boletaria.

Screens depicted:
  1. Mapa IA 3D + Afluencia + GPS Privado (real IGN MDT05 terrain & suitability heatmap)
  2. Recolector+ con contexto del terreno + llamada a FungiTastic CV (embedded real macro photo)
  3. Licencia Municipal en 1 Clic (QR offline) + Marketplace Trazable B2B/B2C

Outputs:
  - web/images/mockups/boletaria_app_renders.png
"""

from pathlib import Path
import sys
import warnings
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource, LinearSegmentedColormap
from matplotlib.offsetbox import AnnotationBbox, OffsetImage
from matplotlib.patches import Circle, Ellipse, FancyBboxPatch, Rectangle
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from boletus_madrid.config import DATA_DIR, PROJECT_ROOT, load_species_profiles
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.model.suitability import compute_static_habitat

BG = "#FAF9F5"
WARM = "#F3EFE5"
CARD = "#FFFFFF"
BORDER = "#DDD6C7"
INK = "#191918"
SOFT = "#3B3934"
MUTED = "#746F65"
TERRACOTTA = "#C96442"
MOSS = "#3B5B46"
OCEAN = "#3C6E8F"
OCHRE = "#C48A34"
BOLETUS_BROWN = "#5C3A21"

DARK_BG = "#0F172A"
DARK_CARD = "#1E293B"
DARK_BORDER = "#334155"
EMERALD = "#10B981"
SKY = "#38BDF8"
AMBER = "#F59E0B"

SERIF = "Iowan Old Style"
SERIF_BI = "Georgia"
SANS = "Helvetica Neue"
SANS_B = "Avenir Next"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": [SANS, SANS_B, "Arial"],
    "pdf.fonttype": 42,
})


def _rbox(ax, x, y, w, h, fc, ec="none", lw=0.8, r=0.015, zorder=3, alpha=1.0):
    p = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.0,rounding_size={r}",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zorder, alpha=alpha,
    )
    ax.add_patch(p)
    return p


def _draw_small_wordmark(fig, ax, x, y_base, fontsize=11.5, color=INK):
    """Draw compact Boletaria wordmark with lifted #5C3A21 dot above italic i."""
    t1 = ax.text(x, y_base, "Boletar", fontfamily=SERIF, fontsize=fontsize, color=color, va="baseline", ha="left", zorder=10)
    fig.canvas.draw()
    ren = fig.canvas.get_renderer()
    bb1 = t1.get_window_extent(ren).transformed(ax.transData.inverted())
    ti = ax.text(bb1.x1, y_base, "\u0131", fontfamily=SERIF_BI, fontsize=fontsize, fontweight="bold", fontstyle="italic", color=color, alpha=0.0, va="baseline", ha="left")
    ax.text(bb1.x1, y_base, "\u0131a", fontfamily=SERIF_BI, fontsize=fontsize, fontweight="bold", fontstyle="italic", color=color, va="baseline", ha="left", zorder=10)
    fig.canvas.draw()
    bbi = ti.get_window_extent(ren).transformed(ax.transData.inverted())
    ti.remove()

    fig_w, fig_h = fig.get_size_inches()
    aspect = (fig_w / 1.0) / (fig_h / 1.0)
    w_i = bbi.x1 - bbi.x0
    dot_rx = w_i * 0.21
    dot_ry = dot_rx * aspect
    ax.add_patch(Ellipse(
        (bbi.x0 + w_i * 0.85, bbi.y1 + dot_ry * 1.18),
        width=2.0 * dot_rx, height=2.0 * dot_ry,
        facecolor=BOLETUS_BROWN, edgecolor="none", zorder=12,
    ))


def _draw_phone_shell(fig, ax, x0, y0, w, h, screen_fc, step_tag, title):
    # Outer bezel & subtle shadow
    _rbox(ax, x0 + 0.004, y0 - 0.006, w, h, "#D6D0C4", "none", r=0.028, zorder=1, alpha=0.55)
    _rbox(ax, x0, y0, w, h, "#1E1D1B", "#3A3733", lw=1.2, r=0.028, zorder=2)
    pad_x, pad_y = 0.010, 0.015
    sx, sy, sw, sh = x0 + pad_x, y0 + pad_y, w - 2 * pad_x, h - 2 * pad_y
    _rbox(ax, sx, sy, sw, sh, screen_fc, "#2D2B27", lw=0.6, r=0.021, zorder=3)
    # Dynamic island pill + status bar
    _rbox(ax, sx + sw * 0.34, sy + sh - 0.026, sw * 0.32, 0.015, "#0B0B0C", "none", r=0.007, zorder=8)
    ax.text(sx + 0.014, sy + sh - 0.018, "9:41", fontsize=6.4, fontweight="bold", fontfamily=SANS_B,
            color="#E2E8F0" if screen_fc == DARK_BG else INK, va="center", zorder=8)
    ax.text(sx + sw - 0.014, sy + sh - 0.018, "5G  92%", fontsize=5.8, fontfamily=SANS,
            color="#94A3B8" if screen_fc == DARK_BG else MUTED, ha="right", va="center", zorder=8)

    # Bottom caption outside phone
    ax.text(x0 + w * 0.5, y0 - 0.022, step_tag, fontsize=7.0, fontweight="bold", fontfamily=SANS_B, color=TERRACOTTA, ha="center", va="top")
    ax.text(x0 + w * 0.5, y0 - 0.044, title, fontsize=9.3, fontweight="bold", fontfamily=SERIF_BI, color=INK, ha="center", va="top")
    return sx, sy, sw, sh


def main():
    out_path = PROJECT_ROOT / "web" / "images" / "mockups" / "boletaria_app_renders.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    field_photo_path = out_path.parent / "boletus_field_photo.png"

    loz_grid, loz_layers = load_raster_stack(DATA_DIR / "zones" / "guadarrama_lozoya")
    profiles = load_species_profiles()
    st_res = compute_static_habitat(loz_layers, profiles["edulis"], season_solar_key="solar_mid_autumn")

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        fig = plt.figure(figsize=(15.0, 7.6), dpi=300, facecolor=BG)
        ax = fig.add_axes([0, 0, 1, 1], facecolor=BG)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")

        # Top editorial banner
        ax.text(0.032, 0.962, "CONCEPTO DE PRODUCTO MÓVIL  ·  BOLETARIA APP (iOS / ANDROID)",
                fontfamily=SANS_B, fontsize=8.0, fontweight="bold", color=TERRACOTTA, va="top")
        ax.text(0.032, 0.935, "Experiencia integrada de campo: Relieve 3D, Recolector+ (IA + Visión Computacional) y Licencia + Marketplace",
                fontfamily=SERIF_BI, fontsize=13.5, fontweight="bold", color=INK, va="top")
        ax.plot([0.032, 0.968], [0.898, 0.898], color=BORDER, lw=0.8)

        pw, ph = 0.276, 0.790
        y0 = 0.088
        xs = [0.048, 0.362, 0.676]

        # ---------------------------------------------------------------------
        # PHONE 1: MAPA IA 3D + AFLUENCIA + GPS PRIVADO
        # ---------------------------------------------------------------------
        sx, sy, sw, sh = _draw_phone_shell(
            fig, ax, xs[0], y0, pw, ph, DARK_BG,
            "PANTALLA 01 · VISOR EN CAMPO", "Mapa IA 3D, Afluencia y Setal Privado",
        )
        # Top app bar inside Phone 1 (light editorial brand pill matching web top bar)
        _rbox(ax, sx + 0.010, sy + sh - 0.072, 0.098, 0.036, BG, BORDER, lw=0.6, r=0.010, zorder=7)
        _draw_small_wordmark(fig, ax, sx + 0.020, sy + sh - 0.060, fontsize=11.0, color=INK)
        _rbox(ax, sx + sw - 0.086, sy + sh - 0.064, 0.072, 0.024, "#1E293B", EMERALD, lw=0.7, r=0.008, zorder=7)
        ax.text(sx + sw - 0.050, sy + sh - 0.052, "B. edulis", fontsize=6.1, fontweight="bold", fontfamily=SANS_B, color="#6EE7B7", ha="center", va="center", zorder=8)

        # Embedded real IGN MDT05 + suitability map subplot inside Phone 1
        map_x, map_y, map_w, map_h = sx + 0.012, sy + 0.295, sw - 0.024, 0.380
        ax_m = fig.add_axes([map_x, map_y, map_w, map_h], zorder=5)
        dem = loz_layers["dem"][70:230, 80:250]
        hab = st_res["static_habitat"][70:230, 80:250]
        ls = LightSource(azdeg=315, altdeg=40)
        hill = ls.shade(dem, cmap=plt.get_cmap("terrain"), blend_mode="soft", vert_exag=1.8, dx=50, dy=50)
        ax_m.imshow(hill, origin="upper")
        cmap_h = LinearSegmentedColormap.from_list("hab", ["#00000000", "#f59e0b88", "#10b981dd"], N=64)
        ax_m.imshow(np.ma.masked_where(hab < 0.22, hab), cmap=cmap_h, origin="upper", vmin=0.2, vmax=0.95)
        # Private user pins & current GPS dot
        ax_m.scatter([78, 92], [86, 74], s=36, color=EMERALD, edgecolors="#FFFFFF", linewidths=1.0, zorder=6)
        ax_m.scatter([104], [62], s=48, color=SKY, edgecolors="#FFFFFF", linewidths=1.3, zorder=7)
        ax_m.text(109, 60, "Tú (GPS)", fontsize=5.8, fontweight="bold", color="#FFFFFF",
                  bbox=dict(facecolor="#0F172A", edgecolor=SKY, boxstyle="round,pad=0.22", lw=0.7), zorder=8)
        ax_m.text(78, 97, "Mi setal privado", fontsize=5.3, fontweight="bold", color="#A7F3D0", ha="center",
                  bbox=dict(facecolor="#064E3B", edgecolor="none", boxstyle="round,pad=0.18", alpha=0.88), zorder=8)
        ax_m.set_xticks([])
        ax_m.set_yticks([])
        for sp_n in ax_m.spines.values():
            sp_n.set_edgecolor("#334155")
            sp_n.set_linewidth(0.8)

        # Floating telemetry strip inside Phone 1 below map
        _rbox(ax, sx + 0.012, sy + 0.175, sw - 0.024, 0.106, DARK_CARD, DARK_BORDER, lw=0.8, r=0.012, zorder=6)
        ax.text(sx + 0.024, sy + 0.264, "LADERA SELECCIONADA · EPSG:25830 (50 m)", fontsize=5.8, fontweight="bold", fontfamily=SANS_B, color=SKY, zorder=7)
        ax.text(sx + 0.024, sy + 0.242, "Potencial IA: 82 %", fontsize=10.0, fontweight="bold", fontfamily=SANS_B, color=EMERALD, zorder=7)
        ax.text(sx + sw - 0.024, sy + 0.242, "Choque T: 91%", fontsize=7.0, fontweight="bold", fontfamily=SANS_B, color="#A7F3D0", ha="right", zorder=7)
        ax.text(sx + 0.024, sy + 0.214, "1.540 m · Pinar silvestre · TWI 8,4 · T suelo 12,8 °C", fontsize=6.0, fontfamily=SANS, color="#CBD5E1", zorder=7)
        ax.text(sx + 0.024, sy + 0.191, "Afluencia humana: Baja (2,4 km parking · factor 0,93x)", fontsize=6.0, fontweight="bold", fontfamily=SANS, color="#FDE68A", zorder=7)

        # Action row & permit badge in Phone 1
        _rbox(ax, sx + 0.012, sy + 0.095, (sw - 0.032) * 0.5, 0.066, "#065F46", EMERALD, lw=0.7, r=0.010, zorder=6)
        ax.text(sx + 0.012 + (sw - 0.032) * 0.25, sy + 0.128, "+ Guardar setal\nen mi IA privada", fontsize=6.0, fontweight="bold", fontfamily=SANS_B, color="#ECFDF5", ha="center", va="center", zorder=7)
        _rbox(ax, sx + 0.020 + (sw - 0.032) * 0.5, sy + 0.095, (sw - 0.032) * 0.5, 0.066, DARK_CARD, AMBER, lw=0.7, r=0.010, zorder=6)
        ax.text(sx + 0.020 + (sw - 0.032) * 0.75, sy + 0.128, "Coto Rascafría\nPermiso QR hoy", fontsize=6.0, fontweight="bold", fontfamily=SANS_B, color="#FDE68A", ha="center", va="center", zorder=7)

        # Bottom nav pills
        _rbox(ax, sx + 0.012, sy + 0.022, sw - 0.024, 0.055, "#0B1220", DARK_BORDER, lw=0.6, r=0.012, zorder=6)
        for idx_n, (nlbl, active_n) in enumerate([("Mapa 3D", True), ("Recolector+", False), ("Permisos", False), ("Mercado", False)]):
            nx = sx + 0.016 + idx_n * ((sw - 0.032) / 4.0) + ((sw - 0.032) / 8.0)
            ax.text(nx, sy + 0.049, nlbl, fontsize=5.8, fontweight="bold" if active_n else "normal",
                    fontfamily=SANS_B if active_n else SANS, color=EMERALD if active_n else "#94A3B8", ha="center", va="center", zorder=7)

        # ---------------------------------------------------------------------
        # PHONE 2: RECOLECTOR+ MULTIMODAL + LLAMADA A FUNGITASTIC CV
        # ---------------------------------------------------------------------
        sx2, sy2, sw2, sh2 = _draw_phone_shell(
            fig, ax, xs[1], y0, pw, ph, BG,
            "PANTALLA 02 · AGENTE PROPIO DE CAMPO", "Recolector+: Contexto 3D + FungiTastic CV",
        )
        # Header bar inside Phone 2
        _rbox(ax, sx2 + 0.010, sy2 + sh2 - 0.074, sw2 - 0.020, 0.040, WARM, BORDER, lw=0.6, r=0.010, zorder=5)
        ax.text(sx2 + 0.022, sy2 + sh2 - 0.047, "Recolector+ · Agente IA", fontsize=8.0, fontweight="bold", fontfamily=SERIF_BI, color=INK, zorder=6)
        ax.text(sx2 + 0.022, sy2 + sh2 - 0.065, "GPS 40,86°N · 1.540 m · Pinar silvestre · Tiempo real", fontsize=5.6, fontfamily=SANS, color=MOSS, zorder=6)

        # User chat bubble with real field mushroom photo
        _rbox(ax, sx2 + 0.044, sy2 + 0.456, sw2 - 0.056, 0.228, WARM, BORDER, lw=0.7, r=0.012, zorder=5)
        if field_photo_path.exists():
            im_p = Image.open(field_photo_path).convert("RGB")
            im_p.thumbnail((360, 360))
            arr_p = np.asarray(im_p)
            imagebox = OffsetImage(arr_p, zoom=0.205)
            ab = AnnotationBbox(imagebox, (sx2 + 0.098, sy2 + 0.606), frameon=True,
                                bboxprops=dict(edgecolor=BORDER, linewidth=0.8, boxstyle="round,pad=0.12"))
            ab.set_zorder(6)
            ax.add_artist(ab)
        ax.text(sx2 + 0.150, sy2 + 0.654, "Foto de campo\n10:42 · GPS OK", fontsize=5.8, fontfamily=SANS, color=MUTED, va="top", zorder=7)
        ax.text(sx2 + 0.056, sy2 + 0.506, "¿Es comestible? ¿Por qué esta ladera\nmarca 82 % y qué zona me recomiendas?",
                fontsize=6.3, fontweight="bold", fontfamily=SANS_B, color=INK, va="top", zorder=7)

        # Tool-call pill: FungiTastic CV + Contexto 3D + Integridad
        _rbox(ax, sx2 + 0.012, sy2 + 0.410, sw2 - 0.024, 0.036, "#EEF2F6", OCEAN, lw=0.6, r=0.009, zorder=5)
        ax.text(sx2 + 0.022, sy2 + 0.428, "Recolector+ -> FungiTastic CV + Relieve 3D + AEMET + Afluencia",
                fontsize=5.2, fontweight="bold", fontfamily=SANS_B, color=OCEAN, va="center", zorder=6)

        # Structured CV + Data Integrity Card returned inside assistant message
        _rbox(ax, sx2 + 0.012, sy2 + 0.095, sw2 - 0.024, 0.305, CARD, BORDER, lw=0.75, r=0.012, zorder=5)
        _rbox(ax, sx2 + 0.022, sy2 + 0.328, sw2 - 0.044, 0.060, "#EDF5EF", MOSS, lw=0.6, r=0.008, zorder=6)
        ax.text(sx2 + 0.030, sy2 + 0.372, "DIAGNÓSTICO VISUAL + VERIFICACIÓN", fontsize=5.3, fontweight="bold", fontfamily=SANS_B, color=MOSS, zorder=7)
        ax.text(sx2 + 0.030, sy2 + 0.352, "Boletus edulis (94,2 %) · Pie reticulado blanco", fontsize=6.6, fontweight="bold", fontfamily=SANS_B, color=INK, zorder=7)
        ax.text(sx2 + 0.030, sy2 + 0.335, "Tóxicas (R. satanas): 0,1 %  |  Corrupción datos: 2,4 % (OK)", fontsize=5.5, fontfamily=SANS, color=MOSS, zorder=7)

        llm_txt = (
            "1. Por qué marca 82 % aquí:\n"
            "Tu pinar (FCC 68 %, pH 5,0) acumuló 26 mm hace 13 días\n"
            "en estaciones AEMET y el suelo marca 12,8 °C sin heladas.\n\n"
            "2. Siguiente movimiento óptimo (baja afluencia):\n"
            "Desplázate 180 m al N-NE por la franja 1.480–1.600 m;\n"
            "evita pistas cerca del parking (alta presión hoy)."
        )
        ax.text(sx2 + 0.022, sy2 + 0.312, llm_txt, fontsize=6.0, fontfamily=SANS, color=SOFT, va="top", linespacing=1.34, zorder=7)

        # CTA buttons inside Phone 2
        _rbox(ax, sx2 + 0.022, sy2 + 0.106, sw2 - 0.044, 0.036, INK, "none", r=0.009, zorder=6)
        ax.text(sx2 + sw2 * 0.5, sy2 + 0.124, "Registrar hallazgo en mi modelo IA privado", fontsize=6.1, fontweight="bold", fontfamily=SANS_B, color=BG, ha="center", va="center", zorder=7)

        # Input bar at bottom of Phone 2
        _rbox(ax, sx2 + 0.012, sy2 + 0.024, sw2 - 0.024, 0.056, WARM, BORDER, lw=0.6, r=0.014, zorder=6)
        ax.text(sx2 + 0.026, sy2 + 0.052, "Pregunta sobre esta ladera o sube otra foto...", fontsize=5.9, fontfamily=SANS, color=MUTED, va="center", zorder=7)

        # ---------------------------------------------------------------------
        # PHONE 3: LICENCIA EN 1 CLIC + MARKETPLACE TRAZABLE
        # ---------------------------------------------------------------------
        sx3, sy3, sw3, sh3 = _draw_phone_shell(
            fig, ax, xs[2], y0, pw, ph, BG,
            "PANTALLA 03 · VALOR LEGAL Y B2B", "Licencia Municipal QR y Marketplace",
        )
        _rbox(ax, sx3 + 0.010, sy3 + sh3 - 0.074, sw3 - 0.020, 0.040, WARM, BORDER, lw=0.6, r=0.010, zorder=5)
        ax.text(sx3 + 0.022, sy3 + sh3 - 0.047, "Licencias y Marketplace", fontsize=8.0, fontweight="bold", fontfamily=SERIF_BI, color=INK, zorder=6)
        ax.text(sx3 + 0.022, sy3 + sh3 - 0.065, "Trazabilidad sanitaria, cotos activos y demanda B2B", fontsize=5.6, fontfamily=SANS, color=TERRACOTTA, zorder=6)

        # Top Permit Card with Crisp QR Matrix
        _rbox(ax, sx3 + 0.012, sy3 + 0.438, sw3 - 0.024, 0.246, CARD, MOSS, lw=0.9, r=0.012, zorder=5)
        _rbox(ax, sx3 + 0.022, sy3 + 0.638, 0.088, 0.026, "#EDF5EF", MOSS, lw=0.5, r=0.006, zorder=6)
        ax.text(sx3 + 0.066, sy3 + 0.651, "LICENCIA ACTIVA", fontsize=5.3, fontweight="bold", fontfamily=SANS_B, color=MOSS, ha="center", va="center", zorder=7)
        ax.text(sx3 + 0.022, sy3 + 0.614, "Coto Rascafría · Pinar Alto", fontsize=7.6, fontweight="bold", fontfamily=SERIF_BI, color=INK, zorder=6)
        ax.text(sx3 + 0.022, sy3 + 0.592, "Titular verificado · Cupo 10 kg/día", fontsize=5.9, fontfamily=SANS, color=SOFT, zorder=6)
        ax.text(sx3 + 0.022, sy3 + 0.566, "Geovalla: FUERA DE PARQUE NAC.", fontsize=5.6, fontweight="bold", fontfamily=SANS_B, color=MOSS, zorder=6)
        ax.text(sx3 + 0.022, sy3 + 0.542, "Sanción evitada: multa 100–3.000 EUR\nAcceso offline sin cobertura en monte", fontsize=5.5, fontfamily=SANS, color=MUTED, va="top", linespacing=1.3, zorder=6)

        # Procedural clean square QR matrix on right of Permit card
        qr_w = 0.052
        qr_h = qr_w * (15.0 / 7.6)
        qr_x, qr_y = sx3 + sw3 - 0.074, sy3 + 0.556
        _rbox(ax, qr_x - 0.004, qr_y - 0.006, qr_w + 0.008, qr_h + 0.012, "#FFFFFF", BORDER, lw=0.6, r=0.004, zorder=6)
        rng_qr = np.random.default_rng(19)
        mat = rng_qr.integers(0, 2, size=(9, 9))
        mat[:3, :3] = 1
        mat[-3:, :3] = 1
        mat[:3, -3:] = 1
        cell_w = qr_w / 9.0
        cell_h = qr_h / 9.0
        for rr in range(9):
            for cc in range(9):
                if mat[rr, cc]:
                    ax.add_patch(Rectangle((qr_x + cc * cell_w, qr_y + (8 - rr) * cell_h), cell_w * 0.90, cell_h * 0.90, facecolor=INK, edgecolor="none", zorder=7))

        _rbox(ax, sx3 + 0.022, sy3 + 0.452, sw3 - 0.044, 0.036, WARM, BORDER, lw=0.6, r=0.008, zorder=6)
        ax.text(sx3 + sw3 * 0.5, sy3 + 0.470, "Renovar permiso en 1 clic (5,00 EUR · Pago Apple Pay)", fontsize=5.7, fontweight="bold", fontfamily=SANS_B, color=INK, ha="center", va="center", zorder=7)

        # Bottom Marketplace B2B/B2C Demand Card
        _rbox(ax, sx3 + 0.012, sy3 + 0.095, sw3 - 0.024, 0.326, CARD, TERRACOTTA, lw=0.8, r=0.012, zorder=5)
        ax.text(sx3 + 0.022, sy3 + 0.398, "DEMANDA ACTIVA · MARKETPLACE TRAZABLE", fontsize=5.6, fontweight="bold", fontfamily=SANS_B, color=TERRACOTTA, zorder=6)
        ax.text(sx3 + 0.022, sy3 + 0.372, "3 restaurantes buscan B. edulis hoy", fontsize=7.6, fontweight="bold", fontfamily=SERIF_BI, color=INK, zorder=6)

        offers = [
            ("Asador Sierra Norte · B2B", "Pedido 8 kg · 32 EUR/kg · Recogida < 18h", OCEAN),
            ("Rest. Monte & Brasa · B2B", "Pedido 5 kg · 34 EUR/kg · Calibre extra", MOSS),
            ("Compra particular · B2C", "Caja 1,5 kg · 29 EUR/kg · Envío refrigerado", TERRACOTTA),
        ]
        oy = sy3 + 0.354
        for o_title, o_sub, o_col in offers:
            _rbox(ax, sx3 + 0.022, oy - 0.042, sw3 - 0.044, 0.045, WARM, BORDER, lw=0.5, r=0.007, zorder=6)
            ax.add_patch(Rectangle((sx3 + 0.022, oy - 0.042), 0.004, 0.045, facecolor=o_col, edgecolor="none", zorder=7))
            ax.text(sx3 + 0.033, oy - 0.012, o_title, fontsize=6.0, fontweight="bold", fontfamily=SANS_B, color=INK, zorder=7)
            ax.text(sx3 + 0.033, oy - 0.029, o_sub, fontsize=5.3, fontfamily=SANS, color=SOFT, zorder=7)
            oy -= 0.052

        ax.text(sx3 + 0.022, sy3 + 0.188, "Pasaporte incluido: Licencia Rascafría + Verificación CV\nLiquidación directa por escrow · Comisión plataforma 9 %", fontsize=5.3, fontfamily=SANS, color=MUTED, va="top", linespacing=1.28, zorder=6)
        _rbox(ax, sx3 + 0.022, sy3 + 0.104, sw3 - 0.044, 0.036, TERRACOTTA, "none", r=0.009, zorder=6)
        ax.text(sx3 + sw3 * 0.5, sy3 + 0.122, "Publicar lote verificado con pasaporte GPS", fontsize=6.0, fontweight="bold", fontfamily=SANS_B, color=BG, ha="center", va="center", zorder=7)

        # Bottom summary strip in Phone 3
        _rbox(ax, sx3 + 0.012, sy3 + 0.024, sw3 - 0.024, 0.056, WARM, BORDER, lw=0.6, r=0.012, zorder=6)
        ax.text(sx3 + sw3 * 0.5, sy3 + 0.052, "Saldo temporada: 412,50 EUR · 100 % trazable", fontsize=6.0, fontweight="bold", fontfamily=SANS_B, color=MOSS, ha="center", va="center", zorder=7)

        fig.savefig(str(out_path), dpi=300, facecolor=BG)
        plt.close(fig)

        glyph_warns = [str(w.message) for w in caught if "Glyph" in str(w.message) or "missing" in str(w.message).lower()]
        if glyph_warns:
            for gw in glyph_warns:
                print(f"GLYPH WARNING: {gw}", file=sys.stderr)
            raise SystemExit(f"Found {len(glyph_warns)} glyph warnings!")
        print(f"Saved {out_path} ({out_path.stat().st_size // 1024} KB), 0 glyph warnings.")


if __name__ == "__main__":
    main()
