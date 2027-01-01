#!/usr/bin/env python3
"""Genera el dosier técnico: `web/docs/boletaria_dosier_tecnologia.pdf`.

Un único documento con todos los estudios y su resultado vigente. Sustituye a los dos
dosieres de diciembre de 2026.

    python3 scripts/generate_dossier.py            # escribe el PDF
    python3 scripts/generate_dossier.py --html x   # deja también el HTML, para mirarlo

El texto y las cifras están en `scripts/dossier/estudios.py`, los gráficos en
`graficos.py` y el aspecto en `estilo.css`. Casi todas las cifras se leen de
`data/validation/*.json`: si se repite un estudio, basta con volver a generar.

Necesita Chrome o Chromium. Con `pypdf` instalado, el índice lleva además el número de
página de cada estudio.
"""
from __future__ import annotations

import argparse
import base64
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PIEZAS = Path(__file__).resolve().parent / "dossier"
SALIDA = RAIZ / "web" / "docs" / "boletaria_dosier_tecnologia.pdf"
FECHA = "enero de 2027"
sys.path.insert(0, str(PIEZAS))

from estudios import CAPITULOS, EMPATE, HECHO, NO, PARTE, SI  # noqa: E402
from graficos import COLORES, tabla  # noqa: E402

SELLOS = {SI: "✓ Demostrado", HECHO: "✓ Hecho", PARTE: "½ En parte", EMPATE: "= Empate", NO: "✕ No demostrado"}


def _sello(v):
    return f'<span class="sello {v.lower().replace(" ", "-")}">{SELLOS[v]}</span>'


def _datos(ruta: Path, tipo: str) -> str:
    return f"data:{tipo};base64,{base64.b64encode(ruta.read_bytes()).decode()}"


def _estilo(pie: str = f"Boletaria · Dosier técnico · {FECHA}") -> str:
    css = (PIEZAS / "estilo.css").read_text(encoding="utf-8").replace("PIE_DE_PAGINA", pie)
    f = PIEZAS / "fonts"
    for clave, nombre in (("NEWSREADER_ITALICA", "newsreader-latin-wght-italic"), ("NEWSREADER", "newsreader-latin-wght-normal"),
                          ("INTER_ITALICA", "inter-latin-wght-italic"), ("INTER", "inter-latin-wght-normal")):
        css = css.replace(f"url({clave})", f"url({_datos(f / (nombre + '.woff2'), 'font/woff2')})")
    return css


def _portada(n: int) -> str:
    dibujo = _datos(RAIZ / "web" / "images" / "boletus_cientifico.png", "image/png")
    return f"""<section class="portada"><div class="marca">Boletaria</div><img src="{dibujo}" alt="">
<h1>Dosier técnico</h1><p class="bajada">Todos los estudios que hay detrás de la app, con su resultado de hoy: qué está
demostrado, qué no y qué falta por comprobar.</p>
<div class="datos"><div><b>{n}</b><span>estudios</span></div><div><b>10</b><span>comarcas</span></div>
<div><b>6</b><span>setas</span></div><div><b>{FECHA.capitalize()}</b><span>sustituye a los dos anteriores</span></div></div></section>"""


