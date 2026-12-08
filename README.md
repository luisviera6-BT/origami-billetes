# Origami Billetes

**[▶ Demo en vivo](https://origami-billetes-lv.web.app/#manual-v2)**

Pliega cinco figuras icónicas de Venezuela con billetes venezolanos fuera de circulación.<br>
Gira cada figura en el visor 3D y sigue los pliegues en video o en el manual imprimible.<br>
Soy **Luis Viera** y creé este proyecto para niños desde los 10 años, familias, docentes y aficionados al origami.

## El visor 3D

| Liqui liqui en modo Billete | Turpial en modo Papel |
| --- | --- |
| ![El visor 3D muestra el Liqui liqui con la textura del billete y el selector de las cinco piezas.](docs/visor-liquiliqui.png) | ![El visor 3D muestra el Turpial en papel liso, con los contornos y los pliegues marcados.](docs/visor-turpial-papel.png) |

## Videos y manual

[Ver los cinco videos en el sitio](https://origami-billetes-lv.web.app/#manual-v2) · [Descargar el manual v2 en PDF](https://origami-billetes-lv.web.app/Manual-5-origamis-ninos-v2.pdf)

Elige una figura para abrir su video (MP4). Si usas el manual, imprímelo en A4 al 100 %.

| Figura del manual y del visor | Pasos |
| --- | ---: |
| [Liqui liqui](https://origami-billetes-lv.web.app/videos/liqui-liqui.mp4) | 13 |
| [Turpial](https://origami-billetes-lv.web.app/videos/turpial.mp4) | 12 |
| [Tonina del Orinoco](https://origami-billetes-lv.web.app/videos/tonina.mp4) | 16 |
| [Curiara](https://origami-billetes-lv.web.app/videos/curiara.mp4) | 14 |
| [Cuatro venezolano](https://origami-billetes-lv.web.app/videos/cuatro.mp4) | 19 |

## Cómo correrlo

Desde la raíz del repositorio, inicia el servidor del visor y abre [localhost:8000](http://localhost:8000).

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory visor/public
```

### Preparar los generadores

Para generar el manual o el video, crea y activa un entorno virtual desde la raíz e instala las dependencias de Python.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

- **Manual.** Requiere Chrome o Chromium y Poppler. Desde `manual/`, ejecuta `python3 build.py` y luego `python3 verificar.py`. El PDF queda en `manual/salida/`.
- **Video del Liqui liqui.** Requiere Cairo, FFmpeg con `libx264`, `ffprobe` y las fuentes Barlow y DejaVu Sans. Desde `video/`, ejecuta `python3 render_muestra.py` para el paso 6 o `python3 render_completo.py` para los 13 pasos. Tras generar el video completo, conserva los segmentos en `video/cache/` y ejecuta `python3 verificar_video.py`.

## Agregar una figura

La guía explica cómo definir los pliegues, escribir las instrucciones e incorporar la figura al manual, al visor y al video. [Guía para agregar una figura](docs/AGREGAR-FIGURA.md)

## Distribución

El código propio se distribuye bajo la [licencia MIT](LICENSE) y las tipografías web Archivo e Inter bajo la [licencia OFL](visor/public/fonts/OFL.txt). Los PDF, los MP4 y las credenciales quedan fuera del repositorio.

## Hoja de ruta

Las cinco figuras actuales forman la biblioteca base. El [esqueleto de módulos](modulos/README.md) reúne la estructura, las plantillas y los esquemas. La validación automática, la publicación y la importación en el visor siguen pendientes.

- **Curaduría.** Los módulos nuevos se agruparán en cuatro categorías (banderas, animales, paisajes y comida). Solo se admitirán íconos venezolanos de la lista blanca, que se ampliará únicamente con el visto bueno de Luis.
- **Creador.** Modelará la figura, la documentará con un formulario guiado y, tras la validación de Claude, publicará un ZIP descargable por figura con el modelo 3D, la ficha y las instrucciones.
- **Consumidor.** Podrá descargar un módulo o recibir el archivo de otro usuario, importarlo en el visor para instalarlo y seguir los pasos de plegado.
