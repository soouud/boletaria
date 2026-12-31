# Examen con citas antiguas: ¿falla el modelo o faltan datos?

31 de diciembre de 2026. **Estudio, no cambia la app.** Todos nuestros modelos se hicieron y se examinaron con citas de 2010 a 2026. Aquí se examinan con citas de **1975 a 2009**, que ninguno había visto. Las condiciones se escribieron antes de medir.

## 1. Conclusión

- **El níscalo y la seta de cardo aprueban.** Sus reglas se sostienen con citas que nunca habían visto.
- **Los boletus aprueban a medias.** Distinguen algo los años buenos de los malos, pero la app sigue acertando la temporada **peor que un calendario**.
- **Ya tenemos algo mejor para los boletus:** el [modelo congelado](MODELO_CONGELADO.md), que calcula cada día y no se enseña. Gana a la app también aquí.
- **Cada seta tiene su mejor modelo.** No hay que buscar uno para todas.
- **Tener pocas citas explica casi todas las bajadas. El ruido, poco.** Lo de los boletus, en cambio, sí es del modelo.

## 2. Resultados por seta

España y Portugal. 0,50 es azar. Entre paréntesis, el margen.

**¿Distingue un año bueno de uno malo?** Misma fecha, otros años.

| Seta | Citas | La app hoy | Modelo congelado | Calendario |
|---|---|---|---|---|
| Níscalo | 743 | **0,60** (0,54–0,65) ✔ | – | 0,52 |
| Seta de cardo | 92 | **0,64** (0,56–0,69) ✔ | – | 0,53 |
| *B. edulis* | 242 | **0,58** (0,52–0,63) ✔ | **0,60** (0,52–0,69) ✔ | 0,53 |
| *B. pinophilus* | 87 | 0,58 (0,49–0,66) ✘ | **0,65** (0,58–0,71) ✔ | 0,52 |
| *B. aereus* | 201 | **0,63** (0,60–0,67) ✔ | **0,70** (0,62–0,76) ✔ | 0,52 |
| *B. reticulatus* | 212 | **0,62** (0,58–0,66) ✔ | **0,64** (0,58–0,70) ✔ | 0,53 |

**¿Acierta la temporada?** El día de la cita frente a otros días con gente buscando setas. Para aprobar tenía que igualar al calendario.

| Seta | La app hoy | Modelo congelado | Calendario |
|---|---|---|---|
| Níscalo | **0,71** ✔ | – | 0,71 |
| Seta de cardo | **0,70** ✔ | – | 0,70 |
| *B. edulis* | 0,64 ✘ | **0,72** ✔ | 0,70 |
| *B. pinophilus* | 0,61 ✘ | 0,64 ✘ | 0,66 |
| *B. aereus* | 0,68 ✘ | **0,74** ✔ | 0,71 |
| *B. reticulatus* | 0,70 ✘ | **0,76** ✔ | 0,75 |

**Solo en el centro de España hay muy pocas citas** (35 de *edulis*, 50 de níscalo y entre 10 y 21 de las demás). El níscalo se queda al borde: 0,57, con margen de 0,50 a 0,64. Ahí no se puede concluir nada por seta.

## 3. ¿Es el modelo o son los datos?

**Las pocas citas: sí, mucho.** Calculé qué saldría con tan pocas citas y años si cada modelo fuera igual de bueno que con las modernas. **En la pregunta de los años, los resultados de todas las setas caben en lo esperable.** Con 90 citas, un modelo que vale 0,65 puede dar entre 0,59 y 0,70 por puro azar.

**El ruido: poco.** Estropeé a propósito las citas modernas:

| Cambio | Níscalo, año | *Edulis* (congelado), año |
|---|---|---|
| Sin tocar | 0,62 | 0,63 |
| Fechas movidas hasta 1 semana | 0,62 | 0,61 |
| Fechas movidas hasta 2 semanas | 0,62 | 0,57 |
| Sitio movido hasta 25 km | 0,61 | 0,64 |
| La mitad de las fechas, inventadas | 0,60 | 0,58 |

Tiene sentido: la lluvia de 45 días cambia poco de un día a otro. Las citas de herbario y las de sitio impreciso tampoco dan peor resultado que las demás. **Se pueden usar para entrenar.**

