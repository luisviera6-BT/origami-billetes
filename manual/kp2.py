"""Planos v2 (muestra C2; copia para C3 con rótulos «mangas» más legibles). Unidades del SVG: mm. Modelo: cm.
- plan_general(m): billete entero a ESCALA REAL (1 cm = 10 mm), regla en cm, pasos numerados y
  agrupados por partes (cortar / cuerpo / mangas / armar).
- plan_mini(m, cur): «¿Dónde doblas?»: el cuerpo con lo ya hecho en gris, el paso actual en naranja,
  la pieza de las mangas separada y apagada (ya está cortada en el paso 2).
Reutiliza step_geometry() de isokp (geometría calculada con el simulador del manual).
"""
import numpy as np
from shapely.geometry import Point
import isokp
from isokp import ACC, BLUE, INK, GRAY, RED, step_geometry, _style
from fold import COLORS, BILL_W, BILL_H

COL = COLORS['500S'][0]
ORANGE_FILL = '#fbd3b5'


class Canvas:
    def __init__(self, S, H=BILL_H):
        self.S, self.H, self.out, self.bb = S, H, [], []

    def X(self, p):
        return (p[0] * self.S, (self.H - p[1]) * self.S)

    def add(self, s, pts=()):
        self.out.append(s); self.bb.extend(pts)

    def rect(self, x0, y0, x1, y1, **kw):
        a, b = self.X((x0, y1)), self.X((x1, y0))
        at = ' '.join(f'{k.replace("_", "-")}="{v}"' for k, v in kw.items())
        self.add(f'<rect x="{a[0]:.2f}" y="{a[1]:.2f}" width="{b[0] - a[0]:.2f}" height="{b[1] - a[1]:.2f}" {at}/>', [a, b])

    def poly(self, pl, dx=0.0, **kw):
        at = ' '.join(f'{k.replace("_", "-")}="{v}"' for k, v in kw.items())
        for gg in getattr(pl, 'geoms', [pl]):
            pts = ' '.join('%.2f,%.2f' % self.X((p[0] + dx, p[1])) for p in list(gg.exterior.coords)[:-1])
            self.add(f'<polygon points="{pts}" {at}/>')

    def seg(self, a, b, style, extra=''):
        (x1, y1), (x2, y2) = self.X(a), self.X(b)
        self.add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" {style} stroke-linecap="butt" {extra}/>')

    def text(self, p, t, size, anchor='middle', fill=INK, weight=700, halo=None, family=None):
        """size en mm (alto de la fuente)."""
        x, y = self.X(p)
        h = f' paint-order="stroke" stroke="{halo}" stroke-width="{size * 0.32:.2f}" stroke-linejoin="round"' if halo else ''
        fam = f' font-family="{family}"' if family else ''
        self.add(f'<text x="{x:.2f}" y="{y + size * 0.35:.2f}" font-size="{size:.2f}" font-weight="{weight}" fill="{fill}" '
                 f'text-anchor="{anchor}"{h}{fam}>{t}</text>')
        w = size * 0.58 * len(t)
        x0 = x - (w / 2 if anchor == 'middle' else w if anchor == 'end' else 0)
        self.bb.extend([(x0, y - size * 0.75), (x0 + w, y + size * 0.75)])

    def badge(self, p, label, r, fill=INK, ring='white'):
        x, y = self.X(p)
        n = str(label)
        if len(n) <= 2:
            shape = f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}" stroke="{ring}" stroke-width="{r * 0.2:.2f}"/>'
            w = r
        else:   # píldora para «8·9»
            w = r * 0.62 * len(n) + r * 0.5
            shape = (f'<rect x="{x - w:.2f}" y="{y - r:.2f}" width="{2 * w:.2f}" height="{2 * r:.2f}" rx="{r:.2f}" fill="{fill}" '
                     f'stroke="{ring}" stroke-width="{r * 0.2:.2f}"/>')
        self.add(shape + f'<text x="{x:.2f}" y="{y + r * 0.42:.2f}" font-size="{r * 1.2:.2f}" font-weight="800" fill="white" '
                 f'text-anchor="middle" font-family="Archivo, Arial, sans-serif">{n}</text>', [(x - w, y - r), (x + w, y + r)])

    def leader(self, a, b, color=INK, w=0.3):
        (x1, y1), (x2, y2) = self.X(a), self.X(b)
        self.add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}" stroke-width="{w:.2f}"/>')

    def svg(self, pad=1.5, width_mm=None, scale_real=False):
        xs = np.array(self.bb)
        lo, hi = xs.min(0) - pad, xs.max(0) + pad
        W, H = hi - lo
        wmm = W if scale_real else (width_mm or W)   # 1 unidad = 1 mm -> escala real
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{lo[0]:.2f} {lo[1]:.2f} {W:.2f} {H:.2f}" '
                f'width="{wmm:.2f}mm" height="{wmm * H / W:.2f}mm" font-family="Inter, Arial, sans-serif">{"".join(self.out)}</svg>')


