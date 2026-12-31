# Sierra de Ayllón: la parte legal

31 de diciembre de 2026. **Investigación, no cambia la app.** Es el primer paso del [plan de expansión](PLAN_DE_EXPANSION.md): si no se aclara dónde hace falta permiso, se para.

> **Falta algo en las cifras de abajo:** no cuentan el incendio de La Mierla (julio de 2026), que quemó el 16 % del bosque de Cantalojas–Galve. Detalle en [CANTALOJAS_GALVE.md](CANTALOJAS_GALVE.md), donde la comarca ya está montada como prueba.

## 1. Conclusión

- **Se puede seguir.** Las reglas están claras en casi toda la zona y los límites se pueden dibujar con datos abiertos.
- **Conviene partirla en dos y empezar por el este:** Cantalojas, Galve de Sorbe y Condemios, en Guadalajara. Riaza, después.
- **El modelo pasa el examen allí.**
- **Faltan tres respuestas** que tienen que pedir personas. Ninguna impide empezar por el este.

![Mapa de permisos de la Sierra de Ayllón](img/ayllon_permisos.png)

## 2. Por qué partirla en dos

| | **1.ª Cantalojas–Galve** | **2.ª Riaza** |
|---|---|---|
| Superficie | 302 km² | 328 km² |
| Bosque | 18.600 ha | 19.300 ha |
| Con permiso, y sabemos dónde | **55 %** | 42 % |
| Otro monte público, libre hasta 5 kg | 17 % | 16 % |
| Particular en Guadalajara, libre si no hay cartel | 27 % | 5 % |
| Prohibido (Tejera Negra, límite provisional) | – | 15 % |
| Sin aclarar | **1 %** | 22 % |
| Citas de nuestras seis setas | 24 | 18 |
| Comunidades y normas distintas | Una | Dos |

## 3. Qué permiso hace falta

### Cantalojas, Galve y Condemios (Guadalajara)

Los ayuntamientos venden el permiso para sus montes públicos. **Para quien viene de fuera, en las cinco ordenanzas que he podido leer es igual: 5 € al día y 5 kg.**

