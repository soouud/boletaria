# Cambios y motivos

Documento vivo de la rama `feat/niscalo-y-cardo`. Parte del `dev` del 29 de diciembre de 2026 (`b3d05d2`). Recoge **qué se ha cambiado y por qué**, y las propuestas que faltan por decidir. Es la guía para revisar el pull request.

## Para quien revise: qué comprobar

1. **Antes de desplegar,** que existe `boletaria-jwt-secret` en Secret Manager. Sin él, el despliegue se para (1.5).
2. **La batería de Recolector+ con Gemini de verdad,** que no se ha podido pasar aquí por falta de clave. Son unas 25 llamadas:
   `PYTHONPATH=src GEMINI_API_KEY=... python3 scripts/run_recolector_battery.py`
   Deja un informe en `data/validation/recolector_bateria.md`. **Hay que leer las respuestas:** las comprobaciones automáticas no juzgan si son buenas.
3. **Que `gemini-3.5-flash-lite` contesta con vuestra clave** (1.14). Lo dirá la batería.
4. **Las fechas de temporada de los boletus** (1.3): salen de pocas citas.
5. **La app en un teléfono real.** Aquí solo se ha comprobado que el código del móvil no tiene errores de tipos.

6. **Rellenar `config/legal_owner.json`** (1.9): nombre, NIF y domicilio del titular, y el país donde Supabase guarda los datos. Hasta entonces, las páginas legales lo dicen en rojo.
7. **Que un profesional lea `/privacidad` y `/aviso-legal`** antes de invitar a nadie.
8. **Que la clave de Gemini sea de un proyecto de pago.** Hasta donde sabemos, Google lo exige para usuarios europeos, y en el nivel gratuito puede usar lo que se escribe para mejorar sus productos. Confirmarlo en sus condiciones.
9. **Los contratos de tratamiento de datos** con Supabase y Google. Suelen aceptarse desde su panel.
10. **La nota de los boletus cambia** (1.21). Mirar un par de laderas conocidas y decidir si os convence. Se apaga con una línea por seta.
11. **Que la sincronización diaria guarda 90 días de tiempo** (1.21). Sin ellos, la mezcla no actúa y los boletus siguen con la fórmula de antes.

## 1. Cambios hechos

### 1.1 Níscalo y seta de cardo: regla nueva para «cuándo»
- **Qué:** la nota pasa a ser época × lluvia × temperatura.
- **Motivo:** la fórmula anterior acertaba menos que un calendario. La humedad del suelo ordenaba los días como el azar.
- **Resultado en el centro de España** frente a días con buscadores de setas (0,50 es azar): níscalo, de 0,68 a **0,76**; seta de cardo, de 0,61 a **0,67**.
- **Lo que no mejora:** el sitio y el acierto entre años.
- **Detalle:** [NISCALO_Y_CARDO.md](meteo/NISCALO_Y_CARDO.md).

### 1.2 La prueba que comparaba el mapa bit a bit
- **Qué:** ahora compara media, percentiles y máximo.
- **Motivo:** fallaba según el ordenador, con el mapa idéntico.

### 1.3 Los boletus ya tienen temporada
- **Qué:** fuera de estas fechas la nota se queda como mucho en un 10 %, con dos semanas de subida y otras dos de bajada. Dentro, mandan el tiempo y el terreno, como hasta ahora.

| Especie | Temporada |
|---|---|
| *Boletus edulis* | 15 de junio a 30 de noviembre |
| *Boletus pinophilus* | 1 de mayo a 30 de noviembre |
| *Boletus aereus* | 15 de mayo a 30 de noviembre |
| *Boletus reticulatus* | 1 de mayo a 15 de noviembre |

- **Motivo:** la app daba a *edulis* un 81 % en un 15 de mayo típico del Lozoya, más que en octubre (58 %). De 159 citas del centro de España, ninguna es de mayo.
- **Resultado:** frente a días con buscadores de setas, de 0,65 a **0,69**. Frente a días con gente en el campo, de 0,69 a **0,77**. **En temporada alta la nota no cambia.**
- **Por qué no es cero:** fuera de temporada es muy raro, no imposible. De las 402 citas reales del centro, 9 caen fuera. Los setales propios siguen subiendo la nota de su dueño.
- **De dónde salen las fechas:** de las épocas que ya anunciaba la app y de citas libres de montaña fuera del centro, redondeadas a quincenas y tirando a abiertas. Las libres son pocas (entre 5 y 30 por especie), así que **conviene que las revise alguien que conozca el monte.**
- **Además:** el calendario dice «Fuera de temporada» en vez de un 0 % sin explicación.
- **Dónde:** `season_windows` en `config/species_profiles.yaml`. Usa la función que tu versión ya tenía para el níscalo.

### 1.4 «Confianza Alta» ya no se lee como «seguro que hay»
- **Qué:** el día de hoy dice «Con el tiempo medido hasta hoy» y aclara que no es la probabilidad de encontrar setas. En los demás días se habla de la fiabilidad **de la previsión del tiempo**.
- **Motivo:** el 29 de diciembre decía «45 %, Confianza Alta». Esa confianza solo se refería al tiempo.
- **Dónde:** calendario y mapa de la web, y calendario del móvil.

### 1.5 La app no arranca en producción con la clave de pruebas
- **Qué:** si falta `BOLETARIA_JWT_SECRET`, se para al arrancar, y `deploy_cloudrun.sh` se detiene y dice cómo crearla.
- **Motivo:** la clave de pruebas está en el código. Con ella cualquiera puede fabricar una sesión de otro usuario.
- **⚠️ Antes de desplegar:** comprobar que existe `boletaria-jwt-secret` en Secret Manager. Si no existía, al crearlo se cerrarán las sesiones abiertas.

### 1.6 Límite de intentos de contraseña
- **Qué:** 10 fallos por cuenta o 40 por dirección en 15 minutos. Después hay que esperar. Vale también para los códigos de invitación.
- **Motivo:** se podían probar contraseñas sin fin.
- **Límite conocido:** cada servidor lleva su propia cuenta. Y alguien podría bloquear 15 minutos la cuenta de otro a base de fallos; con la beta por invitación parece aceptable.

### 1.7 Pantalla «¿Dónde voy este fin de semana?»
- **Qué:** página `/finde` con las 8 comarcas de mejor a peor, en palabras: «Buen momento», «Regular», «Flojo» o «Fuera de temporada». Dice qué especie, si está mejor o peor de lo normal, si hace falta permiso y si ha ardido. Se entra desde la cuenta.
- **Cómo se ve** (con el tiempo de noviembre de 2023, como ejemplo): [captura](../figures/pantalla_finde.png).
- **Motivo:** es la pregunta real del setero, y hasta ahora había que mirar comarca por comarca.
- **Sin porcentajes,** porque se leen como probabilidad de encontrar setas.
- **Mira toda la comarca, no su mejor rincón.** Con el mejor rincón, en un buen otoño salían las ocho iguales. Por eso puede no coincidir con el calendario, que sí mira el mejor sitio.
- **Las especies en pruebas** (níscalo y seta de cardo) no salen las primeras si hay otra ya contrastada al mismo nivel.
- **No lleva setales de nadie.** Es igual para todos, y se guarda 3 horas: la primera visita tarda unos 6 segundos y las demás, nada.
- **Dónde:** `model/weekend.py`, `/api/weekend` y `web/finde.html`. **Falta llevarla a la app del móvil.**

