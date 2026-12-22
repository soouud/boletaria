# Tesis sobre el modelo: qué funciona, qué falla y qué haría

Escrito el 2026-12-22 para discutirlo en equipo. **No hay ningún cambio de fórmula en esta rama: todo lo de aquí es propuesta.** Datos y método de las pruebas: [`HONEST_VALIDATION.md`](HONEST_VALIDATION.md). Documento interno.

**Índice**
1. [Resumen](#1-resumen)
2. [Qué es el modelo hoy](#2-qué-es-el-modelo-hoy)
3. [Qué sabemos de verdad](#3-qué-sabemos-de-verdad)
4. [«Nuestra Tecnología», punto por punto](#4-nuestra-tecnología-punto-por-punto)
5. [Por qué falla](#5-por-qué-falla)
6. [El modelo que yo haría](#6-el-modelo-que-yo-haría)
7. [Plan por fases](#7-plan-por-fases)
8. [Qué datos hacen falta](#8-qué-datos-hacen-falta)
9. [Lo que no haría, y qué me haría cambiar de opinión](#9-lo-que-no-haría-y-qué-me-haría-cambiar-de-opinión)

---

## 1. Resumen

**Boletaria tiene un buen mapa y un modelo que todavía no ha demostrado ganar a reglas sencillas.** El tiempo que usa contiene información real sobre si un año viene bueno, pero la fórmula pierde parte de ella y sabe menos de la época que un calendario.

**La página de Tecnología mide otra cosa.** Sus cifras grandes (94,3 %, −55 %, −52 %) comparan un mapa del modelo con otro mapa del modelo. Ninguna se ha comprobado con setas encontradas. Eso no las hace falsas, pero dicen «predecimos bien nuestro propio mapa», y la página se lee como «encontramos las floradas».

**Lo más fuerte hoy no es el porcentaje**, sino lo que lo rodea: dónde se puede recolectar y con qué permiso, qué se quemó, qué árbol hay, cuánta gente habrá, y un tiempo de montaña más cuidado que el de una app general.

**Mi propuesta:** separar tres preguntas que hoy van mezcladas (¿es la época?, ¿viene bueno el año?, ¿en qué sitio?) y dejar entrar cada pieza solo si gana a la regla simple.

**Cuatro cosas urgentes, que no son de fórmula:**

| Qué | Por qué urge |
|---|---|
| Los datos de los usuarios se guardan en el disco del contenedor | Tal como está escrito el despliegue, setales, permisos y fotos **se pierden** al reiniciar. Detalle en [`TAREAS_COLABORADOR.md`](TAREAS_COLABORADOR.md) |
| Boletáculo Vision no funciona en el Docker y da una respuesta sin valor | Seguridad: nombra especies a partir del color medio de la foto |
| La «calibración personal» de Pro no hace nada | Se vende y no existe para quien entra con su cuenta |
| Los textos de Tecnología e Inversores | Afirman como probado lo que no lo está |

## 2. Qué es el modelo hoy

Es una **fórmula escrita a mano**, no una inteligencia artificial entrenada. Da dos notas de 0 a 1 y las multiplica.

**Nota del sitio** (no cambia de un día a otro). Siete piezas, con su peso:

| Árbol | Altitud | Copas | pH del suelo | Humedad del terreno | Pendiente | Orientación |
|---|---|---|---|---|---|---|
| 0,30 | 0,16 | 0,16 | 0,14 | 0,10 | 0,08 | 0,06 |

**Nota del momento** (cambia cada día). Cuatro piezas:

| Temperatura del suelo | Humedad del suelo | Bajada de temperatura tras la lluvia | Lluvia acumulada |
|---|---|---|---|
| 0,34 | 0,26 | 0,22 | 0,18 |

Cada dato pasa por una curva que lo convierte en nota, y las notas se combinan multiplicando.

**Lo bueno de este diseño:** se entiende, se puede explicar al usuario («falla la humedad») y no necesita miles de datos. **Lo malo:** las curvas y los pesos salen de la literatura y de un ajuste con 91 citas, y ninguna pieza ha tenido que ganarse el puesto.

## 3. Qué sabemos de verdad

La medida va de 0,5 (azar) a 1 (perfecto). Es la probabilidad de que el modelo dé más nota a una cita real que a una comparación.

| Pregunta | Modelo | Rival simple | Resultado |
|---|---|---|---|
| ¿Distingue años buenos y malos? (223 citas nunca vistas) | 0,590 | Azar: 0,5 | **Sí** (margen 0,558–0,624) |
| ¿Los distingue mejor que sumar la lluvia de 29 días? | 0,590 | 0,622 | Empate |
| ¿Acierta la fecha mejor que un calendario? | 0,720 | 0,788 | **Pierde** |
| ¿Lo mismo, solo en otoño? | 0,692 | 0,843 | **Pierde, y por más** |
| Calendario y modelo combinados | 0,784 | 0,788 | Empate |
| ¿Acierta el sitio mejor que mirar solo el árbol? (91 citas) | 0,595 | 0,621 | Empate |

**Una lectura justa:**
- Son citas de aficionados, no salidas controladas. Dicen dónde alguien apuntó una seta, no dónde no había.
- El calendario puede tener ventaja prestada: sabe cuándo salen las setas **y** cuándo sale la gente a buscarlas.
- «Empate» no es «no sirve». Es que, con los datos que hay, no se puede afirmar que sirva más.

**Un dato vuestro que apunta a lo mismo.** En `ablation_study.json`, quitar los datos de AEMET no empeora el acierto con setas reales: pasa de 0,793 a 0,807. Es decir, mejorar el tiempo hizo que el mapa se pareciera más a sí mismo, no que encontrara más setas.

## 4. «Nuestra Tecnología», punto por punto

He comparado cada afirmación de `/ayuda/modelo` con el código y con los ficheros de `data/validation/`.

**Cómo leerlo:** ✅ cierto · 🟡 cierto a medias o mal contado · 🔴 no se puede afirmar

### 4.1 Qué predice Boletáculo®

| Qué dice la página | | Qué he encontrado |
|---|---|---|
| Anticipa «dónde y cuándo brotan los boletus» | 🟡 | Anticipa **condiciones favorables**. Que ahí broten no está demostrado |
| Hábitat: suelo, árbol, relieve, humedad y sombra | ✅ | Lo calcula. Pero solo el árbol ha demostrado utilidad |
| «Sigue lluvia real de montaña, humedad del suelo» | 🟡 | La lluvia sí es de estaciones, si la clave de AEMET funciona. **La humedad y la temperatura del suelo son estimadas**: ninguna estación las mide |
| «Unifica hábitat, clima, normativa y afluencia en un índice» | 🔴 | La afluencia va **aparte** y no toca el porcentaje. La normativa solo pone a cero lo prohibido |

**Opinión.** La división en «dónde», «cuándo» y «las dos» es buena y la conservaría. Falta contar que es una nota de condiciones.

> **Texto que pondría:** «Boletáculo® puntúa las condiciones de cada ladera: el bosque, el relieve y el tiempo de las últimas semanas. Un 80 % significa condiciones muy buenas, no ocho cestas llenas de cada diez.»

### 4.2 Por qué importa el tiempo de montaña

| Qué dice la página | | Qué he encontrado |
|---|---|---|
| Un error de 2 °C o un 35 % de lluvia cambia el mapa | ✅ | Así responde la fórmula, porque tiene umbrales bruscos. Es sensibilidad del modelo, no de la seta |
| Un sesgo cálido «frena un brote en 24 horas» | 🔴 | No hay ningún dato en el repositorio que lo muestre |
| Hasta ±49 % de diferencia de lluvia entre comarcas | 🟡 | Sale de comparar la previsión con 8 estaciones. La de **Sierra Oeste (−49 %) era la de Getafe**, fuera de la sierra. Está corregido en esta rama y hay que recalcular la cifra |
| Heladas invisibles en los valles | ✅ | El hallazgo más sólido de la página: la previsión general no ve entre el 85 % y el 96 % de las heladas de valle |

### 4.3 «Supera de forma consistente a los modelos globales» 🔴

Es la frase que más me preocupa, porque vuestros propios ficheros la contradicen.

**A 1–3 días no hay mejora.** El Motor usa la misma previsión convencional, así que los errores son idénticos. En heladas y lluvia, los modelos europeos sueltos salían mejor:

| Contra 8 estaciones, a 1–3 días | Motor | Modelo europeo clásico (IFS) | Modelo europeo de IA (AIFS) |
|---|---|---|---|
| Error de la mínima | 2,46 °C | **2,21 °C** | 2,23 °C |
| Error de la lluvia diaria | 2,45 mm | 2,55 mm | **2,31 mm** |
| Acierto en heladas (F1) | 0,38 | **0,57** | 0,53 |

Son datos anteriores al ajuste por comarca, que mejora las heladas.

**A 5–7 días sí mejora, pero la página omite al rival más fuerte.** Compara con la previsión convencional y con el «modelo físico global». No menciona el modelo europeo de IA, que es público y casi iguala al Motor:

| A 5–7 días | Convencional | AIFS solo | Motor |
|---|---|---|---|
| Error de la temperatura media | 1,92 °C | 1,77 °C | **1,71 °C** |
| Error de la lluvia diaria | 3,43 mm | 2,69 mm | **2,68 mm** |
| Falsas alarmas en 600 mapas | 21 | 12 | **10** |
| Floradas fuertes no avisadas | 29 | 14 | **13** |
| Error de superficie óptima | 1.676 ha | **1.118 ha** | 1.125 ha |

**Opinión.** El mérito es haber elegido bien y corregir las mínimas de valle. Eso vale, y es honesto decirlo así. Decir que se supera a los modelos globales, cuando el Motor **es** una mezcla de ellos, se cae con la primera pregunta técnica.

> **Texto que pondría:** «Combinamos los mejores modelos europeos y corregimos las mínimas de los valles con estaciones de montaña. A cinco días o más, el error de lluvia es un 22 % menor que el de una previsión convencional.»

El «−30 % de error térmico» sale de comparar con ERA5, un reanálisis del mismo centro que hace los modelos ganadores. Contra estaciones es un **11 %**. Usaría siempre la cifra de estaciones.

### 4.4 «−55 % de error en los mejores sectores» 🟡

**Qué mide.** Se dibuja el mapa con el tiempo observado y se llama «real». Luego se dibuja con la previsión y se mira cuánto se diferencian.

**El problema: el árbitro comparte datos con un jugador.** El mapa «real» usa las estaciones de AEMET. El Motor también las usa para los 22 días ya pasados; la previsión convencional no. Son 22 de los 29 días que mira el modelo, así que el Motor parte con esos días ya acertados.

| 488 mapas de dos otoños | Error |
|---|---|
| Previsión convencional | 14,57 puntos |
| Motor, sin las estaciones | 13,69 puntos |
| Motor, con las estaciones | 7,62 puntos |

**Casi nueve décimas partes de la mejora vienen de saber qué tiempo hizo**, no de prever mejor. En Segovia, sin estaciones, el Motor es algo peor que la previsión convencional (12,72 frente a 12,42).

**Opinión.** Usar estaciones reales es una ventaja de verdad para el usuario. Pero es «sabemos lo que ha llovido», no «más del doble de precisión».

Además, las cifras 14,0 y 67,0 % no están guardadas en ningún fichero de resultados. Son coherentes con los datos por comarca de la propia página, pero no he podido rehacerlas.

> **Texto que pondría:** «Usamos la lluvia medida en la sierra, no la estimada. Ese dato cambia el mapa más que cualquier mejora de la previsión.»

### 4.5 «94,3 % de grandes floradas detectadas» 🔴

**Es la cifra que retiraría primero.** No hay ninguna florada en ese cálculo: nadie fue al monte.

Significa que, de 106 días en los que **el modelo** daba más de un 65 % con el tiempo observado, la previsión a 7 días también lo daba en 100. Es la constancia del modelo consigo mismo. Podría ser un 100 % con un modelo que no acertara nunca una seta.

Lo mismo vale para «viajes en balde» (−52 %) y «grandes floradas perdidas» (−55 %). La página explica que una falsa alarma es cuando «esa florada no llega a producirse», y eso no se comprobó.

> **Texto que pondría:** «Cuando avisamos con 7 días de condiciones muy buenas, 9 de cada 10 veces se mantienen al llegar la fecha.» Es cierto (100 de 112 avisos) y también es atractivo.

### 4.6 «+59 % en detección de heladas» 🟡

- El +59 % es la mejora de un índice (F1, de 0,39 a 0,62) a 5–7 días, no un 59 % más de heladas.
- **Lo que importa al usuario:** se detectan el 56 % de las heladas, frente al 28 % de antes. Es el doble, y **sigue escapándose casi la mitad**.
- «3× a 6,1×» parte de valores casi nulos (0,09). En la Sierra del Rincón, el «3×» acaba en 0,31: sigue siendo bajo.

**Opinión.** Es el mejor resultado meteorológico que tenéis: se ajustó con 2025 y se comprobó con 2026, como debe ser.

> **Texto que pondría:** «Detectamos el doble de heladas de valle que una previsión convencional.»

### 4.7 Las tres tarjetas del final

| Qué dice la página | | Qué he encontrado |
|---|---|---|
| «Referencia 10 años», 98,8 % de cobertura | 🟡 | El archivo con estaciones no está en el repositorio. Lo que viaja con la app es ERA5 (2016–2025) |
| «Pasado 100 % observado… nunca se estima» | 🔴 | La humedad y la temperatura del suelo **siempre** se estiman, y suman el 60 % del peso de la nota del momento. Si falta un día de AEMET, también se estima la lluvia |
| «Proyección +10 d a 50 m» | 🟡 | 50 m en Madrid y **75 m en Soria, Segovia y Ávila**. Es la finura del relieve; el tiempo viene de mallas de kilómetros |
| «Auditoría diaria continua» | 🔴 | El programa existe, pero el informe guardado tiene **un solo día de avisos y cero comparaciones**. Además, en Cloud Run esa base se borra al reiniciar |

### 4.8 Recolector+

| Qué dice la página | | Qué he encontrado |
|---|---|---|
| Informe diario por comarca | ✅ | Funciona |
| «Mejor punto legal», equilibrando potencial y poca gente | ✅ | Con esta rama: antes el mapa legal tenía errores graves y la afluencia salía de 10 aparcamientos escritos a mano |
| Cruza tu cartera de permisos | ✅ | Con esta rama: antes valía cualquier permiso que mencionara el nombre |
| «Coto regulado · Permiso activo» en el ejemplo | 🟡 | Es ilustrativo, y la página lo dice |

**Opinión.** Es la parte más útil y la peor contada. Pondría esto primero.

### 4.9 Boletáculo Vision 🔴

**No funciona en el Docker.** No es un fallo al arrancar, sino que falta todo lo necesario:

1. La imagen no instala `torch` ni `timm`, las librerías del modelo.
2. `.dockerignore` excluye expresamente el fichero del modelo, que tampoco está en GitHub.

**Qué ve el usuario entonces.** La app usa un sustituto que mira el **color medio** de la foto. Lo he probado con cinco imágenes lisas, sin ninguna seta:

| Imagen | «Candidato principal» |
|---|---|
| Marrón liso | *Caloboletus calopus* (15 %) |
| Azul cielo | *Caloboletus calopus* (18 %) |
| Verde liso | *Caloboletus calopus* (21 %) |
| Gris liso | *Rubroboletus satanas*, «ALERTA TÓXICA» (21 %) |

Avisa de que es una vista previa y siempre recomienda no consumir. Aun así, da un nombre científico, un porcentaje de «fiabilidad» y consejos de campo a una pared gris. **Quitaría el sustituto y pondría «La identificación por foto no está disponible»**.

**Y el modelo de verdad, ¿está listo?** Tampoco para el público:

| Vision 2.0, 1.640 fotos de examen | Sin filtro | Filtro de la app | Filtro estricto |
|---|---|---|---|
| Acierto en la especie | 85,7 % | 81,7 % | 78,4 % |
| Tóxicas o amargas dadas por comestibles | 16 de 585 | 4 de 585 | 3 de 585 |
| ¿Supera vuestro control de seguridad? | No | No | **No** |

- Vuestro objetivo escrito para la versión 2.0 es **cero**. El informe del filtro estricto dice `safety_gate_passed: false`.
- Solo distingue 10 especies y un grupo «otras». **No conoce por su nombre ninguna *Amanita* mortal.**
- El informe de la 2.0 lleva dentro el nombre «Vision v1.0». Hay que aclarar qué fichero es cuál.

**Quitaría del ejemplo de la página** el «91 %» y «Sin indicios de especies tóxicas en esta toma». Esa segunda frase es justo la que no debe decir nunca una app de setas: se lee como permiso para comer.

**Cómo ponerlo en marcha, cuando esté listo.** En un servicio aparte de Google Cloud Run, que solo se enciende al llegar una foto. Meterlo en la imagen principal haría más lento y más caro todo lo demás.

### 4.10 Privacidad 🟡

| Qué dicen las páginas | | Qué he encontrado |
|---|---|---|
| Tus setales no afectan a otros usuarios | ✅ | **Probado con dos cuentas**: lo que guarda una no cambia nada en la otra |
| «Tu capa personal calibra para ti» | 🔴 | **No hace nada.** El motor busca los hallazgos del usuario «default», no los de quien ha entrado. Guardé un hallazgo y mi nota siguió en 65; con el usuario «default» sube a 74. La cuenta, mientras, dice «Modelo privado activo» |
| «Aprendizaje federado» que mejora el motor | 🔴 | No existe en la app. Hay un estudio simulado con 5 usuarios ficticios |
| «0 bytes GPS compartidos», nunca salen de tu cuenta | 🟡 | No se comparten con usuarios, pero **sí se guardan en vuestro servidor**. Hay que decirlo |
| «Coordenadas cifradas» (Inversores) | 🔴 | La app no las cifra. Puede que el proveedor cifre el disco, que es otra cosa |
| — | 🔴 | Cada foto se guarda marcada «para entrenamiento» y no he encontrado dónde se pide permiso. Tampoco hay página de política de privacidad |

**Al arreglar la capa personal, cuidado con la memoria caché.** Los mapas calculados se guardan para reutilizarlos. Si se activa la calibración sin separar esa memoria por usuario, los setales de una persona aparecerían en el mapa de otra. Hoy no pasa porque la función está apagada sin querer.

### 4.11 Los documentos descargables

- **«Validación histórica a 16 años»:** son 91 citas repartidas en 16 años, comparadas con días al azar. Eso premia saber que es otoño.
- **«Generalización en 8 comarcas» (0,761):** las cifras de Soria, Segovia y Ávila se hicieron con un bosque de fórmula, ya sustituido por el oficial. **Hay que recalcularlas.** En Sierra Oeste son 2 citas y en Gredos, 5.
- **Detector de datos falsos «100 %»:** se probó con datos falsos fabricados por el propio equipo.
- **Confidencialidad:** la página dice que los detalles son secretos y ofrece descargar los informes. Decidid una de las dos.

### 4.12 Orden de cambios en la página

1. Quitar el 94,3 %, los «viajes en balde» y «supera de forma consistente».
2. Quitar «Sin indicios de especies tóxicas» y el 91 %.
3. Quitar «aprendizaje federado» y «nunca se estima».
4. Poner delante lo que sí es sólido: legalidad, bosque oficial, incendios, heladas de valle y lluvia medida.
5. Añadir una frase de límites: «Todavía no hemos comprobado el índice con salidas de campo. Lo haremos en 2027». **Da más confianza que otra cifra.**

## 5. Por qué falla

Los puntos 1 a 3 salen de separar la nota del momento por piezas, con 91 citas. Son pistas, no pruebas.

1. **Convertir a notas pierde señal.** La lluvia acumulada separa años con 0,631 en milímetros y 0,593 tras pasar por su curva. La humedad cae de 0,610 a 0,535. A partir de cierto valor, un año normal y uno excelente reciben la misma nota.
2. **La temperatura del suelo pesa mucho y separa poco los años** (0,534, con el mayor peso). Sirve para saber la época, y eso lo hace mejor un calendario.
3. **La ventana de lluvia puede ser corta.** La suma de 29 días da 0,662 y la de 45, 0,731. Con las citas externas también gana la de 45, por menos.
4. **La época no está en el modelo.** Se deduce de la temperatura y la lluvia. Un octubre cálido y un junio se parecen demasiado.
5. **Multiplicar castiga de más.** Un solo dato flojo hunde la nota, aunque ese dato sea el peor medido.
6. **Mide el nivel, no la rareza.** 60 mm en 29 días es mucho en Ávila y poco en Urbión. El modelo trata igual los dos casos.
7. **El relieve fino no ha demostrado aportar.** Puede que importe, pero con citas de 100 m o más de error no se puede ver.
8. **Todos los pinos cuentan igual.** El resinero y el piñonero puntúan como el silvestre.
9. **Los «no encontré» están contaminados por la gente.** Un sitio muy visitado puede estar vacío porque ya pasaron otros.
10. **Los estudios hacían una pregunta fácil.** Comparar con días al azar del año premia saber que es otoño. Por eso daba 0,79 y ahora da 0,59.

## 6. El modelo que yo haría

**Tres piezas, cada una con un rival que tiene que batir.**

| Pregunta | Con qué se responde | Rival a batir |
|---|---|---|
| **¿Es la época?** | Calendario por especie, desplazado según la altitud y la región | Meses fijos |
| **¿Viene bueno el año?** | Lluvia y humedad comparadas con **lo normal en ese sitio y fecha** | Lluvia acumulada |
| **¿En qué sitio?** | Tipo de árbol; después, y solo si aportan, altitud, suelo y relieve | Solo el árbol |

**Cómo se juntarían.** La época pone la base. El año la sube o la baja. El sitio reparte dentro de la comarca.

**Un ejemplo inventado, para ver la idea.** 20 de octubre, pinar silvestre a 1.500 m:

1. Época: es el centro de la temporada. Base alta.
2. Año: ha llovido el doble de lo normal en 45 días, sin heladas. Sube.
3. Sitio: el árbol adecuado, buena altitud. Se queda arriba.
4. Resultado: **«Muy bueno: mejor que 8 de los últimos 10 años en esta fecha»**.

**Por qué me gusta esa última frase.** Se entiende sin explicar qué es un índice, se puede comprobar y no promete setas. Y los datos ya están: esta rama trae el tiempo de 2016 a 2025 de cada comarca.

**Reglas para no engañarnos:**
- **Pocas variables:** dos o tres por pieza. Con unos cientos de citas, un modelo grande memoriza.
- **Examen cerrado:** se reservan datos antes de empezar y se miran una sola vez.
- **Toda España para época y año.** Esas dos piezas no necesitan el mapa fino, y Madrid sola no tiene citas suficientes.
- **Corregir el esfuerzo:** comparar con citas de **otras** setas en el mismo sitio y fecha. Prueban que alguien estaba mirando.
- **Si una pieza empata, gana la regla simple.** Es más barata, más rápida y más fácil de explicar.

**Qué hacer con el porcentaje.** Mientras no haya salidas con ausencias no se puede convertir en probabilidad. Usaría cinco niveles con nombre y la comparación con otros años. El número puede quedarse en la vista avanzada, llamado «índice».

## 7. Plan por fases

| Fase | Qué se hace | Se acepta si… |
|---|---|---|
| **0. Limpiar** (ya) | Textos de Tecnología, capa personal, Vision | Nada publicado contradice los ficheros |
| **1. Época** | Calendario por especie y altitud con citas de toda España | Gana a los meses fijos en años no usados |
| **2. Año** | Lluvia de 45 días y humedad como diferencia con lo normal | Gana a la lluvia acumulada, con el margen entero por encima de cero |
| **3. Unir** | Época × año, en paralelo al modelo actual y sin enseñarlo | Gana al calendario solo |
| **4. Sitio** | Árbol primero; probar altitud, especie de pino, suelo y orientación, de una en una | Cada una gana a «solo árbol» con citas de buena precisión |
| **5. Campo** | Salidas de otoño de 2027 con ausencias | Los sitios de nota alta dan más setas que otros con el **mismo árbol** |
| **6. Decidir** | Cambiar la fórmula de la app o quedarse con la simple | Fases 3 y 5 superadas |

**Orden.** De la 1 a la 3 se puede avanzar en invierno con datos públicos. La 5 solo puede hacerse en temporada, y si no se prepara antes de septiembre se pierde un año.

**Si la fase 3 falla,** no es el fin del producto. Significa que el valor está en el mapa, los permisos y el tiempo de sierra, y que la predicción debe presentarse como «condiciones», no como hallazgos.

## 8. Qué datos hacen falta

| Dato | Para qué | Cómo |
|---|---|---|
| **Salidas con resultado, también «nada»** | Lo único que puede demostrar que el índice funciona | Protocolo de la rama: pares de sitios con el mismo árbol, uno de nota alta y otro de baja, sin que quien busca sepa cuál es |
| Citas de otras setas | Medir dónde y cuándo se busca | GBIF, gratis |
| Lluvia real de más estaciones | ERA5 suaviza la lluvia de montaña | AEMET y las confederaciones del Duero y del Tajo |
| Especie de pino | Separar el silvestre del resinero | Mapa Forestal: el dato existe, hoy se pierde al simplificar |
| Humedad del suelo medida | Comprobar la pieza que más pesa tras la temperatura | Dos o tres sensores en sitios de confianza |

**¿Cuántas salidas?** Con unas 60 parejas de sitios se vería una diferencia grande (que el sitio bueno gane 7 de cada 10 veces). Para una pequeña harían falta varios cientos. Es orientativo.

**La capa personal, bien hecha, es la mejor fuente a largo plazo.** Pero el botón «no encontré nada» tiene que ser tan fácil como «encontré», y hace falta permiso claro para usarlo.

## 9. Lo que no haría, y qué me haría cambiar de opinión

**No haría:**
- Retocar pesos o umbrales con las citas de estas pruebas: dejarían de servir como examen.
- Añadir satélite o redes neuronales antes de superar a las reglas simples.
- Afinar la malla de 50 a 5 metros. El tiempo viene de mallas de kilómetros y las citas tienen decenas de metros de error.
- Publicar el 0,79 como acierto de predicción.
- Meter la afluencia dentro del porcentaje. Que haya gente no cambia si hay setas; cambia si te conviene ir.

**Me haría cambiar de opinión:**
- Que con el histórico de estaciones el motor supere a la lluvia acumulada.
- Que en las salidas los sitios de nota alta ganen a otros con el mismo arbolado.
- Que el calendario pierda ventaja al corregir el esfuerzo de búsqueda.

**Preguntas para el equipo:**
1. ¿Aceptáis que una pieza se quite si no gana a su regla simple?
2. ¿Quién puede hacer salidas en otoño de 2027, y cuántas?
3. ¿Dónde está el fichero real de Vision 2.0 y con qué fotos se examinó?
4. ¿Se guardó el resultado de los 244 mapas con la previsión convencional (14,0 y 67,0 %)?
