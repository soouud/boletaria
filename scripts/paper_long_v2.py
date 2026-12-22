#!/usr/bin/env python3
"""Orchestrator for the 26-page Boletaria Long Technical Paper (v2.0/V3)."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

import paper_plots_v2 as pp2
import paper_long_part1_v2 as p1
import paper_long_part2_v2 as p2


def build_long_paper_v2(
    gp,
    data: Dict[str, object],
    pdf_path: Path,
    preview_dir: Optional[Path] = None,
    edition: str = "public",
) -> None:
    """Build the 26-page scientific monograph (zero filler, deeply argued, IP-safe in public)."""
    gp.ACTIVE_EDITION = edition
    total_pages = gp.LONG_TOTAL_PAGES  # 26

    pages = []
    pages.extend(p1.build_long_part1(gp, pp2, data, edition=edition, total_pages=total_pages))
    pages.extend(p2.build_long_part2(gp, pp2, data, edition=edition, total_pages=total_pages))

    if len(pages) != total_pages:
        raise RuntimeError(f"Expected {total_pages} long paper pages, got {len(pages)}")

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(str(pdf_path)) as pdf:
        meta = pdf.infodict()
        if edition == "public":
            meta["Title"] = f"Boletáculo®, nuestro motor basado en IA — Informe científico técnico ({total_pages} págs.)"
            meta["Author"] = gp.AUTHOR_OFFICIAL
            meta["Subject"] = (
                "Boletaria Studio / Boletáculo®: cartografía 3D en 8 comarcas (4 provincias), "
                "Motor Meteorológico de Montaña, Boletáculo® Vision v2.0 y aprendizaje federado privado"
            )
        else:
            meta["Title"] = f"Boletáculo®, nuestro motor basado en IA — Paper científico completo NDA ({total_pages} págs.)"
            meta["Author"] = gp.AUTHOR_OFFICIAL
            meta["Subject"] = (
                "CONFIDENCIAL NDA · Boletáculo® v0.0–v1.0–Vision v2.0: 8 comarcas, Motor Meteorológico V3 "
                "(AEMET 8 est. + AIFS/IFS + Foehn + inversión térmica), Vision v2.0 (10.997 imgs, 1,6 MB) y DP-FedAvg"
            )
        for i, fig_p in enumerate(pages, start=1):
            gp._sanitize_figure_for_public(fig_p)
            pdf.savefig(fig_p, facecolor=gp.BG)
            if preview_dir is not None:
                preview_dir.mkdir(parents=True, exist_ok=True)
                fig_p.savefig(preview_dir / f"page_{i}.png", dpi=150, facecolor=gp.BG)
            plt.close(fig_p)
    print(f"Long PDF generated [{edition}] ({len(pages)} pages, {pdf_path.stat().st_size // 1024} KB): {pdf_path}")
