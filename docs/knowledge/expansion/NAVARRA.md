# Ultzama y Erro–Roncesvalles

1 de enero de 2027. Dos comarcas **montadas y ocultas**: no salen en la app ni en la tarea diaria. Son el primer paso de [OTRAS_REGIONES.md](OTRAS_REGIONES.md). Sirven para contestar una pregunta que nunca hemos podido contestar: **¿acierta el mapa la ladera?**

**En corto**
- **No acierta la ladera:** 52 de cada 100, una moneda al aire. Un modelo que aprende de esas mismas setas tampoco lo consigue. Los mapas que existen no dicen qué rincón de un hayedo es mejor.
- **Apareció un fallo importante:** la fórmula usa las alturas de Guadarrama. En el norte los boletus salen mucho más abajo, y daba un cero a más de la mitad de los sitios donde la gente los encuentra.
- **La corrección funciona a medias.** Arregla tres de los cuatro boletus, pero no *B. aereus*. No está aceptada.
- **No se pueden publicar todavía.** Lo que falta está en el apartado 7.

## 1. El examen, escrito antes de hacerlo

Este apartado se guardó en el repositorio **antes** de calcular ninguna nota.

**La pregunta.** Alguien que anda por estos hayedos apunta muchas setas de bosque. ¿Da el mapa más nota a los sitios donde encontró boletus que a los sitios donde encontró otras setas?

**Qué se compara**

| | |
|---|---|
| **Sitios de boletus** | Citas de *B. edulis*, *pinophilus*, *aereus* y *reticulatus* dentro de las dos comarcas, con 250 m de error o menos, desde el año 2000 |
| **Un sitio, una vez** | La misma persona y la misma seta en el mismo cuadro de 150 m cuentan como un sitio, aunque vuelva diez años |
| **Con qué se compara (principal)** | Otros sitios, a menos de 5 km, donde **esa misma persona** encontró otra seta que vive con los árboles (*Russula*, *Lactarius*, *Amanita*, *Cortinarius*, rebozuelos…). Si tiene menos de diez, se completan con los de los demás |
| **Segunda comparación, más fácil** | Un punto cualquiera con árboles, a menos de 5 km |
| **La nota** | La que enseña el mapa en un día normal de su temporada: 25 de octubre para *edulis* y *pinophilus*, 20 de septiembre para *aereus* y *reticulatus*. Media de un cuadro de 150 m, por el error del GPS |
| **Cuánto pesa cada persona** | Como mucho, lo que diez sitios. Una sola apuntó más de la mitad de las citas |

**Aprueba si,** con las dos comarcas juntas, acierta más de 50 de cada 100 en la comparación principal **con todo el margen por encima de 50**, y eso pasa con las dos formas de calcular el margen: sorteando personas y sorteando cuadros de 2 km.

**Además se mirará, sin que decida:** cada comarca y cada seta por separado; si la fórmula gana a mirar solo el árbol o solo la altitud; y qué pasa si todas las personas pesan igual o si nadie tiene límite.

**Añadido después, también antes de calcular ninguna nota: el suelo.** Al montar el mapa se ha visto que más de la cuarta parte del bosque de Ultzama está sobre margas y calizas, y ahí la fórmula da muy poca nota a los boletus. Pero llueve más de 1.300 litros al año, y tanta agua puede lavar la cal y dejar el suelo de encima ácido. **Se mirará aparte si la fórmula acierta más sin la regla del suelo.** No cambia la condición para aprobar: se examina el mapa tal como es.

**Lo que ya se sabía al escribir esto:** cuántas citas hay, que tres de cada cuatro hectáreas de bosque son hayedo, y que la misma prueba en el centro de España dio 53 (empate). No se había mirado ninguna nota ni ningún mapa de estas comarcas.

**Si aprueba,** se podrá decir por primera vez que el mapa orienta dentro del bosque, al menos en hayedos del norte. **Si suspende,** se seguirá diciendo lo de ahora: descarta lo malo, pero no elige entre dos buenos bosques.

**Las citas no se usan para ajustar nada.** Casi todas son de uso no comercial: solo sirven para examinar.

## 2. El resultado: suspende

Hecho una sola vez, con las reglas de arriba. 261 sitios de boletus de 21 personas. 50 es echar una moneda al aire.

