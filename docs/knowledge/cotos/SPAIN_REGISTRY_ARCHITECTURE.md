# Arquitectura del Repositorio Nacional de Cotos Micológicos (`data/cotos_registry/`)

> **Versión del esquema:** `1.0.0`  
> **Fecha de creación:** `2026-12-12`  
> **Archivos clave:**  
> - Esquema JSON Schema: [`data/cotos_registry/schema.json`](../../../data/cotos_registry/schema.json)  
> - Región activa piloto (Madrid + colindantes): [`data/cotos_registry/es_madrid.json`](../../../data/cotos_registry/es_madrid.json)  
> - Hoja de ruta de expansión España: [`data/cotos_registry/es_expansion_roadmap.json`](../../../data/cotos_registry/es_expansion_roadmap.json)

---

## 1. Propósito y Principios de Diseño

El catálogo legado [`data/cotos_espana_catalogo.json`](../../../data/cotos_espana_catalogo.json) nació como una lista plana de referencia visual para la demo inicial de la Cartera QR. Para escalar Boletaria a toda España (mapa interactivo, alertas fronterizas, agente *Recolector+* y futura intermediación B2B de licencias) se ha diseñado el repositorio estructurado `data/cotos_registry/` bajo cinco principios:

1. **Particionado por Comunidad Autónoma:** Un archivo por región activa (`es_madrid.json`, `es_castilla_y_leon.json`, `es_aragon.json`, etc.) para mantener revisiones anuales limpias, diffs pequeños en Git y carga selectiva por zona.
2. **Validación estricta por esquema (`schema.json`):** Todo archivo nuevo o actualizado debe pasar validación sintáctica (`python3 -m json.tool`) y semántica (`jsonschema`) antes de pasar a producción.
3. **Separación clara entre *Comarca de Boletaria* y *Jurisdicción de Coto*:** Una comarca ecológica (ej. `guadarrama_lozoya`) contiene múltiples municipios con regímenes y precios distintos, además de áreas de Parque Nacional prohibidas y cotos colindantes de otra Comunidad Autónoma. El esquema modela explícitamente esa relación N:M mediante `boletaria_zone_ids` y `is_adjacent_cross_border`.
4. **Trazabilidad y caducidad de datos legales:** Cada entrada y cada URL incluyen `verified_at`, `confidence` (`alta` | `media` | `baja`) y `next_review_before`. La aplicación puede degradar automáticamente un enlace antiguo a aviso de precaución si se supera la fecha de revisión.
5. **Convivencia no destructiva:** `data/cotos_espana_catalogo.json` permanece intacto mientras ingeniería migra progresivamente los consumidores (`engine.py`, `server.py`, `web/app.js` y *Recolector+*).

---

## 2. Anatomía del Esquema (`data/cotos_registry/schema.json`)

El esquema soporta dos tipos de documento mediante discriminador `registry_type`:

### 2.1. `active_region` (p. ej. `es_madrid.json`)

| Bloque | Campos principales | Uso en Boletaria |
| :--- | :--- | :--- |
| **Cabecera** | `schema_version`, `region_code` (ISO 3166-2, ej. `ES-MD`), `updated_at`, `verified_at`, `disclaimer` | Control de vigencia y avisos legales globales. |
| **`legal_framework[]`** | `code`, `title`, `scope`, `key_effect`, `official_url` | Referencias normativas citables por *Recolector+* y páginas de ayuda. |
| **`pilot_zones[]`** | `zone_id` (coincidente con `config/madrid_zones.yaml`), `aliases`, `bbox_wgs84`, `coto_ids`, `adjacent_coto_ids`, `prohibited_alerts`, `studio_banner_copy` | Banner contextual en Studio al seleccionar comarca y alertas fronterizas. |
| **`entries[]`** | Un objeto por cada coto regulado, zona prohibida o área sin coto | Ficha detallada al clicar en el mapa, Cartera QR y RAG de *Recolector+*. |

