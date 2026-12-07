"""Definición de las 5 figuras paso a paso (medidas en cm, billete 15,6 x 6,9)."""
import copy, math
import steps as S_
import numpy as np
from fold import Paper, BILL_W, BILL_H, apply
from steps import Model

W, H = BILL_W, BILL_H


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def combine(parts):
    """parts: lista de (Paper, T 3x3, dz). Devuelve un Paper con todas las facetas."""
    out = Paper()
    out.facets = []
    for p, T, dz in parts:
        q = p.copy()
        q.transform(T)
        for f in q.facets:
            f.z += dz
            out.facets.append(f)
    return out


def T(dx=0, dy=0, deg=0, about=(0, 0), flip=False):
    a = math.radians(deg)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    if flip:
        R = R @ np.diag([-1, 1])
    c = np.asarray(about, float)
    M = np.eye(3); M[:2, :2] = R; M[:2, 2] = c - R @ c + np.array([dx, dy])
    return M


def fit_origin(p):
    lo, hi = p.bounds()
    return T(-lo[0], -lo[1])


# =====================================================================
# 1. LIQUI LIQUI  (1 billete de 500 Bs.S)
# =====================================================================

def liquiliqui():
    m = Model('liquiliqui', 'Liqui liqui')
    m.piece('billete', Paper('500S'))
    m.step('Mide y marca 8,8 cm',
           'Pon el billete acostado sobre la mesa, con la cara del retrato hacia arriba. '
           'Con la regla, mide 8,8 cm desde el borde izquierdo y haz una marquita de lápiz suave '
           'en el borde de arriba y otra en el borde de abajo.',
           dims=[((0, H), (8.8, H), '8,8 cm', 0.7), ((0, 0), (8.8, 0), '8,8 cm', -0.7)],
           marks=[((8.8, H),), ((8.8, 0),)], show_after=False)
    m.step('Corta en dos piezas',
           'Une las dos marcas con la regla y corta con la tijera por esa línea (pide ayuda a un adulto). '
           'Te quedan dos piezas: el CUERPO (8,8 × 6,9 cm) y la pieza de las MANGAS (6,8 × 6,9 cm). '
           'Guarda las mangas para el paso 8.',
           op=('split', (8.8, H + 0.4), (8.8, -0.4), rect(0, 0, 8.8, H), 'cuerpo', rect(8.8, 0, W, H), 'mangas'),
           labels=[((4.4, H / 2), 'cuerpo'), ((12.2, H / 2), 'mangas')])
    # --- cuerpo 8,8 x 6,9
    m.step('Haz el cuello',
           'Toma el CUERPO. Dobla hacia atrás una tira de 1 cm del borde de arriba: el borde de arriba se va '
           'detrás del papel. Marca bien el doblez con la uña. Esa tira será el cuello del liqui liqui.',
           op=('mountain', (0, H - 1), (8.8, H - 1), (4.4, H - 0.3)),
           dims=[((8.8, H - 1), (8.8, H), '1 cm', -0.8)])
    m.step('Marca la línea del centro',
           'Lleva el borde izquierdo sobre el borde derecho, esquina con esquina. Marca el doblez y vuelve a abrir. '
           'Ahora hay una línea en el centro, a 4,4 cm de cada lado.',
           op=('crease', (4.4, -1), (4.4, 10), (0.6, 3.0)),
           dims=[((0, 0), (4.4, 0), '4,4 cm', -0.7)])
    m.step('Dobla el lado izquierdo al centro',
           'Lleva el borde izquierdo hasta la línea del centro y marca. El doblez queda a 2,2 cm del borde.',
           op=('valley', (2.2, -1), (2.2, 10), (0.4, 3.0)),
           dims=[((0, 0), (2.2, 0), '2,2 cm', -0.7)])
    m.step('Dobla el lado derecho al centro',
           'Ahora lleva el borde derecho hasta la línea del centro y marca. Los dos bordes se tocan en el '
           'centro: esa raya es la fila de botones del liqui liqui. Arriba ves el cuello de 1 cm.',
           op=('valley', (6.6, -1), (6.6, 10), (8.4, 3.0)),
           dims=[((6.6, 0), (8.8, 0), '2,2 cm', -0.7)])
    m.step('Pega las solapas',
           'Pon un poquito de pegamento en barra debajo de cada solapa y aprieta. '
           'El cuerpo mide ahora 4,4 cm de ancho y 5,9 cm de alto.',
           show_after=False,
           marks=[((3.3, 3.0),), ((5.5, 3.0),)], labels=[((4.4, -0.7), 'pega debajo de cada solapa (puntos azules)')],
           ext=[(0, -1.0), (8.8, 5.9)])
    # --- mangas 6,8 x 6,9
    pm = m.pieces['mangas']
    pm.transform(fit_origin(pm))
    m.use('mangas')
    m.step('Marca la mitad de la pieza de las mangas',
           'Toma la pieza de las MANGAS (6,8 × 6,9 cm). Lleva el borde de arriba sobre el borde de abajo, '
           'marca el doblez y vuelve a abrir. La marca queda a 3,45 cm (un poquito menos de 3,5 cm) del borde.',
           op=('crease', (-1, H / 2), (8, H / 2), (3.4, H - 0.4)),
           dims=[((6.8, 0), (6.8, H / 2), '3,45 cm', -0.9)])
    m.step('Corta por la marca',
           'Corta con la tijera por la marca. Ahora tienes dos tiras iguales de 6,8 × 3,45 cm: una para cada manga.',
           op=('split', (-0.4, H / 2), (7.2, H / 2), rect(0, 0, 6.8, H / 2), 'manga1', rect(0, H / 2, 6.8, H), 'manga2'))
    m.step('Dobla la tira por la mitad a lo largo',
           'Toma una tira. Lleva el borde de arriba sobre el borde de abajo y marca bien. '
           'Queda una tira de 6,8 × 1,7 cm.',
           op=('valley', (-1, H / 4), (8, H / 4), (3.4, H / 2 - 0.3)),
           dims=[((6.8, 0), (6.8, H / 2), '3,45 cm', -0.9)])
    m.step('Dobla otra vez por la mitad a lo largo',
           'Otra vez: lleva el borde de arriba (el doblez) sobre el borde de abajo y marca. '
           'Queda una tira finita de 6,8 × 0,9 cm.',
           op=('valley', (-1, H / 8), (8, H / 8), (3.4, H / 4 - 0.15)),
           dims=[((6.8, 0), (6.8, H / 4), '1,7 cm', -0.9)])
    m.step('Dobla la manga por la mitad a lo corto',
           'Lleva el borde izquierdo sobre el borde derecho y marca. La manga queda de 3,4 cm de largo. '
           'Haz los pasos 10, 11 y 12 con la otra tira para tener dos mangas iguales.',
           op=('valley', (3.4, -1), (3.4, 2), (0.4, H / 16)),
           dims=[((0, -0.2), (6.8, -0.2), '6,8 cm', -0.6)])
    # --- armado
    body = m.pieces['cuerpo']
    sleeve = m.p

    def assemble(mm):
        b = body.copy(); b.transform(fit_origin(b))
        s = sleeve.copy(); s.transform(fit_origin(s))   # 3,4 x 0,86
        # manga izquierda: extremo derecho 0,8 cm detrás del cuerpo, inclinada 35° hacia abajo
        sl = s.copy(); sl.transform(T(-3.4 + 0.8, 5.9 - 1.6 - 0.86 / 2 + 0.2))
        sl.transform(T(deg=35, about=(0.8, 5.9 - 1.6 + 0.2)))
        sr = s.copy(); sr.transform(T(4.4 - 0.8, 5.9 - 1.6 - 0.86 / 2 + 0.2))
        sr.transform(T(deg=-35, about=(4.4 - 0.8, 5.9 - 1.6 + 0.2)))
        comb = combine([(sl, np.eye(3), -100), (sr, np.eye(3), -100), (b, np.eye(3), 0)])
        mm.pieces['armado'] = comb
        mm.cur = 'armado'
    m.pieces['armado'] = combine([(body, fit_origin(body), 0)])
    m.cur = 'armado'
    m.step('Pega las mangas detrás del cuerpo',
           'Voltea el cuerpo. Pon pegamento en 0,8 cm de la punta de cada manga (la punta sin doblez) y pégala por detrás, '
           'justo debajo del cuello, una a cada lado. Inclínalas un poco hacia abajo. '
           'Vuelve a voltear: ¡tu liqui liqui está listo! Mide 8,9 cm de ancho con las mangas y 5,9 cm de alto.',
           op=('func', assemble),
           dims=[((4.4, 0), (4.4, 5.9), '5,9 cm', -0.8), ((0, 0), (4.4, 0), '4,4 cm', -0.7)])
    return m


