# Estudio de Viabilidad: Tramitación e Intermediación de Licencias Micológicas por Cuenta del Cliente

> **Fecha de elaboración:** `2026-12-12`  
> **Alcance:** Evaluación técnica, jurídica (Administrativo + RGPD), fiscal (IVA/suplidos), de pagos (PSD2/Stripe Connect) y hoja de ruta en 3 fases para que Boletaria tramite licencias micológicas oficiales en nombre del recolector.

---

## 1. Dictamen Ejecutivo

**Pregunta:** *¿Puede Boletaria cobrar al cliente por adelantado, recoger sus datos (nombre, DNI/NIE, fecha, matrícula) y tramitar/emitir la licencia micológica oficial en su nombre?*

**Respuesta resumida:**
- **NO es viable ni seguro mediante scraping o automatización no autorizada** sobre portales públicos/municipales (bloqueo técnico inmediato por 3DS2/CAPTCHA/Cl@ve, alto riesgo de cobro fallido en fines de semana pico e incumplimiento de Términos de Uso).
- **SÍ es viable, legal y económicamente defendible mediante convenios B2B / API oficial** (modelo *Punto Digital de Expedición*), cobrando la tasa pública como **suplido exento de IVA** + una **comisión de gestión sujeta al 21% de IVA** (o incluida como beneficio de la suscripción *Recolector+*), usando **Stripe Connect** y arquitectura **zero-retention** para el DNI/NIE.
- **Prioridad recomendada:** Desplegar **Fase 1 inmediatamente** (enlaces verificados + guías + Cartera QR + geovallas), negociar **Fase 2 con 2 socios tractores** (**Fundación Cesefor / Micocyl** + **Ayuntamientos de Rascafría y Miraflores**) que concentran el mayor volumen y madurez digital, y reservar **Fase 3** (checkout en 1 clic con emisión PDF/QR) exclusivamente para entidades con convenio firmado.

---

## 2. Viabilidad Técnica

### 2.1. Radiografía de plataformas y APIs oficiales en España

| Ente gestor / Plataforma | Cobertura | Estado de API pública | Pasarela de pago actual | Viabilidad de integración oficial |
| :--- | :--- | :--- | :--- | :--- |
| **Fundación Cesefor — Red Micocyl** (`micocyl.es`) | Castilla y León (Segovia, Ávila, Burgos, León, Zamora, Salamanca, Palencia, Valladolid) | **Sin API REST pública abierta**, pero dispone de plataforma privada para **Puntos Privados de Expedición de Permisos (PPEP)** y equipo TIC dedicado (`tecnologias.informacion@cesefor.com`). | TPV Redsys / tarjeta en web y App Micocyl + liquidación PPEP | **Muy Alta (Socio nº 1).** Un único acuerdo B2B habilita los cotos colindantes a Madrid (El Espinar, Navafría, El Tiemblo) y la mayor red de España. |
| **Asociación Montes de Soria** (`asociacionmontesdesoria.com`) | Parque Micológico Montes de Soria (`PMSO-50.001`, ~170.000 ha) | Sin API pública; sí cuenta con red de puntos de expedición físicos conectados a su plataforma web. | TPV bancario seguro online + envío PDF/SMS | **Alta (Socio nº 2).** Alto volumen turístico y experiencia previa con puntos colaboradores. |
| **MicoAragón / Albarracín** (`micoaragon.es`, `micologiaalbarracin.es`) | Pirineo Aragonés y Sierra de Albarracín | Sin API pública documentada; plataformas SaaS modernas que emiten PDF digital sin papel obligatorio. | TPV virtual (Redsys) | **Alta (Ola 1 expansión).** Interlocutores concentrados y flujo 100% digital. |
| **Ayuntamientos digitalizados de Madrid** (Rascafría, Miraflores, La Pedriza–Hoya de San Blas) | Guadarrama madrileña | Sin API pública; tiendas virtuales municipales / portales a medida con QR/PDF. | TPV tarjeta (Redsys / entidades locales) | **Media-Alta.** Negociación individual por Ayuntamiento; excelente piloto local en Rascafría y Miraflores. |
| **Ayuntamientos sin ecommerce** (Lozoya) | Valle del Lozoya | Ninguna (venta presencial en establecimiento colaborador o Ayuntamiento). | Efectivo / datáfono presencial | **Oportunidad B2B SaaS:** Boletaria puede ofrecer emisión digital/QR gratuita para el Ayuntamiento a cambio de exclusividad o comisión al visitante. |
| **Sedes electrónicas administrativas** (Canencia, Bustarviejo) | Puerto de Canencia / Bustarviejo | Ninguna. Basadas en plataformas de Administración Electrónica (Gestiona/autoliquidación). | Transferencia bancaria manual + instancia con Cl@ve / Certificado digital | **Nula para automatización.** Solo Fase 1 (guía + enlace) salvo cambio de ordenanza municipal. |
| **OAPN — Montes de Valsaín** (`reservasparquesnacionales.es`) | Valsaín (Segovia) | Sin API pública; central estatal de reservas del MITECO. | TPV estatal con cupos diarios estrictos | **Baja.** Trámite estatal lento para convenios con startups; mantener en Fase 1 (enlace directo). |
| **Parques de Navarra** (Ultzama, Erro-Roncesvalles) | Navarra | Sin API pública; exigen **permiso impreso en papel** (no sirve solo móvil). | TPV online + puntos locales | **Media-Baja** mientras persista el requisito obligatorio de papel físico. |

