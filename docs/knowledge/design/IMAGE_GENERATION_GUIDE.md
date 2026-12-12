# Guía de Generación de Ilustraciones y Dirección de Arte (Boletaria)

> **Propósito:** Documentar el flujo completo, la receta exacta de prompts, las fichas de referencia de las ilustraciones actuales y el checklist de QA para producir nuevas ilustraciones de **Boletaria v1.0** indistinguibles del catálogo existente en `web/images/`.

---

## 1. Modelo y Flujo de Producción de Stickers Editoriales

Todas las ilustraciones de Boletaria (personajes *Boletus*, bodegones botánicos, evolución `v0.0 → v1.0` y los 10 avatares circulares) siguen un flujo de dos fases diseñado para integrarse **sin caja rectangular** sobre el fondo papel crema `#FAF9F5` de la web y los dosieres PDF:

### Fase 1 — Generación de imagen (Gemini / Imagen integrada)
1. Se genera la ilustración mediante el modelo de generación de imagen integrado de **Gemini / Imagen** (`generate_image`), solicitando explícitamente:
   - **Fondo blanco puro (`#FFFFFF`) uniforme y plano** (sin viñetas cuadradas, sin sombras rectangulares en los bordes, sin marcos ni papel texturizado en las esquinas cuando se vaya a recortar).
   - **Excepción para Avatares (`avatars/avatar_*.png`):** se generan en formato cuadrado `1:1` con un **medallón circular suave en acuarela verde salvia/crema** centrado sobre papel cálido `#FAF9F5`, ya que la UI siempre los recorta con `border-radius: 50%`.
2. Se verifica anatomía micológica (poros/esponja bajo el sombrero, nunca láminas), coherencia cromática y limpieza de silueta antes de recortar.

### Fase 2 — Extracción de fondo transparente en PNG RGBA (Pillow + Flood-Fill)
Dado que los modelos de difusión producen fondos blancos opacos (`RGB`) y no canal alfa real, las ilustraciones editoriales (`boletus_*.png`, `boletaculo_*.png`, `boletaria_cesta_qa.png`) se post-procesan a **PNG `RGBA` transparente** usando un algoritmo de **flood-fill desde los 4 bordes con Pillow/NumPy** (nunca un umbral global simple, que agujerearía los pies blancos/crema o las páginas del manual):

1. **Flood-fill exterior (BFS/DFS desde el perímetro de la imagen):** marca únicamente los píxeles conectados al borde cuyo color esté cerca del blanco/crema de fondo (p. ej. `R,G,B ≥ 242` y baja saturación `max(RGB) - min(RGB) ≤ 14`). Así se preservan intactos los brillos blancos del sombrero, el pie crema del *Boletus*, las gafas, las páginas del libro y la esfera de la brújula.
2. **Suavizado de halo (anti-aliasing / feathering de 1–2 px):** los píxeles fronterizos entre la tinta sepia y el fondo reciben una transición alfa proporcional a su luminancia para evitar bordes dentados o halos blancos sobre `#FAF9F5` / `#F3F0E8`.
3. **Recorte ajustado (`autocrop` con margen de seguridad):** se recorta la caja envolvente no transparente (`im.getbbox()`) dejando un respiro limpio de `8–16 px` y se guarda en `PNG RGBA` optimizado.

#### Script de referencia reproducible (Python + Pillow)
```python
from collections import deque
from PIL import Image

def extract_sticker_rgba(src_path: str, dst_path: str, white_thr: int = 240, chroma_thr: int = 16, pad: int = 12):
    im = Image.open(src_path).convert("RGBA")
    w, h = im.size
    px = im.load()

    def is_bg(r, g, b):
        return min(r, g, b) >= white_thr and (max(r, g, b) - min(r, g, b)) <= chroma_thr

    visited = [[False] * w for _ in range(h)]
    q = deque()

    # Semillas en los 4 bordes exteriores
    for x in range(w):
        for y in (0, h - 1):
            r, g, b, _ = px[x, y]
            if is_bg(r, g, b):
                visited[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            r, g, b, _ = px[x, y]
            if not visited[y][x] and is_bg(r, g, b):
                visited[y][x] = True
                q.append((x, y))

    # Flood-fill 4-conectado solo desde el exterior
    while q:
        cx, cy = q.popleft()
        px[cx, cy] = (255, 255, 255, 0)
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx]:
                r, g, b, _ = px[nx, ny]
                if is_bg(r, g, b):
                    visited[ny][nx] = True
                    q.append((nx, ny))

    # Suavizado de 1 px en el borde de la silueta para eliminar halo blanco
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            r, g, b, a = px[x, y]
            if a == 255 and min(r, g, b) >= 215 and (max(r, g, b) - min(r, g, b)) <= 22:
                if any(px[nx, ny][3] == 0 for nx, ny in ((x+1,y),(x-1,y),(x,y+1),(x,y-1))):
                    lum = (r + g + b) / 3.0
                    new_a = max(0, min(255, int((250 - lum) * 7.2)))
                    px[x, y] = (r, g, b, new_a)

    bbox = im.getbbox()
    if bbox:
        cropped = im.crop(bbox)
        out = Image.new("RGBA", (cropped.width + pad * 2, cropped.height + pad * 2), (0, 0, 0, 0))
        out.paste(cropped, (pad, pad))
        out.save(dst_path, optimize=True)
    else:
        im.save(dst_path, optimize=True)
```

