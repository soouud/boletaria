# Entrenar Vision en tu Mac

Sirve para saber **cuánto acierta un Vision que sí se pueda usar en un producto de pago**. No cambia la app: el modelo nuevo se guarda aparte.

**Qué necesitas:** un Mac con chip M, unos 5 GB libres e internet. Por qué este modelo base: [investigación](VISION_MODELO_BASE_INVESTIGACION.md).

## 1. Preparar (solo la primera vez)

Abre **Terminal** y entra en la carpeta del proyecto. Si no la tienes en el Mac:

```bash
git clone -b fix/meteo-y-prueba-honesta https://github.com/beleenco/boletaria.git
```

```bash
cd boletaria
```

Crea un espacio propio para no mezclar nada con el resto del Mac:

```bash
python3 -m venv .venv-vision
```

```bash
source .venv-vision/bin/activate
```

```bash
pip install torch torchvision timm pillow numpy requests
```

Si `python3` no existe, el Mac te ofrecerá instalarlo. Hace falta la versión 3.10 o posterior (`python3 --version`).

## 2. Comprobar que funciona

```bash
python3 scripts/train_vision_open.py --prueba
```

Descarga pocas fotos y da dos vueltas. Tiene que decir `Equipo: mps` y acabar con la ruta de un informe. **Las cifras de esta prueba no valen.**

## 3. Entrenar de verdad

Con el Mac enchufado:

```bash
caffeinate -i python3 scripts/train_vision_open.py
```

`caffeinate` evita que el Mac se duerma. A los pocos minutos de empezar cada vuelta, el script dice cuánto le queda. No lo he podido medir en un M4 Pro: calculo entre una y tres horas, y puede que me equivoque.

**Si se corta, repite la misma orden.** Conserva las fotos y sigue desde la última vuelta terminada.

Para comparar con el otro modelo base:

```bash
caffeinate -i python3 scripts/train_vision_open.py --base siglip2
```

## 4. Leer el resultado

Los informes quedan en `data/models/vision_open/`, terminados en `_informe.json`.

| Mira | Qué significa | Referencia |
|---|---|---|
| `examen_por_foto` → `acierto_pct` | Aciertos con una foto | 68 % es lo que saqué sin ajustar las capas. El Vision actual da 85,7 %, **pero con otro examen y otras especies** |
| `examen_juntando_fotos` | Aciertos con 2 o 3 fotos de la misma seta | Debería ser mejor. Es la pista para pedir varias fotos en la app |
| `peligrosas_dadas_por_comestibles` | El error que importa | Cuanto más cerca de 0, mejor. Un 0 no significa que sea seguro |
| `con_filtro_…` | Lo mismo, apartando los casos dudosos | Comprueba también cuántos comestibles sigue reconociendo |

Cuando lo tengas, súbeme el informe y lo vemos juntos. El modelo no se sube al repositorio, porque pesa mucho.

## Si algo falla

| Mensaje | Qué hacer |
|---|---|
| Falta memoria (`out of memory`) | Añade `--lote 16`; si sigue, `--lote 8` |
| Se queda parado al empezar a entrenar | Añade `--procesos 0` |
| `Equipo: cpu` | El Python instalado no usa la gráfica. Comprueba que `python3 -c "import platform; print(platform.machine())"` dice `arm64` |
| No se puede descargar el modelo base | Viene de `huggingface.co`: comprueba que la red no lo bloquea |

## Licencias

- **Fotos:** solo CC0 y CC BY, comprobadas foto a foto. Las CC BY obligan a **citar al autor**: el script deja la lista en `…_creditos.csv`. Si el modelo llega a la app, hay que publicar esa lista.
- **DINOv2 y SigLIP 2:** Apache 2.0 según sus repositorios oficiales. Antes de usarlos en producción, abre la ficha del modelo en Hugging Face y guarda una copia de la licencia.
