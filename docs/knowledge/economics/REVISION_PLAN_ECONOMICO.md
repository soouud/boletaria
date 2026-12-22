# Revisión del plan económico

Diciembre de 2026. Documento interno. **No se ha cambiado ningún precio ni ninguna página**: son propuestas para decidir.

Revisa `web/negocio.html`, `web/planes.html`, `MARKET_AND_VIABILITY.md` y `SEASONALITY_AND_UNIT_ECONOMICS.md`. El detalle y las fuentes están en los anexos: [competencia](anexos_2026-12/COMPETENCIA.md), [costes](anexos_2026-12/COSTES.md) y [clientes institucionales](anexos_2026-12/INSTITUCIONAL.md).

**Fiabilidad de los datos.** Los precios de Google Cloud se leyeron en su página oficial. Los de la competencia, Supabase, Open-Meteo y las cifras de permisos vienen de extractos del buscador. **Hay que abrir cada página antes de publicar una cifra.**

---

## 1. Resumen

1. **La infraestructura es barata; el equipo no se paga solo con recolectores.** Mantener la app cobrando cuesta unos 170 € al mes. Con el plan anual a 39 €, eso son 72 clientes. Pagar además a una persona pide unos 1.300, y el equipo que prevé el plan para el año 3, unos 9.500.
2. **Las previsiones publicadas son demasiado optimistas.** Suponen que renueva el 56 %, cuando la mediana de las apps con versión gratuita es el 28 %. Con cifras de mercado, el año 3 baja de unos 8.200 clientes a unos 3.300.
3. **Sobran planes.** Propongo Gratis y un solo Pro. Pro+ no tiene hoy nada propio que vender.
4. **No subiría a 44,90 €.** Es el precio de Sporas, que cubre toda la Península.
5. **No es Amazon, es Google Cloud Run** en Madrid, más Supabase. El plan de negocio y su PDF hay que corregirlos.
6. **Cuenta institucional: sí, pero gratis al principio.** Sirve para tener datos correctos, no como ingreso.
7. **Antes de cobrar hay que arreglar tres cosas:** los datos de los usuarios se borran, Open-Meteo gratuito no admite apps de pago y el satélite de Esri se usa sin cuenta.

---

## 2. Qué se usa de verdad

| El plan de negocio dice | La realidad en el código |
|---|---|
| Amazon: Fargate, S3, CloudFront y base de datos RDS | **Google Cloud Run**, región de Madrid |
| Cloudflare R2 para los mapas | No existe; los mapas los genera la propia app |
| Modal o RunPod con tarjeta gráfica para las fotos | No existe; Vision no funciona en la nube |
| Base de datos cifrada | **Supabase** solo para entrar con usuario. Lo demás va al disco del contenedor |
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
| **Los datos de los usuarios se borran** al apagarse la máquina | También se pierde qué plan ha pagado cada uno | Usar las tablas de Supabase, que ya están diseñadas |
| **Open-Meteo gratuito** | Sus condiciones excluyen las apps con suscripción | Contratar el plan comercial antes del primer cobro |
| **Satélite de Esri** como fondo por defecto, sin cuenta | Uso comercial dudoso | Poner por defecto la foto aérea del IGN, gratis si se cita |
| **Vision** no funciona y no supera su control de seguridad | No se puede vender lo que no hay | Retirarlo de los planes hasta que esté |
| **Calibración personal** sin efecto | Igual | Arreglarla o retirarla |
| Sin política de privacidad ni permiso para usar las fotos | Obligación legal | Redactarla con un profesional |

Los avisos diarios de florada tampoco funcionarían en la nube: buscan una base de datos que no está en su contenedor. Los detalles técnicos están en [`TAREAS_COLABORADOR.md`](../meteo/TAREAS_COLABORADOR.md), punto 0 bis.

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
| **Pro**, 44,90 €/año | Sí el plan, no el precio |
| **Pro**, 8,99 €/mes | No. Casi el doble que Sporas, y anima a pagar octubre y marcharse |
| **Pro+**, 99 €/año | **No.** El GPX y los mapas sin conexión no existen, y pocos agotarán 50 consultas. Cuesta el doble que Sporas |
| **Guía**, 199 €/año y 6 % | Todavía no. Es otro negocio: cobros, devoluciones, datos de DNI y seguros |

### Lo que propongo

