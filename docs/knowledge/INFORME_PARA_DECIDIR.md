# Boletaria: qué funciona, qué no y cómo lo hemos medido

22 de diciembre de 2026 · Informe para decidir cómo seguir. Es el punto de entrada de la rama `fix/meteo-y-prueba-honesta`.

| Si buscas… | Lee |
|---|---|
| Qué hay que decidir | [Decisiones](#decisiones) |
| Qué ha cambiado en el código, bloque a bloque | [CAMBIOS_PARA_REVISAR.md](meteo/CAMBIOS_PARA_REVISAR.md) |
| Qué hay que hacer antes de desplegar, con las órdenes | [TAREAS_COLABORADOR.md](meteo/TAREAS_COLABORADOR.md) |
| Planes, precios y cuentas | [REVISION_PLAN_ECONOMICO.md](economics/REVISION_PLAN_ECONOMICO.md) |
| La propuesta para ayuntamientos | [DOSIER_AYUNTAMIENTOS.md](institucional/DOSIER_AYUNTAMIENTOS.md) |

## Resumen

**La app distingue bien un buen monte y ordena los años tan bien como la lluvia acumulada. Lo que nadie ha demostrado es que sepa en qué ladera hay setas.** Un modelo nuevo, que calcula en paralelo y no se muestra, acierta mejor la semana.

| Pregunta | Qué funciona mejor hoy | Solidez |
|---|---|---|
| ¿Qué tiempo ha hecho en el monte? | Mezclar 4 o 5 estaciones de AEMET por comarca. **Ya está en la rama** | Alta |
| ¿Es un buen monte? | La fórmula actual de la app | Media |
| ¿Es buena semana? | El modelo nuevo | Media: solo 5 otoños con kilos reales |
| ¿Será un año de muchos kilos? | La lluvia de agosto a octubre y la fórmula de la app, empatadas | Media: 28 años |
| ¿En qué ladera, entre dos buenos bosques? | Nada lo consigue | Sin resolver |
| ¿Qué seta es esta foto? | El Vision actual, pero su modelo base no permite uso comercial | Alta en lo legal |

Hay tres cosas que conviene decidir pronto: qué cifras públicas se retiran, si se acepta el cambio a varias estaciones y si se organizan salidas de campo para el otoño de 2027. Están en [Decisiones](#decisiones).

## Cómo leer las notas

Hay dos escalas, y no se pueden comparar entre sí.

| Prueba | Azar | Perfecto | Qué significa |
|---|---|---|---|
| Con citas de aficionados | 0,50 | 1,00 | De cada 100 parejas «día bueno / otro día», cuántas veces puntúa más alto el bueno (AUC emparejado) |
| Con kilos pesados | 0 | 1 | Si ordena las semanas o los años igual que la cosecha real (correlación de rangos) |

**Un ejemplo.** Alguien registró un *Boletus edulis* en Rascafría un 20 de octubre. Se buscan otros 40 días de ese año en que alguien registró plantas cerca, y el modelo puntúa todos sin saber cuál es el de la seta. Un 0,88 quiere decir que gana 88 de cada 100 comparaciones.

Con las citas se hacen tres preguntas, de fácil a difícil:

1. **Día frente a días con gente en el campo.** Mide si reconoce la temporada.
2. **Día frente a días con buscadores de setas.** Esos días ya son de temporada, así que cuesta más.
3. **Año frente a la misma fecha de otros años.** El calendario no ayuda; solo cuenta el tiempo que hizo.

**Reglas comunes a todas las pruebas:**

- Un modelo nunca se examina con años que ha usado para aprender.
- Las citas del centro de España (40,0–42,6° N; 7,0–1,6° O) no se usan para entrenar.
- El margen de error agrupa por años completos, porque las citas de un mismo otoño comparten el tiempo.
- «Mejora clara» quiere decir que ese margen, al 95 %, queda entero por encima de cero.

Las pruebas se hicieron con Claude en diciembre de 2026.

## El tiempo

**AEMET mejora el tiempo de verdad, también donde no hay estación, y varias estaciones ganan a una.** Se usaron los datos diarios de 849 estaciones, de 2009 a 2026.

### Prueba 1: adivinar una estación escondida

Se crearon 484 «comarcas ficticias» en zonas de montaña de España, con una estación escondida a 4–10 km del centro. Cada método intenta adivinar lo que esa estación midió.

| Error medio | ERA5, sin estaciones | Una estación (antes) | Cinco estaciones (ahora) | Cambio frente a una (margen) |
|---|---|---|---|---|
| Lluvia de 30 días en otoño | 22,6 mm | 19,7 mm | **16,0 mm** | −19 % (−23 a −15) |
| Temperatura media | 1,27 °C | 1,21 °C | **0,99 °C** | −18 % (−20 a −16) |
| Temperatura mínima | 2,09 °C | 1,90 °C | **1,60 °C** | −16 % (−19 a −13) |

El error de temperatura es del dato diario. La lluvia se compara por meses, porque AEMET y ERA5 no cuentan el día igual.

### Qué cambia en cada comarca

Cinco comarcas tomaban la lluvia de un pueblo o una ciudad más secos que la sierra.

| Comarca | Estación única | Lluvia anual con una (mm) | Con la mezcla (mm) | Diferencia |
|---|---|---|---|---|
| Ávila y Gredos | Ávila capital | 425 | 746 | **+76 %** |
| Pinar Grande | Soria | 575 | 759 | +32 % |
| Sierra del Rincón | Buitrago | 526 | 684 | +30 % |
| Segovia | Segovia | 486 | 624 | +28 % |
| Sierra Oeste | Robledo | 472 | 603 | +28 % |
| Urbión | Vinuesa | 1.072 | 1.034 | −4 % |
| Alto Guadarrama | Navacerrada | 1.400 | 1.315 | −6 % |
| Lozoya | Rascafría | 1.011 | 855 | −15 % |

Media de 2016 a 2025. En Robledo faltan muchos días, así que su cifra es menos fiable.

### Prueba 2: la cifra del «−55 % de error»

**Medido sin que la misma estación sea jugador y árbitro, sale un −16 % (entre −24 y −8).** La cifra publicada compara el motor con un mapa hecho con las mismas estaciones que él usa. Aquí se esconde la estación en 59 sitios de más de 900 m y se compara el índice de la app con el que saldría de su medida real: 12,0 puntos de error con ERA5 y 10,0 con las vecinas.

No son la misma medida. La publicada mira los mejores sectores del mapa con previsión a 7 días; esta, el índice medio con tiempo ya pasado.

### Lo que sí se puede decir en público

«Corregimos el tiempo con estaciones de AEMET. En la sierra, el error de la temperatura mínima baja un 24 % y detectamos mejor las heladas, también donde no hay estación.» Sale de 59 estaciones por encima de 900 m, frente a ERA5: de 2,23 a 1,69 °C.

## Cuándo hay setas, según las citas

**El modelo nuevo reconoce mejor que la app el día y el año, y gana también al calendario.** Es un modelo aparte: la app no lo usa ni lo enseña.

![Con citas, el modelo nuevo saca 0,88, 0,76 y 0,69; el calendario, 0,83, 0,73 y 0,53; la app, 0,70, 0,66 y 0,60](../figures/informe_citas_tres_preguntas.png)

*Datos: `shadow_model_v1.json` y `learned_model_study.json`. La app se midió con las mismas citas y otro sorteo de días.*

Frente al calendario, la mejora es clara en las tres. Frente a la app es amplia en las dos de días. En la de años, una prueba anterior con un modelo parecido no llegó a demostrarla: 0,64–0,67 frente a 0,60, con el empate dentro del margen.

### Cómo es el modelo nuevo

- **Datos:** lluvia, temperatura media y mínima de los últimos 90 días. La app ya los guarda.
- **Aprendizaje:** 1.039 citas de licencia libre, 946 de Francia, Italia y Portugal y 93 de España.
- **Método:** mezcla de árboles de decisión, cuatro redes neuronales pequeñas y una regla lineal.
- **Respuesta:** «mejor que X de cada 100 años en esta semana», por comarca y especie. No dice en qué ladera.

### Qué se probó para llegar a él

| Prueba | Resultado |
|---|---|
| Modelo de 6 variables frente a otros de unas 60 | Los de 60 ganan, sobre todo fuera del centro: 0,64 frente a 0,53 en años |
| Quitar un grupo de variables cada vez | Lo que más se nota: lluvia, temperatura del año y sequedad del aire. Cada uno cambia 0,02 como mucho |
| Satélite (verdor a 5 km) y humedad del suelo calculada | No aportan nada medible |
| Simplificar a lluvia y temperatura | No pierde al distinguir años; baja de 0,79 a 0,76 frente a buscadores |
| Añadir otras 9.000 setas de bosque | Sin mejora clara |
| Entrenar solo con citas de licencia libre | Pierde muy poco: 0,65 frente a 0,66 en años, con ERA5 |

### Pocos datos: qué limita y qué no

![Con todas las citas, la red neuronal llega a 0,67, los árboles a 0,63 y el modelo sencillo se queda en 0,53](../figures/informe_mas_citas.png)

*Datos: `boletaculo_exploracion.json`, citas de GBIF de 2010 a 2026.*

Lo aprendido fuera del centro de España funciona en el centro, así que no se ve un sesgo regional grande. Parece limitar más la cantidad de citas que su origen.

### AEMET y las setas

| Distinguir años, 402 citas del centro | Sin estaciones | Con estaciones | ¿Mejora clara? |
|---|---|---|---|
| Fórmula de la app | 0,59 | 0,58 | No |
| Modelo de 60 variables | 0,66 | **0,69** | Sí |

En la prueba con las 91 citas de Madrid y las estaciones de la app, la app da 0,592 sin AEMET y 0,624 con AEMET. Sumar la lluvia de 29 días da 0,680. Ninguna de esas diferencias es clara con tan pocas citas.

## Con kilos reales

**El modelo nuevo ordena mejor las semanas; en los años, la fórmula de la app y la lluvia quedan algo por delante, sin diferencia clara.** Es la prueba más seria, porque Cesefor pesa todas las setas de parcelas valladas cada semana, también cuando no hay ninguna.

Las notas de los modelos se calcularon y se guardaron antes de leer las cosechas, con las reglas ya escritas. Solo se examinó *Boletus edulis*.

| Correlación con la cosecha (0 = azar, 1 = perfecto) | Modelo nuevo | App | Rival fijado de antemano |
|---|---|---|---|
| Semanas de 5 otoños (2019–2022 y 2024) | **0,47** | 0,24 | Calendario: 0,25 |
| Años, de 1995 a 2022 | 0,45 | **0,53** | Lluvia del 15 de agosto al 31 de octubre: **0,53** |

### Semanas, año a año

| Otoño | Modelo nuevo | App | Calendario | Lluvia de 45 días |
|---|---|---|---|---|
| 2019 | 0,27 | 0,20 | 0,03 | 0,38 |
| 2020 | 0,65 | 0,52 | 0,35 | 0,83 |
| 2021 | 0,58 | 0,30 | 0,58 | −0,77 |
| 2022 | 0,12 | 0,46 | −0,39 | 0,49 |
| 2024 | 0,71 | −0,28 | 0,68 | 0,47 |

El modelo nuevo es el único que nunca queda por debajo de cero, aunque en 2022 casi no acierta. La lluvia sola gana tres años y falla del todo en 2021.

### Veredicto según la regla

La regla decía que, si suspendía, no se enseñaba. Aprueba las semanas y suspende los años, así que **sigue sin mostrarse**. Con 28 años, la diferencia entre el modelo y la lluvia va de −0,41 a +0,25: no se puede decir cuál es mejor.

**La fórmula de la app sale mejor parada aquí que con las citas.** Una explicación posible es que el modelo nuevo aprendió de citas, que dicen «hay setas» pero no «hay muchas».

### Versión 2: aprender de las cosechas

Se probó un modelo que combina el nuevo, la fórmula de la app y la lluvia de 75 días. Cada año se predijo sin haber visto sus kilos.

| En años no vistos | Versión 2 | Modelo nuevo | App | Lluvia |
|---|---|---|---|---|
| Años | 0,45 | 0,40 | 0,51 | **0,53** |
| Semanas | 0,52 | **0,57** | 0,44 | – |

**No se aceptó**, porque no gana a la lluvia y pierde en las semanas. Las cifras cambian algo respecto a la prueba anterior porque se promedia otro periodo y las semanas usan ERA5.

Aprende algo real: barajando las cosechas 300 veces sobre la variante fija `v1+app` (0,526 en años), el azar nunca alcanzó su nota en los años. Pero 28 años son pocos. Aunque un modelo fuera de verdad mejor (0,70 frente a 0,53), solo habría un 38 % de posibilidades de demostrarlo; con 120 años sería un 90 %.

### ¿Se pueden usar esas cosechas para entrenar?

**Hay un argumento legal razonable, pero hoy no compensa.** No es asesoramiento legal.

- **A favor:** el [artículo 67 del Real Decreto-ley 24/2021](https://boe.es/buscar/act.php?id=BOE-A-2021-17910) permite analizar datos accesibles de forma legítima sin pedir autorización, y no excluye los fines comerciales.
- **En contra:** no vale si el titular se ha reservado expresamente ese uso. El aviso legal de Micocyl prohíbe usar o transformar sus contenidos sin autorización, «salvo que resulte legalmente permitido». Si eso basta como reserva es discutible.
- **No hay una versión con licencia abierta:** el catálogo de datos abiertos de la Junta no tiene ningún conjunto de producción de setas (consultado el 22-12-2026).
- **Lo que no permite en ningún caso** es publicar sus tablas. Por eso no están aquí ni en el repositorio.
- **Lo que decide:** la versión 2, entrenada con ellas, no mejoró a la lluvia. No merece la pena asumir el riesgo por algo que no aporta.

## El sitio

**La fórmula de la app distingue un buen monte de un sitio cualquiera, y aprender de los datos no la mejora. Elegir entre dos buenos bosques no se consigue.** Se usaron citas con menos de 250 m de error, el Mapa Forestal, el relieve y el clima.

| Centro de España: la cita frente a… | Fórmula de la app\* | Aprendiendo de los datos |
|---|---|---|
| un punto al azar a menos de 25 km (120 citas) | **0,70** | 0,62–0,69 |
| un punto al azar con árboles (80 citas) | **0,68** | 0,52–0,56 |
| un sitio donde se citó otra seta de bosque (116 citas) | 0,53 | 0,56 |

\* Reconstruida con árbol, altitud, cobertura y pendiente. Faltan el pH y la humedad del terreno, porque no hay datos para toda España.

Una de cada cinco citas cae donde el mapa dice que no hay árboles. Ahí la app da casi cero. Puede ser un claro, un borde o el error del GPS, y convendría mirar también el bosque de alrededor.

En otra prueba, con las 91 citas de Madrid y el mapa real de la app, el resultado apunta igual: 0,64 frente a puntos de la comarca y 0,48 frente a otros puntos de bosque. Mirar solo el tipo de árbol da casi lo mismo, 0,65 y 0,48.

**Para mejorar el sitio hacen falta salidas propias**, que anoten también los «no encontré nada».

## Vision

**El modelo actual acierta el 85,7 %, pero sus pesos de base no permiten uso comercial. Hay que cambiarlos o conseguir permiso antes de cobrar.** La licencia BSD de FungiTastic cubre su código; los pesos figuran como CC BY-NC 4.0.

| Modelo | Acierto por foto | Peligrosas dadas por comestibles | Licencia de la base |
|---|---|---|---|
| Vision actual sin puerta (1.640 fotos, 11 grupos) | **85,7 %** | 16 de 585 (2,7 %) | No comercial |
| Vision actual con filtro de producción (`τ=0,15`) | **81,7 %** | 4 de 585 (0,7 %) | No comercial |
| Vision actual en modo estricto (`τ=0,08`) | **78,4 %** | 3 de 585 (0,5 %, 0 tóxicas graves) | No comercial |
| SigLIP 2, libre y sin reentrenar a fondo (7.384 fotos) | 67,8 % | 340 de 3.625 (9,4 %) | Apache 2.0 |
| El mismo, juntando las fotos de cada seta (3.590 setas) | 75,3 % | 109 de 1.716 (6,4 %) | Apache 2.0 |

Los exámenes son distintos, así que la comparación es orientativa. Además, los 16 fallos sin puerta no cuentan los *N. erythropus* dados por comestibles; contándolos, junto con otras setas fuera de lista, serían 23.

- **Más fotos no es lo que falta en general:** el modelo actual pasó de 2.411 a 7.622 fotos únicas de entrenamiento (3.605 a 10.997 totales en el corpus) y el acierto sin puerta apenas cambió, de 85,3 % a 85,7 %.
- **Sí faltan fotos libres de dos especies:** unas 95 setas de *B. aereus* y otras tantas de *R. satanas* en iNaturalist.
- **También afecta a las fotos:** el script de descarga actual acepta imágenes CC BY-NC.

`scripts/train_vision_open.py` está listo para entrenar en un Mac con chip M, con fotos libres y DINOv2 como base. Se probó entero con pocas fotos, pero no en un Mac ni con los pesos de DINOv2.

## Qué cambia en el código

**Todo está en la rama `fix/meteo-y-prueba-honesta` del fork `beleenco/boletaria`. `dev` y `main` no se han tocado, y no hay nada desplegado.** Pasan 309 pruebas automáticas y fallan 7, las mismas que ya fallaban en `dev`.

| Cambio | Efecto para el usuario | Qué falta por comprobar |
|---|---|---|
| 4 o 5 estaciones por comarca | **Cambian los porcentajes**, sobre todo en Gredos | La corrección de la previsión se reajustó por cálculo, no contra previsiones archivadas |
| Modelo nuevo en paralelo | Ninguno: solo guarda su nota junto a la de la app | Open-Meteo en directo. Aquí rechazó las peticiones y se usó un tiempo inventado |
| Plan Gratis nuevo en las páginas | Se verá al desplegar | El código aún no lo cumple, y no existe sistema de cobro |
| Mapa legal, incendios y bosque con fuentes oficiales | Sitios prohibidos que salían como permitidos ya no lo hacen | Las cifras publicadas por comarca hay que recalcularlas |
| Datos de usuario en Supabase | Los setales y permisos sobreviven a un reinicio | Un proyecto real de Supabase |
| Vision en un servicio aparte, con aviso fijo | Si no hay modelo, dice que no está disponible | Los pesos reales y el despliegue |

AEMET en directo sí se probó en las 8 comarcas, sin errores.

Al desplegar hay que rehacer una vez los días guardados, que siguen siendo los de una sola estación:

```bash
PYTHONPATH=src python3 scripts/sync_weather_store.py --force-full --lookback 90
```

## Cifras públicas que habría que cambiar

**Varias cifras de la web comparan el modelo consigo mismo, no con setas encontradas.** Las más urgentes son las de `/ayuda`, que ve cualquiera. `/ayuda/modelo` («Tecnología») solo la ven las cuentas autorizadas.

| Dónde | Qué dice la web | Qué mide en realidad | Propuesta |
|---|---|---|---|
| **Pública**, `/ayuda` | −52 % de falsas alarmas («viajes en balde») y −55 % de grandes floradas perdidas | La previsión a 7 días frente al propio modelo. Nadie comprobó si hubo floradas | Retirarlas |
| **Pública**, `/ayuda` | Más del 90 % de picos fuertes detectados | Lo mismo | «Cuando avisamos con 7 días de condiciones muy buenas, 9 de cada 10 veces se mantienen» |
| **Pública**, `/ayuda` | −30 % de error de temperatura | Se compara con ERA5. Con estaciones reales es un 11 % | Usar la cifra con estaciones |
| ✅ **Pública**, `/qa` | «Aprendizaje federado privado» y filtro de citas falsas | No existían | Corregido: aprendizaje colaborativo «en preparación». [Estudio](ai-ip/APRENDIZAJE_COLABORATIVO.md) |
| Informes PDF | «100 % de datos falsos detectados» | Los datos falsos se fabricaron con cara de falsos. Con mentiras realistas acierta como el azar | Retirarla. [Revisión](ai-ip/HALLAZGOS_FALSOS.md) |
| Autorizados, `/ayuda/modelo` | 94,3 % de grandes floradas detectadas | De 106 días en que el modelo daba más de un 65 %, la previsión a 7 días también lo daba en 100 | Retirarla |
| Autorizados, `/ayuda/modelo` | −55 % de error en los mejores sectores | El motor frente a un mapa hecho con las mismas estaciones que él usa | Retirarla, o usar la frase de la temperatura mínima |
| Autorizados, `/ayuda/modelo` | Supera de forma consistente a los modelos globales | A 1–3 días, los modelos europeos sueltos dan mejor mínima y mejor detección de heladas | «Combinamos los mejores modelos europeos y corregimos las mínimas de los valles» |
| Autorizados, `/ayuda/modelo` | +59 % en detección de heladas | La mejora de un índice a 5–7 días. Detecta el 56 %, frente al 28 % | «Detectamos el doble de heladas de valle que una previsión convencional» |

La última es el resultado meteorológico más sólido: se ajustó con 2025 y se comprobó con 2026.

## Límites de estas pruebas

**Estas son las críticas que más pueden cambiar las conclusiones:**

- **Las citas no son cosechas.** Reflejan dónde y cuándo busca la gente. Que nadie citara un boletus un día no prueba que no los hubiera.
- **El centro de España se ha mirado muchas veces** mientras se comparaban métodos. No es un examen virgen, y sus notas pueden ser algo optimistas.
- **El examen con kilos no fue del todo ciego.** El modelo no había visto esas cosechas, pero quien hizo las pruebas sí había visto la serie anual y algunas semanas.
- **Cinco otoños y 28 años son pocos.** Las diferencias pequeñas pueden ser suerte.
- **Las parcelas son de toda Castilla y León**, y el tiempo usado es de dos comarcas de Soria. Las cifras semanales se leyeron de gráficas.
- **Todo está medido con tiempo ya ocurrido.** Con previsión a 10 días se acertará menos, y no sabemos cuánto.
- **La app se probó en parte reconstruida.** Fuera de las comarcas se usó un terreno neutro, y en la prueba del sitio faltan dos de sus piezas.
- **El modelo nuevo aprendió sobre todo de Francia**, y tiene pocas citas de *aereus* y *pinophilus*.

## Decisiones

**Escribe tu respuesta en la última columna** y súbela a la rama, o contesta como prefieras.

| | Decisión | Propuesta | Tu respuesta |
|---|---|---|---|
| 1 | ¿Aceptamos el cambio a varias estaciones por comarca? Mejora el tiempo y mueve los porcentajes | Sí, y contrastar los factores de previsión con previsiones archivadas | |
| 2 | ¿Retiramos las cifras de la tabla anterior? | Sí, antes de la beta | |
| 3 | ¿Qué porcentaje enseñamos? | «Mejor que 8 de cada 10 años en esta fecha»: se entiende y se puede comprobar | |
| 4 | ¿Dejamos el modelo nuevo en paralelo toda la beta? | Sí, y decidir después del otoño de 2027 | |
| 5 | ¿Quién organiza las salidas de otoño de 2027? Parejas de sitios con el mismo árbol, uno de nota alta y otro de baja, sin que quien busca sepa cuál es | Prepararlas antes de septiembre | |
| 6 | ¿Cómo resolvemos la licencia de Vision? | Pedir permiso a los autores y, a la vez, entrenar otro modelo | |
| 7 | ¿Es correcta la licencia de la litología? El servicio de la Junta de Castilla y León que usa la app declara una licencia no comercial | **Resuelto (31-12-2026):** su texto autoriza también el uso comercial, citándola. Ya se cita como pide | – |
| 8 | ¿Pedimos a los usuarios que aporten sus salidas, con permiso, para comprobar y mejorar el mapa? | Sí, en la beta. El [aprendizaje federado](ai-ip/APRENDIZAJE_COLABORATIVO.md), más adelante | |
| 9 | ¿Sustituimos el detector de hallazgos falsos por algo más simple? Una pregunta de un toque por comarca, un voto por persona y ninguna ubicación obligatoria | Sí, en la beta. [Propuesta](ai-ip/HALLAZGOS_FALSOS.md) y [boceto](../bocetos/PREGUNTA_DEL_LUNES.md) | |
| 10 | ¿Ciframos los setales en el servidor? Protege de una filtración, pero si solo el usuario tiene la clave, perderla es perderlos | Decidirlo antes de abrir al público | |

Hay otras seis decisiones, sobre permisos, cotos y textos, al final de [CAMBIOS_PARA_REVISAR.md](meteo/CAMBIOS_PARA_REVISAR.md#decisiones-que-necesitan-tu-opinión).

### Preguntas para quien conoce el motor

- ¿Por qué la temperatura del suelo pesa 0,34? En nuestras pruebas ayuda poco a distinguir años.
- ¿De dónde sale la bajada de temperatura tras la lluvia, que pesa 0,22? No encontramos un estudio que la respalde.
- ¿Hay salidas de campo o registros propios, también sin hallazgos, que no estén en el repositorio?

## Cómo repetir cada prueba

| Prueba | Script | Resultado | Explicación |
|---|---|---|---|
| Estación escondida y varias estaciones | [a2, a6 y a9](../../scripts/exploracion_boletaculo) | [aemet_vs_era5.json](../../data/validation/aemet_vs_era5.json) | [CINCO_ESTACIONES.md](meteo/CINCO_ESTACIONES.md) |
| AEMET y las setas | [a3, a4 y a5](../../scripts/exploracion_boletaculo) | El mismo fichero | [AEMET_SIRVE.md](meteo/AEMET_SIRVE.md) |
| Las 91 citas de Madrid | [run_honest_validation.py](../../scripts/run_honest_validation.py) | [honest_validation.json](../../data/validation/honest_validation.json) | [HONEST_VALIDATION.md](meteo/HONEST_VALIDATION.md) |
| Métodos, variables y cantidad de datos | [e1 a e4](../../scripts/exploracion_boletaculo) | [boletaculo_exploracion.json](../../data/validation/boletaculo_exploracion.json) | [PROPUESTA_BOLETACULO_2.md](meteo/PROPUESTA_BOLETACULO_2.md) |
| Modelo nuevo | [train_shadow_model.py](../../scripts/train_shadow_model.py) | [shadow_model_v1.json](../../data/validation/shadow_model_v1.json) | [MODELO_CONGELADO.md](meteo/MODELO_CONGELADO.md) |
| Kilos reales y versión 2 | [x1 a x5](../../scripts/exploracion_boletaculo) | [shadow_exam_cesefor.json](../../data/validation/shadow_exam_cesefor.json) y [versión 2](../../data/validation/shadow_v2_leave_one_year_out.json) | El mismo documento |
| El sitio | [e5 a e7](../../scripts/exploracion_boletaculo) | [site_study.json](../../data/validation/site_study.json) | [PROPUESTA_BOLETACULO_2.md](meteo/PROPUESTA_BOLETACULO_2.md), apartado 5 |
| Vision con licencia libre | [study_vision_open_licence.py](../../scripts/study_vision_open_licence.py) | [vision_open_licence_study.json](../../data/validation/vision_open_licence_study.json) | [Entrenar en un Mac](ai-ip/VISION_ENTRENAR_EN_MAC.md) |

Para repasar los cambios de código uno a uno está [CAMBIOS_PARA_REVISAR.md](meteo/CAMBIOS_PARA_REVISAR.md), y para lo pendiente, [TAREAS_COLABORADOR.md](meteo/TAREAS_COLABORADOR.md).
