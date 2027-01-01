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
        # AEMET_SIRVE.md, apartado 2
        figura("Error en 59 sitios por encima de 900 metros. Cuanto más corta la barra, mejor", paneles(
            ("Temperatura mínima", barras([(None, [("Estimado", 2.23, "antes"), ("Medido cerca", 1.69, "nuestro")])],
                                          decimales=1, unidad=" °C", ancho=212, etiqueta=84)),
            ("Temperatura media", barras([(None, [("Estimado", 1.34, "antes"), ("Medido cerca", 1.06, "nuestro")])],
                                         decimales=1, unidad=" °C", ancho=212, etiqueta=84)),
            ("Lluvia de 30 días", barras([(None, [("Estimado", 22.3, "antes"), ("Medido cerca", 20.4, "nuestro")])],
                                         decimales=0, unidad=" mm", ancho=212, etiqueta=84)))),
        p("Cómo se midió", "Se escondió cada estación y se intentó adivinar su tiempo con las de alrededor. Así se "
          "prueba lo que importa: el monte, donde no hay ninguna. Se usaron 5,2 millones de registros de 849 "
          "estaciones, de 2009 a 2026."),
        p("En el mapa", "La nota se equivoca un 16 % menos (de 12 a 10 puntos). En la lluvia de la sierra se gana "
          "poco, porque cambia mucho de un valle a otro."))

    yield estudio(
        "¿Basta con una estación por comarca?", SI,
        "No. Con cinco o seis estaciones por comarca se acierta claramente más que con una.",
        "Con varias, el error de la lluvia baja un 19 %",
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
        p("Cómo se midió", "484 casos. El margen de la mejora en la lluvia va del 15 al 23 %, y se gana en 8 de "
          "cada 10 casos."),
        p("En la app", "Las diez comarcas usan cinco o seis estaciones. Cada día queda anotado cuántas había. Si no "
          "hay datos medidos, se usa el tiempo estimado y se avisa."))

    yield estudio(
        "¿Ayuda el tiempo medido a acertar con las setas?", PARTE,
        "Depende de la fórmula. La primera no lo aprovechaba. El modelo que aprende de las citas, sí.",
        "Solo lo aprovecha el modelo que aprende",
        figura("¿Distingue el año bueno del malo? Aciertos de cada 100", aciertos([
            ("Primera fórmula", [("Tiempo estimado", vieja["era5"], "antes"), ("Tiempo medido", vieja["aemet"], "nuestro")]),
            ("Modelo que aprende", [("Tiempo estimado", nuevo["era5"], "antes"), ("Tiempo medido", nuevo["aemet"], "nuestro")])],
            tope=80)),
        p("Cómo se midió", f"{numero(nuevo['citas'])} citas de boletus de toda España, "
          "salvo el centro. En el centro, con 402, sale lo mismo."),
        p("Qué se hizo con ello", "Es uno de los motivos por los que la fecha de los boletus ya no depende solo de "
          "la fórmula (estudio 13)."))

    yield estudio(
        "¿Se ven venir las heladas de los valles?", PARTE,
        f"Mejor que antes, pero no todas. Con cinco a siete días se avisa de {nueva['heladas_detectadas_pct']} de cada "
        f"100. Una previsión general avisa de {sin['heladas_detectadas_pct']}.",
        f"Se detectan {nueva['heladas_detectadas_pct']} de cada 100, antes {sin['heladas_detectadas_pct']}",
        figura("Heladas detectadas con cinco a siete días, de cada 100", barras([(None, [
            ("Previsión general", sin["heladas_detectadas_pct"], "antes", sin["ic95"]),
            ("Corrección anterior", v22["heladas_detectadas_pct"], "antes", v22["ic95"]),
            ("Corrección de hoy", nueva["heladas_detectadas_pct"], "nuestro", nueva["ic95"])])], tope=100),
            "La raya negra es el margen de error."),
        p("Cómo se midió", f"1.872 noches del otoño de 2026, {h['n']['heladas']} con helada. La corrección se examina "
          "en días que no ha visto."),
        p("Detalle", f"Cuando avisa, acierta {nueva['avisos_acertados_pct']} de cada 100 veces. El error de la mínima baja de "
          f"{numero(sin['error_minima_c'], 1)} a {numero(nueva['error_minima_c'], 1)} °C. En las comarcas nuevas, Cantalojas–Galve "
          "pasa de 15 a 42 de cada 100, y Pinares de Burgos, de 18 a 50."),
        p("Lo que falta", "Se escapan 4 de cada 10. Por eso en la app es un aviso y no una promesa."))

    yield estudio(
        "¿Acierta más la previsión si se mezclan varios modelos?", PARTE,
        "Con cinco o más días, sí. De uno a tres días, no.",
        "A 5–7 días, un 22 % menos de error en la lluvia",
        figura("Error de la previsión a cinco, seis y siete días, frente a estaciones", paneles(
            ("Lluvia diaria", barras([(None, [("Convencional", conv["precip_mm"]["mae"], "antes"),
                                              ("Mejor modelo suelto", rival["precip_mm"]["mae"], "rival"),
                                              ("Mezcla", mezcla["precip_mm"]["mae"], "nuestro")])],
                                     decimales=1, unidad=" mm", ancho=324, etiqueta=132)),
            ("Temperatura media", barras([(None, [("Convencional", conv["temp_mean"]["mae"], "antes"),
                                                  ("Mejor modelo suelto", rival["temp_mean"]["mae"], "rival"),
                                                  ("Mezcla", mezcla["temp_mean"]["mae"], "nuestro")])],
                                         decimales=1, unidad=" °C", ancho=324, etiqueta=132)))),
        p("Cómo se midió", "Previsiones de verdad, archivadas el día que se hicieron, de dos otoños y ocho comarcas: "
          "unas 3.000 por plazo."),
        p("Con justicia", "El mejor modelo suelto, que es público y usa inteligencia artificial, llega casi igual de "
          "lejos. Mezclar ayuda, pero la mayor parte del mérito es de elegir bien. De uno a tres días, la lluvia y la "
          "temperatura media son las de la previsión convencional, así que ahí no hay mejora."))

    b, q, s = (eco[k]["strong_bloom_p95_ge65"] for k in
               ("best_match", "hybrid_var_t40_p75_aifs_ifs", "ecmwf_aifs025_single"))
    yield estudio(
        "¿Se mantiene un aviso hecho siete días antes?", PARTE,
        "Sí, más que con una previsión convencional. Pero esto compara la app consigo misma, no con setas.",
        "Avisos que luego no se sostienen: de 21 a 10",
        figura("De 600 mapas, cuántas veces falló el aviso de condiciones muy buenas", barras([
            ("Avisó y luego no se sostuvo", [("Convencional", b["fp"], "antes"), ("Mejor modelo suelto", s["fp"], "rival"),
                                             ("Mezcla", q["fp"], "nuestro")]),
            ("No avisó y sí se dieron", [("Convencional", b["fn"], "antes"), ("Mejor modelo suelto", s["fn"], "rival"),
                                         ("Mezcla", q["fn"], "nuestro")])], tope=34)),
        p("Qué significa", "Si la app dice con una semana que habrá muy buenas condiciones, casi siempre sigue "
          "diciéndolo al llegar el día. Nadie fue al monte a comprobar si había setas."))

    yield estudio(
        "¿Dónde falla más la previsión general?", SI,
        "En los valles cerrados y con viento del norte.",
        f"En Lozoya solo ve {vista('guadarrama_lozoya')} de cada 100 heladas",
        figura("Heladas que ve una previsión general, de cada 100, de uno a siete días", barras([(None, [
            ("Alto Guadarrama", float(vista("alto_guadarrama")), "antes"), ("Pinar Grande", float(vista("soria_pinar_grande")), "antes"),
            ("Montes de Segovia", float(vista("segovia_montes")), "antes"), ("Ávila y Gredos", float(vista("avila_gredos")), "antes"),
            ("Urbión", float(vista("soria_urbion")), "antes"), ("Lozoya", float(vista("guadarrama_lozoya")), "antes"),
            ("Sierra del Rincón", float(vista("sierra_rincon")), "antes")])], tope=100),
            "Falta Sierra Oeste: tuvo pocas heladas y su estación falla a menudo."),
        p("La lluvia y el viento", "En Urbión, nueve años de datos muestran que con viento del suroeste llueve un "
          f"{numero((viento['SW_W']['aemet_era5_ratio_9y'] - 1) * 100)} % más de lo estimado, y con viento del norte, la mitad. "
          "La app corrige la previsión según el viento."))

    f = t["ahora_frente_a_antes"]
    d = t["dias_por_encima_de_0_9_pct"]
    yield estudio(
        "¿Cómo se sabe si un otoño es «mejor de lo normal»?", EMPATE,
        "Comparándolo con los diez años anteriores, uno a uno. No acierta más, pero deja de exagerar.",
        "Mismo acierto y menos notas exageradas",
        p("Cómo se midió", f"{f['citas']} citas. Acierta {de100(f['auc'])} de cada 100, y antes {de100(f['auc_rival'])}: un empate. "
          f"Lo que cambia es que antes un {numero(d['antes'], 1)} % de los días tenía una nota exagerada, de más de 90. Ahora, ninguno."),
        p("En la app", "«Lo normal» es lo que habría dado la app cada uno de los últimos diez años en esa misma fecha."))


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
        p("Qué se leyó", "Una veintena de estudios con parcelas o series largas, la mayoría de pinares de Soria, "
          "Cataluña y el centro de Europa. En el más completo de los leídos, con 19 parcelas de pino silvestre, el año "
          "explica el 42 % de los cambios en la cosecha, y el sitio concreto, el 34 %."),
        p("Qué se cambió", "La primera fórmula de los boletus daba mucho peso a la temperatura del suelo y a una "
          "«bajada de temperatura tras la lluvia». No se encontró ningún estudio que lo respalde. Por eso las reglas "
          "nuevas del níscalo y de la seta de cardo usan solo época, lluvia de varias semanas y temperatura."),
        p("Ojo", "Los estudios se contradicen entre sí. Con 10 o 20 años de datos es normal."))

    yield estudio(
        "¿Acertaba la primera fórmula de la app?", NO,
        "Distinguía algo los años buenos de los malos, pero no más que mirar la lluvia. Y acertaba la fecha peor "
        "que un calendario.",
        "Un calendario acertaba más: 79 frente a 72",
        # HONEST_VALIDATION.md
        figura("Prueba con 223 citas que la fórmula nunca había visto. Aciertos de cada 100", aciertos([
            ("El año", [("Primera fórmula", 0.590, "antes", (0.558, 0.624)), ("Sumar la lluvia", 0.622, "rival")]),
            ("El día, en todo el año", [("Primera fórmula", 0.720, "antes"), ("Un calendario", 0.788, "rival")])], tope=90)),
        p("Por qué importa", "Los dosieres anteriores daban 79 u 80 de cada 100 y lo presentaban como el mejor "
          "resultado. Esa cifra salía de una pregunta fácil: distinguir octubre de enero. Esta prueba fue el motivo "
          "de rehacer todo lo que sigue. Tal como era, esa fórmula ya no está en la app."))

    yield estudio(
        "¿Qué forma de aprender funciona mejor?", SI,
        "Las que aprenden de muchas citas a la vez ganan a las sencillas, y mejoran cuantas más citas tienen.",
        "Aprender de citas de toda España funciona",
        figura("Distinguir años, en citas de 2009 a 2026. Aciertos de cada 100", aciertos([(None, [
            ("Un calendario", auc(toda, "calendario"), "rival"), ("Modelo sencillo", auc(toda, "sencillo (6 variables)"), "antes"),
            ("Árboles de decisión", auc(toda, "árboles potenciados (LightGBM)"), "antes"),
            ("Red neuronal", auc(toda, "red neuronal"), "antes"), ("Mezcla de todos", auc(toda, "mezcla de todos"), "nuestro")])],
            tope=80)),
        p("Cómo se midió", "1.784 citas de boletus. Ningún modelo ve durante el aprendizaje el año en que se le "
          f"examina. Con una décima parte de las citas, la mezcla baja de {de100(auc(toda, 'mezcla de todos'))} a "
          f"{de100(auc(decima, 'mezcla de todos'))}."),
        p("Por qué la mezcla", "La red neuronal sola da algo más en esta pregunta, pero la mezcla gana en las de la "
          "temporada. Usar solo citas de licencia libre, como hace la app, cuesta unos dos puntos."),
        p("Qué información pesa", "Se fue quitando una a una: lluvia, humedad del suelo, temperatura, nieve, "
          "satélite y clima. Ninguna es imprescindible por sí sola. El verdor visto desde satélite no aportó nada."))

    yield estudio(
        "¿Aguanta ese modelo un examen que no conoce?", PARTE,
        "Acierta las semanas buenas mejor que un calendario. Los años, no mejor que la lluvia.",
        "Aprueba las semanas, no los años",
        figura("Lo que dijo el modelo y lo que se cosechó en parcelas científicas. 0 es nada que ver y 1, coincidencia total",
               barras([("Qué semanas de cada otoño fueron mejores", [
                            ("Modelo", ex["semanas_media"]["modelo"], "nuestro"),
                            ("Calendario", ex["semanas_media"]["calendario"], "rival")]),
                       ("Qué años fueron mejores", [
                            ("Modelo", ex["anios"]["modelo"], "nuestro", ex["anios_ic95"]["modelo"]),
                            ("Lluvia", ex["anios"]["lluvia"], "rival", ex["anios_ic95"]["lluvia"])])], decimales=2, tope=1)),
        p("Cómo se hizo", "El modelo usa la lluvia y la temperatura de los últimos 90 días y aprendió de 1.039 citas de "
          "licencia libre, todas de fuera del centro de España. Se «congeló»: nadie puede cambiarlo sin que salte una prueba. "
          "Después se abrieron los datos de cosechas."),
        p("En el centro de España", "Frente a días con gente en el campo acierta 88 de cada 100 (un calendario, 83). Frente a "
          "días con buscadores de setas, 76 (73). Entre años, 69 (53)."),  # MODELO_CONGELADO.md
        p("Una segunda versión", "Se intentó que aprendiera también de las cosechas. No cumplió las condiciones "
          "escritas antes de probarla y no se usa."))

    yield estudio(
        "¿Cuándo salir a por boletus? La versión de hoy", SI,
        "La fórmula corregida, mezclada con el modelo que aprende, acierta más que antes. En la temporada iguala a un "
        "calendario. Lo que añade es saber si el año viene bueno o malo.",
        "Temporada, 77 de cada 100. Año,&nbsp;64",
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
        p("Qué se corrigió", "Antes, mucha lluvia podía bajar la nota, y el suelo seco la dejaba en cero. Ahora más lluvia "
          "nunca resta, y el frío o la sequía bajan la nota poco a poco. Solo es cero fuera de temporada o si apenas ha llovido en un mes. Los días en que "
          f"alguien encontró boletus y la app daba un cero bajan del {numero(ceros['antes'] * 100)} al {numero(ceros['ahora'] * 100)} %."),
        p("Con cosechas de verdad", f"La coincidencia con las semanas buenas sube de {numero(cos['semanas_5_otoños']['formula_antes'], 2)} a "
          f"{numero(cos['semanas_5_otoños']['mezcla_ahora'], 2)}. Con los años buenos se queda igual "
          f"({numero(cos['años_1995_2022_15sep_30nov']['formula_antes'], 2)} y {numero(cos['años_1995_2022_15sep_30nov']['mezcla_ahora'], 2)})."),
        p("Sin demostrar", "Frente a la versión inmediatamente anterior, la mejora en la temporada es clara. La de los "
          "años puede ser casualidad."))

    r, t = s["misma_regla_que_el_niscalo"]["cosechas_edulis"]["semanas"], s["solo_añadir_temporada"]["Ds"]
    yield estudio(
        "¿Se puede usar para los boletus la regla del níscalo?", NO,
        "No. Parecía mejor con las citas, pero fallaba con las cosechas. Solo se aprovechó la temporada.",
        "Descartada. Solo se añadió la temporada",
        p("Cómo se midió", f"Con las citas subía mucho. Con las cosechas, la coincidencia con las semanas buenas caía de "
          f"{numero(r['app'], 2)} a {numero(r['regla'], 2)}. Por eso se descartó."),
        p("Qué se quedó", f"Cada boletus tiene ahora su temporada, y fuera de ella la nota es cero. Eso subió el acierto de "
          f"{de100(t['app'])} a {de100(t['con_temporada'])} de cada 100 en el centro. Quedan fuera 9 de 402 citas."))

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
        "El año: 67 de cada 100, antes 58",
        figura("Níscalo en el centro de España. Aciertos de cada 100", antes_ahora("niscalo")),
        p("Cómo se midió", "Unas 360 citas del centro. La regla se ajustó solo con citas de fuera."),
        p("Con cosechas de verdad", f"Mejora en las semanas ({numero(sem['antes'], 2)} a {numero(sem['ahora'], 2)}). En los años no: "
          f"{numero(anios['antes'], 2)} antes y {numero(anios['ahora'], 2)} ahora, aunque la diferencia puede ser casualidad."))

    yield estudio(
        "¿Cuándo salir a por seta de cardo?", SI,
        "La misma receta, ajustada a ella. Mejora en todo, con menos citas.",
        "El año: 65 de cada 100, antes 59",
        figura("Seta de cardo en el centro de España. Aciertos de cada 100", antes_ahora("cardo")),
        p("Cómo se midió", "Unas 210 citas del centro. Solo 40 citas de licencia libre para ajustar la regla, así que es "
          "la menos segura de las seis."))

    filas = []
    for k, nombre in (("niscalo", "Níscalo"), ("cardo", "Seta de cardo"), ("edulis", "<i>B. edulis</i>"), ("pinophilus", "<i>B. pinophilus</i>"),
                      ("aereus", "<i>B. aereus</i>"), ("reticulatus", "<i>B. reticulatus</i>")):
        q = "app" if k in ("niscalo", "cardo") else "congelado"
        a_, t_ = o[k]["año"], o[k]["temporada"]
        filas.append((nombre, a_["citas"], f"<b>{de100(a_[q][0])}</b> ({de100(a_[q][1])}–{de100(a_[q][2])})", de100(t_[q][0]), de100(t_["calendario"][0])))
    yield estudio(
        "¿Se sostiene todo esto con citas antiguas?", SI,
        "Sí. Con 1.577 citas de 1975 a 2009, que ningún modelo había visto, las seis setas distinguen años mejor que el azar.",
        "Las seis setas aprueban con 1.577 citas",
        tabla(("Seta", "Citas", "El año (margen)", "La temporada", "Un calendario"), filas),
        "<p class='pie'>Níscalo y cardo, con su regla. Boletus, con el modelo que aprende, que es la mitad de la versión de hoy. "
        "50 es echar una moneda al aire.</p>",
        p("Cada seta, su modelo", "Se probaron entre cinco y ocho opciones por seta. Ninguna es la mejor para todas. Por "
          "eso níscalo y cardo usan una regla y los boletus, otra."),
        p("Para aprender más", "Las citas antiguas de licencia libre están guardadas para entrenar en el futuro."))

    yield estudio(
        "¿Estropean los errores de las citas el resultado?", SI,
        "Poco. Lo que más limita es tener pocas citas, no que tengan fallos.",
        "Aguanta fechas y sitios imprecisos",
        # EXAMEN_CITAS_ANTIGUAS.md, apartado 3
        tabla(("Qué se estropeó a propósito", "Níscalo, el año", "<i>B. edulis</i>, el año"), (
            ("Nada", "62", "63"), ("Fechas movidas hasta una semana", "62", "61"), ("Fechas movidas hasta dos semanas", "62", "57"),
            ("Sitio movido hasta 25 km", "61", "64"), ("La mitad de las fechas, inventadas", "60", "58"))),
        p("Qué significa", "La lluvia de varias semanas cambia poco de un día a otro, así que una fecha aproximada sirve. En "
          "cambio, con 90 citas el resultado puede bailar cinco puntos arriba o abajo por pura suerte."))

    yield estudio(
        "¿Sirve la app fuera de sus comarcas?", SI,
        "Para saber cuándo salir, sí. Acierta casi igual en otras zonas de España.",
        "Acierta parecido en casi toda España",
        # PLAN_DE_EXPANSION.md, apartado 3
        tabla(("La temporada, aciertos de cada 100", "Boletus", "Níscalo", "Seta de cardo"), (
            ("<b>Centro (hoy)</b>", "70", "76", "68"), ("Navarra, País Vasco, La Rioja, Cantabria", "70", "78", "76"),
            ("Asturias, Galicia, norte de León", "69", "80", "pocas citas"), ("Cataluña", "70", "76", "pocas citas"),
            ("Aragón y Pirineo occidental", "64", "77", "pocas citas"), ("Extremadura, Andalucía, sur", "71", "73", "62"), ("Teruel, Cuenca, Levante", "81 (18 citas)", "78", "70 (28 citas)"))),
        "<p class='pie'>Medido antes de la última mejora de los boletus. Hoy el centro da 76.</p>",
        p("Qué significa", "Lo que cuesta al abrir una comarca es comprobar los permisos y los mapas, no la predicción."))

    yield estudio(
        "¿Se puede añadir el rebozuelo?", NO,
        "Todavía no. Acierta 54 de cada 100, y el mínimo que se había fijado era 65.",
        "Suspende: 54 de cada 100",
        p("El motivo", "En el centro de España sale en mayo y junio, y en ninguna otra zona medida pasa lo mismo. No "
          f"hay de dónde aprenderlo. Hay {reb['citas']['centro']} citas del centro."),
        p("Lo que sí funciona", "Distingue las primaveras buenas de las malas: 66 de cada 100."),
        p("Siguiente paso", "Recoger hallazgos en la beta y repetir el examen."))

    yield estudio(
        "¿Y las colmenillas?", NO,
        "Se acierta la temporada, pero ni el sitio ni apenas el año. Y crudas son tóxicas. No están en el mapa.",
        "Solo se acierta la temporada",
        figura("¿Primavera buena o mala? Aciertos de cada 100", aciertos([(None, [
            ("Primer examen, 134 citas", 0.67, "antes", (0.54, 0.78)),  # COLMENILLAS.md, apartado 3
            (f"Citas antiguas, {ciega['citas']}", ciega["por_cita"][0], "nuestro", ciega["por_cita"][1:])])], tope=90, etiqueta=200)),
        p("Por qué no se pone", "El segundo examen rebajó lo que parecía bueno en el primero. Además, su confusión más "
          "peligrosa sale en los mismos meses. Antes haría falta un micólogo."))


