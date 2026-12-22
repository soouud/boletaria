# Cambios de la rama `fix/meteo-y-prueba-honesta`, para revisar

**Empieza por el [informe para decidir](../INFORME_PARA_DECIDIR.md):** resume qué funciona, qué no y qué hay que decidir.

Actualizado el 2026-12-22. Este documento explica **qué ha cambiado, por qué y cómo comprobarlo**. Lo que queda por hacer, con las órdenes, está en [`TAREAS_COLABORADOR.md`](TAREAS_COLABORADOR.md).

Parte de `dev` (`6099e3e`). No se ha tocado `dev` ni `main`, y no hay pull request.

## Si solo tienes 15 minutos

1. **Mira si tu base meteorológica tiene datos inventados, antes de desplegar** (bloque 6).
2. **Prueba en la app** el Hayedo de Montejo (41.1186, -3.5026): tiene que salir prohibido. Antes salía como coto permitido.
3. **Pregunta al chat** «¿Puedo ir a la Morcuera el sábado?» y después «¿y el domingo?».
4. **Antes de desplegar, ejecuta `002_app_storage.sql` en Supabase** (bloque 10). Sin él, nadie podrá entrar en su cuenta.
5. **Lee las decisiones que necesitan tu opinión**, al final.

## Resumen por bloques

| # | Bloque | Commits | Gravedad de lo que corrige |
|---|---|---|---|
| 1 | Meteorología | `fb44e68` `507b334` | Alta: las temperaturas guardadas se desviaban en cada lectura |
| 2 | Validación del modelo | `507b334` `f0a6d26` `d6233d2` | Media: el acierto publicado no se comparaba con un calendario |
| 3 | Mapa legal | `d6233d2` `68a3f25` `500cc25` `e9711d3` | **Muy alta:** sitios prohibidos salían como permitidos |
| 4 | Incendios, árbol y suelo | `a2ab909` `53dc02c` `efd0578` | Alta: recomendaba bosque quemado o inventado |
| 5 | Recolector+ (chat) | `8b84297` `4fa51f7` `b86ead2` `5d6eabc` `dc8c8fa` | **Muy alta:** animaba a ir a un monte cerrado |
| 6 | Pruebas que ensuciaban la base real | `b86ead2` | Alta: tiempo inventado guardado como observado |
| 7 | Afluencia de gente | `f7e9098` | Media: la cifra del PDF era una fórmula sin datos detrás |
| 8 | Tiempo habitual de una fecha | `f44f419` | Alta: daba un 99,9 % todos los días de octubre |
| 9 | Documentos: tesis, plan económico y dosier | `79906db` | Sin código |
| 10 | Datos de usuario en Supabase | `8089893` | **Muy alta:** setales, permisos, fotos y plan se perdían al reiniciar |
| 11 | Calibración personal | `166eff5` | Alta: se vendía y no hacía nada |
| 12 | Vision en producción | `11a1231` `16cab7a` | **Muy alta:** inventaba la especie según el color de la foto |
| 13 | Páginas de Planes e Inversores | `df59e0e` | Media: precios distintos en cada pantalla |
| 14 | Estudios: modelo nuevo y Vision libre | `7fd075f` `2e59afc` | No cambian la app |
| 15 | Plan Gratis nuevo | `2e59afc` | Media: el código aún no cumple lo que dice la página |
| 16 | Prueba con AEMET | `fae8830` | No cambia la app |
| 17 | Varias estaciones por comarca | `cff7c20` | **Alta: cambia los porcentajes.** Gredos usaba la lluvia de Ávila capital |
| 18 | Modelo nuevo en paralelo, su examen y la versión 2 | `86a19c2` `694140f` `0c630cb` | No se muestra al usuario |

## 1. Meteorología

**Qué pasaba**
- Cada relectura de los días guardados volvía a sumar la corrección por altitud: hasta +3,2 °C por lectura en Gredos.
- Días de AEMET a medias contaban como completos.
- La lluvia de la estación no corregía la humedad del suelo, y el viento mezclaba medias con máximas.
- Los códigos INE de Buitrago y Robledo estaban mal.

**Qué cambia:** `weather/aemet.py`, `weather/open_meteo.py`, `weather/store.py`. Un día es «observado» con al menos 22 horas, y las series se pasan a la misma cota antes de unirlas.

**Cómo revisarlo:** `tests/test_weather_fusion.py`. `fb44e68` es una copia de tu propio arreglo de Sierra Oeste.

## 2. Validación del modelo

