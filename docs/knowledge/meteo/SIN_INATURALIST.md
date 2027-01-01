# ¿Funciona el modelo congelado sin iNaturalist?

1 de enero de 2027. Las condiciones de iNaturalist prohíben entrenar modelos comerciales con sus datos, y el [modelo congelado](MODELO_CONGELADO.md) de los boletus aprendió en parte de ellos. Aquí se prueba si se puede prescindir. **La app no cambia con este estudio.**

**En corto**
- **Sí, funciona igual.** Sin una sola cita suya y sin los días de comparación que salían de ella, acierta lo mismo en el centro: 88 de cada 100 en temporada y 68 en años.
- **Había más dependencia de la que creíamos.** Solo 186 de las 1.088 citas eran suyas, pero los «días con gente» con que se comparaban salían todos de iNaturalist.
- **Hay un candidato preparado,** sin conectar a la app. Lo que falta para ponerlo está en el apartado 5.

## 1. De quién es cada dato

Se ha preguntado a GBIF el conjunto de datos de cada cita. Han casado las 1.105 libres que tenía la tabla, todas con el sitio y el día exactos.

| Con qué aprende | Total | De iNaturalist | Quedan |
|---|---|---|---|
| ***B. edulis*** | 583 | 83 | 500 |
| ***B. reticulatus*** | 275 | 63 | 212 |
| ***B. aereus*** | 159 | 31 | 128 |
| ***B. pinophilus*** | 71 | 9 | 62 |
| **Las cuatro** | **1.088** | **186 (17 %)** | **902** |

**Dónde están las que quedan:** Francia, 801; España, 62; Italia, 33; Portugal, 6. De España se pierden 32 de 94.

De las 1.088, 1.039 tienen además «días con gente» con que compararse: es la cifra que se publicó en su día.

**⚠️ Lo que no se sabía: hay una dependencia mayor.** El modelo no aprende solo de citas. Compara cada una con otros días en los que había gente en el campo. Esos días salen de dos sitios:
- **«Días con gente»:** los días con plantas apuntadas. **Son todas de iNaturalist.**
- **«Días con buscadores de setas»:** los días con hongos apuntados en cualquier sitio de GBIF, iNaturalist incluido.

No se copió ninguna observación, solo cuántas hubo cada día. Pero quitar solo las 186 citas no basta para decir «sin iNaturalist».

## 2. La prueba, escrita antes de calcular ninguna nota

Este apartado se guardó en el repositorio antes de entrenar nada.

**Las versiones**

| Versión | Citas | Días de comparación |
|---|---|---|
| **Actual** | Las 1.088 | Los de siempre. Tiene que repetir las cifras publicadas |
| **Sin sus citas** | Las 902 | Los de siempre |
| **Estricta** | Las 902 | **Nuevos:** plantas y hongos apuntados en GBIF con licencia CC0 o CC BY y que no son de iNaturalist |
| **Control** | 902 al azar de las 1.088 | Los de siempre. Dice cuánto se pierde solo por tener menos citas |

**Lo demás, igual:** la misma receta, las mismas señales y los mismos números. En la estricta, una cita necesita 8 días de comparación en su zona y su año, como en la tabla original; si no los hay, no se usa en ese grupo.

**El examen, el mismo que el del modelo actual:** ocho vueltas, dejando fuera los años que se examinan. Solo citas de España, con las mismas preguntas y los mismos días:
- **`Dp`:** ¿da más nota al día de la cita que a otros días con gente?
- **`Ds`:** ¿y que a otros días con buscadores de setas?
- **`A`:** ¿y que a la misma fecha de otros años?

Por separado, el centro (que ninguna versión usa para aprender) y el resto de España. Los días del examen siguen siendo los de siempre, con iNaturalist: examinar no es entrenar.

**La regla.** Una versión **sirve** si, en el centro, en `Dp` y en `A`:
1. la diferencia con la actual no es peor de −0,02, y
2. el límite de abajo de esa diferencia no baja de −0,03 (IC95 sorteando años).

Si no cumple, no se cambia nada. **Para poder decir «sin iNaturalist» tiene que servir la estricta.** Que sirva solo la segunda quiere decir que sobran sus citas, pero no los días de comparación.

**Además, sin que decida:** las notas por seta, en el conjunto de España, donde haya 40 citas o más.

## 3. Resultado

**La versión «actual» repite las seis cifras publicadas,** así que el examen es el mismo.

Aciertos de cada 100 en el centro de España. 50 es azar.

| | Actual | Sin sus citas | **Estricta** | Control: menos citas al azar |
|---|---|---|---|---|
| **Temporada, días con gente** (373 citas) | 88,2 | 87,3 | **87,9** | 88,0 |
| Diferencia y margen | | −0,8 (−1,4 a −0,2) | **−0,3 (−1,0 a +0,8)** | −0,2 (−0,4 a +0,2) |
| **Temporada, días con buscadores** (398) | 76,0 | 76,1 | **75,9** | 76,1 |
| Diferencia y margen | | +0,1 (−1,3 a +1,6) | **−0,1 (−1,5 a +1,4)** | +0,1 (−0,5 a +0,7) |
| **Años** (402) | 68,7 | 67,9 | **68,3** | 68,3 |
| Diferencia y margen | | −0,8 (−1,8 a +0,1) | **−0,4 (−1,6 a +1,1)** | −0,4 (−1,8 a +0,6) |

