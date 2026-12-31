# Níscalo y seta de cardo: revisión y regla nueva

2026-12-29. Rama `feat/niscalo-y-cardo`, sobre el `dev` del 29 de diciembre (`b3d05d2`). **Cambia la nota de estas dos especies.** Los boletus no se tocan aquí; su temporada se añadió después ([Cambios y motivos](../CAMBIOS_Y_MOTIVOS.md)).

## 1. Conclusión

- **Cuándo salir: mejora clara.** La fórmula anterior acertaba menos que un simple calendario. La nueva es más sencilla y gana en las dos especies.
- **A qué ladera ir: sin cambios.** El mapa acierta el tipo de sitio, pero no sabe qué pinar es mejor. Ningún mapa público de los probados lo arregla.
- **Qué año será mejor: sin demostrar.** Con cosechas reales, la regla nueva no gana a la anterior.

## 2. Qué fallaba

La fórmula venía de los boletus con otros números. La pieza de **humedad del suelo** ordenaba los días del níscalo igual o peor que el azar (0,48), porque bajaba la nota cuando el suelo estaba muy mojado. Tampoco había diferencia entre septiembre y noviembre: toda la temporada valía lo mismo.

## 3. La regla nueva

**Nota = época × lluvia × temperatura.**

| | Níscalo | Seta de cardo |
|---|---|---|
| Época | Sube desde septiembre, mejor a finales de noviembre | Mejor a finales de noviembre; segunda temporada en mayo, a la mitad |
| Lluvia que cuenta | Últimos 45 días | Últimos 29 días |
| Lluvia para nota máxima | Unos 160 mm | Unos 80 mm |
| Temperatura ideal | 11 °C de media en 20 días | La misma |

- **Más lluvia nunca baja la nota.** Con menos de 10 mm en todo ese tiempo, cae hasta cero.
- Los números están en `fruiting_rule`, en `config/species_profiles.yaml`.
- El níscalo necesita 16 días más de lluvia de los que cargaba la app. Salen de lo que ya se guarda cada día. Si faltan, cuentan como días normales, no como secos.
- Ajustada solo con **citas de licencia libre** de fuera del centro de España: 416 de níscalo y 40 de seta de cardo.

## 4. Resultados

0,50 es azar. Se examina siempre en años y comarcas que la regla no ha visto.

### Centro de España, donde trabaja la app

| ¿Distingue el día de la cita de…? | Níscalo antes | **Ahora** | Seta de cardo antes | **Ahora** |
|---|---|---|---|---|
| Días con gente en el campo | 0,89 | **0,94** ✔ | 0,71 | **0,82** ✔ |
| Días con buscadores de setas | 0,71 | **0,76** ✔ | 0,62 | **0,68** ✔ |
| La misma fecha de otros años | 0,58 | **0,67** ✔ | 0,59 | **0,65** ✔ |

✔ La mejora se mantiene con el margen de error.

**Tabla corregida el 31-12-2026.** El archivo de tiempo no tiene la humedad del suelo del otoño de 2023, y la columna «antes» salía peor de lo que era ([detalle](MEZCLA_BOLETUS.md#corrección-de-lo-publicado)). Sin esos días la mejora es algo menor, pero ya es clara en las tres filas. La regla nueva no usa la humedad del suelo, así que no cambia.

**Frente a un calendario sin tiempo:** en «buscadores de setas» empata (0,76 en níscalo y 0,66 en cardo). Lo que añade el tiempo es distinguir años, donde el calendario da 0,53.

### Cosechas reales de níscalo

Pinares de *Pinus pinaster* seguidos por Cesefor, en los partes públicos de Micocyl. La regla se cerró antes de mirarlas. 0 es azar y 1 es perfecto.

| | Antes | Ahora |
|---|---|---|
| Qué semanas de cada otoño son mejores (5 otoños) | 0,30 | **0,48** |
| Qué años son mejores (1997–2022) | 0,49 | 0,36 |

La diferencia en los años puede ser casualidad (entre −0,38 y +0,08), pero **no se puede decir que la regla nueva acierte mejor el año**. Es lo mismo que pasó con los boletus.

### Examen a ciegas con citas de 1975 a 2009

Hecho el 31-12-2026. **Las dos reglas se sostienen:** distinguen años (níscalo 0,60 y seta de cardo 0,64) e igualan al calendario en la temporada (0,71 y 0,70). Bajan un poco respecto a las cifras de arriba y, con solo 50 níscalos en el centro, ahí quedan al borde (0,57). [Detalle](EXAMEN_CITAS_ANTIGUAS.md).

## 5. Dónde

- **Níscalo:** frente a sitios de otras setas, el mapa acierta 0,61. Dentro del pinar, 0,54. Altitud, pendiente, orientación, cobertura, edad del pinar y tipo de pino se quedan entre 0,45 y 0,52.
- **Uno de cada cinco níscalos** se citó donde el mapa forestal no pone árboles. La app da ahí un 0 %.
- **Seta de cardo:** aparece en pastizal 3 veces más que un punto al azar, así que el hábitat elegido tiene sentido. Pero dentro de las 8 comarcas solo hay 4 citas precisas: **son comarcas de montaña, y esta seta es de terreno bajo y abierto.**

**El camino para mejorar el sitio** son los setales de cada usuario y la [pregunta del lunes](../../bocetos/PREGUNTA_DEL_LUNES.md), que habría que hacer también para el níscalo.

## 6. Para quien revise

- `suitability.py`: `season_curve` y `_fitted_fruiting`. `downscale.py`: dos señales nuevas. `engine.py`: `PRIOR_RAIN_DAYS` y `_with_prior_rain`.
- El inspector enseña «Lluvia de las últimas semanas» y «Temperatura de las últimas semanas» en lugar de humedad, suelo, lluvia de 25 días y choque térmico. En la web, el móvil y el PDF.
- **La prueba que comparaba el mapa bit a bit** fallaba en otras máquinas con el mapa idéntico. Ahora compara media, percentiles y máximo.
- Las notas de estas dos especies guardadas antes de este cambio no son comparables con las nuevas.
- Mantienen la etiqueta «en validación». No se deberían cobrar aparte todavía.

## 7. Límites

- La época de la seta de cardo se ajusta con 40 citas libres. Es lo más débil.
- El examen usa días de cita, no kilos. Un día sin cita no es un día sin setas.
- Los 45 y los 29 días de lluvia se eligieron mirando también las citas del centro, así que esa parte del examen es algo optimista.
- No se ha contrastado con AEMET, solo con el tiempo de ERA5.
- No probado en un teléfono.

Código en `research/exploracion_2026_12/niscalo_cardo/`; cifras en `data/validation/niscalo_cardo_when_study.json`.
