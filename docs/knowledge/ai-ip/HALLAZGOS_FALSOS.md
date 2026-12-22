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

**Un porcentaje de fiabilidad que decide cuánto pesa el dato, no si se borra.** El hallazgo siempre ajusta el mapa de su dueño.

| Señal | Qué mide | Por qué ayuda |
|---|---|---|
| **Guardado en el sitio** | El móvil estaba a menos de 200 m al marcar | Es la más difícil de falsear sin ir al monte |
| **Recorrido** | Al menos 30 minutos en la zona | Imprescindible para creer un «no encontré nada» |
| **Foto con hora y lugar** | Coinciden con lo marcado, y Vision ve una seta parecida | Prueba independiente. Vision solo suma, porque se equivoca |
| **Historial** | Cuánto coincide con salidas comprobadas de colaboradores de confianza | Se gana con el tiempo |
| **Ráfagas** | Muchos puntos en minutos, o cuentas creadas a la vez | Va contra las cuentas falsas |
| **Imposibles** | En un embalse, sin árboles en 300 m, o en una fecha sin ninguna cita conocida | Solo lo claramente imposible |

**La nota de la app no puede ser una señal.** Como mucho, sirve para mirar un caso con curiosidad.

| Fiabilidad | Mapa de su dueño | Mapa común |
|---|---|---|
| Alta | Cuenta | Peso completo, con tope por persona |
| Media | Cuenta | Medio peso |
| Baja | Cuenta | No cuenta. No se borra ni se acusa a nadie |
| «No encontré nada» sin recorrido | Cuenta | No cuenta |

**De momento son puntos, no una probabilidad.** Para decir «90 % de que es verdad» hay que comprobarlo. Hacen falta unas 200 salidas verificadas, por ejemplo de dos personas de confianza en el mismo sitio. En la beta se pueden recoger.

## 6. Límites

- Son 47 citas: los porcentajes del detector pueden moverse unos 10 puntos. Que ignore «encontré / no encontré» es seguro, porque el código no lo lee.
- Las citas «verdaderas» se dan por buenas. Alguna puede estar mal puesta.
- Los mentirosos de la simulación no se coordinan. Contra cuentas falsas en masa harían falta más defensas, como limitar las cuentas nuevas.
- Un «no encontré nada» falso de alguien que sí ha ido al sitio **no se puede detectar**. Solo se puede limitar su peso.

Scripts `f4_detector_actual.py` y `f5_usuarios_que_mienten.py`; cifras en `data/validation/false_findings_study.json`.