# =====================================================================
# Utilidades de dibujo de vistas laterales
# =====================================================================

def P_(X, x, y):
    return '%.1f,%.1f' % X((x, y))


def zigzag_side(X, x0, y0, n=8, seg=1.95, ang=50, color='#93c6cf'):
    """Vista lateral del acordeón: n franjas de largo seg, inclinadas ang grados."""
    a = math.radians(ang)
    dx, dy = seg * math.cos(a), seg * math.sin(a)
    pts = [(x0 + k * dx, y0 + (dy if k % 2 else 0)) for k in range(n + 1)]
    poly = ' '.join(P_(X, x, y) for x, y in pts)
    k = S_.F
    return (f'<polyline points="{poly}" fill="none" stroke="#1d2a26" stroke-width="{2.6 * k:.2f}" stroke-linejoin="round"/>'
            f'<polyline points="{poly}" fill="none" stroke="{color}" stroke-width="{1.1 * k:.2f}" stroke-linejoin="round"/>'), pts


def canoe_side(X, x0, y0, L=13.0, h=1.5, fill='#f0b98d'):
    P = lambda x, y: P_(X, x0 + x, y0 + y)
    d = (f'M{P(0, h)} Q{P(L * 0.22, 0.05)} {P(L / 2, 0)} Q{P(L * 0.78, 0.05)} {P(L, h)} '
         f'L{P(L * 0.93, h * 0.9)} Q{P(L / 2, h * 0.62)} {P(L * 0.07, h * 0.9)} Z')
    return f'<path d="{d}" fill="{fill}" stroke="#1d2a26" stroke-width="{2.2 * S_.F:.2f}" stroke-linejoin="round"/>'


def text_at(X, x, y, t, size=12.5, anchor='middle', color='#1d2a26', weight=600):
    xx, yy = X((x, y))
    k = S_.F
    return (f'<text x="{xx:.1f}" y="{yy:.1f}" font-size="{size * k:.1f}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}" '
            f'paint-order="stroke" stroke="white" stroke-width="{4 * k:.1f}">{t}</text>')


def accordion_steps(m, what):
    """Río / agua en acordeón: 8 franjas de 1,95 cm marcadas solo doblando por mitades."""
    m.step(f'Marca la mitad del billete del {what}',
           'Pon el billete acostado. Lleva el borde izquierdo sobre el borde derecho, esquina con esquina. '
           'Marca y abre. La marca queda en la mitad: a 7,8 cm de cada borde.',
           op=('crease', (W / 2, -1), (W / 2, 8), (0.5, H / 2)),
           dims=[((0, 0), (W / 2, 0), '7,8 cm', -0.8)])
    m.step('Marca los cuartos',
           'Lleva el borde izquierdo hasta la marca del centro, marca y abre. Haz lo mismo con el borde derecho. '
           'Ahora hay 3 marcas, una cada 3,9 cm.',
           op=('creases', [((W / 4, -1), (W / 4, 8), (0.5, H / 2)),
                           ((3 * W / 4, -1), (3 * W / 4, 8), (W - 0.5, H / 2))]),
           dims=[((0, 0), (W / 4, 0), '3,9 cm', -0.8)])
    m.step('Marca los octavos',
           'Lleva el borde izquierdo hasta la primera marca, marca y abre. Sigue igual: cada borde o marca se lleva hasta la '
           'marca de al lado, uno por uno. Al terminar hay 7 marcas, una cada 1,95 cm (casi 2 cm): '
           'el billete queda dividido en 8 franjas iguales.',
           op=('creases', [((k * W / 8, -1), (k * W / 8, 8), ((k - 1) * W / 8 + 0.3, H / 2 + (0.8 if k % 4 == 1 else -0.8)))
                           for k in (1, 3, 5, 7)]),
           dims=[((0, 0), (W / 8, 0), '1,95 cm', -0.8)])

    def zig(X):
        out = []
        for k in range(1, 8):
            x = k * W / 8
            (x1, y1), (x2, y2) = X((x, -0.15)), X((x, H + 0.15))
            dash = '9,5' if k % 2 else '10,4,2,4'
            out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#c2410c" stroke-width="{2.4 * S_.F:.2f}" stroke-dasharray="{dash}"/>')
            out.append(text_at(X, x, H + 0.45, 'valle' if k % 2 else 'monte', 11.5, color='#c2410c'))
        z, pts = zigzag_side(X, 2.0, -3.4)
        out.append(z)
        out.append(text_at(X, 2.0, -0.9, 'visto de lado:', 12, anchor='start'))
        return ''.join(out)
    m.step(f'Pliega el {what} en zigzag',
           'Dobla la primera marca hacia ti (valle), la segunda hacia atrás (monte), la tercera hacia ti, y así hasta el final, '
           'como un abanico. Aprieta todo junto, marca fuerte y luego abre un poco. '
           f'Visto de lado, el {what} parece olas. Ábrelo hasta que mida unos 10 cm de largo.',
           show_after=False, extra=zig, ext=[(0, -3.6), (W, H + 0.6)])


