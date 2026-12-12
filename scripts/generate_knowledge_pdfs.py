#!/usr/bin/env python3
"""Generate editorial-grade PDF dossiers from Boletaria's persistent knowledge base.

Outputs 6 structured PDFs in docs/knowledge/pdfs/:
  1. Boletaria_01_Guia_Diseno_y_Figma.pdf
  2. Boletaria_02_Licencias_Cotos_e_Intermediacion.pdf
  3. Boletaria_03_Recolector_Plus_Arquitectura_y_Prompts.pdf
  4. Boletaria_04_Version_Movil_y_Beta_Telefono.pdf
  5. Boletaria_05_IA_Blindaje_IP_Sentinel2_y_Vision.pdf
  6. Boletaria_06_Viabilidad_Economica_y_Estacionalidad.pdf
"""

from __future__ import annotations

import argparse
import re
import sys
import warnings
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import List, Optional, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.ft2font import FT2Font
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

PROJECT_ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = PROJECT_ROOT / "docs" / "knowledge"
OUT_DIR = KNOWLEDGE_DIR / "pdfs"

# Boletaria Editorial Palette
BG = "#FAF9F5"
WARM = "#F3EFE5"
CODE_BG = "#F0ECE2"
CARD = "#FFFFFF"
BORDER = "#DDD6C7"
RULE = "#CFC7B6"
INK = "#191918"
SOFT = "#3B3934"
MUTED = "#6B665C"
TERRACOTTA = "#C96442"
MOSS = "#3B5B46"
MOSS_SOFT = "#E9EFEA"
BOLETUS_BROWN = "#5C3A21"
OCHRE = "#C48A34"

SERIF = "Iowan Old Style"
SERIF_BI = "Georgia"
SANS = "Helvetica Neue"
MONO = "Menlo"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.serif": [SERIF, "Georgia", "DejaVu Serif"],
    "font.sans-serif": [SANS, "Arial", "DejaVu Sans"],
    "font.monospace": [MONO, "Courier New", "DejaVu Sans Mono"],
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})

# A4 in points (595.28 x 841.89 pt)
PAGE_W_IN = 8.27
PAGE_H_IN = 11.69
PAGE_W = PAGE_W_IN * 72.0
PAGE_H = PAGE_H_IN * 72.0
MARGIN_L = 48.0
MARGIN_R = 48.0
MARGIN_T = 56.0
MARGIN_B = 52.0
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R

# Character replacements to prevent missing-glyph warnings in PDF Type42 fonts
GLYPH_MAP = {
    "\u2014": "—",
    "\u2013": "–",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2026": "...",
    "\u00a0": " ",
    "\u200b": "",
    "\u202f": " ",
    "\ufe0f": "",
    "→": "->",
    "←": "<-",
    "↔": "<->",
    "≥": ">=",
    "≤": "<=",
    "≈": "~=",
    "≠": "!=",
    "×": "x",
    "÷": "/",
    "±": "+/-",
    "·": "·",
    "•": "•",
    "✓": "[OK]",
    "✔": "[OK]",
    "✅": "[OK]",
    "✗": "[X]",
    "✘": "[X]",
    "❌": "[X]",
    "⚠": "[!]",
    "⚡": "[*]",
    "★": "*",
    "☆": "*",
    "▸": ">",
    "▪": "-",
    "●": "•",
    "○": "o",
    "🟢": "[ALTA]",
    "🟡": "[MEDIA]",
    "🟠": "[MEDIA-ALTA]",
    "🔴": "[CRITICA]",
    "🔵": "[INFO]",
    "⚪": "[N/A]",
    "📌": "[*]",
    "📍": "[*]",
    "🔒": "[LOCK]",
    "🔓": "[OPEN]",
    "🛡": "[IP]",
    "🌲": "",
    "🍄": "",
    "📱": "",
    "🧭": "",
    "🛰": "",
    "📷": "",
    "💰": "",
    "📊": "",
    "📈": "",
    "📉": "",
    "🚀": "",
    "🧪": "",
    "🔥": "",
    "💡": "",
    "🎯": "",
    "📋": "",
    "📁": "",
    "📄": "",
    "🔗": "",
    "⏱": "",
    "⚖": "",
    "€": "€",
    "Δ": "Delta ",
    "ε": "eps",
    "σ": "sigma",
    "μ": "u",
    "α": "alpha",
    "β": "beta",
    "γ": "gamma",
    "λ": "lambda",
    "τ": "tau",
    "Ω": "Omega",
    "∑": "Sum",
    "√": "sqrt",
    "∞": "inf",
    "°": "°",
    "²": "^2",
    "³": "^3",
    "₁": "1",
    "₂": "2",
    "₃": "3",
    "₀": "0",
    "─": "-",
    "│": "|",
    "┌": "+",
    "┐": "+",
    "└": "+",
    "┘": "+",
    "├": "+",
    "┤": "+",
    "┬": "+",
    "┴": "+",
    "┼": "+",
    "═": "=",
    "║": "|",
    "╔": "+",
    "╗": "+",
    "╚": "+",
    "╝": "+",
    "▼": "v",
    "▲": "^",
    "▶": ">",
    "◀": "<",
}

