#!/usr/bin/env python3
"""Generate the two editorial scientific PDF papers for Boletaria / Boletáculo® using PdfPages.

SUPERSEDED (January 2027): the site now offers a single dossier, written by
`scripts/generate_dossier.py`. Several claims in these two papers turned out to be wrong
(see docs/knowledge/CAMBIOS_Y_MOTIVOS.md, 1.29). Do not publish them in web/docs again.

Author: Boletaria research group · 2026
Outputs:
  1. web/docs/boletaria_paper_short.pdf (13 pages — didactic visual dossier, zero equations, open timeline)
  2. web/docs/boletaria_paper_long.pdf  (26 pages — full scientific & mathematical paper with rich section intros)

Optional visual QA previews at 150 DPI:
  --preview-dir <dir> creates <dir>/paper_short_qa/page_*.png and <dir>/paper_long_qa/page_*.png
"""

import argparse
import json
from pathlib import Path
import re
import sys
import warnings
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LightSource, LinearSegmentedColormap
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.ft2font import FT2Font
from matplotlib.patches import Circle, Ellipse, FancyBboxPatch, PathPatch, Rectangle
from matplotlib.path import Path as MplPath

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from boletus_madrid.config import DATA_DIR, PROJECT_ROOT
from boletus_madrid.geo.io import load_raster_stack

# =============================================================================
# Brand Palette & Typography (Boletaria Editorial Monograph)
# =============================================================================
AUTHOR_OFFICIAL = "Boletaria research group"
YEAR_OFFICIAL = "2026"
SHORT_TOTAL_PAGES = 13
LONG_TOTAL_PAGES = 26
ACTIVE_EDITION = "public"

# Ordered sanitization rules for public edition (strips exact primary sources,
# proprietary model/architecture names, and calibrated internal constants).
_PUBLIC_TEXT_RULES: List[Tuple[re.Pattern, str]] = [
    # Pre-composed phrase rules to prevent redundant wording & bloated lines in public edition
    (re.compile(r"Satélite\s+Sentinel-2", re.I), "Satélite multiespectral"),
    (re.compile(r"estaciones\s+AEMET", re.I), "estaciones oficiales de montaña"),
    (re.compile(r"red\s+AEMET", re.I), "red oficial de montaña"),
    (re.compile(r"Aprendizaje\s+federado\s+DP-FedAvg", re.I), "Aprendizaje federado privado"),
    (re.compile(r"Canal\s+federado\s+DP-FedAvg", re.I), "Canal federado privado"),
    (re.compile(r"Federado\s+DP-FedAvg", re.I), "Federado privado"),
    (re.compile(r"SQLite\s+privad[oa]", re.I), "Almacenamiento privado"),
    (re.compile(r"Station\s+heads\s+0,05°\s*\+\s*IMERG", re.I), "Cabezales 0,05° + satélite"),
    (re.compile(r"AEMET\s*\+\s*SAIH\s*\+\s*SIAR", re.I), "estaciones y redes oficiales"),
    (re.compile(r"AEMET\s+y\s+SAIH", re.I), "estaciones y redes oficiales"),
    (re.compile(r"cabeceras\s+hidrográficas\s+SAIH", re.I), "cabeceras hidrográficas oficiales"),
    (re.compile(r"estaciones\s+agroclimáticas\s+SIAR", re.I), "estaciones agroclimáticas oficiales"),
    (re.compile(r"SatWeave\s*/\s*IMERG", re.I), "asimilación satelital"),
    (re.compile(r"parcelas\s+Cesefor\s*/\s*Micocyl", re.I), "parcelas micológicas de referencia"),
    (re.compile(r"Cesefor\s*/\s*Micocyl", re.I), "parcelas micológicas de referencia"),
    (re.compile(r"Cobertura\s+copas\s+FCC", re.I), "Cobertura de copas"),
    (re.compile(r"Humedad\s+topográfica\s*\(\s*TWI\s*\)", re.I), "Humedad topográfica"),
    (re.compile(r"Lluvia\s+acumulada\s*\(\s*API-?25\s*\)", re.I), "Lluvia acumulada"),
    (re.compile(r"Fusión\s+AEMET\s*\+\s*ERA5", re.I), "Fusión oficial + reanálisis"),
    (re.compile(r"σ\s*=\s*180\s*m", re.I), "σ local"),
    (re.compile(r"citas\s+GBIF(?:\s+España)?", re.I), "citas científicas verificadas"),
    (re.compile(r"MDT0[25]\s+IGN|IGN\s+MDT0[25]\s*/\s*MDT0[25]|IGN\s+MDT0[25]\s+y\s+MDT0[25]|IGN\s+MDT0[25]", re.I), "relieve oficial de alta resolución"),
    (re.compile(r"MFE25/GESFOR\s+IDECyL|IDECyL\s*/\s*MITECO\s+MFE25[-–—]GESFOR|IDEM\s+MFE25-IFN4|IDEM\s+MFE25|MITECO\s+MFE25|MFE25-IFN4|MFE25[-–—]GESFOR", re.I), "cartografía forestal oficial"),
    (re.compile(r"The\s+ERA5\s+global\s+reanalysis", re.I), "Global climate reanalysis"),
    (re.compile(r"Google\s+DeepMind\s+WeatherNext\s*3", re.I), "modelos probabilísticos avanzados"),
    (re.compile(r"DeepMind\s+WeatherNext\s*3", re.I), "modelos probabilísticos avanzados"),
    (re.compile(r"WeatherNext\s*3", re.I), "previsión probabilística avanzada"),
    (re.compile(r"Google\s+DeepMind|DeepMind", re.I), "modelos atmosféricos avanzados"),
    (re.compile(r"Google\s+Earth\s+Engine|Earth\s+Engine", re.I), "plataforma satelital geoespacial"),
    (re.compile(r"AIFS\s*/\s*IFS|AIFS\s+y\s+IFS|ECMWF\s+AIFS\s+e?\s*IFS", re.I), "modelos atmosféricos numéricos y neuronales"),
    (re.compile(r"ecmwf_aifs025_single|ecmwf_ifs025|gfs_graphcast025|AIFS0?25|IFS0?25|\bAIFS\b|\bIFS\b|GraphCast|best_match|Previous\s+Runs", re.I), "modelos atmosféricos de referencia"),
    (re.compile(r"AEMET\s+OpenData", re.I), "redes meteorológicas oficiales"),
    (re.compile(r"AEMET[–—-]ERA5(?:-Land)?", re.I), "estaciones oficiales y reanálisis"),
    (re.compile(r"ERA5-Land|ECMWF\s+ERA5(?:-Land)?|ECMWF|ERA5", re.I), "reanálisis climático global"),
    (re.compile(r"\bAEMET\b", re.I), "estaciones oficiales"),
    (re.compile(r"Open-?Meteo", re.I), "modelos de previsión"),
    (re.compile(r"Redes\s+SAIH|SAIH\s*/\s*SIAR|SAIH\s+y\s+SIAR|\bSAIH\b", re.I), "redes hidrológicas oficiales"),
    (re.compile(r"Red\s+SIAR|\bSIAR\b", re.I), "redes agroclimáticas oficiales"),
    (re.compile(r"IGN/CNIG", re.I), "cartografía topográfica oficial"),
    (re.compile(r"MDT02/05|MDT05/MDT02|MDT05|MDT02", re.I), "relieve oficial"),
    (re.compile(r"\bIGN\b", re.I), "cartografía oficial"),
    (re.compile(r"IDEM/MITECO|IDECyL|GESFOR|MFE25|IFN4|\bIDEM\b|\bMITECO\b", re.I), "inventario forestal oficial"),
    (re.compile(r"PNOA-LiDAR\s*2024|PNOA-LiDAR|PNOA", re.I), "teledetección forestal 3D"),
    (re.compile(r"IGME-CSIC|IGME\s+MAGNA\s*50\.000|IGME|MAGNA", re.I), "cartografía litológica oficial"),
    (re.compile(r"Copernicus\s+Sentinel-2|Sentinel-2|Copernicus", re.I), "satélite multiespectral"),
    (re.compile(r"\bCesefor\b", re.I), "centros forestales de referencia"),
    (re.compile(r"GBIF\s+España|GBIF\s*/\s*iNaturalist(?:\s*/\s*Biodiversidad\s+Virtual)?|GBIF,\s*iNaturalist\s+y\s+BV|\bGBIF\b", re.I), "registros micológicos verificados"),
    (re.compile(r"iNaturalist\s+Research-Grade|iNaturalist\s+y\s+BV|iNaturalist|Biodiversidad\s+Virtual", re.I), "ciencia ciudadana verificada"),
    (re.compile(r"BVRA/convnext_base\.in1k_ft_fungitastic_224", re.I), "arquitectura visual base propietaria"),
    (re.compile(r"ConvNeXt-Base|ConvNeXt", re.I), "red convolucional profunda"),
    (re.compile(r"FungiTastic", re.I), "modelo visual base"),
    (re.compile(r"Atlas\s+of\s+Danish\s+Fungi", re.I), "atlas micológico nórdico"),
    (re.compile(r"IberianAdapterHead", re.I), "cabeza adaptadora ibérica"),
    (re.compile(r"\bhead-only\b", re.I), "adaptador ligero sobre red congelada"),
    (re.compile(r"\b1024-D\b", re.I), "vector visual profundo"),
    (re.compile(r"dual-l2sp|L2-SP", re.I), "adaptación anti-olvido"),
    (re.compile(r"DP-FedAvg|FedAvg", re.I), "federado privado"),
    (re.compile(r"OpenFold\s*/\s*Melloddy", re.I), "consorcios científicos federados"),
    (re.compile(r"\bOpenFold\b", re.I), "consorcios de biología estructural"),
    (re.compile(r"\bMELLODDY\b|\bMelloddy\b", re.I), "consorcios farmacéuticos federados"),
    (re.compile(r"SatWeave|IMERG/PARDIG|IMERG|PARDIG|station\s+heads", re.I), "asimilación atmosférica de alta resolución"),
    (re.compile(r"Tobler\s*\(1993\)|Tobler", re.I), "modelo de accesibilidad peatonal"),
    (re.compile(r"Quinn\s*\(1991\)|Quinn\s+TWI|Quinn", re.I), "hidrología topográfica"),
    (re.compile(r"\bSQLite\b", re.I), "almacenamiento privado aislado"),
    (re.compile(r"\bLiDAR\b", re.I), "teledetección 3D"),
    (re.compile(r"\bAPI-25\b|\bAPI25\b", re.I), "lluvia acumulada ponderada"),
    (re.compile(r"\bTWI\b", re.I), "humedad topográfica"),
    (re.compile(r"\bFCC\b", re.I), "cobertura de copas"),
    (re.compile(r"\bDGT\b", re.I), "tráfico de accesos"),
    (re.compile(r"rain_mult(?:_by_regime)?|tmin_offset_c?", re.I), "ajuste orográfico calibrado"),
    (re.compile(r"\b(?:3104Y|2462|3110C|3200|3338|2030|2005Y|2465|2444)\b"), "estación oficial"),
    (re.compile(r"\b12\.766\s*d(?:ías(?:-estación)?)?", re.I), "series históricas de 16 años"),
    (re.compile(r"(?<!\d\.)(?<!\d)180\s*m\b", re.I), "entorno local del rodal"),
    (re.compile(r"(?<!\d\.)(?<!\d)150\s*m\b", re.I), "ventana local"),
    (re.compile(r"\b4,5\s*km\b", re.I), "horizonte orográfico"),
    (re.compile(r"\b20\s*bytes(?:/ronda)?\b", re.I), "paquete anónimo compacto"),
    (re.compile(r"ε\s*=\s*8(?:,0|\.0)?|eps\s*=\s*8(?:,0|\.0)?", re.I), "privacidad certificada"),
    (re.compile(r"τ(?:_danger)?\s*=\s*0[,.]\d+", re.I), "umbral calibrado de seguridad"),
    (re.compile(r"T\s*=\s*0[,.]\d+", re.I), "temperatura calibrada"),
    (re.compile(r"penalización\s+asimétrica\s+5×|asimétrica\s+5×|5×\s+asimétrica", re.I), "penalización asimétrica de seguridad"),
    (re.compile(r"15\s*%?\s*[–-]\s*45\s*%"), "banda de revisión"),
    (re.compile(r"(?<![\d–-])(?<!\d\s)45\s*%"), "umbral de cuarentena"),
    (re.compile(r"dHash\s*\(Hamming\s*<=?\s*[46]\)|dHash", re.I), "deduplicación perceptual"),
    (re.compile(r"data/validation/\*\.json", re.I), "registros internos de validación"),
    (re.compile(r"Picek\s+et\s+al\.,?\s*2024", re.I), "literatura de visión micológica"),
]


def _sanitize_public_text(text: str) -> str:
    """Apply public-edition IP sanitization to any string."""
    if not text or ACTIVE_EDITION != "public":
        return text
    out = text
    for pat, repl in _PUBLIC_TEXT_RULES:
        out = pat.sub(repl, out)
    return out


def _sanitize_figure_for_public(fig) -> None:
    """Defense-in-depth pass over every Matplotlib Text artist on a figure in public edition."""
    if ACTIVE_EDITION != "public":
        return
    for txt in list(fig.texts):
        s = txt.get_text()
        if s:
            txt.set_text(_sanitize_public_text(s))
    for ax in fig.axes:
        if ax.get_title():
            ax.set_title(_sanitize_public_text(ax.get_title()))
        if ax.get_xlabel():
            ax.set_xlabel(_sanitize_public_text(ax.get_xlabel()))
        if ax.get_ylabel():
            ax.set_ylabel(_sanitize_public_text(ax.get_ylabel()))
        for txt in list(ax.texts):
            s = txt.get_text()
            if not s:
                continue
            if "$" in s and any(tok in s for tok in ("0.30", "0.34", "0.0065", "0.60", "180", "140", "0.65", "0.28", "0.14", "350", "0.45", "ConvNeXt", "Asym", "Tobler", "API", "FCC", "TWI", "AEMET", "ERA5", "0.015", "0.030", "k_wind", "T_inv", "AIFS", "IFS", "GraphCast", "0.8886")):
                txt.set_text("[Formulación matemática propietaria reservada — Anexo Técnico bajo NDA]")
                txt.set_fontsize(min(txt.get_fontsize(), 7.4))
                txt.set_color(MUTED)
            else:
                txt.set_text(_sanitize_public_text(s))
        leg = ax.get_legend()
        if leg is not None:
            for ltxt in leg.get_texts():
                s = ltxt.get_text()
                if s:
                    ltxt.set_text(_sanitize_public_text(s))
        # Sanitize categorical (non-numeric) tick labels without touching numeric formatters
        for get_labels, set_labels in (
            (ax.get_xticklabels, ax.set_xticklabels),
            (ax.get_yticklabels, ax.set_yticklabels),
        ):
            labels = get_labels()
            raw_strs = [t.get_text() for t in labels]
            if any(re.search(r"[A-Za-zÁÉÍÓÚáéíóú]", r) for r in raw_strs):
                changed = False
                new_strs = []
                for r in raw_strs:
                    nr = _sanitize_public_text(r)
                    if nr != r:
                        changed = True
                    new_strs.append(nr)
                if changed:
                    for t, nr in zip(labels, new_strs):
                        t.set_text(nr)

    # Final layout guard on the full-page axis: shrink any single-line sanitized table cell
    # or header that would collide with the next column on the same row or exceed right margin.
    if fig.axes:
        main_ax = fig.axes[0]
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        inv = main_ax.transData.inverted()
        items = []
        for t in main_ax.texts:
            s = (t.get_text() or "").strip()
            if not s or "\n" in s:
                continue
            bb = t.get_window_extent(renderer)
            if bb.width <= 0 or bb.height <= 0:
                continue
            (x0, y0), (x1, y1) = inv.transform([[bb.x0, bb.y0], [bb.x1, bb.y1]])
            items.append((t, x0, y0, x1, y1, 0.5 * (y0 + y1)))

        for i, (ta, ax0, ay0, ax1, ay1, aym) in enumerate(items):
            if ta.get_ha() != "left" or ta.get_fontsize() >= 18.0:
                continue
            # Find closest text to the right on the same horizontal row
            next_x0 = 0.930
            for j, (tb, bx0, by0, bx1, by1, bym) in enumerate(items):
                if i == j:
                    continue
                if abs(aym - bym) < 0.011 and bx0 > ax0 + 0.015:
                    if bx0 < next_x0:
                        next_x0 = bx0
            max_allowed_x1 = next_x0 - 0.008
            if ax1 > max_allowed_x1 and (ax1 - ax0) > 0.01:
                avail = max(0.02, max_allowed_x1 - ax0)
                cur_w = ax1 - ax0
                new_fs = max(4.4, ta.get_fontsize() * (avail / cur_w) * 0.97)
                ta.set_fontsize(new_fs)


def _draw_nda_formula_placeholder(ax, y: float, h: float, title: str, summary: str, border_color: Optional[str] = None):
    """Draw a clean public-edition conceptual card replacing exact proprietary equations."""
    edge = border_color or BORDER
    draw_card(ax, 0.068, y - h, 0.864, h, facecolor=WARM, edgecolor=edge, lw=0.85, radius=0.010)
    ax.text(0.086, y - 0.011, _sanitize_public_text(title), fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=TERRACOTTA, va="top")
    avail_h = max(0.030, h - 0.034 - 0.028)
    fs, ls = 7.25, 1.28
    for cand_fs, cand_ls in ((7.25, 1.28), (6.75, 1.22), (6.30, 1.18), (5.85, 1.15)):
        if measure_wrapped_height(summary, 0.828, fontsize=cand_fs, linespacing=cand_ls) <= avail_h:
            fs, ls = cand_fs, cand_ls
            break
    else:
        fs, ls = 5.85, 1.15
    draw_wrapped(
        ax, 0.086, y - 0.032,
        summary,
        max_width=0.828, fontsize=fs, color=SOFT, linespacing=ls,
    )
    ax.text(
        0.50, y - h + 0.014,
        "Propiedad intelectual de Boletaria · Ecuaciones exactas, pesos calibrados e hiperparámetros disponibles exclusivamente bajo NDA.",
        fontfamily=_sans_family("bold"), fontsize=6.35, fontweight="bold", color=MOSS, ha="center", va="center",
    )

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
CRIMSON = "#A64438"
SAND = "#E6D8BE"
BOLETUS_BROWN = "#5C3A21"

SERIF_REG = "Iowan Old Style"
SERIF_STYLED = "Georgia"
SANS_REG = "Helvetica Neue"
SANS_BOLD = "Avenir Next"
SANS_ITALIC = "Arial"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": [SERIF_REG, SERIF_STYLED, "Times New Roman"],
    "font.sans-serif": [SANS_REG, SANS_BOLD, "Arial"],
    "mathtext.fontset": "stix",
    "axes.edgecolor": RULE,
    "axes.linewidth": 0.7,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})

A4_W, A4_H = 8.27, 11.69  # inches
_FONT_FACE_CACHE: Dict[Tuple[str, str, str], Tuple[FT2Font, Dict[str, float]]] = {}
_TEXT_WIDTH_CACHE: Dict[Tuple[str, float, str, str, str], float] = {}


def _serif_family(weight: str = "normal", style: str = "normal") -> str:
    """Use Iowan Old Style for regular serif and Georgia for styled weights/italics."""
    if weight in ("normal", "regular") and style == "normal":
        return SERIF_REG
    return SERIF_STYLED


def _sans_family(weight: str = "normal", style: str = "normal") -> str:
    """Use Helvetica Neue for regular sans, Avenir Next for bold, Arial for italic."""
    if style == "italic":
        return SANS_ITALIC
    if weight in ("bold", "semibold", "heavy"):
        return SANS_BOLD
    return SANS_REG


def fmt_es(val: float, decimals: int = 3) -> str:
    """Format floating point number with Spanish comma decimal separator."""
    return f"{val:.{decimals}f}".replace(".", ",")


def fmt_signed_es(val: float, decimals: int = 3) -> str:
    """Format signed delta with explicit + or - and Spanish comma."""
    sign = "+" if val > 0 else ("-" if val < 0 else "")
    return f"{sign}{abs(val):.{decimals}f}".replace(".", ",")


def _get_font_face(family: str, weight: str = "normal", style: str = "normal") -> Tuple[FT2Font, Dict[str, float]]:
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


def _measure_pt(text: str, family: str, fontsize: float, weight: str, style: str) -> float:
    """Measure exact rendered string width in points via cached FT2Font glyph widths."""
    if not text:
        return 0.0
    key = (family, round(fontsize, 2), weight, style, text)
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


def _wrap_paragraph_pt(
    text: str,
    max_pt: float,
    family: str,
    fontsize: float,
    weight: str,
    style: str,
) -> List[str]:
    """Greedily pack words into lines fitting strictly within max_pt using cached word widths."""
    words = text.split()
    if not words:
        return [""]
    space_w = max(
        _measure_pt("n n", family, fontsize, weight, style)
        - 2.0 * _measure_pt("n", family, fontsize, weight, style),
        fontsize * 0.24,
    )
    lines: List[str] = []
    cur_words: List[str] = []
    cur_w = 0.0
    for word in words:
        ww = _measure_pt(word, family, fontsize, weight, style)
        if not cur_words:
            cur_words = [word]
            cur_w = ww
        elif cur_w + space_w + ww <= max_pt:
            cur_words.append(word)
            cur_w += space_w + ww
        else:
            lines.append(" ".join(cur_words))
            cur_words = [word]
            cur_w = ww
    if cur_words:
        lines.append(" ".join(cur_words))
    return lines


def measure_wrapped_height(
    text: str,
    max_width: float,
    fontsize: float = 8.4,
    family: Optional[str] = None,
    linespacing: float = 1.35,
    weight: str = "normal",
    style: str = "normal",
    para_gap: float = 0.0045,
    is_sans: bool = False,
) -> float:
    """Pre-compute exact vertical height consumed by draw_wrapped in normalized page units."""
    text = _sanitize_public_text(text)
    if family is None:
        family = _sans_family(weight, style) if is_sans else _serif_family(weight, style)
    max_pt = max_width * (A4_W * 72.0) * 0.96
    blocks = text.split("\n")
    line_h = (fontsize * linespacing * 1.04) / (A4_H * 72.0)
    total_h = 0.0
    for b_idx, blk in enumerate(blocks):
        lines = _wrap_paragraph_pt(blk, max_pt, family, fontsize, weight, style) if blk.strip() else [""]
        total_h += len(lines) * line_h
        if b_idx < len(blocks) - 1:
            total_h += para_gap
    return total_h


def load_verified_data() -> Dict[str, object]:
    """Load all verified datasets from disk; fail loudly if any is missing."""
    required = {
        "report": DATA_DIR / "validation" / "experimental_metrics_report.json",
        "cal_study": DATA_DIR / "validation" / "calibration_and_gps_study.json",
        "aemet_study": DATA_DIR / "validation" / "aemet_thermal_shock_study.json",
        "ablation": DATA_DIR / "validation" / "ablation_study.json",
        "benchmarks": DATA_DIR / "validation" / "model_benchmarks.json",
        "v04_studies": DATA_DIR / "validation" / "boletaculo_v04_studies.json",
        "v05_uncertainty": DATA_DIR / "validation" / "boletaculo_v05_uncertainty.json",
        "vision_report": DATA_DIR / "validation" / "boletaculo_vision_v1_report.json",
        "vision_v2": DATA_DIR / "validation" / "boletaculo_vision_v2_report.json",
        "vision_bench": DATA_DIR / "validation" / "boletaculo_vision_benchmark.json",
        "cv_bench": DATA_DIR / "validation" / "fungitastic_cv_benchmark.json",
        "integrity": DATA_DIR / "validation" / "integrity_and_crowding_study.json",
        "morcuera_demo": DATA_DIR / "validation" / "morcuera_classifier_demo.json",
        "zones_bench": DATA_DIR / "validation" / "all_8_zones_benchmark.json",
        "v3_aemet": DATA_DIR / "validation" / "boletaculo_v3_aemet_comparison.json",
        "wind_b": DATA_DIR / "validation" / "orographic_wind_b_study.json",
        "oro_cal": DATA_DIR / "validation" / "orographic_calibration_study.json",
        "aemet_audit": DATA_DIR / "validation" / "aemet_retrospective_audit.json",
        "hindcast": DATA_DIR / "validation" / "weather_ai_hindcast_study.json",
        "live_audit": DATA_DIR / "validation" / "live_forecast_audit.json",
        "cotos_cat": DATA_DIR / "cotos_espana_catalogo.json",
        "pdata": DATA_DIR / "validation" / "paper_plot_data.npz",
        "loz_layers_npz": DATA_DIR / "zones" / "guadarrama_lozoya" / "layers.npz",
    }
    for key, path in required.items():
        if not path.exists():
            raise FileNotFoundError(f"Required verified data file missing ({key}): {path}")

    report = json.loads(required["report"].read_text(encoding="utf-8"))
    cal_study = json.loads(required["cal_study"].read_text(encoding="utf-8"))
    aemet_study = json.loads(required["aemet_study"].read_text(encoding="utf-8"))
    ablation = json.loads(required["ablation"].read_text(encoding="utf-8"))
    benchmarks = json.loads(required["benchmarks"].read_text(encoding="utf-8"))
    v04_studies = json.loads(required["v04_studies"].read_text(encoding="utf-8"))
    v05_uncertainty = json.loads(required["v05_uncertainty"].read_text(encoding="utf-8"))
    vision_report = json.loads(required["vision_report"].read_text(encoding="utf-8"))
    vision_v2 = json.loads(required["vision_v2"].read_text(encoding="utf-8"))
    vision_bench = json.loads(required["vision_bench"].read_text(encoding="utf-8"))
    cv_bench = json.loads(required["cv_bench"].read_text(encoding="utf-8"))
    integrity = json.loads(required["integrity"].read_text(encoding="utf-8"))
    morcuera_demo = json.loads(required["morcuera_demo"].read_text(encoding="utf-8"))
    zones_bench = json.loads(required["zones_bench"].read_text(encoding="utf-8"))
    v3_aemet = json.loads(required["v3_aemet"].read_text(encoding="utf-8"))
    wind_b = json.loads(required["wind_b"].read_text(encoding="utf-8"))
    oro_cal = json.loads(required["oro_cal"].read_text(encoding="utf-8"))
    aemet_audit = json.loads(required["aemet_audit"].read_text(encoding="utf-8"))
    hindcast = json.loads(required["hindcast"].read_text(encoding="utf-8"))
    live_audit = json.loads(required["live_audit"].read_text(encoding="utf-8"))
    cotos_cat = json.loads(required["cotos_cat"].read_text(encoding="utf-8"))
    pdata = np.load(required["pdata"], allow_pickle=True)
    loz_grid, loz_layers = load_raster_stack(DATA_DIR / "zones" / "guadarrama_lozoya")
    return {
        "report": report,
        "cal_study": cal_study,
        "aemet_study": aemet_study,
        "ablation": ablation,
        "benchmarks": benchmarks,
        "v04_studies": v04_studies,
        "v05_uncertainty": v05_uncertainty,
        "vision_report": vision_report,
        "vision_v2": vision_v2,
        "vision_bench": vision_bench,
        "cv_bench": cv_bench,
        "integrity": integrity,
        "morcuera_demo": morcuera_demo,
        "zones_bench": zones_bench,
        "v3_aemet": v3_aemet,
        "wind_b": wind_b,
        "oro_cal": oro_cal,
        "aemet_audit": aemet_audit,
        "hindcast": hindcast,
        "live_audit": live_audit,
        "cotos_cat": cotos_cat,
        "pdata": pdata,
        "loz_grid": loz_grid,
        "loz_layers": loz_layers,
    }


# =============================================================================
# Core Editorial Layout Helpers (Strict Spanish Sentence Case)
# =============================================================================
def new_page():
    fig = plt.figure(figsize=(A4_W, A4_H), dpi=150, facecolor=BG)
    canvas = fig.add_axes([0, 0, 1, 1], facecolor=BG)
    canvas.set_xlim(0, 1)
    canvas.set_ylim(0, 1)
    canvas.axis("off")
    frame = Rectangle((0.035, 0.030), 0.930, 0.940, fill=False, edgecolor="#E8E2D5", linewidth=0.7)
    canvas.add_patch(frame)
    return fig, canvas


def draw_running_chrome(ax, page_num: int, total_pages: int, section_label: str):
    ax.text(
        0.068, 0.948, f"{AUTHOR_OFFICIAL} · {YEAR_OFFICIAL}",
        fontfamily=_sans_family("bold"), fontsize=7.1, fontweight="bold",
        color=INK, va="center",
    )
    if ACTIVE_EDITION == "internal":
        ax.text(
            0.50, 0.948, "CONFIDENCIAL · EDICIÓN INTERNA BAJO NDA",
            fontfamily=_sans_family("bold"), fontsize=6.3, fontweight="bold",
            color=CRIMSON, ha="center", va="center",
        )
    ax.text(
        0.932, 0.948, _sanitize_public_text(section_label),
        fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold",
        color=TERRACOTTA, ha="right", va="center",
    )
    ax.plot([0.068, 0.932], [0.936, 0.936], color=RULE, linewidth=0.6)

    ax.plot([0.068, 0.932], [0.056, 0.056], color=RULE, linewidth=0.6)
    ax.text(
        0.068, 0.043, f"{AUTHOR_OFFICIAL} · {YEAR_OFFICIAL}",
        fontfamily=_sans_family(), fontsize=6.9, color=MUTED, va="center",
    )
    if ACTIVE_EDITION == "public":
        ax.text(
            0.50, 0.043, "Edición pública divulgativa · IP protegida",
            fontfamily=_sans_family(), fontsize=6.2, color=MUTED, ha="center", va="center",
        )
    ax.text(
        0.932, 0.043, f"Página {page_num} de {total_pages}",
        fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold",
        color=SOFT, ha="right", va="center",
    )


def _fit_fontsize(text: str, max_width: float, family: str, fontsize: float, weight: str = "normal", style: str = "normal", min_fontsize: float = 4.6) -> float:
    """Shrink single- or multi-line text fontsize if sanitized string exceeds max_width."""
    max_pt = max_width * (A4_W * 72.0) * 0.94
    lines = text.split("\n") if text else [""]
    cur_w = max((_measure_pt(ln, family, fontsize, weight, style) for ln in lines), default=0.0)
    if cur_w <= max_pt or cur_w <= 0:
        return fontsize
    scaled = fontsize * (max_pt / cur_w)
    return max(min_fontsize, scaled)


def draw_section_head(ax, y: float, num: str, title: str, eyebrow: Optional[str] = None) -> float:
    if eyebrow:
        ey = _sanitize_public_text(eyebrow)
        ey_fs = _fit_fontsize(ey, 0.864, _sans_family("bold"), 7.0, weight="bold")
        ax.text(
            0.068, y, ey,
            fontfamily=_sans_family("bold"), fontsize=ey_fs, fontweight="bold",
            color=TERRACOTTA, va="top",
        )
        y -= 0.0155
    clean_title = _sanitize_public_text(title)
    label = f"{num}.  {clean_title}" if num else clean_title
    lbl_fs = _fit_fontsize(label, 0.864, _serif_family("bold"), 12.8, weight="bold", min_fontsize=7.6)
    ax.text(
        0.068, y, label,
        fontfamily=_serif_family("bold"), fontsize=lbl_fs, fontweight="bold",
        color=INK, va="top",
    )
    y -= 0.0250
    ax.plot([0.068, 0.185], [y, y], color=TERRACOTTA, linewidth=1.6)
    ax.plot([0.190, 0.932], [y, y], color=BORDER, linewidth=0.6)
    return y - 0.012


def draw_subhead(ax, x: float, y: float, title: str, color: str = MOSS) -> float:
    clean_title = _sanitize_public_text(title)
    fs = _fit_fontsize(clean_title, max(0.20, 0.932 - x), _sans_family("bold"), 8.0, weight="bold", min_fontsize=6.4)
    ax.text(
        x, y, clean_title,
        fontfamily=_sans_family("bold"), fontsize=fs, fontweight="bold",
        color=color, va="top",
    )
    return y - 0.0165


def draw_wrapped(
    ax,
    x: float,
    y: float,
    text: str,
    max_width: Optional[float] = None,
    fontsize: float = 8.4,
    color: str = SOFT,
    family: Optional[str] = None,
    linespacing: float = 1.36,
    weight: str = "normal",
    style: str = "normal",
    ha: str = "left",
    para_gap: float = 0.0045,
    is_sans: bool = False,
) -> float:
    """Wrap text cleanly to exact container width using proportional FT2Font metrics."""
    text = _sanitize_public_text(text)
    if family is None:
        family = _sans_family(weight, style) if is_sans else _serif_family(weight, style)
    if max_width is None:
        max_width = max(0.10, 0.932 - x)

    max_pt = max_width * (A4_W * 72.0) * 0.96
    blocks = text.split("\n")
    line_h = (fontsize * linespacing * 1.04) / (A4_H * 72.0)
    cur_y = y
    for b_idx, blk in enumerate(blocks):
        lines = _wrap_paragraph_pt(blk, max_pt, family, fontsize, weight, style) if blk.strip() else [""]
        rendered = "\n".join(lines)
        ax.text(
            x, cur_y, rendered,
            fontfamily=family, fontsize=fontsize, color=color,
            linespacing=linespacing, fontweight=weight, fontstyle=style,
            va="top", ha=ha,
        )
        cur_y -= len(lines) * line_h
        if b_idx < len(blocks) - 1:
            cur_y -= para_gap
    return cur_y


def draw_card(ax, x, y_bottom, w, h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010):
    patch = FancyBboxPatch(
        (x, y_bottom), w, h,
        boxstyle=f"round,pad=0.0,rounding_size={radius}",
        facecolor=facecolor, edgecolor=edgecolor, linewidth=lw,
    )
    ax.add_patch(patch)
    return patch


def draw_context_intro(
    ax,
    y_top: float,
    title: str,
    body: str,
    accent: str = OCEAN,
    facecolor: str = WARM,
    fontsize: float = 7.85,
    linespacing: float = 1.32,
    para_gap: float = 0.004,
) -> float:
    """Draw an auto-sized contextual introduction card with left accent bar; return y below."""
    text_w = 0.864 - 0.042
    body_h = measure_wrapped_height(body, text_w, fontsize=fontsize, linespacing=linespacing, para_gap=para_gap)
    card_h = 0.032 + body_h + 0.012
    y_bot = y_top - card_h
    draw_card(ax, 0.068, y_bot, 0.864, card_h, facecolor=facecolor, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y_bot), 0.007, card_h, facecolor=accent, edgecolor="none"))
    ax.text(0.088, y_top - 0.011, title, fontfamily=_sans_family("bold"), fontsize=7.2, fontweight="bold", color=accent, va="top")
    draw_wrapped(ax, 0.088, y_top - 0.028, body, max_width=text_w, fontsize=fontsize, color=SOFT, linespacing=linespacing, para_gap=para_gap)
    return y_bot - 0.012


def draw_transparent_png(fig, rect: Tuple[float, float, float, float], png_path: Path):
    """Place a transparent RGBA PNG centered within rect preserving exact physical aspect ratio."""
    im = Image.open(png_path).convert("RGBA")
    arr = np.asarray(im)
    img_h, img_w = arr.shape[:2]
    img_aspect = img_w / max(img_h, 1)

    rx, ry, rw, rh = rect
    box_w_in = rw * A4_W
    box_h_in = rh * A4_H
    box_aspect = box_w_in / max(box_h_in, 1e-6)

    if img_aspect > box_aspect:
        draw_w_in = box_w_in
        draw_h_in = box_w_in / img_aspect
    else:
        draw_h_in = box_h_in
        draw_w_in = box_h_in * img_aspect

    dw = draw_w_in / A4_W
    dh = draw_h_in / A4_H
    dx = rx + (rw - dw) * 0.5
    dy = ry + (rh - dh) * 0.5

    img_ax = fig.add_axes([dx, dy, dw, dh], facecolor="none")
    img_ax.imshow(arr, interpolation="lanczos")
    img_ax.axis("off")
    return img_ax


def draw_wordmark(fig, ax, x: float, y_baseline: float, fontsize: float = 36.0) -> Tuple[float, float]:
    """Draw the Boletaria wordmark: 'Boletar' regular + bold italic 'ia' with #5C3A21 dot."""
    t_prefix = ax.text(
        x, y_baseline, "Boletar",
        fontfamily=SERIF_REG, fontsize=fontsize, color=INK,
        va="baseline", ha="left",
    )
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    bb_pref = t_prefix.get_window_extent(renderer).transformed(ax.transData.inverted())

    t_i = ax.text(
        bb_pref.x1, y_baseline, "\u0131",
        fontfamily=SERIF_STYLED, fontsize=fontsize,
        fontweight="bold", fontstyle="italic", color=INK,
        va="baseline", ha="left",
    )
    fig.canvas.draw()
    bb_i = t_i.get_window_extent(renderer).transformed(ax.transData.inverted())
    t_i.remove()

    t_suffix = ax.text(
        bb_pref.x1, y_baseline, "\u0131a",
        fontfamily=SERIF_STYLED, fontsize=fontsize,
        fontweight="bold", fontstyle="italic", color=INK,
        va="baseline", ha="left",
    )
    fig.canvas.draw()
    bb_suf = t_suffix.get_window_extent(renderer).transformed(ax.transData.inverted())

    w_i = bb_i.x1 - bb_i.x0
    bbi_cx = bb_i.x0 + w_i * 0.85

    fig_w_in, fig_h_in = fig.get_size_inches()
    ax_pos = ax.get_position()
    ax_w_in = fig_w_in * ax_pos.width
    ax_h_in = fig_h_in * ax_pos.height
    x_span = ax.get_xlim()[1] - ax.get_xlim()[0]
    y_span = ax.get_ylim()[1] - ax.get_ylim()[0]
    aspect = (ax_w_in / x_span) / (ax_h_in / y_span)

    dot_rx = w_i * 0.180
    dot_ry = dot_rx * aspect
    dot_cy = bb_i.y1 + dot_ry * 1.15
    ax.add_patch(
        Ellipse(
            (bbi_cx, dot_cy), width=2.0 * dot_rx, height=2.0 * dot_ry,
            facecolor=BOLETUS_BROWN, edgecolor="none", zorder=12,
        )
    )
    return bb_suf.x1, bb_pref.y0


def _bezier_patch(verts, codes, **kwargs):
    return PathPatch(MplPath(verts, codes), **kwargs)


def draw_botanical_cover_art(fig, rect, caption: str):
    """Draw bespoke hand-sketched Boletus edulis + 3D terrain relief editorial plate."""
    ax = fig.add_axes(rect, facecolor=CARD)
    ax.set_xlim(0, 460)
    ax.set_ylim(345, 0)
    ax.axis("off")

    ax.add_patch(FancyBboxPatch(
        (3, 3), 454, 339, boxstyle="round,pad=0,rounding_size=14",
        facecolor=CARD, edgecolor=BORDER, linewidth=1.0,
    ))

    ax.add_patch(Circle((374, 68), 28, facecolor=TERRACOTTA, edgecolor="none", alpha=0.14))
    ax.add_patch(Circle(
        (374, 68), 20, facecolor="none", edgecolor=TERRACOTTA,
        linewidth=1.1, linestyle=(0, (3, 3)), alpha=0.72,
    ))

    ridge_poly = [(22, 220), (108, 114), (176, 160), (268, 82), (356, 158), (438, 122), (438, 250), (22, 250)]
    ax.add_patch(plt.Polygon(ridge_poly, closed=True, facecolor=MOSS, edgecolor="none", alpha=0.085))
    meadow_poly = [(22, 240), (140, 224), (260, 228), (380, 214), (438, 224), (438, 282), (22, 282)]
    ax.add_patch(plt.Polygon(meadow_poly, closed=True, facecolor=SAND, edgecolor="none", alpha=0.28))

    rx = np.array([22, 58, 88, 112, 146, 178, 220, 268, 312, 356, 396, 438])
    ry = np.array([220, 178, 142, 114, 140, 162, 124, 82, 122, 158, 140, 124])
    ax.plot(rx, ry, color=INK, linewidth=1.45, solid_capstyle="round", solid_joinstyle="round", alpha=0.82)

    cx = np.linspace(32, 428, 120)
    cy1 = 236 - 8 * np.sin((cx - 40) / 55.0) - 0.02 * (cx - 220)
    cy2 = 262 - 6 * np.sin((cx - 10) / 62.0) - 0.015 * (cx - 220)
    ax.plot(cx, cy1, color=MUTED, linewidth=0.75, linestyle=(0, (4, 4)), alpha=0.65)
    ax.plot(cx, cy2, color=MUTED, linewidth=0.70, linestyle=(0, (3, 4)), alpha=0.55)

    for (px, py, sc) in [(66, 214, 1.0), (92, 222, 0.82), (394, 210, 0.9)]:
        ax.plot([px, px], [py, py - 30 * sc], color=MOSS, lw=1.1, alpha=0.72)
        ax.plot([px - 10 * sc, px, px + 10 * sc], [py - 12 * sc, py - 27 * sc, py - 12 * sc], color=MOSS, lw=1.1, alpha=0.72)
        ax.plot([px - 8 * sc, px, px + 8 * sc], [py - 20 * sc, py - 33 * sc, py - 20 * sc], color=MOSS, lw=1.0, alpha=0.65)

    cap_verts = [
        (146, 216), (150, 148), (192, 120), (236, 120), (280, 120), (322, 148), (326, 214),
        (286, 230), (186, 230), (146, 216),
    ]
    cap_codes = [
        MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
    ]
    ax.add_patch(_bezier_patch(cap_verts, cap_codes, facecolor=BOLETUS_BROWN, edgecolor="none", alpha=0.22))
    ax.add_patch(_bezier_patch(cap_verts, cap_codes, facecolor=TERRACOTTA, edgecolor="none", alpha=0.14))

    stem_verts = [
        (200, 224), (196, 258), (180, 288), (198, 309), (216, 323), (256, 323), (274, 309),
        (292, 288), (276, 258), (272, 224), (200, 224),
    ]
    stem_codes = [
        MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4, MplPath.CLOSEPOLY,
    ]
    ax.add_patch(_bezier_patch(stem_verts, stem_codes, facecolor=SAND, edgecolor="none", alpha=0.68))

    rim_v = [(152, 216), (190, 227), (282, 227), (320, 214)]
    rim_c = [MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4]
    ax.add_patch(_bezier_patch(rim_v, rim_c, facecolor="none", edgecolor=BG, linewidth=4.0, capstyle="round"))

    ax.add_patch(_bezier_patch(cap_verts, cap_codes, facecolor="none", edgecolor=INK, linewidth=1.85, capstyle="round", joinstyle="round"))
    pores_v = [(168, 223), (198, 238), (274, 238), (304, 223)]
    ax.add_patch(_bezier_patch(pores_v, rim_c, facecolor="none", edgecolor=INK, linewidth=1.25, capstyle="round"))

    stem_ink_v = [
        (200, 231), (195, 259), (181, 288), (198, 309), (216, 323), (256, 323), (274, 309),
        (291, 288), (277, 259), (272, 231),
    ]
    stem_ink_c = [
        MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
    ]
    ax.add_patch(_bezier_patch(stem_ink_v, stem_ink_c, facecolor="none", edgecolor=INK, linewidth=1.85, capstyle="round"))

    for (x0, y0, x1, y1) in [
        (208, 239, 224, 251), (222, 237, 240, 251), (238, 237, 256, 250),
        (224, 237, 208, 250), (240, 237, 222, 251), (256, 238, 238, 251),
    ]:
        ax.plot([x0, x1], [y0, y1], color=MUTED, linewidth=0.8, alpha=0.72)
    hatch_v = [(174, 174), (188, 150), (210, 138), (236, 136)]
    ax.add_patch(_bezier_patch(hatch_v, rim_c, facecolor="none", edgecolor=INK, linewidth=0.95, alpha=0.42))

    bcap_v = [
        (316, 290), (318, 270), (330, 260), (344, 260), (358, 260), (370, 270), (372, 290),
        (356, 295), (332, 295), (316, 290),
    ]
    ax.add_patch(_bezier_patch(bcap_v, cap_codes, facecolor=BOLETUS_BROWN, edgecolor="none", alpha=0.22))
    ax.add_patch(_bezier_patch(bcap_v, cap_codes, facecolor="none", edgecolor=INK, linewidth=1.4))
    bstem_v = [
        (330, 293), (327, 304), (326, 314), (334, 319), (340, 322), (348, 322), (354, 319),
        (362, 314), (361, 304), (358, 293),
    ]
    ax.add_patch(_bezier_patch(bstem_v, stem_ink_c, facecolor=SAND, edgecolor="none", alpha=0.58))
    ax.add_patch(_bezier_patch(bstem_v, stem_ink_c, facecolor="none", edgecolor=INK, linewidth=1.4))

    ax.plot([58, 198], [322, 321], color=INK, linewidth=1.0, alpha=0.40)
    ax.plot([274, 404], [321, 320], color=INK, linewidth=1.0, alpha=0.40)

    ax.text(
        22, 26, caption,
        fontfamily=_serif_family(style="italic"), fontstyle="italic",
        fontsize=8.0, color=MUTED, va="center",
    )


def draw_tiny_mushroom_vignette(ax, cx: float, cy: float, scale: float = 1.0):
    t = np.linspace(0, np.pi, 50)
    x_cap = cx + 0.022 * scale * np.cos(t)
    y_cap = cy + 0.013 * scale * np.sin(t)
    ax.fill(x_cap, y_cap, color=BOLETUS_BROWN, alpha=0.28)
    ax.plot(x_cap, y_cap, color=INK, lw=1.1)
    ax.plot([cx - 0.022 * scale, cx + 0.022 * scale], [cy, cy], color=INK, lw=1.0)
    sx = [cx - 0.008 * scale, cx - 0.011 * scale, cx - 0.006 * scale, cx + 0.006 * scale, cx + 0.011 * scale, cx + 0.008 * scale]
    sy = [cy, cy - 0.011 * scale, cy - 0.017 * scale, cy - 0.017 * scale, cy - 0.011 * scale, cy]
    ax.fill(sx, sy, color=SAND, alpha=0.70)
    ax.plot(sx, sy, color=INK, lw=1.1)


# =============================================================================
# Official Data Sources Catalog Table (Shared Helper)
# =============================================================================
OFFICIAL_SOURCES_FULL = [
    ("IGN MDT05 y MDT02", "Relieve digital", "50 m Mad / 75 m CyL", "Altitud, pendiente, orientación, TWI y sombras solares 3D"),
    ("IDEM + IDECyL MFE25-GESFOR", "Mapa forestal", "Escala 1:25.000", "Especies huésped ectomicorrícicas en 4 provincias (8 comarcas)"),
    ("PNOA-LiDAR 2024", "Estructura forestal", "0,5–2 pts/m² -> 50 m", "Fracción de cabida cubierta (FCC) y altura dominante"),
    ("Litología 1:50.000", "Suelo y geología", "IGME-CSIC / IDEM", "Sustrato silíceo frente a calizo y acidez edáfica (pH)"),
    ("Cotos y Parques Nacionales", "Normativa legal", "19 entidades activas", "Geovallas de PNSG, Hayedo Montejo, PMSO-50.001, Urbión, SG y AV"),
    ("AEMET OpenData (8 est.)", "Clima observado", "10 años · 98,8 % cob.", "28.888 días reales en sierra (2016–2025) + memoria -29..0 d"),
    ("Motor Meteorológico Montaña", "Previsión +1..+10 d", "Híbrido AIFS+IFS+Foehn", "Ensamblado por variable, Foehn por viento e inversión heladas"),
    ("ECMWF ERA5-Land", "Reanálisis clima", "Horario · ~9 km", "Temperatura edáfica base (0–7 cm) y relleno climatológico"),
    ("GBIF España (8 comarcas)", "Citas micológicas", "169 citas (112+57)", "Validación LOYO 16 años (Madrid) + zero-shot geográfico (CyL)"),
    ("iNaturalist Curado (CV)", "Visión Vision v2.0", "10.997 imágenes", "Test ciego n = 1.640 · 11 clases + 120 anclas sin olvido"),
    ("Redes SAIH y SIAR", "Cuenca y suelo", "15 min / diario (v1.x)", "Pluviometría de cabeceras y sensores directos de suelo"),
    ("Copernicus Sentinel-2", "Satélite óptico", "10 m · 5 días (v1.x)", "Vigor de copas y estrés hídrico del dosel (complemento)"),
    ("Cesefor / Micocyl", "Parcelas campo", "Anual · kg/ha (v1.x)", "Calibración futura de productividad micológica en peso"),
]

OFFICIAL_SOURCES_COMPACT = [
    ("IGN MDT05 + MFE25-GESFOR", "50/75 m · 4 provincias", "Relieve 3D, árboles huésped y espesura en 8 comarcas (2.762 km²)"),
    ("PNOA-LiDAR + Litología 1:50k", "3D + IGME-CSIC", "Cobertura de copas (FCC), sustrato silíceo/calizo y acidez edáfica"),
    ("Registro legal de cotos y PN", "19 entidades activas", "Geovallas de Parques Nacionales, reservas y cotos (Mad, SO, SG, AV)"),
    ("AEMET 8 est. + Archivo 10 años", "98,8 % cob. (28.888 d)", "Lluvia/frío real en montaña (-29..0 d) y comparador 2/5/10 años"),
    ("Motor Meteorológico +10 d", "Híbrido + Foehn + Tmin", "Previsión adaptada a montaña, bandas de confianza y auto-auditoría"),
    ("GBIF España deduplicado", "169 citas en 8 zonas", "Validación temporal LOYO (16 años) y zero-shot geográfico en CyL"),
    ("Corpus ibérico Vision v2.0", "10.997 fotos (11 cl.)", "Identificación de especies y Safety Gate (test ciego n = 1.640)"),
    ("Frontera v1.x (SAIH/SIAR/S2)", "Cuenca · Suelo · 10 m", "Pluviometría hidrográfica, satélite multiespectral y parcelas kg/ha"),
]


PUBLIC_SOURCES_FULL = [
    ("Cartografía topográfica oficial", "Relieve digital", "50 m Mad / 75 m CyL", "Altitud, pendiente, orientación, humedad topográfica y sombras 3D"),
    ("Inventario forestal oficial", "Mapa forestal", "Escala comarcal 4 prov.", "Árboles huésped ectomicorrícicos en 8 comarcas activas"),
    ("Teledetección forestal 3D", "Estructura forestal", "Malla de detalle", "Cobertura real del dosel arbóreo y estructura vertical del bosque"),
    ("Cartografía litológica oficial", "Suelo y geología", "Escala regional", "Sustrato silíceo frente a calizo y acidez edáfica del terreno"),
    ("Cartografía ambiental y cotos", "Normativa legal", "19 entidades activas", "Geovallas de Parques Nacionales, reservas y cotos regulados"),
    ("Red de 8 estaciones de montaña", "Clima observado", "10 años · 98,8 % cob.", "28.888 días reales en sierra (2016–2025) + memoria hídrica -29..0 d"),
    ("Motor Meteorológico de Montaña", "Previsión +1..+10 d", "Calibrado a relieve", "Física + IA por variable, efecto Foehn por viento e inversión nocturna"),
    ("Reanálisis climático global", "Base climática", "Serie continua", "Temperatura del suelo y relleno histórico homogéneo"),
    ("Registros micológicos científicos", "Citas verificadas", "169 citas en 8 zonas", "Validación temporal fuera de muestra (16 años) y zero-shot en CyL"),
    ("Corpus fotográfico ibérico CV", "Visión Vision v2.0", "10.997 imágenes", "Test ciego n = 1.640 · 11 clases + 120 anclas de control anti-olvido"),
    ("Redes hidrológicas y de suelo", "Cuenca y agro", "Tiempo real (próxima)", "Pluviometría de cabeceras y sensores directos de suelo"),
    ("Satélite multiespectral óptico", "Teledetección", "10 m · semanal (próx.)", "Vigor de copas y estrés hídrico del dosel (complemento)"),
    ("Parcelas científicas de campo", "Productividad", "Seguimiento (próxima)", "Calibración futura de productividad micológica (kg/ha)"),
]

PUBLIC_SOURCES_COMPACT = [
    ("Relieve 3D e inventario forestal", "50/75 m · 4 provincias", "Topografía, árboles huésped y espesura en 8 comarcas (2.762 km²)"),
    ("Teledetección 3D y litología", "Oficial actualizada", "Cobertura real del dosel, sustrato silíceo/calizo y acidez del suelo"),
    ("Registro legal de cotos y PN", "19 entidades activas", "Geovallas de Parques Nacionales, reservas y cotos (Mad, SO, SG, AV)"),
    ("Red de 8 estaciones de montaña", "10 años · 98,8 % cob.", "Lluvia/heladas reales (-29..0 d) y comparador histórico 2/5/10 años"),
    ("Motor Meteorológico +10 d", "Foehn + inversión Tmin", "Previsión calibrada a montaña, bandas de confianza y auto-auditoría"),
    ("Registros micológicos verificados", "169 citas en 8 zonas", "Validación temporal año a año (16 años) y zero-shot en Castilla y León"),
    ("Corpus fotográfico Vision v2.0", "10.997 fotos (11 cl.)", "Identificación de especies y escudo de seguridad (test n = 1.640)"),
    ("Próxima frontera (Cuenca/Suelo)", "Tiempo real · 10 m", "Pluviometría hidrográfica, satélite multiespectral y parcelas kg/ha"),
]


def draw_official_sources_table(ax, y_top: float, compact: bool = False) -> float:
    """Draw structured table of official geospatial, climatic and mycological data sources."""
    if ACTIVE_EDITION == "public":
        rows = PUBLIC_SOURCES_COMPACT if compact else PUBLIC_SOURCES_FULL
    else:
        rows = OFFICIAL_SOURCES_COMPACT if compact else OFFICIAL_SOURCES_FULL
    row_step = 0.0255 if compact else 0.0265
    tbl_h = 0.028 + len(rows) * row_step + 0.008
    draw_card(ax, 0.068, y_top - tbl_h, 0.864, tbl_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y_top - 0.025), 0.864, 0.025, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y_top - 0.025, y_top - 0.025], color=BORDER, lw=0.7)

    if compact:
        cx = [0.078, 0.305, 0.485]
        hdrs = ["Fuente oficial o científica", "Resolución / cobertura", "Qué aporta en Boletáculo®"]
    else:
        cx = [0.078, 0.255, 0.395, 0.545]
        hdrs = ["Fuente oficial / red", "Categoría", "Escala / frecuencia", "Función en Boletáculo®"]

    for x_c, ht in zip(cx, hdrs):
        ax.text(x_c, y_top - 0.0125, ht, fontfamily=_sans_family("bold"), fontsize=6.0, fontweight="bold", color=MUTED, va="center")

    ry = y_top - 0.039
    for idx_r, r in enumerate(rows):
        if idx_r > 0:
            ax.plot([0.076, 0.924], [ry + row_step * 0.50, ry + row_step * 0.50], color="#EFECE3", lw=0.5)
        if idx_r % 2 == 1:
            ax.add_patch(Rectangle((0.070, ry - row_step * 0.44), 0.860, row_step * 0.88, facecolor=WARM, edgecolor="none", alpha=0.42))
        if compact:
            ax.text(cx[0], ry, r[0], fontfamily=_sans_family("bold"), fontsize=6.4, fontweight="bold", color=INK, va="center")
            ax.text(cx[1], ry, r[1], fontfamily=_sans_family(), fontsize=6.2, color=OCEAN, va="center")
            ax.text(cx[2], ry, r[2], fontfamily=_sans_family(), fontsize=6.25, color=SOFT, va="center")
        else:
            ax.text(cx[0], ry, r[0], fontfamily=_sans_family("bold"), fontsize=6.4, fontweight="bold", color=INK, va="center")
            ax.text(cx[1], ry, r[1], fontfamily=_sans_family(), fontsize=6.2, color=MOSS, va="center")
            ax.text(cx[2], ry, r[2], fontfamily=_sans_family(), fontsize=6.15, color=OCEAN, va="center")
            ax.text(cx[3], ry, r[3], fontfamily=_sans_family(), fontsize=6.15, color=SOFT, va="center")
        ry -= row_step
    return y_top - tbl_h


# =============================================================================
# Reusable Data-Driven Scientific Plot Helpers (Strict Spanish Sentence Case)
# =============================================================================
SP_COLORS = {"edulis": TERRACOTTA, "pinophilus": CRIMSON, "reticulatus": OCEAN, "aereus": OCHRE}
SP_LABELS = {"edulis": "B. edulis", "pinophilus": "B. pinophilus", "reticulatus": "B. reticulatus", "aereus": "B. aereus"}


def smooth_trap_arr(xarr: np.ndarray, a: float, b: float, c: float, d: float) -> np.ndarray:
    res = np.zeros_like(xarr, dtype=float)
    up = (xarr > a) & (xarr < b)
    flat = (xarr >= b) & (xarr <= c)
    dn = (xarr > c) & (xarr < d)
    res[up] = 0.5 * (1.0 - np.cos(np.pi * (xarr[up] - a) / (b - a)))
    res[flat] = 1.0
    res[dn] = 0.5 * (1.0 - np.cos(np.pi * (d - xarr[dn]) / (d - c)))
    return res


def plot_lozoya_dem(fig, rect, data: Dict[str, object], title: str = "A. Relieve IGN MDT05 — Lozoya y Morcuera"):
    ax = fig.add_axes(rect)
    loz_grid = data["loz_grid"]
    dem = data["loz_layers"]["dem"]
    pdata = data["pdata"]

    ls = LightSource(azdeg=315, altdeg=40)
    cmap_terr = LinearSegmentedColormap.from_list("editorial_terrain", ["#ECE7D8", "#C8D1B8", "#8BA682", "#C99F78", "#E5DCD0"])
    rgb = ls.shade(dem, cmap=cmap_terr, vert_exag=2.4, blend_mode="soft")
    extent = [loz_grid.min_x / 1000.0, loz_grid.max_x / 1000.0, loz_grid.min_y / 1000.0, loz_grid.max_y / 1000.0]
    ax.imshow(rgb, extent=extent, origin="upper", aspect="auto")
    xs = np.linspace(extent[0], extent[1], dem.shape[1])
    ys = np.linspace(extent[3], extent[2], dem.shape[0])
    cs = ax.contour(xs, ys, dem, levels=[1100, 1300, 1500, 1700, 1900, 2100], colors="#4A4843", linewidths=0.45, alpha=0.45)
    ax.clabel(cs, fmt="%d m", fontsize=5.6, colors="#4A4843", inline_spacing=2)

    loz_ux = pdata["lozoya_ux"] / 1000.0
    loz_uy = pdata["lozoya_uy"] / 1000.0
    loz_sp = pdata["lozoya_sp"]
    for sp_k in ("edulis", "pinophilus", "reticulatus"):
        mask = loz_sp == sp_k
        if np.any(mask):
            ax.scatter(
                loz_ux[mask], loz_uy[mask], s=26, c=SP_COLORS[sp_k],
                edgecolors=BG, linewidths=0.65, zorder=5, label=SP_LABELS[sp_k],
            )
    ax.set_title(title, fontfamily=_serif_family(), fontsize=8.2, color=INK, pad=5, loc="left")
    ax.set_xlabel("UTM X (km, EPSG:25830)", fontfamily=_sans_family(), fontsize=6.6, color=MUTED)
    ax.set_ylabel("UTM Y (km)", fontfamily=_sans_family(), fontsize=6.6, color=MUTED)
    ax.tick_params(labelsize=6.2, colors=MUTED)
    ax.legend(frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=6.0, loc="lower right")
    return ax


def plot_gbif_phenology(fig, rect, data: Dict[str, object], title: str = "B. Fenología mensual GBIF (n = 182)"):
    ax = fig.add_axes(rect, facecolor=BG)
    pdata = data["pdata"]
    months_all = pdata["months_all"]
    species_all = pdata["species_all"]
    m_idx = np.arange(1, 13)
    bottom = np.zeros(12)
    for sp_k in ("edulis", "reticulatus", "pinophilus", "aereus"):
        counts = np.array([np.sum((months_all == m) & (species_all == sp_k)) for m in m_idx])
        ax.bar(m_idx, counts, bottom=bottom, color=SP_COLORS[sp_k], width=0.72, alpha=0.88, label=SP_LABELS[sp_k])
        bottom += counts
    ax.set_xticks(m_idx)
    ax.set_xticklabels(["E", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"], fontfamily=_sans_family(), fontsize=6.5)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=8.2, color=INK, pad=5, loc="left")
    ax.set_ylabel("Registros deduplicados", fontfamily=_sans_family(), fontsize=6.6, color=MUTED)
    ax.tick_params(labelsize=6.2, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color=BORDER, linestyle="--", linewidth=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.9, loc="upper left")
    return ax


def plot_species_temp_curves(fig, rect, title: str = "A. Curvas difusas de temperatura del suelo", use_math: bool = True):
    ax = fig.add_axes(rect, facecolor=BG)
    t_dom = np.linspace(0, 30, 300)
    sp_curves = [
        ("B. pinophilus", (4.0, 9.5, 17.5, 22.5), CRIMSON, "-"),
        ("B. edulis", (5.0, 11.5, 19.5, 25.0), TERRACOTTA, "-"),
        ("B. reticulatus", (8.5, 14.5, 22.5, 27.0), OCEAN, "--"),
        ("B. aereus", (9.0, 15.5, 23.5, 28.0), OCHRE, "-."),
    ]
    for name, pars, col, ls_s in sp_curves:
        mu = smooth_trap_arr(t_dom, *pars)
        ax.plot(t_dom, mu * 100.0, color=col, lw=1.8, linestyle=ls_s, label=name)
        ax.fill_between(t_dom, 0, mu * 100.0, color=col, alpha=0.06)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=8.2, color=INK, loc="left", pad=5)
    ax.set_xlabel("Temperatura del suelo (°C)", fontfamily=_sans_family(), fontsize=6.7, color=MUTED)
    ax.set_ylabel("Idoneidad $\\mu$ (%)" if use_math else "Idoneidad térmica (%)", fontfamily=_sans_family(), fontsize=6.7, color=MUTED)
    ax.set_ylim(-3, 108)
    ax.tick_params(labelsize=6.2, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.9, loc="upper right")
    return ax


def plot_bayesian_spatial_decay(fig, rect, title: str = "B. Aprendizaje bayesiano según distancia", use_math: bool = True):
    ax = fig.add_axes(rect, facecolor=BG)
    dist = np.linspace(0, 600, 250)
    prior_h, prior_f = 0.65, 0.60
    prior_tot = prior_h * prior_f
    k_loc = np.exp(-(dist ** 2) / (2.0 * 180.0 ** 2))
    h_pos = prior_h + (1.0 - prior_h) * 0.45 * k_loc
    f_pos = prior_f + (1.0 - prior_f) * 0.28 * np.maximum(k_loc, 0.65 * 0.85)
    tot_pos = h_pos * f_pos * 100.0
    f_neg = prior_f * (1.0 - 0.14 * np.maximum(k_loc, 0.65 * 0.85))
    tot_neg = prior_h * f_neg * 100.0

    ax.axhline(prior_tot * 100.0, color=MUTED, ls=":", lw=1.2, label=f"Estimación base ({prior_tot*100:.0f} %)" if not use_math else f"Prior híbrido ({prior_tot*100:.0f} %)")
    ax.plot(dist, tot_pos, color=MOSS, lw=2.0, label="Tras hallazgo positivo")
    ax.fill_between(dist, prior_tot * 100.0, tot_pos, color=MOSS, alpha=0.10)
    ax.plot(dist, tot_neg, color=CRIMSON, lw=1.6, ls="--", label="Tras salida sin éxito")
    ax.axvline(180, color=TERRACOTTA, ls="--", lw=0.8, alpha=0.65)
    lbl_180 = "$\\sigma$ = 180 m\n(micelio)" if use_math else "Radio 180 m\n(micelio)"
    ax.text(188, 24, lbl_180, fontfamily=_sans_family(), fontsize=6.1, color=TERRACOTTA)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=8.2, color=INK, loc="left", pad=5)
    ax.set_xlabel("Distancia a la chincheta GPS (m)", fontfamily=_sans_family(), fontsize=6.7, color=MUTED)
    ax.set_ylabel("Potencial actualizado (%)", fontfamily=_sans_family(), fontsize=6.7, color=MUTED)
    ax.set_ylim(20, 78)
    ax.tick_params(labelsize=6.2, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.7, loc="upper right")
    return ax


def plot_empirical_roc_curves(fig, rect, data: Dict[str, object], title: str = "A. Curvas ROC empíricas (n = 91 en 4 zonas)"):
    ax = fig.add_axes(rect, facecolor=BG)
    pdata = data["pdata"]
    m4 = data["report"]["metrics_in_4_zones"]
    ax.plot([0, 1], [0, 1], color=MUTED, ls="--", lw=1.0, alpha=0.8, label="Azar (AUC = 0,500)")
    ax.plot(pdata["roc_temp_fpr"], pdata["roc_temp_tpr"], color=TERRACOTTA, lw=2.0,
            label=f"Temporal anual ERA5 ({fmt_es(m4['temporal_full_year_roc_auc'])})")
    ax.fill_between(pdata["roc_temp_fpr"], pdata["roc_temp_fpr"], pdata["roc_temp_tpr"], color=TERRACOTTA, alpha=0.09)
    ax.plot(pdata["roc_spat_fpr"], pdata["roc_spat_tpr"], color=MOSS, lw=1.8,
            label=f"Hábitat espacial 150 m ({fmt_es(m4['spatial_habitat_150m_roc_auc'])})")
    ax.plot(pdata["roc_coup_fpr"], pdata["roc_coup_tpr"], color=OCEAN, lw=1.6,
            label=f"Modelo acoplado 150 m ({fmt_es(m4['coupled_full_model_150m_roc_auc'])})")
    ax.plot(pdata["roc_aut_fpr"], pdata["roc_aut_tpr"], color=OCHRE, lw=1.35, ls="-.",
            label=f"Temporal intraaño ({fmt_es(m4['temporal_autumn_only_roc_auc'])})")
    ax.set_title(title, fontfamily=_serif_family(), fontsize=8.2, color=INK, loc="left", pad=5)
    ax.set_xlabel("Tasa de falsos positivos (FPR)", fontfamily=_sans_family(), fontsize=6.6, color=MUTED)
    ax.set_ylabel("Tasa de verdaderos positivos (TPR)", fontfamily=_sans_family(), fontsize=6.6, color=MUTED)
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.02)
    ax.tick_params(labelsize=6.2, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.7, loc="lower right")
    return ax


def plot_orographic_rainfall_bias(fig, rect, data: Dict[str, object], title: str = "B. Lluvia real AEMET frente a ERA5-Land (2011–2026)"):
    ax = fig.add_axes(rect, facecolor=BG)
    audit = data["aemet_study"]["orographic_bias_audit"]
    order = [
        ("alto_guadarrama", "Navacerrada\n(1.894 m)"),
        ("guadarrama_lozoya", "Rascafría\n(1.159 m)"),
        ("sierra_rincon", "Buitrago\n(998 m)"),
        ("sierra_oeste", "Robledo\n(770 m)"),
    ]
    x = np.arange(len(order))
    w = 0.34
    aem_vals = [audit[k]["aemet_rain_sum_mm"] / 1000.0 for k, _ in order]
    era_vals = [audit[k]["era5_rain_sum_mm"] / 1000.0 for k, _ in order]
    aut_ratios = [audit[k]["autumn_ratio_aemet_over_era5"] for k, _ in order]

    ax.bar(x - w / 2, aem_vals, width=w, color=TERRACOTTA, alpha=0.92, label="AEMET real")
    ax.bar(x + w / 2, era_vals, width=w, color="#B8B2A4", alpha=0.88, label="ERA5-Land")
    for i, (av, ev, ar) in enumerate(zip(aem_vals, era_vals, aut_ratios)):
        top_v = max(av, ev)
        badge = f"+{(ar - 1.0) * 100:.0f}% ot." if ar >= 1.0 else f"{(ar - 1.0) * 100:.0f}% ot."
        col_b = CRIMSON if ar > 1.25 else (MOSS if ar > 1.0 else OCEAN)
        ax.text(i, top_v + 0.55, badge, ha="center", fontfamily=_sans_family("bold"), fontsize=6.0, fontweight="bold", color=col_b)

    ax.set_xticks(x)
    ax.set_xticklabels([lbl for _, lbl in order], fontfamily=_sans_family(), fontsize=6.3, color=SOFT)
    ax.set_ylim(0, 16.5)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=8.2, color=INK, loc="left", pad=5)
    ax.set_ylabel("Lluvia acumulada (miles de mm)", fontfamily=_sans_family(), fontsize=6.6, color=MUTED)
    ax.tick_params(labelsize=6.2, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.9, loc="upper right")
    return ax


def plot_gps_learning_curve(fig, rect, data: Dict[str, object], title: str = "A. Curva de aprendizaje GPS (50 particiones)"):
    ax = fig.add_axes(rect, facecolor=BG)
    lc = data["cal_study"]["gps_learning_curve"]
    n_arr = np.asarray(lc["n_pins"], dtype=float)
    auc_m = np.asarray(lc["roc_auc_mean"], dtype=float)
    auc_lo = np.asarray(lc["roc_auc_p10"], dtype=float)
    auc_hi = np.asarray(lc["roc_auc_p90"], dtype=float)
    auc_ni = np.asarray(lc["roc_auc_niche_only_gt350m"], dtype=float)

    ax.fill_between(n_arr, auc_lo, auc_hi, color=MOSS, alpha=0.14, label="Banda p10–p90 (50 particiones)")
    ax.plot(n_arr, auc_m, color=MOSS, lw=2.0, marker="o", markersize=4.0, label="GPS completo (micelio + nicho)")
    niche_lbl = "Solo nichos gemelos (remotos)" if ACTIVE_EDITION == "public" else "Solo nichos gemelos (> 350 m)"
    ax.plot(n_arr, auc_ni, color=TERRACOTTA, lw=1.45, ls="--", marker="s", markersize=3.0, label=niche_lbl)
    ax.axhline(auc_m[0], color=MUTED, ls=":", lw=0.9, alpha=0.8)
    ax.annotate(
        f"N = 0: {fmt_es(auc_m[0])}", xy=(0, auc_m[0]), xytext=(6, 0.674),
        fontfamily=_sans_family("bold"), fontsize=6.0, fontweight="bold", color=SOFT,
        bbox=dict(boxstyle="round,pad=0.15", facecolor=BG, edgecolor=BORDER, lw=0.5, alpha=0.92),
        arrowprops=dict(arrowstyle="->", color=MUTED, lw=0.7),
    )
    ax.annotate(
        f"N = 64: {fmt_es(auc_m[-1])}\n(+0,036)", xy=(64, auc_m[-1]), xytext=(34, 0.785),
        fontfamily=_sans_family("bold"), fontsize=6.2, fontweight="bold", color=MOSS,
        arrowprops=dict(arrowstyle="->", color=MOSS, lw=0.9),
    )
    ax.set_title(title, fontfamily=_serif_family(), fontsize=8.2, color=INK, loc="left", pad=5)
    ax.set_xlabel("Número de chinchetas GPS acumuladas (N)", fontfamily=_sans_family(), fontsize=6.6, color=MUTED)
    ax.set_ylabel("ROC-AUC en citas no vistas", fontfamily=_sans_family(), fontsize=6.6, color=MUTED)
    ax.set_xlim(-2, 68)
    ax.set_ylim(0.64, 0.825)
    ax.tick_params(labelsize=6.2, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.6, loc="lower right")
    return ax


def plot_per_species_auc(fig, rect, data: Dict[str, object], title: str = "B. ROC-AUC por especie (4 zonas)"):
    ax = fig.add_axes(rect, facecolor=BG)
    ps = data["report"]["per_species"]
    sp_order = [("pinophilus", "B. pinophilus"), ("reticulatus", "B. reticulatus"), ("edulis", "B. edulis"), ("aereus", "B. aereus")]
    y_pos = np.arange(4)[::-1]
    sp_spat = [ps[k]["spatial_150m_roc_auc"] for k, _ in sp_order]
    sp_temp = [ps[k]["temporal_year_roc_auc"] for k, _ in sp_order]
    ax.axvline(0.5, color=CRIMSON, ls=":", lw=1.0, alpha=0.8)
    ax.axvline(0.7, color=MOSS, ls="--", lw=0.8, alpha=0.5)
    ax.barh(y_pos + 0.16, sp_spat, height=0.28, color=MOSS, alpha=0.92, label="Espacial 150 m")
    ax.barh(y_pos - 0.16, sp_temp, height=0.28, color=TERRACOTTA, alpha=0.92, label="Temporal anual")
    for yp, vs, vt in zip(y_pos, sp_spat, sp_temp):
        ax.text(
            vs + 0.020, yp + 0.16, fmt_es(vs), va="center",
            fontfamily=_sans_family("bold"), fontsize=6.1, fontweight="bold", color=MOSS,
            bbox=dict(facecolor=BG, edgecolor="none", pad=0.6), zorder=6,
        )
        ax.text(
            vt + 0.020, yp - 0.16, fmt_es(vt), va="center",
            fontfamily=_sans_family("bold"), fontsize=6.1, fontweight="bold", color=TERRACOTTA,
            bbox=dict(facecolor=BG, edgecolor="none", pad=0.6), zorder=6,
        )
    ax.set_yticks(y_pos)
    ax.set_yticklabels([lbl for _, lbl in sp_order], fontfamily=_serif_family(style="italic"), fontstyle="italic", fontsize=7.2, color=INK)
    ax.set_xlim(0.0, 1.12)
    ax.set_ylim(-0.75, 3.60)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=8.2, color=INK, loc="left", pad=5)
    ax.set_xlabel("ROC-AUC (Mann-Whitney U)", fontfamily=_sans_family(), fontsize=6.5, color=MUTED)
    ax.tick_params(labelsize=6.2, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.7, loc="lower right")
    return ax


def plot_fn_anatomy(fig, rect, data: Dict[str, object], title: str = "A. Anatomía de 49 falsos negativos (< 25 %)"):
    ax = fig.add_axes(rect, facecolor=BG)
    fn = data["report"]["false_negative_limiting_factors"]
    fn_items = [
        ("Lluvia API-25\n(ERA5-Land)", fn["Lluvia API-25 (ERA5)"], TERRACOTTA),
        ("Huésped vegetal\n(MFE25/IDEM)", fn["Huésped vegetal (MFE/IDEM)"], MOSS),
        ("Choque térmico\n(ERA5-Land)", fn["Choque térmico (ERA5)"], OCEAN),
        ("Altitud\n(MDT05)", fn["Altitud (MDT05)"], MUTED),
    ]
    fy = np.arange(len(fn_items))[::-1]
    total_fn = sum(v for _, v, _ in fn_items)
    for y_i, (flbl, fval, fcol) in zip(fy, fn_items):
        ax.barh(y_i, fval, height=0.50, color=fcol, alpha=0.92)
        pct = 100.0 * fval / max(total_fn, 1)
        ax.text(fval + 0.9, y_i, f"{fval} ({pct:.0f} %)", va="center", fontfamily=_sans_family("bold"), fontsize=6.3, fontweight="bold", color=fcol)
    ax.set_yticks(fy)
    ax.set_yticklabels([f[0] for f in fn_items], fontfamily=_sans_family(), fontsize=6.5, color=SOFT)
    ax.set_xlim(0, 44)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=8.2, color=INK, loc="left", pad=5)
    ax.set_xlabel("Citas bajo umbral 25 %", fontfamily=_sans_family(), fontsize=6.6, color=MUTED)
    ax.tick_params(labelsize=6.2, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    return ax


def plot_regime_progression(fig, rect, data: Dict[str, object], title: str = "A. Progresión experimental [A] a [D] (LOYO 16 años)"):
    ax = fig.add_axes(rect, facecolor=BG)
    cmp = data["aemet_study"]["comparison"]
    zs = cmp["A_zero_shot_era5"]
    eb = cmp["B_loyo_era5"]
    cf = cmp["C_aemet_fused_prev_cfg"]
    ad = cmp["D_aemet_fused_loyo_shock"]

    m_lbls = ["Temp.\nanual", "Temp.\nintraaño", "Acoplado\n(150 m)", "Tasa FN\n(< 25 %)"]
    zs_v = [zs["temp_year_auc"], zs["temp_aut_auc"], zs["coupled_auc"], zs["fn_rate_pct"] / 100.0]
    eb_v = [eb["temp_year_auc"], eb["temp_aut_auc"], eb["coupled_auc"], eb["fn_rate_pct"] / 100.0]
    cf_v = [cf["temp_year_auc"], cf["temp_aut_auc"], cf["coupled_auc"], cf["fn_rate_pct"] / 100.0]
    ad_v = [ad["temp_year_auc"], ad["temp_aut_auc"], ad["coupled_auc"], ad["fn_rate_pct"] / 100.0]

    mx = np.arange(4)
    wb = 0.19
    ax.bar(mx - 1.5 * wb, zs_v, width=wb, color="#C2BCB0", alpha=0.92, label="[A] Sin calibrar ERA5")
    ax.bar(mx - 0.5 * wb, eb_v, width=wb, color=OCEAN, alpha=0.84, label="[B] LOYO ERA5")
    ax.bar(mx + 0.5 * wb, cf_v, width=wb, color=OCHRE, alpha=0.86, label="[C] AEMET + ERA5")
    ax.bar(mx + 1.5 * wb, ad_v, width=wb, color=TERRACOTTA, alpha=0.96, label="[D] AEMET + LOYO")

    for i_b in range(4):
        if i_b < 3:
            ax.text(mx[i_b] - 1.5 * wb, zs_v[i_b] + 0.014, fmt_es(zs_v[i_b], 2), ha="center", fontfamily=_sans_family(), fontsize=5.1, color=MUTED)
            ax.text(mx[i_b] + 1.5 * wb, ad_v[i_b] + 0.014, fmt_es(ad_v[i_b], 3), ha="center", fontfamily=_sans_family("bold"), fontsize=5.4, fontweight="bold", color=TERRACOTTA)
        else:
            ax.text(mx[i_b] - 1.5 * wb, zs_v[i_b] + 0.014, f"{zs['fn_rate_pct']:.0f}%", ha="center", fontfamily=_sans_family(), fontsize=5.2, color=MUTED)
            ax.text(mx[i_b] + 1.5 * wb, ad_v[i_b] + 0.014, f"{ad['fn_rate_pct']:.0f}%", ha="center", fontfamily=_sans_family("bold"), fontsize=5.6, fontweight="bold", color=TERRACOTTA)

    ax.axvline(2.5, color=BORDER, ls="--", lw=0.8)
    ax.text(3.0, 0.65, "Menor\nes mejor", ha="center", fontfamily=_sans_family("normal", "italic"), fontstyle="italic", fontsize=5.8, color=TERRACOTTA)
    ax.set_xticks(mx)
    ax.set_xticklabels(m_lbls, fontfamily=_sans_family(), fontsize=6.3, color=SOFT)
    ax.set_ylim(0.0, 0.99)
    ax.set_ylabel("ROC-AUC / fracción FN", fontfamily=_sans_family(), fontsize=6.6, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=8.2, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=6.1, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.3, loc="upper right", ncol=2)
    return ax


def plot_ablation_dynamic_and_modules(fig, rect, data: Dict[str, object], title: str = "A. Caída en ROC-AUC al retirar componente"):
    """Plot delta ROC-AUC when removing each dynamic variable or AI system module."""
    ax = fig.add_axes(rect, facecolor=BG)
    dyn = data["ablation"]["dynamic_ablation"]
    mods = data["ablation"]["module_ablation"]

    items = [
        ("Sin calibración LOYO", mods[2]["delta_temp_aut_auc"], "intraaño (FN -> 57,1 %)", CRIMSON),
        ("Sin temp. suelo (5 d)", dyn[0]["delta_temp_year_auc"], "anual (aislada 0,750)", TERRACOTTA),
        ("Sin GPS bayesiano (N = 64)", mods[3]["delta_unseen_auc"], "no vistas (0,751 -> 0,715)", MOSS),
        ("Sin choque térmico (8–22 d)", dyn[3]["delta_temp_aut_auc"], "intraaño (#1: 0,616)", OCHRE),
        ("Sin downscaling 3D", mods[0]["delta_temp_aut_auc"], "intraaño", OCEAN),
        ("Sin fusión AEMET", mods[1]["delta_temp_aut_auc"], "intraaño (acop. -0,005)", OCEAN),
        ("Sin humedad edáfica", dyn[1]["delta_temp_aut_auc"], "intraaño (aislada 0,585)", MUTED),
        ("Sin lluvia API-25", dyn[2]["delta_temp_aut_auc"], "intraaño (FN +2,2 %)", MUTED),
    ]
    items_rev = list(reversed(items))
    y_pos = np.arange(len(items_rev))
    vals = [it[1] for it in items_rev]
    cols = [it[3] for it in items_rev]

    ax.axvline(0.0, color=INK, lw=0.8, alpha=0.6)
    ax.barh(y_pos, vals, height=0.56, color=cols, alpha=0.90)
    for yp, (lbl, val, note, col) in zip(y_pos, items_rev):
        if val < 0:
            ax.text(
                val - 0.002, yp, f"{fmt_signed_es(val)}",
                va="center", ha="right", fontfamily=_sans_family("bold"), fontsize=5.7, fontweight="bold", color=col,
            )
            ax.text(
                0.002, yp, note,
                va="center", ha="left", fontfamily=_sans_family(), fontsize=5.3, color=SOFT,
                bbox=dict(facecolor=BG, edgecolor="none", pad=0.3),
            )
        else:
            ax.text(
                val + 0.002, yp, f"{fmt_signed_es(val)} {note}",
                va="center", ha="left", fontfamily=_sans_family(), fontsize=5.3, color=SOFT,
            )
    ax.set_yticks(y_pos)
    ax.set_yticklabels([it[0] for it in items_rev], fontfamily=_sans_family(), fontsize=6.0, color=INK)
    ax.set_xlim(-0.114, 0.068)
    ax.set_ylim(-0.6, len(items_rev) - 0.3)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=8.0, color=INK, loc="left", pad=5)
    ax.set_xlabel("Cambio en ROC-AUC al retirar ($\\Delta$AUC)", fontfamily=_sans_family(), fontsize=6.4, color=MUTED)
    ax.tick_params(labelsize=5.9, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    return ax


def plot_morcuera_pins_map(fig, rect, data: Dict[str, object], title: str = "A. Mapa real de La Morcuera y Lozoya (IGN MDT05)"):
    ax = fig.add_axes(rect)
    loz_grid = data["loz_grid"]
    dem = data["loz_layers"]["dem"]
    pins = data["morcuera_demo"]["pins"]

    ls = LightSource(azdeg=315, altdeg=40)
    cmap_terr = LinearSegmentedColormap.from_list("morc_terr", ["#ECE7D8", "#C8D1B8", "#8BA682", "#C99F78", "#E5DCD0"])
    rgb = ls.shade(dem, cmap=cmap_terr, vert_exag=2.4, blend_mode="soft")
    extent = [loz_grid.min_x / 1000.0, loz_grid.max_x / 1000.0, loz_grid.min_y / 1000.0, loz_grid.max_y / 1000.0]
    ax.imshow(rgb, extent=extent, origin="upper", aspect="auto")
    xs = np.linspace(extent[0], extent[1], dem.shape[1])
    ys = np.linspace(extent[3], extent[2], dem.shape[0])
    cs = ax.contour(xs, ys, dem, levels=[1100, 1400, 1700, 2000], colors="#4A4843", linewidths=0.42, alpha=0.45)
    ax.clabel(cs, fmt="%d m", fontsize=5.2, colors="#4A4843", inline_spacing=1.5)

    plotted_groups = [
        ("P1 / P2 / P6\n(Pinar 1.552 m)", pins[0]["row"], pins[0]["col"], OCEAN, (8, 16)),
        ("P3 (Aparcamiento\n1.781 m)", pins[2]["row"], pins[2]["col"], CRIMSON, (10, -24)),
        ("P4 (Cresta\n2.129 m)", pins[3]["row"], pins[3]["col"], CRIMSON, (-18, 16)),
        ("P5 (Embalse\n920 m)", pins[4]["row"], pins[4]["col"], CRIMSON, (-54, 18)),
    ]
    for lbl_p, r_p, c_p, col_p, offset_xy in plotted_groups:
        xu, yu = loz_grid.rowcol_to_xy(int(r_p), int(c_p))
        kx, ky = xu / 1000.0, yu / 1000.0
        ax.scatter([kx], [ky], s=44, c=col_p, edgecolors=BG, linewidths=0.9, zorder=6)
        ax.annotate(
            lbl_p, xy=(kx, ky), xytext=offset_xy, textcoords="offset points",
            fontfamily=_sans_family("bold"), fontsize=5.4, fontweight="bold", color=INK,
            bbox=dict(boxstyle="round,pad=0.20", facecolor=BG, edgecolor=col_p, lw=0.75, alpha=0.95),
            arrowprops=dict(arrowstyle="-", color=col_p, lw=0.7), zorder=7,
        )
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.9, color=INK, pad=5, loc="left")
    ax.set_xlabel("UTM X (km, EPSG:25830)", fontfamily=_sans_family(), fontsize=6.3, color=MUTED)
    ax.set_ylabel("UTM Y (km)", fontfamily=_sans_family(), fontsize=6.3, color=MUTED)
    ax.tick_params(labelsize=5.9, colors=MUTED)
    return ax


def plot_morcuera_corruption_bars(fig, rect, data: Dict[str, object], title: str = "B. Probabilidad P(corrupción) por chincheta"):
    ax = fig.add_axes(rect, facecolor=BG)
    pins = data["morcuera_demo"]["pins"]
    pins_rev = list(reversed(pins))
    y_pos = np.arange(len(pins_rev))
    vals = [float(p["corruption_prob_pct"]) for p in pins_rev]
    cols = [MOSS if p["decision"] == "confiable" else (OCHRE if p["decision"] == "revision" else CRIMSON) for p in pins_rev]
    short_names = {
        "P1": "P1 · Pinar (validador)",
        "P2": "P2 · Pinar sin foto",
        "P3": "P3 · Asfalto aparcamiento",
        "P4": "P4 · Cresta helada",
        "P5": "P5 · Agua de embalse",
        "P6": "P6 · EXIF falso + CV",
    }
    dec_map = {"confiable": "Confiable", "revision": "Revisión", "cuarentena": "Cuarentena"}
    labels = [short_names.get(p["id"], p["id"]) for p in pins_rev]

    ax.axvline(15.0, color=MOSS, ls="--", lw=0.9, alpha=0.85, zorder=2)
    ax.axvline(45.0, color=CRIMSON, ls="--", lw=0.9, alpha=0.85, zorder=2)
    ax.barh(y_pos, vals, height=0.58, color=cols, edgecolor=INK, linewidth=0.45, alpha=0.90, zorder=3)

    for yp, v, p_item, col in zip(y_pos, vals, pins_rev, cols):
        dec_txt = dec_map.get(p_item["decision"], p_item["decision"])
        x_txt = v + 2.0 if v < 65.0 else v - 2.0
        ha_txt = "left" if v < 65.0 else "right"
        fg_txt = col if v < 65.0 else BG
        ax.text(
            x_txt, yp, f"{fmt_es(v, 1)} % ({dec_txt})",
            va="center", ha=ha_txt, fontfamily=_sans_family("bold"), fontsize=5.7, fontweight="bold", color=fg_txt, zorder=5,
        )

    low_lbl = "Revisión" if ACTIVE_EDITION == "public" else "15 %"
    hi_lbl = "Cuarentena" if ACTIVE_EDITION == "public" else "45 %"
    ax.text(14.0, len(pins_rev) - 0.35, low_lbl, fontfamily=_sans_family("bold"), fontsize=5.5, color=MOSS, ha="right", va="bottom")
    ax.text(46.0, len(pins_rev) - 0.35, hi_lbl, fontfamily=_sans_family("bold"), fontsize=5.5, color=CRIMSON, ha="left", va="bottom")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontfamily=_sans_family(), fontsize=6.0, color=INK)
    ax.set_xlim(0.0, 108.0)
    ax.set_ylim(-0.6, len(pins_rev) - 0.1)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.9, color=INK, loc="left", pad=5)
    ax.set_xlabel("P(corrupción) estimada (%)", fontfamily=_sans_family(), fontsize=6.3, color=MUTED)
    ax.tick_params(labelsize=5.9, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    return ax


_BENCH_SHORT_NAMES = {
    "random_baseline": "Azar (base nula)",
    "basic_heuristic": "Heurística cota y mes",
    "mfe25_host_only": "Solo huésped MFE25",
    "logreg_era5_raw": "Regresión logística ERA5",
    "random_forest_loyo": "Random Forest LOYO",
    "gradient_boosting_loyo": "Gradient Boosting LOYO",
    "boletaria_hybrid_loyo": "Boletáculo® v0.2",
    "boletaria_hybrid_gps_n64": "Boletáculo® v0.3 + GPS",
}

_BENCH_DISPLAY_NAMES = {
    "random_baseline": "Azar uniforme (base nula)",
    "basic_heuristic": "Heurística simple (cota y mes)",
    "mfe25_host_only": "Solo huésped arbóreo (MFE25)",
    "logreg_era5_raw": "Regresión logística sobre ERA5-Land",
    "random_forest_loyo": "Random Forest (LOYO, 18 variables)",
    "gradient_boosting_loyo": "Gradient Boosting (LOYO, 18 variables)",
    "boletaria_hybrid_loyo": "Boletáculo® v0.2 (MDT05 + AEMET + LOYO)",
    "boletaria_hybrid_gps_n64": "Boletáculo® v0.3 + GPS privado (N = 64)",
}


def plot_benchmark_auc_bars(fig, rect, data: Dict[str, object], title: str = "A. ROC-AUC LOYO (anual, intraaño y acoplado)", use_math: bool = True):
    ax = fig.add_axes(rect, facecolor=BG)
    models = list(reversed(data["benchmarks"]["models"]))
    y_pos = np.arange(len(models))
    yr_v = [float(m["temp_year_auc"]) for m in models]
    au_v = [float(m["temp_aut_auc"]) for m in models]
    cp_v = [float(m["coupled_auc"]) for m in models]
    labels = [_BENCH_SHORT_NAMES.get(m["id"], m["name"]) for m in models]

    ax.axvline(0.500, color=CRIMSON, ls=":", lw=0.95, alpha=0.85, label="Azar (0,500)")
    ax.barh(y_pos + 0.24, yr_v, height=0.22, color=MOSS, alpha=0.92, label="Temporal anual")
    ax.barh(y_pos, au_v, height=0.22, color=TERRACOTTA, alpha=0.92, label="Intraaño (sept–dic)")
    lbl_cp = "Acoplado I = H × F" if use_math else "Combinado (dónde y cuándo)"
    ax.barh(y_pos - 0.24, cp_v, height=0.22, color=OCEAN, alpha=0.85, label=lbl_cp)

    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontfamily=_sans_family(), fontsize=5.7, color=INK)
    ax.set_xlim(0.42, 0.87)
    ax.set_ylim(-0.55, len(models) - 0.35)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.8, color=INK, loc="left", pad=5)
    ax.set_xlabel("ROC-AUC fuera de muestra (LOYO 16 años)", fontfamily=_sans_family(), fontsize=6.1, color=MUTED)
    ax.tick_params(labelsize=5.8, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.1, loc="upper right")
    return ax


def plot_benchmark_overfit_fn(fig, rect, data: Dict[str, object], title: str = "B. Sobreajuste y tasa de falsos negativos"):
    ax = fig.add_axes(rect, facecolor=BG)
    models = list(reversed(data["benchmarks"]["models"]))
    y_pos = np.arange(len(models))
    gaps = [float(m.get("overfit_gap_auc") or 0.0) * 100.0 for m in models]
    fns = [float(m["fn_rate_pct"]) for m in models]

    ax.axvline(0.0, color=INK, lw=0.7)
    ax.barh(y_pos + 0.16, fns, height=0.30, color=OCHRE, alpha=0.90, label="Falsos negativos (< 25 %)")
    ax.barh(y_pos - 0.16, gaps, height=0.30, color=CRIMSON, alpha=0.88, label="Brecha sobreajuste × 100")

    for yp, fn_v, gp_v in zip(y_pos, fns, gaps):
        ax.text(max(fn_v, 0.0) + 1.5, yp + 0.16, f"{fmt_es(fn_v, 1)} %", va="center", fontfamily=_sans_family("bold"), fontsize=5.2, fontweight="bold", color=INK)
        if abs(gp_v) >= 0.5:
            ax.text(gp_v + 1.5, yp - 0.16, f"{fmt_signed_es(gp_v / 100.0, 3)}", va="center", fontfamily=_sans_family("bold"), fontsize=5.1, fontweight="bold", color=CRIMSON)

    ax.set_yticks(y_pos)
    ax.set_yticklabels(["" for _ in models])
    ax.set_xlim(-4.0, 114.0)
    ax.set_ylim(-0.55, len(models) - 0.35)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.8, color=INK, loc="left", pad=5)
    ax.set_xlabel("Tasa FN (%) y brecha AUC × 100", fontfamily=_sans_family(), fontsize=6.1, color=MUTED)
    ax.tick_params(labelsize=5.8, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.1, loc="lower right")
    return ax


def draw_benchmark_table(ax, y_top: float, data: Dict[str, object], row_step: float = 0.0245) -> float:
    """Draw comparative multi-model LOYO benchmark table in strict sentence case and return bottom y."""
    models = data["benchmarks"]["models"]
    tbl_h = 0.032 + len(models) * row_step + 0.008
    draw_card(ax, 0.068, y_top - tbl_h, 0.864, tbl_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y_top - 0.025), 0.864, 0.025, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y_top - 0.025, y_top - 0.025], color=BORDER, lw=0.7)

    cx = [0.078, 0.382, 0.456, 0.534, 0.614, 0.696, 0.774, 0.838]
    hdrs = ["Modelo evaluado (LOYO 16 años)", "Anual", "Intraaño", "Acop.", "FN < 25 %", "Brecha", "Tiempo (s)", "Sobreajuste"]
    for x_c, ht in zip(cx, hdrs):
        ax.text(x_c, y_top - 0.0125, ht, fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold", color=MUTED, va="center")

    ry = y_top - 0.040
    for idx_m, m in enumerate(models):
        if idx_m > 0:
            ax.plot([0.076, 0.924], [ry + row_step * 0.50, ry + row_step * 0.50], color="#EFECE3", lw=0.5)
        is_bol = m["id"].startswith("boletaria_")
        if is_bol:
            ax.add_patch(Rectangle((0.070, ry - row_step * 0.44), 0.860, row_step * 0.88, facecolor=WARM, edgecolor="none", alpha=0.88))
        wt = "bold" if is_bol else "normal"
        col_name = TERRACOTTA if m["id"] == "boletaria_hybrid_loyo" else (MOSS if m["id"] == "boletaria_hybrid_gps_n64" else INK)
        gap_v = float(m.get("overfit_gap_auc") or 0.0)
        gap_txt = "—" if m["train_coupled_auc"] is None else fmt_signed_es(gap_v, 3)
        risk_short = {
            "random_baseline": "Nulo (azar)",
            "basic_heuristic": "Bajo (rígido)",
            "mfe25_host_only": "Bajo (estático)",
            "logreg_era5_raw": "Moderado",
            "random_forest_loyo": "Alto (mem.)",
            "gradient_boosting_loyo": "Muy alto",
            "boletaria_hybrid_loyo": "Muy bajo",
            "boletaria_hybrid_gps_n64": "Muy bajo",
        }.get(m["id"], m["overfit_risk"])

        ax.text(cx[0], ry, _BENCH_DISPLAY_NAMES.get(m["id"], m["name"]), fontfamily=_sans_family(wt), fontsize=6.35, fontweight=wt, color=col_name, va="center")
        ax.text(cx[1], ry, fmt_es(m["temp_year_auc"]), fontfamily=_sans_family(wt), fontsize=6.5, fontweight=wt, color=MOSS if is_bol else SOFT, va="center")
        ax.text(cx[2], ry, fmt_es(m["temp_aut_auc"]), fontfamily=_sans_family(wt), fontsize=6.5, fontweight=wt, color=TERRACOTTA if is_bol else SOFT, va="center")
        cpl_txt = fmt_es(m["coupled_auc"]) + ("*" if m["id"] == "boletaria_hybrid_gps_n64" else "")
        ax.text(cx[3], ry, cpl_txt, fontfamily=_sans_family(wt), fontsize=6.5, fontweight=wt, color=OCEAN if is_bol else SOFT, va="center")
        fn_col = CRIMSON if m["fn_rate_pct"] > 30 else (MOSS if is_bol else SOFT)
        ax.text(cx[4], ry, f"{fmt_es(m['fn_rate_pct'], 1)} %", fontfamily=_sans_family("bold"), fontsize=6.4, fontweight="bold", color=fn_col, va="center")
        ax.text(cx[5], ry, gap_txt, fontfamily=_sans_family("bold" if gap_v > 0.10 else "normal"), fontsize=6.3, fontweight="bold" if gap_v > 0.10 else "normal", color=CRIMSON if gap_v > 0.10 else MUTED, va="center")
        ax.text(cx[6], ry, fmt_es(m["runtime_s"], 2), fontfamily=_sans_family(), fontsize=6.2, color=MUTED, va="center")
        ax.text(cx[7], ry, risk_short, fontfamily=_sans_family("bold" if is_bol or gap_v > 0.10 else "normal"), fontsize=6.1, fontweight="bold" if is_bol or gap_v > 0.10 else "normal", color=MOSS if is_bol else (CRIMSON if gap_v > 0.10 else MUTED), va="center")
        ry -= row_step
    return y_top - tbl_h


def plot_climate_sensitivity_curves(fig, rect_rain, rect_temp, data: Dict[str, object], use_math: bool = True):
    """Plot 1D rainfall and temperature sensitivity sweeps with WeatherNext 3 & ERA5 zones."""
    cs = data["v04_studies"]["climate_sensitivity"]
    rs = cs["rain_sweep"]
    ts = cs["temp_sweep"]

    ax_r = fig.add_axes(rect_rain, facecolor=BG)
    rx = [r["rain_delta_pct"] for r in rs]
    ry_yr = [r["temp_year_auc"] for r in rs]
    ry_au = [r["temp_aut_auc"] for r in rs]
    ry_fn = [r["fn_rate_pct"] / 100.0 for r in rs]
    ax_r.axvspan(-15, 15, color=OCEAN, alpha=0.10, label="Banda WeatherNext 3 (±15 %)")
    ax_r.axvspan(-50, -30, color=CRIMSON, alpha=0.08, label="Déficit orográfico ERA5-Land")
    ax_r.axvline(0, color=MOSS, ls=":", lw=1.0)
    ax_r.plot(rx, ry_yr, color=MOSS, lw=1.9, marker="o", ms=3.8, label="AUC anual")
    ax_r.plot(rx, ry_au, color=TERRACOTTA, lw=1.9, marker="s", ms=3.6, label="AUC intraaño")
    ax_r.plot(rx, ry_fn, color=OCHRE, lw=1.4, ls="--", marker="^", ms=3.5, label="Tasa FN (< 25 %)")
    ax_r.set_title("A. Sensibilidad al sesgo pluviométrico", fontfamily=_serif_family(), fontsize=8.0, color=INK, loc="left", pad=5)
    ax_r.set_xlabel("Error de lluvia (%)" if not use_math else "Perturbación pluviométrica $\\Delta P$ (%)", fontfamily=_sans_family(), fontsize=6.4, color=MUTED)
    ax_r.set_ylabel("ROC-AUC / fracción FN", fontfamily=_sans_family(), fontsize=6.4, color=MUTED)
    ax_r.set_ylim(0.15, 0.85)
    ax_r.tick_params(labelsize=6.0, colors=MUTED)
    ax_r.spines["top"].set_visible(False)
    ax_r.spines["right"].set_visible(False)
    ax_r.grid(True, color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax_r.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.0, loc="center right")

    ax_t = fig.add_axes(rect_temp, facecolor=BG)
    tx = [t["temp_delta_c"] for t in ts]
    ty_yr = [t["temp_year_auc"] for t in ts]
    ty_au = [t["temp_aut_auc"] for t in ts]
    ty_fn = [t["fn_rate_pct"] / 100.0 for t in ts]
    ax_t.axvspan(-0.5, 0.5, color=OCEAN, alpha=0.10, label="Station heads 5 km (±0,5 °C)")
    ax_t.axvline(0, color=MOSS, ls=":", lw=1.0)
    ax_t.plot(tx, ty_yr, color=MOSS, lw=1.9, marker="o", ms=3.8, label="AUC anual")
    ax_t.plot(tx, ty_au, color=TERRACOTTA, lw=1.9, marker="s", ms=3.6, label="AUC intraaño")
    ax_t.plot(tx, ty_fn, color=CRIMSON, lw=1.5, ls="--", marker="^", ms=3.6, label="Tasa FN (< 25 %)")
    ax_t.annotate(f"FN {fmt_es(ty_fn[0]*100, 1)} %", xy=(tx[0], ty_fn[0]), xytext=(tx[0] + 0.35, ty_fn[0] + 0.06),
                  fontfamily=_sans_family("bold"), fontsize=5.5, fontweight="bold", color=CRIMSON)
    ax_t.set_title("B. Sensibilidad al error térmico de rejilla", fontfamily=_serif_family(), fontsize=8.0, color=INK, loc="left", pad=5)
    ax_t.set_xlabel("Error térmico (°C)" if not use_math else "Sesgo térmico $\\Delta T$ (°C)", fontfamily=_sans_family(), fontsize=6.4, color=MUTED)
    ax_t.set_ylim(0.15, 0.85)
    ax_t.tick_params(labelsize=6.0, colors=MUTED)
    ax_t.spines["top"].set_visible(False)
    ax_t.spines["right"].set_visible(False)
    ax_t.grid(True, color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax_t.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.0, loc="center right")
    return ax_r, ax_t


def plot_climate_sensitivity_heatmap(fig, rect, data: Dict[str, object], title: str = "C. Rejilla 2D: AUC intraaño y tasa FN (%)"):
    """Plot 6x7 sensitivity heatmap across rainfall and temperature perturbations."""
    cs = data["v04_studies"]["climate_sensitivity"]
    grid = cs["grid_2d"]
    rain_lbls = [f"{r:+d}%" for r in cs["rain_deltas_pct"]]
    temp_lbls = [f"{t:+.1f}°" for t in cs["temp_deltas_c"]]
    mat = np.array([[cell["temp_aut_auc"] for cell in row] for row in grid], dtype=float)
    fn_mat = np.array([[cell["fn_rate_pct"] for cell in row] for row in grid], dtype=float)

    ax = fig.add_axes(rect, facecolor=BG)
    cmap_ed = LinearSegmentedColormap.from_list("ed_heat", ["#F4D9CE", "#F3EFE5", "#A5C4AE", "#3B5B46"])
    ax.imshow(mat, cmap=cmap_ed, aspect="auto", vmin=0.565, vmax=0.648)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            val = mat[i, j]
            fnv = fn_mat[i, j]
            tc = INK if val < 0.628 else BG
            ax.text(j, i - 0.14, fmt_es(val, 3), ha="center", va="center", fontfamily=_sans_family("bold"), fontsize=5.1, fontweight="bold", color=tc)
            ax.text(j, i + 0.22, f"{fnv:.0f}%", ha="center", va="center", fontfamily=_sans_family(), fontsize=4.5, color=tc, alpha=0.88)

    ax.add_patch(Rectangle((1.5, 1.5), 3.0, 3.0, fill=False, edgecolor=OCEAN, lw=1.6, ls="--"))
    ax.set_xticks(np.arange(len(temp_lbls)))
    ax.set_xticklabels(temp_lbls, fontfamily=_sans_family(), fontsize=5.7, color=INK)
    ax.set_yticks(np.arange(len(rain_lbls)))
    ax.set_yticklabels(rain_lbls, fontfamily=_sans_family(), fontsize=5.7, color=INK)
    ax.set_xlabel("Sesgo térmico (°C) [marco azul = WeatherNext 3]", fontfamily=_sans_family(), fontsize=5.9, color=MUTED)
    ax.set_ylabel("Sesgo de lluvia (%)", fontfamily=_sans_family(), fontsize=5.9, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=8.0, color=INK, loc="left", pad=5)
    return ax


def plot_federated_privacy_curve(fig, rect, data: Dict[str, object], title: str = "A. Privacidad frente a precisión (DP-FedAvg, K = 5)", use_math: bool = True):
    """Plot No-Fed vs DP-FedAvg across privacy budgets."""
    fl = data["v04_studies"]["federated_learning"]
    nofed = fl["no_federated_prior"]
    rows = fl["dp_fedavg_results"]

    x_labels = ["Sin federar\n(v0.1)", "Muy estricta\n(nivel 1)", "Alta\n(nivel 3)", "Óptima\n(nivel 8)", "Sin ruido\n(límite)"]
    if use_math:
        x_labels = ["Sin fed.", "$\\epsilon=1.0$", "$\\epsilon=3.0$", "$\\epsilon=8.0$", "$\\epsilon=\\infty$"]
    x = np.arange(len(x_labels))
    yr_vals = [nofed["temp_year_auc"]] + [r["temp_year_auc"] for r in rows]
    yr_stds = [0.0] + [r["temp_year_auc_std"] for r in rows]
    cp_vals = [nofed["coupled_auc"]] + [r["coupled_auc"] for r in rows]
    fn_vals = [nofed["fn_rate_pct"] / 100.0] + [r["fn_rate_pct"] / 100.0 for r in rows]

    ax = fig.add_axes(rect, facecolor=BG)
    ax.errorbar(x, yr_vals, yerr=yr_stds, color=MOSS, lw=2.0, marker="o", ms=4.5, capsize=3, label="AUC temporal anual")
    ax.plot(x, cp_vals, color=OCEAN, lw=1.7, ls="--", marker="s", ms=3.8, label="AUC acoplado global")
    ax.plot(x, fn_vals, color=TERRACOTTA, lw=1.4, ls=":", marker="^", ms=3.8, label="Fracción FN (< 25 %)")

    for xi, yv in zip(x, yr_vals):
        y_off = yv - 0.056 if yv < 0.68 else yv + 0.024
        ax.text(xi, y_off, fmt_es(yv, 3), ha="center", fontfamily=_sans_family("bold"), fontsize=5.5, fontweight="bold", color=MOSS,
                bbox=dict(facecolor=BG, edgecolor="none", pad=0.4), zorder=6)

    ax.set_xticks(x)
    ax.set_xticklabels(x_labels, fontfamily=_sans_family(), fontsize=5.7, color=INK)
    ax.set_ylim(0.15, 0.80)
    ax.set_ylabel("ROC-AUC LOYO / fracción FN", fontfamily=_sans_family(), fontsize=6.4, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.9, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=6.0, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.2, loc="center right")
    return ax


def draw_vision_architecture_diagram(fig, rect, title: str = "A. Arquitectura dual anti-olvido de Boletáculo® Vision v1.0"):
    """Draw a clean vector schematic of ConvNeXt-Base + dual-l2sp + IberianAdapterHead + Safety Gate."""
    ax = fig.add_axes(rect, facecolor=BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.0, 0.99, title, fontfamily=_serif_family(), fontsize=7.9, color=INK, va="top")

    def _box(x0, y0, bw, bh, lbl, sub, fc=CARD, ec=BORDER, tc=INK, sc=MUTED):
        p = FancyBboxPatch((x0, y0), bw, bh, boxstyle="round,pad=0.008,rounding_size=0.018", facecolor=fc, edgecolor=ec, lw=0.95)
        ax.add_patch(p)
        ax.text(x0 + bw * 0.5, y0 + bh * 0.64, lbl, fontfamily=_sans_family("bold"), fontsize=5.6, fontweight="bold", color=tc, ha="center", va="center")
        if sub:
            ax.text(x0 + bw * 0.5, y0 + bh * 0.28, sub, fontfamily=_sans_family(), fontsize=4.8, color=sc, ha="center", va="center")

    def _arr(x1, y1, x2, y2, col=TERRACOTTA):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=col, lw=1.1, shrinkA=1, shrinkB=1))

    # Trunk flow: Input -> Stem+S0..S2 -> Stage 3 -> GAP 1024-D
    _box(0.01, 0.36, 0.16, 0.28, "Foto 224×224", "iNat Iberia/Med\n+ Cámara móvil", fc=WARM, ec=BORDER)
    _arr(0.178, 0.50, 0.222, 0.50, INK)
    _box(0.225, 0.34, 0.20, 0.32, "Stem + Stages 0–2", "ConvNeXt-Base\n(Congelados)", fc="#EEF2EF", ec=MOSS, tc=MOSS)
    _arr(0.433, 0.50, 0.475, 0.50, MOSS)
    _box(0.478, 0.34, 0.18, 0.32, "Stage 3 (L2-SP)", "Fine-tuning suave\nλ = 0,01 · 1024-D", fc="#FDF3EE", ec=TERRACOTTA, tc=TERRACOTTA)

    # Branch up: Teacher/Student 2829 Head (KL retention)
    _arr(0.665, 0.59, 0.708, 0.75, OCEAN)
    _box(0.710, 0.64, 0.28, 0.25, "Cabezal Base 2.829 (KL)", "Distilación α = 0,35 vs. Teacher\nPreserva taxonomía general", fc="#EDF3F7", ec=OCEAN, tc=OCEAN)

    # Branch down: IberianAdapterHead (MC Dropout + Temp Scaling + 5x Loss + Gate)
    _arr(0.665, 0.41, 0.708, 0.25, CRIMSON)
    _box(0.710, 0.10, 0.28, 0.44, "IberianAdapterHead (11 clases)", "LN -> 256 -> GELU -> MC Dropout(T=20)\nTemp. Scaling (T=0,914) + CE 5×\n-> Puerta Seguridad post-hoc", fc="#FCF1EF", ec=CRIMSON, tc=CRIMSON, sc=SOFT)
    return ax


def plot_iberian_boletus_field_plate(fig, rect, data: Dict[str, object], title: str = "B. Lámina taxonómica real ibérica (ejemplares verificados)"):
    """Render a 2x4 botanical grid of real Iberian Boletus & dangerous lookalikes."""
    ax_outer = fig.add_axes(rect, facecolor=BG)
    ax_outer.axis("off")
    ax_outer.text(0.0, 0.99, title, fontfamily=_serif_family(), fontsize=7.9, color=INK, va="top")

    vr = data["vision_bench"]["models_on_test_n586"]["boletaculo_vision_dual_l2sp"]
    per_cls = {r["slug"]: r for r in vr["per_class"]}
    samples_dir = DATA_DIR / "validation" / "cv_species_samples"

    plate_specs = [
        ("boletus_aereus", "B. aereus", "Comestible", MOSS, "sample_01.jpg"),
        ("boletus_edulis", "B. edulis", "Comestible", MOSS, "sample_03.jpg"),
        ("boletus_pinophilus", "B. pinophilus", "Comestible", MOSS, "sample_03.jpg"),
        ("boletus_reticulatus", "B. reticulatus", "Comestible", MOSS, "sample_04.jpg"),
        ("rubroboletus_satanas", "R. satanas", "Tóxica", CRIMSON, "sample_01.jpg"),
        ("caloboletus_calopus", "C. calopus", "Amarga", CRIMSON, "sample_01.jpg"),
        ("tylopilus_felleus", "T. felleus", "Amarga", CRIMSON, "sample_01.jpg"),
        ("suillellus_luridus", "S. luridus", "Precaución", OCHRE, "sample_01.jpg"),
    ]

    x0, y0, w_tot, h_tot = rect
    cols, rows = 4, 2
    gx, gy = 0.011, 0.014
    pw = (w_tot - (cols - 1) * gx) / cols
    ph = (h_tot - 0.052 - gy) / rows

    for idx_s, (slug, short_n, cat_lbl, bcol, fname) in enumerate(plate_specs):
        ri = idx_s // cols
        ci = idx_s % cols
        px = x0 + ci * (pw + gx)
        py = y0 + (1 - ri) * (ph + gy)
        # Small inset image axes
        img_h = ph * 0.68
        img_ax = fig.add_axes([px, py + ph - img_h, pw, img_h], facecolor=WARM)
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

        # Caption box directly below each photo on ax_outer coords
        m_cls = per_cls.get(slug, {})
        rec_v = m_cls.get("recall_pct", 0.0)
        f1_v = m_cls.get("f1_pct", 0.0)
        rel_x = (px + pw * 0.5 - x0) / w_tot
        rel_y_top = (py + ph - img_h - 0.004 - y0) / h_tot
        ax_outer.text(rel_x, rel_y_top, short_n, fontfamily=_serif_family("bold", "italic"), fontstyle="italic", fontsize=5.6, fontweight="bold", color=INK, ha="center", va="top")
        ax_outer.text(rel_x, rel_y_top - 0.055, f"{cat_lbl} · Rec {fmt_es(rec_v, 0)}% · F1 {fmt_es(f1_v, 1)}%", fontfamily=_sans_family("bold"), fontsize=4.4, fontweight="bold", color=bcol, ha="center", va="top")
    return ax_outer


def plot_vision_multimodel_benchmark(fig, rect_acc, rect_safe, data: Dict[str, object]):
    """Plot 8-model benchmark on exact n=586 blind test: Top-1/Macro-F1/B. aereus & Safety rejection."""
    ms = data["vision_bench"]["models_on_test_n586"]
    order = [
        ("classical_hsv_sobel_logreg", "HSV+Sobel clásico"),
        ("zero_shot_fungitastic_2829", "Zero-Shot Base (2.829)"),
        ("cosine_prototype_1024d", "Prototipo coseno 1024-D"),
        ("l2_linear_probe_1024d", "Linear Probe L2"),
        ("mlp_uniform_ce_1x", "MLP CE 1× (ablación)"),
        ("boletaculo_vision_head_only", "Vision head-only (5×)"),
        ("boletaculo_vision_dual_l2sp", "Vision dual-l2sp"),
        ("boletaculo_vision_dual_l2sp_safety_gate", "dual-l2sp + Puerta τ"),
    ]
    labels = [lbl for _, lbl in order]
    top1 = [ms[k]["top1_acc_pct"] for k, _ in order]
    mf1 = [ms[k]["macro_f1_pct"] for k, _ in order]
    bae = [ms[k]["boletus_aereus_top1_pct"] for k, _ in order]
    rej = [ms[k]["toxic_rejection_pct"] for k, _ in order]
    fes = [ms[k]["toxic_false_edible_count"] for k, _ in order]

    y = np.arange(len(order))
    h = 0.25
    ax1 = fig.add_axes(rect_acc, facecolor=BG)
    ax1.barh(y + h, top1, height=h, color=MOSS, alpha=0.92, label="Top-1 Global (%)")
    ax1.barh(y, mf1, height=h, color=OCEAN, alpha=0.88, label="Macro-F1 (%)")
    ax1.barh(y - h, bae, height=h, color=TERRACOTTA, alpha=0.94, label="Recall B. aereus (%)")

    for yi, t1, ba in zip(y, top1, bae):
        ax1.text(t1 + 1.2, yi + h, f"{fmt_es(t1, 1)}%", va="center", fontfamily=_sans_family("bold"), fontsize=4.8, fontweight="bold", color=MOSS)
        ax1.text(ba + 1.2, yi - h, f"{fmt_es(ba, 1)}%", va="center", fontfamily=_sans_family("bold"), fontsize=4.8, fontweight="bold", color=TERRACOTTA)

    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontfamily=_sans_family("bold"), fontsize=5.35, color=INK)
    ax1.set_xlim(0, 108)
    ax1.set_xlabel("Tasa en test ciego n = 586 (%)", fontfamily=_sans_family(), fontsize=6.0, color=MUTED)
    ax1.set_title("A. Precisión global, Macro-F1 y rescate B. aereus", fontfamily=_serif_family(), fontsize=7.6, color=INK, loc="left", pad=5)
    ax1.tick_params(labelsize=5.5, colors=MUTED)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax1.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=4.7, loc="lower right")

    ax2 = fig.add_axes(rect_safe, facecolor=BG)
    cols_r = [CRIMSON if fe >= 5 else (OCHRE if fe >= 3 else MOSS) for fe in fes]
    ax2.barh(y, rej, height=0.56, color=cols_r, alpha=0.90)
    for yi, rj, fe in zip(y, rej, fes):
        ax2.text(min(99.6, rj) + 0.6, yi, f"{fmt_es(rj, 1)}% ({fe} FE)", va="center", fontfamily=_sans_family("bold"), fontsize=4.9, fontweight="bold", color=INK)
    ax2.axvline(100.0, color=MOSS, ls="--", lw=0.8, alpha=0.6)
    ax2.set_yticks(y)
    ax2.set_yticklabels([""] * len(order))
    ax2.set_xlim(50, 114)
    ax2.set_xlabel("Rechazo especies peligrosas/amargas (% · FE = falsos comest.)", fontfamily=_sans_family(), fontsize=5.8, color=MUTED)
    ax2.set_title("B. Seguridad alimentaria (n = 178 peligrosas)", fontfamily=_serif_family(), fontsize=7.6, color=INK, loc="left", pad=5)
    ax2.tick_params(labelsize=5.5, colors=MUTED)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    return ax1, ax2


def plot_vision_confusion_matrix(fig, rect, data: Dict[str, object], title: str = "A. Matriz de confusión 11×11 (dual-l2sp, n = 586)"):
    """Plot annotated 11x11 confusion matrix highlighting edible vs dangerous blocks."""
    vr = data["vision_bench"]["models_on_test_n586"]["boletaculo_vision_dual_l2sp"]
    cm = np.asarray(vr["confusion_matrix"], dtype=float)
    row_sums = np.maximum(cm.sum(axis=1, keepdims=True), 1.0)
    cm_norm = cm / row_sums
    short_names = [
        "B. edulis", "B. pinoph.", "B. aereus", "B. retic.",
        "R. satanas*", "C. calop.*", "T. felleus*",
        "N. eryth.", "S. lurid.*", "I. badia", "No-Bol.",
    ]

    ax = fig.add_axes(rect, facecolor=BG)
    cmap_cm = LinearSegmentedColormap.from_list("boletus_cm", ["#FAF9F5", "#D7E3D9", "#78A387", "#3B5B46"])
    ax.imshow(cm_norm, cmap=cmap_cm, vmin=0.0, vmax=1.0, aspect="auto")

    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            val = int(cm[i, j])
            if val == 0:
                continue
            tc = BG if cm_norm[i, j] >= 0.48 else (CRIMSON if (i in (4, 5, 6, 8) and j in (0, 1, 2, 3, 9)) else INK)
            wt = "bold" if (i == j or (i in (4, 5, 6, 8) and j in (0, 1, 2, 3, 9))) else "normal"
            ax.text(j, i, str(val), ha="center", va="center", fontfamily=_sans_family(wt), fontsize=4.8, fontweight=wt, color=tc)

    # Highlight danger-to-edible block (rows 4,5,6,8 -> cols 0..3)
    ax.add_patch(Rectangle((-0.48, 3.52), 3.96, 2.96, fill=False, edgecolor=CRIMSON, lw=1.0, ls="--"))
    ax.set_xticks(np.arange(11))
    ax.set_xticklabels(short_names, rotation=38, ha="right", fontfamily=_serif_family(style="italic"), fontstyle="italic", fontsize=5.1, color=INK)
    ax.set_yticks(np.arange(11))
    ax.set_yticklabels(short_names, fontfamily=_serif_family(style="italic"), fontstyle="italic", fontsize=5.2, color=INK)
    ax.set_xlabel("Predicción del modelo (* = peligrosa/amarga)", fontfamily=_sans_family(), fontsize=5.8, color=MUTED)
    ax.set_ylabel("Clase real (iNaturalist)", fontfamily=_sans_family(), fontsize=5.8, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.5, color=INK, loc="left", pad=5)
    return ax


def plot_vision_perspecies_gain(fig, rect, data: Dict[str, object], title: str = "B. Salto F1 por especie: Zero-Shot frente a Vision v1.0"):
    """Plot paired Zero-Shot vs dual-l2sp F1 per Iberian species on exact n=586."""
    zs_pc = data["vision_bench"]["models_on_test_n586"]["zero_shot_fungitastic_2829"]["per_class"]
    v1_pc = data["vision_bench"]["models_on_test_n586"]["boletaculo_vision_dual_l2sp"]["per_class"]
    pairs = list(reversed(list(zip(zs_pc, v1_pc))))
    yp = np.arange(len(pairs))
    zs_f1 = [z["f1_pct"] for z, _ in pairs]
    v1_f1 = [v["f1_pct"] for _, v in pairs]
    names = [v["scientific_name"].replace("Boletus ", "B. ").replace("Rubroboletus ", "R. ").replace("Caloboletus ", "C. ").replace("Tylopilus ", "T. ").replace("Neoboletus ", "N. ").replace("Suillellus ", "S. ").replace("Imleria ", "I. ").replace("Otros hongos silvestres no Boletus", "No-Boletus") for _, v in pairs]

    ax = fig.add_axes(rect, facecolor=BG)
    ax.barh(yp - 0.16, zs_f1, height=0.28, color="#B8B2A4", alpha=0.92, label="Zero-Shot Base (2.829)")
    ax.barh(yp + 0.16, v1_f1, height=0.28, color=TERRACOTTA, alpha=0.95, label="Vision v1.0 (dual-l2sp)")
    for yi, zv, vv in zip(yp, zs_f1, v1_f1):
        delta = vv - zv
        ax.text(vv + 1.2, yi + 0.14, f"{fmt_es(vv, 1)}% ({fmt_signed_es(delta, 1)})", va="center", fontfamily=_sans_family("bold"), fontsize=4.65, fontweight="bold", color=MOSS if delta > 0 else MUTED)
    ax.set_yticks(yp)
    ax.set_yticklabels(names, fontfamily=_serif_family(style="italic"), fontstyle="italic", fontsize=5.3, color=INK)
    ax.set_xlim(0, 128)
    ax.set_xlabel("F1-score en test ciego n = 586 (%)", fontfamily=_sans_family(), fontsize=5.8, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.5, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=5.4, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=4.8, loc="lower right")
    return ax


def plot_vision_forgetting_audit(fig, rect, data: Dict[str, object], title: str = "A. Auditoría real de olvido en 6 anclas (n = 120)"):
    """Plot real per-anchor Top-1 retention match and KL divergence of dual-l2sp on 120 non-Boletus images."""
    fa = data["vision_bench"]["forgetting_audit_real_n120"]
    rows = fa["per_species"]
    yp = np.arange(len(rows))
    vals = [r["top1_match_pct"] for r in rows]
    kls = [r["kl_div"] for r in rows]
    names = [r["scientific_name"].replace("Amanita ", "A. ").replace("Cantharellus ", "C. ").replace("Macrolepiota ", "M. ").replace("Coprinus ", "C. ").replace("Lactarius ", "L. ").replace("Fomitopsis ", "F. ") for r in rows]

    ax = fig.add_axes(rect, facecolor=BG)
    ax.barh(yp, vals, height=0.52, color=OCEAN, alpha=0.90, label="dual-l2sp (stages.3 + KL)")
    ax.axvline(100.0, color=MOSS, ls="--", lw=1.1, label="head-only (100,0 % exacto)")
    for yi, mv, kv in zip(yp, vals, kls):
        lbl_ret = f"{fmt_es(mv, 0)}% · KL {fmt_es(kv, 2)}"
        if mv < 38.0:
            ax.text(mv + 2.0, yi, lbl_ret, va="center", ha="left", fontfamily=_sans_family("bold"), fontsize=4.9, fontweight="bold", color=CRIMSON)
        else:
            ax.text(min(mv, 98.0) - 2.0, yi, lbl_ret, va="center", ha="right", fontfamily=_sans_family("bold"), fontsize=4.9, fontweight="bold", color=BG)

    ax.set_yticks(yp)
    ax.set_yticklabels(names, fontfamily=_serif_family(style="italic"), fontstyle="italic", fontsize=5.5, color=INK)
    ax.set_xlim(0, 108)
    ax.set_ylim(-1.35, len(rows) - 0.42)
    ax.set_xlabel("Coincidencia Top-1 frente a base 2.829 (%)", fontfamily=_sans_family(), fontsize=5.9, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.6, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=5.5, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=4.55, loc="lower center", ncol=2, handlelength=1.4, columnspacing=0.9)
    return ax


def plot_vision_mc_abstention_real(fig, rect, data: Dict[str, object], title: str = "B. Abstención selectiva MC Dropout (T = 20, n = 586)"):
    """Plot real MC Dropout selective abstention curve & AUROC uncertainty metrics on n=586."""
    ua = data["vision_bench"]["uncertainty_and_abstention_n586"]
    cal = data["vision_bench"]["models_on_test_n586"]["boletaculo_vision_dual_l2sp"]
    cb = cal["calibration_before_temp"]
    ca = cal["calibration_after_temp"]
    curve = ua["selective_abstention_curve"]

    xs = [c["escalated_pct"] for c in curve]
    acc_e = [c["acc_retained_entropy_pct"] for c in curve]
    rej_e = [c["toxic_rejection_retained_pct"] for c in curve]

    ax = fig.add_axes(rect, facecolor=BG)
    ax.plot(xs, acc_e, color=TERRACOTTA, lw=2.0, marker="o", ms=4.0, label="Top-1 retenido (entropía MC)")
    ax.plot(xs, rej_e, color=MOSS, lw=1.6, ls="--", marker="^", ms=3.5, label="Rechazo tóxicas retenido (%)")
    ax.fill_between(xs, acc_e[0], acc_e, color=TERRACOTTA, alpha=0.10)

    for xi, yi in [(xs[0], acc_e[0]), (xs[3], acc_e[3]), (xs[-1], acc_e[-1])]:
        ax.text(xi, yi - 2.6, f"{fmt_es(yi, 1)}%", ha="center", fontfamily=_sans_family("bold"), fontsize=5.1, fontweight="bold", color=TERRACOTTA)

    badge = (
        f"Detección de error (AUROC):\n"
        f"• 1 - p_max: {fmt_es(ua['auroc_1_minus_pmax'], 3)}\n"
        f"• Entropía: {fmt_es(ua['auroc_predictive_entropy'], 3)} ({fmt_es(ua['entropy_error_ratio'], 2)}×)\n"
        f"• BALD: {fmt_es(ua['auroc_bald'], 3)} ({fmt_es(ua['bald_error_ratio'], 2)}×)\n"
        f"ECE: {fmt_es(cb['ece'], 3)} -> {fmt_es(ca['ece'], 3)} (T={fmt_es(cal['learned_temperature'], 2)})"
    )
    ax.text(
        0.96, 0.04, badge, transform=ax.transAxes, va="bottom", ha="right",
        fontfamily=_sans_family(), fontsize=4.75, color=INK, linespacing=1.24,
        bbox=dict(boxstyle="round,pad=0.28", facecolor=WARM, edgecolor=BORDER, lw=0.7),
    )

    ax.set_xticks(xs)
    ax.set_xticklabels([f"{v}%" for v in xs], fontfamily=_sans_family(), fontsize=5.3, color=INK)
    ax.set_ylim(72, 104)
    ax.set_xlim(-2, 43)
    ax.set_xlabel("Fotos dudosas escaladas a revisión humana (%)", fontfamily=_sans_family(), fontsize=5.8, color=MUTED)
    ax.set_ylabel("Tasa en muestras retenidas (%)", fontfamily=_sans_family(), fontsize=5.8, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.6, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=5.4, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=4.7, loc="lower left")
    return ax


def plot_fungitastic_transfer_bars(fig, rect, data: Dict[str, object], title: str = "A. Transfer learning con FungiTastic (28 fotos, LOOCV)"):
    """Plot Zero-Shot vs Cosine Prototype vs L2-LogReg on 1024-D ConvNeXt embeddings."""
    ft = data["v04_studies"]["fungitastic_transfer_learning"]
    zs = ft["zero_shot_2829_classes"]
    cp = ft["cosine_prototype_loocv"]
    lr = ft["l2_logreg_loocv"]

    cats = ["B. aereus\n(0 % base)", "B. pinophilus\n(LOOCV)", "Exactitud\n7 especies", "Descarte\ntóxicas/amarg."]
    zs_v = [zs["boletus_aereus_acc_pct"], zs["by_slug"]["boletus_pinophilus"]["top1_acc_pct"], zs["overall_acc_pct"], zs["toxic_bitter_rejection_pct"]]
    cp_v = [cp["boletus_aereus_acc_pct"], cp["per_species"][1]["acc_pct"], cp["overall_acc_pct"], cp["toxic_bitter_rejection_pct"]]
    lr_v = [lr["boletus_aereus_acc_pct"], lr["per_species"][1]["acc_pct"], lr["overall_acc_pct"], lr["toxic_bitter_rejection_pct"]]

    x = np.arange(len(cats))
    w = 0.24
    ax = fig.add_axes(rect, facecolor=BG)
    ax.bar(x - w, zs_v, width=w, color="#B8B2A4", alpha=0.92, label="Base 2.829 clases (sin ajuste)")
    ax.bar(x, cp_v, width=w, color=OCEAN, alpha=0.90, label=f"Prototipo coseno (F1 {fmt_es(cp['macro_f1_pct'], 1)} %)")
    ax.bar(x + w, lr_v, width=w, color=TERRACOTTA, alpha=0.95, label=f"Regresión logística L2 (F1 {fmt_es(lr['macro_f1_pct'], 1)} %)")

    for xi, zv, cv, lv in zip(x, zs_v, cp_v, lr_v):
        z_lbl = f"{fmt_es(zv, 1)}%" if zv % 1 != 0 else f"{zv:.0f}%"
        c_lbl = f"{fmt_es(cv, 1)}%" if cv % 1 != 0 else f"{cv:.0f}%"
        l_lbl = f"{fmt_es(lv, 1)}%" if lv % 1 != 0 else f"{lv:.0f}%"
        ax.text(xi - w, zv + 2.0, z_lbl, ha="center", fontfamily=_sans_family(), fontsize=5.0, color=MUTED)
        ax.text(xi, cv + 2.0, c_lbl, ha="center", fontfamily=_sans_family("bold"), fontsize=5.0, fontweight="bold", color=OCEAN)
        ax.text(xi + w, lv + 2.0, l_lbl, ha="center", fontfamily=_sans_family("bold"), fontsize=5.1, fontweight="bold", color=TERRACOTTA)

    ax.set_xticks(x)
    ax.set_xticklabels(cats, fontfamily=_sans_family(), fontsize=5.9, color=INK)
    ax.set_ylim(0, 128)
    ax.set_ylabel("Tasa (%) en validación LOOCV", fontfamily=_sans_family(), fontsize=6.3, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.9, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=5.9, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.1, loc="upper left")
    return ax


def plot_uncertainty_variance_decomp(fig, rect, data: Dict[str, object], title: str = "A. Descomposición de varianza en S = H × F"):
    """Plot stacked variance share (spatial Bayes, climate aleatoric, parametric epistemic) + total sigma."""
    tvd = data["v05_uncertainty"]["study_a_uncertainty_and_active_learning"]["a1_architectural_viability_and_uncertainty_decomposition"]["total_variance_decomposition_S"]
    order = [
        ("visited_pixel_Neff_ge_1_weathernext3", "Visitado + WN3"),
        ("visited_pixel_Neff_ge_1_ecmwf_era5", "Visitado + ECMWF"),
        ("unvisited_pixel_weathernext3", "Virgen + WN3"),
        ("unvisited_pixel_ecmwf_era5", "Virgen + ECMWF"),
    ]
    y_pos = np.arange(len(order))
    sp_v = np.array([tvd[k]["share_spatial_bayes_pct"] for k, _ in order], dtype=float)
    cl_v = np.array([tvd[k]["share_aleatoric_climate_pct"] for k, _ in order], dtype=float)
    ep_v = np.array([tvd[k]["share_epist_param_pct"] for k, _ in order], dtype=float)
    sig_v = [tvd[k]["sigma_total_S"] for k, _ in order]

    ax = fig.add_axes(rect, facecolor=BG)
    ax.barh(y_pos, sp_v, height=0.54, color=MOSS, alpha=0.92, label="Espacial Bayes (H)")
    ax.barh(y_pos, cl_v, left=sp_v, height=0.54, color=OCEAN, alpha=0.88, label="Clima ensemble (F)")
    ax.barh(y_pos, ep_v, left=sp_v + cl_v, height=0.54, color=TERRACOTTA, alpha=0.90, label="Epist. param. (B = 40)")

    for yp, sv, cv, ev, sg in zip(y_pos, sp_v, cl_v, ep_v, sig_v):
        if sv >= 18:
            ax.text(sv * 0.5, yp, f"{fmt_es(sv, 1)} %", ha="center", va="center", fontfamily=_sans_family("bold"), fontsize=5.4, fontweight="bold", color=BG)
        if cv >= 16:
            ax.text(sv + cv * 0.5, yp, f"{fmt_es(cv, 1)} %", ha="center", va="center", fontfamily=_sans_family("bold"), fontsize=5.3, fontweight="bold", color=BG)
        ax.text(102.0, yp, f"σ = {fmt_es(sg, 3)}", ha="left", va="center", fontfamily=_sans_family("bold"), fontsize=5.6, fontweight="bold", color=INK)

    ax.set_yticks(y_pos)
    ax.set_yticklabels([lbl for _, lbl in order], fontfamily=_sans_family("bold"), fontsize=5.9, color=INK)
    ax.set_xlim(0, 128)
    ax.set_ylim(-0.55, len(order) + 0.38)
    ax.set_xlabel("Cuota de varianza total (%)", fontfamily=_sans_family(), fontsize=6.2, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.8, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=5.8, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(
        frameon=False, fontsize=4.8, loc="upper center", ncol=3,
        handlelength=1.1, columnspacing=0.65, bbox_to_anchor=(0.48, 1.005),
    )
    return ax


def plot_cv_mc_dropout_abstention(fig, rect, data: Dict[str, object], title: str = "B. MC Dropout (T = 50) en FungiTastic CV"):
    """Plot selective abstention accuracy curve on FungiTastic ConvNeXt head with AUROC badges."""
    cv = data["v05_uncertainty"]["study_a_uncertainty_and_active_learning"]["a1_architectural_viability_and_uncertainty_decomposition"]["component_d_cv_mc_dropout_fungitastic"]
    curve = cv["selective_abstention_curve"]
    u = cv["uncertainty_hits_vs_errors"]

    x = [c["escalated_to_validator_pct"] for c in curve]
    acc = [c["acc_retained_by_entropy_pct"] for c in curve]

    ax = fig.add_axes(rect, facecolor=BG)
    ax.plot(x, acc, color=TERRACOTTA, lw=2.1, marker="o", ms=4.5, label="Precisión retenida (entropía / BALD)")
    ax.fill_between(x, 50.0, acc, color=TERRACOTTA, alpha=0.10)
    ax.axhline(100.0, color=MOSS, ls="--", lw=1.0, alpha=0.85, label="Rechazo tóxicas / amargas (100 %)")

    for xi, yi in zip(x, acc):
        y_off = yi + 3.2 if xi < 50 else yi - 6.8
        ax.text(xi, y_off, f"{fmt_es(yi, 1)} %", ha="center", fontfamily=_sans_family("bold"), fontsize=5.5, fontweight="bold", color=TERRACOTTA)

    badge = (
        f"AUROC errores:\n"
        f"• 1 − p_max: {fmt_es(u['error_detection_auroc_1_minus_maxprob'], 3)}\n"
        f"• Entropía: {fmt_es(u['error_detection_auroc_predictive_entropy'], 3)} ({fmt_es(u['predictive_entropy_error_ratio'], 2)}×)\n"
        f"• BALD: {fmt_es(u['error_detection_auroc_bald'], 3)} ({fmt_es(u['bald_error_ratio'], 2)}×)"
    )
    ax.text(
        0.04, 0.94, badge, transform=ax.transAxes, va="top", ha="left",
        fontfamily=_sans_family(), fontsize=5.2, color=INK, linespacing=1.28,
        bbox=dict(boxstyle="round,pad=0.30", facecolor=WARM, edgecolor=BORDER, lw=0.7),
    )

    ax.set_xticks(x)
    ax.set_xticklabels([f"{v} %" for v in x], fontfamily=_sans_family(), fontsize=5.9, color=INK)
    ax.set_ylim(48, 108)
    ax.set_xlim(-3, 55)
    ax.set_xlabel("Fotos dudosas escaladas a validador (%)", fontfamily=_sans_family(), fontsize=6.2, color=MUTED)
    ax.set_ylabel("Precisión LOOCV retenida (%)", fontfamily=_sans_family(), fontsize=6.2, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.8, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=5.8, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=4.9, loc="lower right")
    return ax


def plot_active_learning_curves(
    fig,
    rect,
    data: Dict[str, object],
    metric: str = "spatial",
    title: str = "A. Curvas de aprendizaje activo (30 semillas)",
    use_math: bool = True,
):
    """Plot Random vs QBC pure vs Hybrid Uncertainty x Diversity across n=12..64."""
    a2 = data["v05_uncertainty"]["study_a_uncertainty_and_active_learning"]["a2_active_learning_simulation"]
    lc = a2["learning_curves"]
    key_m = "spatial_roc_auc" if metric == "spatial" else "coupled_roc_auc"
    n_vals = [r["n_labels"] for r in lc["random"]]
    rnd_v = [r[key_m] for r in lc["random"]]
    qbc_v = [r[key_m] for r in lc["uncertainty_qbc"]]
    hyb_v = [r[key_m] for r in lc["hybrid_uncertainty_diversity"]]

    ax = fig.add_axes(rect, facecolor=BG)
    ax.plot(n_vals, rnd_v, color=MUTED, lw=1.6, ls="--", marker="o", ms=3.5, label="Muestreo al azar (Random)")
    ax.plot(n_vals, qbc_v, color=OCHRE, lw=1.5, ls="-.", marker="s", ms=3.3, label="Incertidumbre pura (QBC)")
    lbl_hyb = "Híbrido Incert. × Diversidad" if use_math else "Híbrido (duda + diversidad)"
    ax.plot(n_vals, hyb_v, color=MOSS, lw=2.2, marker="^", ms=4.2, label=lbl_hyb)
    ax.fill_between(n_vals, rnd_v, hyb_v, where=[h >= r for h, r in zip(hyb_v, rnd_v)], color=MOSS, alpha=0.11)

    if metric == "spatial":
        # Horizontal efficiency arrow at n=42 random level (0.7244 reached at n=28.0 by hybrid -> -33.3%)
        y_ref = rnd_v[3]  # n=42 -> 0.7244
        ax.annotate(
            "", xy=(28.0, y_ref), xytext=(42.0, y_ref),
            arrowprops=dict(arrowstyle="<->", color=TERRACOTTA, lw=1.2),
        )
        ax.annotate(
            "−33,3 % citas", xy=(35.0, y_ref + 0.0005), xytext=(33.0, 0.7318),
            ha="center", va="bottom", fontfamily=_sans_family("bold"), fontsize=5.4, fontweight="bold", color=TERRACOTTA,
            bbox=dict(boxstyle="round,pad=0.16", facecolor=BG, edgecolor=TERRACOTTA, lw=0.5, alpha=0.95),
            arrowprops=dict(arrowstyle="->", color=TERRACOTTA, lw=0.65, ls="--"),
        )
        ax.set_ylim(0.703, 0.7365)
        ax.set_ylabel("ROC-AUC espacial (test no visto)" if use_math else "Precisión espacial (ROC-AUC)", fontfamily=_sans_family(), fontsize=6.1, color=MUTED)
    else:
        y_ref = rnd_v[3]  # n=42 -> 0.6931 reached at 35.0 -> -16.7%
        ax.annotate(
            "", xy=(35.0, y_ref), xytext=(42.0, y_ref),
            arrowprops=dict(arrowstyle="<->", color=TERRACOTTA, lw=1.2),
        )
        ax.text(38.5, y_ref - 0.0018, "−16,7 %", ha="center", va="top", fontfamily=_sans_family("bold"), fontsize=5.4, fontweight="bold", color=TERRACOTTA)
        ax.set_ylim(0.679, 0.701)
        ax.set_ylabel("ROC-AUC acoplado (test no visto)", fontfamily=_sans_family(), fontsize=6.1, color=MUTED)

    ax.set_xticks(n_vals)
    ax.set_xlabel("Citas etiquetadas acumuladas (n)" if use_math else "Número de salidas de campo verificadas", fontfamily=_sans_family(), fontsize=6.1, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.8, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=5.8, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.0, loc="lower right")
    return ax


def plot_uncertainty_calibration_quartiles(fig, rect, data: Dict[str, object], title: str = "B. Calibración por cuartiles de σ (n = 42)"):
    """Plot error rate at 0.25 across uncertainty quartiles Q1..Q4 at n=42."""
    cal = data["v05_uncertainty"]["study_a_uncertainty_and_active_learning"]["a2_active_learning_simulation"]["uncertainty_calibration_at_n42"]
    qs = cal["by_uncertainty_quartile"]
    x = np.arange(len(qs))
    errs = [q["error_rate_at_025_pct"] for q in qs]
    sigs = [q["mean_sigma"] for q in qs]
    cols = [MOSS, OCEAN, OCHRE, CRIMSON]

    ax = fig.add_axes(rect, facecolor=BG)
    ax.bar(x, errs, width=0.56, color=cols, alpha=0.90)
    for xi, ev, sv in zip(x, errs, sigs):
        ax.text(xi, ev + 1.1, f"{fmt_es(ev, 1)} %", ha="center", fontfamily=_sans_family("bold"), fontsize=5.6, fontweight="bold", color=INK)
        ax.text(xi, 3.0, f"σ={fmt_es(sv, 3)}", ha="center", fontfamily=_sans_family(), fontsize=4.9, color=BG)

    ax.text(
        0.04, 0.94,
        f"Spearman ρ = +{fmt_es(cal['spearman_sigma_vs_abs_error'], 3)} (p = 2,98e−9)\nQ4 − Q1 = +13,9 pp · AUROC = {fmt_es(cal['error_detection_auroc_balanced'], 3)}",
        transform=ax.transAxes, va="top", ha="left",
        fontfamily=_sans_family(), fontsize=5.1, color=INK, linespacing=1.28,
        bbox=dict(boxstyle="round,pad=0.28", facecolor=WARM, edgecolor=BORDER, lw=0.7),
    )

    ax.set_xticks(x)
    ax.set_xticklabels([q["quartile"] for q in qs], fontfamily=_sans_family("bold"), fontsize=6.2, color=INK)
    ax.set_ylim(0, 56)
    ax.set_xlabel("Cuartil de incertidumbre predictiva (σ)", fontfamily=_sans_family(), fontsize=6.1, color=MUTED)
    ax.set_ylabel("Tasa de error a umbral 0,25 (%)", fontfamily=_sans_family(), fontsize=6.1, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.8, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=5.8, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    return ax


def plot_memory_naive_heatmap(fig, rect, data: Dict[str, object], title: str = "A. Inyección ingenua (w = 1,0): ΔST y ΔFPR (%)"):
    """Plot 5x5 heatmap (sigma_xy x |Delta t| at noise=0%) of naive memory injection degradation."""
    b = data["v05_uncertainty"]["study_b_memory_recall_synthetic_data"]
    sig_grid = b["protocol"]["sigma_xy_grid_m"]
    dt_grid = b["protocol"]["delta_t_grid_days"]
    by_k = {(s["sigma_xy_m"], s["delta_t_days"], s["noise_rate_pct"]): s for s in b["full_grid_75_scenarios"]}

    mat_st = np.zeros((len(sig_grid), len(dt_grid)), dtype=float)
    mat_fpr = np.zeros((len(sig_grid), len(dt_grid)), dtype=float)
    for i, sxy in enumerate(sig_grid):
        for j, dt in enumerate(dt_grid):
            r = by_k[(sxy, dt, 0)]["regimes"]["naive"]
            mat_st[i, j] = r["delta_spatiotemporal_auc"]
            mat_fpr[i, j] = r["delta_fpr_ctrl_pct"]

    # Color by combined severity: penalize FPR explosion strongly so red wall at ±30/±60d is unambiguous
    score_vis = mat_st * 40.0 - np.maximum(mat_fpr, 0.0) * 0.045
    ax = fig.add_axes(rect, facecolor=BG)
    cmap_mem = LinearSegmentedColormap.from_list("mem_heat", ["#A64438", "#E9B7A6", "#F3EFE5", "#A5C4AE", "#3B5B46"])
    ax.imshow(score_vis, cmap=cmap_mem, aspect="auto", vmin=-1.35, vmax=0.55)

    for i in range(len(sig_grid)):
        for j in range(len(dt_grid)):
            st_v = mat_st[i, j]
            fp_v = mat_fpr[i, j]
            tc = BG if (score_vis[i, j] < -0.70 or score_vis[i, j] > 0.42) else INK
            ax.text(j, i - 0.15, fmt_signed_es(st_v, 3), ha="center", va="center", fontfamily=_sans_family("bold"), fontsize=4.9, fontweight="bold", color=tc)
            ax.text(j, i + 0.21, f"{fmt_signed_es(fp_v, 1)}pp", ha="center", va="center", fontfamily=_sans_family(), fontsize=4.4, color=tc, alpha=0.92)

    # Highlight safe decoupled zone: sigma_xy <= 500m (rows 0..2), |Delta t| <= 15d (cols 0..2)
    ax.add_patch(Rectangle((-0.48, -0.48), 2.96, 2.96, fill=False, edgecolor=MOSS, lw=1.6, ls="--"))
    ax.set_xticks(np.arange(len(dt_grid)))
    ax.set_xticklabels([f"±{d} d" for d in dt_grid], fontfamily=_sans_family(), fontsize=5.6, color=INK)
    ax.set_yticks(np.arange(len(sig_grid)))
    ax.set_yticklabels([f"{s} m" if s < 1000 else f"{s/1000:.1f} km".replace(".", ",") for s in sig_grid], fontfamily=_sans_family(), fontsize=5.6, color=INK)
    ax.set_xlabel("Error temporal |Δt| [marco verde = zona segura]", fontfamily=_sans_family(), fontsize=5.9, color=MUTED)
    ax.set_ylabel("Error espacial σ_xy", fontfamily=_sans_family(), fontsize=5.9, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.8, color=INK, loc="left", pad=5)
    return ax


def plot_memory_regimes_temporal(
    fig,
    rect,
    data: Dict[str, object],
    metric: str = "temp_year_auc",
    title: str = "B. Comparativa de regímenes según error temporal",
    use_math: bool = True,
):
    """Plot temporal_sweep_sigma150_noise0 across the 3 regimes for temp_year_auc or fpr_ctrl_pct."""
    b = data["v05_uncertainty"]["study_b_memory_recall_synthetic_data"]
    sl = b["key_slices"]["temporal_sweep_sigma150_noise0"]
    base_v = b["verified_only_baseline_n25"][metric]
    dts = [r["delta_t_days"] for r in sl]
    nv = [r["regimes"]["naive"][metric] for r in sl]
    dc = [r["regimes"]["uncertainty_aware_decoupled"][metric] for r in sl]
    cf = [r["regimes"]["credibility_filtered_decoupled"][metric] for r in sl]

    ax = fig.add_axes(rect, facecolor=BG)
    ax.axhline(base_v, color=MUTED, ls=":", lw=1.0, label="Base 25 verificadas")
    lbl_n = "Ingenuo (w = 1,0) — 65,3 % degrad." if use_math else "Sin control — 65 % empeora"
    lbl_d = "Desacoplado (|Δt|>15d -> 0) — 0 %" if use_math else "Con bandas de duda — 0 % empeora"
    lbl_c = "Credibilidad + desacoplado — 0 %" if use_math else "Filtro + bandas — 0 % empeora"
    ax.plot(dts, nv, color=CRIMSON, lw=2.0, marker="x", ms=4.8, label=lbl_n)
    ax.plot(dts, dc, color=OCEAN, lw=1.9, marker="o", ms=4.0, label=lbl_d)
    ax.plot(dts, cf, color=MOSS, lw=1.8, ls="--", marker="^", ms=4.0, label=lbl_c)
    ax.axvline(15, color=MOSS, ls=":", lw=0.9, alpha=0.7)

    if metric == "temp_year_auc":
        ax.annotate(f"{fmt_es(nv[-1], 3)}", xy=(60, nv[-1]), xytext=(47, nv[-1] + 0.018),
                    fontfamily=_sans_family("bold"), fontsize=5.6, fontweight="bold", color=CRIMSON,
                    arrowprops=dict(arrowstyle="->", color=CRIMSON, lw=0.7))
        ax.text(16.5, 0.705, "Corte\n±15 d", fontfamily=_sans_family("bold"), fontsize=5.3, fontweight="bold", color=MOSS)
        ax.set_ylim(0.655, 0.810)
        ax.set_ylabel("ROC-AUC temporal anual", fontfamily=_sans_family(), fontsize=6.1, color=MUTED)
        loc_leg = "lower left"
    else:
        ax.annotate(f"{fmt_es(nv[-1], 1)} %", xy=(60, nv[-1]), xytext=(44, nv[-1] - 4.0),
                    fontfamily=_sans_family("bold"), fontsize=5.7, fontweight="bold", color=CRIMSON,
                    arrowprops=dict(arrowstyle="->", color=CRIMSON, lw=0.7))
        ax.text(16.5, 66.5, "Corte seguro\n±15 días", fontfamily=_sans_family("bold"), fontsize=5.3, fontweight="bold", color=MOSS)
        ax.set_ylim(45.0, 92.0)
        ax.set_ylabel("Tasa falsas alarmas FPR (%)" if not use_math else "FPR en días control (%)", fontfamily=_sans_family(), fontsize=6.1, color=MUTED)
        loc_leg = "upper left"

    ax.set_xticks(dts)
    ax.set_xticklabels([f"±{d} d" for d in dts], fontfamily=_sans_family(), fontsize=5.8, color=INK)
    ax.set_xlabel("Error de fecha del recuerdo |Δt|" if use_math else "Imprecisión de fecha del recuerdo (días)", fontfamily=_sans_family(), fontsize=6.1, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.8, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=5.8, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=4.85, loc=loc_leg)
    return ax


def plot_memory_noise_sweep(fig, rect, data: Dict[str, object], title: str = "B. Efecto de recuerdos falsos (150 m, ±7 d)"):
    """Plot delta FPR_ctrl across 0%, 15%, 30% noise contamination for the 3 regimes."""
    b = data["v05_uncertainty"]["study_b_memory_recall_synthetic_data"]
    sl = b["key_slices"]["noise_sweep_sigma150_dt7"]
    noises = [r["noise_rate_pct"] for r in sl]
    nv = [r["regimes"]["naive"]["delta_fpr_ctrl_pct"] for r in sl]
    dc = [r["regimes"]["uncertainty_aware_decoupled"]["delta_fpr_ctrl_pct"] for r in sl]
    cf = [r["regimes"]["credibility_filtered_decoupled"]["delta_fpr_ctrl_pct"] for r in sl]

    x = np.arange(len(noises))
    w = 0.25
    ax = fig.add_axes(rect, facecolor=BG)
    ax.axhline(0.0, color=INK, lw=0.8)
    ax.bar(x - w, nv, width=w, color=CRIMSON, alpha=0.90, label="Ingenuo (w = 1,0)")
    ax.bar(x, dc, width=w, color=OCEAN, alpha=0.88, label="Solo desacoplado")
    ax.bar(x + w, cf, width=w, color=MOSS, alpha=0.92, label="Credibilidad + desacoplado")

    for xi, v1, v2, v3 in zip(x, nv, dc, cf):
        ax.text(xi - w, v1 + (0.45 if v1 >= 0 else -1.1), fmt_signed_es(v1, 1), ha="center", fontfamily=_sans_family("bold"), fontsize=5.1, fontweight="bold", color=CRIMSON)
        ax.text(xi, v2 + (0.45 if v2 >= 0 else -1.1), fmt_signed_es(v2, 1), ha="center", fontfamily=_sans_family("bold"), fontsize=5.1, fontweight="bold", color=OCEAN)
        ax.text(xi + w, v3 - 1.15, fmt_signed_es(v3, 1), ha="center", fontfamily=_sans_family("bold"), fontsize=5.1, fontweight="bold", color=MOSS)

    ax.set_xticks(x)
    ax.set_xticklabels([f"{n} % ruido" for n in noises], fontfamily=_sans_family("bold"), fontsize=5.9, color=INK)
    ax.set_ylim(-4.2, 12.2)
    ax.set_ylabel("Cambio en FPR control (pp)", fontfamily=_sans_family(), fontsize=6.1, color=MUTED)
    ax.set_xlabel("Proporción de recuerdos corruptos / falsos", fontfamily=_sans_family(), fontsize=6.1, color=MUTED)
    ax.set_title(title, fontfamily=_serif_family(), fontsize=7.8, color=INK, loc="left", pad=5)
    ax.tick_params(labelsize=5.8, colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=4.9, loc="upper left")
    return ax


def plot_multizone_benchmark(fig, rect_auc, rect_lift, data: Dict[str, object]):
    """Plot 2-panel 8-comarca benchmark: (A) ROC-AUC S vs H, (B) Lift (+pts) & Top-30% Hit-Rate."""
    zb = data["zones_bench"]["by_zone"]
    reg = data["zones_bench"]["by_region"]
    order = [
        "soria_urbion",
        "segovia_montes",
        "soria_pinar_grande",
        "avila_gredos",
        "alto_guadarrama",
        "sierra_rincon",
        "guadarrama_lozoya",
        "sierra_oeste",
    ]
    rows = list(reversed([zb[k] for k in order if k in zb]))
    prov_abbr = {"Madrid": "M", "Soria": "SO", "Segovia": "SG", "Ávila": "AV"}
    labels = []
    s_aucs, h_aucs, lifts, top30s, is_cyl = [], [], [], [], []
    for r in rows:
        n_pos = int(r["spatiotemporal"]["n_pos"])
        star = "*" if n_pos <= 3 else ""
        pa = prov_abbr.get(r["province"], r["province"][:2].upper())
        labels.append(f"{r['label']} ({pa}, n={n_pos}{star})")
        s_aucs.append(float(r["spatiotemporal"]["roc_auc"]))
        h_aucs.append(float(r["spatial"]["roc_auc"]))
        lifts.append(float(r["spatiotemporal"]["lift_pct_pts"]))
        top30s.append(float(r["spatiotemporal"]["hit_rate_in_top30_bg"]))
        is_cyl.append(r["province"] != "Madrid")

    y_pos = np.arange(len(rows))

    # Panel A: ROC-AUC Spatiotemporal (S) vs Spatial Habitat (H)
    ax1 = fig.add_axes(rect_auc, facecolor=BG)
    ax1.axvline(0.50, color=MUTED, ls=":", lw=0.8)
    ax1.axvline(float(reg["cyl"]["spatiotemporal"]["roc_auc"]), color=TERRACOTTA, ls="--", lw=0.75, alpha=0.65)
    ax1.axvline(float(reg["madrid"]["spatiotemporal"]["roc_auc"]), color=MOSS, ls="--", lw=0.75, alpha=0.65)
    bar_cols_s = [TERRACOTTA if c else MOSS for c in is_cyl]
    bar_cols_h = ["#E6B8A6" if c else "#A8BFA9" for c in is_cyl]
    from matplotlib.patches import Patch as _LegendPatch
    ax1.barh(y_pos + 0.17, s_aucs, height=0.31, color=bar_cols_s, alpha=0.93)
    ax1.barh(y_pos - 0.17, h_aucs, height=0.31, color=bar_cols_h, alpha=0.90)
    leg_handles = [
        _LegendPatch(facecolor=TERRACOTTA, label="CyL zero-shot (S)"),
        _LegendPatch(facecolor=MOSS, label="Madrid (S)"),
        _LegendPatch(facecolor="#C9C5B9", label="Hábitat (H)"),
    ]

    for yp, sv, hv, c in zip(y_pos, s_aucs, h_aucs, is_cyl):
        col_txt = TERRACOTTA if c else MOSS
        ax1.text(sv + 0.014, yp + 0.17, fmt_es(sv, 3), va="center", fontfamily=_sans_family("bold"), fontsize=5.1, fontweight="bold", color=col_txt)
        ax1.text(hv + 0.014, yp - 0.17, fmt_es(hv, 3), va="center", fontfamily=_sans_family(), fontsize=4.8, color=MUTED)

    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(labels, fontfamily=_sans_family(), fontsize=5.55, color=INK)
    ax1.set_xlim(0.35, 1.15)
    ax1.set_ylim(-0.55, len(rows) - 0.35)
    ax1.set_title("A. ROC-AUC por comarca: S = H×F frente a hábitat H", fontfamily=_serif_family(), fontsize=7.3, color=INK, loc="left", pad=15)
    ax1.set_xlabel("ROC-AUC (mismo protocolo climatológico)", fontfamily=_sans_family(), fontsize=5.8, color=MUTED)
    ax1.tick_params(labelsize=5.5, colors=MUTED)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax1.legend(
        handles=leg_handles,
        frameon=False,
        fontsize=4.9,
        ncol=3,
        loc="upper left",
        bbox_to_anchor=(-0.02, 1.095),
        handlelength=1.1,
        columnspacing=0.9,
    )

    # Panel B: Lift (+pts over background) & Top-30% Hit-Rate
    ax2 = fig.add_axes(rect_lift, facecolor=BG)
    ax2.barh(y_pos, lifts, height=0.54, color=bar_cols_s, alpha=0.90)
    for yp, lv, t30, c in zip(y_pos, lifts, top30s, is_cyl):
        col_txt = TERRACOTTA if c else MOSS
        ax2.text(
            lv + 1.2, yp,
            f"+{fmt_es(lv, 1)} pts · {fmt_es(t30, 0)} %",
            va="center", fontfamily=_sans_family("bold"), fontsize=5.0, fontweight="bold", color=col_txt,
        )

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(["" for _ in rows])
    ax2.set_xlim(0.0, 74.0)
    ax2.set_ylim(-0.55, len(rows) - 0.35)
    ax2.set_title("B. Lift (+pts) y acierto en Top-30 %", fontfamily=_serif_family(), fontsize=7.3, color=INK, loc="left", pad=15)
    ax2.set_xlabel("Lift medio (presencia − fondo, pts %)", fontfamily=_sans_family(), fontsize=5.9, color=MUTED)
    ax2.tick_params(labelsize=5.5, colors=MUTED)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    return ax1, ax2


def draw_multizone_table(ax, y_top: float, data: Dict[str, object], row_step: float = 0.0215) -> float:
    """Draw unified 8-comarca + 2-region benchmark table and return bottom y."""
    zb = data["zones_bench"]["by_zone"]
    reg = data["zones_bench"]["by_region"]
    order = [
        "soria_urbion",
        "segovia_montes",
        "soria_pinar_grande",
        "avila_gredos",
        "alto_guadarrama",
        "sierra_rincon",
        "guadarrama_lozoya",
        "sierra_oeste",
    ]
    items = []
    for k in order:
        if k not in zb:
            continue
        r = zb[k]
        st, sp = r["spatiotemporal"], r["spatial"]
        star = "*" if int(st["n_pos"]) <= 3 else ""
        items.append((
            f"{r['label']} ({r['province']})",
            "CyL zero-shot" if r["province"] != "Madrid" else "Madrid base",
            f"{st['n_pos']}{star}",
            fmt_es(st["roc_auc"], 3),
            fmt_es(st["pr_auc"], 3),
            fmt_es(sp["roc_auc"], 3),
            f"+{fmt_es(st['lift_pct_pts'], 1)}",
            f"{fmt_es(st['hit_rate_in_top30_bg'], 1)} %",
            TERRACOTTA if r["province"] != "Madrid" else MOSS,
            False,
        ))
    # Two regional summary rows
    rm, rc = reg["madrid"], reg["cyl"]
    items.append((
        "Total Madrid (4 comarcas)",
        "Referencia",
        str(rm["spatiotemporal"]["n_pos"]),
        fmt_es(rm["spatiotemporal"]["roc_auc"], 3),
        fmt_es(rm["spatiotemporal"]["pr_auc"], 3),
        fmt_es(rm["spatial"]["roc_auc"], 3),
        f"+{fmt_es(rm['spatiotemporal']['lift_pct_pts'], 1)}",
        f"{fmt_es(rm['spatiotemporal']['hit_rate_in_top30_bg'], 1)} %",
        MOSS,
        True,
    ))
    items.append((
        "Total Castilla y León (4 comarcas)",
        "Zero-shot",
        str(rc["spatiotemporal"]["n_pos"]),
        fmt_es(rc["spatiotemporal"]["roc_auc"], 3),
        fmt_es(rc["spatiotemporal"]["pr_auc"], 3),
        fmt_es(rc["spatial"]["roc_auc"], 3),
        f"+{fmt_es(rc['spatiotemporal']['lift_pct_pts'], 1)}",
        f"{fmt_es(rc['spatiotemporal']['hit_rate_in_top30_bg'], 1)} %",
        TERRACOTTA,
        True,
    ))

    tbl_h = 0.028 + len(items) * row_step + 0.006
    draw_card(ax, 0.068, y_top - tbl_h, 0.864, tbl_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y_top - 0.023), 0.864, 0.023, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y_top - 0.023, y_top - 0.023], color=BORDER, lw=0.7)

    cx = [0.078, 0.340, 0.455, 0.512, 0.592, 0.672, 0.758, 0.842]
    hdrs = ["Comarca (provincia)", "Régimen", "n", "AUC S=H×F", "PR-AUC", "AUC esp. H", "Lift (+pts)", "Top-30 %"]
    for xc, ht in zip(cx, hdrs):
        ax.text(xc, y_top - 0.0115, ht, fontfamily=_sans_family("bold"), fontsize=5.7, fontweight="bold", color=MUTED, va="center")

    ry = y_top - 0.036
    for idx_z, (zname, zreg, zn, zs, zpr, zh, zlift, zt30, zcol, is_tot) in enumerate(items):
        if idx_z == len(items) - 2:
            ax.plot([0.072, 0.928], [ry + 0.0105, ry + 0.0105], color=BORDER, lw=0.8)
        elif idx_z > 0:
            ax.plot([0.076, 0.924], [ry + 0.0105, ry + 0.0105], color="#EFECE3", lw=0.5)
        if is_tot:
            ax.add_patch(Rectangle((0.070, ry - 0.0095), 0.860, 0.0195, facecolor=WARM, edgecolor="none", alpha=0.85))
        wt = "bold" if is_tot else "normal"
        ax.text(cx[0], ry, zname, fontfamily=_sans_family("bold" if is_tot else "normal"), fontsize=6.05, fontweight="bold" if is_tot else "normal", color=zcol if is_tot else INK, va="center")
        ax.text(cx[1], ry, zreg, fontfamily=_sans_family("bold" if is_tot else "normal"), fontsize=5.8, fontweight="bold" if is_tot else "normal", color=zcol, va="center")
        ax.text(cx[2], ry, zn, fontfamily=_sans_family(wt), fontsize=5.95, fontweight=wt, color=SOFT, va="center")
        ax.text(cx[3], ry, zs, fontfamily=_sans_family("bold"), fontsize=6.05, fontweight="bold", color=zcol, va="center")
        ax.text(cx[4], ry, zpr, fontfamily=_sans_family(wt), fontsize=5.95, fontweight=wt, color=SOFT, va="center")
        ax.text(cx[5], ry, zh, fontfamily=_sans_family(wt), fontsize=5.95, fontweight=wt, color=OCEAN if is_tot else SOFT, va="center")
        ax.text(cx[6], ry, zlift, fontfamily=_sans_family("bold"), fontsize=5.95, fontweight="bold", color=zcol, va="center")
        ax.text(cx[7], ry, zt30, fontfamily=_sans_family("bold" if is_tot else "normal"), fontsize=5.95, fontweight="bold" if is_tot else "normal", color=INK if is_tot else SOFT, va="center")
        ry -= row_step
    return y_top - tbl_h


# =============================================================================
# PAPER 1: SHORT DIDACTIC VISUAL DOSSIER (11 PAGES, ZERO EQUATIONS)
# =============================================================================
def build_short_paper(data: Dict[str, object], pdf_path: Path, preview_dir: Optional[Path] = None, edition: str = "public"):
    """Build the 11-page visual didactic dossier with zero equations and open Boletáculo® timeline."""
    global ACTIVE_EDITION
    ACTIVE_EDITION = edition
    total_pages = SHORT_TOTAL_PAGES
    pages = []
    v04 = data["v04_studies"]
    v05 = data["v05_uncertainty"]
    cs_v04 = v04["climate_sensitivity"]
    fl_v04 = v04["federated_learning"]
    ft_v04 = v04["fungitastic_transfer_learning"]
    wn3 = cs_v04["regime_envelopes"]["weathernext3_station_heads_5km"]
    era5_env = cs_v04["regime_envelopes"]["era5_orographic_error_9km"]
    img_dir = PROJECT_ROOT / "web" / "images"

    # -------------------------------------------------------------------------
    # SHORT PAGE 1 — COVER WITH WORDMARK, BOTANICAL ART, AUTHORSHIP & KPIS
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    ax.text(
        0.068, 0.948, f"{AUTHOR_OFFICIAL} · {YEAR_OFFICIAL} · Dosier ejecutivo de Boletáculo®",
        fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=TERRACOTTA, va="center",
    )
    ax.text(
        0.932, 0.948,
        f"Edición pública divulgativa ({total_pages} págs.)" if edition == "public" else f"CONFIDENCIAL NDA · Interna ({total_pages} págs.) · EPSG:25830",
        fontfamily=_sans_family("bold" if edition == "internal" else "normal"),
        fontweight="bold" if edition == "internal" else "normal",
        fontsize=6.9, color=CRIMSON if edition == "internal" else MUTED, ha="right", va="center",
    )
    ax.plot([0.068, 0.932], [0.936, 0.936], color=INK, linewidth=1.1)
    ax.plot([0.068, 0.932], [0.931, 0.931], color=BORDER, linewidth=0.5)

    wm_x_end, _ = draw_wordmark(fig, ax, 0.068, 0.884, fontsize=36.0)
    ax.text(
        wm_x_end + 0.022, 0.889, "Boletáculo®, nuestro motor basado en IA · v0.0 -> v1.0 -> ∞",
        fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="baseline",
    )

    y = 0.850
    y = draw_wrapped(
        ax, 0.068, y,
        "Boletáculo®, nuestro motor basado en IA: cartografía geoespacial 3D y privada para Boletus spp.",
        max_width=0.864, fontsize=14.4, color=INK, family=_serif_family("bold"), weight="bold", linespacing=1.18,
    )
    y -= 0.004
    y = draw_wrapped(
        ax, 0.068, y,
        "Dosier divulgativo sin ecuaciones matemáticas: qué intenta predecir el modelo, cómo evoluciona en "
        "Boletaria Studio, qué fuentes oficiales utiliza, cómo valida su precisión y qué investigamos para el futuro.",
        max_width=0.864, fontsize=8.5, color=MUTED, family=_serif_family(style="italic"), style="italic", linespacing=1.28,
    )
    y -= 0.004
    ax.text(
        0.068, y, f"Autoría: {AUTHOR_OFFICIAL} · {YEAR_OFFICIAL} · Marco ETRS89 UTM 30N (EPSG:25830)",
        fontfamily=_sans_family("bold"), fontsize=7.3, fontweight="bold", color=SOFT, va="top",
    )

    draw_botanical_cover_art(fig, [0.068, 0.408, 0.864, 0.298], "Figura 1 — Boletus edulis · Relieve 3D y microclima de ladera en Boletaria Studio (EPSG:25830)")

    ay = 0.390
    ax.text(0.068, ay, "Qué es Boletáculo® en palabras claras", fontfamily=_sans_family("bold"), fontsize=7.5, fontweight="bold", color=TERRACOTTA, va="top")
    ay -= 0.017
    ay = draw_wrapped(
        ax, 0.068, ay,
        "Boletáculo®, nuestro motor basado en IA, impulsa el visor 3D Boletaria Studio. Combina mapas forestales y "
        "de relieve a 50 m con lluvia real de alta montaña para estimar dónde puede vivir el micelio y cuándo "
        "el clima dispara la brotación de boletus. Su versión v0.4 mide la estabilidad climática (AEMET y DeepMind "
        "WeatherNext 3), aprende de la comunidad sin revelar setales privados e identifica especies ibéricas difíciles "
        "como Boletus aereus descartando setas tóxicas al 100 %.",
        max_width=0.456, fontsize=7.9, color=SOFT, linespacing=1.30,
    )
    ay -= 0.006

    draw_card(ax, 0.068, 0.074, 0.456, ay - 0.074, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.084, ay - 0.010, "Tecnología propietaria y compromiso científico", fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")
    draw_wrapped(
        ax, 0.084, ay - 0.027,
        "Boletáculo® es tecnología propietaria basada en IA de Boletaria: tus coordenadas GPS nunca salen de tu "
        "dispositivo (0 bytes enviados). Liberamos periódicamente estudios, métricas, boletines fenológicos y "
        "conjuntos agregados abiertos para la comunidad micológica.",
        max_width=0.456 - 0.032, fontsize=7.25, color=SOFT, linespacing=1.25,
    )

    draw_card(ax, 0.542, 0.074, 0.390, 0.316, facecolor=WARM, edgecolor=BORDER, lw=0.9, radius=0.012)
    ax.text(0.562, 0.376, "Resultados clave verificados", fontfamily=_sans_family("bold"), fontsize=7.3, fontweight="bold", color=TERRACOTTA, va="top")
    ax.plot([0.562, 0.912], [0.360, 0.360], color=RULE, linewidth=0.6)

    kpis = [
        ("0,792", "Precisión anual LOYO (v0.2)", "Falsos negativos bajan de 54,9 % a 22,0 %", MOSS),
        ("0,715 -> 0,751", "Memoria privada por GPS (v0.3)", "Personalización local en tu dispositivo", OCEAN),
        ("0,691 -> 0,734", "Aprendizaje federado DP-FedAvg (v0.4)", "0,749 espacial y 18,8 % FN con núcleo local", TERRACOTTA),
        ("0 % -> 91,1 %", "Boletáculo® Vision v1.0 (B. aereus)", "Top-1 85,3 % · 98,9–99,4 % descarte tóxicas", CRIMSON),
    ]
    ky = 0.345
    for idx_k, (val, lbl, sub, col) in enumerate(kpis):
        if idx_k > 0:
            ax.plot([0.562, 0.912], [ky + 0.007, ky + 0.007], color="#E5DEC9", linewidth=0.5)
        ax.text(0.562, ky, val, fontfamily=_serif_family("bold"), fontsize=11.5, fontweight="bold", color=col, va="top")
        ax.text(0.562, ky - 0.021, lbl, fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=INK, va="top")
        ax.text(0.562, ky - 0.036, sub, fontfamily=_sans_family(), fontsize=6.3, color=MUTED, va="top")
        ky -= 0.0575
    ax.plot([0.562, 0.912], [0.114, 0.114], color=RULE, linewidth=0.6)
    draw_wrapped(
        ax, 0.562, 0.108,
        "Comarcas activas: Madrid (4) · Soria (2) · Segovia · Ávila\n"
        "Datos reales: 91+68 citas GBIF · 16 años AEMET · 3.950 fotos CV",
        max_width=0.352, fontsize=5.85, color=MUTED, is_sans=True, linespacing=1.24, para_gap=0.002,
    )

    ax.plot([0.068, 0.932], [0.056, 0.056], color=RULE, linewidth=0.6)
    ax.text(0.068, 0.043, f"{AUTHOR_OFFICIAL} · {YEAR_OFFICIAL} · Dosier divulgativo de Boletáculo®", fontfamily=_sans_family(), fontsize=6.9, color=MUTED, va="center")
    ax.text(0.932, 0.043, f"Página 1 de {total_pages}", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=SOFT, ha="right", va="center")
    pages.append(fig)

    # -------------------------------------------------------------------------
    # SHORT PAGE 2 — SECTION 1: WHAT EXACTLY DOES BOLETÁCULO® PREDICT?
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 2, total_pages, "1. Qué predice exactamente Boletáculo®")
    y = draw_section_head(
        ax, 0.916, "1",
        "¿Qué predice exactamente Boletáculo®? Ubicación y aparición",
        "Aclaración esencial antes de interpretar cualquier mapa en Boletaria Studio",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Una pregunta habitual al hablar de inteligencia artificial micológica es si el modelo predice la ubicación "
        "exacta de las setas, la probabilidad de que aparezcan en una fecha determinada o ambas cosas a la vez. "
        "En Boletáculo®, nuestro motor basado en IA, la respuesta es deliberadamente precisa: predice ambas dimensiones "
        "de manera separada y las combina en Boletaria Studio para identificar dónde y cuándo coinciden las condiciones óptimas.",
        max_width=0.864, fontsize=8.5, color=SOFT, linespacing=1.36,
    )
    y -= 0.012

    # 3 starring didactic pillar cards: (a) Location, (b) Timing, (c) Both coupled
    pred_cards = [
        ("a) Ubicación: idoneidad espacial del hábitat", MOSS, "Dónde puede existir el micelio (5–50 m)",
         "Evalúa de forma permanente si un rincón concreto del monte tiene las condiciones físicas y ecológicas "
         "para albergar micelio de boletus: tipo de suelo (silíceo o calizo), árboles huésped simbiontes "
         "(pino silvestre, roble melojo, castaño, haya o jara), altitud, pendiente, orientación, humedad "
         "topográfica acumulada en vaguadas y sombras solares hora a hora.\n"
         "Esta capa cambia muy despacio: distingue un pinar umbrío apto de un aparcamiento o una cresta seca."),
        ("b) Probabilidad de aparición temporal", OCEAN, "Cuándo el clima dispara la brotación",
         "Incluso el mejor pinar de la sierra permanece vacío si no ha llovido o si el suelo está helado. Esta "
         "segunda dimensión estima cuándo las lluvias reales acumuladas durante los últimos 25 días, la humedad "
         "del suelo, la temperatura edáfica y el choque térmico (lluvia efectiva entre 8 y 22 días antes sin "
         "heladas ni viento desecante) activan la fructificación del hongo.\n"
         "Responde a la pregunta clave de cada otoño: ¿está el bosque despierto esta semana o conviene esperar?"),
        ("c) Ambas a la vez: índice acoplado espacio-tiempo", TERRACOTTA, "Dónde y cuándo coinciden las dos condiciones",
         "Boletáculo® combina simultáneamente el mapa de hábitat y la probabilidad temporal de brotación en un "
         "único índice conjunto. Para que una ladera aparezca marcada con potencial alto deben cumplirse las dos "
         "condiciones a la vez: bosque ecológicamente apto y pulso climático favorable.\n"
         "Si falta el árbol huésped o si el suelo lleva semanas seco, la combinación cae automáticamente, evitando "
         "falsas alarmas tanto en verano seco como en zonas sin bosque tras una borrasca."),
    ]
    cw = 0.276
    ch = 0.345
    cx0 = 0.068
    for title_p, col_p, sub_p, body_p in pred_cards:
        draw_card(ax, cx0, y - ch, cw, ch, facecolor=CARD, edgecolor=col_p, lw=0.95, radius=0.009)
        ax.add_patch(Rectangle((cx0, y - 0.008), cw, 0.008, facecolor=col_p, edgecolor="none"))
        draw_wrapped(ax, cx0 + 0.013, y - 0.017, title_p, max_width=cw - 0.026, fontsize=7.3, color=col_p, is_sans=True, weight="bold", linespacing=1.22)
        ax.text(cx0 + 0.013, y - 0.051, sub_p, fontfamily=_serif_family(style="italic"), fontstyle="italic", fontsize=7.1, color=MUTED, va="top")
        ax.plot([cx0 + 0.013, cx0 + cw - 0.013], [y - 0.067, y - 0.067], color=BORDER, lw=0.55)
        draw_wrapped(ax, cx0 + 0.013, y - 0.077, body_p, max_width=cw - 0.026, fontsize=7.35, color=SOFT, linespacing=1.28, para_gap=0.004)
        cx0 += cw + 0.018
    y -= (ch + 0.016)

    # Visual conceptual flow diagram (ZERO equations!)
    flow_h = 0.170
    draw_card(ax, 0.068, y - flow_h, 0.864, flow_h, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.086, y - 0.012, "Esquema conceptual: de las condiciones biológicas a la experiencia real en el monte",
            fontfamily=_sans_family("bold"), fontsize=7.1, fontweight="bold", color=INK, va="top")

    fy_mid = y - 0.098
    f_boxes = [
        (0.084, fy_mid - 0.044, 0.168, 0.092, "1. Ubicación (dónde)\nSuelo, árbol huésped,\nrelieve 3D y sombras", CARD, MOSS),
        (0.282, fy_mid - 0.044, 0.168, 0.092, "2. Aparición (cuándo)\nLluvia real 25 días y\nchoque térmico", CARD, OCEAN),
        (0.484, fy_mid - 0.044, 0.194, 0.092, "3. Brotación biológica\nDónde y cuándo coinciden\nlas condiciones óptimas", CARD, TERRACOTTA),
        (0.716, fy_mid - 0.044, 0.198, 0.092, "4. Ajuste de afluencia\nAccesibilidad y fin de semana\n-> probabilidad de hallazgo", CARD, CRIMSON),
    ]
    for bx, by, bw, bh, blbl, bbg, bed in f_boxes:
        draw_card(ax, bx, by, bw, bh, facecolor=bbg, edgecolor=bed, lw=1.0, radius=0.007)
        ax.text(bx + bw / 2, by + bh / 2, blbl, fontfamily=_sans_family("bold"), fontsize=6.25, fontweight="bold", color=INK, ha="center", va="center", linespacing=1.28)
    ax.text(0.267, fy_mid + 0.002, "+", fontfamily=_sans_family("bold"), fontsize=12.0, fontweight="bold", color=MOSS, ha="center", va="center")
    ax.annotate("", xy=(0.480, fy_mid + 0.002), xytext=(0.453, fy_mid + 0.002), arrowprops=dict(arrowstyle="->", color=TERRACOTTA, lw=1.4))
    ax.annotate("", xy=(0.712, fy_mid + 0.002), xytext=(0.681, fy_mid + 0.002), arrowprops=dict(arrowstyle="->", color=CRIMSON, lw=1.4))
    y -= (flow_h + 0.014)

    # Critical clarification callout: biological fruiting vs full basket
    clar_h = y - 0.074
    draw_card(ax, 0.068, 0.074, 0.864, clar_h, facecolor=CARD, edgecolor=TERRACOTTA, lw=0.9, radius=0.010)
    ax.add_patch(Rectangle((0.068, 0.074), 0.008, clar_h, facecolor=TERRACOTTA, edgecolor="none"))
    ax.text(0.088, y - 0.013, "Aclaración fundamental: fructificación biológica frente a cesta llena",
            fontfamily=_sans_family("bold"), fontsize=7.4, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.088, y - 0.033,
        "Boletáculo® predice la fructificación ambiental del hongo, no garantiza regresar con la cesta llena. En un "
        "pinar idóneo tras lluvias otoñales el micelio puede brotar con abundancia y, sin embargo, un recolector que "
        "llegue un sábado al mediodía junto a un aparcamiento muy transitado encontrará el terreno ya peinado.\n"
        "Por ese motivo Boletáculo® incorpora un módulo específico de afluencia humana (distancia a pie desde "
        "aparcamientos, pendiente del camino y presión de fin de semana o festivos): así separa el potencial "
        "biológico del monte de la probabilidad real de hallazgo y ayuda a desconcentrar visitas hacia laderas "
        "más tranquilas y sostenibles.",
        max_width=0.864 - 0.040, fontsize=8.0, color=SOFT, linespacing=1.32, para_gap=0.004,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # SHORT PAGE 3 — SECTION 2: CONTINUOUS VISUAL TIMELINE (v0.0 -> v1.0 -> ∞)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 3, total_pages, "2. Evolución continua de Boletáculo®")
    y = draw_section_head(
        ax, 0.916, "2",
        "Evolución continua de Boletáculo® (v0.0 -> v1.0 -> ∞)",
        "Una arquitectura científica viva que aprende y se especializa temporada tras temporada",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Boletáculo®, nuestro motor basado en IA, no es una aplicación estática ni un modelo definitivo: evoluciona "
        "paso a paso validando cada capacidad nueva con datos reales antes de integrarla en Boletaria Studio. Las seis "
        "ilustraciones siguientes resumen su maduración desde la base cartográfica inicial hasta el despliegue nacional "
        "y su continuidad hacia futuras temporadas, sensores y líneas de investigación.",
        max_width=0.864, fontsize=8.3, color=SOFT, linespacing=1.33,
    )
    y -= 0.010

    timeline_steps = [
        ("v0.0", "Base biofísica", "Primeros pasos: suelo, árboles huésped y clima global (~9 km).",
         "AUC 0,783 · 54,9 % FN", MUTED, img_dir / "boletaculo_v00.png"),
        ("v0.1", "Relieve 3D y microclima", "Topografía 50 m, sombras solares horarias y humedad en vaguadas.",
         "Capta umbrías y vaguadas", OCEAN, img_dir / "boletaculo_v01.png"),
        ("v0.2", "Lluvia real de montaña", "Fusión con 12.766 días AEMET y validación año a año (16 años).",
         "AUC 0,792 · FN 22,0 %", MOSS, img_dir / "boletaculo_v02.png"),
        ("v0.3", "Memoria privada GPS", "Capa bayesiana en tu dispositivo + afluencia y escudo anticorrupción.",
         "GPS local: 0,715 -> 0,751", TERRACOTTA, img_dir / "boletaculo_v03.png"),
        ("v0.4", "Federado y visión CV", "Aprendizaje federado anónimo, FungiTastic CV y prueba WeatherNext 3.",
         "DP 0,734 · B. aereus 50 %", CRIMSON, img_dir / "boletaculo_v04.png"),
        ("v1.0", "Despliegue nacional", "Relieve LiDAR 2–5 m (MDT02), Vision v1.0 (85,3 % Top-1) y Recolector+.",
         "B. aereus 91,1 % · 99,4 % tóx.", INK, img_dir / "boletaculo_v10.png"),
    ]

    # Row 1: v0.0 -> v0.1 -> v0.2 ; Row 2: v0.3 -> v0.4 -> v1.0
    card_w = 0.264
    card_h = 0.266
    gap_x = 0.036
    row1_top = y
    row2_top = row1_top - card_h - 0.032

    for idx_t, (ver, stitle, sdesc, smetric, scol, spng) in enumerate(timeline_steps):
        row_i = idx_t // 3
        col_i = idx_t % 3
        cx = 0.068 + col_i * (card_w + gap_x)
        ctop = row1_top if row_i == 0 else row2_top
        cbot = ctop - card_h

        draw_card(ax, cx, cbot, card_w, card_h, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.010)
        ax.add_patch(Rectangle((cx, ctop - 0.007), card_w, 0.007, facecolor=scol, edgecolor="none"))

        # Version pill + title
        draw_card(ax, cx + 0.011, ctop - 0.034, 0.052, 0.021, facecolor=scol, edgecolor="none", lw=0.0, radius=0.005)
        ax.text(cx + 0.037, ctop - 0.0235, ver, fontfamily=_sans_family("bold"), fontsize=6.6, fontweight="bold", color=BG, ha="center", va="center")
        ax.text(cx + 0.070, ctop - 0.0235, stitle, fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=INK, va="center")

        # Transparent watercolor illustration centered cleanly
        if spng.exists():
            draw_transparent_png(fig, (cx + 0.022, cbot + 0.088, card_w - 0.044, 0.136), spng)

        # Concise description + verified metric footer
        draw_wrapped(ax, cx + 0.012, cbot + 0.082, sdesc, max_width=card_w - 0.024, fontsize=6.85, color=SOFT, is_sans=True, linespacing=1.24)
        draw_card(ax, cx + 0.010, cbot + 0.009, card_w - 0.020, 0.024, facecolor=WARM, edgecolor=BORDER, lw=0.5, radius=0.005)
        ax.text(cx + card_w / 2, cbot + 0.021, smetric, fontfamily=_sans_family("bold"), fontsize=6.3, fontweight="bold", color=scol, ha="center", va="center")

        # Horizontal connecting arrows within each row
        if col_i < 2:
            arr_y = cbot + card_h * 0.54
            ax.annotate("", xy=(cx + card_w + gap_x - 0.004, arr_y), xytext=(cx + card_w + 0.004, arr_y),
                        arrowprops=dict(arrowstyle="-|>", color=TERRACOTTA, lw=1.4))

    # Serpentine connector from v0.2 (Row 1 right) to v0.3 (Row 2 left)
    mid_gap_y = (row1_top - card_h + row2_top) * 0.5
    x_v02 = 0.068 + 2 * (card_w + gap_x) + card_w * 0.5
    x_v03 = 0.068 + card_w * 0.5
    ax.plot([x_v02, x_v02], [row1_top - card_h, mid_gap_y], color=TERRACOTTA, lw=1.2)
    ax.plot([x_v02, x_v03], [mid_gap_y, mid_gap_y], color=TERRACOTTA, lw=1.2)
    ax.annotate("", xy=(x_v03, row2_top + 0.002), xytext=(x_v03, mid_gap_y),
                arrowprops=dict(arrowstyle="-|>", color=TERRACOTTA, lw=1.3))

    # Open infinite continuation track below Row 2 (v1.0 -> ... -> ∞)
    inf_top = row2_top - card_h - 0.016
    inf_bot = 0.074
    inf_h = inf_top - inf_bot
    draw_card(ax, 0.068, inf_bot, 0.864, inf_h, facecolor=WARM, edgecolor=MOSS, lw=0.95, radius=0.010)

    # Vertical dashed drop from v1.0 card into the open infinity track
    x_v10 = 0.068 + 2 * (card_w + gap_x) + card_w * 0.5
    ax.plot([x_v10, x_v10], [row2_top - card_h, inf_top], color=MOSS, lw=1.2, ls=(0, (3, 3)))

    # Left-to-right open dotted track fading into the ∞ badge
    track_y = inf_bot + inf_h * 0.50
    ax.text(0.088, track_y + 0.022, "v1.x -> ∞ · Línea evolutiva continua (sin fecha de cierre)",
            fontfamily=_sans_family("bold"), fontsize=7.5, fontweight="bold", color=MOSS, va="center")
    draw_wrapped(
        ax, 0.088, track_y + 0.007,
        "Boletáculo® sigue aprendiendo cada campaña: integra nuevas temporadas climáticas, estaciones hidrográficas, "
        "parcelas de productividad (kg/ha), imágenes satelitales semanales e investigación en aprendizaje activo.",
        max_width=0.560, fontsize=7.25, color=SOFT, linespacing=1.28,
    )

    # Dotted line + fading nodes -> ∞ medallion on the right
    ax.plot([0.672, 0.822], [track_y, track_y], color=MOSS, lw=1.6, ls=(0, (3, 4)))
    for dx_pt, alp in [(0.680, 0.35), (0.715, 0.55), (0.750, 0.75), (0.785, 0.90)]:
        ax.scatter([dx_pt], [track_y], s=22, color=TERRACOTTA, alpha=alp, zorder=5)

    # Circular ∞ badge (aspect-corrected ellipse)
    rad_x = 0.036
    rad_y = rad_x * (A4_W / A4_H)
    ax.add_patch(Ellipse((0.868, track_y), width=2 * rad_x, height=2 * rad_y, facecolor=MOSS, edgecolor=TERRACOTTA, lw=1.5, zorder=6))
    ax.text(0.868, track_y, "∞", fontfamily=_serif_family("bold"), fontsize=21.0, fontweight="bold", color=BG, ha="center", va="center", zorder=7)
    pages.append(fig)

    # -------------------------------------------------------------------------
    # SHORT PAGE 4 — SECTION 3: OFFICIAL DATA SOURCES & CARTOGRAPHIC BASE
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 4, total_pages, "3. Fuentes oficiales y base cartográfica")
    y = draw_section_head(
        ax, 0.916, "3",
        "Fuentes oficiales de datos y base cartográfica en España",
        "Transparencia total: cada predicción nace de cartografía pública y observaciones verificables",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "A diferencia de los sistemas opacos que no explican de dónde obtienen sus mapas, Boletáculo® integra "
        "directamente capas oficiales de relieve, bosque, suelo, clima y normativa de acceso público en España, "
        "alineadas sobre una malla métrica homogénea de 50 m (EPSG:25830). El catálogo completo figura en la tabla "
        "siguiente y se amplía con todo el detalle técnico en el paper científico completo.",
        max_width=0.864, fontsize=8.2, color=SOFT, linespacing=1.32,
    )
    y -= 0.008

    y = draw_official_sources_table(ax, y, compact=True) - 0.014

    draw_card(ax, 0.068, 0.074, 0.864, y - 0.074, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, y - 0.013, "Figura 2 · Relieve real IGN MDT05 en Lozoya–Morcuera y calendario natural de brotación",
            fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=MOSS, va="top")
    plot_lozoya_dem(fig, [0.108, 0.195, 0.432, 0.280], data)
    plot_gbif_phenology(fig, [0.605, 0.195, 0.298, 0.280], data)
    draw_wrapped(
        ax, 0.086, 0.134,
        "Figura 2. (A) Relieve real del Valle del Lozoya–Morcuera (920–2.129 m) con citas verificadas de Boletus spp. "
        "(B) Calendario mensual observado en la Comunidad de Madrid (n = 182 citas deduplicadas): pulso temprano estival "
        "de B. reticulatus (mayo–julio) y gran florada otoñal de octubre y noviembre.",
        max_width=0.864 - 0.036, fontsize=7.3, color=MUTED, is_sans=True, linespacing=1.30,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # SHORT PAGE 5 — SECTION 4: HOW BOLETÁCULO® THINKS (NO EQUATIONS) & ABLATION
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 5, total_pages, "4. Cómo piensa Boletáculo®")
    y = draw_section_head(
        ax, 0.916, "4",
        "Cómo piensa Boletáculo® (explicado sin ecuaciones)",
        "Tres bloques transparentes que evitan memorizar caminos y respetan la ecología del bosque",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Con 91 hallazgos validados en cuatro comarcas piloto, un algoritmo de caja negra tendería a memorizar "
        "los senderos donde suelen pasear los aficionados y fallaría en cuanto cambiase la meteorología del otoño. "
        "Boletáculo® evita esa trampa organizando el razonamiento en tres bloques ecológicos claros:",
        max_width=0.864, fontsize=8.4, color=SOFT, linespacing=1.34,
    )
    y -= 0.010

    cards_c = [
        ("1. Dónde: hábitat estructural", MOSS,
         "Cruza siete capas fijas del territorio: árbol huésped (roble, pino, castaño, haya o jara), altitud, "
         "espesura de copas medida por LiDAR, acidez del suelo, vaguadas que concentran humedad, pendiente y "
         "orientación. Si falta el árbol simbionte o el suelo es asfalto, el potencial cae automáticamente a cero."),
        ("2. Cuándo: microclima y choque", OCEAN,
         "Traslada la lluvia real y la temperatura de las estaciones de montaña a cada ladera de 50 m teniendo "
         "en cuenta su altitud y las sombras solares de cada hora. Mide la humedad acumulada durante 25 días y "
         "detecta el choque térmico: lluvia suficiente entre 8 y 22 días antes sin heladas ni viento seco."),
        ("3. Memoria privada de setal", TERRACOTTA,
         "Cuando guardas un hallazgo en tu dispositivo dentro de Boletaria Studio, Boletáculo® refuerza localmente ese "
         "rodal micorrizado (en un radio de 180 m) y reconoce qué laderas gemelas —mismo árbol, cota y orientación— "
         "comparten el mismo pulso climático durante los siguientes 12 días, sin compartir nunca tus coordenadas."),
    ]
    cx0 = 0.068
    cw = 0.276
    ch = 0.232
    for ctitle, ccol, cbody in cards_c:
        draw_card(ax, cx0, y - ch, cw, ch, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.008)
        ax.add_patch(Rectangle((cx0, y - 0.007), cw, 0.007, facecolor=ccol, edgecolor="none"))
        ax.text(cx0 + 0.014, y - 0.018, ctitle, fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=ccol, va="top")
        draw_wrapped(ax, cx0 + 0.014, y - 0.039, cbody, max_width=cw - 0.028, fontsize=7.55, color=SOFT, linespacing=1.31)
        cx0 += cw + 0.018
    y -= (ch + 0.014)

    fig3_bot = 0.206
    draw_card(ax, 0.068, fig3_bot, 0.864, y - fig3_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, y - 0.014, "Figura 3 · Especialización térmica por especie y aprendizaje privado según distancia",
            fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=MOSS, va="top")
    plot_species_temp_curves(fig, [0.110, 0.300, 0.370, 0.200], use_math=False)
    plot_bayesian_spatial_decay(fig, [0.556, 0.300, 0.346, 0.200], use_math=False)
    draw_wrapped(
        ax, 0.086, 0.252,
        "Figura 3. (A) Cada especie tiene su ventana térmica propia: B. pinophilus tolera suelos fríos (9,5–17,5 °C), "
        "mientras B. aereus prefiere sustratos más cálidos (15,5–23,5 °C). (B) Un hallazgo confirmado refuerza el "
        "micelio en su radio cercano (180 m) y eleva suavemente el potencial en laderas ecológicamente gemelas.",
        max_width=0.864 - 0.036, fontsize=7.25, color=MUTED, is_sans=True, linespacing=1.28,
    )

    draw_card(ax, 0.068, 0.074, 0.864, 0.116, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.text(0.086, 0.178, "Qué demuestra el estudio de ablación (qué factores pesan más al predecir)",
            fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.086, 0.158,
        "• En la ubicación («dónde»): el árbol huésped es el pilar individual más potente (0,684 de precisión aislada), "
        "refinado por la pendiente del terreno y la densidad de copas medida con LiDAR.\n"
        "• En el momento («cuándo»): la temperatura del suelo dirige la ventana anual y el choque térmico de 8–22 días "
        "es el indicador número uno para acertar qué semana de otoño brotará el bosque.\n"
        "• Calibración con lluvia real de montaña: sin ella, los avisos perdidos (falsos negativos) se disparan del 22,0 % al 57,1 %.",
        max_width=0.864 - 0.036, fontsize=7.4, color=SOFT, linespacing=1.28, para_gap=0.0025,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # SHORT PAGE 6 — SECTION 5: BENCHMARK VS ALTERNATIVE MODELS (16 YEARS LOYO)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 6, total_pages, "5. Comparativa frente a otros modelos")
    y = draw_section_head(
        ax, 0.916, "5",
        "Comparativa frente a otros modelos en 16 años reales",
        "Por qué los algoritmos de caja negra memorizan el pasado y vence el enfoque híbrido",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Para probar que Boletáculo® aporta una mejora real, evaluamos ocho enfoques distintos sobre los mismos 16 años "
        "de datos (2011–2026, 91 citas GBIF). Utilizamos validación año a año (LOYO): para predecir cada temporada, "
        "el modelo solo puede consultar los otros 15 años, impidiendo hacer trampas con el futuro. Comparamos azar, "
        "reglas fijas, solo mapa forestal, modelos lineales sobre clima grueso, árboles complejos y Boletáculo®.",
        max_width=0.864, fontsize=8.25, color=SOFT, linespacing=1.32,
    )
    y -= 0.008

    y_after_tbl = draw_benchmark_table(ax, y, data, row_step=0.0242)

    fig4_top = y_after_tbl - 0.012
    fig4_bot = 0.208
    draw_card(ax, 0.068, fig4_bot, 0.864, fig4_top - fig4_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig4_top - 0.013, "Figura 4 · Precisión fuera de muestra frente a sobreajuste (validación LOYO de 16 años)",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")

    plot_benchmark_auc_bars(fig, [0.195, 0.280, 0.285, 0.222], data, use_math=False)
    plot_benchmark_overfit_fn(fig, [0.580, 0.280, 0.325, 0.222], data)

    draw_wrapped(
        ax, 0.086, 0.246,
        "Figura 4. (A) Boletáculo® lidera la precisión temporal anual (0,792) e intraaño (0,627 frente a 0,586 y 0,559 de "
        "los árboles de decisión complejos). (B) Los modelos puramente estadísticos memorizan el entrenamiento (brechas de "
        "+0,221 a +0,235) y disparan los falsos negativos hasta el 93,4 %, mientras Boletáculo® los mantiene en 22,0 % (17,8 % con GPS).",
        max_width=0.864 - 0.036, fontsize=7.15, color=MUTED, is_sans=True, linespacing=1.26,
    )

    draw_card(ax, 0.068, 0.074, 0.864, 0.120, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.008)
    ax.text(0.086, 0.182, "Conclusión práctica de la comparativa", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.086, 0.162,
        "Con un centenar de citas verificadas por comarca, los algoritmos puramente estadísticos aprenden dónde "
        "suele aparcar la gente, pero fallan al anticipar qué semana del otoño brotará la seta. Al apoyarse en "
        "ecología forestal y lluvia real de montaña, Boletáculo® consigue una brecha de sobreajuste casi nula (-0,001) "
        "y explica en todo momento por qué recomienda o descarta una ladera.",
        max_width=0.864 - 0.036, fontsize=7.65, color=SOFT, linespacing=1.30,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # SHORT PAGE 7 — SECTION 6: CLIMATE SENSITIVITY (AEMET vs ERA5 vs WN3)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 7, total_pages, "6. Sensibilidad climática y WeatherNext 3")
    y = draw_section_head(
        ax, 0.916, "6",
        "Sensibilidad climática: AEMET, ERA5-Land y DeepMind WeatherNext 3",
        "Qué ocurre con la predicción cuando el mapa meteorológico subestima la lluvia de montaña",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "En zonas de sierra, los modelos meteorológicos globales de rejilla gruesa (~9 km, como ERA5-Land) "
        "suavizan las cumbres y pierden buena parte de la lluvia real: en el Puerto de Navacerrada, los pluviómetros "
        "de AEMET registran un 79 % más de lluvia otoñal que ERA5-Land (13.660 mm acumulados frente a 7.948 mm). "
        "Por eso sometimos a Boletáculo® a una prueba de estrés simulando errores de lluvia (-50 % a +30 %) y "
        "temperatura (-2,5 a +2,5 °C), comparando esa degradación con la precisión esperada de Google DeepMind "
        "WeatherNext 3, un nuevo sistema probabilístico horario con cabezales topográficos de estación a ~5 km.",
        max_width=0.864, fontsize=8.2, color=SOFT, linespacing=1.31,
    )
    y -= 0.008

    fig5_top = y
    fig5_bot = 0.304
    draw_card(ax, 0.068, fig5_bot, 0.864, fig5_top - fig5_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig5_top - 0.013, "Figura 5 · Estabilidad de Boletáculo® ante errores de lluvia y temperatura (n = 91)",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")

    plot_climate_sensitivity_curves(fig, [0.118, 0.398, 0.365, 0.312], [0.556, 0.398, 0.348, 0.312], data, use_math=False)

    draw_wrapped(
        ax, 0.086, 0.346,
        f"Figura 5. (A) Perder un 50 % de lluvia orográfica (típico de rejillas gruesas en cumbres) hace caer la precisión "
        f"otoñal de 0,630 a 0,587. (B) Un error frío de -2,5 °C dispara los falsos negativos del 22,0 % al 34,1 %. En cambio, "
        f"dentro de la banda de WeatherNext 3 (±15 % lluvia y ±0,5 °C), Boletáculo® conserva un AUC anual de "
        f"{fmt_es(wn3['temp_year_auc_min'])}–{fmt_es(wn3['temp_year_auc_max'])} y otoñal de {fmt_es(wn3['temp_aut_auc_min'])}–{fmt_es(wn3['temp_aut_auc_max'])}.",
        max_width=0.864 - 0.036, fontsize=7.15, color=MUTED, is_sans=True, linespacing=1.26,
    )

    bot_y = 0.288
    card_h5 = 0.214
    draw_card(ax, 0.068, bot_y - card_h5, 0.422, card_h5, facecolor=WARM, edgecolor=MOSS, lw=0.85, radius=0.010)
    t_pas = _sanitize_public_text("Pasado reciente (0 a -25 días): AEMET y SAIH")
    ax.text(0.084, bot_y - 0.013, t_pas, fontfamily=_sans_family("bold"), fontsize=_fit_fontsize(t_pas, 0.390, _sans_family("bold"), 6.9, weight="bold"), fontweight="bold", color=MOSS, va="top")
    ax.plot([0.084, 0.474], [bot_y - 0.030, bot_y - 0.030], color=RULE, lw=0.6)
    draw_wrapped(
        ax, 0.084, bot_y - 0.040,
        "Para saber cuánta humedad real guarda hoy el suelo de las últimas tres semanas, Boletáculo® se apoya en "
        "pluviómetros observados de AEMET y cabeceras hidrográficas SAIH. Así evita la ceguera orográfica de las "
        f"mallas de 9 km, donde la precisión otoñal cae hasta {fmt_es(era5_env['temp_aut_auc_min'])} y los fallos "
        f"alcanzan el {fmt_es(era5_env['fn_rate_pct_max'], 1)} %.",
        max_width=0.422 - 0.032, fontsize=7.55, color=SOFT, linespacing=1.30,
    )

    draw_card(ax, 0.510, bot_y - card_h5, 0.422, card_h5, facecolor=CARD, edgecolor=OCEAN, lw=0.85, radius=0.010)
    ax.text(0.526, bot_y - 0.013, "Previsión (+1 a +15 días): DeepMind WeatherNext 3", fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=OCEAN, va="top")
    ax.plot([0.526, 0.916], [bot_y - 0.030, bot_y - 0.030], color=RULE, lw=0.6)
    draw_wrapped(
        ax, 0.526, bot_y - 0.040,
        "Para mirar hacia adelante hasta dos semanas vista, Boletáculo® adopta Google DeepMind WeatherNext 3 en "
        "Google Earth Engine: aporta previsión horaria probabilística con cabezales topográficos a ~5 km y lluvia "
        "calibrada por satélite (IMERG/PARDIG). Su rango de error habitual mantiene intacta la utilidad operativa "
        f"de Boletáculo® ({fmt_es(wn3['fn_rate_pct_min'], 1)}–{fmt_es(wn3['fn_rate_pct_max'], 1)} % FN).",
        max_width=0.422 - 0.032, fontsize=7.55, color=SOFT, linespacing=1.30,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # SHORT PAGE 8 — SECTION 7: PRIVATE FEDERATED LEARNING (OPENFOLD EXAMPLE)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 8, total_pages, "7. Aprendizaje federado privado")
    y = draw_section_head(
        ax, 0.916, "7",
        "Cómo mejora Boletáculo® sin ver jamás tus setales",
        "Aprendizaje federado privado (ejemplo biomédico OpenFold y Melloddy) + memoria local GPS",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Ningún recolector quiere subir sus setales privados a un servidor central. Para resolver este dilema "
        "sin renunciar a aprender de la comunidad, Boletáculo® v0.4 se inspira en una solución probada en la "
        "industria biomédica y farmacéutica: consorcios como OpenFold (Ahdritz et al., Nature Methods 2024) y "
        "Melloddy (Oldenhof et al., JCIM 2023), donde laboratorios competidores entrenan juntos un modelo común "
        "de proteínas o medicamentos sin revelar jamás sus moléculas confidenciales. En Boletáculo® aplicamos esa "
        "misma filosofía en dos mundos completamente separados:",
        max_width=0.864, fontsize=8.05, color=SOFT, linespacing=1.30,
    )
    y -= 0.008

    diag_h = 0.155
    draw_card(ax, 0.068, y - diag_h, 0.864, diag_h, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.086, y - 0.011, "Esquema de privacidad: qué se queda en tu móvil frente a qué mejora el modelo común",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=TERRACOTTA, va="top")

    d_boxes = [
        (0.086, y - 0.138, 0.245, 0.100, "1. En tu dispositivo (privado)\nTu setal GPS (180 m) y fecha\n0 bytes enviados al servidor\nPrecisión local: 0,715 -> 0,749", CARD, MOSS),
        (0.378, y - 0.138, 0.245, 0.100, "2. Resumen anónimo con ruido\nSolo 4 señales de clima y suelo\nSin latitud, longitud ni comarca\nEnvío: 20 bytes/ronda + ruido DP", CARD, OCEAN),
        (0.670, y - 0.138, 0.244, 0.100, "3. Boletáculo® global mejorado\nCombina K = 5 grupos federados\nAprende qué pesa más al brotar\nAUC anual: 0,691 -> 0,734", CARD, TERRACOTTA),
    ]
    for bx, by, bw, bh, blbl, bbg, bed in d_boxes:
        draw_card(ax, bx, by, bw, bh, facecolor=bbg, edgecolor=bed, lw=1.0, radius=0.007)
        ax.text(bx + bw / 2, by + bh / 2, blbl, fontfamily=_sans_family("bold"), fontsize=6.3, fontweight="bold", color=INK, ha="center", va="center", linespacing=1.28)
    ax.annotate("", xy=(0.374, y - 0.088), xytext=(0.335, y - 0.088), arrowprops=dict(arrowstyle="->", color=OCEAN, lw=1.3))
    ax.annotate("", xy=(0.666, y - 0.088), xytext=(0.627, y - 0.088), arrowprops=dict(arrowstyle="->", color=TERRACOTTA, lw=1.3))
    y -= (diag_h + 0.012)

    fig6_bot = 0.195
    draw_card(ax, 0.068, fig6_bot, 0.864, y - fig6_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, y - 0.013, "Figura 6 · Simulación real DP-FedAvg (K = 5 grupos, n = 91) y aprendizaje privado por GPS",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")

    plot_federated_privacy_curve(fig, [0.118, 0.284, 0.378, 0.278], data, title="A. Precisión según nivel de privacidad (LOYO)", use_math=False)
    plot_gps_learning_curve(fig, [0.562, 0.284, 0.342, 0.278], data, title="B. Mejora privada por chinchetas GPS")

    eps8_row = next(r for r in fl_v04["dp_fedavg_results"] if r["epsilon"] == "8.0")
    eps3_row = next(r for r in fl_v04["dp_fedavg_results"] if r["epsilon"] == "3.0")
    draw_wrapped(
        ax, 0.086, 0.232,
        f"Figura 6. (A) Partiendo de un modelo sin federar (0,691), el aprendizaje federado con privacidad diferencial eleva la "
        f"precisión a {fmt_es(eps3_row['temp_year_auc'])} (privacidad alta) y {fmt_es(eps8_row['temp_year_auc'])} (privacidad óptima, "
        f"nivel 8; FN bajan de 23,1 % a {fmt_es(eps8_row['fn_rate_pct'], 1)} %). (B) En paralelo, tus chinchetas locales suben la precisión hasta 0,751.",
        max_width=0.864 - 0.036, fontsize=7.15, color=MUTED, is_sans=True, linespacing=1.25,
    )

    draw_card(ax, 0.068, 0.074, 0.864, 0.106, facecolor=WARM, edgecolor=MOSS, lw=0.85, radius=0.008)
    ax.text(0.086, 0.168, "Resultado combinado: lo mejor de la comunidad y de tu memoria privada",
            fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=MOSS, va="top")
    draw_wrapped(
        ax, 0.086, 0.148,
        "Al superponer tu memoria local privada (radio de 180 m, 0 bytes enviados) sobre el modelo global entrenado "
        "de forma federada (nivel de privacidad 8), la precisión espacial en citas nunca vistas sube de 0,715 a 0,749, "
        "la precisión combinada alcanza 0,720 y los falsos negativos descienden al 18,8 %.",
        max_width=0.864 - 0.036, fontsize=7.6, color=SOFT, linespacing=1.28,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # SHORT PAGE 9 — SECTION 8: HUMAN FACTOR, ANTI-CORRUPTION & FUNGITASTIC CV
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 9, total_pages, "8. Factor humano y visión FungiTastic")
    y = draw_section_head(
        ax, 0.916, "8",
        "Afluencia humana, escudo anticorrupción y visión FungiTastic",
        "Del monte real a la seguridad alimentaria en campo sin depender de internet ni de GPU",
    )

    # Top two cards: Human crowding + Anti-corruption shield
    top_h = 0.186
    draw_card(ax, 0.068, y - top_h, 0.422, top_h, facecolor=WARM, edgecolor=TERRACOTTA, lw=0.85, radius=0.008)
    ax.text(0.084, y - 0.013, "Factor humano probado en La Morcuera", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.084, y - 0.033,
        "Nuestro análisis sobre 91 hallazgos reales frente a 1.500 puntos forestales confirma que los rodales a menos "
        "de 15 min a pie de un aparcamiento concentran casi nueve veces más visitas que el resto del bosque.\n"
        "En La Morcuera, una ladera a 14,6 min cae del 66,0 % efectivo un martes al 45,8 % un sábado (-30,6 %), "
        "mientras una vaguada remota a 75,8 min mantiene un 70,9 % efectivo.",
        max_width=0.422 - 0.032, fontsize=7.3, color=SOFT, linespacing=1.26, para_gap=0.003,
    )

    draw_card(ax, 0.510, y - top_h, 0.422, top_h, facecolor=CARD, edgecolor=CRIMSON, lw=0.85, radius=0.008)
    ax.text(0.526, y - 0.013, "Escudo anticorrupción contra reportes falsos", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=CRIMSON, va="top")
    draw_wrapped(
        ax, 0.526, y - 0.033,
        "Cada aviso ciudadano pasa siete comprobaciones independientes (árbol huésped, clima real AEMET, "
        "coherencia fotográfica EXIF, visión computacional y reputación). Devuelve un riesgo de 0 % a 100 %.\n"
        "En las pruebas de La Morcuera, chinchetas falsas en asfalto (96,0 %), cumbre helada (99,8 %) o foto "
        "manipulada (99,4 %) pasan automáticamente a cuarentena con peso cero.",
        max_width=0.422 - 0.032, fontsize=7.3, color=SOFT, linespacing=1.26, para_gap=0.003,
    )
    y -= (top_h + 0.014)

    y = draw_subhead(ax, 0.068, y, "Visión computacional con FungiTastic: rescatar Boletus aereus y descartar tóxicas", color=MOSS)
    y = draw_wrapped(
        ax, 0.068, y,
        "FungiTastic es un catálogo científico abierto de visión computacional que reconoce 2.829 especies de hongos "
        "a partir de fotografías. Sin embargo, al estar entrenado sobre todo con datos del norte de Europa, no incluía "
        "el apreciado Boletus aereus ibérico (0 % de acierto inicial). Mediante aprendizaje por transferencia —reutilizando "
        "su cerebro visual ya entrenado y ajustando solo una capa final ligera— logramos identificarlo en CPU sin GPU.",
        max_width=0.864, fontsize=7.95, color=SOFT, linespacing=1.29,
    )
    y -= 0.008

    fig7_top = y
    fig7_bot = 0.194
    draw_card(ax, 0.068, fig7_bot, 0.864, fig7_top - fig7_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig7_top - 0.013, "Figura 7 · Aprendizaje por transferencia sobre 28 fotos reales de campo (ConvNeXt-Base, CPU)",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")

    plot_fungitastic_transfer_bars(fig, [0.115, 0.272, 0.455, 0.236], data, title="A. Mejora en B. aereus y descarte seguro")

    draw_card(ax, 0.592, 0.272, 0.320, 0.236, facecolor=WARM, edgecolor=BORDER, lw=0.75, radius=0.008)
    ax.text(0.606, 0.496, "Balance real medido en CPU", fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=TERRACOTTA, va="top")
    lr_ft = ft_v04["l2_logreg_loocv"]
    cp_ft = ft_v04["cosine_prototype_loocv"]
    t_ft = ft_v04["timing"]
    draw_wrapped(
        ax, 0.606, 0.474,
        f"• Rescate de Boletus aereus: pasa del 0,0 % inicial al {fmt_es(lr_ft['boletus_aereus_acc_pct'], 1)} % "
        f"con regresión logística L2 ({fmt_es(cp_ft['boletus_aereus_acc_pct'], 1)} % con prototipo coseno).\n"
        f"• Desempeño global (7 especies ibéricas): exactitud del {fmt_es(lr_ft['overall_acc_pct'], 1)} %, "
        f"Macro-F1 del {fmt_es(lr_ft['macro_f1_pct'], 1)} % y 100 % en Boletus pinophilus.\n"
        f"• Seguridad alimentaria prioritaria: 100 % de rechazo en tóxicas o amargas (0 falsos comestibles).\n"
        f"• Desempeño escalado en Vision v1.0 (n = 3.950; test ciego n = 586): Top-1 {fmt_es(data['vision_bench']['models_on_test_n586']['boletaculo_vision_head_only']['top1_acc_pct'], 1)} %, "
        f"B. aereus {fmt_es(data['vision_bench']['models_on_test_n586']['boletaculo_vision_head_only']['boletus_aereus_top1_pct'], 1)} % y rechazo {fmt_es(data['vision_bench']['models_on_test_n586']['boletaculo_vision_dual_l2sp_safety_gate']['toxic_rejection_pct'], 1)} %.\n"
        f"• Velocidad en CPU sin GPU: {fmt_es(t_ft['per_image_cpu_ms'], 0)} ms por fotografía.",
        max_width=0.292, fontsize=6.7, color=SOFT, linespacing=1.22, para_gap=0.0025,
    )
    draw_wrapped(
        ax, 0.086, 0.232,
        "Figura 7. Validación dejando una foto fuera cada vez (LOOCV) sobre 28 imágenes de campo de 4 boletus comestibles "
        "y 3 especies tóxicas o amargas. El modelo nunca sustituye la revisión de un experto, pero actúa como filtro preventivo.",
        max_width=0.864 - 0.036, fontsize=6.9, color=MUTED, is_sans=True, linespacing=1.22,
    )

    gnss_h = 0.106
    draw_card(ax, 0.068, 0.074, 0.864, gnss_h, facecolor=WARM, edgecolor=OCEAN, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.074), 0.006, gnss_h, facecolor=OCEAN, edgecolor="none"))
    ax.text(0.086, 0.171, "Sensibilidad de la ubicación GPS del teléfono móvil bajo bosque (cota ±25 m -> ±0,3 m IGN)",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=OCEAN, va="top")
    draw_wrapped(
        ax, 0.086, 0.152,
        "Bajo arbolado de montaña, el GPS de un móvil oscila entre CEP50 5–10 m (pinar aclarado) y 10–18 m (hayedo o "
        "vaguada cerrada, CEP95 hasta 35 m), con altitud bruta desviada ±10–25 m. Boletáculo® corrige la altura al vuelo "
        "proyectando sobre IGN MDT02/05 (±0,2 m) y absorbe el ruido horizontal mediante vecindad de 150 m (+0,116 ROC-AUC) "
        "y núcleo micelial de 180 m, evitando que la deriva posicional degrade la predicción.",
        max_width=0.828, fontsize=7.0, color=SOFT, linespacing=1.24,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # SHORT PAGE 10 — SECTION 9: FUTURE HORIZON (ACTIVE LEARNING & MEMORIES)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 10, total_pages, "9. Horizonte futuro: aprendizaje activo y recuerdos")
    y = draw_section_head(
        ax, 0.916, "9",
        "Horizonte futuro: aprendizaje activo y recuerdos humanos",
        "Posibles funcionalidades futuras en fase de investigación para Boletáculo® y Boletaria Studio",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Más allá de las capacidades ya operativas, el equipo de investigación de Boletaria evalúa dos posibles "
        "funcionalidades futuras para acelerar el aprendizaje de Boletáculo®, nuestro motor basado en IA, sin "
        "comprometer jamás su precisión ni la privacidad de los setales: (1) aprender preguntando justo donde "
        "el motor más duda (aprendizaje activo con validadores acreditados) y (2) aprovechar recuerdos humanos de "
        "setales pasados mediante bandas de incertidumbre en Boletaria Studio sin contaminar el calendario climático.",
        max_width=0.864, fontsize=8.05, color=SOFT, linespacing=1.30,
    )
    y -= 0.008

    fig8_top = y
    fig8_bot = 0.354
    draw_card(ax, 0.068, fig8_bot, 0.864, fig8_top - fig8_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig8_top - 0.013, "Figura 8 · Simulaciones reales de investigación futura sobre 91 citas (cero ecuaciones)",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")

    plot_active_learning_curves(
        fig, [0.134, 0.440, 0.350, 0.278], data, metric="spatial",
        title="A. Aprender donde más duda (Active Learning)", use_math=False,
    )
    plot_memory_regimes_temporal(
        fig, [0.560, 0.440, 0.346, 0.278], data, metric="fpr_ctrl_pct",
        title="B. Recuerdos humanos: sin control vs. bandas", use_math=False,
    )

    draw_wrapped(
        ax, 0.086, 0.394,
        "Figura 8. (A) Combinar duda del motor y diversidad de bosque ahorra hasta un 33 % de salidas de campo frente "
        "al muestreo al azar (y 17–18 % en precisión acoplada). (B) Introducir recuerdos con fechas imprecisas sin "
        "control dispara las falsas alarmas hasta el 85,6 % (empeora el 65 % de escenarios); usar bandas y filtro logra 0 % de degradación.",
        max_width=0.864 - 0.036, fontsize=7.1, color=MUTED, is_sans=True, linespacing=1.25,
    )

    bot10_y = 0.338
    card10_h = 0.264
    draw_card(ax, 0.068, bot10_y - card10_h, 0.422, card10_h, facecolor=WARM, edgecolor=MOSS, lw=0.85, radius=0.010)
    ax.text(0.084, bot10_y - 0.013, "1. Aprender preguntando donde más duda", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=MOSS, va="top")
    ax.plot([0.084, 0.474], [bot10_y - 0.030, bot10_y - 0.030], color=RULE, lw=0.6)
    draw_wrapped(
        ax, 0.084, bot10_y - 0.040,
        "• Ahorro real de trabajo de campo: al reducir WeatherNext 3 la incertidumbre del clima, el 70,5 % de la "
        "duda en monte virgen pasa a ser espacial. Priorizar laderas inciertas y diversas ahorra hasta un 33 % de "
        "salidas con validadores acreditados (evitando el sesgo de aparcar cerca y falsos ceros).\n"
        "• Fotos dudosas al 85–92 %: el módulo visual FungiTastic detecta automáticamente qué fotografías son "
        "ambiguas (AUROC 0,856–0,923). Escalar a un experto la mitad más dudosa eleva el acierto del 53,6 % al "
        "85,7 %, manteniendo el 100 % de rechazo de especies tóxicas.",
        max_width=0.422 - 0.032, fontsize=7.2, color=SOFT, linespacing=1.25, para_gap=0.003,
    )

    draw_card(ax, 0.510, bot10_y - card10_h, 0.422, card10_h, facecolor=CARD, edgecolor=TERRACOTTA, lw=0.85, radius=0.010)
    ax.text(0.526, bot10_y - 0.013, "2. Recuerdos humanos sin contaminar el motor", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=TERRACOTTA, va="top")
    ax.plot([0.526, 0.916], [bot10_y - 0.030, bot10_y - 0.030], color=RULE, lw=0.6)
    draw_wrapped(
        ax, 0.526, bot10_y - 0.040,
        "• Cuándo estropean Boletáculo®: si se mezclan sin control recuerdos con fechas aproximadas (±30 a ±60 días) "
        "o errores de más de 1,5 km, el motor empeora en 49 de 75 escenarios (65,3 %) y dispara las falsas alarmas.\n"
        "• Cuándo sí lo mejoran (0 % de degradación): con la futura herramienta de «memoria asistida con bandas de "
        "incertidumbre» en Boletaria Studio, los recuerdos de ladera precisos (≤ 500 m) y fechas acotadas (≤ 15 días) "
        "recuperan cerca del 79 % de la mejora de un GPS real; si la fecha es vaga, solo refinan el mapa del bosque "
        "sin tocar jamás el calendario climático.",
        max_width=0.422 - 0.032, fontsize=7.2, color=SOFT, linespacing=1.25, para_gap=0.003,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # SHORT PAGE 11 — SECTION 10: 8-COMARCA BENCHMARK (MADRID + CASTILLA Y LEÓN)
    # -------------------------------------------------------------------------
    zb_all = data["zones_bench"]
    zb_m = zb_all["by_region"]["madrid"]["spatiotemporal"]
    zb_c = zb_all["by_region"]["cyl"]["spatiotemporal"]

    fig, ax = new_page()
    draw_running_chrome(ax, 11, total_pages, "10. Benchmark por comarcas (Madrid y CyL)")
    y = draw_section_head(
        ax, 0.916, "10",
        "Benchmark por comarcas: Madrid y generalización a Castilla y León",
        "Evaluación homogénea en las 8 comarcas activas (n = 169 citas verificadas) sin reentrenar en CyL",
    )

    y = draw_wrapped(
        ax, 0.068, y,
        "Para comprobar si Boletáculo® traslada su precisión más allá de Madrid sin reajustar un solo parámetro, "
        "evaluamos las 8 comarcas activas bajo el mismo protocolo climatológico (n = 169 citas científicas verificadas "
        "deduplicadas frente a 5× controles por comarca). Castilla y León alcanza un ROC-AUC de "
        f"{fmt_es(zb_c['roc_auc'], 3)} (lift +{fmt_es(zb_c['lift_pct_pts'], 1)} pts) frente a {fmt_es(zb_m['roc_auc'], 3)} "
        "en Madrid en climatología pura, destacando Pinares de Urbión (0,833), Montes de Segovia (0,816) y Pinar Grande (0,781).",
        max_width=0.864, fontsize=7.9, color=SOFT, linespacing=1.28,
    )
    y -= 0.008

    fig9_top = y
    fig9_bot = 0.430
    draw_card(ax, 0.068, fig9_bot, 0.864, fig9_top - fig9_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig9_top - 0.012, "Figura 9 · Benchmark comparativo en 8 comarcas activas (4 Madrid + 4 Castilla y León zero-shot)",
            fontfamily=_sans_family("bold"), fontsize=6.85, fontweight="bold", color=MOSS, va="top")

    plot_multizone_benchmark(fig, [0.228, 0.506, 0.352, 0.226], [0.618, 0.506, 0.295, 0.226], data)

    draw_wrapped(
        ax, 0.086, 0.466,
        "Figura 9. (A) ROC-AUC espaciotemporal (S = H×F, barras sólidas) y de hábitat puro (H, barras claras) en las 8 comarcas; "
        "las líneas discontinuas marcan la media de CyL zero-shot (0,802) y Madrid (0,743). (B) Lift medio (+pts sobre fondo) y "
        "porcentaje de hallazgos dentro del 30 % de mayor potencial. *Sierra Oeste (n = 2) tiene muestra reducida.",
        max_width=0.864 - 0.036, fontsize=6.85, color=MUTED, is_sans=True, linespacing=1.22,
    )

    y_after_zt = draw_multizone_table(ax, fig9_bot - 0.010, data, row_step=0.0205)

    note_h = max(0.070, y_after_zt - 0.082)
    draw_card(ax, 0.068, 0.074, 0.864, note_h, facecolor=WARM, edgecolor=TERRACOTTA, lw=0.8, radius=0.008)
    ax.text(0.086, 0.074 + note_h - 0.010, "Lectura operativa del benchmark multicomarca",
            fontfamily=_sans_family("bold"), fontsize=6.85, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.086, 0.074 + note_h - 0.026,
        "La física biofísica de Boletáculo® generaliza de forma sólida a Soria, Segovia y Ávila sin reentrenamiento: "
        "en las 4 comarcas de CyL el 80,7 % de las citas cae en el 30 % superior del mapa. Además, en Madrid fusionar "
        "lluvia diaria real de montaña eleva el AUC de 0,743 (climatología) a 0,792 (LOYO), anticipando una ganancia "
        "adicional directa en CyL al acoplar series diarias de estaciones oficiales.",
        max_width=0.864 - 0.036, fontsize=7.05, color=SOFT, linespacing=1.22,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # SHORT PAGE 12 — SECTION 11 & 12: SENTINEL-2, ROADMAP, REFS & COLOPHON
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 12, total_pages, "11. Satélite Sentinel-2, hoja de ruta y referencias")
    y = draw_section_head(
        ax, 0.916, "11",
        "Satélite Sentinel-2, despliegue nacional y compromiso científico",
        "Qué aporta la observación satelital, cómo escala Boletáculo® y dónde profundizar",
    )

    # Two cards: Sentinel-2 + National expansion & Proprietary/Open Scientific Commitment
    mh = 0.214
    draw_card(ax, 0.068, y - mh, 0.422, mh, facecolor=WARM, edgecolor=OCEAN, lw=0.85, radius=0.008)
    ax.text(0.084, y - 0.013, "Satélite Sentinel-2 (10 m): utilidad y límites", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=OCEAN, va="top")
    draw_wrapped(
        ax, 0.084, y - 0.034,
        "• Qué aporta de valor: vigila cada semana a 10 m de detalle el vigor verde de las copas, el estrés "
        "por sequía y las alteraciones rápidas del monte como cortas forestales o incendios.\n"
        "• Sus límites reales: los modelos satelitales entrenados en Dinamarca o Chequia trabajan con clima "
        "mensual y no captan el choque térmico diario ni las lluvias de tormenta de las sierras españolas. "
        "Por eso Sentinel-2 complementará a AEMET y LiDAR en v1.0, nunca los sustituirá.",
        max_width=0.390, fontsize=7.4, color=SOFT, linespacing=1.27, para_gap=0.003,
    )

    draw_card(ax, 0.510, y - mh, 0.422, mh, facecolor=CARD, edgecolor=TERRACOTTA, lw=0.85, radius=0.008)
    ax.text(0.526, y - 0.013, f"Validación CyL (Soria, Segovia y Ávila) y paper ({LONG_TOTAL_PAGES} págs.)", fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.526, y - 0.034,
        "• Generalización zero-shot a Castilla y León (4 comarcas con MDT05 IGN + MFE25/GESFOR IDECyL, n = 68 citas GBIF): "
        "ROC-AUC 0,794 · PR-AUC 0,503 (Urbión 0,827 · Pinar Grande 0,819 · Segovia 0,813 · Ávila/Gredos 0,683; B. pinophilus 0,845, B. edulis 0,838). "
        "Ingerir MFE25 real elevó el AUC espacial hasta 0,656 sin reentrenar.\n"
        "• Compromiso: Boletáculo® es tecnología propietaria de Boletaria; publicaremos métricas y estudios abiertos sin exponer ningún setal.",
        max_width=0.390, fontsize=7.0, color=INK, linespacing=1.24, para_gap=0.0025,
    )
    y -= (mh + 0.020)

    y = draw_section_head(ax, y, "12", "Referencias fundamentales", "Literatura micológica, meteorología, privacidad federada, visión e incertidumbre")
    refs = [
        "[1]  Martínez-Peña, F., et al. (2012) · Ágreda, T., et al. (2015) · de Frutos, P., et al. (2019). Producción de Boletus edulis, demanda evaporativa y gestión micológica sostenible en España.",
        "[2]  Google DeepMind (2025/2026). WeatherNext 3: previsión meteorológica probabilística horaria con station heads topográficos (~5 km) y precipitación satelital IMERG/PARDIG.",
        "[3]  Ahdritz, G., et al. (2024). OpenFold: retraining AlphaFold2 yields new insights into its learning mechanisms and capacity for generalization. Nature Methods, 21, 1514–1524.",
        "[4]  Oldenhof, M., et al. (2023). Industry-scale orchestrated federated learning for drug discovery (MELLODDY). Journal of Chemical Information and Modeling, 63(10), 2925–2938.",
        "[5]  McMahan, B., et al. (2017). FedAvg (AISTATS). · Gal, Y., & Ghahramani, Z. (2016). Dropout as a Bayesian approximation (ICML). · Settles, B. (2009). Active Learning literature survey.",
        "[6]  Picek, L., et al. (2024). FungiTastic: a multi-modal dataset and benchmark for fungal species recognition. CVPR / FGVC.",
        "[7]  IGN/CNIG (MDT02/05, PNOA-LiDAR) · IDEM/MITECO (MFE25-IFN4, SAIH, SIAR) · IGME-CSIC (Litología 1:50.000) · AEMET OpenData · Cesefor/Micocyl · GBIF / iNaturalist / Biodiversidad Virtual.",
    ]
    for ref in refs:
        y = draw_wrapped(ax, 0.068, y, ref, max_width=0.864, fontsize=6.9, color=SOFT, is_sans=True, linespacing=1.25)
        y -= 0.0040

    ax.plot([0.34, 0.66], [0.155, 0.155], color=RULE, lw=0.7)
    draw_tiny_mushroom_vignette(ax, 0.50, 0.132, scale=0.85)
    ax.text(0.50, 0.106, f"{AUTHOR_OFFICIAL} · {YEAR_OFFICIAL}", fontfamily=_serif_family("bold"), fontweight="bold", fontsize=9.2, color=INK, ha="center", va="center")
    ax.text(0.50, 0.090, "Boletaria Studio · Boletáculo®, nuestro motor basado en IA · Dosier divulgativo", fontfamily=_serif_family(style="italic"), fontstyle="italic", fontsize=7.6, color=MUTED, ha="center", va="center")
    ax.text(0.50, 0.072, "Recolección responsable: utiliza cesta de mimbre, navaja y verifica siempre los permisos vigentes del monte.", fontfamily=_sans_family(), fontsize=6.4, color=MUTED, ha="center", va="center")
    pages.append(fig)

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(str(pdf_path)) as pdf:
        meta = pdf.infodict()
        if edition == "public":
            meta["Title"] = f"Boletáculo®, nuestro motor basado en IA — Dosier público divulgativo ({total_pages} págs.)"
            meta["Author"] = AUTHOR_OFFICIAL
            meta["Subject"] = "Boletáculo® en Boletaria Studio: visión divulgativa, validación histórica, aprendizaje federado privado y visión computacional"
        else:
            meta["Title"] = f"Boletáculo®, nuestro motor basado en IA — Dosier interno NDA ({total_pages} págs.)"
            meta["Author"] = AUTHOR_OFFICIAL
            meta["Subject"] = "CONFIDENCIAL NDA · Boletáculo® v0.0–v1.0–∞: fuentes oficiales, WeatherNext 3, DP-FedAvg, FungiTastic y hoja de ruta"
        for i, fig_p in enumerate(pages, start=1):
            _sanitize_figure_for_public(fig_p)
            pdf.savefig(fig_p, facecolor=BG)
            if preview_dir is not None:
                preview_dir.mkdir(parents=True, exist_ok=True)
                fig_p.savefig(preview_dir / f"page_{i}.png", dpi=150, facecolor=BG)
            plt.close(fig_p)
    print(f"Short PDF generated [{edition}] ({len(pages)} pages, {pdf_path.stat().st_size // 1024} KB): {pdf_path}")


# =============================================================================
# PAPER 2: FULL SCIENTIFIC & MATHEMATICAL PAPER (31 PAGES)
# =============================================================================
def build_long_paper(data: Dict[str, object], pdf_path: Path, preview_dir: Optional[Path] = None, edition: str = "public"):
    """Build the 31-page scientific paper (public redacted edition or full internal NDA edition)."""
    global ACTIVE_EDITION
    ACTIVE_EDITION = edition
    total_pages = LONG_TOTAL_PAGES
    pages = []
    report = data["report"]
    aemet_study = data["aemet_study"]
    cal_study = data["cal_study"]
    ablation = data["ablation"]
    v04 = data["v04_studies"]
    v05 = data["v05_uncertainty"]
    integ = data["integrity"]
    mdemo = data["morcuera_demo"]
    cmp = aemet_study["comparison"]
    m4 = report["metrics_in_4_zones"]
    mm = report["metrics_all_madrid_temporal"]
    ps = report["per_species"]
    audit = aemet_study["orographic_bias_audit"]
    lc = cal_study["gps_learning_curve"]

    # -------------------------------------------------------------------------
    # LONG PAGE 1 — TITLE PAGE, AUTHORSHIP, STRUCTURED ABSTRACT & EXEC TABLE
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    ax.text(
        0.068, 0.948,
        f"{AUTHOR_OFFICIAL} · {YEAR_OFFICIAL} · " + ("Documento técnico divulgativo" if edition == "public" else "Paper científico completo (NDA)"),
        fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=TERRACOTTA, va="center",
    )
    ax.text(
        0.932, 0.948,
        f"Edición pública ({total_pages} págs.) · IP protegida" if edition == "public" else f"CONFIDENCIAL NDA · Interna ({total_pages} págs.) · EPSG:25830",
        fontfamily=_sans_family("bold" if edition == "internal" else "normal"),
        fontweight="bold" if edition == "internal" else "normal",
        fontsize=6.9, color=CRIMSON if edition == "internal" else MUTED, ha="right", va="center",
    )
    ax.plot([0.068, 0.932], [0.936, 0.936], color=INK, linewidth=1.1)
    ax.plot([0.068, 0.932], [0.931, 0.931], color=BORDER, linewidth=0.5)

    wm_x_end, _ = draw_wordmark(fig, ax, 0.068, 0.884, fontsize=36.0)
    ax.text(wm_x_end + 0.022, 0.889, "Boletáculo®, nuestro motor basado en IA · Boletaria Studio", fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="baseline")

    y = 0.850
    y = draw_wrapped(
        ax, 0.068, y,
        "Boletáculo®, nuestro motor basado en IA: cartografía geoespacial 3D, aprendizaje federado privado e investigación en incertidumbre",
        max_width=0.864, fontsize=13.5, color=INK, family=_serif_family("bold"), weight="bold", linespacing=1.17,
    )
    y -= 0.004
    ax.text(0.068, y, f"{AUTHOR_OFFICIAL} · {YEAR_OFFICIAL} · Marco ETRS89 UTM 30N (EPSG:25830 · 50 m)",
            fontfamily=_sans_family("bold"), fontsize=7.5, fontweight="bold", color=SOFT, va="top")
    y -= 0.014
    y = draw_wrapped(
        ax, 0.068, y,
        "Palabras clave: Boletáculo® · Boletaria Studio · Quinn TWI · AEMET · WeatherNext 3 · DP-FedAvg · FungiTastic · Active Learning",
        max_width=0.864, fontsize=6.6, color=MUTED, is_sans=True, style="italic", linespacing=1.22,
    )
    y -= 0.006

    abs_h = 0.348
    draw_card(ax, 0.068, y - abs_h, 0.864, abs_h, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.086, y - 0.013, "Resumen estructurado", fontfamily=_sans_family("bold"), fontsize=7.5, fontweight="bold", color=TERRACOTTA, va="top")
    ax.plot([0.086, 0.914], [y - 0.029, y - 0.029], color=RULE, lw=0.6)

    abs_items = [
        ("Contexto:", "La fructificación ectomicorrícica de Boletus edulis, B. pinophilus, B. aereus y B. reticulatus en montaña mediterránea depende de microhábitats de ladera y pulsos termo-hídricos que el reanálisis climático (~9 km) no resuelve, mientras los algoritmos puramente empíricos sobreajustan ante muestras limitadas (n = 91)."),
        ("Qué predice:", "Boletáculo®, nuestro motor basado en IA integrado en Boletaria Studio, modela por separado y de forma acoplada (I = H × F) la idoneidad del hábitat (H, 5–50 m) y la probabilidad de brotación (F, API-25 y choque térmico), diferenciando fructificación biológica de probabilidad de hallazgo mediante un módulo de afluencia."),
        ("Fuentes:", "Integra 13 fuentes oficiales y científicas: IGN MDT05/MDT02, IDEM MFE25-IFN4, PNOA-LiDAR 2024, Litología 1:50.000, Parques Nacionales y Montes UP (1:10.000), 12.766 días-estación reales AEMET (2011–2026), 32 archivos ERA5-Land, SAIH/SIAR, DeepMind WeatherNext 3, 182 citas GBIF (91 en 4 zonas), iNaturalist (3.950 fotos CV + 120 anclas), BV y Cesefor/Micocyl."),
        ("Metodología:", "Pertenencia difusa C1, Liebig, hidrología MFD (Quinn, 1991), sombras 3D (4,5 km), fusión AEMET–ERA5, LOYO (16 años), capa bayesiana privada de 180 m, DP-FedAvg (OpenFold/Melloddy), Boletáculo® Vision v1.0 (ConvNeXt-Base, pérdida asimétrica 5×, L2-SP + KL, Temperature Scaling y MC Dropout) y hoja de ruta en incertidumbre."),
        ("Resultados:", "v0.2 alcanza 0,792 anual y 0,627 intraaño (FN: 54,9 % -> 22,0 %); v0.3 GPS sube el AUC local a 0,751; v0.4 DP-FedAvg (ε = 8) eleva el prior a 0,734 (0,749 esp.); Boletáculo® Vision v1.0 (test ciego n = 586) eleva B. aereus de 0 % a 89,9–91,1 %, Top-1 85,2–85,3 %, rechazo tóxicas 98,9–99,4 % y ECE 0,031; Active Learning ahorra 33,3 % de citas y recuerdos desacoplados 0/75 degradados."),
    ]
    ay = y - 0.037
    for lbl, txt in abs_items:
        ax.text(0.086, ay, lbl, fontfamily=_sans_family("bold"), fontsize=7.3, fontweight="bold", color=MOSS, va="top")
        ay = draw_wrapped(ax, 0.205, ay, txt, max_width=0.914 - 0.205, fontsize=7.35, color=SOFT, linespacing=1.24)
        ay -= 0.0040

    y -= (abs_h + 0.014)

    # 4 verified executive KPI pills between Abstract and Executive Table
    kpi_h = 0.070
    kpi_w = 0.204
    kpi_gap = 0.016
    cover_kpis = [
        ("0,792", "ROC-AUC anual LOYO", "FN baja 54,9 % -> 22,0 %", MOSS),
        ("0,715 -> 0,751", "GPS bayesiano local", "N = 64 chinchetas (0 B nube)", OCEAN),
        ("0,691 -> 0,734", "Federado DP-FedAvg", "Privacidad DP · 0,749 esp. · 18,8 % FN" if edition == "public" else "ε = 8 · 0,749 esp. · 18,8 % FN", TERRACOTTA),
        ("0 % -> 91,1 %", "Boletáculo® Vision v1.0", "Top-1 85,3 % · 98,9–99,4 % tóx.", CRIMSON),
    ]
    for ik, (kv, kl, ks, kc) in enumerate(cover_kpis):
        kx = 0.068 + ik * (kpi_w + kpi_gap)
        draw_card(ax, kx, y - kpi_h, kpi_w, kpi_h, facecolor=WARM, edgecolor=BORDER, lw=0.75, radius=0.008)
        ax.add_patch(Rectangle((kx, y - 0.006), kpi_w, 0.006, facecolor=kc, edgecolor="none"))
        ax.text(kx + 0.012, y - 0.014, kv, fontfamily=_serif_family("bold"), fontsize=10.0, fontweight="bold", color=kc, va="top")
        clean_kl = _sanitize_public_text(kl)
        clean_ks = _sanitize_public_text(ks)
        kl_fs = _fit_fontsize(clean_kl, kpi_w - 0.022, _sans_family("bold"), 6.2, weight="bold")
        ks_fs = _fit_fontsize(clean_ks, kpi_w - 0.022, _sans_family(), 5.6)
        ax.text(kx + 0.012, y - 0.036, clean_kl, fontfamily=_sans_family("bold"), fontsize=kl_fs, fontweight="bold", color=INK, va="top")
        ax.text(kx + 0.012, y - 0.051, clean_ks, fontfamily=_sans_family(), fontsize=ks_fs, color=MUTED, va="top")
    y -= (kpi_h + 0.018)

    ax.text(0.068, y, "Tabla ejecutiva · Progresión de regímenes experimentales (n = 91, validación de 16 años)",
            fontfamily=_sans_family("bold"), fontsize=7.1, fontweight="bold", color=INK, va="top")
    y -= 0.015
    tbl_h = 0.146
    draw_card(ax, 0.068, y - tbl_h, 0.864, tbl_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y - 0.024), 0.864, 0.024, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y - 0.024, y - 0.024], color=BORDER, lw=0.7)

    cx_e = [0.080, 0.365, 0.490, 0.610, 0.720, 0.822]
    for cx, ht in zip(cx_e, ["Régimen experimental", "Temp. anual", "Intraaño", "Acoplado", "FN (< 25 %)", "F real / ctrl"]):
        ax.text(cx, y - 0.012, ht, fontfamily=_sans_family("bold"), fontsize=6.3, fontweight="bold", color=MUTED, va="center")

    regimes = [
        ("[A] Sin calibrar (zero-shot ERA5-Land)", cmp["A_zero_shot_era5"], MUTED, False),
        ("[B] LOYO sobre ERA5-Land", cmp["B_loyo_era5"], SOFT, False),
        ("[C] Fusión AEMET + ERA5 (config. previa)", cmp["C_aemet_fused_prev_cfg"], SOFT, False),
        ("[D] Fusión AEMET + ERA5 + LOYO choque (v0.2)", cmp["D_aemet_fused_loyo_shock"], TERRACOTTA, True),
    ]
    ry = y - 0.041
    for idx_r, (rname, rdict, col_r, is_hi) in enumerate(regimes):
        if idx_r > 0:
            ax.plot([0.078, 0.922], [ry + 0.013, ry + 0.013], color="#EFECE3", lw=0.5)
        if is_hi:
            ax.add_patch(Rectangle((0.070, ry - 0.011), 0.860, 0.023, facecolor=WARM, edgecolor="none", alpha=0.88))
        wt = "bold" if is_hi else "normal"
        ax.text(cx_e[0], ry, rname, fontfamily=_sans_family(wt), fontsize=6.9, fontweight=wt, color=col_r if is_hi else INK, va="center")
        ax.text(cx_e[1], ry, fmt_es(rdict["temp_year_auc"]), fontfamily=_sans_family(wt), fontsize=7.0, fontweight=wt, color=col_r, va="center")
        ax.text(cx_e[2], ry, fmt_es(rdict["temp_aut_auc"]), fontfamily=_sans_family(wt), fontsize=7.0, fontweight=wt, color=MOSS if is_hi else col_r, va="center")
        ax.text(cx_e[3], ry, fmt_es(rdict["coupled_auc"]), fontfamily=_sans_family(wt), fontsize=7.0, fontweight=wt, color=col_r, va="center")
        ax.text(cx_e[4], ry, f"{fmt_es(rdict['fn_rate_pct'], 1)} %", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=CRIMSON if idx_r == 0 else (MOSS if is_hi else SOFT), va="center")
        ax.text(cx_e[5], ry, f"{fmt_es(rdict['mean_f_pos_pct'], 1)} / {fmt_es(rdict['mean_f_ctrl_pct'], 1)} %", fontfamily=_sans_family(), fontsize=6.8, color=SOFT, va="center")
        ry -= 0.0275

    ax.plot([0.068, 0.932], [0.056, 0.056], color=RULE, linewidth=0.6)
    ax.text(0.068, 0.043, f"{AUTHOR_OFFICIAL} · {YEAR_OFFICIAL}", fontfamily=_sans_family(), fontsize=6.9, color=MUTED, va="center")
    ax.text(0.932, 0.043, f"Página 1 de {total_pages}", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=SOFT, ha="right", va="center")
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 2 — SEC 1: INTRODUCTION, MOTIVATION & WHAT BOLETÁCULO PREDICTS
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 2, total_pages, "1. Introducción y objetivo de predicción")
    y = draw_section_head(
        ax, 0.916, "1",
        "Introducción científica y qué intenta predecir Boletáculo®",
        "Motivación operativa, por qué falla la caja negra y descomposición espacio-temporal",
    )

    y = draw_context_intro(
        ax, y,
        "Motivación científica: el reto de predecir hongos ectomicorrícicos en montaña",
        "Predecir la aparición de hongos silvestres del género Boletus (sección Boletus) en sistemas montañosos "
        "mediterráneos es un problema paradigmático de ciencia de datos con escasez de observaciones verificadas. "
        "Al contrario que un cultivo agrícola visible desde satélite, el micelio vive enterrado en simbiosis con "
        "raíces de árboles concretos y solo produce carpóforos cuando una secuencia precisa de lluvias previas, "
        "humedad edáfica y descenso térmico activa su metabolismo.\n"
        "Cuando se intenta entrenar un algoritmo puramente empírico (por ejemplo, bosques aleatorios o redes "
        "profundas sin restricciones físicas) sobre n = 91 citas verificadas en cuatro sierras, aparecen tres "
        "fallos sistemáticos: (1) sobreajuste espacial a caminos y puertos donde acuden los observadores, "
        "(2) colapso en temporadas climáticas extremas no vistas y (3) opacidad total sobre las causas ecológicas "
        "de una alerta. Boletáculo®, nuestro motor basado en IA en Boletaria Studio, adopta un enfoque híbrido "
        "informado por física: codifica relaciones ecofisiológicas monótonas en un prior interpretable, calibra "
        "seis hiperparámetros dinámicos sin fuga temporal y personaliza el mapa en privado en el dispositivo.",
        accent=MOSS, fontsize=7.65, linespacing=1.29,
    )

    y = draw_subhead(ax, 0.068, y, "1.1 Qué intenta predecir exactamente Boletáculo®: ubicación, probabilidad de aparición o ambas", color=TERRACOTTA)
    y = draw_wrapped(
        ax, 0.068, y,
        "Toda modelización micológica debe declarar sin ambigüedad su variable objetivo. Boletáculo® no predice "
        "únicamente un mapa estático de bosque ni únicamente un calendario climático regional: predice ambas "
        "dimensiones de forma explícita y acoplada mediante tres niveles interpretables:",
        max_width=0.864, fontsize=8.0, color=SOFT, linespacing=1.32,
    )
    y -= 0.008

    # Three structured blocks for (a) H, (b) F, (c) I = H x F
    obj_blocks = [
        ("(a) Ubicación / idoneidad espacial del hábitat — H(x, y)", MOSS,
         "Estima dónde puede persistir el micelio ectomicorrícico a escala de 5–50 m según siete factores "
         "estructurales: especie de árbol huésped (MFE25), altitud (MDT05), espesura de copas (LiDAR FCC), "
         "acidez del sustrato (litología), humedad topográfica acumulada (TWI), pendiente y orientación, "
         "modulados por sombras solares horarias en 3D. Responde a la pregunta: ¿es este rodal biológicamente apto?"),
        ("(b) Probabilidad temporal de aparición o brotación — F(x, y, t)", OCEAN,
         "Estima cuándo la dinámica meteorológica real activa la fructificación sobre ese mismo punto: lluvias "
         "efectivas acumuladas de los últimos 25 días (API-25), humedad volumétrica del suelo, temperatura edáfica "
         "media de 5 días y choque termo-hídrico (lluvia de 8–22 días previos sin helada reciente ni viento seco). "
         "Responde a la pregunta: ¿ha recibido el suelo el estímulo climático necesario para brotar en la fecha t?"),
        ("(c) Ambas a la vez: índice acoplado espacial × temporal — I(x, y, t) = H(x, y) × F(x, y, t)", TERRACOTTA,
         "Predice simultáneamente dónde y cuándo coinciden las condiciones óptimas de fructificación biológica. "
         "Al acoplarse multiplicativamente, un bosque óptimo en plena sequía o una borrasca intensa sobre roca "
         "desnuda producen ambos un índice cercano a cero. Aclaración operativa: I(x, y, t) mide fructificación "
         "ambiental del hongo, no garantiza regresar con la cesta llena si otros recolectores han pasado antes; "
         "por ello la Sección 15 acopla un factor de afluencia humana que transforma P(brotación) en P(hallazgo)."),
    ]
    for ot, ocol, ob in obj_blocks:
        bh = 0.026 + measure_wrapped_height(ob, 0.822, fontsize=7.65, linespacing=1.28) + 0.010
        draw_card(ax, 0.068, y - bh, 0.864, bh, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
        ax.add_patch(Rectangle((0.068, y - bh), 0.007, bh, facecolor=ocol, edgecolor="none"))
        ax.text(0.088, y - 0.010, ot, fontfamily=_sans_family("bold"), fontsize=7.25, fontweight="bold", color=ocol, va="top")
        draw_wrapped(ax, 0.088, y - 0.027, ob, max_width=0.822, fontsize=7.65, color=SOFT, linespacing=1.28)
        y -= (bh + 0.009)

    # Bottom roadmap overview card
    rem_h = y - 0.074
    if rem_h > 0.065:
        draw_card(ax, 0.068, 0.074, 0.864, rem_h, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.008)
        ax.text(0.086, y - 0.011, "Estructura del artículo y cómo leer los resultados", fontfamily=_sans_family("bold"), fontsize=7.1, fontweight="bold", color=INK, va="top")
        draw_wrapped(
            ax, 0.086, y - 0.028,
            "Las Secciones 2 y 3 documentan las 13 fuentes oficiales y el preprocesamiento métrico; la Sección 4 "
            "formula Boletáculo® (v0.0–v0.3); las Secciones 5 a 11 presentan la validación LOYO, la ablación LOO, "
            "la auditoría orográfica AEMET–ERA5 y el benchmark multi-modelo; las Secciones 12 a 14 desarrollan "
            "WeatherNext 3, aprendizaje federado DP-FedAvg y el módulo completo Boletáculo® Vision v1.0 (Sec. 14.1–14.4 "
            "sobre n = 3.950 fotos); las Secciones 15 y 16 abordan el factor humano, el escudo anticorrupción y "
            "Recolector+; las Secciones 17 a 19 cubren incertidumbre, Active Learning, recuerdos humanos y GNSS móvil; "
            "y las Secciones 20 y 21 cierran con la evolución nacional y la bibliografía.",
            max_width=0.828, fontsize=7.35, color=SOFT, linespacing=1.25,
        )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 3 — SEC 2: COMPLETE OFFICIAL DATA SOURCES CATALOG
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 3, total_pages, "2. Catálogo oficial de fuentes de datos")
    y = draw_section_head(
        ax, 0.916, "2",
        "Fuentes oficiales integradas y trazabilidad cartográfica",
        "Inventario completo de las 13 capas públicas y científicas que alimentan Boletáculo®",
    )

    y = draw_context_intro(
        ax, y,
        "Por qué centralizamos aquí el catálogo exhaustivo de fuentes oficiales",
        "Un modelo ecológico solo es tan fiable como los datos sobre los que se construye. Para mantener la "
        "interfaz web divulgativa de Boletaria Studio limpia y accesible, toda la documentación técnica de fuentes "
        "oficiales españolas, climáticas, satelitales y de biodiversidad se consolida de manera trazable en este paper.\n"
        "La Tabla 1 resume las 13 fuentes que intervienen desde la versión operativa piloto en Madrid (v0.0–v0.4) "
        "hasta el despliegue nacional (v1.0). Cada fuente cumple un papel específico y verificable: las cinco "
        "primeras definen la anatomía fija del monte y su estatus legal; las cinco siguientes gobiernan el pasado "
        "reciente observado y la previsión futura; y las tres últimas aportan observaciones reales de campo para "
        "validación estricta y futura calibración de productividad en kilogramos por hectárea.",
        accent=OCEAN, fontsize=7.75, linespacing=1.30,
    )

    ax.text(0.068, y, "Tabla 1 · Catálogo completo de fuentes cartográficas, meteorológicas y biológicas en Boletáculo®",
            fontfamily=_sans_family("bold"), fontsize=7.1, fontweight="bold", color=INK, va="top")
    y -= 0.015
    y = draw_official_sources_table(ax, y, compact=False) - 0.014

    # Bottom methodological note card on data governance and open access
    gov_h = y - 0.074
    draw_card(ax, 0.068, 0.074, 0.864, gov_h, facecolor=WARM, edgecolor=MOSS, lw=0.85, radius=0.009)
    ax.text(0.086, y - 0.012, "Gobernanza de datos y lectura de la Tabla 1", fontfamily=_sans_family("bold"), fontsize=7.1, fontweight="bold", color=MOSS, va="top")
    draw_wrapped(
        ax, 0.086, y - 0.030,
        "• Separación estricta entre fuentes de entrada y fuentes de validación: los registros de GBIF (182 citas "
        "deduplicadas en Madrid; 91 en los cuatro dominios piloto) nunca se utilizan para entrenar reglas "
        "espaciales fijas ni para memorizar coordenadas; se reservan para evaluar de forma independiente el "
        "poder discriminativo real mediante validación año a año (LOYO).\n"
        "• Complementariedad entre redes españolas y modelos globales: ERA5-Land ofrece continuidad temporal "
        "en temperatura y humedad del suelo, pero su resolución de ~9 km difumina la lluvia en cumbres; AEMET "
        "OpenData (y en v1.0 las redes SAIH y SIAR) anclan el presente al terreno real, mientras Google DeepMind "
        "WeatherNext 3 extiende el horizonte predictivo hasta +15 días con cabezales topográficos de ~5 km.\n"
        "• Integridad legal en el mapa: las capas oficiales de Parques Nacionales y Montes de Utilidad Pública "
        "(1:10.000) permiten señalar zonas prohibidas y enlazar directamente a los permisos de cotos regulados.",
        max_width=0.828, fontsize=7.45, color=SOFT, linespacing=1.27, para_gap=0.0035,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 4 — SEC 2.2: FOUR PILOT STUDY DOMAINS & OBSERVED PHENOLOGY
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 4, total_pages, "2. Dominios piloto y fenología observada")
    y = draw_section_head(
        ax, 0.916, "2.2",
        "Área de estudio en la Sierra de Madrid y fenología observada",
        "Cuatro comarcas piloto que cubren desde dehesas de 435 m hasta cumbres de 2.324 m",
    )

    y = draw_context_intro(
        ax, y,
        "Diseño del laboratorio natural: por qué elegimos cuatro dominios contrastados",
        "Para comprobar si Boletáculo® generaliza a través de bosques y climas distintos, seleccionamos cuatro "
        "dominios piloto en la Comunidad de Madrid que abarcan casi 1.900 metros de desnivel, cuatro estaciones "
        "principales de AEMET y todos los hospedadores ibéricos clave (pino silvestre, roble melojo, haya, "
        "castaño, encina y jara pringosa). La Tabla 2 detalla las mallas métricas exactas de 50 m y la Figura 1 "
        "muestra cómo se distribuyen las citas reales sobre el relieve de Lozoya–Morcuera y a lo largo del año: "
        "obsérvese el pulso estival temprano de B. reticulatus frente al máximo otoñal de B. edulis y B. pinophilus.",
        accent=MOSS, fontsize=7.75, linespacing=1.30,
    )

    ax.text(0.068, y, "Tabla 2 · Cuatro dominios piloto en EPSG:25830 (resolución 50 m) y estaciones AEMET asociadas",
            fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=INK, va="top")
    y -= 0.014

    t_top = y
    t_h = 0.132
    draw_card(ax, 0.068, t_top - t_h, 0.864, t_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, t_top - 0.023), 0.864, 0.023, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [t_top - 0.023, t_top - 0.023], color=BORDER, lw=0.7)

    cx_z = [0.078, 0.300, 0.545, 0.655, 0.755]
    for cx, ht in zip(cx_z, ["Dominio piloto", "Límites EPSG:25830 (km)", "Malla (50 m)", "Cota (m)", "Estación AEMET ref."]):
        ax.text(cx, t_top - 0.0115, ht, fontfamily=_sans_family("bold"), fontsize=6.1, fontweight="bold", color=MUTED, va="center")

    z_rows = [
        ("Lozoya–Morcuera–Canencia", "X: 420,7–441,1 · Y: 4518,1–4533,5", "308 × 408", "920–2.129", "3104Y Rascafría (1.159 m)"),
        ("Alto Guadarrama (Navacerrada)", "X: 405,4–420,8 · Y: 4509,4–4519,3", "198 × 307", "1.018–2.324", "2462 Navacerrada (1.894 m)"),
        ("Sierra del Rincón (Montejo)", "X: 451,2–468,2 · Y: 4537,8–4553,3", "310 × 339", "903–1.919", "3110C Buitrago (998 m)"),
        ("Sierra Oeste (Cenicientos–Rozas)", "X: 372,4–393,9 · Y: 4454,4–4469,6", "305 × 431", "435–1.314", "3338 Robledo (770 m)"),
    ]
    ry = t_top - 0.037
    for idx_z, (zn, zb, zg, ze, zs_ref) in enumerate(z_rows):
        if idx_z > 0:
            ax.plot([0.078, 0.922], [ry + 0.012, ry + 0.012], color="#EFECE3", lw=0.5)
        ax.text(cx_z[0], ry, zn, fontfamily=_sans_family("bold"), fontsize=6.85, fontweight="bold", color=INK, va="center")
        ax.text(cx_z[1], ry, zb, fontfamily=_sans_family(), fontsize=6.55, color=SOFT, va="center")
        ax.text(cx_z[2], ry, zg, fontfamily=_sans_family(), fontsize=6.65, color=OCEAN, va="center")
        ax.text(cx_z[3], ry, ze, fontfamily=_sans_family("bold"), fontsize=6.65, fontweight="bold", color=TERRACOTTA, va="center")
        ax.text(cx_z[4], ry, zs_ref, fontfamily=_sans_family(), fontsize=6.55, color=MUTED, va="center")
        ry -= 0.0245

    y = t_top - t_h - 0.014

    draw_card(ax, 0.068, 0.074, 0.864, y - 0.074, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, y - 0.013, "Figura 1 · Relieve real IGN MDT05 en Lozoya–Morcuera y distribución fenológica GBIF",
            fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=MOSS, va="top")
    plot_lozoya_dem(fig, [0.108, 0.195, 0.432, 0.285], data)
    plot_gbif_phenology(fig, [0.605, 0.195, 0.298, 0.285], data)
    draw_wrapped(
        ax, 0.086, 0.136,
        "Figura 1. (A) Modelo digital IGN MDT05 en el Valle del Lozoya y Puerto de la Morcuera con curvas de nivel "
        "cada 200 m y citas GBIF georreferenciadas por especie. (B) Fenología mensual en la Comunidad de Madrid "
        "(n = 182 citas deduplicadas): florada temprana estival de B. reticulatus (mayo–julio) y máximo otoñal "
        "principal de octubre–noviembre dominado por B. edulis y B. pinophilus.",
        max_width=0.864 - 0.036, fontsize=7.3, color=MUTED, is_sans=True, linespacing=1.30,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 5 — SEC 3: DATA ENGINEERING & PREPROCESSING (THE TECHNICAL "WHY")
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 5, total_pages, "3. Ingeniería y preprocesamiento de datos")
    y = draw_section_head(
        ax, 0.916, "3",
        "Ingeniería y preprocesamiento de datos (el «porqué» técnico)",
        "Decisiones cartográficas y climáticas previas que evitan sesgos ocultos en el modelado",
    )

    y = draw_context_intro(
        ax, y,
        "Por qué el preprocesamiento decide el techo de precisión del modelo",
        "En ecología espacial aplicada, los fallos más costosos rara vez nacen en el clasificador final: suelen "
        "introducirse silenciosamente al reproyectar mapas en grados, al calcular escorrentía sobre modelos digitales "
        "con sumideros ruidosos o al mezclar estaciones de alta montaña con reanálisis atmosféricos de menor altitud "
        "media. Esta sección documenta las cuatro operaciones deterministas que limpian y armonizan todas las capas "
        "antes de invocar la arquitectura predictiva de Boletáculo®.",
        accent=OCEAN, fontsize=7.75, linespacing=1.30,
    )

    sec3_blocks = [
        ("3.1 Proyección métrica EPSG:25830 (50 m) frente a WGS84 y remuestreo dual",
         "Trabajar directamente en grados WGS84 (latitud/longitud) distorsiona la geometría a 40,8° N: un grado de "
         "longitud (~84,3 km) mide un 24 % menos que un grado de latitud (~111,1 km), sesgando pendientes, distancias "
         "de sombras solares y núcleos gaussianos. Reproyectar todo a ETRS89 UTM 30N (EPSG:25830) asegura celdas "
         "cuadradas exactas de 50 × 50 m. Al agregar MDT05 (5 m) y LiDAR se usa promedio continuo, mientras las "
         "clases discretas (especie huésped y normativa) usan moda o vecino más cercano para no inventar códigos falsos."),
        ("3.2 Relleno hidrológico determinista: Priority-Flood (Barnes et al., 2014)",
         "Los modelos digitales de elevación reales contienen micro-depresiones artificiales (sumideros por ruido "
         "o desmontes de carretera) donde el algoritmo de flujo quedaría atrapado, devolviendo acumulación nula aguas "
         "abajo. Priority-Flood siembra el perímetro del ráster en un montículo binario (min-heap) y eleva cualquier "
         "sumidero interior a elev + ε (10^-4 m), garantizando una salida monotónica antes de aplicar Quinn (1991)."),
        ("3.3 Rasterización vectorial (MFE25-IFN4 + LiDAR 2024) y deduplicación GBIF (~100 m)",
         "Los polígonos WFS de la IDEM se rasterizan sobre la malla de 50 m mapeando los hospedadores en 7 clases "
         "funcionales (Q. pyrenaica, P. sylvestris, C. sativa, F. sylvatica, Q. ilex, C. ladanifer y pastizal), "
         "junto con espesura FCC (%) y litología 1:50.000. En GBIF (2010–2026) filtramos incertidumbre ≤ 2 km y "
         "deduplicamos por (especie, round(lat, 3), round(lon, 3), fecha) (~100 m × día) para impedir que múltiples "
         "fotos del mismo corro inflen artificialmente el ROC-AUC, resultando 182 citas únicas (91 en 4 zonas)."),
        ("3.4 Caché atómica y corrección del sesgo de cota en la fusión AEMET–ERA5",
         "Toda descarga persiste mediante archivo temporal + os.replace() para evitar ficheros truncados. Al "
         "fusionar estaciones de cumbre como Navacerrada (1.894 m) con la celda ERA5-Land (~1.350 m), comparar "
         "temperaturas crudas haría confundir el frío altitudinal con una ola polar y aplicar doble gradiente. "
         "Normalizamos primero ERA5 a la cota de la estación z_est mediante el gradiente adiabático estándar:"),
    ]
    for title_b, body_b in sec3_blocks:
        y = draw_subhead(ax, 0.068, y, title_b, color=MOSS)
        y = draw_wrapped(ax, 0.068, y, body_b, max_width=0.864, fontsize=7.65, color=SOFT, linespacing=1.27)
        y -= 0.0065

    eq_h = 0.122
    if edition == "public":
        _draw_nda_formula_placeholder(
            ax, y, eq_h,
            "Fusión climática altimétrica (arquitectura propietaria)",
            "El módulo climático acopla las series de lluvia y viento medidas por estaciones oficiales de montaña con "
            "campos continuos de reanálisis normalizados a la cota real de cada ladera mediante corrección adiabática "
            "y transferencia térmica edáfica, evitando sesgos altitudinales en alta montaña.",
            border_color=BORDER,
        )
    else:
        draw_card(ax, 0.068, y - eq_h, 0.864, eq_h, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
        ax.text(0.086, y - 0.011, "Ecuaciones de fusión altimétrica AEMET–ERA5 (módulo climático)",
                fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=TERRACOTTA, va="top")
        ax.text(
            0.50, y - 0.041,
            r"$\Delta T_{\mathrm{lapse}} = -0.0065\,(z_{\mathrm{est}} - z_{\mathrm{ref}}),\qquad "
            r"T_{2\mathrm{m}}(t) = T_{\mathrm{AEMET}}(t)\;\;(\mathrm{o}\;\;T_{\mathrm{ERA5}}(t)+\Delta T_{\mathrm{lapse}})$",
            fontsize=8.9, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.077,
            r"$T_{\mathrm{suelo}}(t) = T_{\mathrm{suelo,ERA5}}(t) + \Delta T_{\mathrm{lapse}} + 0.60\,\left[T_{\mathrm{AEMET}}(t) - \left(T_{2\mathrm{m,ERA5}}(t)+\Delta T_{\mathrm{lapse}}\right)\right]$",
            fontsize=8.7, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.106,
            "La lluvia diaria y el viento observados por AEMET sustituyen a ERA5-Land; z_ref queda anclada a z_est (cobertura 85/91 = 93,4 %).",
            fontfamily=_sans_family(), fontsize=6.9, color=MUTED, ha="center", va="center",
        )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 6 — SEC 4.1: ARCHITECTURE I (HABITAT H, QUINN MFD & SOLAR 3D)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 6, total_pages, "4.1 Arquitectura de Boletáculo® I: hábitat y 3D")
    y = draw_section_head(
        ax, 0.916, "4.1",
        "Arquitectura de Boletáculo® I: hábitat espacial, hidrología y sol 3D",
        "Cómo construimos la rama «dónde» (H) con coseno C1, Ley de Liebig, Quinn MFD y ray-marching",
    )

    y = draw_context_intro(
        ax, y,
        "Motivación y lectura de la rama espacial (H_est)",
        "Para modelar la idoneidad permanente del micelio a 50 m necesitamos una formulación matemática que "
        "respete dos realidades biológicas: (1) las transiciones ecológicas son suaves, no escalones bruscos, y "
        "(2) ningún factor óptimo puede compensar la ausencia de un requisito vital (como el árbol simbionte). "
        "A continuación presentamos las ecuaciones exactas de H_est, justificamos la elección de flujo "
        "multidireccional (Quinn, 1991) y sombras solares 3D, y resumimos en la Figura 2 el flujo completo "
        "que acopla hábitat espacial, clima dinámico y personalización bayesiana privada.",
        accent=MOSS, fontsize=7.65, linespacing=1.28,
    )

    if edition == "public":
        _draw_nda_formula_placeholder(
            ax, y, 0.130,
            "Prior estructural de hábitat H_est (arquitectura propietaria)",
            "El índice de idoneidad acopla el hábitat permanente del micelio (H_est) con la activación meteorológica (F_din). "
            "H_est combina siete factores biofísicos mediante curvas continuas suaves y una compuerta fisiológica basada en "
            "la Ley del Mínimo de Liebig, garantizando que la ausencia de un requisito esencial (como el árbol simbionte) anule la idoneidad.",
            border_color=BORDER,
        )
    else:
        draw_card(ax, 0.068, y - 0.130, 0.864, 0.130, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
        ax.text(0.086, y - 0.010, "Ecuaciones del prior estructural de hábitat H_est (hidrología 3D y sustrato)",
                fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=TERRACOTTA, va="top")
        ax.text(
            0.50, y - 0.039,
            r"$I(x,y,t) = H_{\mathrm{est}}(x,y)\times F_{\mathrm{din}}(x,y,t),\qquad "
            r"\mu(x;a,b,c,d)=\frac{1}{2}\left[1-\cos\!\left(\pi\frac{x-a}{b-a}\right)\right]\;\;(x\in[a,b])$",
            fontsize=8.6, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.073,
            r"$H_{\mathrm{est}} = \mu_{\mathrm{host}}^{0.30}\,\mu_{\mathrm{elev}}^{0.16}\,\mu_{\mathrm{fcc}}^{0.16}\,\mu_{\mathrm{pH}}^{0.14}\,\mu_{\mathrm{twi}}^{0.10}\,\mu_{\mathrm{pend}}^{0.08}\,\mu_{\mathrm{asp}}^{0.06},\qquad "
            r"\mathrm{TWI}=\ln\!\left(\frac{A / w_c}{\max(\tan\beta,\,0.015)}\right)$",
            fontsize=8.4, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.107,
            r"$\mathrm{Compuerta\;fisiológica:}\;\;H_{\mathrm{est}} = 0\;\;\mathrm{si}\;\;\min(\mu_{\mathrm{host}},\,\mu_{\mathrm{elev}},\,\mu_{\mathrm{pend}},\,\mu_{\mathrm{pH}})\leq 0.01$",
            fontsize=8.3, color=MOSS, ha="center", va="center",
        )
    y -= 0.140

    rationale_1 = [
        ("¿Por qué coseno alzado C1 en vez de umbrales binarios?",
         "En biología del suelo no existen saltos bruscos entre 1.049 m y 1.050 m. La curva coseno alzado posee "
         "derivada continua (C1) en los extremos a y b, eliminando escalones artificiales en bordes de altitud o "
         "temperatura y estabilizando el comportamiento del modelo ante pequeñas variaciones del relieve."),
        ("¿Por qué media geométrica ponderada (Ley del Mínimo de Liebig)?",
         "Una media aritmética permitiría que una altitud y humedad óptimas compensaran la ausencia total de "
         "árboles simbiontes (por ejemplo, una explanada asfaltada a 1.400 m). El producto ponderado con compuerta "
         "fisiológica asegura que si cualquier factor limitante colapsa, el hábitat entero cae a cero."),
        ("¿Por qué flujo MFD (Quinn, 1991) supera a D8 y cómo opera la radiación solar 3D?",
         "El algoritmo D8 clásico envía el 100 % del agua al vecino más bajo, dibujando líneas rectas irreales en "
         "laderas convexas. MFD distribuye el área drenante entre todos los vecinos inferiores según (dz/dist)·ancho "
         "de contorno (0,5 cardinal; 0,354 diagonal), revelando vaguadas húmedas. Para radiación, ray-marching traza "
         "rayos solares cada hora hasta 4,5 km integrando haz directo y 16 % de radiación difusa."),
    ]
    for rt, rb in rationale_1:
        y = draw_subhead(ax, 0.068, y, rt, color=OCEAN)
        y = draw_wrapped(ax, 0.068, y, rb, max_width=0.864, fontsize=7.65, color=SOFT, linespacing=1.26)
        y -= 0.0065

    diag_card_h = min(y - 0.074, 0.255)
    diag_card_bot = y - diag_card_h
    draw_card(ax, 0.068, diag_card_bot, 0.864, diag_card_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, y - 0.012, "Figura 2 · Arquitectura de flujos paralelos: dónde (H) + cuándo (F) -> posterior bayesiano",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")

    diag_y0 = diag_card_bot + 0.022
    boxes_a = [
        (0.088, diag_y0 + 0.092, 0.215, 0.056, "1A. Capas estáticas (50 m)\nRelieve · bosque · 3D · pH" if edition == "public" else "1A. Capas estáticas (50 m)\nMDT05 · MFE25 · LiDAR · pH", WARM, MOSS),
        (0.088, diag_y0 + 0.012, 0.215, 0.056, "1B. Clima fusionado y sol 3D\nEstaciones · reanálisis · sombras" if edition == "public" else "1B. Clima fusionado y sol 3D\nAEMET + ERA5 + sombras 4,5 km", WARM, OCEAN),
        (0.355, diag_y0 + 0.092, 0.205, 0.056, "2A. Hábitat H_est\nCoseno C1 + Liebig + TWI", CARD, MOSS),
        (0.355, diag_y0 + 0.012, 0.205, 0.056, "2B. Fructificación F_din\nAPI-25 + choque térmico", CARD, TERRACOTTA),
        (0.612, diag_y0 + 0.053, 0.145, 0.056, "3. Prior I = H × F\nBase física [0..1]", WARM, INK),
        (0.785, diag_y0 + 0.053, 0.128, 0.056, "4. Bayes GPS\nSQLite privado", CARD, BOLETUS_BROWN),
    ]
    for bx, by, bw, bh, blbl, bbg, bed in boxes_a:
        draw_card(ax, bx, by, bw, bh, facecolor=bbg, edgecolor=bed, lw=1.0, radius=0.006)
        clean_blbl = _sanitize_public_text(blbl)
        bfs = _fit_fontsize(clean_blbl, bw - 0.014, _sans_family("bold"), 6.05, weight="bold", min_fontsize=4.3)
        ax.text(bx + bw / 2, by + bh / 2, clean_blbl, fontfamily=_sans_family("bold"), fontsize=bfs, fontweight="bold", color=INK, ha="center", va="center", linespacing=1.22)
    ax.annotate("", xy=(0.352, diag_y0 + 0.118), xytext=(0.306, diag_y0 + 0.118), arrowprops=dict(arrowstyle="->", color=MOSS, lw=1.1))
    ax.annotate("", xy=(0.352, diag_y0 + 0.040), xytext=(0.306, diag_y0 + 0.040), arrowprops=dict(arrowstyle="->", color=OCEAN, lw=1.1))
    ax.annotate("", xy=(0.610, diag_y0 + 0.088), xytext=(0.563, diag_y0 + 0.116), arrowprops=dict(arrowstyle="->", color=MOSS, lw=1.1))
    ax.annotate("", xy=(0.610, diag_y0 + 0.070), xytext=(0.563, diag_y0 + 0.040), arrowprops=dict(arrowstyle="->", color=TERRACOTTA, lw=1.1))
    ax.annotate("", xy=(0.782, diag_y0 + 0.079), xytext=(0.760, diag_y0 + 0.079), arrowprops=dict(arrowstyle="->", color=BOLETUS_BROWN, lw=1.2))
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 7 — SEC 4.2: ARCHITECTURE II (MICROCLIMATE, SHOCK & BAYES GPS)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 7, total_pages, "4.2 Arquitectura II: microclima, choque y Bayes GPS")
    y = draw_section_head(
        ax, 0.916, "4.2",
        "Arquitectura II: microclima, choque térmico y Bayes privado",
        "Cómo traducimos la lluvia de montaña a cada ladera de 50 m y personalizamos sin fuga",
    )

    y = draw_context_intro(
        ax, y,
        "Motivación y lectura de la rama dinámica (F_din) y la personalización local",
        "Una lluvia de 35 mm no produce el mismo efecto en una solana ventosa a 1.100 m que en una umbría de pino "
        "silvestre a 1.600 m. El módulo de downscaling traslada la serie diaria AEMET–ERA5 a cada píxel de 50 m "
        "incorporando gradiente térmico, insolación 3D amortiguada por el dosel FCC, intercepción foliar y memoria "
        "hídrica exponencial de 25 días (API-25). A su vez, el motor bayesiano privado en dos niveles (micelio "
        "local de 180 m y transferencia a laderas gemelas durante 12 días) actualiza el mapa exclusivamente en "
        "el dispositivo del usuario. La Figura 3 muestra cómo decaen estos núcleos con la distancia, el tiempo y la cota.",
        accent=OCEAN, fontsize=7.55, linespacing=1.27,
    )

    eq1_h = 0.156
    if edition == "public":
        _draw_nda_formula_placeholder(
            ax, y, eq1_h,
            "Downscaling microclimático, memoria hídrica y choque térmico (F_din)",
            "El motor dinámico proyecta la meteorología de montaña a cada parcela combinando gradiente altitudinal, "
            "insolación 3D amortiguada por la cobertura del bosque, intercepción foliar, memoria de lluvia acumulada "
            "con decaimiento temporal y un disparador fenológico de choque térmico moderado por viento y heladas.",
            border_color=BORDER,
        )
    else:
        draw_card(ax, 0.068, y - eq1_h, 0.864, eq1_h, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
        ax.text(0.086, y - 0.010, "Downscaling a 50 m, memoria hídrica API-25 y choque térmico",
                fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=OCEAN, va="top")
        ax.text(
            0.50, y - 0.038,
            r"$T_{\mathrm{suelo}} = \overline{T}_{5\mathrm{d}} - 0.0065\,\Delta z + 1.45\,\hat{R}_{\mathrm{sol}}(1 - 0.65\,\mathrm{FCC}),\qquad "
            r"\mathrm{API}_{25} = \sum_{k=0}^{25} \max\!\left(P_k (1 + 0.00035\,\Delta z) - 1.2\,\mathrm{FCC}^{1.3},\,0\right) e^{-0.030 k}$",
            fontsize=7.9, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.075,
            r"$S_{\mathrm{shock}} = \mathrm{clip}\!\left(\frac{P_{8\mathrm{-}22\mathrm{d}} - 4}{20}\right)\cdot\mathrm{clip}\!\left(\frac{T_{\min,5\mathrm{d}} - 2.5}{3.5}\right)\cdot\mathrm{clip}\!\left(1 - \frac{\max(V_{\mathrm{ef}}-18,\,0)}{18},\,0.15,\,1\right)$",
            fontsize=8.1, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.110,
            r"$F_{\mathrm{din}} = \mu_{T}^{0.34}\,\mu_{\theta}^{0.26}\,\max(\mu_{\mathrm{API}},\,0.12)^{0.18}\,\left(0.15+0.85\,S_{\mathrm{shock}}\right)^{0.22}$",
            fontsize=8.6, color=TERRACOTTA, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.139,
            "Intuición: un dosel denso (FCC) intercepta hasta 1,2 mm/día de lluvia ligera, pero protege el suelo de la evaporación estival.",
            fontfamily=_sans_family(), fontsize=6.8, color=MUTED, ha="center", va="center",
        )
    y -= (eq1_h + 0.010)

    eq2_h = 0.178
    if edition == "public":
        _draw_nda_formula_placeholder(
            ax, y, eq2_h,
            "Motor bayesiano privado en dos niveles con aislamiento estricto por usuario",
            "Nivel 1 (micelio local): refuerza la idoneidad alrededor del rodal conocido mediante un núcleo espacial suave.\n"
            "Nivel 2 (nichos gemelos): transfiere evidencia temporal a laderas con árbol huésped, altitud y orientación "
            "equivalentes durante la ventana activa de brotación. Cada cuenta opera en aislamiento estricto sin afectar al mapa público.",
            border_color=MOSS,
        )
    else:
        draw_card(ax, 0.068, y - eq2_h, 0.864, eq2_h, facecolor=CARD, edgecolor=MOSS, lw=0.85, radius=0.010)
        ax.text(0.086, y - 0.010, "Motor bayesiano privado en dos niveles con aislamiento estricto por usuario",
                fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=MOSS, va="top")
        ax.text(
            0.50, y - 0.038,
            r"$\mathbf{Nivel\;1\;(Micelio\;perenne,\;\sigma=180\;\mathrm{m}):}\quad "
            r"K_{\mathrm{loc}}(d) = \max_{i:\,found_i=1}\exp\!\left(-\frac{d_i^2}{2\cdot 180^2}\right),\qquad "
            r"H_{\mathrm{post}} = H_{\mathrm{est}} + (1 - H_{\mathrm{est}})\,0.45\,K_{\mathrm{loc}}$",
            fontsize=8.0, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.075,
            r"$\mathbf{Nivel\;2\;(Nichos\;gemelos,\;0\leq\Delta t\leq 12\;\mathrm{d}):}\quad "
            r"S_{\mathrm{niche}} = \mathbb{I}(h=h_i)\,e^{-\Delta t/7}\exp\!\left(-\frac{(z-z_i)^2}{2\cdot 140^2}\right)\exp\!\left(-\frac{(N-N_i)^2}{2\cdot 0.55^2}\right)$",
            fontsize=7.9, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.110,
            r"$S = \max\!\left(e^{-\Delta t/7}K_{\mathrm{loc}},\,0.65\,S_{\mathrm{niche}}\right),\qquad "
            r"F_{\mathrm{post}} = \left[F_{\mathrm{din}} + (1 - F_{\mathrm{din}})\,0.28\,S^{+}\right]\left(1 - 0.14\,S^{-}\right)$",
            fontsize=8.0, color=MOSS, ha="center", va="center",
        )
        draw_wrapped(
            ax, 0.086, y - 0.132,
            "Aislamiento de inquilino: cada usuario almacena sus chinchetas únicamente en su base local SQLite; "
            "las actualizaciones se calculan en memoria por sesión y jamás modifican el modelo público de otros usuarios.",
            max_width=0.864 - 0.036, fontsize=7.25, color=SOFT, linespacing=1.25,
        )
    y -= (eq2_h + 0.011)

    draw_card(ax, 0.068, 0.074, 0.864, y - 0.074, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, y - 0.012, "Figura 3 · Perfiles del núcleo de micelio (180 m) y decaimiento temporal y altimétrico",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")
    plot_bayesian_spatial_decay(fig, [0.112, 0.168, 0.365, 0.165], title="A. Decaimiento espacial K_loc (σ = 180 m)")

    ax3b = fig.add_axes([0.556, 0.168, 0.348, 0.165], facecolor=BG)
    dt = np.linspace(0, 14, 150)
    wt = np.where(dt <= 12.0, np.exp(-dt / 7.0), 0.0)
    dz = np.linspace(0, 350, 150)
    kz_0 = np.exp(-(dz ** 2) / (2.0 * 140.0 ** 2))
    ax3b.plot(dt, wt * 100.0, color=TERRACOTTA, lw=2.0, label="Peso temporal exp(-Δt / 7 d)")
    ax3b.fill_between(dt, 0, wt * 100.0, color=TERRACOTTA, alpha=0.09)
    ax3b.axvline(12.0, color=CRIMSON, ls=":", lw=1.0, label="Ventana activa máx. (12 d)")
    ax3b_top = ax3b.twiny()
    ax3b_top.plot(dz, kz_0 * 100.0, color=OCEAN, lw=1.7, ls="--", label="Núcleo altitudinal (σ_z = 140 m)")
    ax3b_top.set_xlabel("Diferencia de cota |z - z_i| (m)", fontfamily=_sans_family(), fontsize=6.2, color=OCEAN)
    ax3b_top.tick_params(labelsize=5.8, colors=OCEAN)
    ax3b_top.spines["right"].set_visible(False)

    ax3b.set_xlabel("Antigüedad del hallazgo (días)", fontfamily=_sans_family(), fontsize=6.4, color=MUTED)
    ax3b.set_ylabel("Atenuación del núcleo (%)", fontfamily=_sans_family(), fontsize=6.4, color=MUTED)
    ax3b.set_ylim(-3, 108)
    ax3b.tick_params(labelsize=6.0, colors=MUTED)
    ax3b.spines["top"].set_visible(False)
    ax3b.spines["right"].set_visible(False)
    ax3b.grid(True, color=BORDER, ls="--", lw=0.5, alpha=0.7)
    lines1, labels1 = ax3b.get_legend_handles_labels()
    lines2, labels2 = ax3b_top.get_legend_handles_labels()
    ax3b.legend(lines1 + lines2, labels1 + labels2, frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.3, loc="lower left")

    draw_wrapped(
        ax, 0.086, 0.118,
        "Figura 3. (A) Refuerzo positivo (hallazgo = 1) y atenuación conservadora (hallazgo = 0) respecto al prior (39 %). "
        "(B) Doble decaimiento del nivel 2: memoria temporal exponencial (τ = 7 d, corte 12 d) y similitud de cota (σ_z = 140 m).",
        max_width=0.864 - 0.036, fontsize=7.15, color=MUTED, is_sans=True, linespacing=1.26,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 8 — SEC 5: EXPERIMENTAL DESIGN & LOYO VALIDATION WITHOUT LEAKAGE
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 8, total_pages, "5. Diseño experimental y validación LOYO")
    y = draw_section_head(
        ax, 0.916, "5",
        "Diseño experimental y validación LOYO sin fuga de datos",
        "Qué es la validación Leave-One-Year-Out, por qué falla el k-fold ingenuo y qué mide cada métrica",
    )

    y = draw_context_intro(
        ax, y,
        "Por qué el k-fold clásico engaña en ecología y qué garantiza LOYO",
        "En cartografía micológica, dividir las observaciones al azar mediante validación cruzada k-fold introduce "
        "una fuga de datos (data leakage) grave: dos citas recogidas el mismo fin de semana en el mismo pinar "
        "comparten una meteorología prácticamente idéntica. Si una entra en entrenamiento y la otra en prueba, el "
        "modelo solo reconoce esa semana ya vista e infla artificialmente su puntuación.\n"
        "Para impedir cualquier fuga temporal aplicamos validación Leave-One-Year-Out (LOYO) sobre 16 temporadas "
        "reales (2011–2026): para evaluar un año entero y, todos sus registros permanecen estrictamente ocultos "
        "mientras los hiperparámetros se ajustan únicamente sobre los otros 15 años. Complementamos LOYO con un "
        "régimen sin entrenamiento previo (zero-shot) y con 50 particiones Monte Carlo disjuntas para la curva GPS.",
        accent=TERRACOTTA, fontsize=7.65, linespacing=1.29,
    )

    protocols = [
        ("5.1 Régimen [A]: evaluación pura zero-shot (0 % entrenamiento)",
         "Ningún parámetro se calibra sobre GBIF. Contrastamos directamente el prior biofísico sobre n = 91 citas "
         "en las cuatro comarcas (y n = 161 en toda Madrid), frente a 15 celdas aleatorias de la misma comarca "
         "(celda exacta de 50 m y vecindad 3×3 de 150 m), 8 fechas aleatorias anuales y 6 fechas otoñales (sept–dic)."),
        ("5.2 Regímenes [B] y [D]: validación cruzada anidada LOYO (2011–2026)",
         "Para calibrar el decaimiento λ de API-25, la intercepción del dosel y los umbrales de choque térmico sin "
         "fuga temporal, cada año y en [2011..2026] actúa como bloque de prueba puro, seleccionando parámetros por "
         "búsqueda en rejilla exclusivamente sobre los 15 años restantes."),
        ("5.3 Curva de aprendizaje GPS: 50 particiones Monte Carlo disjuntas y ablación de nicho (> 350 m)",
         "En 50 repeticiones (semilla 123), las 91 citas se separan de manera disjunta en 25 citas de prueba no vistas "
         "y 66 candidatas (N en {0, 3, 6, 12, 20, 35, 50, 64}). La ablación > 350 m excluye todo hallazgo cercano "
         "para aislar la transferencia ecológica pura entre laderas gemelas."),
    ]
    for pt, pb in protocols:
        y = draw_subhead(ax, 0.068, y, pt, color=MOSS)
        y = draw_wrapped(ax, 0.068, y, pb, max_width=0.864, fontsize=7.65, color=SOFT, linespacing=1.26)
        y -= 0.0065

    eq_m_h = 0.104
    draw_card(ax, 0.068, y - eq_m_h, 0.864, eq_m_h, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.086, y - 0.010, "Métricas estadísticas exactas del protocolo de evaluación",
            fontfamily=_sans_family("bold"), fontsize=6.7, fontweight="bold", color=TERRACOTTA, va="top")
    ax.text(
        0.50, y - 0.043,
        r"$\mathrm{ROC\!-\!AUC} = \frac{U}{n_{+}\,n_{-}} = \frac{\sum_{i=1}^{n_{+}} R_i - \frac{n_{+}(n_{+}+1)}{2}}{n_{+}\,n_{-}},\qquad "
        r"\mathrm{FN}_{<25\%} = \frac{1}{n}\sum_{j=1}^{n}\mathbb{I}\!\left(I_{150\mathrm{m}}(j) < 0.25\right)$",
        fontsize=8.7, color=INK, ha="center", va="center",
    )
    ax.text(
        0.50, y - 0.082,
        r"$\mathrm{Top\!-\!15\%\;Recall} = \frac{1}{n_{\mathrm{test}}}\sum_{j=1}^{n_{\mathrm{test}}}\mathbb{I}\!\left(S_{\mathrm{pos}}(j) \geq Q_{0.85}(S_{\mathrm{bg}})\right)$",
        fontsize=8.6, color=MOSS, ha="center", va="center",
    )
    y -= (eq_m_h + 0.012)

    draw_card(ax, 0.068, 0.074, 0.864, y - 0.074, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, y - 0.012, "Diagrama de partición entrenamiento / validación / prueba sin fuga de datos",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=OCEAN, va="top")

    rows_d = [
        ("A. Sin calibrar", "100 % prueba pura\n(n = 91 4Z · 161 Madrid)", [("0 % entreno", 0.19, WARM, MUTED), ("100 % prueba GBIF + 15 controles/cita", 0.63, TERRACOTTA, BG)]),
        ("B. LOYO 16 años", "Bucle y = 2011..2026:\nEntreno (15 a) -> prueba y", [("Entreno / val.: 15 años restantes", 0.58, OCEAN, BG), ("Prueba año y", 0.24, MOSS, BG)]),
        ("C. GPS MC (50×)", "50 cortes disjuntos:\nN ≤ 64 -> 25 prueba", [("Bolsa N pines (≤ 66)", 0.54, OCHRE, INK), ("25 citas no vistas", 0.28, MOSS, BG)]),
    ]
    dy = y - 0.044
    for r_lbl, r_sub, segs in rows_d:
        ax.text(0.086, dy + 0.007, r_lbl, fontfamily=_sans_family("bold"), fontsize=7.1, fontweight="bold", color=INK, va="center")
        ax.text(0.086, dy - 0.013, r_sub, fontfamily=_sans_family(), fontsize=6.0, color=MUTED, va="center", linespacing=1.20)
        sx = 0.370
        for s_txt, s_w, s_col, s_tc in segs:
            bar_w = s_w * 0.64
            draw_card(ax, sx, dy - 0.017, bar_w, 0.029, facecolor=s_col, edgecolor=BORDER, lw=0.6, radius=0.005)
            ax.text(sx + bar_w / 2, dy - 0.0025, s_txt, fontfamily=_sans_family("bold"), fontsize=6.15, fontweight="bold", color=s_tc, ha="center", va="center")
            sx += bar_w + 0.010
        dy -= 0.046
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 9 — SEC 6: ZERO-SHOT BASELINE RESULTS & PER-SPECIES ECOLOGY
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 9, total_pages, "6. Resultados base y desempeño por especie")
    y = draw_section_head(
        ax, 0.916, "6",
        "Resultados experimentales base y nichos por especie",
        "Capacidad discriminativa del prior biofísico antes de calibrar sobre 91 y 161 citas reales",
    )

    y = draw_context_intro(
        ax, y,
        "Cómo interpretar las tablas base y por qué varía la precisión entre especies",
        "Antes de ajustar un solo parámetro con datos de campo, conviene comprobar cuánto acierta únicamente el "
        "conocimiento ecológico codificado en el prior biofísico (régimen zero-shot). La Tabla 3 desglosa los "
        "cuatro ejes de evaluación (hábitat puntual de 50 m, vecindad de 150 m para absorber imprecisión GPS, "
        "curva temporal anual y modelo acoplado I = H × F). La Tabla 4 y la Figura 4 separan los resultados por "
        "especie: las especies especialistas de nicho estrecho (como B. pinophilus en pinares altos) presentan "
        "un ROC-AUC espacial muy elevado, mientras las generalistas o con menor muestra muestran mayor dispersión.",
        accent=MOSS, fontsize=7.55, linespacing=1.27,
    )

    t1_top = y
    t1_h = 0.130
    draw_card(ax, 0.068, t1_top - t1_h, 0.864, t1_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, t1_top - 0.023), 0.864, 0.023, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [t1_top - 0.023, t1_top - 0.023], color=BORDER, lw=0.7)

    cx_zs = [0.080, 0.435, 0.565, 0.720]
    for cx, ht in zip(cx_zs, ["Tabla 3 · Subconjunto o eje evaluado", "Ámbito", "ROC-AUC", "Media presencia frente a control"]):
        ax.text(cx, t1_top - 0.0115, ht, fontfamily=_sans_family("bold"), fontsize=6.1, fontweight="bold", color=MUTED, va="center")

    zs_rows = [
        ("Hábitat estático H (celda exacta 50 m)", "4 zonas (n = 91)", fmt_es(m4["spatial_habitat_exact50m_roc_auc"]), f"{fmt_es(m4['spatial_mean_presence_exact50m_pct'], 1)} % vs. {fmt_es(m4['spatial_mean_background_pct'], 1)} %"),
        ("Hábitat estático H (vecindad 150 m)", "4 zonas (n = 91)", fmt_es(m4["spatial_habitat_150m_roc_auc"]), f"{fmt_es(m4['spatial_mean_presence_150m_pct'], 1)} % vs. {fmt_es(m4['spatial_mean_background_pct'], 1)} %"),
        ("Fructificación dinámica F (temporal anual)", "4 zonas / Madrid", f"{fmt_es(m4['temporal_full_year_roc_auc'])} / {fmt_es(mm['temporal_full_year_roc_auc'])}", f"{fmt_es(m4['temporal_mean_fruiting_presence_pct'], 1)} % vs. {fmt_es(m4['temporal_mean_fruiting_year_ctrl_pct'], 1)} %"),
        ("Modelo acoplado I = H × F (150 m)", "4 zonas (n = 91)", fmt_es(m4["coupled_full_model_150m_roc_auc"]), f"{fmt_es(m4['coupled_mean_presence_150m_pct'], 1)} % vs. {fmt_es(m4['coupled_mean_background_pct'], 1)} %"),
    ]
    ry = t1_top - 0.038
    for i, (c1, c2, c3, c4) in enumerate(zs_rows):
        if i > 0:
            ax.plot([0.078, 0.922], [ry + 0.012, ry + 0.012], color="#EFECE3", lw=0.5)
        ax.text(cx_zs[0], ry, c1, fontfamily=_sans_family("bold" if i in (1, 2) else "normal"), fontsize=6.9, fontweight="bold" if i in (1, 2) else "normal", color=INK, va="center")
        ax.text(cx_zs[1], ry, c2, fontfamily=_sans_family(), fontsize=6.8, color=MUTED, va="center")
        ax.text(cx_zs[2], ry, c3, fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=MOSS if i == 1 else TERRACOTTA, va="center")
        ax.text(cx_zs[3], ry, c4, fontfamily=_sans_family(), fontsize=6.8, color=SOFT, va="center")
        ry -= 0.0245

    t2_top = t1_top - t1_h - 0.010
    t2_h = 0.130
    draw_card(ax, 0.068, t2_top - t2_h, 0.864, t2_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, t2_top - 0.023), 0.864, 0.023, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [t2_top - 0.023, t2_top - 0.023], color=BORDER, lw=0.7)

    cx_s = [0.080, 0.265, 0.420, 0.575, 0.725]
    for cx, ht in zip(cx_s, ["Tabla 4 · Especie", "Citas (4Z / Madrid)", "ROC espacial 150 m", "ROC temporal", "Fructif. (real vs. control)"]):
        ax.text(cx, t2_top - 0.0115, ht, fontfamily=_sans_family("bold"), fontsize=6.1, fontweight="bold", color=MUTED, va="center")

    sp_order = [("pinophilus", "Boletus pinophilus"), ("reticulatus", "Boletus reticulatus"), ("edulis", "Boletus edulis"), ("aereus", "Boletus aereus")]
    ry = t2_top - 0.038
    for idx_s, (sk, sname) in enumerate(sp_order):
        if idx_s > 0:
            ax.plot([0.078, 0.922], [ry + 0.012, ry + 0.012], color="#EFECE3", lw=0.5)
        d = ps[sk]
        ax.text(cx_s[0], ry, sname, fontfamily=_serif_family("bold", "italic"), fontstyle="italic", fontweight="bold", fontsize=7.6, color=INK, va="center")
        ax.text(cx_s[1], ry, f"{d['n_in_zones']} / {d['n_all_madrid']}", fontfamily=_sans_family(), fontsize=6.9, color=SOFT, va="center")
        ax.text(cx_s[2], ry, fmt_es(d["spatial_150m_roc_auc"]), fontfamily=_sans_family("bold"), fontsize=7.2, fontweight="bold", color=MOSS, va="center")
        ax.text(cx_s[3], ry, fmt_es(d["temporal_year_roc_auc"]), fontfamily=_sans_family("bold"), fontsize=7.2, fontweight="bold", color=TERRACOTTA, va="center")
        ax.text(cx_s[4], ry, f"{fmt_es(d['mean_fruiting_presence_pct'], 1)} % vs. {fmt_es(d['mean_fruiting_ctrl_pct'], 1)} %", fontfamily=_sans_family(), fontsize=6.8, color=SOFT, va="center")
        ry -= 0.0245

    fig4_top = t2_top - t2_h - 0.012
    draw_card(ax, 0.068, 0.074, 0.864, fig4_top - 0.074, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig4_top - 0.012, "Figura 4 · Curvas ROC empíricas (n = 91) y desempeño ecológico por especie",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")
    plot_empirical_roc_curves(fig, [0.108, 0.175, 0.365, 0.215], data)
    plot_per_species_auc(fig, [0.585, 0.175, 0.320, 0.215], data)
    draw_wrapped(
        ax, 0.086, 0.130,
        "Figura 4. (A) Curvas ROC empíricas exactas sobre las 91 citas en cuatro comarcas. (B) Lectura ecológica: "
        "B. pinophilus alcanza 0,873 espacial al ser especialista de pinares montanos (> 1.300 m); B. reticulatus "
        "logra 0,801 temporal por su ventana temprana estival; B. edulis es más generalista (0,619 / 0,716) y "
        "B. aereus acusa muestra reducida en las cuatro comarcas (n = 8; espacial 0,574).",
        max_width=0.864 - 0.036, fontsize=7.15, color=MUTED, is_sans=True, linespacing=1.26,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 10 — SEC 7: EMPIRICAL ABLATION I (STATIC HABITAT H)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 10, total_pages, "7. Ablación empírica I: hábitat espacial H")
    y = draw_section_head(
        ax, 0.916, "7",
        "Estudio de ablación empírica I: variables espaciales del hábitat (H)",
        "Qué mide la ablación Leave-One-Out (LOO) frente a la evaluación aislada en las 7 capas estáticas",
    )

    y = draw_context_intro(
        ax, y,
        "Qué es un estudio de ablación LOO y cómo leer la Tabla 5 y la Figura 5",
        "Un estudio de ablación responde a una pregunta elemental de rigor científico: ¿aporta realmente cada "
        "variable del modelo o sobra alguna? Evaluamos cada capa espacial de dos maneras complementarias sobre "
        "el baseline calibrado (H_150m = 0,711; acoplado = 0,687; FN = 22,0 %): (1) ablación Leave-One-Out (LOO), "
        "que retira una sola variable manteniendo intactas las otras seis —un valor Δ negativo indica que quitar "
        "esa capa empeora el modelo—; y (2) evaluación aislada (standalone), que mide cuánto discrimina esa única "
        "variable por sí sola. Leer ambas columnas juntas destapa interacciones clave como la compuerta del huésped.",
        accent=OCEAN, fontsize=7.55, linespacing=1.27,
    )

    st_list = sorted(ablation["static_ablation"], key=lambda d: d["standalone_spatial_auc"], reverse=True)
    t_st_top = y
    t_st_h = 0.218
    draw_card(ax, 0.068, t_st_top - t_st_h, 0.864, t_st_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, t_st_top - 0.023), 0.864, 0.023, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [t_st_top - 0.023, t_st_top - 0.023], color=BORDER, lw=0.7)

    cx_st = [0.078, 0.295, 0.355, 0.435, 0.525, 0.615, 0.705, 0.785, 0.855]
    for cx, ht in zip(cx_st, ["Tabla 5 · Variable estática H", "Peso", "Comp.", "Esp. sin", "ΔEsp.", "Acop. sin", "ΔAcop.", "ΔFN", "Aislada"]):
        ax.text(cx, t_st_top - 0.0115, ht, fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold", color=MUTED, va="center")

    ry = t_st_top - 0.038
    for idx_st, d in enumerate(st_list):
        if idx_st > 0:
            ax.plot([0.076, 0.924], [ry + 0.012, ry + 0.012], color="#EFECE3", lw=0.5)
        ax.text(cx_st[0], ry, d["label"], fontfamily=_sans_family("bold"), fontsize=6.6, fontweight="bold", color=INK, va="center")
        ax.text(cx_st[1], ry, f"{d['weight']:.2f}".replace(".", ","), fontfamily=_sans_family(), fontsize=6.5, color=SOFT, va="center")
        ax.text(cx_st[2], ry, "Sí" if d["gated"] else "No", fontfamily=_sans_family(), fontsize=6.4, color=MOSS if d["gated"] else MUTED, va="center")
        ax.text(cx_st[3], ry, fmt_es(d["spatial_150m_auc_without"]), fontfamily=_sans_family(), fontsize=6.5, color=SOFT, va="center")
        ds = d["delta_spatial_auc"]
        ax.text(cx_st[4], ry, fmt_signed_es(ds), fontfamily=_sans_family("bold"), fontsize=6.5, fontweight="bold", color=CRIMSON if ds < 0 else MOSS, va="center")
        ax.text(cx_st[5], ry, fmt_es(d["coupled_auc_without"]), fontfamily=_sans_family(), fontsize=6.5, color=SOFT, va="center")
        dc = d["delta_coupled_auc"]
        ax.text(cx_st[6], ry, fmt_signed_es(dc), fontfamily=_sans_family("bold"), fontsize=6.5, fontweight="bold", color=CRIMSON if dc < 0 else MOSS, va="center")
        dfn = d["delta_fn_pct"]
        ax.text(cx_st[7], ry, f"{fmt_signed_es(dfn, 1)} %", fontfamily=_sans_family(), fontsize=6.4, color=TERRACOTTA if dfn > 0 else SOFT, va="center")
        ax.text(cx_st[8], ry, fmt_es(d["standalone_spatial_auc"]), fontfamily=_sans_family("bold"), fontsize=6.6, fontweight="bold", color=OCEAN, va="center")
        ry -= 0.0252

    fig5_top = t_st_top - t_st_h - 0.011
    fig5_bot = 0.240
    draw_card(ax, 0.068, fig5_bot, 0.864, fig5_top - fig5_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig5_top - 0.012, "Figura 5 · Poder predictivo aislado frente a impacto Leave-One-Out en hábitat H",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")

    ax_s1 = fig.add_axes([0.180, 0.282, 0.305, 0.188], facecolor=BG)
    st_rev = list(reversed(st_list))
    yp = np.arange(len(st_rev))
    ds_vals = [d["delta_spatial_auc"] for d in st_rev]
    dc_vals = [d["delta_coupled_auc"] for d in st_rev]
    short_st = {"host": "Huésped", "slope": "Pendiente", "aspect": "Orientación", "fcc": "Dosel FCC", "elevation": "Altitud", "twi": "TWI MFD", "soil_ph": "pH del suelo"}
    ax_s1.axvline(0.0, color=INK, lw=0.8)
    ax_s1.barh(yp + 0.16, ds_vals, height=0.28, color=MOSS, alpha=0.90, label=r"$\Delta$AUC espacial")
    ax_s1.barh(yp - 0.16, dc_vals, height=0.28, color=TERRACOTTA, alpha=0.90, label=r"$\Delta$AUC acoplado")
    ax_s1.set_yticks(yp)
    ax_s1.set_yticklabels([short_st[d["key"]] for d in st_rev], fontfamily=_sans_family(), fontsize=6.1, color=INK)
    ax_s1.set_xlim(-0.022, 0.019)
    ax_s1.set_title("A. Cambio LOO al retirar variable", fontfamily=_serif_family(), fontsize=7.9, color=INK, loc="left", pad=5)
    ax_s1.set_xlabel(r"$\Delta$ROC-AUC (< 0 = la variable ayuda)", fontfamily=_sans_family(), fontsize=6.2, color=MUTED)
    ax_s1.tick_params(labelsize=5.9, colors=MUTED)
    ax_s1.spines["top"].set_visible(False)
    ax_s1.spines["right"].set_visible(False)
    ax_s1.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax_s1.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.3, loc="lower right")

    ax_s2 = fig.add_axes([0.565, 0.282, 0.340, 0.188], facecolor=BG)
    sa_vals = [d["standalone_spatial_auc"] for d in st_rev]
    ax_s2.axvline(0.5, color=CRIMSON, ls=":", lw=1.0, label="Azar (0,500)")
    ax_s2.axvline(ablation["baseline"]["spatial_150m_auc"], color=TERRACOTTA, ls="--", lw=0.9, label="H completo (0,711)")
    ax_s2.barh(yp, sa_vals, height=0.50, color=OCEAN, alpha=0.88)
    for y_i, sv in zip(yp, sa_vals):
        x_lbl = sv - 0.006 if sv > 0.67 else sv + 0.006
        ha_lbl = "right" if sv > 0.67 else "left"
        col_lbl = BG if sv > 0.67 else OCEAN
        ax_s2.text(x_lbl, y_i, fmt_es(sv), va="center", ha=ha_lbl, fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold", color=col_lbl)
    ax_s2.set_yticks(yp)
    ax_s2.set_yticklabels(["" for _ in st_rev])
    ax_s2.set_xlim(0.42, 0.78)
    ax_s2.set_title("B. ROC-AUC aislado (una sola variable)", fontfamily=_serif_family(), fontsize=7.9, color=INK, loc="left", pad=5)
    ax_s2.set_xlabel("ROC-AUC espacial 150 m aislado", fontfamily=_sans_family(), fontsize=6.2, color=MUTED)
    ax_s2.tick_params(labelsize=5.9, colors=MUTED)
    ax_s2.spines["top"].set_visible(False)
    ax_s2.spines["right"].set_visible(False)
    ax_s2.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax_s2.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.3, loc="lower right")

    draw_card(ax, 0.068, 0.074, 0.864, 0.154, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.086, 0.217, "Interpretación didáctica de la ablación en hábitat H", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=TERRACOTTA, va="top")
    ax.plot([0.086, 0.914], [0.201, 0.201], color=RULE, lw=0.6)
    draw_wrapped(
        ax, 0.086, 0.193,
        "1. Paradoja del huésped arbóreo (aislada 0,684 frente a LOO espacial +0,013): el árbol simbionte es el "
        "predictor individual más potente. Al activar su compuerta dura (host ≤ 0,01 -> H = 0), algunas citas GBIF "
        "marcadas con 50–150 m de error sobre pistas quedan en cero; retirar esa compuerta sube levemente el AUC "
        "espacial (0,724) pero empeora el modelo acoplado (-0,004) y eleva los falsos negativos (+1,1 %).\n"
        "2. Pendiente (-0,017 esp.) y dosel FCC LiDAR (-0,012 acop.) aportan la señal topográfica y forestal no redundante.\n"
        "3. pH del suelo (aislada 0,508; +2,2 % FN sin compuerta): en una sierra silícea casi todo punto es ácido, pero "
        "la compuerta evita falsos positivos en cuñas calizas puntuales.",
        max_width=0.864 - 0.036, fontsize=7.25, color=SOFT, linespacing=1.24, para_gap=0.0025,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 11 — SEC 8: EMPIRICAL ABLATION II (DYNAMIC F & SYSTEM MODULES)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 11, total_pages, "8. Ablación empírica II: dinámica F y módulos")
    y = draw_section_head(
        ax, 0.916, "8",
        "Estudio de ablación empírica II: dinámica climática (F) y módulos",
        "Cuánto cae la precisión anual e intraaño y cómo se disparan los falsos negativos al apagar cada bloque",
    )

    y = draw_context_intro(
        ax, y,
        "Motivación y lectura de la ablación temporal y arquitectónica",
        "Tras auditar el mapa fijo H, sometemos al mismo examen LOO a las cuatro variables climáticas dinámicas "
        "(temperatura del suelo, humedad edáfica, lluvia API-25 y choque térmico) y a los cuatro módulos completos "
        "de Boletáculo® (downscaling microclimático 3D, fusión AEMET, calibración LOYO y capa bayesiana GPS). "
        "La Tabla 6 cuantifica las caídas en ROC-AUC y el aumento de falsos negativos (< 25 %); la Figura 6 "
        "contrasta visualmente el impacto discriminativo (panel A) con la explosión de avisos perdidos (panel B).",
        accent=TERRACOTTA, fontsize=7.55, linespacing=1.27,
    )

    t_dm_top = y
    t_dm_h = 0.252
    draw_card(ax, 0.068, t_dm_top - t_dm_h, 0.864, t_dm_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, t_dm_top - 0.023), 0.864, 0.023, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [t_dm_top - 0.023, t_dm_top - 0.023], color=BORDER, lw=0.7)

    cx_dm = [0.078, 0.382, 0.472, 0.562, 0.652, 0.742, 0.835]
    for cx, ht in zip(cx_dm, ["Tabla 6 · Variable F o módulo retirado", "ΔAnual", "ΔIntraaño", "ΔAcop.", "FN sin", "ΔFN", "Aislada / nota"]):
        ax.text(cx, t_dm_top - 0.0115, ht, fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold", color=MUTED, va="center")

    ry = t_dm_top - 0.037
    for idx_d, d in enumerate(ablation["dynamic_ablation"]):
        if idx_d > 0:
            ax.plot([0.076, 0.924], [ry + 0.012, ry + 0.012], color="#EFECE3", lw=0.5)
        ax.text(cx_dm[0], ry, f"[F] {d['label']} (w = {d['weight']:.2f})".replace(".", ","), fontfamily=_sans_family("bold"), fontsize=6.45, fontweight="bold", color=INK, va="center")
        ax.text(cx_dm[1], ry, fmt_signed_es(d["delta_temp_year_auc"]), fontfamily=_sans_family("bold"), fontsize=6.45, fontweight="bold", color=CRIMSON if d["delta_temp_year_auc"] < -0.01 else SOFT, va="center")
        ax.text(cx_dm[2], ry, fmt_signed_es(d["delta_temp_aut_auc"]), fontfamily=_sans_family("bold"), fontsize=6.45, fontweight="bold", color=CRIMSON if d["delta_temp_aut_auc"] < -0.005 else SOFT, va="center")
        ax.text(cx_dm[3], ry, fmt_signed_es(d["delta_coupled_auc"]), fontfamily=_sans_family(), fontsize=6.45, color=SOFT, va="center")
        ax.text(cx_dm[4], ry, f"{fmt_es(d['fn_rate_pct_without'], 1)} %", fontfamily=_sans_family(), fontsize=6.35, color=SOFT, va="center")
        ax.text(cx_dm[5], ry, f"{fmt_signed_es(d['delta_fn_pct'], 1)} %", fontfamily=_sans_family("bold"), fontsize=6.35, fontweight="bold", color=CRIMSON if d["delta_fn_pct"] > 2 else SOFT, va="center")
        ax.text(cx_dm[6], ry, f"ot. {fmt_es(d['standalone_temp_aut_auc'])}", fontfamily=_sans_family("bold"), fontsize=6.35, fontweight="bold", color=OCEAN, va="center")
        ry -= 0.0255

    ax.plot([0.072, 0.928], [ry + 0.012, ry + 0.012], color=TERRACOTTA, lw=0.8, ls="--")
    mod_sc_map = {
        "sin_downscaling_3d": "Sin downscaling microclimático 3D",
        "sin_aemet_fusion": "Sin fusión AEMET (solo ERA5-Land)",
        "sin_calibracion_loyo": "Sin calibración LOYO (pesos literatura)",
        "sin_gps_bayesiano": "Sin aprendizaje bayesiano GPS (N = 64 -> 0)",
    }
    for idx_m, m in enumerate(ablation["module_ablation"]):
        if idx_m > 0:
            ax.plot([0.076, 0.924], [ry + 0.012, ry + 0.012], color="#EFECE3", lw=0.5)
        mlbl = mod_sc_map.get(m["key"], m["label"])
        ax.text(cx_dm[0], ry, f"[M] {mlbl}", fontfamily=_sans_family("bold"), fontsize=6.45, fontweight="bold", color=MOSS if idx_m == 3 else INK, va="center")
        if m["key"] == "sin_gps_bayesiano":
            ax.text(cx_dm[1], ry, "—", fontfamily=_sans_family(), fontsize=6.45, color=MUTED, va="center")
            ax.text(cx_dm[2], ry, "—", fontfamily=_sans_family(), fontsize=6.45, color=MUTED, va="center")
            ax.text(cx_dm[3], ry, fmt_signed_es(m["delta_unseen_auc"]), fontfamily=_sans_family("bold"), fontsize=6.45, fontweight="bold", color=CRIMSON, va="center")
            ax.text(cx_dm[4], ry, "—", fontfamily=_sans_family(), fontsize=6.35, color=MUTED, va="center")
            ax.text(cx_dm[5], ry, "—", fontfamily=_sans_family(), fontsize=6.35, color=MUTED, va="center")
            ax.text(cx_dm[6], ry, "50 cortes MC", fontfamily=_sans_family(), fontsize=6.25, color=MOSS, va="center")
        else:
            ax.text(cx_dm[1], ry, fmt_signed_es(m["delta_temp_year_auc"]), fontfamily=_sans_family("bold"), fontsize=6.45, fontweight="bold", color=CRIMSON if m["delta_temp_year_auc"] < -0.01 else SOFT, va="center")
            ax.text(cx_dm[2], ry, fmt_signed_es(m["delta_temp_aut_auc"]), fontfamily=_sans_family("bold"), fontsize=6.45, fontweight="bold", color=CRIMSON if m["delta_temp_aut_auc"] < -0.01 else SOFT, va="center")
            ax.text(cx_dm[3], ry, fmt_signed_es(m["delta_coupled_auc"]), fontfamily=_sans_family(), fontsize=6.45, color=SOFT, va="center")
            ax.text(cx_dm[4], ry, f"{fmt_es(m['fn_rate_pct'], 1)} %", fontfamily=_sans_family("bold"), fontsize=6.35, fontweight="bold", color=CRIMSON if m["fn_rate_pct"] > 30 else SOFT, va="center")
            ax.text(cx_dm[5], ry, f"{fmt_signed_es(m['delta_fn_pct'], 1)} %", fontfamily=_sans_family("bold"), fontsize=6.35, fontweight="bold", color=CRIMSON if m["delta_fn_pct"] > 5 else SOFT, va="center")
            ax.text(cx_dm[6], ry, "Acoplado" if m["key"] == "sin_aemet_fusion" else ("Colapso FN" if m["key"] == "sin_calibracion_loyo" else "Microclima"), fontfamily=_sans_family(), fontsize=6.2, color=MUTED, va="center")
        ry -= 0.0255

    fig6_top = t_dm_top - t_dm_h - 0.010
    fig6_bot = 0.220
    draw_card(ax, 0.068, fig6_bot, 0.864, fig6_top - fig6_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig6_top - 0.012, "Figura 6 · Ablación de variables dinámicas (F) y módulos completos de Boletáculo®",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")

    plot_ablation_dynamic_and_modules(fig, [0.225, 0.262, 0.260, 0.180], data)

    ax_fnm = fig.add_axes([0.665, 0.262, 0.245, 0.180], facecolor=BG)
    fn_bars = [
        ("Línea base [D]", ablation["baseline"]["fn_rate_pct"], MOSS),
        ("Sin AEMET", ablation["module_ablation"][1]["fn_rate_pct"], OCEAN),
        ("Sin API-25", ablation["dynamic_ablation"][2]["fn_rate_pct_without"], OCHRE),
        ("Sin temp. suelo", ablation["dynamic_ablation"][0]["fn_rate_pct_without"], TERRACOTTA),
        ("Sin LOYO", ablation["module_ablation"][2]["fn_rate_pct"], CRIMSON),
    ]
    fy_m = np.arange(len(fn_bars))[::-1]
    for y_i, (fl, fv, fc) in zip(fy_m, fn_bars):
        ax_fnm.barh(y_i, fv, height=0.52, color=fc, alpha=0.90)
        ax_fnm.text(fv + 1.2, y_i, f"{fmt_es(fv, 1)} %", va="center", fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold", color=fc)
    ax_fnm.set_yticks(fy_m)
    ax_fnm.set_yticklabels([x[0] for x in fn_bars], fontfamily=_sans_family(), fontsize=6.0, color=INK)
    ax_fnm.set_xlim(0, 68)
    ax_fnm.set_title("B. Explosión de falsos negativos (< 25 %)", fontfamily=_serif_family(), fontsize=7.9, color=INK, loc="left", pad=5)
    ax_fnm.set_xlabel("Tasa de falsos negativos (%)", fontfamily=_sans_family(), fontsize=6.2, color=MUTED)
    ax_fnm.tick_params(labelsize=5.9, colors=MUTED)
    ax_fnm.spines["top"].set_visible(False)
    ax_fnm.spines["right"].set_visible(False)
    ax_fnm.grid(axis="x", color=BORDER, ls="--", lw=0.5, alpha=0.7)

    draw_card(ax, 0.068, 0.074, 0.864, 0.134, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.086, 0.197, "Conclusiones de ingeniería: contribución medida de cada módulo", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=TERRACOTTA, va="top")
    ax.plot([0.086, 0.914], [0.181, 0.181], color=RULE, lw=0.6)
    draw_wrapped(
        ax, 0.086, 0.172,
        "• Temperatura del suelo (5 d) y choque térmico (8–22 d): la temperatura manda en el ciclo anual (-0,079; "
        "FN -> 30,8 %), mientras el choque térmico lidera la discriminación fina dentro del otoño (0,616 aislada; -0,022 LOO).\n"
        "• Calibración LOYO: pieza clave frente a avisos perdidos; volver a umbrales rígidos de literatura hunde el "
        "AUC intraaño en -0,071 y dispara los falsos negativos del 22,0 % al 57,1 % (+35,1 puntos porcentuales).\n"
        "• Downscaling 3D (-0,015 ot.), fusión AEMET (-0,010 ot. / -0,005 acop.) y GPS bayesiano (-0,036 test) consolidan el ajuste fino.",
        max_width=0.864 - 0.036, fontsize=7.25, color=SOFT, linespacing=1.24, para_gap=0.0025,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 12 — SEC 9: ERROR ANALYSIS & OROGRAPHIC AUDIT (AEMET vs ERA5)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 12, total_pages, "9. Auditoría orográfica AEMET frente a ERA5")
    y = draw_section_head(
        ax, 0.916, "9",
        "Análisis de errores y auditoría orográfica AEMET frente a ERA5-Land",
        "Por qué el reanálisis global subestima la lluvia de cumbre y cómo afecta el ruido GPS",
    )

    y = draw_context_intro(
        ax, y,
        "Motivación: descubrir por qué fallaba el modelo base antes de recalibrarlo",
        "Cuando el prototipo inicial v0.0 sobre ERA5-Land arrojó un 54,9 % de falsos negativos bajo el umbral "
        "del 25 %, auditamos uno a uno los 49 fallos para localizar la causa física. El resultado fue contundente: "
        "el 63 % de los fallos procedía de la lluvia API-25 estimada por ERA5-Land (~9 km). Para demostrarlo "
        "emparejamos 10.928 días reales de cuatro estaciones AEMET de montaña (2011–2026) con la celda ERA5-Land "
        "correspondiente. La Figura 7 y la Tabla 7 muestran el sesgo orográfico de barlovento (+79 % más lluvia "
        "otoñal real en Navacerrada) junto al efecto del error posicional GPS en ciencia ciudadana.",
        accent=CRIMSON, fontsize=7.55, linespacing=1.27,
    )

    fig7_top = y
    draw_card(ax, 0.068, 0.440, 0.864, fig7_top - 0.440, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig7_top - 0.012, "Figura 7 · Anatomía de falsos negativos iniciales y sesgo pluviométrico ERA5-Land",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")
    plot_fn_anatomy(fig, [0.165, 0.525, 0.310, 0.178], data)
    plot_orographic_rainfall_bias(fig, [0.565, 0.525, 0.340, 0.178], data)
    draw_wrapped(
        ax, 0.086, 0.484,
        "Figura 7. (A) El 63 % de los 49 falsos negativos (< 25 %) del prototipo zero-shot proviene de la lluvia "
        "API-25 de ERA5-Land. (B) Auditoría sobre 10.928 días emparejados AEMET–ERA5: la malla de ~9 km infraestima "
        "severamente la lluvia en cumbres de barlovento (+72 % anual y +79 % otoñal en Navacerrada) y sobrestima a sotavento (Buitrago).",
        max_width=0.864 - 0.036, fontsize=7.1, color=MUTED, is_sans=True, linespacing=1.25,
    )

    y_strip = 0.426
    draw_card(ax, 0.068, y_strip - 0.064, 0.864, 0.064, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.text(0.086, y_strip - 0.010, "Efecto del ruido posicional GPS en ciencia ciudadana (50 m -> 150 m: +0,116 AUC)",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.086, y_strip - 0.026,
        "Evaluar la celda puntual de 50 m arroja ROC-AUC espacial 0,585 (60,8 % vs. 46,2 %), subiendo a 0,701 (+0,116; "
        "75,5 % vs. 46,2 %) al consultar la vecindad 3×3 (150 m), confirmando que muchas citas GBIF se anotan en pistas junto al bosque.",
        max_width=0.864 - 0.036, fontsize=7.45, color=SOFT, linespacing=1.26,
    )

    t_aud_top = y_strip - 0.088
    t_aud_h = 0.144
    ax.text(0.068, t_aud_top + 0.008, "Tabla 7 · Auditoría orográfica sobre 10.928 días emparejados AEMET frente a ERA5-Land (2011–2026)",
            fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=INK, va="bottom")
    draw_card(ax, 0.068, t_aud_top - t_aud_h, 0.864, t_aud_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, t_aud_top - 0.023), 0.864, 0.023, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [t_aud_top - 0.023, t_aud_top - 0.023], color=BORDER, lw=0.7)

    cx_a = [0.078, 0.285, 0.365, 0.460, 0.565, 0.675, 0.770, 0.855]
    for cx, ht in zip(cx_a, ["Estación AEMET", "Cota", "Días par", "AEMET mm", "ERA5 mm", "Ratio tot.", "Ratio ot.", "Sesgo Tª"]):
        ax.text(cx, t_aud_top - 0.0115, ht, fontfamily=_sans_family("bold"), fontsize=6.0, fontweight="bold", color=MUTED, va="center")

    aud_keys = ["alto_guadarrama", "guadarrama_lozoya", "sierra_rincon", "sierra_oeste"]
    ry = t_aud_top - 0.039
    for idx_a, ak in enumerate(aud_keys):
        if idx_a > 0:
            ax.plot([0.078, 0.922], [ry + 0.012, ry + 0.012], color="#EFECE3", lw=0.5)
        r = audit[ak]
        ax.text(cx_a[0], ry, r["station"], fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=INK, va="center")
        ax.text(cx_a[1], ry, f"{int(r['elev_m'])} m", fontfamily=_sans_family(), fontsize=6.7, color=SOFT, va="center")
        ax.text(cx_a[2], ry, f"{r['matched_rain_days']:,}".replace(",", "."), fontfamily=_sans_family(), fontsize=6.7, color=SOFT, va="center")
        ax.text(cx_a[3], ry, f"{r['aemet_rain_sum_mm']:,.1f}".replace(",", "X").replace(".", ",").replace("X", "."), fontfamily=_sans_family("bold"), fontsize=6.7, fontweight="bold", color=TERRACOTTA, va="center")
        ax.text(cx_a[4], ry, f"{r['era5_rain_sum_mm']:,.1f}".replace(",", "X").replace(".", ",").replace("X", "."), fontfamily=_sans_family(), fontsize=6.7, color=MUTED, va="center")
        ax.text(cx_a[5], ry, f"{fmt_es(r['ratio_aemet_over_era5'])}×", fontfamily=_sans_family("bold"), fontsize=6.7, fontweight="bold", color=CRIMSON if r["ratio_aemet_over_era5"] > 1.3 else MOSS, va="center")
        ax.text(cx_a[6], ry, f"{fmt_es(r['autumn_ratio_aemet_over_era5'])}×", fontfamily=_sans_family("bold"), fontsize=6.7, fontweight="bold", color=CRIMSON if r["autumn_ratio_aemet_over_era5"] > 1.3 else OCEAN, va="center")
        ax.text(cx_a[7], ry, f"+{fmt_es(r['mean_temp_bias_aemet_minus_era5_c'], 2)} °C", fontfamily=_sans_family(), fontsize=6.6, color=SOFT, va="center")
        ry -= 0.0265

    lim_top = t_aud_top - t_aud_h - 0.012
    draw_card(ax, 0.068, 0.074, 0.864, lim_top - 0.074, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.text(0.086, lim_top - 0.011, "Limitaciones metodológicas declaradas", fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")
    draw_wrapped(
        ax, 0.086, lim_top - 0.027,
        "1. Ausencia de «ceros verdaderos» en GBIF: las pseudo-ausencias aleatorias constituyen una cota conservadora del ROC-AUC.\n"
        "2. Sesgo de accesibilidad y muestra reducida en B. aereus (n = 8 en 4 zonas; 25 en Madrid), con mayor varianza muestral.\n"
        "3. Tormentas convectivas estivales muy locales pueden escapar a estaciones puntuales hasta incorporar radar AEMET y SAIH.",
        max_width=0.864 - 0.036, fontsize=7.3, color=SOFT, linespacing=1.24, para_gap=0.0025,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 13 — SEC 10: ITERATIVE IMPROVEMENT (LOYO AEMET & GPS CURVE)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 13, total_pages, "10. Mejora iterativa: LOYO AEMET y curva GPS")
    y = draw_section_head(
        ax, 0.916, "10",
        "Mejora iterativa con nuevos datos: LOYO AEMET y curva GPS",
        "De parámetros fijos de literatura a calibración fuera de muestra y aprendizaje privado por chinchetas",
    )

    y = draw_context_intro(
        ax, y,
        "Motivación: cuánto gana Boletáculo® al incorporar lluvia real y memoria local",
        "Con el diagnóstico orográfico de la Sección 9 sobre la mesa, evaluamos dos palancas sucesivas de mejora: "
        "(1) sustituir la lluvia de rejilla por las series observadas de AEMET y recalibrar los seis parámetros "
        "dinámicos mediante LOYO de 16 años (paso de v0.0 a v0.2), y (2) medir cómo escala la precisión espacial "
        "de un usuario privado a medida que acumula entre 0 y 64 chinchetas GPS en su dispositivo (v0.3). "
        "La Figura 8 y las Tablas 8–9 permiten separar qué parte de la ganancia se debe a la persistencia del "
        "micelio local (radio de 180 m) y qué parte a la transferencia ecológica hacia laderas gemelas (> 350 m).",
        accent=MOSS, fontsize=7.55, linespacing=1.27,
    )

    fig8_top = y
    fig8_bot = 0.422
    draw_card(ax, 0.068, fig8_bot, 0.864, fig8_top - fig8_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig8_top - 0.012, "Figura 8 · Progresión [A]->[D] y curva empírica de aprendizaje por GPS (N = 0..64)",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")
    plot_regime_progression(fig, [0.112, 0.512, 0.365, 0.190], data)
    plot_gps_learning_curve(fig, [0.556, 0.512, 0.348, 0.190], data, title="B. Curva empírica GPS (50 particiones)")
    draw_wrapped(
        ax, 0.086, 0.464,
        "Figura 8. (A) En LOYO (16 años), fusionar AEMET permite duplicar el peso conjunto de API-25 y choque térmico "
        "(0,24 -> 0,40), elevando el AUC intraaño a 0,627 y bajando los falsos negativos del 54,9 % al 22,0 %. "
        "(B) Al crecer N de 0 a 64 chinchetas privadas, el ROC-AUC en citas no vistas sube de 0,715 a 0,751.",
        max_width=0.864 - 0.036, fontsize=7.1, color=MUTED, is_sans=True, linespacing=1.26,
    )

    tbl_top = 0.406
    tbl_h = 0.244
    draw_card(ax, 0.068, tbl_top - tbl_h, 0.440, tbl_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, tbl_top - 0.024), 0.440, 0.024, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.508], [tbl_top - 0.024, tbl_top - 0.024], color=BORDER, lw=0.7)
    ax.text(0.080, tbl_top - 0.012, "Tabla 8 · Hiperparámetro", fontfamily=_sans_family("bold"), fontsize=5.9, fontweight="bold", color=MUTED, va="center")
    ax.text(0.270, tbl_top - 0.012, "Literatura", fontfamily=_sans_family("bold"), fontsize=5.9, fontweight="bold", color=MUTED, va="center")
    ax.text(0.378, tbl_top - 0.012, "LOYO AEMET", fontfamily=_sans_family("bold"), fontsize=5.9, fontweight="bold", color=TERRACOTTA, va="center")

    par_rows = [
        ("Decaimiento API (λ)", "0,065 d^-1", "0,030 d^-1"),
        ("Intercepción máx. (FCC)", "2,4 mm/d", "1,2 mm/d"),
        ("Suelo API (api_floor)", "10^-6", "0,12"),
        ("Ventana pulso lluvia", "10–20 días", "8–22 días"),
        ("Disparo lluvia efectiva", "12–40 mm", "4–24 mm"),
        ("Corte helada (T_min,5d)", "2,0 °C", "2,5 °C"),
        ("Base choque (shock_base)", "0,25", "0,15"),
        ("Pesos (T / Hum / API / Ch.)", "32/28/22/18 %", "34/26/18/22 %"),
    ]
    ry = tbl_top - 0.038
    for idx_p, (pn, pz, pl) in enumerate(par_rows):
        if idx_p > 0:
            ax.plot([0.076, 0.500], [ry + 0.011, ry + 0.011], color="#EFECE3", lw=0.5)
        ax.text(0.080, ry, pn, fontfamily=_sans_family(), fontsize=6.4, color=INK, va="center")
        ax.text(0.270, ry, pz, fontfamily=_sans_family(), fontsize=6.4, color=MUTED, va="center")
        ax.text(0.378, ry, pl, fontfamily=_sans_family("bold"), fontsize=6.4, fontweight="bold", color=TERRACOTTA, va="center")
        ry -= 0.0252

    draw_card(ax, 0.526, tbl_top - tbl_h, 0.406, tbl_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.526, tbl_top - 0.024), 0.406, 0.024, facecolor=WARM, edgecolor="none"))
    ax.plot([0.526, 0.932], [tbl_top - 0.024, tbl_top - 0.024], color=BORDER, lw=0.7)
    cx_lc = [0.538, 0.598, 0.678, 0.768, 0.855]
    for cx, ht in zip(cx_lc, ["N", "AUC", "p10–p90", "> 350 m", "Top 15 %"]):
        ax.text(cx, tbl_top - 0.012, ht, fontfamily=_sans_family("bold"), fontsize=5.9, fontweight="bold", color=MUTED, va="center")

    ry = tbl_top - 0.038
    for i_n in range(len(lc["n_pins"])):
        if i_n > 0:
            ax.plot([0.534, 0.924], [ry + 0.011, ry + 0.011], color="#EFECE3", lw=0.5)
        npin = lc["n_pins"][i_n]
        am = lc["roc_auc_mean"][i_n]
        ap10 = lc["roc_auc_p10"][i_n]
        ap90 = lc["roc_auc_p90"][i_n]
        ani = lc["roc_auc_niche_only_gt350m"][i_n]
        at15 = lc["top15_recall_pct"][i_n]
        wt = "bold" if i_n in (0, len(lc["n_pins"]) - 1) else "normal"
        ax.text(cx_lc[0], ry, str(npin), fontfamily=_sans_family("bold"), fontsize=6.5, fontweight="bold", color=INK, va="center")
        ax.text(cx_lc[1], ry, fmt_es(am), fontfamily=_sans_family("bold"), fontsize=6.5, fontweight="bold", color=MOSS if i_n == len(lc["n_pins"]) - 1 else INK, va="center")
        ax.text(cx_lc[2], ry, f"{fmt_es(ap10, 2)}–{fmt_es(ap90, 2)}", fontfamily=_sans_family(), fontsize=6.2, color=MUTED, va="center")
        ax.text(cx_lc[3], ry, fmt_es(ani), fontfamily=_sans_family(wt), fontsize=6.4, fontweight=wt, color=TERRACOTTA, va="center")
        ax.text(cx_lc[4], ry, f"{fmt_es(at15, 1)} %", fontfamily=_sans_family(wt), fontsize=6.4, fontweight=wt, color=OCEAN, va="center")
        ry -= 0.0252

    draw_card(ax, 0.068, 0.074, 0.864, 0.076, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.text(0.086, 0.140, "Interpretación de la Tabla 9: micelio local frente a transferencia de nicho", fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.086, 0.122,
        "El contraste entre la curva GPS completa (0,715 -> 0,751) y la ablación > 350 m (0,715 -> 0,721) demuestra que el 83 % "
        "de la mejora procede de localizar rodales con micelio perenne activo, mientras el 17 % restante refleja transferencia ecológica a laderas gemelas.",
        max_width=0.864 - 0.036, fontsize=7.45, color=SOFT, linespacing=1.28,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 14 — SEC 11: MULTI-MODEL BENCHMARK UNDER LOYO (16 YEARS)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 14, total_pages, "11. Benchmark comparativo multi-modelo")
    y = draw_section_head(
        ax, 0.916, "11",
        "Benchmark comparativo frente a siete modelos alternativos",
        "Evaluación homogénea bajo LOYO (16 años, n = 91) y auditoría de sobreajuste",
    )

    y = draw_context_intro(
        ax, y,
        "Por qué comparamos contra algoritmos estándar y qué revela la brecha Train − Test",
        "Una arquitectura híbrida solo merece su complejidad si supera de manera verificable a las líneas base "
        "simples y a los clasificadores de aprendizaje automático más extendidos. Evaluamos ocho sistemas bajo las "
        "exactamente mismas 91 citas GBIF, 1.365 fondos espaciales, 728 controles anuales y 492 controles otoñales: "
        "azar uniforme, heurística cota/mes, solo huésped MFE25, Regresión Logística sobre ERA5-Land (~9 km), "
        "Random Forest y Gradient Boosting entrenados por LOYO sobre las 18 variables, y Boletáculo® v0.2 / v0.3.\n"
        "Para leer la Tabla 10 y la Figura 9 conviene fijarse en dos señales simultáneas: el AUC intraaño (acertar "
        "la semana real del brote) y la brecha de sobreajuste (AUC entrenamiento menos AUC prueba), que delata "
        "cuándo un algoritmo memoriza rutas frecuentes pero falla en años nuevos.",
        accent=OCEAN, fontsize=7.45, linespacing=1.26,
    )

    y_after_bt = draw_benchmark_table(ax, y, data, row_step=0.0228)

    fig9_top = y_after_bt - 0.010
    fig9_bot = 0.214
    draw_card(ax, 0.068, fig9_bot, 0.864, fig9_top - fig9_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig9_top - 0.011, "Figura 9 · Desempeño fuera de muestra frente a sobreajuste en muestra pequeña (n = 91)",
            fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=MOSS, va="top")
    plot_benchmark_auc_bars(fig, [0.195, 0.282, 0.285, 0.160], data, use_math=True)
    plot_benchmark_overfit_fn(fig, [0.580, 0.282, 0.325, 0.160], data)
    draw_wrapped(
        ax, 0.086, 0.244,
        "Figura 9. (A) Boletáculo® v0.2 lidera las métricas temporales (0,792 anual; 0,627 intraaño) y v0.3 con GPS privado "
        "(N = 64) alcanza 0,705 acoplado* (0,751 espacial no visto). (B) Las cajas negras presentan brechas masivas (+0,235 RF; +0,221 GB).",
        max_width=0.864 - 0.036, fontsize=7.0, color=MUTED, is_sans=True, linespacing=1.23,
    )

    draw_card(ax, 0.068, 0.074, 0.864, 0.130, facecolor=WARM, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.086, 0.193, "Análisis didáctico: por qué fallan las cajas negras y las rejillas gruesas", fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=TERRACOTTA, va="top")
    ax.plot([0.086, 0.914], [0.177, 0.177], color=RULE, lw=0.6)
    draw_wrapped(
        ax, 0.086, 0.168,
        "1. Trampa espacial en Random Forest y Gradient Boosting: en entrenamiento logran 1,000 y 0,989 AUC memorizando "
        "corredores altitudinales repetidos (+0,235 y +0,221 de caída LOYO). Aunque su acoplado espacial llega a 0,765–0,768, "
        "fallan en la ventana otoñal (0,586 y 0,559 frente a 0,627) y descalibran las probabilidades (93,4 % FN en RF).\n"
        "2. Ceguera topográfica y fenológica: ERA5-Land crudo no distingue laderas (0,500) y falla en otoño (0,491); la "
        "heurística fija pierde el 50,5 % de citas; MFE25 solo ofrece prior botánico estático (0,500 temporal).\n"
        "3. Ventaja híbrida: al acotar seis parámetros físicos, Boletáculo® logra brecha -0,001, 22,0 % FN (17,8 % GPS) y trazabilidad plena.",
        max_width=0.864 - 0.036, fontsize=7.05, color=SOFT, linespacing=1.22, para_gap=0.002,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 15 — SEC 12.1: CLIMATE SENSITIVITY & DEEPMIND WEATHERNEXT 3
    # -------------------------------------------------------------------------
    cs_v04 = v04["climate_sensitivity"]
    wn3 = cs_v04["regime_envelopes"]["weathernext3_station_heads_5km"]
    era5_env = cs_v04["regime_envelopes"]["era5_orographic_error_9km"]

    fig, ax = new_page()
    draw_running_chrome(ax, 15, total_pages, "12. Sensibilidad climática y WeatherNext 3")
    y = draw_section_head(
        ax, 0.916, "12",
        "Sensibilidad climática: AEMET, ERA5-Land y DeepMind WeatherNext 3",
        "Qué es WeatherNext 3, por qué auditamos perturbaciones acopladas y mapa de estabilidad 6×7",
    )

    y = draw_context_intro(
        ax, y,
        "Motivación, qué es Google DeepMind WeatherNext 3 y diseño del experimento",
        "¿Por qué estudiamos la sensibilidad climática? En uso real, un recolector no solo quiere saber cómo "
        "está el bosque hoy, sino cómo evolucionará en los próximos 10–15 días. Necesitamos cuantificar cuánta "
        "precisión pierde Boletáculo® cuando la fuente meteorológica sufre sesgos reales de lluvia o temperatura.\n"
        "¿Qué es exactamente Google DeepMind WeatherNext 3? Es un modelo probabilístico de previsión meteorológica "
        "horaria de última generación distribuido en Google Earth Engine que incorpora station heads topográficos "
        "de alta resolución (~0,05°, unos 5 km) entrenados para reproducir observaciones en superficie (temperatura "
        "y humedad) junto con fusión satelital de precipitación (SatWeave / IMERG / PARDIG), reduciendo drásticamente "
        "el suavizado orográfico de mallas clásicas de 9–25 km hasta una envolvente típica de ±15 % en lluvia y ±0,5 °C.\n"
        "¿Cómo lo aplicamos y cómo leer la Figura 10? Perturbamos la serie base AEMET (2.534 filas reales) en una "
        "rejilla 6×7 de errores de lluvia (−50 % a +30 %) y temperatura (−2,5 a +2,5 °C), propagando cada error por "
        "intercepción foliar, API-25, humedad edáfica y choque térmico. El recuadro azul del panel C enmarca el "
        "régimen de WeatherNext 3; los bordes izquierdos representan la degradación típica de ERA5-Land en cumbres.",
        accent=OCEAN, fontsize=7.55, linespacing=1.28,
    )

    draw_card(ax, 0.068, y - 0.064, 0.864, 0.064, facecolor=WARM, edgecolor=OCEAN, lw=0.80, radius=0.008)
    ax.text(
        0.50, y - 0.022,
        r"$P'_k = (1 + \delta_P)\,P_k,\qquad T'_t = T_t + \delta_T,\qquad "
        r"\delta_P \in \{-50,-30,-15,0,+15,+30\}\%,\quad \delta_T \in \{\pm 2.5,\pm 1.5,\pm 0.5,0\}\,^\circ\mathrm{C}$",
        fontsize=8.2, color=INK, ha="center", va="center",
    )
    ax.text(
        0.50, y - 0.049,
        "Propagación acoplada completa a través de intercepción foliar, API-25, humedad edáfica local y choque térmico (8–22 días).",
        fontfamily=_sans_family(), fontsize=6.85, color=MUTED, ha="center", va="center",
    )
    y -= 0.074

    fig10_top = y
    fig10_bot = 0.074
    draw_card(ax, 0.068, fig10_bot, 0.864, fig10_top - fig10_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig10_top - 0.013, "Figura 10 · Curvas 1D de sensibilidad climática y rejilla 2D (6×7) en Boletáculo® v0.4",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")

    plot_climate_sensitivity_curves(fig, [0.112, 0.220, 0.220, 0.265], [0.368, 0.220, 0.212, 0.265], data, use_math=True)
    plot_climate_sensitivity_heatmap(fig, [0.652, 0.220, 0.258, 0.265], data)
    draw_wrapped(
        ax, 0.086, 0.162,
        "Figura 10. (A–B) Barridos 1D partiendo de la línea base AEMET (0,793 anual; 0,630 intraaño; 22,0 % FN). "
        "Obsérvese cómo el AUC intraaño cae rápidamente ante déficit pluviométrico severo (−50 % -> 0,587) y cómo "
        "los falsos negativos se disparan ante sesgo frío (−2,5 °C -> 34,1 %). (C) Rejilla acoplada 6×7 (arriba: AUC "
        "intraaño; abajo: FN %): la envolvente azul de WeatherNext 3 (±15 % lluvia y ±0,5 °C mediante station heads "
        f"a ~5 km) conserva un AUC anual de {fmt_es(wn3['temp_year_auc_min'])}–{fmt_es(wn3['temp_year_auc_max'])} e "
        f"intraaño de {fmt_es(wn3['temp_aut_auc_min'])}–{fmt_es(wn3['temp_aut_auc_max'])}.",
        max_width=0.864 - 0.036, fontsize=7.2, color=MUTED, is_sans=True, linespacing=1.28,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 16 — SEC 12.2: QUANTITATIVE CLIMATE TABLE & DUAL ARCHITECTURE
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 16, total_pages, "12.2 Resultados climáticos y motor dual")
    y = draw_section_head(
        ax, 0.916, "12.2",
        "Resultados climáticos y motor dual AEMET + WeatherNext 3",
        "Tabla cuantitativa de escenarios y diseño operativo pasado observado + previsión probabilística",
    )

    y = draw_context_intro(
        ax, y,
        "Cómo leer la Tabla 11 y qué decisión de arquitectura se desprende",
        "La Tabla 11 traduce la superficie de sensibilidad de la Figura 10 en siete escenarios físicos concretos "
        "que ocurren en la montaña española: desde la estación observada AEMET (referencia cero) hasta el déficit "
        "orográfico de cumbres (−50 % lluvia), el error de cota fría (−2,5 °C) o la banda operativa de WeatherNext 3. "
        "El contraste numérico demuestra por qué ninguna fuente única basta y justifica nuestro motor climático dual.",
        accent=TERRACOTTA, fontsize=7.65, linespacing=1.29,
    )

    ax.text(0.068, y, "Tabla 11 · Escenarios climáticos y perturbaciones medidas sobre Boletáculo® v0.4 (n = 91)",
            fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=INK, va="top")
    y -= 0.015

    tbl_c_h = 0.240
    draw_card(ax, 0.068, y - tbl_c_h, 0.864, tbl_c_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y - 0.025), 0.864, 0.025, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y - 0.025, y - 0.025], color=BORDER, lw=0.7)
    cx_cl = [0.078, 0.398, 0.482, 0.568, 0.648, 0.728]
    for xc, ht in zip(cx_cl, ["Escenario climático evaluado", "Anual", "Intraaño", "Acop.", "FN < 25 %", "Equivalencia física"]):
        ax.text(xc, y - 0.0125, ht, fontfamily=_sans_family("bold"), fontsize=5.9, fontweight="bold", color=MUTED, va="center")

    rs_map = {r["rain_delta_pct"]: r for r in cs_v04["rain_sweep"]}
    ts_map = {t["temp_delta_c"]: t for t in cs_v04["temp_sweep"]}
    base_c = cs_v04["aemet_baseline"]
    e5_c = cs_v04["era5_no_aemet_fusion"]
    clim_rows = [
        ("AEMET montaña (línea base 0 % / 0,0 °C)", base_c["temp_year_auc"], base_c["temp_aut_auc"], base_c["coupled_auc"], base_c["fn_rate_pct"], "Estación real (0 a -25 d)", MOSS, True),
        ("WeatherNext 3 banda (±15 % / ±0,5 °C)", wn3["temp_year_auc_max"], wn3["temp_aut_auc_max"], 0.689, wn3["fn_rate_pct_min"], "Station heads 0,05° + IMERG", OCEAN, True),
        ("ERA5-Land sin fusión AEMET (~9 km)", e5_c["temp_year_auc"], e5_c["temp_aut_auc"], e5_c["coupled_auc"], e5_c["fn_rate_pct"], "Reanálisis histórico", MUTED, False),
        ("Déficit orográfico severo (-50 % lluvia)", rs_map[-50]["temp_year_auc"], rs_map[-50]["temp_aut_auc"], rs_map[-50]["coupled_auc"], rs_map[-50]["fn_rate_pct"], "Sesgo cumbre Navacerrada", CRIMSON, False),
        ("Sesgo frío de rejilla (-2,5 °C)", ts_map[-2.5]["temp_year_auc"], ts_map[-2.5]["temp_aut_auc"], ts_map[-2.5]["coupled_auc"], ts_map[-2.5]["fn_rate_pct"], "Error de cota ~9 km", CRIMSON, False),
        ("Sesgo cálido de valle (+2,5 °C)", ts_map[2.5]["temp_year_auc"], ts_map[2.5]["temp_aut_auc"], ts_map[2.5]["coupled_auc"], ts_map[2.5]["fn_rate_pct"], "Error sin gradiente lapse", TERRACOTTA, False),
        ("Exceso convectivo (+30 % lluvia)", rs_map[30]["temp_year_auc"], rs_map[30]["temp_aut_auc"], rs_map[30]["coupled_auc"], rs_map[30]["fn_rate_pct"], "Saturación temprana API", SOFT, False),
    ]
    ry = y - 0.042
    for idx_c, (cn, cyr, cau, ccp, cfn, ceq, ccol, chi) in enumerate(clim_rows):
        if idx_c > 0:
            ax.plot([0.076, 0.924], [ry + 0.013, ry + 0.013], color="#EFECE3", lw=0.5)
        if chi:
            ax.add_patch(Rectangle((0.070, ry - 0.011), 0.860, 0.024, facecolor=WARM, edgecolor="none", alpha=0.72))
        wt = "bold" if chi else "normal"
        ax.text(cx_cl[0], ry, cn, fontfamily=_sans_family(wt), fontsize=6.4, fontweight=wt, color=ccol if chi else INK, va="center")
        ax.text(cx_cl[1], ry, fmt_es(cyr), fontfamily=_sans_family(wt), fontsize=6.5, fontweight=wt, color=ccol, va="center")
        ax.text(cx_cl[2], ry, fmt_es(cau), fontfamily=_sans_family(wt), fontsize=6.5, fontweight=wt, color=ccol, va="center")
        ax.text(cx_cl[3], ry, fmt_es(ccp), fontfamily=_sans_family(wt), fontsize=6.5, fontweight=wt, color=SOFT, va="center")
        ax.text(cx_cl[4], ry, f"{fmt_es(cfn, 1)} %", fontfamily=_sans_family("bold"), fontsize=6.5, fontweight="bold", color=CRIMSON if cfn >= 24.0 else MOSS, va="center")
        clean_ceq = _sanitize_public_text(ceq)
        ceq_fs = _fit_fontsize(clean_ceq, 0.924 - cx_cl[5], _sans_family(), 6.2)
        ax.text(cx_cl[5], ry, clean_ceq, fontfamily=_sans_family(), fontsize=ceq_fs, color=MUTED, va="center")
        ry -= 0.0285
    y -= (tbl_c_h + 0.018)

    # Dual operational engine architectural cards
    y = draw_subhead(ax, 0.068, y, "Arquitectura climática dual adoptada en Boletáculo® v0.4 y v1.0", color=MOSS)
    dual_h = 0.220
    draw_card(ax, 0.068, y - dual_h, 0.422, dual_h, facecolor=WARM, edgecolor=MOSS, lw=0.9, radius=0.010)
    t_vp = _sanitize_public_text("Ventana pasada (0 a -25 días): AEMET + SAIH + SIAR")
    ax.text(0.086, y - 0.014, t_vp, fontfamily=_sans_family("bold"), fontsize=_fit_fontsize(t_vp, 0.386, _sans_family("bold"), 6.9, weight="bold"), fontweight="bold", color=MOSS, va="top")
    ax.plot([0.086, 0.472], [y - 0.032, y - 0.032], color=RULE, lw=0.6)
    draw_wrapped(
        ax, 0.086, y - 0.042,
        "El estado real del suelo hoy depende de la lluvia efectiva acumulada durante las tres semanas previas "
        "(API-25) y del choque térmico de 8–22 días. Anclarlo a pluviómetros observados AEMET, cabeceras "
        "hidrográficas SAIH (15 min / 1 h en Tajo, Duero y Ebro) y estaciones agroclimáticas SIAR evita la "
        f"caída orográfica de mallas de 9 km (donde el AUC intraaño baja hasta {fmt_es(era5_env['temp_aut_auc_min'])} "
        f"y los falsos negativos escalan hasta el {fmt_es(era5_env['fn_rate_pct_max'], 1)} %).",
        max_width=0.386, fontsize=7.55, color=SOFT, linespacing=1.30,
    )

    draw_card(ax, 0.510, y - dual_h, 0.422, dual_h, facecolor=CARD, edgecolor=OCEAN, lw=0.9, radius=0.010)
    ax.text(0.528, y - 0.014, "Ventana futura (+1 a +15 días): DeepMind WeatherNext 3", fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=OCEAN, va="top")
    ax.plot([0.528, 0.914], [y - 0.032, y - 0.032], color=RULE, lw=0.6)
    draw_wrapped(
        ax, 0.528, y - 0.042,
        "Para anticipar qué laderas despertarán la próxima semana, Boletáculo® proyecta los días +1 a +15 con "
        "Google DeepMind WeatherNext 3 vía Google Earth Engine. Sus station heads topográficos a ~5 km y la "
        "precipitación calibrada SatWeave/IMERG encajan dentro de la envolvente de estabilidad verificada en la "
        f"Figura 10: AUC anual {fmt_es(wn3['temp_year_auc_min'])}–{fmt_es(wn3['temp_year_auc_max'])}, intraaño "
        f"{fmt_es(wn3['temp_aut_auc_min'])}–{fmt_es(wn3['temp_aut_auc_max'])} y FN {fmt_es(wn3['fn_rate_pct_min'], 1)}–{fmt_es(wn3['fn_rate_pct_max'], 1)} %.",
        max_width=0.386, fontsize=7.55, color=SOFT, linespacing=1.30,
    )
    y -= (dual_h + 0.016)

    # Key quantitative synthesis callout
    syn_h = y - 0.074
    draw_card(ax, 0.068, 0.074, 0.864, syn_h, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.text(0.086, y - 0.012, "Síntesis cuantitativa de la sensibilidad climática", fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.086, y - 0.030,
        "La prueba de estrés revela una asimetría ecológica importante: un déficit pluviométrico del −50 % daña "
        "sobre todo la discriminación fina dentro del otoño (−0,043 AUC, de 0,630 a 0,587), mientras un sesgo térmico "
        "frío de −2,5 °C dispara las falsas alertas de helada y eleva los falsos negativos en +12,1 puntos porcentuales "
        "(del 22,0 % al 34,1 %). Combinar AEMET/SAIH en pasado y WeatherNext 3 en previsión neutraliza ambos riesgos.",
        max_width=0.828, fontsize=7.6, color=SOFT, linespacing=1.30,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 17 — SEC 13.1: PRIVATE FEDERATED LEARNING (OPENFOLD / MELLODDY)
    # -------------------------------------------------------------------------
    fl_v04 = v04["federated_learning"]
    nofed = fl_v04["no_federated_prior"]
    fed_rows = fl_v04["dp_fedavg_results"]
    ondev_rows = fl_v04["on_device_180m_bayesian_plus_fed_eps8"]

    fig, ax = new_page()
    draw_running_chrome(ax, 17, total_pages, "13. Aprendizaje federado privado (DP-FedAvg)")
    y = draw_section_head(
        ax, 0.916, "13",
        "Aprendizaje federado: OpenFold y Melloddy en Boletáculo®",
        "Ejemplo de consorcios biomédicos para entrenar sin revelar jamás coordenadas GPS ni comarcas",
    )

    y = draw_context_intro(
        ax, y,
        "Motivación científica y qué son OpenFold y Melloddy (ejemplo de consorcios biomédicos)",
        "¿Por qué necesitamos aprendizaje federado en micología? Existe una tensión fundamental: Boletáculo® mejora "
        "cuantos más hallazgos reales observa en climas diversos, pero ningún recolector subirá sus coordenadas GPS "
        "secretas a un servidor central por el riesgo real de fuga o sobreexplotación del setal.\n"
        "¿Qué son OpenFold y Melloddy, y por qué los citamos como ejemplo de referencia? En la industria biomédica "
        "y farmacéutica existe un dilema idéntico: compañías rivales necesitan entrenar modelos de inteligencia "
        "artificial sobre millones de ensayos químicos sin revelar jamás sus moléculas confidenciales. Consorcios "
        "como OpenFold en biología estructural de proteínas (Ahdritz et al., Nature Methods, 2024) y MELLODDY en "
        "descubrimiento farmacológico federado (Oldenhof et al., Journal of Chemical Information and Modeling, 2023) "
        "demostraron que varias entidades pueden colaborar entrenando un modelo compartido mediante intercambios "
        "matemáticos que nunca exponen los datos privados subyacentes.\n"
        "¿Cómo trasladamos ese ejemplo a Boletáculo® v0.4? Mediante una arquitectura de dos mundos (two-world zero-leak): "
        "el conocimiento de dónde está tu setal (núcleo bayesiano de 180 m) vive 100 % en tu dispositivo (0 bytes "
        "transmitidos), mientras el aprendizaje federado DP-FedAvg solo ajusta los cinco pesos globales de respuesta "
        "climática θ usando vectores ecofisiológicos desprovistos por construcción de latitud, longitud, comarca y fecha.",
        accent=MOSS, fontsize=7.6, linespacing=1.28,
    )

    eqf_h = 0.145
    if edition == "public":
        _draw_nda_formula_placeholder(
            ax, y, eqf_h,
            "Aprendizaje federado privado con privacidad diferencial (arquitectura two-world)",
            "Cada dispositivo entrena localmente pequeños ajustes sobre los parámetros climáticos generales sin transmitir "
            "nunca coordenadas GPS, comarcas ni fechas. Las actualizaciones se acotan y agregan con ruido calibrado de "
            "privacidad diferencial certificada, logrando mejora colectiva con cero filtración de ubicaciones.",
            border_color=MOSS,
        )
    else:
        draw_card(ax, 0.068, y - eqf_h, 0.864, eqf_h, facecolor=WARM, edgecolor=MOSS, lw=0.85, radius=0.008)
        ax.text(0.086, y - 0.011, "Formulación matemática DP-FedAvg con privacidad diferencial centralizada (zCDP -> (ε, δ))",
                fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=MOSS, va="top")
        ax.text(
            0.50, y - 0.044,
            r"$\Delta_k^{(r)} = \mathrm{clip}_C\!\left(\theta_k^{(r,E)} - \theta^{(r)}\right),\qquad "
            r"\theta^{(r+1)} = \theta^{(r)} + \frac{1}{K}\sum_{k=1}^{K}\Delta_k^{(r)} + \mathcal{N}\!\left(0,\,\sigma_{\mathrm{srv}}^2 I_5\right)$",
            fontsize=8.5, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.085,
            r"$\phi_i = [\mu_T,\,\mu_\theta,\,\mu_{\mathrm{API}},\,S_{\mathrm{shock}}]^\top \in \mathbb{R}^4\;\;(\mathrm{sin\;lat/lon/comarca/fecha}),\qquad "
            r"\varepsilon = \rho + 2\sqrt{\rho\,\ln(1/\delta)},\;\;\rho = \frac{R}{2\,\sigma_{\mathrm{mult}}^2}$",
            fontsize=8.1, color=OCEAN, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.123,
            f"K = {fl_v04['n_clients']} clientes (citas {fl_v04['sightings_per_client']}) · R = {fl_v04['n_rounds']} rondas · "
            f"C = {fmt_es(fl_v04['clip_norm'], 2)} · δ = 10^-4 · Envío = {fl_v04['payload_bytes_per_client_round']} bytes/ronda · Núcleo 180 m = 0 bytes subidos.",
            fontfamily=_sans_family(), fontsize=6.8, color=MUTED, ha="center", va="center",
        )
    y -= (eqf_h + 0.016)

    # Architectural schematic of two-world zero-leak federated learning
    sch_h = y - 0.074
    draw_card(ax, 0.068, 0.074, 0.864, sch_h, facecolor=CARD, edgecolor=BORDER, lw=0.85, radius=0.010)
    ax.text(0.086, y - 0.013, "Arquitectura two-world zero-leak: separación criptográfica y estructural de la privacidad",
            fontfamily=_sans_family("bold"), fontsize=7.0, fontweight="bold", color=TERRACOTTA, va="top")

    by_box = 0.074 + sch_h * 0.50
    bh_box = 0.115
    d_boxes_l = [
        (0.086, by_box, 0.245, bh_box, "Mundo 1 · Dispositivo local\nSetales GPS (σ = 180 m) y fechas\nBase SQLite privada cifrada\n0 bytes espaciales subidos", WARM, MOSS),
        (0.378, by_box, 0.245, bh_box, "Canal federado DP-FedAvg\nGradiente recortado Δ_k en R^5\nSolo 4 rasgos ecofisiológicos\n20 bytes/ronda + ruido gaussiano", WARM, OCEAN),
        (0.670, by_box, 0.244, bh_box, "Mundo 2 · Modelo común\nAgrega K = 5 clientes anónimos\nActualiza pesos climáticos θ\nNunca ve mapa ni setales", WARM, TERRACOTTA),
    ]
    for bx, by, bw, bh, blbl, bbg, bed in d_boxes_l:
        draw_card(ax, bx, by, bw, bh, facecolor=bbg, edgecolor=bed, lw=1.0, radius=0.007)
        clean_blbl = _sanitize_public_text(blbl)
        bfs = _fit_fontsize(clean_blbl, bw - 0.016, _sans_family("bold"), 6.3, weight="bold", min_fontsize=4.6)
        ax.text(bx + bw / 2, by + bh / 2, clean_blbl, fontfamily=_sans_family("bold"), fontsize=bfs, fontweight="bold", color=INK, ha="center", va="center", linespacing=1.30)
    ax.annotate("", xy=(0.374, by_box + bh_box / 2), xytext=(0.335, by_box + bh_box / 2), arrowprops=dict(arrowstyle="->", color=OCEAN, lw=1.4))
    ax.annotate("", xy=(0.666, by_box + bh_box / 2), xytext=(0.627, by_box + bh_box / 2), arrowprops=dict(arrowstyle="->", color=TERRACOTTA, lw=1.4))

    draw_wrapped(
        ax, 0.086, by_box - 0.018,
        "Garantía de no inversión espacial: incluso si un atacante interceptara un paquete de 20 bytes de un cliente, "
        "únicamente observaría cinco números con ruido gaussiano que describen cuánto pesan la temperatura o el choque "
        "térmico en la fructificación general, sin ninguna referencia geográfica, topográfica ni de calendario.",
        max_width=0.828, fontsize=7.4, color=SOFT, linespacing=1.28,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 18 — SEC 13.2: FEDERATED LEARNING EXPERIMENTAL RESULTS
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 18, total_pages, "13.2 Resultados experimentales DP-FedAvg")
    y = draw_section_head(
        ax, 0.916, "13.2",
        "Resultados experimentales de DP-FedAvg y acoplamiento con GPS local",
        "Curva privacidad–utilidad en LOYO (25 semillas DP) y superposición del núcleo privado de 180 m",
    )

    y = draw_context_intro(
        ax, y,
        "Cómo leer la Figura 11 y la Tabla 12",
        "Evaluamos el protocolo DP-FedAvg bajo LOYO estricto de 16 años repartiendo las observaciones entre K = 5 "
        "clientes independientes y promediando 25 semillas de ruido diferencial para cada presupuesto de privacidad "
        "ε en {1,0; 3,0; 8,0; ∞} (con δ = 10^-4). El panel A de la Figura 11 muestra el equilibrio entre privacidad "
        "estricta (ε pequeño) y utilidad predictiva; el panel B mide el salto adicional al superponer el núcleo "
        "bayesiano privado de 180 m en el dispositivo del usuario sobre el modelo global federado (ε = 8,0).",
        accent=OCEAN, fontsize=7.55, linespacing=1.27,
    )

    fig11_top = y
    fig11_bot = 0.440
    draw_card(ax, 0.068, fig11_bot, 0.864, fig11_top - fig11_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig11_top - 0.012, "Figura 11 · Curva privacidad–utilidad en LOYO (25 semillas DP) y acoplamiento bayesiano local",
            fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=MOSS, va="top")
    plot_federated_privacy_curve(fig, [0.114, 0.506, 0.375, 0.205], data, title="A. LOYO fuera de muestra frente a presupuesto DP", use_math=True)

    ax_od = fig.add_axes([0.562, 0.506, 0.342, 0.205], facecolor=BG)
    od_n = [r["n_local_pins"] for r in ondev_rows]
    od_sp = [r["spatial_unseen_auc"] for r in ondev_rows]
    od_cp = [r["coupled_unseen_auc"] for r in ondev_rows]
    x_od = np.arange(len(od_n))
    ax_od.bar(x_od - 0.16, od_sp, width=0.30, color=MOSS, alpha=0.90, label="Espacial local (180/350 m)")
    ax_od.bar(x_od + 0.16, od_cp, width=0.30, color=TERRACOTTA, alpha=0.92, label="Acoplado DP-Fed (ε = 8) + GPS")
    for xi, spv, cpv in zip(x_od, od_sp, od_cp):
        ax_od.text(xi - 0.16, spv + 0.005, fmt_es(spv, 3), ha="center", fontfamily=_sans_family("bold"), fontsize=5.6, fontweight="bold", color=MOSS)
        ax_od.text(xi + 0.16, cpv + 0.005, fmt_es(cpv, 3), ha="center", fontfamily=_sans_family("bold"), fontsize=5.6, fontweight="bold", color=TERRACOTTA)
    ax_od.set_xticks(x_od)
    ax_od.set_xticklabels([f"N = {n} pines" for n in od_n], fontfamily=_sans_family(), fontsize=6.0, color=INK)
    ax_od.set_ylim(0.65, 0.785)
    ax_od.set_title("B. Núcleo 180 m privado sobre Boletáculo® DP (ε = 8)", fontfamily=_serif_family(), fontsize=7.8, color=INK, loc="left", pad=5)
    ax_od.set_ylabel("ROC-AUC en 25 citas no vistas", fontfamily=_sans_family(), fontsize=6.3, color=MUTED)
    ax_od.tick_params(labelsize=6.0, colors=MUTED)
    ax_od.spines["top"].set_visible(False)
    ax_od.spines["right"].set_visible(False)
    ax_od.grid(axis="y", color=BORDER, ls="--", lw=0.5, alpha=0.7)
    ax_od.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=5.2, loc="upper left")

    draw_wrapped(
        ax, 0.086, 0.470,
        "Figura 11. (A) Bajo LOYO estricto, el prior sin federar parte de 0,691 anual; con ε = 3,0 sube a 0,726 (+0,035) y con "
        "ε = 8,0 alcanza 0,734 (±0,004), casi idéntico al límite sin ruido ε = ∞ (0,735). (B) El núcleo de 180 m en el dispositivo "
        "eleva el AUC espacial no visto de 0,715 a 0,749 y el acoplado de 0,698 a 0,720 (FN baja al 18,8 %).",
        max_width=0.864 - 0.036, fontsize=7.0, color=MUTED, is_sans=True, linespacing=1.24,
    )

    y = 0.424
    ax.text(0.068, y, "Tabla 12 · Resultados cuantitativos de DP-FedAvg (16 años LOYO, K = 5, 25 semillas)",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=INK, va="top")
    y -= 0.015

    tbl_f_h = 0.185
    draw_card(ax, 0.068, y - tbl_f_h, 0.864, tbl_f_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y - 0.024), 0.864, 0.024, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y - 0.024, y - 0.024], color=BORDER, lw=0.7)
    cx_fl = [0.078, 0.280, 0.415, 0.545, 0.640, 0.725, 0.805]
    for xc, ht in zip(cx_fl, ["Régimen federado", "Anual (±DE)", "Intraaño (±DE)", "Acop.", "FN < 25 %", "σ servidor", "Pesos θ"]):
        ax.text(xc, y - 0.012, ht, fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold", color=MUTED, va="center")

    ry = y - 0.041
    ax.text(cx_fl[0], ry, "Sin federado (prior v0.1)", fontfamily=_sans_family(), fontsize=6.4, color=MUTED, va="center")
    ax.text(cx_fl[1], ry, fmt_es(nofed["temp_year_auc"]), fontfamily=_sans_family(), fontsize=6.4, color=MUTED, va="center")
    ax.text(cx_fl[2], ry, fmt_es(nofed["temp_aut_auc"]), fontfamily=_sans_family(), fontsize=6.4, color=MUTED, va="center")
    ax.text(cx_fl[3], ry, fmt_es(nofed["coupled_auc"]), fontfamily=_sans_family(), fontsize=6.4, color=MUTED, va="center")
    ax.text(cx_fl[4], ry, f"{fmt_es(nofed['fn_rate_pct'], 1)} %", fontfamily=_sans_family(), fontsize=6.4, color=MUTED, va="center")
    ax.text(cx_fl[5], ry, "—", fontfamily=_sans_family(), fontsize=6.3, color=MUTED, va="center")
    ax.text(cx_fl[6], ry, "[0,15; 0,70; 0,70; 0,05]", fontfamily=_sans_family(), fontsize=5.85, color=MUTED, va="center")
    ry -= 0.028

    for r_fl in fed_rows:
        ax.plot([0.076, 0.924], [ry + 0.013, ry + 0.013], color="#EFECE3", lw=0.5)
        is_opt = r_fl["epsilon"] in ("3.0", "8.0")
        if r_fl["epsilon"] == "8.0":
            ax.add_patch(Rectangle((0.070, ry - 0.011), 0.860, 0.024, facecolor=WARM, edgecolor="none", alpha=0.75))
        wt = "bold" if is_opt else "normal"
        elbl = "ε = ∞ (sin ruido)" if r_fl["epsilon"] == "inf" else f"DP ε = {r_fl['epsilon'].replace('.', ',')}"
        th = r_fl["theta_mean"]
        th_txt = f"[{fmt_es(th[0],2)}; {fmt_es(th[1],2)}; {fmt_es(th[2],2)}; {fmt_es(th[3],2)}]"
        ax.text(cx_fl[0], ry, f"DP-FedAvg ({elbl})", fontfamily=_sans_family(wt), fontsize=6.4, fontweight=wt, color=MOSS if r_fl["epsilon"] == "8.0" else INK, va="center")
        ax.text(cx_fl[1], ry, f"{fmt_es(r_fl['temp_year_auc'])} ± {fmt_es(r_fl['temp_year_auc_std'])}", fontfamily=_sans_family(wt), fontsize=6.3, fontweight=wt, color=MOSS if is_opt else INK, va="center")
        ax.text(cx_fl[2], ry, f"{fmt_es(r_fl['temp_aut_auc'])} ± {fmt_es(r_fl['temp_aut_auc_std'])}", fontfamily=_sans_family(wt), fontsize=6.3, fontweight=wt, color=TERRACOTTA if is_opt else SOFT, va="center")
        ax.text(cx_fl[3], ry, fmt_es(r_fl["coupled_auc"]), fontfamily=_sans_family(wt), fontsize=6.3, fontweight=wt, color=OCEAN if is_opt else SOFT, va="center")
        ax.text(cx_fl[4], ry, f"{fmt_es(r_fl['fn_rate_pct'], 1)} %", fontfamily=_sans_family("bold"), fontsize=6.3, fontweight="bold", color=CRIMSON if r_fl["fn_rate_pct"] > 23.5 else MOSS, va="center")
        ax.text(cx_fl[5], ry, fmt_es(r_fl["server_noise_sigma"], 4), fontfamily=_sans_family(), fontsize=6.2, color=MUTED, va="center")
        ax.text(cx_fl[6], ry, th_txt, fontfamily=_sans_family(), fontsize=5.8, color=SOFT, va="center")
        ry -= 0.028

    draw_card(ax, 0.068, 0.074, 0.864, 0.138, facecolor=WARM, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.text(0.086, 0.200, "Viabilidad técnica en producción: ancho de banda mínimo y compromiso óptimo", fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.086, 0.180,
        "1. Coste de red despreciable (20 bytes/ronda): al federar exclusivamente los cinco parámetros climáticos globales θ, "
        "cada dispositivo envía cinco números en coma flotante protegidos con ruido diferencial y jamás transmite su posición.\n"
        "2. Compromiso óptimo en ε entre 3,0 y 8,0: con ε = 1,0 el ruido domina una muestra de n = 91 (0,666), mientras "
        "ε = 3,0 (0,726) y ε = 8,0 (0,734) recuperan el 99 % de la ganancia sin ruido, reducen los falsos negativos del "
        "23,1 % al 20,1 % y, al combinarse con el núcleo local de 180 m, alcanzan 0,749 espacial y 18,8 % FN.",
        max_width=0.864 - 0.036, fontsize=7.3, color=SOFT, linespacing=1.26, para_gap=0.003,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 19 — SEC 14.1: BOLETÁCULO VISION v1.0 ARCHITECTURE & CURATED DATA
    # -------------------------------------------------------------------------
    ft_v04 = v04["fungitastic_transfer_learning"]
    s2_ft = ft_v04["sentinel2_transfer_learning"]
    vb = data["vision_bench"]
    vb_ds = vb["dataset"]
    vb_ms = vb["models_on_test_n586"]
    vb_fa = vb["forgetting_audit_real_n120"]
    vb_ua = vb["uncertainty_and_abstention_n586"]
    vb_sw = vb["safety_gate_sweep"]
    m_cl = vb_ms["classical_hsv_sobel_logreg"]
    m_zs = vb_ms["zero_shot_fungitastic_2829"]
    m_cp = vb_ms["cosine_prototype_1024d"]
    m_lp = vb_ms["l2_linear_probe_1024d"]
    m_1x = vb_ms["mlp_uniform_ce_1x"]
    m_ho = vb_ms["boletaculo_vision_head_only"]
    m_du = vb_ms["boletaculo_vision_dual_l2sp"]
    m_sg = vb_ms["boletaculo_vision_dual_l2sp_safety_gate"]

    fig, ax = new_page()
    draw_running_chrome(ax, 19, total_pages, "14.1 Boletáculo® Vision v1.0: datos y arquitectura")
    y = draw_section_head(
        ax, 0.916, "14.1",
        "Boletáculo® Vision v1.0: curación ibérica y arquitectura dual",
        "Superación del sesgo nórdico de FungiTastic sin GPU mediante pérdida asimétrica, L2-SP y calibración",
    )

    y = draw_context_intro(
        ax, y,
        "De piloto experimental (n = 28) a modelo especializado en micología ibérica (n = 3.950)",
        "El módulo visual responde a dos necesidades reales: ayudar al recolector en campo y blindar el escudo "
        "anticorrupción frente a fotos no compatibles. Aunque FungiTastic (ConvNeXt-Base, 90,5 M parámetros, 2.829 "
        "clases; Picek et al., 2024) destaca en especies del norte de Europa, ignora por completo el valioso "
        "Boletus aereus mediterráneo (0,0 % zero-shot) y confunde con frecuencia B. reticulatus y B. pinophilus.\n"
        "Para resolverlo sin fuga de datos, compilamos 3.950 fotografías reales de iNaturalist Research-Grade en "
        "11 clases ibéricas (4 boletus nobles comestibles, Imleria badia, 2 especies que azulean, 3 tóxicas/amargas "
        "críticas y 500 negativos duros de otros géneros), más 120 anclas independientes de 6 especies generales "
        "no Boletus. Eliminamos duplicados perceptuales mediante dHash (Hamming <= 6) y separamos por observation_id "
        "disjunto (entrenamiento n = 2.756; validación n = 608; test ciego n = 586), evitando que múltiples fotos "
        "de un mismo ejemplar crucen entre particiones.",
        accent=TERRACOTTA, fontsize=7.4, linespacing=1.25,
    )

    eq_v_h = 0.128
    if edition == "public":
        _draw_nda_formula_placeholder(
            ax, y, eq_v_h,
            "Arquitectura propietaria Boletáculo® Vision v1.0, pérdida asimétrica y Puerta de Seguridad",
            "Sistema de reconocimiento fotográfico especializado en micología ibérica con adaptación regularizada anti-olvido, "
            "penalización asimétrica severa ante falsos comestibles, calibración probabilística en validación, "
            "estimación de incertidumbre y puerta de seguridad post-hoc de veto prioritario sobre especies peligrosas.",
            border_color=OCEAN,
        )
    else:
        draw_card(ax, 0.068, y - eq_v_h, 0.864, eq_v_h, facecolor=WARM, edgecolor=OCEAN, lw=0.85, radius=0.008)
        ax.text(0.086, y - 0.010, "Formulación matemática de IberianAdapterHead, pérdida asimétrica 5x y regularización dual-l2sp",
                fontfamily=_sans_family("bold"), fontsize=6.6, fontweight="bold", color=OCEAN, va="top")
        ax.text(
            0.50, y - 0.039,
            r"$z_i = f_{\mathrm{ConvNeXt}}(x_i)\in\mathbb{R}^{1024},\quad \ell_i = W_2\,\mathrm{MC\,Drop}_{0.3}\!\left(\mathrm{GELU}(W_1\,\mathrm{LN}(z_i))\right)\in\mathbb{R}^{11},\quad "
            r"p_i = \mathrm{softmax}\!\left(\frac{\ell_i}{T}\right)$",
            fontsize=8.0, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.075,
            r"$\mathcal{L}_{\mathrm{Asym}} = \mathrm{CE}_w(\ell_i, y_i)\cdot\!\left(1 + 4.0\,\mathbb{I}[y_i\in\mathcal{D}\;\wedge\;\hat{y}_i\in\mathcal{E}]\right),\qquad "
            r"\mathcal{L}_{\mathrm{S2}} = \mathcal{L}_{\mathrm{Asym}} + \alpha\,\mathrm{KL}(p_{\mathrm{T}}\|p_{\mathrm{S}}) + \frac{\lambda}{2}\|\theta_{S3}-\theta_{S3}^{(0)}\|_2^2$",
            fontsize=7.7, color=CRIMSON, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.111,
            f"Temperatura calibrada en validación (n = 608): T = {fmt_es(m_du['learned_temperature'], 3)} · "
            f"MC Dropout T_mc = 20 pasadas · Puerta de Seguridad post-hoc: veto comestible si sum P(peligrosa) >= {fmt_es(m_sg['tau_danger'], 2)}.",
            fontfamily=_sans_family(), fontsize=6.4, color=MUTED, ha="center", va="center",
        )
    y -= (eq_v_h + 0.011)

    fig12_top = y
    fig12_bot = 0.074
    draw_card(ax, 0.068, fig12_bot, 0.864, fig12_top - fig12_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig12_top - 0.012, "Figura 12 · Arquitectura dual anti-olvido de Boletáculo® Vision v1.0 y lámina botánica ibérica real",
            fontfamily=_sans_family("bold"), fontsize=6.7, fontweight="bold", color=MOSS, va="top")

    draw_vision_architecture_diagram(fig, [0.092, 0.340, 0.816, 0.155])
    plot_iberian_boletus_field_plate(fig, [0.096, 0.130, 0.808, 0.205], data)

    draw_wrapped(
        ax, 0.086, 0.116,
        f"Figura 12. (A) Flujo dual: stem y etapas 0–2 congelados, etapa 3 con L2-SP y destilación KL sobre 2.829 clases base, "
        f"más IberianAdapterHead con pérdida 5x ante falsos comestibles. (B) Ocho ejemplares reales del conjunto verificado "
        f"(comestibles frente a peligrosas/amargas) con Recall y F1 en el test ciego n = 586.",
        max_width=0.864 - 0.036, fontsize=6.9, color=MUTED, is_sans=True, linespacing=1.22,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 20 — SEC 14.2: MULTI-MODEL BENCHMARK & SAFETY ABLATION (n = 586)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 20, total_pages, "14.2 Benchmark multi-modelo en test ciego")
    y = draw_section_head(
        ax, 0.916, "14.2",
        "Benchmark comparativo de 8 métodos y ablación de seguridad",
        "Evaluación homogénea sobre el test ciego ibérico (n = 586, 11 clases) y 178 muestras peligrosas",
    )

    y = draw_context_intro(
        ax, y,
        "De rasgos artesanales clásicos a Boletáculo® Vision v1.0: qué aporta cada componente",
        "Para aislar el valor real de cada decisión arquitectónica comparamos ocho sistemas en igualdad estricta de "
        "condiciones sobre las 586 imágenes nunca vistas del test ciego ibérico: (1) un descriptor clásico sin redes "
        "profundas (83 rasgos HSV + RGB centro/borde + gradientes Sobel con regresión logística L2), (2) FungiTastic "
        "zero-shot original, (3) prototipo coseno y (4) sonda lineal L2 sobre embeddings congelados 1024-D, (5) ablación "
        "MLP uniforme 1x (sin penalización asimétrica), (6) Vision v1.0 head-only (5x), (7) dual-l2sp (fine-tuning "
        "stage 3 en MPS) y (8) dual-l2sp acoplado con Puerta de Seguridad calibrada en validación.",
        accent=OCEAN, fontsize=7.35, linespacing=1.24,
    )

    ax.text(0.068, y, "Tabla 13 · Benchmark homogéneo de 8 modelos y ablaciones en el test ciego ibérico (n = 586; n_peligr. = 178)",
            fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=INK, va="top")
    y -= 0.013

    bench_rows = [
        ("1. Clásico HSV + RGB + Sobel (83-D)", m_cl, "N/D", "—", False, CRIMSON),
        ("2. Zero-Shot Base FungiTastic (2.829)", m_zs, "0,0 %", "—", False, MUTED),
        ("3. Prototipo coseno (ConvNeXt congel.)", m_cp, "0,0 %", "—", False, SOFT),
        ("4. Linear Probe L2 (ConvNeXt congel.)", m_lp, "0,0 %", "—", False, OCEAN),
        ("5. MLP CE uniforme 1x (ablación segur.)", m_1x, "0,0 %", fmt_es(m_1x["calibration"]["ece"], 3), False, OCHRE),
        ("6. Boletáculo® Vision v1.0 (head-only 5x)", m_ho, "0,0 %", fmt_es(m_ho["calibration"]["ece"], 3), True, MOSS),
        ("7. Boletáculo® Vision v1.0 (dual-l2sp)", m_du, f"{fmt_es(vb_fa['forgetting_delta_pct'], 1)} %*", fmt_es(m_du["calibration_after_temp"]["ece"], 3), True, TERRACOTTA),
        ("8. dual-l2sp + Puerta τ = 0,35 (val.)", m_sg, f"{fmt_es(vb_fa['forgetting_delta_pct'], 1)} %*", fmt_es(m_du["calibration_after_temp"]["ece"], 3), True, MOSS),
    ]
    row13_s = 0.023
    t13_h = 0.026 + len(bench_rows) * row13_s + 0.008
    draw_card(ax, 0.068, y - t13_h, 0.864, t13_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y - 0.022), 0.864, 0.022, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y - 0.022, y - 0.022], color=BORDER, lw=0.7)

    cx_13 = [0.076, 0.405, 0.482, 0.562, 0.648, 0.736, 0.808, 0.868]
    for xc, ht in zip(cx_13, ["Modelo / régimen evaluado", "Top-1", "Macro-F1", "B. aereus", "Rech. tóx.", "Falsos com.", "Olvido", "ECE"]):
        ax.text(xc, y - 0.011, ht, fontfamily=_sans_family("bold"), fontsize=5.6, fontweight="bold", color=MUTED, va="center")

    ry = y - 0.036
    for idx_b, (bn, bm, b_olv, b_ece, bhi, bcol) in enumerate(bench_rows):
        if idx_b > 0:
            ax.plot([0.074, 0.926], [ry + 0.0115, ry + 0.0115], color="#EFECE3", lw=0.5)
        if bhi:
            ax.add_patch(Rectangle((0.070, ry - 0.010), 0.860, 0.0205, facecolor=WARM, edgecolor="none", alpha=0.80))
        wt = "bold" if bhi else "normal"
        fe = bm["toxic_false_edible_count"]
        ax.text(cx_13[0], ry, bn, fontfamily=_sans_family(wt), fontsize=6.0, fontweight=wt, color=bcol if bhi else INK, va="center")
        ax.text(cx_13[1], ry, f"{fmt_es(bm['top1_acc_pct'], 2)} %", fontfamily=_sans_family(wt), fontsize=6.0, fontweight=wt, color=MOSS if bhi else SOFT, va="center")
        ax.text(cx_13[2], ry, f"{fmt_es(bm['macro_f1_pct'], 2)} %", fontfamily=_sans_family(wt), fontsize=6.0, fontweight=wt, color=OCEAN if bhi else SOFT, va="center")
        ax.text(cx_13[3], ry, f"{fmt_es(bm['boletus_aereus_top1_pct'], 2)} %", fontfamily=_sans_family("bold"), fontsize=6.0, fontweight="bold", color=CRIMSON if bm["boletus_aereus_top1_pct"] < 30 else TERRACOTTA, va="center")
        ax.text(cx_13[4], ry, f"{fmt_es(bm['toxic_rejection_pct'], 2)} %", fontfamily=_sans_family("bold"), fontsize=6.0, fontweight="bold", color=MOSS if fe <= 3 else (CRIMSON if fe >= 14 else SOFT), va="center")
        ax.text(cx_13[5], ry, f"{fe} / 178", fontfamily=_sans_family("bold"), fontsize=6.0, fontweight="bold", color=MOSS if fe <= 2 else (CRIMSON if fe >= 6 else SOFT), va="center")
        ax.text(cx_13[6], ry, b_olv, fontfamily=_sans_family("bold" if "36" in b_olv or b_olv == "0,0 %" else "normal"), fontsize=5.9, fontweight="bold" if "36" in b_olv or b_olv == "0,0 %" else "normal", color=CRIMSON if "36" in b_olv else (MOSS if b_olv == "0,0 %" else MUTED), va="center")
        ax.text(cx_13[7], ry, b_ece, fontfamily=_sans_family(), fontsize=5.9, color=SOFT, va="center")
        ry -= row13_s
    y -= (t13_h + 0.011)

    fig13_top = y
    fig13_bot = 0.214
    draw_card(ax, 0.068, fig13_bot, 0.864, fig13_top - fig13_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig13_top - 0.011, "Figura 13 · Comparativa visual de precisión global, rescate de Boletus aereus y seguridad alimentaria (n = 586)",
            fontfamily=_sans_family("bold"), fontsize=6.6, fontweight="bold", color=MOSS, va="top")
    plot_vision_multimodel_benchmark(fig, [0.228, 0.278, 0.360, 0.195], [0.608, 0.278, 0.296, 0.195], data)
    draw_wrapped(
        ax, 0.086, 0.242,
        "Figura 13. (A) Salto desde HSV+Sobel (26,3 %) y Zero-Shot (58,0 %; 0,0 % en B. aereus) hasta Vision v1.0 (85,2–85,3 % Top-1; "
        "89,9–91,1 % B. aereus). (B) La ablación uniforme 1x logra igual Top-1 (85,3 %) pero comete 6 falsos comestibles; la pérdida 5x "
        "y la puerta post-hoc τ = 0,35 reducen el error peligroso a 2 y 1 caso (99,44 % de rechazo).",
        max_width=0.864 - 0.036, fontsize=6.85, color=MUTED, is_sans=True, linespacing=1.20,
    )

    draw_card(ax, 0.068, 0.074, 0.864, 0.128, facecolor=WARM, edgecolor=TERRACOTTA, lw=0.85, radius=0.008)
    ax.text(0.086, 0.192, "Cuatro conclusiones clave del benchmark comparativo en n = 586",
            fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.086, 0.173,
        f"1. Imposibilidad de heurísticos clásicos: HSV+Sobel apenas alcanza {fmt_es(m_cl['top1_acc_pct'], 1)} % y permite {m_cl['toxic_false_edible_count']} falsos comestibles "
        "porque hojarasca, iluminación y cutículas pardas solapan en color bruto.\n"
        f"2. Valor de la pérdida asimétrica 5x: respecto a MLP uniforme (1x, {m_1x['toxic_false_edible_count']} FE), head-only (5x) reduce los errores críticos a la mitad "
        f"({m_ho['toxic_false_edible_count']} FE) sin sacrificar exactitud ({fmt_es(m_ho['top1_acc_pct'], 2)} % vs. {fmt_es(m_1x['top1_acc_pct'], 2)} %).\n"
        f"3. Puerta de Seguridad calibrada en validación: exigir sum P(peligrosa) >= {fmt_es(m_sg['tau_danger'], 2)} eleva el rechazo de tóxicas/amargas al {fmt_es(m_sg['toxic_rejection_pct'], 2)} % "
        f"({m_sg['toxic_false_edible_count']} falso comestible en 178 pruebas) vetando solo {m_sg['edible_predictions_vetoed']} comestibles dudosas.\n"
        "*4. Nota sobre olvido en dual-l2sp: entrenado sin anclas activas (retention = 0 en MPS), Stage 2 derivó un 36,7 % sobre anclas (Sec. 14.4), frente a 0,0 % exacto en head-only.",
        max_width=0.828, fontsize=6.75, color=SOFT, linespacing=1.20, para_gap=0.0020,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 21 — SEC 14.3: 11-CLASS BREAKDOWN & CONFUSION MATRIX (n = 586)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 21, total_pages, "14.3 Desglose por especie y matriz de confusión")
    y = draw_section_head(
        ax, 0.916, "14.3",
        "Desglose taxonómico de 11 clases y matriz de confusión",
        "Comportamiento por especie frente a Zero-Shot y análisis de confusiones morfológicas residuales",
    )

    y = draw_context_intro(
        ax, y,
        "Lectura micológica por especie: rescate de B. aereus y frontera en sec. Boletus",
        "La Tabla 14 y la Figura 14 comparan clase a clase FungiTastic Zero-Shot frente a Boletáculo® Vision v1.0 "
        "(dual-l2sp, n = 586; nótese que en ejecución Apple M1 MPS con 1 sola pasada determinista B. aereus alcanzó "
        "91,14 % y Top-1 84,47 %, mientras en inferencia MC-20 CPU obtuvo 89,87 % y 85,15 %). Todas las especies "
        "tóxicas o amargas superan el 93 % de sensibilidad (100 % en R. satanas y S. luridus), con cero falsos "
        "comestibles de R. satanas y S. luridus. En comestibles blancos, la confusión remanente se concentra "
        "exclusivamente entre B. edulis y B. reticulatus, especies hermanas que comparten himenóforo y reticulado.",
        accent=MOSS, fontsize=7.35, linespacing=1.24,
    )

    ax.text(0.068, y, "Tabla 14 · Desglose completo de las 11 clases ibéricas en test ciego (n = 586) · Antecedente v0.4 LOOCV (n = 28): 60,7 % acc.",
            fontfamily=_sans_family("bold"), fontsize=6.6, fontweight="bold", color=INK, va="top")
    y -= 0.013

    cat_es11 = {
        "edible": "Comestible", "toxic": "Tóxica", "bitter": "Amarga",
        "bluing_caution": "Azulea/prec.", "edible_lookalike": "Afín comest.", "non_boletus": "No Boletus",
    }
    row14_s = 0.0215
    t14_h = 0.024 + 11 * row14_s + 0.008
    draw_card(ax, 0.068, y - t14_h, 0.864, t14_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y - 0.021), 0.864, 0.021, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y - 0.021, y - 0.021], color=BORDER, lw=0.7)

    cx_14 = [0.076, 0.285, 0.375, 0.435, 0.520, 0.610, 0.695, 0.782, 0.855]
    for xc, ht in zip(cx_14, ["Especie (11 clases)", "Categoría", "Test n", "ZS Rec.", "ZS F1", "v1.0 Prec.", "v1.0 Rec.", "v1.0 F1", "ΔF1"]):
        ax.text(xc, y - 0.0105, ht, fontfamily=_sans_family("bold"), fontsize=5.55, fontweight="bold", color=MUTED, va="center")

    ry = y - 0.033
    for idx_c, (rz, rv) in enumerate(zip(m_zs["per_class"], m_du["per_class"])):
        if idx_c > 0:
            ax.plot([0.074, 0.926], [ry + 0.0105, ry + 0.0105], color="#EFECE3", lw=0.45)
        is_hi = rv["slug"] in ("boletus_aereus", "rubroboletus_satanas", "suillellus_luridus")
        if rv["slug"] == "boletus_aereus":
            ax.add_patch(Rectangle((0.070, ry - 0.0095), 0.860, 0.019, facecolor=WARM, edgecolor="none", alpha=0.85))
        df1 = rv["f1_pct"] - rz["f1_pct"]
        wt = "bold" if is_hi else "normal"
        dcol = CRIMSON if rv["is_dangerous"] else (MOSS if rv["category"] == "edible" else OCEAN)
        sp_disp = rv["scientific_name"].replace("Otros hongos silvestres no Boletus", "Otros no-Boletus (hard neg.)")
        ax.text(cx_14[0], ry, sp_disp, fontfamily=_serif_family(wt, "italic" if "Otros" not in sp_disp else "normal"), fontstyle="italic" if "Otros" not in sp_disp else "normal", fontweight=wt, fontsize=6.15, color=TERRACOTTA if rv["slug"] == "boletus_aereus" else INK, va="center")
        ax.text(cx_14[1], ry, cat_es11.get(rv["category"], rv["category"]), fontfamily=_sans_family("bold" if rv["is_dangerous"] else "normal"), fontsize=5.7, fontweight="bold" if rv["is_dangerous"] else "normal", color=dcol, va="center")
        ax.text(cx_14[2], ry, str(rv["support"]), fontfamily=_sans_family(), fontsize=5.8, color=MUTED, va="center")
        ax.text(cx_14[3], ry, f"{fmt_es(rz['recall_pct'], 1)}%", fontfamily=_sans_family(), fontsize=5.8, color=CRIMSON if rz["recall_pct"] == 0 else SOFT, va="center")
        ax.text(cx_14[4], ry, f"{fmt_es(rz['f1_pct'], 1)}%", fontfamily=_sans_family(), fontsize=5.8, color=CRIMSON if rz["f1_pct"] == 0 else SOFT, va="center")
        ax.text(cx_14[5], ry, f"{fmt_es(rv['precision_pct'], 1)}%", fontfamily=_sans_family(wt), fontsize=5.8, fontweight=wt, color=SOFT, va="center")
        ax.text(cx_14[6], ry, f"{fmt_es(rv['recall_pct'], 1)}%", fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold", color=MOSS if rv["recall_pct"] >= 95 else (TERRACOTTA if rv["slug"] == "boletus_aereus" else INK), va="center")
        ax.text(cx_14[7], ry, f"{fmt_es(rv['f1_pct'], 1)}%", fontfamily=_sans_family("bold"), fontsize=5.9, fontweight="bold", color=TERRACOTTA if rv["slug"] == "boletus_aereus" else INK, va="center")
        ax.text(cx_14[8], ry, f"{fmt_signed_es(df1, 1)} pp", fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold", color=MOSS if df1 >= 10 else OCEAN, va="center")
        ry -= row14_s
    y -= (t14_h + 0.012)

    fig14_top = y
    fig14_bot = 0.074
    draw_card(ax, 0.068, fig14_bot, 0.864, fig14_top - fig14_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig14_top - 0.011, "Figura 14 · Matriz de confusión 11x11 y salto en F1-score respecto a FungiTastic Zero-Shot (n = 586)",
            fontfamily=_sans_family("bold"), fontsize=6.6, fontweight="bold", color=MOSS, va="top")
    plot_vision_confusion_matrix(fig, [0.145, 0.165, 0.355, 0.228], data)
    plot_vision_perspecies_gain(fig, [0.605, 0.165, 0.305, 0.228], data)
    draw_wrapped(
        ax, 0.086, 0.112,
        "Figura 14. (A) Diagonal limpia en tóxicas/amargas (R. satanas 45/45; S. luridus 43/43; T. felleus 43/44; C. calopus 43/46) y "
        "no-Boletus (69/72); solo 2 muestras de las 178 peligrosas se predijeron como comestibles (marco discontinuo). "
        "(B) Ganancias notables en B. aereus (+85,5 pp F1), B. pinophilus (+42,0 pp) y No-Boletus (+40,5 pp).",
        max_width=0.864 - 0.036, fontsize=6.85, color=MUTED, is_sans=True, linespacing=1.20,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 22 — SEC 14.4: REAL FORGETTING AUDIT, MC DROPOUT & SENTINEL-2
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 22, total_pages, "14.4 Olvido real, incertidumbre y Sentinel-2")
    y = draw_section_head(
        ax, 0.916, "14.4",
        "Auditoría real de olvido (n = 120), MC Dropout y Sentinel-2",
        "Comprobación honesta en 6 especies ancla, calibración probabilística, abstención y límites satelitales",
    )

    y = draw_context_intro(
        ax, y,
        " Auditoría empírica de olvido catastrófico frente a métricas declarativas sin anclas",
        "Al descongelar la etapa 3 de ConvNeXt-Base en Apple M1 MPS con caché previo (donde retention = 0 anclas en "
        "memoria), el entrenamiento reportó 100 % nominal por ausencia de anclas en tiempo de cómputo. Al auditar "
        "ese checkpoint en el benchmark homogéneo contra n = 120 fotografías reales de 6 especies externas a Boletus "
        "(Amanita muscaria, Cantharellus cibarius, Macrolepiota procera, Coprinus comatus, Lactarius deliciosus y "
        "Fomitopsis pinicola), medimos un 63,33 % de coincidencia Top-1 en las 2.829 clases base (deriva Δ = 36,67 %, "
        "KL = 2,195; con pérdida completa en A. muscaria 0 % pero 100 % preservado en F. pinicola).\n"
        "Esta auditoría rigurosa demuestra una lección clave de ingeniería: Boletáculo® Vision head-only (con etapa 3 "
        "congelada) logra igual o superior precisión ibérica (85,32 % vs. 85,15 %; Macro-F1 85,44 %) garantizando "
        "0,0 % exacto de olvido en las 2.829 especies generales.",
        accent=CRIMSON, fontsize=7.25, linespacing=1.22,
    )

    fig15_top = y
    fig15_bot = 0.342
    draw_card(ax, 0.068, fig15_bot, 0.864, fig15_top - fig15_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig15_top - 0.011, "Figura 15 · Auditoría real de olvido (n = 120 anclas) y abstención selectiva por MC Dropout (n = 586)",
            fontfamily=_sans_family("bold"), fontsize=6.6, fontweight="bold", color=MOSS, va="top")

    plot_vision_forgetting_audit(fig, [0.185, 0.405, 0.300, 0.212], data)
    plot_vision_mc_abstention_real(fig, [0.562, 0.405, 0.344, 0.212], data)

    esc20 = next(r for r in vb_ua["selective_abstention_curve"] if r["escalated_pct"] == 20)
    esc40 = next(r for r in vb_ua["selective_abstention_curve"] if r["escalated_pct"] == 40)
    draw_wrapped(
        ax, 0.086, 0.370,
        f"Figura 15. (A) Retención de dual-l2sp sin anclas activas en entrenamiento frente a head-only (100,0 % exacto). "
        f"(B) Calibración e incertidumbre (T = 20 pasadas): la entropía predictiva es {fmt_es(vb_ua['entropy_error_ratio'], 2)}x mayor en errores "
        f"(AUROC {fmt_es(vb_ua['auroc_1_minus_pmax'], 3)} en 1 - p_max; {fmt_es(vb_ua['auroc_predictive_entropy'], 3)} en entropía). "
        f"Escalar el 20 % más dudoso sube Top-1 retenido a {fmt_es(esc20['acc_retained_entropy_pct'], 1)} % y al 40 % alcanza {fmt_es(esc40['acc_retained_entropy_pct'], 1)} % con 100 % rechazo.",
        max_width=0.864 - 0.036, fontsize=6.8, color=MUTED, is_sans=True, linespacing=1.19,
    )

    # Bottom S2 card cleanly integrated
    s2_top = fig15_bot - 0.011
    s2_h = s2_top - 0.074
    draw_card(ax, 0.068, 0.074, 0.864, s2_h, facecolor=WARM, edgecolor=OCEAN, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.074), 0.007, s2_h, facecolor=OCEAN, edgecolor="none"))
    ax.text(0.088, s2_top - 0.011, "Regla operativa de despliegue CV y límites del transfer learning satelital Sentinel-2 [6 × 64 × 64] (10 m)",
            fontfamily=_sans_family("bold"), fontsize=6.7, fontweight="bold", color=OCEAN, va="top")
    draw_wrapped(
        ax, 0.088, s2_top - 0.029,
        f"• Modo por defecto en producción: head-only + Puerta de Seguridad (0,0 % olvido en 2.829 especies; {fmt_es(m_ho['top1_acc_pct'], 2)} % Top-1); "
        "dual-l2sp solo se activa exigiendo destilación KL activa con el banco completo de n >= 120 anclas.\n"
        f"• Aplicabilidad de Sentinel-2 ({s2_ft['tensor_shape']}, 640 x 640 m a 10 m): {s2_ft['applicability']} Permite vigilar "
        "cada semana NDVI, estrés hídrico (NDMI) y cortas forestales o incendios no recogidos aún en MFE25.\n"
        f"• Sus tres límites estructurales: (1) {s2_ft['limits'][0]} (2) {s2_ft['limits'][1]} (3) {s2_ft['limits'][2]} "
        "Conclusión: en v1.0 actúa como capa semanal de estado del dosel, nunca en sustitución de AEMET/SAIH.",
        max_width=0.822, fontsize=6.85, color=SOFT, linespacing=1.20, para_gap=0.0022,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 23 — SEC 15: HUMAN FACTOR, CROWDING & CORRUPTION CLASSIFIER
    # -------------------------------------------------------------------------
    crowd = integ["crowding_study"]
    cclf = integ["corruption_classifier"]
    mcrowd = mdemo["crowding_experiment_morcuera"]

    fig, ax = new_page()
    draw_running_chrome(ax, 23, total_pages, "15. Factor humano y escudo anticorrupción")
    y = draw_section_head(
        ax, 0.916, "15",
        "Afluencia humana validada y clasificador probabilístico anticorrupción",
        "De P(brotación) a P(hallazgo) y blindaje frente a reportes falsos o contaminados",
    )

    y = draw_context_intro(
        ax, y,
        "Motivación: por qué la biología sola no explica la cesta ni protege el modelo",
        "Predecir con rigor dónde y cuándo fructifica el hongo (I = H × F) deja abiertas dos cuestiones críticas "
        "en la práctica real de campo. En primer lugar, la presión humana: en fines de semana otoñales, las laderas "
        "próximas a aparcamientos se vacían en horas mientras vaguadas más alejadas permanecen intactas. En segundo "
        "lugar, la integridad comunitaria: si se admiten reportes ciudadanos sin filtro, un usuario descuidado o "
        "malintencionado podría inyectar chinchetas en asfalto, cumbres heladas o fotos manipuladas. Esta sección "
        "formula y valida tanto el modelo de afluencia peatonal (Tobler, 1993) como el escudo probabilístico P(corrupción).",
        accent=CRIMSON, fontsize=7.55, linespacing=1.27,
    )

    y = draw_subhead(ax, 0.068, y, "15.1 Modelo validado de afluencia recolectora y contraste empírico en La Morcuera", color=OCEAN)
    if edition == "public":
        _draw_nda_formula_placeholder(
            ax, y, 0.058,
            "Acoplamiento entre fructificación biológica y presión recolectora humana",
            "Modula la probabilidad de hallazgo combinando accesibilidad peatonal, calendario y ocupación de accesos (ecuaciones bajo NDA).",
            border_color=BORDER,
        )
    else:
        draw_card(ax, 0.068, y - 0.058, 0.864, 0.058, facecolor=WARM, edgecolor=BORDER, lw=0.75, radius=0.008)
        ax.text(
            0.50, y - 0.020,
            r"$P(\mathrm{hallazgo}) = P(\mathrm{brotación}) \cdot \exp\!\left(-\kappa\,A_{\mathrm{hum}}(x,y,t)\right),\qquad "
            r"v_{\mathrm{Tobler}}(s) = 6\,\exp\!\left(-3.5\,|\tan s + 0.05|\right)\;\mathrm{km/h}$",
            fontsize=8.2, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.044,
            r"$A_{\mathrm{hum}} = \mathrm{clip}\!\left(0.65\,\exp(-t_{\mathrm{walk}}/45)\,\frac{\mathrm{mult}_{\mathrm{cal}}}{2.6} + 0.18\,\mathrm{DGT} + 0.17\,\mathrm{Occ}_{\mathrm{val}},\,0,\,1\right)$",
            fontsize=7.6, color=MOSS, ha="center", va="center",
        )
    y -= 0.066

    slope_a, slope_b = mcrowd[0], mcrowd[1]
    y = draw_wrapped(
        ax, 0.068, y,
        f"Auditoría de accesibilidad sobre {crowd['n_sightings']} citas GBIF frente a {crowd['n_random_forest_bg']} puntos forestales aleatorios "
        f"(ROC-AUC de accesibilidad = {fmt_es(crowd['accessibility_bias_roc_auc'], 3)}): los rodales a < 15 min a pie de aparcamiento acumulan "
        f"el {fmt_es(crowd['walk_time_bins'][0]['gbif_pct'], 1)} % de las observaciones frente al {fmt_es(crowd['walk_time_bins'][0]['random_forest_pct'], 1)} % "
        f"del bosque ({fmt_es(crowd['walk_time_bins'][0]['sampling_enrichment'], 2)}×; mediana {fmt_es(crowd['gbif_median_walk_min'], 1)} frente a "
        f"{fmt_es(crowd['bg_median_walk_min'], 1)} min). Contraste real en Puerto de la Morcuera (serie AEMET {mdemo['reference_date']}): "
        f"Ladera A a {fmt_es(slope_a['walk_min'], 1)} min del aparcamiento (potencial biológico {fmt_es(slope_a['combined_bio']*100, 1)} %) cae de "
        f"{fmt_es(slope_a['tuesday']['effective_suitability']*100, 1)} % un martes a {fmt_es(slope_a['saturday']['effective_suitability']*100, 1)} % "
        f"un sábado (−{fmt_es(slope_a['drop_saturday_vs_tuesday_pct'], 1)} %); en cambio, Ladera B a {fmt_es(slope_b['walk_min'], 1)} min "
        f"(vaguada remota, biológico {fmt_es(slope_b['combined_bio']*100, 1)} %) conserva un {fmt_es(slope_b['saturday']['effective_suitability']*100, 1)} % efectivo.",
        max_width=0.864, fontsize=7.45, color=SOFT, linespacing=1.26,
    )
    y -= 0.012

    y = draw_subhead(ax, 0.068, y, "15.2 Clasificador probabilístico anticorrupción P(corrupción) en [0, 100 %]", color=CRIMSON)
    clf_h = y - 0.074
    draw_card(ax, 0.068, 0.074, 0.864, clf_h, facecolor=CARD, edgecolor=CRIMSON, lw=0.85, radius=0.009)
    y_c = draw_wrapped(
        ax, 0.086, y - 0.012,
        "En lugar de depender de una regla rígida de sí/no, el escudo anticorrupción integra siete evidencias "
        "físicas, multimedia y conductuales en un modelo probabilístico calibrado que devuelve P(corrupción) entre 0 % y 100 %:\n"
        "• Coherencia biofísica (2 señales): comprueba si existen árbol simbionte, suelo y cota aptos (H) y si el "
        "clima AEMET de las últimas semanas permite fructificación sin helada (F). Un pin en asfalto, agua o cresta "
        "helada dispara la probabilidad por encima del 95 %.\n"
        "• Verificación multimedia (2 señales): evalúa la coherencia de GPS/fecha EXIF de la cámara y la probabilidad "
        "visual del clasificador FungiTastic CV (identificación y descarte de tóxicas). Una fotografía válida "
        "reduce de manera drástica el riesgo de corrupción.\n"
        "• Contexto comunitario (3 señales): pondera la reputación histórica del usuario o validador oficial, la "
        "divergencia frente a reportes vecinos verificados y la detección de ráfagas anómalas (spam).\n"
        "• Regla operativa en tres bandas: < 15 % -> Confiable (peso pleno); 15–45 % -> Revisión suave; "
        "> 45 % -> Cuarentena automática (peso = 0,0, sin contaminar el modelo).",
        max_width=0.864 - 0.036, fontsize=7.45, color=SOFT, linespacing=1.26, para_gap=0.004,
    )
    draw_card(ax, 0.084, 0.088, 0.832, max(y_c - 0.098, 0.056), facecolor=WARM, edgecolor=BORDER, lw=0.7, radius=0.007)
    draw_wrapped(
        ax, 0.098, max(y_c - 0.018, 0.136),
        f"Benchmark adversarial verificado (n = {cclf['n_legitimate']} citas reales GBIF frente a {cclf['n_corrupted']} trampas "
        f"de asfalto, helada y EXIF falso): ROC-AUC = {fmt_es(cclf['roc_auc'], 3)} · Brier Score = {fmt_es(cclf['brier_score'], 4)} · "
        f"Cuarentena correcta = {fmt_es(cclf['quarantine_rate_corrupted_pct'], 1)} % (falsa cuarentena en reales: "
        f"{fmt_es(cclf['false_quarantine_legitimate_pct'], 1)} %). El caso práctico de 6 chinchetas reales en La Morcuera "
        "se analiza en la Sección 16 (página siguiente).",
        max_width=0.804, fontsize=7.3, color=INK, linespacing=1.25,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 24 — SEC 16: 6-PIN MORCUERA CASE STUDY & RECOLECTOR+ AGENT
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 24, total_pages, "16. Caso práctico en La Morcuera y Recolector+")
    y = draw_section_head(
        ax, 0.916, "16",
        "Caso práctico en Puerto de la Morcuera y agente Recolector+",
        "Comportamiento real del escudo anticorrupción sobre 6 chinchetas y arquitectura de agente conectado",
    )

    y = draw_context_intro(
        ax, y,
        "Cómo leer el experimento controlado de 6 chinchetas en La Morcuera",
        "Para ilustrar de forma tangible cómo interactúan el relieve IGN MDT05, el clima AEMET, los metadatos EXIF "
        "y la visión FungiTastic, colocamos seis chinchetas controladas sobre la malla real del Valle del Lozoya y "
        "Puerto de la Morcuera (fecha de referencia AEMET: " + mdemo["reference_date"] + "): un hallazgo legítimo "
        "con foto verificada (P1), el mismo pinar sin foto (P2) y cuatro ataques realistas en aparcamiento (P3), "
        "cresta helada (P4), embalse (P5) y foto con EXIF manipulado (P6). La Figura 16 y la Tabla 15 muestran "
        "la respuesta exacta de P(corrupción) en cada escenario.",
        accent=CRIMSON, fontsize=7.45, linespacing=1.26,
    )

    fig13_top = y
    draw_card(ax, 0.068, 0.448, 0.864, fig13_top - 0.448, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig13_top - 0.012, f"Figura 16 · Experimento controlado con 6 chinchetas reales en Lozoya y La Morcuera ({mdemo['reference_date']})",
            fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=CRIMSON, va="top")
    plot_morcuera_pins_map(fig, [0.104, 0.520, 0.295, 0.188], data)
    plot_morcuera_corruption_bars(fig, [0.592, 0.520, 0.314, 0.188], data)
    draw_wrapped(
        ax, 0.086, 0.484,
        "Figura 16. Izquierda: ubicación exacta sobre IGN MDT05 de las chinchetas en pinar óptimo (1.552 m), explanada del "
        "aparcamiento (1.781 m), cuerda helada (2.129 m) y lámina de agua (920 m). Derecha: puntuación P(corrupción) con umbrales 15 % y 45 %.",
        max_width=0.864 - 0.036, fontsize=6.9, color=MUTED, is_sans=True, linespacing=1.22,
    )

    y = 0.434
    y = draw_subhead(ax, 0.068, y, "16.1 Tabla diagnóstica de las 6 chinchetas evaluadas en Puerto de la Morcuera (Tabla 15)", color=INK)
    tbl14_h = 0.214
    draw_card(ax, 0.068, y - tbl14_h, 0.864, tbl14_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y - 0.023), 0.864, 0.023, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y - 0.023, y - 0.023], color=BORDER, lw=0.65)
    t14_cols = [0.080, 0.125, 0.405, 0.548, 0.772, 0.852]
    t14_hdrs = ["Pin", "Ubicación y escenario", "H · F (cota)", "Evidencia (EXIF / CV / conf.)", "P(corrupt)", "Decisión"]
    for xc, hc in zip(t14_cols, t14_hdrs):
        ax.text(xc, y - 0.0115, hc, fontfamily=_sans_family("bold"), fontsize=6.1, fontweight="bold", color=INK, va="center")

    dec_es = {"confiable": "Confiable", "revision": "Revisión", "cuarentena": "Cuarentena"}
    ry = y - 0.039
    for idx_p, pin in enumerate(mdemo["pins"]):
        if idx_p > 0:
            ax.plot([0.080, 0.920], [ry + 0.015, ry + 0.015], color="#EFECE3", lw=0.5)
        dcol = MOSS if pin["decision"] == "confiable" else (OCHRE if pin["decision"] == "revision" else CRIMSON)
        cv_txt = f"CV {int(round(pin['cv_species_prob']*100))} %" if pin["cv_species_prob"] is not None else "Sin CV"
        exif_txt = "EXIF OK" if pin["exif_inconsistency"] == 0.0 else ("Sin EXIF" if pin["exif_inconsistency"] <= 0.5 else "EXIF falso")
        ev_str = f"{exif_txt} · {cv_txt} · conf. {fmt_es(pin['user_trust'], 2)}"
        hf_str = f"{fmt_es(pin['static_habitat'], 2)} · {fmt_es(pin['dynamic_fruiting_eval'], 2)} ({int(pin['elev_m'])} m)"
        loc_title = pin["short_label"].split(" · ", 1)[1]
        ax.text(t14_cols[0], ry, pin["id"], fontfamily=_sans_family("bold"), fontsize=6.5, fontweight="bold", color=dcol, va="center")
        ax.text(t14_cols[1], ry, loc_title, fontfamily=_sans_family("bold"), fontsize=6.3, fontweight="bold", color=INK, va="center")
        ax.text(t14_cols[2], ry, hf_str, fontfamily=_sans_family(), fontsize=6.15, color=SOFT, va="center")
        ax.text(t14_cols[3], ry, ev_str, fontfamily=_sans_family(), fontsize=6.05, color=SOFT, va="center")
        ax.text(t14_cols[4], ry, f"{fmt_es(pin['corruption_prob_pct'], 1)} %", fontfamily=_sans_family("bold"), fontsize=6.5, fontweight="bold", color=dcol, va="center")
        ax.text(t14_cols[5], ry, dec_es.get(pin["decision"], pin["decision"]), fontfamily=_sans_family("bold"), fontsize=6.1, fontweight="bold", color=dcol, va="center")
        ry -= 0.0305
    y -= (tbl14_h + 0.011)

    y = draw_subhead(ax, 0.068, y, "16.2 Recolector+: del mapa estático al agente de campo conectado", color=TERRACOTTA)
    rec_h = y - 0.072
    draw_card(ax, 0.068, 0.072, 0.864, rec_h, facecolor=WARM, edgecolor=TERRACOTTA, lw=0.85, radius=0.008)
    draw_wrapped(
        ax, 0.086, y - 0.010,
        "A diferencia de un asistente conversacional genérico sin acceso a cartografía, Recolector+ es el agente "
        "nativo de Boletaria Studio sobre Boletáculo®, nuestro motor basado en IA, conectado por herramientas "
        "(tool-calling) a toda la pila verificada: lee la altitud, pendiente, TWI y árbol huésped exactos bajo tu GPS, "
        "consulta AEMET y el choque térmico de los últimos 25 días, comprueba si el punto cae en Parque Nacional o "
        "Monte de Utilidad Pública regulado (enlazando al permiso del coto), estima la afluencia humana para sugerir "
        "alternativas tranquilas e invoca FungiTastic CV al fotografiar una seta para descartar tóxicas.",
        max_width=0.864 - 0.036, fontsize=7.35, color=INK, linespacing=1.25,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 25 — SEC 17.1: UNCERTAINTY QUANTIFICATION & ACTIVE LEARNING I
    # -------------------------------------------------------------------------
    a1 = v05["study_a_uncertainty_and_active_learning"]["a1_architectural_viability_and_uncertainty_decomposition"]
    mcd_bio = a1["mc_dropout_biophysical_viability"]
    comp_a = a1["component_a_epistemic_parametric"]
    comp_b = a1["component_b_spatial_bayesian_local"]
    comp_c = a1["component_c_aleatoric_climate_ensemble"]
    comp_d = a1["component_d_cv_mc_dropout_fungitastic"]
    tvd = a1["total_variance_decomposition_S"]

    fig, ax = new_page()
    draw_running_chrome(ax, 25, total_pages, "17.1 Incertidumbre y aprendizaje activo I (I+D)")
    y = draw_section_head(
        ax, 0.916, "17.1",
        "Cuantificación de incertidumbre y aprendizaje activo en Boletáculo®",
        "Hoja de ruta de investigación (posible funcionalidad futura): viabilidad de MC Dropout y descomposición",
    )

    y = draw_context_intro(
        ax, y,
        "Qué es el aprendizaje activo (Active Learning), qué es MC Dropout y si es viable en Boletáculo®",
        "En micología de campo, cada observación verificada con GPS exacto y confirmación taxonómica es costosa "
        "en tiempo y desplazamiento. El aprendizaje activo (Active Learning; Settles, 2009) busca seleccionar qué "
        "pocos puntos del territorio conviene muestrear primero para reducir al máximo la incertidumbre del modelo. "
        "En redes neuronales profundas suele emplearse Monte Carlo Dropout (Gal & Ghahramani, 2016) —mantener "
        "activo el apagado aleatorio de neuronas durante la inferencia— para estimar dicha incertidumbre.\n"
        "Evaluamos con rigor si esta técnica es viable como posible funcionalidad futura en Boletáculo®, nuestro "
        "motor basado en IA. La respuesta técnica es honesta y bimodular: aplicar MC Dropout literal al núcleo "
        "biofísico determinista (S = H × F) es matemáticamente inválido, pues colapsa a cero el "
        f"{fmt_es(mcd_bio['naive_factor_dropout_p03_T50']['zero_collapse_fraction_pct'], 1)} % de pasadas y dispara "
        f"los falsos negativos del {fmt_es(mcd_bio['biophysical_core_deterministic_baseline']['fn_rate_pct'], 1)} % "
        f"al {fmt_es(mcd_bio['naive_factor_dropout_p03_T50']['fn_rate_pct'], 1)} % (temp. anual "
        f"{fmt_es(mcd_bio['biophysical_core_deterministic_baseline']['temp_year_auc'], 3)} -> "
        f"{fmt_es(mcd_bio['naive_factor_dropout_p03_T50']['temp_year_auc'], 3)}; acoplado "
        f"{fmt_es(mcd_bio['biophysical_core_deterministic_baseline']['coupled_auc'], 3)} -> "
        f"{fmt_es(mcd_bio['naive_factor_dropout_p03_T50']['coupled_auc'], 3)}). Sin embargo, Boletáculo® sí "
        "permite cuantificar la incertidumbre con rigor acoplando cuatro fuentes específicas, incluyendo MC "
        "Dropout real (T = 50, p = 0,3) en la cabeza neuronal visual de FungiTastic.",
        accent=OCEAN, fontsize=7.35, linespacing=1.25,
    )

    eq_u_h = 0.132
    if edition == "public":
        _draw_nda_formula_placeholder(
            ax, y, eq_u_h,
            "Cuantificación de incertidumbre acoplada y abstención selectiva visual",
            "Boletáculo® separa la incertidumbre espacial del hábitat, la epistémica del clima y la aleatoriedad "
            "meteorológica, acoplándola con métricas probabilísticas de entropía y desacuerdo visual para priorizar "
            "citas informativas (Active Learning) y abstenerse en fotografías ambiguas.",
            border_color=OCEAN,
        )
    else:
        draw_card(ax, 0.068, y - eq_u_h, 0.864, eq_u_h, facecolor=WARM, edgecolor=OCEAN, lw=0.85, radius=0.008)
        ax.text(0.086, y - 0.010, "Descomposición acoplada de incertidumbre en S = H × F y MC Dropout visual (FungiTastic)",
                fontfamily=_sans_family("bold"), fontsize=6.7, fontweight="bold", color=OCEAN, va="top")
        ax.text(
            0.50, y - 0.041,
            r"$\mathrm{Var}(S) \approx \hat{F}^2\,\sigma^2_{\mathrm{esp,Bayes}}(H) + \hat{H}^2\!\left[\sigma^2_{\mathrm{epist,boot}}(F) + \sigma^2_{\mathrm{aleat,clima}}(F)\right],\qquad "
            r"\sigma_{\mathrm{esp,Bayes}}(H) = \sqrt{\frac{\alpha\beta}{(\alpha+\beta)^2(\alpha+\beta+1)}}$",
            fontsize=8.0, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.081,
            r"$\mathbb{H}[\bar{p}(y\mid x)] = -\sum_c \bar{p}_c\ln\bar{p}_c,\qquad "
            r"\mathrm{BALD}(x) = \mathbb{H}[\bar{p}(y\mid x)] - \frac{1}{T}\sum_{t=1}^{T}\mathbb{H}[p^{(t)}(y\mid x)],\quad T=50,\;p=0.3$",
            fontsize=8.0, color=TERRACOTTA, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.114,
            f"Cabeza visual ConvNeXt-Base 1024-D -> Dropout(0,3)->128->ReLU->Dropout(0,3)->7 · Latencia CPU (50 pasadas): "
            f"{fmt_es(comp_d['timing']['mc50_head_inference_per_image_ms'], 3)} ms/foto · LOOCV n = 28.",
            fontfamily=_sans_family(), fontsize=6.5, color=MUTED, ha="center", va="center",
        )
    y -= (eq_u_h + 0.011)

    fig14_top = y
    fig14_bot = 0.214
    draw_card(ax, 0.068, fig14_bot, 0.864, fig14_top - fig14_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig14_top - 0.012, "Figura 17 · Descomposición de varianza (S = H × F) y abstención selectiva por MC Dropout en FungiTastic",
            fontfamily=_sans_family("bold"), fontsize=6.7, fontweight="bold", color=MOSS, va="top")

    plot_uncertainty_variance_decomp(fig, [0.168, 0.296, 0.318, 0.194], data)
    plot_cv_mc_dropout_abstention(fig, [0.562, 0.296, 0.344, 0.194], data)

    draw_wrapped(
        ax, 0.086, 0.252,
        f"Figura 17. (A) Al sustituir ECMWF/ERA5 por WeatherNext 3 (reducción de −{fmt_es(comp_c['aleatoric_sigma_reduction_wn3_vs_ecmwf_pct'], 1)} % en σ y "
        f"−{fmt_es(comp_c['aleatoric_variance_reduction_wn3_vs_ecmwf_pct'], 1)} % en varianza climática), el {fmt_es(tvd['unvisited_pixel_weathernext3']['share_spatial_bayes_pct'], 1)} % "
        "de la varianza en monte virgen pasa a ser espacial, justificando el Active Learning. (B) MC Dropout real en FungiTastic eleva la precisión retenida "
        "del 53,6 % al 66,7 % (25 % escalado) y 85,7 % (50 % escalado) manteniendo el 100 % de rechazo de especies tóxicas.",
        max_width=0.864 - 0.036, fontsize=6.9, color=MUTED, is_sans=True, linespacing=1.22,
    )

    draw_card(ax, 0.068, 0.074, 0.864, 0.128, facecolor=WARM, edgecolor=MOSS, lw=0.85, radius=0.008)
    ax.text(0.086, 0.192, "Las cuatro fuentes verificadas de incertidumbre en Boletáculo® (Estudio A1)", fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=MOSS, va="top")
    draw_wrapped(
        ax, 0.086, 0.174,
        f"• (a) Epistémica paramétrica (B = 40 bootstrap + 16 LOYO): ventana 8–22 d en 16/16 LOYO (27/40 bootstrap); σ_epist(F) = {fmt_es(comp_a['predictive_epistemic_uncertainty_oob']['sigma_epist_F_pos_mean'], 4)}, "
        f"σ_epist(S) = {fmt_es(comp_a['predictive_epistemic_uncertainty_oob']['sigma_epist_S_pos_mean'], 4)} (P90 {fmt_es(comp_a['predictive_epistemic_uncertainty_oob']['sigma_epist_S_pos_p90'], 4)}).\n"
        f"• (b) Espacial bayesiana local (Beta-Binomial κ_0 = 4,0, kernel 350 m + nicho): σ_H cae de {fmt_es(comp_b['by_local_pin_density'][0]['sigma_spatial_H_mean'], 4)} en terreno virgen a "
        f"{fmt_es(comp_b['by_local_pin_density'][2]['sigma_spatial_H_repeated_Neff_ge_1'], 4)} (−{fmt_es(comp_b['sigma_reduction_unvisited_to_repeated_pct'], 1)} %) en píxeles con visitas repetidas (N_eff ≥ 1).\n"
        f"• (c) Aleatórica climática (M = 30 miembros): σ_aleat(S) baja de {fmt_es(comp_c['regimes']['ecmwf_era5_9_18km_orographic']['sigma_aleatoric_S_pos_mean'], 4)} (ECMWF) a "
        f"{fmt_es(comp_c['regimes']['weathernext3_5km_station_heads']['sigma_aleatoric_S_pos_mean'], 4)} (WeatherNext 3); en píxel visitado + WN3, σ_total = {fmt_es(tvd['visited_pixel_Neff_ge_1_weathernext3']['sigma_total_S'], 4)} (−37,3 %).\n"
        f"• (d) MC Dropout real en FungiTastic CV: entropía {fmt_es(comp_d['uncertainty_hits_vs_errors']['predictive_entropy_error_ratio'], 2)}× mayor y BALD {fmt_es(comp_d['uncertainty_hits_vs_errors']['bald_error_ratio'], 2)}× mayor en errores "
        f"(AUROC {fmt_es(comp_d['uncertainty_hits_vs_errors']['error_detection_auroc_predictive_entropy'], 3)} en entropía y {fmt_es(comp_d['uncertainty_hits_vs_errors']['error_detection_auroc_1_minus_maxprob'], 3)} en 1 − p_max).",
        max_width=0.828, fontsize=6.95, color=SOFT, linespacing=1.22, para_gap=0.0022,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 26 — SEC 17.2: ACTIVE LEARNING SIMULATION & FIELD LIMITATIONS
    # -------------------------------------------------------------------------
    a2 = v05["study_a_uncertainty_and_active_learning"]["a2_active_learning_simulation"]
    al_lc = a2["learning_curves"]
    al_eff = a2["sample_efficiency"]
    al_cal = a2["uncertainty_calibration_at_n42"]
    al_lim = a2["honest_field_limitations"]

    fig, ax = new_page()
    draw_running_chrome(ax, 26, total_pages, "17.2 Aprendizaje activo: simulación y límites (I+D)")
    y = draw_section_head(
        ax, 0.916, "17.2",
        "Aprendizaje activo en Boletáculo®: simulación empírica y límites",
        "Experimento controlado sobre 91 citas reales (30 semillas, n = 12..64) y protocolo con validadores",
    )

    y = draw_context_intro(
        ax, y,
        "Diseño de la simulación de Active Learning y por qué falla la incertidumbre pura (QBC)",
        "Sobre las 91 citas GBIF reales ejecutamos 30 particiones disjuntas (25 citas de prueba fijas y 66 en el "
        "pool candidato, comité de M = 15 miembros, presupuestos n en {12, 20, 30, 42, 54, 64}) comparando tres "
        "políticas: muestreo aleatorio (Random), desacuerdo puro por comité (QBC) y una política híbrida que "
        "multiplica incertidumbre predictiva por diversidad espacial y de nicho ecológico.\n"
        "Como muestra la Figura 18 y la Tabla 16, QBC puro acelera al principio pero se sobre-concentra en unas "
        "pocas laderas dudosas (eficiencia −32,0 % en n = 42), mientras el criterio híbrido supera a Random en "
        "todos los presupuestos y ahorra entre el 16,7 % y el 33,3 % de salidas etiquetadas.",
        accent=MOSS, fontsize=7.4, linespacing=1.25,
    )

    fig15_top = y
    fig15_bot = 0.448
    draw_card(ax, 0.068, fig15_bot, 0.864, fig15_top - fig15_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig15_top - 0.012, "Figura 18 · Curva de aprendizaje activo (30 semillas, n = 12..64) y calibración por cuartiles de σ",
            fontfamily=_sans_family("bold"), fontsize=6.7, fontweight="bold", color=MOSS, va="top")

    plot_active_learning_curves(fig, [0.134, 0.518, 0.354, 0.172], data, metric="spatial", title="A. AUC espacial: Híbrido vs. QBC vs. Azar", use_math=True)
    plot_uncertainty_calibration_quartiles(fig, [0.562, 0.518, 0.344, 0.172], data)

    draw_wrapped(
        ax, 0.086, 0.478,
        "Figura 18. (A) Híbrido Incertidumbre × Diversidad domina a Random en cada presupuesto: iguala el AUC espacial de n = 42 "
        "con solo 28,0 citas (−33,3 %) y el de n = 54 con 37,3 (−30,9 %). (B) En 1.500 evaluaciones OOS (n = 42), el error crece "
        "monotónicamente de Q1 (28,5 %) a Q4 (42,4 %; Spearman ρ = +0,152, p = 2,98×10^-9).",
        max_width=0.864 - 0.036, fontsize=6.9, color=MUTED, is_sans=True, linespacing=1.22,
    )

    y = 0.436
    ax.text(0.068, y, "Tabla 16 · Resultados de la simulación de Active Learning (91 citas reales, 30 semillas, test = 25)",
            fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=INK, va="top")
    y -= 0.014

    tbl15_h = 0.214
    draw_card(ax, 0.068, y - tbl15_h, 0.864, tbl15_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y - 0.023), 0.864, 0.023, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y - 0.023, y - 0.023], color=BORDER, lw=0.7)

    cx_al = [0.078, 0.134, 0.228, 0.322, 0.416, 0.510, 0.604, 0.698, 0.788]
    hdr_al = ["n", "Rnd acop.", "QBC acop.", "Híb. acop.", "Rnd esp.", "Híb. esp.", "Brier Híb.", "FN Híb.", "Ahorro (ac./esp.)"]
    for xc, ht in zip(cx_al, hdr_al):
        ax.text(xc, y - 0.0115, ht, fontfamily=_sans_family("bold"), fontsize=5.55, fontweight="bold", color=MUTED, va="center")

    sav_map = {
        42: f"+{fmt_es(al_eff['match_random_at_n42']['hybrid_uncertainty_diversity']['labels_saved_coupled_auc_pct'], 1)} / +{fmt_es(al_eff['match_random_at_n42']['hybrid_uncertainty_diversity']['labels_saved_spatial_auc_pct'], 1)} %",
        54: f"+{fmt_es(al_eff['match_random_at_n54']['hybrid_uncertainty_diversity']['labels_saved_coupled_auc_pct'], 1)} / +{fmt_es(al_eff['match_random_at_n54']['hybrid_uncertainty_diversity']['labels_saved_spatial_auc_pct'], 1)} %",
    }
    ry = y - 0.039
    for idx_r in range(len(al_lc["random"])):
        if idx_r > 0:
            ax.plot([0.076, 0.924], [ry + 0.013, ry + 0.013], color="#EFECE3", lw=0.5)
        rr = al_lc["random"][idx_r]
        rq = al_lc["uncertainty_qbc"][idx_r]
        rh = al_lc["hybrid_uncertainty_diversity"][idx_r]
        n_l = rr["n_labels"]
        is_hi = n_l in (42, 54, 64)
        if is_hi:
            ax.add_patch(Rectangle((0.070, ry - 0.011), 0.860, 0.023, facecolor=WARM, edgecolor="none", alpha=0.68))
        wt = "bold" if is_hi else "normal"
        ax.text(cx_al[0], ry, str(n_l), fontfamily=_sans_family("bold"), fontsize=6.3, fontweight="bold", color=INK, va="center")
        ax.text(cx_al[1], ry, fmt_es(rr["coupled_roc_auc"], 4), fontfamily=_sans_family(), fontsize=6.2, color=MUTED, va="center")
        ax.text(cx_al[2], ry, fmt_es(rq["coupled_roc_auc"], 4), fontfamily=_sans_family(), fontsize=6.2, color=CRIMSON if rq["coupled_roc_auc"] < rr["coupled_roc_auc"] else SOFT, va="center")
        ax.text(cx_al[3], ry, fmt_es(rh["coupled_roc_auc"], 4), fontfamily=_sans_family("bold"), fontsize=6.2, fontweight="bold", color=MOSS, va="center")
        ax.text(cx_al[4], ry, fmt_es(rr["spatial_roc_auc"], 4), fontfamily=_sans_family(), fontsize=6.2, color=MUTED, va="center")
        ax.text(cx_al[5], ry, fmt_es(rh["spatial_roc_auc"], 4), fontfamily=_sans_family("bold"), fontsize=6.2, fontweight="bold", color=OCEAN, va="center")
        ax.text(cx_al[6], ry, fmt_es(rh["balanced_brier_score"], 4), fontfamily=_sans_family(wt), fontsize=6.1, fontweight=wt, color=SOFT, va="center")
        ax.text(cx_al[7], ry, f"{fmt_es(rh['fn_rate_pct'], 1)} %", fontfamily=_sans_family("bold"), fontsize=6.1, fontweight="bold", color=TERRACOTTA if n_l == 64 else SOFT, va="center")
        ax.text(cx_al[8], ry, sav_map.get(n_l, "Mejor Brier" if n_l == 64 else ("Inicio" if n_l == 12 else "Gana Rnd")), fontfamily=_sans_family("bold" if n_l in sav_map else "normal"), fontsize=5.8, fontweight="bold" if n_l in sav_map else "normal", color=MOSS if n_l in sav_map else MUTED, va="center")
        ry -= 0.0258

    ax.text(0.080, y - tbl15_h + 0.012,
            "Nota honesta: QBC puro pierde eficiencia (−32,0 % en n = 42 y −9,3 % en n = 54) por sobre-concentración; en Brier puro el híbrido supera a Random al final (0,2492 vs. 0,2502 en n = 64).",
            fontfamily=_sans_family(), fontsize=5.65, color=MUTED, va="center")

    lim_top = y - tbl15_h - 0.011
    draw_card(ax, 0.068, 0.074, 0.864, lim_top - 0.074, facecolor=WARM, edgecolor=CRIMSON, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.074), 0.007, lim_top - 0.074, facecolor=CRIMSON, edgecolor="none"))
    ax.text(0.088, lim_top - 0.010, "Limitaciones reales de campo y mitigación operativa (por qué exige validadores acreditados)",
            fontfamily=_sans_family("bold"), fontsize=6.85, fontweight="bold", color=CRIMSON, va="top")
    acc_b = al_lim["accessibility_bias_real_91_gbif"]
    draw_wrapped(
        ax, 0.088, lim_top - 0.027,
        f"1. Sesgo de accesibilidad: las 91 citas reales muestran mediana de {fmt_es(acc_b['median_walk_time_from_parking_min'], 1)} min "
        f"({fmt_es(acc_b['median_distance_from_parking_km'], 2)} km) frente a {fmt_es(acc_b['ref_bg_median_walk_min'], 1)} min en bosque aleatorio "
        f"(enriquecimiento {fmt_es(acc_b['ref_enrichment_within_15min_x'], 2)}× en < 15 min y {fmt_es(acc_b['ref_enrichment_within_30min_x'], 1)}× en < 30 min; "
        f"AUC {fmt_es(acc_b['ref_accessibility_bias_roc_auc'], 3)}). Enviar usuarios comunes a laderas remotas (> 90 min) tendría baja adherencia.\n"
        "2. Detección imperfecta (p_det < 1): en micología, no encontrar carpóforos no demuestra ausencia real (efecto crowding, hojarasca o retraso de brotación).\n"
        "3. Borde cartográfico (AUROC tabular = 0,574 frente a 0,856 en CV): citas en pista junto a MFE25 generan FN no anticipables por σ tabular. "
        "Por ello, el Active Learning futuro de Boletáculo® se diseñará solo para validadores acreditados con transectos de ausencia controlada.",
        max_width=0.822, fontsize=6.9, color=SOFT, linespacing=1.22, para_gap=0.0025,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 27 — SEC 18.1: SYNTHETIC DATA FROM HUMAN MEMORIES I
    # -------------------------------------------------------------------------
    sb = v05["study_b_memory_recall_synthetic_data"]
    sb_prot = sb["protocol"]
    sb_base = sb["verified_only_baseline_n25"]
    sb_orac = sb["oracle_gps_upper_bound_n66"]
    sb_thr = sb["threshold_analysis"]

    fig, ax = new_page()
    draw_running_chrome(ax, 27, total_pages, "18.1 Datos «sintéticos» de recuerdos humanos I (I+D)")
    y = draw_section_head(
        ax, 0.916, "18.1",
        "Datos «sintéticos» a partir de recuerdos humanos en Boletáculo®",
        "Hoja de ruta de investigación (memoria asistida futura): atractivo, riesgos y reglas de desacoplo",
    )

    y = draw_context_intro(
        ax, y,
        "Qué son los datos «sintéticos» a partir de recuerdos humanos y qué riesgos científicos encierran",
        "Muchos recolectores experimentados guardan en su memoria décadas de salidas («hace unos años cogí boletus "
        "en aquella ladera de pinar hacia mediados de octubre»), pero nunca registraron la coordenada GPS exacta ni "
        "el día concreto. Convertir esos recuerdos en registros «sintéticos» para acelerar el aprendizaje en comarcas "
        "con pocos datos resulta muy atractivo, pero encierra tres riesgos severos si se inyectan sin control:\n"
        "(1) error espacial de ubicación σ_xy (de 150 m a 3 km), (2) error temporal |Δt| (de ±7 a ±60 días), que asocia "
        "una fructificación real con lluvias o sequías que nunca ocurrieron ese día, y (3) ruido humano o recuerdos "
        "confundidos (15–30 %). Para fijar límites cuantitativos exactos antes de diseñar ninguna herramienta futura en "
        "Boletaria Studio, simulamos una rejilla completa de 75 escenarios × 25 semillas (5 σ_xy × 5 |Δt| × 3 niveles "
        "de ruido; 25 citas verificadas + 41 recuerdos frente a 25 citas de prueba reales) bajo tres regímenes.",
        accent=TERRACOTTA, fontsize=7.4, linespacing=1.26,
    )

    eq_m_h = 0.126
    if edition == "public":
        _draw_nda_formula_placeholder(
            ax, y, eq_m_h,
            "Regímenes de integración controlada de recuerdos humanos (evaluación en 75 escenarios)",
            "Se comparan tres estrategias: (i) inyección ingenua sin filtro, (ii) desacoplamiento espacial y temporal "
            "que impide contaminar la rama climática cuando la fecha es aproximada, y (iii) filtrado automático de "
            "credibilidad con cuarentena preventiva ante incoherencias ecológicas o metadatos anómalos.",
            border_color=TERRACOTTA,
        )
    else:
        draw_card(ax, 0.068, y - eq_m_h, 0.864, eq_m_h, facecolor=WARM, edgecolor=TERRACOTTA, lw=0.85, radius=0.008)
        ax.text(0.086, y - 0.010, "Formulación de los tres regímenes evaluados sobre la rejilla de 75 escenarios",
                fontfamily=_sans_family("bold"), fontsize=6.7, fontweight="bold", color=TERRACOTTA, va="top")
        ax.text(
            0.50, y - 0.041,
            r"$\mathbf{(i)\;Ingenuo:}\;w_{\mathrm{esp}}=w_{\mathrm{temp}}=1.0\qquad "
            r"\mathbf{(ii)\;Desacoplado:}\;w_{\mathrm{temp}}=0\;\;\mathrm{si}\;\;|\Delta t|>15\;\mathrm{d}$",
            fontsize=8.3, color=INK, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.079,
            r"$\sigma_{\mathrm{eff}} = \sqrt{350^2 + \sigma_{xy}^2}\;\;(\mathrm{solo\;actualiza\;}H\;\mathrm{si}\;\sigma_{xy}\leq 500\;\mathrm{m}),\qquad "
            r"\mathbf{(iii)\;Credibilidad:}\;w_i \leftarrow w_i\cdot\mathbb{I}\!\left(P_{\mathrm{corrupt}}(i)<0.45\right)$",
            fontsize=8.0, color=MOSS, ha="center", va="center",
        )
        ax.text(
            0.50, y - 0.110,
            f"Referencias (25 semillas): solo 25 verificadas (ST = {fmt_es(sb_base['spatiotemporal_auc'], 4)}; Ty = {fmt_es(sb_base['temp_year_auc'], 4)}; FPR = {fmt_es(sb_base['fpr_ctrl_pct'], 1)} %) "
            f"vs. oráculo GPS n = 66 (ST = {fmt_es(sb_orac['spatiotemporal_auc'], 4)}; Sp = {fmt_es(sb_orac['spatial_auc'], 4)}).",
            fontfamily=_sans_family(), fontsize=6.4, color=MUTED, ha="center", va="center",
        )
    y -= (eq_m_h + 0.011)

    fig16_top = y
    fig16_bot = 0.214
    draw_card(ax, 0.068, fig16_bot, 0.864, fig16_top - fig16_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig16_top - 0.012, "Figura 19 · Mapa de degradación en inyección ingenua y protección temporal de los regímenes desacoplados",
            fontfamily=_sans_family("bold"), fontsize=6.7, fontweight="bold", color=MOSS, va="top")

    plot_memory_naive_heatmap(fig, [0.128, 0.296, 0.352, 0.205], data)
    plot_memory_regimes_temporal(fig, [0.562, 0.296, 0.344, 0.205], data, metric="temp_year_auc", title="B. AUC temporal anual según |Δt| (σ_xy = 150 m)", use_math=True)

    draw_wrapped(
        ax, 0.086, 0.252,
        "Figura 19. (A) Inyectar recuerdos ingenuamente (w = 1,0, ruido 0 %): cada celda muestra ΔST (arriba) y ΔFPR control en pp (abajo); "
        "a partir de ±30 d el daño es catastrófico. (B) En σ_xy = 150 m, el régimen ingenuo desploma el AUC temporal a ±60 d (0,6875; y hasta 0,6635 en 3 km), "
        "mientras los regímenes desacoplados cortan en ±15 d y mantienen ΔTy = 0,0000 en todo el rango.",
        max_width=0.864 - 0.036, fontsize=6.9, color=MUTED, is_sans=True, linespacing=1.22,
    )

    draw_card(ax, 0.068, 0.074, 0.864, 0.128, facecolor=WARM, edgecolor=CRIMSON, lw=0.85, radius=0.008)
    ax.text(0.086, 0.191, "Umbrales empíricos de ruptura frente a blindaje completo (75 escenarios × 25 semillas)",
            fontfamily=_sans_family("bold"), fontsize=6.85, fontweight="bold", color=CRIMSON, va="top")
    draw_wrapped(
        ax, 0.086, 0.172,
        f"• Inyección ingenua (w = 1,0): degrada {sb_thr['n_scenarios_naive_degraded']} / 75 escenarios (65,3 %). En |Δt| = ±30 d dispara FPR_ctrl "
        "+17,8 a +20,4 pp (hasta 72,0 %); en ±60 d colapsa temp_year_AUC de 0,7911 a 0,6635 (−0,1276, worst case 3 km) con FPR_ctrl -> 85,6 %.\n"
        "• Error espacial σ_xy ≥ 1.500 m: la ganancia espacial colapsa cerca de cero (+0,0017 a +0,0002 con ruido) desplazando el hábitat hacia rodales impropios.\n"
        f"• Regímenes (ii) desacoplado y (iii) credibilidad + desacoplado: {sb_thr['n_scenarios_decoupled_degraded']} / 75 escenarios degradados (0,0 %). "
        "En (150 m, ±7 d) recuperan ~79 % de la brecha al oráculo GPS (ΔST = +0,0089; ΔSp = +0,0121) y permiten aprovechar recuerdos de fecha muy vaga (±60 d) "
        "para mejorar H espacial (ΔSp = +0,0097 a +0,0121) con ΔTy = 0,0000 exacto.",
        max_width=0.828, fontsize=7.0, color=SOFT, linespacing=1.22, para_gap=0.0025,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 28 — SEC 18.2: 75-SCENARIO TABLE & BOLETARIA STUDIO DESIGN
    # -------------------------------------------------------------------------
    by_sb = {(s["sigma_xy_m"], s["delta_t_days"], s["noise_rate_pct"]): s for s in sb["full_grid_75_scenarios"]}

    fig, ax = new_page()
    draw_running_chrome(ax, 28, total_pages, "18.2 Recuerdos humanos II: tabla y diseño Studio (I+D)")
    y = draw_section_head(
        ax, 0.916, "18.2",
        "Resultados en 75 escenarios y herramienta futura en Boletaria Studio",
        "Comparativa cuantitativa de los tres regímenes y diseño de memoria asistida con bandas de duda",
    )

    y = draw_context_intro(
        ax, y,
        "Cómo leer la Tabla 17 y el blindaje frente a contaminación por recuerdos falsos",
        "La Tabla 17 sintetiza ocho escenarios clave de la rejilla de 75 combinaciones contrastados contra las "
        "referencias de base (25 citas verificadas) y oráculo GPS (n = 66). La Figura 20 demuestra dos propiedades "
        "decisivas para producción futura: el corte en ±15 d frena en seco la explosión de falsas alarmas (panel A) "
        "y el filtro de credibilidad sin conocimiento oráculo pone en cuarentena el 44–56 % de recuerdos corruptos, "
        "manteniendo ΔFPR_ctrl ≤ 0 pp incluso con un 30 % de recuerdos falsos (panel B).",
        accent=MOSS, fontsize=7.3, linespacing=1.24,
    )

    ax.text(0.068, y, "Tabla 17 · Impacto de recuerdos humanos en escenarios representativos (75 escenarios × 25 semillas)",
            fontfamily=_sans_family("bold"), fontsize=6.8, fontweight="bold", color=INK, va="top")
    y -= 0.013

    tbl16_rows = [
        ("150 m · ±7 d · 0 % ruido", (150, 7, 0), True),
        ("150 m · ±7 d · 15 % ruido", (150, 7, 15), False),
        ("150 m · ±7 d · 30 % ruido", (150, 7, 30), False),
        ("150 m · ±30 d · 0 % ruido", (150, 30, 0), False),
        ("150 m · ±60 d · 0 % ruido", (150, 60, 0), True),
        ("500 m · ±15 d · 0 % ruido", (500, 15, 0), False),
        ("500 m · ±30 d · 30 % ruido", (500, 30, 30), False),
        ("3.000 m · ±60 d · 0 % ruido", (3000, 60, 0), False),
    ]
    row16_step = 0.0235
    tbl16_h = 0.024 + (len(tbl16_rows) + 1) * row16_step + 0.010
    draw_card(ax, 0.068, y - tbl16_h, 0.864, tbl16_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y - 0.022), 0.864, 0.022, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y - 0.022, y - 0.022], color=BORDER, lw=0.7)

    cx_m = [0.076, 0.252, 0.332, 0.415, 0.492, 0.574, 0.654, 0.732, 0.818]
    hdr_m = ["Escenario (σ_xy · |Δt| · ruido)", "Ing. ΔST", "Ing. ΔTy", "Ing. FPR", "Des. ΔST", "Des. ΔSp", "Des. ΔTy", "Cred. ΔST", "Cred. FPR"]
    for xc, ht in zip(cx_m, hdr_m):
        ax.text(xc, y - 0.011, ht, fontfamily=_sans_family("bold"), fontsize=5.35, fontweight="bold", color=MUTED, va="center")

    ry = y - 0.036
    for idx_m, (mlbl, mkey, mhi) in enumerate(tbl16_rows):
        if idx_m > 0:
            ax.plot([0.074, 0.926], [ry + 0.0115, ry + 0.0115], color="#EFECE3", lw=0.5)
        if mhi:
            ax.add_patch(Rectangle((0.070, ry - 0.010), 0.860, 0.021, facecolor=WARM, edgecolor="none", alpha=0.68))
        sc = by_sb[mkey]["regimes"]
        rn = sc["naive"]
        rd = sc["uncertainty_aware_decoupled"]
        rc = sc["credibility_filtered_decoupled"]
        ax.text(cx_m[0], ry, mlbl, fontfamily=_sans_family("bold" if mhi else "normal"), fontsize=5.95, fontweight="bold" if mhi else "normal", color=INK, va="center")
        ax.text(cx_m[1], ry, fmt_signed_es(rn["delta_spatiotemporal_auc"], 4), fontfamily=_sans_family("bold" if rn["delta_spatiotemporal_auc"] < 0 else "normal"), fontsize=5.9, fontweight="bold" if rn["delta_spatiotemporal_auc"] < 0 else "normal", color=CRIMSON if rn["delta_spatiotemporal_auc"] < 0 else SOFT, va="center")
        ax.text(cx_m[2], ry, fmt_signed_es(rn["delta_temp_year_auc"], 4), fontfamily=_sans_family("bold" if rn["delta_temp_year_auc"] < -0.001 else "normal"), fontsize=5.9, fontweight="bold" if rn["delta_temp_year_auc"] < -0.001 else "normal", color=CRIMSON if rn["delta_temp_year_auc"] < -0.001 else SOFT, va="center")
        ax.text(cx_m[3], ry, f"{fmt_es(rn['fpr_ctrl_pct'], 1)} %", fontfamily=_sans_family("bold" if rn["fpr_ctrl_pct"] > 56 else "normal"), fontsize=5.9, fontweight="bold" if rn["fpr_ctrl_pct"] > 56 else "normal", color=CRIMSON if rn["fpr_ctrl_pct"] > 56 else SOFT, va="center")
        ax.text(cx_m[4], ry, fmt_signed_es(rd["delta_spatiotemporal_auc"], 4), fontfamily=_sans_family("bold"), fontsize=5.9, fontweight="bold", color=OCEAN, va="center")
        ax.text(cx_m[5], ry, fmt_signed_es(rd["delta_spatial_auc"], 4), fontfamily=_sans_family("bold"), fontsize=5.9, fontweight="bold", color=MOSS if rd["delta_spatial_auc"] > 0 else MUTED, va="center")
        ax.text(cx_m[6], ry, fmt_signed_es(rd["delta_temp_year_auc"], 4), fontfamily=_sans_family(), fontsize=5.9, color=MOSS if rd["delta_temp_year_auc"] >= 0 else CRIMSON, va="center")
        ax.text(cx_m[7], ry, fmt_signed_es(rc["delta_spatiotemporal_auc"], 4), fontfamily=_sans_family("bold"), fontsize=5.9, fontweight="bold", color=MOSS, va="center")
        ax.text(cx_m[8], ry, f"{fmt_es(rc['fpr_ctrl_pct'], 1)} %", fontfamily=_sans_family("bold"), fontsize=5.9, fontweight="bold", color=MOSS if rc["fpr_ctrl_pct"] <= 52.1 else SOFT, va="center")
        ry -= row16_step

    # Summary row across all 75 scenarios
    ax.plot([0.074, 0.926], [ry + 0.0115, ry + 0.0115], color=TERRACOTTA, lw=0.8, ls="--")
    ax.text(cx_m[0], ry, "Total 75 escenarios degradados", fontfamily=_sans_family("bold"), fontsize=5.95, fontweight="bold", color=INK, va="center")
    ax.text(cx_m[1], ry, "49 / 75 (65,3 %)", fontfamily=_sans_family("bold"), fontsize=5.95, fontweight="bold", color=CRIMSON, va="center")
    ax.text(cx_m[4], ry, "0 / 75 (0,0 %)", fontfamily=_sans_family("bold"), fontsize=5.95, fontweight="bold", color=MOSS, va="center")
    ax.text(cx_m[7], ry, "0 / 75 (0,0 %) · 44–56 % cuar.", fontfamily=_sans_family("bold"), fontsize=5.75, fontweight="bold", color=MOSS, va="center")
    y -= (tbl16_h + 0.010)

    fig17_top = y
    fig17_bot = 0.214
    draw_card(ax, 0.068, fig17_bot, 0.864, fig17_top - fig17_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig17_top - 0.011, "Figura 20 · Control de falsas alarmas ante error temporal y blindaje frente a recuerdos falsos (0–30 %)",
            fontfamily=_sans_family("bold"), fontsize=6.7, fontweight="bold", color=MOSS, va="top")

    plot_memory_regimes_temporal(fig, [0.116, 0.278, 0.368, 0.148], data, metric="fpr_ctrl_pct", title="A. FPR en días control según |Δt| (150 m)", use_math=True)
    plot_memory_noise_sweep(fig, [0.562, 0.278, 0.344, 0.148], data)

    draw_wrapped(
        ax, 0.086, 0.242,
        "Figura 20. (A) Sin desacoplo, un error de ±30–60 d dispara FPR_ctrl del 51,6 % al 69,4–85,6 %; el desacoplo lo mantiene plano (~52 %). "
        "(B) En (150 m, ±7 d), el filtro de credibilidad conserva ΔFPR_ctrl ≤ 0 pp (−2,0 a −0,1 pp) incluso con 30 % de recuerdos falsos.",
        max_width=0.864 - 0.036, fontsize=6.8, color=MUTED, is_sans=True, linespacing=1.20,
    )

    draw_card(ax, 0.068, 0.074, 0.864, 0.128, facecolor=WARM, edgecolor=TERRACOTTA, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.074), 0.007, 0.128, facecolor=TERRACOTTA, edgecolor="none"))
    ax.text(0.088, 0.192, "Diseño futuro en Boletaria Studio: herramienta de «memoria asistida con bandas de incertidumbre»",
            fontfamily=_sans_family("bold"), fontsize=6.85, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.088, 0.173,
        "Estos resultados permiten diseñar una futura experiencia guiada en Boletaria Studio sin arriesgar la precisión de Boletáculo®:\n"
        "1. Banda espacial explícita sobre el relieve 3D: el usuario traza un círculo de certeza (p. ej. 150 m o 500 m); si supera 500 m se guarda solo como nota personal y nunca altera el prior espacial H.\n"
        "2. Selector honesto de ventana temporal: «semana exacta (±7 d)», «quincena (±15 d)» o «solo recuerdo la ladera». Todo recuerdo > ±15 d activa w_temp = 0 automáticamente, extrayendo ganancia espacial (ΔSp = +0,0097..+0,0121) con ΔTy = 0,0000.\n"
        "3. Cuarentena automática y privacidad 0 bytes: el escudo anticorrupción filtra incoherencias biofísicas (44–56 % de recuerdos corruptos bloqueados) y los recuerdos privados residen exclusivamente en el dispositivo del usuario.",
        max_width=0.822, fontsize=6.9, color=SOFT, linespacing=1.21, para_gap=0.0022,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 29 — SEC 19: SENSIBILIDAD POSICIONAL DE LA UBICACIÓN MÓVIL (GNSS)
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 29, total_pages, "19. Sensibilidad de la ubicación móvil (GNSS)")
    y = draw_section_head(
        ax, 0.916, "19",
        "Sensibilidad posicional de la ubicación móvil bajo dosel forestal",
        "Precisión real del receptor GNSS de un smartphone, errores en altitud y propagación en Boletáculo®",
    )

    y = draw_context_intro(
        ax, y,
        "Motivación: cuantificar qué ocurre cuando un recolector marca un hallazgo con su teléfono bajo el bosque",
        "La validación de Boletáculo® demostró empíricamente que evaluar la celda exacta de 50 m arroja ROC-AUC espacial "
        "de 0,585, mientras que consultar la vecindad 3×3 (150 m) eleva el rendimiento a 0,701 (+0,116 AUC). Dado que las "
        "próximas chinchetas y fotografías de campo en Recolector+ procederán de teléfonos móviles estándar bajo copas densas, "
        "resulta imprescindible acotar cuánto error horizontal y vertical introduce el GNSS del teléfono en sierra y qué "
        "margen de seguridad absorben el MDT oficial y el kernel bayesiano de 180 m.",
        accent=OCEAN, fontsize=7.45, linespacing=1.25,
    )

    # Empirical sensitivity table by canopy / terrain regime
    y = draw_subhead(ax, 0.068, y, "19.1 Precisión típica de un smartphone (GNSS + barómetro) por régimen de cobertura", color=MOSS)
    tbl_gnss_h = 0.168
    draw_card(ax, 0.068, y - tbl_gnss_h, 0.864, tbl_gnss_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y - 0.023), 0.864, 0.023, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y - 0.023, y - 0.023], color=BORDER, lw=0.7)

    cx_g = [0.078, 0.300, 0.445, 0.590, 0.742]
    for xc, ht in zip(cx_g, ["Régimen de dosel / terreno", "CEP50 horiz.", "CEP95 horiz.", "Z bruta móvil", "Impacto kernel σ=180 m"]):
        ax.text(xc, y - 0.0115, ht, fontfamily=_sans_family("bold"), fontsize=5.85, fontweight="bold", color=MUTED, va="center")

    gnss_rows = [
        ("Pradera / claro abierto de puerto", "2 – 4 m", "5 – 8 m", "±8 – 12 m", "w = 0,999 (sin pérdida)", MOSS),
        ("Pinar montano aclarado (P. sylvestris)", "5 – 10 m", "12 – 18 m", "±12 – 18 m", "w = 0,995 (< 6 % de σ)", MOSS),
        ("Rebollar medio con humedad otoñal", "7 – 13 m", "16 – 24 m", "±15 – 22 m", "w = 0,991 (< 8 % de σ)", OCEAN),
        ("Hayedo denso o barranco encajado", "10 – 18 m", "22 – 35 m", "±20 – 30 m", "w = 0,982 (< 12 % de σ)", TERRACOTTA),
        ("Error de pista / aparcamiento sin fijar", "40 – 90 m", "100 – 160 m", "±25 – 40 m", "Absorbido en ventana 150 m", CRIMSON),
    ]
    ry = y - 0.041
    for idx_g, (reg_g, c50, c95, zbr, imp, col_g) in enumerate(gnss_rows):
        if idx_g > 0:
            ax.plot([0.078, 0.922], [ry + 0.013, ry + 0.013], color="#EFECE3", lw=0.5)
        ax.text(cx_g[0], ry, reg_g, fontfamily=_sans_family("bold"), fontsize=6.25, fontweight="bold", color=INK, va="center")
        ax.text(cx_g[1], ry, c50, fontfamily=_sans_family(), fontsize=6.2, color=SOFT, va="center")
        ax.text(cx_g[2], ry, c95, fontfamily=_sans_family(), fontsize=6.2, color=SOFT, va="center")
        ax.text(cx_g[3], ry, zbr, fontfamily=_sans_family(), fontsize=6.2, color=CRIMSON if idx_g >= 3 else SOFT, va="center")
        ax.text(cx_g[4], ry, imp, fontfamily=_sans_family("bold"), fontsize=6.1, fontweight="bold", color=col_g, va="center")
        ry -= 0.0275
    y -= (tbl_gnss_h + 0.014)

    # Analytical sensitivity & mitigation mechanisms (two cards side-by-side)
    y = draw_subhead(ax, 0.068, y, "19.2 Propagación del error en pendiente y arquitectura de corrección", color=TERRACOTTA)
    card_g_h = 0.236
    draw_card(ax, 0.068, y - card_g_h, 0.422, card_g_h, facecolor=CARD, edgecolor=OCEAN, lw=0.85, radius=0.009)
    ax.text(0.084, y - 0.013, "A. Sensibilidad vertical frente a error horizontal",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=OCEAN, va="top")
    draw_wrapped(
        ax, 0.084, y - 0.034,
        "1. Desacoplo de la altitud GPS bruta: un smartphone en sierra sufre errores verticales 1,5–2,5× superiores al "
        "horizontal (±15–30 m). Si se usase esa Z bruta, introduciría un sesgo térmico de ±0,10 a ±0,20 °C y falsearía "
        "cotas límite. Boletáculo® ignora por diseño la altitud GNSS y proyecta (lat, lon) sobre IGN MDT02/05 (±0,2–0,5 m).\n"
        "2. Deriva en ladera inclinada: un error horizontal δr = 15 m sobre pendiente α = 22° desplaza la cota proyectada "
        "apenas δz = δr · tan(α) ≈ 6,1 m (< 0,04 °C), tres órdenes por debajo de la banda térmica de Boletus (±3,5 °C).\n"
        "3. Radio de nicho y píxel mixto: sobre σ = 180 m, exp(−(18 m)² / (2·180²)) = 0,995; el mayor riesgo real ocurre "
        "en ecotonos estrechos (< 20 m entre pastizal y pinar), donde la ventana 150 m evita perder citas reales.",
        max_width=0.390, fontsize=6.95, color=SOFT, linespacing=1.24, para_gap=0.003,
    )

    draw_card(ax, 0.510, y - card_g_h, 0.422, card_g_h, facecolor=WARM, edgecolor=MOSS, lw=0.85, radius=0.009)
    ax.text(0.526, y - 0.013, "B. Controles de captura en la aplicación móvil",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=MOSS, va="top")
    draw_wrapped(
        ax, 0.526, y - 0.034,
        "• Doble frecuencia L1/L5 y HDOP máximo: la app registra el radio de incertidumbre reportado por el chip "
        "(horizontalAccuracy); si supera 25 m solicita 8–10 s de reposo para promediado estático multi-constelación.\n"
        "• Coherencia especie-hábitat en 150 m: si la chincheta cae en un claro de 12 m junto al bosque por rebote de señal, "
        "el comprobador evalúa la compatibilidad de arbolado MFE25 en 150 m antes de penalizar el punto.\n"
        "• Trazabilidad del círculo de certeza: cada registro conserva la bandera de precisión GNSS (≤10 m, 10–25 m, >25 m) "
        "y se beneficia del mismo aislamiento local (0 bytes GPS compartidos) y cuarentena de recuerdos imprecisos (Sec. 18).",
        max_width=0.390, fontsize=6.95, color=SOFT, linespacing=1.24, para_gap=0.003,
    )
    y -= (card_g_h + 0.014)

    draw_card(ax, 0.068, 0.074, 0.864, y - 0.074, facecolor=CARD, edgecolor=TERRACOTTA, lw=0.85, radius=0.008)
    ax.add_patch(Rectangle((0.068, 0.074), 0.006, y - 0.074, facecolor=TERRACOTTA, edgecolor="none"))
    ax.text(0.086, y - 0.012, "Conclusión de sensibilidad posicional para despliegue móvil",
            fontfamily=_sans_family("bold"), fontsize=6.9, fontweight="bold", color=TERRACOTTA, va="top")
    draw_wrapped(
        ax, 0.086, y - 0.030,
        "Con receptores móviles estándar (5–18 m CEP50 bajo dosel) y sustitución sistemática de la altitud GNSS por "
        "IGN MDT02/05, la degradación teórica sobre el kernel micelial de 180 m es inferior al 1,8 % y las desviaciones por "
        "borde de rodal quedan absorbidas por la ventana de tolerancia de 150 m. El riesgo crítico no procede del ruido "
        "instrumental normal del teléfono sino de marcas desplazadas > 150 m fuera de masa arbolada (filtradas por el escudo).",
        max_width=0.826, fontsize=7.25, color=SOFT, linespacing=1.25,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 30 — SEC 20: MULTI-ZONE BENCHMARK (8 COMARCAS: MADRID + CYL)
    # -------------------------------------------------------------------------
    zb_all = data["zones_bench"]
    zb_m = zb_all["by_region"]["madrid"]
    zb_c = zb_all["by_region"]["cyl"]

    fig, ax = new_page()
    draw_running_chrome(ax, 30, total_pages, "20. Benchmark por comarcas (Madrid y Castilla y León)")
    y = draw_section_head(
        ax, 0.916, "20",
        "Benchmark por comarcas: Madrid y generalización zero-shot a CyL",
        "Comparativa homogénea sobre las 8 comarcas activas (4 Madrid + 4 Castilla y León, n = 169 citas)",
    )

    y = draw_context_intro(
        ax, y,
        "Protocolo homogéneo de transferencia territorial (sin reentrenamiento en Castilla y León)",
        "Para auditar la transferibilidad geográfica de Boletáculo® fuera de su dominio original de calibración "
        "(Sierra de Madrid), evaluamos las 8 comarcas activas con el mismo motor climatológico (5× controles "
        "espaciotemporales y 5× controles espaciales del mismo día por cada cita científica verificada deduplicada (n = 169). "
        f"En Castilla y León (Soria ×2, Segovia y Ávila, n = {zb_c['spatiotemporal']['n_pos']}), sin ajustar ningún "
        f"parámetro, el modelo obtiene ROC-AUC {fmt_es(zb_c['spatiotemporal']['roc_auc'], 3)}, PR-AUC "
        f"{fmt_es(zb_c['spatiotemporal']['pr_auc'], 3)}, AUC espacial {fmt_es(zb_c['spatial']['roc_auc'], 3)} y un "
        f"lift de +{fmt_es(zb_c['spatiotemporal']['lift_pct_pts'], 1)} pts, superando la referencia climatológica de "
        f"Madrid ({fmt_es(zb_m['spatiotemporal']['roc_auc'], 3)}; que sube a 0,792 al fusionar lluvia real de montaña).",
        accent=TERRACOTTA, fontsize=7.15, linespacing=1.22,
    )

    fig21_top = y
    fig21_bot = 0.415
    draw_card(ax, 0.068, fig21_bot, 0.864, fig21_top - fig21_bot, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.010)
    ax.text(0.086, fig21_top - 0.011, "Figura 21 · Benchmark multicomarca: ROC-AUC (S frente a H), Lift y acierto Top-30 % en 8 comarcas activas",
            fontfamily=_sans_family("bold"), fontsize=6.75, fontweight="bold", color=MOSS, va="top")

    plot_multizone_benchmark(fig, [0.228, 0.488, 0.352, 0.212], [0.618, 0.488, 0.295, 0.212], data)

    draw_wrapped(
        ax, 0.086, 0.450,
        "Figura 21. (A) Comparativa por comarca de ROC-AUC espaciotemporal (S = H×F) frente a hábitat puro (H) en las 4 "
        "comarcas de Castilla y León (zero-shot, terracota) y las 4 de Madrid (verde). (B) Lift medio (+pts sobre fondo) y "
        "tasa de acierto en el 30 % superior del mapa. *Sierra Oeste (n = 2) se anota con cautela muestral.",
        max_width=0.864 - 0.036, fontsize=6.75, color=MUTED, is_sans=True, linespacing=1.21,
    )

    y = draw_subhead(ax, 0.068, fig21_bot - 0.008, "20.1 Tabla comparativa completa por comarca y región (Tabla 18)", color=MOSS)
    y_after_t18 = draw_multizone_table(ax, y, data, row_step=0.0195)

    foot_h = max(0.064, y_after_t18 - 0.080)
    draw_card(ax, 0.068, 0.074, 0.864, foot_h, facecolor=WARM, edgecolor=OCEAN, lw=0.8, radius=0.008)
    ax.text(0.086, 0.074 + foot_h - 0.010, "Diagnóstico por provincia y margen de mejora identificado",
            fontfamily=_sans_family("bold"), fontsize=6.75, fontweight="bold", color=OCEAN, va="top")
    draw_wrapped(
        ax, 0.086, 0.074 + foot_h - 0.025,
        "• Soria y Segovia (AUC 0,781–0,833; lift +33,0 a +47,1 pts): la continuidad de pinares silvestres en cartografía "
        "forestal oficial permite una transferencia inmediata con hasta un 82,4 % de citas en el Top-30 %.\n"
        "• Ávila / Gredos (AUC 0,748; H = 0,728) y Sierra del Rincón (0,727): integrar cartografía forestal completa de "
        "montes privados, litología oficial y clima diario observado de estaciones oficiales cerrará la brecha restante.",
        max_width=0.864 - 0.036, fontsize=6.85, color=SOFT, linespacing=1.20, para_gap=0.002,
    )
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 31 — SEC 21: EVOLUTION v0.0–v1.0–∞, PHASES 2–5 & SPAIN SCALE-UP
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 31, total_pages, "21. Evolución de Boletáculo® y despliegue nacional")
    y = draw_section_head(
        ax, 0.916, "21",
        "Evolución continua de Boletáculo® (v0.0–v1.0–∞) y despliegue",
        "Síntesis versionada, fases técnicas de ingeniería y escalado ibérico en Boletaria Studio",
    )

    y = draw_context_intro(
        ax, y,
        "Una plataforma científica viva, tecnología propietaria y contribución a la comunidad",
        "Esta sección sintetiza la trayectoria de Boletáculo®, nuestro motor basado en IA en Boletaria Studio, "
        "desde el prototipo biofísico inicial (v0.0) hasta la arquitectura v0.4 validada, la especialización visual "
        "Boletáculo® Vision v1.0 (Sección 14), la línea de investigación en incertidumbre, aprendizaje activo, "
        "memoria asistida y sensibilidad GNSS móvil (Secciones 17–19), el despliegue nacional v1.0 y su evolución "
        "continua (v1.x -> ∞). Cada salto de versión solo se promueve tras demostrar ganancia empírica verificable "
        "sin comprometer la interpretabilidad ecológica ni la privacidad absoluta del recolector.",
        accent=MOSS, fontsize=7.4, linespacing=1.24,
    )

    y = draw_subhead(ax, 0.068, y, "21.1 Versionado evolutivo completo de Boletáculo® (Tabla 19)", color=TERRACOTTA)
    ev_h = 0.244
    draw_card(ax, 0.068, y - ev_h, 0.864, ev_h, facecolor=CARD, edgecolor=BORDER, lw=0.8, radius=0.008)
    ax.add_patch(Rectangle((0.068, y - 0.022), 0.864, 0.022, facecolor=WARM, edgecolor="none"))
    ax.plot([0.068, 0.932], [y - 0.022, y - 0.022], color=BORDER, lw=0.7)
    cx_ev = [0.078, 0.172, 0.628]
    for xc, ht in zip(cx_ev, ["Versión", "Arquitectura y capacidades incorporadas", "Hitos verificados / objetivo"]):
        ax.text(xc, y - 0.011, ht, fontfamily=_sans_family("bold"), fontsize=5.8, fontweight="bold", color=MUTED, va="center")

    evo_long = [
        ("v0.0", "Base biofísica sin calibrar (MDT05 + MFE25 + ERA5-Land ~9 km)", "AUC anual 0,783 · 54,9 % FN", MUTED),
        ("v0.1", "Relieve 3D + sombras solares horarias + TWI Quinn + microclima 50 m", "Microclima de ladera y vaguadas", OCEAN),
        ("v0.2", "Fusión con 12.766 días reales AEMET montaña + calibración LOYO 16 años", "AUC anual 0,792 · FN 22,0 %", MOSS),
        ("v0.3", "Capa bayesiana privada GPS + afluencia (Tobler) + escudo anticorrupción", "GPS 0,715 -> 0,751 · Clf AUC 1,00", TERRACOTTA),
        ("v0.4", "DP-FedAvg (OpenFold/Melloddy) + piloto FungiTastic (n = 28) + WeatherNext 3", "Piloto 60,7 % (aereus 50 %) · DP 0,734", CRIMSON),
        ("Vision v1.0", "ConvNeXt-Base ibérico (n = 3.950) + cabeza 5× + Safety Gate + T-cal + MC-20", "85,3 % Top-1 · aereus 91,1 % · 99,4 % tóx.", MOSS),
        ("I+D futura", "Incertidumbre 4 fuentes + Active Learning híbrido + memoria asistida Studio", "−33 % citas · 0/75 degradados", OCEAN),
        ("v1.0", "Producción nacional: IGN MDT02 (2 m), SAIH/SIAR, Cesefor y Recolector+", "Cobertura ibérica + kg/ha", INK),
        ("v1.x -> ∞", "Mejora continua: nuevas campañas, radar, satélite semanal y publicaciones", "Evolución continua sin cierre", MOSS),
    ]
    ry = y - 0.035
    for idx_e, (vr, ds, hm, cl) in enumerate(evo_long):
        if idx_e > 0:
            ax.plot([0.076, 0.924], [ry + 0.0115, ry + 0.0115], color="#EFECE3", lw=0.5)
        ax.text(cx_ev[0], ry, vr, fontfamily=_sans_family("bold"), fontsize=6.0, fontweight="bold", color=cl, va="center")
        ax.text(cx_ev[1], ry, ds, fontfamily=_sans_family(), fontsize=5.95, color=INK, va="center")
        ax.text(cx_ev[2], ry, hm, fontfamily=_sans_family("bold"), fontsize=5.9, fontweight="bold", color=cl, va="center")
        ry -= 0.0230
    y -= (ev_h + 0.010)

    y = draw_subhead(ax, 0.068, y, "21.2 Hoja de ruta de ingeniería (fases 2–5) y expansión por España", color=MOSS)
    phases = [
        ("Fase 2 · Relieve 2 m y LiDAR", "IGN MDT02 (2 m) + modelos zero-inflated con parcelas Cesefor/Micocyl",
         "Desacoplar probabilidad de aparición y productividad real (kg/ha) siguiendo a Martínez-Peña et al. (2012) con altura dominante.", MOSS),
        ("Fase 3 · Calibración y AL", "Probabilidad calibrada (Platt), Active Learning con validadores y memoria asistida",
         "Ajustar ausencias controladas (Brier Score) e incorporar de forma segura las funcionalidades de incertidumbre y memoria asistida en Boletaria Studio.", OCEAN),
        ("Fase 4 · Satélite y radar", "Sentinel-2 semanal (10 m NDVI/NDMI), redes SAIH/SIAR y radar AEMET 24 h",
         "Capturar sequía foliar, cortas o incendios y tormentas convectivas estivales junto a redes autonómicas (MeteoGalicia, Meteocat, Euskalmet).", OCHRE),
        ("Fase 5 · Despliegue nacional", "Madrid -> Castilla y León (Soria, Segovia y Ávila activas) -> Navarra, Pirineos y Galicia",
         "Validación zero-shot CyL (4 comarcas con MDT05 IGN + MFE25/GESFOR IDECyL, n = 68 citas GBIF): ROC-AUC 0,794 · PR-AUC 0,503 (Urbión 0,827 · Pinar Grande 0,819 · Segovia 0,813 · Gredos/Ávila 0,683; B. pinophilus 0,845, B. edulis 0,838; AUC espacial 0,656).", CRIMSON),
    ]
    for tag, title_p, desc_p, col_p in phases:
        desc_h = measure_wrapped_height(desc_p, 0.864 - 0.036, fontsize=6.7, linespacing=1.18)
        ch = max(0.050, 0.023 + desc_h + 0.008)
        draw_card(ax, 0.068, y - ch, 0.864, ch, facecolor=CARD, edgecolor=BORDER, lw=0.75, radius=0.008)
        ax.add_patch(Rectangle((0.068, y - ch), 0.008, ch, facecolor=col_p, edgecolor="none"))
        ax.text(0.088, y - 0.007, _sanitize_public_text(tag), fontfamily=_sans_family("bold"), fontsize=5.95, fontweight="bold", color=col_p, va="top")
        clean_tp = _sanitize_public_text(title_p)
        tp_fs = _fit_fontsize(clean_tp, 0.920 - 0.295, _serif_family("bold"), 7.55, weight="bold", min_fontsize=4.9)
        ax.text(0.295, y - 0.0055, clean_tp, fontfamily=_serif_family("bold"), fontsize=tp_fs, fontweight="bold", color=INK, va="top")
        draw_wrapped(ax, 0.088, y - 0.022, desc_p, max_width=0.864 - 0.036, fontsize=6.7, color=SOFT, linespacing=1.18)
        y -= (ch + 0.0055)
    pages.append(fig)

    # -------------------------------------------------------------------------
    # LONG PAGE 32 — SEC 22: COMPLETE BIBLIOGRAPHY, SCIENTIFIC COMMITMENT & COLOPHON
    # -------------------------------------------------------------------------
    fig, ax = new_page()
    draw_running_chrome(ax, 32, total_pages, "22. Bibliografía y compromiso científico")
    y = draw_section_head(
        ax, 0.916, "22",
        "Bibliografía académica, fuentes institucionales y colofón",
        "Referencias completas de micología, hidrología, clima, federado, visión e incertidumbre",
    )

    refs = [
        "[1]  Martínez-Peña, F., de-Miguel, S., Pukkala, T., Bonet, J. A., Ortega-Martínez, P., Aldea, J., & Martínez de Aragón, J. (2012). Yield models for ectomycorrhizal mushrooms in Pinus sylvestris forests with special focus on Boletus edulis and Lactarius group deliciosus. Forest Ecology and Management, 282, 63–69.",
        "[2]  Ágreda, T., Águeda, B., Olano, J. M., Vicente-Serrano, S. M., & Fernández-Toirán, M. (2015). Increased evapotranspiration demand in a Mediterranean climate might cause a decline in fungal yields under global warming. Global Change Biology, 21(9), 3499–3510.",
        "[3]  Boddy, L., Büntgen, U., Egli, S., Gange, A. C., Heegaard, E., Kirk, P. M., Mohammad, A., & Kauserud, H. (2014). Climate variation effects on fungal fruiting. Fungal Ecology, 10, 20–33.",
        "[4]  Quinn, P., Beven, K., Chevallier, P., & Planchon, O. (1991). The prediction of hillslope flow paths for distributed hydrological modelling using digital terrain models. Hydrological Processes, 5(1), 59–79.",
        "[5]  Horn, B. K. P. (1981). Hill shading and the reflectance map. Proc. IEEE, 69(1), 14–47. · Barnes, R., Lehman, C., & Mulla, D. (2014). Priority-Flood: an optimal depression-filling and watershed-labeling algorithm for DEMs. Computers & Geosciences, 62, 117–127.",
        "[6]  Hersbach, H., et al. (2020). The ERA5 global reanalysis. QJRMS, 146, 1999–2049. · Platt, J. (1999). Probabilistic outputs for support vector machines. · Huber, P. J. (1964). Robust estimation of a location parameter.",
        "[7]  Google DeepMind (2025/2026). WeatherNext 3: previsión meteorológica probabilística horaria multibanda (0,1° y station heads topográficos 0,05°, SatWeave, IMERG/PARDIG) en Google Earth Engine.",
        "[8]  McMahan, B., Moore, E., Ramage, D., Hampson, S., & Arcas, B. A. (2017). FedAvg (AISTATS). · Abadi, M., et al. (2016). Deep learning with differential privacy (CCS). · Bun, M., & Steinke, T. (2016). Concentrated differential privacy (zCDP).",
        "[9]  Ahdritz, G., Bouatta, N., Floristean, C., Kadyan, S., Xia, Q., Gerecke, W., O'Donnell, T. J., Berenberg, D., Fisk, I., Zanichelli, N., Wood, B., & AlQuraishi, M. (2024). OpenFold: retraining AlphaFold2 yields new insights into its learning mechanisms and capacity for generalization. Nature Methods, 21, 1514–1524.",
        "[10] Oldenhof, M., Ács, G., Pejó, B., Schuffenhauer, A., Holway, N., Sturm, N., et al. (2023). Industry-scale orchestrated federated learning for drug discovery (MELLODDY). Journal of Chemical Information and Modeling, 63(10), 2925–2938.",
        "[11] Picek, L., Šulc, M., Patel, Y., & Matas, J. (2024). FungiTastic: a multi-modal dataset and benchmark for fungal species recognition. CVPR / FGVC. · Liu, Z., et al. (2022). A ConvNet for the 2020s (ConvNeXt). CVPR. · Li, X., et al. (2018). Explicit inductive bias for transfer learning with convolutional networks (L2-SP). ICML. · Guo, C., et al. (2017). On calibration of modern neural networks. ICML.",
        "[12] Gal, Y., & Ghahramani, Z. (2016). Dropout as a Bayesian approximation: representing model uncertainty in deep learning. ICML. · Houlsby, N., et al. (2011). Bayesian Active Learning for Classification and Preference Learning (BALD). · Settles, B. (2009). Active Learning literature survey (UW-Madison TR 1648).",
        "[13] de Frutos, P., Rodríguez-Prado, B., Latorre, J., & Martínez-Peña, F. (2019). Contingent valuation of wild edible mushroom picking in Spain. · Wood, S. A., et al. (2013). · Tobler, W. (1993). Three presentations on geographical analysis and modeling.",
        "[14] Cartografía y redes oficiales españolas: IGN/CNIG (MDT02, MDT05, PNOA-LiDAR 2024), IDEM y MITECO (MFE25-IFN4, Parques Nacionales y Montes UP 1:10.000, SAIH, SIAR), IGME-CSIC (Litología/MAGNA 1:50.000), AEMET OpenData, MeteoGalicia, Meteocat, Euskalmet, Cesefor/Micocyl, GBIF España, iNaturalist y Biodiversidad Virtual.",
    ]
    for ref in refs:
        y = draw_wrapped(ax, 0.068, y, ref, max_width=0.864, fontsize=6.35, color=SOFT, is_sans=True, linespacing=1.19)
        y -= 0.0032

    # Proprietary technology, open scientific contribution & ethics card
    rep_top = y - 0.010
    rep_h = 0.128
    rep_bot = rep_top - rep_h
    draw_card(ax, 0.068, rep_bot, 0.864, rep_h, facecolor=WARM, edgecolor=MOSS, lw=0.8, radius=0.008)
    ax.text(0.086, rep_top - 0.011, "Tecnología propietaria, contribución abierta selectiva y ética micológica", fontfamily=_sans_family("bold"), fontsize=6.85, fontweight="bold", color=MOSS, va="top")
    draw_wrapped(
        ax, 0.086, rep_top - 0.028,
        "Boletáculo® es tecnología propietaria basada en IA de Boletaria, integrada en Boletaria Studio. Todas las "
        "métricas y gráficas de este documento proceden de ejecuciones verificadas y trazables en data/validation/*.json "
        "sobre cartografía pública oficial y observaciones deduplicadas. Boletaria mantiene el compromiso de liberar "
        "periódicamente estudios técnicos, métricas de validación, boletines fenológicos y conjuntos de datos agregados "
        "abiertos para contribuir con la comunidad científica y micológica, protegiendo siempre la privacidad absoluta de los setales.\n"
        "Recolección ética y sostenible: cero mapas virales de setales, respeto estricto a Parques Nacionales y cotos "
        "regulados, cesta transpirable, navaja y conservación de ejemplares maduros.",
        max_width=0.828, fontsize=6.9, color=SOFT, linespacing=1.22, para_gap=0.0035,
    )

    ax.plot([0.34, 0.66], [0.136, 0.136], color=RULE, lw=0.7)
    draw_tiny_mushroom_vignette(ax, 0.50, 0.116, scale=0.76)
    ax.text(0.50, 0.094, f"{AUTHOR_OFFICIAL} · {YEAR_OFFICIAL}", fontfamily=_serif_family("bold"), fontweight="bold", fontsize=9.0, color=INK, ha="center", va="center")
    ax.text(0.50, 0.079, "Boletaria Studio · Boletáculo®, nuestro motor basado en IA · Paper científico completo", fontfamily=_serif_family(style="italic"), fontstyle="italic", fontsize=7.4, color=MUTED, ha="center", va="center")
    ax.text(0.50, 0.065, "Documento técnico verificado · Marco geodésico ETRS89 UTM 30N (EPSG:25830)", fontfamily=_sans_family(), fontsize=6.3, color=MUTED, ha="center", va="center")
    pages.append(fig)

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(str(pdf_path)) as pdf:
        meta = pdf.infodict()
        if edition == "public":
            meta["Title"] = f"Boletáculo®, nuestro motor basado en IA — Documento técnico divulgativo ({total_pages} págs.)"
            meta["Author"] = AUTHOR_OFFICIAL
            meta["Subject"] = "Boletáculo® en Boletaria Studio: resumen técnico público de validación, sensibilidad climática, aprendizaje federado privado y visión computacional"
        else:
            meta["Title"] = f"Boletáculo®, nuestro motor basado en IA — Paper científico completo NDA ({total_pages} págs.)"
            meta["Author"] = AUTHOR_OFFICIAL
            meta["Subject"] = "CONFIDENCIAL NDA · Boletáculo® v0.0–v1.0–∞: formulación completa, fuentes oficiales, LOYO, WeatherNext 3, DP-FedAvg, FungiTastic y Active Learning"
        for i, fig_p in enumerate(pages, start=1):
            _sanitize_figure_for_public(fig_p)
            pdf.savefig(fig_p, facecolor=BG)
            if preview_dir is not None:
                preview_dir.mkdir(parents=True, exist_ok=True)
                fig_p.savefig(preview_dir / f"page_{i}.png", dpi=150, facecolor=BG)
            plt.close(fig_p)
    print(f"Long PDF generated [{edition}] ({len(pages)} pages, {pdf_path.stat().st_size // 1024} KB): {pdf_path}")


def main():
    parser = argparse.ArgumentParser(description="Generate Boletaria short (13-page) and long (26-page) scientific PDFs.")
    parser.add_argument("--which", choices=["both", "short", "long"], default="both")
    parser.add_argument(
        "--edition",
        choices=["public", "internal"],
        default="public",
        help="public (default): divulgative IP-safe edition without exact formulas/weights/primary sources; internal: full NDA edition.",
    )
    parser.add_argument("--out-short", default=None)
    parser.add_argument("--out-long", default=None)
    parser.add_argument("--preview-dir", default=None, help="Base dir for paper_short_qa and paper_long_qa PNG previews.")
    parser.add_argument("--preview-short-dir", default=None)
    parser.add_argument("--preview-long-dir", default=None)
    args = parser.parse_args()

    if args.edition == "public":
        default_short = PROJECT_ROOT / "web" / "docs" / "boletaria_paper_short.pdf"
        default_long = PROJECT_ROOT / "web" / "docs" / "boletaria_paper_long.pdf"
    else:
        default_short = PROJECT_ROOT / "web" / "docs" / "internal" / "boletaria_paper_short_internal.pdf"
        default_long = PROJECT_ROOT / "web" / "docs" / "internal" / "boletaria_paper_long_internal.pdf"

    out_short = Path(args.out_short) if args.out_short else default_short
    out_long = Path(args.out_long) if args.out_long else default_long

    data = load_verified_data()

    base_prev = Path(args.preview_dir) if args.preview_dir else None
    short_prev = Path(args.preview_short_dir) if args.preview_short_dir else (base_prev / "paper_short_qa" if base_prev else None)
    long_prev = Path(args.preview_long_dir) if args.preview_long_dir else (base_prev / "paper_long_qa" if base_prev else None)

    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import paper_short_v2
    import paper_long_v2

    gp_mod = sys.modules[__name__]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        if args.which in ("both", "short"):
            paper_short_v2.build_short_paper_v2(gp_mod, data, out_short, short_prev, edition=args.edition)
        if args.which in ("both", "long"):
            paper_long_v2.build_long_paper_v2(gp_mod, data, out_long, long_prev, edition=args.edition)

        glyph_warns = [str(w.message) for w in caught if "Glyph" in str(w.message) or "missing" in str(w.message).lower()]
        if glyph_warns:
            for gw in glyph_warns:
                print(f"GLYPH WARNING: {gw}", file=sys.stderr)
            raise SystemExit(f"Found {len(glyph_warns)} glyph warning(s)!")
        print(f"Glyph check passed ({args.edition} edition): 0 missing-glyph warnings.")


if __name__ == "__main__":
    main()
