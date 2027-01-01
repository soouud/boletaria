# Plan de Integración con Micocyl y Ayuntamientos Piloto (por Nivel Tecnológico)

Fecha: 25 de diciembre de 2026 · Documento de estrategia producto, técnica e institucional  
Ámbito base: 8 comarcas activas de Boletaria (**276.234 ha** en Madrid, Segovia, Ávila y Soria · **118 referencias legales** en `config/legal_refs.json`)  
Documentos de referencia: `config/legal_refs.json`, `data/cotos_espana_catalogo.json`, `docs/knowledge/institucional/DOSIER_AYUNTAMIENTOS.md`, `docs/knowledge/economics/anexos_2026-12/INSTITUCIONAL.md`

> **1 de enero de 2027:** los portales mirados uno a uno, lo que ha cambiado con los agentes de compra y el orden propuesto están en [PERMISOS_DESDE_LA_APP.md](PERMISOS_DESDE_LA_APP.md).

---

## 1. Resumen ejecutivo

### Por qué **Paso 1 (checkout asistido + autocaptura)** + **Paso 2 (integración por nivel tecnológico)** vence a un agente navegador autónomo tipo *Muse*

Un agente autónomo de navegación (estilo *Muse* / RPA entrando en portales de terceros para comprar permisos en nombre del recolector) parece atractivo sobre el papel, pero falla en cuatro frentes críticos en el mercado micológico español:

1. **Bloqueo técnico real en pagos (Redsys / 3DS2 / PSD2):** prácticamente todos los portales públicos españoles (Micocyl, Montes de Soria, OAPN, WooCommerce municipales) pasan por TPV virtual bancario (Redsys / CecaBank) con autenticación fuerte reforzada (3D Secure 2 + biometría bancaria) y *captchas* ocasionales. Un agente automatizado se rompe en cada cambio de DOM o reto 3DS2.
2. **Riesgo regulatorio y PCI-DSS:** introducir tarjetas, DNI y datos personales a través de un agente remoto implica entrar en alcance PCI-DSS, asumir responsabilidad por errores en fechas/titularidad del permiso (multas forestales al usuario) y gestionar devoluciones que los ayuntamientos no contemplan.
3. **Relación B2B/institucional destructiva:** automatizar por *scraping* la compra en portales de Cesefor/Micocyl, Montes de Soria o ayuntamientos sin acuerdo bloquea cualquier futura colaboración institucional (validación de límites, cierres por incendio o batidas, códigos QR en campo).
4. **Asimetría tecnológica del territorio:** en nuestras 8 comarcas coexisten desde plataformas consolidadas que venden 50.000+ permisos/año hasta pueblos donde el permiso solo se saca en un bar o la oficina de turismo. **Una solución única no encaja; la propuesta debe adaptarse a la tecnología real de cada titular.**

### Estrategia en dos pasos

- **Paso 1 (implementable hoy en Boletaria, sin esperar acuerdos ni almacenar tarjetas):** *Checkout asistido en WebView in-app* con autorrelleno local opcional (nombre, DNI, email almacenados solo en el dispositivo del usuario) + **autocaptura automática del PDF/QR** al descargar o compartir (*Share Sheet* iOS/Android «Guardar en Boletaria») + buzón **`permisos@boletaria.es`** con *parser* por formato (Micocyl, Montes de Soria, Urbión, OAPN, Rascafría, Miraflores). El usuario paga directamente en la pasarela oficial y el permiso entra solo en su cartera QR offline.
- **Paso 2 (acuerdos diferenciados por nivel tecnológico, 2027):** en lugar de competir con quien ya vende bien (Micocyl, Montes de Soria, «Cotos de setas»), ofrecer a cada titular lo que realmente le falta:
  - **Nivel 1 (Micocyl / Cesefor):** tráfico cualificado con *deep-link* parametrizado + sincronización oficial de cierres/incendios (caso Valle de Iruelas) → evolución a API oficial de avisos y validación QR.
  - **Nivel 2 (Portales web propios):** enlace oficial verificado + verificación de formato QR en cartera + panel gratuito de cierres y batidas («Coto verificado», 0 €).
  - **Nivel 3 (Sin venta online / información incompleta — Piloto ideal 2027):** «Coto verificado» gratuito + opción llave en mano de emisión digital conectada **directamente al TPV/cuenta municipal** (Boletaria nunca custodia dinero público).
  - **Nivel 4 (Espacios protegidos / Uso Restringido B / incendios):** integración de avisos y vedas dinámicas con organismos gestores (PNSG, OAPN, Junta CyL, Comunidad de Madrid), sin compraventa.

---

## 2. Inventario real por nivel tecnológico (8 comarcas de Boletaria)

Superficie calculada exactamente desde las mallas legales de 50 m (`data/zones/*/legal.npz` + `config/legal_refs.json`, generado 22-12-2026):