### 1.8 Recolector+: conexión con Gemini y respuestas
La conexión está bien montada, pero **no se ha probado con Gemini de verdad**: aquí no hay clave. Al revisarla salieron estos fallos, ya corregidos:

| Fallo | Ahora |
|---|---|
| **A «he comido setas y me encuentro mal» contestaba con el parte del monte** | Respuesta fija: 112 y Toxicología. No depende de la IA ni del cupo |
| **Si Gemini fallaba, nadie se enteraba:** la app contestaba con su propio texto | Queda en el registro con el motivo, y `/api/recolector/status` lo dice (`llm_working`) |
| Preguntabas por **Soria, Segovia o Ávila** y hablaba del Lozoya | Va a la comarca de esa provincia y dice cuál es |
| Las respuestas se cortaban a media frase | Más espacio, y si aun así se corta, quita la frase incompleta |
| No sabía si la especie estaba fuera de temporada | Lo dice lo primero |
| Se enviaba a Google el **código de los permisos** del usuario | Ya no sale de la app |
| La clave iba en la dirección, que acaba en los registros | Va en una cabecera |
| «¿Cuánto ha llovido en el Lozoya?» se tomaba por una pregunta de permisos | Habla del tiempo |

- **Batería lista:** `scripts/run_recolector_battery.py` hace 27 preguntas y busca cifras y enlaces inventados, consejos peligrosos y comarcas equivocadas. Deja un informe para leer. Sin Gemini pasan las 27.
- **Modelo:** usa `gemini-2.5-flash-lite`. Google retira otros modelos 2.5 en estas fechas. Conviene mirar su página oficial, porque desde aquí no se ha podido abrir.
- **Para la política de privacidad:** las preguntas del chat y las comarcas consultadas se envían a Google.

### 1.9 Privacidad y aviso legal
- **Qué:** páginas `/privacidad` y `/aviso-legal`, en castellano llano. Enlazadas desde todos los pies de página, el inicio de sesión y la cuenta del móvil. Se abren sin tener cuenta.
- **Motivo:** no existía ninguna, y la app guarda correos y la ubicación exacta de los setales.
- **Cómo se ha escrito:** mirando en el código qué se guarda y a quién se envía. **Es un borrador: debe revisarlo un profesional.**

### 1.10 Las fotos ya no guardan dónde se hicieron
- **Qué:** se quita la información oculta de la imagen antes de guardarla.
- **Motivo:** los móviles meten dentro de la foto las coordenadas. Se estaba guardando el setal sin que nadie lo supiera.
- **Además,** las fotos se marcaban para entrenar a Vision sin haber preguntado. Ya no. No consta que se hayan usado.
- **Pendiente:** las fotos subidas antes de este cambio conservan esos datos. Si hay alguna en producción, conviene limpiarlas.

### 1.11 Heladas: corrección nueva y cifra cierta
- **Qué:** nueva corrección de la temperatura mínima. Con 5 a 7 días se detecta el **60 %** de las heladas; antes, el 44 %.
- **Motivo:** la web decía 56 %, pero se midió con una corrección que ya no se usaba.
- **Detalle y límites:** [HELADAS.md](meteo/HELADAS.md). Afecta a tu versión 2.2, así que mírala con calma. Se deshace cambiando un fichero.
- **Los informes PDF** conservan las cifras antiguas: habría que regenerarlos.

### 1.12 La librería del mapa se sirve desde la app
- **Qué:** MapLibre 4.7.1 va en `web/vendor/`, con su licencia. Es la copia oficial, comprobada con su huella.
- **Motivo:** se descargaba de otra web. Si esa web fallaba, no había mapa.
- **⚠️ Orden:** desplegar el servidor antes que la app del móvil, que ahora la pide a vuestro servidor.

### 1.13 Segunda vuelta, tras la revisión (rama `fix/antes-de-invitar`)

Parte del `dev` con los cambios del colaborador (`3bea0c6`). Medidos con las mismas citas, el tope de lluvia y el freno por helada no empeoran el níscalo ni la seta de cardo. El freno por viento no se ha podido medir; en el clima de 2016 a 2025 casi nunca llegaría a actuar.

- **Aviso de intoxicación:** saltaba con «hace mal tiempo, ¿dónde puedo comer?». Ahora pide que alguien haya comido o que alguien se encuentre mal. También salta si alguien ha comido una seta sin saber cuál, aunque no tenga síntomas.
- **Entrar con Google sin invitación:** se comprobaba el correo escrito en la petición. Bastaba con poner el de alguien con cuenta. Ahora se comprueba el que confirma Google.
- **Límite de contraseñas:** ese mismo truco ponía a cero los intentos de otra persona. Ya no.
- **`/finde`:** letra más grande, con el mismo diseño. Si falta la previsión de una comarca, se dice solo en su tarjeta y se vuelve a pedir a los 10 minutos.

**⚠️ Pendiente de decidir:** el registro con contraseña no comprueba que el correo sea tuyo. Quien se registre con un correo de la lista de privilegiados (`BOLETARIA_PRIVILEGED_EMAILS`) entra sin invitación y ve las páginas de inversores. **Antes de desplegar, esos correos deben tener ya su cuenta creada.** La solución de fondo es confirmar el correo.

### 1.14 Recolector+ listo para probarlo con gente (rama `feat/recolector-llano`)

- **Modelo de Google:** pasa a `gemini-3.5-flash-lite`. Desde el 18 de septiembre de 2026, Google limita los modelos 2.5 a quien ya los usaba. Con el nuevo no se envía «temperatura», como pide Google, y el límite de la respuesta sube a 1.000 porque ahora incluye lo que el modelo piensa.
- **Cupos:** Pro pasa de 30 a 50 consultas al mes, lo que promete `/planes`. El tope diario de Gemini **para todos juntos** pasa de 30 a 300, que en el peor caso son unos 20 € al mes. Se cambia con `GEMINI_DAILY_CAP`.
- **Lenguaje llano** cuando contesta sin Gemini, en la web y en el móvil. Los textos están juntos en `recolector/plain.py`. Antes: «Óptimo para salir (máx. 64.0%, 1996.9 ha óptimas legales), humedad 0.280 m³/m³». Ahora: «Muy buen momento para salir. Suelo: a 15 °C (buena temperatura) y húmedo».
- **Fallo de seguridad corregido:** a «tiene poros rojos y azulea, ¿es un edulis?» contestaba «muy buen momento para salir», sin aviso. Lo mismo después del aviso de «¿me la puedo comer?». Ahora solo da el aviso.
- **El tiempo de ejemplo se avisa.** Si se elige «otoño ideal», o si alguien llama al servicio sin decir qué tiempo quiere, la respuesta empieza diciendo que no es el real. Antes daba esos datos como ciertos. La web y el móvil usan el tiempo real por defecto.
- **«¿Va a helar?»** ya se contesta, con la mínima prevista. **«¿Puedo llevarme 20 kilos?»** responde con el límite del coto.

**⚠️ Al desplegar:** si `RECOLECTOR_GEMINI_MODEL`, `GEMINI_MODEL` o `GEMINI_DAILY_CAP` están puestos a mano en vuestro entorno, mandan sobre estos valores.

**Pendiente:** la batería con Gemini real, que hay que leer entera.

