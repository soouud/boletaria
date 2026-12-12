# Licencias, Normativa y Cotos Micológicos — Comarcas Piloto Activas (Comunidad de Madrid + Colindantes)

> **Última verificación documental y web:** `2026-12-12`  
> **Próxima revisión obligatoria pre-temporada:** `2027-09-01`  
> **Dataset estructurado asociado:** [`data/cotos_registry/es_madrid.json`](../../../data/cotos_registry/es_madrid.json)  
> **Aviso legal:** Las tarifas, cupos, bandos de apertura y restricciones por batidas de caza se aprueban o actualizan cada temporada por cada Ayuntamiento u organismo gestor. Consultar siempre el portal oficial enlazado antes de recolectar.

---

## 1. Marco Normativo General en la Comunidad de Madrid

A diferencia de comunidades con un sistema autonómico unificado (como Castilla y León con Micocyl), **la Comunidad de Madrid carece de una licencia micológica única regional y de un cupo general uniforme**. La legalidad de recolectar en un punto concreto depende de tres capas superpuestas:

1. **Titularidad del monte — Ley 43/2003, de Montes (Estatal):** Los hongos son un aprovechamiento forestal perteneciente al propietario del terreno. En **fincas privadas** está prohibido recolectar sin autorización expresa del titular, aunque el terreno no esté cercado ni señalizado.
2. **Marco autonómico — Ley 16/1995, Forestal y de Protección de la Naturaleza de la Comunidad de Madrid:** Reconoce los hongos como recurso forestal susceptible de regulación y permite que los Ayuntamientos ordenen el aprovechamiento en sus Montes de Utilidad Pública (MUP) mediante ordenanzas y planes de aprovechamiento. El **Cuerpo de Agentes Forestales de la Comunidad de Madrid** ejerce la vigilancia, pudiendo realizar controles de peso, herramientas y permisos, y levantar actas con decomiso y sanción.
3. **Espacios Naturales Protegidos (PRUG y Sitios Naturales):**
   - **Parque Nacional de la Sierra de Guadarrama — Decreto 18/2020 (PRUG, art. 59):** Prohíbe tajantemente la recolección en **Zonas de Reserva** y **Zonas de Uso Restringido tipo A**. En el resto del Parque Nacional, la recolección **solo está permitida en áreas que cuenten con un Plan de Aprovechamiento Micológico aprobado** y portando el permiso correspondiente del Ayuntamiento u organismo gestor.
   - **Hayedo de Montejo (Sitio Natural de Interés Nacional / Patrimonio Mundial UNESCO):** Prohibición absoluta de recolectar hongos, frutos, flora o minerales y obligación de circular exclusivamente en visita guiada con entrada autorizada.

### Reglas universales de campo (aplicables en todas las comarcas)

| Aspecto | Norma estándar exigible |
| :--- | :--- |
| **Recipiente** | Cesta rígida o recipiente aireado (mimbre/castaño) que permita la dispersión de esporas. **Prohibidas bolsas de plástico** y cubos cerrados. |
| **Herramienta de corte** | Navaja, cuchillo o tijera (hoja habitual **< 11 cm**). **Prohibidos rastrillos, azadas, hoces** o cualquier útil que remueva el mantillo o dañe el micelio. |
| **Horario** | Exclusivamente diurno (**de orto a ocaso**). Prohibida la recolección nocturna con linternas. |
| **Documentación** | Llevar siempre **DNI/NIE original** + permiso (digital o impreso según exija el coto). El permiso de un municipio **NO** sirve en otro colindante. |
| **Tráfico rodado** | Ningún permiso micológico autoriza circular con vehículos a motor por pistas forestales cerradas ni aparcar fuera de áreas habilitadas. |

---

## 2. Mapa Resumen de las 4 Comarcas Piloto Activas

Los identificadores canónicos corresponden a `config/madrid_zones.yaml` (se indican los alias habituales de planificación entre paréntesis):