_FONT_CACHE = {}


def _get_ft_font(family: str, weight: str = "normal", style: str = "normal") -> FT2Font:
    key = (family, weight, style)
    if key not in _FONT_CACHE:
        path = findfont(FontProperties(family=family, weight=weight, style=style))
        ft = FT2Font(path)
        ft.set_size(100.0, 72.0)
        _FONT_CACHE[key] = ft
    return _FONT_CACHE[key]


def measure_pt(text: str, family: str, size: float, weight: str = "normal", style: str = "normal") -> float:
    if not text:
        return 0.0
    ft = _get_ft_font(family, weight, style)
    ft.clear()
    ft.set_text(text, 0.0)
    w100 = float(ft.get_width_height()[0]) / 64.0
    return w100 * (size / 100.0)


def sanitize_text(s: str) -> str:
    if not s:
        return ""
    s = re.sub(r"\\text\{([^}]*)\}", r"\1", s)
    s = s.replace("\\$", "$")
    for src, dst in GLYPH_MAP.items():
        if src in s:
            s = s.replace(src, dst)
    # Strip remaining astral/emoji/unrenderable chars outside Latin + basic punctuation
    cleaned = []
    for ch in s:
        o = ord(ch)
        if ch in "\n\r\t" or (32 <= o <= 126) or (160 <= o <= 383) or ch in "€—–•·°ºª¿¡«»":
            cleaned.append(ch)
        else:
            cleaned.append(" ")
    return "".join(cleaned).replace("$", r"\$")


def strip_md_inline(text: str) -> str:
    # Links [label](url) -> label (url) if short else label
    def _repl_link(m: re.Match) -> str:
        label = m.group(1).strip()
        url = m.group(2).strip()
        if url.startswith("http") and label.lower() != url.lower() and len(url) <= 64:
            return f"{label} ({url})"
        return label

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _repl_link, text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"__([^_]+)__", r"\1", text)
    text = re.sub(r"(?<!\w)\*([^*]+)\*(?!\w)", r"\1", text)
    text = text.replace("&amp;", "&").replace("&reg;", "®").replace("&nbsp;", " ")
    return sanitize_text(text).strip()


def wrap_text(text: str, max_w: float, family: str, size: float, weight: str = "normal") -> List[str]:
    text = sanitize_text(text)
    if not text:
        return [""]
    words = text.split(" ")
    lines: List[str] = []
    cur = ""
    for w in words:
        if not w and cur:
            continue
        candidate = f"{cur} {w}".strip() if cur else w
        if measure_pt(candidate, family, size, weight) <= max_w:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            # Break very long tokens (URLs, paths)
            if measure_pt(w, family, size, weight) <= max_w:
                cur = w
            else:
                chunk = ""
                for ch in w:
                    if measure_pt(chunk + ch, family, size, weight) <= max_w:
                        chunk += ch
                    else:
                        if chunk:
                            lines.append(chunk)
                        chunk = ch
                cur = chunk
    if cur or not lines:
        lines.append(cur)
    return lines


@dataclass
class DossierSpec:
    number: str
    filename: str
    title: str
    subtitle: str
    classification: str
    accent: str
    hero_image: Optional[Path]
    source_files: List[Tuple[str, Path]]