#### Convenciones clave de `entries[]`
- **`id`:** Slug determinista con formato `es-<codigo_provincia_2letras>-<nombre-kebab>` (ej. `es-md-rascafria`, `es-sg-valsain`, `es-av-micocyl-avila-tiemblo`).
- **`legal_zone_code`:** Alineado exactamente con `src/boletus_madrid/geo/pilot_data.py`:
  - `0`: **Prohibido** (Parque Nacional Reserva/Uso Restringido A, Hayedo de Montejo, Muniellos, Ordesa).
  - `1`: **Regulado** (Coto micológico obligatorio o permiso por bando municipal).
  - `2`: **General / Sin coto específico** (Normativa autonómica/titularidad, sin pase online de pago).
- **`channel` y `requires_printed_copy`:** Permite avisar en tiempo real si el coto exige imprimir el PDF en papel (crítico en Navarra) o acudir presencialmente (Lozoya) o tramitar con antelación por Sede Electrónica (Canencia).
- **`intermediation`:** Modela `api_available`, `api_type`, `b2b_partner_program`, `feasibility_phase`, `required_user_fields` y `technical_barriers` para habilitar selectivamente el checkout integrado en Fase 2–3 sin tocar código condicional por municipio.

### 2.2. `expansion_roadmap` (`es_expansion_roadmap.json`)

Cataloga las 10 próximas Comunidades Autónomas priorizadas por demanda verificada, afinidad con *Boletus* y madurez B2B:

| Ola | Prioridad | CCAA (`region_code`) | Modelo regulatorio | Portal / Ente tractor | Madurez B2B (1–5) | Archivo destino futuro |
| :--- | :---: | :--- | :--- | :--- | :---: | :--- |
| **Ola 1 (Corto plazo)** | #1 | **Castilla y León** (`ES-CL`) | Red autonómica unificada (Decreto 31/2017) | Micocyl (Cesefor) + Montes de Soria + OAPN | **5 / 5** | `es_castilla_y_leon.json` |
| **Ola 1 (Corto plazo)** | #2 | **Aragón** (`ES-AR`) | Parques y cotos regulados (Decreto 179/2014) | MicoAragón + Comunidad de Albarracín | **4 / 5** | `es_aragon.json` |
| **Ola 1 (Corto plazo)** | #3 | **Navarra** (`ES-NC`) | Parques micológicos con cupo (papel obligatorio) | Ultzama + Erro-Roncesvalles + Irati | **3 / 5** | `es_navarra.json` |
| **Ola 1 (Corto plazo)** | #4 | **La Rioja** (`ES-RI`) | Decreto 1/2015 (prohibido L y M) + acotados | MicoCebollera + Gobierno de La Rioja | **3 / 5** | `es_la_rioja.json` |
| **Ola 2 (Medio plazo)** | #5 | **País Vasco** (`ES-PV`) | Descentralizado foral + parques micológicos | Gorbeialdea + Diputaciones Forales | **3 / 5** | `es_pais_vasco.json` |
| **Ola 2 (Medio plazo)** | #6 | **Cataluña** (`ES-CT`) | Predominio bosque privado (sin carnet único) | Gencat (Medi Ambient) + ayuntamientos Pirineo | **1 / 5** | `es_cataluna.json` |
| **Ola 2 (Medio plazo)** | #7 | **Galicia** (`ES-GA`) | Decreto 73/2020 + Montes Veciñais (MVMC) | Consellería do Medio Rural + MVMC | **2 / 5** | `es_galicia.json` |
| **Ola 2 (Medio plazo)** | #8 | **Extremadura** (`ES-EX`) | MUP locales + fincas privadas (sin red única) | Junta de Extremadura + Mancomunidades Cáceres | **2 / 5** | `es_extremadura.json` |
| **Ola 3 (Consolidación)** | #9 | **Andalucía** (`ES-AN`) | Ley 3/2026 + cupos provinciales en monte público | Junta de Andalucía (Portal Ambiental) | **1 / 5** | `es_andalucia.json` |
| **Ola 3 (Consolidación)** | #10 | **Asturias** (`ES-AS`) | Descentralizado por concejo y PRUG | Principado de Asturias + Concejos | **1 / 5** | `es_asturias.json` |

