"""Isometrías y vistas 3D del Manual v2 (estilo aprobado en la Muestra C3).

Amplía isokp.py de C3 (que solo sabía el doblez valle) a:
  - valle y marcar-y-desdoblar (la solapa sube como una puerta; en «marcar» vuelve: flecha de ida y vuelta);
  - monte (la solapa baja por detrás: se dibuja con línea naranja punteada = «va por detrás»);
  - varios dobleces en un paso (se anima el primero; los demás siguen planos);
  - doblez hacia adentro (bolsillo: la capa de adelante se abre un poco y se dibuja transparente);
  - abrir un doblez (desdoblar), voltear (giro rígido del papel), cortes;
  - zigzag del agua/río (8 franjas de 1,95 cm abiertas a «unos 10 cm»);
  - armados planos en vista despiezada (piezas separadas en altura con flechas).
Toda la geometría sale del simulador del manual v1 (fold.py + models.py); el grosor del papel está exagerado.
Unidades: cm en el modelo; mm en el SVG (los textos y trazos tienen tamaño fijo en mm)."""
import math
import numpy as np
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union
from fold import Paper, COLORS

ACC = '#c2410c'
BLUE = '#1d4ed8'
INK = '#1d2a26'
GRAY = '#6d7a75'
RED = '#b91c1c'
DARKACC = '#9a3412'
T_DEF = 0.07


def mix(c1, c2, a):
    p = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    q = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return '#' + ''.join('%02x' % round(p[k] + (q[k] - p[k]) * a) for k in range(3))


# ---------------------------------------------------------------- cámara y transformaciones
class Cam:
    """'left'/'right': isometría real (como C3). (acimut, elevación) en grados: proyección ortográfica;
    acimut 0 = de frente (desde el borde de abajo), + = hacia la derecha; elevación < 0 = desde abajo."""

    def __init__(self, view='left'):
        if isinstance(view, (tuple, list)):
            az, el = (math.radians(v) for v in view)
            self.C = np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
            self.k = 1.0
        else:
            sx = -1.0 if view == 'left' else 1.0
            self.C = np.array([sx, -1.0, 1.0]) / math.sqrt(3)
            self.k = 1 / math.sqrt(2 / 3)
        r = np.cross([0, 0, 1.0], self.C)
        self.r = r / np.linalg.norm(r)
        self.u = np.cross(self.C, self.r)
        self.view = view

    def P(self, p):
        p = np.atleast_2d(np.asarray(p, float))
        return np.stack([p @ self.r * self.k, -(p @ self.u) * self.k], -1)

    @property
    def above(self):
        return self.C[2] > 0


def M_rot(A, u, th):
    u = np.asarray(u, float)
    u = u / np.linalg.norm(u)
    c, s = math.cos(th), math.sin(th)
    K = np.array([[0, -u[2], u[1]], [u[2], 0, -u[0]], [-u[1], u[0], 0]])
    R = np.eye(3) * c + s * K + (1 - c) * np.outer(u, u)
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = np.asarray(A, float) - R @ np.asarray(A, float)
    return M


def M_tr(d):
    M = np.eye(4)
    M[:3, 3] = d
    return M


def tf(M, P):
    P = np.atleast_2d(np.asarray(P, float))
    return P @ M[:3, :3].T + M[:3, 3]


def tn(M, n):
    return M[:3, :3] @ np.asarray(n, float)


# ---------------------------------------------------------------- capas y aristas (de isokp.py)
def cells_with_layers(facets):
    polys = [Polygon(f.cur()) for f in facets]
    order = sorted(range(len(facets)), key=lambda i: facets[i].z)
    lay = {}
    for i in order:
        below = [lay[j] for j in lay if facets[j].z < facets[i].z and polys[j].intersection(polys[i]).area > 1e-6]
        lay[i] = (max(below) + 1) if below else 0
    return [(facets[i], polys[i], lay[i]) for i in range(len(facets))]


def facet_edge_types(facets, hinges=()):
    pp = Paper()
    pp.facets = facets
    info = pp.edges_to_draw()
    res = {}
    for f, segs in zip(facets, info):
        out = []
        for a, b, typ in segs:
            for h in hinges:
                if typ == 'crease' and h.distance(Point((a + b) / 2)) < 1e-6 and h.distance(Point(a)) < 1e-6:
                    typ = 'solid'
            out.append((np.asarray(a), np.asarray(b), typ))
        res[id(f)] = out
    return res


def split_sel(paper, p1, p2, mover, sel=None):
    """Como Paper.fold: separa lo que se queda y lo que se mueve (solo en las capas elegidas)."""
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    d = p2 - p1
    s = np.sign(d[0] * (mover[1] - p1[1]) - d[1] * (mover[0] - p1[0]))
    ids = {id(f) for f in paper.select(sel)}
    stay, moved = [], []
    for f in paper.facets:
        if id(f) not in ids:
            stay.append(f)
            continue
        plus, minus = paper._split(f, p1, p2)
        mv, kp = (plus, minus) if s > 0 else (minus, plus)
        stay += kp
        moved += mv
    return stay, moved


def sub_ops(st):
    op = st.get('op')
    if not op:
        return []
    k = op[0]
    g = lambda o, i: o[i] if len(o) > i else None
    if k in ('valley', 'mountain', 'inside', 'rev_in'):
        return [(k, op[1], op[2], op[3], g(op, 4), g(op, 5))]
    if k == 'multi':
        return [(s[0], s[1], s[2], s[3], g(s, 4), g(s, 5)) for s in op[1]]
    if k == 'crease':
        return [('crease', op[1], op[2], op[3], g(op, 4), None)]
    if k == 'creases':
        return [('crease', a, b, mv, None, None) for a, b, mv in op[1]]
    return []


