# La mezcla de los boletus: cuándo salir

31 de diciembre de 2026. **Cambia la nota de los cuatro boletus.** El níscalo y la seta de cardo no se tocan.

## 1. Qué cambia

La fecha se decide ahora entre dos modelos, a partes iguales:

- **La fórmula de siempre,** que mira sobre todo las últimas cuatro semanas.
- **El [modelo congelado](MODELO_CONGELADO.md),** que mira la época del año y los últimos tres meses. Hasta ahora se calculaba sin enseñarlo.

| | |
|---|---|
| **Qué ladera es mejor** | **No cambia.** Todas las laderas de una comarca se multiplican por el mismo número |
| **Cuánto puede cambiar la nota** | Como mucho, el doble o la mitad. Si los dos modelos opinan igual, nada |
| **Fuera de temporada** | Sigue en un 10 % como mucho |
| **Donde la fórmula da 0** (suelo helado o muy seco) | Sigue en 0 |
| **Qué significa «óptimo»** | Casi lo mismo: hay más o menos los mismos días buenos que antes |
| **Si faltan días de tiempo** | Necesita 90 días guardados. Sin ellos, la app funciona como antes |

**En la ficha** aparece una línea nueva, «Últimos tres meses», con su explicación.

## 2. Cuánto mejora

0,50 es azar. Citas que ningún modelo usó para aprender.

| | Antes | **Mezcla** | Mejora y margen |
|---|---|---|---|
| **Temporada,** citas de 2010–2026 | 0,68 | **0,70** | +0,02 (0,02 a 0,03) ✔ |
| **Temporada,** citas de 1975–2009 | 0,66 | **0,70** | +0,04 (0,03 a 0,05) ✔ |
| **Años,** citas de 2010–2026 | 0,57 | **0,59** | +0,02 (0,01 a 0,02) ✔ |
| **Años,** citas de 1975–2009 | 0,60 | **0,62** | +0,02 (0,01 a 0,03) ✔ |

En las antiguas mejoran los cuatro boletus en las dos preguntas. Solo en el centro de España también mejora, aunque con las citas antiguas la parte de los años (72 citas) no tiene margen suficiente.

**Con las cosechas de *edulis* de Cesefor:**

| | Antes | **Mezcla** |
|---|---|---|
| Qué semanas son mejores (5 otoños) | 0,44 | **0,48** |
| Qué años son mejores (28 años) | 0,51 | **0,53** |

La diferencia de los años puede ser casualidad (de −0,04 a +0,08). Lo importante es que **no empeora**, que era el miedo.

**Es una mejora clara pero pequeña.** En la temporada, la app sigue algo por detrás de un simple calendario con las citas modernas (0,70 frente a 0,75) y casi lo iguala con las antiguas (0,70 frente a 0,71).

## 3. Qué notará quien la use

Nota habitual de *Boletus edulis* en Lozoya, en el mejor sitio permitido:

| | Junio | Julio | Agosto | Septiembre | Octubre | Noviembre |
|---|---|---|---|---|---|---|
| Antes | 56 | 48 | 37 | 65 | 70 | 79 |
| **Ahora** | 41 | 44 | 42 | 72 | 79 | 78 |

**El otoño destaca más y el principio del verano, menos.** En *reticulatus* pasa al revés en junio: sube de 70 a 79, que es su mes.

## 4. Cómo se decidió

1. Las condiciones para aceptarla se escribieron antes de medir: mejorar con citas modernas y antiguas, y no empeorar con las cosechas.
2. **La primera versión las cumplía, pero la descarté.** Lo habitual daba saltos de hasta 24 puntos de un día al siguiente, porque el factor era brusco cuando la fórmula daba casi 0.
3. La segunda es más suave. Su único número se eligió solo con citas modernas. Cumple todo, da menos saltos que la app de antes y acierta algo más con las antiguas.

**Dos avisos sobre la honestidad del examen:**
- La idea de mezclar salió después de ver que el modelo congelado ganaba a la app en las citas antiguas. Para esa parte no es un examen del todo ciego.
- Las cosechas ya se habían usado varias veces. Aquí solo sirven para comprobar que no estropea nada.

**El próximo examen limpio es el otoño de 2027.**

## 5. Una regla que cambia

En diciembre escribimos que, si el modelo congelado suspendía su primer examen, no se enseñaría. Aprobó en semanas y suspendió en años. **Ahora se usa, pero solo a medias y mezclado.** Lo justifican las citas antiguas y que, mezclado, las cosechas no empeoran. Si no os convence, se apaga (siguiente sección).

## 6. Para quien revise

- **Código:** `model/when_blend.py` (la mezcla), `engine.py` (`_when_level`, `_blend_when`, `_past_level`) y `shadow.py` (mismo resultado, unas 25 veces más rápido).
- **Los tres sitios donde se aplica:** el día concreto con tiempo real, lo habitual y las bandas del calendario. Los escenarios simulados no la usan.
- **Apagarla:** quitar `when_blend: true` de cada boleto en `config/species_profiles.yaml`. Se puede hacer seta por seta.
- **Tablas congeladas:** `data/models/boletus_when_blend_v1.json`, con su huella. Si alguien lo cambia, la app vuelve a la fórmula sola.
- **Antes de desplegar:** hacen falta 90 días guardados. La sincronización diaria los baja sola si faltan.
- **Registro:** cada día se guarda el factor en `shadow_predictions` como `boletus-when-blend-v1`, para poder separar otra vez la fórmula en futuros exámenes.
- **El historial del calendario** empieza de nuevo para todas las setas: la versión depende de `species_profiles.yaml`, y las notas antiguas no son comparables.
- **Créditos:** las 128 colecciones de citas de las que aprendió el modelo congelado están ahora en `/aviso-legal`. La licencia CC BY lo pide.

## 7. Límites

- **Con previsión a varios días** acertará menos. No está medido.
- No arregla el «dónde».
- Entre el 12 y el 19 % de las citas modernas son de días en los que la fórmula da 0. Ahí la mezcla no puede ayudar, y es la siguiente mejora posible.
- En *aereus* quedan algunos saltos de un día a otro en noviembre, en Soria, que ya existían.
- El examen usa el tiempo de ERA5; la app usa también estaciones.

Cifras en `data/validation/boletus_when_blend.json`; código del estudio en `research/exploracion_2026_12/citas_antiguas/` (`a10` a `a13`).