### 1.15 Solo para mayores de 18 años

- **Qué:** para abrir una cuenta hay que marcar «He cumplido 18 años», en la web y en el móvil, también al entrar con Google por primera vez. Lo comprueba el servidor y se guarda la fecha.
- **Motivo:** las condiciones de Google excluyen las apps a las que puedan entrar menores de 18. `/privacidad` decía 14.
- **Quien ya tenía cuenta** entra como siempre. El inicio de sesión avisa de que es solo para mayores.
- **⚠️ Al publicar en las tiendas:** poner 18+ en la clasificación por edad.
- **Límite:** es una declaración, no una comprobación. Pregunta al profesional que revise los textos si basta.

### 1.16 Sin botón de Google durante la beta

- **Qué:** «Continuar con Google» solo aparece en los servidores de prueba. Se entra con correo y contraseña. También se ha quitado de `/privacidad`.
- **Motivo:** Ni la web ni el móvil abren la ventana de Google: solo envían el correo que se escribe. En producción el servidor lo rechaza, así que hoy el botón no funciona allí. Fuera de producción deja entrar con cualquier correo, porque es un modo de pruebas: **ningún servidor abierto al público debe funcionar sin `BOLETARIA_ENV=production`.**
- **Para recuperarlo:** crear unas credenciales de Google, abrir su ventana de acceso en la web y en el móvil, y enviar el `id_token` que devuelve. El servidor ya sabe comprobarlo. Y volver a citarlo en `/privacidad`.

### 1.17 El enlace de invitación deja crear la cuenta

- **Qué:** con la beta cerrada, `/login?invite=CÓDIGO` abre la pantalla de registro si el código es válido. **Es la única página que abre:** todo lo demás sigue cerrado hasta que se crea la cuenta.
- **Motivo:** el enlace acababa en `/cuenta`, donde solo se puede entrar. Ningún invitado podía registrarse desde la web.
- **Un código no válido** lleva a `/cuenta` con una explicación, y cuenta para el límite de intentos.
- **⚠️ Al desplegar:** crear el secreto `boletaria-invite-codes` (`docs/CLOUD_DEPLOY.md`, 2.2). El script no configuraba ningún código y borraba los que se pusieran a mano en Cloud Run. Con `--use-yaml` hay que añadirlo a `cloudrun.yaml`.
- **Un mismo código vale para muchas personas** y no caduca. Para cerrar la puerta, se cambia el secreto y se vuelve a desplegar.

### 1.18 Textos de las páginas, letra y móvil (rama `feat/refinar-paginas`)

Parte del `dev` con los cambios del colaborador (`713fa92`). El diseño no cambia.

- **⚠️ Una afirmación falsa y peligrosa, corregida.** La Guía del Explorador y la cuenta decían que Vision «descartó el 100 % de las especies tóxicas». En la prueba con 585 fotos de setas peligrosas o amargas, 16 pasaron por comestibles, y 4 aun con el filtro. Preguntas frecuentes decía además que avisaba de *Amanita* y *Clitocybe*, que no reconoce. Ahora las páginas lo cuentan como es, y una prueba impide que vuelva.
- **Textos en castellano llano** en portada, planes, preguntas frecuentes, recorrido, contacto, compromiso, Recolector+, cuenta, tutorial del mapa y pie. Fuera «multigremio», «TWI», «fenología bimodal» o «gremios ecológicos».
- **El porcentaje:** se dice en más sitios que no es la probabilidad de encontrar setas.
- **Nombres de proveedores** (Supabase, AEMET, MFE, IDECyL): fuera de las páginas de ayuda y del tutorial, como pide `AGENTS.md`. Como las licencias exigen citar las fuentes, los créditos están ahora en `/aviso-legal`.
- **Letra:** el mínimo pasa de 9 a 12 puntos. Se exceptúan las maquetas del mapa y los dibujos.
- **Móvil:** `/ayuda` y la Guía del Explorador se salían de la pantalla.
- **Al compartir un enlace** sale un título, una frase y una imagen (`web/images/compartir.jpg`). La dirección de la imagen supone que la web estará en `https://boletaria.es`.
- **Contacto:** ya no promete respuesta en 24–48 horas.

**Pendiente de decidir:**
1. **«Inteligencia artificial».** La portada llama así a Boletáculo. La nota de cada ladera sale de una fórmula ajustada con datos, no de una inteligencia artificial. Recolector+ y Vision sí lo son. Convendría decirlo con precisión.
2. **El titular de la portada,** «Descubre dónde y cuándo brotan los boletus», promete más de lo demostrado y deja fuera al níscalo y la seta de cardo. El de Planes, «Saber cómo está el monte hoy, antes de salir», es más exacto. **Decidido: se queda como está.**

### 1.19 Prueba oculta de las colmenillas (rama `feat/boletus-y-expansion`)
- **Qué:** de febrero a mediados de junio, `scripts/sync_weather_store.py` guarda cada día la nota de una regla congelada para las colmenillas, en la tabla que ya usaba el modelo congelado. **Ninguna pantalla la enseña** y no se añade ninguna seta a la app.
- **Motivo:** ver si sirve antes de ofrecer nada. Con citas de 1983 a 2009 que nunca había visto acierta 0,59 en el centro (0,50 es azar): muy poco para decir a nadie que es una buena semana.
- **Comprobar al revisar:** en primavera, la salida de la sincronización debe decir `[colmenillas] … notas registradas (no se muestran)`. No hace falta tocar la base de datos.
- **Detalle:** [COLMENILLAS.md](expansion/COLMENILLAS.md) y [plan de expansión](expansion/PLAN_DE_EXPANSION.md).

### 1.20 Examen con citas antiguas y citas guardadas para entrenar (rama `feat/boletus-y-expansion`)
- **Qué:** se examinan los modelos de la app con 1.577 citas de 1975 a 2009 que nunca habían visto. Las de licencia libre quedan en `data/training/` para entrenar. **No cambia la app.**
- **Resultado:** el níscalo y la seta de cardo aprueban. En los boletus, la app acierta la temporada peor que un calendario, y el modelo congelado lo hace mejor.
- **Motivo de guardarlas así:** las no comerciales no se pueden usar para ajustar un producto de pago. De esas solo se guarda el número de GBIF.
- **De aquí sale** la mezcla de los boletus (1.21).
- **Detalle:** [EXAMEN_CITAS_ANTIGUAS.md](meteo/EXAMEN_CITAS_ANTIGUAS.md).

### 1.21 Boletus: la fecha se decide entre dos modelos (rama `feat/boletus-y-expansion`)
- **Qué:** la nota de los cuatro boletus es ahora mitad fórmula y mitad modelo congelado. Todas las laderas de una comarca se multiplican por el mismo número, así que **no cambia cuál es mejor**.
- **Motivo:** la app acertaba la temporada de los boletus peor que un calendario, con citas modernas y con antiguas.
- **Resultado:** temporada de 0,66 a **0,70** y años de 0,60 a **0,62** con citas de 1975–2009 (0,50 es azar). Con las cosechas de Cesefor mejora las semanas y no empeora los años. Es una mejora pequeña.
- **Se nota en:** el otoño destaca más y junio menos, salvo en *reticulatus*. La ficha tiene una línea nueva, «Últimos tres meses».
- **Comprobar al revisar:** que la sincronización diaria tiene 90 días guardados (los baja sola). Sin ellos, la app sigue con la fórmula de antes.
- **Se apaga** quitando `when_blend: true` en `config/species_profiles.yaml`.
- **Decidir con conocimiento:** cambia una regla nuestra. Dijimos que el modelo congelado no se enseñaría si suspendía su primer examen, y solo lo aprobó a medias.
- **Además:** los créditos de las 128 colecciones de citas, en `/aviso-legal`.
- **Detalle:** [MEZCLA_BOLETUS.md](meteo/MEZCLA_BOLETUS.md).