# ── Dónde buscar ─────────────────────────────────────────────────────────────

def capitulo_donde():
    s = _json("site_study")
    azar, otra = s["frente_a_un_punto_al_azar_a_menos_de_25_km"], s["frente_a_otra_seta_de_bosque_a_menos_de_25_km"]
    ar = s["frente_a_un_punto_al_azar_con_arboles_y_cita_con_arboles"]
    f = "fórmula de sitio de la app*"
    nc = _json("niscalo_cardo_when_study")["donde"]
    fo = _json("forest_layers")["comarcas"]
    fu = _json("fire_layers")["comarcas"]

    def fila(d, zona="centro"):
        q = d[f][zona]
        return q["auc"], tuple(q["ic95"])
    a1, a2, a3 = fila(azar), fila(ar), fila(otra)
    yield estudio(
        "¿Señala el mapa dónde salen los boletus?", PARTE,
        "Descarta bien lo que no es bosque bueno. No distingue un pinar con boletus de otro con otras setas.",
        "Mejor que al azar, no mejor que otro buen bosque",
        figura("El sitio de la cita, ¿tiene más nota que…? Aciertos de cada 100", aciertos([(None, [
            ("Un punto cualquiera", a1[0], "nuestro", a1[1]), ("Un punto con árboles", a2[0], "nuestro", a2[1]),
            ("Un sitio con otras setas", a3[0], "nuestro", a3[1])])], tope=90)),
        p("Cómo se midió", "Citas del centro de España con sitio preciso, comparadas con puntos a menos de 25 km."),
        p("Qué se probó además", "Relieve, clima, edad y espesor del bosque, y un modelo que aprendía con todo. Nada lo "
          "mejoró. De todo lo que hay en la ladera, lo que más aporta es el árbol. Una de cada cinco citas cae donde el "
          "mapa no pone árboles: puede ser un claro, un borde o un error del GPS."),
        p("Por eso la app dice «condiciones»", "Un 80 % significa muy buenas condiciones. No significa que vaya a haber "
          "setas ocho de cada diez veces."))

    yield estudio(
        "¿Y dónde buscar níscalos y seta de cardo?", PARTE,
        "Con el níscalo, lo que importa es acertar con el pinar. Dentro de él, el mapa apenas distingue.",
        "Encuentra el pinar, no el rincón",
        figura("Níscalo frente a sitios con otras setas. Aciertos de cada 100", aciertos([(None, [
            ("En cualquier terreno", nc["niscalo"]["app_frente_a_otras_setas"][0], "nuestro", nc["niscalo"]["app_frente_a_otras_setas"][1:]),
            ("Dentro del pinar", nc["niscalo"]["app_dentro_del_pinar_frente_a_otras_setas"][0], "nuestro",
             nc["niscalo"]["app_dentro_del_pinar_frente_a_otras_setas"][1:])])], tope=80)),
        p("Seta de cardo", f"El {nc['cardo']['pastizal_en_las_citas_pct']} % de sus citas está en pastos, frente al "
          f"{nc['cardo']['pastizal_al_azar_pct']} % de un punto cualquiera. Los prados se buscan, pero con {nc['cardo']['citas_precisas']} "
          "citas precisas no se puede afinar más."))

    yield estudio(
        "¿Es correcto el mapa de árboles y de suelo?", HECHO,
        "Ahora sale de mapas oficiales en las diez comarcas.",
        "Mapas oficiales en las diez comarcas",
        p("Qué había", "En Castilla y León, los árboles y el suelo estaban estimados. Se sustituyeron por el mapa forestal y "
          "el de rocas oficiales."),
        p("Comprobación", "En Madrid, donde había otro mapa con el que comparar, coinciden entre el "
          f"{numero(min(v['examen_madrid_coincide_pct'] for v in fo.values() if v.get('examen_madrid_coincide_pct')), 1)} y el "
          f"{numero(max(v['examen_madrid_coincide_pct'] for v in fo.values() if v.get('examen_madrid_coincide_pct')), 1)} % de los puntos."))

    yield estudio(
        "¿Cuenta el mapa los incendios?", HECHO,
        "Sí. El bosque quemado se marca en el mapa y la app no lo recomienda.",
        "Quemado el 58 % del bosque de Gredos",
        tabla(("Comarca", "Bosque", "Quemado en 2025 y 2026", "Parte del bosque"), tuple(
            (n, f"{numero(fu[k]['bosque_total_ha'])} ha", f"{numero(fu[k]['bosque_quemado_ha'])} ha",
             f"{numero(100 * fu[k]['bosque_quemado_ha'] / fu[k]['bosque_total_ha'])} %")
            for k, n in (("avila_gredos", "Ávila y Gredos"), ("sierra_oeste", "Sierra Oeste"), ("segovia_montes", "Montes de Segovia")))
            + (("Cantalojas–Galve", "21.300 ha", "3.400 ha", "16 %"),)),  # CANTALOJAS_GALVE.md
        p("Lo que falta", "No sabemos cuándo vuelven las setas a cada zona quemada. Haría falta ir a verlo."))

    yield estudio(
        "¿Está bien el relieve?", HECHO,
        "Había 128 puntos con picos falsos en Cantalojas. Están corregidos.",
        "128 puntos falsos corregidos",
        p("Qué pasaba", "En esos puntos el mapa oficial recogía rebotes que no son suelo. La altitud fallaba 90 metros de "
          "media, y con ella la pendiente, el sol y los minutos andando."),
        p("Ahora", "Cada comarca nueva pasa una revisión automática y se para si encuentra algo así."))

    yield estudio(
        "¿Dice bien el mapa dónde se puede coger setas?", HECHO,
        "Sí, con los límites oficiales disponibles. Es lo que más se ha revisado, porque un error aquí cuesta una multa.",
        "Sin errores frente a los límites oficiales",
        # git show 104ebdd:data/validation/legal_zones_audit.json
        figura("Hectáreas que la app daba por permitidas y estaban prohibidas", barras([
            ("Antes de corregir", [("Montes de Segovia", 1335, "antes"), ("Sierra del Rincón", 219, "antes"), ("Alto Guadarrama", 106, "antes")]),
            ("Hoy", [("Las ocho comarcas", 0, "nuestro")])], tope=1500)),
        p("Qué se corrigió", "También había unas 7.000 hectáreas marcadas como prohibidas que no lo estaban, casi todas en la "
          "sierra de Guadarrama. El Hayedo de Montejo, que es reserva, aparecía como permitido."),
        p("Lo que no cubre", "Un mapa no ve un cartel nuevo ni un cambio de temporada. La app manda siempre a comprobar el "
          "permiso con quien lo da. En las comarcas nuevas, lo que no está claro se marca «sin confirmar»."))

    yield estudio(
        "Comarca nueva: Cantalojas y Galve de Sorbe", PARTE,
        "El mapa tiene sentido, pero con 24 citas no se puede demostrar que acierte el sitio.",
        "Publicada con aviso de «nueva»",
        p("Qué lleva", "304 km² de la sierra de Guadalajara. 21.300 hectáreas de bosque, seis pueblos con permiso, "
          "cinco estaciones de tiempo y el incendio de julio de 2026 ya descontado."),
        p("Comprobación", "Marca como mejores los tres sitios que la prensa local da como referencia. Con las citas, elige "
          "los sitios igual que el azar. Por eso lleva el aviso de «nueva»."))

    yield estudio(
        "Comarca nueva: Pinares de Burgos", PARTE,
        "Lista para saber cuándo salir y con qué permiso. El sitio no se puede comprobar: solo hay cuatro citas.",
        "Publicada con aviso de «nueva»",
        p("Qué lleva", "427 km² y 35.200 hectáreas de bosque, tres cuartas partes de pinar."),
        p("Lo que se descubrió", "El mapa oficial de cotos no los trae todos. Faltaban 2.800 hectáreas que sí necesitan permiso. "
          "Ahora se comprueba en cada comarca nueva. Queda un 5 % del bosque sin confirmar, y la app lo dice."))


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
        "A 10 minutos del coche hay la mitad de gente",
        figura("Visitas según los minutos andando desde el coche, para la misma superficie de bosque. 1 es la media", barras([(None, [
            (k.replace("-", "–").replace("90–256 min", "Más de 90 min"), v, "nuestro") for k, v in d.items()])], decimales=1)),
        p("Cómo se midió", f"{numero(c['distancia']['visitas'])} visitas de {c['distancia']['personas']} personas en ocho comarcas, entre 2015 y 2026, "
          "sin nombres ni sitios exactos. A 10 minutos andando hay la mitad de gente, y pasada una hora, veinte veces menos."),
        p("El día", f"En las citas de otoño, un sábado o festivo hay el doble de gente ({numero(cal['no_laborable_frente_a_laborable']['factor'], 1)} "
          f"veces). Los contadores de un parque nacional dicen casi el triple ({numero(c['contadores_parque_nacional_2025']['no_laborable_frente_a_laborable']['octubre'], 1)}). "
          f"La app usa un valor intermedio, 2,4. Si llueve, va un {numero((1 - cal['dia_con_5_mm_o_mas']['factor']) * 100)} % menos."),
        p("En la app", "La afluencia se muestra aparte. Ya no baja la nota del mapa: que haya gente no significa que haya menos setas."))

    q = lambda g, k: (g[k]["auc"], tuple(g[k]["ic95"]))
    yield estudio(
        "¿Mejora tu mapa si apuntas tus setales?", PARTE,
        "Sí para volver a tus zonas. Para descubrir sitios nuevos, todavía no está demostrado.",
        "Tus setales: de 51 a 60 de cada 100",
        figura("¿Da más nota a donde encontraste que a otro bosque cercano? Aciertos de cada 100", aciertos([
            ("Todas las salidas", [("Sin tus setales", *q(todas, "fórmula de la app")[:1], "antes", q(todas, "fórmula de la app")[1]),
                                   ("Con tus setales", *q(todas, "+ las dos cosas")[:1], "nuestro", q(todas, "+ las dos cosas")[1])]),
            ("Solo sitios nuevos, a más de 1 km", [("Sin tus setales", *q(nuevos, "fórmula de la app")[:1], "antes", q(nuevos, "fórmula de la app")[1]),
                                                   ("Con tus setales", *q(nuevos, "+ las dos cosas")[:1], "nuestro", q(nuevos, "+ las dos cosas")[1])])], tope=80)),
        p("Cómo se midió", f"{todas['fórmula de la app']['citas']} hallazgos de {todas['fórmula de la app']['personas']} personas, en orden: la app solo "
          "conoce los anteriores. Con los setales de otra persona de la zona no se demuestra mejora "
          f"({de100(ajenos['fórmula de la app']['auc'])} a {de100(ajenos['+ las dos cosas']['auc'])})."),
        p("Tus setales son tuyos", "Se guardan en tu cuenta, en nuestro servidor, para que no los pierdas al cambiar de móvil. No se "
          "publican, no se enseñan a otros usuarios y no cambian el mapa de nadie más. No van cifrados: quien administra el "
          "servidor podría llegar a verlos. Puedes borrarlos cuando quieras."))

    yield estudio(
        "¿Pueden aprender todos sin que nadie enseñe sus setales?", PARTE,
        "Técnicamente, sí. Pero hoy no mejoraría lo que ya hay, así que no está activado.",
        "Funciona, pero hoy no mejora nada",
        figura("Distinguir años, con 200 usuarios y los datos protegidos con ruido. Aciertos de cada 100", aciertos([
            ("Empezando de cero", [("Antes de aprender", desde0["sin aprender|todos|sin ruido"]["A_resto"][0], "antes"),
                                   ("Después", desde0["federado|200|3"]["A_resto"][0], "nuestro")]),
            ("Empezando por el modelo que ya tenemos", [("Antes de aprender", congelado["sin aprender|todos|sin ruido"]["A_resto"][0], "antes"),
                                                       ("Después", congelado["federado|200|3"]["A_resto"][0], "nuestro")])], tope=80)),
        p("Cómo funcionaría", "Cada móvil aprende por su cuenta y envía solo un resumen mezclado con ruido, del que no se puede "
          "sacar un sitio. Se simuló con 448 personas."),
        p("Cuándo", "Solo si en la beta se ve que aporta, y solo con quien diga que sí."))

    sim, lim = tope["media simple"], tope["tope"]
    yield estudio(
        "¿Se puede detectar un hallazgo inventado?", NO,
        "No. El detector que había no distinguía los verdaderos de los falsos, y los dosieres anteriores decían lo contrario.",
        "No se distinguen de los verdaderos",
        p("Cómo se midió", f"{det['verdaderas']['n']} hallazgos reales y los mismos cambiados de sitio. El detector acertó "
          f"{de100(det['auc_movida_vs_verdadera'])} de cada 100. Con los «no encontré nada» falsos, {de100(det['auc_falso_no_encontre'])}: una moneda al aire."),
        figura("Si una parte de la gente miente, cuánto acertaría un aprendizaje común, de cada 100", aciertos([
            ("Si miente el 20 %", [("Sin protección", sim["0.2"]["Ds"], "antes"), ("Con un límite por persona", lim["0.2"]["Ds"], "nuestro")]),
            ("Si miente el 30 %", [("Sin protección", sim["0.3"]["Ds"], "antes"), ("Con un límite por persona", lim["0.3"]["Ds"], "nuestro")])],
            tope=90), f"Si nadie miente, {de100(sim['0']['Ds'])}."),
        p("Qué se hace", "Nada de lo que apunta una persona cambia el mapa de otra. Si algún día se aprende en común, cada "
          "persona tendrá un límite: así se aguanta aunque mienta un 20 o un 30 %."))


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
        figura("Examen con 1.640 fotos que no había visto", barras([(None, [
            ("Acierta la especie", 82, "nuestro"), ("Duda o dice otra", 18, "antes")])], tope=100, unidad=" %"),
            "Con el filtro de seguridad que usa la app. Sin el filtro acierta "
            f"{numero(base['top1_acc_pct'])} de cada 100."),
        p("Lo más importante", f"En el examen había {base['toxic_samples']} fotos de setas tóxicas o amargas que Vision sí conoce. "
          f"Sin filtro dio {base['toxic_false_edible_count']} por comestibles. Con el filtro, 4. El objetivo era cero, y no se cumple."),
        p("Qué hace la app", "Cada respuesta lleva un aviso. Si la foto parece de «otra seta», el aviso sale en rojo, porque ahí caen "
          "las más peligrosas. A las fotos se les quita la ubicación."),
        p("Licencia", "El modelo de hoy parte de una base que no permite uso comercial. Antes de cobrar por Vision hay que "
          "cambiarla."))

    pf, pl = libre["por_foto"], libre["juntando_fotos_de_la_misma_seta"]
    cl = libre["por_clase"]
    yield estudio(
        "¿Se puede hacer Vision solo con fotos de licencia libre?", PARTE,
        "Se puede, pero un primer ensayo acierta menos. A cambio, sí reconocería las <i>Amanitas</i> mortales.",
        "Posible, con menos acierto: 68 de cada 100",
        figura("Ensayo con fotos y modelo base de licencia libre. Aciertos de cada 100", barras([(None, [
            ("Con una foto", pf["acierto"], "nuestro"), ("Con varias de la misma seta", pl["acierto"], "nuestro"),
            ("<i>Amanitas</i> mortales".replace("<i>", "").replace("</i>", ""), cl["amanita_mortal"]["acierto"], "nuestro"),
            ("Boletus edulis", cl["boletus_edulis"]["acierto"], "nuestro")])], tope=100)),
        p("Cómo se midió", f"{numero(libre['fotos'])} fotos de {numero(libre['observaciones'])} setas y {libre['autores']} autores. Ningún autor está a la vez "
          "en el aprendizaje y en el examen."),
        p("La seguridad, peor", f"Dio por comestibles {pf['dadas_por_comestibles']} de {numero(pf['peligrosas'])} fotos de setas peligrosas. Con un filtro "
          f"estricto baja a {pf['dadas_por_comestibles_con_filtro_008']}, pero entonces deja sin respuesta a 6 de cada 10 comestibles."),
        p("Qué enseña", "Triplicar las fotos de entrenamiento apenas cambió el acierto de Vision. Juntar varias fotos de la misma "
          "seta sube unos ocho puntos. Es un estudio previo: el modelo nuevo no se ha entrenado."))

    yield estudio(
        "¿Hay fotos para que aprenda níscalo y cardo?", PARTE,
        "Para el níscalo, sí. Para la seta de cardo, casi no.",
        "Níscalo sí; seta de cardo, faltan fotos",
        figura("Fotos con licencia válida encontradas en un primer recuento", barras([(None, [
            ("Níscalo", au["niscalo"]["available_with_inat_verified_sample"], "nuestro"),
            ("Lactarius tóxicos", au["lactarius_toxico"]["available_with_inat_verified_sample"], "antes"),
            ("Seta de cardo", au["cardo"]["available_with_inat_verified_sample"], "nuestro"),
            ("Clitocybes mortales", au["clitocybe_mortal"]["available_with_inat_verified_sample"], "antes")])])),
        p("Por qué se cuentan las tóxicas", "Enseñar una seta sin enseñar a la vez las que se le parecen es peligroso. Mientras "
          "tanto, Vision dice que no conoce el níscalo ni la seta de cardo."))

    yield estudio(
        "¿Contesta bien el chat sobre permisos y setas tóxicas?", HECHO,
        "Los permisos y las setas peligrosas tienen respuesta fija. Ahí no opina la inteligencia artificial.",
        "Respuestas fijas, no improvisadas",
        p("Permisos", "Responde con los datos de cada zona: quién da el permiso, cuánto cuesta y cuántos kilos. Distingue fechas, "
          "pueblos y parajes. Si no lo sabe, lo dice."),
        p("Setas peligrosas", "Si se nombra una seta mortal o tóxica, aunque sea con faltas, dice que no se come y a quién "
          "llamar. En la revisión se vio que una pregunta sobre una <i>Amanita</i> mortal se contestaba como si fuera un día de "
          "salida. Está corregido."),
        p("Falta", "Que un micólogo revise la lista de setas peligrosas antes de abrir la app al público."))


