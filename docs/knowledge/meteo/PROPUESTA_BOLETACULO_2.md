# Boletáculo 2: propuesta de mejora

2026-12-22, segunda versión. Continúa la [tesis del modelo](TESIS_MODELO.md). **La app no ha cambiado:** esto es una propuesta con pruebas. Informes completos: [ciencia](investigacion_2026-12/CIENCIA_BOLETUS.md) y [datos abiertos](investigacion_2026-12/DATOS_ABIERTOS.md).

## 1. Resumen

> **Actualización:** con la cosecha real de las parcelas de Cesefor, el modelo nuevo ordena mejor las semanas que el calendario y que la app, pero **no** los años: ahí la app y la lluvia quedan algo por delante, sin diferencia clara. Las cifras de abajo son con citas de aficionados.

**Un modelo que aprende de muchas variables supera al de la app y al calendario.** Combina árboles de decisión, una red neuronal pequeña y una regresión, con unas 60 variables: lluvia, humedad del suelo, temperatura, aire, sol, nieve y satélite.

| Pregunta (centro de España, unas 400 citas) | App | Calendario | Sencillo, 6 variables | **Aprendido, 60 variables** |
|---|---|---|---|---|
| ¿Distingue el día de la cita de otros con gente en el campo? | 0,70 | 0,85 | 0,86 | **0,88** |
| Lo mismo, si esa gente buscaba setas | 0,66 | 0,76 | 0,78 | **0,79** |
| ¿Distingue un año bueno de otro, en la misma fecha? | 0,60 | 0,54 | 0,62 | **0,66** |

0,50 es tirar una moneda y 1,00 es perfecto. Nunca se entrena con los años que se examinan ni con citas del centro. Las cifras de la app vienen de una prueba con las mismas citas y otro sorteo de días de comparación.

**Lo que cambia frente a la primera versión de este documento:**
- Decía que lo complejo no superaba a lo sencillo. **Era una conclusión precipitada:** lo había probado con 10 variables. Con 60, gana, sobre todo en distinguir años fuera del centro (0,64 frente a 0,53).
- Decía que la temperatura de este año no aporta. **Sí aporta algo**, cuando el modelo puede combinarla con lo demás.

**Lo que sigue igual:** el salto es moderado, el examen son citas de aficionados y no kilos de setas, y no he tocado la app.

## 2. ¿Nos limita tener pocos datos?

**Sí, en precisión. No he visto un sesgo regional grande.**

Acierto al distinguir años en el resto de España, según la parte de las citas españolas que se usa para aprender:

| Citas usadas | 10 % | 25 % | 50 % | 100 % |
|---|---|---|---|---|
| Sencillo, 6 variables | 0,57 | 0,53 | 0,53 | 0,53 |
| Árboles de decisión | 0,59 | 0,60 | 0,62 | **0,63** |
| Red neuronal | 0,60 | 0,62 | 0,66 | **0,67** |

- **El modelo sencillo ya no puede aprender más. Los otros siguen subiendo:** con más citas mejorarán.
- **Lo aprendido fuera sirve en el centro.** Acierta allí tanto como en el resto.
- **No es un efecto de que cada vez haya más citas.** Al compensarlo, el resultado se mantiene (0,69 en el centro).

**Los sesgos que sí tenemos:** las citas dicen dónde y cuándo mira la gente; hay muchas de *edulis* y pocas de *pinophilus*; y una cita no dice si había una seta o cien.

## 3. Qué información aporta

Quitando un grupo de variables cada vez y volviendo a entrenar:

| Grupo | ¿Se nota al quitarlo? |
|---|---|
| **Lluvia** | Es lo que más se nota |
| **Temperatura del año** | Se nota casi igual |
| **Sequedad del aire, sol y nieve** | Se nota. La app no los usa así |
| Humedad del suelo calculada | No. Repite lo que ya dicen lluvia y temperatura |
| Satélite (verdor, 5 km) | No |

Cada grupo cambia poco por separado (0,02 como mucho), y con estos datos el orden entre los tres primeros no es seguro.

## 4. Con qué datos entrenar

| Citas para aprender | Día, con gente | Día, con buscadores | Año |
|---|---|---|---|
| España (1.381) | 0,88 | 0,79 | 0,66 |
| España, Francia, Italia y Portugal (3.628) | 0,89 | 0,79 | 0,67 |
| Con otras 9.000 setas de bosque | 0,88 | – | 0,68 |
| **Solo licencia libre (1.105, casi todas francesas)** | **0,88** | **0,78** | **0,65** |

**Esto resuelve la duda de licencia de las citas.** Casi todas las españolas son «no comercial», pero entrenando solo con las libres se pierde muy poco. El modelo de un producto de pago puede salir de ahí, y las españolas quedan para evaluar.

## 5. ¿Y el sitio?

Usé 752 citas con menos de 250 metros de error, el Mapa Forestal (especie, edad, cobertura y matorral), relieve y clima.

| ¿Distingue el sitio de la cita de…? | Fórmula de la app* | Aprendido |
|---|---|---|
| un punto al azar a menos de 25 km, centro de España | **0,70** | 0,62–0,69 |
| un punto al azar **con árboles**, centro de España | **0,68** | 0,52–0,56 |
| un sitio donde alguien citó **otra seta de bosque**, centro | 0,53 | 0,56 |

