# Matriz de Cuotas por Plan y Estrategia de Visión — Recolector+

> **Alineación comercial:** Todas las cuotas, nombres de planes y promesas están alineados con `web/negocio.html` y diseñados para maximizar la conversión en temporada alta (octubre–noviembre) manteniendo margen bruto SaaS $> 82\,\%$ y protegiendo la seguridad en campo.

---

## 1. Matriz de cuotas por plan

| Plan (`web/negocio.html`) | Precio | Consultas Recolector+ / mes | Informe Diario (Calendario) | Boletáculo Vision (Especie + % fiabilidad) | Análisis experto conversacional de foto |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **Explorer (Gratis)** | `0 €` | **3 / mes** *(prueba PLG)* | Incluido dentro de las 3 pruebas (comarca + fecha) | **Abierto sin pago** (`open_reliability_preview`, rate-limit anti-abuso: 10 fotos/día) | Vista previa limitada; desbloqueado en Pro |
| **Beta · Recolector+** *(plan por defecto en Beta local)* | `Beta` | **20 / mes** | Incluido (sin doble descuento en caché) | **Ilimitado** (`unlimited_paid`, fair-use 200/día) | **Incluido** (consumiendo cuota de chat si abre conversación) |
| **Pro Recolector** | `7,99 €/mes` o `39 €/año` | **20 / mes** | Incluido (sin doble descuento en caché) | **Ilimitado** (`unlimited_paid`, fair-use 200/día) | **Incluido** |
| **Pro+ IA & Guía** | `14,99 €/mes` o `89 €/año` | **200 / mes** | Incluido + prioridad modelo avanzado | **Ilimitado** (`unlimited_paid`, fair-use 500/día) | **Incluido + diagnóstico CV avanzado** |
| **Restaurante B2B** | `59 €/mes` + 9 % comisión | **100 / mes** | Incluido (enfoque previsión de oferta +7–10d) | **Ilimitado** (`unlimited_paid`, trazabilidad de lotes) | **Incluido + pasaporte CV de trazabilidad** |

> **Nota de alineación con `web/negocio.html`:** En la página comercial, *Pro Recolector* promete explícitamente **20 consultas/mes de Recolector+ (3D + CV)** y *Pro+ IA & Guía* promete **200 consultas/mes con diagnóstico CV**. Otorgar **3 consultas de prueba/mes** en *Explorer* permite experimentar el botón del calendario y el chat antes de pagar, con un coste marginal despreciable (`< 0,001 €/usuario/mes`).

---

## 2. Política de caché y no doble descuento

Para generar confianza en el usuario y evitar frustración al consultar repetidamente la misma salida:

1. **Informe Diario del Calendario (`POST /api/recolector/daily-brief`):**
   - Clave de deduplicación: `(usuario, comarca, fecha_iso, especie, escenario_o_live)`.
   - La **primera generación** para esa combinación consume `1` consulta del cupo mensual y almacena el informe en caché (`TTL = 6 h` en tiempo real, `24 h` en climatología/simulación).
   - **Reabrir, recargar o regenerar el mismo informe** dentro del TTL devuelve `cached: true` y **descuenta `0` consultas** (`quota_deducted: 0`).
   - Además, si otro usuario solicita el mismo `(comarca, fecha, especie, escenario)` (sin coordenadas privadas), el backend reutiliza el informe base de la caché comarcal compartida (ahorro de coste LLM del 65–85 % en fines de semana pico), contabilizando la cuota solo si es la primera vez que ese usuario lo pide.
2. **Consultas de chat repetidas por doble clic o reconexión:**
   - Deduplicación idempotente de 60 segundos por `(usuario, hash_mensaje, comarca, fecha)`: nunca cobra dos veces un envío duplicado por mala cobertura en el monte.
3. **Reseteo de cuota:**
   - Ciclo natural mensual (`YYYY-MM`, día 1 a las 00:00 UTC) o fecha de renovación de suscripción en producción (Stripe).
   - Cuando `remaining == 0`, los endpoints `/api/recolector/chat` y `/api/recolector/daily-brief` (si no está cacheado) devuelven `HTTP 429` con mensaje claro de límite alcanzado y CTA de mejora de plan, **sin bloquear jamás** el mapa 3D ni la identificación básica de Boletáculo Vision.

---

## 3. Estrategia de Visión: Fiabilidad abierta vs Análisis ilimitado de pago

### 3.1. Principio rector: seguridad y captación sin muro de pago duro
En Boletaria adoptamos una estrategia **Freemium de Seguridad Abierta** para **Boletáculo Vision**:

