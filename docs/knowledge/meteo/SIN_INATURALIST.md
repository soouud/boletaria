# ¿Funciona el modelo congelado sin iNaturalist?

1 de enero de 2027. Las condiciones de iNaturalist prohíben entrenar modelos comerciales con sus datos, y el [modelo congelado](MODELO_CONGELADO.md) de los boletus aprendió en parte de ellos. Aquí se prueba si se puede prescindir. **La app no cambia con este estudio.**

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
