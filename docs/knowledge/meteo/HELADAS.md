# Heladas: la cifra de la web y la corrección que la hace cierta

2026-12-29. Cambia `config/orographic_calibration.json` (de la versión 2.2 a la 2.3) y las cifras de heladas de `/ayuda` y `/ayuda/modelo`.

## 1. Conclusión

- La web decía que se detecta el **56 %** de las noches de helada con 5 a 7 días. Era cierto con una corrección que ya no se usaba. **Con la 2.2 se detectaba el 44 %.**
- He rehecho la corrección de la temperatura mínima. Ahora se detecta el **60 %**, y la web lo dice.
- La lluvia no se toca: ninguna de las correcciones la mejora ni la empeora de forma medible.

## 2. Cómo se ha medido

A 5–7 días la app mezcla dos modelos europeos (75 % y 25 % en la mínima). Los dos tienen archivo público, así que se ha reproducido la misma mezcla: 1.872 noches de octubre a diciembre de 2026, en las 8 comarcas, contra las estaciones de AEMET de cada una. Hubo 444 heladas.

**La réplica es fiel:** con la corrección antigua sale entre un 57 y un 60 %, muy cerca del 56 % que se había publicado.

| | Heladas detectadas | Avisos de helada que aciertan | Error de la mínima |
|---|---|---|---|
| Sin corregir | 34 % | 63 % | 2,23 °C |
| Versión 2.2 | 44 % | 66 % | 2,07 °C |
| **Versión 2.3** | **60 %** | **69 %** | **1,84 °C** |

La 2.3 se examina siempre en días que no ha visto: se aprende con unos bloques de 10 días y se prueba en los otros. La ventaja en heladas sobre la 2.2 es clara (entre 12 y 21 puntos).

**En los primeros días tampoco estropea nada:** con el modelo alemán a 1–3 días, el error baja de 1,73 a 1,55 °C, y las heladas detectadas suben del 34 al 41 %.

## 3. Qué cambia

Grados que se suman a la mínima prevista:

| Comarca | 2.2 | 2.3 |
|---|---|---|
| Lozoya – Morcuera | −0,6 | −2,2 |
| Alto Guadarrama | 0,0 | +1,4 |
| Sierra del Rincón | −0,5 | −1,38 |
| Sierra Oeste | 0,0 | 0,0 (salía +0,49; se deja a cero porque no heló ninguna noche) |
| Pinar Grande | −0,6 | −1,21 |
| Pinares de Urbión | −0,8 | −2,2 |
| Montes de Segovia | −0,5 | −1,5 |
| Gredos | −0,5 | −0,12 |
| Cantalojas – Galve (nueva) | – | −1,18 |
| Pinares de Burgos (nueva) | – | −1,88 |
| Sierra de Cameros (nueva) | – | 0,00 |

Las dos nuevas se calcularon el 31-12-2026 con las mismas noches de otoño (77). En días no vistos, las heladas detectadas pasan del 15 al 42 % en Cantalojas y del 18 al 50 % en Burgos. En Cameros, el 1-1-2027, salió 0,05 con 76 noches: la previsión ya detecta el 76 % de las heladas y se queda en 0. Solo hay un otoño de datos: hay que repasarlas en primavera con las demás.

Salen de los datos de 2025 que ya había y del otoño de 2026.

**Sobre la doble resta.** La 2.2 bajó estos valores para no restar dos veces el frío de los valles. `downscale.py` reparte ese frío con media cero, así que la corrección de la comarca no lo duplica.

## 4. Límites

- **Un 40 % de las heladas sigue sin verse** con 5 a 7 días, y un 31 % de los avisos fallan.
- El margen es ancho: entre el 40 y el 70 %, porque es un solo otoño.
- En Pinar Grande y Gredos apenas cambia respecto a la 2.2. En Alto Guadarrama se avisan menos heladas (del 93 al 83 %) a cambio de menos falsas alarmas.
- En Sierra Oeste no heló ninguna noche del periodo.
- Solo se ha medido otoño. En primavera puede ser distinto.
- Los informes PDF conservan las cifras antiguas.

Código en `research/exploracion_2026_12/heladas/`; cifras en `data/validation/frost_correction_study.json`.
