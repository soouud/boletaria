# ¿Cuánto mejora Boletaria con AEMET?

2026-12-22. Medido con el tiempo diario de **todas** las estaciones de AEMET, 2009–2026: 849 en la península y Baleares, 5,2 millones de registros. **Actualización:** la app ya usa [varias estaciones por comarca](CINCO_ESTACIONES.md); el resto de este informe describe la versión con una.

## 1. Respuesta corta

**El tiempo mejora mucho. La predicción de setas de la app, no se nota. La del modelo nuevo, sí.**

| Pregunta | Sin AEMET | Con AEMET | ¿Mejora clara? |
|---|---|---|---|
| **Tiempo** en un punto de sierra sin estación: error de la temperatura mínima | 2,2 °C | **1,7 °C** | Sí |
| **App actual**, distinguir años con vuestras 91 citas y vuestras 4 estaciones | 0,59 | 0,62 | No: puede ser casualidad |
| **App actual**, distinguir años con 402 citas del centro | 0,59 | 0,58 | No |
| **Modelo nuevo**, distinguir años con las mismas 402 | 0,66 | **0,69** | **Sí** |
| **Modelo nuevo**, acertar el día frente a otros con buscadores | 0,79 | **0,80** | **Sí** |

En las filas de setas, 0,50 es azar y 1,00 es perfecto.

**La lluvia medida contiene información que la fórmula actual no aprovecha.** La suma de lluvia sin más ya mejora con AEMET fuera del centro (0,57 → 0,61 con 45 días). La fórmula la convierte en una nota de 0 a 1 que se satura, y ahí se pierde. **Matiz importante en días de campaña (`Ds`, frente a días con buscadores de setas):** ahí la fórmula actual sí aporta estructura fenológica y térmica clara frente a mirar solo la lluvia acumulada de 29 días (`0,663` vs. `0,516` en el centro y `0,642` vs. `0,536` en el resto de España, entre +0,11 y +0,15 de AUC). El límite de la fórmula actual aparece al ordenar años buenos y malos en la misma fecha (`A`), no al distinguir cuándo el monte está en ventana térmica apta.

## 2. El tiempo: aquí la promesa es cierta

Escondí cada estación e intenté adivinar su tiempo con ERA5 (sin AEMET) o con las cinco estaciones más parecidas de alrededor. Así se mide lo que importa: el monte, donde no hay estación.

| Error medio, centro de España | ERA5 | Estaciones vecinas | Mejora |
|---|---|---|---|
| Lluvia de 30 días en otoño, 159 estaciones | 18,7 mm | **15,1 mm** | −19 % |
| Lo mismo, por encima de 900 m, 59 estaciones | 22,3 mm | **20,4 mm** | −8 % |
| Temperatura media, por encima de 900 m | 1,34 °C | **1,06 °C** | −20 % |
| Temperatura mínima, por encima de 900 m | 2,23 °C | **1,69 °C** | −24 % |
| Heladas detectadas (F1), por encima de 900 m | 0,70 | **0,79** | – |

En la sierra la lluvia mejora poco: cambia mucho de un valle a otro. En temperatura y heladas la ventaja es sólida.

### Una estación por comarca no basta

La app usaba una estación de referencia por comarca. En sitios del centro por encima de 900 m, con la estación más parecida a unos 18 km:

| Estaciones usadas | Error de la lluvia de 30 días | Error de la mínima |
|---|---|---|
| Ninguna (ERA5) | 22,3 mm | 2,23 °C |
| **1** | **26,1 mm, peor que sin AEMET** | 2,11 °C |
| 3 | 20,8 mm | 1,80 °C |
| **5** | **20,4 mm** | **1,69 °C** |

**Matiz:** en un examen posterior con más casos y distancias más cortas, una sola estación queda empatada con ERA5 en el centro de España y le gana en el conjunto. Lo que se mantiene en los dos es que cinco ganan a una. **Usar cinco es la mejora más barata de todo este documento**: los datos ya están y son gratis. Candidatas por comarca, con datos en el último año:

