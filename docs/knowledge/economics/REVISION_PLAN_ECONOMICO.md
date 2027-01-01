# Revisión del plan económico

> **El plan vigente es [este PDF](../pdfs/Boletaria_06_Plan_de_Negocio.pdf) y sus cuentas están en [PLAN_NUMEROS.xlsx](PLAN_NUMEROS.xlsx)** (1-1-2027). Los de los apartados 1, 3 y 7 no contaban autónomo, gestoría, seguro ni el pase de 90 días. Las decisiones de este documento siguen vigentes.

Diciembre de 2026. Documento interno. **Los planes y precios acordados ya están reflejados en las páginas web** para el lanzamiento de otoño de 2027; el cobro y los límites comerciales del código siguen en preparación (ver apartado 4).

Revisa `web/negocio.html`, `web/planes.html`, `MARKET_AND_VIABILITY.md` y `SEASONALITY_AND_UNIT_ECONOMICS.md`. El detalle y las fuentes están en los anexos: [competencia](anexos_2026-12/COMPETENCIA.md), [costes](anexos_2026-12/COSTES.md) y [clientes institucionales](anexos_2026-12/INSTITUCIONAL.md).

**Fiabilidad de los datos.** Los precios de Google Cloud se leyeron en su página oficial. Los de la competencia, Supabase, Open-Meteo y las cifras de permisos vienen de extractos del buscador. **Hay que abrir cada página antes de publicar una cifra.**

---

## 1. Lo decidido

Decisiones de diciembre de 2026, tras leer la primera versión de esta revisión:

| Tema | Decisión |
|---|---|
| **Tipo de proyecto** | Individual, al margen del trabajo principal. Sin empleados. Objetivo: **no perder dinero**; lo que sobre es bienvenido |
| **Calendario** | Beta en primavera de 2027 con gente conocida. **Lanzamiento en otoño de 2027** |
| **Planes** | Gratis y un solo Pro, más Fundadores a 29 €, pase de 90 días a **24,90 €** y prueba con guías. **Ya están en las páginas** |
| **Precio de Pro** | **44,90 € al año.** El producto y el diseño lo sostienen, y para el lanzamiento habrá app móvil, más especies y más provincias |
| **Cuenta institucional** | Gratuita al principio |
| **Vision** | Va a producción con un aviso en cada predicción |
| **Posicionamiento** | No es una app para consultar cotos. La diferencia es la predicción, el agente, Vision, los mapas y el cuidado del producto |

### Lo que sale de esas decisiones

1. **No perder dinero está al alcance.** Con 62 clientes a 44,90 € se paga la infraestructura de un año, sin contar alta, seguro ni gestoría.
2. **2027 se cubre con unos 49 fundadores.**
3. **Ya no hacen falta 298.000 € ni un equipo.** Esa parte del plan para inversores sobra.
4. **Hay un obstáculo para cobrar por Vision que no es técnico: la licencia** (apartado 4).

---

## 2. Qué se usa de verdad

| El plan de negocio dice | La realidad en el código |
|---|---|
| Amazon: Fargate, S3, CloudFront y base de datos RDS | **Google Cloud Run**, región de Madrid |
| Cloudflare R2 para los mapas | No existe; los mapas los genera la propia app |
| Modal o RunPod con tarjeta gráfica para las fotos | No existe; Vision no funciona en la nube |
| Base de datos cifrada | **Supabase**, desde esta rama. Antes, solo para entrar con usuario |
| 50 y 200 consultas al mes en Pro y Pro+ | El código da **30 y 60** |
| 3 consultas al mes en Gratis | El código da **0** |
| — | Tope de **30 consultas a Gemini al día para todos los usuarios juntos** |

No he visto la cuenta de Google, solo los archivos de despliegue. La página de facturación dirá qué está encendido y cuánto cuesta. **La comprobación más útil que puedes hacer es mirarla.**

El único Amazon que aparece son descargas de datos públicos (el histórico del tiempo). Eso no se paga y no hay que tocarlo.

---

## 3. Cuánto cuesta

**Al mes, ya cobrando**, sin IVA, comisiones, seguro, gestoría ni sueldos:

