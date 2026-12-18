# Origami Billetes

![License MIT · 3D Viewer · PDF Manual · Python Video](./assets/badges.svg)

**[Open the live demo](https://origami-billetes-lv.web.app/#manual-v2)** · [Quick start](#quick-start) · [En español](#en-español)

Fold five Venezuelan icons from banknotes that are no longer in circulation. Rotate each finished piece in 3D, then follow the Spanish video or print the illustrated instructions. Luis Viera created the collection for children ages 10 and up, families, teachers, and origami enthusiasts.

## 3D viewer

| Liqui liqui · Banknote finish | Turpial · Paper finish |
| --- | --- |
| ![The Liqui liqui with a banknote texture beside the five figure thumbnails.](docs/visor-liquiliqui.png) | ![The Turpial in plain paper with its edges and folds outlined.](docs/visor-turpial-papel.png) |

## Videos & printable manual

[Watch on the live site](https://origami-billetes-lv.web.app/#manual-v2) · [Download the v2 manual (PDF)](https://origami-billetes-lv.web.app/Manual-5-origamis-ninos-v2.pdf)

Choose a figure to open its MP4. Print the manual on **A4 at 100% scale** to keep the cutting guides at their intended size.

| Figure · MP4 | Steps |
| --- | ---: |
| [Liqui liqui](https://origami-billetes-lv.web.app/videos/liqui-liqui.mp4) | 13 |
| [Turpial](https://origami-billetes-lv.web.app/videos/turpial.mp4) | 12 |
| [Tonina del Orinoco](https://origami-billetes-lv.web.app/videos/tonina.mp4) | 16 |
| [Curiara](https://origami-billetes-lv.web.app/videos/curiara.mp4) | 14 |
| [Cuatro venezolano](https://origami-billetes-lv.web.app/videos/cuatro.mp4) | 19 |

## Quick start

### Run the 3D viewer

From the repository root, start the static server and open [localhost:8000](http://localhost:8000).

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory visor/public
```

The models and thumbnails are included. Use the links above for the PDF and videos, which are hosted separately.

### Set up the Python generators

In a second terminal, run these commands from the repository root on macOS or Linux.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

**Printable manual** requires Chrome or Chromium and Poppler. Build and verify the PDF, then find it and the verification report in `manual/salida/`.

```sh
(cd manual && python3 build.py && python3 verificar.py)
```

**Liqui liqui video** requires Cairo, FFmpeg with `libx264`, `ffprobe`, Barlow, and DejaVu Sans. Preview step 6 or render all 13 steps. Both commands write to `video/salida/`. Keep the segments in `video/cache/` until verification finishes.

```sh
# Preview step 6
(cd video && python3 render_muestra.py)

# Render and verify the full video
(cd video && python3 render_completo.py && python3 verificar_video.py)
```

## Features

- Switch between **Billete** and **Papel** to compare the banknote design with the shape of each fold.
- Check the materials, difficulty, estimated time, and finished dimensions before choosing a figure.
- Follow the manual’s cutting plans, numbered actions, and illustrations alongside the five hosted videos.

## Architecture

The viewer loads its own GLB models. The full Liqui liqui video and the PDF generator share folding models and instructions. The module schemas describe a planned exchange format.

```mermaid
flowchart LR
    GLB[GLB models and thumbnails] --> Viewer[Static 3D viewer]
    Data[Folding models and instructions] --> Build[manual/build.py]
    Build --> PDF[A4 manual v2]
    Data --> Render[video/render_completo.py]
    Render --> MP4[Liqui liqui MP4]
    Schemas[Module and manifest schemas] -.-> ZIP[Planned figure ZIP]
    ZIP -.->|Planned import| Viewer
```

## Project structure

| Path | Purpose |
| --- | --- |
| [visor/public/](visor/public/) | Static viewer, models, thumbnails, fonts, and model-viewer library |
| [manual/](manual/) | Folding geometry, Spanish instructions, illustrations, PDF builder, and checks |
| [video/](video/) | Liqui liqui sample, full renderer, and video checks |
| [requirements.txt](requirements.txt) | Python dependencies for the generators |
| [modulos/](modulos/README.md) | JSON schemas, approved figures, guided form, and validation and import stubs |
| [docs/](docs/) | Viewer screenshots and the guide to adding a figure |

Archivo and Inter are distributed under the [SIL Open Font License](visor/public/fonts/OFL.txt). Generated PDFs, MP4s, and credentials stay outside the repository.

## Roadmap

The five figures form the base collection. The [module specifications](modulos/README.md) are in place. Automated validation, ZIP publishing, and viewer import are still planned.

- **Selection.** New figures will represent Venezuelan flags, animals, landscapes, or food. Luis must approve each addition to the list.
- **Creators.** A guided form will help creators document a model. After validation with Claude, they will publish a ZIP with the 3D model, figure details, and folding instructions.
- **Readers.** Anyone will be able to download a ZIP or receive one from a friend, import it into the viewer, and follow the steps.

## Contributing

Follow the [guide to adding a figure](docs/AGREGAR-FIGURA.md) in Spanish. Use the same figure ID across the manual, viewer, and video. Check both 3D finishes and run the relevant verification scripts before submitting changes.

## En español

**[▶ Demo en vivo](https://origami-billetes-lv.web.app/#manual-v2)** · [Cómo abrir el visor](#cómo-abrir-el-visor-en-tu-equipo) · [Preparar los generadores](#preparar-los-generadores)

Pliega cinco figuras icónicas de Venezuela con billetes venezolanos fuera de circulación.
Gira cada figura en el visor 3D y sigue los pliegues en video o en el manual imprimible.
Soy **Luis Viera** y creé este proyecto para niños desde los 10 años, familias, docentes y aficionados al origami.

### El visor 3D

| Liqui liqui en modo Billete | Turpial en modo Papel |
| --- | --- |
| ![El visor 3D muestra el Liqui liqui con la textura del billete y el selector de las cinco piezas.](docs/visor-liquiliqui.png) | ![El visor 3D muestra el Turpial en papel liso, con los contornos y los pliegues marcados.](docs/visor-turpial-papel.png) |

### Videos y manual

[Ver los cinco videos en el sitio](https://origami-billetes-lv.web.app/#manual-v2) · [Descargar el manual v2 en PDF](https://origami-billetes-lv.web.app/Manual-5-origamis-ninos-v2.pdf)

Elige una figura para abrir su video (MP4). Si usas el manual, imprímelo en A4 al 100 %.

| Figura del manual y del visor | Pasos |
| --- | ---: |
| [Liqui liqui](https://origami-billetes-lv.web.app/videos/liqui-liqui.mp4) | 13 |
| [Turpial](https://origami-billetes-lv.web.app/videos/turpial.mp4) | 12 |
| [Tonina del Orinoco](https://origami-billetes-lv.web.app/videos/tonina.mp4) | 16 |
| [Curiara](https://origami-billetes-lv.web.app/videos/curiara.mp4) | 14 |
| [Cuatro venezolano](https://origami-billetes-lv.web.app/videos/cuatro.mp4) | 19 |

### Cómo abrir el visor en tu equipo

Los modelos 3D y las miniaturas vienen con el repositorio. Para consultar el PDF y los videos, usa los enlaces de arriba.

Desde la raíz del repositorio, inicia el servidor del visor y abre [localhost:8000](http://localhost:8000).

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory visor/public
```

### Preparar los generadores

En otra terminal, para generar el manual o el video del Liqui liqui, crea y activa un entorno virtual desde la raíz e instala las dependencias de Python.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

- **Manual.** Requiere Chrome o Chromium y Poppler. Desde `manual/`, ejecuta `python3 build.py` y luego `python3 verificar.py`. El PDF y el informe de verificación quedan en `manual/salida/`.
- **Video del Liqui liqui.** Requiere Cairo, FFmpeg con `libx264`, `ffprobe` y las fuentes Barlow y DejaVu Sans. Desde `video/`, ejecuta `python3 render_muestra.py` para el paso 6 o `python3 render_completo.py` para los 13 pasos. Ambos se guardan en `video/salida/`. Tras generar el video completo, conserva los segmentos en `video/cache/` y ejecuta `python3 verificar_video.py`.

### Cómo se organiza el proyecto

- En `visor/public/` están los modelos GLB y las miniaturas. Alterna entre **Billete** y **Papel** para apreciar los pliegues. Consulta la ficha para conocer los materiales, la dificultad, el tiempo y las medidas finales.
- En `manual/` se preparan los planos de corte, las ilustraciones y las instrucciones del PDF. El generador del video completo en `video/` usa los modelos y las instrucciones del manual para animar el Liqui liqui.
- En `modulos/` encontrarás los esquemas JSON de la figura y del manifiesto del futuro ZIP.

### Cómo contribuir

La guía explica cómo definir los pliegues, escribir las instrucciones e incorporar la figura al manual, al visor y al video. [Guía para agregar una figura](docs/AGREGAR-FIGURA.md)

Usa el mismo identificador en los tres componentes, prueba ambos acabados en el visor y ejecuta las verificaciones correspondientes.

### Distribución

El código propio se distribuye bajo la [licencia MIT](LICENSE) y las tipografías web Archivo e Inter bajo la [licencia OFL](visor/public/fonts/OFL.txt). Los PDF, los MP4 y las credenciales quedan fuera del repositorio.

### Hoja de ruta

Las cinco figuras actuales forman la biblioteca base. El [esqueleto de módulos](modulos/README.md) reúne la estructura, las plantillas y los esquemas. La validación automática, la publicación y la importación en el visor siguen pendientes.

- **Curaduría.** Los módulos nuevos se agruparán en cuatro categorías (banderas, animales, paisajes y comida). Solo se admitirán íconos venezolanos de la lista blanca, que se ampliará únicamente con el visto bueno de Luis.
- **Creador.** Modelará la figura, la documentará con un formulario guiado y, tras la validación de Claude, publicará un ZIP descargable por figura con el modelo 3D, la ficha y las instrucciones.
- **Consumidor.** Podrá descargar un módulo o recibir el archivo de otro usuario, importarlo en el visor para instalarlo y seguir los pasos de plegado.

## License

[MIT](./LICENSE) © 2026 [Luis Viera](https://github.com/luisviera6-BT)