| Nivel tecnológico | Qué caracteriza al titular hoy | Refs en `legal_refs.json` | Titulares / entidades | Superficie en 8 comarcas | Propuesta que encaja |
|---|---|---:|---:|---:|---|
| **Nivel 1 — Plataforma regional consolidada (`Micocyl / Cesefor`)** | Portal centralizado (`micocyl.es` / `permisos.micologiacyl.es`), TPV Redsys, PDF nominativo con QR, reciprocidad entre acotados adheridos | 3 acotados (`21, 23, 202`) | 1 plataforma (3 acotados en Segovia y Ávila; >320 municipios en toda CyL) | **8.293,6 ha** *(+ 5.484,9 ha cerradas en Monte 60 Iruelas)* | **Paso 1** (WebView + parser QR Micocyl) → **Paso 2A** (*deep-link* + feed de cierres/incendios + API/webhook oficial) |
| **Nivel 2 — Portales web propios con venta online** | Web/tienda propia del ayuntamiento, asociación u organismo (WooCommerce, web ad hoc, Central OAPN) con pago telemático independiente | 18 refs (`1, 4–10, 12–20, 360, 387`) | **6 gestores** (Montes de Soria, Urbión, OAPN Valsaín, Rascafría, Miraflores, Manzanares/Soto) | **69.832,6 ha** | **Paso 1** (WebView + parser específico por portal) → **Paso 2B** («Coto verificado» 0 € + avisos de batidas/cierres + QR en accesos) |
| **Nivel 3 — Presencial, sede genérica o sin información online** | Sin pasarela online para visitantes (`3A`), sin información oficial de expedición (`3B`), o MUPs de Madrid sin coto digitalizado (`3C`) | 88 refs (`2, 3, 201`, 9 CyL, 76 MUPs `>=1000`) | **2 presenciales + 9 acotados CyL + ~33 municipios MUP Madrid** | **31.545,2 ha** *(+ 54.460,1 ha en ref `905` sin verificar)* | **Paso 2C (Piloto ideal 2027):** «Coto verificado» 0 € + verificación de límites + emisión llave en mano opcional sobre TPV municipal |
| **Nivel 4 — Espacios protegidos, prohibiciones y cierres dinámicos** | Prohibición permanente, Reserva sin acceso libre, cierre post-incendio y Uso Restringido B estacional (solo otoño) | 7 refs (`901–903, 906–909`) + capa estacional `legal_autumn` | PNSG, Comunidad de Madrid, Patrimonio Natural CyL, Micocyl avisos | **17.225,8 ha** fijas + **5.765,2 ha** estacionales (`Uso Restringido B`) | **Sin venta:** sincronización directa de vedas, incendios y calendario estacional; enlace a normativa oficial |

*(El resto de las 276.234 ha corresponde a terreno no forestal/urbano/ref `0` y ref `905` «Titular sin verificar» — 54.460,1 ha — donde Boletaria advierte al usuario que confirme la titularidad antes de recolectar).*

### 2.1 Detalle completo por titular/coto en `config/legal_refs.json`

#### Nivel 1 — Plataforma regional consolidada (`Micocyl / Cesefor`)

| Ref(s) | Acotado / Código | Comarca(s) Boletaria | Superficie (ha) | Portal / Tecnología actual | Tarifa y reglas clave | Encaje de integración |
|---|---|---|---:|---|---|---|
| `21` | **Montes de Segovia (`SG-50002`)** | Alto Guadarrama, Montes de Segovia | 2.116,3 | `permisos.micologiacyl.es/acotado/montes-de-segovia/` (Redsys + PDF/QR) | 5 €/día · 8 €/2d · 40 €/temp. · máx. 5 kg/día · reciprocidad con `SG-50005` | Paso 1 inmediato + Paso 2A (Micocyl/Cesefor) |
| `23` | **Montes de la Junta en Segovia (`SG-50005`)** | Alto Guadarrama, Lozoya, Montes de Segovia | 2.507,5 | `permisos.micologiacyl.es/acotado/montes-comunidad-castilla-y-leon-en-segovia/` (Redsys + PDF/QR) | 5 €/día · máx. 5 kg/día · reciprocidad con `SG-50002` | Paso 1 inmediato + Paso 2A (Micocyl/Cesefor) |
| `202` | **Acotado Gredos (`AV-50003`)** | Ávila Gredos | 3.669,8 | `micocyl.es/areas/gredos` (Redsys + PDF/QR) | 5 €/día · 30 €/temp. · máx. 5 kg/día · **excluye Monte 60 Iruelas (ref `909`, 5.484,9 ha cerrado por incendio 2026)** | Paso 1 inmediato + Paso 2A (caso estrella de cierre dinámico en mapa) |

#### Nivel 2 — Portales web propios con venta online