| Usuarios activos | Apagándose cuando nadie entra | Siempre una instancia lista |
|---|---|---|
| 100 | 134 € | 168 € |
| 1.000 | 140 € | 172 € |
| 10.000 | 245 € | 258 € |

Supone cuatro visitas por persona al mes, porque no hay datos reales de uso. En la beta gratuita sale por unos 26 € al mes.

**En qué se va:** Open-Meteo de pago (unos 85 €), Cloud Run (hasta 34 €), Supabase (22 €), la conexión del dominio (16 €) y la cuota de Apple (7 €). La inteligencia artificial del chat apenas pesa: menos de un céntimo por consulta.

**Cómo bajarlo:**
- **Facturar por petición** en lugar de tener el procesador siempre asignado. Con una instancia siempre lista, pasa de 86 a 23 € al mes. Es cambiar una opción.
- **Quitar la dependencia del archivo de Open-Meteo.** Baja su plan de 85 a 25 €. Parte del trabajo está hecho en esta rama, que ya trae el histórico de 2016 a 2025.
- Poner una **alerta de presupuesto**. Un ataque o un fallo podría costar unos 900 € al mes.

**Un coste que sube:** la memoria. Al consultar varias especies y fechas, una copia local pasó de los 2 GB configurados. Hay que contar con 4 GB.

---

## 4. Lo que impide cobrar hoy

| Problema | Por qué impide cobrar | Arreglo |
|---|---|---|
| **Los datos de los usuarios se borraban** al apagarse la máquina, también el plan pagado | Nadie paga por algo que se pierde | **Hecho en esta rama.** Falta activarlo en vuestro proyecto |
| **Open-Meteo gratuito** | Sus condiciones excluyen las apps con suscripción | Contratar el plan comercial antes del primer cobro |
| **Satélite de Esri** como fondo por defecto, sin cuenta | Uso comercial dudoso | Poner por defecto la foto aérea del IGN, gratis si se cita |
| **Licencia del modelo base de Vision** | **No permite uso comercial.** Detalle debajo de esta tabla | Pedir permiso a sus autores, o entrenar con un modelo base y unas fotos que permitan uso comercial |
| **Vision** no estaba en la nube | Sin el modelo, la app respondía según el color de la foto | **Hecho en esta rama**: servicio aparte y aviso siempre visible. Falta desplegarlo con vuestro modelo |
| **Calibración personal** sin efecto | Igual | **Hecho en esta rama** |
| Sin política de privacidad ni permiso para usar las fotos | Obligación legal | Redactarla con un profesional |

### La licencia de Vision, en detalle

