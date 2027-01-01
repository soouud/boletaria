#!/usr/bin/env python3
"""Genera el plan de negocio: `docs/knowledge/pdfs/Boletaria_06_Plan_de_Negocio.pdf`.

Las cuentas están en `docs/knowledge/economics/PLAN_NUMEROS.xlsx`. Para cambiar el plan:

    1. Cambia las celdas amarillas de «Supuestos», guarda y cierra.
    2. python3 scripts/generate_business_plan.py

El programa lee esas celdas, hace la cuenta por su lado y la compara con la de la hoja. Si
no coinciden, se para. Después escribe `plan_numeros.json`, con el que una prueba vigila que
la página de inversores diga lo mismo, y el PDF.

Necesita Chrome o Chromium y `openpyxl`. Es un documento interno: no va en `web/docs`.

Sustituye al plan de 12 páginas de 2026, que contaba con una ronda de 298.000 €, clientes
de empresa y servidores en Amazon.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_dossier import _datos, _estilo, imprimir  # noqa: E402
from graficos import COLORES, barras, desvios, figura, lineas, numero, tabla  # noqa: E402

ECONOMIA = RAIZ / "docs" / "knowledge" / "economics"
HOJA, NUMEROS = ECONOMIA / "PLAN_NUMEROS.xlsx", ECONOMIA / "plan_numeros.json"
SALIDA = RAIZ / "docs" / "knowledge" / "pdfs" / "Boletaria_06_Plan_de_Negocio.pdf"
FECHA = "enero de 2027"
ESCENARIOS = ("Prudente", "Central", "Bueno")

# ── Las cuentas ──────────────────────────────────────────────────────────────

CELDAS = dict(pro="B15", fundadores="B16", plazas="B17", pase="B18", eligen_pase_2027="B19", eligen_pase="B20", por_web="B21",
              iva="B22", web_variable="B23", web_fija="B24", tienda="B25", captar="B26", servidores_beta="B29", servidores="B30",
              extra_activo="B31", activos="B32", meses_2027="B33", paga_autonomo="B34", autonomo_reducido="B35", autonomo="B36",
              meses_reducidos_2029="B37", gestoria="B38", seguro="B39", legal="B40", irpf="B41")


def leer_hoja(ruta: Path = HOJA):
    """Los supuestos (celdas amarillas) y los resultados que da la propia hoja."""
    from openpyxl import load_workbook
    libro = load_workbook(ruta, data_only=True)
    h, r = libro["Supuestos"], libro["Recolector+"]
    s = {k: h[c].value for k, c in CELDAS.items()}
    s["otono"] = [h[f"{c}12"].value for c in "BCD"]
    s["escenarios"] = {n: {"registrados": [h[f"{c}{f}"].value for f in (5, 6, 7)], "pagan": h[f"{c}8"].value, "repiten": h[f"{c}9"].value}
                       for n, c in zip(ESCENARIOS, "BCD")}
    s["consulta"] = (r["B4"].value * r["B13"].value + r["B5"].value * r["C13"].value) / 1e6 / r["B6"].value
    s["consultas_cliente"], s["consultas_registrado"] = r["B8"].value, r["B9"].value
    res, eq = libro["Resumen"], libro["Punto de equilibrio"]
    de_la_hoja = {n: [res[f"{c}{f}"].value for f in (6, 7, 8, 9, 10, 11)] for n, c in zip(ESCENARIOS, "BCD")}
    de_la_hoja["equilibrio"] = [eq[f"C{f}"].value for f in (7, 8, 9)]
    de_la_hoja["ganar_300"] = eq["C12"].value
    de_la_hoja["sin_ventas"] = libro["2027 mes a mes"]["B13"].value
    return s, de_la_hoja


def deja(s, precio):
    """Lo que queda de una venta sin IVA ni comisión: por la web, por una tienda y de media."""
    web = precio / (1 + s["iva"]) - precio * s["web_variable"] - s["web_fija"]
    tienda = precio / (1 + s["iva"]) * (1 - s["tienda"])
    return web, tienda, web * s["por_web"] + tienda * (1 - s["por_web"])


def tres_anios(s, escenario):
    """La misma cuenta que la pestaña «Tres años»."""
    e, q = s["escenarios"][escenario], s["repiten"] if s.get("repiten") else None
    pagan, repiten = s.get("pagan") or e["pagan"], q or e["repiten"]
    registrados = [r * s.get("multiplica", 1) for r in e["registrados"]]
    neto = {k: deja(s, s[k])[2] for k in ("pro", "fundadores", "pase")}
    fund = pro = pase = acumulado = 0
    anios = []
    for i in range(3):
        m = s["meses_2027"] if i == 0 else 12
        nuevos = registrados[i] * pagan * s["otono"][i]
        con_pase = nuevos * (s["eligen_pase"] if i else s["eligen_pase_2027"])
        siguen = repiten * s["otono"][i]
        if i == 0:
            fund = min(s["plazas"], nuevos - con_pase)
            pro, pase = nuevos - con_pase - fund, con_pase
        else:
            fund, pro, pase = fund * siguen, nuevos - con_pase + pro * siguen, con_pase + pase * siguen
        clientes = fund + pro + pase
        ingresos = fund * neto["fundadores"] + pro * neto["pro"] + pase * neto["pase"]
        servidores = (s["servidores_beta"] * (12 - m) if i == 0 else 0) + s["servidores"] * m \
            + sum(registrados[:i + 1]) * s["activos"] * s["extra_activo"] * m
        cuota = (s["autonomo_reducido"] * m, s["autonomo_reducido"] * 12,
                 s["autonomo_reducido"] * s["meses_reducidos_2029"] + s["autonomo"] * (12 - s["meses_reducidos_2029"]))[i]
        gastos = servidores + s["paga_autonomo"] * cuota + nuevos * s["captar"] + s["gestoria"] * m + s["seguro"] \
            + (s["legal"] if i == 0 else 0) \
            + (clientes * s["consultas_cliente"] + registrados[i] * s["consultas_registrado"]) * s["consulta"]
        antes = ingresos - gastos
        acumulado += antes - max(0, antes) * s["irpf"]
        anios.append(dict(anio=2027 + i, clientes=clientes, ingresos=ingresos, gastos=gastos, resultado=antes, acumulado=acumulado))
    return anios


def equilibrio(s):
    fijo = s["gestoria"] * 12 + s["seguro"]
    casos = {"solo_servidores": s["servidores"] * 12, "cuota_reducida": (s["servidores"] + s["autonomo_reducido"]) * 12 + fijo,
             "cuota_normal": (s["servidores"] + s["autonomo"]) * 12 + fijo}
    medio = deja(s, s["pro"])[2] * (1 - s["eligen_pase"]) + deja(s, s["pase"])[2] * s["eligen_pase"] - s["captar"] \
        - s["consultas_cliente"] * s["consulta"]
    cobrar = (s["servidores"] - s["servidores_beta"] + s["paga_autonomo"] * s["autonomo_reducido"] + s["gestoria"]) * s["meses_2027"] + s["seguro"]
    fundador = deja(s, s["fundadores"])[2] - s["consultas_cliente"] * s["consulta"]
    # Lo que queda al mes para el proyecto, ya con impuestos y con la cuota normal de autónomo
    ganar = {str(x): math.ceil((casos["cuota_normal"] + x * 12 / (1 - s["irpf"])) / medio) for x in (100, 300, 1000)}
    return {"cliente_medio": medio, "para_ganar_al_mes": ganar, "gasto": casos, "clientes": {k: math.ceil(v / medio) for k, v in casos.items()},
            "cobrar_en_2027": cobrar, "fundadores_si_llegan_solos": math.ceil(cobrar / fundador),
            "fundadores_contando_captarlos": math.ceil(cobrar / (fundador - s["captar"]))}


CAMBIOS = (("El doble de personas registradas", dict(multiplica=2)), ("Paga el 5 % y no el 3,5 %", dict(pagan=.05)),
           ("Solo 1 de cada 10 elige el pase", dict(eligen_pase=.10)), ("Servidores a 62 € al mes", dict(servidores=62)),
           ("Todo vendido por la web", dict(por_web=1)), ("Pro a 39 € y no a 44,90 €", dict(pro=39)),
           ("Servidores a 170 € al mes", dict(servidores=170)), ("Otoño de 2028 malo", dict(otono=[1, .5, 1])),
           ("Captar a un cliente cuesta 12 €", dict(captar=12)), ("Paga el 2,1 %", dict(pagan=.021)),
           ("La mitad de personas registradas", dict(multiplica=.5)))


def calcular(s):
    base = tres_anios(s, "Central")[-1]["acumulado"]
    gente = s["escenarios"]["Central"]["registrados"][0] * s["activos"] * s["extra_activo"] * s["meses_2027"]
    sin_ventas = gente + s["servidores_beta"] * (12 - s["meses_2027"]) + (s["servidores"] + s["autonomo_reducido"] * s["paga_autonomo"]
                                                                  + s["gestoria"]) * s["meses_2027"] + s["seguro"] + s["legal"]
    return {"_que_es": "Lo escribe scripts/generate_business_plan.py a partir de PLAN_NUMEROS.xlsx. No se edita a mano. Son hipótesis, no previsiones",
            "supuestos": s, "deja_cada_venta": {k: deja(s, s[k]) for k in ("pro", "fundadores", "pase")},
            "escenarios": {e: tres_anios(s, e) for e in ESCENARIOS}, "equilibrio": equilibrio(s), "si_no_se_vende_nada_en_2027": sin_ventas,
            "que_pesa_mas": sorted(([n, tres_anios({**s, **c}, "Central")[-1]["acumulado"] - base] for n, c in CAMBIOS), key=lambda x: -x[1])}


def comprobar(datos, de_la_hoja):
    for e in ESCENARIOS:
        a = datos["escenarios"][e]
        mios = [a[2]["clientes"], a[2]["ingresos"], a[0]["resultado"], a[1]["resultado"], a[2]["resultado"], a[2]["acumulado"]]
        if any(abs(x - y) > .01 for x, y in zip(mios, de_la_hoja[e])):
            sys.exit(f"La hoja y el programa no dan lo mismo en «{e}»: {mios} frente a {de_la_hoja[e]}. ¿Se guardó la hoja recalculada?")
    if list(datos["equilibrio"]["clientes"].values()) != de_la_hoja["equilibrio"]:
        sys.exit("La hoja y el programa no dan los mismos clientes para no perder dinero.")
    if datos["equilibrio"]["para_ganar_al_mes"]["300"] != de_la_hoja["ganar_300"]:
        sys.exit("La hoja y el programa no dan los mismos clientes para ganar 300 € al mes.")
    if abs(datos["si_no_se_vende_nada_en_2027"] - de_la_hoja["sin_ventas"]) > .01:
        sys.exit("La hoja y el programa no dan la misma pérdida de 2027 sin ventas.")


# ── El documento ─────────────────────────────────────────────────────────────

def eur(v, a=10):
    """Redondea a decenas: 3.038 € → 3.040 €."""
    r = round(v / a) * a
    return f"{'−' if r < 0 else ''}{numero(abs(r))} €"


def sec(titulo, bajada, *cuerpo, seguido=False):
    return (f'<section class="capitulo{" seguido" if seguido else ""}"><header><h2>{titulo}</h2><p>{bajada}</p></header>'
            f'{"".join(cuerpo)}</section>')


def h3(t):
    return f'<h3 class="suelto">{t}</h3>'


def lista(*puntos):
    return "<ul>" + "".join(f"<li>{x}</li>" for x in puntos) + "</ul>"


def construir_html(d: dict) -> str:
    s, eq, esc = d["supuestos"], d["equilibrio"], d["escenarios"]
    cl, gasto, central = eq["clientes"], eq["gasto"], esc["Central"]
    v = d["deja_cada_venta"]
    reg = {e: sum(s["escenarios"][e]["registrados"]) for e in ESCENARIOS}
    pct = lambda x: f"{numero(x * 100, 1)}".replace(",0", "") + " %"
    dibujo = _datos(RAIZ / "web" / "images" / "boletaculo_cofre_setal.png", "image/png")
    ganancia = eur(central[2]["acumulado"])

    portada = f"""<section class="portada"><div class="marca">Boletaria</div><img src="{dibujo}" alt="" style="width:88mm">
