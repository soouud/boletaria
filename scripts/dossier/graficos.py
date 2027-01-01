"""Gráficos del dosier: barras horizontales en SVG, cada una con su nombre y su cifra.

Un solo tipo de gráfico en todo el documento, para que se lea siempre igual. El color
dice de quién es la barra y nunca es la única pista: el nombre va al lado.

    nuestro     Boletaria hoy
    rival       aquello con lo que se compara (un calendario, otro modelo…)
    antes       la versión anterior o «sin corregir»

Terracota y azul pasan la prueba de daltonismo sobre blanco (ΔE 16,6).
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from html import escape

COLORES = {"nuestro": "#C96442", "rival": "#2A7AB0", "antes": "#B9B4A8"}
TINTA, SUAVE, LINEA = "#191918", "#5F5C55", "#E5E1D6"


def numero(v: float, decimales: int = 0) -> str:
    """Número a la española: 1.335 y 2,7. La mitad redondea hacia arriba (76,5 → 77)."""
    q = Decimal(str(v)).quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP)
    return f"{q:,}".translate(str.maketrans(",.", ".,"))


def barras(grupos, *, base=0.0, tope=None, decimales=0, unidad="", marca=None,
           ancho=658, etiqueta=190, alto_barra=17):
    """`grupos`: [(título o None, [(nombre, valor, tipo[, (bajo, alto)]), …]), …]

    `base` es donde nacen las barras. En los aciertos vale 50, que es echar una
    moneda al aire, y `marca` escribe qué significa ese punto.
    """
    valores = [f[3][1] if len(f) > 3 and f[3] else f[1] for _, fs in grupos for f in fs]
    tope = tope if tope is not None else max(valores) * 1.02
    x0, x1 = etiqueta + 12, ancho - 62
    esc = lambda v: x0 + (min(max(v, base), tope) - base) / (tope - base) * (x1 - x0)
    y, piezas = 4, []
    if marca:
        piezas.append(f'<text x="{x0}" y="12" font-size="11" fill="{SUAVE}">{escape(marca)}</text>')
        y = 22
    for titulo, filas in grupos:
        if titulo:
            piezas.append(f'<text x="0" y="{y + 13}" font-size="12.5" font-weight="600" fill="{TINTA}">'
                          f'{escape(titulo)}</text>')
            y += 21
        arriba = y
        for fila in filas:
            nombre, v, tipo = fila[:3]
            margen = fila[3] if len(fila) > 3 else None
            w = max(esc(v) - x0, 1.5)
            r = min(4, w / 2)
            fuerte = "600" if tipo == "nuestro" else "400"
            piezas.append(f'<text x="{etiqueta}" y="{y + 13}" text-anchor="end" font-size="12.5" '
                          f'font-weight="{fuerte}" fill="{TINTA}">{escape(nombre)}</text>')
            piezas.append(f'<path d="M{x0} {y} h{w - r:.1f} q{r} 0 {r} {r} v{alto_barra - 2 * r} q0 {r} -{r} {r} '
                          f'h-{w - r:.1f} z" fill="{COLORES[tipo]}"/>')
            fin = x0 + w
            if margen:
                a, b, m = esc(margen[0]), esc(margen[1]), y + alto_barra / 2
                piezas.append(f'<path d="M{a:.1f} {m} H{b:.1f} M{a:.1f} {m - 4} v8 M{b:.1f} {m - 4} v8" '
                              f'stroke="{TINTA}" stroke-width="1.3" fill="none"/>')
                fin = max(fin, b)
            piezas.append(f'<text x="{fin + 7:.1f}" y="{y + 13}" font-size="13" font-weight="600" '
                          f'fill="{TINTA}">{numero(v, decimales)}{escape(unidad)}</text>')
            y += alto_barra + 5
        piezas.append(f'<path d="M{x0} {arriba - 3} V{y - 2}" stroke="{SUAVE}" stroke-width="1"/>')
        y += 9
    alto = y - 8
    return (f'<svg viewBox="0 0 {ancho} {alto}" width="{ancho}" height="{alto}" role="img" '
            f'font-family="Inter, sans-serif">{"".join(piezas)}</svg>')


def figura(titulo: str, svg: str, pie: str = "") -> str:
    pie = f"<p class='pie'>{pie}</p>" if pie else ""
    return f"<figure><figcaption>{titulo}</figcaption>{svg}{pie}</figure>"


def paneles(*pares) -> str:
    """Varios gráficos pequeños en fila, cada uno con su unidad y su escala."""
    celdas = "".join(f"<div><h4>{t}</h4>{svg}</div>" for t, svg in pares)
    return f"<div class='paneles n{len(pares)}'>{celdas}</div>"


def tabla(cabecera, filas, *, numericas=True, clase="") -> str:
    th = "".join(f"<th>{c}</th>" for c in cabecera)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in f) + "</tr>" for f in filas)
    return f"<table class='{'num ' if numericas else ''}{clase}'><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>"