---

## 3. Guía Operativa para Futuras Sesiones

### 3.1. Cómo añadir una nueva Comunidad Autónoma

1. **Consultar la ficha de partida** en [`es_expansion_roadmap.json`](../../../data/cotos_registry/es_expansion_roadmap.json) para obtener `region_code`, `primary_statute`, portales oficiales y nombre del archivo destino (`target_registry_file`, p. ej. `data/cotos_registry/es_castilla_y_leon.json`).
2. **Investigar y verificar fuentes oficiales** de cada comarca/acotado:
   - Normativa autonómica vigente (decreto/ley forestal y cupos en montes libres).
   - Listado exacto de códigos de acotado (ej. `PMSO-50.001`, `SG-50.002`), tarifas foráneos/vinculados, cupos, tallas mínimas, días prohibidos (ej. lunes/martes en La Rioja) y requisito de copia impresa.
   - Polígonos o `bbox_wgs84` de cada coto y de **todas las zonas estrictamente prohibidas** (Parques Nacionales, Reservas Integrales).
3. **Crear `data/cotos_registry/es_<ccaa>.json`** siguiendo `registry_type: "active_region"` y copiando la estructura de `es_madrid.json`.
4. **Validar sintaxis y esquema** ejecutando el comando estándar:
   ```bash
   python3 -m json.tool data/cotos_registry/es_<ccaa>.json > /dev/null
   python3 -c "
   import json, jsonschema
   from pathlib import Path
   base = Path('data/cotos_registry')
   schema = json.loads((base / 'schema.json').read_text(encoding='utf-8'))
   doc = json.loads((base / 'es_<ccaa>.json').read_text(encoding='utf-8'))
   jsonschema.validate(doc, schema)
   print('VALID OK')
   "
   ```
5. **Documentar las comarcas activas** en un informe complementario `docs/knowledge/cotos/REGION_<CCAA>_LICENSES.md` o ampliar `ACTIVE_ZONES_LICENSES.md` si se añaden a la lista activa de producción.
6. **Actualizar `es_expansion_roadmap.json`** si cambia el estado de madurez B2B o el enlace oficial principal.

### 3.2. Protocolo de Revisión Anual Pre-Temporada (Agosto – Septiembre)

Las ordenanzas municipales y bandos de temporada suelen publicarse entre **finales de agosto y mediados de octubre**. Cada año, **antes del 1 de septiembre** (`next_review_before`), se debe ejecutar este checklist:

1. **Auditoría automática de frescura y enlaces:** Recorrer todos los `entries[*].official_urls[*].url` comprobando códigos HTTP (detectar 404, redirecciones rotas o dominios caducados) y señalar cualquier entrada con `next_review_before <= hoy`.
2. **Revisión de bandos municipales en Madrid y Ola 1:**
   - Comprobar si ayuntamientos previamente sin coto (Alameda del Valle, Pinilla, Puebla de la Sierra, Cercedilla, Rozas de Puerto Real) han aprobado nueva ordenanza o coto en el BOCM.
   - Verificar si Rascafría, Miraflores, Lozoya, Canencia o La Pedriza han modificado tarifas (5 € → X €), cupos (5 vs 10 kg) o puntos físicos de expedición.
   - Revisar en Micocyl / Montes de Soria / OAPN Valsaín las tarifas de la nueva campaña y posibles cambios en convenios de reconocimiento mutuo.