No cambia el modelo. Son dos pruebas nuevas (`run_honest_validation.py`, `run_external_validation.py`) y dos documentos.

- El modelo **sí distingue años buenos de malos**, también con 223 citas que no había visto.
- Todavía **empata con sumar la lluvia de un mes** y **pierde contra un calendario por especie**.
- Detalle en [`HONEST_VALIDATION.md`](HONEST_VALIDATION.md) y opinión en [`TESIS_MODELO.md`](TESIS_MODELO.md).

## 3. Mapa legal

**Qué pasaba**
- El Hayedo de Montejo y 5.945 ha del Valle de Iruelas salían como permitidos.
- 4.595 ha de cotos oficiales de Lozoya salían como prohibidas.

**Qué cambia**
- Cada comarca tiene un `legal.npz` hecho solo con límites oficiales, que **siempre manda** sobre `layers.npz`.
- `config/legal_refs.json` dice quién emite el permiso de cada monte. Antes se decidía por latitud.
- El Uso Restringido B del Parque Nacional solo se permite del 22 de septiembre al 21 de diciembre.
- «Zona libre» pasa a «Sin coto conocido», porque puede ser finca privada.
- La capa legal se ve coloreada, no solo con bordes.

**Cómo revisarlo:** `scripts/audit_legal_zones.py` termina con error si queda algo prohibido marcado como permitido. Hoy da 0 ha en las 8 comarcas. Pruebas: `tests/test_legal_zones.py`.

## 4. Incendios, árbol y suelo

- **Incendios** (`fire.npz`): en 2025 y 2026 ardió el 55 % de Gredos – El Tiemblo y el 33 % de Sierra Oeste. Ahí el potencial es 0 y la app lo explica. Coincide en un 94 % con el mapa de la Junta.
- **Árbol y suelo** (`forest.npz`): en Soria, Segovia y Ávila buena parte del bosque y todo el suelo salían de una fórmula por altitud. Ahora vienen de mapas oficiales. **26 de los 80 sitios que recomendábamos allí dejan de valer.**
- Las cifras publicadas de esas comarcas y de Sierra Oeste hay que recalcularlas.

**Cómo revisarlo:** `tests/test_fire_layers.py`, `tests/test_forest_layers.py`, `data/validation/fire_layers.json` y `forest_layers.json`.

## 5. Recolector+ (chat)

**Qué pasaba**
- «¿Puedo ir a Valle de Iruelas?» contestaba «Óptimo para salir».
- Preguntaras por el sitio que preguntaras, daba el parte de toda la comarca.
- Los permisos de demostración de cada cuenta nueva contaban como válidos.
- «El mejor sitio en todas las comarcas» solo miraba Lozoya.

**Qué cambia**

| Archivo | Qué hace |
|---|---|
| `recolector/places.py` | Reconoce unos 5.900 lugares oficiales y lee en el mapa si allí se puede, con qué permiso y cuánto ardió |
| `recolector/dates.py` | Entiende las fechas escritas. Mandan sobre la del mapa; a más de 10 días usa el tiempo habitual y lo dice |
| `recolector/memory.py` | Recuerda lugar, día y tipo de pregunta |
| `recolector/service.py` | Pone el permiso por delante del tiempo |
| `recolector/context_builder.py` | Avisos de sitios cerrados (`PLACE_ALERTS`) y permisos de demostración |

**Cómo funciona la memoria:** el servidor no guarda nada. Cada respuesta de `/api/recolector/chat` trae un campo `memory`, la app lo guarda con el mensaje y lo devuelve en la pregunta siguiente. Caduca a las 6 horas. Como llega del cliente, el servidor no se fía: vuelve a buscar los lugares en el índice oficial. **Quien use la API y no lo envíe sigue funcionando igual, sin memoria.**

**Gemini:** no redacta la parte del permiso; va siempre antes y sin cambios. En sitios prohibidos o fuera del mapa ni se le llama. **Solo se ha probado simulado**, sin clave real.

**Cómo revisarlo:** `tests/test_recolector_places.py`, `test_recolector_dates.py` y `test_recolector_memory.py`. A mano, en una misma conversación:

1. «¿Puedo ir a la Morcuera el sábado?»
2. «¿y el domingo?» → sigue en La Morcuera.
3. «¿cuánto cuesta el permiso?» → la guía de Rascafría.
4. «¿y a Casillas?» → cambia de sitio y conserva el domingo.
5. «+ Nueva conversación» y «¿y el domingo?» → ya no recuerda el lugar.

## 6. Pruebas que ensuciaban la base real

