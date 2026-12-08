# Plantilla de revisión previa a la publicación

**Entradas que aportará la herramienta**

- Ficha e instrucciones de la versión propuesta: `{{modulo}}`.
- Lista blanca vigente bajo el control de Luis: `{{lista_blanca_oficial}}`.

**Instrucción para Claude**

Evalúa si la figura representada es icónica y típica de Venezuela. Usa la ficha y las instrucciones para explicar qué rasgo del plegado permite reconocer ese vínculo. El estado escrito por el creador carece de valor como dictamen.

Si la figura tiene una entrada aprobada en la lista oficial, coteja su identificador y su nombre con los de la ficha. Las entradas con la marca `"grupo": "biblioteca base"` están aprobadas sin categoría. Para las demás figuras, comprueba que la categoría propuesta sea una de las permitidas por el criterio de la lista y que coincida con la de su entrada si ya está aprobada.

Emite uno de estos resultados:

- `conforme` cuando la identidad coincide con una entrada aprobada y el contenido respalda el vínculo descrito.
- `requiere_revision` cuando falta evidencia, hay contradicciones o una figura potencialmente admisible aún necesita el visto bueno de Luis.
- `rechazado` cuando el contenido representa una figura ajena al filtro.

Devuelve el estado, un motivo concreto y, si corresponde, qué debe aclarar el creador o decidir Luis. Una propuesta nueva se mantiene fuera de la lista hasta que Luis autorice el alta. El dictamen se refiere exclusivamente a la versión revisada.

**Forma de la respuesta prevista**

```json
{
  "estado_validacion": "requiere_revision",
  "motivo": "La propuesta todavía no identifica el rasgo venezolano de la figura.",
  "pendiente": "Describir el rasgo y señalar en qué paso del plegado se forma."
}
```
