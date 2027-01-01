# Sacar el permiso desde Boletaria: qué se puede hacer

1 de enero de 2027. Investigación. **Hechos los caminos A, el enlace exacto, y B, el asistente** (ramas `feat/enlaces-permisos` y `feat/asistente-permisos`). Lo demás, no. Pone al día el [plan del 25 de diciembre](PLAN_INTEGRACION_COTOS_Y_MICOCYL.md), que sigue siendo la base. Aquí va lo nuevo: los portales mirados uno a uno y lo que ha pasado fuera.

## 1. En corto

1. **No hace falta un asistente que compre solo.** Muse, el de Meta, ya lo hace y [está en España desde el 7 de diciembre](https://about.fb.com/news/2026/12/meet-muse-your-personal-ai-agent-now-in-the-eu/). Competir con él en comprar no tiene sentido.
2. **Lo difícil no es pagar: es saber qué permiso hace falta, en qué zona y qué día.** Eso lo sabemos nosotros y Muse no.
3. **Se puede empezar ya, sin pedir permiso a nadie:** un toque que abra el formulario exacto, con tus datos a mano, y que guarde el permiso al volver.
4. **Hay una vía oficial para emitirlos nosotros:** los puntos privados de expedición de Micocyl. Hay que preguntar si admiten una app.
5. **No es un negocio.** Son unos 50 céntimos por permiso. Vale porque hace que la gente vuelva a la app.

## 2. Lo que decía el plan, ¿sigue en pie?

El plan descarta un agente que entre en las webs y compre por el usuario. **La conclusión es buena, pero uno de sus motivos ha caducado.**

| Motivo | ¿Hoy? |
|---|---|
| Los bancos españoles lo bloquean | **Ya no es tan claro.** [Santander con Mastercard](https://www.santander.com/es/sala-de-comunicacion/notas-de-prensa/2026/03/santander-y-mastercard-completan-el-primer-pago-real-ejecutado-por-un-agente-de-ia-en-europa) y [BBVA con Visa](https://www.bbva.com/es/innovacion/bbva-completa-su-primera-transaccion-iniciada-por-un-agente-de-ia-junto-a-visa/) hicieron en 2026 pagos reales con un agente, de momento como prueba. Y si quien paga está delante, aprueba en la app de su banco |
| Habría que manejar tarjetas y DNI ajenos | **Sí,** si lo hace nuestro servidor. **No,** si lo hace el móvil del usuario |
| Un fallo nuestro puede ser su multa | **Sí.** Una fecha o un coto equivocados los paga él |
| Estropearía la relación con Cesefor y los ayuntamientos | **Sí. Es el motivo que más pesa.** En Estados Unidos, [Amazon llevó a los tribunales a Perplexity](https://www.engadget.com/2230471/) por un agente que compraba en su web, y sigue sin cerrarse |
| Cada pueblo tiene su web | **Menos de lo que parecía** (apartado 3) |

## 3. Los portales, uno a uno

Hectáreas de bosque con permiso en las once comarcas, según dónde se vende. Se han abierto las páginas; no se ha comprado nada.

| Dónde se vende | Bosque | Qué pide | ¿Enlace directo? |
|---|---|---|---|
| **Portal de Cesefor** (`permisos.micologiacyl.es`) | **40 %** | NIF, nombre, apellidos, teléfono o correo, código postal del padrón, fecha y modalidad. Lo manda en PDF o por SMS | **Sí,** al formulario de cada coto |
| **Cuatro webs de Cameros,** muy parecidas entre sí | **12 %** | Nombre y DNI de cada persona, matrícula, código postal, correo y teléfono | **Sí, al día,** en El Rasillo y Nieva. En Cebollera, a la lista de zonas: la app no sabe cuál toca. En Viniegra, a la página de la venta |
| Pinares de Urbión | 16 % | Tienda propia | **Sí,** a «Licencias» |
| Valsaín | 6 % | Central de reservas del Estado | **Sí,** a los pasos para pedirlo |
| Rascafría, Miraflores, Pedriza y Ortigosa | 5 % | Cada una la suya | **Sí,** a su página de compra |
| **Sin venta por internet, o no se sabe** | **21 %** | Ayuntamiento, bar o tienda | Teléfono y horario |

**Dos cosas que no sabíamos:**
- **Montes de Soria ya vende por el portal de Cesefor.** Con un solo sistema se llega al 40 % del bosque con permiso.
- **En Cameros, el enlace puede llevar la fecha puesta,** pero solo para hoy y los cinco días siguientes. Con otro día sale una página de error.

Hasta el 1 de enero, la app mandaba a páginas más generales y la ficha del punto no tenía botón.

## 4. Cinco caminos

| | Qué es | Qué hace falta | Veredicto |
|---|---|---|---|
| **A. El enlace exacto** | «Sacar el permiso» abre el formulario de ese coto y, donde se pueda, de ese día | Nada. Son enlaces | **Hecho** |
| **B. El asistente que prepara** | Recolector+ dice qué permiso es, cuánto cuesta y para qué día. En el móvil rellena nombre y DNI, guardados solo en el teléfono. **El usuario revisa y paga en la web oficial.** Al volver, guarda el PDF | Era el «Paso 1» del plan. Falta probarlo en un teléfono | **Hecho.** Rellena en Cesefor, Cebollera, El Rasillo, Nieva y Rascafría |
| **C. Punto de expedición** | Boletaria emite el permiso de Micocyl. [Su web](https://www.micocyl.es/puntos-privados) deja cobrar hasta 1 € por la gestión | Pedir el alta y saber si vale para una app. Hoy son bares y tiendas | **Preguntar,** cuando la app sea pública |
| **D. Estar dentro de Muse** | Un «conector»: quien pregunte a Muse por un permiso recibe nuestra respuesta. [Meta los admite de otras empresas](https://gobignews.com/ai/meta-opens-muse-connectors-to-developers) y los revisa antes | Ser públicos y decidir qué se da gratis | **Más adelante.** Sería publicidad, no ingresos |
| **E. Un agente propio que compre** | Nuestro Muse | Tarjetas, DNI, reclamaciones y el enfado de los gestores | **No** |

**Fuera se hace como en C.** En Suecia, [iFiske](https://www.ifiske.se/en/fishing-permit-hedeviken.htm) vende permisos de pesca solo de las asociaciones que se apuntan. El permiso queda en la app y el guarda lo comprueba con un código.

## 5. Cómo sería el asistente (B)

> **Tú:** quiero ir el sábado a El Rasillo.
>
> **Recolector+:** Necesitas el permiso de El Rasillo: 5 € por persona y día, y 3 kg como mucho. Solo hay 25 al día. **[Sacar el permiso para el sábado]**
>
> *(Se abre la web oficial en ese día, con tu nombre y tu DNI escritos. Lo revisas y pagas.)*
>
> *(Al volver, adjuntas el PDF y queda en «Permisos».)*

**Reglas que no se saltan:**
- **Nunca pulsa «pagar»** ni lee la tarjeta.
- **El DNI no llega a Boletaria:** solo a la web oficial, y cuando se toca el botón.
- **Si no está claro qué permiso es, no abre nada:** dice a quién llamar.
- **Avisa de las trampas:** lunes y martes en La Rioja, imprimirlo en Erro, otro coto al cruzar la raya.

**Falta saber** qué zona de Cebollera es cada trozo del mapa: su web las describe con palabras, no con un plano que se pueda bajar.

## 6. El dinero

| Por cada permiso emitido como punto de expedición | |
|---|---|
| Lo que deja cobrar Micocyl | 1,00 € |
| Sin IVA | 0,83 € |
| La pasarela, por cobrar 6 € | −0,34 € |
| **Queda** | **0,49 €** |

La red de Micocyl [expidió 23.000 permisos en 2026](https://www.micocyl.es/noticias/micocyl-expide-ya-23000-permisos-en-2026-frente-los-15300-del-ano-pasado-mientras-la-red). Con uno de cada veinte serían **unos 560 € al año**, sin contar el soporte. No sostiene la app. Lo que puede sostenerla es que quien saca aquí su permiso siga usándola: hacen falta 143 clientes.

## 7. Orden que propongo

1. ✅ **A, hecho.** Los enlaces están cambiados, y `scripts/check_permit_links.py` comprueba que siguen abriendo el coto que toca.
2. ✅ **B, hecho** para el portal de Cesefor, tres webs de Cameros y Rascafría. **Queda probarlo en un teléfono, con una compra de verdad.**
3. **En la beta:** ver cuánta gente toca el botón y cuánta vuelve con el permiso guardado. **Se sigue si vuelve al menos una de cada tres.**
4. **Con la app pública: C.** Una pregunta a Cesefor, con esas cifras en la mano.
5. **D,** solo si alguien llega preguntando por ello.

## 8. Lo que no se ha podido comprobar

- **El paso de pago de cada web.** Para verlo hay que comprar un permiso de verdad.
- **Si la página oficial se abre bien dentro de la app.**
- **La vuelta desde la app del banco** al pagar dentro de Boletaria.
- **Las condiciones completas** de los puntos de expedición y de los conectores de Muse.
- **Muse con permisos de setas.** No se ha probado. Su funcionamiento se ha leído sobre todo en prensa.
- **El aviso legal de Cesefor** no dice nada de enlazar ni de rellenar. Antes de B conviene que lo mire un abogado.