def scissors(c, g):
    a, b = g['segs'][0]
    vertical = abs(a[0] - b[0]) < 1e-6
    p = (a[0], max(a[1], b[1]) - 0.55) if vertical else (max(a[0], b[0]) - 0.8, a[1])
    x, y = c.X(p)
    c.add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{0.5 * c.S:.2f}" fill="{RED}" text-anchor="middle" dominant-baseline="central" '
          f'transform="rotate({90 if vertical else 0} {x:.2f} {y:.2f})" paint-order="stroke" stroke="{COL}" stroke-width="{0.1 * c.S:.2f}">✂</text>')


# ---------------------------------------------------------------------------------------------
PHASES = [  # (nombre, pasos, x0, x1) -> llaves bajo el billete
    ('CUERPO · pasos 3 a 7', (3, 7), 0.0, 8.8),
    ('MANGAS · pasos 8 a 12', (8, 12), 8.8, BILL_W),
]


def plan_general(m, highlight=6):
    """Billete entero a escala 1:1 (S = 10 mm por cm)."""
    W, H = BILL_W, BILL_H
    G = step_geometry(m)
    c = Canvas(10.0)
    S = c.S
    c.rect(0, 0, W, H, fill=COL, stroke=INK, stroke_width='0.6')
    # zonas de pegamento del paso 13
    for z in G[12]['zones']:
        c.poly(z, fill=BLUE, opacity='0.22')
    for g in G:
        for a, b in g['segs']:
            c.seg(a, b, _style(g['kind'], S))
            if g['i'] in (10, 11, 12):   # la otra tira se dobla igual: misma raya 3,45 cm más arriba, más suave
                c.seg((a[0], a[1] + H / 2), (b[0], b[1] + H / 2), _style(g['kind'], S), 'opacity="0.4"')
        for d in g['dots']:
            x, y = c.X(d)
            c.add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.6" fill="{BLUE}" stroke="white" stroke-width="0.4"/>')
    for g in G:
        if g['kind'] == 'cut':
            scissors(c, g)
    # nombres de las piezas
    c.text((3.3, 0.85), 'cuerpo', 3.6, fill='#10231e', weight=700, halo=COL)
    # C3: «mangas» va en la franja libre entre el corte (3,45 cm) y la raya suave de 4,31 cm, y a la izquierda
    # de la raya del paso 12 (12,2 cm): ninguna raya la cruza (en C2 la tapaban la raya gris y la del paso 12).
    c.text((10.9, 3.88), 'mangas', 3.6, fill='#10231e', weight=700, halo=COL)

    # regla en cm sobre el borde de arriba (0 = borde izquierdo)
    y0 = H + 0.12
    for k in range(0, 16):
        L = 0.35 if k % 5 else 0.5
        c.leader((k, y0), (k, y0 + L), color=INK, w=0.25)
        if k != 9:   # el 9 cede su sitio al círculo del paso 1 (8,8 cm)
            c.text((k, y0 + 0.82), str(k), 2.5, fill=INK, weight=600)
    for k in range(0, 156):
        if k % 10:
            c.leader((k / 10, y0), (k / 10, y0 + (0.22 if k % 5 == 0 else 0.13)), color=GRAY, w=0.15)
    c.leader((0, y0), (W, y0), color=INK, w=0.25)
    c.text((15.3, y0 + 0.82), 'cm', 2.3, anchor='start', fill=GRAY, weight=600)

    # C3 (addendum de Luis): regla VERTICAL en cm y mm junto al borde izquierdo, 0 = borde de abajo.
    # Mismo estilo que la de arriba (marcas de cm y 5 mm en tinta, mm en gris, números 2,5 mm).
    x0 = -0.12
    for k in range(0, 7):
        L = 0.35 if k % 5 else 0.5
        c.leader((x0, k), (x0 - L, k), color=INK, w=0.25)
        if k != 6:   # el 6 cede su sitio al círculo del paso 3 (5,9 cm), como el 9 de arriba al del paso 1
            c.text((x0 - 0.70, k), str(k), 2.5, fill=INK, weight=600)
    for k in range(0, int(round(H * 10)) + 1):
        if k % 10:
            c.leader((x0, k / 10), (x0 - (0.22 if k % 5 == 0 else 0.13), k / 10), color=GRAY, w=0.15)
    c.leader((x0, 0), (x0, H), color=INK, w=0.25)
    c.text((x0 - 0.70, H + 0.35), 'cm', 2.3, fill=GRAY, weight=600)

    # números de paso: (paso, punto en el billete, posición del círculo)
    R = 3.1
    top = H + 0.12 + 0.82
    BAD = [
        (1, (8.8, H), (8.8, top)),
        (3, (0, 5.9), (-0.55, 5.9)),
        (5, (2.2, 0), (2.2, -0.75)), (4, (4.4, 0), (4.4, -0.75)), (6, (6.6, 0), (6.6, -0.75)),
        (2, (8.8, 0), (8.8, -0.75)),
        (13, (9.2, 0), (10.0, -0.75)), (12, (12.2, 0), (12.2, -0.75)), (13, (15.2, 0), (14.4, -0.75)),
        (7, (3.3, 3.0), (4.4, 3.0)), (7, (5.5, 3.0), (4.4, 3.0)),
        ('8·9', (W, H / 2), (16.36, H / 2)),
        (10, (W, H / 4), (16.15, H / 4)),
        (11, (W, H / 8), (16.15, H / 8)), (11, (W, 3 * H / 8), (16.15, 3 * H / 8)),
    ]
    for n, at, pos in BAD:
        c.leader(pos, at, w=0.3)
    done = set()
    for n, at, pos in BAD:
        if (n, pos) in done:
            continue
        done.add((n, pos))
        if n == highlight:
            c.badge(pos, n, R * 1.12, fill=ACC)
        else:
            c.badge(pos, n, R)
    # llaves de las partes, debajo
    yb = -1.45
    for name, _, x0, x1 in PHASES:
        x0 += 0.08; x1 -= 0.08
        p = [c.X((x0, yb + 0.18)), c.X((x0, yb)), c.X((x1, yb)), c.X((x1, yb + 0.18))]
        c.add(f'<polyline points="{" ".join("%.2f,%.2f" % q for q in p)}" fill="none" stroke="{GRAY}" stroke-width="0.35"/>', p)
        c.text(((x0 + x1) / 2, yb - 0.42), name, 3.0, fill=INK, weight=700)
    return c.svg(pad=0.4, scale_real=True), c