\* Reconstruida con árbol, altitud, cobertura y pendiente. Faltan pH y humedad del terreno.

- **La fórmula de sitio de la app funciona en su zona**, y lo aprendido no la mejora. No la cambiaría.
- **Elegir entre dos buenos bosques no se consigue** con estos datos, ni con la fórmula ni aprendiendo. Ahí el error de la cita y del mapa pesan más que la señal.
- **Una de cada cinco citas cae donde el mapa dice que no hay árboles**, y ahí la app da casi cero. Puede ser un claro, un borde o el error del GPS. Miraría también el bosque de alrededor.

Para mejorar el sitio hacen falta salidas propias. Ningún algoritmo lo suple.

## 6. Los datos de Micocyl: ¿qué pasa si el modelo los ve?

Cesefor pesa las setas de parcelas valladas cada semana de otoño. Es el único dato que mide **cuántas** hay sin depender de la gente.

**Que el modelo los use no lo estropea.** Lo que se pierde es otra cosa: la posibilidad de saber si acierta. Es como estudiar con el examen delante: puede que hayas aprendido, pero la nota ya no lo demuestra.

**Y son pocos:** una serie de 28 años es como tener 28 citas, y es la media de una región. Sirven para ajustar dos o tres cosas, no 60. Un modelo grande se los aprendería de memoria.

**Propongo aprovecharlos dos veces:**
1. **Primero, como examen.** Se congela el modelo por escrito y se mira una sola vez.
2. **Después, para aprender.** Se incorporan dejando siempre un año fuera, y se comprueba que mejora en ese año. ✅ *Hecho: [mejora al modelo congelado, pero no a la lluvia](MODELO_CONGELADO.md#versión-2-aprender-de-las-cosechas-no-aceptada).*
3. **Cada otoño trae un examen nuevo.** El de 2027 será el siguiente que nadie ha visto.

Para comprobar el modelo en privado se han consultado los partes públicos. Publicar esas cifras exige permiso. Entrenar con ellas tiene un argumento legal a favor y otro en contra: están en el [informe](../INFORME_PARA_DECIDIR.md#se-pueden-usar-esas-cosechas-para-entrenar).

## 7. Plan

| | Qué | Cuándo se acepta |
|---|---|---|
| **1** ✅ | **[Hecho](MODELO_CONGELADO.md).** Congelar el modelo aprendido, entrenado solo con citas libres y aplicado con varias estaciones de AEMET | Antes de abrir los datos de Micocyl |
| **2** ⚠️ | **[Hecho: medio aprobado](MODELO_CONGELADO.md#examen-1-resultado).** Gana al calendario en las semanas y no a la lluvia en los años. Examen con las parcelas | Ordena las semanas mejor que el calendario, y los años mejor que la lluvia sola |
| **3** ✅ | **[Preparado](MODELO_CONGELADO.md).** En la app sin enseñarlo, junto al actual, durante la beta | Se entiende y no hace cosas raras |
| **4** | **Combinar:** época y año del modelo nuevo, sitio de la fórmula actual | Gana a las dos partes por separado |
| **5** | **Cambiar lo que se muestra:** «mejor que 8 de cada 10 años en esta fecha» | – |
| **6** | **Más citas:** otros países con licencia libre y los hallazgos de los usuarios, con su permiso | La curva del apartado 2 sigue subiendo |
| **7** | **Salidas de otoño de 2027**, anotando también los «nada» | Los sitios de nota alta dan más que otros con el mismo árbol |

Si el paso 2 falla, no se cambia la app.

**Qué no haría ahora:** redes neuronales grandes o modelos de imágenes de satélite. Con unos miles de citas memorizarían, y el verdor a 5 km no ha aportado nada. Con satélite de 10 metros cambiaría el sitio, no la época, y para comprobarlo faltan citas precisas.

## 8. Qué fiarse de estas cifras

- **El centro de España no es un examen virgen.** Lo he mirado muchas veces mientras comparaba métodos. Por eso doy más valor al resto de España y al examen del paso 2.
- **La mejora frente al calendario es de 3 o 4 centésimas** en la época, y de unas 12 al distinguir años.
- **Es tiempo ya ocurrido.** Con la previsión a 10 días acertará menos.
- **La lluvia es la de ERA5.** Con estaciones de AEMET el modelo mejora: el año pasa de 0,66 a 0,69. Detalle en [AEMET_SIRVE.md](AEMET_SIRVE.md).

Se repite con `scripts/exploracion_boletaculo/` (todo lo de aquí) y `scripts/run_learned_model_study.py` (el modelo sencillo y el de la app). Cifras en `data/validation/boletaculo_exploracion.json` y `learned_model_study.json`.

## 9. Licencia de la litología

**Resuelto el 31-12-2026: se puede cobrar.** El servicio se llama «licencia IGCYL-NC», pero [su texto](https://datosabiertos.jcyl.es/web/es/licencia-igcylnc.html) autoriza también el uso comercial, sin pedir nada. A cambio hay que citar «©Junta de Castilla y León» y avisar de que esos mapas están gratis en www.jcyl.es. Ya está en el aviso legal.