| ¿Da más nota al sitio de boletus que a…? | De cada 100 | Margen sorteando personas | Margen sorteando cuadros |
|---|---|---|---|
| **Otro sitio donde esa persona encontró otra seta de bosque** | **52** | 47 a 56 | 48 a 56 |
| Un punto cualquiera con árboles | 53 | 47 a 61 | 48 a 60 |

**El mapa no acierta la ladera en estos hayedos.** Ni siquiera gana a un punto cualquiera del bosque, y en el centro de España sí lo hacía (68).

**El mapa está bien colocado.** Las setas que solo viven con hayas caen en hayas (87 y 78 %), y las de pino, en pinos (60 y 78 %, donde el pino es un 9 %). El fallo es de la fórmula.

**La causa que se ve: la altitud.** La fórmula da un cero a *B. edulis* por debajo de 800 metros y a *pinophilus* por debajo de 1.150. Son las alturas de Guadarrama. En Ultzama salen entre 500 y 700. **Da casi un cero al 56 % de los sitios donde alguien encontró *edulis*, y al 100 % de los de *pinophilus*.**

## 3. La corrección, escrita antes de probarla

**La idea.** La altitud importa por el fresco. A la misma altura, en Ultzama hace unos 4 °C menos que en Guadarrama. Así que la app debería contar la altitud «como si fuera Guadarrama».

**La regla.** Metros que se suman = (temperatura media anual de Guadarrama − la de la comarca, las dos llevadas a nivel del mar con 6,5 °C por cada 1.000 m) ÷ 0,0065. Con el clima de 2016 a 2025 que ya usa la app. Guadarrama es la media de Lozoya y Alto Guadarrama, donde se hizo la fórmula. **No se ajusta nada con las citas.** Sale: Ultzama, +630 m; Erro, +510 m.

**Se acepta para las comarcas ocultas si se cumplen las tres:**
1. **En toda España.** Con las 1.852 citas de boletus del estudio anterior, la parte a la que la altitud da un cero en el norte húmedo (Navarra, País Vasco, La Rioja, Cantabria, Asturias y Galicia) baja, y no pasa del doble de la del centro.
2. **En Navarra,** los sitios de boletus con menos de 10 puntos bajan del 25 %.
3. **El examen de la ladera no empeora.**

**Aunque el examen saliera por encima de 50, no contaría como aprobado:** estas citas ya se han mirado. Haría falta otra comarca sin mirar, como Baztan o Aralar.

**Las diez comarcas de la app no se tocan.** En Soria y Burgos saldrían unos 250 o 300 metros, y habría que estudiarlo aparte.

## 4. Lo que salió de la corrección

![El mapa de Boletus edulis antes y después de corregir la altitud](img/navarra_antes_y_despues.png)

| Condición | Antes | Con la corrección | ¿Se cumple? |
|---|---|---|---|
| **1. Citas del norte húmedo a las que la altitud da un cero** (815) | 56 % | **6 %.** En el centro, del 11 al 6 % | **Sí** |
| **2. Sitios de boletus de Navarra con menos de 10 puntos** | 52 % | 35 %. Tenía que bajar del 25 % | **No** |
| **3. El examen de la ladera no empeora** | 52 de cada 100 | 54 | **Sí** |

**Con dos de tres, la corrección no está aceptada.** Se queda puesta en las dos comarcas ocultas, porque sin ella el mapa está claramente mal, pero no puede salir a la app así.

- **La idea es buena.** Sin ajustar nada, las alturas casan: *edulis* sale a 1.259 metros «equivalentes» en el norte y a 1.300 en el centro; *reticulatus*, a 1.236 y 1.253; *pinophilus*, a 1.288 y 1.337; *aereus*, a 1.159 y 1.050.
- **Lo que falla es *B. aereus*.** El 72 % de sus sitios siguen con menos de 10 puntos. La fórmula lo busca en encinares abiertos y cálidos, y allí sale en hayedos y robledales cerrados. Las otras tres se quedan entre el 24 y el 28 %.
- **El mapa vuelve a servir para lo que sirve en el centro:** frente a un punto cualquiera con árboles pasa de 53 a **62** de cada 100, con todo el margen por encima de 50.
- **En la ladera sigue sin estar demostrado.** 54 de cada 100: el margen queda por encima de 50 sorteando personas (51 a 57), pero no sorteando cuadros (47 a 59).
- **En Cataluña la corrección empeora** (ceros del 25 al 33 %). En el Pirineo alto, *edulis* sale muy arriba y se pasaría del límite. No se puede aplicar allí sin estudiarlo.