def plan_mini(m, cur=6, width_mm=58):
    """Plano de ubicación del paso `cur` (solo cuerpo; mangas aparte, apagadas)."""
    W, H = BILL_W, BILL_H
    G = step_geometry(m)
    g = G[cur - 1]
    S = width_mm / (W + 0.9 + 0.6)
    c = Canvas(S)
    gap = 0.9    # las mangas se dibujan separadas: ya se cortaron en el paso 2
    # cuerpo
    c.rect(0, 0, 8.8, H, fill=COL, stroke=INK, stroke_width=f'{0.09 * S:.2f}')
    # mangas apagadas
    c.rect(8.8 + gap, 0, W + gap, H, fill=COL, stroke=GRAY, stroke_width=f'{0.05 * S:.2f}', opacity='0.35')
    # C3: texto más oscuro y algo mayor (en C2 era gris #6d7a75 sobre celeste pálido: contraste 3,6:1)
    c.text(((8.8 + W) / 2 + gap, H / 2 + 0.4), 'mangas', 3.4, fill=INK, weight=700)
    c.text(((8.8 + W) / 2 + gap, H / 2 - 0.8), '(guardadas)', 2.9, fill='#3d4f48', weight=600)
    # lo ya hecho en el cuerpo (pasos 3, 4 y 5): rayas grises
    for h in G[:cur - 1]:
        if h['piece'] in ('billete', 'cuerpo') and h['kind'] != 'cut':
            for a, b in h['segs']:
                c.seg(a, b, f'stroke="{GRAY}" stroke-width="{0.07 * S:.2f}"')
    # paso actual
    c.poly(g['moved'], fill=ORANGE_FILL)
    c.poly(g['moved'], fill='none', stroke=ACC, stroke_width=f'{0.1 * S:.2f}')
    for a, b in g['segs']:
        c.seg(a, b, f'stroke="{ACC}" stroke-width="{0.12 * S:.2f}" stroke-dasharray="{0.32 * S:.2f},{0.18 * S:.2f}"')
    mb = g['moved'].bounds
    # medida 2,2 cm debajo de la zona (la del manual)
    yd = -0.75
    (xa, ya), (xb, yb) = c.X((mb[0], yd)), c.X((mb[2], yd))
    c.add(f'<line x1="{xa:.2f}" y1="{ya:.2f}" x2="{xb:.2f}" y2="{yb:.2f}" stroke="{BLUE}" stroke-width="0.4" '
          f'marker-start="url(#mbk)" marker-end="url(#mbk)"/>', [(xa, ya), (xb, yb)])
    for xx in (mb[0], mb[2]):
        c.leader((xx, -0.15), (xx, yd - 0.3), color=BLUE, w=0.25)
    for t, xx, anc in (('2,2 cm', (mb[0] + mb[2]) / 2, 'middle'),):
        c.text((xx, yd - 0.95), t, 3.0, anchor=anc, fill=BLUE, weight=700)
    # llave «cuerpo · 8,8 cm» arriba
    yt = H + 0.45
    p = [c.X((0.05, yt - 0.25)), c.X((0.05, yt)), c.X((8.75, yt)), c.X((8.75, yt - 0.25))]
    c.add(f'<polyline points="{" ".join("%.2f,%.2f" % q for q in p)}" fill="none" stroke="{INK}" stroke-width="0.35"/>', p)
    c.text((4.4 - 0.9, yt + 0.85), 'cuerpo · 8,8 cm', 3.0, fill=INK, weight=700)
    # número del paso sobre la zona
    cx = (mb[0] + mb[2]) / 2
    c.badge((cx + 0.35, H + 1.25), cur, 2.7, fill=ACC)
    defs = (f'<defs><marker id="mbk" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="4" markerHeight="4" orient="auto-start-reverse">'
            f'<path d="M0,1 L9,5 L0,9 z" fill="{BLUE}"/></marker></defs>')
    c.out.insert(0, defs)
    return c.svg(pad=0.8, width_mm=width_mm), c