### 2.2. Por qué el scraping o RPA no autorizado es inviable (Riesgos bloqueantes)

Intentar "rellenar formularios por detrás" con Playwright/Puppeteer o bots sin autorización del ente gestor introduce cinco riesgos críticos:

1. **Autenticación fuerte de pago (PSD2 / 3DS2) y Cl@ve:** Los TPV bancarios españoles (Redsys) aplican autenticación reforzada (3D Secure 2.2). Usar una tarjeta corporativa de Boletaria en automatizaciones desatendidas dispara bloqueos antifraude del banco emisor justo en los picos de demanda (viernes noche / sábado 06:00). En sedes como Canencia, Cl@ve y los certificados personales son legalmente intransferibles.
2. **Defensas anti-bot (CAPTCHA / Cloudflare / rate limits):** Portales estatales y municipales bloquean tráfico automatizado. Un cambio menor de CAPTCHA el sábado de puente del Pilar dejaría a cientos de usuarios con el cobro hecho y sin permiso en el monte.
3. **Fragilidad de DOM y cambios anuales de temporada:** Los ayuntamientos cambian formularios, URLs, cupos y textos legales cada septiembre sin aviso ni versionado.
4. **Incumplimiento de Términos de Uso y responsabilidad pública:** Automatizar portales de Administraciones Públicas sin habilitación vulnera sus condiciones de acceso y arruina cualquier posibilidad futura de firmar convenios B2B institucionales con Cesefor o los ayuntamientos.
5. **Desincronización de aforos:** En cotos con cupo diario (Valsaín, Ultzama), el aforo puede agotarse entre el cobro en Boletaria y el intento del bot, generando reembolsos manuales y mala reputación.

**Conclusión técnica:** Toda intermediación transaccional de Boletaria debe ejecutarse **exclusivamente vía API autorizada, portal de Punto Colaborador (PPEP) con credenciales B2B o pasarela conveniada**.

---

## 3. Viabilidad Legal y Protección de Datos (RGPD)

### 3.1. Mandato de representación (Administrativo y Civil)

Para que Boletaria solicite y pague una licencia en nombre de un tercero se requiere una base jurídica doble:

- **Ámbito civil/mercantil (Mandato expreso — Art. 1709 Código Civil y Art. 78.Tres.3º LIVA):** Antes de procesar el pago, el usuario debe aceptar expresamente un **mandato de representación específico** (checkbox no premarcado con registro de timestamp, IP y versión del texto):
  > *"Autorizo expresamente a Boletaria a tramitar y abonar en mi nombre y por mi cuenta la tasa pública del permiso micológico seleccionado ante la entidad gestora, aceptando que el importe de la tasa tiene naturaleza de suplido."*
- **Ámbito administrativo (Art. 5 de la Ley 39/2015, del Procedimiento Administrativo Común):**
  - Para actos de mero trámite / compra de pases en plataformas con convenio de **Punto de Expedición Colaborador** (como los PPEP de Micocyl o comercios autorizados municipales), la habilitación deriva del **convenio administrativo** firmado entre la entidad gestora y Boletaria (análoga a un estanco, oficina de turismo o agencia de viajes que expide entradas/pases nominativos).
  - En cambio, para **instancias formales en Sede Electrónica** (como Canencia), el Art. 5.3 de la Ley 39/2015 exige acreditación formal de la representación (apoderamiento *apud acta* o Registro Electrónico de Apoderamientos), lo que hace operativamente inviable intermediar trámites de 5 € en sede electrónica sin convenio previo.

