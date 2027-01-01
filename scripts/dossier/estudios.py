"""Los estudios del dosier: texto y cifras.

Las cifras salen de `data/validation/*.json` siempre que están ahí. Las que solo
constan en un documento llevan al lado de dónde vienen.

Este dosier lo ven personas de fuera del equipo. Según AGENTS.md no se nombran
proveedores de datos ni se dan ecuaciones, pesos, umbrales ni la arquitectura de
Vision. `tests/test_dossier.py` lo vigila.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from graficos import barras, figura, numero, paneles, tabla

DATOS = Path(__file__).resolve().parents[2] / "data" / "validation"

SI, PARTE, EMPATE, NO, HECHO = "Demostrado", "En parte", "Empate", "No demostrado", "Hecho"


@lru_cache(None)
def _json(nombre):
    return json.loads((DATOS / f"{nombre}.json").read_text(encoding="utf-8"))


def de100(v):
    """Un AUC de 0,77 se lee «77 de cada 100»."""
    return numero(v * 100)


def aciertos(grupos, **kw):
    """Barras de «acierta N de cada 100», naciendo en 50, que es el azar."""
    g = [(t, [(f[0], float(numero(f[1] * 100)), f[2], *([tuple(x * 100 for x in f[3])] if len(f) > 3 else []))
              for f in fs]) for t, fs in grupos]
    return barras(g, base=50, tope=kw.pop("tope", 100), marca="50: echar una moneda al aire", **kw)


def p(titulo, texto):
    return f"<p><b>{titulo}.</b> {texto}</p>"


# Todos los estudios se cuentan en el mismo orden, para que se lean siempre igual.
def por_que(texto):
    return f'<p class="porque"><b>Por qué se miró.</b> {texto}</p>'


def pasos(*uno_a_uno):
    return '<h4>Qué se hizo</h4><ol class="pasos">' + "".join(f"<li>{t}</li>" for t in uno_a_uno) + "</ol>"


def salio(texto):
    return p("Qué salió", texto)


def ejemplo(texto):
    return f'<p class="ejemplo"><b>Un ejemplo.</b> {texto}</p>'


def en_la_app(texto):
    return p("En la app", texto)


def limites(texto):
    return p("Hasta dónde llega", texto)


def estudio(pregunta, veredicto, respuesta, resumen, *cuerpo):
    return {"pregunta": pregunta, "veredicto": veredicto, "respuesta": respuesta,
            "resumen": resumen, "cuerpo": "".join(cuerpo)}


# ── El tiempo ────────────────────────────────────────────────────────────────

def capitulo_tiempo():
    h = _json("frost_correction_study")
    sin, v22, nueva = h["sin corrección"], h["v2.2"], h["nueva, en días no vistos"]
    a = _json("aemet_vs_era5")
    nuevo, vieja = a["modelo_nuevo"]["A"]["resto_de_España"], a["app_actual"]["A"]["resto_de_España"]
    r = _json("aemet_retrospective_audit")
    m, c = r["summary_medium_5_7d"], r["summary_short_1_3d"]
    conv, mezcla, rival = m["best_match"], m["boletaria_ensemble"], m["ecmwf_aifs025_single"]
    eco = _json("weather_ai_hindcast_study")["level2_boletaculo_ecological_full_2seasons"]
    zonas = r["by_zone_all_1_7d"]
    vista = lambda z: de100(zonas[z]["models"]["best_match"]["frost_le0c"]["recall"])
    viento = _json("orographic_wind_b_study")["wind_regimes_9y"]["soria_urbion"]["regimes_diag"]
    t = _json("typical_season_study")

    yield estudio(
        "¿Es mejor el tiempo medido en la sierra que el estimado?", SI,
        "Sí. En la montaña, las estaciones cercanas aciertan más que el tiempo estimado por ordenador, "
        "sobre todo en la temperatura mínima.",
        "La mínima se equivoca 1,7 °C en vez de 2,2 °C",
        por_que("La app necesita saber cuánto ha llovido y qué frío ha hecho en cada monte, pero en el monte casi "
                "nunca hay una estación. Hay dos caminos: el tiempo que un ordenador estima para toda Europa, en "
                "cuadros de unos 25 km, o las estaciones de verdad más cercanas."),
        pasos("Se reunieron 5,2 millones de registros diarios de 849 estaciones oficiales, de 2009 a 2026.",
              "Se escondió una estación, como si allí no hubiera nada, y se intentó adivinar su tiempo de las dos "
              "maneras: con la estimación por ordenador y con las cinco estaciones más parecidas de alrededor.",
              "Se comparó cada respuesta con lo que la estación escondida había medido. Y se repitió con todas."),
        # AEMET_SIRVE.md, apartado 2
        figura("Error en 59 sitios por encima de 900 metros. Cuanto más corta la barra, mejor", paneles(
            ("Temperatura mínima", barras([(None, [("Estimado", 2.23, "antes"), ("Medido cerca", 1.69, "nuestro")])],
                                          decimales=1, unidad=" °C", ancho=212, etiqueta=84)),
            ("Temperatura media", barras([(None, [("Estimado", 1.34, "antes"), ("Medido cerca", 1.06, "nuestro")])],
                                         decimales=1, unidad=" °C", ancho=212, etiqueta=84)),
            ("Lluvia de 30 días", barras([(None, [("Estimado", 22.3, "antes"), ("Medido cerca", 20.4, "nuestro")])],
                                         decimales=0, unidad=" mm", ancho=212, etiqueta=84)))),
        salio("En los 59 sitios por encima de 900 metros, la mínima se equivoca 1,7 °C en vez de 2,2. En la lluvia "
              "se gana menos, porque cambia mucho de un valle a otro."),
        en_la_app("La nota del mapa se equivoca un 16 % menos: de 12 a 10 puntos sobre 100. También se ven mejor las "
                  "heladas."),
        limites("Se hizo con tiempo ya pasado. Los datos medidos llegan con unos días de retraso, así que en el uso "
                "diario la ventaja es algo menor."))

    yield estudio(
        "¿Basta con una estación por comarca?", SI,
        "No. Con cinco o seis estaciones por comarca se acierta claramente más que con una.",
        "Con varias, el error de la lluvia baja un 19 %",
        por_que("La app empezó con una sola estación por comarca. La de Ávila y Gredos era la de la capital: está a "
                "32 km, en una zona mucho más seca que la sierra."),
        pasos("Se inventaron 484 «comarcas de prueba» en montañas de España. En cada una se escondió una estación "
              "situada a entre 4 y 10 km del centro.",
              "Se calculó el tiempo de ese punto de tres formas: sin estaciones, con una sola y con varias "
              "mezcladas. En la mezcla cuenta más la estación más cercana y de altitud más parecida.",
              "Se comparó con lo que midió la estación escondida."),
        # CINCO_ESTACIONES.md
        figura("Error según de dónde sale el tiempo. Cuanto más corta la barra, mejor", paneles(
            ("Lluvia de 30 días", barras([(None, [("Estimado", 22.6, "antes"), ("Una estación", 19.7, "antes"),
                                                  ("Varias", 16.0, "nuestro")])], unidad=" mm", ancho=212, etiqueta=84)),
            ("Temperatura mínima", barras([(None, [("Estimado", 2.09, "antes"), ("Una estación", 1.90, "antes"),
                                                   ("Varias", 1.60, "nuestro")])], decimales=1, unidad=" °C",
                                          ancho=212, etiqueta=84)),
            ("Temperatura media", barras([(None, [("Estimado", 1.27, "antes"), ("Una estación", 1.21, "antes"),
                                                  ("Varias", 0.99, "nuestro")])], decimales=1, unidad=" °C",
                                         ancho=212, etiqueta=84)))),
        salio("Con varias estaciones, la lluvia de un mes se equivoca 16 mm. Con una, casi 20. El margen de la "
              "mejora va del 15 al 23 %, y se gana en 8 de cada 10 casos."),
        en_la_app("Las diez comarcas usan cinco o seis estaciones. En Ávila y Gredos, la lluvia del año pasó de 425 "
                  "a 746 litros, mucho más cerca de la realidad de la sierra. Si una estación falla un día, cuentan "
                  "las demás. Si fallan todas, se usa el tiempo estimado y se avisa."),
        limites("Conocer mejor la lluvia no hizo acertar más a la primera fórmula de las setas. Lo explica el "
                "estudio siguiente."))

    yield estudio(
        "¿Ayuda el tiempo medido a acertar con las setas?", PARTE,
        "Depende de la fórmula. La primera no lo aprovechaba. El modelo que aprende de las citas, sí.",
        "Solo lo aprovecha el modelo que aprende",
        por_que("Medir mejor el tiempo solo sirve de algo si después se acierta más con las setas."),
        pasos("Se tomaron las citas de boletus de toda España, salvo el centro, y se calculó la nota de cada día dos "
              "veces: con el tiempo estimado y con el medido.",
              "Se hizo con las dos maneras de puntuar que había entonces: la primera fórmula, escrita a mano, y un "
              "modelo que aprende de las citas.",
              "La pregunta era siempre la misma: entre el día de la cita y esa misma fecha de otros años, ¿a cuál da "
              "más nota?"),
        figura("¿Distingue el año bueno del malo? Aciertos de cada 100", aciertos([
            ("Primera fórmula", [("Tiempo estimado", vieja["era5"], "antes"), ("Tiempo medido", vieja["aemet"], "nuestro")]),
            ("Modelo que aprende", [("Tiempo estimado", nuevo["era5"], "antes"), ("Tiempo medido", nuevo["aemet"], "nuestro")])],
            tope=80)),
        salio("La primera fórmula se queda igual con un tiempo que con otro. El modelo que aprende sube de "
              f"{de100(nuevo['era5'])} a {de100(nuevo['aemet'])} de cada 100, y la mejora se mantiene con el margen "
              f"de error. Son {numero(nuevo['citas'])} citas. Con las 402 del centro pasa lo mismo."),
        p("Por qué pasa", "La fórmula convertía la lluvia en una nota que enseguida llegaba al máximo. Un otoño bueno y uno "
          "excelente le parecían iguales, así que medir mejor no le servía."),
        en_la_app("Es uno de los motivos por los que la fecha de los boletus ya no depende solo de la fórmula "
                  "(estudio 13)."))

    yield estudio(
        "¿Se ven venir las heladas de los valles?", PARTE,
        f"Mejor que antes, pero no todas. Con cinco a siete días se avisa de {nueva['heladas_detectadas_pct']} de cada "
        f"100. Una previsión general avisa de {sin['heladas_detectadas_pct']}.",
        f"Se ven {nueva['heladas_detectadas_pct']} de 100. Antes, {sin['heladas_detectadas_pct']}",
        por_que("Una helada puede cortar la temporada. El aire frío se queda en el fondo de los valles, y las "
                "previsiones se hacen para zonas grandes. Por eso la previsión general no suele verla."),
        pasos("Se tomaron las previsiones hechas entre cinco y siete días antes para 1.872 noches de octubre a "
              "diciembre de 2026, en ocho comarcas.",
              f"Se compararon con lo que midieron las estaciones. Heló {h['n']['heladas']} veces.",
              "Se calculó, comarca a comarca, cuántos grados se desvía la previsión, y se corrigió. Para no hacer "
              "trampa, los grados se aprendían con unos bloques de diez días y se probaban en los otros."),
        figura("Heladas detectadas con cinco a siete días, de cada 100", barras([(None, [
            ("Previsión general", sin["heladas_detectadas_pct"], "antes", sin["ic95"]),
            ("Corrección anterior", v22["heladas_detectadas_pct"], "antes", v22["ic95"]),
            ("Corrección de hoy", nueva["heladas_detectadas_pct"], "nuestro", nueva["ic95"])])], tope=100),
            "La raya negra es el margen de error."),
        salio(f"De cada 100 heladas, la previsión general avisaba de {sin['heladas_detectadas_pct']}. Ahora se avisa "
              f"de {nueva['heladas_detectadas_pct']}. Cuando la app avisa, acierta {nueva['avisos_acertados_pct']} de "
              f"cada 100 veces. El error de la mínima baja de {numero(sin['error_minima_c'], 1)} a "
              f"{numero(nueva['error_minima_c'], 1)} °C."),
        en_la_app("Sale como un aviso, no como una promesa. En las comarcas nuevas, Cantalojas–Galve pasa de 15 a 42 "
                  "de cada 100, y Pinares de Burgos, de 18 a 50."),
        limites("Se escapan 4 de cada 10 heladas. Es un solo otoño, y por eso el margen es ancho. Falta medirlo en "
                "primavera."))

    yield estudio(
        "¿Acierta más la previsión si se mezclan varios modelos?", PARTE,
        "Con cinco o más días, sí. De uno a tres días, no.",
        "A 5–7 días, un 22 % menos de error en la lluvia",
        por_que("Hay varios modelos del tiempo y cada uno falla en cosas distintas. ¿Juntarlos da una previsión "
                "mejor que quedarse con uno?"),
        pasos("Se usaron previsiones de verdad, guardadas el día que se hicieron, de dos otoños y ocho comarcas: "
              "unas 3.000 por plazo.",
              "Se compararon tres: la convencional, el mejor modelo suelto, que es público y usa inteligencia "
              "artificial, y la mezcla de Boletaria.",
              "El árbitro fueron las estaciones de montaña: cuánto se equivocó cada previsión en la lluvia del día y "
              "en la temperatura."),
        figura("Error de la previsión a cinco, seis y siete días, frente a estaciones", paneles(
            ("Lluvia diaria", barras([(None, [("Convencional", conv["precip_mm"]["mae"], "antes"),
                                              ("Mejor modelo suelto", rival["precip_mm"]["mae"], "rival"),
                                              ("Mezcla", mezcla["precip_mm"]["mae"], "nuestro")])],
                                     decimales=1, unidad=" mm", ancho=324, etiqueta=132)),
            ("Temperatura media", barras([(None, [("Convencional", conv["temp_mean"]["mae"], "antes"),
                                                  ("Mejor modelo suelto", rival["temp_mean"]["mae"], "rival"),
                                                  ("Mezcla", mezcla["temp_mean"]["mae"], "nuestro")])],
                                         decimales=1, unidad=" °C", ancho=324, etiqueta=132)))),
        salio("Con cinco o más días, la mezcla se equivoca en la lluvia un 22 % menos que la convencional. Pero el "
              "mejor modelo suelto llega casi igual de lejos. Mezclar ayuda un poco; la mayor parte del mérito es de "
              "elegir bien."),
        en_la_app("La mezcla se usa para los días lejanos. De uno a tres días, la lluvia y la temperatura media son "
                  "las de la previsión convencional, así que ahí no hay mejora."),
        limites("Son dos otoños. En primavera no se ha medido."))

    b, q, s = (eco[k]["strong_bloom_p95_ge65"] for k in
               ("best_match", "hybrid_var_t40_p75_aifs_ifs", "ecmwf_aifs025_single"))
    yield estudio(
        "¿Se mantiene un aviso hecho siete días antes?", PARTE,
        "Sí, más que con una previsión convencional. Pero esto compara la app consigo misma, no con setas.",
        "Avisos que luego no se sostienen: de 21 a 10",
        por_que("Quien prepara una salida mira la app con una semana. Si lo que lee el lunes cambia el sábado, no le "
                "sirve."),
        pasos("Se tomaron 600 casos de cuatro comarcas en dos otoños, con cinco, seis y siete días de antelación.",
              "En cada uno se hicieron dos mapas: el que daba la previsión y el que salió después con el tiempo que "
              "hizo.",
              "Se contó cuántas veces el primero anunciaba condiciones muy buenas que luego no se mantuvieron, y "
              "cuántas se le escaparon."),
        figura("De 600 mapas, cuántas veces falló el aviso de condiciones muy buenas", barras([
            ("Avisó y luego no se sostuvo", [("Convencional", b["fp"], "antes"), ("Mejor modelo suelto", s["fp"], "rival"),
                                             ("Mezcla", q["fp"], "nuestro")]),
            ("No avisó y sí se dieron", [("Convencional", b["fn"], "antes"), ("Mejor modelo suelto", s["fn"], "rival"),
                                         ("Mezcla", q["fn"], "nuestro")])], tope=34)),
        salio(f"Los avisos que no se sostuvieron bajan de {b['fp']} a {q['fp']}, y los que faltaron, de {b['fn']} a "
              f"{q['fn']}. El mejor modelo suelto queda casi igual que la mezcla."),
        en_la_app("Si la app dice con una semana que habrá muy buenas condiciones, casi siempre lo sigue diciendo al "
                  "llegar el día. Cada día lleva además su fiabilidad, que baja cuanto más lejos está."),
        limites("Esto compara la app consigo misma. Dice que el aviso se mantiene, no que hubiera setas: nadie fue "
                "al monte a comprobarlo."))

    yield estudio(
        "¿Dónde falla más la previsión general?", SI,
        "En los valles cerrados y con viento del norte.",
        f"En Lozoya ve {vista('guadarrama_lozoya')} de 100 heladas",
        por_que("Si se sabe dónde se equivoca la previsión, se puede corregir justo ahí."),
        pasos("De las heladas que midió cada estación, se contó cuántas estaban en la previsión de uno a siete días, "
              "comarca a comarca.",
              "Aparte, se miraron nueve años de lluvia según de dónde soplaba el viento, y se comparó lo medido con "
              "lo estimado."),
        figura("Heladas que ve una previsión general, de cada 100, de uno a siete días", barras([(None, [
            ("Alto Guadarrama", float(vista("alto_guadarrama")), "antes"), ("Pinar Grande", float(vista("soria_pinar_grande")), "antes"),
            ("Montes de Segovia", float(vista("segovia_montes")), "antes"), ("Ávila y Gredos", float(vista("avila_gredos")), "antes"),
            ("Urbión", float(vista("soria_urbion")), "antes"), ("Lozoya", float(vista("guadarrama_lozoya")), "antes"),
            ("Sierra del Rincón", float(vista("sierra_rincon")), "antes")])], tope=100),
            "Falta Sierra Oeste: tuvo pocas heladas y su estación falla a menudo."),
        salio(f"En la Sierra del Rincón y en Lozoya, la previsión casi no ve las heladas: {vista('sierra_rincon')} y "
              f"{vista('guadarrama_lozoya')} de cada 100. En Urbión, con viento del suroeste llueve un "
              f"{numero((viento['SW_W']['aemet_era5_ratio_9y'] - 1) * 100)} % más de lo estimado, y con viento del "
              "norte, la mitad."),
        en_la_app("La app corrige la mínima según la comarca (estudio 4) y la lluvia prevista según el viento."),
        limites("La corrección de las heladas funciona. La de la lluvia no ha dado todavía una mejora que se pueda "
                "medir."))

    f = t["ahora_frente_a_antes"]
    d = t["dias_por_encima_de_0_9_pct"]
    yield estudio(
        "¿Cómo se sabe si un otoño es «mejor de lo normal»?", EMPATE,
        "Comparándolo con los diez años anteriores, uno a uno. No acierta más, pero deja de exagerar.",
        "Mismo acierto y menos notas exageradas",
        por_que("Un «70 %» dice poco si no se sabe qué es lo habitual en esa fecha y en ese monte. El problema es "
                "cómo calcular lo habitual."),
        pasos("Antes se hacía la media del tiempo de varios años y se puntuaba ese otoño medio, que en realidad "
              "nunca ha existido.",
              "Ahora se puntúa cada año por separado, con el tiempo que hizo, y después se hace la media de las "
              "notas.",
              f"Se compararon las dos formas con {f['citas']} citas que la app no conocía."),
        salio(f"En acierto empatan: {de100(f['auc'])} de cada 100 ahora y {de100(f['auc_rival'])} antes. Lo que "
              f"cambia son las exageraciones: antes, un {numero(d['antes'], 1)} % de los días normales pasaba de 90. "
              "Ahora, ninguno."),
        ejemplo("Un otoño con lluvia todas las semanas no existe, pero la media de diez años sí lo parece. Por eso "
                "la forma antigua veía condiciones perfectas donde lo normal es que algunos años falle el agua."),
        en_la_app("«Lo habitual» es lo que habría dado la app en esa misma fecha en cada uno de los diez años "
                  "anteriores."))


# ── Cuándo salir ─────────────────────────────────────────────────────────────

def las_seis_setas():
    m, o = _json("boletus_when_blend")["citas"], _json("old_citations_exam")["un_modelo_por_seta"]
    filas = []
    for clave, nombre in (("edulis", "Boletus edulis"), ("pinophilus", "Boletus pinophilus"),
                          ("aereus", "Boletus aereus"), ("reticulatus", "Boletus reticulatus")):
        t, a = m[f"modernas {clave} temporada"], m[f"modernas {clave} años"]
        filas.append((f"<i>{nombre}</i>", de100(t["mezcla_ahora"]), de100(t["calendario"]), de100(a["mezcla_ahora"]), a["citas"]))
    for clave, nombre, citas in (("niscalo", "Níscalo", "1.475"), ("cardo", "Seta de cardo", "407")):
        app, cal = o[clave]["tabla"]["app"], o[clave]["tabla"]["calendario"]
        filas.append((nombre, de100(app[0]), de100(cal[0]), de100(app[1]), citas))
    return tabla(("Seta", "La temporada, hoy", "La temporada, un calendario", "El año bueno o malo, hoy", "Citas"), filas) + (
        "<p class='pie'>España y Portugal, de 2010 a 2026. En el año, un calendario saca entre 52 y 54, casi como el azar.</p>")


def capitulo_cuando():
    b = _json("boletus_when_blend")
    c, cos = b["citas"], b["cosechas_edulis_cesefor_correlacion_de_rangos"]
    mt, ma = c["modernas boletus temporada"], c["modernas boletus años"]
    vt, va = c["viejas boletus temporada"], c["viejas boletus años"]
    ceros = c["modernas boletus nota 0 el día de la cita"]
    x = _json("boletaculo_exploracion")
    toda, decima = x["cuantos_datos"]["España · 1"]["A"], x["cuantos_datos"]["España · 0.1"]["A"]
    auc = lambda d, k: d[k]["resto_de_España"]["auc"]
    ex = _json("shadow_exam_cesefor")
    s = _json("boletus_season_study")
    n = _json("niscalo_cardo_when_study")
    nc = n["centro_corregido_2026-12-31"]
    o = _json("old_citations_exam")["examen"]
    ciega = _json("colmenillas_blind_exam")["centro"]
    reb = _json("rebozuelo_when_study")

    yield estudio(
        "¿Qué dice la ciencia sobre cuándo salen los boletus?", HECHO,
        "Manda el agua de julio a octubre, y manda el año. La temperatura influye menos.",
        "Manda la lluvia de verano y otoño",
        por_que("Antes de tocar la fórmula convenía saber qué se ha medido ya en el monte, con parcelas y balanzas."),
        pasos("Se buscaron estudios con parcelas visitadas cada semana o con muchos años seguidos. Se reunió una "
              "veintena, la mayoría de pinares de Soria, Cataluña y el centro de Europa.",
              "De cada uno se apuntó qué influía en la cosecha, cuánto, y con cuántos años de datos.",
              "Se comparó con lo que hacía la fórmula de la app, pieza a pieza."),
        salio("En el estudio más completo de los leídos, con 19 parcelas de pino silvestre visitadas cada semana "
              "durante ocho años, el año explica el 42 % de los cambios en la cosecha, y el sitio, el 34 %. Un buen "
              "pinar en un mal año da poco."),
        en_la_app("La primera fórmula de los boletus daba mucho peso a la temperatura del suelo y a una «bajada de "
                  "temperatura tras la lluvia». No se encontró ningún estudio que respaldara lo segundo. Por eso las "
                  "reglas nuevas del níscalo y de la seta de cardo usan solo época, lluvia de varias semanas y "
                  "temperatura."),
        limites("Los estudios se contradicen entre sí, que es normal con 10 o 20 años de datos. De varios solo se "
                "pudo leer el resumen."))

    yield estudio(
        "¿Acertaba la primera fórmula de la app?", NO,
        "Distinguía algo los años buenos de los malos, pero no más que mirar la lluvia. Y acertaba la fecha peor "
        "que un calendario.",
        "Un calendario acertaba más",
        por_que("La primera fórmula se escribió a mano y se ajustó con 91 citas de Madrid. Había que examinarla con "
                "citas que no hubiera visto."),
        pasos("Se juntaron 223 citas del centro de España que no se habían usado nunca.",
              "Primera pregunta: ¿da más nota al año en que hubo setas que a la misma fecha de otros años? Segunda: "
              "¿acierta el día entre todos los del año?",
              "Se le pusieron rivales muy sencillos. En la primera, sumar la lluvia de un mes. En la segunda, un "
              "calendario que solo sabe en qué mes salen."),
        # HONEST_VALIDATION.md
        figura("Prueba con 223 citas que la fórmula nunca había visto. Aciertos de cada 100", aciertos([
            ("El año", [("Primera fórmula", 0.590, "antes", (0.558, 0.624)), ("Sumar la lluvia", 0.622, "rival")]),
            ("El día, en todo el año", [("Primera fórmula", 0.720, "antes"), ("Un calendario", 0.788, "rival")])], tope=90)),
        salio("Distinguía algo los años buenos, 59 de cada 100, pero sumar la lluvia daba 62. Y en la fecha perdía "
              "contra el calendario: 72 frente a 79."),
        p("Por qué antes parecía mejor", "Los dosieres anteriores daban 79 u 80 de cada 100. Esa cifra salía de una pregunta fácil: distinguir "
          "octubre de enero. Un calendario también la contesta, y mejor."),
        en_la_app("Fue el motivo de rehacer todo lo que sigue. Tal como era, esa fórmula ya no está en la app."))

    yield estudio(
        "¿Qué forma de aprender funciona mejor?", SI,
        "Las que aprenden de muchas citas a la vez ganan a las sencillas, y mejoran cuantas más citas tienen.",
        "Aprender de citas de toda España funciona",
        por_que("Una fórmula escrita a mano tiene un techo. Un modelo que aprende busca por su cuenta qué tiempo "
                "hizo antes de cada cita."),
        pasos("Se juntaron 1.784 citas de boletus, de 2009 a 2026, con el tiempo de los meses anteriores: lluvia, "
              "temperatura, humedad, nieve y hasta el verdor visto desde satélite.",
              "Se enseñaron a varios tipos de modelo, del más sencillo al más complejo, y se hizo también una mezcla "
              "de todos.",
              "A cada uno se le preguntaba por años que no había visto mientras aprendía.",
              "Se repitió con menos citas, para saber si con más se acertaría más, y quitando cada tipo de dato, "
              "para saber cuál hacía falta."),
        figura("Distinguir años, en citas de 2009 a 2026. Aciertos de cada 100", aciertos([(None, [
            ("Un calendario", auc(toda, "calendario"), "rival"), ("Modelo sencillo", auc(toda, "sencillo (6 variables)"), "antes"),
            ("Árboles de decisión", auc(toda, "árboles potenciados (LightGBM)"), "antes"),
            ("Red neuronal", auc(toda, "red neuronal"), "antes"), ("Mezcla de todos", auc(toda, "mezcla de todos"), "nuestro")])],
            tope=80)),
        salio("El modelo sencillo casi no distingue años, y con más citas no mejora. Los demás sí: con una décima "
              f"parte de las citas, la mezcla acierta {de100(auc(decima, 'mezcla de todos'))} de cada 100, y con "
              f"todas, {de100(auc(toda, 'mezcla de todos'))}. La red neuronal sola da algo más en esta pregunta, pero "
              "la mezcla gana en las de la temporada."),
        p("Qué dato pesa más", "Lo que más se nota al quitarlo es la lluvia, y después la temperatura, aunque ninguno es imprescindible "
          "por sí solo. El verdor desde satélite no aportó nada."),
        en_la_app("De aquí sale el modelo que hoy comparte con la fórmula la fecha de los boletus (estudios 12 y "
                  "13). Aprende solo de citas de licencia libre, lo que cuesta unos dos puntos."),
        limites("Aprende de citas, no de kilos. Sabe si alguien encontró setas, no cuántas había."))

    yield estudio(
        "¿Aguanta ese modelo un examen que no conoce?", PARTE,
        "Acierta las semanas buenas mejor que un calendario. Los años, no mejor que la lluvia.",
        "Aprueba las semanas, no los años",
        por_que("Las citas las apuntan aficionados cuando salen al monte. En las parcelas científicas se pesan cada "
                "semana todas las setas, vaya gente o no. Es el mejor examen que existe, y solo se puede hacer "
                "limpio una vez."),
        pasos("El modelo aprendió de 1.039 citas de licencia libre, todas de fuera del centro de España. Después se "
              "«congeló»: si alguien lo cambia, salta una prueba.",
              "Se escribió qué tenía que cumplir: acertar las semanas mejor que un calendario, y los años mejor que "
              "la lluvia.",
              "Se calcularon sus notas y se guardaron. Solo entonces se abrieron las cosechas: cinco otoños semana a "
              "semana y los totales de 28 años."),
        figura("Lo que dijo el modelo y lo que se cosechó en parcelas científicas. 0 es nada que ver y 1, coincidencia total",
               barras([("Qué semanas de cada otoño fueron mejores", [
                            ("Modelo", ex["semanas_media"]["modelo"], "nuestro"),
                            ("Calendario", ex["semanas_media"]["calendario"], "rival")]),
                       ("Qué años fueron mejores", [
                            ("Modelo", ex["anios"]["modelo"], "nuestro", ex["anios_ic95"]["modelo"]),
                            ("Lluvia", ex["anios"]["lluvia"], "rival", ex["anios_ic95"]["lluvia"])])], decimales=2, tope=1)),
        salio("Aquí no se cuentan aciertos, sino si el orden coincide. En las semanas saca "
              f"{numero(ex['semanas_media']['modelo'], 2)} y el calendario, "
              f"{numero(ex['semanas_media']['calendario'], 2)}: aprueba. En los años saca "
              f"{numero(ex['anios']['modelo'], 2)} y la lluvia, {numero(ex['anios']['lluvia'], 2)}: suspende."),
        p("Con citas del centro de España", "Frente a días con gente en el campo acierta 88 de cada 100, y un calendario, 83. Frente a días con "
          "buscadores de setas, 76 y 73. Entre años, 69 y 53."),
        en_la_app("Como no cumplió todo lo escrito, no se enseñó solo. Más tarde se mezcló con la fórmula (estudio "
                  "13). También se intentó que aprendiera de las cosechas: tampoco cumplió, y no se usa."),
        limites("Con 28 años, la ventaja de la lluvia puede ser casualidad. Además, algunas de esas cifras ya se "
                "habían visto durante la investigación, así que el examen no fue del todo a ciegas."))

    yield estudio(
        "¿Cuándo salir a por boletus? La versión de hoy", SI,
        "La fórmula corregida, mezclada con el modelo que aprende, acierta más que antes. En la temporada iguala a un "
        "calendario. Lo que añade es saber si el año viene bueno o malo.",
        "Temporada, 77 de cada 100. Año,&nbsp;64",
        por_que("La fórmula y el modelo que aprende fallan en cosas distintas. Además, al mirar los días en que la "
                "app daba un cero y alguien había encontrado boletus, aparecieron dos reglas que estaban mal."),
        pasos("Se corrigió la fórmula. Antes, mucha lluvia podía bajar la nota, y el suelo seco la dejaba en cero. "
              "Ahora más lluvia nunca resta, y el frío o la sequía la bajan poco a poco.",
              "Se mezcló con el modelo congelado del estudio anterior.",
              "Antes de medir se escribió qué debía cumplir: mejorar con citas modernas y con antiguas, y no "
              "empeorar con las cosechas.",
              "La primera mezcla cumplía, pero se descartó porque lo habitual daba saltos de hasta 24 puntos de un "
              "día al siguiente. La de hoy es más suave."),
        figura("Boletus, citas de toda España y Portugal. Aciertos de cada 100", aciertos([
            (f"La temporada, {numero(mt['citas'])} citas de 2010 a 2026", [
                ("Primera fórmula", mt["formula_antes"], "antes"), ("Un calendario", mt["calendario"], "rival"),
                ("Hoy", mt["mezcla_ahora"], "nuestro")]),
            ("El año bueno o malo, las mismas citas", [
                ("Primera fórmula", ma["formula_antes"], "antes"), ("Hoy", ma["mezcla_ahora"], "nuestro")]),
            (f"La temporada, {vt['citas']} citas de 1975 a 2009", [
                ("Primera fórmula", vt["formula_antes"], "antes"), ("Un calendario", vt["calendario"], "rival"),
                ("Hoy", vt["mezcla_ahora"], "nuestro")]),
            ("El año bueno o malo, las mismas citas", [
                ("Primera fórmula", va["formula_antes"], "antes"), ("Hoy", va["mezcla_ahora"], "nuestro")])], tope=90)),
        salio(f"En la temporada pasa de {de100(mt['formula_antes'])} a {de100(mt['mezcla_ahora'])} de cada 100 y "
              f"alcanza al calendario. En el año, de {de100(ma['formula_antes'])} a {de100(ma['mezcla_ahora'])}. Los "
              f"días en que alguien encontró boletus y la app daba un cero bajan del {numero(ceros['antes'] * 100)} "
              f"al {numero(ceros['ahora'] * 100)} %."),
        p("Con cosechas de verdad", f"La coincidencia con las semanas buenas sube de {numero(cos['semanas_5_otoños']['formula_antes'], 2)} a "
          f"{numero(cos['semanas_5_otoños']['mezcla_ahora'], 2)}. Con los años buenos se queda igual "
          f"({numero(cos['años_1995_2022_15sep_30nov']['formula_antes'], 2)} y "
          f"{numero(cos['años_1995_2022_15sep_30nov']['mezcla_ahora'], 2)})."),
        en_la_app("Es la nota de los cuatro boletus que se ve hoy. Cambia la fecha, no la ladera: todas las de una "
                  "comarca suben o bajan a la vez."),
        limites("Frente a la versión inmediatamente anterior, la mejora en la temporada es clara. La de los años "
                "puede ser casualidad. El próximo examen limpio será el otoño de 2027."))

    r, t = s["misma_regla_que_el_niscalo"]["cosechas_edulis"]["semanas"], s["solo_añadir_temporada"]["Ds"]
    yield estudio(
        "¿Se puede usar para los boletus la regla del níscalo?", NO,
        "No. Parecía mejor con las citas, pero fallaba con las cosechas. Solo se aprovechó la temporada.",
        "Descartada. Solo se añadió la temporada",
        por_que("La regla nueva del níscalo (estudio 15) funcionó bien. Lo lógico era probarla también con los "
                "boletus."),
        pasos("Se ajustó la misma receta, época, lluvia y temperatura, con citas de boletus de fuera del centro.",
              "Se examinó dos veces: primero con citas y después con las cosechas de las parcelas.",
              "Aparte, se probó a quedarse con una sola pieza: dar a cada boletus su temporada."),
        salio("Con las citas subía de 66 a 77 de cada 100. Con las cosechas, en cambio, la coincidencia con las "
              f"semanas buenas caía de {numero(r['app'], 2)} a {numero(r['regla'], 2)}. Cuando dos exámenes se "
              "contradicen, se hace caso a las cosechas: no dependen de cuándo sale la gente."),
        en_la_app("La regla se descartó. Se quedó la temporada de cada boletus, que subió el acierto de "
                  f"{de100(t['app'])} a {de100(t['con_temporada'])} de cada 100 en el centro. Fuera de ella, la nota "
                  "es muy baja."),
        limites("De 402 citas, 9 quedan fuera de la temporada. Alguna vez la app dirá que no es época y alguien "
                "encontrará un boletus."))

    def antes_ahora(clave):
        q = nc[clave]
        return aciertos([
            ("Frente a días con buscadores de setas", [("Regla anterior", q["Ds"]["antes"], "antes"),
                                                       ("Un calendario", q["Ds"]["calendario"], "rival"), ("Hoy", q["Ds"]["ahora"], "nuestro")]),
            ("Frente a la misma fecha de otros años", [("Regla anterior", q["A"]["antes"], "antes"),
                                                       ("Un calendario", q["A"]["calendario"], "rival"), ("Hoy", q["A"]["ahora"], "nuestro")])], tope=90)

    sem, anios = n["cosechas_niscalo_correlacion_de_rangos"]["semanas_media_5_otoños"], n["cosechas_niscalo_correlacion_de_rangos"]["años_1997_2022"]
    yield estudio(
        "¿Cuándo salir a por níscalos?", SI,
        "La regla nueva junta época, lluvia y temperatura. Acierta más que la anterior y distingue años, cosa que un "
        "calendario no hace.",
        "El año, 67 de 100. Antes, 58",
        por_que("El níscalo usaba la fórmula de los boletus con otros números, y acertaba menos que un calendario. "
                "Una de sus piezas, la humedad del suelo, ordenaba los días igual que una moneda al aire."),
        pasos("Se escribió una regla de tres piezas: en qué época estamos, cuánto ha llovido en las últimas semanas "
              "y qué temperatura ha hecho.",
              "Se ajustó con 416 citas de licencia libre, todas de fuera del centro de España.",
              "Se examinó en el centro, con unas 360 citas y en años que no había visto. Después, con las cosechas "
              "de las parcelas."),
        figura("Níscalo en el centro de España. Aciertos de cada 100", antes_ahora("niscalo")),
        salio(f"Frente a días en que otros buscaban setas sube de {de100(nc['niscalo']['Ds']['antes'])} a "
              f"{de100(nc['niscalo']['Ds']['ahora'])} de cada 100 e iguala al calendario. Donde le gana es en el año: "
              f"{de100(nc['niscalo']['A']['ahora'])} frente a {de100(nc['niscalo']['A']['calendario'])}."),
        ejemplo("Un 20 de noviembre tras un otoño seco y otro tras un mes de lluvia. Para un calendario son el mismo "
                "día. La regla da más nota al segundo."),
        en_la_app("Es la nota del níscalo de hoy. En la ficha se ve cuánto pesan la lluvia y la temperatura de las "
                  "últimas semanas."),
        limites(f"Con cosechas de verdad mejora en las semanas ({numero(sem['antes'], 2)} a "
                f"{numero(sem['ahora'], 2)}), pero no en los años: {numero(anios['antes'], 2)} antes y "
                f"{numero(anios['ahora'], 2)} ahora. Esa bajada puede ser casualidad."))

    yield estudio(
        "¿Cuándo salir a por seta de cardo?", SI,
        "La misma receta, ajustada a ella. Mejora en todo, con menos citas.",
        "El año, 65 de 100. Antes, 59",
        por_que("La seta de cardo vive en pastos, no en bosques, y tiene dos temporadas: el otoño y otra más corta "
                "en primavera. Con la fórmula de los boletus tampoco salía bien."),
        pasos("Se usó la misma receta del níscalo: época, lluvia y temperatura, con sus dos temporadas.",
              "Se ajustó con las 40 citas de licencia libre que había fuera del centro.",
              "Se examinó en el centro, con unas 210 citas."),
        figura("Seta de cardo en el centro de España. Aciertos de cada 100", antes_ahora("cardo")),
        salio(f"Mejora en todo. En el año pasa de {de100(nc['cardo']['A']['antes'])} a "
              f"{de100(nc['cardo']['A']['ahora'])} de cada 100, y frente a días con buscadores de setas, de "
              f"{de100(nc['cardo']['Ds']['antes'])} a {de100(nc['cardo']['Ds']['ahora'])}."),
        en_la_app("Es la nota de la seta de cardo de hoy."),
        limites("Con 40 citas para ajustarla, es la menos segura de las seis. Además, es una seta de terreno bajo y "
                "abierto, y nuestras comarcas son de montaña."))

    filas = []
    for k, nombre in (("niscalo", "Níscalo"), ("cardo", "Seta de cardo"), ("edulis", "<i>B. edulis</i>"), ("pinophilus", "<i>B. pinophilus</i>"),
                      ("aereus", "<i>B. aereus</i>"), ("reticulatus", "<i>B. reticulatus</i>")):
        q = "app" if k in ("niscalo", "cardo") else "congelado"
        a_, t_ = o[k]["año"], o[k]["temporada"]
        filas.append((nombre, a_["citas"], f"<b>{de100(a_[q][0])}</b> ({de100(a_[q][1])}–{de100(a_[q][2])})", de100(t_[q][0]), de100(t_["calendario"][0])))
    yield estudio(
        "¿Se sostiene todo esto con citas antiguas?", SI,
        "Sí. Con 1.577 citas de 1975 a 2009, que ningún modelo había visto, las seis setas distinguen años mejor que el azar.",
        "Las seis setas aprueban",
        por_que("Todo lo anterior se hizo con citas de 2010 a 2026. Un buen modelo tiene que servir también en años "
                "que nadie miró mientras se construía."),
        pasos("Se bajaron 1.577 citas de 1975 a 2009, de España y Portugal. Muchas son de herbarios y de sociedades "
              "micológicas.",
              "Se reconstruyó el tiempo que hizo aquellos años.",
              "Se escribió qué hacía falta para aprobar, y se pasaron los modelos tal como estaban, sin tocarlos."),
        tabla(("Seta", "Citas", "El año (margen)", "La temporada", "Un calendario"), filas),
        "<p class='pie'>Níscalo y cardo, con su regla. Boletus, con el modelo que aprende, que es la mitad de la versión de hoy. "
        "50 es echar una moneda al aire.</p>",
        salio("En el año, las seis setas quedan por encima de 50 con todo su margen. En la temporada, cinco igualan "
              "o superan al calendario, y <i>B. pinophilus</i> se queda dos puntos por debajo."),
        p("Cada seta, su modelo", "Se probaron entre cinco y ocho opciones por seta, y ninguna es la mejor para todas. Por eso níscalo y "
          "cardo usan una regla, y los boletus, otra."),
        en_la_app("De aquí salió la idea de mezclar los dos modelos de los boletus (estudio 13). Las citas antiguas "
                  "de licencia libre están guardadas para entrenar en el futuro."),
        limites("En el centro de España hay muy pocas antiguas: 35 de <i>B. edulis</i> y 50 de níscalo. Y este "
                "examen ya está gastado: el siguiente necesita citas nuevas."))

    yield estudio(
        "¿Estropean los errores de las citas el resultado?", SI,
        "Poco. Lo que más limita es tener pocas citas, no que tengan fallos.",
        "Aguanta fechas y sitios imprecisos",
        por_que("Las citas tienen fallos: una fecha apuntada de memoria, un punto mal puesto en el mapa. Había que "
                "saber si eso estropea lo que aprende la app."),
        pasos("Se estropearon a propósito las citas modernas: fechas movidas una o dos semanas, sitios movidos hasta "
              "25 km y la mitad de las fechas inventadas.",
              "Se volvió a pasar el examen con cada versión estropeada.",
              "Aparte, se calculó cuánto puede bailar un resultado solo por tener pocas citas."),
        # EXAMEN_CITAS_ANTIGUAS.md, apartado 3
        tabla(("Qué se estropeó a propósito", "Níscalo, el año", "<i>B. edulis</i>, el año"), (
            ("Nada", "62", "63"), ("Fechas movidas hasta una semana", "62", "61"), ("Fechas movidas hasta dos semanas", "62", "57"),
            ("Sitio movido hasta 25 km", "61", "64"), ("La mitad de las fechas, inventadas", "60", "58"))),
        salio("El níscalo casi no lo nota. <i>B. edulis</i> baja unos seis puntos cuando las fechas se mueven dos "
              "semanas. En cambio, con 90 citas el resultado puede bailar cinco puntos arriba o abajo por pura "
              "suerte."),
        p("Por qué aguanta", "La lluvia de varias semanas cambia poco de un día a otro, y la de un pueblo se parece a la del de al "
          "lado. Una fecha o un sitio aproximados sirven."),
        en_la_app("Se pueden aprovechar citas antiguas y de herbario aunque no sean exactas. Para aprender cuándo "
                  "salen, basta con la comarca y el día."),
        limites("Esto vale para el cuándo. Para saber la ladera, un punto mal puesto sí importa."))

    alt = _json("altitud_por_region")["regiones"]["norte húmedo"]["todos"]
    yield estudio(
        "¿Sirve la app fuera de sus comarcas?", SI,
        "Para saber cuándo salir, sí. Acierta casi igual en otras zonas de España.",
        "Sí, en casi toda España",
        por_que("Antes de abrir comarcas en otras regiones hay que saber si los modelos funcionan allí o si solo "
                "valen para el centro."),
        pasos("Se separaron las citas por zonas de España.",
              "En cada zona se hizo la misma pregunta: el día de la cita, frente a días en que otros buscaban setas "
              "por allí.",
              "Se usaron los mismos modelos en todas, sin ajustarlos a cada región."),
        # PLAN_DE_EXPANSION.md, apartado 3
        tabla(("La temporada, aciertos de cada 100", "Boletus", "Níscalo", "Seta de cardo"), (
            ("<b>Centro (hoy)</b>", "70", "76", "68"), ("Navarra, País Vasco, La Rioja, Cantabria", "70", "78", "76"),
            ("Asturias, Galicia, norte de León", "69", "80", "pocas citas"), ("Cataluña", "70", "76", "pocas citas"),
            ("Aragón y Pirineo occidental", "64", "77", "pocas citas"), ("Extremadura, Andalucía, sur", "71", "73", "62"), ("Teruel, Cuenca, Levante", "81 (18 citas)", "78", "70 (28 citas)"))),
        "<p class='pie'>Medido antes de la última mejora de los boletus. Hoy el centro da 76.</p>",
        salio("Los boletus dan entre 64 y 71 donde hay citas de sobra, y el centro, 70. El níscalo, entre 73 y 80. "
              "Las diferencias son pequeñas."),
        en_la_app("Lo que cuesta al abrir una comarca es comprobar los permisos y los mapas, no la predicción. Por "
                  "eso cada comarca nueva empieza por la parte legal."),
        p("Un aviso para el mapa", f"En el norte húmedo los boletus salen mucho más abajo, porque hace el mismo fresco. Con las alturas del "
                                   f"centro, la fórmula daba un cero a {alt['cero_antes_pct']} de cada 100 citas del norte. Antes de abrir allí "
                                   "una comarca hay que corregirlo."),
        limites("La regla del níscalo se ajustó en parte con citas de esas regiones, así que ahí el resultado es "
                "algo optimista. Y esto habla de cuándo salir, no de a qué ladera ir."))

    yield estudio(
        "¿Se puede añadir el rebozuelo?", NO,
        "Todavía no. Acierta 54 de cada 100, y el mínimo que se había fijado era 65.",
        "Suspende: 54 de cada 100",
        por_que("El rebozuelo llenaría el hueco de mayo y junio, cuando la app tiene poco que ofrecer."),
        pasos("Antes de mirar nada se fijó el mínimo para aprobar: 65 de cada 100.",
              "De las 753 citas de licencia libre de fuera del centro se usaron las 89 de sitios de verano seco, que "
              "son los más parecidos.",
              f"Se ajustó la misma receta del níscalo y se examinó en el centro, con {reb['citas']['centro']} citas."),
        salio("Acierta 54 de cada 100. El motivo es la época: en el centro, el 63 % de las citas son de mayo y "
              "junio, y en el norte, el 17 %. No hay de dónde aprenderla. El tiempo sí cuenta: distingue las "
              "primaveras buenas de las malas 66 de cada 100 veces."),
        en_la_app("No se ha añadido. En la beta se preguntará a los invitados si los han visto, y el examen se "
                  "repetirá cuando haya al menos 40 citas nuevas."),
        limites("Las citas antiguas del centro dicen lo contrario: más en otoño que en primavera. Hay que "
                "preguntárselo a quien los coja en la sierra. Su confusión más seria es la seta del olivo, que es "
                "tóxica."))

    yield estudio(
        "¿Y las colmenillas?", NO,
        "Se acierta la temporada, pero ni el sitio ni apenas el año. Y crudas son tóxicas. No están en el mapa.",
        "Solo se acierta la temporada",
        por_que("Las colmenillas salen de marzo a mayo, cuando la app tiene muy poco que ofrecer. Son muy buscadas, "
                "y también delicadas."),
        pasos("Se probaron dos recetas con 220 citas de licencia libre: una con la fecha, la lluvia y la "
              "temperatura, y otra con el calor acumulado desde enero, como en un estudio de Misuri. Ganó la primera.",
              "Primer examen: 134 citas del centro de España.",
              f"Segundo examen, a ciegas: {ciega['citas']} citas de 1983 a 2009 que nadie había tocado.",
              "Aparte, se buscó algo en el terreno que señalara sus sitios: ríos, altitud o árboles."),
        figura("¿Primavera buena o mala? Aciertos de cada 100", aciertos([(None, [
            ("Primer examen, 134 citas", 0.67, "antes", (0.54, 0.78)),  # COLMENILLAS.md, apartado 3
            (f"Citas antiguas, {ciega['citas']}", ciega["por_cita"][0], "nuestro", ciega["por_cita"][1:])])], tope=90, etiqueta=200)),
        salio("La temporada la acierta, igual que un calendario. El año prometía, con 67 de cada 100, pero el "
              "segundo examen lo dejó en 59, con el margen rozando la moneda al aire. Del sitio no se encontró nada "
              "que sirviera."),
        en_la_app("No están en el mapa ni se anuncian. La regla se calcula cada primavera sin enseñarla, y se "
                  "decidirá en 2030 con más años."),
        limites("Crudas o poco hechas son tóxicas. Y la <i>Gyromitra</i>, que puede matar, se confunde con ellas y "
                "sale en los mismos meses. Antes de mencionarlas haría falta un micólogo."))


# ── Dónde buscar ─────────────────────────────────────────────────────────────

def capitulo_donde():
    s = _json("site_study")
    azar, otra = s["frente_a_un_punto_al_azar_a_menos_de_25_km"], s["frente_a_otra_seta_de_bosque_a_menos_de_25_km"]
    ar = s["frente_a_un_punto_al_azar_con_arboles_y_cita_con_arboles"]
    f = "fórmula de sitio de la app*"
    nc = _json("niscalo_cardo_when_study")["donde"]
    fo = _json("forest_layers")["comarcas"]
    fu = _json("fire_layers")["comarcas"]

    nav = _json("navarra_ladera")["principal"]

    def fila(d, zona="centro"):
        q = d[f][zona]
        return q["auc"], tuple(q["ic95"])
    a1, a2, a3 = fila(azar), fila(ar), fila(otra)
    yield estudio(
        "¿Señala el mapa dónde salen los boletus?", PARTE,
        "Descarta bien lo que no es bosque bueno. No distingue un pinar con boletus de otro con otras setas.",
        "Mejor que al azar, no mejor que otro buen bosque",
        por_que("Acertar la semana es la mitad del trabajo. La otra mitad es saber a qué ladera ir."),
        pasos("Se eligieron las citas de boletus con menos de 250 metros de error: 752 en toda España, y se miró "
              "sobre todo el centro.",
              "Cada sitio se comparó con otros a menos de 25 km: un punto cualquiera, un punto con árboles y un "
              "sitio donde alguien había citado otra seta de bosque.",
              "Se preguntó a cuál daba más nota la parte de la fórmula que mira la ladera.",
              "Después se probaron modelos que aprendían con el relieve, el clima y la edad y el espesor del bosque."),
        figura("El sitio de la cita, ¿tiene más nota que…? Aciertos de cada 100", aciertos([(None, [
            ("Un punto cualquiera", a1[0], "nuestro", a1[1]), ("Un punto con árboles", a2[0], "nuestro", a2[1]),
            ("Un sitio con otras setas", a3[0], "nuestro", a3[1])])], tope=90)),
        salio(f"Frente a un punto cualquiera acierta {de100(a1[0])} de cada 100. Frente a otro bosque donde también "
              f"salen setas, {de100(a3[0])}: casi una moneda al aire. Ninguno de los modelos probados lo mejoró. De "
              "todo lo que hay en la ladera, lo que más aporta es el árbol."),
        p("La prueba más dura", f"En enero de 2027 se repitió en dos cotos de Navarra, con {numero(nav['sitios'])} sitios de "
                                f"{nav['personas']} personas, comparando cada boletus con las otras setas que había encontrado esa misma "
                                f"persona. Las reglas se escribieron antes. Salió {de100(nav['valor'])}: una moneda al aire. Un modelo que "
                                "aprendía de esas mismas setas tampoco lo mejoró. Dentro de un hayedo, lo que hace bueno un rincón no está en "
                                "los mapas que existen."),
        ejemplo("Entre un campo de cultivo y un pinar de montaña, la app acierta. Entre dos pinares vecinos igual de "
                "buenos, no sabe cuál elegir."),
        en_la_app("Por eso la app dice «condiciones». Un 80 % significa muy buenas condiciones, no que vaya a haber "
                  "setas ocho de cada diez veces."),
        limites("Una de cada cinco citas cae donde el mapa no pone árboles: puede ser un claro, un borde o un error "
                "del GPS. Para avanzar hacen falta salidas al monte que apunten también los «no encontré nada»."))

    yield estudio(
        "¿Y dónde buscar níscalos y seta de cardo?", PARTE,
        "Con el níscalo, lo que importa es acertar con el pinar. Dentro de él, el mapa apenas distingue.",
        "Encuentra el pinar, no el rincón",
        por_que("Son setas de terrenos muy distintos: una de pinar y otra de pasto. Había que ver si el mapa señala "
                "bien cada uno."),
        pasos("Se repitió el examen anterior con las dos.",
              "Con el níscalo se hizo dos veces: en cualquier terreno y solo dentro del pinar, para ver si distingue "
              "un pinar de otro.",
              "Se probaron además la altitud, la pendiente, la orientación, la edad del pinar y el tipo de pino.",
              "Con la seta de cardo se contó cuántas citas caen en pastos."),
        figura("Níscalo frente a sitios con otras setas. Aciertos de cada 100", aciertos([(None, [
            ("En cualquier terreno", nc["niscalo"]["app_frente_a_otras_setas"][0], "nuestro", nc["niscalo"]["app_frente_a_otras_setas"][1:]),
            ("Dentro del pinar", nc["niscalo"]["app_dentro_del_pinar_frente_a_otras_setas"][0], "nuestro",
             nc["niscalo"]["app_dentro_del_pinar_frente_a_otras_setas"][1:])])], tope=80)),
        salio("Con el níscalo, lo que importa es acertar con el pinar. Dentro de él, nada de lo probado ayudó. En la "
              f"seta de cardo, el {nc['cardo']['pastizal_en_las_citas_pct']} % de las citas está en pastos, y en un "
              f"punto cualquiera, el {nc['cardo']['pastizal_al_azar_pct']} %."),
        en_la_app("El mapa marca los pinares y los pastos. Lo que puede afinar el sitio son los setales de cada "
                  "persona (estudio 31)."),
        limites(f"De seta de cardo solo hay {nc['cardo']['citas_precisas']} citas precisas. Y uno de cada cinco "
                "níscalos se citó donde el mapa no pone árboles: ahí la app da un cero."))

    yield estudio(
        "¿Es correcto el mapa de árboles y de suelo?", HECHO,
        "Ahora sale de mapas oficiales en las diez comarcas.",
        "En las diez, mapas oficiales",
        por_que("Si el mapa dice encina donde hay pino, la nota sale mal aunque el tiempo sea perfecto. En Castilla "
                "y León, los árboles y el suelo estaban estimados."),
        pasos("Se sustituyeron por el mapa forestal y el de rocas oficiales.",
              "Se contó cuánto cambiaba en cada comarca.",
              "Se comprobó en Madrid, donde había otro mapa oficial con el que comparar."),
        tabla(("Comarca", "Puntos donde cambió el árbol", "Bosque sobre caliza"), tuple((n_, f"{numero(fo[k]['arbol_que_cambia_pct_de_lo_sustituido'])} %", f"{numero(fo[k]['suelo_calizo_ha'])} ha") for k, n_ in (("avila_gredos", "Ávila y Gredos"), ("segovia_montes", "Montes de Segovia"), ("soria_pinar_grande", "Pinar Grande"), ("soria_urbion", "Urbión")))),
        salio("En Ávila y Gredos, el árbol estaba mal en la mitad de los puntos. Y en Pinar Grande aparecieron más "
              "de 8.000 hectáreas de caliza, un suelo que a los boletus no les va. En Madrid, el mapa nuevo y el que "
              "ya había coinciden entre el "
              f"{numero(min(v['examen_madrid_coincide_pct'] for v in fo.values() if v.get('examen_madrid_coincide_pct')), 1)} "
              "y el "
              f"{numero(max(v['examen_madrid_coincide_pct'] for v in fo.values() if v.get('examen_madrid_coincide_pct')), 1)} "
              "% de los puntos."),
        en_la_app("Las diez comarcas usan ya mapas oficiales."),
        limites("El mapa dibuja cuadros de 50 o 75 metros. No ve un grupo pequeño de árboles, un claro ni una corta "
                "reciente."))

    yield estudio(
        "¿Cuenta el mapa los incendios?", HECHO,
        "Sí. El bosque quemado se marca en el mapa y la app no lo recomienda.",
        "En Gredos ardió el 58 %",
        por_que("Un pinar quemado no da boletus, y además puede ser peligroso o estar cerrado. Sin este dato, la app "
                "lo seguía recomendando."),
        pasos("Se bajaron los límites oficiales de los incendios de 2025 y 2026.",
              "Dentro de cada uno se compararon imágenes de satélite de antes y de después, para separar lo que "
              "ardió de lo que se salvó.",
              "Como control, se hizo lo mismo en bosque que no había ardido. Así se sabe cuántas falsas alarmas hay."),
        tabla(("Comarca", "Bosque", "Quemado en 2025 y 2026", "Parte del bosque"), tuple(
            (n, f"{numero(fu[k]['bosque_total_ha'])} ha", f"{numero(fu[k]['bosque_quemado_ha'])} ha",
             f"{numero(100 * fu[k]['bosque_quemado_ha'] / fu[k]['bosque_total_ha'])} %")
            for k, n in (("avila_gredos", "Ávila y Gredos"), ("sierra_oeste", "Sierra Oeste"), ("segovia_montes", "Montes de Segovia")))
            + (("Cantalojas–Galve", "21.300 ha", "3.400 ha", "16 %"),)),  # CANTALOJAS_GALVE.md
        salio("En Ávila y Gredos ardió más de la mitad del bosque de la comarca. En Lozoya, Alto Guadarrama, la "
              "Sierra del Rincón y Pinar Grande no ardió bosque en esos dos años."),
        en_la_app("Lo quemado se marca en el mapa, pierde la nota y no sale en ninguna recomendación."),
        limites("No sabemos cuándo vuelven las setas a cada zona quemada. Haría falta ir a verlo. Y hay que "
                "repetirlo después de cada verano."))

    yield estudio(
        "¿Está bien el relieve?", HECHO,
        "Había 128 puntos con picos falsos en Cantalojas. Están corregidos.",
        "128 puntos falsos corregidos",
        por_que("Al revisar Cantalojas aparecieron montes que no existen. Si la altitud está mal, también lo están "
                "el frío, la pendiente, el sol y los minutos andando."),
        pasos("Se buscó la causa. El mapa oficial de altitudes se hace con un láser desde un avión, y en algunos "
              "puntos había recogido rebotes que no son suelo.",
              "Se bajó el mapa con más detalle, se quitó lo que sobresalía de forma imposible y se corrigieron solo "
              "los puntos afectados.",
              "Se buscó lo mismo en las otras nueve comarcas. No había ninguno."),
        salio("Eran 128 puntos, unas 32 hectáreas. La altitud fallaba 90 metros de media, y en el peor, 378."),
        ejemplo("Un robledal que está a unos 1.500 metros aparecía a 1.831."),
        en_la_app("Cada comarca nueva pasa una revisión automática y se para si encuentra algo así."),
        limites("Un fallo muy ancho podría escaparse a esa revisión."))

    yield estudio(
        "¿Dice bien el mapa dónde se puede coger setas?", HECHO,
        "Sí, con los límites oficiales disponibles. Es lo que más se ha revisado, porque un error aquí cuesta una multa.",
        "Sin errores frente a los límites oficiales",
        por_que("Al principio no todos los límites salían de fuentes oficiales. Un error de nota estropea una mañana; "
                "uno de permisos cuesta una multa."),
        pasos("Se reunieron los límites oficiales: el parque nacional y sus zonas, las reservas, los montes públicos "
              "y los cotos.",
              "Se pusieron encima del mapa de la app y se contaron las hectáreas que no coincidían, en los dos "
              "sentidos: lo prohibido que salía permitido y lo permitido que salía prohibido.",
              "Se rehízo el mapa con esos límites y se volvió a contar."),
        # git show 104ebdd:data/validation/legal_zones_audit.json
        figura("Hectáreas que la app daba por permitidas y estaban prohibidas", barras([
            ("Antes de corregir", [("Montes de Segovia", 1335, "antes"), ("Sierra del Rincón", 219, "antes"), ("Alto Guadarrama", 106, "antes")]),
            ("Hoy", [("Las ocho comarcas", 0, "nuestro")])], tope=1500)),
        salio("El fallo más serio eran las 219 hectáreas del Hayedo de Montejo, que es reserva y aparecía como "
              "permitido. También había unas 7.000 hectáreas marcadas como prohibidas que no lo estaban, casi todas "
              "en la sierra de Guadarrama. Hoy no queda ninguna diferencia."),
        en_la_app("Cada ladera dice si se puede coger setas, quién da el permiso y cuánto cuesta. La app manda "
                  "siempre a comprobarlo con quien lo da."),
        limites("Un mapa no ve un cartel nuevo ni un cambio de temporada. En las dos comarcas nuevas, lo que no está "
                "claro se marca «sin confirmar»."))

    yield estudio(
        "Comarca nueva: Cantalojas y Galve de Sorbe", PARTE,
        "El mapa tiene sentido, pero con 24 citas no se puede demostrar que acierte el sitio.",
        "Publicada como «nueva»",
        por_que("Está a unas dos horas de Madrid, tiene mucho bosque y los permisos son claros. Fue la primera "
                "comarca montada desde cero con mapas de toda España."),
        pasos("Primero, la parte legal: las ordenanzas de seis pueblos y los montes públicos.",
              "Después, el mapa: relieve, árboles, rocas, incendios, caminos, nombres de los sitios y cinco "
              "estaciones de tiempo.",
              "Se comprobó si la temporada tenía sentido y si el mapa elegía los sitios de las citas.",
              "Se preparó una hoja con doce parajes, seis buenos y seis flojos según la app, para que alguien de "
              "allí los marque sin saber cuáles son."),
        salio("Son 304 km² y 21.300 hectáreas de bosque, de las que un incendio quemó el 16 % en julio de 2026. "
              "Marca como mejores los tres sitios que la prensa local da como referencia. Pero con las 24 citas que "
              "hay, elige los sitios igual que el azar."),
        en_la_app("Está publicada con el aviso de «nueva». Cada pueblo lleva su permiso y su precio."),
        limites("La hoja está sin contestar: hace falta alguien que conozca la zona. Y hay que llamar a los seis "
                "ayuntamientos antes del otoño."))

    yield estudio(
        "Comarca nueva: Pinares de Burgos", PARTE,
        "Lista para saber cuándo salir y con qué permiso. El sitio no se puede comprobar: solo hay cuatro citas.",
        "Publicada como «nueva»",
        por_que("Continúa Urbión hacia el oeste, con el mismo bosque. Con ella se completa el mayor pinar de la zona."),
        pasos("Se siguieron los mismos pasos que en Cantalojas, empezando por los permisos.",
              "Se comparó el mapa oficial de cotos con las páginas donde se venden los permisos."),
        salio("Son 427 km² y 35.200 hectáreas de bosque, tres cuartas partes de pinar. El mapa oficial de cotos no "
              "los trae todos: faltaban 2.800 hectáreas que sí necesitan permiso. Sin mirarlo, la app habría dicho "
              "«sin permiso» donde hace falta."),
        en_la_app("Está publicada con el aviso de «nueva». Cada pueblo tiene su permiso, y el de uno no vale en "
                  "otro. La comprobación de los cotos se hace ya en todas las comarcas nuevas."),
        limites("Queda un 5 % del bosque sin confirmar, y la app lo dice. El sitio no se puede comprobar: solo hay "
                "cuatro citas de boletus y níscalo."))


# ── Las personas ─────────────────────────────────────────────────────────────

def capitulo_personas():
    c = _json("crowding_study")
    d, cal = c["distancia"]["visitas_por_superficie_de_bosque"], c["calendario_septiembre_a_diciembre"]
    o = _json("own_spots_study")
    todas, nuevos = o["SUS setales · todas las citas"], o["SUS setales · solo sitios nuevos, a >1 km de los conocidos"]
    ajenos = o["setales de OTRA persona a <25 km · todas las citas"]
    fe = _json("federated_study")
    desde0, congelado = fe["control_partiendo_del_calendario"], fe["partiendo_del_modelo_congelado"]
    fa = _json("false_findings_study")
    det, tope = fa["detector_actual"], fa["usuarios_que_mienten"]

    yield estudio(
        "¿Cuánta gente habrá?", SI,
        "La gente se queda cerca del coche, va más en fin de semana y sale menos si llueve.",
        "A 10 minutos, la mitad",
        por_que("Un buen monte lleno de gente puede ser peor plan que uno normal y tranquilo. Antes la app lo "
                "calculaba con diez aparcamientos escritos a mano."),
        pasos("Se juntaron las citas de hongos de ocho comarcas, entre 2015 y 2026, sin nombres ni sitios exactos. "
              f"Salieron {numero(c['distancia']['visitas'])} visitas de {c['distancia']['personas']} personas.",
              "Se calculó cuánto se tarda andando desde la carretera hasta cada una.",
              "Se dividió entre el bosque que hay a esa distancia. Lejos hay mucho más bosque, y sin esa cuenta "
              "parecería que va más gente de la que va.",
              "Se miró qué cambia en fin de semana y con lluvia, y se comparó con los contadores de un parque "
              "nacional."),
        figura("Visitas según los minutos andando desde el coche, para la misma superficie de bosque. 1 es la media", barras([(None, [
            (k.replace("-", "–").replace("90–256 min", "Más de 90 min"), v, "nuestro") for k, v in d.items()])], decimales=1)),
        salio("La mayoría se queda cerca del coche. Pasada una hora andando hay unas veinte veces menos gente. En "
              "fin de semana o festivo, las citas dicen que va el doble "
              f"({numero(cal['no_laborable_frente_a_laborable']['factor'], 1)} veces), y los contadores, casi el "
              "triple "
              f"({numero(c['contadores_parque_nacional_2025']['no_laborable_frente_a_laborable']['octubre'], 1)}). La "
              "app usa un valor intermedio, 2,4. Si llueve, va un "
              f"{numero((1 - cal['dia_con_5_mm_o_mas']['factor']) * 100)} % menos."),
        ejemplo("Un sábado de octubre, junto a la carretera: mucha gente. Ese mismo sábado, a una hora andando: poca."),
        en_la_app("La afluencia se muestra aparte. Ya no baja la nota del mapa: que haya gente no significa que haya "
                  "menos setas."),
        limites("Quien apunta citas no es exactamente quien va a llenar la cesta. En Soria, Ávila y Segovia hay "
                "pocas visitas. Y nadie ha medido cuántas setas menos se encuentran cuando hay mucha gente."))

    q = lambda g, k: (g[k]["auc"], tuple(g[k]["ic95"]))
    yield estudio(
        "¿Mejora tu mapa si apuntas tus setales?", PARTE,
        "Sí para volver a tus zonas. Para descubrir sitios nuevos, todavía no está demostrado.",
        "De 51 a 60 de cada 100",
        por_que("Quien guarda sus setales espera algo a cambio. ¿Su mapa acierta más que el de otra persona?"),
        pasos(f"Se tomaron {todas['fórmula de la app']['citas']} hallazgos precisos de "
              f"{todas['fórmula de la app']['personas']} personas, en el orden en que los apuntaron.",
              "Se escondió cada uno y se intentó adivinar el sitio sabiendo solo los anteriores de esa persona.",
              "Se comparó con sitios cercanos donde otros habían encontrado setas.",
              "Se repitió contando solo los sitios nuevos, a más de 1 km de los que ya conocía, y también con los "
              "setales de otra persona."),
        figura("¿Da más nota a donde encontraste que a otro bosque cercano? Aciertos de cada 100", aciertos([
            ("Todas las salidas", [("Sin tus setales", *q(todas, "fórmula de la app")[:1], "antes", q(todas, "fórmula de la app")[1]),
                                   ("Con tus setales", *q(todas, "+ las dos cosas")[:1], "nuestro", q(todas, "+ las dos cosas")[1])]),
            ("Solo sitios nuevos, a más de 1 km", [("Sin tus setales", *q(nuevos, "fórmula de la app")[:1], "antes", q(nuevos, "fórmula de la app")[1]),
                                                   ("Con tus setales", *q(nuevos, "+ las dos cosas")[:1], "nuestro", q(nuevos, "+ las dos cosas")[1])])], tope=80)),
        salio(f"Sube de {de100(todas['fórmula de la app']['auc'])} a {de100(todas['+ las dos cosas']['auc'])} de cada "
              "100. Pero en los sitios nuevos casi no cambia: lo que mejora es que la gente vuelve a los suyos. Con "
              f"los setales de otra persona no se demuestra mejora ({de100(ajenos['fórmula de la app']['auc'])} a "
              f"{de100(ajenos['+ las dos cosas']['auc'])})."),
        en_la_app("Cada setal guardado ajusta el mapa de su dueño y el de nadie más."),
        p("Tus setales son tuyos", "Se guardan en tu cuenta, en nuestro servidor, para que no los pierdas al cambiar de móvil. No se "
          "publican, no se enseñan a otros usuarios y no cambian el mapa de nadie más. No van cifrados: quien "
          "administra el servidor podría llegar a verlos. Puedes borrarlos cuando quieras."),
        limites("Que ayude a descubrir sitios nuevos no está demostrado, y la app no lo promete."))

    yield estudio(
        "¿Pueden aprender todos sin que nadie enseñe sus setales?", PARTE,
        "Técnicamente, sí. Pero hoy no mejoraría lo que ya hay, así que no está activado.",
        "Funciona, pero hoy no mejora nada",
        por_que("Si cada salida enseñara algo a todos, el mapa mejoraría solo. Pero un setal es un secreto, y nadie "
                "debería tener que contarlo."),
        pasos("Se hizo pasar por usuarios a 448 personas que publican sus citas.",
              "Cada «móvil» aprendía con las salidas de su dueño y enviaba solo un resumen: unos pocos números "
              "mezclados con ruido, de los que no se puede sacar un sitio.",
              "El servidor hacía la media de todos los resúmenes y devolvía el modelo mejorado. Así varias veces.",
              "Se hizo empezando de cero y empezando por el modelo que la app ya tiene."),
        figura("Distinguir años, con 200 usuarios y los datos protegidos con ruido. Aciertos de cada 100", aciertos([
            ("Empezando de cero", [("Antes de aprender", desde0["sin aprender|todos|sin ruido"]["A_resto"][0], "antes"),
                                   ("Después", desde0["federado|200|3"]["A_resto"][0], "nuestro")]),
            ("Empezando por el modelo que ya tenemos", [("Antes de aprender", congelado["sin aprender|todos|sin ruido"]["A_resto"][0], "antes"),
                                                       ("Después", congelado["federado|200|3"]["A_resto"][0], "nuestro")])], tope=80)),
        salio("El método funciona: empezando de cero aprende casi lo mismo que juntando todos los datos. Hacen falta "
              "unas 200 personas para hacerlo con buena privacidad. Pero empezando por el modelo que ya hay no "
              "mejora nada."),
        en_la_app("No está activado. Solo tendría sentido si en la beta se ve que aporta, y solo con quien diga que "
                  "sí."),
        limites("Las salidas sin hallazgo eran simuladas. Además, hoy los setales se guardan en el servidor y no "
                "solo en el móvil: habría que cambiarlo antes."))

    sim, lim = tope["media simple"], tope["tope"]
    yield estudio(
        "¿Se puede detectar un hallazgo inventado?", NO,
        "No. El detector que había no distinguía los verdaderos de los falsos, y los dosieres anteriores decían lo contrario.",
        "No se distinguen",
        por_que("Un setero puede mentir para proteger su sitio. Si algún día se aprende en común, hay que saber "
                "cuánto daño hace eso."),
        pasos(f"Se pasaron {det['verdaderas']['n']} hallazgos reales por el detector que había.",
              "Se fabricaron mentiras con ellos: los mismos, movidos entre 1 y 5 km, y los mismos diciendo «no "
              "encontré nada».",
              "Aparte, se simuló un aprendizaje en común en el que una parte de la gente miente siempre."),
        figura("Si una parte de la gente miente, cuánto acertaría un aprendizaje común, de cada 100", aciertos([
            ("Si miente el 20 %", [("Sin protección", sim["0.2"]["Ds"], "antes"), ("Con un límite por persona", lim["0.2"]["Ds"], "nuestro")]),
            ("Si miente el 30 %", [("Sin protección", sim["0.3"]["Ds"], "antes"), ("Con un límite por persona", lim["0.3"]["Ds"], "nuestro")])],
            tope=90), f"Si nadie miente, {de100(sim['0']['Ds'])}."),
        salio(f"El detector no sirve. Con los sitios movidos acertó {de100(det['auc_movida_vs_verdadera'])} de cada "
              f"100, y con los «no encontré nada», {de100(det['auc_falso_no_encontre'])}: una moneda al aire. Además, "
              "apartaba uno de cada cinco hallazgos verdaderos."),
        p("Lo que sí funciona", "Poner un límite a lo que pesa cada persona. Sin él, un 20 % de mentirosos ya hace mucho daño. Con él, "
          "casi no se nota."),
        en_la_app("Nada de lo que apunta una persona cambia el mapa de otra. Quien miente solo estropea el suyo."),
        limites("Un «no encontré nada» falso no se puede detectar; solo se puede limitar cuánto pesa. Y en la "
                "simulación los mentirosos no se ponían de acuerdo."))


# ── Fotos y seguridad ────────────────────────────────────────────────────────

def capitulo_fotos():
    v = _json("boletaculo_vision_v2_report")
    base = v["boletaculo_vision_v1_test"]
    libre = _json("vision_open_licence_study")
    au = _json("vision_niscalo_cardo_audit")["classes"]

    yield estudio(
        "¿Reconoce Vision las setas en una foto?", PARTE,
        "Distingue boletus muy parecidos, pero solo conoce diez especies. <b>No reconoce las <i>Amanitas</i> mortales.</b> "
        "Nunca sirve para decidir si una seta se come.",
        "82 de cada 100. No conoce las Amanitas mortales",
        por_que("Mucha gente quiere hacer una foto y saber qué ha encontrado. Es lo más útil de la app y también lo "
                "más peligroso."),
        pasos("Vision aprendió con miles de fotos de diez especies de boletos y de un grupo de «otras setas».",
              "Se apartaron 1.640 fotos que no había visto, y se le pidió el nombre de cada una.",
              "Se contó aparte lo más grave: las fotos de setas tóxicas o amargas que daba por comestibles.",
              "Se añadió un filtro: si hay sospecha de que sea tóxica, no la da por comestible. A cambio acierta "
              "algo menos."),
        figura("Examen con 1.640 fotos que no había visto", barras([(None, [
            ("Acierta la especie", 82, "nuestro"), ("Duda o dice otra", 18, "antes")])], tope=100, unidad=" %"),
            "Con el filtro de seguridad que usa la app. Sin el filtro acierta "
            f"{numero(base['top1_acc_pct'])} de cada 100."),
        salio(f"Había {base['toxic_samples']} fotos de setas tóxicas o amargas de las que conoce. Sin filtro dio "
              f"{base['toxic_false_edible_count']} por comestibles, la mayoría de un boleto amargo muy parecido a los "
              "buenos. Con el filtro, 4. El objetivo era cero, y no se cumple."),
        en_la_app("Cada respuesta lleva un aviso. Si la foto parece de «otra seta», sale en rojo, porque ahí caen "
                  "las más peligrosas. A las fotos se les quita la ubicación."),
        p("Licencia", "El modelo de hoy parte de una base que no permite uso comercial. Antes de cobrar por Vision hay que "
          "cambiarla."),
        limites("El grupo de «otras setas» se entrenó con muy pocas especies. Ante una seta distinta, como una "
                "<i>Amanita</i> mortal, puede dar un nombre equivocado con mucha seguridad. Ni siquiera un examen "
                "con cero fallos querría decir «seguro»."))

    pf, pl = libre["por_foto"], libre["juntando_fotos_de_la_misma_seta"]
    cl = libre["por_clase"]
    yield estudio(
        "¿Se puede hacer Vision solo con fotos de licencia libre?", PARTE,
        "Se puede, pero un primer ensayo acierta menos. A cambio, sí reconocería las <i>Amanitas</i> mortales.",
        "Posible, con menos acierto: 68 de cada 100",
        por_que("Para cobrar por Vision hay que rehacerlo sin nada que prohíba el uso comercial: ni las fotos ni el "
                "modelo del que se parte."),
        pasos(f"Se reunieron {numero(libre['fotos'])} fotos de {numero(libre['observaciones'])} setas y "
              f"{libre['autores']} autores, mirando la licencia de cada foto y no solo la de la página.",
              "Se añadieron las <i>Amanitas</i> mortales y otras setas peligrosas, que el Vision de hoy no conoce.",
              "Se hizo un ensayo sencillo con un modelo base de licencia libre.",
              "Ningún autor está a la vez en el aprendizaje y en el examen: así no acierta por reconocer el estilo "
              "de las fotos."),
        figura("Ensayo con fotos y modelo base de licencia libre. Aciertos de cada 100", barras([(None, [
            ("Con una foto", pf["acierto"], "nuestro"), ("Con varias de la misma seta", pl["acierto"], "nuestro"),
            ("<i>Amanitas</i> mortales".replace("<i>", "").replace("</i>", ""), cl["amanita_mortal"]["acierto"], "nuestro"),
            ("Boletus edulis", cl["boletus_edulis"]["acierto"], "nuestro")])], tope=100)),
        salio("Con una foto acierta 68 de cada 100, menos que el de hoy. Juntar varias fotos de la misma seta sube "
              "unos ocho puntos. Las <i>Amanitas</i> mortales las reconoce 93 de cada 100 veces."),
        p("La seguridad, peor", f"Dio por comestibles {pf['dadas_por_comestibles']} de {numero(pf['peligrosas'])} fotos de setas "
          f"peligrosas. Con un filtro estricto baja a {pf['dadas_por_comestibles_con_filtro_008']}, pero entonces "
          "deja sin respuesta a 6 de cada 10 comestibles."),
        en_la_app("El modelo nuevo no se ha entrenado. Cuando se haga, convendrá pedir varias fotos de cada seta: "
                  "por encima, por debajo y cortada."),
        limites("Es un ensayo previo, sin ajustar el modelo a fondo. Añadir más fotos apenas subió el acierto, así "
                "que la mejora tendrá que venir de otro sitio."))

    yield estudio(
        "¿Hay fotos para que aprenda níscalo y cardo?", PARTE,
        "Para el níscalo, sí. Para la seta de cardo, casi no.",
        "Níscalo sí; seta de cardo, faltan fotos",
        por_que("La app predice níscalo y seta de cardo, pero Vision no los conoce. Antes de enseñárselos hay que "
                "saber si hay fotos que se puedan usar."),
        pasos("Se buscaron fotos en archivos públicos y se miró la licencia de cada una.",
              "Se descartaron las que prohíben el uso comercial y las que no dicen nada.",
              "Se contaron también las setas tóxicas con las que se confunden. Enseñar una sin las otras es "
              "peligroso."),
        figura("Fotos con licencia válida encontradas en un primer recuento", barras([(None, [
            ("Níscalo", au["niscalo"]["available_with_inat_verified_sample"], "nuestro"),
            ("Lactarius tóxicos", au["lactarius_toxico"]["available_with_inat_verified_sample"], "antes"),
            ("Seta de cardo", au["cardo"]["available_with_inat_verified_sample"], "nuestro"),
            ("Clitocybes mortales", au["clitocybe_mortal"]["available_with_inat_verified_sample"], "antes")])])),
        salio(f"Del níscalo hay {au['niscalo']['available_with_inat_verified_sample']} fotos válidas en este primer "
              f"recuento. De la seta de cardo, solo {au['cardo']['available_with_inat_verified_sample']}."),
        en_la_app("Mientras tanto, Vision dice que no conoce el níscalo ni la seta de cardo."),
        limites("Es un recuento por muestras, no el total. Para la seta de cardo habría que pedir fotos a sus "
                "autores o a los usuarios, con su permiso."))

    yield estudio(
        "¿Contesta bien el chat sobre permisos y setas tóxicas?", HECHO,
        "Los permisos y las setas peligrosas tienen respuesta fija. Ahí no opina la inteligencia artificial.",
        "Respuestas fijas, no improvisadas",
        por_que("Una inteligencia artificial puede inventarse una respuesta con mucha seguridad. En permisos y en "
                "setas mortales eso no se puede permitir."),
        pasos("Se hicieron preguntas con fechas, pueblos, parajes y setas escritos de muchas maneras, también con "
              "faltas.",
              "Cada respuesta se comparó con la norma de esa zona o con la lista de setas peligrosas.",
              "Lo que fallaba pasó a tener una respuesta fija, con una prueba automática que la vigila."),
        salio("Aparecieron fallos serios. Una pregunta sobre una <i>Amanita</i> mortal se contestaba como si fuera "
              "un día de salida. Está corregido."),
        p("Permisos", "Responde con los datos de cada zona: quién da el permiso, cuánto cuesta y cuántos kilos. Distingue "
          "fechas, pueblos y parajes. Si no lo sabe, lo dice."),
        p("Setas peligrosas", "Si se nombra una seta mortal o tóxica, dice que no se come y a quién llamar."),
        limites("Falta que un micólogo revise la lista de setas peligrosas antes de abrir la app al público."))


# ── El motor ─────────────────────────────────────────────────────────────────

def capitulo_motor():
    yield estudio(
        "¿Da la app el mismo número en todas las pantallas?", HECHO,
        "Sí. Mapa, ficha, calendario y curva hacen ahora la misma cuenta.",
        "Mismo número en mapa, ficha y calendario",
        por_que("Si el mapa dice 70 y la ficha 62, nadie se fía de ninguno de los dos."),
        pasos("Se siguió cada número desde el dato del tiempo hasta la pantalla.",
              "Cada fallo se provocó a propósito antes de arreglarlo, para estar seguros de la causa.",
              "Cada arreglo lleva una prueba que avisa si vuelve a pasar."),
        salio("El mapa, la ficha, el calendario y la curva hacen ahora la misma cuenta. El fallo más llamativo: un "
              "servidor podía enseñar todo el día el tiempo que había cargado de madrugada. En una prueba, un sitio "
              "daba 59 cuando tocaba 99."),
        en_la_app("El tiempo se renueva cada 20 minutos. Si falta un dato, la app usa el estimado y lo dice. Más de "
                  "800 pruebas automáticas se pasan antes de cada cambio."))

    yield estudio(
        "¿Caben las diez comarcas en el servidor?", HECHO,
        "Sí. La memoria que usa bajó a menos de la mitad con los mismos resultados.",
        "De 2,9 a 1,1 GB por proceso",
        por_que("Cada comarca nueva ocupa memoria, y la memoria se paga. Con diez comarcas, el servidor iba al "
                "límite."),
        pasos("Se midió la memoria con las diez comarcas y cinco setas cargadas.",
              "Lo que servía para varias setas se guardaba varias veces. Ahora se guarda una. Y si varias personas "
              "piden lo mismo a la vez, se calcula una sola.",
              "Se comparó el resultado de antes y de después: idéntico."),
        figura("Memoria por proceso, con diez comarcas y cinco setas", barras([(None, [
            ("Antes", 2.9, "antes"), ("Hoy", 1.1, "nuestro")])], decimales=1, unidad=" GB")),  # REVISION_MOTOR.md
        salio("La memoria de cada proceso bajó a menos de la mitad. Gracias a eso la app puede funcionar en un "
              "servidor más pequeño y barato."),
        limites("En una prueba con decenas de calendarios seguidos llegó a 1,6 GB, y el servidor tiene 2. Hay que "
                "vigilarlo cuando entre gente."))  # REVISION_MOTOR.md


CAPITULOS = (
    ("El tiempo", "Qué tiempo ha hecho, qué tiempo hará y cuánto nos podemos fiar.",
     "Las setas salen por lo que ha pasado en el monte las semanas anteriores: cuánto ha llovido, si ha helado, qué temperatura "
     "ha hecho. Si ese dato está mal, todo lo demás también. Los estudios 1 a 3 miran de dónde sale el tiempo que ya ha hecho. "
     "Los estudios 4 a 7, cuánto acierta la previsión. Y el 8, cómo se sabe qué es lo normal.", capitulo_tiempo, None),
    ("Cuándo salir", "Es donde más se ha avanzado.",
     "Aquí hay dos preguntas distintas. <b>La temporada:</b> en qué semanas salen. Un calendario ya lo sabe bastante bien. "
     "<b>El año:</b> si este otoño viene mejor o peor que otros en la misma fecha. Ahí un calendario no ayuda, y es donde el "
     "tiempo aporta. Esta tabla es la foto de hoy, de cada 100 comparaciones. Después, los estudios cuentan cómo se llegó: de la "
     "primera fórmula (10) a la de hoy (13), las otras dos setas (15 y 16), los exámenes más duros (17 a 19) y las que se "
     "quedaron fuera (20 y 21).", capitulo_cuando, las_seis_setas),
    ("Dónde buscar", "Es lo que menos sabemos.",
     "Este capítulo tiene dos partes. Primero, si el mapa acierta el sitio (22 y 23): descarta bien lo malo, pero no está "
     "demostrado que señale el rincón. Después, si los mapas de los que parte están bien: árboles, incendios, relieve y permisos "
     "(24 a 27). Al final, cómo se hicieron las dos comarcas nuevas (28 y 29).", capitulo_donde, None),
    ("Las personas", "Cuánta gente habrá, qué se aprende de tus setales y qué se hace con ellos.",
     "Un setal es un secreto. Por eso estos estudios buscan dos cosas a la vez: qué se puede aprender de lo que apunta la gente, "
     "y cómo hacerlo sin que nadie tenga que enseñar sus sitios.", capitulo_personas, None),
    ("Fotos y seguridad", "Aquí un fallo puede acabar en una intoxicación.",
     "En el resto del dosier, equivocarse cuesta una mañana de monte. Aquí no. Por eso importa menos cuántas especies acierta "
     "Vision que cuántas setas peligrosas da por buenas.", capitulo_fotos, None),
    ("El motor por dentro", "Que los números lleguen bien a la pantalla.",
     "Un buen modelo no sirve de nada si la app enseña un dato viejo o dos números distintos para el mismo sitio.", capitulo_motor, None),
)