# ---------------------------------------------------------------- escena
class Scene:
    """Lista ordenada de cosas a dibujar (de atrás hacia adelante)."""

    def __init__(self, t=T_DEF, table=True):
        self.t, self.table = t, table
        self.items = []
        self.dims = []      # (a3, b3, txt, n3)
        self.labels = []    # (p3, txt)
        self.shadow_src = []   # (cells, M)

    def group(self, cells, etypes, M=None, outline=False, opacity=None, outline_dash=None, hidden=False):
        g = dict(cells=cells, etypes=etypes, M=np.eye(4) if M is None else M, outline=outline,
                 opacity=opacity, outline_dash=outline_dash, hidden=hidden)
        self.items.append(('group', g))
        self.shadow_src.append((cells, g['M']))
        return g

    def add(self, kind, **kw):
        self.items.append((kind, kw))


def _poly(pts, attrs):
    return dict(t='poly', pts=np.asarray(pts, float), a=attrs)


def _line(a, b, attrs):
    return dict(t='line', pts=np.asarray([a, b], float), a=attrs)


def slab_prims(cam, f, pc, lay, M, t, etypes, z_off_lay=0.0):
    coords = list(pc.exterior.coords)[:-1]
    if not Polygon(coords).exterior.is_ccw:
        coords = coords[::-1]
    n = len(coords)
    z0 = lay * t + z_off_lay
    bot = tf(M, [[x, y, z0] for x, y in coords])
    top = tf(M, [[x, y, z0 + t] for x, y in coords])
    nz = tn(M, [0, 0, 1.0])
    cols = COLORS[f.bill]
    ftop = cols[0] if f.front() else cols[1]
    fbot = cols[1] if f.front() else cols[0]
    side = mix(ftop, INK, 0.45)
    out = []
    for k in range(n):
        a, b = bot[k], bot[(k + 1) % n]
        nrm = -np.cross(b - a, top[k] - a)
        if np.dot(nrm, cam.C) > 1e-9:
            out.append(_poly(cam.P([a, b, top[(k + 1) % n], top[k]]),
                             f'fill="{side}" stroke="{mix(side, INK, 0.4)}" stroke-width="0.12" stroke-linejoin="round"'))
    if np.dot(nz, cam.C) > 0:
        face, fill, zz = top, ftop, z0 + t
    else:
        face, fill, zz = bot, fbot, z0
    out.append(_poly(cam.P(face), f'fill="{fill}" stroke="{fill}" stroke-width="0.1" stroke-linejoin="round"'))
    bd = pc.exterior
    for a2, b2, typ in etypes.get(id(f), []):
        g = bd.intersection(LineString([a2, b2]).buffer(1e-6))
        for gg in getattr(g, 'geoms', [g]):
            if gg.is_empty or gg.length < 1e-4 or gg.geom_type != 'LineString':
                continue
            cs = list(gg.coords)
            pa, pb = tf(M, [[*cs[0], zz], [*cs[-1], zz]])
            P2 = cam.P([pa, pb])
            if typ == 'solid':
                out.append(_line(P2[0], P2[1], f'stroke="{INK}" stroke-width="0.38" stroke-linecap="round"'))
            else:
                out.append(_line(P2[0], P2[1], f'stroke="{GRAY}" stroke-width="0.22" opacity="0.9"'))
    return out


def group_prims(cam, g, t):
    M = g['M']
    up_seen = np.dot(tn(M, [0, 0, 1.0]), cam.C) > 0
    cells = sorted(g['cells'], key=lambda c: c[2] if up_seen else -c[2])
    out = []
    for f, pc, lay in cells:
        out += slab_prims(cam, f, pc, lay, M, t, g['etypes'])
    if g['opacity'] is not None:
        out = [dict(t='g', ch=out, a=f'opacity="{g["opacity"]}"')]
    if g['outline'] or g['hidden']:
        u = unary_union([pc.buffer(1e-6) for f, pc, lay in g['cells']])
        lays = [lay for f, pc, lay in g['cells']]
        zz = (max(lays) + 1) * t if up_seen else min(lays) * t
        for gg in getattr(u, 'geoms', [u]):
            if gg.geom_type != 'Polygon':
                continue
            oc = tf(M, [[x, y, zz] for x, y in list(gg.exterior.coords)[:-1]])
            dash = ' stroke-dasharray="1.6,1.1"' if (g['hidden'] or g['outline_dash']) else ''
            out.append(dict(t='poly', pts=cam.P(oc), a=f'fill="none" stroke="{ACC}" stroke-width="0.75" stroke-linejoin="round"{dash}',
                            late=bool(g['hidden'])))
    return out


def render_scene(sc, view=None, max_w=100, max_h=70, S_max=11.0, label_size=3.6, pad=2.0):
    if view is None:
        view = getattr(sc, 'view', 'left')
    cam = Cam(view)
    t = sc.t
    prims, late = [], []
    # sombra suave sobre la mesa (solo con cámara arriba y si la escena tiene mesa)
    if sc.table and cam.above:
        Ldir = np.array([0.45, 0.55, -1.0])
        sh = []
        for cells, M in sc.shadow_src:
            for f, pc, lay in cells:
                P3 = tf(M, [[x, y, lay * t] for x, y in list(pc.exterior.coords)[:-1]])
                S3 = np.array([p + Ldir * (p[2] / -Ldir[2]) for p in P3])
                try:
                    sh.append(Polygon(S3[:, :2]).buffer(0.05))
                except Exception:
                    pass
        if sh:
            shadow = unary_union(sh).buffer(0.12)
            for gg in getattr(shadow, 'geoms', [shadow]):
                prims.append(_poly(cam.P([(x, y, 0.0) for x, y in list(gg.exterior.coords)[:-1]]),
                                   'fill="#10231e" opacity="0.13" filter="url(#blur)"'))
    for kind, kw in sc.items:
        if kind == 'group':
            for p in group_prims(cam, kw, t):
                (late if p.get('late') else prims).append(p)
        elif kind == 'poly3':
            prims.append(_poly(cam.P(kw['pts']), kw['a']))
        elif kind == 'line3':
            P2 = cam.P([kw['a3'], kw['b3']])
            prims.append(_line(P2[0], P2[1], kw['a']))
        elif kind == 'arrow3':
            prims.append(dict(t='arrow', pts=cam.P(kw['pts']), hollow=kw.get('hollow', False), dash=kw.get('dash'),
                              color=kw.get('color', ACC), w=kw.get('w', 0.6), dot=kw.get('dot', True), ring=kw.get('ring', True)))
        elif kind == 'text3':
            prims.append(dict(t='text3', pts=cam.P([kw['p3']]), txt=kw['txt'], a=kw.get('a', '')))
    prims += late
    # encuadre de la geometría (cm de pantalla)
    pts = np.concatenate([p['pts'] for p in prims if p['t'] in ('poly', 'line', 'arrow')] +
                         [p['pts'] for q in prims if q['t'] == 'g' for p in q['ch']])
    lo, hi = pts.min(0), pts.max(0)
    W, H = hi - lo
    S = min(S_max, (max_w - 16) / max(W, 1e-6), (max_h - 14) / max(H, 1e-6))
    for _ in range(6):
        svg, wmm, hmm = _emit(cam, sc, prims, S, label_size, pad)
        if wmm <= max_w + 0.05 and hmm <= max_h + 0.05:
            break
        S *= min(max_w / wmm, max_h / hmm) * 0.985
    return svg


