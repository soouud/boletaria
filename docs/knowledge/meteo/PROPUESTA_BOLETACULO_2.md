# Boletáculo 2: propuesta de mejora

2026-12-22. Continúa la [tesis del modelo](TESIS_MODELO.md). **La app no ha cambiado:** esto es una propuesta con una primera prueba. Informes completos: [ciencia](investigacion_2026-12/CIENCIA_BOLETUS.md) y [datos abiertos](investigacion_2026-12/DATOS_ABIERTOS.md).

## 1. Resumen

**He probado un modelo mucho más simple que el actual, y acierta más.** Tiene tres piezas: el calendario de cada especie, la temperatura normal del sitio en esa fecha y la lluvia de este año comparada con la habitual. Aprende de las citas en vez de llevar los pesos puestos a mano.

| Pregunta | Modelo de la app | Calendario | **Modelo nuevo** |
|---|---|---|---|
| ¿Distingue el día de la cita de otros días en que había gente en el campo? | 0,70 | 0,85 | **0,87** |
| Lo mismo, si esa gente buscaba setas | 0,66 | 0,77 | **0,79** |
| ¿Distingue un año bueno de otro en la misma fecha? | 0,60 | 0,53 | **0,64–0,67** |

0,50 es tirar una moneda y 1,00 es perfecto. Se entrenó con España sin el centro, y se examinó en el centro (unas 400 citas, 2010–2026) sin usar nunca el año examinado. Se repite con `scripts/run_learned_model_study.py`; cifras en `data/validation/learned_model_study.json`.

**Cómo leerlo sin engañarse:**
- **Frente al modelo actual, la mejora de época es grande y clara.** En la pregunta del año también queda por delante, pero ahí el margen de error aún incluye el empate.
- **Frente al calendario, gana por poco** (2 puntos), aunque de forma consistente con los dos controles.
- **En *Boletus edulis* no gana al calendario.** La mejora viene de *aereus*, *reticulatus* y *pinophilus*.
- **No es un examen virgen.** Probé cinco combinaciones antes de quedarme con esta. Falta confirmarla con datos que no haya visto.
- **No dice nada de en qué ladera hay setas.** Solo de época y de año.

## 2. Qué he aprendido al probar

| Idea | Resultado |
|---|---|
| **Calendario por especie** | Es la pieza más fuerte, y el modelo actual no la tiene |
| **Lluvia frente a lo normal en ese sitio** | Aporta. Es lo que distingue los años |
| **Temperatura de este año** | **No aporta nada** una vez se sabe la época. En la app es la pieza con más peso (0,34) |
| Lluvia de 45 días en vez de 29 | En el centro va algo mejor (0,67 y 0,64); en el resto de España, al revés (0,57 y 0,60). **No hay una ventana ganadora** |
| Restar la evaporación a la lluvia | No mejora a la lluvia sola |
| Lluvia desde el 1 de julio | Peor que la de las últimas semanas |
| Verano fresco | No ayuda. Dato poco fiable: las citas crecen en los últimos años, que son los más cálidos |
| Árboles de decisión con todas las variables | No superan al modelo sencillo |

Corrijo así dos cosas de la tesis: la ventana de 45 días no está tan clara como parecía, y la rareza de la lluvia sí funciona.

## 3. Qué dice la ciencia

- **Manda el agua, y manda el año.** En 19 parcelas de Cataluña, el año explica el 42 % de la variación de la cosecha, y la altitud no influyó ([Alday 2017](https://doi.org/10.1038/srep45824)).
- **No aparece ningún estudio que respalde la «bajada de temperatura tras la lluvia»**, que en la app pesa 0,22.
- **Ganar al calendario por poco es lo normal.** Un estudio europeo con *B. edulis* pasó de 0,83 a 0,90 ([Capinha 2019](https://doi.org/10.1007/s00484-019-01714-0)), con una pregunta más fácil que la nuestra.
- **El verdor del bosque el año anterior** se relacionó con la cosecha en Soria. Es lo único que podría avisar con meses. Solo lo hemos visto en un resumen.
- **No encontramos ningún sistema en uso que publique cuánto acierta.** Publicarlo nos distinguiría.

## 4. El examen que faltaba existe

**Cesefor pesa las setas de parcelas valladas de Castilla y León cada semana de otoño, y Micocyl publica los resultados.** Hay kilos de *Boletus edulis* por hectárea en 2019–2022 y 2024, con semanas a cero, y una serie anual de 1995 a 2022.

Es mejor que cualquier cita, porque no depende de cuánta gente sale. Y hace falta: las citas de aficionados **no siguen** esa cosecha (correlación de −0,3, con muy pocos datos).

- **No lo he usado**, a propósito. Solo sirve una vez: si retocamos el modelo después de mirarlo, deja de ser un examen.
- El aviso legal de Micocyl pide autorización para reproducir los datos. Antes de publicar nada con ellos hay que pedirla.

## 5. Plan

| | Qué | Cuándo se acepta |
|---|---|---|
| **1** | **Congelar el modelo nuevo** por escrito: variables, pesos y criterio | Antes de abrir los datos de Micocyl |
| **2** | **Examen con las parcelas de Cesefor** | Ordena las semanas mejor que el calendario, y los años mejor que la lluvia sola |
| **3** | **Ponerlo en la app sin enseñarlo**, junto al actual, toda la beta | No falla y se entiende el resultado |
| **4** | **Cambiar lo que se muestra** | «Mejor que 8 de cada 10 años en esta fecha», en vez de un porcentaje |
| **5** | **Sitio:** separar el pino silvestre del resinero, y quitar peso a la altitud | Gana a «solo árbol» |
| **6** | **Más lluvia real:** Barriomartín, San Rafael, La Pinilla y Puerto del Pico (AEMET) | Mejora el examen 2 |
| **7** | **Verdor del año anterior** y humedad de Copernicus a 1 km | Cada una añade algo a la lluvia |
| **8** | **Salidas de otoño de 2027**, anotando también los «nada» | Los sitios de nota alta dan más que otros con el mismo árbol |

Los pasos 1 a 3 caben antes de la beta. Si el 2 falla, no se cambia la app.

**No haría:** afinar más la bajada de temperatura, usar redes neuronales, medir micelio del suelo, umbrales propios para *aereus* y *reticulatus*, ni prometer kilos por hectárea.

## 6. Dos licencias que hay que mirar antes de cobrar

- **Citas de GBIF.** En España, 2.609 de las 2.753 son «no comercial». Usarlas para evaluar es una cosa; que los pesos de un producto de pago salgan de ellas es otra. Francia tiene 2.787 libres, y se podría reentrenar con esas. **Es una duda para un abogado.**
- **Litología de la Junta de Castilla y León.** El servicio que usa la app declara una licencia no comercial. Otra ficha dice «uso libre». Hay que preguntarlo.