| Ref(s) | Titular / Coto | Comarca(s) Boletaria | Superficie (ha) | Portal / Tecnología actual | Tarifa y reglas clave | Encaje de integración |
|---|---|---|---:|---|---|---|
| `360` | **Parque Micológico Montes de Soria (`PMSO-50001`)** | Pinar Grande, Urbión | 33.951,9 | `asociacionmontesdesoria.com/permiso-de-recoleccion-de-setas/` (Web propia + TPV + PDF/QR) | ~10 €/2d foráneo · 5 kg/día · 54.752 permisos (2024) / 24.000 (2026) · **NO válido en Urbión** | Paso 1 + Paso 2B (entidad multi-monte: 70 municipios; confirmar absorción de `SO-50002` y `SO-50003`) |
| `387` | **Acotado Pinares de Urbión (`SO-50001`)** | Pinar Grande, Urbión | 18.637,9 | `pinaresdeurbion.es/` (Web propia independiente + PDF/QR) | Tarifa propia (Covaleda, Duruelo, Vinuesa, Molinos, Salduero) · máx. 5 kg/día · **NO válido en Montes de Soria** | Paso 1 + Paso 2B (colaboración fronteras Soria + avisos de campaña) |
| `20` | **Montes de Valsaín — OAPN (`SG-50001`)** | Alto Guadarrama, Montes de Segovia | 9.199,2 | `reservasparquesnacionales.es` (Central de Reservas OAPN, portal ASPX estatal) | Pase propio OAPN (1–2 días / temporada local) · ~3 kg autoconsumo · **NO sirve Micocyl** | Paso 1 (WebView + captura resguardo) + colaboración de datos/fronteras con PNSG/OAPN (no cliente comercial) |
| `4–10, 16–17, 19` | **Ayuntamiento de Rascafría (10 MUPs)** | Lozoya, Montes de Segovia | 6.317,5 | `rascafria.org/informacion-micologica/` (Venta online con QR + Oficina Turismo fines de semana) | ~5 €/día · 10 €/2d · hasta 10 kg/día · frontera directa con PNSG | **Candidato Piloto #1 (Nivel 2):** «Coto verificado» + avisos de batidas/cierres + parser QR propio |
| `1, 12` | **Ayuntamiento de Miraflores de la Sierra (MUP 13 y 140)** | Lozoya | 1.219,0 | `mirafloresdelasierra.es/producto/autorizacion-para-recoleccion-de-setas/` (WordPress / WooCommerce municipal) | 5 €/día foráneo · hasta 10 kg · calendario frecuente de batidas de caza | **Candidato Piloto #2 (Nivel 2):** ideal para módulo gratuito de avisos de batidas con caducidad + WooCommerce deep-link |
| `13–15, 18` | **Manzanares el Real / Soto del Real (MUP 141–143, 163)** | Lozoya, Alto Guadarrama | 507,1 | `setaspedrizasanblas.es/` (Microsite dedicado con venta online) | Permiso online · máx. 5 kg/día · frontera con PNSG La Pedriza | Paso 1 + Paso 2B («Coto verificado» + avisos de batidas y límites PNSG) |

#### Nivel 3 — Presencial, información incompleta o MUP sin coto digitalizado

**Subgrupo 3A — Acotados regulados con gestión presencial (sin pasarela online para visitantes):**

| Ref(s) | Titular / Coto | Comarca(s) Boletaria | Superficie (ha) | Tecnología actual | Situación real | Encaje de integración |
|---|---|---|---:|---|---|---|
| `201` | **Ayuntamiento de El Tiemblo (`AV-50001`)** | Ávila Gredos, Sierra Oeste | 1.865,9 | `eltiemblo.es` (web informativa; permiso en Ayuntamiento / Oficina de Turismo) | No consta que sirva Micocyl *(corregir discrepancia en `ACTIVE_ZONES_LICENSES.md`)*; control de aforo Castañar (35 vehículos/turno) + afección incendio 2026 | **Candidato Piloto #3 (Nivel 3A):** máximo valor en mapa de cierres/aforo + candidato ideal para emisión llave en mano en Fase 2 |
| `2, 3` | **Ayuntamiento de Lozoya (MUP 85 y 87)** | Lozoya | 626,2 | `lozoya.es/coto-micologico/` (sin compra online para visitantes; presencial en puntos autorizados) | 5 €/día foráneo · 3 €/día vinculado · 10 kg/día · pegado a Rascafría y PNSG | **Candidato Piloto #4 (Nivel 3A):** eliminar fricción del visitante + ficha verificada + posible emisión digital sobre TPV municipal |

**Subgrupo 3B — Los 9 acotados CyL con información oficial incompleta (`permit_url: micologiacyl.es`, sin canal de venta documentado):**

| Ref | Acotado | Comarca Boletaria | Superficie (ha) | Acción prioritaria |
|---|---|---|---:|---|
| `389` | **`SO-50003` Junta de CyL en Soria** | Soria Urbión | 2.367,0 | Verificar integración 2025 en Montes de Soria (`INSTITUCIONAL.md` §6.5) y actualizar `permit_url` |
| `221` | **`BU-50013` Neila (Burgos)** | Soria Urbión | 1.643,1 | Contactar Ayuntamiento de Neila para ficha verificada y canal de expedición |
| `399` | **`SO-50014` (sin nombre)** | Soria Pinar Grande | 495,0 | Identificar titular exacto vía IDECyL / Ayuntamiento y ofrecer «Coto verificado» 0 € |
| `392` | **`SO-50007` (sin nombre)** | Soria Urbión | 429,8 | Idem |
| `203` | **`AV-50004` Casillas (Ávila)** | Ávila Gredos | 394,9 | **Candidato Piloto #5 (Nivel 3B):** municipio pequeño en frontera Gredos/El Tiemblo sin canal digital documentado |
| `403` | **`SO-50019` (sin nombre)** | Soria Urbión | 385,3 | Identificar titular exacto y ofrecer ficha verificada 0 € |
| `391` | **`SO-50005` (sin nombre)** | Soria Urbión | 264,4 | Idem |
| `388` | **`SO-50002` Cidones (Soria)** | Soria Pinar Grande | 213,8 | Verificar posible absorción en Montes de Soria (noticia 2025 pendiente de contraste) |
| `206` | **`AV-50008` Gavilanes (Ávila)** | Ávila Gredos | 2,8 | Contacto ligero para completar ficha |

