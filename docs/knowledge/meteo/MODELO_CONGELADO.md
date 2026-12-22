# El modelo congelado (`boletaculo-shadow-v1`)

Congelado el 2026-12-22. **Calcula cada día junto a la fórmula de la app y no aparece en ninguna pantalla.** De dónde sale: [propuesta](PROPUESTA_BOLETACULO_2.md).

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

**Examen 1: parcelas de Cesefor**, publicadas por Micocyl, solo *Boletus edulis*. Antes, pedir permiso.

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

## 5. Dónde queda registrado

`scripts/sync_weather_store.py` guarda cada día la nota de hoy y de los 10 siguientes en la tabla `shadow_predictions` de `data/weather_history.db`, junto al porcentaje que daba la app.

**La primera vez necesita 90 días guardados.** Es la misma orden que pide el cambio de estaciones:

```bash
PYTHONPATH=src python3 scripts/sync_weather_store.py --force-full --lookback 90
```

⚠️ Esa base de datos es un fichero local. Si el servidor se recrea sin conservarla, se pierde el registro de las previsiones. Lo ya ocurrido se puede recalcular siempre, porque el modelo no cambia.

## 6. Límites

- **Aprendió sobre todo de Francia.** En las pruebas funciona en el centro de España, pero conviene vigilar *aereus* y *pinophilus*, de los que hay menos citas.
- **Las citas no son kilos.** Por eso hace falta el examen 1.
- **Con previsión acertará menos** que con tiempo ya ocurrido. Aún no está medido.
- Probado con AEMET en directo y un tiempo base inventado, porque Open-Meteo rechazaba las peticiones de esta red.

## 7. Créditos

Citas de [GBIF](https://www.gbif.org). Los conjuntos de datos con licencia CC BY obligan a citar a sus autores: [lista](MODELO_CONGELADO_CREDITOS.csv). Incluye algunos de más, porque se sacó por país. **Si el modelo llega a enseñarse, hay que publicarla.** Tiempo: ERA5 (Copernicus) y AEMET.

Se repite con `scripts/train_shadow_model.py`.
