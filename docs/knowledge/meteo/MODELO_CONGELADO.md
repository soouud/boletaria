# El modelo congelado (`boletaculo-shadow-v1`)

Congelado el 2026-12-22. **Desde el 31-12-2026 es la mitad del «cuándo» de los boletus: [la mezcla](MEZCLA_BOLETUS.md).** Antes se calculaba sin enseñarlo; lo que sigue se escribió entonces. De dónde sale: [propuesta](PROPUESTA_BOLETACULO_2.md).

## 1. Qué es

Responde a «¿cómo de buena es esta fecha en esta comarca?», para las cuatro especies y las ocho comarcas. **No dice en qué ladera:** eso lo sigue haciendo la fórmula actual.

| | |
|---|---|
| **Datos que usa** | Lluvia, temperatura media y mínima de los últimos 90 días. Los que la app ya guarda |
| **De qué aprendió** | 1.039 citas de licencia libre (CC0 y CC BY): 946 de Francia, Italia y Portugal y 93 de España. Ninguna del centro de España |
| **Qué da** | Una nota y una frase útil: **«mejor que X de cada 100 años en esta semana»**, comparando con 2010–2025 |
| **Cómo es** | Mezcla de árboles de decisión, cuatro redes pequeñas y una regla lineal. 0,5 MB, sin librerías nuevas |

Si faltan días de tiempo, no responde: un hueco no debe parecer una sequía.

## 2. Cuánto acierta

Examinado sin los años que se preguntan. 0,50 es azar y 1,00 es perfecto.

| Pregunta | App | Calendario | **Congelado** |
|---|---|---|---|
| Centro de España: el día de la cita frente a otros con gente en el campo | 0,70 | 0,83 | **0,88** |
| Lo mismo, con buscadores de setas | 0,66 | 0,73 | **0,76** |
| Un año bueno frente a otro, en la misma fecha | 0,60 | 0,53 | **0,69** |

Frente al calendario, el margen queda entero por encima de cero en las tres. Las cifras de la app vienen de otra prueba con las mismas citas y otro sorteo de días.

**Usar menos datos no ha costado acierto al distinguir años:** 0,69, frente al 0,67 del modelo de 60 variables entrenado con las mismas citas y con AEMET. Con buscadores baja de 0,79 a 0,76.

## 3. Qué significa «congelado»

- El fichero es `data/models/boletaculo_shadow_v1.npz` y su huella está escrita en `src/boletus_madrid/model/shadow.py`. **Si alguien lo cambia, la app deja de usarlo** y falla una prueba.
- Para mejorarlo se crea la versión 2, con otro nombre. La 1 no se toca.
- **Si cambian las estaciones de una comarca**, también hace falta otra versión: lo «normal» se calculó con las de hoy. Una prueba lo avisa.

## 4. Cómo se le va a examinar

Queda escrito **antes** de hacerlo, para no elegir después la regla que convenga.

