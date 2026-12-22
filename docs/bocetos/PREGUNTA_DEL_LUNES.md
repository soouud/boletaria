# Boceto: la pregunta del lunes

2026-12-22. **Es un boceto: la app no ha cambiado.** Abre `pregunta_del_lunes.html` en el navegador y toca las respuestas. No guarda nada y sus cifras son inventadas.

![Las cuatro pantallas](pregunta_del_lunes.png)

## Para qué sirve

Saber si la gente encontró boletus o no, sin pedir ubicación ni recorridos. La app hoy no tiene forma de saber cuándo se equivoca. El razonamiento está en [HALLAZGOS_FALSOS.md](../knowledge/ai-ip/HALLAZGOS_FALSOS.md).

## Cómo funciona

1. **¿Saliste a por boletus la semana pasada?** Sale al abrir la app el primer día a partir del lunes, solo en temporada. Tres respuestas, y «No volver a preguntarme».
2. **¿Por qué zona?** Solo la comarca. Primero las favoritas y la última usada.
3. **Permiso,** solo la primera vez. Las dos opciones se ven igual y ninguna viene marcada.
4. **Algo a cambio:** cómo le fue a la gente en esa comarca, si contestaron 20 personas o más. A quien encontró se le ofrece guardar el sitio en su mapa privado.

A partir de la segunda semana son **dos toques**.

## Decisiones de diseño

- **«La semana pasada» y no «el fin de semana»:** mucha gente jubilada sale entre semana.
- **Pensado para gente mayor:** letra de 16 a 25 puntos, botones de 56 o más de alto y una sola pregunta por pantalla.
- **Quien dice que no al permiso ve el mismo resultado.** No se castiga.
- **Sin notificaciones** para empezar. Se ve al abrir la app.
- Usa los colores de `mobile/src/theme.ts` y encaja en `BottomSheetModal`, que ya existe.

## Lo que hay que decidir

| Duda | Mi propuesta |
|---|---|
| **¿Enseñamos «6 de cada 10 encontraron»?** Es el premio por contestar, pero alguien podría mentir para que no vaya gente a su comarca | Enseñarlo en la beta y comparar. Si se nota, dar solo un resumen al final de la temporada |
| ¿Solo boletus? | Sí. Es lo único que predice la app |
| ¿Y si salió por dos zonas? | En la beta, que conteste por la principal |

## Qué falta para construirlo

- Una tabla de respuestas con persona, comarca, semana y resultado, sin coordenadas.
- El permiso en Cuenta, con borrado de lo ya enviado al retirarlo.
- El recuento por comarca y semana, que no devuelve nada con menos de 20 personas. Para que no se deduzca una respuesta al ver cambiar la cifra, conviene actualizarlo una vez al día.
- La pantalla en el móvil y en la web.

**Qué medir en la beta:** cuánta gente contesta, y si dejan de hacerlo con las semanas.
