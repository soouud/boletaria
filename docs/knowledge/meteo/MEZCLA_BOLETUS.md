# La mezcla de los boletus: cuándo salir

31 de diciembre de 2026, **segunda versión** (la fórmula también cambia, apartado 2). Cambia la nota de los cuatro boletus. El níscalo y la seta de cardo no se tocan.

## 1. Qué cambia

La fecha se decide ahora entre dos modelos, a partes iguales:

- **La fórmula de siempre,** que mira sobre todo las últimas cuatro semanas.
- **El [modelo congelado](MODELO_CONGELADO.md),** que mira la época del año y los últimos tres meses. Hasta ahora se calculaba sin enseñarlo.

| | |
|---|---|
| **Qué ladera es mejor** | **No cambia.** Todas las laderas de una comarca se multiplican por el mismo número |
| **Cuánto puede cambiar la nota** | Como mucho, el doble o la mitad. Si los dos modelos opinan igual, nada |
| **Fuera de temporada** | Sigue en un 10 % como mucho |
| **Donde la fórmula da 0** (suelo helado, o un mes casi sin lluvia) | Sigue en 0 |
| **Qué significa «óptimo»** | En un sitio medio, casi lo mismo. **En el mejor sitio de la comarca hay más días con 99 o 100** en octubre y noviembre |
| **Si faltan días de tiempo** | Necesita 90 días guardados. Sin ellos, la app funciona como antes |

**En la ficha** aparece una línea nueva, «Últimos tres meses», con su explicación.

## 2. La fórmula: tres cambios

Revisando por qué daba un 0 redondo en días en los que sí había setas, aparecieron dos reglas que no servían:

| Antes | Ahora | Por qué |
|---|---|---|
| **Demasiada lluvia bajaba la nota**, a veces hasta 0 | Más lluvia nunca resta | En *aereus*, cerca de la mitad de los ceros en días de cita eran por suelo «demasiado mojado» |
| **Suelo seco: 0 de golpe** | Baja la nota, sin cortarla | El corte acertaba algo (en *edulis*, 5 % de los días de cita y 8 % de los de otros años), pero era demasiado tajante: con 53 a 79 litros en el mes ya podía dar 0 |
| **Suelo frío: de 26 a 0 puntos** por una centésima de grado | Se apaga poco a poco | El salto descolocaba también la mezcla |

**La sequía sigue contando:** con menos de 10 mm en un mes la nota cae hasta 0, igual que en el níscalo. Los números están en `soft_limits`, en `config/species_profiles.yaml`.

**Días de cita con nota 0:** del 8,0 % al 1,1 % con citas modernas, y del 5,9 % al 2,0 % con las antiguas.

## 3. Cuánto mejora

0,50 es azar. Citas que ningún modelo usó para aprender.

| | Fórmula sola, antes | Mezcla, primera versión | **Mezcla, ahora** | Calendario |
|---|---|---|---|---|
| **Temporada,** citas de 2010–2026 | 0,70 | 0,73 | **0,77** | 0,76 |
| **Temporada,** citas de 1975–2009 | 0,66 | 0,70 | **0,71** | 0,71 |
| **Años,** citas de 2010–2026 | 0,59 | 0,61 | **0,64** | – |
| **Años,** citas de 1975–2009 | 0,60 | 0,62 | **0,63** | – |

- **Por primera vez la app iguala a un calendario en la temporada,** con las dos colecciones de citas.
- **La segunda versión mejora a la primera en la temporada** con margen suficiente: +0,04 (0,02 a 0,05) con las modernas y +0,01 (0,00 a 0,02) con las antiguas.
- **En los años no está demostrado:** +0,03 (−0,01 a 0,06) y +0,01 (−0,03 a 0,04).
- **Por setas,** con las modernas la temporada mejora en las cuatro. Con las antiguas, sobre todo en *aereus* y *reticulatus*; en *edulis* y *pinophilus* se queda igual.

**Con las cosechas de *edulis* de Cesefor:**

| | Fórmula sola, antes | Mezcla, primera versión | **Mezcla, ahora** |
|---|---|---|---|
| Qué semanas son mejores (5 otoños) | 0,44 | 0,47 | **0,51** |
| Qué años son mejores (28 años) | 0,53 | 0,52 | **0,54** |

Son diferencias pequeñas, que pueden ser casualidad. Lo importante es que **no empeora**. (La fila de los años cuenta del 15 de septiembre al 30 de noviembre.)

### Corrección de lo publicado

**La primera versión de este documento tenía un error mío.** El archivo de tiempo público no tiene la humedad del suelo del 11 de septiembre al 7 de diciembre de 2023, y mi código leyó ese hueco como «suelo seco». La fórmula daba 0 a todo un otoño.