### 1.22 Dos comarcas nuevas: Cantalojas–Galve y Pinares de Burgos (rama `feat/dos-comarcas`)
- **Qué:** la app pasa de ocho comarcas a diez, en web y móvil. Salen marcadas como nuevas.
- **Motivo:** los porcentajes son orientativos también en las otras ocho. Lo que no puede ser orientativo es el permiso, y ahí está el trabajo: [Cantalojas](expansion/CANTALOJAS_GALVE.md) y [Burgos](expansion/BURGOS.md).
- **El modelo congelado no se toca.** Lo «normal» de cada comarca nueva va en `data/models/added_zones_normals.npz`. La prueba oculta de las colmenillas sigue siendo de ocho comarcas.
- **Los datos de permisos viven en un solo fichero,** `config/permit_rules.yaml`. De él salen el mapa y las respuestas del chat. **Hay que repasarlo cada septiembre.**
- **Para otra comarca:** `scripts/build_zone.py`.
- **Ojo con la memoria del servidor:** con todas las comarcas cargadas y tres setas consultadas sube un 20 % (de 729 a 876 MiB en mi prueba), y ya se había visto justa.

### 1.23 Aviso legal: los mapas, citados como piden (rama `feat/dos-comarcas`)
- **Qué:** el aviso legal cita «©Junta de Castilla y León», dice que su cartografía está gratis en www.jcyl.es, y cita al Instituto Geológico.
- **Motivo:** era una duda pendiente, porque su licencia se llama «no comercial». [Su texto](https://datosabiertos.jcyl.es/web/es/licencia-igcylnc.html) **sí deja cobrar,** con esas dos condiciones. No hay que pedir permiso.
- **Lo que sigue pendiente antes de cobrar:** el fondo de satélite de Esri y la previsión gratuita de Open-Meteo ([detalle](economics/REVISION_PLAN_ECONOMICO.md)).

### 1.24 Recolector+ ayuda con los permisos (rama `feat/dos-comarcas`)
Funciona en las diez comarcas.

| Si preguntas | Antes | Ahora |
|---|---|---|
| «¿Me vale el permiso de Montes de Soria en Neila?» | Un resumen del pueblo | **«No»**, qué permiso hace falta y cómo sacarlo |
| «¿Tengo permiso para Regumiel?» | Un resumen del pueblo | **Sí o no** para ese día, según tu cartera |
| «¿Qué permisos tengo?», «¿cuándo caduca?» | Los cotos de la comarca | Tus permisos, sus fechas y en qué montes valen |
| «Quiero guardar mi permiso» | Los cotos de la comarca | Cómo hacerlo |
| «¿Necesito permiso en Quintanar?» | «No consta ningún coto…» | «Sin permiso, hasta 3 kg al día» |

- **Estas respuestas no pasan por Gemini.** Un «sí» equivocado es una multa.
- **Si no está confirmado quién da el permiso, nunca suena a «adelante».** Lo vigila una prueba.
- **Datos corregidos en las comarcas de antes:** el permiso de Montes de Soria vale en Cidones y en los montes de la Junta en Soria, y ahora hay precio y teléfono para El Tiemblo y Casillas.
- **Lo que no hace:** comprar el permiso por ti ni avisarte de que caduca.
- **Dónde:** `src/boletus_madrid/recolector/permits.py` y `tests/test_added_zones.py`.

### 1.25 Boletus: la lluvia de más ya no resta (rama `feat/motor-refinado`)
- **Qué:** en la fórmula de los cuatro boletus, más lluvia nunca baja la nota, y el suelo seco o frío la baja poco a poco en vez de cortarla a cero. Con menos de 10 litros en un mes, sigue siendo cero.
- **Motivo:** la fórmula daba 0 en días en los que sí había setas, a veces **por haber llovido mucho**.
- **Resultado:** la app iguala por primera vez a un calendario en la temporada (0,77 y 0,71, frente a 0,76 y 0,71). Con las cosechas de Cesefor no empeora.
- **Se nota en:** días concretos tras lluvias fuertes, que ya no se hunden. Lo habitual de cada mes cambia poco: agosto baja y noviembre sube.
- **Se cambia en** `soft_limits`, en `config/species_profiles.yaml`. Si se toca, hay que rehacer las tablas de la mezcla (`scripts/freeze_when_blend.py`).
- **Corrige cifras publicadas:** un hueco de 2023 en los datos hacía parecer peor a la app. La conclusión es la misma.
- **Detalle:** [MEZCLA_BOLETUS.md](meteo/MEZCLA_BOLETUS.md).

### 1.26 El tiempo que se enseña es el de ahora (rama `feat/motor-refinado`)
- **Qué:** lo cargado en directo se renueva cada 20 minutos, un día medido por estaciones ya no lo pisa el modelo del tiempo, y «hoy» es el día de España.
- **Motivo:** un servidor podía enseñar todo el día lo que cargó antes de las 06:30: en la prueba, 58,7 donde tocaba 99,4. Y si AEMET contestaba a medias, se perdían datos buenos.
- **Al desplegar no hay que hacer nada a mano:** la primera sincronización rellena los 90 días sola.
- **Comprobar al revisar:** en la salida de la sincronización, `medidos_ultimos_4_dias` sube de 0 a 4 en los primeros cinco días.
- **Detalle:** [REVISION_MOTOR.md](meteo/REVISION_MOTOR.md).

### 1.27 Setas tóxicas, fotos y setales (rama `feat/motor-refinado`)
- **Qué:** nombrar una seta mortal o tóxica en el chat tiene respuesta fija; «otra seta» avisa en rojo; las fotos pierden el GPS en todos los formatos; un inversor no ve los setales de nadie; y «Guardar setal» ya no cuenta como haber encontrado setas.
- **Motivo:** «¿la *Amanita phalloides* se come?» contestaba «muy buen momento para salir». Los demás son fallos de seguridad o de privacidad encontrados en la misma revisión.
- **Comprobar al revisar:** que un micólogo lea `recolector/toxic.py`.
- **Detalle:** [REVISION_MOTOR.md](meteo/REVISION_MOTOR.md).

### 1.28 Memoria, relieve y coherencia entre pantallas (rama `feat/motor-refinado`)
- **Qué:** la memoria por proceso baja a menos de la mitad con los mismos resultados; el relieve de Cantalojas ya no tiene picos falsos; y calendario, ficha y curva dan el mismo número.
- **Motivo:** el servidor arranca dos procesos en 4 GB y con las diez comarcas no cabían.
- **Se ajusta con** `BOLETARIA_MAP_MEMORY_MB` (850 por proceso).
- **Detalle:** [REVISION_MOTOR.md](meteo/REVISION_MOTOR.md).

### 1.29 Un solo dosier técnico, con todos los estudios al día (rama `docs/dosier-unico`)
- **Qué:** `web/docs/boletaria_dosier_tecnologia.pdf` sustituye a los dos dosieres de diciembre. Son 25 páginas y 39 estudios, cada uno con su pregunta, su resultado de hoy y su veredicto: demostrado, en parte, empate o no demostrado. También se corrigen `/ayuda/modelo` y el PDF de sostenibilidad.
- **Motivo:** los dosieres eran anteriores a casi todos los estudios y tenían errores. El más grave decía que las coordenadas «nunca abandonan tu dispositivo (0 bytes)», y se guardan en el servidor. También daban Vision por segura sin decir que no conoce las *Amanitas* mortales, y presentaban como logro una cifra que un calendario supera. El dosier lleva una tabla, «Qué ya no decimos», con cada frase y su porqué.
- **En la página:** fuera nombres de proveedores, umbrales y versiones internas, como pide `AGENTS.md`. El apartado 3 dice qué está demostrado y qué no.
- **En el PDF de sostenibilidad:** los setales no van cifrados; en el Parque Nacional de Guadarrama no está todo prohibido; la afluencia ya no baja la nota; fuera las zonas que la app no tiene, y dentro Castilla-La Mancha.
- **⚠️ Ciencia corregida en ese PDF:** decía que rastrillar baja la cosecha «del 75 al 90 %», y un 45–55 % si se repone el mantillo. El resumen de Luoma et al. (2006) no da porcentajes: dice «muy perjudicial» durante nueve años, y un efecto intermedio si se repone. El ~30 % del pisoteo sí aparece citado en otras fuentes, y el estudio suizo no vio daño en el micelio. **No he podido abrir los dos artículos completos.** El resto de la bibliografía no se ha contrastado.
- **Cómo se rehace:** `python3 scripts/generate_dossier.py` (necesita Chrome; con `pypdf` pone los números de página). Las cifras se leen de `data/validation/`. `generate_papers.py` queda marcado como antiguo; se puede borrar junto a los `paper_*_v2.py` y `paper_plots_v2.py`. En ese caso, conviene cambiar también su mención en `AGENTS.md`.
- **La letra del PDF de sostenibilidad:** en un Mac sale como siempre. Aquí no están esas fuentes, así que el que va en la rama usa las de la web. Si se prefiere la de antes, basta con generarlo en un Mac.
- **Comprobar al revisar:** que al descargar el dosier sin permiso de Tecnología dé 403, y leer la página 2.

### 1.30 Plan de negocio al día (rama `docs/plan-de-negocio`)
- **Qué:** `docs/knowledge/pdfs/Boletaria_06_Plan_de_Negocio.pdf`, 10 páginas, sustituye al antiguo PDF 06. La página de inversores dice ahora lo mismo.
- **Motivo:** convivían tres planes. El PDF hablaba de 39 €; el generador, de 298.000 €, 145 entidades y Amazon; y la página, de 62 clientes para no perder dinero. Esa cifra solo contaba servidores. Con autónomo, gestoría, seguro y el pase de 90 días son **169, y 235** cuando acabe la cuota reducida.
- **Las cuentas ya estaban hechas** el 30 de diciembre, en la rama `docs/plan-economico`, que no llegó a `dev`. Van incluidas aquí: `PLAN_NUMEROS.xlsx` y `PLAN_PERSONAL.md`.
- **Cómo se cambia:** se editan las celdas amarillas de la hoja, se guarda y se ejecuta `python3 scripts/generate_business_plan.py`. El programa repite la cuenta por su lado y se para si no coincide. Una prueba avisa si la página de inversores dice otra cosa.
- **Se ha escrito de nuevo `scripts/generate_business_plan.py`** (antes, 1.853 líneas con el plan antiguo). Lo anterior queda en el historial de git.
- **⚠️ El servidor está configurado en la modalidad cara:** `--no-cpu-throttling` cobra la máquina aunque no haya nadie. Con eso salen entre 193 y 215 € al mes en total; por petición serían unos 153 €. El plan cuenta con 170. Antes de cambiarlo hay que probar que la app no se vuelve lenta.
- **Es un documento interno.** No está en `web/docs` y no se ofrece en la página.
- **Se quitan los otros cinco PDF internos** (01 a 05, del 12 de diciembre). Se ha comprobado que eran copias de documentos Markdown que siguen en la rama. Ocupaban 22 MB y se quedaban viejos sin que nadie lo notara.

### 1.31 Catálogo unificado de citas (`1975–2026`), pluviómetros SAIH Duero en sombra y modo beta económico
- **Catálogo unificado de citas (`data/training/`):** `scripts/fetch_modern_open_boletus.py` + `scripts/unify_citation_catalog.py` generan `citas_unificadas_libres.csv` (**865 citas** de setas reales `1975–2026` con licencia comercial abierta verificada `CC0` / `CC BY` — `693` sin iNaturalist, `172` iNaturalist CC BY marcadas en `es_inaturalist`, incluyendo `154` boletus modernos descargados de GBIF; excluye los 4.166 registros de planta huésped *Eryngium campestre*), `citas_unificadas_creditos.csv` (41 datasets) y `citas_unificadas_solo_examen_ids.csv` (**3.855 IDs** no comerciales o sin licencia verificada, sin coordenadas ni nombres). Mantiene intactos los ficheros base de `1975–2009`.
- **Pluviómetros SAIH Duero en sombra (`config/saih_pluviometers.yaml`, `src/boletus_madrid/weather/saih.py`):** 9 de 10 comarcas mapeadas a los pluviómetros oficiales públicos de la Confederación Hidrográfica del Duero (`datos.chduero.es`, sin clave API), destacando `PL-46` Pinar Grande, `PL-47` Covaleda, `PL-45a` Quintanar de la Sierra, `2525` Valsaín y `PL-51` El Muyo. `sync_weather_store.py` registra una instantánea diaria en `app_documents['saih-duero-daily']` para validar lluvia 24 h frente a AEMET antes de tocar producción. Detalle y diagnóstico de la caída de AEMET (`1 ene 2027`, clave válida hasta marzo 2027) en [ESTACIONES_Y_PLUVIOMETROS.md](meteo/ESTACIONES_Y_PLUVIOMETROS.md).
- **Cloud Run en modo económico:** resuelto el aviso del punto 1.30 — `deploy_cloudrun.sh` usa `--cpu-throttling`, `1 vCPU`, `2 GiB`, `1 worker` (`BOLETARIA_MAP_MEMORY_MB=650`) para aprovechar la capa gratuita durante la beta.

### 1.32 La meta es ganar dinero y el mínimo, sostenerse (rama `fix/plan-sostenible`)
- **Decisión del 1-1-2027:** el objetivo es generar beneficios y, como mínimo, que Boletaria se sostenga sola. Sustituye a «no perder dinero». El plan no dice que ya sea rentable, porque aún no hay clientes de pago.
- **Las cuentas, con el servidor en modo económico** (apartado 1.31): 122 € al mes en vez de 170. Sostenerse pide **143 clientes, y 210** sin la cuota reducida de autónomo. Para que queden 300 € al mes limpios, 459. Hoja, PDF, página de inversores y `PLAN_PERSONAL.md` dicen lo mismo. **Los 122 € son un cálculo:** hay que compararlos con la primera factura.
- **Recolector+:** si Gemini escribe por su cuenta «del bosque de esta comarca…», se quita aunque vaya en mitad de un párrafo. Antes solo se quitaba al principio de una línea, y salían juntas la frase falsa y la buena.
- **Pluviómetros del Duero:** se guarda la primera lectura del día. Si la tarea se repetía por la tarde, la lluvia de ese día cubría 36 horas y la del siguiente, 12.
- **`/recolector-plus`:** el ejemplo usa la Morcuera, que en el mapa es coto de Rascafría (Oteruelo no consta). La escena de la foto ya no da trucos para reconocer la seta.
- **`deploy/cloudrun.yaml`** seguía con el servidor caro; ahora es igual que `deploy_cloudrun.sh`.
- **Una prueba** esperaba aún el calendario de 2 años, y fallaba en `dev`.
- **Vigilar:** con un proceso y 2 GB, la memoria llegó a 1,6 GB tras 60 calendarios. Si la máquina se reinicia sola, subir a 3 GB.
- **⚠️ La clave de AEMET caduca el 20 de marzo de 2027,** antes de la beta. Hay que pedir otra.

### 1.33 El dosier técnico explica cada estudio paso a paso (rama `docs/dosier-y-expansion`)
- **Qué:** los 39 estudios son los mismos, pero ahora se cuentan en el mismo orden: por qué se miró, qué se hizo paso a paso, qué salió, qué cambió en la app y hasta dónde llega. Pasa de 25 a 40 páginas. Cada capítulo empieza con una entrada, y «Cómo leer este dosier» explica un examen con un ejemplo.
- **Motivo:** estaba bien, pero era tan corto que no se entendía qué se había hecho en cada estudio.
- **Un error corregido:** el estudio 14 decía que la nota de los boletus es cero fuera de temporada. Es muy baja, no cero.
- **Para quien escriba un estudio nuevo:** `scripts/dossier/estudios.py` tiene una función para cada parte (`por_que`, `pasos`, `salio`, `en_la_app`, `limites`). Una prueba avisa si falta alguna.

### 1.34 Plan para otras regiones y repositorio de citas (rama `docs/dosier-y-expansion`)
- **Qué:** [OTRAS_REGIONES.md](expansion/OTRAS_REGIONES.md) y `data/repositorio/`. **La app no lee nada de esto todavía.**
- **El plan:** primero Ultzama y Erro (Navarra) y Cameros (La Rioja); después, Albarracín; Cataluña y País Vasco, más adelante.
- **El motivo:** la nota de boletus de hoy, sin tocarla, acierta en Navarra como en Guadarrama. Y dentro de esos dos cotos hay 237 citas de boletus con el sitio exacto, el doble que en todo el centro: por fin se podría examinar si el mapa acierta la ladera.
- **El repositorio:** 54.911 citas de 41 setas, clasificadas por sitio, calidad y licencia; 52 comarcas medidas igual; 59 fichas de permisos que dicen qué está comprobado. Se rehace con `scripts/build_repository.py`. `data/training/` no cambia.
- **⚠️ iNaturalist:** sus condiciones prohíben entrenar modelos comerciales con sus datos, y el modelo congelado de los boletus aprendió en parte de ellos. Antes de cobrar hay que preguntarlo a un abogado o volver a entrenarlo sin ellos (apartado 8 del plan).
- **Registro corregido:** `es_expansion_roadmap.json` tenía mal la fecha del decreto de La Rioja, Cebollera, Ezcaray, Gorbeia, Ordesa, Aigüestortes y el permiso impreso de Ultzama.

### 1.35 Ultzama y Erro montadas y ocultas: el mapa suspende en la ladera (rama `feat/navarra-oculta`)
- **Qué:** dos comarcas de Navarra completas que **no se ven en la app**, y el examen que nunca se había podido hacer: [NAVARRA.md](expansion/NAVARRA.md). Las reglas se guardaron en el repositorio antes de calcular nada.
- **Resultado:** 52 de cada 100, con margen de 47 a 56. El mapa no acierta la ladera en esos hayedos. Un modelo que aprende de esas mismas citas tampoco: los mapas que existen no dicen qué rincón es mejor.
- **Un fallo de la fórmula fuera del centro:** las alturas de cada seta son las de Guadarrama. En el norte húmedo daban un cero al 56 % de las citas de boletus.
- **La corrección, `elevation_shift_m`:** suma a la altitud los metros que dice el clima, sin ajustar nada con citas. Cumple dos de las tres condiciones que se escribieron antes, así que **no está aceptada**. Solo la usan las comarcas ocultas. **En las diez de la app vale 0 y no cambia ninguna nota.**
- **Comarcas ocultas:** `hidden: true` en `madrid_zones.yaml`. No salen en el mapa, el chat, los permisos ni la tarea diaria. Se ven con `BOLETARIA_HIDDEN_ZONES=1`, nunca en producción.
- **Incendios:** en los hayedos, la hoja nueva de primavera parecía bosque quemado. Si hay muchas falsas alarmas, solo cuenta lo que está dentro del límite oficial del fuego. Las capas de las diez comarcas no se han rehecho ni cambian.

### 1.36 Días de la semana prohibidos
- **Qué:** la app ya sabe que hay sitios donde no se puede coger setas ciertos días de la semana. Hace falta para La Rioja: lunes y martes, salvo festivos.
- **Cómo:** cada permiso puede llevar `closed_weekdays` y `region` (`src/boletus_madrid/closed_days.py`). Ese día el mapa sale vacío, con un aviso y el primer día que se puede. Las curvas y el calendario guardan la nota, pero lo marcan y nunca lo recomiendan.

### 1.37 Sierra de Cameros, terminada (rama `feat/cameros`)
- **Qué:** la comarca número once. El colaborador montó el bosque, el suelo, los incendios y las pantallas. Aquí se añadió lo que necesitaba los datos de AEMET y se repasó todo: [CAMEROS.md](expansion/CAMEROS.md).
- **Permisos leídos en el boletín oficial.** Se corrigió Viniegra de Arriba (12 kg de hongos y 4 del resto) y se añadieron los enlaces para comprar y el día anterior a las batidas.
- **La parte de Soria del recuadro** tenía «sin confirmar» el 22 % del bosque. Ahora lleva sus cotos, y allí no se cierran los lunes.
- **El chat, un día prohibido, lo dice primero y habla del primer día que se puede.** Antes llegaba a recomendar un sitio o a decir «muy buen momento».
- **Un permiso se reconoce como viene escrito.** «Ayuntamiento de Lumbreras» no valía, porque en el mapa el pueblo es «Lumbreras de Cameros». Ahora cada permiso puede llevar otros nombres (`tokens`).
- **«La Rioja», «Soria» o «Burgos» a secas son la provincia,** aunque haya un monte que se llame así.
- **Cifras de las páginas:** 148 zonas de regulación y 7.479 lugares. Una prueba las cuenta, para que no vuelvan a quedarse viejas.
- **En las otras diez comarcas no cambia ninguna nota.**

### 1.37b El botón «Sacar el permiso» (rama `feat/enlaces-permisos`)

- **Qué:** la ficha de un punto con coto vuelve a tener un botón, en la web y en el móvil. Abre la página donde se compra ese permiso. En El Rasillo y Nieva, también con el día puesto: «Sacar el permiso para el sábado 2 de enero».
- **Por qué:** el 17 de diciembre se quitó para llevar todo a Recolector+, y desde entonces la ficha no daba ningún enlace. El [plan de los permisos](institucional/PLAN_INTEGRACION_COTOS_Y_MICOCYL.md) lo vuelve a pedir. Además, varios enlaces iban a una portada y había que buscar el coto.
- **Enlaces más directos:** Montes de Soria, Segovia, Gredos y Demanda abren el formulario de su coto en el portal de Cesefor. Rascafría, La Pedriza, Urbión, Ortigosa y Viniegra, su página de compra. Cuatro acotados de Soria, su ficha con el titular y, en dos, el teléfono.
- **El día solo va en el enlace si el portal lo vende:** hoy y los cinco siguientes, nunca en lunes ni martes. Con otro día, Nieva da «página no encontrada» y El Rasillo no deja comprar.
- **Donde no consta que se venda por internet,** el botón dice «Ver cómo se saca», «Ver la ficha oficial» o «Ver la fuente oficial». En Gavilanes no hay botón: no existe página que ayude.
- **Recolector+ y «este fin de semana» dan el mismo enlace,** porque todos lo piden a `src/boletus_madrid/permit_links.py`.
- **Comprobado:** se abrieron los 44 enlaces el 1 de enero de 2027. Para repetirlo antes de cada temporada: `scripts/check_permit_links.py`. No rellena ni compra nada.
- **Sin comprobar:** el paso de pago, porque exige comprar, y el formulario de Urbión, que aquí no llegaba a dibujarse.

### 1.37c El asistente del permiso (rama `feat/asistente-permisos`)

- **Qué:** en el móvil, «Sacar el permiso» abre tres pasos. **Prepara:** qué permiso es, el día, el precio y los kilos. **En su web:** se abre la oficial dentro de la app y, al tocar «Rellenar mis datos», escribe nombre, DNI y contacto. **Guárdalo:** adjuntar el PDF o una foto y queda en la cartera.
- **Por qué:** lo difícil es saber qué permiso toca y teclear los datos en el móvil. Comprar por la gente se descartó: [los motivos](institucional/PERMISOS_DESDE_LA_APP.md).
- **Recolector+ pone el botón debajo de la respuesta,** en la web y en el móvil. Si el día está cerrado, para el primero en que se puede. Con más de tres cotos no pone ninguno: pregunta el pueblo.
- **El DNI no llega a Boletaria:** va cifrado en el teléfono, solo se escribe en la web oficial del coto cuando se toca el botón y se borra al cerrar sesión (si el usuario adjunta el PDF/foto del permiso expedido a la cartera, ese archivo sí se guarda como documento de su cuenta). La página de privacidad lo cuenta.
- **Lo que nunca hace:** pulsar «pagar», aceptar condiciones, cambiar lo que ya está escrito o rellenar en otra página. Las webs van en una lista dentro de la app (`mobile/src/permits/portals.json`), y una prueba lo comprueba con una página falsa.
- **Rellena en:** el portal de Cesefor (Montes de Soria, Segovia, Gredos y Demanda), Cebollera, El Rasillo, Nieva y Rascafría. Comprobado en las webs reales el 1 de enero de 2027, con datos inventados y sin enviar nada. En las demás se escribe a mano.
- **En Rascafría no pone el día:** esa web lo escribe como mes/día/año, y una confusión sería una multa.
- **Dos piezas nuevas en el móvil:** `expo-secure-store` y `expo-document-picker`. Hay que volver a montar la app.
- **`scripts/check_permit_links.py` avisa también si una web cambia sus casillas.**
- **De paso:** en un móvil, la página de Recolector+ se cortaba por los lados al llegar una respuesta. Arreglado.
- **Sin comprobar:** en un teléfono de verdad, el pago y la vuelta desde la app del banco.

### 1.37d El aviso de los permisos (rama `feat/aviso-permisos`)

- **Qué:** el móvil avisa la tarde de antes de un permiso de pocos días («Mañana tienes permiso… Lleva el original y el DNI»), una semana antes de que caduque uno largo y la mañana de su último día.
- **Por qué:** en Ajustes ya había un interruptor que prometía avisar antes de que caducara un permiso, y nadie mandaba ese aviso. `scripts/send_daily_alerts.py` solo mira los días vigilados del calendario.
- **Lo hace el propio teléfono,** sin servidor. Sale sin cobertura y no se manda ningún dato. Se rehace cada vez que cambia la cartera y se borra al cerrar sesión.
- **Pide permiso para avisar al guardar un permiso** o al encender el interruptor, no al abrir la app.
- **La cartera dice cuánto queda,** en la web y en el móvil: «Caduca mañana», «Hoy es el último día», «Empieza el…». Antes solo decía «Vigente» o «Caducado», y la web miraba la fecha de Londres. Recolector+ decía «quedan 1 días».
- **Una pieza nueva en el móvil:** `expo-notifications`. Hay que volver a montar la app.
- **En la web no hay avisos,** solo la etiqueta.
- **Encontrado y sin tocar:**
  - **El «código QR» de la cartera no es un QR:** es un dibujo hecho a partir del número, y un lector no lee nada. En el monte puede parecer un permiso falso.
  - **Otros tres interruptores de Ajustes tampoco tienen quien mande su aviso:** la zona favorita al 70 %, las lluvias y el resumen de Recolector+.
- **Sin comprobar:** en un teléfono de verdad. Aquí se ha probado con relojes y un teléfono simulados.

### 1.37e Repaso del asistente en la web, los aparcamientos y la cartera (rama `fix/asistente-web-y-cartera`)

Repasa lo que se subió a `dev` el 1 de enero por la noche. Cada cosa se encontró usándola.

**Podía acabar en multa o en susto**
- **La ficha del mapa decía «5 kg/día» en todos los cotos,** escrito a mano. En El Rasillo son 3. Ahora lo dice el servidor, y si no consta, no se inventa (Valsaín). Tampoco se guarda un 5 en la cartera cuando nadie lo ha escrito.
- **El mapa mandaba a aparcar en un acceso de emergencias.** El guion usaba el comentario de OpenStreetMap como si fuera el nombre. Fuera ese y otros ocho: camiones, autobuses, minusválidos, un camping, un supermercado, eventos y provisionales. Quedan 340.
- **El recordatorio del calendario salía en otro día** si se cambiaba la fecha al guardar.
- **El «código QR» de la cartera era un dibujo** que ningún lector entiende. En su lugar sale el PDF o la foto. El móvil guarda una copia y la abre **sin cobertura**. Si no hay documento, lo dice: los datos apuntados no son un permiso.

**Licencias**
- **Carreteras del Instituto Geográfico Nacional en vez de Esri.** Es gratis y admite uso comercial citando la fuente (CC BY 4.0). Esri sin cuenta es una de las dos cosas que [impiden cobrar](economics/REVISION_PLAN_ECONOMICO.md). **El satélite de Esri sigue pendiente.**
- **Se cita a OpenStreetMap** en el mapa y en el aviso legal: su licencia lo exige.

**Lo demás**
- **Si se cae un servidor de mapas, la ficha del punto sale igual.** Antes, con Esri caído, no aparecía nunca.
- **La ventana del permiso enseña el precio y las advertencias,** con letra más grande. La frase «Lo tramitas y lo pagas directamente en su web oficial» salía en negro sobre verde oscuro.
- **El contador de permisos solo apunta cotos que existen y tiene un tope por minuto.** Sin cuenta se le podían meter cotos inventados. La privacidad lo explica.
- **Fuera tres interruptores de Ajustes** que prometían avisos que nadie manda. Vuelven cuando se manden.
- **Textos:** ya no dice «se guarda cifrado», que daba a entender más de lo que es, ni que la app avisa de las comarcas nuevas.
- **En el asistente del móvil se puede volver a tocar un teléfono:** solo marca, no llama.
- **Una pieza nueva en el móvil:** `expo-file-system`.

### 1.37f «¿Dónde voy este fin de semana?», en el móvil (rama `feat/finde-movil`)

- **Qué:** la misma pantalla que `/finde` en la web, dentro de «Calendario», en la pestaña **«Este finde»**. Las comarcas de mejor a peor, en palabras y sin porcentajes, con el permiso y el acceso al mapa.
- **El botón del permiso abre el asistente,** en el móvil y también en la web. Antes, en `/finde`, era un enlace suelto.
- **Sin cobertura** enseña lo último que se vio y lo dice. Si ese fin de semana ya pasó, no lo enseña.
- **Un aviso de permiso lleva a «Permisos»,** no al calendario.
- **De paso:** fuera de temporada decía «Pleurotus eryngii» y ahora dice «Seta de cardo».

### 1.37g Navarra: la corrección de la altitud suspende (estudio; la app no cambia)

- **Por qué:** era la condición para abrir Ultzama y Erro.
- **Qué se probó:** la altitud según el clima, *B. aereus* en hayedo cerrado y el suelo lavado por la lluvia. Las reglas se guardaron antes de medir, y el examen se hizo en Baztan y Aralar, que nadie había mirado.
- **Resultado:** quita los ceros (del 67 al 25 % de los sitios), pero acierta qué sitio es mejor 49 de cada 100 veces. Es el tercer intento. **Vía cerrada** ([NAVARRA.md](expansion/NAVARRA.md), apartados 8 y 9).
- **Sin decidir:** abrirla con calendario y permisos, pero sin colorear laderas.

### 1.37h Sierra de Albarracín, montada y oculta (rama `feat/albarracin`)

- **Qué:** relieve, roca, bosque, pastos, permisos, accesos, lugares, heladas y tiempo normal. No sale en la app ([ALBARRACIN.md](expansion/ALBARRACIN.md)).
- **Los permisos:** la guía del parque no da los números de monte. Se sacaron encajando su mapa con la capa oficial: salen 40, los que ellos dicen.
- **La altitud no necesita corrección** y el mapa pone los boletus donde dice el parque.
- **Un fallo nuestro que ha salido:** la seta de cardo vale cero por encima de 1.500 metros, y allí sale más arriba. Está sin corregir, porque cambia las once comarcas.

### 1.37i Limpieza, seguridad y memoria (`4b2f3b4`, `1e78dbb`, `150cd65` y `3ff40ea`, en `dev`)

- **Limpieza:** fuera 16.000 líneas que no se usaban: los guiones de los dos PDF antiguos, estilos, dibujos y las fotos de muestra de Vision. Si se vuelve a evaluar Vision con `eval_species_cv_accuracy.py`, hay que recuperarlas del historial.
- **Memoria:** con once comarcas y 60 calendarios, de 1,50 a 1,37 GB. Las notas del mapa no cambian (0,02 puntos de 100 como mucho).
- **Seguridad:** la sesión del móvil va en la parte cifrada del teléfono; nadie puede cambiarse el correo ni el plan al registrarse otra vez; tope de 20 MB por envío.
- **Previsión:** a más de 15 días se enseña lo habitual y no se pide al servicio del tiempo.

### 1.37j La sesión no caduca mientras se usa, y no se lleva el permiso (rama `fix/sesion-y-versiones`)

- **Por qué:** la sesión duraba 30 días justos aunque se usara a diario. Al caducar, el móvil borraba el PDF del permiso, el nombre, el DNI y los avisos.
- **Ahora se renueva sola** una vez al día mientras se usa, hasta seis meses. Después hay que volver a entrar.
- **Si caduca, lo guardado espera.** Se borra al cerrar sesión, si se borra la cuenta o si entra otra persona. La [privacidad](../../web/privacidad.html) lo dice.
- **Entrar sin cobertura ya no crea una cuenta inventada.** Al estar vacía, borraba los permisos guardados. Ahora dice que hace falta conexión.
- **En la web,** una sesión caducada dejaba de cargar hasta el mapa. Ahora se suelta y sigue.

### 1.37k Nadie se queda con una web vieja (misma rama)

- **Por qué:** el navegador guarda un año los ficheros con `?v=`. Si cambian y el número no, la gente sigue viendo los de antes. Ya había pasado con siete.
- **Qué:** `python3 scripts/bump_static.py` sube el número en todas las páginas, y una prueba falla si se olvida.

### 1.38 El modelo de los boletus funciona igual sin iNaturalist (estudio; la app no cambia)
- **Por qué:** sus condiciones prohíben entrenar modelos comerciales con sus datos, y el modelo congelado aprendió en parte de ellos.
- **Había más dependencia de la que creíamos.** Eran suyas 186 de las 1.088 citas, pero también todos los «días con gente» con que se comparaban.
- **Sin nada suyo acierta lo mismo en el centro:** la temporada, 88 de cada 100, y el año, 68. La regla para darlo por bueno se escribió antes de entrenar.
- **Hay un candidato preparado, sin conectar.** Qué falta para ponerlo: [SIN_INATURALIST.md](meteo/SIN_INATURALIST.md), apartado 5.

## 2. Propuestas

Falta decidirlas. Cada una lleva la prueba que la motiva.

### Ideas nuevas

| | Idea | Para qué |
|---|---|---|
| **I** | **La pregunta del lunes** ([boceto](../bocetos/PREGUNTA_DEL_LUNES.md)) | Saber si la app acierta. Convendría ampliarla al níscalo |
| **J** | **Aviso «esta semana mejora tu zona»** | Traer de vuelta a la gente en temporada. Ya se pueden vigilar fechas; faltaría hacerlo por comarca |
| **L** | **Sacar el permiso desde la app** ([investigación](institucional/PERMISOS_DESDE_LA_APP.md)) | Hechos el botón (1.37b), el asistente (1.37c) y el aviso (1.37d). Falta preguntar a Cesefor si la app puede emitirlos. **Nunca compra sola.** Con el portal de Cesefor y Cameros se cubre la mitad del bosque con permiso |
| **K** | **Menos letra pequeña y menos botones en el móvil** | En el mapa web hay unos 50 textos de menos de 11 puntos y 28 botones pequeños. La cabecera no cabe en 390 puntos de ancho |

### Probado y descartado

- **La regla del níscalo, en los boletus.** Con citas mejora mucho (de 0,66 a 0,77), pero con las cosechas de Soria empeora: 0,19 frente a 0,45 en las semanas (0 es azar). **No se aplica.** Merece otro estudio, porque las dos pruebas se contradicen.

## 3. Repositorio público

Mientras el original sea público, cualquiera puede leer los planes económicos, los documentos internos y los correos de los autores. Al volver a privado, lo que alguien haya copiado ya no se puede retirar.

---
Cifras en `data/validation/boletus_season_study.json`; código en `research/exploracion_2026_12/niscalo_cardo/`.
