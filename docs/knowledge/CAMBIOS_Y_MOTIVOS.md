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

## 2. Propuestas

Nada de esto está hecho. Cada una lleva la prueba que la motiva.

### Arreglar antes de la beta

| | Propuesta | Por qué | Tamaño |
|---|---|---|---|
| **A** | **Dar temporada a los boletus** | La app da a *Boletus edulis* un 81 % en un 15 de mayo típico del Lozoya, más que en octubre (58 %). De 159 citas del centro de España, ninguna es de mayo. La propia app dice «Otoño (sept–nov)». | Pequeño |
| **B** | **Quitar «Confianza Alta» fija** | El calendario la pone siempre en el día de hoy. El 29 de diciembre decía «45 %, Confianza Alta». Se refiere al tiempo medido, pero se lee como «seguro que hay». | Pequeño |
| **C** | **No arrancar en producción sin clave propia** | Si falta el secreto `BOLETARIA_JWT_SECRET`, la app firma las sesiones con una clave de pruebas que está en el código. Con ella se puede entrar como otro usuario. El despliegue solo avisa. | Pequeño |
| **D** | **Limitar los intentos de contraseña** | El inicio de sesión no pone límite de intentos. El inspector del mapa sí. | Pequeño |
| **E** | **Política de privacidad y aviso legal** | No existe ninguna página. Se guardan correos y la ubicación de los setales, así que hace falta antes de invitar a nadie. El texto debería revisarlo un profesional. | Mediano |
| **F** | **Revisar la cifra de heladas** | `/ayuda/modelo` dice que se detecta el 56 % de las heladas. Se midió con la corrección anterior a la actual (`v2.2`), que todavía no se ha examinado. | Pequeño si se quita; mediano si se mide |
| **G** | **Servir la librería del mapa desde la app** | Se descarga de `unpkg.com`. Si ese servicio falla, el mapa no carga: ha pasado en esta revisión. | Pequeño |

**Sobre A.** Multiplicar la nota por la temporada mejora sin tocar nada más: de 0,65 a **0,70** frente a días con buscadores de setas, y de 0,69 a **0,79** frente a días con gente en el campo. Las dos mejoras son claras. En otoño la nota no cambia. Queda decidir cómo cerrar diciembre: solo 4 de las 159 citas son de ese mes.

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