# =====================================================================
# 2. CURIARA  (1 × 100 Bs.F + 1 × 500 Bs.S)
# =====================================================================

def curiara():
    m = Model('curiara', 'Curiara')
    m.piece('canoa', Paper('100F'))
    c = H / 2
    a = c / 2   # 1,725
    top, bot = c + a, c - a
    m.step('Marca la línea del centro',
           'Pon el billete de 100 Bs.F acostado, con la cara del retrato hacia arriba. Lleva el borde de abajo '
           'sobre el borde de arriba, esquina con esquina. Marca el doblez con la uña y vuelve a abrir. '
           'La línea del centro queda a 3,45 cm de cada borde largo.',
           op=('crease', (-1, c), (17, c), (7.8, 0.4)),
           dims=[((W, 0), (W, c), '3,45 cm', -1.0)])
    m.step('Dobla el borde de arriba al centro',
           'Lleva el borde de arriba hasta la línea del centro y marca. El doblez queda a 1,7 cm del borde.',
           op=('valley', (-1, top), (17, top), (7.8, H - 0.3)),
           dims=[((W, top), (W, H), '1,7 cm', -1.0)])
    m.step('Dobla el borde de abajo al centro',
           'Lleva el borde de abajo hasta la línea del centro y marca. '
           'Queda una tira de 15,6 × 3,45 cm; los dos bordes se tocan en el centro.',
           op=('valley', (-1, bot), (17, bot), (7.8, 0.3)),
           dims=[((W, 0), (W, bot), '1,7 cm', -1.0)])
    m.step('Dobla las dos esquinas de la izquierda',
           'Lleva la esquina de arriba a la izquierda hasta la línea del centro: el borde corto de la izquierda queda '
           'acostado sobre la línea del centro. Marca. Haz lo mismo con la esquina de abajo a la izquierda. '
           'Cada triangulito tiene dos lados de 1,7 cm.',
           op=('multi', [('valley', (0, c), (a, top), (0.25, top - 0.25)),
                         ('valley', (0, c), (a, bot), (0.25, bot + 0.25))]),
           dims=[((0, top), (a, top), '1,7 cm', 0.8)])
    m.step('Dobla las dos esquinas de la derecha',
           'Haz lo mismo en el otro lado: lleva la esquina de arriba a la derecha y luego la de abajo a la derecha '
           'hasta la línea del centro. Ahora la tira tiene una punta en cada lado.',
           op=('multi', [('valley', (W, c), (W - a, top), (W - 0.25, top - 0.25)),
                         ('valley', (W, c), (W - a, bot), (W - 0.25, bot + 0.25))]),
           dims=[((W - a, top), (W, top), '1,7 cm', 0.8)])
    m.step('Dobla otra vez el borde de arriba al centro',
           'Lleva el borde de arriba (el doblez largo) hasta la línea del centro, tapando los triangulitos de arriba. '
           'Marca fuerte. El nuevo doblez queda a 0,9 cm del borde.',
           op=('valley', (-1, c + a / 2), (17, c + a / 2), (7.8, top - 0.2)),
           dims=[((W / 2 + 2, c + a / 2), (W / 2 + 2, top), '0,9 cm', 0.0)])
    m.step('Dobla otra vez el borde de abajo al centro',
           'Lleva el borde de abajo hasta la línea del centro y marca fuerte. '
           'Queda una tira finita de 15,6 cm de largo y 1,7 cm de ancho, con una punta en cada lado.',
           op=('valley', (-1, c - a / 2), (17, c - a / 2), (7.8, bot + 0.2)),
           dims=[((W / 2 + 2, bot), (W / 2 + 2, c - a / 2), '0,9 cm', 0.0)])

    def open_svg(X):
        o = ['<defs><marker id="mo" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto">'
             '<path d="M0,0 L10,5 L0,10 z" fill="#c2410c"/></marker></defs>']
        for y1, y2 in ((c + 0.2, c + 1.9), (c - 0.2, c - 1.9)):
            (xa, ya), (xb, yb) = X((W / 2, y1)), X((W / 2, y2))
            o.append(f'<line x1="{xa:.1f}" y1="{ya:.1f}" x2="{xb:.1f}" y2="{yb:.1f}" stroke="#c2410c" stroke-width="{3 * S_.F:.2f}" marker-end="url(#mo)"/>')
        o.append(text_at(X, W / 2 + 0.3, c + 1.5, 'separa', 12, anchor='start', color='#c2410c'))
        # corte: antes (capas planas) -> después (U)
        x0, y0 = 3.0, -1.6
        o.append(text_at(X, x0 - 1.0, y0 + 0.9, 'el barco cortado por la mitad:', 11.5, anchor='start'))
        o.append(f'<polyline points="{P_(X, x0, y0)} {P_(X, x0 + 1.8, y0)}" stroke="#1d2a26" stroke-width="{2.4 * S_.F:.2f}" fill="none"/>')
        o.append(f'<polyline points="{P_(X, x0, y0 + 0.18)} {P_(X, x0 + 0.85, y0 + 0.18)}" stroke="#1d2a26" stroke-width="{2.4 * S_.F:.2f}" fill="none"/>')
        o.append(f'<polyline points="{P_(X, x0 + 0.95, y0 + 0.18)} {P_(X, x0 + 1.8, y0 + 0.18)}" stroke="#1d2a26" stroke-width="{2.4 * S_.F:.2f}" fill="none"/>')
        o.append(f'<line x1="{X((x0 + 2.4, y0 + 0.1))[0]:.1f}" y1="{X((x0 + 2.4, y0 + 0.1))[1]:.1f}" x2="{X((x0 + 4.2, y0 + 0.1))[0]:.1f}" '
                 f'y2="{X((x0 + 4.2, y0 + 0.1))[1]:.1f}" stroke="#c2410c" stroke-width="{3 * S_.F:.2f}" marker-end="url(#mo)"/>')
        u = [(x0 + 5.0, y0 + 1.0), (x0 + 5.2, y0), (x0 + 6.8, y0), (x0 + 7.0, y0 + 1.0)]
        o.append('<polyline points="' + ' '.join(P_(X, *p) for p in u) + f'" stroke="#1d2a26" stroke-width="{2.6 * S_.F:.2f}" fill="none" stroke-linejoin="round"/>')
        return ''.join(o)
    m.step('Abre el centro con los pulgares',
           'Toma la tira por la mitad, con las solapas hacia ti. Mete las puntas de los pulgares en la ranura del centro, '
           'justo en la mitad del largo. Con mucho cuidado separa los dos bordes, uno hacia arriba y otro hacia abajo, '
           'mientras con los dedos de atrás empujas el fondo hacia ti. Las capas de adentro salen hacia afuera: '
           'el barco se da vuelta como un calcetín.',
           show_after=False, extra=open_svg, ext=[(0, -2.0), (W, H)])

    def side_svg(X):
        o = [canoe_side(X, 1.0, 0.4, L=13.0, h=1.5)]
        o.append(text_at(X, 7.5, -0.4, 'la curiara vista de lado', 12))
        return ''.join(o)
    m.step('Da vuelta todo el barco, de a poquito',
           'Sigue abriendo desde el centro hacia una punta, poco a poco, y luego hacia la otra. '
           'No tires fuerte: el billete es delgado. Al final aprieta las dos puntas con los dedos para que queden finas, '
           'y aplana un poco el fondo para que la curiara no se voltee. Mide unos 13 cm de largo, 2,5 cm de ancho y 1,5 cm de alto.',
           show_after=False, extra=side_svg, disp=Paper().empty(), ext=[(0, -0.8), (15, 2.2)])
    m.piece('rio', Paper('500S'))
    accordion_steps(m, 'río')

    def final(X):
        z, pts = zigzag_side(X, 0.5, 0.0, ang=40)
        return z + canoe_side(X, 0.6, 1.35, L=11.5, h=1.5) + text_at(X, 6.5, -0.9, 'la curiara sobre el río, vista de lado', 12)
    m.step('Pon la curiara sobre el río',
           'Pon el río en la mesa, con los pliegues de lado a lado (como olas). Coloca la curiara encima, en el centro. '
           'Si quieres que no se mueva, pon un puntito de pegamento debajo del fondo de la curiara.',
           show_after=False, extra=final, disp=Paper().empty(), ext=[(0, -1.3), (13, 3.2)])
    return m