- **Sin bloqueo de pago ni consumo de cuota de chat (`consumes_chat_quota: false`):**
  - Cualquier usuario (incluido *Explorer* gratuito o un usuario que haya agotado sus 20 consultas mensuales de chat) puede subir una foto a `/api/recolector/vision` y recibir:
    1. **Top-3 especies candidatas** (nombre científico y vulgar).
    2. **Porcentaje de fiabilidad calibrado (`confidence_pct`)** con barra visual clara.
    3. **Semáforo de precaución / alerta de toxicidad** (*Rubroboletus satanas*, *Caloboletus calopus*, *Tylopilus felleus*, *Suillellus luridus* o abstención por baja confianza).
    4. **Aviso legal obligatorio** recordando que no sustituye la determinación presencial de un micólogo.
    5. **«Otra seta» cuenta como peligrosa** (`otra_especie_no_boletus`): ahí caen las Amanitas mortales y todo lo que Vision no conoce. Con un 10 % o más, el aviso dice «Puede ser una seta peligrosa que Vision no conoce», aunque el primer resultado sea un boletus. Ese 10 % es una elección prudente, sin calibrar.
    6. **La foto:** máximo 52 megapíxeles, no se abre si no hay red que la mire, y se guarda sin datos ocultos (en PNG, WebP o JPEG).
  - **Protección anti-abuso (no comercial):** en *Explorer* se aplica un rate-limit técnico generoso (**10 fotos/día**, máximo 3/minuto, tamaño máx. 6 MB) para frenar bots/scraping sin afectar nunca a un recolector real en el monte.

- **Qué desbloquea el plan de pago (`Pro`, `Pro+`, `B2B` — `vision_access: "unlimited_paid"`):**
  1. **Escaneos ilimitados** en campo (fair-use anti-bot 200–500/día).
  2. **Análisis conversacional experto con Recolector+:** interpretación guiada cruzando la foto con la comarca, altitud, hospedador arbóreo y estación (ej. descartar *B. aereus* en pinar de 1.850 m), lista de comprobación morfológica en campo y diagnóstico diferencial frente a confusiones locales.
  3. **Historial fotográfico privado** ligado a chinchetas GPS y cuaderno de colectas (en evolución móvil).

### 3.2. Justificación estratégica y económica
1. **Ética y reputación de marca:** poner un paywall antes de avisar de un posible *Rubroboletus satanas* sería éticamente inaceptable y reputacionalmente arriesgado.
2. **Motor de adquisición orgánica en campo (PLG):** el momento de máxima intención de uso de una app micológica es *con una seta desconocida en la mano*. Devolver especie + % de fiabilidad al instante convierte a Boletaria en la herramienta de referencia del grupo de amigos en el monte y empuja de forma natural a activar *Pro Recolector* (para el análisis experto, previsión +10d y alertas de florada).
3. **Coste marginal casi nulo:** ejecutar la red de visión (sin LLM) cuesta **~0,00025 €/foto**, es decir, **10.000 fotos gratuitas cuestan ~2,50 €** de cómputo — órdenes de magnitud más barato que cualquier campaña de captación pagada (CAC).

---

## 4. Estimación de costes variables por usuario activo (input para `@economics-lead`)

Supuestos de modelo LLM: **80 % Gemini 2.5 Flash-Lite** (consultas estándar e informes) + **20 % Gemini 2.5 Flash** (consultas complejas Pro+), con **50 % de ahorro efectivo por caché** en Informes Diarios:

| Plan | Uso medio mes valle | Uso medio mes pico (oct–nov) | Coste LLM/usuario (mes pico) | Coste Vision/usuario (mes pico) | Coste IA total / usuario (pico) | Ingreso mensual (ARPU plan) | % IA sobre ingreso |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Explorer (Gratis)** | 0,4 prompts / 1 foto | 2,2 prompts / 6 fotos | `0,0007 €` | `0,0015 €` | **`0,0022 €`** | `0,00 €` | Coste captación |
| **Pro Recolector** (`7,99 €/mes`) | 4 prompts / 3 fotos | 16 prompts / 18 fotos | `0,0056 €` | `0,0045 €` | **`0,0101 €`** | `7,99 €` *(3,25 € anualizado)* | **`0,13 %`** *(0,31 % anual.)* |
| **Pro+ IA & Guía** (`14,99 €/mes`) | 22 prompts / 10 fotos | 110 prompts / 55 fotos | `0,0640 €` | `0,0138 €` | **`0,0778 €`** | `14,99 €` *(7,42 € anualizado)* | **`0,52 %`** *(1,05 % anual.)* |
| **Restaurante B2B** (`59 €/mes`) | 15 prompts / 12 fotos | 70 prompts / 80 fotos | `0,0350 €` | `0,0200 €` | **`0,0550 €`** | `59,00 €` | **`0,09 %`** |

> **Conclusión financiera clave:** Incluso en el escenario extremo en que un usuario de **Pro+ consuma las 200 consultas/mes completas con Gemini 2.5 Flash puro (sin Flash-Lite y sin caché)**, el coste máximo acotado es de `200 × 0,00163 € = 0,326 €/mes` (`2,2 %` del precio mensual de `14,99 €`). Con el mix Flash-Lite/Flash + caché comarcal, la capa de IA de Recolector+ + Boletáculo Vision preserva holgadamente el objetivo de margen bruto SaaS $> 82\,\%$.
