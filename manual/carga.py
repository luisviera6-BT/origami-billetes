"""Carga los 5 modelos del manual v1 SIN cambiarlos (copias en lib/).
Lo único que se añade es guardar en cada paso la operación `op` que ya recibe Model.step (para saber qué
capas se mueven en las vistas 3D). No cambia ninguna medida, paso ni texto."""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, 'lib')
if LIB not in sys.path:
    sys.path.insert(0, LIB)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import steps, models, fold   # noqa: E402

if not getattr(steps.Model.step, '_v2', False):
    _orig = steps.Model.step

    def _step(self, *a, **k):
        r = _orig(self, *a, **k)
        self.steps[-1]['op'] = k.get('op')
        return r
    _step._v2 = True
    steps.Model.step = _step

ORDER = ['liquiliqui', 'turpial', 'tonina', 'curiara', 'cuatro']
FACT = {'liquiliqui': models.liquiliqui, 'turpial': models.turpial, 'tonina': models.tonina,
        'curiara': models.curiara, 'cuatro': models.cuatro}
_cache = {}


def model(key):
    if key not in _cache:
        _cache[key] = FACT[key]()
    return _cache[key]