# =====================================================================
# 3. TONINA DEL ORINOCO  (1 × 500 Bs.F + 1 × 500 Bs.S)
# =====================================================================

def tonina():
    m = Model('tonina', 'Tonina del Orinoco')
    m.piece('cuerpo', Paper('500F'))
    c = H / 2
    m.step('Dobla el billete por la mitad a lo largo',
           'Pon el billete de 500 Bs.F acostado, con la cara de las toninas hacia abajo. Lleva el borde de abajo '
           'hasta el borde de arriba, esquina con esquina, y marca bien. Ahora mide 15,6 × 3,45 cm. '
           'El doblez de abajo es la PANZA de la tonina; arriba quedan dos bordes sueltos (dos capas).',
           op=('valley', (-1, c), (17, c), (7.8, 0.4), None, 'L1'),
           dims=[((W, 0), (W, c), '3,45 cm', -1.0)])
    y0 = c
    notL1 = lambda f: 'L1' not in f.tags
    m.step('Haz la cabeza (capa de adelante)',
           'En el borde izquierdo, mide 1,8 cm hacia abajo desde el borde de arriba y marca. En el borde de arriba, mide 6 cm '
           'desde la izquierda y marca. Dobla SOLO la capa de adelante por la línea que une las dos marcas, hacia adentro '
           '(la esquina se mete entre las dos capas). Aparece el hocico largo de la tonina.',
           op=('inside', (0, H - 1.8), (6.0, H), (0.3, H - 0.3), 'L1'),
           dims=[((0, H - 1.8), (0, H), '1,8 cm', 1.0), ((0, H), (6.0, H), '6 cm', 0.8)])
    m.step('Voltea',
           'Dale la vuelta a la pieza como si pasaras la página de un libro. Ahora la cabeza queda a la derecha.',
           op=('turn',))
    m.step('Haz la cabeza (la otra capa)',
           'Dobla esta capa igual: por la línea que va de 1,8 cm abajo del borde de arriba (en el borde derecho) '
           'a 6 cm del borde derecho (en el borde de arriba). Hacia adentro, entre las capas.',
           op=('inside', (W, H - 1.8), (W - 6.0, H), (W - 0.3, H - 0.3), notL1),
           dims=[((W - 6.0, H), (W, H), '6 cm', 0.8), ((W, H), (W, H - 1.8), '1,8 cm', 1.0)])
    m.step('Haz la cola (esta capa)',
           'Ahora la cola, que está a la izquierda. Marca 1,8 cm abajo del borde de arriba en el borde izquierdo, y 5,6 cm '
           'desde la izquierda en el borde de arriba. Dobla esta capa hacia adentro por la línea entre las marcas.',
           op=('inside', (0, H - 1.8), (5.6, H), (0.3, H - 0.3), notL1),
           dims=[((0, H - 1.8), (0, H), '1,8 cm', 1.0), ((0, H), (5.6, H), '5,6 cm', 0.8)])
    m.step('Voltea otra vez',
           'Dale la vuelta. La cabeza vuelve a quedar a la izquierda y la cola a la derecha.',
           op=('turn',))
    m.step('Haz la cola (la otra capa)',
           'Dobla esta capa igual: línea desde 1,8 cm abajo del borde de arriba (en el borde derecho) hasta 5,6 cm del borde '
           'derecho (en el borde de arriba), hacia adentro. La punta de la cola mide 1,65 cm de alto.',
           op=('inside', (W, H - 1.8), (W - 5.6, H), (W - 0.3, H - 0.3), 'L1'),
           dims=[((W - 5.6, H), (W, H), '5,6 cm', 0.8), ((W, H), (W, H - 1.8), '1,8 cm', 1.0)])
    m.step('Corta un poquito la panza de la cola',
           'Con la tijera, corta 1,5 cm por el doblez de la panza, empezando en la punta de la cola (a la derecha). '
           'Solo 1,5 cm: así las dos capas de la cola quedan sueltas abajo.',
           op=('cutaway', [((W - 1.5, y0), (W, y0))],
               [(W - 1.5, y0 - 0.02), (W + 0.1, y0 - 0.02), (W + 0.1, y0 + 0.02), (W - 1.5, y0 + 0.02)]),
           dims=[((W - 1.5, y0), (W, y0), '1,5 cm', -0.9)])
    m.step('Dobla la aleta de la cola (capa de adelante)',
           'Dobla hacia ti la puntita de la capa de adelante, por una línea de arriba abajo a 1,5 cm del final de la cola '
           '(justo donde termina el corte).',
           op=('valley', (W - 1.5, y0 - 1), (W - 1.5, H + 1), (W - 0.25, y0 + 0.5), 'L1'),
           dims=[((W - 1.5, y0), (W, y0), '1,5 cm', -0.9)])
    m.step('Dobla la otra aleta de la cola',
           'Ahora dobla hacia atrás la puntita de la capa de atrás, por la misma línea. '
           'Las dos aletas quedan una hacia cada lado, como la cola de un delfín.',
           op=('mountain', (W - 1.5, y0 - 1), (W - 1.5, H + 1), (W - 0.25, y0 + 0.5), notL1),
           dims=[((W - 1.5, y0), (W, y0), '1,5 cm', -0.9)])
    body = m.p

    def shape_svg(X):
        o = []
        # vista desde arriba de la cola en T
        x0, y0_ = 3.0, 0.4
        o.append(text_at(X, x0 + 2.75, y0_ + 1.5, 'la cola vista desde arriba:', 11.5))
        pts = [(x0, y0_), (x0 + 5.5, y0_), (x0 + 5.5, y0_ + 0.9), (x0 + 5.5, y0_ - 0.9)]
        o.append(f'<line x1="{X(pts[0])[0]:.1f}" y1="{X(pts[0])[1]:.1f}" x2="{X(pts[1])[0]:.1f}" y2="{X(pts[1])[1]:.1f}" stroke="#1d2a26" stroke-width="{5 * S_.F:.2f}" stroke-linecap="round"/>')
        o.append(f'<line x1="{X(pts[2])[0]:.1f}" y1="{X(pts[2])[1]:.1f}" x2="{X(pts[3])[0]:.1f}" y2="{X(pts[3])[1]:.1f}" stroke="#1d2a26" stroke-width="{5 * S_.F:.2f}" stroke-linecap="round"/>')
        return ''.join(o)
    m.step('Dale forma',
           'Abre las dos aletas de la cola hasta que queden planas, como una T vista desde arriba. '
           'Separa un poquito la panza para que la tonina se pare, y curva el cuerpo suavemente con los dedos, '
           'como si saltara. La tonina mide unos 14 cm de largo y 3,45 cm de alto.',
           show_after=False, extra=shape_svg, ext=[(0, -0.6), (W, H)])
    m.piece('agua', Paper('500S'))
    accordion_steps(m, 'agua')
    b = body.copy(); b.normalize()
    b.transform(T(deg=14, about=(7, 0)))
    lo, hi = b.bounds()
    b.transform(T(1.0 - lo[0], 0.9 - lo[1]))

    def final(X):
        z, pts = zigzag_side(X, 0.4, -0.2, ang=40)
        return z + text_at(X, 7.0, -1.1, 'la tonina saltando sobre el agua, vista de lado', 12)
    m.step('Pon la tonina a saltar sobre el agua',
           'Pon el agua en la mesa con los pliegues de lado a lado. Mete la panza de la tonina, cerca de la cola, '
           'en uno de los pliegues del centro, con la cabeza un poco levantada como si saliera del agua. '
           'Fíjala con un puntito de pegamento.',
           show_after=False, disp=b, extra=final, ext=[(0, -1.5), (15, 5)])
    return m