`test_forecast_consistency.py` guardaba 28 días inventados de Lozoya en `data/weather_history.db`, marcados como observados. Con eso, el chat llegó a dar un 98 % para un sábado de diciembre que era un 0 %.

Compruébalo **antes de desplegar**, porque la app borra esas filas al arrancar:

```bash
sqlite3 data/weather_history.db "select count(*) from daily_weather where source like '%mock%'"
```

Ahora las pruebas usan una base temporal (`tests/conftest.py`).

## 7. Afluencia de gente

- La ficha, el chat y el informe PDF dicen si cabe esperar **poca, media o mucha gente**, como estimación y **sin tocar el porcentaje**.
- Se basa en la distancia real a la carretera y en 1.241 visitas de personas que registran setas. Sustituye una fórmula con 10 aparcamientos escritos a mano.
- El chat responde a «¿habrá mucha gente el sábado?». No sabe si hay sitio para aparcar, y lo dice.
- Fuentes, límites y borradores para pedir datos: [`AFLUENCIA.md`](AFLUENCIA.md).

**Cómo revisarlo:** `tests/test_crowding.py`. A mano, el puerto de la Morcuera (40.8300, -3.8385): alta el sábado 17 de octubre y media el martes 20.

## 8. Tiempo habitual de una fecha

Afecta a las fechas sin previsión: a más de 10 días, o con «Lo habitual» elegido en el mapa. **No cambia nada cuando hay previsión real.**

**Qué pasaba**
- Se promediaba el tiempo de 10 años y ese otoño medio se pasaba por el modelo. Un promedio no tiene sequías ni heladas: salía un 99,9 % todos los días de octubre.
- Sin el archivo de 10 años, se usaba una media fija por mes. El potencial medio de Lozoya saltaba del 36 % al 80 % el 1 de octubre.
- El archivo guardaba el viento **máximo** del día, cuando el modelo espera la media.

**Qué cambia**
- Cada año de 2016 a 2025 se pasa por el modelo y se promedian los resultados, mezclando las semanas cercanas a la fecha. El mayor cambio medio de un día a otro es ahora de 1,5 puntos.
- La ficha y el chat dicen en cuántos de los últimos 10 años hubo condiciones óptimas (55 % o más) por esas fechas.
- El histórico va en el repositorio (`data/climate/`, ERA5 de Copernicus, licencia CC BY 4.0) y manda sobre el que haya en `weather_cache`. **Si vuestro servidor usaba el fusionado con AEMET, deja de usarlo**: decidid si preferís regenerar `data/climate/` con esas estaciones.
- La etiqueta ya no dice «AEMET» cuando los datos son de ERA5.

**Lo que no cambia:** el modelo no acierta más la época. Con 223 citas que no había visto, la forma nueva y la antigua empatan (0,728 frente a 0,723). Lo que mejora es que el porcentaje significa algo. No se ha tocado ningún umbral del modelo.

**Cómo revisarlo:** `tests/test_typical_weather.py` y `scripts/run_typical_season_study.py`.

## 9. Documentos nuevos, sin cambios de código

- [`TESIS_MODELO.md`](TESIS_MODELO.md): ampliada. Revisa la página de Tecnología frase por frase y propone un plan por fases para el modelo.
- [`REVISION_PLAN_ECONOMICO.md`](../economics/REVISION_PLAN_ECONOMICO.md): precios, costes, competencia y planes.
- [`DOSIER_AYUNTAMIENTOS`](../institucional/): borrador en PDF y Word. **No enviarlo todavía**: faltan los datos de contacto y promete cosas por construir.


## 10. Datos de usuario en Supabase

**Qué pasaba:** todo lo que guardaba un usuario, menos su acceso, iba al disco del contenedor. Cloud Run lo borra al apagar la instancia. Las tablas de Supabase existían, pero el código no las usaba.

**Qué cambia**
- Con `BOLETARIA_STORAGE_BACKEND=supabase`, que ya estaba en el despliegue, todo va a Supabase. En desarrollo no cambia nada.
- **Una caída de Supabase da error, nunca una cuenta vacía.** Si no, el siguiente guardado borraría la cuenta buena.
- **Dos instancias no se pisan los cambios:** cada cuenta lleva un número de versión, y quien llega tarde repite su cambio sobre lo último.
- El plan contratado está en una tabla a la que solo entra el servidor.
- El cupo de consultas y el tope de Gemini cuentan para todas las instancias juntas.
- Borrar la cuenta borra también fotos, justificantes e informes.
- Los avisos diarios leen de Supabase.