- Publiqué que la app sacaba 0,68 y la mezcla 0,70 con citas modernas. Sin esos días eran **0,70 y 0,73**.
- Dije que entre el 12 y el 19 % de las citas modernas caían en días de nota 0. Eran **entre el 5 y el 15 %**.
- **La conclusión no cambia:** la mezcla mejora lo mismo. Las citas antiguas y las cosechas no tenían el hueco.
- **También afecta a** las columnas «antes» del níscalo y la seta de cardo, ya corregidas en [su documento](NISCALO_Y_CARDO.md).

## 4. Qué notará quien la use

Nota habitual de *Boletus edulis* en Lozoya, en el mejor sitio permitido:

| El día 15 | Junio | Julio | Agosto | Septiembre | Octubre | Noviembre |
|---|---|---|---|---|---|---|
| Primera versión | 46 | 48 | 43 | 70 | 71 | 79 |
| **Ahora** | 46 | 43 | 35 | 66 | 69 | 83 |

**Agosto baja y noviembre sube.** Lo habitual cambia poco. Donde más se nota es en días concretos: tras mucha lluvia la nota ya no se hunde, y con el suelo seco de septiembre baja en vez de desaparecer.

## 5. Cómo se decidió

1. Las condiciones para aceptarla se escribieron antes de medir: mejorar con citas modernas y antiguas, y no empeorar con las cosechas.
2. **La primera versión las cumplía, pero la descarté.** Lo habitual daba saltos de hasta 24 puntos de un día al siguiente, porque el factor era brusco cuando la fórmula daba casi 0.
3. La siguiente es más suave. Su único número se eligió solo con citas modernas. Cumple todo, da menos saltos que la app de antes y acierta algo más con las antiguas.
4. **Los cambios de la fórmula** (apartado 2) no ajustan ningún peso. Escribí cuatro variantes antes de medir y probé después cinco combinaciones. Todas mejoran la temporada. Elegí la más prudente de las que empataban arriba. Quitar además la lluvia que se cuenta dos veces en la humedad del suelo no aporta nada medible, así que se queda como está.

**Tres avisos sobre la honestidad del examen:**
- La idea de mezclar salió después de ver que el modelo congelado ganaba a la app en las citas antiguas. Para esa parte no es un examen del todo ciego.
- Las cosechas ya se habían usado varias veces. Aquí solo sirven para comprobar que no estropea nada.
- Las citas modernas no se usaron para aprender, pero sí son de los mismos años con los que aprendió el modelo congelado. Las antiguas son las limpias, y ahí la mejora es menor.

**El próximo examen limpio es el otoño de 2027.**

## 6. Una regla que cambia

En diciembre escribimos que, si el modelo congelado suspendía su primer examen, no se enseñaría. Aprobó en semanas y suspendió en años. **Ahora se usa, pero solo a medias y mezclado.** Lo justifican las citas antiguas y que, mezclado, las cosechas no empeoran. Si no os convence, se apaga (siguiente sección).

## 7. Para quien revise

- **Código:** `model/when_blend.py` (la mezcla), `engine.py` (`_when_level`, `_blend_when`, `_past_level`) y `shadow.py` (mismo resultado, unas 25 veces más rápido).
- **Los tres sitios donde se aplica:** el día concreto con tiempo real, lo habitual y las bandas del calendario. Los escenarios simulados no la usan.
- **Apagarla:** quitar `when_blend: true` de cada boleto en `config/species_profiles.yaml`. Se puede hacer seta por seta.
- **Tablas congeladas:** `data/models/boletus_when_blend_v2.json`, con su huella. Si alguien lo cambia, la app vuelve a la fórmula sola. Si cambia la fórmula, hay que rehacerlas con `scripts/freeze_when_blend.py`.
- **Antes de desplegar:** hacen falta 90 días guardados. La sincronización diaria los baja sola si faltan.
- **Registro:** cada día se guardan en `shadow_predictions` el factor (`boletus-when-blend-v2`) y **la fórmula sola** (`boletus-formula-v2`). Con la primera versión solo se guardaba el factor, y de ahí no se podía recuperar la fórmula: en 18 de 36 casos salía mal por más de un punto. Sin esto, el examen de 2027 no habría podido separar los dos modelos.
- **El historial del calendario** empieza de nuevo para todas las setas: la versión depende de `species_profiles.yaml`, y las notas antiguas no son comparables.
- **Créditos:** las 128 colecciones de citas de las que aprendió el modelo congelado están ahora en `/aviso-legal`. La licencia CC BY lo pide.

## 8. Límites

- **Con previsión a varios días** acertará menos. No está medido.
- No arregla el «dónde».
- En *aereus* quedan algunos saltos de un día a otro en noviembre, en Soria, que ya existían.
- El examen usa el tiempo de ERA5; la app usa también estaciones.

Cifras en `data/validation/boletus_when_blend.json`; código del estudio en `research/exploracion_2026_12/citas_antiguas/` (`a10` a `a16`).