# =====================================================================
# 4. CUATRO VENEZOLANO  (1 × 100 Bs.F + 1 × 500 Bs.F)
# =====================================================================

def cuatro():
    m = Model('cuatro', 'Cuatro venezolano')
    p = Paper('100F')
    p.rotate(90)
    m.piece('caja', p)   # 6,9 de ancho x 15,6 de alto
    m.step('Dobla el billete de 100 Bs.F por la mitad a lo corto',
           'Pon el billete de pie (lo largo de arriba hacia abajo), con la cara del retrato hacia abajo. Lleva el borde de abajo '
           'hasta el borde de arriba, esquina con esquina, y marca bien. Queda un rectángulo de 6,9 cm de ancho y 7,8 cm de alto, '
           'con el doblez abajo: es la CAJA del cuatro.',
           op=('valley', (-1, W / 2), (8, W / 2), (H / 2, 0.4), None, 'C1'),
           dims=[((H, W / 2), (H, W), '7,8 cm', -1.0)])
    b0, b1 = W / 2, W
    k = 1.2
    m.step('Redondea las esquinas de abajo',
           'Dobla hacia atrás la esquina de abajo a la izquierda: mide 1,2 cm desde la esquina por cada lado, marca, '
           'y dobla por la línea entre las dos marcas. Haz lo mismo con la esquina de abajo a la derecha.',
           op=('multi', [('mountain', (k, b0), (0, b0 + k), (0.2, b0 + 0.2)),
                         ('mountain', (H - k, b0), (H, b0 + k), (H - 0.2, b0 + 0.2))]),
           dims=[((0, b0), (k, b0), '1,2 cm', -0.8)])
    m.step('Redondea las esquinas de arriba',
           'Haz lo mismo con las dos esquinas de arriba: 1,2 cm por cada lado, dobladas hacia atrás '
           '(las dos capas juntas).',
           op=('multi', [('mountain', (0, b1 - k), (k, b1), (0.2, b1 - 0.2)),
                         ('mountain', (H, b1 - k), (H - k, b1), (H - 0.2, b1 - 0.2))]),
           dims=[((0, b1), (k, b1), '1,2 cm', 0.8)])
    yw = b0 + 4.3
    r1 = [(-0.3, yw - 1.15), (0.7, yw), (-0.3, yw + 1.15)]
    r2 = [(H + 0.3, yw - 1.15), (H - 0.7, yw), (H + 0.3, yw + 1.15)]
    m.step('Corta la cintura',
           'A 4,3 cm del doblez de abajo, corta un triangulito en cada lado: entra 0,7 cm hacia adentro y vuelve a salir, '
           'con una abertura de 1,6 cm de alto. Así la caja queda más ancha abajo que arriba, como un cuatro de verdad.',
           op=('cutaway', [((0, yw - 0.8), (0.7, yw)), ((0.7, yw), (0, yw + 0.8)),
                           ((H, yw - 0.8), (H - 0.7, yw)), ((H - 0.7, yw), (H, yw + 0.8))], [r1, r2]),
           dims=[((H, b0), (H, yw), '4,3 cm', -1.0), ((0, yw + 0.8), (0.7, yw + 0.8), '0,7', 1.3)])
    caja = m.p.copy()
    # --- billete de 500 Bs.F: mástil, boca y atril
    m.piece('b500', Paper('500F'))
    m.step('Marca la mitad del billete de 500 Bs.F',
           'Toma el billete de 500 Bs.F acostado. Lleva el borde de abajo sobre el de arriba, marca y abre.',
           op=('crease', (-1, H / 2), (17, H / 2), (7.8, 0.4)),
           dims=[((W, 0), (W, H / 2), '3,45 cm', -1.0)])
    m.step('Corta en dos tiras',
           'Corta por la marca. Tienes dos tiras de 15,6 × 3,45 cm: una para el MÁSTIL y otra para la BOCA y el ATRIL.',
           op=('split', (-0.4, H / 2), (W + 0.4, H / 2), rect(0, H / 2, W, H), 'mastil', rect(0, 0, W, H / 2), 'tira2'),
           labels=[((W / 2, H * 0.75), 'mástil'), ((W / 2, H * 0.25), 'boca y atril')])
    pm = m.p; pm.transform(fit_origin(pm))
    h2 = H / 2
    m.step('Mástil: dobla la tira por la mitad a lo largo',
           'Toma la tira del MÁSTIL. Lleva el borde de arriba sobre el borde de abajo y marca: queda de 15,6 × 1,7 cm.',
           op=('valley', (-1, h2 / 2), (17, h2 / 2), (7.8, h2 - 0.2)))
    m.step('Dobla otra vez a lo largo',
           'Otra vez: lleva el borde de arriba sobre el de abajo y marca fuerte. Queda una tira de 15,6 × 0,9 cm.',
           op=('valley', (-1, h2 / 4), (17, h2 / 4), (7.8, h2 / 2 - 0.1)))
    m.step('Dobla el mástil por la mitad a lo corto',
           'Lleva el extremo izquierdo sobre el derecho y marca. El mástil mide ahora 7,8 cm de largo y 0,9 cm de ancho. '
           'A la izquierda queda el extremo con el doblez; a la derecha, el extremo con los bordes sueltos.',
           op=('valley', (W / 2, -1), (W / 2, 2), (0.3, h2 / 8)),
           dims=[((0, -0.2), (W, -0.2), '15,6 cm', -0.7)])
    m.step('Haz el clavijero',
           'En el extremo del doblez (el de la izquierda), dobla hacia atrás 1,2 cm. Marca y luego ábrelo a medias: '
           'esa puntita inclinada es el CLAVIJERO, donde van las clavijas del cuatro.',
           op=('mountain', (W / 2 + 1.2, -1), (W / 2 + 1.2, 2), (W / 2 + 0.2, h2 / 8)),
           dims=[((W / 2, 0), (W / 2 + 1.2, 0), '1,2 cm', -0.7)])
    mastil = m.p.copy()
    # --- tira 2: boca y atril
    m.use('tira2')
    t2 = m.p; t2.transform(fit_origin(t2))
    m.step('Boca: marca un cuadrado',
           'Toma la otra tira (15,6 × 3,45 cm) acostada. Lleva la esquina de abajo a la izquierda hacia arriba hasta que el '
           'borde izquierdo quede acostado sobre el borde de arriba. Marca y abre. La marca termina abajo, a 3,45 cm del borde izquierdo.',
           op=('crease', (0, h2), (h2, 0), (0.4, 0.4)),
           dims=[((0, 0), (h2, 0), '3,45 cm', -0.8)])
    m.step('Corta el cuadrado',
           'Corta en línea recta hacia arriba desde donde termina la marca (a 3,45 cm del borde izquierdo). '
           'Te queda un cuadrado de 3,45 × 3,45 cm (la BOCA) y una tira de 12,15 × 3,45 cm (el ATRIL).',
           op=('split', (h2, -0.4), (h2, h2 + 0.4), rect(0, 0, h2, h2), 'boca', rect(h2, 0, W, h2), 'atril'),
           labels=[((h2 + 6, h2 / 2), 'atril')])
    m.step('Marca la otra diagonal del cuadrado',
           'Lleva la esquina de abajo a la derecha sobre la esquina de arriba a la izquierda, marca y abre. '
           'Ahora el cuadrado tiene una X: el centro es donde se cruzan las dos marcas.',
           op=('crease', (0, 0), (h2, h2), (h2 - 0.3, 0.3)))
    q = h2 / 2
    m.step('Dobla dos esquinas al centro',
           'Lleva la esquina de arriba a la izquierda justo hasta el centro de la X y marca. '
           'Haz lo mismo con la esquina de abajo a la derecha.',
           op=('multi', [('valley', (0, q), (q, h2), (0.15, h2 - 0.15)),
                         ('valley', (q, 0), (h2, q), (h2 - 0.15, 0.15))]))
    m.step('Dobla las otras dos esquinas al centro',
           'Ahora lleva al centro la esquina de arriba a la derecha y la de abajo a la izquierda. '
           'La boca queda como un cuadrito de 2,4 cm de lado con una estrella de pliegues: la roseta del cuatro.',
           op=('multi', [('valley', (q, h2), (h2, q), (h2 - 0.15, h2 - 0.15)),
                         ('valley', (0, q), (q, 0), (0.15, 0.15))]))
    boca = m.p.copy()
    m.use('atril')
    ta = m.p; ta.transform(fit_origin(ta))
    la = W - h2
    m.step('Haz el atril',
           'Toma la tira del ATRIL (12,15 × 3,45 cm). Lleva el borde izquierdo sobre el derecho, marca bien y ábrela a medias, '
           'como una carpita: así se para sola en la mesa.',
           op=('valley', (la / 2, -1), (la / 2, 5), (0.4, h2 / 2)),
           dims=[((0, 0), (la, 0), '12,15 cm', -0.8)])
    # --- composiciones
    cj = caja.copy(); cj.transform(fit_origin(cj))          # 6,9 x 7,8
    ms = mastil.copy()
    lo, hi = ms.bounds()                                     # x de 9 a 15,6 (clavijero a la izquierda)
    ms.transform(T(deg=-90, about=(0, 0)))                   # (x,y)->(y,-x): clavijero arriba
    lo, hi = ms.bounds()
    ms.transform(T(H / 2 - (lo[0] + hi[0]) / 2, (7.8 - 1.0) - lo[1]))
    bo = boca.copy()
    lo, hi = bo.bounds(); cc = (lo + hi) / 2
    bo.transform(T(deg=45, about=cc))
    bo.transform(T(H / 2 - cc[0], (7.8 - 1.8) - cc[1]))
    paso1 = combine([(ms, np.eye(3), -100), (cj, np.eye(3), 0)])
    paso2 = combine([(ms, np.eye(3), -100), (cj, np.eye(3), 0), (bo, np.eye(3), 100)])
    m.use('caja')
    m.step('Mete el mástil en la caja',
           'Abre un poquito las dos capas de la caja por el borde de arriba, en el centro. Pon pegamento en 1 cm del extremo '
           'del mástil que tiene los bordes sueltos y mételo 1 cm entre las capas, bien derecho y centrado. Aprieta.',
           show_after=False, disp=paso1,
           dims=[((H / 2 + 0.5, 6.8), (H / 2 + 0.5, 7.8), '1 cm adentro', -1.6)])
    m.step('Pega la boca',
           'Pega la boca en la caja con la roseta hacia afuera, centrada, con su centro a 1,8 cm del borde de arriba de la caja.',
           show_after=False, disp=paso2,
           dims=[((H + 0.2, 7.8 - 1.8), (H + 0.2, 7.8), '1,8 cm', -0.9)])

    def side(X):
        o = []
        bx = H + 3.0
        A = (bx, 0); B = (bx + 2.2, 5.0); C = (bx + 4.4, 0)
        o.append(f'<polyline points="{P_(X, *A)} {P_(X, *B)} {P_(X, *C)}" fill="none" stroke="#5e8f69" stroke-width="{4 * S_.F:.2f}" stroke-linejoin="round"/>')
        o.append(f'<line x1="{X((bx - 1.6, 0))[0]:.1f}" y1="{X((bx - 1.6, 0))[1]:.1f}" x2="{X((bx + 2.4, 12.0))[0]:.1f}" '
                 f'y2="{X((bx + 2.4, 12.0))[1]:.1f}" stroke="#c98a5a" stroke-width="{7 * S_.F:.2f}" stroke-linecap="round"/>')
        o.append(f'<line x1="{X((bx - 2.6, 0))[0]:.1f}" y1="{X((bx - 2.6, 0))[1]:.1f}" x2="{X((bx + 5.4, 0))[0]:.1f}" '
                 f'y2="{X((bx + 5.4, 0))[1]:.1f}" stroke="#1d2a26" stroke-width="{1.5 * S_.F:.2f}"/>')
        o.append(text_at(X, bx + 1.4, -0.8, 'de lado: el cuatro apoyado en el atril', 11.5))
        return ''.join(o)
    m.step('Ponlo en su atril',
           'Para el atril en la mesa y apoya la espalda del cuatro contra él, inclinado, con el clavijero hacia arriba. '
           'El cuatro mide 13,4 cm de alto y 6,9 cm de ancho.',
           show_after=False, disp=paso2, extra=side, ext=[(0, -1.4), (H + 11.0, 13.4)])
    return m