| Plan | Precio, IVA incluido | Qué incluye |
|---|---|---|
| **Gratis** | 0 € | Mapa, permisos, prohibiciones y cierres, previsión a 2 días, 3 consultas, 5 setales |
| **Pro** | **39 €/año** | Previsión a 10 días, chat, afluencia, setales sin límite, avisos |
| **Fundadores** | 29 €/año, primera temporada y plazas limitadas | Lo mismo que Pro. Mantienen el precio mientras renueven |
| **Pase de temporada** | **19,99 € por 90 días**, sin renovación | Lo mismo que Pro |
| **Guía** | Prueba con 3 a 5 guías, sin cuota | Publicar salidas; comisión solo si hay cobro |

**Por qué así:**
- Un solo nivel de pago se explica en una frase.
- El pase recoge a quien solo sale en otoño, sin que tenga que acordarse de darse de baja.
- 39 € queda por debajo de Sporas y en línea con lo que cobra Mushways por cuatro departamentos.
- 44,90 € tendría sentido con app móvil, más especies y más provincias.

**Cobrad por la web siempre que podáis.** De 39 € quedan unos 31 € por la web y unos 27 € por la tienda de apps.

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

### Un plan pequeño que sí se sostiene

Mi propuesta de planes, sin sueldos, con 34.000 registrados en tres años y 400 € al mes para seguro, gestoría y varios. **Los 34.000, los 400 € y los 5 € por captar a un cliente son hipótesis mías.**

| Escenario | Clientes en el año 3 | Ingresos del año 3 | Caja acumulada en tres años |
|---|---|---|---|
| Prudente (2,1 % paga, 28 % renueva) | 425 | 8.600 € | −5.600 € |
| Central (3,5 % y 36 %) | 733 | 14.700 € | +5.900 € |
| Bueno (5 % y 45 %) | 1.089 | 21.600 € | +19.100 € |

**Cuántos clientes hacen falta a 39 € al año:**

| Para pagar… | Clientes |
|---|---|
| Solo la infraestructura (170 €/mes) | 72 |
| Más seguro y gestoría (400 €/mes) | 240 |
| Más una persona (2.500 €/mes de coste total) | 1.288 |
| El equipo que prevé el plan en el año 3 (22.500 €/mes) | 9.548 |

**Conclusión.** Es un buen proyecto para crecer despacio con dos personas y pocos gastos. **No es todavía un caso para pedir 298.000 €**: primero hace falta una temporada con clientes reales.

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

## 9. Qué corregir

**En la página de inversores:**
1. Quitar «métricas auditadas»: nadie externo las ha auditado.
2. Quitar las 145 entidades de los ingresos. La misma página dice que ese plan no se vende.
3. Cambiar conversión, renovación y registrados, o presentar los tres escenarios.
4. Quitar «aprendizaje federado» y «coordenadas cifradas»: no existen en el código.
5. Quitar Vision de lo que ya se ofrece.
6. Cambiar los 25 M€ de micoturismo y las cifras de permisos por datos con año y fuente. Las de Soria son mayores: 24.000 en 2026 y 54.752 en 2024.

**En el plan de negocio y su PDF:** quitar Amazon (`scripts/generate_business_plan.py`, líneas 454, 1538–1613, 1709 y 1775) y regenerar.

**En `unit_economics_model.py`:** suelo fijo de 210 a 85 €; cálculo por usuario de 0,022 a 0,006 €; Open-Meteo a 99 $ desde el primer cobro; consulta de 0,0078 a 0,002 €; una sola tabla de precios. La lista completa está en [costes, apartado 3](anexos_2026-12/COSTES.md).

**En el código:** igualar los cupos de consultas con lo que promete la página, y subir el tope diario de Gemini antes de tener clientes.

---

## 10. En qué orden

1. **Ahora:** mirar la factura de Google; guardar los datos en Supabase; retirar Vision y las afirmaciones falsas.
2. **Primavera de 2027:** beta con gente conocida. Medir cuántos vuelven, sin cobrar.
3. **Agosto de 2027:** abrir «Fundadores» a 29 €. Que alguien pague es la mejor encuesta.
4. **Otoño de 2027:** temporada completa, piloto con tres cotos y salidas de campo.
5. **Enero de 2028:** con datos propios, decidir precio, planes y si buscar inversión.

## Decisiones que necesito de vosotros

1. ¿Un solo plan de pago, o queréis mantener Pro+?
2. ¿39 € o 44,90 €?
3. ¿El objetivo es un proyecto que se mantenga solo, o una empresa con sueldos? **Cambia todo lo demás.**