| `zone_id` (alias) | Comarca | Régimen dominante | Permiso foráneo típico | Cupo recreativo | Geovallas críticas (Prohibido) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`guadarrama_lozoya`** (`lozoya`) | Valle del Lozoya – Morcuera – Canencia | **Cotos municipales regulados** (Rascafría, Miraflores, Lozoya, Canencia, Bustarviejo) | **5 €/día** (online con QR en Rascafría/Miraflores; presencial en Lozoya; sede+transferencia en Canencia) | **5–10 kg/día** según municipio | Peñalara, Cuerda Larga y Zonas Reserva/Uso Restringido A del PNSG |
| **`alto_guadarrama`** (`guadarrama_oeste`) | Alto Guadarrama (Navacerrada – Fuenfría) | **Altamente restringido (PNSG)** en vertiente madrileña; **cotos regulados** al cruzar a Segovia | **Sin venta libre online** en Fuenfría; **5 €/día** en Valsaín (OAPN) o Micocyl El Espinar | **0 kg** en PNSG sin plan; **5 kg/día** en Valsaín/Micocyl | Valle de la Fuenfría (PNSG), Siete Picos, Bola del Mundo, Umbría de Siete Picos |
| **`sierra_rincon`** | Sierra del Rincón (Montejo – Puebla) | **Doble régimen:** Prohibido total en Hayedo; monte público abierto sin coto unificado fuera | **0 €** fuera del Hayedo (sujeto a bandos y titularidad) | **0 kg** en Hayedo; **máx. 3 kg/día** prudencial fuera | **Hayedo de Montejo** (prohibición absoluta) + fincas privadas |
| **`sierra_oeste`** | Sierra Oeste (Cenicientos – Cadalso – Rozas) | **Sin coto online unificado** en Madrid (titularidad + bandos locales); **Micocyl obligatorio** al cruzar a Ávila | **0 €** en MUP abierto de Madrid; **5 €/día** en El Tiemblo (Micocyl AV-50.006) | **Máx. 3 kg/día** prudencial en Madrid; **5 kg/día** en Micocyl Ávila | Alta densidad de fincas privadas y cotos de caza; frontera con Ávila |

---

## 3. Ficha Detallada por Comarca Piloto

### 3.1. `guadarrama_lozoya` (alias `lozoya`) — Valle del Lozoya · Morcuera · Canencia

- **Bounding Box WGS84 (`config/madrid_zones.yaml`):** `lon [-3.94, -3.70]`, `lat [40.81, 40.95]`
- **Municipios incluidos:** Rascafría (incl. Oteruelo del Valle), Miraflores de la Sierra, Lozoya, Canencia, Bustarviejo (flanco SE), Alameda del Valle, Pinilla del Valle y Garganta de los Montes.
- **Cotos colindantes inmediatos:** La Pedriza y Hoya de San Blas (Manzanares El Real / Soto del Real al sur), Montes de Valsaín (OAPN al oeste), Micocyl Segovia — Navafría (`SG-50.002` al norte tras cruzar el puerto).

#### Desglose municipal de permisos y enlaces oficiales

