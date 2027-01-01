# Revisión del motor del tiempo y de los modelos

31 de diciembre de 2026, rama `feat/motor-refinado`, sobre `dev` (`be919ab`). Se ha revisado todo lo que va **del dato del tiempo a la nota que se ve**: descarga y guardado, microclima, fórmula, modelo congelado, mezcla, cachés, foto de setas y aprendizaje con los hallazgos. Cada fallo se ha reproducido antes de arreglarlo y lleva su prueba.

## 1. Lo importante

1. **Los boletus aciertan más.** La app iguala por primera vez a un calendario en la temporada, con dos colecciones de citas distintas.
2. **La app enseñaba tiempo viejo.** Lo que un servidor cargaba antes de la sincronización de las 06:30 duraba todo el día.
3. **Los días medidos por AEMET se podían perder** si AEMET contestaba a medias.
4. **El chat no frenaba preguntas sobre setas mortales** escritas de otra manera.
5. **La memoria del servidor iba al límite.** Con las diez comarcas y cinco setas, un proceso ocupaba 2,9 GB; ahora, 1,1. Los resultados son idénticos.
6. **Una cifra que publiqué estaba mal** por un hueco en los datos de 2023. La conclusión se mantiene.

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
| **Una respuesta a medias de AEMET borraba días medidos** | De 78 litros medidos quedaban 47, etiquetados «AEMET» | Cada día guarda quién lo midió y qué parte de las estaciones contestó. Solo lo cambia otra medida igual de buena. (`dev` ya traía un arreglo parecido, `be919ab`: se han unido los dos) |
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

## 4. El motor

- **Memoria:** un solo límite por proceso para todos los mapas, 850 MB. Se cambia con la variable `BOLETARIA_MAP_MEMORY_MB`. Lo que vale para varias setas se guarda una vez, y si cuatro personas piden lo mismo a la vez se calcula una.
- **El calendario presentaba lo habitual como si fuera la previsión** cuando no había red, y lo guardaba en el historial común. Ya no.
- **Lo habitual de un día** salía distinto en el calendario y en la ficha, hasta 8 puntos. Ahora es el mismo número.
- **La fiabilidad de la previsión** también es la misma en la curva y en el calendario.
- **Una zona propia fuera de nuestras comarcas** enseñaba datos de otra comarca. Ahora dice que queda fuera.
- **En la franja común de Urbión y Burgos,** la curva y la ficha usaban comarcas distintas.
- **La ficha culpaba al factor equivocado.** En una ladera de 55 grados con nota 0 decía «ha llovido poco». Ahora también mira la pendiente, el incendio, la helada y el viento.
- **«Zonas que mejoran»** solo miraba cuatro de los once días. Mira todos.

## 5. Los modelos

- **El examen de otoño de 2027 no se habría podido hacer bien.** Se guardaba la nota mezclada y el factor, pero de ahí no salía la fórmula sola: en 18 de 36 casos fallaba por más de un punto. Ahora se guarda también la fórmula sola, como `boletus-formula-v2`.
- **El modelo congelado no se ha tocado.** Usa las mismas variables al entrenar y en la app. Lo «normal» de las dos comarcas nuevas está bien hecho y ahora lleva su huella.
- **Las tablas de la mezcla son nuevas** (`boletus_when_blend_v2.json`), porque la fórmula cambia. El historial del calendario empieza de nuevo.

## 6. Los mapas

- **Cantalojas tenía montes que no existen.** El modelo del terreno del IGN trae rebotes del láser: picos falsos de hasta 378 metros. Corregidas 128 celdas (32 ha) y todo lo que sale de ellas. Las otras nueve comarcas no tienen ninguno, y `scripts/build_zone.py` se para si vuelve a pasar.
- **El bosque de la orilla de los ríos** contaba como agua y daba 0 a tres boletus. Toma el suelo de la celda de al lado.
- **En el borde de algunas comarcas no hay datos,** aunque el recuadro diga que sí: hasta 600 metros en Gredos. La ficha ahora lo explica. Arreglarlo del todo obliga a rehacer las capas de esas comarcas.

## 7. Las fotos y el chat

- **Nombrar una seta mortal o tóxica tiene ahora respuesta fija:** no se come, y a quién llamar. Vale con faltas de ortografía y nombres comunes. No pasa por Gemini. Antes, «¿la *Amanita phalloides* se come?» contestaba «muy buen momento para salir».
- **«Otra seta» es donde caen las mortales** que Vision no conoce, y salía en verde. Ahora avisa desde el 10 %. Ese número es prudente, no está medido.
- **En «Cuenta»,** la ventana de una foto enseñaba la especie sin el aviso, y a veces la de la foto anterior. Corregido.
- **La posición GPS** se borraba de las fotos normales, pero no de dos formatos (MPO y AVIF). Ahora, de todos.
- **Un archivo de medio mega podía ocupar 3,5 GB** de memoria. Hay un límite de tamaño.

## 8. Los setales de la gente

- **Un inversor con acceso a la consola podía ver los setales exactos de todos.** Ya no ve ninguno. Quien administra ve especie, fecha y zona de unos 5 km, sin notas ni dueño.
- **«Este fin de semana» podía apuntar a un setal** guardado por alguien sin cuenta. La beta cerrada lo tapaba.
- **«Guardar setal» ya no cuenta como haber encontrado setas.** Sube el sitio en tu mapa, pero no dice que esté en plena florada. Los setales ya guardados bajarán algo.
- **No se aceptan salidas con fecha futura,** y borrar una colecta borra el setal que creó.

## 9. Lo que queda

**Para decidir o mirar:**
1. **Ver la app con los cambios** en un par de sitios conocidos, sobre todo tras lluvias fuertes.
2. **Que un micólogo lea la lista de setas tóxicas** (`src/boletus_madrid/recolector/toxic.py`). Está hecha de memoria.
3. **Medir el 10 % de «otra seta»** cuando haya fotos de verdad.

**Conocido y sin arreglar:**
- **El borde sin datos** de seis comarcas. Lo más barato es recortar el recuadro verde a lo que cubren los mapas. Ampliar los mapas obliga a bajar de nuevo todos los datos.
- **Si solo contesta una estación floja al rellenar un día por primera vez,** ese día queda con ella.
- **La lluvia se cuenta dos veces** en la humedad del suelo. Quitarlo no mejora ningún examen, así que se ha dejado.
- **Una tormenta de hoy** sube al instante la nota del modelo congelado. Es cosa de la próxima versión.
- **El acierto con la previsión a varios días** sigue sin medirse. Desde ahora se guarda lo necesario.

**Sin probar aquí:** Supabase, AEMET, Open-Meteo y Gemini reales, y la app en un teléfono. Todo se ha probado con respuestas simuladas.

**La batería completa pasa:** 827 pruebas, ninguna falla.

**Pruebas nuevas:** `tests/test_refinado_tiempo.py`, `test_refinado_motor.py`, `test_refinado_relieve.py` y `test_refinado_vision.py`.