**Examen 1: parcelas de Cesefor**, publicadas por Micocyl, solo *Boletus edulis*. ✅ Hecho: [resultado](#examen-1-resultado).

| | Semanas | Años |
|---|---|---|
| Datos | Kilos por hectárea y semana, 2019–2022 y 2024 | Kilos por hectárea, 1995–2022 |
| Nota del modelo | Media de la semana en Pinar Grande y Urbión | Media del 15 de septiembre al 30 de noviembre |
| Rival | El calendario del propio modelo | Lluvia del 15 de agosto al 31 de octubre |
| Medida | Correlación de rangos dentro de cada año, promediada | Correlación de rangos |
| **Aprueba si** | Supera al calendario | Supera a la lluvia y el margen no incluye el cero |

⚠️ **No es un examen del todo ciego.** Durante la investigación vi la serie anual y algunas semanas de 2020 y 2024. No se usaron para entrenar ni para elegir nada, pero hay que saberlo. El otoño de 2027 sí será ciego.

**Examen 2: la beta.** Comparar los hallazgos y los «no encontré nada» con lo que dijeron ese día la app y este modelo.

**Si suspende el examen 1, no se enseña.**

### Examen 1: resultado

Hecho el 22-12-2026. Las notas del modelo se calcularon y se sellaron **antes** de leer las cosechas. 1 es ordenar perfecto y 0, al azar.

| | Modelo congelado | Rival fijado | App actual | ¿Aprueba? |
|---|---|---|---|---|
| **Semanas** de 5 otoños | **0,47** | Calendario, 0,25 | 0,24 | **Sí** |
| **Años** 1995–2022 | 0,45 (0,13 a 0,68) | **Lluvia, 0,53** | 0,53 | **No** |

**Veredicto: medio aprobado. Según la regla que pusimos, no se enseña.**

- **Semanas:** empata o supera al calendario en los cinco otoños. Pero son cinco, y la app le gana en uno (2022).
- **Años:** los tres distinguen algo de verdad, y con 28 años **no se puede decir cuál es mejor**: la diferencia con la lluvia va de −0,41 a +0,25.
- **La fórmula de la app sale mejor parada que con las citas.** Para saber si un año dará muchos kilos, empata con la lluvia y va algo por delante del modelo nuevo. Con citas de aficionados quedaba por detrás.
- **Por qué puede pasar:** el modelo aprendió de citas, que dicen «hay setas», no «hay muchas». Y mira si llueve más de lo normal, cuando para los kilos parece contar cuánta agua cae en total.
- **Una pista, no una prueba:** juntando el orden de la lluvia con el del modelo sale 0,55, y con el de la app, 0,58.

**Límites.** Las parcelas son de toda la región y el tiempo, de dos comarcas de Soria. Las cifras semanales se leyeron de gráficas. El anual usa ERA5, porque en 1995 faltan estaciones. Antes del examen yo ya había visto la serie anual y algunas semanas.

**Este examen ya está gastado.** Ya se ha usado también para intentar una versión 2, más abajo. La próxima prueba limpia es el otoño de 2027.

Las cifras de Cesefor no están en este repositorio: su aviso legal no permite reproducirlas sin autorización. Consultarlas para esta comprobación interna es otra cosa. Sobre usarlas para entrenar, ver los argumentos en el [informe](../INFORME_PARA_DECIDIR.md#se-pueden-usar-esas-cosechas-para-entrenar). Se repite con `scripts/exploracion_boletaculo/x1_…` a `x3_…`; correlaciones en `data/validation/shadow_exam_cesefor.json`.

### Examen 3: citas de 1975 a 2009. Aprueba

Hecho el 31-12-2026, con citas que ni él ni la app habían visto. Gana a la app en la temporada (0,73 frente a 0,66 en los cuatro boletus juntos). En los años va por delante (0,64 frente a 0,60), pero esa ventaja podría ser casualidad. **No anula el examen 1:** con cosechas reales, la app distinguía mejor los años. La propuesta es mezclar los dos: [detalle](EXAMEN_CITAS_ANTIGUAS.md).

### Versión 2: aprender de las cosechas. No aceptada

Hecho el 22-12-2026, con las reglas escritas antes de ajustar. **La app no tiene versión 2.**

**Cómo.** Combina hasta tres piezas: este modelo, la fórmula de la app y el agua caída en 75 días. Solo ajusta tres o cuatro números. Cada año se predice sin haber visto ni su total ni sus semanas, y la elección de la variante también se hace sin él.

| Años y semanas no vistos | Versión 2 | Congelado | App | Lluvia |
|---|---|---|---|---|
| **Años** 1995–2022 | 0,45 | 0,40 | 0,51 | **0,53** |
| **Semanas** de 5 otoños | 0,52 | **0,57** | 0,44 | – |

La regla pedía ganar a la lluvia y al congelado en los años, y no empeorar en las semanas. Cumple una de tres.

Las cifras del congelado y la app cambian algo respecto al examen 1 porque aquí se promedia del 1 de septiembre al 20 de diciembre y las semanas usan ERA5.

**Qué hemos aprendido:**
- **Aprende algo real.** Barajando las cosechas entre años 300 veces, el azar nunca llega a su nota en los años.
- **Pero no más que la lluvia.** Lo que explica los kilos de un año es sobre todo cuánta agua cae entre mediados de agosto y octubre.
- **La fórmula de la app es la pieza que más se elige**, junto a este modelo: 25 de 29 veces.
- **28 años no dan para más.** Aunque un modelo fuera claramente mejor que la lluvia (0,70 frente a 0,53), con 28 años solo habría un 38 % de posibilidades de demostrarlo. Harían falta unos 120.

**No conviene seguir probando variantes con estos 28 años:** alguna acabaría ganando por suerte.

**Lo que sí ayudaría:** las cosechas por parcela o por provincia. Con varias zonas, cada año da varios datos con tiempo distinto. Eso no es público y hay que pedírselo a Cesefor.

Se repite con `x4_…` y `x5_…`; cifras en `data/validation/shadow_v2_leave_one_year_out.json`.

## 5. Dónde queda registrado

`scripts/sync_weather_store.py` guarda cada día la nota de hoy y de los 10 siguientes en la tabla `shadow_predictions` de `data/weather_history.db`, junto al porcentaje que daba la app.

**La primera vez necesita 90 días guardados.** Es la misma orden que pide el cambio de estaciones:

```bash
PYTHONPATH=src python3 scripts/sync_weather_store.py --force-full --lookback 90
```

⚠️ Esa base de datos es un fichero local. Si el servidor se recrea sin conservarla, se pierde el registro de las previsiones. El modelo se puede volver a calcular sobre el tiempo definitivo, pero **no lo que se dijo aquel día**: el tiempo de los últimos días se corrige después.

## 6. Límites

- **Aprendió sobre todo de Francia.** En las pruebas funciona en el centro de España, pero conviene vigilar *aereus* y *pinophilus*, de los que hay menos citas.
- **Las citas no son kilos**, y el examen 1 lo confirma: distingue mejor las semanas que la cosecha del año.
- **Con previsión acertará menos** que con tiempo ya ocurrido. Aún no está medido.
- Probado con AEMET en directo y un tiempo base inventado, porque Open-Meteo rechazaba las peticiones de esta red.

## 7. Créditos

Citas de [GBIF](https://www.gbif.org). Los conjuntos de datos con licencia CC BY obligan a citar a sus autores: [lista](MODELO_CONGELADO_CREDITOS.csv). Incluye algunos de más, porque se sacó por país. **Si el modelo llega a enseñarse, hay que publicarla.** Tiempo: ERA5 (Copernicus) y AEMET.

Se repite con `scripts/train_shadow_model.py`.