DOSSIERS: List[DossierSpec] = [
    DossierSpec(
        number="01",
        filename="Boletaria_01_Guia_Diseno_y_Figma.pdf",
        title="Guía de Diseño y Kit Figma (v0.9 -> v1.0)",
        subtitle="Sistema visual editorial-botánico, tokens W3C, inventario de assets y biblia de generación de ilustraciones.",
        classification="Uso Interno · Producto y Diseño",
        accent=TERRACOTTA,
        hero_image=PROJECT_ROOT / "web" / "images" / "boletus_familia_montana.png",
        source_files=[
            ("Sistema de Diseño de Boletaria", KNOWLEDGE_DIR / "design" / "DESIGN_SYSTEM.md"),
            ("Guía de Handoff y Montaje en Figma", KNOWLEDGE_DIR / "design" / "FIGMA_HANDOFF.md"),
            ("Biblia de Generación de Ilustraciones", KNOWLEDGE_DIR / "design" / "IMAGE_GENERATION_GUIDE.md"),
        ],
    ),
    DossierSpec(
        number="02",
        filename="Boletaria_02_Licencias_Cotos_e_Intermediacion.pdf",
        title="Licencias, Cotos e Intermediación España",
        subtitle="Regulación verificada de las 4 comarcas piloto, viabilidad legal/técnica/fiscal de tramitación y registro nacional extensible.",
        classification="Uso Interno · Legal y Operaciones",
        accent=MOSS,
        hero_image=PROJECT_ROOT / "web" / "images" / "boletus_compromiso.png",
        source_files=[
            ("Licencias y Enlaces — 4 Comarcas Activas", KNOWLEDGE_DIR / "cotos" / "ACTIVE_ZONES_LICENSES.md"),
            ("Viabilidad de Intermediación de Licencias", KNOWLEDGE_DIR / "cotos" / "INTERMEDIATION_FEASIBILITY.md"),
            ("Arquitectura del Registro Nacional de Cotos", KNOWLEDGE_DIR / "cotos" / "SPAIN_REGISTRY_ARCHITECTURE.md"),
        ],
    ),
    DossierSpec(
        number="03",
        filename="Boletaria_03_Recolector_Plus_Arquitectura_y_Prompts.pdf",
        title="Recolector+ — Arquitectura, Prompts y Visión",
        subtitle="Diseño del asistente contextual sobre Boletáculo®, prompts de producción, cuotas por plan y tiering de Boletáculo Vision.",
        classification="Confidencial · Producto e Ingeniería IA",
        accent=MOSS,
        hero_image=PROJECT_ROOT / "web" / "images" / "boletaculo_brujula.png",
        source_files=[
            ("Arquitectura de Recolector+", KNOWLEDGE_DIR / "recolector-plus" / "ARCHITECTURE.md"),
            ("System Prompts y Plantillas de Producción", KNOWLEDGE_DIR / "recolector-plus" / "SYSTEM_PROMPTS.md"),
            ("Cuotas por Plan y Política de Visión", KNOWLEDGE_DIR / "recolector-plus" / "QUOTAS_AND_VISION_TIERING.md"),
        ],
    ),
    DossierSpec(
        number="04",
        filename="Boletaria_04_Version_Movil_y_Beta_Telefono.pdf",
        title="Versión Móvil y Playbook Beta en Teléfono",
        subtitle="Estudio de arquitectura (PWA / Capacitor / RN / Flutter), guía práctica Día 1-2 y especificación offline + Vision on-device.",
        classification="Uso Interno · Ingeniería Móvil",
        accent=BOLETUS_BROWN,
        hero_image=PROJECT_ROOT / "web" / "images" / "boletus_montana.png",
        source_files=[
            ("Estudio de Infraestructura Móvil", KNOWLEDGE_DIR / "mobile" / "INFRASTRUCTURE_STUDY.md"),
            ("Playbook: Primera Beta en tu Teléfono", KNOWLEDGE_DIR / "mobile" / "BETA_ON_PHONE_PLAYBOOK.md"),
            ("Especificación Offline y CV en Dispositivo", KNOWLEDGE_DIR / "mobile" / "OFFLINE_AND_CV_SPEC.md"),
        ],
    ),
    DossierSpec(
        number="05",
        filename="Boletaria_05_IA_Blindaje_IP_Sentinel2_y_Vision.pdf",
        title="IA, Blindaje de IP, Sentinel-2 y Vision v1.0",
        subtitle="Auditoría de Propiedad Intelectual, plan de integración satelital Sentinel-2 y evaluación cuantitativa de Boletáculo Vision v1.0.",
        classification="ESTRICTO CONFIDENCIAL · NDA / Secreto Industrial",
        accent=TERRACOTTA,
        hero_image=PROJECT_ROOT / "web" / "images" / "boletus_brujula_tecnologia.png",
        source_files=[
            ("Auditoría y Blindaje de Propiedad Intelectual", KNOWLEDGE_DIR / "ai-ip" / "IP_AUDIT_AND_PROTECTION.md"),
            ("Plan de Incorporación de Sentinel-2", KNOWLEDGE_DIR / "ai-ip" / "SENTINEL2_INTEGRATION_PLAN.md"),
            ("Evaluación y Hoja de Ruta — Boletáculo Vision", KNOWLEDGE_DIR / "ai-ip" / "CV_MODEL_EVALUATION.md"),
        ],
    ),
    DossierSpec(
        number="06",
        filename="Boletaria_06_Viabilidad_Economica_y_Estacionalidad.pdf",
        title="Viabilidad Económica, Mercado y Estacionalidad",
        subtitle="Auditoría financiera, estudio TAM/SAM/SOM España-Europa, estrés de picos de otoño y unit economics a 36 meses.",
        classification="Confidencial · Dirección y Finanzas",
        accent=OCHRE,
        hero_image=PROJECT_ROOT / "web" / "images" / "boletaculo_cofre_setal.png",
        source_files=[
            ("Estudio de Mercado y Auditoría de Viabilidad", KNOWLEDGE_DIR / "economics" / "MARKET_AND_VIABILITY.md"),
            ("Estacionalidad, Picos y Unit Economics (36m)", KNOWLEDGE_DIR / "economics" / "SEASONALITY_AND_UNIT_ECONOMICS.md"),
        ],
    ),
]