### 3.2. Protección de datos (RGPD) y criterio estricto de la AEPD sobre el DNI

El tratamiento de datos identificativos (nombre, apellidos, DNI/NIE/pasaporte, fecha de recolección, municipio de residencia y, en su caso, matrícula) exige cumplimiento estricto de la normativa europea y de la **doctrina reciente de la AEPD**:

1. **NO solicitar fotocopia ni fotografía del DNI:** La AEPD ha reiterado bajo el **principio de minimización (Art. 5.1.c RGPD)** que recabar una copia escaneada o foto del DNI es excesivo salvo obligación legal expresa (que no existe para emitir un pase micológico recreativo de visitante). Boletaria debe recabar **únicamente los campos de texto estrictamente exigidos por el coto** (`full_name`, `dni_nie_passport`, `permit_date`, y opcionalmente `vehicle_plate` solo en cotos con control de aforo vehicular).
2. **Base de legitimación (Art. 6.1.b RGPD):** Ejecución del contrato de mandato / prestación del servicio solicitado por el usuario.
3. **Arquitectura *Zero-Retention* (borrado inmediato — Art. 5.1.e RGPD):**
   - El número de DNI/NIE y la matrícula **NO deben persistirse en la base de datos operativa** de Boletaria tras la emisión.
   - Flujo recomendado: los datos viajan cifrados (TLS 1.3), residen solo en memoria efímera (o cola cifrada con TTL ≤ 15 min para reintentos), se transmiten a la API del ente gestor y, una vez recibido el PDF/QR oficial, **se purgan inmediatamente** (`DELETE` / sobreescritura).
   - En la Cartera de Boletaria Studio solo se almacena el **PDF/QR oficial emitido** (cifrado en reposo en bucket privado con acceso exclusivo del usuario) y metadatos no sensibles (`coto_id`, `valid_from`, `valid_to`, `permit_code`, últimos 3 caracteres ofuscados si se requiere soporte).
4. **Rol RGPD frente al ente gestor:**
   - Bajo convenio de Punto de Expedición (PPEP), Boletaria actúa como **Responsable independiente** del servicio de intermediación/plataforma y como **Encargado del tratamiento** (Art. 28 RGPD) o cesionario habilitado respecto al registro de expedición de la entidad gestora, lo que debe quedar recogido en un **Anexo de Protección de Datos (DPA)** dentro del convenio B2B.
   - Si el usuario solicita tarifa reducida de "local/vinculado" que requiera acreditar empadronamiento, en Fase 2–3 conviene **derivar al canal oficial del Ayuntamiento** para evitar recabar y validar certificados de padrón (datos de domicilio de alto riesgo y validación manual costosa).

### 3.3. Responsabilidad legal ante errores, incidencias y sanciones

| Escenario de riesgo | Exposición de Boletaria | Mitigación contractual y técnica obligatoria |
| :--- | :--- | :--- |
| **Error tipográfico del usuario** (DNI o fecha equivocada) | Baja si hubo confirmación explícita previa. | Pantalla de revisión bloqueante ("Comprueba que tu DNI y fecha coinciden exactamente con tu documento; las tasas públicas no son reembolsables por la Administración"). |
| **Fallo de emisión tras cobro** (caída de API o cupo agotado) | **Alta** si el usuario sale al monte creyendo tener licencia. | **Pre-autorización de tarjeta (*manual capture*)**: capturar el cobro solo tras recibir HTTP `200 OK` + PDF/QR oficial del ente gestor. Si falla, liberar retención automáticamente en <60 s y mostrar aviso en rojo. |
| **Sanción al usuario en el monte** (exceso de cupo, bolsa de plástico, entrada en Zona de Reserva del PNSG) | Riesgo reputacional / reclamación improcedente. | Cláusula clara en T&C: Boletaria únicamente intermedia la obtención administrativa del permiso y ofrece información orientativa; el recolector es único responsable de respetar límites físicos, cupos, especies y señalización en campo. |
| **Desactualización de límites o cierres por montería** | Riesgo medio si se presenta como "garantía legal". | Mostrar fecha de última verificación (`verified_at`) y enlace al tablón oficial en cada ficha; contratar seguro de **Responsabilidad Civil Profesional** para la sociedad operadora. |