**Subgrupo 3C — 76 MUPs de la Comunidad de Madrid sin coto micológico digitalizado (`refs >= 1000`, 22.857,0 ha en ~33 municipios):**

- **Con web o sede electrónica propia en `legal_refs.json` (2 municipios, 5.666,0 ha):**
  - **Bustarviejo** (`1066, 1068, 1070`, 3 MUPs, **3.119,8 ha**, `bustarviejo.org`).
  - **Canencia** (`1072, 1073`, 2 MUPs, **2.546,2 ha**, `canencia.sedelectronica.es` — bando anual por sede electrónica; resolver dudas abiertas de campaña).
- **Principales municipios con enlace genérico a `comunidad.madrid` (31 entidades locales, 17.191,0 ha):** Puebla de la Sierra (3.095,5 ha), Cercedilla (1.918,5 ha), San Martín de Valdeiglesias (1.880,5 ha), Alameda del Valle (1.196,0 ha), Montejo de la Sierra (1.121,0 ha), Navacerrada (971,2 ha), Cadalso de los Vidrios (870,8 ha), Pinilla del Valle (816,0 ha), Horcajuelo de la Sierra (780,2 ha), Prádena del Rincón (674,0 ha), Villa del Prado (424,2 ha), Los Molinos (392,8 ha) y otros 19 términos menores.
- **Valor de Boletaria en 3C:** confirmar con cada ayuntamiento si el monte es de aprovechamiento libre con límites (Ley de Montes) o tiene bando/ordenanza local, eliminando la incertidumbre actual («Consulta si hace falta permiso»).

#### Nivel 4 — Espacios protegidos, prohibiciones totales y cierres dinámicos

| Ref / Capa | Espacio / Restricción | Comarca(s) | Superficie (ha) | Fuente oficial | Integración objetivo |
|---|---|---|---:|---|---|
| `909` | **Monte 60 «Valle de Iruelas» (incendio julio 2026)** | Ávila Gredos | 5.484,9 | Aviso Micocyl (`micocyl.es`) | Feed/alerta automática de cierres temporales por incendio o trabajos forestales |
| `901` + `903` | **PNSG Reserva / Uso Restringido A y terreno sin plan aprobado** | Alto Guadarrama, Lozoya, Segovia | 8.863,5 | PRUG PNSG (`parquenacionalsierraguadarrama.es`) | Revisión anual de cartografía PRUG; enlace normativo directo |
| `legal_autumn` | **PNSG Uso Restringido B (solo otoño: 22 sep – 21 dic)** | Lozoya (2.702,8), Alto Guadarrama (1.724,2), Segovia (1.338,2) | **5.765,2** *(capa dinámica)* | PRUG PNSG | Ya activo dinámicamente por fecha en Studio 3D web y móvil |
| `907` | **Zona de Reserva Laguna Negra y Urbión (sin confirmar)** | Soria Urbión | 2.108,8 | Patrimonio Natural CyL | Confirmación formal con dirección del Parque Natural |
| `908` | **Zona de Reserva Valle de Iruelas (sin acceso libre)** | Ávila Gredos | 473,1 | Patrimonio Natural CyL | Sincronización de restricciones de acceso |
| `902` | **Hayedo de Montejo (SNIN / UNESCO)** | Sierra del Rincón | 219,0 | Reserva Biosfera Sierra del Rincón | Geovalla permanente de prohibición total |
| `906` | **Acotado sin permisos disponibles** | Montes de Segovia | 76,5 | PNSG | Actualización si reactiva expedición |

*(Además, las capas de incendios 2025/2026 ya cubren áreas extensas en Ávila Gredos y Sierra Oeste, marcadas en el mapa y excluidas de recomendaciones).*

---

## 3. Arquitectura técnica de Paso 1 (implementable hoy sin acuerdos previos)

Objetivo: reducir de ~8 pasos manuales a **< 60 segundos** la compra de un permiso oficial y su guardado automático en la cartera QR offline de Boletaria (`GET/POST /api/account/permits`), con **cero almacenamiento de tarjetas** y **cero vulneración de TPVs ni de términos de terceros**.

### 3.1 Flujo de usuario y componentes

```text
[Tocar punto en Studio 3D / Recolector+]
   │  Identifica legal_ref -> titular, tarifa, cupo, permit_url y permit_tokens
   ▼
[Botón «Obtener permiso oficial»]
   │  Abre WebView in-app (móvil) / nueva pestaña asistida (web)
   ├─► (Opcional, opt-in local en SecureStore/Keychain del dispositivo):
   │     Asistente de autorrelleno local (Nombre, Apellidos, DNI/NIE, Email)
   │     mediante script de ayuda por dominio (solo campos de identificación,
   │     NUNCA datos bancarios ni tarjetas; usuario revisa y paga en Redsys/3DS2).
   ▼
[Emisión del PDF / QR oficial por el portal del titular]
   │
   ├── Canal A (In-app WebView): Interceptación de descarga `application/pdf`
   │   o confirmación HTML con QR/código -> propone «Guardar en mi cartera QR».
   ├── Canal B (Móvil nativo): Share Sheet iOS/Android («Compartir -> Boletaria»)
   │   sobre cualquier PDF o captura de pantalla de permiso comprado fuera.
   └── Canal C (Email): Reenvío a `permisos@boletaria.es` (o dirección personal
       `permisos+<token>@boletaria.es` para evitar suplantación por remitente).
   ▼
[Parser determinista de permisos en backend (`POST /api/account/permits/import`)]
   │  Extrae: coto_name, legal_ref/permit_tokens, code, holder_name,
   │  valid_from, valid_to, daily_quota_kg + guarda PDF/imagen original cifrada
   │  en bucket privado `boletaria-media` (para mostrar el documento oficial real
   │  en campo, no solo el QR determinista).
   ▼
[Cartera de Permisos offline + validación automática en Studio 3D y Recolector+]
```

