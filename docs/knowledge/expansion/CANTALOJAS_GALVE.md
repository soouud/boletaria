# Cantalojas–Galve de Sorbe

31 de diciembre de 2026. **Comarca nueva, ya en la app.** Primero se montó oculta, para probarla. Es el segundo paso del [plan de expansión](PLAN_DE_EXPANSION.md), después de la [parte legal](AYLLON.md).

## 1. En corto

- **El mapa tiene sentido a primera vista.** Marca como mejor el sur de Cantalojas, Galve y Condemios de Arriba, los tres sitios que un [reportaje local](https://eldecanodeguadalajara.com/index.php/news/21480/reportaje-la-falta-de-lluvias-y-el-incendio-de-la-mierla-dan-al-traste-con-la-campa%C3%B1a-de-setas-en-la-provincia) da como referencia de la provincia.
- **Las citas no lo confirman.** Con las 24 que hay, elige los sitios igual que el azar. Hace falta alguien que conozca el monte.
- **Un incendio quemó en julio de 2026 el 16 % del bosque de la comarca.** Mi estudio anterior no lo contaba.
- **Se publica avisando de que es nueva,** igual que las otras ocho, que tampoco tienen demostrado el sitio. Antes del otoño hay que llamar a los ayuntamientos (sección 7).

![Mapa de boletus de Cantalojas y Galve](img/cantalojas_mapa.png)

## 2. Cómo verla

En la app, en «Guadalajara (nueva)». Para rehacerla, `scripts/build_zone.py cantalojas_galve` y sus pasos.

## 3. Qué lleva

| Pieza | De dónde sale | Resultado |
|---|---|---|
| Relieve | IGN, con 128 celdas corregidas (abajo) | 304 km², de 1.074 a 1.927 m |
| Árboles | Mapa Forestal de España | 21.300 ha: 14.200 de pinar, 2.100 de melojar, 1.900 de encina y 3.100 de jara |
| Roca y suelo | Instituto Geológico (IGME) | Pizarra y cuarcita en la sierra; **caliza al norte**, un 23 % del bosque sin quemar |
| Incendios | EFFIS y Sentinel-2 | 3.400 ha de bosque quemadas |
| Permisos | Ordenanzas y montes del Ministerio | Seis pueblos con permiso, el 49 % del bosque |
| Accesos | Red de transportes del IGN | La mitad del bosque, a más de 33 min andando |
| Lugares | Nomenclátor del IGN | 16 municipios y 431 parajes que el chat entiende |
| Tiempo | ERA5 y cinco estaciones de AEMET | Liceras, El Vado, Fresno de Cantespino, Somosierra y Mandayona |
| Mezcla de los boletus | Modelo congelado, **sin tocarlo** | Solo se añade qué es normal en la comarca. La misma cuenta reproduce Ávila con diferencia cero |

Todo se rehace con `scripts/build_zone.py`, que explica cada paso. La previsión de heladas lleva su corrección propia: se detecta el 42 % en vez del 15 % ([detalle](../meteo/HELADAS.md)).

**El relieve del IGN venía con picos falsos.** Al suroeste (41,195 N, 3,267 O), el láser recogió rebotes que no son suelo, de hasta 378 m. En 128 celdas la altitud estaba mal (90 m de media), y la pendiente, el sol y los minutos a pie de alrededor también. Un melojar a unos 1.500 m salía a 1.831.
- **Cómo se arregla:** el paso `relieve` baja el modelo entero a 5 m, quita lo que sobresale más de 25 m en menos de 25 m de ancho y corrige solo las celdas afectadas. Si aun así quedan más de tres celdas a 60 m de sus vecinas, se para.
- **Qué cambia:** la nota de *edulis* se mueve más de 5 puntos en unas 70 ha, y casi siempre sube. Árbol, permisos, incendio y las respuestas de la hoja a ciegas no cambian.
- **Qué no arregla:** un hueco falso más ancho. Hoy el servicio del IGN da uno de unos 200 m en Pinar Grande; nuestro mapa guardado no lo tiene.

**El bosque de la orilla del río ya no cuenta como agua.** Eran 134 celdas (34 ha) con 0 en tres boletus; ahora llevan el suelo de al lado.

## 4. El incendio de La Mierla

Empezó el 16 de julio de 2026 y quemó [cerca de 33.000 ha](https://eldecanodeguadalajara.com/index.php/news/21480/reportaje-la-falta-de-lluvias-y-el-incendio-de-la-mierla-dan-al-traste-con-la-campa%C3%B1a-de-setas-en-la-provincia). A esta comarca le tocó el sureste.

| Pueblo | Bosque en el mapa | Quemado |
|---|---|---|
| Bustares | 850 ha | **98 %** |
| El Ordial | 600 ha | 71 % |
| Albendiego | 1.110 ha | 48 % |
| Condemios de Arriba | 3.380 ha | 44 % |
| Condemios de Abajo | 780 ha | 7 % |
| **Cantalojas, Galve y Campisábalos** | 10.540 ha | **0 %** |

**De los montes con permiso, el que sale peor es el de Albendiego:** ardió un 82 %. Los de Condemios de Arriba casi no se quemaron: lo que ardió en ese pueblo queda fuera de ellos.

El mapa quita el potencial donde ardió y avisa de no entrar. El [acuerdo de recuperación de la Junta](https://docm.jccm.es/docm/descargarArchivo.do?ruta=2026/09/03/pdf/2026_6425.pdf&tipo=rutaDocm) no dice nada de setas ni de cerrar el paso. **No he encontrado otra norma, pero puede haberla:** hay que preguntarlo.

## 5. ¿Acierta?

| Pregunta | Resultado | Lectura |
|---|---|---|
| ¿Cuándo salen? | En un año normal, casi nada en mayo, lo mejor de finales de septiembre a noviembre y nada a mediados de diciembre | Tiene sentido. En toda la sierra de Ayllón, la temporada pasó el examen (0,73) |
| ¿Ve los años malos? | 2025 es el segundo peor de 17. 2026 es el cuarto peor, **pero con un final de octubre bueno** | A medias. Allí cuentan que en los dos no llovió hasta noviembre. En octubre de 2026 hay dos citas de boletus en la zona |
| ¿Dónde salen? | **0,46** sobre 19 lugares (0,50 es azar) | **No lo demuestra.** Son pocos y algunas citas están puestas en mitad de un pueblo |

**Dos reglas que mandan mucho aquí y conviene preguntar:**
1. **La caliza.** El mapa da casi cero boletus en Campisábalos y el norte. Si allí salen, la regla está mal: el suelo de encima puede ser ácido aunque la roca no lo sea.
2. **El pinar muy cerrado.** Hay una franja pálida al sur de Galve porque la cubierta es del 95 %, y la fórmula lo castiga.

## 6. La hoja para quien conozca la zona

Si se enseña el mapa con colores, es fácil decir «sí, está bien». Por eso hay una **hoja a ciegas**: doce parajes, seis buenos y seis flojos según el mapa, mezclados y sin decir cuáles.

![Hoja con doce parajes numerados](img/cantalojas_hoja_a_ciegas.png)

| N.º | Paraje | Pueblo | Buena / Floja / No la conozco |
|---|---|---|---|
| 1 | La Fuensanta | Campisábalos | |
| 2 | La Irilla | Cantalojas | |
| 3 | Losar de Martín Cobo | Cantalojas | |
| 4 | Cerro del Capetón | Condemios de Arriba | |
| 5 | Vallejo Miguel | Galve de Sorbe | |
| 6 | Las Suertes | Condemios de Arriba | |
| 7 | Loma de la Peña de los Casones | Galve de Sorbe | |
| 8 | Las Hocajadas | Campisábalos | |
| 9 | El Quemado del Poyato | Condemios de Arriba | |
| 10 | Los Poyatos | Campisábalos | |
| 11 | Pozo Calderón | Cantalojas | |
| 12 | Loma de los Vallejos | Galve de Sorbe | |

**Cómo usarla:**
1. Enseñar **solo la hoja** y apuntar las respuestas. No hace falta que diga dónde están sus setales.
2. Compararlas con `data/validation/cantalojas_hoja_a_ciegas.json`.
3. **El mapa sirve si coinciden 10 de 12 o más.** Por azar pasa un 2 % de las veces. Está decidido antes de preguntar a nadie. Si no conoce alguno, no cuenta, y con menos de diez respuestas no se decide nada.
4. Después, enseñar el mapa de colores y preguntar:
   - ¿Salen boletus en los pinares de Campisábalos?
   - ¿Y en el pinar cerrado al sur de Galve?
   - ¿Desde qué fecha se suele ir?
   - ¿Siguen vendiendo permisos los ayuntamientos? ¿Dónde y a cuánto?
   - ¿Se puede entrar en lo quemado?

La Asociación Micológica Alcarreña «La Senderuela» hizo su salida de 2026 en Condemios de Arriba: serían buenas personas para preguntar.

## 7. Qué falta

1. **Llamar a los seis ayuntamientos antes del otoño.** Las ordenanzas son de 2018 a 2021 y ahora está además el incendio. Los teléfonos están en `config/permit_rules.yaml`. **Cantalojas vende el permiso [por internet](https://www.cantalojas.es/permisos-de-setas/).**
2. **La hoja, contestada,** en cuanto aparezca alguien que conozca la zona.

**El mapa geológico no necesita permiso.** Al principio escribí lo contrario y estaba mal. La [licencia del Instituto Geológico](https://info.igme.es/sigeof/doc/LICENCIA_USO_IGME.pdf) es libre y gratuita, «de uso comercial y no comercial», si se le cita. La frase que me confundió es de otro de sus servicios (MAGNA) y pide hablar con ellos antes de montar un servicio de pago. Ese ya no se usa. Ya se le cita en el aviso legal.

## 8. Límites

- El sitio no está demostrado, ni aquí ni en el resto de la app.
- Las pistas cuentan como camino a pie, también las que se dejan circular. Los minutos andando pueden salir altos.
- El límite de «particular» es lo que no figura como monte público. En el monte manda el cartel.
- Los avisos de batidas de caza salen en el texto del permiso, pero la app no sabe qué días hay batida.

Código del examen en `research/exploracion_2026_12/cantalojas/`.