| Comarca | Hoy | Añadir |
|---|---|---|
| Lozoya | Rascafría | Navacerrada, Buitrago, Pedraza, Colmenar Viejo |
| Alto Guadarrama | Navacerrada | Alto del León, Alpedrete, San Rafael, Rascafría |
| Sierra del Rincón | Buitrago | Somosierra, El Vado, Pedraza |
| Sierra Oeste | Robledo | Rozas de Puerto Real, Cebreros, Valdemorillo |
| Pinar Grande | Soria | Ucero, Vinuesa, Palacios de la Sierra |
| Urbión | Vinuesa | Palacios de la Sierra, La Póveda, Valdezcaray |
| Segovia | Segovia | Navacerrada, Rascafría, San Rafael |
| Ávila y Gredos | Ávila ciudad | Puerto del Pico, Cebreros, Rozas de Puerto Real |

La de **Robledo** falla a menudo: entre 223 y 320 días con lluvia al año desde 2019. La de **Ávila** está en la ciudad, a 32 km del centro de la comarca.

## 3. Las afirmaciones de la app

| Qué se dice | Qué sale midiéndolo sin trampa |
|---|---|
| El motor con AEMET reduce el error de los mejores sectores a cerca de la mitad (14,6 → 7,6 puntos; «−55 %» en la página) | **−16 %** en el índice de tiempo (entre −8 y −24). La cifra publicada compara el motor con un mapa hecho con **las mismas estaciones** |
| Detecta muchas más floradas (71 % → 88 % en vuestro estudio) | Días de índice alto: **75 % → 76 %**. Y son días en que el índice sería alto, no floradas vistas |
| Mejora la detección de heladas | **Cierto**, F1 de 0,70 a 0,79 en sitios sin estación |

**No son exactamente la misma medida.** La vuestra es el error en los mejores sectores del mapa y con previsión a 7 días. La mía es el índice medio del tiempo en 59 sitios de montaña, en otoño y con tiempo ya pasado. Lo que las separa sobre todo es que aquí el árbitro no es uno de los jugadores.

> **Texto que pondría:** «Corregimos el tiempo con estaciones de AEMET. En la sierra, el error de la temperatura mínima baja un 24 % y detectamos mejor las heladas, también donde no hay estación.»

Es cierto, es bueno y resiste preguntas. Para publicarlo, la app tiene que usar varias estaciones, como en la prueba.

## 4. El modelo nuevo con AEMET

| Examen | Resto de España (1.381 citas) | Centro (402 citas) |
|---|---|---|
| Día, frente a días con gente | 0,895 → 0,900 | 0,884 → 0,888 |
| Día, frente a días con buscadores de setas | 0,779 → **0,794** | 0,789 → **0,804** |
| Año bueno frente a malo | 0,636 → **0,663** | 0,659 → **0,688** |

En negrita, las mejoras cuyo margen de error queda entero por encima de cero. Dar al modelo ERA5 y AEMET a la vez no mejora a AEMET solo.

**También funciona entrenando solo con citas de licencia libre.** Son casi todas francesas y no tienen AEMET, así que se aprende con ERA5 y se aplica con estaciones españolas. En el centro, el acierto con buscadores pasa de 0,78 a **0,79** (mejora clara) y el del año, de 0,65 a 0,67 (aún puede ser casualidad; en el resto de España sí es clara, de 0,62 a 0,64).

## 5. Qué haría

1. ✅ **Hecho:** [de una estación a cuatro o cinco por comarca](CINCO_ESTACIONES.md).
2. **Congelar el modelo nuevo con AEMET** y ponerlo en paralelo durante la beta.
3. **Cambiar los textos** según el apartado 3.
4. No retocar la fórmula actual para que aproveche mejor la lluvia: el modelo nuevo ya lo hace.

## 6. Límites

- **Es tiempo ya ocurrido.** Los datos diarios de AEMET llegan con unos días de retraso, y las últimas horas vienen por otra vía. En uso real la ventaja será algo menor.
- **La lluvia diaria no la comparo.** AEMET cuenta el día de forma distinta a ERA5 y saldría una ventaja falsa. Por eso uso 30 días.
- **ERA5 no es la previsión de Open-Meteo** que usa la app para los últimos días. Es la referencia sin estaciones disponible desde 2010.
- El examen siguen siendo citas de aficionados, y el centro de España ya lo he mirado muchas veces.

Se repite con `scripts/exploracion_boletaculo/a1_…` a `a8_…` y `scripts/run_honest_validation.py`. Cifras en `data/validation/aemet_vs_era5.json`.