**El modelo: sí, en los boletus.** La app va por detrás del calendario en la temporada, con las citas modernas (0,70 frente a 0,76, cifras [corregidas](MEZCLA_BOLETUS.md#corrección-de-lo-publicado)) y con las antiguas (0,66 frente a 0,71). Dos conjuntos distintos dicen lo mismo, así que no es mala suerte. Una causa probable es que la fórmula trata igual todos los días de una temporada muy larga.

**Donde sí bajan más de lo que explica el azar es en la temporada** del níscalo (de 0,78 a 0,71) y del modelo congelado con *edulis* y *pinophilus*. No sé por qué. Puede ser que entonces se saliera al monte en otras fechas, o que la temporada se haya movido.

## 4. Un modelo para cada seta

Elegí el de cada una **mirando solo las citas modernas** y lo comprobé con las antiguas:

| Seta | Modelo elegido | Ventaja sobre la app en las antiguas |
|---|---|---|
| Níscalo | El suyo, el de hoy | – |
| Seta de cardo | El suyo, el de hoy | – |
| *B. edulis* | Congelado | +0,06 ✔ |
| *B. reticulatus* | Congelado | +0,04 ✔ |
| *B. aereus* | Mitad app, mitad congelado | +0,06 ✔ |
| *B. pinophilus* | Congelado | +0,05, sin margen suficiente |

**Mi propuesta es más sencilla: mitad app y mitad congelado para los cuatro boletus.** Es la única opción que mejora a la vez la temporada (+0,05) y los años (+0,05) con todo el margen por encima de cero. Y no depende de un solo modelo. Esto lo digo después de ver los resultados, así que hay que confirmarlo.

**Lo que frena:** en las cosechas reales de Cesefor, la app iba algo mejor que el congelado al distinguir años ([examen 1](MODELO_CONGELADO.md#examen-1-resultado)). Entonces decidimos no enseñarlo. Ahora hay una prueba a su favor y otra en contra. La mezcla es la forma prudente de usar las dos.

**Solo cambiaría el «cuándo».** El «dónde», la ladera, seguiría igual.

**Hecho el mismo día:** [la mezcla](MEZCLA_BOLETUS.md), con las cosechas comprobadas. En su segunda versión ya iguala al calendario.

## 5. Las citas quedan guardadas para entrenar

En `data/training/`, con su propia [guía](../../../data/training/README.md):

| Seta | Libres, para ajustar | No comerciales, solo para examinar |
|---|---|---|
| Níscalo | 225 | 519 |
| Colmenillas | 116 | 270 |
| *B. aereus* | 33 | 169 |
| *B. edulis* | 23 | 219 |
| *B. pinophilus* | 13 | 74 |
| *B. reticulatus* | 13 | 200 |
| Seta de cardo | 5 | 87 |

- **Las libres** (CC0 y CC BY) se pueden usar para ajustar. Llevan la calidad de cada una: precisión, si es de herbario y cuántas setas más se citaron ese día.
- **Las de licencia no comercial** solo pueden servir para examinar. De esas se guarda el número de GBIF, no la cita, y un guion las vuelve a bajar.
- **Sin nombres de personas** y con el sitio redondeado a 1 km.

**Para los boletus aportan poco:** solo 82 citas libres. Donde más suman es en el níscalo, con 225. **El cuello de botella no son las citas, son las licencias.** De cada 10 citas, casi 8 no se pueden usar para ajustar. Tres instituciones reúnen buena parte de ellas: el banco de hongos de Cataluña (FungaCAT, 286), la Sociedad Aranzadi del País Vasco (193) y el banco de biodiversidad de la Comunitat Valenciana (191). **Pedirles permiso, cuando la app sea oficial, daría más que cualquier modelo nuevo.**

**Este examen ya está gastado.** Si se entrena con estas citas, ya no sirven para examinar. El próximo examen limpio será con las de 2027.

## 6. Límites

- Las citas dicen «hay setas», no «hay muchas».
- Los días sin cita no son días sin setas.
- El tiempo es el de ERA5, en cuadros de unos 25 km, no el de las estaciones.
- En las antiguas se compara cada año con los de su época (1975–2009), que era más fresca.
- Son seis setas y tres modelos: alguna diferencia pequeña puede ser casualidad.

Cifras en `data/validation/old_citations_exam.json`; código en `research/exploracion_2026_12/citas_antiguas/`.