# ── El motor ─────────────────────────────────────────────────────────────────

def capitulo_motor():
    yield estudio(
        "¿Da la app el mismo número en todas las pantallas?", HECHO,
        "Sí. Mapa, ficha, calendario y curva hacen ahora la misma cuenta.",
        "Mismo número en mapa, ficha y calendario",
        p("Qué se encontró", "Un servidor podía enseñar todo el día el tiempo que cargó de madrugada. En una prueba, un sitio daba "
          "59 cuando tocaba 99. Ahora se renueva cada 20 minutos."),
        p("Qué se vigila", "Más de 800 pruebas automáticas se pasan antes de cada cambio. Si falta un dato, la app usa el "
          "estimado y lo dice."))

    yield estudio(
        "¿Caben las diez comarcas en el servidor?", HECHO,
        "Sí. La memoria que usa bajó a menos de la mitad con los mismos resultados.",
        "De 2,9 a 1,1 GB por proceso",
        figura("Memoria por proceso, con diez comarcas y cinco setas", barras([(None, [
            ("Antes", 2.9, "antes"), ("Hoy", 1.1, "nuestro")])], decimales=1, unidad=" GB")))  # REVISION_MOTOR.md


CAPITULOS = (
    ("El tiempo", "Qué tiempo ha hecho, qué tiempo hará y cuánto nos podemos fiar.", capitulo_tiempo, None),
    ("Cuándo salir", "Es donde más se ha avanzado. Esta es la foto de hoy, de cada 100 comparaciones:", capitulo_cuando, las_seis_setas),
    ("Dónde buscar", "Es lo que menos sabemos. Los mapas están bien hechos; que acierten el rincón, no está demostrado.", capitulo_donde, None),
    ("Las personas", "Cuánta gente habrá, qué se aprende de tus setales y qué se hace con ellos.", capitulo_personas, None),
    ("Fotos y seguridad", "Aquí un fallo puede acabar en una intoxicación.", capitulo_fotos, None),
    ("El motor por dentro", "Que los números lleguen bien a la pantalla.", capitulo_motor, None),
)