**¿Sirve?** Las dos versiones cumplen la regla. **La estricta, con holgura.** En el centro pierde lo mismo que quitando citas al azar: dentro del margen, nada.

**En el resto de España** la temporada baja un poco: de 88,0 a 87,0 (margen de −1,7 a −0,3). En años, igual: 66,0 y 65,8.

**Por seta, en toda España:**

| Estricta frente a la actual | Temporada, días con gente | Años |
|---|---|---|
| *B. edulis* | +0,3 (0,0 a +0,5) | −0,6 (−2,7 a +1,2) |
| *B. aereus* | −0,7 (−1,4 a +0,4) | −0,2 (−1,3 a +0,9) |
| *B. reticulatus* | **−2,2 (−3,3 a −1,0)** | +0,9 (−0,2 a +2,3) |
| *B. pinophilus* | −1,5 (−2,7 a +0,1) | **−2,9 (−4,9 a −0,4)** |

- ***B. reticulatus*** pierde dos puntos de temporada, pero no frente a los días con buscadores de setas (+1,1). Era la que más dependía: 17 de sus 33 citas de España eran de iNaturalist.
- ***B. pinophilus*** pierde casi tres en años. Quitando citas al azar ya perdía uno y medio: es la seta con menos citas, 62.

## 4. Qué cambiaría en la app

Se ha comparado el candidato con el actual en 2010–2025, en las diez comarcas, semana a semana. **Ordenan las semanas casi igual** (parecido de 0,98 a 0,99, donde 1 es idéntico). En una escala de 0 a 100, una semana se mueve de media 3 o 4 puntos, y como la mezcla solo usa este modelo a medias, en la nota se notaría menos. El mejor momento de *edulis*, *aereus* y *pinophilus* se retrasa entre una y tres semanas: de mediados a finales de octubre o primeros de noviembre.

## 5. Qué falta para ponerlo

El candidato está en `research/exploracion_2026_12/sin_inaturalist/boletaculo_shadow_v2_candidato.npz`. **La app no lo lee.** Aprendió de 900 citas CC0 o CC BY, ninguna de iNaturalist ni del centro.

1. **Copiarlo** a `data/models/boletaculo_shadow_v2.npz` con un `MODEL_ID` nuevo, y poner su ruta y su huella en `shadow.py`.
2. **Rehacer `added_zones_normals.npz`.** Las comarcas añadidas guardan las notas de años pasados calculadas con el modelo actual. El candidato ya lleva Cantalojas y Burgos; faltarían Cameros y las de Navarra, con el paso `modelo` de `build_zone.py`.
3. **Rehacer las tablas de la mezcla** con `freeze_when_blend.py`. Traducen la nota de este modelo a la escala de la app. No usan citas.
4. **Repetir el examen de la mezcla** ([MEZCLA_BOLETUS.md](MEZCLA_BOLETUS.md)) con las citas modernas y las antiguas antes de cambiarla.
5. **Seguir apuntando la versión 1 en la sombra** si se quiere comparar en otoño: el examen de 2027 se anunció con ella.
6. **Quitar a iNaturalist** de `MODELO_CONGELADO_CREDITOS.csv` y decir la fuente nueva.

**Lo que seguiría dependiendo un poco de iNaturalist:**
- **Un número de la mezcla,** lo suave que es (0,3). Se eligió mirando citas modernas que el modelo no usó, y ahí las hay suyas y de uso no comercial. Se puede volver a elegir sin ellas.
- **El níscalo.** Sus días de comparación también salen de las plantas de iNaturalist. No se ha mirado aquí.

## 6. Límites

- **Esto no dice si usar sus datos era legal.** Dice que se puede dejar de usarlos sin perder casi nada. Lo otro es para un abogado.
- **El examen sigue usando días con gente de iNaturalist.** Son las mismas preguntas para todas las versiones. La estricta juega con desventaja, porque aprendió de otros días.
- **El 89 % de las citas que quedan son de Francia.** De España hay 62.
- Las citas del examen son de los mismos años con los que se aprende en otras vueltas, y en el centro ya se habían usado para examinar antes. El examen limpio es el otoño de 2027.

**Cómo se contaron los días nuevos.** Para cada zona y año se pidió a GBIF cuántos registros CC0 o CC BY hay cada día del año, en total y de iNaturalist, y se restó. Solo son cuentas: no se ha bajado ninguna observación. Hay días de sobra en 303 de las 308 zonas y años para las plantas y en 286 para los hongos.

Cifras en `data/validation/sin_inaturalist.json`; código en `research/exploracion_2026_12/sin_inaturalist/`.