ESENCIAL = f"""<section class="capitulo" id="esencial"><header><h2>Lo esencial</h2>
<p>Boletaria puntúa las condiciones de cada ladera para seis setas: el bosque, la época y el tiempo de las últimas
semanas. Es una orientación, no una promesa.</p></header>
<div class="tres">
<section>{_sello(SI)}<ul>
<li><b>El tiempo medido en la sierra es mejor que el estimado.</b> Con varias estaciones, la lluvia se equivoca un 19 % menos.</li>
<li><b>Sabe algo de si el año viene bueno.</b> Acierta entre 60 y 69 de cada 100 veces, según la seta. Un calendario, 53.</li>
<li><b>El níscalo, la seta de cardo y los boletus aciertan más que con las primeras fórmulas.</b> Y se sostiene con
1.577 citas de 1975 a 2009 que no se habían usado.</li>
<li><b>Avisa de casi el doble de heladas</b> que una previsión general: 60 de cada 100 frente a 34.</li></ul></section>
<section>{_sello(EMPATE)}<ul>
<li><b>La temporada la acierta igual que un calendario.</b> Con los boletus, 77 frente a 76 de cada 100. Lo que añade el
tiempo es el año.</li>
<li><b>El sitio lo acierta mejor que al azar, pero no mejor que otro buen bosque.</b></li></ul></section>
<section>{_sello(NO)}<ul>
<li><b>El rincón exacto.</b> Donde se pudo comprobar, en dos cotos de Navarra, salió una moneda al aire.</li>
<li><b>Descubrir setales nuevos</b> a partir de los tuyos.</li>
<li><b>Que una seta se pueda comer.</b> Vision no sirve para eso y no reconoce las <i>Amanitas</i> mortales.</li></ul></section>
</div>
<div class="aviso"><b>Nadie ha salido al monte a comprobarlo todavía.</b> Todo se ha medido con citas de aficionados y con
cosechas de parcelas científicas. La primera prueba de verdad será la beta de la primavera de 2027, y la segunda, el
otoño de 2027.</div>
</section>
<section class="capitulo" id="leer"><header><h2>Cómo leer este dosier</h2></header>
<p>Los estudios se cuentan en el mismo orden: por qué se miró, qué se hizo paso a paso, qué salió, qué cambió en la
app y hasta dónde llega. Con leer la pregunta y la frase de debajo ya se sabe el resultado.</p>
<h3 class="suelto">Cómo se hace un examen, con un ejemplo</h3>
<ol class="pasos">
<li>Alguien apuntó un boletus en un monte de Segovia un 18 de octubre. Eso es <b>una cita</b>: dice dónde y cuándo hubo una seta.</li>
<li>Se busca otro día con el que compararlo. Para examinar <b>la temporada</b>, un día en que otros buscaban setas por allí. Para
examinar <b>el año</b>, ese mismo 18 de octubre, pero de otro año.</li>
<li>Se le dan a la app los dos días sin decirle cuál es el bueno, y se mira a cuál le pone más nota.</li>
<li>Se repite con cientos de citas. Si la app elige bien 77 veces de cada 100, aquí se escribe <b>«77 de cada 100»</b>.</li>
</ol>
<p>Si acertara siempre sería 100. Echando una moneda al aire sale 50. En los artículos científicos esto se llama AUC, y 77 se
escribe 0,77. <b>Cada examen se hace con años que el modelo no ha visto.</b> Siempre que se pudo, lo que hacía falta para
aprobar se escribió antes de mirar el resultado.</p>
<h3 class="suelto">Palabras que salen mucho</h3>
<ul>
<li><b>Fórmula:</b> reglas escritas a mano, como «si ha llovido mucho, sube la nota».</li>
<li><b>Modelo que aprende:</b> un programa que saca sus propias reglas mirando cientos de citas y el tiempo que hizo antes de cada una.</li>
<li><b>Un calendario:</b> el rival más sencillo. Solo sabe en qué fechas suelen salir. Si no se le gana, el tiempo no aporta nada.</li>
<li><b>Cosechas:</b> setas pesadas cada semana en parcelas científicas. Dicen cuántas hay, aunque no vaya nadie a buscarlas.</li>
<li><b>Margen de error:</b> entre qué dos valores está el resultado de verdad. Con pocas citas, es ancho.</li>
</ul>
<h3 class="suelto">Colores y sellos</h3>
<div class="leyenda"><span><i style="background:{COLORES['nuestro']}"></i>Boletaria hoy</span>
<span><i style="background:{COLORES['rival']}"></i>El rival</span>
<span><i style="background:{COLORES['antes']}"></i>Antes, o sin corregir</span>
<span><b>├─┤</b> Margen de error</span></div>
<div class="sellos">{_sello(SI)}<span>La mejora se mantiene contando el margen de error.</span>
{_sello(PARTE)}<span>Una parte se cumple y otra no. Se dice cuál.</span>
{_sello(EMPATE)}<span>No se distingue de la alternativa.</span>
{_sello(NO)}<span>Se probó y no salió, o no hay datos para saberlo.</span>
{_sello(HECHO)}<span>Trabajo terminado y comprobado. No es una medida de acierto.</span></div></section>"""

