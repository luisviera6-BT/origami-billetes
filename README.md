# Origami Billetes

Un visor web, un manual imprimible y dos generadores de video para aprender a plegar figuras con billetes venezolanos fuera de circulación. Autor: **Luis Viera**.

| Figura del manual y del visor | Pasos |
| --- | ---: |
| Liqui liqui | 13 |
| Turpial | 12 |
| Tonina del Orinoco | 16 |
| Curiara | 14 |
| Cuatro venezolano | 19 |

![Paso 6 del Liqui liqui. La muestra enseña a llevar la solapa derecha al centro.](docs/liqui-liqui.png)

## Explorar el visor

Desde la raíz, ejecuta:

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory visor/public
```

Abre **http://localhost:8000**. Elige una figura y cambia entre los modos Billete y Papel. El enlace de descarga busca `visor/public/Manual-5-origamis-ninos.pdf`. Puedes colocar allí una copia local del PDF con ese nombre o usar el visor sin la descarga. El servidor local funciona sin una cuenta de Firebase.

## Preparar los generadores

Instala Python 3 con soporte para entornos virtuales. Desde la raíz:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

- **Manual.** NumPy y Shapely calculan la geometría. Playwright imprime con Chrome o Chromium. Instala Poppler (`poppler-utils` en Debian o Ubuntu) para disponer de `pdfinfo`, `pdftotext` y `pdftoppm`. La verificación de las páginas usa Pillow y SciPy.
- **Navegador.** Puedes definir `CHROME_PATH` con la ruta del ejecutable. En su ausencia se buscan Chrome y Chromium en el `PATH`. Como alternativa, ejecuta `python -m playwright install chromium` para instalar el navegador de Playwright.
- **Video.** Instala la biblioteca de sistema Cairo para CairoSVG y FFmpeg con el codificador `libx264` y `ffprobe`. Pillow compone los fotogramas. Instala Barlow (Regular, Medium, SemiBold y Bold) y DejaVu Sans (normal y negrita). Si los archivos TTF están en otra ubicación, define `BARLOW_DIR` y `DEJAVU_DIR` con sus respectivos directorios. DejaVu Sans también proporciona símbolos y sustituye los pesos de Barlow que falten.

## Imprimir el manual

Desde `manual/`, con el entorno activado:

```sh
python3 build.py
python3 verificar.py
```

El resultado es `salida/Manual-5-origamis-ninos-v2.pdf`, acompañado del HTML y de las referencias de página. Imprime en A4 al **100 %** para conservar las medidas del billete. El verificador contrasta los pasos con el modelo, comprueba las referencias y mide en el PDF los dibujos a tamaño real. Escribe `salida/verificacion.json`. Las comparaciones históricas son opcionales. Para activarlas con tus propios archivos, define `MANUAL_V1_HTML` con la ruta del HTML original y `MANUAL_V1_TOOLS` con el directorio de fuentes del simulador v1.

## Renderizar el video

Desde `video/`, con el entorno activado:

```sh
python3 render_muestra.py
python3 render_completo.py
python3 verificar_video.py
```

| Comando | Resultado en `video/salida/` |
| --- | --- |
| `render_muestra.py` | `muestra-liqui-paso06.mp4`, 38 segundos sobre el paso 6, y cuatro capturas |
| `render_completo.py` | `01-liqui-liqui.mp4`, portada de 4 segundos y los 13 pasos del Liqui liqui de 32 segundos cada uno, y una captura |

Ambos generan H.264 de 1920 × 1080 a 30 fps, sin audio. Para probar solo la portada y un paso, ejecuta `python3 render_completo.py --pasos 0 6`. Los segmentos quedan en `video/cache/` y se reutilizan al ejecutar el comando completo. Si editas un paso, retira su segmento anterior de la caché antes de renderizarlo otra vez. Conserva los segmentos para `verificar_video.py`, que comprueba el MP4 unido y extrae dos hojas de control.

## Agregar una figura

Define la geometría en `manual/lib/models.py`, registra la figura en `manual/carga.py` y escribe su ficha y sus instrucciones. Regenera y verifica el PDF. Para el visor, añade los dos GLB, la miniatura y la ficha en `index.html`. Para el video, prepara las escenas y los tiempos de los pasos de esa figura. La [guía de ampliación](docs/AGREGAR-FIGURA.md) detalla los registros, los recursos y las comprobaciones de cada componente.

Para proponer figuras nuevas como módulos sueltos, consulta el [esqueleto de módulos generativos](modulos/README.md).

## Distribución

El repositorio distribuye los fuentes y una muestra estática. Los PDF, los MP4 renderizados, el audio y las credenciales quedan fuera. El código propio usa la [licencia MIT](LICENSE). Las tipografías web Archivo e Inter conservan su [licencia OFL](visor/public/fonts/OFL.txt). La biblioteca del visor conserva sus avisos de terceros en `visor/public/vendor/model-viewer.min.js`.