---

## 4. Viabilidad Fiscal y Arquitectura de Pagos

### 4.1. Tratamiento fiscal: Suplidos (0% IVA) + Comisión de Gestión (21% IVA)

El encaje fiscal correcto es crítico para no destruir el margen de la operación (si Hacienda recalificase la tasa pública como ingreso propio, Boletaria tendría que ingresar el 21% de IVA sobre el total cobrado, comiéndose por completo la comisión).

Según el **artículo 78, apartado tres, número 3.º de la Ley 37/1992 del IVA (LIVA)**, la tasa pública del permiso **NO forma parte de la base imponible del IVA** si y solo si se cumplen **simultáneamente** cuatro requisitos estrictos:

1. **Pago en nombre y por cuenta del cliente:** El permiso se emite nominativamente a nombre y DNI del recolector, nunca a nombre de Boletaria.
2. **Mandato expreso previo:** El cliente encarga expresamente a Boletaria el pago de esa tasa (aceptación digital auditable en checkout).
3. **Justificación documental:** Se entrega al cliente el justificante/recibo oficial emitido por el Ayuntamiento o ente gestor por la tasa exacta.
4. **Importe exacto (céntimo a céntimo):** Boletaria repercute al cliente exactamente el importe de la tasa (p. ej., `5,00 €`), **sin añadir ningún redondeo ni margen oculto dentro de esa línea**.

La retribución de Boletaria se factura en una **línea separada** como *«Comisión por servicio de gestión telemática de permiso micológico»*, sujeta al **tipo general de IVA (21%)**.

#### Ejemplo numérico de desglose de factura y margen unitario (pase diario de 5,00 €)

| Concepto en factura al cliente | Base imponible | IVA (21%) | Total cliente | Naturaleza contable |
| :--- | ---: | ---: | ---: | :--- |
| **Suplido:** Tasa pública permiso diario Coto Rascafría (por cuenta del cliente) | 5,00 € | 0,00 € (No sujeto art. 78.Tres.3º LIVA) | **5,00 €** | Cuenta puente 555 / Suplidos (0 ingreso, 0 gasto) |
| **Servicio:** Comisión de gestión y emisión digital Boletaria | 1,24 € | 0,26 € | **1,50 €** | Ingreso neto Boletaria (1,24 €) |
| **TOTAL COBRADO AL CLIENTE** | — | **0,26 €** | **6,50 €** | — |

#### Análisis de margen neto tras costes de pasarela (Stripe Europa)

Con tarifas estándar de Stripe Europa para tarjetas UE (`~1,5% + 0,25 €` sobre el total cobrado de `6,50 €` = `0,35 €`):
- **Ingreso neto de Boletaria por gestión:** `1,24 €`
- **Coste Stripe (sobre total 6,50 €):** `-0,35 €`
- **Margen de contribución bruto por permiso tramitado:** **`0,89 €`** (margen ~72% sobre la comisión neta, antes de costes de soporte y desarrollo).
- **Alternativa estratégica para suscriptores *Recolector+*:** Bonificar la comisión de gestión (p. ej. `0,00 €` de comisión para suscriptores anuales de *Recolector+*, asumiendo Boletaria los `0,33 €` de pasarela en 2–4 salidas/año como gancho de retención y conversión anual, mientras los usuarios gratuitos pagan `1,50 €` de gestión).

### 4.2. Pagos, PSD2 y Stripe Connect (*Split Payments*)

Si Boletaria cobra `6,50 €` en su propia cuenta bancaria y semanas después transfiere `5,00 €` al Ayuntamiento o a Cesefor, existe riesgo regulatorio de **custodia de fondos de terceros sin licencia de entidad de pago (Real Decreto-ley 19/2018 / PSD2)**, salvo que encaje en la exención estricta de agente comercial (difícil cuando se actúa por cuenta de múltiples partes).

**Arquitectura recomendada para mitigar PSD2 y simplificar tesorería:**

1. **Opción óptima (Fase 3 con socios digitales — Stripe Connect):**
   - El ente gestor (Cesefor, Asociación Montes de Soria, Ayuntamiento o su empresa gestora) se da de alta como *Connected Account* (Express o Custom) o recibe liquidación directa regulada por Stripe (entidad de dinero electrónico autorizada en la UE).
   - Se ejecuta un **Destination Charge** con `application_fee_amount = 1,50 €`: Stripe reparte automáticamente en origen `5,00 €` hacia la cuenta del ente gestor y `1,50 €` hacia Boletaria. Boletaria **nunca custodia fondos públicos en su balance**, el cuadre contable de suplidos es exacto y la exención PSD2 queda blindada.