CAMBIOS = """<section class="capitulo seguido" id="cambios"><header><h2>Qué ya no decimos</h2>
<p>Los dosieres de diciembre de 2026 tenían cifras que se han corregido al revisarlas.</p></header>""" + tabla(
    ("Antes decíamos", "Hoy decimos", "Por qué"), (
        ("Acierta 79 u 80 de cada 100, el mejor resultado", "77 en la temporada de los boletus, igual que un calendario (76)",
         "Era una pregunta fácil: distinguir octubre de enero. En ella un calendario saca 86 y el modelo de entonces, 77"),
        ("Casi la mitad de error en el mapa (−48 %)", "Un 16 % menos", "Se comparaba con un mapa hecho con las mismas estaciones que usa la app"),
        ("Un 59 % más de heladas", "60 de cada 100, antes 34", "Era la mejora de un índice, no de heladas avisadas"),
        ("Supera a los modelos del mundo", "Mejora a la previsión convencional con cinco días o más", "El mejor modelo público llega casi igual"),
        ("94 % de las grandes floradas detectadas", "Retirada", "Nadie comprobó ninguna florada. Era la app comparada consigo misma"),
        ("Vision descarta el 99,5 % de las tóxicas", "4 fallos en 585 fotos, y solo entre las que conoce",
         "No se decía que no reconoce las <i>Amanitas</i> mortales"),
        ("Tus coordenadas nunca salen de tu móvil", "Se guardan en tu cuenta y no se comparten", "Era falso: se guardan en el servidor"),
        ("Un sistema detecta los hallazgos falsos", "Retirada", "Al medirlo, no los distingue"),
        ("La app aprende entre todos sin compartir datos", "Estudiado y no activado", "Hoy no mejoraría nada"),
        ("Mucha gente baja la nota del mapa", "La afluencia va aparte", "No hay datos de que haya menos setas"),
    ), numericas=False, clase="larga") + """
<h3 class="suelto">Estudios antiguos que han sido sustituidos</h3>""" + tabla(("Estudio", "Lo sustituye"), (
    ("Corregir la previsión con una sola estación por comarca", "Varias estaciones (estudio 2)"),
    ("Comparación de ocho modelos con 91 citas de Madrid", "Comparación con 1.784 citas de toda España (estudio 11)"),
    ("Qué pieza de la fórmula aporta más, con 91 citas", "Fórmula corregida y mezclada (estudio 13)"),
    ("«Choque de frío» después de la lluvia como disparador", "No se encontró respaldo (estudio 9)"),
    ("Cuánto mejora el mapa con 64 hallazgos propios", "Los setales de 63 personas, en orden (estudio 31)"),
    ("Afluencia calculada con diez aparcamientos", "1.241 visitas reales (estudio 30)"),
    ("Vision 1.0", "Vision 2.0 (estudio 34)")), numericas=False) + "</section>"

CIERRE = """<section class="capitulo seguido" id="falta"><header><h2>Qué falta por comprobar</h2>
<p>Por orden de importancia.</p></header>
<ol>
<li><b>Salir al monte.</b> Anotar también los días en que no se encuentra nada. Es lo único que puede demostrar el sitio.</li>
<li><b>La beta de la primavera de 2027.</b> Comparar cada hallazgo y cada «no encontré nada» con lo que dijo la app ese día.</li>
<li><b>El otoño de 2027.</b> Será el próximo examen que ningún modelo ha visto.</li>
<li><b>Las setas peligrosas.</b> Que un micólogo revise la lista y los avisos, y que Vision aprenda las <i>Amanitas</i> mortales.</li>
<li><b>Con previsión, no con tiempo ya pasado.</b> Casi todos los exámenes usan el tiempo que hizo. Con la previsión a diez
días se acertará menos, y falta medir cuánto.</li>
<li><b>Los permisos.</b> Confirmarlos con los ayuntamientos antes de cada otoño, sobre todo en las dos comarcas nuevas.</li>
<li><b>La base de Vision.</b> Cambiarla por una que permita uso comercial antes de cobrar por ella.</li>
</ol>
<h3 class="suelto">Límites que conviene tener presentes</h3>
<ul>
<li>Las citas las apuntan aficionados. Un calendario juega con ventaja, porque sabe cuándo salen las setas y también
cuándo sale la gente a buscarlas.</li>
<li>El centro de España se ha mirado muchas veces mientras se comparaban métodos. Por eso pesan más las citas de fuera,
las antiguas y las cosechas.</li>
<li>El mapa dibuja cuadros de 50 o 75 metros, pero el tiempo no se conoce con ese detalle. La finura es del relieve y del
bosque.</li>
<li>Las notas son orientativas. Los permisos no.</li></ul>
<h3 class="suelto">De dónde salen los datos</h3>
<p>De estaciones meteorológicas oficiales, mapas públicos de relieve, bosque, suelo e incendios, normas y ordenanzas de
recolección, citas abiertas de setas y partes públicos de cosechas. La lista completa, con sus autores y licencias, está
en el <b>Aviso legal</b> de la web.</p>
<h3 class="suelto">Para leer más</h3>
<ul>
<li>Alday y otros (2017). La lluvia y el año mandan en la producción de setas de los pinares catalanes. doi.org/10.1038/srep45824</li>
<li>Capinha (2019). Predecir el calendario de las setas con citas de aficionados. doi.org/10.1007/s00484-019-01714-0</li>
<li>Estudio de cinco años sobre colmenillas en Misuri (2007). doi.org/10.1016/j.mycres.2007.01.007</li></ul></section>"""