### 3.2 Perfiles de *parser* por tecnología de emisión (Paso 1)

| Familia de portal | Formato típico del comprobante | Estrategia de extracción | Campos clave a extraer |
|---|---|---|---|
| **Micocyl (`micocyl.es` / `permisos.micologiacyl.es`)** | PDF oficial + código QR embebido + email de confirmación | Decodificación de QR (`zbar`/`pyzbar` o texto PDF `pypdf`) + regex de acotado (`SG-50002`, `SG-50005`, `AV-50003`) | Código de permiso, acotado, fechas vigencia, titular, modalidad (recreativo/comercial), cupo 5 kg |
| **Montes de Soria (`PMSO-50001`) y Pinares de Urbión (`SO-50001`)** | PDF con QR y localizador alfanumérico | Texto PDF + lectura de QR + normalización de `permit_tokens` (`pmso-50001` vs `so-50001`) | Localizador, parque/acotado (alertar explícitamente no intercambiabilidad), fechas, titular |
| **Rascafría / Miraflores / Pedriza-San Blas (Municipales Madrid)** | Email WooCommerce / PDF municipal con QR o número de pedido | Reglas por remitente/dominio (`rascafria.org`, `mirafloresdelasierra.es`, `setaspedrizasanblas.es`) + fallback LLM estructurado con confirmación del usuario | Municipio, nº de autorización, fecha exacta, cupo (5 o 10 kg) |
| **OAPN Valsaín (`reservasparquesnacionales.es`)** | PDF / email de Central de Reservas OAPN | Parser de código de reserva + texto «Montes de Valsaín» | Localizador OAPN, fecha, titular, cupo |
| **Permisos presenciales en papel (Lozoya, El Tiemblo, Casillas)** | Foto del resguardo físico desde cámara móvil | OCR ligero / foto guardada en cartera + formulario pre-rellenado (usuario confirma código y fechas) | Foto original legible offline + metadatos estructurados |

### 3.3 Salvaguardas de seguridad y privacidad en Paso 1

- **Cero PCI-DSS:** Boletaria jamás ve, intercepta ni almacena PAN, CVV ni credenciales bancarias. El pago ocurre 100 % en la sesión HTTPS directa entre el dispositivo del usuario y el TPV del titular.
- **Datos de autorrelleno solo en el dispositivo:** nombre y DNI opcionales residen únicamente en `expo-secure-store` (Keychain/Keystore) del móvil; nunca suben al servidor salvo si el usuario guarda explícitamente un permiso.
- **Documento oficial siempre accesible:** la cartera debe permitir abrir el **PDF o foto original** descargada offline (no sustituir el documento oficial del coto por un QR sintético). El código QR nativo del permiso original se conserva íntegro para lectura por agentes forestales / guardas rurales.
- **Integración con `permit_tokens` existentes:** al guardar el permiso, Boletaria vincula automáticamente los tokens de `config/legal_refs.json` para que Studio 3D y Recolector+ confirmen en verde «Tienes permiso vigente para este punto» y avisen en rojo si el usuario cruza a un acotado distinto (ej. cruzar de `SG-50002` a Montes de Valsaín `SG-50001`, o de `PMSO-50001` a `SO-50001`).

---

## 4. Propuesta técnica y comercial diferenciada para Paso 2

En línea estricta con `DOSIER_AYUNTAMIENTOS.md` e `INSTITUCIONAL.md`: **la información legal, los límites, los cierres y el código QR de acceso son gratuitos para siempre** (un cierre de seguridad nunca puede depender de que un pueblo pague). La propuesta técnica y comercial se adapta a cada nivel:

### 4.1 Propuesta A — Para Micocyl / Cesefor (Nivel 1)

**Realidad institucional:** Cesefor gestiona >320 municipios financiados en parte por diputaciones (Burgos 90.000 €, Salamanca 64.000 €, Soria 45.000 €) y licita servicios bajo normativa pública. **No tiene sentido ofrecerles sustituir su portal ni pedirles comisiones sin licitación.**

**Enfoque progresivo en 3 fases (de menor a mayor fricción institucional):**

1. **Fase A1 — Colaboración informativa y *deep-link* parametrizado (0 €, acuerdo de colaboración / intercambio de datos):**
   - Boletaria envía tráfico cualificado directamente a la ficha exacta de cada acotado en `permisos.micologiacyl.es` con parámetro `utm_source=boletaria` (medible por Cesefor sin desarrollo técnico).
   - **Valor inmediato para Cesefor:** reducción de incidencias en fronteras conflictivas (Valsaín vs `SG-50002`, El Tiemblo `AV-50001` vs Gredos `AV-50003`) y difusión geolocalizada de cierres urgentes (caso Monte 60 Valle de Iruelas).