<h1>Plan de negocio</h1><p class="bajada">Qué es, cuánto cuesta, cuánta gente hace falta y cuándo merece la pena empezar a cobrar.</p>
<div class="datos"><div><b>{cl['cuota_normal']}</b><span>clientes para sostenerse</span></div><div><b>44,90&nbsp;€</b><span>Pro, al año</span></div>
<div><b>{FECHA.capitalize()}</b><span>documento interno</span></div></div></section>"""

    esencial = sec("En corto", "Un proyecto independiente, sin empleados ni financiación externa. La meta es ganar dinero. El mínimo, que se sostenga solo.",
        '<div class="tres"><section>' + lista(
            f"<b>El mínimo, sostenerse:</b> {cl['cuota_reducida']} clientes al año durante los primeros 24 meses, y {cl['cuota_normal']} después, cuando acabe la cuota reducida de autónomo.",
            f"<b>La meta, ganar dinero:</b> para que queden 300 € al mes, ya con impuestos, hacen falta unos {eq['para_ganar_al_mes']['300']} clientes.",
            f"<b>El primer año hay que poner dinero:</b> unos {eur(-central[0]['resultado'])} en el caso central y {eur(d['si_no_se_vende_nada_en_2027'])} si no se vende nada.",
            f"<b>En el caso central se sostiene desde 2028</b> y en tres años quedarían unos {ganancia}, ya pagados los impuestos. En el prudente se pierden {eur(-esc['Prudente'][2]['acumulado'])}.",
            "<b>Lo que decide el resultado es cuánta gente llega y cuánta paga.</b> El precio y los servidores pesan mucho menos.") + "</section></div>",
        f'<div class="aviso"><b>Son hipótesis, no previsiones.</b> Todavía no hay usuarios de pago. Lo útil de estas cuentas es ver qué tendría que pasar para que salga bien.</div>',
        h3("La decisión más importante de 2027"),
        f"<p>No empezar a cobrar en otoño si no hay al menos <b>{eq['fundadores_si_llegan_solos']} personas</b> dispuestas a pagar. Cobrar obliga a contratar servicios, "
        f"darse de alta y tener seguro: son {eur(eq['cobrar_en_2027'])} más que seguir gratis hasta diciembre. Con menos gente, un otoño gratis sale más barato.</p>",
        h3("Qué hay en este documento"),
        lista("El producto y qué falta por hacer", "Planes, precios y competencia", "Lo que cuesta",
              "Tres escenarios, y cuántos clientes lo sostienen y dan beneficio", "Cuándo cobrar, cuándo parar y el calendario", "Lo que ya no vale de los planes anteriores"))

    producto = sec("El producto", "Un aficionado se pregunta tres cosas antes de salir: cómo está el monte, si puede coger setas allí y qué es lo que ha encontrado.",
        tabla(("Pieza", "Qué hace", "Cómo está hoy"), (
            ("<b>Mapa</b>", "Nota de condiciones de cada ladera para seis setas, con previsión a 10 días", "Funciona en once comarcas de siete provincias"),
            ("<b>Permisos</b>", "Dónde se puede, quién da el permiso, cuánto cuesta y cuántos kilos. Zonas prohibidas e incendios", "Funciona. Hay que revisarlo cada otoño"),
            ("<b>Recolector+</b>", "Contesta preguntas sobre sitios, fechas y permisos", "Funciona con respuestas propias. Falta activar y probar la inteligencia artificial"),
            ("<b>Vision</b>", "Dice a qué boletus se parece una foto. No sirve para decidir si se come", "En pruebas. Su base no permite uso comercial"),
            ("<b>Setales</b>", "El mapa se ajusta a lo que cada uno apunta. Nadie más lo ve", "Funciona"),
            ("<b>App móvil</b>", "Lo mismo, en el monte", "En desarrollo. Sin probar en un teléfono real"),
            ("<b>Cobro</b>", "Suscripciones, prueba de 7 días y límites del plan Gratis", "<b>No existe todavía</b>")), numericas=False),
        h3("Qué se puede prometer"),
        lista("<b>Sí:</b> «Te decimos cómo está el monte y si se puede coger setas allí».",
              "<b>No:</b> «Encontrarás setas». En la temporada, la app acierta como un calendario. Lo que añade es saber si el año viene bueno o malo, y nadie lo ha comprobado aún en el monte.",
              "<b>Nunca:</b> que una foto sirva para decidir si una seta se come."),
        "<p class='pie'>El detalle de cada prueba está en el dosier técnico.</p>")

    def caja(k, nombre, precio, para, incluye):
        return f"<b>{nombre}</b>", precio, para, incluye
    planes = sec("Planes y precios", "Decididos en diciembre de 2026 y publicados en la web. Con IVA. Se aplican desde el lanzamiento.",
        tabla(("Plan", "Precio", "Para quién", "Qué incluye"), (
            ("<b>Gratis</b>", "0 €", "Quien quiere saber si merece la pena salir", "Permisos y prohibiciones completos, estado de cada comarca, mapa de una, setales sin límite y 7 días de Pro"),
            ("<b>Pro</b>", "44,90&nbsp;€ al año", "Quien sale varias veces", "Todas las comarcas, previsión a 10 días, mejores sectores, 50 consultas al mes, Vision y avisos"),
            ("<b>Pase</b>", "24,90&nbsp;€ por 90&nbsp;días", "Quien solo sale en otoño", "Lo mismo que Pro. No se renueva solo"),
            ("<b>Fundadores</b>", "29&nbsp;€ al año", "Los primeros, desde agosto", "Lo mismo que Pro. Mantienen el precio mientras renueven"),
            ("<b>Guía</b>", "Sin cuota", "De 3 a 5 guías conocidos", "Publican salidas. Comisión solo si cobran en la app"),
            ("<b>Coto verificado</b>", "0 €", "Ayuntamientos y cotos", "Confirman sus límites y avisan de cierres")), numericas=False),
        figura("Lo que queda de cada venta, sin IVA ni comisiones", barras([
            ("Pro, 44,90 €", [("Vendido en la web", v["pro"][0], "nuestro"), ("Vendido en una tienda de apps", v["pro"][1], "antes")]),
            ("Fundadores, 29 €", [("Media de web y tienda", v["fundadores"][2], "nuestro")]),
            ("Pase, 24,90 €", [("Media de web y tienda", v["pase"][2], "nuestro")])], decimales=0, unidad=" €", tope=44.9, etiqueta=200)),
        lista("<b>Mejor vender por la web.</b> Una tienda de apps se queda unos 4 € más de cada Pro.",
              "<b>El pase compite con el Pro.</b> Quien solo sale en otoño ahorra 20 €, y deja casi la mitad. Conviene enseñarlo después del Pro.",
              "<b>La seguridad y la ley no se cobran.</b> Un aviso de prohibición es gratis para todos."))

    mercado = sec("Con quién se compite", "Precios leídos en el buscador en diciembre de 2026. Hay que abrir cada página antes de citarlos fuera.",
        tabla(("App", "Precio", "Qué ofrece"), (
            ("<b>Sporas</b>", "44,99 € al año", "Toda la Península, 22 setas, 15 días de previsión y cotos con precio. Es la comparación directa"),
            ("<b>Mykko</b>", "Gratis; setales a 0,99–2,49 €", "Cotos y lluvia de 30 días. Cubre Guadarrama y Soria"),
            ("<b>Cotos de setas</b>", "Gratis", "Mapas y venta de permisos"),
            ("<b>Champi</b> y <b>Mushways</b> (Francia)", "25 a 50 € al año", "Previsión, por región o todo el país"),
            ("<b>Wikiloc</b>", "19,99 € al año", "Rutas. Es la referencia de precio en la montaña")), numericas=False),
        h3("En qué gana Boletaria"),
        lista("Prohibiciones e incendios descontados de la nota, no dibujados al lado.", "Un asistente que entiende sitio, fecha y permiso.",
              "Cuánta gente habrá, y el relieve en 3D.", "Dice lo que no sabe: avisa cuando un permiso o un sitio no está comprobado."),
        h3("En qué pierde"),
        lista("Diez comarcas frente a toda la Península, y seis setas frente a 22.", "Diez días de previsión frente a 15.", "Aún no está en las tiendas de apps."),
        h3("Cuánta gente hay"),
        "<p>Montes de Soria vendió unos 24.000 permisos en 2026, casi la mitad a visitantes. En 2024 fueron 54.752. Es la mejor pista que tenemos del tamaño, "
        "y enseña lo que cambia todo de un otoño a otro.</p>")

    costes = sec("Lo que cuesta", "Un año completo cobrando, sin sueldos ni publicidad.",
        figura(f"Gasto al año, los primeros 24 meses: {eur(gasto['cuota_reducida'])}", barras([(None, [
            ("Servidores y servicios", s["servidores"] * 12, "nuestro"), ("Autónomo, cuota reducida", s["autonomo_reducido"] * 12, "nuestro"),
            ("Gestoría", s["gestoria"] * 12, "nuestro"), ("Seguro", s["seguro"], "nuestro")])], unidad=" €", tope=2600)),
        f"<p>Cuando acaba la cuota reducida, el autónomo pasa a {eur(s['autonomo'] * 12)} y el total, a <b>{eur(gasto['cuota_normal'])}</b>.</p>",
        h3("Dentro de «servidores y servicios»"),
        tabla(("Al mes", "Euros", "Comentario"), (
            ("Datos del tiempo", "85", "Plan comercial, obligatorio en cuanto se cobra. Bajaría a 25 si dejamos de pedir el histórico"),
            ("Servidor", "4", "Se paga solo cuando alguien entra. Con una máquina siempre lista, unos 16 más"),
            ("Base de datos", "22", "Cuentas, setales y fotos"), ("Tiendas, dominio y varios", "11", "La cuota anual de Apple, sobre todo"),
            ("Inteligencia artificial", "0 a 20", f"Cada consulta cuesta unos {numero(s['consulta'], 3)} €. Hay un tope diario")), numericas=False),
        f"<p>El plan cuenta con <b>{numero(s['servidores'])} € al mes</b>. Es un cálculo para unas 1.000 personas activas: hay que "
        "compararlo con la primera factura. Falta contar lo que cueste la licencia de Vision.</p>",
        h3("Cómo se cambia este plan"),
        "<p>Las cuentas están en la hoja <b>PLAN_NUMEROS.xlsx</b>. Se cambian las celdas amarillas, y este documento se vuelve a generar con esas cifras.</p>",
        h3("De dónde salen las cifras"),
        "<p>Los precios del servidor se leyeron en la página oficial. Los demás (competencia, tiendas, datos del tiempo, gestoría y seguro) vienen del buscador. "
        "Las cuotas de autónomo son las del Real Decreto-ley 46/2026, según varias asesorías. Antes de firmar nada hay que abrir cada página. Este documento no "
        "sustituye a un asesor fiscal.</p>")

    gana = eq["para_ganar_al_mes"]
    personas = lambda n: numero(math.ceil(n / s["escenarios"]["Central"]["pagan"] / 100) * 100)
    clientes = sec("De sostenerse a ganar dinero", f"Un cliente medio deja {numero(eq['cliente_medio'], 0)} € al año, contando Pro y pase y lo que cuesta atraerlo.",
        figura("Clientes de pago al año", barras([
            ("El mínimo: que se sostenga", [("Los primeros 24 meses", cl["cuota_reducida"], "antes"), ("Después", cl["cuota_normal"], "antes")]),
            ("La meta: lo que queda al mes, tras impuestos", [(f"{numero(int(k))} €", n, "nuestro") for k, n in gana.items()])], etiqueta=190)),
        f"<p>Si paga el {pct(s['escenarios']['Central']['pagan'])} de quien se registra, sostenerse pide unas {personas(cl['cuota_normal'])} personas registradas; ganar 300 € al mes, unas {personas(gana['300'])}, y ganar 1.000, unas "
        f"{personas(gana['1000'])}. Es para todo el proyecto, sin repartir. Con más ingresos sube la cuota de autónomo, y harían falta algunos más. Con clientes que repiten, menos registros.</p>")

    filas = [("Personas registradas en total", *(numero(reg[e]) for e in ESCENARIOS)),
             ("De cada 100, pagan", *(numero(s["escenarios"][e]["pagan"] * 100, 1) for e in ESCENARIOS)),
             ("De cada 100 clientes, repiten", *(numero(s["escenarios"][e]["repiten"] * 100) for e in ESCENARIOS)),
             ("Clientes en 2029", *(numero(round(esc[e][2]["clientes"], -1) if esc[e][2]["clientes"] > 1000 else esc[e][2]["clientes"]) for e in ESCENARIOS)),
             ("Ingresos de 2029, sin IVA ni comisiones", *(eur(esc[e][2]["ingresos"], 100) for e in ESCENARIOS)),
             *((f"Resultado de {2027 + i}", *(eur(esc[e][i]["resultado"]) for e in ESCENARIOS)) for i in range(3)),
             ("<b>Lo que queda en tres años, tras impuestos</b>", *(f"<b>{eur(esc[e][2]['acumulado'])}</b>" for e in ESCENARIOS))]
    escenarios = sec("Tres escenarios", "El mismo plan con tres suposiciones distintas sobre cuánta gente llega y cuánta se queda.",
        figura("Dinero acumulado, después de impuestos", lineas(
            [(e, [round(a["acumulado"], -1) for a in esc[e]], color) for e, color in (("Bueno", "rival"), ("Central", "nuestro"), ("Prudente", "antes"))], ("2027", "2028", "2029"))),
        tabla(("", *ESCENARIOS), filas),
        f"<p class='pie'>Los resultados de cada año son antes de impuestos. Para el total se supone que lo ganado paga un {numero(s['irpf'] * 100)} %, "
        "un tramo habitual cuando hay otro sueldo.</p>",
        "<p><b>El prudente no llega a sostenerse ningún año.</b> Si a finales de 2028 los números se parecen a esa columna, lo sensato es dejar de cobrar y volver a gratis.</p>",
        "<p><b>De dónde salen los porcentajes.</b> Que pague el 2,1 % y repita el 28 % es lo normal en otras apps de suscripción. Cuánta gente se registrará es una "
        "suposición: nadie lo sabe.</p>")

    pesa = sec("Qué pesa más", f"Cuánto cambian los {ganancia} del caso central al mover una sola cosa.",
        figura("Diferencia en tres años", desvios([(n, round(x, -1)) for n, x in d["que_pesa_mas"]])),
        lista("<b>Lo que más renta es llegar a gente sin pagar anuncios:</b> asociaciones micológicas, guías y prensa local.",
              "<b>El otoño manda.</b> Un año seco se lleva dos tercios de lo ganado. No conviene gastar contando con el siguiente.",
              "<b>Bajar el precio no arregla nada.</b> A 39 € habría que vender un "
              f"{numero((v['pro'][2] / deja(s, 39)[2] - 1) * 100)} % más para quedar igual."), seguido=True)

    decidir = sec("Cuándo cobrar y cuándo parar", "Cuatro fechas para decidir con datos y no con ganas.",
        tabla(("Cuándo", "Va bien si…", "Si no, qué hacer"), (
            ("<b>30&nbsp;de&nbsp;junio</b>", "La mitad de los invitados vuelve sola", "Si vuelve menos de 1 de cada 5, arreglar el producto antes de lanzar"),
            ("<b>15&nbsp;de&nbsp;agosto</b>", f"Hay {numero(round(2 * eq['fundadores_si_llegan_solos'], -1))} apuntados a Fundadores", "Otoño gratis. Apuntarse no es pagar: por eso se pide el doble"),
            ("<b>Fin&nbsp;de&nbsp;2027</b>", f"{eq['fundadores_si_llegan_solos']} clientes o más", "Con menos de 30, no renovar los servicios de pago"),
            ("<b>Fin&nbsp;de&nbsp;2028</b>", f"{cl['cuota_reducida']} clientes o más", "Con menos de 100, volver a gratis antes de que suba la cuota de autónomo")), numericas=False),
        "<p class='pie'>Los porcentajes de uso son una opinión. Las cifras de clientes salen de la hoja.</p>",
        f"<p>Si cuesta traer a cada fundador, no bastan {eq['fundadores_si_llegan_solos']}: hacen falta unos {eq['fundadores_contando_captarlos']}. El otoño gratis solo vale si no se cobra "
        "nada, porque los datos del tiempo son gratis solo para apps sin suscripción.</p>",
        h3("Calendario de 2027"),
        tabla(("Cuándo", "Producto", "Dinero y papeles"), (
            ("<b>Enero a marzo</b>", "Activar y probar Recolector+ con inteligencia artificial. Probar la app en un teléfono. Resolver la licencia de Vision",
             "Poner titular y dirección en el aviso legal. Hablar con una gestoría"),
            ("<b>Abril a junio</b>", "Beta con gente conocida. Salidas con y sin setas para comprobar el mapa", "No se cobra. Abrir la lista de Fundadores en mayo"),
            ("<b>Julio y agosto</b>", "App en las tiendas. Cobro y límites del plan Gratis", "15 de agosto: decidir si se cobra. Si sí, seguro, alta y datos del tiempo de pago"),
            ("<b>Septiembre</b>", "Lanzamiento, y piloto con tres cotos", "Fundadores, Pro y pase, o todo gratis"),
            ("<b>Diciembre</b>", "Publicar cuánto acertó el mapa", "Mirar la tabla de las cuatro fechas")), numericas=False, clase="larga"), seguido=True)

    riesgos = sec("Qué puede salir mal", "De más a menos grave.",
        lista("<b>Una intoxicación.</b> Vision no reconoce las <i>Amanitas</i> mortales. Lleva un aviso en cada foto y nunca dice que algo se pueda comer. El seguro tiene que saber que la app habla de setas.",
              "<b>Una multa por un permiso mal puesto.</b> Los permisos se revisan cada otoño con los ayuntamientos, y lo que no está claro se dice.",
              "<b>Un otoño seco.</b> Baja a la vez las altas y las renovaciones.",
              "<b>Que el mapa no acierte el sitio.</b> No está demostrado. Por eso no se vende como «encontrarás setas».",
              "<b>La licencia de Vision.</b> Mientras no se resuelva, no se puede cobrar por ella.",
              "<b>Dos personas en su tiempo libre.</b> Si una lo deja, el proyecto se para."),
        h3("Qué falta decidir"),
        lista("<b>El acuerdo entre las dos personas del proyecto, por escrito y antes del primer cobro:</b> de quién es el código, quién factura, cómo se reparte y qué pasa si una lo deja.",
              "Cuántas plazas de Fundadores habrá. Aquí se cuentan 100.",
              "Si se pide permiso a los autores de la base de Vision o se entrena otra."),
        h3("Qué preguntar a una gestoría"),
        lista("Si hay que darse de alta de autónomo desde el primer cobro, teniendo ya otro trabajo.", "Si corresponde la cuota reducida de 80 €, y cuánto se paga después.",
              "Qué conviene siendo dos: que facture una, una sociedad o una comunidad de bienes."))

    antes = sec("Lo que ya no vale", "Hay varios planes anteriores por la web y los documentos. Esto es lo que ha cambiado.",
        tabla(("Antes", "Ahora", "Por qué"), (
            ("Ronda de 298.000 € y un equipo", "Proyecto independiente, que crece con lo que ingrese", "Decidido en enero de 2027"),
            ("Pro a 39 € al año y Pro+ a 99 €", "Un solo Pro a 44,90 €", "El Pro+ vendía cosas que aún no existen"),
            ("145 entidades y 280 restaurantes de pago", "0 € de empresas", "No hay ninguna firmada, y vender setas exige registro sanitario"),
            ("62 clientes para no perder", f"{cl['cuota_reducida']}, y luego {cl['cuota_normal']}", "No contaba autónomo, gestoría, seguro ni el pase"),
            ("34.000 registrados en todos los casos", f"{numero(reg['Central'])} en el central", "Era el mismo número en los tres escenarios"),
            ("Servidores en Amazon, 330 € al mes", f"En Google, unos {numero(s['servidores'])} €", "Nunca se usó Amazon"),
            ("La afluencia es un «modelo validado»", "Es una estimación con visitas reales, y va aparte", "El «experimento de la Morcuera» era una salida de la fórmula")),
            numericas=False, clase="larga"), seguido=True)

    return (f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Boletaria · Plan de negocio · {FECHA}</title><style>'
            f"{_estilo(f'Boletaria · Plan de negocio · {FECHA}')}</style></head><body>{portada}{esencial}{producto}{planes}{mercado}{costes}"
            f"{escenarios}{clientes}{pesa}{riesgos}{decidir}{antes}</body></html>")


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--salida", type=Path, default=SALIDA)
    a.add_argument("--html", type=Path, help="guardar también el HTML aquí")
    o = a.parse_args()
    supuestos, de_la_hoja = leer_hoja()
    datos = calcular(supuestos)
    comprobar(datos, de_la_hoja)
    NUMEROS.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    html = construir_html(datos)
    imprimir(html, o.salida)
    if o.html:
        o.html.write_text(html, encoding="utf-8")
    print(f"{o.salida}  {o.salida.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