# =====================================================================
# 5. TURPIAL  (1 × 100 Bs.F)
# =====================================================================

def turpial():
    m = Model('turpial', 'Turpial')
    m.piece('billete', Paper('100F'))
    m.step('Dobla la esquina para medir un cuadrado',
           'Pon el billete de 100 Bs.F acostado, con la cara del retrato hacia arriba. Lleva la esquina de abajo a la '
           'izquierda hacia arriba hasta que el borde izquierdo quede acostado sobre el borde de arriba. '
           'Marca bien. Se forma un triángulo grande.',
           op=('valley', (0, H), (H, 0), (0.6, 0.6), None, 'tri'))
    m.step('Corta lo que sobra',
           'Corta en línea recta por el borde del triángulo (a 6,9 cm del borde izquierdo), de abajo hacia arriba. '
           'Guarda la tira que sobra (8,7 × 6,9 cm): será la RAMA.',
           op=('split', (H, -0.4), (H, H + 0.4), rect(0, 0, H, H), 'pajaro', rect(H, 0, W, H), 'rama'),
           dims=[((0, -0.1), (H, -0.1), '6,9 cm', -0.8)], labels=[((H + 4.35, H / 2), 'rama')])
    m.step('Abre el cuadrado',
           'Abre el triángulo. Tienes un cuadrado de 6,9 × 6,9 cm con una marca en diagonal.',
           op=('func', lambda mm: mm.p.unfold_tag('tri', (0, H), (H, 0))))
    m.step('Gíralo como un rombo',
           'Gira el cuadrado hasta que la marca diagonal quede acostada, de izquierda a derecha. Ahora parece un rombo '
           'con una punta a la izquierda y otra a la derecha.',
           op=('rotate', 45))
    D = math.sqrt(2) * H   # 9,758
    cy = D / 2
    t = math.tan(math.radians(22.5))
    m.step('Dobla el borde de arriba a la izquierda',
           'Lleva el borde de arriba a la izquierda hasta la línea del centro. El doblez empieza justo en la punta de la '
           'izquierda. Marca. La esquina de arriba cae sobre la línea del centro, a 6,9 cm de la punta.',
           op=('valley', (0, cy), (D, cy + D * t), (D / 2 - 0.3, D - 0.6), None, 'alaA'),
           dims=[((0, cy), (H, cy), '6,9 cm', -0.5)])
    m.step('Dobla el borde de abajo a la izquierda',
           'Haz lo mismo abajo: lleva el borde de abajo a la izquierda hasta la línea del centro. '
           'Ahora tienes una cometa: punta fina a la izquierda y punta ancha a la derecha.',
           op=('valley', (0, cy), (D, cy - D * t), (D / 2 - 0.3, 0.6), None, 'alaB'))
    m.step('Dobla la cometa por la mitad hacia atrás',
           'Dobla por la línea del centro llevando la mitad de ABAJO hacia atrás (los triángulos quedan por fuera). '
           'Marca fuerte. El doblez de abajo es la PANZA del pájaro, la punta fina es la COLA y la punta de la derecha es el PICO.',
           op=('mountain', (-1, cy), (D + 1, cy), (D / 2, cy - 2.0)))
    Qx, Sy = 4.0, 2.4
    m.step('Levanta el ala de adelante',
           'Marca un punto en la panza a 4 cm de la punta de la cola, y otro en el borde de arriba a abajo del triángulo, '
           'a 2,4 cm de la panza. Dobla SOLO el triángulo de adelante por la línea entre los dos puntos, hacia ti: '
           'la esquina sube y asoma por encima de la espalda. ¡Es el ala!',
           op=('valley', (Qx, cy), (H, cy + Sy), (H - 0.25, cy + 0.25), 'alaA'),
           dims=[((0, cy), (Qx, cy), '4 cm', -0.7), ((H, cy), (H, cy + Sy), '2,4 cm', -1.0)])
    m.step('Voltea',
           'Dale la vuelta al pájaro como una página. Ahora la cola queda a la derecha.',
           op=('turn',))
    m.step('Levanta la otra ala',
           'Dobla el otro triángulo igual: línea desde la panza, a 4 cm de la punta de la cola, hasta el borde del triángulo '
           'a 2,4 cm de la panza. Ahora el turpial tiene un ala a cada lado.',
           op=('valley', (D - Qx, cy), (D - H, cy + Sy), (D - H + 0.25, cy + 0.25), 'alaB'),
           dims=[((D - Qx, cy), (D, cy), '4 cm', -0.7)])
    bird = m.p.copy()
    # rama
    m.use('rama')
    r = m.p; r.transform(fit_origin(r))
    RW = W - H

    def roll(X):
        o = []
        (xa, ya), (xb, yb) = X((-0.3, -0.35)), X((RW + 0.6, -0.35))
        o.append(f'<line x1="{xa:.1f}" y1="{ya:.1f}" x2="{xb:.1f}" y2="{yb:.1f}" stroke="#d4a017" stroke-width="{9 * S_.F:.2f}" stroke-linecap="round"/>')
        o.append(text_at(X, RW + 0.9, -0.2, 'lápiz', 12, anchor='start'))
        o.append(arrow_up(X, RW / 2, -0.2, H * 0.55))
        # tubo terminado
        (x1, y1), (x2, y2) = X((0, -2.2)), X((RW, -2.2))
        o.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#1d2a26" stroke-width="{17 * S_.F:.2f}" stroke-linecap="round"/>')
        o.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#f0b98d" stroke-width="{13 * S_.F:.2f}" stroke-linecap="round"/>')
        o.append(text_at(X, RW / 2, -3.2, 'la rama terminada: 8,7 cm', 12))
        return ''.join(o)
    m.step('Enrolla la rama',
           'Toma la tira de la RAMA (8,7 × 6,9 cm) acostada. Pon un lápiz sobre el borde de abajo y enrolla el papel '
           'apretado alrededor del lápiz, hasta el final. Pon pegamento en el último borde y aprieta. '
           'Saca el lápiz: tienes una rama de 8,7 cm de largo.',
           show_after=False, extra=roll, ext=[(0, -3.6), (RW + 2.0, H)],
           dims=[((0, H), (RW, H), '8,7 cm', 0.8)])
    b = bird.copy(); b.normalize()
    b.transform(T(deg=-18, about=(5, 0)))
    lo, hi = b.bounds()
    b.transform(T(1.0 - lo[0], 1.2 - lo[1]))
    from shapely.geometry import LineString as _LS
    u = b.union(); cx = u.centroid.x
    yb = u.intersection(_LS([(cx, -50), (cx, 50)])).bounds[1]
    ry = yb - 0.2

    def final(X):
        k = S_.F
        (x1, y1), (x2, y2) = X((cx - 4.35, ry)), X((cx + 4.35, ry))
        return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#1d2a26" stroke-width="{17 * k:.1f}" stroke-linecap="round"/>'
                f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#f0b98d" stroke-width="{13 * k:.1f}" stroke-linecap="round"/>')

    def _old(X):
        (x1, y1), (x2, y2) = X((0.2, 0.9)), X((8.9, 0.9))
        return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#1d2a26" stroke-width="{17 * S_.F:.2f}" stroke-linecap="round"/>'
                f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#f0b98d" stroke-width="{13 * S_.F:.2f}" stroke-linecap="round"/>')
    m.step('Posa el turpial en la rama',
           'Pon un puntito de pegamento en la panza (el doblez de abajo), justo debajo de las alas, y pégalo encima de la '
           'rama, un poco inclinado, con la cabeza hacia arriba. ¡Listo! El turpial mide unos 9,8 cm de largo.',
           show_after=False, disp=b, extra=final, ext=[(min(0, cx - 4.6), ry - 0.5), (max(11, cx + 4.6), 6)])
    return m


def arrow_up(X, x, y, h):
    (x1, y1), (x2, y2) = X((x, y)), X((x, y + h))
    return (f'<path d="M{x1:.1f},{y1:.1f} C{x1 + 30:.1f},{(y1 + y2) / 2:.1f} {x1 - 30:.1f},{(y1 + y2) / 2:.1f} {x2:.1f},{y2 + 8:.1f}" '
            f'fill="none" stroke="#c2410c" stroke-width="{2.6 * S_.F:.2f}"/>'
            f'<polygon points="{x2:.1f},{y2:.1f} {x2 - 6:.1f},{y2 + 11:.1f} {x2 + 6:.1f},{y2 + 11:.1f}" fill="#c2410c"/>')


MODELS = [liquiliqui, curiara, tonina, cuatro, turpial]