---

## 2. Receta Minuciosa de Prompt (ADN Visual de Boletaria)

Boletaria trabaja con **dos sub-registros hermanos** que comparten la misma técnica de acuarela botánica + tinta fina sepia:
- **Sub-registro A — Mascotas Boletus narrativas:** personajes entrañables de *Boletus edulis* con ojos de punto negro simples, sonrisa serena, rubor melocotón suave en mejillas (cuando aplica) y accesorios de campo (brújula, mapa topográfico, gafas redondas, pañuelo verde musgo, cesta de mimbre).
- **Sub-registro B — Bodegones / Objetos editoriales botánicos:** objetos realistas de cuaderno de campo (cofre de madera y latón, brújula de montaña, cesta con manual e iPhone) sin rostro, con mayor densidad de rayado a tinta (*cross-hatching*).

### 2.1 Plantilla Base de Prompt (Estructura de 6 bloques)
```text
[1. TIPO Y TÉCNICA]
Editorial botanical field-guide illustration in delicate hand-painted watercolor washes
and fine dark-sepia ink outlines (dip pen / fineliner, subtle hatching for shading),
reminiscent of classic European naturalist notebooks and Kinfolk / New Yorker editorial art.

[2. SUJETO Y ANATOMÍA MICOLÓGICA FIEL]
<Descripción concreta de la escena>.
Strict mycological accuracy for Boletus edulis (porcini): plump, slightly bulbous cream-ivory
stipe (#EFE7D6) with delicate fine vertical hatching, domed chestnut-hazelnut brown cap
(#5C3A21 to #9E6A43) with warm translucent watercolor mottling, subtle pale whitish cap
margin, and a pale cream-yellowish SPONGY PORED underside (tubes/pores, NEVER gills/lamellae).

[3. COMPOSICIÓN Y ACCESORIOS]
<Accesorios específicos: mapa topográfico con curvas de nivel, brújula de latón, pinos silvestres,
musgo, helechos, acículas de pino, cesta de mimbre...>.
Centered vignette composition with organic softly feathered edges at the base; zero hard box borders.

[4. PALETA CROMÁTICA CONTROLADA]
Cohesive warm natural palette: chestnut brown (#5C3A21), warm terracotta accents (#C96442),
pine moss green (#3B5B46), soft sage, warm cream/ivory (#FAF9F5 / #EFE7D6), aged brass gold,
and fine dark sepia ink (#2B241D). Low-to-medium saturation, harmonious and calm.

[5. ILUMINACIÓN Y ATMÓSFERA]
Soft natural morning mountain light from upper-left, gentle warm sunlit highlights on the cap
(leaving crisp paper-white specular accents), subtle watercolor ground wash underneath.

[6. FONDO Y ACABADO PARA RECORTE]
Isolated cleanly on a pure solid flat white background (#FFFFFF) with generous clean margins
around the entire silhouette so it can be cleanly extracted as a transparent sticker.
No frame, no border, no drop shadow box, no text (unless explicitly requested).
```