2. **Fase A2 — Feed estructurado de avisos, cierres y vigencia de acotados (JSON/GeoJSON o webhook):**
   - Proponer un formato abierto mínimo (`GET /avisos.json` o feed RSS/JSON con `acotado_id`, `monte_up`, `tipo: cierre|batida|incendio`, `fecha_inicio`, `fecha_fin`, `url_oficial`) que Cesefor pueda publicar una vez y Boletaria consuma automáticamente sin actualizaciones manuales.
   - Resolver conjuntamente el estado real de los 9 acotados CyL con información incompleta en `legal_refs.json` (`AV-50004`, `AV-50008`, `BU-50013`, `SO-50002/003/005/007/014/019`).
3. **Fase A3 — Integración oficial de verificación QR / consulta de pases (solo tras piloto exitoso, 2028+):**
   - Endpoint de solo lectura para validar autenticidad/vigencia de un localizador que el propio usuario introduce en su cartera Boletaria, o convenio técnico-comercial con Diputaciones/Cesefor (900–1.800 €/año por entidad multi-monte o dentro de convenios provinciales de divulgación/señalización, respetando LCSP).

### 4.2 Propuesta B — Para Ayuntamientos y Asociaciones con web propia (Nivel 2)

**Aplica a:** Rascafría, Miraflores de la Sierra, Manzanares/Soto del Real, Montes de Soria (`PMSO-50001`), Pinares de Urbión (`SO-50001`) y (solo a nivel informativo/datos) OAPN Valsaín.

**Realidad:** ya tienen web y pasarela funcionando. Su dolor no es cobrar online, sino **las batidas de caza, los cierres de última hora, los despistes en fronteras con el PNSG o cotos vecinos, y las llamadas repetitivas en oficina de turismo**.

**Paquete técnico y comercial:**

- **Capa gratuita para siempre («Coto verificado», 0 €):**
  - Ficha verificada con sello «Confirmado por el titular el [fecha]», límites revisados, enlace directo a su tienda oficial (WooCommerce / portal propio) y horarios presenciales.
  - **Panel ligero de avisos con caducidad obligatoria** (batidas, cierres por incendio/obras, alertas de aforo) — accesible por formulario web autenticado o envío firmado por correo autorizado, con trazabilidad (quién publicó, cuándo, hasta qué fecha).
  - **Código QR para carteles en aparcamientos y accesos** que abre la ficha del coto en el móvil sin registro ni descarga.
  - Reconocimiento automático del formato QR/comprobante de su tienda dentro del Paso 1 de Boletaria.
- **Capa opcional de pago (solo tras validar el piloto de otoño 2027, contrato menor anual no autorrenovable):**
  - **Municipio (290 €/año + IVA):** informe agregado de temporada por monte y semana (con umbral mínimo de privacidad **≥ 20 usuarios únicos**, nunca puntos ni datos personales) + mapa embebible del coto y avisos para la web municipal.
  - **Entidad multi-monte (900–1.800 €/año + IVA, ej. Montes de Soria o Pinares de Urbión):** cobertura de todos sus montes/municipios + carga asistida de límites y calendario de batidas + informes agregados por sector.

### 4.3 Propuesta C — Para Ayuntamientos pequeños sin plataforma digital (Nivel 3 — Piloto ideal 2027)

**Aplica a:** Lozoya, El Tiemblo (`AV-50001`), Canencia (`sedelectronica`), Casillas (`AV-50004`), Neila (`BU-50013`) y los municipios con MUPs en Madrid que decidan ordenar su aprovechamiento.

**Realidad:** venden presencialmente (bar, estanco, oficina de turismo), piden instancia en sede electrónica o carecen de información pública. Tienen poco personal técnico, presupuestos ajustados y necesitan máxima simplicidad jurídica.

**Propuesta en dos escalones (conciliando agilidad y rigor jurídico de `INSTITUCIONAL.md`):**

1. **Escalón 1 — Piloto gratuito de otoño 2027 («Coto verificado», 0 €, cero fricción LCSP/RGPD):**
   - Revisión conjunta de límites, tarifa, cupo y **puntos exactos de venta presencial con horario y mapa** (evita viajes en balde el domingo a las 8:00).
   - Panel de avisos en 1 clic (batidas, cierres, cupo de vehículos en El Tiemblo) y carteles QR en 2–3 accesos principales.
   - Sin encargo de tratamiento (art. 28 RGPD) ni cobro de dinero público; dedicación estimada del ayuntamiento: **~1 hora inicial + 2 minutos por aviso**.