## 5. ¿Lo haría mejor otra fórmula?

**No con estos mapas.** Se probó a aprender de las setas de una comarca y examinar en la otra, con altitud, pendiente, orientación, humedad del terreno, roca, árbol y espesor del bosque. Es una exploración, no un examen, y no va a la app: las citas son de uso no comercial.

| Quién puntúa | De cada 100 | Margen |
|---|---|---|
| El mapa corregido | 54 | 51 a 57 |
| Un modelo sencillo que aprende | 55 | 49 a 63 |
| Un modelo complejo que aprende | 49 | 43 a 56 |

**Qué significa.** Dentro de un hayedo, lo que hace bueno un rincón no está en los mapas que existen. Aquí había 237 citas con el sitio exacto, el doble que nunca, y miles de otras setas con las que comparar. **No merece la pena seguir buscando una fórmula mejor para el rincón.** Lo que puede aportar son los setales de cada persona y las salidas que también apuntan «no encontré nada».

## 6. Qué llevan las dos comarcas

| | Ultzama | Erro–Roncesvalles |
|---|---|---|
| Superficie | 230 km² | 511 km² |
| Bosque | 15.570 ha: tres cuartas partes, haya | 33.930 ha: haya, 62 %; pino, 24 % |
| Con permiso (el coto oficial) | 6.511 ha, el 35 % del bosque | 13.750 ha, el 30 % del bosque |
| El resto | **Sin confirmar:** la app no dice que sea libre | Igual |
| Estaciones del tiempo | Eugi, Irurtzun, Areso, Irurita y Articutza | Roncesvalles, Eugi, Oroz-Betelu, Valcarlos e Irurita |
| Quemado en 2025 y 2026 | 4 ha de bosque | 31 ha de bosque |
| Lluvia, según las estaciones | 1.510 litros al año | 1.713 litros al año |

**Un fallo arreglado de paso:** la capa de incendios confundía la hoja nueva de primavera con bosque quemado, y en Erro daba 308 hectáreas donde hay 31. Ahora, si hay muchas falsas alarmas, solo cuenta lo que está dentro del límite oficial del fuego. En las diez comarcas de la app no cambia nada.

**No se ven en la app.** No salen en el mapa, ni en el chat, ni en la tarea diaria. Para verlas hace falta `BOLETARIA_HIDDEN_ZONES=1`, y en producción no funciona ni así. Una prueba lo vigila.

## 7. Qué falta para publicarlas

1. ***B. aereus* en el norte:** qué árbol y cuánta sombra quiere allí. Hay que sacarlo de estudios publicados o de citas libres, no de las que ya se han mirado.
2. **Repetir la prueba de la altitud en otra comarca sin mirar,** como Baztan o Aralar.
3. **La corrección de las heladas,** que no se ha hecho. Hay que calcularla con las noches de otoño, como en las demás.
4. **Permisos:** confirmar precios de 2027 y preguntar qué rige fuera de los cotos. El mapa oficial es de enero de 2020.
5. **Reservas naturales:** no se ha mirado si dentro hay alguna con la recogida prohibida.
6. **Que alguien de allí mire el mapa.**
7. **Al publicarlas:** quitar `hidden: true`, las dos líneas de `.dockerignore`, rehacer `permisos`, y añadirlas al menú del mapa (`web/app.js`) y del móvil.

## 8. Límites

- **21 personas** tienen sitios de boletus que se puedan comparar. Es poco para hablar de todo Navarra.
- Las citas tienen hasta 250 metros de error, y una ladera cambia en menos.
- Se compara con sitios donde la misma persona apuntó otras setas. Un sitio sin apuntar no es un sitio sin boletus.
- Vale para hayedos. En un terreno más variado, el mapa puede distinguir más.

Cifras en `data/validation/navarra_ladera.json` (el examen), `navarra_ladera_corregida.json` y `navarra_se_puede_aprender.json`; código en `research/exploracion_2026_12/navarra/`.