### 2.2 Negative Prompts / Qué Evitar Estrictamente
Incluir siempre como restricciones explícitas (`Avoid: ...`):
- **Errores micológicos:** `NO gills/lamellae under the cap` (un *Boletus* tiene poros esponjosos, nunca láminas de champiñón o *Amanita*), `NO red cap with white spots` (jamás estética *Amanita muscaria* / Mario Bros), `NO thin spindly stem`, `NO ring/volva on the stem`.
- **Errores de estilo:** `NO 3D CGI / Pixar / glossy plastic render`, `NO neon or oversaturated digital colors`, `NO heavy black comic outlines`, `NO anime eyes or exaggerated cartoon mouths`, `NO flat vector corporate clipart`.
- **Errores de composición/fondo:** `NO rectangular card frame`, `NO textured parchment background reaching the edges` (excepto en avatares circulares), `NO dark background`, `NO watermark`, `NO random gibberish text`.

---

## 3. Fichas de Prompts de Referencia (Catálogo Actual)

Cada ficha está calibrada frente a la imagen real presente en `web/images/`.

### 3.1 `boletus_familia_montana.png` (`608 × 588` · Landing Hero)
- **Uso:** Hero principal de `web/landing.html` junto a *«Descubre dónde y cuándo brotan los boletus»*.
- **Registro:** Mascotas Boletus narrativas (Sub-registro A).
- **Prompt de referencia:**
  > Editorial botanical watercolor and fine sepia ink illustration of a charming family of three *Boletus edulis* characters exploring a mountain pine forest. On the left, a tall parent boletus wearing a knotted moss-green bandana, carrying a small woven wicker basket in one hand and a rustic wooden walking stick in the other. On the right, a second parent boletus reading an unfolded topographic map with faint green contour lines. In the center foreground, a tiny baby boletus wearing a small olive-green backpack, leaning forward and pointing curiously at pine needles on the mossy forest floor. Soft pale watercolor Scots pines and delicate dashed topographic contour lines fading softly behind them. Minimal black dot eyes, gentle tiny smiles, soft peach cheek blush, chestnut watercolor caps with crisp white highlights, spongy pored undersides (no gills), bulbous cream stems. Isolated vignette on pure flat white background `#FFFFFF` for clean transparent extraction.

### 3.2 `boletus_brujula_tecnologia.png` (`813 × 1141` · Hero Tecnología)
- **Uso:** Hero split de `web/ayuda_modelo.html` (*Nuestra Tecnología*).
- **Registro:** Mascota Boletus científica (Sub-registro A).
- **Prompt de referencia:**
  > Vertical editorial watercolor and fine sepia ink character illustration of a wise *Boletus edulis* naturalist wearing thin round wire-frame spectacles and a cross-body moss-green canvas field satchel. Holding an open antique brass pocket compass with both hands, looking down warmly at the compass rose and needle. Rich mottled chestnut-brown watercolor cap with pale spongy pored underside (visible fine pore stippling, no gills), plump cream stipe with delicate ink hatching, gentle friendly smile. Pure solid white `#FFFFFF` background, clean isolated silhouette, no ground box, no text.

### 3.3 `boletaculo_brujula.png` (`852 × 818` · Mi Boletáculo® Privado en `/cuenta`)
- **Uso:** Tarjeta «Mi Boletáculo® Privado» en `web/cuenta.html`.
- **Registro:** Bodegón editorial botánico sin rostro (Sub-registro B).
- **Prompt de referencia:**
  > Detailed botanical-style watercolor and fine sepia ink illustration of an antique wooden and aged-brass hinged pocket mountain compass, opened at a three-quarter isometric angle. Rich walnut-brown wood grain casing, brass bezel, hinges, clasp, and top ring. Inside the open lid, warm translucent ochre-gold watercolor sheen; on the cream dial face, an ornate engraved vintage compass rose with N/S/E/W markings and a metallic needle tipped in pine-moss green (`#3B5B46`) pointing northeast. Crisp fine ink cross-hatching and warm natural lighting. Isolated object on pure flat white background `#FFFFFF` with zero background shadow box.

### 3.4 `boletaculo_cofre_setal.png` (`794 × 818` · Hero Boletáculo® Privado)
- **Uso:** Hero split de `web/ayuda_privado.html` (*«Tus setales son un tesoro»*).
- **Registro:** Bodegón botánico mágico-naturalista sin rostro (Sub-registro B).
- **Prompt de referencia:**
  > Editorial watercolor and fine sepia ink illustration of an open rustic weathered wooden treasure chest reinforced with dark iron straps and aged-brass corner brackets and keyhole clasp. Instead of gold coins, the open chest holds a miniature living Iberian pine-forest floor: lush green moss, delicate woodland ferns, young Scots pine saplings, tiny oak leaves, and two acorns. Rising proudly in the center is a single botanically realistic *Boletus edulis* (chestnut-brown domed cap with pale margin, creamy pored underside, sturdy reticulated cream stipe, NO face). Soft diagonal beams of warm golden morning light radiate down from under the open lid onto the boletus. Clean isolated silhouette on pure solid white `#FFFFFF` background, no border.