2. **Escalón 2 — Módulo opcional de emisión digital llave en mano (2028, solo si el ayuntamiento lo solicita explícitamente tras el piloto):**
   - **Arquitectura jurídicamente limpia (Boletaria NO recauda tasas públicas):** el pago de la tasa/precio público entra **directamente en el TPV virtual Redsys/CecaBank del Ayuntamiento** (o cuenta municipal habilitada vía pasarela oficial/Stripe Connect con liquidación directa a cuenta bancaria del titular), nunca en una cuenta de Boletaria.
   - **Qué entrega Boletaria como proveedor SaaS tecnológico:**
     - Formulario web/móvil de expedición en 30 segundos (seleccionar fecha, modalidad local/foráneo, datos del titular).
     - Generación instantánea de **PDF + QR firmado criptográficamente (HMAC/Ed25519)** que se guarda en la cartera de Boletaria y se envía por email.
     - **Web-app de verificación instantánea para agentes forestales / guardas rurales** (escaneo de QR incluso con baja cobertura mediante clave pública/caché del día).
     - Panel de liquidación y cierre de cupo diario en 1 clic (ideal para limitar aforos como El Tiemblo).
   - **Encuadre legal y precio orientativo:** contrato menor anual de servicios tecnológicos (LCSP art. 118, < 15.000 € sin IVA, sin prórroga automática), acompañado de contrato de encargo de tratamiento (art. 28 RGPD) y autoevaluación ENS categoría básica. Tarifa fija modesta acorde a presupuesto rural (p. ej. **490–890 €/año + IVA** o paquete conjunto con informe y avisos, evaluando el techo real frente a «Cotos de setas» y Bandomóvil durante el piloto).

---

## 5. Requisitos previos técnicos en Boletaria (antes de lanzar el piloto)

Para que las promesas del plan y de `DOSIER_AYUNTAMIENTOS.md` sean 100 % ciertas antes de contactar con titulares:

1. **Visibilidad gratuita garantizada:** confirmar que permisos, límites, zonas quemadas y avisos de cierre son 100 % visibles en el plan Gratis (ya alineado en web y móvil tras los cambios de diciembre 2026).
2. **Panel de cierres dinámicos sin tocar código:** migrar los cierres temporales (hoy codificados en `legal.npz` / `legal_refs.json`) a una tabla/documento administrable en Supabase (`coto_notices`: `ref_id`, `kind`, `title`, `body`, `starts_at`, `expires_at`, `published_by`, `verified_at`, `official_url`) con caducidad automática que el backend fusione en `/api/inspect`, `/api/cotos` y Recolector+.
3. **Ficha pública de coto sin registro (`/coto/<slug>`):** página ligera optimizada para abrir desde carteles QR en campo (estado de hoy, cierres activos, tarifa, enlace oficial y fecha de última confirmación por el titular).
4. **Paso 1 en producción:** WebView asistido + *Share Sheet* móvil + endpoint `POST /api/account/permits/import` con parsers para los 4 formatos principales (Micocyl, Montes de Soria/Urbión, Rascafría/Miraflores, OAPN) y guardado del PDF/imagen original offline.
5. **Saneamiento previo de datos internos (pendientes de `INSTITUCIONAL.md` §6):**
   - Resolver la contradicción de **El Tiemblo** (`ACTIVE_ZONES_LICENSES.md` lo cita como Micocyl `AV-50.006`, mientras `legal_refs.json` lo marca como acotado propio `AV-50001`).
   - Comprobar si **`SO-50002` (Cidones)** y **`SO-50003` (Junta en Soria)** pasaron efectivamente a **Montes de Soria** en 2025.
   - Revisar el bando vigente de **Canencia** (`canencia.sedelectronica.es`).

---

## 6. Top 5 candidatos concretos para el Piloto 2027

Elegidos con criterio de **diversidad tecnológica (Niveles 2, 3A y 3B)**, **impacto en hectáreas/fronteras conflictivas** y **velocidad de decisión municipal** (manteniendo el objetivo de cerrar **3 titulares piloto activos** en primavera–verano de 2027, con 2 de reserva):

| Prioridad | Candidato | Nivel | Comarca / Hectáreas | Por qué es un candidato excelente | Qué validamos en el piloto |
|---:|---|---|---|---:|---|
| **1** | **Ayuntamiento de Rascafría** *(Madrid)* | **Nivel 2** (web propia con QR + oficina turismo) | Lozoya / Segovia (**6.317,5 ha**, 10 MUPs) | Mayor coto regulado de la Sierra de Madrid; linda directamente con zonas prohibidas del PNSG y Uso Restringido B (`2.702,8 ha`). Alta afluencia de fin de semana. | Valor de «Coto verificado» + reducción de incidencias en frontera PNSG + autocaptura Paso 1 del QR municipal. |
| **2** | **Ayuntamiento de Miraflores de la Sierra** *(Madrid)* | **Nivel 2** (WooCommerce municipal) | Lozoya (**1.219,0 ha**, MUP 13 y 140) | Tiene tienda online clara (5 €/día) y **calendario frecuente de batidas de caza** donde los avisos geolocalizados con caducidad resuelven un problema de seguridad real. | Uso autónomo del panel de avisos de batidas con caducidad + enlace a WooCommerce municipal + disposición a pagar 290 €/año. |
| **3** | **Ayuntamiento de Lozoya** *(Madrid)* | **Nivel 3A** (venta solo presencial para visitantes) | Lozoya (**626,2 ha**, MUP 85 y 87) | Pegado a Rascafría y PNSG; los visitantes descubren tarde que no se puede comprar online. Decisión rápida en ayuntamiento pequeño. | Ficha verificada con puntos presenciales/horarios + validación de demanda real para el módulo de emisión digital sobre TPV municipal (Escalón 2). |
| **4** | **Ayuntamiento de El Tiemblo (`AV-50001`)** *(Ávila)* | **Nivel 3A** (presencial / oficina turismo + control de aforo) | Ávila Gredos / Sierra Oeste (**1.865,9 ha**) | Frontera crítica con Micocyl Gredos (`AV-50003`) y Monte 60 Iruelas quemado (`5.484,9 ha`), además de control de aforo en el Castañar. Mucho dolor informativo para el visitante. | Claridad de fronteras (`AV-50001` vs Micocyl) + avisos de aforo/incendios + validación de interés en pase digital municipal. |
| **5** | **Ayuntamiento de Casillas (`AV-50004`)** *(Ávila)* *(o Canencia en Madrid, 2.546,2 ha)* | **Nivel 3B / 3C** (sin canal online documentado) | Ávila Gredos (**394,9 ha**) *(Canencia: 2.546,2 ha)* | Representa el caso real de los 9 acotados CyL «sin información oficial en internet» (o sede electrónica compleja en Canencia). Permite probar captación rápida de datos de titulares pequeños. | Coste real de incorporar un titular sin digitalización y validar si «Coto verificado» 0 € basta para mantener sus datos al día. |

