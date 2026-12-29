# Cambios y motivos

Documento vivo de la rama `feat/niscalo-y-cardo`. Parte del `dev` del 29 de diciembre de 2026 (`b3d05d2`). Recoge **qué se ha cambiado y por qué**, y las propuestas que faltan por decidir. Es la guía para revisar el pull request.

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
- **Qué:** fuera de estas fechas la nota baja a cero, con dos semanas de subida y otras dos de bajada.

| Especie | Temporada |
|---|---|
| *Boletus edulis* | 15 de junio a 30 de noviembre |
| *Boletus pinophilus* | 1 de mayo a 30 de noviembre |
| *Boletus aereus* | 15 de mayo a 30 de noviembre |
| *Boletus reticulatus* | 1 de mayo a 15 de noviembre |

- **Motivo:** la app daba a *edulis* un 81 % en un 15 de mayo típico del Lozoya, más que en octubre (58 %). De 159 citas del centro de España, ninguna es de mayo.
- **Resultado:** frente a días con buscadores de setas, de 0,65 a **0,70**; en *edulis*, de 0,63 a **0,73**. Frente a días con gente en el campo, de 0,69 a **0,78**. **En temporada alta la nota no cambia.**
- **Lo que cuesta:** 9 de las 402 citas reales del centro caen fuera y ahora saldrían con un 0 %. Los setales propios siguen subiendo la nota de su dueño.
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

## 2. Propuestas

Falta decidirlas. Cada una lleva la prueba que la motiva.

### Arreglar antes de la beta

| | Propuesta | Por qué | Tamaño |
|---|---|---|---|
| **E** | **Política de privacidad y aviso legal** | No existe ninguna página. Se guardan correos y la ubicación de los setales, así que hace falta antes de invitar a nadie. El texto debería revisarlo un profesional. | Mediano |
| **F** | **Revisar la cifra de heladas** | `/ayuda/modelo` dice que se detecta el 56 % de las heladas. Se midió con la corrección anterior a la actual (`v2.2`), que todavía no se ha examinado. | Pequeño si se quita; mediano si se mide |
| **G** | **Servir la librería del mapa desde la app** | Se descarga de `unpkg.com`. Si ese servicio falla, el mapa no carga: ha pasado en esta revisión. | Pequeño |

### Ideas nuevas

| | Idea | Para qué |
|---|---|---|
| **H** | **«¿Dónde voy este fin de semana?»** Una pantalla de inicio con las 8 comarcas ordenadas, una frase por cada una y si se puede recoger | Es la pregunta real del setero. Hoy hay que ir comarca por comarca. Letra grande y sin mapa |
| **I** | **La pregunta del lunes** ([boceto](../bocetos/PREGUNTA_DEL_LUNES.md)) | Saber si la app acierta. Convendría ampliarla al níscalo |
| **J** | **Aviso «esta semana mejora tu zona»** | Traer de vuelta a la gente en temporada. Ya se pueden vigilar fechas; faltaría hacerlo por comarca |
| **K** | **Menos letra pequeña y menos botones en el móvil** | En el mapa web hay unos 50 textos de menos de 11 puntos y 28 botones pequeños. La cabecera no cabe en 390 puntos de ancho |

### Probado y descartado

- **La regla del níscalo, en los boletus.** Con citas mejora mucho (de 0,66 a 0,77), pero con las cosechas de Soria empeora: 0,19 frente a 0,45 en las semanas (0 es azar). **No se aplica.** Merece otro estudio, porque las dos pruebas se contradicen.

## 3. Repositorio público

Mientras el original sea público, cualquiera puede leer los planes económicos, los documentos internos y los correos de los autores. Al volver a privado, lo que alguien haya copiado ya no se puede retirar.

---
Cifras en `data/validation/boletus_season_study.json`; código en `research/exploracion_2026_12/niscalo_cardo/`.