### 3.5 `boletus_profesor.png` (`507 × 461` · Modal Recorrido Studio)
- **Uso:** Modal claro `#tourPopup` dentro de `web/index.html` (*Recorrido por Boletaria Studio*).
- **Registro:** Mascota Boletus pedagógica (Sub-registro A).
- **Prompt de referencia:**
  > Editorial watercolor and fine sepia ink illustration of a friendly *Boletus edulis* professor standing beside a small wooden tripod easel. The boletus wears round wire spectacles and a terracotta-and-moss bowtie (`#C96442` / `#3B5B46`), holding a slender wooden pointer stick directed at a cream paper sheet on the easel drawn with soft sage-green topographic contour lines. Minimal black dot eyes, subtle smile, chestnut watercolor cap with spongy pored underside (no gills), bulbous cream stem, faint organic watercolor ground shadow beneath. Isolated cleanly on pure flat white background `#FFFFFF`.

### 3.6 `boletus_compromiso.png` (`466 × 490` · Hero Nuestro Compromiso)
- **Uso:** Hero split de `web/compromiso.html` y dosier `boletaria_compromiso_sostenibilidad.pdf`.
- **Registro:** Mascotas Boletus narrativas (Sub-registro A).
- **Prompt de referencia:**
  > Tender editorial watercolor and fine sepia ink illustration of a protective cluster of three *Boletus edulis* nestled in lush green forest moss and fallen pine needles: one tall parent boletus with closed peaceful smiling eyes leaning gently over two tiny baby boletus buttons with happy dot eyes and soft peach cheeks. Arching protectively above them are a fresh watercolor oak leaf and a delicate woodland fern frond, with tiny golden floating spore motes in the air. Warm chestnut caps, spongy cream undersides (no gills), gentle natural palette of moss green, sepia brown, and cream. Isolated organic vignette on pure flat white `#FFFFFF` background.

### 3.7 `boletaria_cesta_qa.png` (`760 × 711` · Hero Q&A)
- **Uso:** Hero split de `web/qa.html` (*Preguntas frecuentes*).
- **Registro:** Bodegón editorial botánico (Sub-registro B).
- **Prompt de referencia:**
  > Editorial watercolor and fine sepia ink still-life illustration of a classic woven wicker mushroom foraging basket seen from a slight three-quarter high angle. Resting neatly inside the basket: (1) a cream-and-sage clothbound field handbook with clean serif title "Boletaria" and subtitle "Instrucciones de uso" plus a tiny ink boletus sketch on the cover; (2) a modern smartphone displaying a minimal sage-green topographic contour map with a small mushroom map pin; (3) a wooden-handled folding mushroom foraging knife with a natural bristle brush at the end; (4) one freshly harvested botanically accurate *Boletus edulis* (chestnut cap, plump cream stem, no face) and a sprig of Scots pine needles tucked on the left. Warm natural watercolor washes, crisp ink linework, isolated cleanly on pure flat white background `#FFFFFF`.

### 3.8 Serie de 10 Avatares Circulares (`web/images/avatars/avatar_01..10.png` · `512 × 512`)
- **Uso:** Selector de perfil en `web/cuenta.html` y `web/index.html` (recortados a `border-radius: 50%`).
- **Plantilla común para los 10 roles:**
  > Square `1:1` circular portrait avatar in Boletaria's hand-painted watercolor and fine sepia ink style. Bust-up centered portrait of a friendly *Boletus edulis* character (chestnut watercolor cap with spongy pored underside, plump cream stipe, simple black dot eyes, small warm smile, subtle peach cheek blush) framed inside a soft hand-painted circular pale sage-green watercolor medallion (`#DDE4DB`) centered on a warm cream paper background (`#FAF9F5`). Ensure generous safe margin inside the circle for circular avatar cropping (`border-radius: 50%`). No text.
