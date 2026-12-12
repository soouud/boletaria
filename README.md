# Boletaria — Inteligencia Artificial Geoespacial 3D para Micología

Plataforma de inteligencia artificial híbrida que combina modelización geoespacial 3D, radiación solar con sombreado orográfico, índice topográfico de humedad (TWI), estructura forestal LiDAR, downscaling meteorológico con estaciones reales AEMET, aprendizaje bayesiano privado por GPS y estudios empíricos de ablación (`scripts/run_ablation_study.py`) para *Boletus edulis*, *B. pinophilus*, *B. aereus* y *B. reticulatus*.

## Piloto Geográfico Inicial (4 comarcas en Comunidad de Madrid)

**Valle del Lozoya – Puerto de la Morcuera – Puerto de Canencia** (Sierra de Guadarrama, Madrid).
- Coordenadas aproximadas (WGS84): `lon [-3.95, -3.69]`, `lat [40.80, 40.96]`.
- Rango altitudinal: ~1.050 m (embalse/valle del Lozoya) hasta ~2.260 m (Cuerda Larga / entornos de Peñalara).
- Mosaico ecológico: pinares de *Pinus sylvestris*, melojares de *Quercus pyrenaica*, sustratos graníticos/gnéisicos ácidos, Parque Nacional y cotos micológicos municipales regulados (Rascafría, Lozoya, Miraflores de la Sierra, Canencia).

## Estructura del Proyecto

- `config/`: Parámetros del dominio piloto (`pilot_guadarrama.yaml`) y perfiles ecológicos por especie (`species_profiles.yaml`).
- `src/boletus_madrid/geo/`: Proyecciones UTM 30N (`EPSG:25830`), derivadas del terreno y TWI, radiación solar 3D con sombras de horizonte, E/S ráster y generador/cargador de datos piloto.
- `src/boletus_madrid/weather/`: Conectores para **Open-Meteo (ERA5-Land)**, **AEMET OpenData**, **GBIF/iNaturalist** y motor físico de *downscaling* microclimático.
- `src/boletus_madrid/model/`: Funciones difusas de idoneidad estática ($H$), dinámica ($F$), máscara legal ($M$) y motor de renderizado de tiles (incluyendo **Terrain-RGB 3D**).
- `src/boletus_madrid/api/`: Servidor REST y de teselas Flask.
- `web/`: Visor 3D interactivo basado en MapLibre GL JS.
- `scripts/`: Herramientas CLI para construir capas piloto, descargar datos reales online y lanzar el servidor.
- `docs/knowledge/`: Base de conocimiento persistente de Boletaria (Diseño/Figma, Cotos/Licencias, Recolector+, Móvil, IA/IP/Sentinel-2/CV y Economía). Ver [`docs/knowledge/README.md`](docs/knowledge/README.md) y [`AGENTS.md`](AGENTS.md).
- `data/cotos_registry/`: Registro JSON estructurado y extensible de cotos y licencias micológicas de España.

## Inicio Rápido

```bash
# 1. Construir capas estáticas de la zona piloto (relieve, TWI, radiación solar 3D, etc.)
PYTHONPATH=src python3 scripts/build_pilot_layers.py

# 2. (Opcional, requiere red) Descargar series reales de Open-Meteo y ocurrencias GBIF
PYTHONPATH=src python3 scripts/fetch_ign_wcs.py --open-meteo --gbif

# 3. Lanzar el servidor API + visor web 3D
PYTHONPATH=src python3 scripts/run_server.py --port 8050
```

Luego abre `http://127.0.0.1:8050` en tu navegador.

## Ejecutar Tests

```bash
PYTHONPATH=src pytest -v
```

> **Aviso legal y de conservación:** La recolección en el interior del Parque Nacional de la Sierra de Guadarrama y en reservas protegidas está prohibida salvo regulación expresa, y en los Montes de Utilidad Pública de la sierra madrileña requiere permiso municipal del coto correspondiente. Usa siempre cesta de mimbre y navaja, y respeta los cupos locales.