3. **Calendarios de caza / monterías:** Confirmar que los avisos de temporada incluyen enlace actualizado al calendario de batidas de cada municipio (especialmente Miraflores, Canencia, Sierra del Rincón y Pirineo).
4. **Actualización de fechas:** Incrementar `updated_at`, `verified_at` y fijar `next_review_before` al `01-09` del año siguiente.

---

## 4. Integración con Mapa, Cartera QR y Agente Recolector+

Esta arquitectura está preparada para alimentar directamente tres subsistemas de Boletaria sin duplicar lógica ni hardcodear URLs:

### 4.1. Mapa 3D y Motor Geoespacial (`src/boletus_madrid/model/engine.py` y `geo/`)
- **Reemplazo de `_resolve_permit_info()`:** En lugar de reglas `if/elif` con URLs fijas (que ya han quedado desfasadas en `alto_guadarrama`), crear un cargador `CotosRegistryLoader` que indexe `data/cotos_registry/es_*.json` en memoria al arrancar el servidor.
- **Resolución espacial por punto `(lon, lat, zone_id, legal_id)`:**
  1. Si `legal_id == 0`, devolver la entrada con `legal_zone_code == 0` que intersecte el punto (Hayedo de Montejo o PNSG Art. 59) con alerta roja bloqueante.
  2. Si `legal_id == 1` o `2`, cruzar contra los polígonos oficiales (IDEM / MUP / Micocyl GeoJSON cuando estén cargados) o, como fallback, contra `bbox_wgs84` + `boletaria_zone_ids`.
  3. Devolver en el payload de inspección: `coto_id`, `name`, `regime`, `permit_required`, `fees_eur`, `quotas`, `official_urls[0]`, `requires_printed_copy`, `practical_warnings` y `verification.verified_at`.
- **Alertas de frontera activa:** Cuando el punto consultado esté a <2 km del borde de una comarca con `adjacent_coto_ids` (p. ej. Puerto de Navacerrada, Navafría o Castañar de Rozas), mostrar tarjeta secundaria advirtiendo del cambio de jurisdicción (Valsaín OAPN o Micocyl CyL).

### 4.2. Cartera de Permisos / QR (`src/boletus_madrid/account/store.py` y Studio UI)
- **Selector estructurado de coto:** Al añadir un permiso en la Cartera, poblar el desplegable desde `entries` filtrando `permit_required == true`, autocompletando `municipality`, `daily_quota_kg` y enlace oficial.
- **Avisos operativos en tarjeta de permiso:**
  - Si `requires_printed_copy == true` (p. ej. Lozoya presencial o Ultzama/Erro), mostrar badge destacado: **«Llevar impreso en papel»**.
  - Si `intermediation.feasibility_phase == "phase_3_integrated_checkout"` (en el futuro), activar botón «Comprar en 1 clic»; en Fase 1–2 mostrar «Tramitar en portal oficial» + «Subir mi PDF/QR a la Cartera».

### 4.3. Agente *Recolector+* (Asistente de Campo con RAG Cero-Alucinación)
- **Tool determinista `lookup_coto_regulation(zone_id | municipality | lon, lat)`:** En lugar de que el LLM responda sobre normativa micológica de memoria (alto riesgo de error legal o multas al usuario), *Recolector+* debe invocar obligatoriamente esta herramienta sobre `data/cotos_registry/`.
- **Reglas de respuesta de *Recolector+*:**
  1. Citar siempre el régimen exacto (`prohibido_total`, `coto_regulado_obligatorio`, etc.), la tarifa foránea, el cupo y la fecha `verified_at`.
  2. Incluir el enlace oficial verificado (`official_urls`) y cualquier aviso de `practical_warnings` (p. ej., *"El permiso de Micocyl NO sirve en Valsaín"* o *"En Canencia requiere sede electrónica previa"*).
  3. Si `verification.confidence != "alta"` o `hoy > next_review_before`, añadir advertencia explícita para que el usuario confirme el bando vigente con el Ayuntamiento antes de desplazarse.
