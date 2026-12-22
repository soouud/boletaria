# Hallazgos falsos: el detector y qué hacer con quien miente

2026-12-22. Revisión de `src/boletus_madrid/model/integrity.py`, el clasificador que da un «porcentaje de dato falso». **La app no ha cambiado:** solo los textos de `/qa`.

## 1. Conclusión

**La idea de dar un porcentaje y decidir según él es buena. El detector actual no sirve para eso:** no distingue un setal movido de sitio ni un «no encontré nada» falso.

**Lo que sí protege el mapa común es limitar cuánto pesa cada persona.** Con un tope por persona, aguanta hasta un 20–30 % de mentirosos.

## 2. Cómo funciona hoy

Suma siete señales con pesos puestos a mano y da un porcentaje: menos de 15 %, confiable; de 15 a 45 %, revisión; más de 45 %, cuarentena. Solo lo usa la consola interna `/dev`. No filtra nada en la app, porque los hallazgos de los usuarios todavía no se usan para el mapa común.

## 3. Qué falla

Se pasaron por el detector real 47 citas de aficionados dentro de las comarcas, con menos de 250 m de error, y dos mentiras fabricadas a partir de ellas.

| | Confiable | Revisión | Cuarentena | ¿Las distingue? (0,50 = azar) |
|---|---|---|---|---|
| Citas verdaderas | 45 % | 36 % | **19 %** | |
| Las mismas, movidas de 1 a 5 km | 32 % | 47 % | 21 % | 0,55 |
| Las mismas, diciendo «no encontré nada» | 45 % | 36 % | 19 % | **0,50** |

1. **No mira si dices «encontré» o «no encontré».** Da el mismo porcentaje a las dos cosas.
2. **Echa a 1 de cada 5 citas verdaderas.**
3. **Usa la nota de la propia app como prueba de verdad.** Si alguien encuentra setas donde la app dice que no hay, lo toma por mentiroso. Son justo los datos de los que el modelo más aprendería: así solo se escucharía a quien le da la razón.
4. **Usa un tiempo inventado.** Mira el escenario de «otoño ideal» y no el tiempo de aquel día: para el mismo punto da un 85,6 % tanto el 15 de octubre de 2014 como el de 2017, y un 85,4 % el 20 de enero.
5. **Tres de las siete señales no se miden.** La confianza del usuario es siempre 0,65, la foto no se comprueba y los datos de la imagen se suponen según haya o no una nota escrita.

### Por qué los informes dicen «100 % detectado»

Los 300 datos falsos de aquel estudio se fabricaron ya con cara de falsos: confianza de 0,10 a 0,45, frente a 0,65–0,96 en los verdaderos. El detector solo tuvo que leer la etiqueta. **Esa cifra hay que retirarla de los informes.**

## 4. Qué daño puede hacer quien miente

| Mentira | A su mapa | Al mapa de todos |
|---|---|---|
| «No encontré nada», para guardar el secreto | **Lo empeora:** esa zona le baja la nota | Un voto entre muchos |
| Setal en otro sitio | Su mapa le manda a un lugar equivocado | Cambia una regla un poco. **No atrae a nadie**, porque los setales no se muestran |
| Muchas cuentas falsas | Nada | El riesgo de verdad |

**La calibración personal ya castiga la mentira:** quien miente estropea su propio mapa. Es la mejor defensa, y conviene contarlo así.

### La prueba: ¿cuántos mentirosos aguanta el mapa común?

Simulación con observadores reales, en la que una parte cambia todos sus «encontré» por «no encontré». Acierto frente a días con buscadores de setas; 0,50 es azar.

| Mentirosos | Sin protección | **Con tope por persona** | Tope y descartar a quien discrepa |
|---|---|---|---|
| 0 % | 0,73 | **0,74** | 0,69 |
| 10 % | 0,71 | **0,73** | 0,67 |
| 20 % | 0,60 | **0,73** | 0,64 |
| 30 % | 0,49 | **0,70** | 0,60 |
| 40 % | 0,39 | **0,63** | 0,51 |

- **Sin tope, un 20 % de mentirosos ya hace mucho daño.** Con tope, casi no se nota.
- **Echar a quien no está de acuerdo con la mayoría empeora las cosas,** incluso sin mentirosos: se pierde a gente que tiene razón.

## 5. Qué propongo

**No pedir recorridos ni ubicación continua.** Casi nadie grabaría su paseo como en una app de deporte, y menos un público mayor. Tampoco hace falta: la prueba del apartado 4 aguantó un 20–30 % de mentirosos solo con el tope por persona, sin ninguna ubicación.

### Una pregunta de un toque

El lunes, en temporada ([boceto](../../bocetos/PREGUNTA_DEL_LUNES.md)):

> **¿Saliste a por boletus la semana pasada?** · Encontré · No encontré nada · No salí
>
> ¿Por qué zona? · Lozoya · Pinar Grande · Otra

- **Basta con la comarca y el día.** El modelo de época trabaja por comarca, así que no necesita saber en qué ladera. El setero no revela nada que le importe, y tiene menos motivos para mentir.
- **Se pregunta igual a todos.** Si solo apunta quien encuentra, el mapa creería que siempre hay setas.
- **Se da algo a cambio:** «La semana pasada encontraron 6 de cada 10 en Lozoya», solo si contestan al menos 20 personas.

### Los setales, aparte

Marcar un setal sirve para **su mapa**. Se puede hacer desde casa, tocando el mapa, o en el monte con «guardar aquí», que usa la ubicación una sola vez. Las dos formas valen igual para su dueño.

### Cuánto pesa cada respuesta en el mapa común

| Regla | Qué evita |
|---|---|
| **Una persona, un voto por comarca y semana** | Que alguien influya por insistir |
| **Mínimo de 20 personas por grupo** | Que se adivine quién dijo qué |
| **Las cuentas nuevas esperan unas semanas** | Las cuentas falsas en masa |
| **Ráfagas de respuestas iguales, a revisión** | Lo mismo |

**No se penaliza a quien no comparte ubicación.** Hacerlo dejaría fuera justo a los seteros con más experiencia.

### La nota de fiabilidad, solo si hace falta

El porcentaje por hallazgo queda para más adelante, si en la beta se ve que las respuestas no cuadran con las de unas pocas personas de confianza. En ese caso:

- Decide **cuánto pesa** el dato, no si se borra.
- **No usa la nota de la app** como prueba de verdad.
- «Guardar aquí» o una foto **pueden sumar; no tenerlos nunca resta.**
- Son puntos, no una probabilidad, hasta comprobarlos con unas 200 salidas verificadas.

## 6. Límites

- Son 47 citas: los porcentajes del detector pueden moverse unos 10 puntos. Que ignore «encontré / no encontré» es seguro, porque el código no lo lee.
- Las citas «verdaderas» se dan por buenas. Alguna puede estar mal puesta.
- Los mentirosos de la simulación no se coordinan. Contra cuentas falsas en masa harían falta más defensas, como limitar las cuentas nuevas.
- Un «no encontré nada» falso **no se puede detectar**. Solo se puede limitar su peso.
- **No sabemos cuánta gente contestará** a la pregunta. Es lo primero que hay que medir en la beta.

Scripts `f4_detector_actual.py` y `f5_usuarios_que_mienten.py`; cifras en `data/validation/false_findings_study.json`.