| Municipio / Coto | Régimen | Canal de tramitación | Enlace oficial | Tarifas foráneos (vinculados AIS-PNSG) | Cupo recreativo | Nivel de confianza |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Rascafría y Oteruelo** | Coto regulado obligatorio | **Online (QR)** en tienda virtual + presencial (Ayto. L-V 08–15h / Of. Turismo fines de semana) | [www.rascafria.org](https://www.rascafria.org) · [rascafria.org/informacion-micologica/](https://www.rascafria.org/informacion-micologica/) · [turismorascafria.es](https://www.turismorascafria.es) | **5 €/1 día · 10 €/2 días** (bonificado presencial con padrón AIS) | **10 kg/día** (menores <14 exentos acompañados) | **Alta** (portada) / **Media** (ruta secundaria) |
| **Miraflores de la Sierra** (MUP 13 y 140) | Coto regulado obligatorio (en vigor desde oct. 2022) | **Online con tarjeta** + presencial (Recaudación L-V / Of. Turismo S-D con tarjeta) | [www.mirafloresdelasierra.es](https://www.mirafloresdelasierra.es) (Trámites / Medio Ambiente) | **5 €/jornada** (tarifas reducidas locales y vinculados AIS) | **5–10 kg/día** según pase vigente | **Alta** |
| **Lozoya** | Coto regulado obligatorio | **Solo presencial** para visitantes: Bar-Restaurante «Los Amigos» (C/ Carlos Ruiz, 6) o Ayuntamiento | [www.lozoya.es/coto-micologico](https://www.lozoya.es/coto-micologico) · [www.lozoya.es](https://www.lozoya.es) | **5 €/día** foráneo · **3 €/día** vinculado · **100 €/temporada** vinculado | **10 kg/día** | **Alta** |
| **Canencia** | Permiso por bando municipal anual | **Sede Electrónica (Cl@ve / cert. digital)** + justificante ingreso bancario (CaixaBank), o registro presencial | [canencia.sedelectronica.es](https://canencia.sedelectronica.es) · [www.canencia.es](https://www.canencia.es) | **5 €/día** foráneo (**máx. 2 días/temporada**) · Vinculado: **3 €/1d · 7 €/2d · 15 €/temp.** | **10 kg/día** | **Alta** |
| **Bustarviejo** (flanco SE) | Permiso por Ordenanza Fiscal nº 27 | **Autoliquidación en Sede Electrónica** / carpeta tributaria | [www.bustarviejo.org](https://www.bustarviejo.org) | **~5 €/día** (confirmar tarifa anual en autoliquidación) | **~5 kg/día** | **Media** |
| **Alameda del Valle, Pinilla del Valle y Garganta de los Montes** | Sin coto operativo de venta online actualmente (con superposición PNSG) | Consulta directa al Ayuntamiento (sin tienda online verificada) | [www.alamedadelvalle.es](https://www.alamedadelvalle.es) · [parquenacionalsierraguadarrama.es](https://www.parquenacionalsierraguadarrama.es) | **0 €** solo en MUP exterior no protegido; **prohibido** en PNSG sin plan | **Máx. 3 kg/día** prudencial fuera de PNSG | **Media** |
| **Colindante sur: La Pedriza y Hoya de San Blas** (Manzanares / Soto) | Coto regulado obligatorio | **Online (tarjeta)** | [setaspedrizasanblas.es](https://setaspedrizasanblas.es) | **5 €/1 día · 10 €/2 días · 80 €/temporada** (hasta 31 julio) | **5 kg/día** | **Alta** |

- **Zonas estrictamente prohibidas:** Macizo y Circo de Peñalara, cotas altas de Cuerda Larga / Cabezas de Hierro (Zonas de Reserva y Uso Restringido tipo A del PNSG), sectores de montes en batida de caza y fincas privadas.
- **Avisos prácticos clave:**
  - **Sin interoperabilidad:** Un permiso de Rascafría no habilita en Lozoya, Canencia ni Miraflores. En los puertos de Morcuera y Canencia es muy fácil cruzar de término municipal caminando.
  - **Anticipación en Canencia:** No existe compra rápida el mismo día; requiere transferencia y registro electrónico previo.
  - **Cobertura móvil y caza:** Descargar el QR de Rascafría/Miraflores en local antes de subir; consultar siempre el calendario de monterías de Miraflores la víspera.

---

### 3.2. `alto_guadarrama` (alias `guadarrama_oeste`) — Alto Guadarrama (Navacerrada – Fuenfría)

- **Bounding Box WGS84 (`config/madrid_zones.yaml`):** `lon [-4.12, -3.94]`, `lat [40.73, 40.82]`
- **Municipios madrileños:** Cercedilla, Navacerrada, Los Molinos, Guadarrama, Becerril de la Sierra.
- **Municipios segovianos colindantes inmediatos (a <15 min):** Real Sitio de San Ildefonso (Montes de Valsaín), El Espinar.

#### Situación normativa y alternativas legales inmediatas

| Sector / Coto | Régimen | Canal y enlace oficial | Tarifas foráneos | Cupo recreativo | Confianza |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Valle de la Fuenfría, Siete Picos sur y Navacerrada (Madrid)** | **Prohibido / Restringido (PNSG — PRUG Decreto 18/2020)**. Sin sistema de venta pública de permisos individuales en Cercedilla. Solo jornadas guiadas oficiales. | [www.cercedilla.es](https://www.cercedilla.es) · [www.aytonavacerrada.org](https://www.aytonavacerrada.org) · [www.parquenacionalsierraguadarrama.es](https://www.parquenacionalsierraguadarrama.es) | N/A (no hay pase recreativo individual en venta libre) | **0 kg** en Parque Nacional sin plan aprobado | **Alta** |
| **Colindante norte: Montes de Valsaín (Segovia — OAPN)** | **Coto regulado obligatorio** (Pinar y Matas de Valsaín). **NO válido Micocyl.** | **Online exclusivo:** [www.reservasparquesnacionales.es](https://www.reservasparquesnacionales.es) (pestaña Reservas → Actividad micológica). Tel. Centro Montes de Valsaín: `921 47 00 37`. | Pases de **1 o 2 días consecutivos** (~5 €/día, confirmar tarifa exacta al reservar; temporada solo para empadronados en Segovia) | **5 kg/día** (menores <14 exentos acompañados) | **Alta** |
| **Colindante oeste: Micocyl Segovia — El Espinar / San Rafael (`SG-50.002` y `SG-50.005`)** | **Coto regulado obligatorio** (Decreto 31/2017 CyL). Reconocimiento mutuo entre ambos acotados. **NO válido en Valsaín.** | **Online y App:** [www.micocyl.es](https://www.micocyl.es) · [www.micologiacyl.es](https://www.micologiacyl.es) + puntos PPEP en El Espinar | **5 €/1 día · 8 €/2 días · 40 €/temporada** recreativa (250 € comercial) | **5 kg/día** recreativo (50 kg comercial) | **Alta** |

- **Zonas estrictamente prohibidas:**
  - **Vertiente madrileña:** Interior del Parque Nacional en Valle de la Fuenfría, Siete Picos, Puerto de Navacerrada y Bola del Mundo.
  - **Vertiente segoviana (Valsaín):** La **Umbría de Siete Picos** (entre el Camino Schmid, el arroyo del Telégrafo y la cresta de Siete Picos) está **expresamente excluida de la recolección incluso portando permiso de Valsaín**.
- **Avisos prácticos clave:**
  - **Trampa fronteriza nº 1 de Madrid:** Miles de recolectores compran un pase Micocyl Segovia y entran en Valsaín (o viceversa, o bajan hacia Fuenfría). Son **tres jurisdicciones incompatibles** separadas por apenas unos cientos de metros en el Puerto de Navacerrada y el Puerto de la Fuenfría.
  - **Hallazgo de auditoría del código actual (`src/boletus_madrid/model/engine.py` L92-98):** Actualmente `_resolve_permit_info` enlaza `alto_guadarrama` a `https://setaspedrizasanblas.es` con etiqueta "Cercedilla / Entorno Guadarrama". Ese portal pertenece exclusivamente a Manzanares El Real y Soto del Real (La Pedriza), **no** a Cercedilla/Fuenfría. Se recomienda que el equipo de ingeniería corrija este enlace consumiendo `data/cotos_registry/es_madrid.json`.

---

### 3.3. `sierra_rincon` — Sierra del Rincón (Montejo – Puebla)

- **Bounding Box WGS84 (`config/madrid_zones.yaml`):** `lon [-3.58, -3.38]`, `lat [40.99, 41.13]`
- **Municipios incluidos:** Montejo de la Sierra, Puebla de la Sierra, La Hiruela, Horcajuelo de la Sierra y Prádena del Rincón.

#### Situación normativa

| Sector | Régimen | Enlaces oficiales | Tarifas | Cupo | Confianza |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Hayedo de Montejo (MUP El Chaparral, ~250 ha)** | **PROHIBICIÓN ABSOLUTA** (Sitio Natural de Interés Nacional / UNESCO) | [www.sierradelrincon.org](https://www.sierradelrincon.org) (solo entradas gratuitas de visita guiada) · Tel. Centro de Recursos: `91 869 70 58` | No existen permisos de recolección | **0 kg** | **Alta** |
| **Montes públicos abiertos exteriores (Puebla de la Sierra, La Hiruela, Montejo exterior, Horcajuelo, Prádena)** | **Sin coto micológico unificado de pago** actualmente; sujeto a Ley 43/2003, Ley 16/1995 CM, titularidad y posibles bandos municipales | [www.sierradelrincon.org](https://www.sierradelrincon.org) · [comunidad.madrid/servicios/medio-rural/aprovechamientos-forestales](https://www.comunidad.madrid/servicios/medio-rural/aprovechamientos-forestales) | **0 €** en monte público abierto no acotado | Sin cupo regional único (recomendación prudencial **≤ 3 kg/día** autoconsumo) | **Media** |

- **Zonas estrictamente prohibidas:** Todo el perímetro del Hayedo de Montejo, fincas particulares cercadas o señalizadas, y el paso al otro lado del río Jarama (provincia de Guadalajara — El Cardoso de la Sierra / Hayedo de Tejera Negra, donde rige normativa de Castilla-La Mancha y restricciones del Parque Natural Sierra Norte de Guadalajara).
- **Avisos prácticos clave:**
  - Confirmar telefónicamente con el Centro de Recursos de la Reserva de la Biosfera (`91 869 70 58`) o los Ayuntamientos de Puebla de la Sierra / La Hiruela antes de desplazarse en octubre-noviembre por si existe bando temporal o montería.
  - Cobertura de telefonía móvil prácticamente nula en los valles de Puebla de la Sierra y La Hiruela: llevar mapas y normativa descargados offline.
  - **Nota de auditoría (`pilot_data.py` L313):** Actualmente el generador sintético marca todo el bosque exterior como `legal_zone=1` (Regulado). Documentalmente corresponde a `legal_zone=2` (General sin coto unificado) con geovalla `legal_zone=0` estricta en el Hayedo de Montejo.

---

### 3.4. `sierra_oeste` — Sierra Oeste (Cenicientos – Cadalso – Rozas)

- **Bounding Box WGS84 (`config/madrid_zones.yaml`):** `lon [-4.50, -4.25]`, `lat [40.23, 40.37]`
- **Municipios madrileños:** Rozas de Puerto Real, Cenicientos, Cadalso de los Vidrios y San Martín de Valdeiglesias.
- **Municipios colindantes (Ávila):** El Tiemblo (Castañar de El Tiemblo), Casillas, Navahondilla.

#### Situación normativa

| Sector / Coto | Régimen | Enlaces oficiales y contacto | Tarifas | Cupo | Confianza |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Vertiente madrileña (Castañar de Rozas de Puerto Real, Cenicientos, Cadalso de los Vidrios)** | **Sin coto online unificado**; rige titularidad (Ley 43/2003 y Ley 16/1995 CM) y posibles bandos locales en MUP | [www.rozasdepuertoreal.es](https://www.rozasdepuertoreal.es) (Tel. Ayto. Rozas: `91 864 86 47`) · [comunidad.madrid/servicios/medio-rural/aprovechamientos-forestales](https://www.comunidad.madrid/servicios/medio-rural/aprovechamientos-forestales) | **0 €** en monte público abierto no prohibido | Autoconsumo prudencial **≤ 3 kg/día** (0 kg en fincas privadas sin permiso) | **Media** |
| **Colindante NO: Castañar de El Tiemblo / Gredos Oriental (Ávila — Micocyl `AV-50.006` y `AV-50.003`)** | **Coto regulado obligatorio** (Decreto 31/2017 CyL). Reconocimiento mutuo recreativo entre `AV-50.006` y `AV-50.003`. | **Online y App:** [www.micocyl.es](https://www.micocyl.es) | **5 €/1 día · 30 €/temporada** recreativa (150 € comercial) | **5 kg/día** recreativo (menores <14 exentos) | **Alta** |

- **Zonas estrictamente prohibidas:**
  - Gran densidad de **fincas privadas, castañares particulares y cotos de caza** en Cenicientos, Cadalso y Rozas (prohibido entrar sin permiso expreso del dueño).
  - Cruzar el límite provincial hacia **El Tiemblo / Casillas / Navahondilla (Ávila)** sin permiso Micocyl `AV-50.006`.
- **Avisos prácticos clave:**
  - **Confusión frecuente entre castañares:** El Castañar de Rozas de Puerto Real (Madrid) linda con el Castañar de El Tiemblo (Ávila). El permiso Micocyl **solo sirve en Ávila** y es obligatorio allí; además, en otoño el acceso rodado al Castañar de El Tiemblo tiene control de aforo/tasa de aparcamiento independiente.
  - En temporada de castaña (octubre–noviembre), abstenerse totalmente de recoger castañas o remover la hojarasca con rastrillos.

---

## 4. Registro de Verificación de Fuentes y URLs

| Fuente / URL | Tipo | Fecha verificación | Confianza | Observaciones |
| :--- | :--- | :---: | :---: | :--- |
| `https://www.comunidad.madrid/servicios/medio-rural/aprovechamientos-forestales` | Normativa autonómica CM | 2026-12-12 | **Alta** | Marco forestal general (Ley 16/1995 CM y recomendaciones Agentes Forestales). |
| `https://www.parquenacionalsierraguadarrama.es` | Parque Nacional / PRUG | 2026-12-12 | **Alta** | Zonificación, art. 59 Decreto 18/2020 y mapa interactivo AIS. |
| `https://www.rascafria.org` | Portal municipal / Tienda QR | 2026-12-12 | **Alta** | Acceso oficial a la tienda virtual de permisos foráneos (5 €/1d, 10 €/2d). |
| `https://www.rascafria.org/informacion-micologica/` | Subpágina municipal | 2026-12-12 | **Media** | Subruta histórica; validar cada campaña si el CMS la mueve bajo `/aprovechamiento-micologico/`. |
| `https://www.turismorascafria.es` | Turismo municipal | 2026-12-12 | **Alta** | Horarios de Oficina de Turismo y normas de campo. |
| `https://www.mirafloresdelasierra.es` | Portal municipal / Pago tarjeta | 2026-12-12 | **Alta** | Permisos MUP 13 y 140 (5 €/jornada), mapa y calendario de monterías. |
| `https://www.lozoya.es/coto-micologico` | Portal municipal | 2026-12-12 | **Alta** | Tarifas y punto físico de expedición (Bar-Rest. Los Amigos / Ayto.). |
| `https://canencia.sedelectronica.es` y `https://www.canencia.es` | Sede electrónica / Bandos | 2026-12-12 | **Alta** | Instancia + transferencia bancaria; máx. 2 días/temporada foráneos. |
| `https://www.bustarviejo.org` | Portal municipal / Sede | 2026-12-12 | **Media** | Ordenanza Fiscal nº 27; verificar autoliquidación activa en campaña. |
| `https://www.alamedadelvalle.es` | Portal municipal | 2026-12-12 | **Media** | Sin coto operativo verificado actualmente; monitorizar cada septiembre. |
| `https://www.cercedilla.es` y `https://www.aytonavacerrada.org` | Portales municipales | 2026-12-12 | **Alta** | Confirman ausencia de pase individual online en Fuenfría; jornadas guiadas. |
| `https://setaspedrizasanblas.es` | Portal coto conjunto | 2026-12-12 | **Alta** | Manzanares El Real y Soto del Real (5 €/1d, 10 €/2d, 80 €/temp., 5 kg). |
| `https://www.sierradelrincon.org` | Reserva Biosfera / Hayedo | 2026-12-12 | **Alta** | Prohibición absoluta de recolección en Hayedo de Montejo. |
| `https://www.rozasdepuertoreal.es` | Portal municipal | 2026-12-12 | **Alta** | Contacto oficial (`91 864 86 47`) para confirmar bandos de Sierra Oeste. |
| `https://www.reservasparquesnacionales.es` | OAPN (MITECO) | 2026-12-12 | **Alta** | Expedición exclusiva Montes de Valsaín (5 kg/día, excluye Umbría Siete Picos). |
| `https://www.micocyl.es` y `https://www.micologiacyl.es` | Red Micocyl / Cesefor | 2026-12-12 | **Alta** | Acotados Segovia (`SG-50.002/005`) y Ávila (`AV-50.006/003`), tarifas y cupos. |