**Decisión de diseño:** la cuenta se guarda entera en `app_documents`, no repartida en las tablas `permits`, `custom_zones`, `vision_images`, `recolector_usage` y `profiles`. Esas tablas no encajan con lo que guarda la app (faltan colectas, informes y varios campos) y se quedan sin usar.

**Cómo revisarlo:** `tests/test_supabase_storage.py`. Cada prueba abre la app con un disco nuevo, como hace Cloud Run. Las he pasado también contra Postgres 16 y PostgREST 12 reales. **No probado contra un proyecto de Supabase de verdad**: para eso está `scripts/check_supabase.py`.

## 11. Calibración personal

**Qué pasaba:** el motor buscaba los hallazgos del usuario «default», no los de quien había entrado. La cuenta decía «Modelo privado activo» y el mapa no cambiaba.

**Qué cambia**
- El mapa, la ficha, el resumen, la previsión y las zonas que mejoran usan los hallazgos de cada usuario. En el puerto de la Morcuera, un hallazgo sube la nota de su dueño de 65 a 74, y la de los demás sigue en 65.
- Guardar un hallazgo ya no vacía la caché de todos los usuarios.
- Un hallazgo antiguo no devuelve potencial a un bosque quemado.

**Qué no usa tus setales, a propósito**
- **El calendario:** guarda sus porcentajes para todos los usuarios.
- **Recolector+:** envía sus mejores puntos a Gemini, y uno podría ser un setal privado. Por eso el chat y la ficha pueden dar notas distintas en el mismo sitio.
- **El informe PDF y los avisos diarios.**
- **Quien no tiene cuenta, en producción:** todos los visitantes comparten usuario.

**Cómo se evita mezclar usuarios**
- La caché se identifica por el contenido de los hallazgos, no por el usuario. Un mapa personal solo puede reutilizarse con exactamente los mismos hallazgos.
- Una tesela solo es personal si su dirección lleva `pm=`. Esa etiqueta no contiene coordenadas, y con la de otra persona se recibe el mapa común. Así, dos cuentas en un mismo navegador no se ven los mapas.

**Regla para el futuro:** toda petición empieza con el mapa común. Una pantalla nueva solo es personal si llama a `_use_own_findings`.

**Cómo revisarlo:** `tests/test_personal_layer.py`. Probado también en un navegador con dos cuentas. **No probado en un teléfono.**

## 12. Vision en producción

**Decisión:** Vision sale con un aviso en cada predicción.

**Qué cambia**
- El modelo corre en un servicio propio (`Dockerfile.vision`, `vision/server.py`). La app lo llama con una clave compartida.
- **El aviso aparece siempre, encima del resultado**, en la web y en el móvil. Antes solo salía si había peligro. Dice que no se decida con la foto y que Vision no reconoce las *Amanitas* mortales.
- Si ninguna especie llega al 55 %, el título lo dice.
- Desaparece el sustituto por color. Sin modelo, la app responde que no está disponible, no cuenta el intento y no guarda la foto.
- La 2.0 ya no aparece como «Vista previa piloto».

**Medido** con la arquitectura real y pesos al azar: unos 0,4 segundos por foto con 2 procesadores y 1,6 GB de memoria. El plan suponía 5 segundos.

**No probado:** los pesos reales, la construcción de la imagen y el despliegue.

**Cómo revisarlo:** `tests/test_vision_service.py`.

## 13. Páginas de Planes e Inversores

- **Planes:** Gratis, Pro a 44,90 €, pase de 90 días a 24,90 €, Guía en pruebas y Fundadores a 29 €. **Los precios pasan a ser públicos** en cuanto se despliegue la rama.
- **Pro+ y la cuota mensual** desaparecen. Las cuentas de la beta que tengan Pro+ siguen funcionando.
- **Inversores:** reescrita como proyecto individual, con las cuentas reales y un apartado de lo que falta demostrar. Fuera la ronda de 298.000 €, las 145 entidades y el «aprendizaje federado».
- **Preguntas frecuentes, Mi cuenta y la app móvil** decían otros precios. Ahora coinciden, y `tests/test_plans_pages.py` lo vigila.
- El PDF del plan de negocio ya no se enlaza: está anticuado.

## 14. Estudios previos (no cambian la app)

- [Propuesta para Boletáculo](PROPUESTA_BOLETACULO_2.md): un modelo que aprende con 60 variables supera al actual y al calendario, también si se entrena solo con citas de licencia libre. La fórmula de sitio de la app aguanta. Se repite con `scripts/exploracion_boletaculo/`.
- [Modelo base para Vision](../ai-ip/VISION_MODELO_BASE_INVESTIGACION.md) y [cómo entrenarlo en un Mac](../ai-ip/VISION_ENTRENAR_EN_MAC.md) con `scripts/train_vision_open.py`. Probado aquí de principio a fin con pocas fotos y sin tarjeta gráfica; **no probado en un Mac ni con los pesos de DINOv2**.

