# Repositorio de setas, comarcas y permisos

1 de enero de 2027. Todo lo que hace falta para abrir comarcas y estudiar setas nuevas, en tablas que se abren con cualquier hoja de cálculo. **La app todavía no lee nada de aquí.**

| Tabla | Qué tiene |
|---|---|
| `setas.csv` | 41 grupos de setas: las 6 de la app, 22 candidatas y 13 peligrosas con las que se confunden |
| `citas/libres_*.csv` | **19.509 citas enteras** que se pueden usar para entrenar: 2.450 de España, 191 de Portugal y 16.868 del sur de Francia |
| `citas/en_duda_inaturalist.csv` | **1.616 citas** de licencia libre que vienen de iNaturalist. **No se entrena con ellas** hasta que lo mire un abogado: sus condiciones prohíben usarlas en modelos comerciales |
| `citas/solo_examen_ids.csv` | **33.786 citas de España** de uso no comercial. Solo su número y su clasificación |
| `citas/fuentes_gbif.csv` | Quién publica cada cita. La licencia CC BY obliga a citarlo |
| `citas/resumen.json` | Cuántas hay por comunidad, seta, comarca y calidad |
| `fuentes_de_citas.csv` | 91 sitios donde hay citas o cosechas, dentro y fuera de GBIF, y qué deja hacer cada uno |
| `comarcas.csv` | 52 comarcas medidas igual: las 10 de la app y 42 candidatas |
| `permisos.csv` | 59 fichas: norma, permiso, precio, kilos y días prohibidos en las 42 candidatas. La columna `comprobado` dice si se leyó en la web oficial, en la norma, en el buscador o en prensa |
| `mapas_y_estaciones.csv` | De dónde bajar límites oficiales y datos del tiempo en cada comunidad, y qué deja hacer su licencia |

## Lo más importante

- **Faltan permisos, no citas.** De cada 12 citas de España, 11 son de uso no comercial: sirven para comprobar si la app acierta, no para que aprenda.
- **Cuatro entidades reúnen el 90 % de ellas:** Observation.org, iNaturalist, el banco de hongos de Cataluña y la Sociedad Aranzadi.
- **El sur de Francia es la gran reserva libre:** 16.868 citas, con bosques parecidos a los del Pirineo. Casi todas sitúan la seta en el pueblo: sirven para saber cuándo, no en qué ladera.

## Cómo está clasificada una cita

| Campo | Qué dice |
|---|---|
| `nivel` | **A:** día exacto y 250 m de error o menos. Sirve para saber cuándo y dónde. **B:** día exacto y hasta 5 km. Sirve para cuándo. **C:** día exacto, pero el sitio es impreciso o no se sabe cuánto. Para cuándo, con cuidado. **D:** sin día exacto. Solo dice que allí la hay |
| `dudas` | `sin_dia`, `uno_de_enero` (suele querer decir «solo sabemos el año»), `precision_desconocida`, `sitio_difuminado` |
| `tipo` | `observacion`, `herbario`, `base_de_datos` o `publicacion` |
| `validada` | Quién dijo qué seta era: `experto`, `ejemplar` (guardado en un herbario), `comunidad`, `automatica`, `probable`, `dudosa` o `no_consta` |
| `comarca` | La comarca estudiada más cercana, si su centro está a menos de 22 km. Vacío si no hay ninguna |
| `licencia` | `CC0`: libre. `CC BY`: libre, diciendo de quién es |
| `fuente` | Código de `citas/fuentes_gbif.csv` |

## Reglas

1. **Nunca se entrena con `solo_examen_ids.csv` ni con `en_duda_inaturalist.csv`.** En las primeras, la licencia no comercial no lo permite para una app de pago. Usarlas para examinar también es una zona gris: que sea interno, y preguntarlo. Si una entidad da permiso por escrito, sus citas pasan a `libres`.
2. **Sin nombres de personas,** y con el sitio redondeado a 1 km.
3. **Fuera las muestras de ADN del suelo:** dicen que hay micelio, no que saliera una seta. Tampoco entran líquenes ni mohos.
4. **Una cita, una vez.** La misma seta, el mismo día y en el mismo kilómetro cuenta como una, aunque la publiquen dos bases. Se han quitado 9.561.
5. **Al entrenar hay que apartar antes el centro de España y las citas anteriores a 2010** que se quieran usar de examen, como hasta ahora.
6. **Comestible o peligrosa es orientativo.** La columna `clase` no la ha revisado un micólogo.

## En qué se diferencia de `data/training/`

`data/training/` es lo que usan los estudios y modelos de hoy: 7 setas, 865 citas libres. No se ha tocado. Este repositorio es más ancho, y de aquí saldrá lo siguiente que se estudie.

## Cómo se rehace

```bash
python3 scripts/build_repository.py bajar montar
```

Baja de GBIF unas 72.700 citas a `data/raw/repositorio/`, fuera de git, y escribe las tablas. Para añadir una seta, se pone una línea en `setas.csv` con su número de GBIF. Para añadir una comarca, una línea en `comarcas.csv`.

`bosque_ha` y `bosque_publico_pct` se midieron en un cuadrado de 30 km, con el Mapa Forestal y la capa de montes públicos del Ministerio. **El porcentaje puede quedarse corto:** esa capa no trae todos los comunales. Las estaciones son las de AEMET a menos de 30 km; no se ha comprobado que todas funcionen hoy.
