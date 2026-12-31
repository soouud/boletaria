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

**Contra las citas falsas,** el tope por persona limita el daño: con un 20 % de usuarios mintiendo casi no se nota. Prueba y propuesta en [HALLAZGOS_FALSOS.md](HALLAZGOS_FALSOS.md).

## 6. Las tres promesas a quien guarda setales

Los setales son un tesoro para quien los tiene. Esto es lo que se quiere prometer, y qué falta para que sea cierto.

| Promesa | Hoy | Qué falta |
|---|---|---|
| **1. Son privados** | Ningún usuario los ve, y no se envían a Gemini. La consola interna solo enseña especie, fecha y una zona aproximada de 5 km, sin notas ni dueño, y no la ven los inversores | Se guardan **sin cifrar** en Supabase: quien tenga las claves del servidor puede leerlos. No se puede decir «ni nosotros» |
| **2. Ayudan al mapa común sin revelarse** | No se usan para eso | Pedir permiso aparte, y la regla de abajo |
| **3. Tu mapa es mejor que el de quien no tiene** | **Cierto en tus sitios conocidos.** Sin demostrar para descubrir sitios nuevos | Decirlo con esas palabras |

### La regla que protege el secreto

**El mapa común puede aprender reglas, nunca lugares.** Una regla es «con esta lluvia, los hayedos altos van bien». Un lugar es «esta ladera es buena». Si el mapa de todos subiera la nota justo donde hay setales guardados, los estaría señalando, aunque nadie publicara una coordenada.

- Lo aprendido se aplica por especie, semana, árbol y altitud, nunca por celda del mapa.
- Cada grupo necesita al menos 20 personas. Un monte con dos seteros no se usa.
- El permiso es aparte, está apagado al empezar y se puede retirar.

### Lo que se ha medido de la tercera promesa

Se escondió cada cita precisa de una persona y se intentó adivinar su sitio con sus citas anteriores, frente a otros sitios de setas a menos de 25 km. 0,50 es azar.

| | Todas (352 citas, 63 personas) | Solo sitios nuevos, a más de 1 km de los suyos (235 citas, 49 personas) |
|---|---|---|
| Fórmula de la app | 0,51 | 0,52 |
| Más cerca de sus setales | 0,59 | 0,51 |
| Más los sitios parecidos a sus setales | 0,55 | 0,53 |
| **Las dos cosas** | **0,60**, mejora clara | 0,53, no demostrada |
| Lo mismo, con los setales de otra persona de la zona | 0,54 | 0,51 |

- **Tus setales ayudan a tu mapa, y los de otro apenas.** Eso respalda la calibración personal que ya existe.
- **Casi toda la mejora es que la gente vuelve a sus sitios.** Encontrar sitios nuevos parecidos apunta a favor (+0,02), pero puede ser casualidad.
- **Una mejora fácil de probar:** hoy el parecido de sitio caduca a los 12 días. En esta prueba se usó sin caducar, y ayudó.

Cifras en `data/validation/own_spots_study.json`; script `f3_setales_propios.py`.

## 7. Qué decir en la web mientras tanto

La web (`/qa`) daba por hecho el «aprendizaje federado privado» con «privacidad diferencial» y un filtro automático de citas falsas. **Ya está corregida** con esta idea:

> **Tus setales son tuyos.** Ningún otro usuario puede verlos, y no aparecen en ningún mapa que no sea el tuyo.
>
> **Tu mapa conoce tus sitios.** Cada setal que guardas, y cada salida sin suerte, ajusta tu mapa y el de nadie más.
>
> **En preparación: aprendizaje colaborativo.** Si nos das permiso, tus salidas ayudarán a mejorar el mapa de todos. Aprenderá reglas, como qué lluvia favorece a cada bosque, y nunca lugares. Podrás retirarlo cuando quieras.

**No conviene decir** «100 % privados» y usarlos sin avisar: si alguien lo descubre, se pierde la confianza que se quiere vender.

## 8. Límites del estudio

- Los «usuarios» son aficionados que ya publican sus citas, no clientes. 282 de los 448 tienen una sola.
- Las salidas sin hallazgo son simuladas.
- Solo se ajustan ocho números. Un modelo más grande necesitaría muchos más usuarios.
- Se supone que todos responden en todas las rondas. En la práctica, muchos móviles no lo harán.
- Las citas españolas de GBIF son casi todas «no comercial»: este estudio es interno, y nada de lo aprendido está en la app.
- El tratamiento de datos de ubicación con permiso hay que revisarlo con alguien que sepa de protección de datos.

Se repite con `scripts/exploracion_boletaculo/f1_federado_datos.py` y `f2_federado_simulacion.py`. Cifras en `data/validation/federated_study.json`.