| Pueblo | Montes públicos con permiso | Ordenanza |
|---|---|---|
| Cantalojas | 13, 14, 15 y 38 | [BOP 26-4-2021](https://boletin.dguadalajara.es/boletin/pdf/BOP260420210079.pdf) |
| Galve de Sorbe | 23 | [BOP 29-12-2020](https://galvedesorbe.es/wp-content/uploads/documentos/ordenanzas/ORDENANZA_MICOLOGICO.pdf) |
| Condemios de Arriba | 21 y 22 | [BOP 19-1-2018](https://boletin.dguadalajara.es/boletin/pdf/BOP190120180014.pdf) |
| Condemios de Abajo | 20 | [BOP 21-3-2018](https://boletin.dguadalajara.es/boletin/pdf/BOP210320180057.pdf), solo la aprobación inicial. Precio sin confirmar |
| Campisábalos | 12, y fincas adheridas | [BOP 5-2-2021](https://boletin.dguadalajara.es/boletin/pdf/BOP050220210024.pdf) |
| Albendiego | 4 | [BOP 12-3-2020](https://boletin.dguadalajara.es/boletin/pdf/BOP120320200050.pdf) |

**Fuera de esos montes** rige la [norma de Castilla-La Mancha](https://docm.jccm.es/docm/descargarArchivo.do?ruta=2016/11/21/pdf/2016_12542.pdf&tipo=rutaDocm): libre hasta 5 kg o 10 litros por persona y día, salvo que el dueño ponga un cartel. De noche, prohibido.

**Tres reglas que la app no sabe manejar todavía:**
1. **Caza:** en Cantalojas y Galve no se puede el día de una batida **ni los cinco anteriores**, a menos de 500 m.
2. **Cada año el alcalde o el pleno puede cerrar** la recogida a los de fuera. Hay que mirarlo cada otoño.
3. **El permiso va por duplicado,** y una copia se deja en el salpicadero del coche.

### Hayedo de Tejera Negra: prohibido

Las webs se contradecían. **La ley lo aclara:** coger setas allí es «una actividad incompatible» ([Ley 5/2011](https://boe.es/buscar/doc.php?id=BOE-A-2011-7753), anejo 2.2.1, punto 6). He comprobado que las leyes de 2021 y 2022 y la sentencia de 2014 no tocan ese punto.

En el resto de la zona más protegida del parque (Pico del Lobo), se puede, pero **solo cortando con navaja**.

### Riaza y alrededores (Segovia)

**El acotado que faltaba, `SG-50002`, ya está localizado.** Son 95 montes y 43.100 ha en el [mapa de Micocyl](https://www.micocyl.es/areas/montes-de-segovia), frente a las 42.656 oficiales. El permiso cuesta 5 € al día, 8 € dos días o 40 € la temporada, con 5 kg al día para *edulis* y níscalo y 3 kg para seta de cardo. Vale también para `SG-50005`.

**Ojo:** 28 de esos montes figuran «en tramitación». En la zona son 18, y el mayor es Los Comunes de Sepúlveda, con 5.100 ha. También La Pedrosa, en Riofrío de Riaza. No sé si allí ya se exige permiso.

## 4. De dónde salen los límites

**Micocyl no deja copiar su mapa** sin permiso, y no se ha copiado. No hace falta: el 99 % de lo que tiene permiso en vigor en la zona (11.466 de 11.618 ha) son montes enteros del catálogo abierto de la Junta. Basta con su número.

En Guadalajara, el Ministerio publica los montes de utilidad pública. **Cuidado al usarlo:** el número bueno está en el campo `monte_ca` (`GU15`), no en `cd_monte`. El monte que en `cd_monte` acaba en 13 es en realidad el 15.

**Tejera Negra** no tiene un límite publicado como mapa. La ley lo describe con ríos y divisorias, y cae dentro del monte Los Cuarteles. Mientras no lo tengamos, se marcaría prohibido el monte entero: 3.900 ha en vez de unas 1.600. Es prudente, pero quita sitio bueno.

## 5. ¿Funciona el modelo allí?

| | Citas | Acierta | Mínimo |
|---|---|---|---|
| **La temporada** | 57 | **0,73** (0,62 a 0,83) ✔ | 0,65 |
| Años buenos y malos | 62 | 0,60 (0,46 a 0,73) | – |

0,50 es azar. Con los boletus ya va la mezcla nueva. En los años no hay citas suficientes para asegurar nada. **Un calendario acierta la temporada igual o algo mejor** (0,77), como en las demás comarcas.

## 6. Un error mío que corrige el plan

El plan decía que el lado de Guadalajara tenía 66 citas de boletus, más que seis de nuestras ocho comarcas. **Estaba inflado:** muchas eran del Hayedo de Montejo y de Somosierra, que ya son nuestros. Contando solo lo nuevo son **39**, y en Riaza, 16 en vez de 50.

Sigue siendo parecido a Urbión y está a unas dos horas de Madrid, así que **mantengo la propuesta**. Pero el Moncayo, con 61 citas de boletus todas nuevas, queda por delante en citas. Pierde en gente cerca y en claridad de normas.

## 7. Qué falta

### Lo que tienen que preguntar personas

1. **Al Parque Natural de la Sierra Norte** (Junta de Castilla-La Mancha): el límite de Tejera Negra en un archivo de mapa. Y si hay algún acotado más.
2. **A Micocyl** (`micocyl@micocyl.es`): si en los montes «en tramitación» ya hace falta permiso, y si podemos usar su lista de montes.
3. **A los ayuntamientos de Cantalojas y Galve:** si la ordenanza sigue igual y dónde se compra. Cantalojas ha vendido permisos en su web. Con Condemios de Abajo, además, el precio.

Los correos estaban aplazados hasta que la app sea oficial. **Para empezar por el este no hacen falta,** salvo una llamada a los ayuntamientos antes de publicar.

### Lo que falta para montarla

| Pieza | Cómo está |
|---|---|
| Árboles | Disponible: mapa del Ministerio |
| Tiempo | Disponible: cuatro estaciones a menos de 35 km (Liceras, El Vado, Fresno de Cantespino y Somosierra) |
| Montes y permisos | Disponible, según la sección 4 |
| Suelo | Resuelto en la prueba con el mapa del Instituto Geológico. **Para publicar hay que pedirles permiso** |
| **Modelo congelado** | Resuelto en la prueba, sin tocarlo. Para publicar hace falta una versión nueva con nueve comarcas |
| Textos | «Ocho comarcas» está escrito en unas veinte frases de la web |

## 8. Qué haría

1. ~~Montar Cantalojas–Galve como prueba, sin publicarla, y mirar si el mapa tiene sentido.~~ [Hecho](CANTALOJAS_GALVE.md).
2. **Enseñárselo a alguien que conozca la zona** antes del verano.
3. **Publicarla en otoño de 2027** si gusta la beta y los ayuntamientos confirman las normas.
4. **Riaza, después,** cuando Micocyl responda.

## 9. Límites

- Las ordenanzas son de 2018 a 2021. No he comprobado que sigan en vigor, ni que no haya otras en pueblos vecinos.
- «Particular, libre si no hay cartel» es lo que dice la norma. En el monte manda el cartel.
- Los porcentajes salen del mapa forestal, con cuadros de 50 m.
- He leído las normas con cuidado, pero no soy abogado. Antes de publicar conviene que las mire uno.

Cifras y números de monte en `data/validation/ayllon_legal_study.json`; código en `research/exploracion_2026_12/ayllon/`.
