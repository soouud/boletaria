# Revisión del motor del tiempo y de los modelos

31 de diciembre de 2026, rama `feat/motor-refinado`, sobre `dev` (`f73393d`). Se ha revisado todo lo que va **del dato del tiempo a la nota que se ve**: descarga y guardado, microclima, fórmula, modelo congelado, mezcla, cachés, foto de setas y aprendizaje con los hallazgos. Cada fallo se ha reproducido antes de arreglarlo y lleva su prueba.

## 1. Lo importante

1. **Los boletus aciertan más.** La app iguala por primera vez a un calendario en la temporada, con dos colecciones de citas distintas.
2. **La app enseñaba tiempo viejo.** Lo que un servidor cargaba antes de la sincronización de las 06:30 duraba todo el día.
3. **Los días medidos por AEMET se podían perder** si AEMET contestaba a medias.
4. **El chat no frenaba preguntas sobre setas mortales** escritas de otra manera.
5. **Una cifra que publiqué estaba mal** por un hueco en los datos de 2023. La conclusión se mantiene.

## 2. Qué acierta ahora

0,50 es azar. Boletus, en España y Portugal.

| | Antes de la mezcla | Hasta hoy | **Ahora** | Un calendario |
|---|---|---|---|---|
| Temporada, citas de 2010–2026 | 0,70 | 0,73 | **0,77** | 0,76 |
| Temporada, citas de 1975–2009 | 0,66 | 0,70 | **0,71** | 0,71 |
| Años buenos y malos, 2010–2026 | 0,59 | 0,61 | **0,64** | – |
| Años buenos y malos, 1975–2009 | 0,60 | 0,62 | **0,63** | – |

- La mejora de la temporada tiene margen suficiente en las dos colecciones. **La de los años no está demostrada.**
- Con las cosechas reales de Cesefor no empeora: las semanas pasan de 0,47 a 0,51 y los años de 0,52 a 0,54 (0 es azar).
- **Qué cambia en la fórmula:** más lluvia ya nunca baja la nota, y el suelo seco o frío la baja poco a poco en vez de cortarla a cero. Detalle, límites y la corrección de lo publicado en [MEZCLA_BOLETUS.md](MEZCLA_BOLETUS.md).
- El níscalo y la seta de cardo no cambian.

## 3. El tiempo: fallos arreglados

| Qué pasaba | Efecto | Ahora |
|---|---|---|
| **Lo cargado «en directo» no caducaba** | Un sitio daba 58,7 todo el día cuando tocaba 99,4. Un corte de red de un segundo dejaba lo habitual durante horas | Se renueva cada 20 minutos |
| **Una respuesta a medias de AEMET borraba días medidos** | De 78 litros medidos quedaban 47, etiquetados «AEMET» | Cada día guarda quién lo midió y qué parte de las estaciones contestó. Solo lo cambia otra medida igual de buena |
| **En Cloud Run, «ayer» nunca se completaba** con datos de estación | Los últimos cuatro días eran siempre del modelo: 10 litros donde cayeron 30 | Las horas de AEMET se guardan en Supabase (`app_documents`, sin tablas nuevas) y se completan al día siguiente |
| **El relleno de 90 días** se pedía a diario, o se quedaba corto | Una comarca con AEMET en 35 días no completaba el resto | Lo pide una vez y después solo los últimos 10 días |
| **La helada prevista dependía de si AEMET contestaba** | Hasta 1 °C de diferencia en Gredos | Siempre la misma |
| **Un día vacío contaba como día seco** a 12 °C | Parecía una sequía | El final vacío se descarta; un hueco suelto cuenta como un día normal |
| **La curva perdía días** si se preguntaba por una fecha a 5 días o más | El resumen decía 66 % y la curva 45 % | Iguales |
| **Una comarca sin AEMET dejaba sin AEMET a las demás** | – | Hacen falta dos |
| **Si Open-Meteo se cuelga** | Hasta 120 segundos de espera | 12 segundos la primera vez, y después nada durante 2 minutos |
| **Con la base de datos caída**, el mapa fallaba | – | Funciona con lo que baje |
| **«Hoy» era el día en Londres** | De 00:00 a 02:00, un día menos | Hora de España en todo el servidor |

**Al desplegar no hay que hacer nada a mano.** La primera sincronización verá que los días guardados no dicen quién los midió y pedirá los 90 días una vez. Si AEMET falla ese día, lo intentará al siguiente.

**Qué mirar en su registro:** `medidos_ultimos_4_dias`. El primer día saldrá 0 y después subirá de uno en uno, hasta 4. **Si a la semana sigue en 0,** AEMET no está dando las 24 horas que esperamos y hay que mirarlo: aquí se ha probado con respuestas simuladas.

## 4. Los modelos

- **El examen de otoño de 2027 no se habría podido hacer bien.** Se guardaba la nota mezclada y el factor, pero de ahí no salía la fórmula sola: en 18 de 36 casos fallaba por más de un punto. Ahora se guarda también la fórmula sola, como `boletus-formula-v2`.
- **El modelo congelado no se ha tocado.** Usa las mismas variables al entrenar y en la app. Lo «normal» de las dos comarcas nuevas está bien hecho y ahora lleva su huella.
- **Las tablas de la mezcla son nuevas** (`boletus_when_blend_v2.json`), porque la fórmula cambia. El historial del calendario empieza de nuevo.

## 5. Los mapas

- **Cantalojas tenía montes que no existen.** El modelo del terreno del IGN trae rebotes del láser: picos falsos de hasta 378 metros. Corregidas 128 celdas (32 ha) y todo lo que sale de ellas. Las otras nueve comarcas no tienen ninguno, y `scripts/build_zone.py` se para si vuelve a pasar.
- **El bosque de la orilla de los ríos** contaba como agua y daba 0 a tres boletus. Toma el suelo de la celda de al lado.
- **En el borde de algunas comarcas no hay datos,** aunque el recuadro diga que sí: hasta 600 metros en Gredos. La ficha ahora lo explica. Arreglarlo del todo obliga a rehacer las capas de esas comarcas.

## 6. Las fotos y el chat

- **Nombrar una seta mortal o tóxica tiene ahora respuesta fija:** no se come, y a quién llamar. Vale con faltas de ortografía y nombres comunes. No pasa por Gemini. Antes, «¿la *Amanita phalloides* se come?» contestaba «muy buen momento para salir».
- **«Otra seta» es donde caen las mortales** que Vision no conoce, y salía en verde. Ahora avisa desde el 10 %. Ese número es prudente, no está medido.
- **En «Cuenta»,** la ventana de una foto enseñaba la especie sin el aviso, y a veces la de la foto anterior. Corregido.
- **La posición GPS** se borraba de las fotos normales, pero no de dos formatos (MPO y AVIF). Ahora, de todos.
- **Un archivo de medio mega podía ocupar 3,5 GB** de memoria. Hay un límite de tamaño.

## 7. Los setales de la gente

- **Un inversor con acceso a la consola podía ver los setales exactos de todos.** Ya no ve ninguno. Quien administra ve especie, fecha y zona de unos 5 km, sin notas ni dueño.
- **«Este fin de semana» podía apuntar a un setal** guardado por alguien sin cuenta. La beta cerrada lo tapaba.
- **«Guardar setal» ya no cuenta como haber encontrado setas.** Sube el sitio en tu mapa, pero no dice que esté en plena florada. Los setales ya guardados bajarán algo.
- **No se aceptan salidas con fecha futura,** y borrar una colecta borra el setal que creó.