La [licencia BSD de FungiTastic](https://github.com/BohemianVRA/FungiTastic/blob/main/LICENSE) permite uso comercial, pero **es la del código del repositorio**. Vision no usa ese código: usa los **pesos** del modelo, que se publican aparte.

| Qué | Licencia | Dónde |
|---|---|---|
| Código de FungiTastic | BSD, permite uso comercial | Su `LICENSE`, leído |
| **Pesos del modelo** | CC BY-NC 4.0, no comercial | [Hugging Face](https://huggingface.co/BVRA/convnext_base.in1k_ft_fungitastic_224), según el buscador |
| Fotos de FungiTastic | CC BY-NC-SA 4.0, no comercial | [Kaggle](https://www.kaggle.com/datasets/picekl/fungitastic), según el buscador |
| Proyecto anterior de los mismos autores | BSD para el código; datos y **modelos**, «only for non-commercial research purposes» | [README de DanishFungi](https://github.com/BohemianVRA/DanishFungiDataset), leído |

El último dice lo mismo que se deduce de los otros: que la licencia BSD no alcanza a los modelos. También dice «research», así que ni una beta gratuita está claramente cubierta. **Escribid a los autores antes de la beta.** No soy abogado; si la respuesta es ambigua, consultadlo.

**Borrador del correo:**

> Dear authors,
>
> We are building a small app for mushroom enthusiasts in Spain. For photo identification we trained a light classifier head on top of `BVRA/convnext_base.in1k_ft_fungitastic_224`. The app always warns users not to rely on it to decide whether a mushroom is edible.
>
> The code is BSD licensed, but the model card says CC BY-NC 4.0. We plan a free private beta in spring 2027 and a paid plan from autumn 2027.
>
> 1. Is a free private beta acceptable under the current licence?
> 2. Would you grant a commercial licence for these weights, and on what terms?
>
> We would credit your work in the app. Thank you.

**El plan B es asumible.** Vision es una capa pequeña sobre un modelo base, y entrenarla tardó 27 segundos una vez extraídos los datos de las fotos. Se puede repetir sobre un modelo base general con licencia abierta y solo con fotos CC0 y CC BY. Lo que no sé es cuánto acierto se pierde: hay que probarlo, y conviene hacerlo este invierno aunque contesten que sí.

### Lo que la página promete y el código aún no hace

| La página dice | El código |
|---|---|
| Gratis: mapa detallado de **una** comarca | Da las ocho, con todo el detalle de hoy |
| Gratis: nivel y tendencia por comarca | No existe: los días siguientes salen de la serie histórica |
| Gratis: cuántos sectores buenos hay | No existe |
| Gratis: 5 consultas de bienvenida | 0: el chat está cerrado en ese plan |
| Gratis: 3 fotos de bienvenida en Vision | 5 fotos **al día**, todos los días |
| Gratis: 7 días de Pro cuando se elija | No existe |
| Pro: 50 consultas al mes | 30, con un tope de 30 al día para todos los usuarios juntos |
| Pro, pase y Fundadores | **No existe ningún sistema de cobro** |
| GPX y mapas sin conexión | Por hacer, y así lo dice la página |

Nada de esto afecta a la beta. Sí tiene que estar antes de septiembre.

Los detalles técnicos están en [`TAREAS_COLABORADOR.md`](../meteo/TAREAS_COLABORADOR.md), punto 0 bis.

---

## 5. La competencia

| App | Precio | Qué ofrece |
|---|---|---|
| **Sporas** | 4,99 €/mes o 44,99 €/año | Toda la Península, 22 especies, 15 días, cotos con precio, GPX |
| **Mykko** | Gratis; setales sueltos a 0,99–2,49 € | Cotos y lluvia de 30 días gratis. Cubre Guadarrama y Soria |
| **Cotos de setas** | Gratis | Mapas y venta de permisos. **También trabaja con ayuntamientos** |
| **Bolets.app** | Gratis | Mapa con previsión en Cataluña |
| **Mushways** (Francia) | 24,99 €/año por departamento; 49,99 € todo el país | Previsión |
| **Champi** (Francia) | 39,99 €/año por región | 16 especies |
| **Wikiloc** | 19,99 €/año | Rutas. Es la referencia de precio en la montaña española |

**En qué ganáis:** relieve en 3D, un chat que entiende el sitio y la fecha, zonas prohibidas e incendios descontados del resultado, y afluencia. No he visto nada de eso en los demás.

**En qué perdéis:** territorio (4 provincias frente a toda la Península), especies (4 frente a 22), días de previsión y app publicada en las tiendas.

**Mi lectura.** El 3D llama la atención, pero no creo que sea el motivo para pagar. Lo que creo que vale dinero es **no perder el viaje y no llevarse una multa**. Lo segundo ya lo hacéis mejor que nadie que haya visto; lo primero aún no está demostrado ([tesis del modelo](../meteo/TESIS_MODELO.md)).

---

## 6. ¿Tienen sentido los planes?

| Plan actual | Opinión |
|---|---|
| **Gratis** | Sí. Añadiría **permisos, prohibiciones y cierres completos, siempre gratis** |
| **Pro**, 44,90 €/año | Sí. Precio decidido |
| **Pro**, 8,99 €/mes | No. Casi el doble que Sporas, y anima a pagar octubre y marcharse |
| **Pro+**, 99 €/año | **No.** El GPX y los mapas sin conexión no existen, y pocos agotarán 50 consultas. Cuesta el doble que Sporas |
| **Guía**, 199 €/año y 6 % | Todavía no. Es otro negocio: cobros, devoluciones, datos de DNI y seguros |

### Los planes acordados

| Plan | Precio, IVA incluido | Qué incluye |
|---|---|---|
| **Gratis** | 0 € | Permisos, prohibiciones y cierres; estado y tendencia por comarca; mapa detallado de una; setales sin límite; 7 días de Pro para probar |
| **Pro** | **44,90 €/año** | Previsión a 10 días, agente, Vision, afluencia, capa personal, setales sin límite, avisos |
| **Fundadores** | **29 €/año**, primera temporada y plazas limitadas | Lo mismo que Pro. Mantienen el precio mientras renueven |
| **Pase de temporada** | **24,90 € por 90 días**, sin renovación | Lo mismo que Pro |
| **Guía** | Prueba con 3 a 5 guías, sin cuota | Publicar salidas; comisión solo si hay cobro |

### El plan Gratis: decidido, para que invite a pagar

**Aprobado el 22-12-2026 y ya en las páginas. El código todavía no lo cumple** (lista en el apartado 4).

**La app regala hoy lo más valioso y esconde lo que engancharía.** Quien no paga ve el mapa de hoy entero y con todo el detalle: el sitio exacto. Con eso puede salir al campo sin volver a pensar en Pro. En cambio, no puede probar el agente ni ver qué días vienen.

**La previsión a 2 días tampoco convenía.** Quien la mira el jueves ya tiene el sábado, que es justo cuando se decide pagar.

**La regla:** Gratis dice **si** merece la pena salir. Pro dice **dónde y qué día**.

| | Antes en la página | Gratis | Pro |
|---|---|---|---|
| Permisos, prohibiciones y cierres | Completos | **Completos, siempre** | Igual |
| Estado de hoy | Mapa con todo el detalle | **Nivel por comarca**, y el mapa detallado en **una comarca** a elegir | Todas |
| Próximos días | +2 días con detalle | **Solo la tendencia** de la comarca: mejora, sigue igual o empeora | 10 días, sector a sector |
| Mejores sectores | No se ven | **Cuántos hay, sin decir dónde**: «7 sectores en buen momento en Lozoya» | Cuáles son |
| Recolector+ | 3 consultas al mes | **5 de bienvenida**, una sola vez | 50 al mes |
| Vision | No | **3 fotos de bienvenida**, con su aviso | Incluido |
| Setales y diario | 5 | **Sin límite** | Sin límite, y el mapa se ajusta a ellos |
| Probar Pro | No existe | **7 días gratis, cuando la persona quiera** | – |

**Por qué cada cambio:**
- **Los 7 días los elige la persona.** Si empiezan al registrarse en julio, se gastan sin setas. Sin tarjeta y sin cobro automático.
- **Setales sin límite.** Guardarlos no cuesta casi nada, quien tiene su diario aquí no se va, y necesitamos sus hallazgos para mejorar el modelo. Lo que se paga es que el mapa aprenda de ellos.
- **Consultas de bienvenida y no mensuales.** Quien pregunta una vez al mes nunca llegaría al límite.
- **La seguridad y la ley no se cobran.** Avisar de una prohibición solo a quien paga dañaría la confianza, y también con ayuntamientos.

**Dos límites que respetaría:**
- El número de sectores que se enseña tiene que ser el real. Si no hay ninguno, se dice: esa sinceridad es lo que hará creíble el aviso bueno.
- No vender Pro como «encontrarás setas» mientras el modelo no lo haya demostrado.

**Cómo saber si funciona:** en la beta, mirar cuántas personas de Gratis activan los 7 días y cuántas dirían que sí a 44,90 € al acabarlos. Con menos de 100 personas, preguntarles vale más que el porcentaje.

**Mi opinión sobre los 44,90 €.** Prefería 39 €, y el argumento del producto me parece válido: en una afición, el gusto y la confianza también se pagan. Es el mismo precio que Sporas, así que el día del lanzamiento la comparación será directa. Se sostiene si ese día están la app móvil, las especies y las provincias nuevas. Si alguna se retrasa, alargaría Fundadores en vez de bajar el precio.

**Cobrad por la web siempre que podáis.** De 44,90 € quedan unos 36 € por la web y unos 32 € por la tienda de apps.

**Cuándo recuperar un plan superior:** cuando existan el GPX y los mapas sin conexión, y uno de cada diez clientes pida algo que no tiene.

---

## 7. Las previsiones

### Supuestos que cambiaría

| Supuesto del plan | Referencia encontrada | Usaría |
|---|---|---|
| Paga entre el 6,5 y el 8,2 % de los registrados | Mediana 2,1 % sobre descargas; AllTrails, 4 % como mucho | 3,5 % (de 2 a 5 %) |
| Renueva el 56 % | Mediana 28 %; 36 % en los anuales baratos | 36 % (de 28 a 45 %) |
| Captar a un cliente cuesta 12 € | Sin referencia pública | Medirlo |
| 155.000 registrados en el año 3 | Champi, con toda Francia: más de 10.000 descargas en Android | De 25.000 a 60.000 |
| 145 entidades de pago | Unos 20 titulares de cotos en las 8 comarcas | **0 hasta firmar la primera** |

### Qué pasa al cambiarlos

Con el modelo del repositorio, costes corregidos y sin entidades:

| Año 3 | Clientes | Ingresos | Caja acumulada en tres años |
|---|---|---|---|
| Plan publicado | 8.191 | 217.000 € | −214.000 € |
| El mismo, con conversión y renovación de mercado | 3.260 | 91.000 € | −422.000 € |

La página habla de 8.680 clientes y de caja positiva en el año 3. **No he podido reproducir ninguna de las dos cosas** con el modelo del repositorio.

### Las cuentas de un proyecto individual

**Gasto de 2027:** unos 1.030 €. Son siete meses de beta a 26 € y cinco meses cobrando a 170 €.

**Gasto de un año completo:** unos 2.000 €. Baja a unos 1.300 € al dejar de depender del archivo de Open-Meteo.

**Clientes necesarios para no perder dinero en un año completo:**

| Gasto | A 44,90 € | Solo fundadores, a 29 € |
|---|---|---|
| Infraestructura reducida (110 €/mes) | 41 | 63 |
| **Infraestructura actual (170 €/mes)** | **62** | **96** |
| Con 100 €/mes más de gastos fijos | 99 | 153 |
| Con 300 €/mes más | 172 | 266 |

**La línea que más puede cambiar no es la nube.** Es darse de alta para facturar, el seguro de responsabilidad civil y la gestoría. No tengo esas cifras: pide presupuesto a una gestoría contando que ya tienes un trabajo. **Cada 100 € al mes son unos 37 clientes más.**

**¿Cuánta gente hay que atraer?** Si paga el 3,5 %, 62 clientes son unos 1.800 registrados. Si paga el 2,1 %, unos 3.000.

**Tres años**, con 34.000 registrados en total (hipótesis mía), pase a 24,90 € y sin contar alta, seguro ni gestoría:

| Escenario | Clientes en el año 3 | Ingresos del año 3 | Lo que queda en tres años |
|---|---|---|---|
| Prudente (2,1 % paga, 28 % renueva) | 425 | 10.100 € | 4.700 € |
| Central (3,5 % y 36 %) | 733 | 17.200 € | 13.000 € |
| Bueno (5 % y 45 %) | 1.089 | 25.400 € | 22.500 € |

«Lo que queda» son ingresos ya ganados menos infraestructura y 5 € por captar a cada cliente. **El primer año sale en negativo en los tres casos**, entre 500 y 1.400 €: es lo que puede costar intentarlo. Los clientes de Fundadores, a 29 €, bajan un poco estas cifras.

---

## 8. Cuenta institucional

**Sí, con el nombre de «Coto verificado» y gratis.** El titular confirma sus límites y publica sus cierres. La app gana lo que más necesita: datos correctos y firmados.

- **A quién:** a quien emite el permiso. Primero Rascafría, Miraflores, Lozoya y El Tiemblo. Montes de Soria, Pinares de Urbión y Cesefor, después y como colaboradores.
- **Qué no hacer:** vender permisos. Ya lo hacen Micocyl, Montes de Soria y «Cotos de setas».
- **Los 1.800 € al año no son para un pueblo.** Con permisos de unos 5 €, necesitaría vender 360 solo para pagarnos.
- **Precio posterior, si alguien lo pide:** 290 € al año por municipio y de 900 a 1.800 € para entidades con muchos montes. Es una opinión, sin comparables claros.
- **En el plan económico: 0 €** hasta el primer contrato.
- **Antes de cobrar a una administración**, que un abogado revise la contratación, la seguridad exigida y la protección de datos.

El dosier está en [`docs/knowledge/institucional/`](../institucional/). **No lo enviaría aún:** hay que construir los avisos del titular y la ficha con QR, abrir la app al público y completar los datos de contacto.

---

## 9. Qué corregir (estado)

**En la página de inversores (`web/negocio.html`):** ✅ **ya aplicado** en la rama: se retiraron «métricas auditadas», las 145 entidades B2B, «aprendizaje federado», «coordenadas cifradas», la ronda de 298.000 € y los 25 M€ sin fuente; se dejó constancia de que Vision está preparado pendiente de despliegue y licencia, y se retiró el PDF obsoleto `web/docs/boletaria_plan_negocio.pdf`.

**En `scripts/generate_business_plan.py`:** ✅ **hecho** (1-1-2027). Escrito de nuevo, con las cuentas de la hoja.

**En `unit_economics_model.py`:** suelo fijo de 210 a 85 €; cálculo por usuario de 0,022 a 0,006 €; Open-Meteo a 99 $ desde el primer cobro; consulta de 0,0078 a 0,002 €; una sola tabla de precios. La lista completa está en [costes, apartado 3](anexos_2026-12/COSTES.md).

**En el código:** igualar los cupos de consultas con lo que promete la página, y subir el tope diario de Gemini antes de tener clientes.

---

## 10. En qué orden

| Cuándo | Producto | Dinero |
|---|---|---|
| **Enero a marzo de 2027** | Activar Supabase y desplegar Vision con su aviso. Modelo: época y año ([tesis, fases 1 a 3](../meteo/TESIS_MODELO.md)). Resolver la licencia de Vision | Mirar la factura de Google. Consultar con una gestoría |
| **Abril a junio: beta** | 20 a 50 personas conocidas. **Aprovechar los boletos de primavera** para las primeras salidas con y sin setas. Medir cuántos vuelven solos | No se cobra |
| **Julio y agosto** | Especies y provincias nuevas. App móvil en las tiendas | Contratar Open-Meteo. **Abrir Fundadores en agosto** |
| **Septiembre: lanzamiento** | Temporada completa y piloto con tres cotos | Pro a 44,90 € |
| **Enero de 2028** | Publicar cuánto acertó el modelo | Decidir con datos propios |

**Lo que no puede faltar en septiembre:** los datos en Supabase, la licencia de Vision resuelta, una política de privacidad y Open-Meteo de pago. Si faltan las especies o las provincias, se puede lanzar igual con Fundadores.

---

## 11. Cómo contarlo

La idea central no es «sabemos dónde están los cotos». Es **«sabemos cómo está el monte hoy, y te lo explicamos»**. Los permisos van dentro, como garantía de que lo que se recomienda es legal.

| Pilar | Qué lo hace especial | Qué se puede decir hoy | Qué falta para decir más |
|---|---|---|---|
| **Predicción** | Une bosque, relieve y tiempo de sierra en cada ladera | «Puntúa las condiciones de cada ladera» | Que gane al calendario y a la lluvia, y salidas de campo. **Es el pilar que más ruido hará y el menos demostrado** |
| **Agente Recolector+** | Entiende el sitio, la fecha y la pregunta anterior, y sabe de permisos | Casi todo. Es lo más maduro | Subir el tope de 30 consultas diarias |
| **Vision** | Distingue once grupos de setas ibéricas (diez boletos y otras no boletus) | «Acierta el 81,7 % con filtro de producción (`τ=0,15`; 85,7 % sin filtro; 78,4 % en modo estricto `τ=0,08`) entre 11 grupos, y dice cuándo no está seguro» | Licencia comercial y más especies peligrosas |
| **Mapas y producto** | Relieve en 3D, legalidad, incendios y afluencia en una sola vista | Todo | App móvil y uso sin conexión |

**La palabra «probabilidad».** Hoy la nota no lo es: un 80 % no significa 8 de cada 10. Hasta comprobarlo con salidas, diría «potencial» o «condiciones». Prometer probabilidad y fallar dañaría justo la confianza que sostiene el precio.

**Lo intangible se protege con detalles.** Un aviso honesto de «no está claro» hace parecer mejor al producto, no peor.

## Decisiones pendientes

1. **El acuerdo con el colaborador**, por escrito y antes de cobrar al primer cliente: de quién es el código, quién factura y cómo se reparte lo que quede.
2. ¿Pedimos permiso a los autores del modelo base de Vision, o entrenamos otro?