def _fmt(p):
    return '%.2f,%.2f' % (p[0], p[1])


def _emit(cam, sc, prims, S, ls, pad):
    body, bb = [], []
    geo_polys = []

    def emit(p):
        if p['t'] == 'poly':
            P = p['pts'] * S
            bb.extend(P)
            if 'fill="none"' not in p['a'] and 'opacity="0.13"' not in p['a']:
                try:
                    geo_polys.append(Polygon(P).buffer(0))
                except Exception:
                    pass
            return f'<polygon points="{" ".join(_fmt(q) for q in P)}" {p["a"]}/>'
        if p['t'] == 'line':
            P = p['pts'] * S
            bb.extend(P)
            return f'<line x1="{P[0][0]:.2f}" y1="{P[0][1]:.2f}" x2="{P[1][0]:.2f}" y2="{P[1][1]:.2f}" {p["a"]}/>'
        if p['t'] == 'g':
            return f'<g {p["a"]}>' + ''.join(emit(q) for q in p['ch']) + '</g>'
        if p['t'] == 'arrow':
            P = p['pts'] * S
            if len(P) < 6:   # flecha recta: más puntos para que el trazo termine antes de la punta
                P = np.array([P[0] + (P[-1] - P[0]) * s_ for s_ in np.linspace(0, 1, 12)])
            bb.extend(P)
            col, w = p['color'], p['w']
            d = 'M' + ' L'.join(_fmt(q) for q in P[:-2])
            dash = f' stroke-dasharray="{p["dash"]}"' if p['dash'] else ''
            s = (f'<path d="{d}" fill="none" stroke="white" stroke-width="{w + 1.0:.2f}" stroke-linecap="round" opacity="0.9"/>'
                 f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round"{dash}/>')
            (xe, ye), (xp, yp) = P[-1], P[max(0, len(P) - 4)]
            tx, ty = xe - xp, ye - yp
            tl = math.hypot(tx, ty) or 1
            tx, ty = tx / tl, ty / tl
            hs = 2.6
            h1 = (xe - tx * hs - ty * hs * 0.55, ye - ty * hs + tx * hs * 0.55)
            h2 = (xe - tx * hs + ty * hs * 0.55, ye - ty * hs - tx * hs * 0.55)
            hf = 'white' if p['hollow'] else col
            s += f'<polygon points="{xe:.2f},{ye:.2f} {_fmt(h1)} {_fmt(h2)}" fill="{hf}" stroke="{col}" stroke-width="0.4" stroke-linejoin="round"/>'
            if p['dot']:
                s += f'<circle cx="{P[0][0]:.2f}" cy="{P[0][1]:.2f}" r="1.25" fill="{col}"/>'
            if p['ring']:
                s += f'<circle cx="{xe:.2f}" cy="{ye:.2f}" r="1.5" fill="none" stroke="{col}" stroke-width="0.5"/>'
            bb.extend([h1, h2])
            return s
        if p['t'] == 'text3':
            x, y = p['pts'][0] * S
            return f'<text x="{x:.2f}" y="{y:.2f}" {p["a"]}>{p["txt"]}</text>'
        return ''

    for p in prims:
        body.append(emit(p))
    geom = unary_union(geo_polys) if geo_polys else Polygon()
    occupied = []
    # --- medidas azules sobre la mesa (como C3)
    for a3, b3, txt in sc.dims:
        A2, B2 = cam.P([a3, b3]) * S
        a0, b0 = np.asarray(a3), np.asarray(b3)
        body.append(f'<line x1="{A2[0]:.2f}" y1="{A2[1]:.2f}" x2="{B2[0]:.2f}" y2="{B2[1]:.2f}" stroke="{BLUE}" stroke-width="0.35" '
                    f'marker-start="url(#mb)" marker-end="url(#mb)"/>')
        mx, my = (A2 + B2) / 2
        tw = 2.05 * len(txt) + 2.6
        body.append(f'<rect x="{mx - tw / 2:.2f}" y="{my - 2.6:.2f}" width="{tw:.2f}" height="5.2" rx="1.2" fill="white" stroke="{BLUE}" stroke-width="0.25"/>'
                    f'<text x="{mx:.2f}" y="{my + 1.25:.2f}" font-size="3.6" font-weight="700" fill="{BLUE}" text-anchor="middle">{txt}</text>')
        bb.extend([(mx - tw / 2, my - 2.6), (mx + tw / 2, my + 2.6), A2, B2])
        occupied.append(box(mx - tw / 2, my - 2.6, mx + tw / 2, my + 2.6))
    for e in getattr(sc, 'dim_ext', []):
        P = cam.P(e) * S
        body.append(f'<line x1="{P[0][0]:.2f}" y1="{P[0][1]:.2f}" x2="{P[1][0]:.2f}" y2="{P[1][1]:.2f}" stroke="{BLUE}" stroke-width="0.22"/>')
        bb.extend(P)
    # --- rótulos con raya fina (texto oscuro con halo blanco), colocados donde menos tapan
    for p3, txt in sc.labels:
        x, y = cam.P([p3])[0] * S
        w = 0.58 * ls * len(txt)
        h = ls * 1.05
        best = None
        for dist in (5.0, 8.0, 11.0, 15.0, 20.0):
            for ang in range(0, 360, 30):
                ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                cx = x + ca * (dist + w / 2 * abs(ca))
                cy = y + sa * (dist + h / 2 * abs(sa))
                b = box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                sc_ = b.intersection(geom).area * 1.0 + sum(b.intersection(o).area for o in occupied) * 60 + dist * 0.6
                if best is None or sc_ < best[0]:
                    best = (sc_, cx, cy, b)
        _, cx, cy, b = best
        occupied.append(b.buffer(0.8))
        # raya desde el borde de la caja de texto hasta el punto
        q = b.exterior.interpolate(b.exterior.project(Point(x, y)))
        body.append(f'<line x1="{q.x:.2f}" y1="{q.y:.2f}" x2="{x:.2f}" y2="{y:.2f}" stroke="{INK}" stroke-width="0.25"/>'
                    f'<circle cx="{x:.2f}" cy="{y:.2f}" r="0.6" fill="{INK}"/>'
                    f'<text x="{cx:.2f}" y="{cy + ls * 0.36:.2f}" font-size="{ls}" font-weight="600" fill="{INK}" text-anchor="middle" '
                    f'paint-order="stroke" stroke="white" stroke-width="0.9" stroke-linejoin="round">{txt}</text>')
        bb.extend([(cx - w / 2, cy - h / 2), (cx + w / 2, cy + h / 2)])
    P = np.array(bb)
    lo, hi = P.min(0) - pad, P.max(0) + pad
    W, H = hi - lo
    defs = ('<defs><filter id="blur" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="0.9"/></filter>'
            f'<marker id="mb" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">'
            f'<path d="M0,1 L9,5 L0,9 z" fill="{BLUE}"/></marker></defs>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{lo[0]:.2f} {lo[1]:.2f} {W:.2f} {H:.2f}" '
           f'width="{W:.1f}mm" height="{H:.1f}mm" font-family="Inter, Arial, sans-serif">{defs}{"".join(body)}</svg>')
    return svg, W, H


# ---------------------------------------------------------------- utilidades de escena
def add_dims(sc, st, cam_hint=(-1, -1), window=None):
    """Medidas del paso (las mismas del manual v1), sobre la mesa, hacia el lado de la cámara."""
    sc.dim_ext = []
    for dm in st['dims']:
        a_, b_, txt = np.asarray(dm[0], float), np.asarray(dm[1], float), dm[2]
        if window is not None and not box(*window).buffer(0.05).contains(LineString([a_, b_])):
            continue
        dd = (b_ - a_) / np.linalg.norm(b_ - a_)
        nn = np.array([-dd[1], dd[0]])
        if np.dot(nn, cam_hint) < 0:
            nn = -nn
        off = 1.35
        A3, B3 = np.r_[a_ + nn * off, 0], np.r_[b_ + nn * off, 0]
        for e in (a_, b_):
            sc.dim_ext.append([np.r_[e + nn * 0.15, 0], np.r_[e + nn * (off + 0.3), 0]])
        sc.dims.append((A3, B3, txt))


def ghost(sc, region, z=0.0, color=GRAY):
    for gg in getattr(region, 'geoms', [region]):
        if gg.geom_type == 'Polygon':
            sc.add('poly3', pts=[(x, y, z) for x, y in list(gg.exterior.coords)[:-1]],
                   a=f'fill="none" stroke="{color}" stroke-width="0.3" stroke-dasharray="1.2,1" opacity="0.9"')


def fold_line(sc, p1, p2, region, z, kind):
    """Raya de doblez (valle = cortada; monte o hacia adentro = raya y punto) recortada al papel."""
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    d = (p2 - p1) / np.linalg.norm(p2 - p1)
    L = LineString([p1 - d * 50, p1 + d * 50]).intersection(region.buffer(0.02))
    dash = '2.1,1.2' if kind in ('valley', 'crease') else '2.4,0.9,0.5,0.9'
    for gg in getattr(L, 'geoms', [L]):
        if gg.geom_type == 'LineString' and gg.length > 1e-3:
            a, b = list(gg.coords)[0], list(gg.coords)[-1]
            sc.add('line3', a3=(a[0], a[1], z), b3=(b[0], b[1], z), a=f'stroke="{ACC}" stroke-width="0.55" stroke-dasharray="{dash}"')


def arc_arrow(sc, base2, n2, r, z0, up=True, hollow=False, dash=None, ph=(0.0, math.pi), color=ACC, w=0.6, dot=True, ring=True):
    n3 = np.array([n2[0], n2[1], 0.0])
    z3 = np.array([0, 0, 1.0 if up else -1.0])
    b3 = np.array([base2[0], base2[1], z0])
    pts = [b3 + r * (math.cos(a) * n3 + math.sin(a) * z3) for a in np.linspace(ph[0], ph[1], 48)]
    sc.add('arrow3', pts=pts, hollow=hollow, dash=dash, color=color, w=w, dot=dot, ring=ring)


def clip_cells(cells, window):
    """Vista de cerca: recorta cada trozo a la ventana (cm, coords del dibujo). La geometría no cambia."""
    if window is None:
        return cells
    W = box(*window)
    out = []
    for f, pc, lay in cells:
        g = pc.intersection(W)
        for gg in getattr(g, 'geoms', [g]):
            if gg.geom_type == 'Polygon' and gg.area > 1e-6:
                out.append((f, gg, lay))
    return out


def window_edges(sc, cells, window, t, M=None):
    """Donde la vista de cerca corta el papel: raya gris punteada (el papel sigue)."""
    if window is None:
        return
    W = box(*window)
    reg = unary_union([pc.buffer(1e-6) for f, pc, lay in cells])
    top = max((lay + 1) * t for f, pc, lay in cells) if cells else t
    g = W.exterior.intersection(reg.buffer(0.01))
    for gg in getattr(g, 'geoms', [g]):
        if gg.geom_type == 'LineString' and gg.length > 0.05:
            a, b = list(gg.coords)[0], list(gg.coords)[-1]
            A3, B3 = tf(M if M is not None else np.eye(4), [(a[0], a[1], top + 0.003), (b[0], b[1], top + 0.003)])
            sc.add('line3', a3=A3, b3=B3, a=f'stroke="{GRAY}" stroke-width="0.35" stroke-dasharray="0.8,0.8"')


def auto_view(u2, prefer='left'):
    """Cámara para que el giro alrededor de la bisagra (dirección u2) no se vea de canto ni de frente."""
    u = np.array([u2[0], u2[1], 0.0])
    u /= np.linalg.norm(u)
    cands = [prefer, 'right' if prefer == 'left' else 'left', (-25, 38), (25, 38), (-65, 35), (65, 35), (0, 42)]
    for v in cands:
        c = abs(float(np.dot(Cam(v).C, u)))
        if 0.36 <= c <= 0.84:
            return v
    return prefer


def _screen_union(cam, polys3):
    ps = []
    for P3 in polys3:
        try:
            ps.append(Polygon(cam.P(P3)).buffer(0))
        except Exception:
            pass
    return unary_union(ps) if ps else Polygon()


def flap_in_front(cam, region_stay, z_stay, mv_cells, M, t):
    """¿La solapa se ve por delante del papel quieto? Se lanza un rayo de la cámara por un punto donde los dos
    se tapan en pantalla y se compara qué superficie está más cerca. Si no se tapan, la solapa va delante."""
    st = _screen_union(cam, [[(x, y, z_stay) for x, y in list(g.exterior.coords)[:-1]]
                             for g in getattr(region_stay, 'geoms', [region_stay]) if g.geom_type == 'Polygon'])
    mvp = _screen_union(cam, [tf(M, [(x, y, lay * t) for x, y in list(pc.exterior.coords)[:-1]]) for f, pc, lay in mv_cells])
    ov = st.intersection(mvp)
    if ov.is_empty or ov.area < 1e-3:
        return True
    pt = ov.representative_point()
    b = (pt.x / cam.k) * cam.r + (-pt.y / cam.k) * cam.u
    C = cam.C
    s_stay = (z_stay - b[2]) / C[2] if abs(C[2]) > 1e-9 else -1e9
    nf = tn(M, [0, 0, 1.0])
    f0, pc0, lay0 = mv_cells[0]
    P0 = tf(M, [(pc0.exterior.coords[0][0], pc0.exterior.coords[0][1], lay0 * t)])[0]
    den = float(np.dot(C, nf))
    s_f = float(np.dot(P0 - b, nf)) / den if abs(den) > 1e-9 else -1e9
    return s_f > s_stay


def mover_side_view(st, sub=0, el=35, turn=30):
    """Segunda vista del monte: la cámara se pone del lado de la parte que se mueve (ahí se ve bajar)."""
    k, p1, p2, mv, sel, tag = sub_ops(st)[sub]
    d = np.asarray(p2, float) - np.asarray(p1, float)
    n = np.array([-d[1], d[0]]) / np.linalg.norm(d)
    if np.dot(np.asarray(mv) - np.asarray(p1), n) < 0:
        n = -n
    # acimut de una cámara situada en la dirección n (acimut 0 = cámara en -y)
    az = math.degrees(math.atan2(n[0], -n[1]))
    a1, a2 = az + turn, az - turn
    a = a1 if abs(((a1 + 180) % 360) - 180) < abs(((a2 + 180) % 360) - 180) else a2
    return (round(((a + 180) % 360) - 180), el)


def map_label(p2, groups):
    """Punto 2D del dibujo «Haz esto» -> punto 3D sobre la cara de arriba del grupo que lo contiene."""
    pt = Point(p2)
    best = None
    for cells, M, t in groups:
        for f, pc, lay in cells:
            d = pc.distance(pt)
            if best is None or d < best[0] - 1e-9 or (abs(d - best[0]) < 1e-9 and lay > best[2]):
                best = (d, M, lay, t)
    _, M, lay, t = best
    return tf(M, [[p2[0], p2[1], (lay + 1) * t]])[0]


# ---------------------------------------------------------------- escenas por tipo de paso
def scene_fold(st, sub=0, theta=None, t=T_DEF, labels=(), arrows=True, dims=True, ghost_on=True, view='left', window=None):
    """Valle, monte y marcar (también un sub-doblez de 'multi' o 'creases')."""
    subs = sub_ops(st)
    paper = st['before'].copy()
    for k, p1, p2, mv, sel, tag in subs[:sub]:
        if k == 'crease':
            paper.crease(p1, p2, sel)
        else:
            paper.fold(p1, p2, mv, k, sel, tag)
    k, p1, p2, mv, sel, tag = subs[sub]
    stay, moved = split_sel(paper, p1, p2, mv, sel)
    allf = stay + moved
    dd = np.asarray(p2, float) - np.asarray(p1, float)
    hinge = LineString([np.asarray(p1) - dd * 20, np.asarray(p2) + dd * 20])
    et = facet_edge_types(allf, [hinge])
    cells = clip_cells(cells_with_layers(allf), window)
    mids = {id(f) for f in moved}
    up = k in ('valley', 'crease')
    if theta is None:
        theta = 100 if up else 75
    top_all = max((lay + 1) * t for f, pc, lay in cells)
    stay_cells = [c for c in cells if id(c[0]) not in mids]
    mv_cells = [c for c in cells if id(c[0]) in mids]
    top_stay = max([(lay + 1) * t for f, pc, lay in stay_cells] or [t])
    Az = top_all if up else 0.0
    A = np.array([p1[0], p1[1], Az])
    u = np.array([dd[0], dd[1], 0.0])
    th = math.radians(theta)
    if (tf(M_rot(A, u, 0.3), [[mv[0], mv[1], Az]])[0][2] > Az) != up:
        th = -th
    Mmv = M_rot(A, u, th)
    if view == 'auto':
        view = auto_view(dd)
    cam = Cam(view)
    sc = Scene(t, table=up)
    region_stay = unary_union([pc.buffer(1e-6) for f, pc, lay in stay_cells])
    region_mv = unary_union([pc.buffer(1e-6) for f, pc, lay in mv_cells])
    if ghost_on and theta > 1 and up:
        ghost(sc, region_mv, 0.0)
    flap_front = flap_in_front(cam, region_stay, top_stay, mv_cells, Mmv, t)
    if flap_front:
        sc.group(stay_cells, et)
        window_edges(sc, stay_cells, window, t)
        fold_line(sc, p1, p2, region_stay, top_stay + 0.005 if cam.above else -0.005, k)
        sc.group(mv_cells, et, Mmv, outline=True)
    else:
        sc.group(mv_cells, et, Mmv, outline=False, hidden=True)
        sc.group(stay_cells, et)
        window_edges(sc, stay_cells, window, t)
        fold_line(sc, p1, p2, region_stay, top_stay + 0.005 if cam.above else -0.005, k)
    # flecha: recorrido de la solapa alrededor de la bisagra (como C3)
    if arrows:
        nrm2 = np.array([-u[1], u[0]]) / np.linalg.norm(u[:2])
        if np.dot(np.asarray(mv) - np.asarray(p1), nrm2) < 0:
            nrm2 = -nrm2
        r = max(np.dot(np.array(c) - np.asarray(p1), nrm2) for gg in getattr(region_mv, 'geoms', [region_mv])
                for c in gg.exterior.coords) + 0.02
        q1a = np.asarray(p1, float)
        base = q1a + u[:2] / np.linalg.norm(u[:2]) * np.dot(np.asarray(mv) - q1a, u[:2] / np.linalg.norm(u[:2]))
        hidden_arrow = not flap_front
        arc_arrow(sc, base, nrm2, r, (top_stay + 0.02) if up else -0.02, up=up, hollow=not up,
                  dash='1.6,1.1' if hidden_arrow else None)
        if k == 'crease':   # y vuelve: flecha de regreso, hueca
            arc_arrow(sc, base, nrm2, r * 0.72, top_stay + 0.02, up=True, hollow=True, ph=(math.pi, 0.0),
                      color=DARKACC, w=0.45, dot=False, ring=False)
    if dims:
        add_dims(sc, st, cam_hint=-cam.C[:2], window=window)
    groups = [(stay_cells, np.eye(4), t), (mv_cells, Mmv, t)]
    sc.view = view
    for p2_, txt in labels:
        sc.labels.append((map_label(p2_, groups), txt))
    return sc


def scene_unfold(st, tag, p1, p2, theta=80, t=T_DEF, labels=(), view='auto'):
    """Abrir un doblez ya hecho (turpial, paso 3): la solapa con la etiqueta `tag` sube y vuelve a su sitio."""
    paper = st['before'].copy()
    moved = [f for f in paper.facets if tag in f.tags]
    stay = [f for f in paper.facets if tag not in f.tags]
    allf = stay + moved
    dd = np.asarray(p2, float) - np.asarray(p1, float)
    hinge = LineString([np.asarray(p1) - dd * 20, np.asarray(p2) + dd * 20])
    et = facet_edge_types(allf, [hinge])
    cells = cells_with_layers(allf)
    mids = {id(f) for f in moved}
    stay_cells = [c for c in cells if id(c[0]) not in mids]
    mv_cells = [c for c in cells if id(c[0]) in mids]
    top_all = max((lay + 1) * t for f, pc, lay in cells)
    top_stay = max((lay + 1) * t for f, pc, lay in stay_cells)
    region_mv = unary_union([pc.buffer(1e-6) for f, pc, lay in mv_cells])
    region_stay = unary_union([pc.buffer(1e-6) for f, pc, lay in stay_cells])
    c = region_mv.centroid
    mv = (c.x, c.y)
    A = np.array([p1[0], p1[1], top_all])
    u = np.array([dd[0], dd[1], 0.0])
    th = math.radians(theta)
    if tf(M_rot(A, u, 0.3), [[mv[0], mv[1], top_all]])[0][2] < top_all:
        th = -th
    Mmv = M_rot(A, u, th)
    sc = Scene(t)
    sc.view = auto_view(dd) if view == 'auto' else view
    ghost(sc, region_mv, top_stay + 0.003)
    sc.group(stay_cells, et)
    fold_line(sc, p1, p2, region_stay, top_stay + 0.005, 'crease')
    sc.group(mv_cells, et, Mmv, outline=True)
    nrm2 = np.array([-u[1], u[0]]) / np.linalg.norm(u[:2])
    if np.dot(np.asarray(mv) - np.asarray(p1), nrm2) < 0:
        nrm2 = -nrm2
    r = max(np.dot(np.array(q) - np.asarray(p1), nrm2) for q in region_mv.exterior.coords) + 0.02
    q1a = np.asarray(p1, float)
    uu = u[:2] / np.linalg.norm(u[:2])
    base = q1a + uu * np.dot(np.asarray(mv) - q1a, uu)
    arc_arrow(sc, base, nrm2, r, top_all + 0.02, up=True)
    for p2_, txt in labels:
        sc.labels.append((map_label(p2_, [(stay_cells, np.eye(4), t), (mv_cells, Mmv, t)]), txt))
    return sc


def scene_inside(st, alpha=55, t=T_DEF, labels=(), view='left', window=None, transparent=True):
    """Doblez hacia adentro (tonina): la capa de adelante se abre `alpha` grados desde la panza (como haces con
    los dedos) y se dibuja transparente; la esquina gira hacia adentro, entre las dos capas, sin atravesarlas."""
    k, p1, p2, mv, sel, tag = sub_ops(st)[0]
    paper = st['before'].copy()
    stay, moved = split_sel(paper, p1, p2, mv, sel)
    allf = stay + moved
    dd = np.asarray(p2, float) - np.asarray(p1, float)
    hinge = LineString([np.asarray(p1) - dd * 20, np.asarray(p2) + dd * 20])
    et = facet_edge_types(allf, [hinge])
    cells = cells_with_layers(allf)
    mids = {id(f) for f in moved}
    # capa elegida (sin la esquina) / esquina / la otra capa
    sel_rest = [c for c in cells if id(c[0]) not in mids and _in_sel(c[0], paper, sel)]
    mv_cells = [c for c in cells if id(c[0]) in mids]
    other = [c for c in cells if c not in sel_rest and id(c[0]) not in mids]
    lo, hi = paper.bounds()
    yp = lo[1]                                   # la panza: borde de abajo
    z_a = min(lay for f, pc, lay in sel_rest + mv_cells) * t
    top_other = max((lay + 1) * t for f, pc, lay in other)
    Ao = np.array([0.0, yp, z_a])
    uo = np.array([1.0, 0, 0])
    a = math.radians(alpha)
    if tf(M_rot(Ao, uo, 0.3), [[1.0, yp + 1.0, z_a]])[0][2] < z_a:
        a = -a
    Mo = M_rot(Ao, uo, a)
    Af = np.array([p1[0], p1[1], z_a])
    uf = np.array([dd[0], dd[1], 0.0])

    def Mflap(theta):
        th = math.radians(theta)
        M = M_rot(Af, uf, th)
        if tf(M, [[mv[0], mv[1], z_a + t]])[0][2] > z_a + t:   # hacia adentro = hacia la otra capa
            M = M_rot(Af, uf, -th)
        return Mo @ M
    # el ángulo más pequeño en que la esquina ya no atraviesa la otra capa
    pts = np.array([[x, y, lay * t + dz] for f, pc, lay in mv_cells for x, y in list(pc.exterior.coords)[:-1] for dz in (0, t)])
    theta = 178
    for th_ in range(100, 179, 2):
        if tf(Mflap(th_), pts)[:, 2].min() >= top_other + 0.01:
            theta = th_
            break
    Mf = Mflap(theta)
    sc = Scene(t)
    region_sel = unary_union([pc.buffer(1e-6) for f, pc, lay in sel_rest + mv_cells])
    region_mv = unary_union([pc.buffer(1e-6) for f, pc, lay in mv_cells])
    other = clip_cells(other, window)
    sel_rest = clip_cells(sel_rest, window)
    sc.group(other, et)
    window_edges(sc, other, window, t)
    # dónde estaba la esquina (sobre la capa abierta)
    zz = max((lay + 1) * t for f, pc, lay in sel_rest + mv_cells)
    for gg in getattr(region_mv, 'geoms', [region_mv]):
        sc.add('poly3', pts=tf(Mo, [(x, y, zz) for x, y in list(gg.exterior.coords)[:-1]]),
               a=f'fill="none" stroke="{GRAY}" stroke-width="0.3" stroke-dasharray="1.2,1"')
    sc.group(mv_cells, et, Mf, outline=True)
    sc.group(sel_rest, et, Mo, opacity=0.55 if transparent else None)
    window_edges(sc, sel_rest, window, t, Mo)
    # raya de doblez (hacia adentro: raya y punto) sobre la capa abierta
    L = LineString([np.asarray(p1) - dd * 50, np.asarray(p1) + dd * 50]).intersection(region_sel.buffer(0.02))
    for gg in getattr(L, 'geoms', [L]):
        if gg.geom_type == 'LineString':
            a_, b_ = list(gg.coords)[0], list(gg.coords)[-1]
            A3, B3 = tf(Mo, [(a_[0], a_[1], zz + 0.005), (b_[0], b_[1], zz + 0.005)])
            sc.add('line3', a3=A3, b3=B3, a=f'stroke="{ACC}" stroke-width="0.55" stroke-dasharray="2.4,0.9,0.5,0.9"')
    # flecha: el recorrido real de la esquina (del punto del dibujo 2D), con punta hueca
    path = [tf(Mflap(th_), [[mv[0], mv[1], zz]])[0] for th_ in np.linspace(0, theta, 40)]
    path = [tf(Mo, [[mv[0], mv[1], zz]])[0]] + path[1:]
    sc.add('arrow3', pts=path, hollow=True, color=ACC, w=0.6)
    add_dims(sc, st, window=window)
    groups = [(other, np.eye(4), t), (sel_rest, Mo, t), (mv_cells, Mf, t)]
    for p2_, txt in labels:
        sc.labels.append((map_label(p2_, groups), txt))
    sc.theta = theta
    sc.view = view
    return sc


def _in_sel(f, paper, sel):
    if sel is None:
        return True
    if callable(sel):
        return sel(f)
    if isinstance(sel, str):
        return sel in f.tags
    return f in sel


def scene_turn(st, phi=70, t=T_DEF, labels=(), view='left'):
    """Voltear como una página: giro rígido de todo el papel alrededor de su eje vertical (el borde derecho sube)."""
    paper = st['before'].copy()
    cells = cells_with_layers(paper.facets)
    et = facet_edge_types(paper.facets)
    lo, hi = paper.bounds()
    cx = (lo[0] + hi[0]) / 2
    top = max((lay + 1) * t for f, pc, lay in cells)
    A = np.array([cx, 0.0, top / 2])
    u = np.array([0, 1.0, 0])
    th = math.radians(phi)
    if tf(M_rot(A, u, 0.3), [[hi[0], lo[1], top / 2]])[0][2] < top / 2:
        th = -th
    M = M_rot(A, u, th)
    sc = Scene(t, table=False)
    region = unary_union([pc.buffer(1e-6) for f, pc, lay in cells])
    ghost(sc, region, 0.0)
    sc.group(cells, et, M, outline=True)
    # flecha: el borde derecho sube, pasa por arriba y baja a la izquierda
    R = (hi[0] - lo[0]) / 2 + 0.35
    y = lo[1] - 0.25
    sign = 1 if th < 0 else -1
    pts = [np.array([cx + R * math.cos(a), y, top / 2 + R * math.sin(a)]) for a in np.linspace(0, math.pi, 48)]
    sc.add('arrow3', pts=pts, color=ACC, w=0.6)
    for p2_, txt in labels:
        sc.labels.append((map_label(p2_, [(cells, M, t)]), txt))
    sc.view = view
    return sc


def scene_flat(paper, t=T_DEF, labels=(), view='left', outline_region=None, window=None):
    cells = clip_cells(cells_with_layers(paper.facets), window)
    et = facet_edge_types(paper.facets)
    sc = Scene(t)
    sc.group(cells, et)
    window_edges(sc, cells, window, t)
    if outline_region is not None:
        top = max((lay + 1) * t for f, pc, lay in cells)
        for gg in getattr(outline_region, 'geoms', [outline_region]):
            sc.add('poly3', pts=[(x, y, top + 0.004) for x, y in list(gg.exterior.coords)[:-1]],
                   a=f'fill="none" stroke="{ACC}" stroke-width="0.75" stroke-linejoin="round"')
    for p2_, txt in labels:
        sc.labels.append((map_label(p2_, [(cells, np.eye(4), t)]), txt))
    return sc, cells


def scene_cut(st, t=T_DEF, labels=(), view='left', window=None):
    """Corte: el papel ya cortado, con la raya roja y la tijera (las piezas se separan un poco)."""
    a = st['after']
    sc, cells = scene_flat(a, t, labels, view, window=window)
    top = max((lay + 1) * t for f, pc, lay in cells)
    for o in st['ann']:
        if o[0] == 'cut':
            _, a_, b_, region = o
            # la raya de corte va sobre el borde cortado de la pieza que se queda
            sc.add('line3', a3=(a_[0], a_[1], top + 0.01), b3=(b_[0], b_[1], top + 0.01), a=f'stroke="{RED}" stroke-width="0.7"')
            sc.add('text3', p3=(a_[0], a_[1], top + 0.01), txt='✂',
                   a=f'font-size="5" fill="{RED}" text-anchor="middle" dominant-baseline="central" paint-order="stroke" stroke="white" stroke-width="0.8"')
        elif o[0] == 'cutsegs':
            _, segs, region = o
            regs = region if isinstance(region[0][0], (list, tuple)) else [region]
            for rg in regs:
                sc.add('poly3', pts=[(x, y, top + 0.01) for x, y in rg], a=f'fill="{RED}" opacity="0.22" stroke="none"')
            for a_, b_ in segs:
                sc.add('line3', a3=(a_[0], a_[1], top + 0.012), b3=(b_[0], b_[1], top + 0.012), a=f'stroke="{RED}" stroke-width="0.7"')
            p = segs[0][0]
            sc.add('text3', p3=(p[0], p[1], top + 0.01), txt='✂',
                   a=f'font-size="5" fill="{RED}" text-anchor="middle" dominant-baseline="central" paint-order="stroke" stroke="white" stroke-width="0.8"')
    add_dims(sc, st, window=window)
    sc.view = view
    return sc


def scene_zigzag(bill='500S', n=8, L_open=10.0, t=0.05, view='left', labels=True):
    """Agua / río en zigzag: 8 franjas de 15,6/8 = 1,95 cm, abiertas hasta «unos 10 cm» (texto del manual).
    Marca 1 = valle (abajo), 2 = monte (arriba), etc."""
    from fold import BILL_W, BILL_H, Facet
    w = BILL_W / n
    dx = L_open / n
    h = math.sqrt(w * w - dx * dx)
    sc = Scene(t)
    cam = Cam(view)
    panels = []
    for k in range(n):
        z0 = h if k % 2 == 0 else 0.0
        z1 = 0.0 if k % 2 == 0 else h
        # franja k: rectángulo plano (0..w) x (0..6,9) llevado a su sitio en 3D
        a = math.atan2(z1 - z0, dx)
        M = M_rot([0, 0, 0], [0, 1.0, 0], -a)
        M = M_tr([k * dx, 0, z0]) @ M
        f = Facet([(0, 0), (w, 0), (w, BILL_H), (0, BILL_H)], ['b', 'f', 'b', 'f'] if 0 < k < n - 1 else
                  (['b', 'f', 'b', 'b'] if k == 0 else ['b', 'b', 'b', 'f']), np.eye(3), 0, bill)
        pc = Polygon(f.poly)
        et = {id(f): [(np.array(f.poly[i]), np.array(f.poly[(i + 1) % 4]), 'solid') for i in range(4)]}
        c3 = tf(M, [[w / 2, BILL_H / 2, 0]])[0]
        panels.append((float(c3 @ cam.C), [(f, pc, 0)], et, M))
    for _, cells, et, M in sorted(panels, key=lambda q: q[0]):
        sc.group(cells, et, M)
    # medida «unos 10 cm» delante
    sc.dims.append((np.array([0, -1.2, 0]), np.array([L_open, -1.2, 0]), 'unos 10 cm'))
    sc.dim_ext = [[np.array([0, -0.15, 0]), np.array([0, -1.5, 0])], [np.array([L_open, -0.15, 0]), np.array([L_open, -1.5, 0])]]
    if labels:
        sc.labels.append((np.array([dx, BILL_H, 0.0]), 'valle'))
        sc.labels.append((np.array([2 * dx, BILL_H, h]), 'monte'))
    sc.view = view
    return sc