def parse_markdown_blocks(md_text: str) -> List[dict]:
    """Parse Markdown into structured blocks for editorial PDF layout."""
    lines = md_text.splitlines()
    blocks: List[dict] = []
    i = 0
    n = len(lines)

    while i < n:
        raw = lines[i]
        stripped = raw.strip()

        if not stripped:
            i += 1
            continue

        # Horizontal rule
        if re.match(r"^[-*_]{3,}$", stripped):
            blocks.append({"type": "hr"})
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines: List[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1
            blocks.append({"type": "code", "lang": lang, "lines": code_lines})
            continue

        # Headings
        m_h = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m_h:
            level = len(m_h.group(1))
            blocks.append({"type": "heading", "level": level, "text": strip_md_inline(m_h.group(2))})
            i += 1
            continue

        # Table (header + separator |---|)
        if "|" in stripped and i + 1 < n and re.match(r"^\|?[\s:|\-]+\|?$", lines[i + 1].strip()) and "-" in lines[i + 1]:
            def _split_row(r: str) -> List[str]:
                r = r.strip()
                if r.startswith("|"):
                    r = r[1:]
                if r.endswith("|"):
                    r = r[:-1]
                return [strip_md_inline(c) for c in r.split("|")]

            headers = _split_row(lines[i])
            i += 2
            rows: List[List[str]] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                row = _split_row(lines[i])
                if len(row) < len(headers):
                    row += [""] * (len(headers) - len(row))
                elif len(row) > len(headers):
                    row = row[: len(headers)]
                rows.append(row)
                i += 1
            blocks.append({"type": "table", "headers": headers, "rows": rows})
            continue

        # Blockquote
        if stripped.startswith(">"):
            q_lines: List[str] = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            blocks.append({"type": "quote", "text": strip_md_inline(" ".join(l for l in q_lines if l))})
            continue

        # Bullet / checkbox / numbered list item
        m_ul = re.match(r"^(\s*)[-*+]\s+(\[[ xX]\]\s+)?(.*)$", raw)
        m_ol = re.match(r"^(\s*)(\d+)\.\s+(.*)$", raw)
        if m_ul or m_ol:
            if m_ul:
                indent = min(len(m_ul.group(1)) // 2, 2)
                chk = m_ul.group(2)
                bullet = "[x]" if (chk and "x" in chk.lower()) else ("[ ]" if chk else "•")
                text_parts = [m_ul.group(3).strip()]
            else:
                indent = min(len(m_ol.group(1)) // 2, 2)
                bullet = f"{m_ol.group(2)}."
                text_parts = [m_ol.group(3).strip()]
            i += 1
            while (
                i < n
                and lines[i].strip()
                and not re.match(r"^\s*([-*+]|\d+\.)\s+", lines[i])
                and not lines[i].strip().startswith(("#", ">", "```", "|"))
                and not re.match(r"^[-*_]{3,}$", lines[i].strip())
            ):
                text_parts.append(lines[i].strip())
                i += 1
            blocks.append({
                "type": "list_item",
                "indent": indent,
                "bullet": bullet,
                "text": strip_md_inline(" ".join(text_parts)),
            })
            continue

        # Regular paragraph
        p_parts = [stripped]
        i += 1
        while (
            i < n
            and lines[i].strip()
            and not lines[i].strip().startswith(("#", ">", "```"))
            and not re.match(r"^\s*([-*+]|\d+\.)\s+", lines[i])
            and not re.match(r"^[-*_]{3,}$", lines[i].strip())
            and not ("|" in lines[i] and i + 1 < n and "-" in lines[i + 1] and "|" in lines[i + 1])
        ):
            p_parts.append(lines[i].strip())
            i += 1
        blocks.append({"type": "paragraph", "text": strip_md_inline(" ".join(p_parts))})

    return blocks


class EditorialPDFBuilder:
    def __init__(self, spec: DossierSpec):
        self.spec = spec
        self.pages: List[Tuple[plt.Figure, plt.Axes, bool]] = []
        self.fig: Optional[plt.Figure] = None
        self.ax: Optional[plt.Axes] = None
        self.y: float = PAGE_H - MARGIN_T
        self.current_section: str = ""

    def _new_page(self, is_cover: bool = False) -> None:
        fig = plt.figure(figsize=(PAGE_W_IN, PAGE_H_IN), dpi=150)
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
        ax.set_xlim(0.0, PAGE_W)
        ax.set_ylim(0.0, PAGE_H)
        ax.axis("off")
        ax.add_patch(Rectangle((0, 0), PAGE_W, PAGE_H, facecolor=BG, edgecolor="none", zorder=0))
        self.fig = fig
        self.ax = ax
        self.pages.append((fig, ax, is_cover))
        self.y = PAGE_H - MARGIN_T
        if not is_cover:
            self._draw_running_header()

    def _draw_running_header(self) -> None:
        assert self.ax is not None
        ax = self.ax
        hy = PAGE_H - 28.0
        ax.text(
            MARGIN_L, hy,
            f"BOLETARIA  ·  DOSIER {self.spec.number}  —  {sanitize_text(self.spec.title)}",
            fontsize=7.2, fontfamily=SANS, fontweight="bold", color=MUTED, va="center", ha="left",
        )
        if self.current_section:
            sec = sanitize_text(self.current_section)
            if len(sec) > 42:
                sec = sec[:39] + "..."
            ax.text(
                PAGE_W - MARGIN_R, hy, sec,
                fontsize=7.2, fontfamily=SANS, color=self.spec.accent, va="center", ha="right",
            )
        ax.plot([MARGIN_L, PAGE_W - MARGIN_R], [hy - 10.0, hy - 10.0], color=BORDER, linewidth=0.7)
        self.y = PAGE_H - MARGIN_T

    def _ensure_space(self, needed_pt: float) -> None:
        if self.y - needed_pt < MARGIN_B:
            self._new_page(is_cover=False)

    def build_cover(self) -> None:
        self._new_page(is_cover=True)
        assert self.ax is not None
        ax = self.ax

        # Top accent stripe
        ax.add_patch(Rectangle((0, PAGE_H - 12), PAGE_W, 12, facecolor=self.spec.accent, edgecolor="none"))

        # Classification pill
        pill_txt = sanitize_text(self.spec.classification.upper())
        pill_w = measure_pt(pill_txt, SANS, 7.6, "bold") + 22.0
        ax.add_patch(FancyBboxPatch(
            (MARGIN_L, PAGE_H - 76), pill_w, 20,
            boxstyle="round,pad=0.3,rounding_size=10",
            facecolor=WARM, edgecolor=self.spec.accent, linewidth=0.9,
        ))
        ax.text(
            MARGIN_L + 11.0, PAGE_H - 66, pill_txt,
            fontsize=7.6, fontfamily=SANS, fontweight="bold", color=self.spec.accent, va="center",
        )

        # Wordmark "Boletaria"
        ax.text(
            MARGIN_L, PAGE_H - 128, "Boletaria",
            fontsize=34, fontfamily=SERIF, fontweight="bold", color=INK, va="baseline",
        )
        ax.text(
            MARGIN_L, PAGE_H - 150, f"BASE DE CONOCIMIENTO PERSISTENTE  ·  DOSIER {self.spec.number}",
            fontsize=9.0, fontfamily=SANS, fontweight="bold", color=MOSS, va="baseline",
        )
        ax.plot([MARGIN_L, MARGIN_L + 120], [PAGE_H - 166, PAGE_H - 166], color=self.spec.accent, linewidth=2.2)

        # Hero title
        title_lines = wrap_text(self.spec.title, CONTENT_W, SERIF, 24.0, "bold")
        cy = PAGE_H - 210
        for ln in title_lines:
            ax.text(MARGIN_L, cy, ln, fontsize=24.0, fontfamily=SERIF, fontweight="bold", color=INK, va="top")
            cy -= 31.0

        # Subtitle
        cy -= 8.0
        sub_lines = wrap_text(self.spec.subtitle, CONTENT_W, SANS, 11.2, "normal")
        for ln in sub_lines:
            ax.text(MARGIN_L, cy, ln, fontsize=11.2, fontfamily=SANS, color=SOFT, va="top")
            cy -= 17.5

        # Optional illustration card
        if self.spec.hero_image and self.spec.hero_image.exists():
            try:
                img = mpimg.imread(str(self.spec.hero_image))
                ih, iw = img.shape[:2]
                box_h = 210.0
                box_w = min(CONTENT_W * 0.52, box_h * (iw / max(ih, 1)))
                img_x = MARGIN_L + (CONTENT_W - box_w) / 2.0
                img_y = cy - box_h - 18.0
                ax.imshow(img, extent=[img_x, img_x + box_w, img_y, img_y + box_h], zorder=2, aspect="auto")
                cy = img_y - 20.0
            except Exception:
                cy -= 18.0
        else:
            cy -= 24.0

        # Table of contents card on cover
        toc_h = 34.0 + len(self.spec.source_files) * 26.0 + 14.0
        toc_y = max(MARGIN_B + 74.0, cy - toc_h)
        ax.add_patch(FancyBboxPatch(
            (MARGIN_L, toc_y), CONTENT_W, toc_h,
            boxstyle="round,pad=0.3,rounding_size=8",
            facecolor=CARD, edgecolor=BORDER, linewidth=0.9,
        ))
        ax.text(
            MARGIN_L + 16, toc_y + toc_h - 18, "CONTENIDO DEL DOSIER",
            fontsize=8.2, fontfamily=SANS, fontweight="bold", color=MOSS, va="center",
        )
        ax.plot([MARGIN_L + 16, PAGE_W - MARGIN_R - 16], [toc_y + toc_h - 30, toc_y + toc_h - 30], color=BORDER, linewidth=0.6)
        item_y = toc_y + toc_h - 48
        for idx, (sec_title, src_path) in enumerate(self.spec.source_files, start=1):
            rel = src_path.relative_to(PROJECT_ROOT)
            ax.text(
                MARGIN_L + 16, item_y, f"{idx:02d}.  {sanitize_text(sec_title)}",
                fontsize=9.6, fontfamily=SANS, fontweight="bold", color=INK, va="center",
            )
            ax.text(
                PAGE_W - MARGIN_R - 16, item_y, str(rel),
                fontsize=7.4, fontfamily=MONO, color=MUTED, va="center", ha="right",
            )
            item_y -= 26.0

        # Cover footer metadata
        ax.plot([MARGIN_L, PAGE_W - MARGIN_R], [MARGIN_B + 36, MARGIN_B + 36], color=RULE, linewidth=0.7)
        ax.text(
            MARGIN_L, MARGIN_B + 18,
            f"Generado el {date.today().isoformat()}  ·  Repositorio boletus-madrid (rama dev)",
            fontsize=8.0, fontfamily=SANS, color=MUTED, va="center",
        )
        ax.text(
            PAGE_W - MARGIN_R, MARGIN_B + 18,
            "Boletaria · Inteligencia Artificial Aplicada al Monte",
            fontsize=8.0, fontfamily=SERIF, color=BOLETUS_BROWN, va="center", ha="right",
        )

    def render_section_banner(self, idx: int, title: str, rel_path: str) -> None:
        self.current_section = f"{idx:02d}. {title}"
        self._new_page(is_cover=False)
        assert self.ax is not None
        ax = self.ax
        bh = 56.0
        by = self.y - bh
        ax.add_patch(FancyBboxPatch(
            (MARGIN_L, by), CONTENT_W, bh,
            boxstyle="round,pad=0.3,rounding_size=6",
            facecolor=WARM, edgecolor=BORDER, linewidth=0.8,
        ))
        ax.add_patch(Rectangle((MARGIN_L, by), 4.5, bh, facecolor=self.spec.accent, edgecolor="none"))
        ax.text(
            MARGIN_L + 16, by + bh - 16, f"SECCION {idx:02d}  ·  {rel_path}",
            fontsize=7.5, fontfamily=MONO, color=MUTED, va="center",
        )
        ax.text(
            MARGIN_L + 16, by + 20, sanitize_text(title),
            fontsize=14.5, fontfamily=SERIF, fontweight="bold", color=INK, va="center",
        )
        self.y = by - 16.0

    def render_blocks(self, blocks: List[dict]) -> None:
        for blk in blocks:
            btype = blk["type"]
            if btype == "hr":
                self._ensure_space(16.0)
                assert self.ax is not None
                self.y -= 5.0
                self.ax.plot([MARGIN_L, PAGE_W - MARGIN_R], [self.y, self.y], color=BORDER, linewidth=0.7)
                self.y -= 9.0

            elif btype == "heading":
                lvl = blk["level"]
                txt = blk["text"]
                if lvl == 1:
                    size, fam, col, lead, top_pad, bot_pad = 14.0, SERIF, INK, 18.0, 12.0, 6.0
                elif lvl == 2:
                    size, fam, col, lead, top_pad, bot_pad = 11.8, SERIF, MOSS, 15.5, 11.0, 4.5
                elif lvl == 3:
                    size, fam, col, lead, top_pad, bot_pad = 10.0, SANS, BOLETUS_BROWN, 13.5, 8.5, 3.5
                else:
                    size, fam, col, lead, top_pad, bot_pad = 9.0, SANS, INK, 12.5, 6.5, 2.5

                lines = wrap_text(txt, CONTENT_W, fam, size, "bold")
                needed = top_pad + len(lines) * lead + bot_pad + 26.0  # widow protection
                self._ensure_space(needed)
                assert self.ax is not None
                self.y -= top_pad
                for ln in lines:
                    self.ax.text(MARGIN_L, self.y, ln, fontsize=size, fontfamily=fam, fontweight="bold", color=col, va="top")
                    self.y -= lead
                if lvl == 2:
                    self.ax.plot([MARGIN_L, MARGIN_L + 60], [self.y + 1.5, self.y + 1.5], color=self.spec.accent, linewidth=1.1)
                self.y -= bot_pad

            elif btype == "paragraph":
                txt = blk["text"]
                if not txt:
                    continue
                size, lead = 8.7, 12.6
                lines = wrap_text(txt, CONTENT_W, SANS, size)
                for ln in lines:
                    self._ensure_space(lead + 2.0)
                    assert self.ax is not None
                    self.ax.text(MARGIN_L, self.y, ln, fontsize=size, fontfamily=SANS, color=SOFT, va="top")
                    self.y -= lead
                self.y -= 5.0

            elif btype == "list_item":
                indent_px = blk["indent"] * 14.0
                bullet = sanitize_text(blk["bullet"])
                txt = blk["text"]
                size, lead = 8.6, 12.3
                bullet_w = max(14.0, measure_pt(bullet + " ", SANS, size, "bold") + 4.0)
                text_x = MARGIN_L + indent_px + bullet_w
                avail_w = CONTENT_W - indent_px - bullet_w
                lines = wrap_text(txt, avail_w, SANS, size)
                self._ensure_space(lead * min(len(lines), 2) + 2.0)
                for li, ln in enumerate(lines):
                    self._ensure_space(lead + 1.0)
                    assert self.ax is not None
                    if li == 0:
                        self.ax.text(
                            MARGIN_L + indent_px, self.y, bullet,
                            fontsize=size, fontfamily=SANS, fontweight="bold", color=self.spec.accent, va="top",
                        )
                    self.ax.text(text_x, self.y, ln, fontsize=size, fontfamily=SANS, color=SOFT, va="top")
                    self.y -= lead
                self.y -= 2.5

            elif btype == "quote":
                txt = blk["text"]
                if not txt:
                    continue
                size, lead = 8.4, 12.2
                pad_x, pad_y = 12.0, 8.0
                lines = wrap_text(txt, CONTENT_W - pad_x * 2 - 4.0, SANS, size)
                box_h = len(lines) * lead + pad_y * 2
                if box_h > PAGE_H - MARGIN_T - MARGIN_B - 20:
                    # Fallback chunked rendering for giant quotes
                    for ln in lines:
                        self._ensure_space(lead + 2.0)
                        assert self.ax is not None
                        self.ax.text(MARGIN_L + 10, self.y, ln, fontsize=size, fontfamily=SANS, color=SOFT, va="top")
                        self.y -= lead
                    self.y -= 6.0
                    continue
                self._ensure_space(box_h + 8.0)
                assert self.ax is not None
                by = self.y - box_h
                self.ax.add_patch(FancyBboxPatch(
                    (MARGIN_L, by), CONTENT_W, box_h,
                    boxstyle="round,pad=0.2,rounding_size=4",
                    facecolor=WARM, edgecolor=BORDER, linewidth=0.6,
                ))
                self.ax.add_patch(Rectangle((MARGIN_L, by), 3.2, box_h, facecolor=MOSS, edgecolor="none"))
                ty = self.y - pad_y
                for ln in lines:
                    self.ax.text(MARGIN_L + pad_x + 2, ty, ln, fontsize=size, fontfamily=SANS, color=INK, va="top")
                    ty -= lead
                self.y = by - 8.0

            elif btype == "code":
                raw_lines = blk["lines"]
                size, lead = 7.0, 9.8
                pad_x, pad_y = 9.0, 6.5
                max_code_w = CONTENT_W - pad_x * 2
                wrapped: List[str] = []
                for cl in raw_lines:
                    clean_cl = sanitize_text(cl.replace("\t", "  "))
                    if not clean_cl:
                        wrapped.append("")
                    else:
                        wrapped.extend(wrap_text(clean_cl, max_code_w, MONO, size))
                # Render in chunks that fit comfortably on pages
                idx = 0
                while idx < len(wrapped):
                    avail = self.y - MARGIN_B - pad_y * 2 - 6.0
                    max_fit = int(avail // lead)
                    if max_fit < 3:
                        self._new_page(is_cover=False)
                        avail = self.y - MARGIN_B - pad_y * 2 - 6.0
                        max_fit = max(3, int(avail // lead))
                    chunk = wrapped[idx : idx + max_fit]
                    idx += len(chunk)
                    box_h = len(chunk) * lead + pad_y * 2
                    assert self.ax is not None
                    by = self.y - box_h
                    self.ax.add_patch(FancyBboxPatch(
                        (MARGIN_L, by), CONTENT_W, box_h,
                        boxstyle="round,pad=0.2,rounding_size=4",
                        facecolor=CODE_BG, edgecolor=BORDER, linewidth=0.55,
                    ))
                    ty = self.y - pad_y
                    for ln in chunk:
                        self.ax.text(MARGIN_L + pad_x, ty, ln, fontsize=size, fontfamily=MONO, color=INK, va="top")
                        ty -= lead
                    self.y = by - 7.0

            elif btype == "table":
                self._render_table(blk["headers"], blk["rows"])

    def _render_table(self, headers: List[str], rows: List[List[str]]) -> None:
        ncols = max(1, len(headers))
        size = 7.5 if ncols <= 4 else (6.9 if ncols <= 6 else 6.2)
        lead = size + 2.8
        pad_x = 5.0
        pad_y = 4.2

        # Compute proportional column widths from content length
        weights = []
        for c in range(ncols):
            col_lens = [len(headers[c])] + [len(r[c]) for r in rows[:25] if c < len(r)]
            p80 = sorted(col_lens)[int(0.8 * (len(col_lens) - 1))] if col_lens else 8
            weights.append(max(6.0, min(float(p80), 42.0)))
        total_w = sum(weights) or 1.0
        col_ws = [CONTENT_W * (w / total_w) for w in weights]
        # Enforce minimum readable column width
        min_col = max(38.0, CONTENT_W / (ncols * 2.1))
        col_ws = [max(min_col, w) for w in col_ws]
        scale = CONTENT_W / sum(col_ws)
        col_ws = [w * scale for w in col_ws]

        def _layout_row(cells: List[str], bold: bool) -> Tuple[float, List[List[str]]]:
            wrapped_cols = []
            max_lines = 1
            for c in range(ncols):
                txt = cells[c] if c < len(cells) else ""
                wlines = wrap_text(txt, max(18.0, col_ws[c] - pad_x * 2), SANS, size, "bold" if bold else "normal")
                wrapped_cols.append(wlines)
                max_lines = max(max_lines, len(wlines))
            return max_lines * lead + pad_y * 2, wrapped_cols

        hdr_h, hdr_wrapped = _layout_row(headers, bold=True)

        def _draw_row(row_h: float, wrapped_cols: List[List[str]], bg: str, fg: str, bold: bool) -> None:
            assert self.ax is not None
            ry = self.y - row_h
            self.ax.add_patch(Rectangle((MARGIN_L, ry), CONTENT_W, row_h, facecolor=bg, edgecolor=BORDER, linewidth=0.5))
            cx = MARGIN_L
            for c in range(ncols):
                if c > 0:
                    self.ax.plot([cx, cx], [ry, self.y], color=BORDER, linewidth=0.45)
                ty = self.y - pad_y
                for ln in wrapped_cols[c]:
                    self.ax.text(
                        cx + pad_x, ty, ln,
                        fontsize=size, fontfamily=SANS, fontweight="bold" if bold else "normal",
                        color=fg, va="top",
                    )
                    ty -= lead
                cx += col_ws[c]
            self.y = ry

        # Ensure header + at least first data row fit
        first_h = _layout_row(rows[0], False)[0] if rows else 0.0
        self._ensure_space(hdr_h + first_h + 6.0)
        _draw_row(hdr_h, hdr_wrapped, MOSS, "#FFFFFF", True)

        for r_idx, r in enumerate(rows):
            rh, rwrap = _layout_row(r, False)
            if self.y - rh < MARGIN_B:
                self._new_page(is_cover=False)
                _draw_row(hdr_h, hdr_wrapped, MOSS, "#FFFFFF", True)
            bg = CARD if r_idx % 2 == 0 else "#F7F5EE"
            _draw_row(rh, rwrap, bg, SOFT, False)

        self.y -= 9.0

    def save(self, out_path: Path) -> int:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        total_pages = len(self.pages)
        with PdfPages(out_path) as pdf:
            for p_idx, (fig, ax, is_cover) in enumerate(self.pages, start=1):
                if not is_cover:
                    fy = 26.0
                    ax.plot([MARGIN_L, PAGE_W - MARGIN_R], [fy + 11.0, fy + 11.0], color=BORDER, linewidth=0.6)
                    ax.text(
                        MARGIN_L, fy,
                        f"Boletaria · {sanitize_text(self.spec.classification)}",
                        fontsize=7.2, fontfamily=SANS, color=MUTED, va="center",
                    )
                    ax.text(
                        PAGE_W - MARGIN_R, fy,
                        f"Página {p_idx} / {total_pages}",
                        fontsize=7.4, fontfamily=SANS, fontweight="bold", color=INK, va="center", ha="right",
                    )
                pdf.savefig(fig, facecolor=BG)
                plt.close(fig)
        return total_pages


def generate_dossier(spec: DossierSpec, out_dir: Path) -> Tuple[Path, int]:
    builder = EditorialPDFBuilder(spec)
    builder.build_cover()
    for idx, (sec_title, src_path) in enumerate(spec.source_files, start=1):
        md_text = src_path.read_text(encoding="utf-8")
        rel = str(src_path.relative_to(PROJECT_ROOT))
        builder.render_section_banner(idx, sec_title, rel)
        blocks = parse_markdown_blocks(md_text)
        builder.render_blocks(blocks)
    out_path = out_dir / spec.filename
    pages = builder.save(out_path)
    return out_path, pages


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Boletaria persistent knowledge base PDFs.")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--only", type=str, default="", help="Optional dossier number filter, e.g. '01,05'")
    args = parser.parse_args()

    selected = DOSSIERS
    if args.only:
        wanted = {x.strip().zfill(2) for x in args.only.split(",") if x.strip()}
        selected = [d for d in DOSSIERS if d.number in wanted]

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for spec in selected:
            out_path, npages = generate_dossier(spec, args.out_dir)
            size_kb = out_path.stat().st_size / 1024.0
            print(f"[OK] {out_path.name:56s}  {npages:2d} págs  ({size_kb:6.1f} KB)")

    glyph_warns = [w for w in caught if "missing from current font" in str(w.message).lower()]
    if glyph_warns:
        print(f"[WARN] {len(glyph_warns)} missing-glyph warnings detected:")
        for w in glyph_warns[:10]:
            print("  -", w.message)
        return 1
    print("0 missing-glyph warnings.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
