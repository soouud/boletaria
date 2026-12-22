# Aprendizaje federado: estudio

2026-12-22. **La app no hace todavía aprendizaje entre usuarios.** Lo que existe es la calibración personal: un setal cambia solo el mapa de su dueño.

## 1. Conclusión

**Técnicamente es viable y barato, y la privacidad casi no cuesta acierto. Pero no mejoraría la predicción de época y año.** Su valor está en otra parte: en saber si la app acierta y, quizá, en el sitio.

| Pregunta | Respuesta |
|---|---|
| ¿Funciona? | Sí. Aprende lo mismo que juntando todos los datos en un servidor |
| ¿Cuántos usuarios hacen falta? | Unos 100 para aprender y unos 200 para hacerlo con buena privacidad |
| ¿Cuánto trabajo da al móvil? | Muy poco: 5 envíos de 8 números por temporada |
| ¿Mejora el modelo actual? | **No.** Ni siquiera sin proteger nada |
| ¿Merece la pena? | Sí para recoger «encontré» y «no encontré» con permiso. Lo federado, más adelante |

## 2. Qué es, con un ejemplo

1. La app manda a cada móvil el modelo común.
2. El móvil lo compara con las salidas de su dueño: «el sábado dabas buena nota y no encontré nada».
3. El móvil calcula **ocho números** que dicen hacia dónde habría que corregir. Les pone un tope y les añade ruido.
4. El servidor hace la media de los números de muchos móviles y actualiza el modelo común.

Las salidas no se envían nunca. Con el ruido, tampoco se puede deducir de los números qué hizo una persona. A eso se le llama **privacidad diferencial**, y se mide con épsilon: cuanto más bajo, más protección. 8 es una garantía débil, 3 razonable y 1 fuerte.

## 3. La prueba

**448 observadores reales de GBIF hicieron de usuarios.** Cada cita suya de *Boletus* es una salida con hallazgo, y los días en que otros buscaban setas hacen de salidas sin hallazgo. Se examinó en años que nadie había usado para aprender. 0,50 es azar y 1,00 es perfecto.

### El método funciona

Partiendo de un modelo flojo, solo el calendario, y con 5 rondas:

| Distinguir años, centro de España | Acierto |
|---|---|
| Sin aprender | 0,53 |
| Todos los datos juntos en un servidor | 0,63 |
| Federado, todos los usuarios | 0,66 |
| Federado, 200 usuarios, privacidad 3 | 0,65 |
| Federado, 100 usuarios, privacidad 3 | 0,63 |
| Federado, 100 usuarios, privacidad 1 | 0,59 |

El federado sale algo mejor que juntar los datos porque cada persona cuenta lo mismo. Al juntarlos mandan los más activos: diez observadores suman 423 de las 1.381 citas.

### Pero el modelo congelado ya sabe eso

| Partiendo del modelo congelado | Año | Día, frente a buscadores |
|---|---|---|
| Sin aprender | **0,69** | **0,76** |
| Todos los datos juntos | 0,68 | 0,76 |
| Federado, todos los usuarios, privacidad 3 | 0,69 | 0,76 |

Ocho correcciones sobre un modelo que ya es bueno no añaden nada. En la [propuesta](../meteo/PROPUESTA_BOLETACULO_2.md) se ve lo mismo por otra vía: reentrenarlo entero con el triple de citas subió como mucho 0,02.

## 4. Dónde sí puede aportar

- **Saber si la app acierta.** Las salidas de los usuarios, con sus «nada», son el examen que falta. Hoy no existe en ningún sitio.
- **El sitio.** Es lo que nadie ha resuelto. Las citas públicas no bastaron, pero no traen «no encontré nada» ni la posición exacta. **No está demostrado que vaya a funcionar:** hay que medirlo.
- **Otras especies y provincias,** cuando no haya un modelo bueno del que partir. Es el caso de la primera tabla.

## 5. Cómo lo haría

| Fase | Qué se hace | Cuándo |
|---|---|---|
| **1. Colaborativo** | Botón «no encontré nada» tan fácil como «encontré». Permiso aparte y desactivado por defecto. Sirve primero para **examinar** el modelo | Beta, primavera de 2027 |
| **2. Resúmenes por grupos** | El mapa común usa cuentas por especie, semana y tipo de bosque, y solo si en el grupo hay al menos 20 personas | Otoño de 2027, si la fase 1 enseña algo |
| **3. Federado de verdad** | Lo de este estudio, calculado en el móvil | Con más de 200 personas que aporten, y solo si la fase 2 mejora el acierto |

**¿Por qué no empezar por el federado?**
- **Hoy los setales se guardan en Supabase**, no solo en el móvil. Decir «tus datos nunca salen de tu teléfono» sería falso. Para que el federado tenga sentido, los hallazgos tendrían que quedarse en el móvil o ir cifrados con una clave que el servidor no tenga.
- **Con pocos usuarios la protección es mala o el aprendizaje no sirve.** Con 50 y privacidad 1, el resultado empeora.
- **Complica las comprobaciones:** si nadie ve los datos, cuesta más detectar un error o a alguien que miente.

**Contra las citas falsas,** el tope por persona ya limita el daño: nadie puede empujar más que otro. No se ha probado con atacantes.

## 6. Qué decir en la web mientras tanto

La web (`/qa`) da por hecho el «aprendizaje federado privado» con «privacidad diferencial». Propuesta:

> **En preparación: aprendizaje colaborativo.** Si nos das permiso, tus salidas ayudarán a comprobar y mejorar el mapa de todos, sin mostrar a nadie dónde están tus setales. Podrás retirarlo cuando quieras.

## 7. Límites del estudio

- Los «usuarios» son aficionados que ya publican sus citas, no clientes. 282 de los 448 tienen una sola.
- Las salidas sin hallazgo son simuladas.
- Solo se ajustan ocho números. Un modelo más grande necesitaría muchos más usuarios.
- Se supone que todos responden en todas las rondas. En la práctica, muchos móviles no lo harán.
- Las citas españolas de GBIF son casi todas «no comercial»: este estudio es interno, y nada de lo aprendido está en la app.
- El tratamiento de datos de ubicación con permiso hay que revisarlo con alguien que sepa de protección de datos.

Se repite con `scripts/exploracion_boletaculo/f1_federado_datos.py` y `f2_federado_simulacion.py`. Cifras en `data/validation/federated_study.json`.