*(En paralelo a estos 5 municipios, **Micocyl / Cesefor** y **Montes de Soria** se abordan a partir de Q2–Q3 2027 como **colaboradores de datos y cierres**, nunca como competencia, presentando ya métricas reales de uso de Paso 1 y del piloto municipal).*

---

## 7. Hoja de ruta priorizada (Q1–Q4 2027)

*Condición de entrada para el contacto institucional (alineada con `DOSIER_AYUNTAMIENTOS.md`): que Boletaria esté abierta al público (fin de beta cerrada) y que las fichas públicas sin registro + avisos dinámicos estén operativos.*

| Trimestre | Hito técnico (Boletaria) | Hito institucional / comercial | Criterio de paso (Gate) |
|---|---|---|---|
| **Q1 2027** *(Ene–Mar)* | • Implementar **Paso 1 completo**: WebView asistido + *Share Sheet* + `permisos@boletaria.es` + parsers (Micocyl, Montes de Soria, Urbión, Rascafría, Miraflores, OAPN) + guardado offline de PDF original.<br>• Saneamiento de datos (`El Tiemblo`, `SO-50002/003`, `Canencia`). | • Preparar fichas en borrador de los 5 candidatos.<br>• Completar datos de contacto/fiscales en `DOSIER_AYUNTAMIENTOS.md`.<br>• Revisión legal rápida (RGPD art. 28 / ENS básico) antes de ofrecer cualquier módulo de pago futuro. | Paso 1 probado end-to-end con permisos reales de al menos 4 portales distintos; 0 almacenamiento de tarjetas. |
| **Q2 2027** *(Abr–Jun)* | • Lanzar tabla `coto_notices` (avisos con caducidad automática y autoría) + formulario web simple para gestores.<br>• Lanzar página pública `/coto/<slug>` sin login + generador de carteles QR. | • Contactar con los 5 candidatos para cerrar **3 titulares piloto** (meta: 1 Nivel 2 + 1 Nivel 3A + 1 Ávila/3B).<br>• Primera toma de contacto informativa con **Cesefor/Micocyl** enfocada en cierres (caso Iruelas) y *deep-links*. | Al menos **3 titulares** aceptan participar en el piloto gratuito de otoño 2027 (sin coste ni permanencia). |
| **Q3 2027** *(Jul–Sep)* | • Incorporar correcciones de polígonos y normas reportadas por los 3 titulares.<br>• Habilitar contador agregado de lecturas QR y consultas semanales (con umbral de privacidad ≥ 20 usuarios únicos).<br>• Apertura pública de Boletaria y tarifa Fundadores (ago 2027). | • Los 3 titulares confirman su ficha («Confirmado por el titular»).<br>• Colocación de carteles QR en 2–3 accesos principales de cada piloto.<br>• Pedir (si desean compartirlo) totales agregados de permisos diarios para medir impacto real. | Al menos **2 de 3 titulares** han validado ficha y límites antes del 15 de septiembre. |
| **Q4 2027** *(Oct–Dic)* | • Operación en vivo de temporada: monitorización de avisos (SLA: ningún aviso caducado/erróneo visible > 24 h).<br>• Medición de uso real de Paso 1 (qué portales convierten mejor y dónde hay fricción). | • Publicación autónoma de avisos de batidas/cierres por los pilotos.<br>• Presentar resultados preliminares a **Montes de Soria** y **Cesefor/Micocyl** para abrir vía de feed oficial de avisos en 2028.<br>• Conversación temprana (antes de presupuestos 2028) sobre renovación y posible módulo llave en mano en Nivel 3. | **Umbrales de éxito del piloto (≥ 4 de 5):**<br>1. ≥ 2/3 fichas confirmadas.<br>2. ≥ 3 avisos publicados por titulares.<br>3. 0 avisos caducados > 24 h.<br>4. ≥ 200 lecturas QR.<br>5. ≥ 1 titular dispuesto por escrito a contratar en 2028. |
| **Ene 2028** | • Publicación de informe transparente de 1 página por piloto.<br>• Decisión *Go/No-Go* para construir el Escalón 2 (emisión digital sobre TPV municipal) y/o API con Micocyl. | • Si se cumple el gate: propuesta de contrato menor anual (290 € Municipio / 900–1.800 € Multi-monte / paquete emisión TPV municipal).<br>• Si no se cumple: mantener «Coto verificado» gratuito como ventaja de calidad de datos y no asignar ingresos B2G al plan financiero. | Decisión documentada con métricas reales de campaña. |