def construir_html(paginas: dict | None = None) -> str:
    """El documento entero. `paginas` es {ancla: número} para el índice."""
    paginas = paginas or {}
    n, cuerpo, indice = 0, [], []
    for i, (titulo, bajada, entrada, estudios, antes) in enumerate(CAPITULOS, 1):
        indice.append(f'<tr class="grupo"><td colspan="4">{titulo}</td><td></td></tr>')
        trozos = []
        for e in estudios():
            n += 1
            ancla = f"e{n}"
            trozos.append(f'<article class="estudio" id="{ancla}"><div class="cab"><span class="n">{n}</span>'
                          f'<h3>{e["pregunta"]}</h3>{_sello(e["veredicto"])}</div><p class="resp">{e["respuesta"]}</p>'
                          f'<div class="cuerpo">{e["cuerpo"]}</div></article>')
            indice.append(f'<tr><td>{n}</td><td><a href="#{ancla}">{e["pregunta"]}</a></td><td>{e["resumen"]}</td>'
                          f'<td>{_sello(e["veredicto"])}</td><td>{paginas.get(ancla, "")}</td></tr>')
        extra = f'<div class="tras-tabla">{antes()}</div>' if antes else ""
        sigue = " seguido" if i == len(CAPITULOS) else ""
        cuerpo.append(f'<section class="capitulo{sigue}" id="c{i}"><header><h2>{titulo}</h2><p>{bajada}</p></header>'
                      f'<p class="entrada">{entrada}</p>{extra}{"".join(trozos)}</section>')
    tabla_indice = ('<section class="capitulo" id="indice"><header><h2>Todos los estudios</h2>'
                    f'<p>{n} estudios hechos entre diciembre de 2026 y {FECHA}.</p></header><table class="indice"><colgroup><col style="width:26px"><col style="width:43%">'
                    '<col><col style="width:106px"><col style="width:34px"></colgroup><thead><tr><th></th>'
                    '<th>Pregunta</th><th>Resultado de hoy</th><th></th><th>Pág.</th></tr></thead><tbody>'
                    + "".join(indice) + "</tbody></table></section>")
    return (f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Boletaria · Dosier técnico · {FECHA}</title>'
            f"<style>{_estilo()}</style></head><body>{_portada(n)}{ESENCIAL}{tabla_indice}{''.join(cuerpo)}{CAMBIOS}{CIERRE}"
            "</body></html>")


def _navegador() -> str:
    for c in (os.environ.get("CHROME"), "/opt/pw-browsers/chromium", "google-chrome", "chromium", "chromium-browser",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        ruta = c and shutil.which(c)
        if ruta:
            return ruta
    sys.exit("Hace falta Chrome o Chromium. Si está en otro sitio, indícalo con la variable CHROME.")


def imprimir(html: str, salida: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        origen = Path(tmp) / "dosier.html"
        origen.write_text(html, encoding="utf-8")
        subprocess.run([_navegador(), "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                        "--virtual-time-budget=5000", f"--user-data-dir={tmp}/perfil", f"--print-to-pdf={salida}",
                        origen.as_uri()], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _paginas(pdf: Path) -> dict:
    try:
        from pypdf import PdfReader
    except ImportError:
        print("Sin pypdf: el índice sale sin números de página.")
        return {}
    lector = PdfReader(str(pdf))
    return {k.lstrip("/"): lector.get_destination_page_number(d) + 1 for k, d in lector.named_destinations.items()
            if re.fullmatch(r"/?e\d+", k)}


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--salida", type=Path, default=SALIDA)
    a.add_argument("--html", type=Path, help="guardar también el HTML aquí")
    o = a.parse_args()
    imprimir(construir_html(), o.salida)
    html = construir_html(_paginas(o.salida))
    imprimir(html, o.salida)
    if o.html:
        o.html.write_text(html, encoding="utf-8")
    print(f"{o.salida}  {o.salida.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
