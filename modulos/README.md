# Módulos de origami con billetes venezolanos

Cada módulo reúne la ficha, las instrucciones y el modelo 3D de una sola figura en un ZIP descargable por separado. El **creador** modela, documenta y publica. El **consumidor** solo instala la figura que elige y sigue sus pasos de plegado. Las cinco figuras de la biblioteca base siguen disponibles por su vía actual.

## Del borrador al plegado

1. **Elegir la figura.** El creador identifica el rasgo que hace que su figura sea icónica y típica de Venezuela. La lista blanca parte del Liqui liqui, el Turpial, la Tonina del Orinoco, la Curiara y el Cuatro venezolano. También se pueden proponer banderas, animales, paisajes y comida. Cada alta necesita el visto bueno explícito de Luis. [Lista blanca oficial](curaduria/lista-blanca.json)
2. **Modelar y documentar.** El creador rellena una hoja en español y prepara el modelo de exhibición. La ficha describe materiales y medidas. Las instrucciones explican dónde y cómo plegar cada pieza. El borrador comienza como `pendiente`. [Formulario guiado](formulario/formulario.md)
3. **Revisar antes de publicar.** El flujo previsto comprueba la estructura con los esquemas y pide a Claude un dictamen sobre el vínculo venezolano. Para publicar se requieren un módulo completo, la figura aprobada en la lista de Luis y el dictamen `conforme` para esa versión. Si se pide revisión, el creador corrige el borrador y lo presenta de nuevo. Solo Luis autoriza cambios en la lista. [Plantilla de revisión](validacion-claude/prompt-validacion.md)
4. **Publicar e intercambiar.** El creador publica un ZIP por figura. Cualquier persona puede compartir ese archivo y el consumidor podrá abrirlo desde el futuro importador del visor. El visor incorporará la figura a la colección local del consumidor para que consulte los materiales y siga los pasos.

## Correspondencia con el manual y el visor

El módulo usa el mismo identificador estable que el modelo y los registros del repositorio. Los nombres de campo conservan la ortografía de sus fuentes. Las tuplas del manual se representan con arreglos JSON en el mismo orden. [Guía para agregar figuras](../docs/AGREGAR-FIGURA.md) · [INFO del manual](../manual/lib/build_manual_v1.py) · [FIG e instrucciones](../manual/contenido.py) · [Arreglo D del visor](../visor/public/index.html)

| En el módulo | En el repositorio | Contenido |
| --- | --- | --- |
| `ficha.id`, `n`, `name`, `kicker` | Clave de `INFO` y `FIG`, campos de `INFO[id]` y de `D` | Identificador, número, nombre y subtítulo. Si el visor tiene su propio subtítulo, se conserva en `ficha.visor.kicker`. |
| `ficha.nivel`, `tiempo`, `medida`, `porque`, `otros` | Mismos campos en `INFO[id]` | Dificultad de 1 a 3, duración, dimensiones finales, motivo didáctico y otros materiales. |
| `ficha.billetes`, `piezas`, `suma` | Mismos campos en `INFO[id]` | Filas de denominación y cantidad, filas de denominación/pieza/medidas/procedencia, y líneas de cuadre. |
| `instrucciones.parts`, `pieces`, `plan_intro` | Mismos campos en `FIG[id]` | Partes con sus números de paso, piezas con código y rectángulo en cm, y orientación inicial por billete. El plano del manual usa un billete de 15,6 × 6,9 cm. |
| `instrucciones.steps` | `FIG[id].steps` | Objeto con claves de texto desde `"1"` hasta el último paso. Cada paso incluye la lista de acciones `acts` y su ubicación `donde`. Admite rótulos y vistas del manual. Los controles `revisa` se guardan junto a `steps`. |
| `ficha.visor.bills`, `tech`, `tag` | `D.bills`, `D.tech`, `D.tag` | Resumen legible de los billetes, técnica y frase de presentación. |
| `ficha.visor.diff`, `time`, `size`, `steps` | `D.diff`, `D.time`, `D.size`, `D.steps` | Dificultad y tiempo de la ficha, versión breve de la medida y **cantidad** de pasos del módulo completo. |
| `ficha.categoria`, `vinculo_venezolano`, `estado_validacion`, `modelo` | Campos propios del módulo | Categoría, motivo cultural, dictamen de la versión y rutas a los acabados 3D. |

## Contrato del ZIP (versión 1.0)

| Ruta desde la raíz del ZIP | Contenido |
| --- | --- |
| `manifest.json` | Versión del formato, identificador de la figura e inventario `archivos` con una entrada por ruta. Cada entrada puede llevar la huella `sha256` del archivo descomprimido. |
| `ficha.json` | Contenido de `ficha` según el esquema del módulo. |
| `instrucciones.json` | Contenido de `instrucciones` según el mismo esquema. |
| `modelo/<id>.glb` | Modelo de exhibición. El acabado adicional de papel, si se ofrece, ocupa `modelo/<id>-papel.glb`. |

El manifiesto se guarda directamente en la raíz del ZIP. Su inventario contiene los dos documentos y los modelos declarados en la ficha. La lista oficial de Luis se consulta por separado y queda bajo su control.

El futuro importador leerá el manifiesto y comprobará la versión, las rutas, la presencia de los archivos y las huellas declaradas. Reunirá los dos documentos bajo las claves `ficha` e `instrucciones` para cotejarlos con el esquema. También deberá contrastar el identificador y la curaduría con la lista oficial, comprobar que los pasos sean consecutivos y concuerden con las partes y el recuento del visor, y resolver todos los modelos antes de instalar la figura. Ante un paquete incompleto, la instalación se detendrá sin añadir la figura.

## Carpetas y alcance de esta entrega

| Carpeta | Qué contiene |
| --- | --- |
| [curaduria/](curaduria/) | Lista de figuras aprobadas y regla para ampliarla. |
| [esquema/](esquema/) | Esquemas JSON del [módulo](esquema/modulo.schema.json) y del [manifiesto](esquema/paquete-manifest.schema.json). |
| [formulario/](formulario/) | Hoja que el creador puede completar sin programar. |
| [validacion-claude/](validacion-claude/) | Plantilla del dictamen y función reservada para la futura revisión. |
| [plantillas/modulo-ejemplo/](plantillas/modulo-ejemplo/) | Plantillas JSON reutilizables con el Turpial como muestra. La ficha indica los 12 pasos de la figura original. Las instrucciones solo ilustran el primero y la carpeta del modelo contiene una guía. Es un borrador incompleto. |
| [visor-importacion/](visor-importacion/) | Punto de entrada reservado para la importación del ZIP. |

Quedan pendientes la captura del formulario en una interfaz, la validación automática de estructura y coherencia, la consulta a Claude, la publicación del ZIP y la importación en el visor. Los dos puntos de entrada solo indican que la operación está pendiente.