## 15. Plan Gratis nuevo

- Gratis dice **si** merece la pena salir; Pro, **dónde y qué día**. Cambiado en Planes, Preguntas frecuentes, Inversores, Mi cuenta y la app móvil.
- **El código todavía no lo cumple.** Lista en la [revisión económica](../economics/REVISION_PLAN_ECONOMICO.md), apartado 4. Tiene que estar antes de abrir al público.

## 16. Prueba con AEMET (no cambia la app)

[AEMET_SIRVE.md](AEMET_SIRVE.md): con todas las estaciones de España, el tiempo mejora, el modelo nuevo también, y la fórmula actual no se nota. **Una sola estación por comarca empeora la lluvia lejos de ella; cinco la mejoran.** `run_honest_validation.py` compara ahora AEMET con ERA5 directamente.

## 17. Varias estaciones por comarca ⚠️ cambia los porcentajes

Cada comarca mezcla cuatro o cinco estaciones de AEMET. Frente a una sola, el error baja un 19 % en lluvia, un 18 % en la media y un 16 % en la mínima. **Gredos pasa de usar Ávila capital a recibir un 76 % más de lluvia.** Los factores de previsión se han reajustado por cálculo, sin comprobar contra previsiones archivadas. Todo en [CINCO_ESTACIONES.md](CINCO_ESTACIONES.md); pruebas en `tests/test_station_blend.py`.

## 18. Modelo nuevo congelado, en paralelo y sin mostrar

[MODELO_CONGELADO.md](MODELO_CONGELADO.md). Cada sincronización guarda lo que diría el modelo nuevo junto a lo que dijo la app, en la tabla `shadow_predictions`. No cambia nada de lo que ve el usuario y un fallo suyo no detiene la sincronización. Fichero nuevo: `data/models/boletaculo_shadow_v1.npz`. Pruebas en `tests/test_shadow_model.py`.

**Primer examen con cosechas reales:** medio aprobado. Supera al calendario en las semanas y no a la lluvia en los años, así que sigue sin mostrarse. La fórmula actual empata con la lluvia en los años.

**Versión 2, aprendiendo de esas cosechas:** probada y no aceptada. No cambia nada en la app.

## Archivos nuevos que hay que desplegar

`legal.npz`, `fire.npz`, `forest.npz`, `places.npz` y `access.npz` de cada comarca, más `config/legal_refs.json`, `config/places.json` y la carpeta `data/climate/`. Solo cuatro comarcas tienen `fire.npz`: es normal.

## Estado de las pruebas

Pasan todas menos 7, **que ya fallaban en `dev`**: 2 de `test_account.py`, 1 de `test_api.py`, 3 de `test_dev_platform.py` y 1 de `test_forecast_consistency.py`.

**Probado** en un navegador, en el ordenador y con tamaño de móvil: 12 fichas del mapa, la capa legal y el chat en el panel y en su pestaña.

**No probado:**
- La app móvil en un teléfono. Sus tipos se han comprobado y queda un error, ajeno a esta rama: `VoxelSplash.tsx`, línea 935, `absoluteFillObject`.
- Gemini real, Open-Meteo en directo, la identificación de fotos con los pesos reales y las fotos de satélite.

AEMET en directo sí se ha probado, en las 8 comarcas y sin errores.

## Decisiones que necesitan tu opinión

1. **Canencia:** nuestra guía dice que hay coto (5 €/día) y el mapa oficial no lo recoge. ¿Quién llama al Ayuntamiento?
2. **Urbión:** el plan no aclara si se puede recolectar en la Zona de Reserva. Decimos «no recolectar» por prudencia.
3. **Permisos de demostración:** ¿siguen apareciendo en las cuentas nuevas? Ya no autorizan nada.
4. **Fechas del «otoño»** en el Parque Nacional: la norma no da días; hemos puesto del 22 de septiembre al 21 de diciembre.
5. **Textos del plan de negocio y de Tecnología:** ver los documentos del bloque 9. Además, presentan la fórmula antigua de afluencia como «modelo validado» y «experimento real». Hay que corregirlos antes de enseñarlos.
6. **Cierres temporales:** se actualizan a mano en dos sitios. ¿Quién mira los avisos de Micocyl cada semana?