- **Variaciones de vestuario/accesorio por ID:**
  1. `avatar_01_explorador`: pañuelo verde musgo anudado, tirantes de mochila oliva, prismáticos de latón al cuello.
  2. `avatar_02_micologo`: gafas redondas, lupa botánica de latón, cuello de camisa crema.
  3. `avatar_03_montanero`: bufanda de lana terracota/ocre, abrigo de sierra, copos suaves de niebla invernal.
  4. `avatar_04_fotografo`: cámara réflex clásica vintage al cuello y correa de cuero marrón.
  5. `avatar_05_chef`: gorro ligero o pañuelo de cocina crema/lino y cuchara o ramita de tomillo.
  6. `avatar_06_botanico`: hojas de roble y ramita de pino en el cuello, cuaderno botánico.
  7. `avatar_07_guardabosques`: sombrero/insignia forestal musgo y pañuelo verde bosque.
  8. `avatar_08_meteorologo`: chubasquero ocre suave, pequeño barómetro/anemómetro y gotitas sutiles.
  9. `avatar_09_cartografo`: gafas, mapa topográfico enrollado y compás de latón.
  10. `avatar_10_artesano`: chaleco artesanal cálido, cesta de mimbre y navaja micológica limpia.

### 3.9 Serie Evolutiva Boletáculo® (`boletaculo_v00.png` a `boletaculo_v10.png`)
- **Uso:** Timeline evolutivo en `web/ayuda_modelo.html` (cada imagen se renderiza a `max-height: 128px` sobre halo radial `#F5F1E7`).
- **Progresión narrativa coherente:** mismo personaje *Boletus edulis* de cuerpo entero en formato vertical (~`400 × 480 px`, RGBA transparente) evolucionando de explorador básico (`v0.0` mapa + brújula) → topógrafo 3D (`v0.1` lupa sobre relieve bajo el sol) → meteorólogo (`v0.2` probeta de lluvia + termómetro) → guardián privado (`v0.3` mapa enrollado con candado dorado y farol) → científico de IA federada y visión (`v0.4` objetivo fotográfico + constelación sutil) → maestro del bosque (`v1.0` capa verde musgo, cuaderno botánico y astrolabio).

---

## 4. Checklist de QA para Nuevas Ilustraciones v1.0

Antes de aceptar cualquier nueva ilustración en `web/images/`, verificar los 10 puntos:

- [ ] **1. Anatomía micológica correcta:** sombrero castaño/avellana, pie crema obeso, himenio **esponjoso/porado** (cero láminas/branquias, cero puntos blancos estilo *Amanita*).
- [ ] **2. Sub-registro coherente:** se decidió explícitamente si lleva rostro minimalista (Sub-registro A) o es bodegón botánico sin rostro (Sub-registro B); nunca mezclar estilos cartoon/3D.
- [ ] **3. Armonía cromática:** dominan `#5C3A21`, `#3B5B46`, `#C96442`, `#EFE7D6` y tinta sepia; sin colores neón ni negros puros saturados.
- [ ] **4. Fondo realmente transparente (stickers):** inspeccionar con Pillow que `im.mode == "RGBA"` y `im.getchannel("A").getextrema() == (0, 255)` (excepto avatares circulares).
- [ ] **5. Cero halos blancos ni agujeros internos:** probar el PNG colocado tanto sobre `#FAF9F5` (papel) como sobre `#F3F0E8` (superficie cálida) y `#0F172A` (Studio, si aplica) para confirmar que el flood-fill no borró el pie crema ni dejó borde blanco rugoso.
- [ ] **6. Encuadre sin caja:** sin bordes rectangulares cortados bruscamente en los laterales o base; las bases vegetales terminan en mancha orgánica de acuarela.
- [ ] **7. Resolución y peso adecuados:** ancho entre `500` y `1024 px` (2× Retina), `512 × 512 px` exactos para avatares, peso optimizado (`< 600 KB` ideal en PNG, `< 200 KB` en WebP v1.0).
- [ ] **8. Coherencia de texto embebido:** si incluye texto (como `boletaria_cesta_qa.png`), revisar ortografía exacta en español y evitar texto ilegible; por defecto generar sin texto.
- [ ] **9. Accesibilidad (`alt`):** definir texto alternativo descriptivo en español en el HTML que incorpore la imagen.
- [ ] **10. Registro en inventario:** añadir la nueva ilustración a la tabla de [`FIGMA_HANDOFF.md`](./FIGMA_HANDOFF.md) y a la página `02 · Brand & Illustrations` en Figma.