2. **Opción pragmática para entidades públicas rígidas (Fase 2 — Cuenta de depósito / Liquidación PPEP conveniada):**
   - Muchos Ayuntamientos no pueden abrir cuentas Stripe Connect por restricciones de intervención municipal (cuentas restringidas de recaudación en CaixaBank/Santander).
   - En esos casos (como ocurre en el modelo PPEP de Cesefor), el convenio B2B puede articular dos vías:
     - **Vía A (Recomendada):** Emisión de **pasarela embebida / redirect con token B2B** donde el pago de la tasa de `5,00 €` se liquida directamente en el TPV del ente gestor y un webhook devuelve el PDF/QR a la Cartera de Boletaria (Boletaria cobra aparte la suscripción o fee de servicio).
     - **Vía B (PPEP con saldo prepagado / fianza):** Boletaria mantiene un depósito o liquidación quincenal formalizada en el convenio administrativo como entidad colaboradora de recaudación (art. 9 Reglamento General de Recaudación), previa validación con asesoría fiscal/mercantil.

---

## 5. Roadmap de Implementación en 3 Fases

| Dimensión | Fase 1: Enlace Verificado + Cartera (Meses 0–3) | Fase 2: Pilotos B2B / PPEP (Meses 3–12) | Fase 3: Checkout Integrado 1-Clic (Meses 12–24) |
| :--- | :--- | :--- | :--- |
| **Experiencia de usuario** | Geovalla legal en mapa + ficha con tarifa/cupo + botón «Tramitar en portal oficial» + guía paso a paso + subida de PDF/QR a Cartera offline. | Emisión semiasistida o integrada vía API/PPEP en **Micocyl (CyL)**, **Montes de Soria** y **2 municipios piloto de Madrid** (Rascafría / Miraflores). | Checkout unificado dentro de Boletaria (Apple Pay / Google Pay / tarjeta), emisión instantánea de PDF/QR en la cuenta y factura con suplido + comisión. |
| **Cobertura geográfica** | 4 comarcas Madrid + colindantes + Ola 1 España (enlaces verificados). | ~60% de la demanda nacional de pases regulados (CyL + Madrid piloto + Aragón). | Red nacional de cotos conveniados + solución SaaS llave en mano para ayuntamientos pequeños sin tienda online (ej. Lozoya). |
| **Requisitos legales/fiscales** | Aviso legal de carácter informativo; sin tratamiento de DNI ni suplidos. | Convenios B2B + DPA (RGPD) + validación fiscal de suplidos con asesoría. | Stripe Connect / split payments + purga *zero-retention* de DNI + automatización de facturas SII/Veri*factu. |
| **Dependencias técnicas** | Cargar `data/cotos_registry/es_madrid.json` en backend y corregir URL de `alto_guadarrama`. | Reunión técnica con Cesefor (`tecnologias.informacion@cesefor.com`) y Concejalías de Medio Ambiente de Rascafría/Miraflores. | Motor de checkout transaccional con *manual capture*, webhooks de confirmación y monitorización de cupos en tiempo real. |
| **Riesgo** | **Muy Bajo** | **Medio** (tiempos administrativos de firma de convenios) | **Medio-Alto** (mantenimiento multi-conector, atención al cliente en picos de fin de semana) |

### Próximos pasos accionables inmediatos (sin bloqueo de desarrollo)
1. **Completar Fase 1 en Boletaria Studio** sustituyendo los enlaces hardcodeados de `engine.py` por el registro `data/cotos_registry/es_madrid.json` y añadiendo el aviso de *«Requiere copia impresa en papel»* y *«Incompatibilidad Valsaín vs Micocyl»*.
2. **Enviar propuesta formal de colaboración PPEP/API a Fundación Cesefor** (`tecnologias.informacion@cesefor.com`) presentando a Boletaria como canal digital de educación, sostenibilidad y trazabilidad que lleva nuevos visitantes legales (tarifa foránea) a sus acotados.
3. **Contactar con los Ayuntamientos de Rascafría, Miraflores de la Sierra y Lozoya** (ofreciendo a los dos primeros integración de canal de venta y a Lozoya digitalización gratuita de sus pases presenciales para eliminar colas de fin de semana).
